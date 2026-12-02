# Thử lại ngay trong tiến trình và tác động tới consumer trong RabbitMQ

## 1. Bài toán cần giải quyết

Trong hệ thống xử lý đơn hàng bất đồng bộ, **Billing Consumer** đọc event `orders.created` từ RabbitMQ rồi gọi database và dịch vụ xuất hóa đơn.

Có những lỗi chỉ xảy ra thoáng qua: database vừa failover, HTTP endpoint trả `503` trong 100 ms, connection pool chưa có slot hoặc optimistic lock xung đột. Thay vì trả message ngay về broker để được giao lại, nhóm phát triển muốn **thử lại ngay trong chính lần xử lý đang chạy**:

```text
Consumer nhận một delivery
    → gọi nghiệp vụ lần 1: lỗi tạm thời
    → gọi lại lần 2: lỗi tạm thời
    → gọi lại lần 3: thành công
    → ACK một lần
```

Giải pháp nghe đơn giản, nhưng có ảnh hưởng quan trọng:

- Message vẫn giữ trạng thái **Unacked** trong suốt các lần thử.
- Prefetch credit của consumer chưa được giải phóng.
- Nếu listener chạy đồng bộ, consumer không tiếp tục xử lý delivery khác trong lúc đang retry.
- Khi nhiều consumer cùng gặp lỗi dependency, retry liên tục có thể gây **retry amplification**, kéo dài tail latency và làm quá tải downstream.
- Nếu local retry quá lâu, ứng dụng có thể chạm **consumer acknowledgement timeout** tùy RabbitMQ version và queue type.
- Nếu side effect đã commit rồi nhưng response bị mất, retry có thể tạo **tác dụng nghiệp vụ trùng lặp**.
- Khi hết lượt thử, ứng dụng vẫn phải quyết định **ACK, NACK, dead-letter, delayed retry, durable inbox hoặc can thiệp thủ công**.

Bài thuộc chương **Thử lại và thông điệp lỗi**, trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module tập trung xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, trao đổi qua exchange/queue/binding/routing bằng Java hoặc Spring AMQP, đồng thời thực hành publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **in-process retry**, **broker requeue/redelivery**, **delayed retry queue** và **republish**.
2. Giải thích vì sao local retry **không tăng broker delivery count** và **không tạo delivery tag mới**.
3. Tính chi phí của retry lên **listener occupancy, Unacked, prefetch, throughput, p95/p99 latency và downstream**.
4. Chọn chính sách retry theo **transient/permanent/unknown outcome**, giới hạn số lần, thời gian và tổng ngân sách.
5. Viết consumer Java với **manual ACK, retry giới hạn, DLX cho lỗi hết lượt, interruption và idempotency**.
6. Cấu hình Spring AMQP **stateless retry advice**, hiểu điểm kết thúc bằng `RejectAndDontRequeueRecoverer` và DLX.
7. Giải thích khi nào nên dùng **stateful retry**, khi nào phải chuyển sang **delayed broker retry/durable inbox**.
8. Thiết kế monitoring, failure tests, runbook và checklist trước production.

> **Phạm vi kỹ thuật:** RabbitMQ AMQP 0-9-1, long-lived `basic.consume` và Spring AMQP listener containers. Ví dụ code giả định Java 17+ và RabbitMQ Java client 5.x. Với thay đổi theo RabbitMQ version/queue type, bài sẽ chỉ rõ thay vì hứa một hành vi chung cho mọi bản phát hành.

## 2. Định nghĩa đúng: retry trong cùng một delivery

**In-process retry** (thử lại ngay trong tiến trình, local retry) là **gọi lại thao tác nghiệp vụ trong application process khi vẫn đang xử lý cùng một lần giao message**.

Ví dụ:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant C as Billing Consumer
    participant D as Database / HTTP API
    Q-->>C: basic.deliver(tag=42)
    C->>D: Attempt #1
    D-->>C: 503 / timeout ngắn
    Note over C: Chưa ACK/NACK<br/>delivery vẫn Unacked
    C->>D: Attempt #2
    D-->>C: transient failure
    C->>D: Attempt #3
    D-->>C: COMMIT OK
    C->>Q: basic.ack(tag=42, multiple=false)
```

Trong chuỗi trên:

- Broker chỉ cấp **một** `basic.deliver` với **một delivery tag**.
- Toàn bộ attempt #1, #2, #3 diễn ra **bên trong cùng callback/listener execution**.
- Consumer **không ACK/NACK** ở giữa các attempt.
- **Không có broker redelivery** chỉ vì code lặp lại hàm nghiệp vụ.
- Header `redelivered` do RabbitMQ gửi **không đổi** trong các local attempts.
- `basic.qos`/prefetch tiếp tục tính delivery này vào số message đang Unacked.
- Nếu callback hoàn tất thành công, ACK đúng **một lần** sau commit.

**Không được nhầm:** Retry là khái niệm của **application policy**; RabbitMQ chỉ biết delivery đang outstanding. Broker không quan sát được rằng app đã gọi API ba lần, trừ khi ứng dụng tự ghi logs/metrics hoặc phát event khác.

## 3. Bốn cơ chế dễ bị gọi chung là “retry”

| Cơ chế | Message có rời consumer hiện tại không? | Delivery tag | Prefetch credit | Chi phí / rủi ro |
| --- | --- | --- | --- | --- |
| **Local retry trong callback** | **Không**, đến khi xử lý xong hoặc reject | Giữ nguyên trong các lần thử | **Giữ** suốt quá trình retry | Block listener, tích lũy latency |
| **`basic.nack(tag,false,true)`** | **Có**: trả về queue để broker có thể giao lại | Delivery mới có tag theo channel nhận | Trả credit sau khi broker xử lý NACK | Requeue loop nhanh, mất thứ tự, có thể đổi consumer |
| **Delayed retry qua DLX/TTL hoặc scheduler** | **Có**: event rời đường xử lý chính trong một khoảng | Delivery mới khi quay lại | Không chiếm credit queue chính trong thời gian delay | Cần topology, TTL/routing, durability |
| **Republish copy + ACK original** | **Có**: tạo một publish mới | Delivery mới khi nhận bản copy | Trả credit sau ACK bản gốc | Cần confirms/returns và xử lý duplicate/mất dữ liệu |

### 3.1. Vì sao `basic.nack(requeue=true)` không phải local retry?

```java
channel.basicNack(
        deliveryTag,
        false, // không NACK nhiều deliveries cùng lúc
        true); // yêu cầu RabbitMQ requeue
```

Lời gọi trên **kết thúc lần giao hiện tại ở góc độ broker**, khiến message có thể được giao lại cho consumer khác hoặc chính consumer trước đó. Nó không có nghĩa “hãy gọi lại hàm Java này ngay mà giữ nguyên tag”.

RabbitMQ cảnh báo rằng message requeued có thể được deliver lại **ngay lập tức**. Nếu mọi consumer đều thấy dependency đang hỏng và cùng NACK/requeue liên tục, hệ thống tạo **requeue/redelivery loop** gây tốn CPU và bandwidth.

### 3.2. Local retry không đồng nghĩa bảo đảm at-least-once end-to-end

Ứng dụng có thể retry thành công rồi ACK, nhưng nếu:

- Publisher chưa bao giờ đưa event vào queue do sai binding.
- Consumer ACK trước khi database commit.
- Consumer retry lại một payment API với key mới và tạo hai khoản thu.
- DLX không cấu hình nên message bị discard khi hết lượt.

thì hệ thống vẫn có thể thiếu hoặc trùng **kết quả nghiệp vụ**.

Bảo đảm tin cậy cần kết hợp **publisher confirms, mandatory returns, durable topology/persistent messages, consumer acknowledgements, outbox và idempotency** phù hợp.

## 4. Timeline: retry một delivery và tác động lên queue

### 4.1. Trạng thái Ready/Unacked

```text
Ban đầu:
  queue Ready=10, Unacked=0
  1 consumer, prefetch=1

Broker deliver m1:
  Ready=9, Unacked=1

Consumer chạy attempt #1 (500 ms): lỗi
  Ready=9, Unacked=1

Consumer chạy attempt #2 (500 ms): lỗi
  Ready=9, Unacked=1

Consumer chạy attempt #3 (500 ms): thành công
  Ready=9, Unacked=1

Consumer ACK m1:
  Ready=9, Unacked=0
  Broker có thể deliver tiếp m2
```

**Điểm chính:** Suốt thời gian retry, m1 vẫn là **một** delivery Unacked, còn m2..m10 vẫn có thể là Ready. Nếu listener chỉ có một slot xử lý, **một message lỗi có thể chiếm nguyên consumer trong nhiều giây**.

### 4.2. Với prefetch lớn hơn một

```text
prefetch=8, 1 listener xử lý inline

Broker cấp m1..m8:
  Unacked=8
  Ready còn m9..m10

Listener local-retry m1 trong 3 giây:
  m2..m8 đã được deliver nhưng có thể nằm trong client buffer.
  Nếu listener callback tuần tự, chúng chưa được xử lý.
  Consumer không có credit nhận m9/m10.

Khi m1 được ACK:
  Broker có thể cấp thêm m9
  nhưng điều này không làm m2..m8 đang chờ xử lý nhanh hơn.
```

Prefetch lớn có thể giúp workload xử lý nhanh bằng cách pipeline deliveries, nhưng với local retry dài nó cũng **tăng số message bị giữ ở client** và làm ứng dụng khác khó lấy việc từ queue.

### 4.3. Nhiều competing consumers

Với 4 consumers, mỗi consumer prefetch=1:

```mermaid
flowchart LR
    Q["billing.orders.q<br/>Ready backlog"] --> A["Consumer A<br/>m1 retry 3 lần"]
    Q --> B["Consumer B<br/>m2 OK"]
    Q --> C["Consumer C<br/>m3 OK"]
    Q --> D["Consumer D<br/>m4 retry"]
    B --> DB["Billing DB"]
    C --> DB
    A -->|"giữ Unacked"| W["Không cấp thêm cho A<br/>đến ACK/NACK"]
    D -->|"giữ Unacked"| W
