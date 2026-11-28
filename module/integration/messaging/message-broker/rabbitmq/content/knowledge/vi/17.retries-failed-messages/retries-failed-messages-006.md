# Vì sao requeue liên tục tạo vòng lặp nóng và lãng phí tài nguyên

Hãy tưởng tượng một consumer nhận thông điệp `OrderCreated`, gọi dịch vụ Billing nhưng Billing đang trả HTTP 503. Consumer bắt lỗi rồi gọi `basic.nack(deliveryTag, false, true)` với suy nghĩ “RabbitMQ sẽ thử lại sau”. Trong AMQP 0-9-1, `requeue=true` **không yêu cầu RabbitMQ chờ một khoảng thời gian**: message được đưa trở lại queue và có thể lập tức được giao lại. Nếu lỗi vẫn còn, chính message ấy có thể được xử lý, thất bại và requeue hàng trăm hoặc hàng nghìn lần trong một thời gian ngắn.

Đó là **hot requeue loop** (vòng lặp giao lại nóng): broker và consumer liên tục làm cùng một việc không có cơ hội thành công, tiêu tốn CPU, network, database connections, threads, logs và khả năng phục vụ các message hợp lệ. Queue depth đôi khi vẫn rất thấp, khiến sự cố khó phát hiện nếu đội vận hành chỉ nhìn số message đang chờ.

Bài thuộc chương **Thử lại và thông điệp lỗi** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống bất đồng bộ với RabbitMQ, exchange, queue, binding, Java Client hoặc Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, flow control, bảo mật và vận hành cluster. Trọng tâm ở đây là **vì sao không nên retry bằng cách requeue tức thì vô hạn**, cách xác định lỗi nào đáng thử lại, và cách chuyển sang **retry có delay, số lần giới hạn, nguồn phục hồi an toàn và quan sát được**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ngữ nghĩa `basic.reject`/`basic.nack` với `requeue=true` và `requeue=false`.
2. Mô tả vòng lặp `deliver → xử lý lỗi → requeue → redeliver` và vì sao nó có thể xảy ra gần như tức thì.
3. Phân biệt **redelivery do NACK**, **consumer crash/connection close**, **publisher retry tạo message mới** và **dead-letter/retry queue**.
4. Phân tích ảnh hưởng tới broker CPU, network, I/O, consumer prefetch, downstream services, log volume, fairness và business SLO.
5. Phân loại lỗi **transient**, **permanent**, **unknown outcome** và **poison message** trước khi quyết định retry.
6. Thiết kế retry có **backoff/jitter, max attempts, DLX/TTL delay hoặc durable scheduler**, không giữ một vòng lặp nóng trong queue nguồn.
7. Áp dụng Java Client và Spring AMQP, tránh các bẫy ACK mode/exception handling phổ biến.
8. Hiểu giới hạn delivery của quorum queue, `x-death` và những yếu tố khiến DLX không an toàn nếu cấu hình sai.
9. Đo redelivery ratio/age, tìm poison message và thực hiện runbook khi queue gần như trống nhưng CPU vẫn rất cao.

## 2. `requeue=true` thực sự có nghĩa gì?

Khi consumer ở chế độ manual acknowledgement nhận một delivery, RabbitMQ giữ delivery đó trong trạng thái **unacknowledged** cho đến khi có ACK/NACK hoặc connection/channel mất.

| Thao tác | Hệ quả đối với delivery | Phù hợp khi nào? |
| --- | --- | --- |
| `basic.ack(tag, false)` | Xác nhận một delivery; broker có thể bỏ trách nhiệm giao | Nghiệp vụ đã commit bền vững hoặc duplicate đã được xác minh |
| `basic.reject(tag, true)` | Từ chối một delivery và **requeue** | Cần giao lại, nhưng phải kiểm soát tốc độ |
| `basic.nack(tag, false, true)` | Từ chối một delivery và **requeue** | Cùng rủi ro hot loop như reject-true |
| `basic.nack(tag, true, true)` | NACK **nhiều delivery chưa ACK** tới tag đó rồi requeue | Rất dễ khuếch đại retry storm nếu dùng sai |
| `basic.reject(tag, false)` | Từ chối, **không requeue**; có thể dead-letter nếu source queue có DLX | Chuyển sang retry/DLQ đã provision |
| `basic.nack(tag, false, false)` | NACK một delivery, **không requeue**; có thể dead-letter | Tách message khỏi vòng xử lý nóng |
| Channel/connection đóng khi còn unacked | Delivery chưa ACK có thể được RabbitMQ requeue/redeliver | Phục hồi sau crash; ứng dụng cần idempotency |

`basic.reject` chỉ xử lý một delivery. `basic.nack` có tham số `multiple` để xử lý nhiều delivery trên **cùng channel**. Việc sử dụng `multiple=true` không có nghĩa “NACK một batch mà broker sẽ cho nghỉ”; nó có thể đẩy **cả một nhóm** message trở về queue gần như đồng thời.

### Requeue thường quay về đâu trong queue?

RabbitMQ cố gắng đặt message requeue về **vị trí ban đầu nếu có thể**; khi đó không khả thi vì có delivery/ACK đồng thời, message có thể được đưa **gần đầu queue** hơn. Nó không mặc nhiên đi về cuối như một công việc mới, và **không có thời gian nghỉ bắt buộc** giữa hai lần giao.

Nếu consumer vẫn có credit và message sớm trở thành ready, broker có thể giao lại nó rất nhanh, **cho cùng consumer hoặc consumer khác**. Không nên dựa vào việc “sẽ có consumer khác xử lý thì chắc thành công”: nếu lỗi nằm ở downstream chung hoặc payload sai vĩnh viễn, mọi consumer đều sẽ thất bại.

```mermaid
flowchart TD
    Q[("jobs.work / ready queue")] -->|"basic.deliver"| C["Consumer A"]
    C --> CALL["Gọi Billing API"]
    CALL -->|"HTTP 503"| NACK["basic.nack(tag, false, true)"]
    NACK -->|"Requeue gần như ngay"| Q
    Q -.->|"Có thể giao lại"| C2["Consumer B"]
    C2 --> CALL2["Billing API vẫn lỗi"]
    CALL2 --> NACK2["basic.nack(tag, false, true)"]
    NACK2 --> Q
```

**Đừng nhầm** `requeue=true` với “retry có delay”. Nếu muốn đợi 10 giây hay 1 phút, phải xây cơ chế delay riêng hoặc một scheduler phù hợp. Đây là quyết định **kiến trúc**, không phải một tham số thời gian trên `basic.nack`.

## 3. Dòng thời gian của một vòng lặp nóng

Ví dụ một message `evt-1001` cần gọi dịch vụ thanh toán đang bị 503:

```text
10:00:00.000  Consumer nhận delivery #1
10:00:00.010  HTTP request thất bại -> nack(requeue=true)
10:00:00.012  Broker requeue -> deliver lại #2
10:00:00.023  HTTP request thất bại -> nack(requeue=true)
10:00:00.025  Deliver #3
10:00:00.036  HTTP request lỗi -> nack(requeue=true)
...
10:00:10.000  Nhiều lần xử lý thất bại, không event nào tiến triển
```

Các mốc chỉ là **minh họa**. Tốc độ thực tế còn phụ thuộc network RTT, consumer capacity, prefetch, broker flow control, độ dài queue và thời gian xử lý lỗi. Nhưng bản chất không đổi: **nếu điều kiện lỗi chưa thay đổi, mỗi lần requeue chỉ lặp lại thất bại và tiêu tài nguyên**.

### Hiệu ứng khuếch đại tải

Giả sử có 100 message bị lỗi cố định. Mỗi attempt thất bại trong 20 ms và mỗi message liên tục được delivery lại. Ở trạng thái luôn có đủ workers, tốc độ attempt thất bại có thể lớn hơn rất nhiều số **event duy nhất** ban đầu.

Một ước lượng khi nhiều workers độc lập cùng chạy:

\[
\text{attemptRate}
\approx
\min\left(
\text{brokerDeliveryCapacity},
\frac{\text{activeWorkers}}{\text{failureRoundTripSeconds}}
\right)
\]

Đây là phép xấp xỉ, không phải công thức tốc độ cố định của RabbitMQ. Nếu 10 worker liên tục gặp lỗi sau khoảng 0,02 giây, tải có thể tiến tới **500 attempts/giây** trong điều kiện thuận lợi cho vòng lặp, mặc dù **không có 500 business events mới**.

Nếu mỗi attempt tốn khoảng 5 ms CPU ứng dụng và ghi 2 log lines, riêng 500 attempts/giây có thể gây xấp xỉ **2,5 giây CPU mỗi giây** và 1.000 log lines/giây — chưa tính broker, TLS, serialization, database, trace exporter hay downstream.

**Tăng số consumer có thể làm sự cố tệ hơn:** thay vì phục hồi, hệ thống tăng tốc gọi vào một dịch vụ đang không đáp ứng, đẩy dịch vụ đó khó hồi phục hơn.

## 4. Vì sao prefetch không chặn hot loop?

`basic.qos(prefetchCount)` giới hạn số delivery **chưa ACK** mà consumer được phép giữ. Nó không nói rằng một delivery đã NACK phải đợi tối thiểu N giây trước khi được gửi lại.