```

Các consumer B/C vẫn có thể xử lý message khác. Tuy nhiên:

- Số worker thực sự sẵn sàng bị giảm khi nhiều consumer cùng retry.
- Completion order có thể khác enqueue order.
- Một service phụ thuộc chung đang hỏng có thể khiến **tất cả** consumer bị giữ ở retry, gây head-of-line và giảm **consumer capacity**.
- Thêm consumer vô hạn chỉ để che retry có thể làm API/DB đang lỗi bị tấn công nhiều hơn.

## 5. Mối liên hệ với consumer prefetch, concurrency và fairness

### 5.1. Prefetch là cửa sổ Unacked

RabbitMQ thường áp `basic.qos(n)` theo từng consumer với `global=false`:

```java
channel.basicQos(1);
channel.basicConsume(
        "billing.orders.q",
        false, // manual consumer acknowledgement
        deliverCallback,
        cancelCallback);
```

Với `prefetch=1`, một consumer chỉ giữ một delivery chưa ACK. Khi listener đang retry m1, nó không được broker cấp m2 dù hàng đợi còn backlog.

| Prefetch | Khi local retry một message | Điều cần quan sát |
| ---: | --- | --- |
| 1 | Chỉ một delivery chiếm consumer; ít hoarding | Throughput, độ trễ dispatch sau ACK |
| 2–8 | Vẫn có một số deliveries đã vào client | Unacked per consumer, client buffer |
| 10–100 | Dễ giữ nhiều deliveries khi một callback chậm | Heap, P99 business latency, fairness |
| 0 | QoS **không giới hạn** count | Rủi ro dồn nhiều messages vào client |

Prefetch **không** giới hạn số lần retry của một delivery. Nó cũng **không** bằng số DB transactions hay số business threads. Nếu callback tạo task bất đồng bộ trong executor có hàng đợi vô hạn, cần giới hạn bổ sung tại ứng dụng.

### 5.2. Consumer capacity không phải “consumer đang rảnh”

RabbitMQ hiển thị **consumer capacity** (tên trước đây: consumer utilisation), phản ánh tỷ lệ thời gian queue có thể deliver tới consumer ngay.

Local retry dài có thể làm consumer thiếu credit, khiến consumer capacity thấp và Ready tăng. Nhưng:

- Capacity thấp có thể do CPU/DB quá tải, ít consumers, prefetch thấp hoặc retry.
- Capacity cao không chứng minh consumer hoàn thành **nghiệp vụ** nhanh.
- Queue Ready=0 không chứng minh không còn việc, vì message có thể Unacked hoặc ở retry/DLQ.

Đo cùng **ACK rate, Ready/Unacked, local retry rate, processing p95/p99, downstream wait time**.

### 5.3. Không dùng `basic.get` để suy ra prefetch

`basic.get` là synchronous polling. RabbitMQ không áp dụng prefetch cho basic.get, kể cả manual ACK. Nếu muốn worker liên tục, hãy dùng `basic.consume` hoặc Spring `@RabbitListener` và điều tiết inflight đúng cách.

## 6. Chi phí: vì sao một vài retries có thể làm giảm throughput mạnh?

### 6.1. Mỗi lần thử kéo dài thời gian giữ worker

Nếu một message mất 200 ms mỗi lần gọi HTTP:

```text
Không retry:
  Worker occupancy ≈ 200 ms

Retry 3 attempts (không delay):
  200 ms + 200 ms + 200 ms = 600 ms

Retry 3 attempts + backoff 100 ms, 200 ms:
  200 + 100 + 200 + 200 + 200 = 900 ms
```

Trong ví dụ trên, **thời gian giữ callback tăng 4,5 lần**. Broker có thể không thấy các attempts phụ, nhưng worker thread vẫn bị chiếm. Nếu mọi consumer đang retry cùng lúc, throughput xử lý message mới giảm mạnh.

### 6.2. Mô hình xác suất đơn giản

Giả sử mỗi attempt thất bại tạm thời với xác suất `p`, các lần lỗi **độc lập** chỉ để minh họa. Giới hạn `N=3` attempts thì số attempts trung bình:

\[
E[A] = 1 + p + p^2.
\]

Ví dụ `p=0,25`:

\[
E[A] = 1+0,25+0,0625=1,3125.
\]

Nếu mỗi attempt mất trung bình 200 ms, chưa tính backoff:

\[
E[T_\text{busy}] \approx 1,3125 \times 0,2s = 0,2625s.
\]

Nếu cần xử lý `\lambda=60` messages/s, số worker slot trung bình ước tính bằng Little's Law:

\[
L \approx \lambda E[T] = 60 \times 0,2625 = 15,75.
\]

Trong mô hình lý tưởng cần **ít nhất khoảng 16 slots**, chưa tính overhead, p99, phân phối job, backoff hoặc downstream capacity.

**Cảnh báo về giả định:** Lỗi trong thực tế thường có tính tương quan: DB outage làm **mọi attempt** cùng thất bại. Khi ấy `p` của từng lần thử không độc lập và phép tính trên **đánh giá quá lạc quan** về xác suất phục hồi.

### 6.3. Số retries tăng có thể khuếch đại tải lên dependency

Giả sử 50 messages/s và mỗi message được gọi HTTP tối đa 3 lần trong lúc API đang lỗi:

```text
Incoming to RabbitMQ      : 50 messages/s
HTTP attempts if all fail : 50 × 3 = 150 calls/s
HTTP error budget         : ngày càng cạn
Queue backlog             : tăng nếu completion chậm
Consumer Unacked          : giữ lâu hơn
```

**Retry storm** xảy ra ngay cả khi ứng dụng **không hề NACK/requeue** cho broker. Do vậy in-process retry cũng cần **retry budget, circuit breaker, concurrency limits** và phân loại lỗi.

### 6.4. Tại sao không nên tối ưu chỉ số “retry success rate”?

Ví dụ một message có thể thành công ở attempt 5 nhưng chiếm worker 30 giây, khiến 100 message khác vượt SLA. Tỷ lệ “event eventually succeeded” có thể tốt, trong khi **p99 end-to-end và queue lag xấu**.

Cần đo **retry salvage rate** *và* **chi phí tài nguyên**, không chỉ số thành công sau retry.

## 7. Chọn lỗi nào được retry ngay trong tiến trình?

### 7.1. Không mọi exception đều là transient

| Loại lỗi | Ví dụ | Retry local? | Hành động thường phù hợp |
| --- | --- | --- | --- |
| **Transient ngắn** | DB connection reset hiếm gặp, HTTP 503 thoáng qua | **Có, giới hạn chặt** | 1–3 attempts, delay nhỏ, metrics |
| **Optimistic locking conflict** | Row version vừa được cập nhật | Có nếu đọc lại state và an toàn | Retry transaction độc lập, idempotent |
| **Rate limit/429** | API yêu cầu `Retry-After: 30s` | **Không giữ listener 30s** | Delayed retry/circuit breaker |
| **Outage kéo dài** | DB mất kết nối vài phút | **Không**, local retry làm nghẽn | Pause/cancel consumers hoặc delayed retry |
| **Permanent validation** | JSON sai schema, thiếu required field | **Không** | Reject không requeue → DLQ/parking |
| **Authorization/configuration** | Token sai, RabbitMQ `ACCESS_REFUSED` | Không retry nóng | Sửa config/secret/ACL |
| **Entity not found do event đến sớm** | Event phụ thuộc chưa có | Không retry vô hạn | Durable inbox, retry có deadline |
| **Unknown outcome** | HTTP timeout sau khi server có thể đã commit | Chỉ nếu có idempotency key | Đối soát hoặc retry cùng key |
| **Insufficient storage/quorum** | Broker không khả dụng | Consumer local retry không sửa broker | Phục hồi hạ tầng, outbox/recovery |

### 7.2. Phân biệt “lỗi kết nối” và “nghiệp vụ chắc chắn chưa làm”

Timeout không nhất thiết nghĩa là side effect chưa diễn ra:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Payment API
    participant DB as Payment DB
    C->>A: Capture(paymentId=PAY-1)
    A->>DB: COMMIT capture
    DB-->>A: OK
    A--xC: response thất lạc
    Note over C: Client thấy timeout,<br/>không biết đã capture chưa
    C->>A: Retry với CÙNG idempotency key
    A-->>C: Trả kết quả capture cũ
```

Nếu retry payment với **idempotency key khác**, bạn có thể thu tiền hai lần. Hệ thống phải có stable `eventId`, operation key hoặc bước reconcile trạng thái transaction.

### 7.3. Phân loại exception trước, đừng bắt mọi thứ rồi retry

```java
// ANTI-PATTERN: mọi lỗi đều được retry, kể cả lỗi logic.
for (int i = 0; i < 10; i++) {
    try {
        process(message);
        break;
    } catch (Exception ignored) {
        Thread.sleep(1_000);
    }
}
```

Đoạn code còn không biết attempt cuối đã thành công hay chưa; nếu sau vòng lặp vẫn ACK, message lỗi có thể bị loại khỏi queue. Thay bằng **retry policy rõ ràng** và một nhánh kết thúc duy nhất cho success/failure.

## 8. Retry policy: giới hạn attempts, duration, delay và concurrency

Một policy cần quy định:

```yaml
# Pseudo-configuration cho ứng dụng, không phải RabbitMQ keys.
consumerLocalRetry:
  maxAttempts: 3            # Gồm cả lần đầu tiên
  maxElapsedMs: 1500        # Tổng thời gian local retry
  initialBackoffMs: 100     # Nếu cho phép delay ngắn
  maxBackoffMs: 300
  retryableErrors:
    - BriefDbConnectionError
    - ShortHttp503Error
  nonRetryableErrors:
    - ValidationError
    - PermissionDenied
  concurrentRetryBudget: 4 # Trên instance, cần hạn mức cluster nếu cần
  exhaustedAction: DEAD_LETTER_OR_DELAYED_RETRY
```

Đây là **ví dụ app config**. RabbitMQ broker không tự đọc các khóa này. Đội phát triển phải implement/instrument chúng trong code hoặc cấu hình Spring Retry phù hợp.