```text
prefetch = 1

Consumer nhận M1 -> unacked = 1
Consumer nack(M1, requeue=true) -> unacked trở về 0
Broker lại có credit để giao M1 -> unacked = 1
Consumer lại nack(M1) -> ...
```

Do mỗi NACK trả lại credit, `prefetch=1` **vẫn có thể tạo vòng lặp nóng**. Prefetch lớn hơn có thể cho nhiều message lỗi cùng quay vòng và tạo tải nghiêm trọng hơn.

| Điều chỉnh | Cải thiện được gì? | Điều không được giải quyết |
| --- | --- | --- |
| Giảm prefetch từ 100 xuống 1 | Hạn chế số delivery xử lý đồng thời | Không tạo retry delay |
| Giảm số competing consumers | Giảm số worker cùng gây tải | Poison message vẫn có thể spin |
| Tăng số competing consumers | Có thể tăng throughput khi downstream khỏe | Có thể khuếch đại hot loop khi downstream lỗi |
| Tăng CPU/broker nodes | Tăng capacity tạm thời | Không giải quyết nguyên nhân lỗi cố định |
| NACK và `requeue=true` ngay | Không làm mất message khi broker còn giữ | Có thể re-deliver gần như tức thì |
| Chuyển sang retry có delay và budget | Giảm số attempts vô ích trong khi lỗi tồn tại | Cần topology, retention, DLX safety và state tracking |

**Producer publisher confirms** và **consumer prefetch** cũng là hai cơ chế khác nhau. Confirms bảo vệ kết quả publish gốc; prefetch giới hạn delivery chưa ACK; cả hai **không tự động cung cấp backoff** cho một message bị NACK requeue.

## 5. Những tài nguyên bị lãng phí

| Tài nguyên | Cơ chế tiêu hao do hot loop | Tác động |
| --- | --- | --- |
| **Broker CPU** | Lặp lịch delivery, requeue, ACK/NACK processing, metadata | Giảm năng lực phục vụ queues khác |
| **Network/TLS** | Gửi lại cùng body, headers và protocol frames liên tục | Bandwidth tăng dù số event duy nhất không đổi |
| **Consumer CPU** | Deserialization, validation, exception, retries | Tốn thread và CPU cho công việc không có tiến triển |
| **Database/API connections** | Gọi lại transaction hoặc endpoint đang lỗi | Connection pool cạn, tăng timeout cho traffic hợp lệ |
| **Disk/quorum replication** | Metadata/requeue/delivery accounting tùy queue type | Tăng I/O và độ trễ replication |
| **Logs/tracing/metrics** | Ghi stacktrace giống nhau và tạo spans cho mọi attempt | Log bill cao, cardinality/retention rủi ro, khó điều tra |
| **Memory** | Pending callbacks, exception objects, buffer và unacked messages | GC pressure và nguy cơ OOM |
| **Fairness** | Poison message được giao lại gần đầu queue | Message tốt hoặc cùng partition bị trì hoãn |
| **Business latency** | Hợp lệ nhưng không tiến triển | SLO vi phạm dù queue depth nhìn thấp |

Queue `messages_ready` có thể **thấp hoặc bằng 0 trong nhiều lần quan sát** vì message luân phiên ở trạng thái ready, unacked và requeue rất nhanh. Cần nhìn **redelivery rate, NACK/reject rate, attempts per distinct event ID, unacked state, consumer errors và business completion**, không chỉ queue depth.

### Head-of-line blocking và thứ tự

Trong workload đòi **per-key strict ordering**, một event V2 lỗi mà liên tục requeue có thể chặn V3 trên cùng queue; nếu chuyển V2 sang retry queue để chờ, V3 lại có thể vượt lên. Vì vậy:

- Nếu **không yêu cầu thứ tự**, delayed retry tách khỏi work queue thường hợp lý.
- Nếu **cần thứ tự theo aggregate**, bổ sung `aggregateVersion`/sequence gate và quy tắc pause/reconcile để V3 không commit trước V2.
- Nếu **message không thể xử lý vì schema lỗi**, đưa vào quarantine với quyết định nghiệp vụ rõ thay vì giữ một hot loop để chặn toàn bộ partition.

## 6. Phân loại lỗi trước khi retry

Không phải exception nào cũng có thể được chữa bằng cách chạy lại.

| Loại lỗi | Ví dụ | Khả năng retry có ích | Hướng xử lý |
| --- | --- | --- | --- |
| **Transient** | HTTP 503, kết nối DB ngắn hạn bị reset, rate limit 429 | Có, sau khoảng nghỉ/thay đổi trạng thái | Backoff, jitter, số lần tối đa và circuit breaker |
| **Permanent** | JSON schema không hợp lệ, thiếu field bắt buộc, domain invariant sai | Không, với cùng payload/code | Không hot requeue; quarantine/DLQ và điều tra |
| **Authorization/config** | Sai secret, token hết hạn, thiếu quyền vào DB | Có thể sau khi sửa cấu hình, không phải mili-giây tiếp theo | Pause lane, alert owner và thử lại có kiểm soát |
| **Unknown outcome** | API payment timeout sau khi bên đích có thể đã xử lý | Retry mù có thể gây side effect trùng | Query trạng thái, idempotency key/reconciliation |
| **Capacity/backpressure** | Downstream quá tải, pool connection cạn | Retry ngay càng làm tệ hơn | Rate limiter, delayed retry, load shedding |
| **Poison message** | Payload luôn làm consumer throw exception | Không cho tới khi sửa payload/code | Bounded attempts, quarantine và replay có kiểm soát |
| **Broker/channel failure** | TCP mất, consumer ACK chưa chắc tới broker | Redelivery hợp lệ sau recovery | Idempotent consumer, không ACK tag cũ |

Đối với **HTTP 429**, có thể tôn trọng `Retry-After` khi hợp đồng và độ tin cậy metadata cho phép; đối với 503, sử dụng exponential backoff/jitter. Một thông báo lỗi “timeout” **không đủ** để biết thao tác chưa thành công; đặc biệt với thanh toán/đặt chỗ nên có **idempotency key và phép đối soát**.

### Dấu hiệu cần đưa thẳng vào quarantine

- Message không parse được theo schema bắt buộc.
- Bị từ chối vì chữ ký/authorization không hợp lệ.
- Business ID hoặc version mâu thuẫn với source of truth.
- Dữ liệu đã hết **business deadline** và hợp đồng không cho thực hiện muộn.
- Không có cách phục hồi từ payload hiện tại, cần sửa/replay event sau điều tra.

Quarantine không có nghĩa “xóa rồi quên”. Cần lưu bản cần thiết một cách an toàn, có owner, retention, reason, audit trail và cơ chế replay **không tạo side effect trùng**.

## 7. Ba quyết định khác nhau: ACK, requeue, hay dead-letter

```mermaid
flowchart TD
    DELIVER["Message delivery (manual ACK)"] --> VALID{"Schema / business ID hợp lệ?"}
    VALID -->|"Không"| PARK["Quarantine bền vững hoặc DLQ được kiểm chứng"]
    VALID -->|"Có"| DONE{"Event ID đã xử lý?"}
    DONE -->|"Có"| ACK1["ACK: không lặp side effect"]
    DONE -->|"Chưa"| PROCESS["Thử business transaction"]
    PROCESS -->|"Commit thành công"| ACK2["ACK sau commit"]
    PROCESS -->|"Lỗi tạm thời"| BUDGET{"Còn retry budget + trước deadline?"}
    BUDGET -->|"Có"| DELAY["Delay / backoff, rời hot loop"]
    BUDGET -->|"Không"| PARK
    PROCESS -->|"Outcome chưa rõ"| CHECK["Reconcile + idempotency trước retry"]
    CHECK --> BUDGET
    PARK --> ACKP["Chỉ ACK khi đã có đích lưu bền vững"]
```

Mô hình trên phân biệt **quyết định nghiệp vụ** với **cách RabbitMQ được cấu hình**:

- Nếu source queue có DLX trỏ tới retry queue, `basic.nack(tag, false, false)` có thể kích hoạt việc chuyển sang retry.
- Nếu source **không có DLX**, NACK không requeue có thể làm message bị discard: đó không phải retry an toàn.
- Nếu cần chuyển sang **quarantine riêng** trong khi DLX của source luôn trỏ retry queue, ứng dụng phải có chiến lược khác: **lưu một bản cố định vào database/quarantine rồi ACK**, hoặc **republish sang parking exchange và chỉ ACK nguồn sau confirm/return được kiểm tra**. Cách republish này có duplicate window, phải dùng event ID ổn định.
- Nếu business transaction thất bại bất ngờ và cả cơ chế lưu lỗi cũng hỏng, **không được ACK chỉ để dọn queue**. Cần pause/đóng lane có kiểm soát và cảnh báo, sau đó resume với idempotency.

**Không tồn tại một nút `basic.nack` đồng thời thực hiện retry delay, bảo đảm đích đã lưu và quyết định đúng nghiệp vụ.** Mỗi tầng cần được thiết kế và kiểm chứng riêng.

## 8. Ba loại vòng lặp hay bị nhầm