### 8.1. Retry “ngay” có nên sleep?

**Immediate retry** nghiêm ngặt là gọi lại ngay không delay. Hợp lý cho lỗi rất ngắn/không phụ thuộc thời gian, ví dụ optimistic lock với state refresh. Nhưng khi API 503 do overload, retry tức thì có thể làm dependency yếu hơn.

Hai lựa chọn:

- **0 delay, số lần rất ít:** chỉ khi lỗi thực sự có thể phục hồi ngay và tài nguyên không bị quá tải.
- **Backoff ngắn, có jitter:** phù hợp transient I/O, nhưng đang giữ consumer thread/Unacked, nên tổng budget phải nhỏ.

Nếu cần chờ **vài giây đến vài phút**, hãy cân nhắc **delayed retry ngoài callback** để giải phóng consumer credit, thay vì sleep lâu trong listener.

### 8.2. Giới hạn tổng thời gian là bắt buộc

```text
business timeout per attempt = 300 ms
maxAttempts                  = 3
backoff 100 ms + 200 ms
tổng worst-case gần         = 3×300 + 100 + 200 = 1200 ms
maxElapsed policy           = 1500 ms
```

**Chỉ maxAttempts không đủ:** một attempt có thể treo vô hạn. Mỗi DB/HTTP call phải có timeout phù hợp, và callback phải có **total elapsed/deadline guard**.

### 8.3. Exponential backoff với jitter

Một công thức minh họa:

\[
d_k=\min(d_{\max},d_0\cdot 2^{k-1}).
\]

Có thể lấy delay ngẫu nhiên trong khoảng, ví dụ:

```text
initial base=100 ms, cap=400 ms

Sau thất bại attempt 1: base 100ms, jitter 50..100ms
Sau thất bại attempt 2: base 200ms, jitter 100..200ms
Sau thất bại attempt 3:  KHÔNG sleep — đã hết attempts
```

Jitter giúp nhiều consumers không retry đồng bộ đúng một thời điểm. Tuy nhiên, **đừng sleep quá lâu trong callback**; khi delay lớn, chuyển sang delayed retry.

## 9. Java lab: local retry giới hạn và ACK/NACK đúng lúc

Bài lab dùng RabbitMQ ở `localhost:5672` và **tạo queue tạm**, không đụng topology production. Để học được cả đường thành công lẫn lỗi hết lượt, queue chính có một **dead-letter route** tới queue lỗi tạm.

### 9.1. Mục tiêu và điều kiện

Luồng thử:

- Event `OK-1`: thành công ngay attempt #1 → ACK.
- Event `TRANSIENT-2`: lỗi trong hai attempt đầu, thành công ở attempt #3 → **chỉ ACK một lần**.
- Event `INVALID-3`: lỗi permanent → **không retry**, NACK `requeue=false` → DLQ.
- Prefetch của consumer là **1**, giúp thấy callback retry giữ credit.

Java 17+, Maven:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Version là ví dụ tương thích API; dự án thật phải chọn bản client phù hợp và được phê duyệt.

### 9.2. Source code đầy đủ

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class LocalRetryConsumerLab {
    private static final int MAX_ATTEMPTS = 3;

    static class TransientFailure extends Exception {
        TransientFailure(String message) { super(message); }
    }

    static class PermanentFailure extends Exception {
        PermanentFailure(String message) { super(message); }
    }

    // Chỉ là mô phỏng lỗi, KHÔNG có database.
    static void simulatedBusiness(String event, int attempt)
            throws TransientFailure, PermanentFailure {

        if (event.startsWith("INVALID")) {
            throw new PermanentFailure("Invalid schema");
        }

        if (event.startsWith("TRANSIENT") && attempt < 3) {
            throw new TransientFailure("Short database outage");
        }

        System.out.println(
                "Business OK event=" + event
                + " at local attempt=" + attempt);
    }

    static void processOneDelivery(
            Channel consumer, long deliveryTag,
            String event, CountDownLatch settled) throws Exception {

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                simulatedBusiness(event, attempt);

                // Đúng một ACK, sau khi business thành công.
                consumer.basicAck(deliveryTag, false);
                System.out.println("ACK " + event
                        + " after attempts=" + attempt);
                settled.countDown();
                return;

            } catch (PermanentFailure permanent) {
                System.err.println("PERMANENT " + event);

                // Reject không requeue: DLX đã được cấu hình.
                consumer.basicNack(deliveryTag, false, false);
                settled.countDown();
                return;

            } catch (TransientFailure temporary) {
                if (attempt == MAX_ATTEMPTS) {
                    System.err.println("EXHAUSTED " + event);
                    consumer.basicNack(deliveryTag, false, false);
                    settled.countDown();
                    return;
                }

                // Bounded, short delay; chỉ để thấy callback
                // vẫn giữ delivery trong những lần retry.
                long backoffMs = attempt * 100L;
                System.out.println("RETRY_LOCAL " + event
                        + " nextAttempt=" + (attempt + 1)
                        + " backoffMs=" + backoffMs);

                try {
                    Thread.sleep(backoffMs);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();

                    // Trong lab: yêu cầu requeue để instance mới
                    // xử lý sau shutdown. Không retry nóng vô hạn.
                    consumer.basicNack(deliveryTag, false, true);
                    return;
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection =
                     factory.newConnection("local-retry-lab");
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            // Tạo DLQ server-named độc quyền connection lab.
            String deadQueue = publisher.queueDeclare(
                    "", false, true, false, null).getQueue();

            // Default exchange "" tự route theo tên queue.
            // Khi reject, message đi đến deadQueue.
            Map<String, Object> mainArgs = Map.of(
                    "x-dead-letter-exchange", "",
                    "x-dead-letter-routing-key", deadQueue);

            String mainQueue = publisher.queueDeclare(
                    "", false, true, false, mainArgs).getQueue();

            publisher.confirmSelect();

            String[] events = {
                    "OK-1", "TRANSIENT-2", "INVALID-3"
            };
            for (String event : events) {
                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(event)
                                .contentType("text/plain")
                                .build();

                publisher.basicPublish(
                        "", mainQueue, true,
                        properties,
                        event.getBytes(StandardCharsets.UTF_8));
            }
            publisher.waitForConfirmsOrDie(10_000);

            consumer.basicQos(1);
            CountDownLatch settled =
                    new CountDownLatch(events.length);

            String tag = consumer.basicConsume(
                    mainQueue,
                    false, // manual ACK
                    (consumerTag, delivery) -> {
                        String event = new String(
                                delivery.getBody(),
                                StandardCharsets.UTF_8);

                        System.out.println(
                                "DELIVERY tag="
                                + delivery.getEnvelope().getDeliveryTag()
                                + " redelivered="
                                + delivery.getEnvelope().isRedeliver()
                                + " event=" + event);

                        // Callback không trả về trước local retry.
                        try {
                            processOneDelivery(
                                    consumer,
                                    delivery.getEnvelope().getDeliveryTag(),
                                    event,
                                    settled);
                        } catch (Exception unhandled) {
                            System.err.println(
                                    "Unexpected callback error: "
                                    + unhandled);
                            // Trong production cần error policy và
                            // supervision; không ACK khi chưa xử lý.
                        }
                    },
                    cancelled -> System.out.println(
                            "Consumer cancelled: " + cancelled));

            if (!settled.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Not all deliveries settled within lab timeout");
            }

            consumer.basicCancel(tag);

            // DLX không nhất thiết xử lý đúng đồng thời với latch:
            // poll bounded để quan sát message đã dead-letter.
            GetResponse failed = null;
            for (int i = 0; i < 20; i++) {
                failed = publisher.basicGet(deadQueue, true);
                if (failed != null) break;
                Thread.sleep(100);
            }

            if (failed == null) {
                throw new IllegalStateException(
                        "Expected INVALID-3 in DLQ");
            }

            System.out.println(
                    "DLQ contains: "
                    + new String(failed.getBody(),
                            StandardCharsets.UTF_8));

            // Queue lab exclusive sẽ được xóa khi connection đóng.
        }
    }
}
```

### 9.3. Kết quả kỳ vọng

```text
DELIVERY tag=1 redelivered=false event=OK-1
Business OK event=OK-1 at local attempt=1
ACK OK-1 after attempts=1

DELIVERY tag=2 redelivered=false event=TRANSIENT-2
RETRY_LOCAL TRANSIENT-2 nextAttempt=2 backoffMs=100
RETRY_LOCAL TRANSIENT-2 nextAttempt=3 backoffMs=200
Business OK event=TRANSIENT-2 at local attempt=3
ACK TRANSIENT-2 after attempts=3

DELIVERY tag=3 redelivered=false event=INVALID-3
PERMANENT INVALID-3
DLQ contains: INVALID-3
```

Đây là **kết quả dự kiến**, không phải output đã chạy trong môi trường của bạn. Thứ tự logs phụ thuộc dispatch/scheduling, nhưng trong lab prefetch=1 và một consumer xử lý inline thì trình tự này là hành vi mong đợi.

### 9.4. Những điều lab chứng minh

- `TRANSIENT-2` được gọi ba lần nhưng chỉ có **một delivery tag** và **một ACK**.
- Không có broker redelivery giữa các attempts nên `redelivered` không tự đổi thành true.
- Trong lúc sleep 100/200 ms, message vẫn giữ **Unacked**, consumer chưa có credit nhận event tiếp theo.
- `INVALID-3` đi theo đường DLX, không bị hot requeue.
- Source queue/ DLQ là **non-durable exclusive lab queues**; chương trình không chứng minh durability khi broker crash.
- Logic nghiệp vụ trong demo chỉ in log, không phải transaction. Với dữ liệu thật phải **commit trước ACK và idempotent theo eventId**.

### 9.5. Các giới hạn cần sửa trước production

Đây là **demo giáo dục**, không phải hệ thống thanh toán:

1. Broker topology/DLX production phải do provisioner/IaC tạo và quyền được giới hạn.
2. Lỗi bất ngờ trong callback cần error handler/monitoring; không để delivery Unacked vô hạn.
3. Cần bounded per-call timeout và total retry deadline.
4. Nếu HTTP operation có unknown outcome, phải dùng idempotency key/reconciliation.
5. Khi graceful shutdown cần cancel consumer, drain các tasks, đóng channel và có quy tắc requeue.
6. Khi dead-letter message nghiệp vụ quan trọng, cần DLQ durable, chính sách retention và quyền sở hữu xử lý.
7. Với quorum queue, dead-lettering có ngữ nghĩa/độ bền cần kiểm chứng theo queue type và RabbitMQ version.
8. Producer phải xử lý mandatory returns nếu route không có đích; demo route vào queue vừa khai báo.

## 10. Ba trạng thái cuối của một local retry

Một delivery được xử lý xong không phải chỉ có “success/fail”:

| Kết quả nghiệp vụ | Tín hiệu consumer | Hệ quả và điều kiện |
| --- | --- | --- |
| **Thành công, commit** | `basicAck(tag,false)` | Broker loại delivery khỏi queue; chỉ ACK sau commit |
| **Permanent failure** | `basicNack(tag,false,false)` hoặc `basicReject(tag,false)` | Dead-letter nếu có DLX route phù hợp; nếu không có thể discard |
| **Exhausted local retries** | Tùy hợp đồng: NACK không requeue, delayed retry, durable inbox | Không retry nóng mãi; phải có nơi xử lý tiếp |
| **Client interrupted/shutdown** | Draining/NACK hoặc channel close có kiểm soát | Unacked có thể redeliver; cần idempotency |
| **Unknown outcome** | Không ACK trước khi làm rõ; có thể recover qua state | Phải đối soát, chống trùng side effects |
| **ACK I/O thất bại** | Không thể kết luận broker đã nhận ACK | Delivery có thể được giao lại; handler phải idempotent |

### 10.1. Tại sao ACK/NACK phải ở đúng channel?

Delivery tag chỉ có phạm vi **channel đã nhận**. Không gọi `basicAck` trên publisher channel hoặc một channel mới sau reconnect; RabbitMQ có thể đóng channel với lỗi `PRECONDITION_FAILED - unknown delivery tag`.

Nếu local retry chạy trong worker thread khác, ACK/NACK phải dùng đúng consumer channel; với nhiều tác vụ hoàn tất không theo thứ tự, dùng `multiple=false` để tránh ACK nhầm delivery chưa commit.

### 10.2. Khi hết retry, DLX không tự xuất hiện

```java
channel.basicNack(tag, false, false);
```

Hành vi này chỉ đưa message vào DLX nếu queue đã cấu hình dead-letter exchange. Nếu DLX không tồn tại, không có binding tới queue đích hoặc queue đích không chấp nhận, message có thể bị mất. Kiểm thử DLQ thực tế là bắt buộc.

### 10.3. Đừng nuốt exception rồi ACK

```java
// ANTI-PATTERN: log rồi luôn ACK dù nghiệp vụ lỗi.
try {
    processBusiness(event);
} catch (Exception e) {
    logger.warn("failed", e);
}
channel.basicAck(tag, false);
```

Nếu `processBusiness` rollback, message vẫn bị xác nhận là đã xử lý. Correctness quan trọng hơn việc giảm Unacked trên dashboard.

## 11. Retry loop: một số anti-pattern điển hình

### 11.1. Retry vô hạn trong callback

```java
// SAI: không có attempt cap, deadline hoặc circuit breaker.
while (true) {
    try {
        callExternalApi(event);
        break;
    } catch (Exception e) {
        Thread.sleep(5_000);
    }
}
```

Hậu quả:

- Một delivery có thể chiếm consumer mãi.
- `Unacked` duy trì lâu, queue Ready tăng.
- Quorum consumer acknowledgement timeout có thể được kích hoạt.
- Không có error budget/alert khi dependency ngừng hoạt động.
- Nếu shutdown, thread đang ngủ có thể làm việc drain khó hơn.

### 11.2. Retry và ACK ở mỗi attempt

```java
// SAI: ACK đầu tiên là kết thúc delivery.
try {
    channel.basicAck(tag, false);
    processBusiness(event);
} catch (Exception e) {
    processBusiness(event); // không còn bảo vệ broker redelivery
}
```

Phải để broker giữ delivery Unacked đến khi business đã hoàn tất hoặc đã lưu một bản durable khác theo contract.

### 11.3. Mỗi attempt mở một channel mới

```java
// SAI VỀ THIẾT KẾ: tốn tài nguyên và không thay
// thế retry một business operation trên delivery cũ.
for (int attempt = 0; attempt < 5; attempt++) {
    Channel newChannel = connection.createChannel();
    // ACK deliveryTag của channel cũ ở newChannel là sai.
}
```

Retry ứng dụng không đòi tạo channel/connection mới. Đóng/mở channel liên tục gây protocol overhead; hơn nữa delivery tag cũ không hợp lệ trên channel mới.

### 11.4. Dùng sleep dài để chờ dependency phục hồi

Nếu `Retry-After=60 seconds`, sleep trong listener 60 giây là lựa chọn rất đắt. Cần delayed retry hoặc circuit breaker giữ input trong queue theo mô hình không chiếm worker slot lâu.


## 12. Spring AMQP: local retry trong listener container

Với Spring Boot dùng `spring-boot-starter-amqp`, các listener thường chạy qua `SimpleMessageListenerContainer` (SMLC) hoặc `DirectMessageListenerContainer` (DMLC). Spring Retry có thể đặt một **advice interceptor** quanh mỗi lần thực thi listener.

### 12.1. Spring AUTO ACK không phải broker autoAck

Trước khi cấu hình retry, phải hiểu:

| Spring container acknowledge mode | Điều xảy ra |
| --- | --- |
| `AUTO` | Container ACK khi listener/advice hoàn thành thành công, và quyết định reject/requeue khi exception |
| `MANUAL` | Listener phải tự ACK/NACK bằng channel và delivery tag |
| `NONE` | Tương ứng broker auto acknowledgement; không giữ delivery tới lúc nghiệp vụ commit |

**Đối với local retry qua interceptor, Spring `AUTO` thường là lựa chọn đơn giản:** interceptor thực hiện nhiều attempts trước khi container quyết định ACK hay reject. Không dùng `NONE` cho công việc cần không mất message sau application crash.

### 12.2. Một Spring Retry advice có giới hạn rõ

Cấu hình minh họa cho Spring AMQP với Spring Retry:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingLocalRetryConfig {

    @Bean("billingLocalRetryFactory")
    public SimpleRabbitListenerContainerFactory
            billingLocalRetryFactory(ConnectionFactory cf) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(cf);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(1);

        // Cần provision DLX/DLQ trước khi bật reject(false).
        factory.setDefaultRequeueRejected(false);

        factory.setAdviceChain(
            RetryInterceptorBuilder.stateless()
                // maxAttempts gồm cả lần xử lý đầu tiên.
                .maxAttempts(3)
                // Local retry gần như ngay, có delay nhỏ.
                .backOffOptions(100L, 2.0, 200L)
                // Sau khi hết retries, báo reject không requeue.
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build()
        );

        return factory;
    }
}
```

Ý nghĩa thực tế:

- `maxAttempts(3)` = lần đầu + tối đa 2 lần thử lại.
- `backOffOptions(100,2.0,200)` tạo các khoảng chờ ngắn theo policy; thời gian này **chiếm listener**.
- Retry diễn ra **trong lần thực thi listener/advice**, không cần broker giao message lần nữa.
- `RejectAndDontRequeueRecoverer` đưa lỗi exhausted thành tín hiệu reject không requeue; broker dead-letter **nếu queue có DLX route đúng**.
- `setPrefetchCount(1)` giới hạn số delivery Unacked của mỗi consumer, không giới hạn tổng retries.
- Nếu một service có 5 pods, mỗi pod 2 consumers, có thể tồn tại khoảng 10 subscriptions; tổng số attempts đồng thời phải được capacity plan.

**Quan trọng:** Builder trên chưa chọn lọc exception. Nếu dùng retry policy mặc định, lỗi permanent như sai JSON cũng có thể bị thử lại đủ ba lần. **Production phải có exception classification**; phần tiếp theo mô tả cách thay policy.

### 12.3. Chỉ retry các exception transient

Có thể đưa một `RetryPolicy` vào interceptor. Ví dụ này sử dụng `org.springframework.retry.policy.SimpleRetryPolicy` có khả năng tìm **nested cause**, vì Spring listener có thể bọc lỗi nghiệp vụ trong exception của framework.

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.retry.policy.SimpleRetryPolicy;

import java.util.HashMap;
import java.util.Map;

// TransientBillingException là exception nghiệp vụ do ứng dụng định nghĩa.
Map<Class<? extends Throwable>, Boolean> retryables =
        new HashMap<>();
retryables.put(TransientBillingException.class, true);

SimpleRetryPolicy policy = new SimpleRetryPolicy(
        3,          // số attempts tối đa, gồm lần đầu
        retryables, // chỉ exception được phép
        true,       // traverseCauses khi lỗi bị Spring wrap
        false);     // các exception khác KHÔNG retry

var advice = RetryInterceptorBuilder.stateless()
        .retryPolicy(policy)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();

// Đặt advice vào factory.setAdviceChain(advice).
// Ví dụ này không thêm backoff để minh họa immediate retry.
```

Đoạn trên là **mảnh cấu hình**: cần cung cấp class `TransientBillingException` và bean/container thực tế. API retry có thể khác theo Spring AMQP/Spring Retry version; kiểm tra dependency/compilation trong dự án trước khi chạy.

Khi đặt policy:

- `TransientBillingException` → thử lại trong callback tối đa ba lần.
- `ValidationException` hoặc lỗi khác không thuộc retryables → kết thúc đường retry, chuyển recoverer.
- Không vô tình retry `OutOfMemoryError`, lỗi schema, quyền truy cập hoặc bug code.
- Với lỗi có nhiều tầng wrapper, phải test case cụ thể để xác nhận classification đúng; đừng giả định `traverseCauses=true` áp dụng được mọi exception chain của ứng dụng.

Nếu muốn **backoff kèm policy tùy biến**, tạo `RetryTemplate`/`BackOffPolicy` phù hợp, rồi cấu hình interceptor theo API phiên bản đã kiểm tra; không nối bừa các tùy chọn builder xung đột lẫn nhau.

### 12.4. Listener thật phải throw khi chưa commit

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingLocalRetryListener {

    private final BillingService billingService;

    public BillingLocalRetryListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(
        queues = "billing.orders.q",
        containerFactory = "billingLocalRetryFactory")
    public void onOrderCreated(String json) {

        // Service phải:
        // - validate và parse eventId
        // - xử lý transaction độc lập cho mỗi attempt
        // - dùng unique eventId/idempotency
        // - chỉ return khi DB commit thành công
        billingService.processAndCommitIdempotently(json);

        // Không viết while/retry ở đây nữa nếu interceptor
        // đã làm local retry.
    }
}
```