| Vòng lặp | Nguyên nhân | Dấu hiệu | Biện pháp |
| --- | --- | --- | --- |
| **Immediate requeue loop** | `basic.nack(..., requeue=true)` hoặc exception được container requeue | Redelivery rate cực cao, queue ready có thể thấp | Delay, bounded attempts, sửa exception policy |
| **Dead-letter retry cycle** | Source NACK không requeue → DLX retry queue → TTL quay lại source | Traffic theo nhịp TTL; `x-death` có lịch sử | Backoff, giới hạn tổng attempt, không tạo cycle vô hạn |
| **Publisher duplicate loop** | Producer không nhận confirm, retry publish liên tục | Có nhiều message instances cùng event ID; `redelivered` có thể false | Outbox, confirms/returns, backoff và dedup |

**Cờ `redelivered=true` không phải bộ đếm số lần thử đáng tin cậy**: nó cho biết thông tin giao lại của một delivery, không bao quát những message **mới** do publisher retry cùng event ID. `x-death` chỉ ghi nhận **các lần dead-letter**; một lần `basic.nack(requeue=true)` thông thường **không đi qua DLX**, nên không tạo lịch sử dead-letter mới.

## 9. Classic queue và quorum queue phản ứng thế nào?

### Classic queue

Trên classic queue, một message bị `basic.nack(..., requeue=true)` có thể tiếp tục được giao lại, phụ thuộc lifecycle và policy. **Không mặc định có số lần thử lại tối đa** do chính consumer request được cấu hình. Nếu người phát triển không áp retry budget, poison message có thể quay vòng quá lâu.

### Quorum queue

Quorum queue có cơ chế **delivery count / delivery limit** giúp hạn chế poison messages hoặc những message liên tục bị giao lại không thành công. Các phiên bản RabbitMQ khác nhau có ngữ nghĩa và giá trị mặc định khác nhau; trên một số release 4.x, delivery limit mặc định có thể là **20**. Khi đạt giới hạn, message có thể bị **dead-letter nếu DLX hợp lệ**, hoặc **discard nếu không có đường dead-letter**.

**Không dựa vào giới hạn mặc định như chiến lược kinh doanh.** Với event thanh toán quan trọng, drop khi đạt delivery limit là sự cố nếu thiếu DLQ/replay. Kiểm tra:

- Source queue type có thực sự là `quorum` không?
- Policy `delivery-limit` hiện hành và RabbitMQ release cụ thể.
- Cách đếm deliveries trở lại queue trong trường hợp crash/requeue theo release.
- Có DLX, binding và target khỏe không?
- Dead-lettering mặc định có thể at-most-once; quorum at-least-once cần cấu hình riêng.

Một số quorum deliveries được mang metadata như `x-delivery-count` để hỗ trợ quan sát số lần giao lại. Không dùng header này làm **nguồn duy nhất của retry budget** khi message đi qua nhiều queue, bị publisher republish hay có sự khác biệt phiên bản. Với nghiệp vụ quan trọng, theo dõi attempt count **bền vững theo `(subscriber,eventId)`** và đặt giới hạn rõ ràng.

### Quorum không giải quyết nguyên nhân lỗi cố định

Delivery limit có thể ngắt một vòng lặp, nhưng nó không biến JSON không hợp lệ thành hợp lệ, không khôi phục secret sai, không tự sửa API Billing. Nó chỉ **ngăn việc giao lại vô hạn ở một điều kiện được cấu hình**; hệ thống vẫn cần quarantine, cảnh báo, replay và kiểm soát mất dữ liệu.

## 10. Mẫu thiết kế thay thế: retry có delay và số lần tối đa

Thay vì gọi `basic.nack(tag,false,true)` ngay sau mỗi HTTP 503, có thể chọn chuỗi:

```text
Attempt 1: xử lý ngay
  Nếu transient failure:
    retry sau 5 giây ± jitter
Attempt 2:
  Nếu vẫn lỗi:
    retry sau 15 giây ± jitter
Attempt 3:
  Nếu vẫn lỗi:
    retry sau 45 giây ± jitter
Attempt 4:
  Nếu vẫn lỗi:
    retry sau 120 giây ± jitter
Attempt 5:
  Nếu vẫn lỗi:
    chuyển quarantine / FAILED_FINAL và cảnh báo
```

Đây là **chuỗi thời gian minh họa**, không phải cấu hình broker mặc định. Mục tiêu: số attempts **hữu hạn** và khoảng nghỉ đủ để downstream phục hồi, trong khi event vẫn được giữ theo một nguồn bền vững.

### Backoff cấp số nhân

Có thể chọn:

\[
d_n=\min(d_{\max},\ d_0\times 2^{n-1})
\]

với `d_0` là delay cơ sở, `n` là lần retry, `d_{\max}` là trần. Thêm **jitter** để các message bị lỗi cùng lúc **không cùng thức dậy** và đổ dồn requests vào downstream:

```text
cap = min(maxDelay, baseDelay * 2 ^ (attemptIndex - 1))
jitteredDelay = random(0, cap)            // full jitter
nextAttemptAt = now + jitteredDelay
```

Nếu nhiều hệ thống phải ưu tiên deadline chính xác, cần chọn kiểu jitter/bảo đảm delay phù hợp hợp đồng; `full jitter` có thể sinh delay gần 0 cho một attempt. Đừng lấy thuật toán backoff như bằng chứng đã bảo đảm minimum interval hoặc deadline cứng.

### Retry budget cần nhiều giới hạn

| Giới hạn | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Max attempts** | Một event được thử tối đa bao nhiêu lần? | 5 |
| **Max total age** | Có được retry một event đã cũ hơn SLA không? | 15 phút |
| **Business deadline** | Thực hiện muộn còn hợp lệ? | Trước thời điểm hết hạn thanh toán |
| **Retry concurrency** | Bao nhiêu retry được chạy đồng thời? | 20 mỗi instance |
| **Rate limit** | Downstream chịu bao nhiêu requests/giây? | Theo hợp đồng API |
| **Circuit breaker** | Khi downstream lỗi hàng loạt, có nên thử liên tục? | Open, cho probe giới hạn |
| **Quarantine retention** | Khi không retry nữa, giữ bằng chứng bao lâu? | Theo quy định dữ liệu |

**Max attempts mà không có max age** có thể để một event quay lại sau nhiều ngày và vi phạm nghiệp vụ. **Max age mà không có idempotency** có thể gây xử lý trùng sau timeout. Cần kết hợp các điều kiện.

## 11. Retry delay trong RabbitMQ có những cách nào?

| Chiến lược | Cơ chế | Điểm mạnh | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Immediate requeue** | `basic.nack(...,true)` | Đơn giản, không cần topology | Hot loop, không backoff |
| **App giữ delivery và sleep** | `Thread.sleep` trong callback rồi thử lại | Dễ demo | Giữ unacked/prefetch/thread, timeout, crash khó xử lý |
| **Spring Retry trong listener** | Retry hữu hạn trước ACK/NACK | Đơn giản cho lỗi cực ngắn, có interval | Chiếm consumer thread trong retry, không bền qua crash |
| **TTL + DLX retry queue** | NACK không requeue → DLX → queue delay → expire → quay về work | Không giữ consumer thread trong lúc chờ | DLX transfer safety, TTL cleanup delay, cycle, attempts tracking |
| **Nhiều TTL buckets** | Queues có TTL 5s/30s/2m, routing theo attempt | Backoff bậc thang, dễ quan sát | Nhiều topology, logic routing/quarantine |
| **Delayed delivery feature/plugin** | Broker hỗ trợ lịch theo delay | Có thể giảm số retry queues | Phụ thuộc tính năng/release, giới hạn và durability semantics |
| **Durable retry scheduler** | DB/job store lưu `nextAttemptAt`, worker publish tới RabbitMQ khi đến hạn | Retry state bền vững, dễ budget và đối soát | Thêm bảng/worker/lease, cần confirms và idempotency |

RabbitMQ có thay đổi tính năng theo phiên bản; các cơ chế delayed delivery hoặc delayed retry có thể khác nhau giữa classic/quorum queues. Không phụ thuộc một plugin hoặc tham số broker khi chưa xác minh **release đang chạy, mức hỗ trợ queue type và cam kết bền vững**.

### Vì sao không nên `Thread.sleep(30_000)` trong callback?

Nếu consumer giữ delivery **unacked** rồi sleep:

- Slot prefetch bị giữ, message khác có thể không được giao.
- Thread consumer bị giữ không làm công việc hữu ích.
- Khi có hàng nghìn messages lỗi, số threads/unacked/lease có thể tăng mạnh.
- App crash hoặc restart khi sleep không tự tạo schedule bền vững.
- Long-running delivery có thể va chạm với consumer acknowledgement timeout tùy queue/version/config.
- Một consumer cùng partition có yêu cầu thứ tự có thể giữ cả workload đứng yên.

Với vài retry trong cùng process có thời lượng rất ngắn, **bounded in-memory retry** có thể là lựa chọn hợp lý nếu bảo đảm không ACK trước commit và sẵn sàng redeliver khi crash. Với retry dài hoặc số lượng lớn, hãy **đưa thời gian chờ ra khỏi thread consumer**.

## 12. Topology TTL + DLX: tách việc chờ khỏi consumer