`BillingService` là interface/service do ứng dụng triển khai với database thật; ví dụ không giả tạo việc commit chỉ bằng `System.out.println`.

**Điểm dễ lỗi:** Nếu service bắt exception rồi chỉ log và return, Spring Retry xem attempt thành công, container sẽ ACK dù transaction không commit. Nếu service dùng `@Transactional`, đặt transaction boundary đúng để **mỗi attempt có transaction mới**, tránh dùng một transaction đã rollback-only cho tất cả retries.

### 12.5. Vì sao không nên tùy tiện dùng `@Retryable` và container advice cùng lúc?

Nếu cả service method `@Retryable` và listener container retry advice đều được bật:

```text
Container retry maxAttempts = 3
Service @Retryable maxAttempts = 3

Tình huống xấu nhất:
    3 × 3 = 9 business attempts cho cùng một delivery
```

Thêm cả HTTP client auto-retry 3 lần nữa có thể thành **27 HTTP calls** từ một message.

Phải có **một nơi sở hữu retry policy** hoặc chia rõ ngân sách theo tầng và instrument tổng số calls.

## 13. Spring stateless vs stateful retry: tác động khác nhau lên consumer

### 13.1. Stateless retry

**Stateless retry** thông thường thử lại operation trong cùng listener execution. Nó phù hợp khi:

- Không có outer transaction bắt buộc rollback toàn bộ.
- Mỗi lần thử có thể bắt đầu một transaction mới.
- Retry ngắn và giới hạn.
- Chỉ muốn giữ một delivery và ACK sau attempt thành công.

Ưu điểm: dễ hiểu, không cần map trạng thái retry xuyên các broker redeliveries.

Nhược điểm: giữ listener thread và prefetch credit, không phù hợp backoff dài.

### 13.2. Stateful retry

Spring AMQP cũng hỗ trợ **stateful retry**. Lựa chọn này phù hợp khi transaction/rollback cần được truyền ngược về container để broker có thể redeliver hoặc khi retry state cần gắn với identity của message qua các lần delivery.

Các điểm cần biết:

- Thường cần **`messageId` ổn định** hoặc một `MessageKeyGenerator` để framework nhận diện lại cùng message.
- Có thể phát sinh **broker redelivery** giữa các lần thử do transaction rollback/exception, nên delivery tag và `redelivered` có thể thay đổi.
- Retry state/counters và tương tác với quorum delivery limit/requeue phải được kiểm thử theo phiên bản.
- Không phải là cách “biến local retry thành không giữ consumer” một cách tự động mà không quan tâm throughput và lỗi.

### 13.3. Không nhầm các loại “attempt count”

| Trường | Ai quản lý? | Đếm cái gì? |
| --- | --- | --- |
| `localAttempt` | Java/Spring Retry | Số lần gọi logic trong process |
| `deliveryTag` | RabbitMQ channel | ID delivery trên channel, **không phải số lần retry** |
| `redelivered` | Broker | Boolean delivery này đã có thể được giao trước |
| `x-death` | RabbitMQ dead-lettering | Metadata về các lần dead-letter theo nguyên nhân/queue |
| `x-delivery-count` / `x-acquired-count` | Quorum queue theo version | Thông tin về thất bại/acquisition theo quy tắc queue |
| `businessAttemptId` | Ứng dụng | ID cho mỗi lần thử side effect ngoài |
| `eventId` | Nguồn nghiệp vụ | Stable ID của một sự kiện xuyên retries |

**Không dùng `x-death` để đếm local attempts:** local retry không đi qua dead-letter exchange giữa các lần thử. Tương tự, `redelivered=false` **không chứng minh lần gọi này là attempt #1 ở ứng dụng**.

## 14. Quorum queue, acknowledgement timeout và delivery-limit

### 14.1. Timeout của một delivery được tính xuyên local attempts

Khi consumer local retry, message không được ACK/NACK giữa các attempts. Broker vì vậy nhìn thấy một delivery Unacked giữ lâu.

**Theo RabbitMQ 4.3+**, cơ chế **consumer delivery acknowledgement timeout** áp dụng cho **quorum queue**. Khi vượt timeout:

- Với AMQP 0-9-1 và client hỗ trợ consumer cancel notification, broker có thể **cancel consumer** bị timeout.
- Nếu client không hỗ trợ cơ chế thông báo đó, broker có thể **đóng channel với `PRECONDITION_FAILED`**.
- Message chưa ACK được trả lại để redeliver theo semantics queue.
- Default timeout là khoảng **30 phút**, có thể cấu hình theo node, queue hoặc consumer theo tài liệu và phiên bản.

**RabbitMQ 4.2 trở về trước** có hành vi ack timeout khác (có phiên bản áp dụng rộng ở cấp channel). Không mang giả định “chỉ quorum và cancel một consumer” áp dụng cho mọi broker đã deploy.

### 14.2. Ví dụ local retry vượt timeout

```mermaid
sequenceDiagram
    participant Q as Quorum queue 4.3+
    participant C as Consumer A
    participant D as Slow API
    participant B as Consumer B
    Q-->>C: Deliver eventId=E1
    C->>D: Attempt #1 (chờ lâu)
    C->>D: Attempt #2 (chờ lâu)
    Note over Q,C: ACK timeout hết hạn
    Q-->>C: Cancel consumer / close channel
    Q-->>B: Redeliver E1
    B->>D: Process E1
    Note over C,D: C có thể vẫn đang xử lý<br/>nếu không kiểm tra cancellation
```

Khi hai process cùng xử lý một event, **business idempotency, cancellation và fencing** rất quan trọng. Tăng timeout vô hạn không giải quyết API outage.

### 14.3. Quorum delivery limit **không** giới hạn số local retries

Một message bị Java code xử lý lại năm lần trong **cùng delivery** vẫn chỉ là một delivery ở broker. Vì thế quorum `delivery-limit` không tự cắt vòng lặp local retry.

Ngoài ra, từ **RabbitMQ 4.3**, quorum queue thay đổi cách đếm thất bại:

- `x-delivery-count` phản ánh các **failed deliveries** theo định nghĩa mới.
- `x-acquired-count` phản ánh số lần được consumer acquire, khác thất bại thật.
- Explicit AMQP 0-9-1 `basic.nack`/requeue không nhất thiết tăng `delivery-count` như các phiên bản trước.
- `basic.reject`, client crash và một số lỗi khác có quy tắc riêng.

**Kết luận:** Không dựa riêng vào broker delivery-limit để áp số attempts của một business operation. Ứng dụng phải tự có **maxAttempts, total deadline, retry budget và idempotency**, đồng thời kiểm tra quy tắc exact của RabbitMQ version đang chạy.

### 14.4. Khi local retry dài, nên chọn kiến trúc khác

Nếu một việc xử lý 45 phút hoặc phải chờ dependency trong 10 phút, cân nhắc:

1. Ghi một **durable inbox/job state** trong database theo `eventId`.
2. Consumer ACK sau khi inbox/job state đã commit an toàn.
3. Worker khác xử lý job dài với lease, heartbeat, checkpoints và idempotency.
4. Retry/backoff ở job scheduler, không giữ AMQP delivery Unacked trong hàng chục phút.
5. Khi xong, cập nhật business state và phát event kết quả qua outbox nếu cần.

Đó là mô hình đáng tin cậy hơn việc giữ callback ngủ chờ trong nhiều giờ.

## 15. Khi nào rời local retry để chuyển sang broker-level delayed retry?

### 15.1. Quy tắc chọn dựa trên thời gian và loại lỗi

| Câu hỏi | Nếu trả lời “có” | Hướng ưu tiên |
| --- | --- | --- |
| Lỗi thường hết trong vài mili giây? | Có | 1–2 local retries ngay, budget nhỏ |
| HTTP/API yêu cầu chờ 30–60 giây? | Có | Delayed retry, không ngủ trong callback |
| Lỗi xuất hiện ở mọi consumer cùng lúc? | Có | Circuit breaker, giảm/cancel intake, delayed retry |
| Message cần xử lý theo thứ tự per key? | Có | Durable inbox/ordered lane, tránh requeue phá thứ tự |
| Retry tạo side effect có thể trùng? | Có | Idempotency key và reconciliation trước khi retry |
| Nghiệp vụ có deadline cứng? | Có | Deadline-aware scheduling, DLQ/compensation |
| Quorum consumer timeout có nguy cơ? | Có | Giới hạn local elapsed, chuyển công việc ra scheduler |
| Message payload rất lớn và prefetch nhiều? | Có | Hạn chế inflight, không giữ trong client quá lâu |

### 15.2. Một mô hình hybrid thực tế

```mermaid
flowchart TD
    Q["billing.orders.q"] --> C["Billing Consumer"]
    C --> A{"Lần đầu thành công?"}
    A -->|"Có"| ACK["COMMIT + ACK"]
    A -->|"Transient ngắn"| LOCAL["Local retry tối đa 2 lần<br/>trong 1s"]
    LOCAL --> B{"Thành công?"}
    B -->|"Có"| ACK
    B -->|"Vẫn lỗi"| DELAY["Đưa vào delayed retry<br/>an toàn, có giới hạn"]
    A -->|"Permanent"| DLQ["Reject → DLX/DLQ"]
    DELAY --> R["Retry queue / scheduler"]
    R --> Q
```

**Lưu ý:** Đưa message sang delayed retry bằng cách nào cần thiết kế an toàn. Nếu ứng dụng republish một copy rồi ACK original:

1. Gắn stable `eventId` và `attempt metadata`.
2. Publish tới retry exchange với publisher confirms và xử lý mandatory returns khi cần.
3. Chỉ ACK original sau khi đã biết copy được nhận theo hợp đồng.
4. Chấp nhận **duplicate** nếu broker nhận copy nhưng confirm thất lạc.
5. Consumer xử lý idempotent; giữ retry count/TTL chính xác.

Nếu dùng `basicNack(requeue=false)` để dead-letter tới delay queue theo policy, không có “độ trễ” nếu chưa cấu hình topology và TTL. Quorum **at-least-once dead-lettering** có những điều kiện cấu hình riêng nếu yêu cầu bảo vệ mạnh trong lúc broker chuyển message.

### 15.3. Đừng retry mọi message vào cùng queue nóng

Một retry queue giữ đúng delay, giới hạn lần thử và DLQ có thể giảm tải so với hot requeue. Nhưng phải tránh:

- TTL áp trên một queue làm các messages có delay khác nhau chịu **head-of-line blocking**.
- Không có binding từ retry queue quay lại main exchange/queue.
- Dùng routing key sai khiến event biến mất.
- Retry count vô hạn hoặc reset khi republish.
- Không có alerts trên DLQ và oldest age.

Với SLA nghiêm ngặt, dùng nhiều delay tiers, scheduler bền vững hoặc một plugin/chức năng delay **được kiểm tra availability và vận hành**, không giả định mọi RabbitMQ có sẵn tính năng lập lịch tùy ý.

## 16. Idempotency và transaction boundary: retry không được nhân đôi side effect

### 16.1. Idempotency là bắt buộc khi kết quả không chắc chắn

Một consumer có thể:

1. Tạo hóa đơn thành công trong DB.
2. Mất kết nối trước consumer ACK.
3. RabbitMQ redeliver event.
4. Local retry lại vì API timeout.
5. Nếu không dedupe, tạo hóa đơn thứ hai.

Cần stable `eventId` hoặc `businessOperationId`. Với Billing, DB có thể có:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      VARCHAR(120) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Trong **cùng transaction** với việc ghi invoice:

```text
BEGIN

Nếu processed_events đã có (Billing, eventId):
    COMMIT no-op
    consumer ACK

Nếu chưa:
    Validate event
    Tạo invoice với unique orderId/business key
    Ghi processed_events(Billing, eventId)
    COMMIT

Sau COMMIT:
    consumer ACK
```

Nếu insert `processed_events` thất bại do concurrent duplicate, phải phân loại đúng duplicate và kiểm tra kết quả hiện có; không ACK tùy tiện khi trạng thái business chưa rõ.

### 16.2. Không retry lại một transaction đã bị rollback-only

Ví dụ Spring:

```text
Listener (retry advice)
  → BillingService.processAndCommit(...)
      → @Transactional method bắt đầu một DB transaction
      → transient failure → rollback
  → retry advice gọi lại method
      → transaction MỚI
```

Đây là mẫu thường phù hợp với **stateless retry**. Nếu transaction được mở **bên ngoài** interceptor và đã đánh dấu rollback-only, các attempts còn lại có thể thất bại dù lỗi gốc đã hết; lúc ấy cần xét lại boundary hoặc stateful retry.

### 16.3. Khi retry external API

Đối với thao tác thanh toán/đăng ký/gửi email:

- Tái sử dụng idempotency key cho **cùng business operation**.
- Không đổi eventId chỉ để “làm cho request mới”.
- Khi response timeout, hỏi API về trạng thái nếu nó hỗ trợ reconciliation.
- Không gửi nhiều concurrent retries của cùng operation nếu không có fencing/unique constraint.
- Ghi business attempt count riêng với broker redelivery count.

## 17. Những ảnh hưởng khó thấy tới consumer pool và hệ thống

### 17.1. Head-of-line blocking và fairness

Một callback giữ m1 retry 20 giây có thể khiến m2..mN không được xử lý trên consumer đó. Nếu message rất không đồng đều (một số xử lý 10 ms, một số 5 giây), giảm prefetch hoặc tách queue theo workload giúp hạn chế số delivery bị giữ sau một task chậm.

Nếu cần thứ tự xử lý per orderId, việc “thêm 20 competing consumers” có thể làm event version 2 commit trước version 1. Khi đó nên partition theo business key và/hoặc kiểm tra `aggregateVersion` ở DB.

### 17.2. Listener callback bị block và executor bất đồng bộ

Một anti-pattern:

```java
// Không tự động tạo backpressure:
ExecutorService pool = Executors.newFixedThreadPool(8);

channel.basicConsume(
    "billing.orders.q",
    false,
    (tag, delivery) ->
        pool.submit(() -> retryBusinessForever(delivery.getBody())),
    tag -> {});
```

Ngoài việc không ACK/NACK, `newFixedThreadPool` có **unbounded pending queue**. Nếu prefetch hoặc số consumers cao, nhiều messages sẽ bị giữ trong JVM khi retry chậm. Thay bằng bounded executor/semaphore và chính sách xử lý consumer channel, ACK từng tag với `multiple=false` khi workers hoàn tất khác thứ tự.

### 17.3. Backpressure từ RabbitMQ không sửa được downstream outage

Broker disk/memory alarms có thể chặn publisher. Nhưng local retry tiêu tốn tài nguyên tại **consumer** và external API:

- Producer nên dùng outbox, publisher confirms và bounded in-flight.
- Consumer nên có retry concurrency quota và circuit breaker.
- Monitoring phải có Ready/Unacked và business completion lag.
- Khi external API lỗi kéo dài, **giảm intake** hoặc dời công việc vào delayed retry để tránh dồn kết nối.

### 17.4. Channel recovery không phát lại local function

Khi connection/channel mất giữa local attempts:

- Delivery có thể được RabbitMQ đưa lại queue để giao tiếp.
- Callback cũ có thể ngừng hoặc vẫn chờ một async operation, tùy app lifecycle.
- Java client automatic recovery **không tự chạy lại logic nghiệp vụ đang ở giữa callback** như một transaction.
- Việc nhận delivery mới thuộc consumer/subscription khác phải được xử lý bằng idempotent business handler.
- Không ACK tag của channel cũ trên channel đã recovery.

### 17.5. Graceful shutdown quan trọng hơn việc “drain nhanh”

Thứ tự mong muốn:

1. Ngừng nhận delivery mới: cancel subscription/stop listener container.
2. Ngừng lập kế hoạch retry mới.
3. Cho những business attempts còn chạy kết thúc trong **deadline hữu hạn**.
4. ACK những message đã commit; không ACK message chưa rõ.
5. Xử lý NACK/requeue theo policy cho công việc chưa bắt đầu/gián đoạn.
6. Đóng channel/connection và ghi metric in-flight còn lại.
7. Chấp nhận redelivery do race/shutdown; idempotency bảo vệ side effects.

`basicCancel` không tự động ACK hoặc requeue ngay mọi delivery đã giao; shutdown manager phải quản lý lifecycle/timeout.

## 18. Monitoring: đo local retry đúng cách

### 18.1. Những metric cần có

| Metric | Ý nghĩa | Cảnh báo cần xem |
| --- | --- | --- |
| `consumer_local_attempts_total` | Tổng business attempts | Tăng nhanh khi downstream lỗi |
| `consumer_local_retries_total` | Số lần gọi thêm sau attempt đầu | Retry amplification |
| `consumer_local_retry_exhausted_total` | Message hết ngân sách local retries | Cần delayed retry/DLQ |
| `consumer_local_salvaged_total` | Message thành công nhờ local retry | Hiệu quả salvage thật |
| `consumer_processing_p95_p99` | Thời gian giữ delivery tới commit/reject | Retry làm tail latency xấu |
| `consumer_local_backoff_seconds` | Thời gian ngủ/backoff trong listener | Thread occupancy vô ích |
| `consumer_processing_deadline_exceeded` | Vượt total local elapsed budget | Timeout policies không hiệu quả |
| `messages_ready` | Backlog chưa giao từ broker | Có thể tăng khi consumer bị block |
| `messages_unacknowledged` | Delivery đã giao nhưng chưa ACK | Cao lâu có thể do retry/slow handler |
| `consumer_capacity` | Queue có thể cấp delivery ngay không | Thấp do credit/worker saturation |
| `consumer_active_slots` | Business worker đang chạy | Có thực sự thiếu concurrency không |
| `client_executor_pending` | Work đang chờ ở JVM | Thiếu boundedness |
| `db_pool_wait_p99`, `http_5xx_rate` | Downstream health | Retry storm |
| `redelivery_rate` | Broker giao lại message | **Không** chứa local attempts |
| `dlq_depth`, `oldest_dlq_age` | Công việc không thể hoàn thành | Rủi ro mất SLA |
| `publisher_confirm_unknown` | Producer không rõ trạng thái publish | Outbox/retry cần xử lý |

Các tên chỉ số là **gợi ý đặt tại ứng dụng**, không mặc định có sẵn trong mọi RabbitMQ exporter.

### 18.2. Phân biệt “retry saved message” với “retry thành công tốt cho hệ thống”

Có thể đo:

\[
\text{Local salvage rate}
=\frac{\text{Messages succeed after >=2 attempts}}
{\text{Messages that had a local retry}}.
\]

Nhưng một local retry salvage 99% có thể vẫn **không đáng** nếu chi phí occupancy làm p99 end-to-end tăng mạnh. Đặt SLO cả:

- Business completion rate, error rate.
- Consumer latency và queue wait p95/p99.
- Tổng số attempts trên một event và trên toàn hệ thống.
- Downstream 429/503 và timeout.
- DLQ count, duplicates và deadline misses.

### 18.3. Log theo event ID, không log full payload

```text
eventId=evt-order-1001
consumerTag=billing-2
deliveryTag=42
redelivered=false
localAttempt=2
maxAttempts=3
errorClass=TRANSIENT_DB
nextBackoffMs=100
elapsedMs=420
queue=billing.orders.q
outcome=RETRY_LOCAL
```