Một mô hình thử nghiệm gồm hai queue:

```mermaid
flowchart LR
    P["Producer"] --> ME["jobs.main / direct exchange"]
    ME -->|"work"| W[("jobs.work / consumer")]
    W -->|"Lỗi transient: nack(requeue=false)"| RE["jobs.retry / DLX"]
    RE -->|"wait.10s"| D[("jobs.retry.10s / x-message-ttl=10s")]
    D -->|"Expired: DLX jobs.main, key work"| ME
    W -.->|"Không còn retry budget"| Q[("Durable quarantine store")]
```

**Điều kiện quan trọng:** `jobs.work` cần cấu hình DLX là `jobs.retry` và dead-letter routing key `wait.10s`; `jobs.retry.10s` cần message TTL 10 giây, DLX trỏ về `jobs.main` và routing key `work`. Khi consumer dùng `nack(..., requeue=false)`, message rời work theo dead-letter path, **không quay lại ngay**; nó chờ ở retry queue cho đến khi expire và được chuyển trở lại.

### Cần hiểu chính xác delay 10 giây

TTL 10 giây **không bảo đảm listener sẽ được gọi lại chính xác lúc T+10.000 ms**. Message có thể chờ lâu hơn vì:

- Queue xử lý expiration/cleanup theo quy tắc queue type và vị trí.
- DLX chưa route được, target thiếu quorum hoặc resource alarms.
- Queue work có backlog hoặc consumer đang bận.
- Process/connection đang reconnect.
- Các messages trong retry queue có TTL khác nhau và xảy ra head-of-line effect.

Đối với retry queue có **queue-wide TTL cố định**, tất cả messages theo cùng quy tắc chờ giúp dễ dự đoán hơn so với trộn nhiều per-message TTL khác nhau trong một queue. Nhưng ngay cả vậy cũng không phải một real-time scheduler.

### Dead-letter transfer cũng có thể mất hoặc trùng

Đường `jobs.work → jobs.retry.10s` và đường `jobs.retry.10s → jobs.work` đều là **dead-letter republish nội bộ**. Mặc định quá trình chuyển có thể theo **at-most-once dead-lettering**, có cửa sổ mất message khi exchange/binding/target không khả dụng.

Với **source quorum queue** và những điều kiện release hỗ trợ, có thể bật **at-least-once dead-lettering** cùng `dead-letter-strategy=at-least-once` và `overflow=reject-publish`. Cần xét **cả hai source queues của hai bước chuyển**, vì một queue quay về work cũng thực hiện dead-letter khi TTL hết hạn. Dù dùng at-least-once, transfer vẫn có thể **duplicate**, đặc biệt sau retry có kết quả chưa rõ.

Không đặt tên một hàng đợi là “retry” rồi mặc nhiên coi mọi message sẽ được bảo toàn. Cần kiểm tra **queue source, exchange, binding, target, dead-letter strategy, durability và retention** ở từng chặng.

## 13. Demo Java Client: requeue nóng so với delayed retry

### 13.1. Anti-pattern cần nhận diện

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

// Ví dụ lỗi: downstream luôn throw / trả 503.
DeliverCallback dangerous = (tag, delivery) -> {
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
    try {
        billingService.callExternalApi(delivery.getBody());
        channel.basicAck(deliveryTag, false);
    } catch (Exception failure) {
        // KHÔNG có delay, không giới hạn attempts.
        // Có thể giao lại gần như ngay lập tức.
        channel.basicNack(deliveryTag, false, true);
    }
};
channel.basicQos(1);
channel.basicConsume("jobs.work", false, dangerous, tag -> {});
```

`billingService` và `channel` trong ví dụ là các biến của ứng dụng. Kể cả với `basicQos(1)`, message có thể lập tức được broker giao lại. `catch (Exception)` còn gom cả **JSON invalid**, **bug code** và **API timeout** thành cùng một quyết định retry: đây là lỗi thiết kế lớn hơn việc thiếu delay.

### 13.2. Topology lab có retry 10 giây

Đoạn code dưới đây tạo một topology riêng cho mỗi lần chạy (dùng hậu tố ngẫu nhiên) và một consumer giả lập lỗi ở hai lần đầu. Nó chứng minh **`nack(requeue=false)` đi qua DLX/TTL**, thay vì quay lại ngay như `requeue=true`.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class DelayedRetryLoopLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        String id = UUID.randomUUID().toString().substring(0, 8);
        String mainExchange = "retry.lab.main." + id;
        String retryExchange = "retry.lab.delay." + id;
        String workQueue = "retry.lab.work." + id;
        String delayQueue = "retry.lab.wait." + id;

        try (Connection conn = factory.newConnection();
             Channel topology = conn.createChannel();
             Channel producer = conn.createChannel();
             Channel consumer = conn.createChannel()) {

            topology.exchangeDeclare(
                    mainExchange, BuiltinExchangeType.DIRECT, true);
            topology.exchangeDeclare(
                    retryExchange, BuiltinExchangeType.DIRECT, true);

            Map<String, Object> workArgs = new HashMap<>();
            workArgs.put("x-dead-letter-exchange", retryExchange);
            workArgs.put("x-dead-letter-routing-key", "wait");
            topology.queueDeclare(
                    workQueue, true, false, false, workArgs);
            topology.queueBind(workQueue, mainExchange, "work");

            Map<String, Object> delayArgs = new HashMap<>();
            delayArgs.put("x-message-ttl", 10_000);
            delayArgs.put("x-dead-letter-exchange", mainExchange);
            delayArgs.put("x-dead-letter-routing-key", "work");
            topology.queueDeclare(
                    delayQueue, true, false, false, delayArgs);
            topology.queueBind(delayQueue, retryExchange, "wait");

            // Một event synthetic, không đụng dữ liệu nghiệp vụ.
            String eventId = "evt-retry-" + id;
            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .deliveryMode(2)
                    .contentType("application/json")
                    .build();

            AtomicBoolean returned = new AtomicBoolean(false);
            producer.addReturnListener(
                    (code, reason, exchange, key, properties, bytes) ->
                            returned.set(true));
            producer.confirmSelect();
            producer.basicPublish(
                    mainExchange, "work", true, props, body);
            producer.waitForConfirmsOrDie(5_000L);
            if (returned.get()) {
                throw new IllegalStateException("Initial publish unroutable");
            }

            AtomicInteger deliveries = new AtomicInteger();
            CountDownLatch completed = new CountDownLatch(1);
            consumer.basicQos(1);

            DeliverCallback callback = (consumerTag, delivery) -> {
                int n = deliveries.incrementAndGet();
                long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();
                System.out.println(
                        "Delivery #" + n + " event=" +
                        delivery.getProperties().getMessageId());

                if (n <= 2) {
                    // Giả lập transient error trong hai lần đầu:
                    // chuyển qua retry queue có TTL, KHÔNG requeue ngay.
                    consumer.basicNack(deliveryTag, false, false);
                } else {
                    // Demo coi lần thứ ba là thành công; production phải
                    // commit nghiệp vụ và dedup eventId trước khi ACK.
                    consumer.basicAck(deliveryTag, false);
                    completed.countDown();
                }
            };

            consumer.basicConsume(
                    workQueue, false, callback,
                    tag -> System.err.println("Cancelled: " + tag));

            if (!completed.await(50, TimeUnit.SECONDS)) {
                System.err.println(
                        "Observation timeout: inspect queues, DLX and logs");
            }

            // Chỉ xóa các queue/exchanges lab của riêng lần chạy này.
            // Không dùng cleanup này trên topology production.
            topology.queueDelete(workQueue);
            topology.queueDelete(delayQueue);
            topology.exchangeDelete(mainExchange);
            topology.exchangeDelete(retryExchange);
        }
    }
}
```

Ví dụ cố ý dùng bộ đếm `AtomicInteger deliveries` trong RAM cho **một event synthetic**. Khi restart, giá trị đó sẽ reset; **không dùng làm retry budget production**. Với nhiều instances, payloads và DLX hops, lưu attempt state bền vững theo `(subscriber,eventId)` hoặc áp giới hạn broker đã kiểm chứng. Đồng thời phải xử lý kết quả publish UNKNOWN, DLX transfer safety và các lỗi channel/connection.

### Kỳ vọng khi chạy lab

```text
Delivery #1 -> basicNack(requeue=false)
  -> source dead-letters sang retry queue
  -> queue giữ khoảng TTL 10 giây
Delivery #2 -> basicNack(requeue=false)
  -> quay lại retry queue
  -> chờ tiếp
Delivery #3 -> business giả lập thành công -> basicAck
```

Không đòi Delivery #2 xảy ra **chính xác 10.000 ms** sau #1; TTL expiry và scheduling có thể trễ. Và nếu DELAY queue thiếu binding hoặc không sẵn sàng, **message có thể không quay về như mong đợi**. Ví dụ này minh họa cấu trúc delay, **không phải bộ khung production đầy đủ**.

## 14. Consumer Java Client production phải quyết định theo lỗi và attempt budget

Trong thực tế, mỗi message cần một khóa `eventId` ổn định và state retry/quarantine bền vững. Ví dụ sau là **pseudocode Java** để làm rõ thứ tự trách nhiệm:

```java
// Pseudocode: các service/exception là interface nghiệp vụ tự định nghĩa.
DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    String eventId = delivery.getProperties().getMessageId();

    try {
        // Đồng bộ và idempotent; transaction commit trước khi return.
        orderService.processIdempotently(eventId, delivery.getBody());
        channel.basicAck(tag, false);

    } catch (PermanentMessageException permanent) {
        // Transaction bền vững: quarantine record + reason + eventId.
        quarantineStore.persistOnce(eventId, delivery.getBody(), permanent);
        channel.basicAck(tag, false); // Đã có nguồn điều tra bền vững.

    } catch (RetryableDependencyException transientError) {
        // Retry ledger phải bền vững qua restart/multiple consumer instances.
        RetryDecision decision =
                retryLedger.recordFailureAndDecide(
                        "billing", eventId, transientError);

        if (decision.shouldRetry()) {
            // Điều kiện tiên quyết: SOURCE queue đã có DLX trỏ tới
            // retry-delay queue phù hợp, kiểm tra đủ điều kiện an toàn.
            channel.basicNack(tag, false, false);
        } else {
            quarantineStore.persistOnce(
                    eventId, delivery.getBody(), transientError);
            channel.basicAck(tag, false);
        }

    } catch (Exception unexpected) {
        // Không ACK, không requeue nóng vô hạn.
        // Báo động + pause lane; cần recovery policy có kiểm soát.
        alertAndPauseConsumer(consumerTag, unexpected);
    }
};
```

Trong ví dụ, `orderService`, `quarantineStore`, `retryLedger` và `alertAndPauseConsumer` là các thành phần phải tự hiện thực. Đặc biệt:

1. Nếu `quarantineStore.persistOnce(...)` thất bại, **không được ACK**. Với đoạn pseudocode giản lược, exception phát sinh ngay trong một `catch` không tự được xử lý bởi các `catch` bên cạnh; production cần outer failure handler và quyết định pause/close channel có kiểm soát.
2. `RetryDecision` phải xét **số lần thử tối đa, tuổi event, business deadline và loại lỗi**, không chỉ một counter trong RAM.
3. `basicNack(requeue=false)` chỉ tạo delayed retry nếu **DLX/queue đích đã được cấu hình và kiểm chứng**. Không có DLX sẽ có nguy cơ discard.
4. Khi channel/connection mất, ACK/NACK có thể không tới broker. Delivery có thể được giao lại; `persistOnce` và `processIdempotently` phải an toàn khi gọi lại.
5. Nếu giữ xử lý tuần tự theo aggregate, một event đang retry có thể gây gap cho event sau. Đó là vấn đề sequence gate, không phải do retryLedger tự giải quyết.
6. Callback nên tránh block lâu để ghi log/tracing nặng; các thao tác DB cần timeout và circuit breaker rõ ràng.

### Vì sao không thể chỉ tăng một counter trong message header?

Nếu app nhận M1, tự sửa header `retryCount=3` rồi `basic.nack(tag,false,true)`, broker **không tự thay body/properties đang lưu** theo sửa đổi cục bộ của ứng dụng. Muốn gửi message với headers mới, phải **publish một message mới** rồi giải quyết delivery gốc; việc này tạo cửa sổ mất/trùng nếu không có outbox/confirm/idempotency.

Với TTL + DLX, có thể dùng `x-death` để suy một phần lịch sử dead-letter; nhưng:

- `x-death` chỉ cập nhật khi message **được dead-letter**.
- Nó có thể gom count theo **queue và reason**, không tương ứng một-một với số lần service call.
- Một lần publisher republish mới tạo message instance khác, có thể thiếu lịch sử tương ứng.
- Việc thay đổi queue topology/retry stages làm cách diễn giải count phức tạp.
- Nếu retry diễn ra bên trong Spring Retry trong cùng listener invocation, bộ đếm DLX **không tăng cho mỗi lần thử nội bộ**.

Do đó **attempt budget ở cấp nghiệp vụ** nên có định nghĩa độc lập: mỗi lần gọi downstream có tính là attempt không, một delivery gồm mấy calls, và ai chịu trách nhiệm lưu state bền vững.

## 15. Spring AMQP: ngoại lệ có thể tự tạo hot requeue loop

Với Spring AMQP, cần đặc biệt phân biệt:

- **AMQP auto-ack/no-ack:** `autoAck=true` ở Java Client tương đương broker không chờ ACK cho mỗi delivery.
- **Spring `AcknowledgeMode.AUTO`:** container thường **ACK khi listener chạy thành công**, còn khi listener ném exception sẽ **reject/requeue theo error handler và cấu hình**.
- **Spring `AcknowledgeMode.MANUAL`:** listener gửi `basicAck/basicNack` trực tiếp với channel và delivery tag.
- **Spring `AcknowledgeMode.NONE`:** AMQP no-ack mode, không phù hợp với message quan trọng nếu xử lý có thể lỗi.

Spring listener container theo cấu hình phổ biến có thể **requeue một delivery khi listener throw exception** (đặc biệt với `defaultRequeueRejected=true`). Một listener luôn ném cùng exception có thể trở thành **hot loop mà code ứng dụng không hề gọi `basicNack` trực tiếp**.

### Mẫu dễ gây lỗi

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class UnsafeSpringConsumer {
    private final BillingClient billing;

    public UnsafeSpringConsumer(BillingClient billing) {
        this.billing = billing;
    }

    @RabbitListener(queues = "jobs.work")
    public void handle(OrderCreated event) {
        // Nếu Billing luôn lỗi và listener container requeue,
        // message có thể lặp lại gần như ngay.
        billing.createInvoice(event);
    }
}
```

`BillingClient` và `OrderCreated` là kiểu nghiệp vụ giả định. Muốn phân tích chính xác, cần xem Spring version, container factory, retry interceptor, `defaultRequeueRejected` và error handler (một số lỗi conversion/fatal được xử lý khác). **Không nên khẳng định mọi exception đều requeue trong mọi cấu hình.**

### Chặn immediate broker requeue bằng cấu hình container

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

Trong ví dụ Spring Boot này, khi listener cuối cùng bị reject do exception và không có override riêng, container **không yêu cầu requeue ngay**. RabbitMQ có thể đưa message sang DLX nếu queue nguồn được cấu hình; nếu **không có DLX**, message có nguy cơ **bị discard**. Vì vậy:

1. Provision đúng source queue → DLX → retry/DLQ trước khi đổi `default-requeue-rejected`.
2. Kiểm tra Spring retry/error handler và những exception yêu cầu requeue tường minh.
3. Xây retry budget, không biến hot loop thành **TTL loop vô hạn**.
4. Kiểm tra consumer idempotency và ACK chỉ sau business commit.

### Khi nào dùng `AmqpRejectAndDontRequeueException`?

Spring AMQP có `AmqpRejectAndDontRequeueException` để thể hiện rằng delivery nên bị reject **không requeue**, bất kể quyết định requeue mặc định của container ở các nhánh được hỗ trợ.

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class BoundedRetrySpringConsumer {
    private final BillingService billing;
    private final RetryLedger retryLedger;
    private final QuarantineStore quarantineStore;

    public BoundedRetrySpringConsumer(
            BillingService billing,
            RetryLedger retryLedger,
            QuarantineStore quarantineStore) {
        this.billing = billing;
        this.retryLedger = retryLedger;
        this.quarantineStore = quarantineStore;
    }

    @RabbitListener(queues = "retry.spring.work", ackMode = "AUTO")
    public void onMessage(org.springframework.amqp.core.Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        byte[] body = message.getBody();

        try {
            // Service tự thực hiện validation + idempotent business commit.
            billing.processIdempotently(eventId, body);
        } catch (PermanentMessageException permanent) {
            // Nếu lưu quarantine không thành công thì method throw;
            // container không được coi nghiệp vụ đã xử lý thành công.
            quarantineStore.persistOnce(eventId, body, permanent);
        } catch (TransientDependencyException transientError) {
            RetryDecision decision = retryLedger.recordFailureAndDecide(
                    "billing", eventId, transientError);

            if (!decision.shouldRetry()) {
                quarantineStore.persistOnce(eventId, body, transientError);
                return; // Return sau khi đã lưu quarantine bền vững.
            }
            // Source có DLX -> retry queue có delay đã provision.
            throw new AmqpRejectAndDontRequeueException(
                    "Retry via DLX with delay", transientError);
        }
    }
}
```

Các lớp `BillingService`, `RetryLedger`, `QuarantineStore`, `RetryDecision`, `PermanentMessageException` và `TransientDependencyException` là **contracts cần hiện thực trong dự án**, không phải built-in Spring. Mã minh họa cách **không requeue tức thì** đối với lỗi được phân loại và dùng **một nguồn attempt budget bền vững**.

**Quan trọng:** nếu logic kiểm tra trong `catch` ném tiếp lỗi khác (ví dụ database ghi retry ledger bị down), cấu hình `default-requeue-rejected=false` có thể reject không requeue và đưa message qua DLX; nhưng nếu DLX hỏng, vẫn có nguy cơ mất. Với nghiệp vụ rất quan trọng, cần policy an toàn hơn: giữ lỗi trong durable source/outbox, pause consumer có kiểm soát và đối soát trước ACK/discard.