Event ID giúp correlate toàn bộ attempts. `deliveryTag` chỉ có phạm vi channel, thay đổi khi redelivery/reconnect; không dùng làm stable business identifier.


## 19. Ma trận lỗi và phản ứng đúng của consumer

| Sự cố | Điều xảy ra với local retry | Ảnh hưởng | Phản ứng đề xuất |
| --- | --- | --- | --- |
| HTTP 503 thoáng qua, attempt #2 thành công | Cùng delivery được xử lý hai lần | Unacked giữ thêm ~80 ms | ACK sau commit; đo retry salvage |
| DB timeout 30 giây mỗi attempt, tối đa 5 lần | Giữ callback lâu | Backlog tăng; consumer credit kẹt | Giới hạn per-call và total deadline |
| API outage 5 phút | Tất cả consumers có thể retry đồng loạt | Retry amplification, downstream quá tải | Circuit breaker, giảm intake, delayed retry |
| JSON sai schema | Retry không thể sửa payload | Lãng phí worker slot | Permanent reject, DLQ |
| HTTP timeout sau payment commit | Business outcome không rõ | Có thể thu tiền hai lần | Same idempotency key, đối soát |
| Spring listener nuốt exception và return | Advice nghĩ thành công | Container có thể ACK | Throw khi chưa commit |
| Spring recoverer mặc định chỉ log | Retry exhausted nhưng lỗi bị consume | Có thể ACK, không DLX | `RejectAndDontRequeueRecoverer` |
| Local retry vượt consumer timeout | Broker cancel consumer hoặc close channel | Redelivery, có thể xử lý chồng | Bounded elapsed, idempotency |
| Connection mất giữa attempt | Unacked có thể requeue | Thêm duplicate/recovery | Idempotent handler, reconnect |
| ACK sau DB commit bị mất | Broker không biết commit | Redelivery duplicate | Unique eventId |
| `nack(requeue=true)` cho mọi lỗi | Broker giao lại nhanh | Requeue loop, mất fairness | Delay, backoff, breaker |
| `nack(requeue=false)` không có DLX | Delivery bị reject | Có thể discard | Provision/test DLX/DLQ |
| Poison event với prefetch 1 | Giữ consumer tại một delivery | Head-of-line blocking | Local attempt cap |
| Executor không giới hạn pending | Jobs dồn vào JVM | Heap/GC, Unacked cao | Semaphore/bounded queue |
| Quorum queue thiếu majority | Retry nghiệp vụ không sửa broker | Channel/broker operations lỗi | Phục hồi cluster, backpressure |
| DLQ chứa event lỗi/expired | Message rời queue chính | Ready giảm nhưng business chưa xong | DLQ alerts, replay runbook |
| v3 commit trước v2 | Completion order đảo khi retry | State sai | Aggregate version guard |
| Spring + HTTP client đều retry 3 lần | Multiplicative attempts | API load tăng | Tổng retry budget xuyên tầng |

## 20. Benchmark local retry: chi phí và lợi ích

### 20.1. Các biến thử nghiệm

| Test | Consumer setup | Lỗi mô phỏng | Cần đo |
| --- | --- | --- | --- |
| A — Không retry | 2 consumers, prefetch 1 | 10% transient | Throughput baseline, DLQ |
| B — 2 attempts | Giống A | Cùng lỗi | Salvage, Unacked age |
| C — 3 attempts | Giống A | Cùng lỗi | P99, attempts, extra load |
| D — Short backoff 100/200 ms | Giống A | HTTP 503 ngắn | Occupancy và success rate |
| E — API outage 60 giây | 2 consumers | 100% HTTP 503 | Amplification, backlog growth |
| F — Prefetch 20 | Cùng số consumers | Task retry chậm | Hoarding, Ready/Unacked |
| G — Delayed retry | 2 consumers | Lỗi kéo dài >10s | Availability của worker |
| H — Kill consumer trước ACK | Có business commit | Connection loss | Redelivery, dedupe |
| I — Quorum consumer timeout | Quorum lab | Handler chạy lâu | Consumer cancel, replay |
| J — Poison message | Validation permanent | Không thể thành công | Không retry nóng, DLQ |

**Không fault-inject hoặc chỉnh timeout trên cluster production.** Chạy trong môi trường test, giới hạn thời gian, số message và dung lượng.

### 20.2. Mẫu bảng đo

| Cấu hình | Attempts/msg | ACK/s | Business p99 (ms) | Ready max | Unacked max | DLQ | HTTP calls/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Không local retry | Đo | Đo | Đo | Đo | Đo | Đo | Đo |
| 2 attempts immediate | Đo | Đo | Đo | Đo | Đo | Đo | Đo |
| 3 attempts + backoff | Đo | Đo | Đo | Đo | Đo | Đo | Đo |
| Delayed retry | Đo | Đo | Đo | Đo | Đo | Đo | Đo |

Điền bằng số **đo thực tế**, kèm phiên bản broker/client, queue type, concurrency, message size và số mẫu. Không dùng số minh họa trong tài liệu như benchmark.

### 20.3. Quy trình đo

1. Provision topology lab, DLX/DLQ hợp lệ, kiểm tra quyền và routing.
2. Giữ nguyên producer rate, payload và business constraints.
3. Chạy baseline không retry; đo business completion p95/p99.
4. Bật 2 local attempts, sau đó 3; giữ các biến còn lại.
5. So backoff 0 và backoff ngắn; kiểm tra total elapsed.
6. Đo **ACK sau business commit**, không chỉ message delivery.
7. Mô phỏng outage/circuit breaker, đo amplification tới downstream.
8. Crash một consumer giữa commit và ACK, kiểm tra idempotency.
9. Đánh giá exhausted routing tới DLQ và retry delay.
10. Chọn cấu hình đơn giản nhất đạt SLO, có giới hạn tài nguyên và rollback.

### 20.4. Những chỉ số dễ đánh lừa

- **ACK/s tăng** có thể do ứng dụng ACK sớm, không phải nghiệp vụ tốt hơn.
- **DLQ giảm** có thể do retry thành công nhưng cũng có thể do swallow exception.
- **Ready giảm** có thể là Unacked tăng, message expired hoặc dead-letter.
- **Broker redelivery thấp** không phản ánh local retries.
- **P95 đẹp** có thể che đuôi P99/max rất xấu do một số message retry quá lâu.
- **Thêm consumers** có thể chỉ tăng HTTP 503/429, không cải thiện business throughput.

## 21. Runbook chẩn đoán khi local retries gây nghẽn

### 21.1. Unacked cao, ACK rate thấp

Trước hết phân biệt:

- Retry dài: `consumer_local_retries_total` và processing time cùng tăng.
- Database deadlock: thread giữ transaction lâu, không nhất thiết có retry logs.
- HTTP timeout: callback chờ network.
- Executor queue nghẽn: delivery đã được giao nhưng business chưa chạy.
- Channel/consumer timeout: broker báo cancel hoặc protocol error.
- Broker/network failure: consumer recovery và redelivery.

Các lệnh chỉ đọc:

```bash
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

rabbitmqctl list_consumers -p /

rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

rabbitmqctl list_connections name user vhost state channels
```

Tùy RabbitMQ version, field CLI có thể khác; kiểm tra help trên môi trường thực. Không dùng chức năng “Get messages” trong Management UI liên tục chỉ để đo queue depth vì thao tác lấy message có thể ảnh hưởng delivery.

### 21.2. Khi toàn bộ downstream outage

1. Kiểm tra health DB/API, error budget và thay đổi gần đây.
2. Chặn retry amplification: circuit breaker, rate limiter, giảm consumer concurrency.
3. Không ACK những event chưa commit.
4. Chuyển event hết local budget sang delayed retry/durable inbox hoặc giữ ở nguồn an toàn theo policy.
5. Theo dõi oldest Ready/Unacked, retries, DLQ và deadline.
6. Khi dependency phục hồi, tăng load dần; tránh xả backlog ồ ạt.
7. Đối soát eventId, idempotency key và business commits.

### 21.3. Vì sao vẫn xử lý trùng khi `redelivered=false`?

Có thể do:

- Local retry nhiều lần trong cùng delivery.
- Producer publish duplicate copies, cả hai deliveries đều là “lần đầu”.
- HTTP client tự retry.
- Retry queue đã republish bản mới.
- Ứng dụng đổi eventId khi thử lại, làm mất tính idempotent.

Vì thế logs phải có `eventId`, `localAttempt`, `brokerRedelivered`, `businessOperationId`, `publishAttemptId` và transaction outcome.


## 22. Bài tập tình huống và đáp án

**Câu 1.** Consumer nhận một delivery tag 15. Logic lỗi ở attempts 1, 2 và thành công ở attempt 3, chưa ACK/NACK ở giữa. Broker đã giao mấy deliveries?

**Đáp án:** **Một delivery**. Cả ba calls xảy ra trong một callback; chỉ một consumer ACK sau khi xử lý thành công.

**Câu 2.** Consumer `prefetch=1` đang ngủ 300 ms trước retry lần hai. RabbitMQ có thể cấp delivery mới cho chính consumer đó không?

**Đáp án:** Không khi delivery đầu vẫn Unacked, vì đã hết prefetch credit.

**Câu 3.** Với prefetch=20, callback xử lý inline và retry m1 trong 5 giây. Message m2..m20 có thể đang ở đâu?

**Đáp án:** Broker có thể đã giao chúng vào client buffer ở trạng thái Unacked. Ready thấp nhưng business chưa xong.

**Câu 4.** Khác nhau giữa gọi lại `processBusiness` và `basicNack(tag,false,true)`?

**Đáp án:** Gọi lại function là **local retry**, giữ delivery hiện tại. NACK requeue yêu cầu broker lấy lại message và có thể giao thành một delivery mới.

**Câu 5.** Worker gọi HTTP 503 vô hạn cho cùng event, không timeout hay breaker. Hậu quả?

**Đáp án:** Worker giữ delivery Unacked quá lâu; backlog tăng, throughput giảm, retry amplification và có thể chạm acknowledgement timeout.

**Câu 6.** JSON sai schema có đáng thử lại tại chỗ ba lần không?

**Đáp án:** Không; đó là lỗi permanent. Reject/dead-letter với đầy đủ diagnostics và ownership.

**Câu 7.** `maxAttempts=3` trong Spring Retry là lần đầu + ba retries phải không?

**Đáp án:** Không. Là **tổng ba attempts**, tức lần đầu + tối đa hai lần thử lại.

**Câu 8.** Spring `RetryInterceptorBuilder.stateless()` thực thi nhiều attempts nhưng broker không redeliver ở giữa, đúng hay sai?

**Đáp án:** Đúng với stateless retry advice thông thường: retry nằm trong một listener execution/delivery.

**Câu 9.** Spring listener catch DB exception rồi return bình thường. Có nguy cơ gì?

**Đáp án:** Advice và container xem là success, có thể ACK khi DB chưa commit. Phải throw lỗi để đường retry/recovery xử lý.

**Câu 10.** `RejectAndDontRequeueRecoverer` sau khi exhausted có tự dựng DLQ không?

**Đáp án:** Không. Nó báo reject không requeue; broker chỉ dead-letter nếu queue có DLX/binding/queue đích hợp lệ.

**Câu 11.** Spring recoverer mặc định log và consume lỗi có thể khiến message không vào DLX?

**Đáp án:** Có. Khi recoverer xử lý exception và return bình thường, container có thể ACK delivery. Chọn recoverer phù hợp contract.

**Câu 12.** Local retry năm lần có tăng quorum `x-delivery-count` thêm bốn không?

**Đáp án:** Không. Broker chỉ biết một delivery; local function attempts không phải broker redeliveries.

**Câu 13.** Trong RabbitMQ 4.3+, acknowledgement timeout áp dụng cho loại queue nào theo tài liệu hiện hành?

**Đáp án:** **Quorum queue**; những phiên bản cũ có hành vi/phạm vi khác. Phải kiểm tra broker thực tế.

**Câu 14.** Handler của quorum queue giữ Unacked 40 phút khi timeout mặc định khoảng 30 phút. Điều gì có thể xảy ra?

**Đáp án:** Consumer bị cancel hoặc channel đóng tùy client capability, message Unacked có thể được redeliver. Handler phải idempotent và có giới hạn tổng thời gian.

**Câu 15.** Payment API commit rồi response bị mất; consumer thấy timeout. Có nên sinh idempotency key mới khi retry?

**Đáp án:** Không. Dùng cùng key hoặc reconcile trạng thái để tránh payment duplicate.

**Câu 16.** Input là 50 messages/s, lỗi 100% và mỗi message thử HTTP tối đa ba lần. Tốc độ HTTP calls có thể tới bao nhiêu?

**Đáp án:** Khoảng **150 calls/s** nếu pipeline đủ năng lực và mọi message chạy đủ ba attempts — hiện tượng retry amplification.

**Câu 17.** `basicNack(tag,false,false)` có luôn đưa message vào DLQ không?

**Đáp án:** Không. Nếu DLX không có hoặc route thất bại, message có thể bị discard.

**Câu 18.** API yêu cầu `Retry-After=60s`. Vì sao `Thread.sleep(60000)` trong consumer thường không hợp lý?

**Đáp án:** Nó giữ listener và Unacked suốt 60 giây, làm giảm năng lực phục vụ event khác. Nên delayed retry hoặc scheduler.

**Câu 19.** Consumer commit database xong nhưng ACK không tới broker. Có thể nhận lại event không?

**Đáp án:** Có. Broker có thể redeliver; cần unique eventId/idempotent business transaction.

**Câu 20.** Spring service retry 3 attempts, container retry 3 attempts, HTTP client retry 3 attempts. Worst case số calls tới HTTP?

**Đáp án:** Có thể lên tới **27 calls** cho một delivery nếu các tầng lồng nhau đều thực hiện đủ retries.

**Câu 21.** Broker redelivery rate thấp nhưng DB logs cho thấy nhiều calls thất bại rồi retry. Metric có sai không?

**Đáp án:** Chưa chắc. Local retries không hiện thành broker redelivery; cần counters riêng tại application.

**Câu 22.** Giả sử xác suất fail mỗi attempt độc lập `p=0,25` và tối đa 3 attempts. Số attempts trung bình?

**Đáp án:** `1+0,25+0,25²=1,3125`. Outage thật thường tương quan nên không nên dùng công thức này để cam kết SLA.

**Câu 23.** Có thể dựa vào quorum delivery-limit để dừng vòng lặp `while(true)` trong Java callback không?

**Đáp án:** Không. Nó không đếm local function attempts. Cần maxAttempts và total elapsed/deadline.

**Câu 24.** Hạ prefetch từ 20 xuống 1 làm throughput giảm nhưng business p99 tốt hơn. Có phải luôn rollback?

**Đáp án:** Không. Cần so SLO, fairness, Ready/Unacked, worker utilization và downstream saturation.

**Câu 25.** Chọn local stateless retry, stateful retry và delayed retry như thế nào?

**Đáp án:** **Stateless** cho transient ngắn với transaction riêng mỗi attempt; **stateful** khi transaction/rollback và retry state phải gắn với message qua broker redeliveries; **delayed retry** khi cần chờ lâu, outage rộng hoặc không muốn giữ consumer slot.

## 23. Checklist trước production

- **Đã phân loại transient/permanent/unknown outcome**, không retry mọi lỗi?
- **Có maxAttempts, per-call timeout và total elapsed budget**, đã kiểm thử các giới hạn?
- **Có backoff/jitter ngắn khi phù hợp**, không sleep lâu trong listener?
- **Một nơi sở hữu retry policy**, tránh nhân bội giữa Spring, service và HTTP client?
- **Có retry budget/circuit breaker/concurrency cap** khi dependency outage?
- **Consumer dùng manual ACK hoặc Spring AUTO đúng semantics**, không broker autoAck cho nghiệp vụ quan trọng?
- **ACK sau commit**, không ACK khi outcome chưa rõ?
- **Có eventId bền và idempotency key**, transaction/business guards chống duplicate?
- **Đã hiểu local attempts không tạo broker redelivery hoặc tăng delivery-count**?
- **Prefetch và concurrency hữu hạn**, không giữ quá nhiều Unacked trong client?
- **Có bounded executor/semaphore** nếu xử lý async, không dùng hàng đợi vô hạn?
- **Đã xem ack timeout theo queue type và RabbitMQ version**, đặc biệt quorum 4.3+?
- **Khi exhausted có đường phục hồi an toàn:** DLX/DLQ, delayed retry, durable inbox hoặc manual intervention?
- **DLX và DLQ được provision và test thật**, không tưởng rằng NACK tự tạo DLQ?
- **Có retry count/TTL/delivery-limit được thiết kế**, không hot requeue?
- **Spring retry policy classify đúng nested exceptions**, tránh retry lỗi permanent?
- **Recoverer không swallow lỗi rồi ACK**, có `RejectAndDontRequeueRecoverer` hoặc phương án an toàn tương đương?
- **Có graceful shutdown/drain/reconnect policy**, không ACK tag trên channel khác?
- **Đã thử crash sau DB commit trước ACK**, chứng minh idempotency?
- **Dashboard theo dõi attempts, salvaged, exhausted, ACK rate, Unacked age, p99, DLQ và downstream saturation**?
- **Đã xét thứ tự theo business key**, retry không làm state version đảo?
- **Producer có publisher confirms/mandatory returns/outbox** cho event quan trọng?
- **Có runbook điều chỉnh retry khi outage**, cả rollback triggers?
- **Có TLS, quyền tối thiểu, secrets management và logs không chứa payload nhạy cảm**?

## 24. Tổng kết

**Retry ngay trong tiến trình hữu ích cho lỗi transient ngắn, nhưng nó tiêu thụ chính tài nguyên của consumer đang giữ delivery.**

1. **Một delivery, nhiều attempts:** RabbitMQ chỉ thấy một message Unacked. Local retry không tự tạo `basic.deliver` mới, không đổi delivery tag hay tăng broker delivery count.
2. **Prefetch credit vẫn bị giữ:** Retry lâu làm listener khó lấy công việc mới, tăng Unacked age, giảm consumer capacity và có thể đẩy p99 cao.
3. **Không retry vô hạn:** Chỉ retry lỗi có thể hồi phục, giới hạn attempts, thời gian, per-call timeout, concurrency và tổng retry budget.
4. **ACK sau business commit:** Timeout có thể xảy ra sau side effect; stable eventId/idempotency key và reconciliation là thiết yếu.
5. **Phân biệt requeue và delayed retry:** `basicNack(requeue=true)` trả message về broker, có thể redeliver ngay; delayed retry giải phóng consumer nhưng cần route, durability và retry count rõ.
6. **Spring Retry cần recovery policy:** `stateless` phù hợp retry ngắn; exception classification và recoverer quyết định message được ACK, reject hay dead-letter.
7. **RabbitMQ version matters:** Quorum acknowledgement timeout và delivery counting trong 4.3 có ngữ nghĩa cụ thể; broker delivery-limit không thay application retry policy.
8. **Đo kết quả nghiệp vụ:** Business commit p95/p99, local attempts/salvage/exhausted, Ready/Unacked, DLQ và downstream load quan trọng hơn chỉ đếm số message delivered.

**Nguyên tắc thực hành:** *Thử lại tại chỗ chỉ khi việc giữ một consumer ngắn hạn có khả năng giúp lỗi tự hết. Nếu phải chờ lâu, chuyển sang delayed retry/durable workflow. Nếu không biết side effect đã xảy ra hay chưa, phải đối soát và dùng idempotency thay vì retry mù quáng.*

### Tài liệu tham khảo chính thức

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumers, Delivery Acknowledgement Timeout](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Quorum Queues, Timeouts and Poison Messages](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers, Routing and Returns](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — RabbitMQ 4.3 Release: Consumer Timeouts and Delivery Counting](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [Spring AMQP — Resilience and Error Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring Retry — SimpleRetryPolicy API](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/policy/SimpleRetryPolicy.html)