### Cấu hình retry hữu hạn **bên trong** Spring listener

Một lựa chọn khác là Spring Retry interceptor với số lần hữu hạn:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 500ms
          multiplier: 2
          max-interval: 2s
```

Đây là ví dụ cấu hình Spring Boot phổ biến; kiểm tra thuộc tính/behavior theo version đang dùng. Khi áp dụng, một **listener invocation có thể chứa nhiều lần gọi handler** trước khi container cuối cùng reject. Retry này thường giữ consumer thread trong quá trình chờ, nên phù hợp với số lần và delay **ngắn, được giới hạn**.

**Tránh chồng hai cơ chế mà không tính tổng:** nếu mỗi lần delivery được Spring thử 3 lần rồi dead-letter qua retry queue để quay về tối đa 5 rounds, downstream có thể bị gọi tới **15 lần** cho cùng business event nếu không có budget dùng chung. Cần định nghĩa “attempt” ở một nơi rõ ràng và lập giới hạn total calls.

## 16. Spring AMQP: topology retry 10 giây

Topology Spring dưới đây dùng tên riêng `retry.spring.*` để không đụng queue demo Java Client. Khi listener ném `AmqpRejectAndDontRequeueException`, message được dead-letter từ work queue sang retry queue; khi hết TTL ở retry queue, nó quay lại exchange chính.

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
public class BoundedRetryTopology {
    @Bean
    DirectExchange retrySpringMain() {
        return new DirectExchange("retry.spring.main", true, false);
    }

    @Bean
    DirectExchange retrySpringDelay() {
        return new DirectExchange("retry.spring.delay", true, false);
    }

    @Bean
    Queue retrySpringWorkQueue() {
        return QueueBuilder.durable("retry.spring.work")
                .deadLetterExchange("retry.spring.delay")
                .deadLetterRoutingKey("wait")
                .build();
    }

    @Bean
    Queue retrySpringWaitQueue() {
        return QueueBuilder.durable("retry.spring.wait.10s")
                .ttl(10_000)
                .deadLetterExchange("retry.spring.main")
                .deadLetterRoutingKey("work")
                .build();
    }

    @Bean
    Binding bindWork(
            @Qualifier("retrySpringWorkQueue") Queue queue,
            @Qualifier("retrySpringMain") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("work");
    }

    @Bean
    Binding bindDelay(
            @Qualifier("retrySpringWaitQueue") Queue queue,
            @Qualifier("retrySpringDelay") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("wait");
    }
}
```

**Phải đọc đúng giới hạn của ví dụ:**

- Queue work và retry được khai báo durable nhưng **không tự khẳng định là quorum queues**. Queue type thực tế còn phụ thuộc cấu hình/default queue type của vhost; nếu muốn quorum, khai báo đúng từ đầu và đánh giá overhead.
- `QueueBuilder.ttl(10_000)` khai báo `x-message-ttl` cho queue retry. Production thường ưu tiên RabbitMQ **policy** để quản lý TTL/DLX, vì thay queue arguments có thể gây `406 PRECONDITION_FAILED` khi redeclare.
- Đây là **chu trình delay lặp được**; nếu consumer luôn ném lỗi và không có retry ledger/budget, message **vẫn có thể lặp vô hạn**, chỉ khác là có delay 10 giây.
- Có thể kết hợp thêm quarantine store hoặc parking queue sau max attempts.
- DLX routing sai hoặc target không khả dụng có thể làm mất message theo **at-most-once dead-lettering** mặc định; đặt tên queue “retry” không giải quyết được reliability.
- Consumer Spring phải được cấu hình message converter/schema/exception policy tương ứng với listener; không nên dùng `@RabbitListener` làm nơi tự động tạo topology bất nhất giữa nhiều pods.

## 17. DLQ/quarantine: điểm dừng có chủ đích của retry

**Poison message** không tự biến mất khi tách ra retry queue. Nếu cứ mỗi 10 giây chuyển message vòng quanh, tải đã giảm so với hot loop nhưng vẫn có thể tích lũy hàng triệu retry trong thời gian dài. Cần một **điểm dừng** theo retry budget.

Một contract quarantine gợi ý:

| Trường | Nội dung | Lý do |
| --- | --- | --- |
| `eventId` | ID business event ổn định | Dedup và replay |
| `subscriber` | Billing/Audit/Inventory | Một event có thể xử lý khác nhau ở từng subscriber |
| `firstFailureAt` | Thời điểm lỗi đầu | Đo tuổi lỗi |
| `lastFailureAt` | Thời điểm lỗi gần nhất | Điều tra progression |
| `attempts` | Số lần thử theo định nghĩa rõ | Retry budget |
| `errorCategory` | `TRANSIENT/PERMANENT/UNKNOWN` | Quyết định xử lý |
| `payloadReference` | Link tới bản payload được bảo vệ | Tránh dump dữ liệu nhạy cảm |
| `payloadHash` | Checksum/hash theo hợp đồng | Kiểm tra bản replay |
| `nextAction` | `REVIEW/FIX_CONFIG/REPLAY/SKIP` | Runbook/owner |
| `resolution` | Đã xử lý/không thể xử lý/được phép bỏ | Audit và reconciliation |

DLQ RabbitMQ chỉ giữ các messages đã được route thành công tới đó; một bảng quarantine DB có thể bổ sung độ bền/khả năng điều tra nhưng cũng cần transaction, backup, permissions, retention và cơ chế re-drive. Không xây “kho DLQ” bằng cách ghi cả body chứa token/password vào logs.

### Nguyên tắc replay

- Sửa nguyên nhân lỗi hoặc xác minh downstream đã phục hồi trước khi replay.
- Giữ `eventId` gốc, chỉ tạo **publish attempt ID mới**.
- Kiểm tra subscriber đã commit business effect chưa; timeout trước đó có thể đã thành công.
- Rate-limit replay; không đổ toàn bộ DLQ vào broker và tạo một **retry storm mới**.
- Với strict ordering, đảm bảo version gate/sequence không bị vi phạm.
- Ghi audit operator, reason, số lượng replay, kết quả confirmed/unknown và business completion.

## 18. Retry storm còn đến từ nhiều instance cùng phục hồi

Vòng lặp nóng có thể xuất hiện ngay cả khi **mỗi consumer riêng lẻ có delay**. Nếu 100 consumer instances đồng thời retry sau 5 giây kể từ một đợt outage, tất cả có thể cùng gọi API ở mốc phục hồi và khiến downstream **sập lần nữa** (*thundering herd*).

```mermaid
flowchart LR
    FAIL["Billing outage / 503"] --> A["Consumer group A"]
    FAIL --> B["Consumer group B"]
    FAIL --> C["Consumer group C"]
    A -->|"Retry đúng +5s"| BURST["Cùng lúc gọi Billing"]
    B -->|"Retry đúng +5s"| BURST
    C -->|"Retry đúng +5s"| BURST
    BURST --> FAIL2["Billing tiếp tục quá tải"]
    FAIL2 --> FAIL
```

Biện pháp:

- **Jitter** để phân tán thời điểm retry.
- **Rate limiter/token bucket** cho lưu lượng retry, có giới hạn cấp service và fleet.
- **Circuit breaker** để dừng gọi khi tỷ lệ lỗi cao; khi half-open, cho một số probes nhỏ trước khi mở lại toàn bộ.
- **Bulkhead**: giới hạn phần tài nguyên mà retry có thể chiếm, ưu tiên traffic mới/hợp lệ theo SLO.
- **Global concurrency** và giới hạn số pending attempts/bytes.
- **Phân biệt retry traffic với primary traffic** ở metrics và scheduler.
- **Backpressure về durable source/outbox**, không chất message vô hạn vào RAM.

Nếu 10 pods cùng có retry concurrency 30, tổng fleet có thể có tới **300 requests retry** song song dù mỗi pod nhìn “chỉ 30”. Cần tính capacity **toàn bộ cụm**, không chỉ local semaphore.

### Khi nào nên dừng toàn bộ consumer lane?

Một lỗi cấu hình ảnh hưởng mọi message (chẳng hạn database credentials vừa hết hạn) không được giải quyết bằng cách xử lý từng event rồi retry ngay. Có thể:

1. Mở circuit breaker hoặc pause listener container.
2. Giữ event trong source queue/outbox/durable retry store.
3. Cảnh báo owner và sửa secret/config bằng quy trình an toàn.
4. Thử một số synthetic/health probes.
5. Resume dần, áp rate cap và backoff.
6. Theo dõi backlog drain và business completion, không chỉ broker health.

**Tạm dừng lane khác với ACK bỏ message.** Khi lane bị pause, messages chưa ACK phải được xử lý theo lifecycle connection/channel và recovery policy đã kiểm chứng, không cố xóa backlog để làm metrics đẹp.

## 19. Quan sát vòng lặp nóng bằng metrics

| Tín hiệu | Cách đọc | Triệu chứng hot loop |
| --- | --- | --- |
| `deliver_get` / delivery rate | Số delivery/giây từ broker | Rất cao dù incoming unique events thấp |
| **Redelivery rate** | Broker giao lại delivery đã từng giao | Tăng cao liên tục |
| NACK/reject rate | Số acknowledgements âm từ consumers | Cao, thường tương ứng failure rate |
| `messages_ready` | Message sẵn chờ | Có thể thấp vì quay vòng nhanh |
| `messages_unacknowledged` | Delivery đang chờ ACK/NACK | Dao động nhanh, có thể luôn gần prefetch |
| `consumer_processing_seconds` | Thời gian xử lý/attempt | Rất thấp khi exception phát sinh ngay |
| `handler_failure_total` theo error category | Lỗi của consumer | Một loại lỗi lặp lại liên tục |
| `retry_attempts_total` | Số lần thực sự thử lại | Tăng nhanh không có thành công |
| `retry_inflight` và `retry_scheduled` | Attempt đang chạy/chờ | In-flight cao hoặc scheduled backlog tăng |
| `retry_budget_exhausted_total` | Event đã hết lượt retry | Tăng nếu downstream không phục hồi |
| `quarantine_events_total` | Event được giữ chờ điều tra | Tăng khi có poison messages |
| `outbox_oldest_event_age_seconds` | Tuổi event nguồn chưa hoàn thành | SLO nguy cơ vi phạm |
| Downstream 429/503/timeout rate | Phản hồi từ hệ thống đích | Có thể cho biết retry tự làm quá tải thêm |
| Broker CPU/network/disk/quorum health | Sức khỏe RabbitMQ | Tăng tải bất thường do redelivery |

Các tên metrics ứng dụng như `retry_attempts_total` là **đề xuất minh họa**, không mặc nhiên được RabbitMQ cung cấp nguyên tên. Dùng RabbitMQ Management/Prometheus khi có thể, đồng thời ghi **business outcome và event IDs** ở nguồn kiểm soát được.

### Retry amplification ratio

Một chỉ số hữu ích:

\[
\operatorname{RetryAmplification}
=\frac{\#\text{handler invocations trong cửa sổ quan sát}}
{\#\text{distinct business events được đưa vào scope trong cửa sổ}}
\]

Nếu 100 event duy nhất gây 10.000 lần handler invocation, ratio bằng **100 lần/event** theo mẫu đo được. Ratio cao với **business completion gần bằng 0** là chỉ báo rất mạnh của retry storm. Với events đi vào/ra cửa sổ quan sát khác nhau, cần định nghĩa cohort hoặc thời gian đủ trưởng thành để tránh diễn giải sai.

### Redelivery không phải toàn bộ retry

Không dùng `redelivered=true` làm **nguồn duy nhất** của retry rate:

- Publisher có thể gửi message mới cùng `eventId` vì confirm UNKNOWN.
- Retry qua DLX đưa message qua nhiều queues.
- Một consumer có thể gọi HTTP ba lần bên trong một delivery trước khi ACK/NACK.
- Một số delivery count metadata phụ thuộc queue type và RabbitMQ release.

Muốn biết **tác động nghiệp vụ**, phải đo actual downstream call attempts và distinct `(subscriber,eventId)` outcomes.

### Cách đặt labels an toàn

```text
Tốt:
  retry_attempts_total{service="billing",error_class="DEPENDENCY_503"}
  retry_budget_exhausted_total{event_type="order.created"}
  consumer_redelivery_total{queue_class="quorum"}

Không tốt:
  retry_attempts_total{event_id="evt-..."}
  retry_attempts_total{customer_email="a@example.com"}
```

Event IDs/PII không phù hợp làm nhãn time series có cardinality cao; dùng **log/tracing có retention/phân quyền** hoặc bảng đối soát để tra event cụ thể. Không ghi full payload, token hay stacktrace chứa dữ liệu nhạy cảm trên mỗi vòng retry.

## 20. Chẩn đoán: queue trống nhưng CPU và network tăng vọt

Giả sử đội trực ca thấy `jobs.work.messages_ready≈0` nhưng CPU consumer gần đầy, RabbitMQ delivery rate rất cao. Đừng tự kết luận queue khỏe hoặc thiếu message.

### Quy trình truy dấu theo thứ tự

1. **Xác định queue và vhost thật**, kiểm tra số consumer, queue type, prefetch và ack mode.
2. **Nhìn redelivery/reject/NACK rate**, không chỉ `ready`/`unacked`.
3. Lấy một mẫu log/traces có kiểm soát để xác định **cùng eventId** hay cùng loại exception lặp lại.
4. Xác định consumer có gọi `basic.nack(..., requeue=true)`, `basic.reject(...,true)` hoặc framework tự requeue khi listener exception không.
5. Kiểm tra downstream: 429/503, connection refused, circuit breaker, database credentials, schema errors.
6. **Ưu tiên giảm khuếch đại:** tạm pause consumer hoặc giới hạn retry rate, tránh scale thêm workers khi lỗi chưa được sửa.
7. Kiểm tra source queue có **DLX đúng** trước khi chuyển từ requeue true sang false.
8. Xem retry/DLQ queue và dead-letter strategy, kiểm tra queue đích/quorum/retention.
9. Đối soát event ID ở source of truth, processed-event DB và quarantine; đừng bỏ qua khả năng side effect đã commit trước timeout.
10. Khôi phục có kiểm soát với finite retries, jitter và idempotency; đo backlog drain/business SLO sau đó.

### Lệnh RabbitMQ hỗ trợ

```bash
# Trong vhost / (thay bằng vhost thực tế).
rabbitmqctl list_queues -p / \
  name type arguments messages_ready messages_unacknowledged consumers

# Kiểm tra consumer registrations và ACK mode/prefetch theo cột
# được RabbitMQ release hiện tại hỗ trợ.
rabbitmqctl list_consumers -p /

# Xem topology DLX và binding khi chuyển sang delayed retry:
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
rabbitmqctl list_policies -p /

# Tình trạng connection/cluster:
rabbitmqctl list_connections name state channels
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Các lệnh/cột khả dụng phụ thuộc RabbitMQ release và quyền vận hành. RabbitMQ Management UI/HTTP API và `rabbitmq_prometheus` có thể cho biểu đồ rate chi tiết hơn. Không dùng `purge` để ngắt hot loop trên queue nghiệp vụ nếu chưa đối soát/replay, vì sẽ **xóa dữ liệu thay vì chữa nguyên nhân**.

## 21. Ma trận lỗi và hành động

| Tình huống | Vì sao xảy ra | Không nên làm | Làm gì thay thế |
| --- | --- | --- | --- |
| HTTP 503 mọi lần, NACK requeue true | Broker lập tức redeliver | Tăng số consumer vô hạn | Circuit breaker, backoff, delay queue |
| JSON malformed mãi lỗi | Poison payload cố định | Retry mỗi 10 ms | Quarantine, sửa schema/producer |
| Spring listener liên tục throw | Container requeue theo error handler | Chỉ đổi `prefetch=1` rồi hy vọng | Kiểm tra error handler, finite retry và DLX |
| `basic.nack(tag,true,true)` nhiều delivery | Mọi unacked ≤ tag bị requeue | Dùng multiple khi chỉ một event lỗi | NACK một delivery `multiple=false` |
| Đổi thành `requeue=false` nhưng không có DLX | Message có thể discard | Coi đây là retry an toàn | Provision/test DLX hoặc durable quarantine |
| TTL retry queue thiếu binding quay về | Message có thể mất khi expire | Chỉ tăng TTL | Sửa topology và bảo vệ dead-letter transfer |
| Quorum đạt delivery limit | Message bị dead-letter/drop theo policy | Coi message đã xử lý thành công | DLQ, retry budget, đối soát |
| Payment API timeout nhưng đã charge | Retry tạo thanh toán trùng | Gọi lại bằng ID mới | Idempotency key/reconciliation |
| 100 pods retry cùng mốc | Thundering herd | Cùng một delay cố định | Jitter + fleet rate limiting |
| Một hot key kẹt nhiều events cùng shard | Head-of-line blocking | Tăng concurrency phá ordering | Sequence gate, pause/recover, reshard đúng hợp đồng |
| Quarantine DB down | Không có nơi lưu thất bại | ACK và log “bị lỗi” | Pause lane, giữ source/nguồn replay |
| Broker không nhận publish retry từ outbox | Kết quả UNKNOWN | Đánh dấu chắc chắn failed rồi tạo event ID mới | Publisher confirms, retry cùng eventId, dedup |
| Retry path đã hoạt động nhưng business completion thấp | Delay chưa sửa lỗi gốc | Tuyên bố hệ thống đã phục hồi vì queue depth thấp | Sửa downstream, đo outcomes và SLO |

## 22. Bài thực hành có kiểm soát

### Lab A — Tự tạo hot loop trong vhost cô lập

1. Tạo queue synthetic, một consumer `autoAck=false` và `prefetch=1`.
2. Consumer cố tình throw một lỗi giả lập ngay sau khi đọc message.
3. Trong callback, gọi `basicNack(tag,false,true)` tối đa trong khoảng thử nghiệm ngắn.
4. Đo số delivery và `redelivered`, CPU, queue ready/unacked.
5. Dừng consumer và dọn dữ liệu lab theo quy trình, không chạy trên production.

**Kết luận cần chứng minh:** `prefetch=1` không phải retry delay, và cùng một event vẫn được giao nhiều lần rất nhanh.

### Lab B — So sánh `requeue=true` với DLX retry 10 giây

1. Chạy `DelayedRetryLoopLab` ở vhost lab với đúng topology.
2. Giữ hai lần lỗi đầu, lần thứ ba thành công.
3. Ghi các mốc delivery, số lần called handler và DLQ/retry ingress.
4. So sánh với `basicNack(...,true)` trong điều kiện cùng một message synthetic.
5. Không đòi đúng 10 giây tuyệt đối vì TTL cleanup và scheduling.

### Lab C — Prefetch lớn gây khuếch đại

Chạy hai môi trường lab giống nhau, một với `prefetch=1` và một với `prefetch=50`, số consumer không đổi. Cho nhiều message cùng gặp lỗi và requeue ngay. Đo delivery/NACK rate, số unacked tối đa, CPU và latency event hợp lệ. Giải thích giới hạn của prefetch.

### Lab D — Permanent invalid payload

Gửi event thiếu trường bắt buộc cho consumer có schema validator. Chứng minh mọi retry bằng cùng payload vẫn lỗi; chuyển sang quarantine sau một số attempts hữu hạn, ghi reason, event ID, schema version và hash. Không lưu token/PII trong log.

### Lab E — Spring container mặc định và `default-requeue-rejected=false`

Trên hai queue/lab deployments khác nhau, chạy một `@RabbitListener` luôn throw exception. Một bên có requeue behavior, bên còn lại cấu hình không requeue và **DLX đúng**. Quan sát delivery rate và message cuối cùng. Kiểm tra error handler thực tế của Spring version đang dùng.

### Lab F — Spring Retry cộng broker retry

Đặt Spring Retry `max-attempts=3` và broker delayed retries với max rounds riêng. Đếm **số lần thực sự gọi downstream** cho cùng event; chứng minh tổng số calls có thể lớn hơn con số attempts tưởng như 3. Thiết kế một retry budget end-to-end để dừng đúng hạn.

### Lab G — Quorum delivery limit

Trên quorum queue lab, đặt delivery limit tường minh và DLX/target phù hợp. Cho consumer NACK requeue nhiều lần, quan sát delivery count và đường dead-letter/drop theo RabbitMQ release. Không dựa vào giá trị mặc định mà không kiểm chứng.

### Lab H — DLX thất bại trong retry cycle

Với TTL+DLX retry, tạo topology lab khác có binding sai từ retry queue quay về work. Cho message chạm TTL rồi đối soát nguồn/đích. Lặp lại với source quorum at-least-once nếu môi trường đủ điều kiện, quan sát pending và khả năng thử lại sau khi sửa binding.

### Lab I — Downstream 503 và circuit breaker

Mô phỏng endpoint trả 503 trong một khoảng thời gian. Thử hai kiến trúc: requeue tức thì và retry có circuit breaker + jitter + concurrency cap. Đo số request vô ích, thời gian downstream hồi phục và business completion.

### Lab J — Unknown outcome và idempotency

Mô phỏng API Billing đã commit invoice nhưng client nhận timeout. Cho consumer retry cùng `eventId` và idempotency key; chứng minh chỉ có **một invoice**, bất kể delivery/attempt lặp lại. So sánh với trường hợp sinh ID mới.

### Lab K — Thundering herd nhiều pods

Tạo 20 worker replicas trong môi trường test, tất cả gặp lỗi cùng thời điểm. Cho retry đồng loạt với fixed delay và sau đó retry có jitter/fleet rate cap. So sánh peak concurrent requests, p99 latency và tỷ lệ thành công.

### Lab L — Chứng minh quarantine có thể replay

Cho event vượt retry budget rồi vào durable quarantine. Sửa nguyên nhân lỗi, replay bằng event ID gốc và attempt ID mới, giới hạn rate; kiểm tra dedup, processed-event transaction và audit trail.

## 23. Câu hỏi tự kiểm tra

1. `basic.nack(tag,false,true)` có yêu cầu RabbitMQ chờ trước khi redeliver không?
2. RabbitMQ cố gắng đặt message requeue lại ở đầu, cuối hay vị trí nào trong queue?
3. Vì sao cùng message có thể được giao cho consumer khác và vẫn tiếp tục fail?
4. `basic.reject(tag,true)` khác `basic.nack(tag,true,true)` về phạm vi delivery thế nào?
5. Với `prefetch=1`, vì sao hot loop vẫn có thể xảy ra?
6. Queue `messages_ready=0` có chứng minh không có retry storm không?
7. Những tài nguyên nào bị tiêu tốn khi hàng nghìn redeliveries lặp mỗi giây?
8. Vì sao tăng consumer có thể làm downstream 503 khó phục hồi hơn?
9. Phân biệt transient, permanent, unknown outcome và poison message.
10. Nếu consumer gặp invalid JSON, delayed retry sau 10 giây có tự sửa được payload không?
11. NACK `requeue=false` sẽ đi đâu nếu source queue không cấu hình DLX?
12. Vì sao TTL retry queue không bảo đảm callback được gọi đúng sau N giây?
13. `x-death` có được cập nhật khi chỉ gọi `basic.nack(..., requeue=true)` không?
14. Quorum delivery limit có thay thế retry budget nghiệp vụ không?
15. Nếu quorum message đạt delivery limit mà DLX không có đích, chuyện gì có thể xảy ra?
16. Spring `acknowledge-mode: auto` có giống AMQP autoAck=true không?
17. Spring listener ném exception có thể requeue do thành phần cấu hình nào?
18. Vì sao `default-requeue-rejected=false` chỉ an toàn khi đường DLX/quarantine đã được kiểm chứng?
19. Spring Retry 3 lần kết hợp 5 DLX rounds có thể dẫn đến bao nhiêu cuộc gọi downstream?
20. Vì sao timeout payment cần idempotency key/reconciliation trước khi retry?
21. Jitter giải quyết vấn đề gì mà fixed delay đơn thuần không giải quyết?
22. `eventId` và `publish attemptId` nên thay đổi ra sao giữa các lần thử?
23. Khi quarantine store không khả dụng, có nên ACK nguồn rồi chỉ ghi log không?
24. DLQ depth bằng 0 có chứng minh chưa có message dead-letter không?
25. Các chỉ số nào giúp phân biệt hot loop với lượng traffic mới thực sự tăng?
26. Vì sao không dùng `eventId` và email làm Prometheus label?
27. Với strict per-key ordering, event V2 đang retry ảnh hưởng V3 thế nào?
28. Lúc replay một DLQ lớn, vì sao cần rate limit thay vì đẩy toàn bộ lại lập tức?

## 24. Tài liệu tham khảo chính thức

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.reject`, `basic.nack`, requeue positioning và redelivery.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn delivery chưa ACK và phân biệt với retry delay.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): lifecycle consumer, ack modes, consumer cancellation và timeouts.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject không requeue, retry loops, DLX routing, lịch sử `x-death` và nguy cơ transfer mất message.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, timing, queue expiration và delayed retry qua TTL.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit, poison message handling, at-least-once dead-lettering và quorum availability.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): lỗi mạng, redelivery, khả năng mất/trùng và phân biệt xử lý bền vững.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): broker tự điều tiết publishers, không phải retry delay cho consumer.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): quan sát queue, consumers, metrics và resource alarms.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java Client, delivery callbacks, channels và recovery.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): error handler, requeue/reject behavior và fatal exceptions.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, acknowledge modes và consumer behavior.
- [Spring AMQP — Resilience and Retry](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry interceptors, recovery và cấu hình xử lý lỗi.

## 25. Ghi nhớ

**Requeue liên tục tạo vòng lặp nóng vì `basic.nack/basic.reject` với `requeue=true` không chứa một thời gian chờ.** RabbitMQ có thể đưa message trở về gần đầu queue và giao lại gần như ngay lập tức. Khi lỗi downstream hoặc payload không thay đổi, các vòng nhận–lỗi–NACK chỉ lặp lại thất bại, tiêu tốn CPU, network, broker I/O, consumer threads, database connections và log volume, trong khi **business progress gần bằng 0**. `prefetch=1` và việc scale thêm consumers **không sửa được cơ chế này**.

**Retry đúng phải có tiêu chí.** Phân loại transient/permanent/UNKNOWN, áp finite attempts, max age/business deadline, exponential backoff với jitter, circuit breaker và rate cap. Có thể dùng DLX + TTL delay queue hoặc durable retry scheduler để không giữ thread consumer trong lúc chờ; nhưng phải kiểm tra DLX topology, default at-most-once transfer, quorum at-least-once khi hỗ trợ, retry budget và quarantine. **Chuyển từ `requeue=true` sang `requeue=false` mà không có DLX an toàn có thể chỉ thay một vòng lặp nóng bằng mất message âm thầm.**

Kết thúc mỗi delivery, **ACK chỉ sau business commit hoặc sau khi đã lưu quyết định quarantine bền vững**; khi ACK/confirm mất hoặc kết quả API chưa rõ, phải chấp nhận redelivery và dùng **event ID ổn định + idempotent consumer** để ngăn side effect trùng. Khôi phục có kiểm soát được chứng minh bằng **số business events xử lý thành công**, không chỉ queue depth giảm hay CPU hạ.
