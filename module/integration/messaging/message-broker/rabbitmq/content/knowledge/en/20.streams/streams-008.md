# Batching, credit và kiểm soát tải của Stream Protocol

Một hệ thống ghi lại mọi sự kiện đặt hàng có thể tạo hàng trăm nghìn bản tin mỗi giây. Dùng RabbitMQ Streams với **Stream Protocol** cho phép ứng dụng ghi dữ liệu theo dạng *append-only log*, lưu/đọc lại theo offset và tối ưu truyền tải theo lô (**batching**). Nhưng cấu hình `batchSize=1000`, tăng số **credits** hoặc bật nén Zstd mà không hiểu phạm vi từng tham số có thể làm tăng bộ nhớ, trì hoãn xác nhận, gây nghẽn consumer hoặc khiến hệ thống mất tính nhất quán khi retry.

Giả sử producer tạo 20.000 sự kiện/giây, consumer chỉ xử lý bền vững được 8.000 sự kiện/giây. Dù broker có đủ tốc độ ghi, **backlog sẽ tăng khoảng 12.000 sự kiện/giây**. Batching làm giảm overhead của mỗi request nhưng **không làm biến mất chênh lệch tốc độ**. Credit-based flow control ngăn từng phía gửi vô hạn theo cách riêng; retention, capacity, backpressure và lag monitoring vẫn cần một thiết kế hoàn chỉnh.

Bài thuộc chương **Streams**, module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` về xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, exchange/queue/binding/routing, Java và Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Ở đây ta tập trung vào **RabbitMQ Stream Protocol gốc** và **RabbitMQ Stream Java Client**, phân biệt rõ cơ chế của nó với AMQP 0-9-1/1.0 để có thể cấu hình và kiểm chứng tải một cách có bằng chứng.

**Mốc phiên bản:** phần API Java minh họa dựa trên hướng dẫn **RabbitMQ Stream Java Client 1.13.1** và mô tả Stream Plugin của **RabbitMQ 4.4** tại thời điểm biên soạn (28/11/2026). Defaults và API có thể đổi; khi áp dụng phải ghi exact RabbitMQ server/stream client release và đối chiếu [tài liệu chính thức](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/). Nội dung này là hướng dẫn thiết kế/lab, **không tuyên bố đã benchmark một cluster thực tế**.

## 1. Mục tiêu học tập

Sau bài này bạn có thể:

1. Giải thích các mức **producer frame batching**, **sub-entry batching**, **broker chunking** và vì sao chúng không đồng nghĩa.
2. Phân biệt **publisher-side flow control** (`stream.initial_credits`, `stream.credits_required_for_unblocking`), **client `maxUnconfirmedMessages`** và **consumer chunk credits**.
3. Nêu chính xác **1 consumer credit cho phép broker gửi 1 chunk**, trong khi một chunk có thể chứa một đến hàng nghìn messages.
4. Chọn `batchSize`, `batchPublishingDelay`, `subEntrySize`, `Compression` và `maxUnconfirmedMessages` theo throughput, latency, bytes, memory và recovery.
5. Giải thích vì sao **sub-entry batching có thể gây duplicates ngay cả khi stream producer deduplication được bật**; phân biệt với batching thông thường của publishing frame.
6. Dùng `ConsumerFlowStrategy.creditOnChunkArrival` và `creditWhenHalfMessagesProcessed`; gọi `context.processed()` đúng thời điểm.
7. Phân biệt **consumer credit** với **offset tracking** và **business commit**; thiết kế xử lý lỗi/đọc lại/idempotency.
8. Viết ví dụ Java Stream Client cho publisher/consumer với backpressure, asynchronous confirmations, bounded processing và benchmark.
9. Đọc các chỉ số xác định bottleneck là **publisher**, **broker/replication**, **network**, **consumer**, **offset lag** hay **compression CPU**.
10. Xây lab tuning từng tham số, fault injection và runbook ứng cứu khi credit cạn, memory tăng hoặc stream lag.

## 2. Trước hết: RabbitMQ Stream là log, không phải work queue thông thường

Stream có retention và offset. Khi một consumer đọc bản tin, nó **không xóa bản tin khỏi log** như hành vi phổ biến của classic/quorum work queue. Nhiều consumer groups có thể đọc lại các offsets độc lập. Retention/segment settings quyết định dữ liệu còn tồn tại bao lâu, **không phụ thuộc việc consumer đã đọc hay chưa**.

| Đặc tính | Classic/quorum work queue (AMQP 0-9-1 điển hình) | Stream với Stream Protocol |
| --- | --- | --- |
| Tổ chức dữ liệu | Message ready/unacked rồi ACK/reject; thường loại khỏi queue sau ACK | Append-only log + offsets, retention |
| Tiến độ consumer | Delivery ACK/NACK; prefetch giới hạn unacked deliveries | Offset/tracking; **consumer credits cấp theo chunk** |
| Cách broker truyền | AMQP deliveries | Stream protocol frames với chunks |
| Dùng lại message | Replay tùy DLX/requeue hoặc nguồn riêng | Đọc lại offset còn retention |
| Tối ưu high-throughput | Batching publish/confirm và topology riêng | Publishing frame batches, broker chunks, sub-entry batching/nén |
| Dữ liệu sau đọc | Thường được loại khi ACK | Vẫn ở stream đến retention/truncation |
| Quản lý thứ tự | Queue/order + concurrency/requeue | Offset order theo từng stream/partition; xử lý đa luồng vẫn có thể reorder business effects |

**Không dùng `channel.basicQos(50)` hoặc `RabbitListener` AMQP 0-9-1 làm ví dụ trực tiếp cho Stream Protocol credit.** Chúng thuộc giao thức và đường xử lý khác. Một stream có thể được truy cập qua các giao thức khác nhau, nhưng **lựa chọn protocol quyết định API và flow-control semantics**.

### Stream plugin và listener

RabbitMQ distribution có `rabbitmq_stream` plugin; phải enable nếu môi trường chưa bật. Stream Protocol thường dùng **TCP 5552** và TLS listener thường là **5551**; **AMQP 0-9-1 5672/5671 không phải cổng Stream Protocol**.

```bash
# Kiểm tra trên broker lab:
rabbitmq-plugins list -e
rabbitmq-diagnostics listeners

# Chỉ nếu operator được phép bật stream protocol trong môi trường lab:
rabbitmq-plugins enable rabbitmq_stream
```

Trên Kubernetes/managed broker, cần kiểm tra service port, TLS/advertised host/port, vhost permissions, kết nối tới stream leader để publish và node giữ replica để consume. Không dùng `guest/guest` từ lab trên Internet/production.

## 3. Ba lớp batching — cùng tên nhưng tác động khác nhau

```mermaid
flowchart LR
    APP["App events E1..E1000"] --> PF["Client publishing frames / batchSize"]
    PF --> SE["Optional sub-entry batching / subEntrySize > 1"]
    SE --> BR["Stream broker / append + replication"]
    BR --> CH[("Chunks trên disk và wire")]
    CH --> C["Consumer subscription / chunk credits"]
    C --> PROC["Per-message processing + offset checkpoint"]
```

| Lớp | Bên quyết định | Đơn vị | Điều chỉnh chính | Lưu ý |
| --- | --- | --- | --- | --- |
| **Publishing frame batching** | Stream client producer | Nhiều messages trong một publishing request/frame | `batchSize`, `batchPublishingDelay` | Giảm network/protocol overhead, có thể tăng thời gian chờ message lẻ |
| **Sub-entry batching** | Producer | Nhiều messages **trong một sub-entry** | `subEntrySize > 1` | Tối ưu throughput, thay đổi granularity của dedup và recovery |
| **Sub-entry compression** | Producer client + consumer client | Một nhóm sub-entries/messages | `compression` với `subEntrySize > 1` | Nén/giải nén ở client, tiết kiệm disk/network nhưng tốn CPU/heap |
| **Broker chunks** | Stream broker | Đơn vị lưu trữ và dispatch có thể chứa nhiều messages | Ingress/chunking do broker điều phối | **Một consumer credit tương ứng một chunk**, không một message |
| **Application processing batch** | Business consumer | N messages/transaction hoặc queue nội bộ | Batch commit size, worker pool | Không tự thay đổi Stream Protocol credit trừ khi feedback strategy tương ứng |

**Đừng suy `batchSize=100` nghĩa là broker gửi consumer đúng 100 messages mỗi credit.** Broker có thể kết hợp các publishers và ghi chunks với kích thước thực tế khác; một chunk có từ một đến vài nghìn messages tùy lưu lượng. Một consumer credit là quyền **dispatch một chunk**.

### Một phép thử tư duy

Giả sử producer gửi 1.000 messages:

```text
Producer:
  batchSize=100 -> có thể gom khoảng 10 publishing frames
  subEntrySize=1 -> mỗi message giữ một entry riêng

Broker:
  có thể gom nhiều publish frames thành các disk chunks
  (ví dụ chỉ minh họa: chunk#1=240 messages,
   chunk#2=260, chunk#3=500)

Consumer:
  initialCredits=2 -> broker có thể gửi 2 chunks đầu
  => ví dụ trên consumer nhận tổng 500 messages,
     chứ KHÔNG phải đúng 2 messages.
```

Các con số chunk 240/260/500 **chỉ để minh họa**; không phải một quy tắc broker cứ 100/250/500 messages là đóng chunk. Muốn đo thực tế phải dùng Stream PerfTest và metrics trên phiên bản cụ thể.

## 4. Publishing frame batching: giảm chi phí nhưng tăng chờ

Stream Java Client có các tham số producer (defaults theo hướng dẫn client 1.13.1):

| ProducerBuilder | Giá trị mặc định tài liệu | Ý nghĩa |
| --- | --- | --- |
| `batchSize` | **100** | Số messages tối đa tích lũy cho một frame/batch |
| `batchPublishingDelay` | **100 ms** | Khoảng chờ để đẩy batch khi chưa đủ size |
| `subEntrySize` | **1** | 1 tức không bật sub-entry batching |
| `compression` | `Compression.NONE` | Không nén sub-entry |
| `maxUnconfirmedMessages` | **10.000** | Giới hạn messages chưa confirmed ở phía producer Java |
| `confirmTimeout` | **30 s** | Thời gian client báo trạng thái xác nhận bị timeout |
| `enqueueTimeout` | **10 s** | Thời gian chờ enqueue khi producer đầy; sau đó callback nhận negative status |
| `retryOnRecovery` | **true** | Client có thể republish các messages unconfirmed sau recovery |

Đây là **defaults của Java Client được tham chiếu**, không phải thuộc tính cố định của Stream Protocol hay mọi thư viện Go/.NET/Python. `batchPublishingDelay` là khoảng tích lũy publish frames **không phải thời gian broker trì hoãn giao một message cho consumer**.

### Thời điểm flush thường do hai điều kiện

```text
Nếu queue in-memory đạt batchSize:
    tạo/gửi publishing frame (tùy scheduling của client)
Nếu chưa đạt batchSize và đến batchPublishingDelay:
    flush partial batch
```

Điều đó tạo đánh đổi:

- **Batch lớn:** overhead trên mỗi message thấp, thông thường throughput cao hơn dưới tải đều, nhưng lâu đầy ở ingress thấp; có thể tăng p99 latency/bộ nhớ.
- **Batch nhỏ:** ít chờ, phù hợp notifications cần phản hồi nhanh; overhead network/callback có thể cao hơn.
- **Delay quá ngắn:** nhiều tiny frames, CPU/network overhead tăng.
- **Delay quá dài:** event lẻ đợi lâu trong client, service shutdown trước flush có thể tăng cửa sổ UNKNOWN/outstanding.

**Không có một giá trị batchSize “tốt nhất”.** Đo thông lượng và latency trên các mức tải thưa, trung bình, bùng nổ; chọn size/delay có ý nghĩa theo SLO, không chỉ theo throughput cao nhất trong benchmark.

### Ví dụ thay đổi nhịp message

Với `batchSize=500`:

| Ingress | Thời gian lý thuyết để đủ 500 messages nếu đều | Điều kiện thực tế |
| --- | --- | --- |
| 50 msgs/s | 10 s | `batchPublishingDelay` có thể flush sớm hơn nhiều |
| 5.000 msgs/s | 100 ms | Size và delay có thể gần nhau |
| 50.000 msgs/s | 10 ms | Size thường đạt trước delay |

Công thức `batchSize / messageRate` chỉ ước lượng thời gian đầy batch khi tải đều, **không dự báo chính xác p99 end-to-end latency**; còn phụ thuộc JVM scheduling, compression, backpressure, broker disks/replication và consumer lag.

## 5. Sub-entry batching: tối ưu ở cấp *entry*

Khác với publishing frame batching, `subEntrySize > 1` gói **nhiều messages vào một sub-entry** của publishing frame. Một sub-entry sử dụng một publishing ID (trong bối cảnh dedup) và được ghi/đọc như một nhóm ở tầng storage, dù ứng dụng consumer vẫn nhận những messages riêng.

```text
Frame batching (batchSize=4, subEntrySize=1):
  Frame F1: [E1] [E2] [E3] [E4]

Sub-entry batching (batchSize=4, subEntrySize=2):
  Frame F1: [E1|E2] [E3|E4]
             slot1   slot2

Broker chunks:
  có thể chứa nhiều frames/sub-entries được append.
```

**Không bật sub-entry batching chỉ để được batching:** `batchSize` đã cho phép gom nhiều publish messages vào một frame ngay khi `subEntrySize=1`. Với workload cần **deduplication chính xác theo publishing ID**, giữ `subEntrySize=1` thường dễ kiểm soát hơn.

### Vì sao sub-entry có thể làm dedup kém hơn?

RabbitMQ Stream publisher dedup dựa vào **tên producer + publishing ID** tăng đơn điệu. Khi có nhiều messages trong một sub-entry, cả nhóm dùng một ID ở tầng lưu/khôi phục; nếu xác nhận mất hoặc retry giữa chừng, hệ thống không thể luôn phân biệt từng message thành công thất bại theo ID như khi mỗi message là một entry. Tài liệu Java Client nói rõ: **không bảo đảm loại bỏ duplicates khi dùng sub-entry batching**.

Ví dụ:

```text
E100..E109 -> sub-entry S (10 messages)
Broker có thể ghi cả S, nhưng confirm bị mất.
Producer recover rồi retry một phần/nhóm S.

Không được suy "producer có name nên mọi E100..E109
không thể trùng", vì dedup granularity đã thay đổi.
```

Sub-entry batching thường phù hợp event logging/analytics throughput cao, nơi **at-least-once + idempotent consumer** được chấp nhận, nhưng phải kiểm chứng integrity/duplicate windows theo phiên bản. Nếu mỗi event đại diện một giao dịch tài chính, hãy ưu tiên correctness + event ID/idempotency trước khi tối ưu nhóm.

## 6. Compression: tiết kiệm disk/network, đổi lấy CPU và độ trễ

Các lựa chọn theo Stream Java Client:

| Thuật toán | Gợi ý đánh đổi | Đặc điểm |
| --- | --- | --- |
| `NONE` | Baseline đơn giản, CPU thấp | Không tiết kiệm bytes bằng nén |
| `GZIP` | Nén thường tốt, CPU có thể cao | Có sẵn trong JDK |
| `SNAPPY` | Ưu tiên tốc độ nén/giải nén | Hữu ích khi CPU ràng buộc và payload lặp |
| `LZ4` | Cân bằng throughput/ratio theo workload | Phụ thuộc codec hỗ trợ trên client |
| `ZSTD` | Cân bằng compression ratio và tốc độ, thường mạnh với payload giống nhau | Có chi phí CPU/heap, thư viện codec phù hợp |

**Nén sub-entry chạy ở client**: publisher nén nhiều messages trong một nhóm, broker lưu bytes đã nén; consumer library giải nén nhóm để trả messages cho ứng dụng. Server không tự giải nén từng event rồi “nén lại cho từng consumer”.

### Đặc điểm của payload quyết định hiệu quả

- JSON cùng schema, trường lặp nhiều → thường có lợi khi nhóm rồi nén.
- Payload đã nén (JPEG, gzip JSON, Protobuf dữ liệu entropy cao) → ít lợi hơn.
- Payload rất nhỏ nhưng traffic thấp → thêm chờ batch có thể tệ hơn tiết kiệm bytes.
- Payload nhạy cảm, multi-tenant → cân nhắc boundary của nén, tránh trộn secrets khác trust domain trong cùng nhóm nếu threat model quan tâm side channels.
- Codec không có trong một client platform khác → có thể đọc stream thất bại nếu client ấy không hỗ trợ sub-entry compression; **kiểm tra interoperability** trước khi bật trên shared stream.

**Không có “compression miễn phí”**: đồng thời đo publisher CPU, consumer CPU, heap, bytes out/in, storage growth và p95/p99 latency.

### Tại sao cần size guardrails?

Một nhóm nén nhỏ có thể giải nén thành dữ liệu lớn. Java Stream Client cung cấp các giới hạn cho **uncompressed sub-entry batch** và tổng uncompressed dữ liệu trong chunk, tùy API/release; broker cũng có giới hạn tương ứng. Nếu broker chấp nhận nhóm lớn hơn consumer limit, producer có thể gửi thành công nhưng consumer lại **liên tục thất bại khi giải nén**. Trước khi nâng giới hạn hãy kiểm tra cả publisher, broker, consumer, heap và codec; không chỉ nâng `stream.frame_max`.

## 7. Credit ở phía publisher: bảo vệ broker

Stream Protocol có **publisher flow control** dành cho các kết nối đang publish quá nhanh. Vì broker phải **ghi và replicate** những messages nhận vào stream, nó cần giới hạn số message còn **outstanding/unconfirmed**. Đây là cơ chế bảo vệ broker, không phải số message mà consumer được phép xử lý.

Theo [RabbitMQ Stream Plugin — Flow Control](https://www.rabbitmq.com/docs/stream#flow-control), các tùy chọn broker (RabbitMQ 4.4):

| Cấu hình broker | Default được tài liệu nêu | Phạm vi |
| --- | ---: | --- |
| `stream.initial_credits` | **50.000** | Số unconfirmed publisher messages trước khi connection bị block |
| `stream.credits_required_for_unblocking` | **12.500** | Mức confirmations cần để cho phép publisher connection tiếp tục |

Ví dụ cấu hình broker **chỉ minh họa trong `rabbitmq.conf` khi đã benchmark**:

```ini
# RabbitMQ Stream Protocol producer flow control.
# Không dùng các giá trị này như khuyến nghị chung.
stream.initial_credits = 100000
stream.credits_required_for_unblocking = 25000
```

Tài liệu cảnh báo giá trị cao hơn có thể nâng throughput **đổi lại mức sử dụng memory cao hơn, thậm chí gây broker crash** trong tình huống bất lợi. Giá trị thấp có thể giúp cluster có nhiều publishing connections tốc độ vừa phải hoạt động ổn định hơn.

**Đặc biệt:** hai cấu hình trên **chỉ áp dụng cho publishers, không điều khiển consumer chunk credits**. Nếu consumer hết credit và không nhận message nữa, đổi `stream.initial_credits` từ 50.000 lên 100.000 **không chữa được**.

### Luồng publisher khi chạm credit ceiling

```mermaid
sequenceDiagram
    participant P as Stream producer connection
    participant B as RabbitMQ stream broker
    participant D as Disk + replicas
    P->>B: Publish batches E1..EN
    B->>D: Persist/replicate messages
    Note over B: Outstanding unconfirmed tăng
    B-->>P: Khi credit budget hết: block producer ingress
    D-->>B: Committed/confirmed entries
    B-->>P: Publisher confirmations
    Note over B: Đủ confirmations để unblocking
    B-->>P: Cho phép publishing tiếp tục
```

Credit ceiling và unblock threshold giúp tránh publisher ăn hết memory của broker khi storage/replication chậm. Broker có thể có **những giới hạn khác** như memory/disk alarms, frame size và connection constraints. Không giả định nâng credit sẽ vượt được các resource alarms.

### Kiểm tra bottleneck thực tế

| Quan sát | Khả năng | Cần xác minh thêm |
| --- | --- | --- |
| Outstanding unconfirmed tăng, confirm p99 tăng | Broker replication/disk hoặc leader đang chậm | Disk latency, stream replicas, alarms, leader changes |
| Connection thường xuyên bị block/flow-controlled | Publish vượt năng lực persist hoặc credit hạn hẹp | Throughput broker, credit defaults, producers count |
| Client `Producer#send` block trước khi broker credit ceiling | **Client-side `maxUnconfirmedMessages`** chạm ngưỡng | In-flight Java Client và callback rate |
| Publish tốt nhưng consumer lag tăng | Downstream đọc/xử lý chậm | Consumer credits, processing latency, offset checkpoints |
| Compression CPU cao dù network nhẹ | Codec/sub-entry quá tốn CPU | Codec ratio, encode/decode time |

Không dùng một biểu đồ ingress throughput để xác định ngay bottleneck; phải xem **số messages chưa confirmed**, confirmation latency, broker persistence/replication và consumer lag cùng thời điểm.

## 8. Giới hạn phía Java producer: `maxUnconfirmedMessages` không phải broker credit

Java Stream Client có tham số `ProducerBuilder.maxUnconfirmedMessages(...)` (default tài liệu **10.000**) để giới hạn **số messages đã enqueue/publish nhưng chưa được xác nhận** ở mức producer object. Khi đạt giới hạn, `Producer#send` có thể block chờ có chỗ; `enqueueTimeout` kiểm soát thời gian chờ và có thể dẫn đến negative confirmation callback.

Đây là **một hàng rào bảo vệ phía ứng dụng**, khác với `stream.initial_credits` của broker.

```text
Application / Stream Java Client:
  Producer.maxUnconfirmedMessages = 2000
     |
     v
  Memory/inflight + publishing frames + confirm callbacks
     |
     v
RabbitMQ Stream Protocol connection:
  stream.initial_credits = 50000 (server default)
     |
     v
  Stream leader -> replicas/disk
```

Trong một benchmark chỉ có **một producer** và không có bottleneck khác, client limit 2.000 có thể chặn trước server credit 50.000. Nhưng nếu có **nhiều producer objects chia sẻ một Stream connection**, tổng outstanding của chúng có thể làm server flow-control phát huy trước; **không lấy `min(2000,50000)` làm quy tắc tuyệt đối cho mọi topology**.

### Tính ngân sách messages và bytes

Một ước lượng hữu ích cho lượng dữ liệu logic đang chờ:

\[
\operatorname{inflightPayloadBytes}
\approx
\operatorname{outstandingMessageCount}
\times \operatorname{meanPayloadBytes}
\]

Ví dụ giới hạn 2.000 messages, payload trung bình 4 KiB:

\[
2000 \times 4096 = 8{,}192{,}000 \text{ bytes}
\approx 7{,}81\ \text{MiB}
\]

Đây chỉ là payload, **không** gồm Java objects, callbacks, encoded frames, Netty buffers, retained copies, TLS, compression workspaces, metadata và heap overhead. Nếu payload dao động từ 0,5 KiB đến 2 MiB, **chỉ giới hạn message count chưa đủ để bảo vệ memory**; cần byte-based budget và max individual message size.

### Vì sao producer callback cũng là phần của backpressure?

Hàm confirmation callback thường chạy trên những thread xử lý kết nối/client. Nếu callback ghi DB chậm hoặc blocking HTTP:

- Publisher confirmations không được xử lý nhanh như mong muốn.
- In-flight table giữ entries lâu hơn, `maxUnconfirmedMessages` dễ đạt trần.
- Client connection/Environment có thể trì trệ.
- Latency bị ghi nhầm là “broker chậm” trong khi bottleneck là callback CPU/I/O.

**Quy tắc:** callback nên ghi metric/mark nhẹ, hoặc đẩy việc xử lý bền vững vào một executor/hàng đợi **có giới hạn**. Không dùng unbounded async task queue chỉ để làm `send` không block.

## 9. Credit ở phía consumer: 1 credit = **1 chunk**

Theo [RabbitMQ Stream Plugin — Consumer Credit Flow](https://www.rabbitmq.com/docs/stream#consumer-credit-flow), khi consumer subscribe, client cấp một số **initial credits**. Broker trừ một credit **mỗi khi gửi một chunk**, sau đó dừng dispatch khi subscription không còn credit.

Một chunk là đơn vị broker lưu và truyền, có thể bao gồm **từ một đến vài nghìn messages** tùy ingress. Vì vậy:

\[
\operatorname{maxChunksDispatchableBeforeTopup}
=\operatorname{initialCredits}
\]

không phải:

\[
\operatorname{maxMessagesDispatchableBeforeTopup}
=\operatorname{initialCredits}
\]

### Ví dụ minh họa

```text
Subscription initial credits: 5
Broker chunks:
  C1 = 120 messages
  C2 = 300 messages
  C3 = 250 messages
  C4 = 10 messages
  C5 = 800 messages

Broker có thể dispatch 5 chunks:
  total = 1480 messages
  credits remain = 0

Nếu consumer/client không cấp thêm credit:
  broker dừng gửi chunks mới cho subscription này.
```

Đây chỉ là ví dụ số học, không phải một cấu hình chunk size cố định. Khi consumer xử lý chậm, số messages **đã đến JVM nhưng chưa commit nghiệp vụ** có thể lên tới hàng nghìn dù initial credits chỉ bằng 5.

### Credit lifecycle

```mermaid
sequenceDiagram
    participant C as Stream Consumer Client
    participant B as Broker stream subscription
    participant APP as Business handler
    C->>B: Subscribe(initialCredits = 3)
    B-->>C: Chunk #1 (credit -> 2)
    B-->>C: Chunk #2 (credit -> 1)
    C->>APP: Decode messages in received chunks
    APP-->>C: Processing progress / processed()
    C->>B: Credit replenishment per strategy
    B-->>C: Chunk #3 and more (as credits allow)
```

**Không phải ứng dụng buộc phải gửi một credit cho mỗi message xử lý.** Chính sách bổ sung credit hoạt động **ở mức chunk**, được Java client mô tả bằng `ConsumerFlowStrategy`. Một chiến lược cấp credit khi **chunk vừa đến** thiên về throughput, trong khi chiến lược chỉ cấp khi **một phần messages đã xử lý** cho phép kiểm soát tiến độ gần hơn.

### Default và custom flow strategy trong Java Client

Hướng dẫn Java Stream Client 1.13.1 ghi:

| Consumer setting | Default theo tài liệu | Ý nghĩa |
| --- | --- | --- |
| `flow.initialCredits` | **10** | Số chunks được phép nhận ban đầu |
| `flow.strategy` | `ConsumerFlowStrategy.creditOnChunkArrival(10)` | Cấp credit khi chunk mới đến theo strategy |
| `ConsumerFlowStrategy.creditWhenHalfMessagesProcessed()` | Không phải mặc định | Cấp thêm credit khi đã gọi `processed()` cho khoảng một nửa messages của chunk |
| `ConsumerFlowStrategy.creditOnProcessedMessageCount(...)` | Tùy chọn | Điều tiết theo tỷ lệ messages processed trong chunk |
| `ConsumerFlowStrategy.creditEveryNthChunk(...)` | Tùy chọn | Cấp credits theo nhóm chunks |

Các chiến lược này là **API thư viện**, không phải cấu hình `rabbitmq.conf`. RabbitMQ Stream Plugin không có một broker setting giống `basic.qos(prefetch)` để tự động đổi cách consumer trả credit.

### Điểm cảnh báo với default strategy

Khi xử lý đồng bộ nhanh, default credit-on-arrival có thể giữ throughput tốt. Nhưng nếu callback `messageHandler` chỉ **submit công việc vào executor rồi return ngay**, Java client có thể tiếp tục nhận chunks, trong khi worker pool/DB đã quá tải:

```java
// Anti-pattern: không có giới hạn task queue/không feedback processing.
messageHandler((context, message) -> {
    executor.submit(() -> slowDatabaseWrite(message));
    // Callback return ngay, không có feedback đúng tiến độ.
});
```

Giải pháp là **bounded work queue** và credit strategy dựa trên `context.processed()` hoặc cơ chế tương đương của client, gọi **một lần sau khi processing đã hoàn tất an toàn**. Không tăng `initialCredits` vô hạn để “khắc phục” consumer lag — việc đó có thể chỉ chuyển backlog từ broker sang JVM heap.

## 10. `processed()`, offset tracking và ACK là **ba việc khác nhau**

Đây là điểm rất quan trọng:

| Thao tác | Ý nghĩa | Không đồng nghĩa |
| --- | --- | --- |
| `context.processed()` | Thông báo cho **client flow strategy** rằng ứng dụng đã xử lý xong message để điều tiết credit | Không tự là transaction DB commit, không thay thế stored offset |
| `context.storeOffset()` | Yêu cầu ghi checkpoint offset cho consumer có tên và tracking strategy phù hợp | Không phải AMQP `basic.ack` xóa message khỏi stream |
| Business DB commit | Event được áp dụng/idempotently recorded | Không mặc định khiến broker cập nhật offset/credit |
| AMQP 0-9-1 `basic.ack` | Xác nhận delivery trên work queue/channel | **Không** phải Stream Protocol consumer flow credit |
| Consumer credit replenishment | Cho phép broker gửi chunk tiếp | Không chứng minh mọi message trong các chunk trước đã commit |

**RabbitMQ Streams không xóa message khỏi log khi một consumer gọi `processed()` hoặc store offset.** Consumer có thể đọc lại offset nếu retention còn. Khi checkpoint offset chậm hơn last committed business event, ứng dụng có thể nhận lại message đã xử lý — **idempotency vẫn bắt buộc**.

### Nguyên tắc offset

- Với consumer không cấu hình offset, mặc định thường bắt đầu ở `OffsetSpecification.next()`: chỉ những messages xuất hiện sau lúc subscribe, nên một lab muốn đọc dữ liệu đã có cần `first()` hoặc offset cụ thể.
- `storeOffset()` là checkpoint **sau business commit** nếu dùng manual tracking; tránh lưu offset vượt quá các events chưa commit nếu xử lý song song.
- Offset trong RabbitMQ Stream **không bảo đảm liên tiếp từng message** vì các record hệ thống/tracking cũng có offsets; đừng dùng `offset % 1000 == 0` để giả định đúng 1.000 messages.
- Offset được lưu có thể chậm hơn last processed event; replay sẽ tạo duplicate deliveries hợp lệ.
- Khi stream retention xóa dữ liệu cũ, một offset checkpoint quá cũ **không thể khôi phục message đã bị truncate**; phải có retention/lag SLO phù hợp.

### “Processed” nên gọi khi nào?

Với `creditWhenHalfMessagesProcessed()`, **đừng gọi `processed()` trước DB commit**. Nếu làm vậy, flow strategy tưởng ứng dụng đủ capacity và xin thêm chunks, trong khi DB đang chậm/transaction chưa xong.

Ngược lại, nếu ứng dụng **không bao giờ gọi `processed()`** khi dùng strategy đếm processed, credits sẽ dần cạn và consumer có thể **ngừng nhận message** dù broker và network hoàn toàn khỏe. Sau lỗi DB, cần xử lý retry/quarantine/pause **rõ ràng**, không âm thầm “bỏ processed” rồi chờ vô hạn.

## 11. So sánh các khái niệm credit hay bị nhầm

| Cơ chế | Giao thức/bên | Đơn vị | Điều khiển |
| --- | --- | --- | --- |
| `stream.initial_credits` | RabbitMQ Stream broker → publishers | Outstanding **messages** chưa confirmed | Bảo vệ broker ghi/replicate |
| `ProducerBuilder.maxUnconfirmedMessages` | Java Stream Client producer | Unconfirmed **messages** trên producer | Bảo vệ client memory/in-flight |
| Stream consumer `initialCredits` | RabbitMQ Stream subscription | **Chunks** | Bảo vệ đường dispatch đến consumer |
| Stream `ConsumerFlowStrategy` | Java Stream Client | Theo arrival/processed chunk progress | Khi nào cấp credits thêm |
| AMQP 0-9-1 `basic.qos(prefetch)` | Work queue/channel/consumer | Unacked deliveries | Không dùng để cấu hình Stream Protocol credit |
| AMQP 1.0 `link-credit` | AMQP 1.0 receiver/link | Messages | **Khác giao thức**, không đồng nghĩa chunk credits của Stream Protocol |
| TCP receive window | Operating system/socket | Bytes | Không đủ để bảo vệ business work queue khi handler submit async |

**Không sao chép ví dụ AMQP 1.0 một credit = một message** vào bài Stream Protocol. Mặc dù Stream Protocol dùng **định dạng message AMQP 1.0**, nó là **giao thức binary riêng**, và consumer credit tính theo **chunk**.

## 12. Dùng Java Stream Client: producer có batching và bounded inflight

Các ví dụ sau dựa vào [RabbitMQ Stream Java Client stable reference](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/) phiên bản 1.13.1. Chúng dùng Stream Protocol **5552**, không phải `com.rabbitmq.client.Channel` của AMQP 0-9-1.

### Chuẩn bị môi trường lab

Đảm bảo broker lab có stream plugin, quyền vhost và stream mới. Lệnh tạo stream qua Java Client:

```java
import com.rabbitmq.stream.Environment;

public final class StreamLabSetup {
    public static void main(String[] args) {
        // Chỉ dùng localhost/guest với broker LAB trên máy riêng.
        try (Environment environment = Environment.builder()
                .uri("rabbitmq-stream://guest:guest@localhost:5552/%2f")
                .build()) {
            environment.streamCreator()
                    .stream("lab.stream.flow.008")
                    .create();
        }
    }
}
```

Nếu stream đã tồn tại, command create có thể không idempotent theo thông số/phiên bản. Trên shared dev broker phải dùng tên riêng theo `runId` hoặc quản lý lifecycle qua IaC. **Không xóa stream có dữ liệu người khác để làm lại lab**.

### Producer độc lập với frame batching, giữ `subEntrySize=1`

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Producer;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedStreamProducerLab {
    public static void main(String[] args) throws Exception {
        final int count = 1_000;
        final String runId = UUID.randomUUID().toString();

        try (Environment environment = Environment.builder()
                .uri("rabbitmq-stream://guest:guest@localhost:5552/%2f")
                .build()) {
            Producer producer = environment.producerBuilder()
                    .stream("lab.stream.flow.008")
                    .batchSize(256)
                    .batchPublishingDelay(Duration.ofMillis(20))
                    .subEntrySize(1) // không gom nhiều messages vào 1 entry
                    .maxUnconfirmedMessages(2_048)
                    .enqueueTimeout(Duration.ofSeconds(3))
                    .confirmTimeout(Duration.ofSeconds(15))
                    .retryOnRecovery(true)
                    .build();

            CountDownLatch done = new CountDownLatch(count);
            AtomicInteger confirmed = new AtomicInteger();
            AtomicInteger notConfirmed = new AtomicInteger();

            try {
                for (int i = 0; i < count; i++) {
                    final String eventId = runId + "-" + i;
                    byte[] bytes = ("{\"eventId\":\"" + eventId
                            + "\",\"sequence\":" + i + "}")
                            .getBytes(StandardCharsets.UTF_8);

                    // Mỗi lần send cần messageBuilder mới.
                    producer.send(
                            producer.messageBuilder()
                                    .addData(bytes)
                                    .build(),
                            status -> {
                                // Callback ngắn, tránh blocking I/O.
                                if (status.isConfirmed()) {
                                    confirmed.incrementAndGet();
                                } else {
                                    notConfirmed.incrementAndGet();
                                }
                                done.countDown();
                            });
                }

                boolean allCallbacks =
                        done.await(40, TimeUnit.SECONDS);
                System.out.println(
                        "run=" + runId
                        + " callbacksDone=" + allCallbacks
                        + " confirmed=" + confirmed.get()
                        + " negativeOrTimeout=" + notConfirmed.get());
                if (!allCallbacks || notConfirmed.get() != 0) {
                    System.err.println(
                            "Do NOT mark all source events delivered");
                }
            } finally {
                producer.close();
            }
        }
    }
}
```

**Những giới hạn của ví dụ:**

- Stream `lab.stream.flow.008` phải tồn tại trước khi chạy.
- Message có eventId trong JSON body để consumer lab có thể kiểm tra; producer này **chưa dùng tên `.name(...)` và publishing ID bền vững** nên chưa bật dedup của stream ở phía broker.
- Callback negative có thể biểu thị nhiều lý do: enqueue timeout, confirm timeout, broker error, recovery. **Không kết luận “broker chắc chắn không nhận message” chỉ từ callback negative/timeout**.
- `done.await` kết thúc với `false` nghĩa là còn messages có kết quả chưa biết. Đừng xóa source outbox chỉ vì đã gọi `send` đủ 1.000 lần.
- Để chứng minh không mất event khi restart, phải persist `runId`, `eventId` và payload ngoài JVM (outbox hoặc source registry).
- Trong production, callback nên ghi kết quả qua một durable/at-least-once status worker có kiểm soát, không dùng mỗi `AtomicInteger` nằm trong RAM.
- Đừng đóng producer ngay sau khi submit mà không chờ callbacks hoặc có recovery strategy; đó sẽ làm tăng cửa sổ outstanding/UNKNOWN.
- Producer nên là object **long-lived**, không tạo một producer mới cho mỗi event.

### Tại sao ví dụ chọn `batchSize=256` và `maxUnconfirmed=2048`?

Đó là **giá trị lab gợi ý để dễ tạo áp lực và đo hiệu quả**, không phải tuning mặc định chung. Nếu source gửi 20.000 events/giây và mỗi confirmation trung bình 100 ms, số outstanding theo Little's Law xấp xỉ:

\[
\operatorname{outstanding}\approx
\operatorname{acceptedRate}\times
\operatorname{confirmLatency}
=20{,}000\times0.1=2{,}000
\]

Giới hạn 2.048 sẽ gần đầy; bất kỳ tail-latency spike nào cũng có thể làm `send` chặn. Muốn tăng headroom phải xét **heap và broker capacity**, không đơn giản nâng lên 1.000.000 messages.

## 13. Bật sub-entry batching và nén trong producer Java

Với workload synthetic nhiều records nhỏ có schema giống nhau, thử cấu hình thứ hai:

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Producer;
import com.rabbitmq.stream.compression.Compression;

import java.time.Duration;

public final class CompressedStreamProducerLab {
    public static Producer build(Environment environment) {
        return environment.producerBuilder()
                .stream("lab.stream.flow.008")
                .batchSize(256)
                .batchPublishingDelay(Duration.ofMillis(20))
                .subEntrySize(16)
                .compression(Compression.ZSTD)
                .maxUnconfirmedMessages(2_048)
                .build();
    }
}
```

Để so sánh công bằng:

1. Dùng **cùng bộ payloads**, phân phối kích thước và source rate.
2. Đo cấu hình A: `subEntrySize=1`, `Compression.NONE`.
3. Đo cấu hình B: `subEntrySize=16`, `Compression.NONE` để tách lợi ích của sub-entry khỏi compression.
4. Đo cấu hình C: `subEntrySize=16`, `Compression.ZSTD` và so sánh GZIP/SNAPPY/LZ4 nếu client có codec.
5. Tính **unique events confirmed**, persisted/consumed, compression ratio và CPU/heap.
6. Mô phỏng reconnect khi có unconfirmed để đo duplicates/recovery; **deduplication không được bảo đảm khi bật sub-entry**.

Nếu dữ liệu chủ yếu đã nén, Zstd có thể tốn CPU mà không giảm network đáng kể. Nếu các consumers dùng nhiều ngôn ngữ, xác minh **codec support của toàn bộ clients** trước khi thay producer trên stream chung.

### Chú ý adaptive/dynamic batching

Một số phiên bản Stream Java Client có `dynamicBatch(boolean)` nhưng API hiện có đánh dấu **deprecated** và tài liệu mô tả cách client thích ứng với mức ingress để giảm latency khi lưu lượng thấp. Vì vậy `batchSize` và `batchPublishingDelay` mô tả **trần/khoảng điều tiết**, không phải lời hứa “mọi frame đúng 256 messages và đợi chính xác 20 ms”. Hãy đo ở client version thực tế, không dùng model lý thuyết để giả định mọi chunk giống nhau.

## 14. Java consumer: credit khi chunk đến và credit khi xử lý tiến triển

### Trường hợp đồng bộ, handler rất nhanh

Nếu callback chỉ thực hiện một thao tác tính toán nhẹ không blocking, default flow strategy cấp credit khi nhận chunk thường đủ tốt. Ví dụ:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

import java.nio.charset.StandardCharsets;

public final class FastStreamConsumerLab {
    public static void main(String[] args) throws Exception {
        try (Environment environment = Environment.builder()
                .uri("rabbitmq-stream://guest:guest@localhost:5552/%2f")
                .build()) {
            Consumer consumer = environment.consumerBuilder()
                    .stream("lab.stream.flow.008")
                    .offset(OffsetSpecification.first())
                    .messageHandler((context, message) -> {
                        byte[] bytes = message.getBodyAsBinary();
                        // LAB: chỉ demo đọc; log từng record
                        // sẽ làm sai throughput benchmark.
                        if (bytes.length == 0) {
                            throw new IllegalStateException("Empty payload");
                        }
                    })
                    .build();

            // Chạy trong lifecycle được điều phối bởi lab.
            Thread.sleep(5_000);
            consumer.close();
        }
    }
}
```

Ví dụ đọc **từ offset đầu tiên còn retention** bằng `first()`; **không có `name` và offset tracking**, nên mở lại có thể đọc lại từ đầu. Nó không minh họa business processing durability; chỉ kiểm tra kết nối/decoder/throughput, không dùng làm ứng dụng production.

### Trường hợp xử lý DB chậm hoặc bất đồng bộ

Chọn một chiến lược cấp credit **khi công việc xử lý thực sự tiến triển**:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.ConsumerFlowStrategy;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

public final class ProgressBasedStreamConsumerLab {

    public interface DurableSink {
        // Trả về chỉ SAU transaction commit/idempotent no-op.
        void applyCommitted(byte[] body) throws Exception;
    }

    public static Consumer subscribe(
            Environment environment, DurableSink sink) {

        return environment.consumerBuilder()
                .stream("lab.stream.flow.008")
                .offset(OffsetSpecification.first())
                .flow()
                    .strategy(
                        ConsumerFlowStrategy
                            .creditWhenHalfMessagesProcessed())
                .builder()
                .messageHandler((context, message) -> {
                    try {
                        // Trong ví dụ này processing là đồng bộ.
                        sink.applyCommitted(message.getBodyAsBinary());
                        // Chỉ báo processed một lần sau commit.
                        context.processed();
                    } catch (Exception error) {
                        // Không gọi processed trước khi giải quyết lỗi.
                        // Production: alert, pause/stop subscriber,
                        // retry bounded hoặc durable quarantine.
                        throw new IllegalStateException(
                                "Durable processing failed", error);
                    }
                })
                .build();
    }
}
```

**Quan trọng:** ví dụ này dùng strategy dựa trên `processed()` nhưng **chưa có durable offset checkpoint**; nếu restart có thể đọc lại những messages từ offset đầu (nhờ `first()`) nên `DurableSink` phải idempotent. Exception trong callback cần được supervisor giám sát và có phương án stop/restart; hành vi sau exception phụ thuộc Stream Client release. Không dùng `throw` như một chiến lược retry vô hạn.

### Nếu processing bất đồng bộ, dùng bounded executor

Mẫu phác thảo sau nhấn mạnh đúng thứ tự **durable commit → processed** và giới hạn task queue:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.ConsumerFlowStrategy;
import com.rabbitmq.stream.Environment;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class AsyncBoundedStreamConsumer {
    public static Consumer subscribe(
            Environment env,
            ProgressBasedStreamConsumerLab.DurableSink sink,
            ThreadPoolExecutor workers) {
        return env.consumerBuilder()
                .stream("lab.stream.flow.008")
                .flow()
                    .strategy(
                        ConsumerFlowStrategy
                            .creditWhenHalfMessagesProcessed())
                .builder()
                .messageHandler((context, message) -> {
                    final byte[] payload = message.getBodyAsBinary();
                    workers.execute(() -> {
                        try {
                            sink.applyCommitted(payload);
                            context.processed(); // ONLY ONCE after commit
                        } catch (Exception failure) {
                            // A real supervisor must quarantine/pause
                            // and avoid advancing offsets past a gap.
                            reportProcessingFailure(failure);
                        }
                    });
                })
                .build();
    }

    private static void reportProcessingFailure(Exception failure) {
        System.err.println("Processing failed: "
                + failure.getClass().getSimpleName());
    }

    public static ThreadPoolExecutor newWorkers() {
        return new ThreadPoolExecutor(
                4, 4, 0, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(128),
                new ThreadPoolExecutor.CallerRunsPolicy());
    }
}
```

Ở đây `CallerRunsPolicy` làm callback thread **tự xử lý khi task queue đã đầy**, tạo backpressure thay vì cấp phát vô hạn futures. Tuy nhiên:

- Callback xử lý lâu có thể ảnh hưởng consumers khác chia sẻ connection; cân nhắc `maxConsumersByConnection`/isolation.
- `creditWhenHalfMessagesProcessed()` điều tiết theo chunk progress, không tự giới hạn **số bytes** trong task queue.
- Có thể có nhiều chunks outstanding đã gửi trước khi consumer báo chậm; đặt `initialCredits` vừa đủ.
- Khi worker task thất bại, không gọi `processed()` bừa hoặc store offset vượt; cần policy hồi phục/quarantine rõ ràng. Mẫu chỉ log lỗi để giảng dạy, **chưa phải xử lý poison messages production**.
- Chạy tasks song song có thể hoàn tất **khác thứ tự offset**. Với use case phải replay chính xác, cần contiguous checkpoint/gap tracking; không `storeOffset()` cho một offset cao khi offsets thấp chưa commit.
- Khi shutdown phải dừng nhận, chờ/giải quyết tasks trong executor, rồi close consumer và environment; không terminate JVM giữa chừng và tuyên bố data committed.

### Vì sao phải gọi `processed()` đúng một lần?

Theo Java Client docs, các strategy đếm số messages đã xử lý **không nhất thiết idempotent** đối với `context.processed()`. Gọi hai lần cho cùng message có thể làm client cấp credit nhanh hơn thực tế và tiếp tục nhận các chunks khi downstream chưa đủ năng lực. Gọi **zero lần** khi success làm credits cạn. Cần tracking/tác vụ cuối cùng bảo đảm callback được gọi một lần **sau khi công việc được coi là hoàn tất**.

## 15. Offset tracking khi dùng flow control

Một consumer có tên có thể lưu offset tại broker. Nhưng việc **consumer cấp thêm credit** và việc **lưu offset** là hai thao tác độc lập. Nếu chỉ cần kiểm thử nhanh, không tracking vẫn đọc stream được; nếu muốn resume đúng vị trí, cần chọn tracking strategy theo hợp đồng.

### Manual tracking + checkpoint theo batch đã commit

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.ConsumerFlowStrategy;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

import java.util.concurrent.atomic.AtomicInteger;

public final class CheckpointedStreamConsumerLab {
    public static Consumer subscribe(
            Environment environment,
            ProgressBasedStreamConsumerLab.DurableSink sink) {
        AtomicInteger processedCount = new AtomicInteger();

        return environment.consumerBuilder()
                .stream("lab.stream.flow.008")
                .name("lab-flow-consumer-008")
                .offset(OffsetSpecification.first())
                .manualTrackingStrategy()
                .builder()
                .flow()
                    .strategy(
                        ConsumerFlowStrategy
                            .creditWhenHalfMessagesProcessed())
                .builder()
                .messageHandler((context, message) -> {
                    try {
                        sink.applyCommitted(message.getBodyAsBinary());

                        // Đồng bộ, tuần tự: checkpoint không vượt
                        // một message trước đó đang xử lý dở.
                        int total = processedCount.incrementAndGet();
                        if (total % 2_000 == 0) {
                            context.storeOffset();
                        }
                        context.processed();
                    } catch (Exception e) {
                        throw new IllegalStateException(
                                "Stop/recover subscriber", e);
                    }
                })
                .build();
    }
}
```

**Giới hạn thật:** đây là ví dụ xử lý đồng bộ theo callback, không dùng multi-threaded out-of-order effects. `context.storeOffset()` chỉ được gọi sau business commit; checkpoint cứ 2.000 **messages processed**, không phải dựa vào `offset % 2000`. Nếu process crash trước checkpoint kế tiếp, khi resubscribe có thể replay tới ~1.999 messages đã commit; `DurableSink` phải idempotent. Với hiệu năng/độ tin cậy cao, dùng chiến lược checkpoint kết hợp thời gian và một **durable business registry**, phù hợp retention và SLO.

**Consumer name:** `lab-flow-consumer-008` là tên cố định trong cùng stream; không chạy **hai consumer instances độc lập** với cùng tên và server-side tracking mà không thiết kế SAC/handoff, bởi offsets có thể bị ghi xen kẽ. Với nhiều replicas/partitions cần đặt tên consumer group và placement đúng.

## 16. Spring AMQP dùng Stream Protocol thế nào?

Vì module này cũng dạy Java/Spring AMQP, cần làm rõ: **`RabbitTemplate` và `SimpleRabbitListenerContainer` điển hình cho AMQP 0-9-1 không phải đường native Stream Protocol**. Spring AMQP cung cấp module **`spring-rabbit-stream`**, sử dụng **RabbitMQ Stream Java Client** bên dưới, với:

- `RabbitStreamTemplate` để publish và nhận confirmation future.
- `StreamListenerContainer` hoặc `StreamRabbitListenerContainerFactory` để consume.
- `ProducerCustomizer` và `ConsumerCustomizer` để cấu hình native `ProducerBuilder`/`ConsumerBuilder`.
- `StreamAdmin` hoặc `Environment.streamCreator()` để provision streams.

Theo [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html), với **Spring AMQP 4.2.0** có thể khai báo dependency:

```xml
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-stream</artifactId>
    <version>4.2.0</version>
</dependency>
```

Trong ứng dụng dùng Spring Boot dependency management, **cần align `spring-rabbit-stream` với các module `spring-amqp`/`spring-rabbit` theo BOM hỗ trợ**; không copy một version độc lập gây lệch classpath. API/lifecycle Java Stream Client cũng cần tương thích Spring release đang chạy.

### Spring config: native producer customizer

```java
import com.rabbitmq.stream.Environment;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Duration;

@Configuration
public class StreamFlowLabConfig {

    @Bean
    RabbitStreamTemplate flowLabStreamTemplate(Environment env) {
        RabbitStreamTemplate template =
                new RabbitStreamTemplate(env, "lab.stream.flow.008");

        template.setProducerCustomizer((name, builder) ->
                builder.batchSize(256)
                       .batchPublishingDelay(Duration.ofMillis(20))
                       .subEntrySize(1)
                       .maxUnconfirmedMessages(2_048)
                       .enqueueTimeout(Duration.ofSeconds(3)));

        return template;
    }
}
```

Đây là phần cấu hình cho **`RabbitStreamTemplate`**, không áp dụng cho một `RabbitTemplate` AMQP 0-9-1. `Environment` cần được provision bằng một Bean phù hợp (URI/connection/TLS/secrets) và stream phải tồn tại trước khi gửi. Nếu phiên bản Spring thay package hoặc callback signature, đối chiếu release docs; **không tự chuyển sang `BatchingRabbitTemplate`** vì cơ chế batching của AMQP không đồng nghĩa sub-entry của Stream Protocol.

### Gửi và đọc confirmation future ở Spring

```java
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public class StreamFlowEventPublisher {
    private final RabbitStreamTemplate streamTemplate;

    public StreamFlowEventPublisher(RabbitStreamTemplate streamTemplate) {
        this.streamTemplate = streamTemplate;
    }

    public CompletableFuture<Boolean> publish(String jsonEvent) {
        // Future true = publisher confirmation của Stream Protocol.
        // False/exception/timeout không tự chứng minh broker chưa ghi.
        return streamTemplate.convertAndSend(jsonEvent);
    }
}
```

Nếu downstream cần **một event không thể mất** khi service crash, caller phải lưu outbox/source event trước khi gọi `convertAndSend`. `CompletableFuture<Boolean>` biểu thị kết quả publish nhận được bởi client, **không phải consumer ACK** và không làm business DB + stream broker commit atomically.

### Spring consumer native với flow strategy

Trong một `StreamRabbitListenerContainerFactory` native, có thể custom builder trước khi listener container tạo consumer:

```java
import com.rabbitmq.stream.ConsumerFlowStrategy;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StreamFlowConsumerFactoryConfig {
    @Bean
    RabbitListenerContainerFactory<StreamListenerContainer>
    nativeFlowListenerFactory(Environment environment) {
        StreamRabbitListenerContainerFactory factory =
                new StreamRabbitListenerContainerFactory(environment);
        factory.setNativeListener(true);
        factory.setConsumerCustomizer((id, builder) -> {
            builder.offset(OffsetSpecification.first())
                   .flow()
                   .strategy(
                       ConsumerFlowStrategy
                           .creditWhenHalfMessagesProcessed())
                   .builder();
        });
        return factory;
    }
}
```

**Kiểm tra package/import của Spring release đang dùng** và cấu hình listener thật, bởi Spring 3.x/4.x có thể đổi API và cách khởi tạo Bean. Mẫu này thể hiện một điểm nhất quán: `ConsumerCustomizer` chuyển cấu hình vào **native Java Stream ConsumerBuilder**, chứ không đặt `spring.rabbitmq.listener.simple.prefetch` rồi kỳ vọng Stream Protocol thay đổi.

Với native stream listener cần gọi **`Context.processed()`** đúng lúc ứng dụng xử lý hoàn tất (thường sau business commit) khi dùng strategy dựa trên processed messages. Nếu dùng Spring `@RabbitListener` với native listener, factory phải được gán trong `containerFactory`; các thuộc tính annotation `concurrency`/`prefetch` thông dụng cho AMQP container **không được hiểu/áp dụng y nguyên** cho stream listener.

### Lời khuyên khi chỉ có RabbitTemplate hiện tại

Nếu ứng dụng đang dùng `RabbitTemplate.convertAndSend(exchange,routingKey,body)` và consumer `@RabbitListener` với `basic.qos`, đó có thể là AMQP 0-9-1 truy cập vào **queue type stream**, nhưng **không tự bật native stream frame batching, client-side sub-entry compression hay chunk credits**. Khi benchmarking, ghi rõ **protocol/client** ở cả producer và consumer. So sánh hai đường protocol có thể hữu ích, nhưng các knobs không thể thay thế nhau 1:1.

## 17. Tính backpressure end-to-end: đừng chỉ điều chỉnh một con số

Một đường dữ liệu thực tế:

```mermaid
flowchart LR
    SOURCE["Event source / Outbox"] --> APP["Producer rate limiter / bounded queue"]
    APP --> PB["Batching + client maxUnconfirmed"]
    PB --> BC["Broker publisher credits / flow control"]
    BC --> DISK[("Stream leader + replicas + retention")]
    DISK --> CC["Consumer subscription chunk credits"]
    CC --> WORK["Bounded worker pool / DB transactions"]
    WORK --> CKPT["Offset tracking / idempotency"]
```

Một hệ thống ổn định phải có feedback ở **mọi tầng**:

1. Source có thể sản xuất nhanh hơn broker một lúc, nhưng backlog/outbox phải **có giới hạn và retention**.
2. Producer không giữ vô hạn buffered messages/confirmation futures.
3. Broker có memory/disk alarms, stream credits và storage throughput phù hợp.
4. Consumer không giải nén/dispatch nhiều chunks hơn memory/worker pool chịu được.
5. Business DB processing và checkpoint có retry/recovery/idempotency.
6. Consumer lag không được vượt **retention window**, nếu không replay có thể không còn dữ liệu.

### Công thức tăng backlog

Giả sử `P` là production rate (messages/s), `C` là business commit rate:

\[
\frac{d\,\operatorname{backlog}}{dt}
\approx \max(0,P-C)
\]

Nếu `P=20\,000/s`, `C=8\,000/s`, trong 5 phút:

\[
\operatorname{newBacklog}
\approx(20\,000-8\,000)\times300
=3{,}600{,}000\ \text{messages}
\]

Mức này chưa kể messages vật lý bị dedup, compression, batching hay retention. **Batching không đổi được toán học của processing gap** nếu consumer DB thực sự chỉ xử lý được 8.000/s.

### Ước lượng thời gian drain sau khi producer dừng

Nếu backlog 3,6 triệu events và consumer commit 8.000/s (tốc độ ổn định không lỗi):

\[
\operatorname{drainTime}\approx
\frac{3\,600\,000}{8\,000}=450\ \text{giây}
\]

Đây là 7,5 phút **chỉ trong điều kiện lý tưởng**: không có publish mới, không retry/duplicate, consumer vẫn có throughput 8.000/s, dữ liệu còn retention và broker không bị các alarms. Nếu producer vẫn tạo 5.000/s, tốc độ drain ròng chỉ còn 3.000/s và thời gian dự kiến tăng lên ~20 phút.

### Size-based budget thay vì chỉ message count

```text
Producer inflight budget:
  max_unconfirmed_messages = 2,048
  average_wire_payload      = 4 KiB
  rough payload bytes       = ~8 MiB (chưa có object overhead)

Consumer:
  initialCredits            = 5 chunks
  chunk A                   = 600 messages
  chunk B                   = 800 messages
  chunk C                   = 100 messages
  chunk D                   = 900 messages
  chunk E                   = 350 messages
  possible delivered count  = 2,750 messages

  average decompressed payload = 4 KiB
  rough decompressed bytes     = ~11 MiB
  plus chunk buffers, objects, executor tasks, DB context, JVM ...
```

**Đừng giữ nguyên số credit khi payload thay đổi từ vài trăm byte sang vài MiB**. Một credit không biểu diễn byte budget cố định và client có thể cần decode toàn chunk; phải đo p99 chunk messages/bytes và heap/GC.

## 18. Hai mức tải và hai kiểu tuning khác nhau

| Workload | Ví dụ | Ưu tiên | Cấu hình khởi đầu để benchmark |
| --- | --- | --- | --- |
| **Latency-sensitive, low ingress** | 100 sự kiện/s, notification realtime | Giảm producer batching wait và callback delay | `batchSize=32–100`, thử `batchPublishingDelay=5–20ms`, `subEntrySize=1` |
| **High-throughput event ingestion** | 100.000–500.000 event/s, analytics pipeline | Giảm network overhead, giới hạn CPU/disk | `batchSize=256–1000`, thử sub-entry 10–32, codec theo payload |
| **Slow consumer DB** | DB commit 1.000/s, source 10.000/s | Đừng kéo backlog vào RAM; durable replay | Process-based consumer credit, bounded executor, batch DB commits có kiểm soát |
| **Large payload** | Document metadata/serialized records 256 KiB–2 MiB | Bảo vệ byte limits/chunk decompression | Giảm inflight count và chunk credit, đo heap/GC |
| **Multi-tenant shared stream** | Tenant A bùng nổ, B nhỏ | Fairness và isolation | Rate limit/quotas riêng, cân nhắc super stream/partition |
| **Cross-language clients** | Java publisher, Go/Python consumers | Codec/format compatibility | Sub-entry=1 hoặc codec được mọi client xác minh |

**Các giá trị trong cột cuối chỉ là điểm bắt đầu cho thí nghiệm**, không phải defaults/hứa hẹn có thể áp dụng ngay. Khi Stream Java Client có dynamic/adaptive batching, các con số này cần đo lại dưới đúng release và điều kiện ingress.

### Thứ tự tuning hợp lý

1. **Giữ baseline:** `subEntrySize=1`, không nén, default credits, bounded producer và consumer.
2. **Ghi đủ metrics**: accepted event rate, confirms, heap, disk, CPU, lag, p99 latency và error.
3. **Tăng batchSize** từng nấc, giữ `batchPublishingDelay` cố định, đo cả low-rate và high-rate.
4. **Thử giảm/tăng delay**, xem p99 và frame size distribution, đừng chỉ so peak throughput.
5. **Đánh giá sub-entry** riêng, test duplicate/recovery trước khi bật trên dữ liệu thật.
6. **Đánh giá compression** trên payload representative, đo CPU và wire bytes.
7. **Điều chỉnh client maxUnconfirmed** sau khi biết confirm latency/heap và số producer objects.
8. **Chỉ điều chỉnh broker publisher credit** khi xác định giới hạn này là bottleneck và có memory headroom.
9. **Điều chỉnh consumer credit strategy** theo tốc độ business commit/chunk metrics, không theo producer batching.
10. **Đánh giá retention và lag** trước khi coi tuning thành công, nhất là under sustained load.

### Vì sao không nên tuning cả 5 knobs cùng lúc?

Nếu tăng batchSize, subEntrySize, compression, maxUnconfirmed và initialCredits trong một lần deploy rồi throughput tăng 20%, bạn **không biết tham số nào giúp** và tham số nào khiến p99/memory xấu đi. Một benchmark tốt thay **một biến** mỗi lần, dùng nhiều lần đo/steady-state và ghi chính xác versions.

## 19. Thiết kế benchmark khoa học và an toàn

RabbitMQ cung cấp **[Stream PerfTest](https://github.com/rabbitmq/rabbitmq-stream-perf-test)** dựa trên Stream Java Client để giả lập các workloads. Có thể dùng tool hoặc một harness Java riêng, nhưng cần thống nhất cùng môi trường và tiêu chí.

### Manifest tối thiểu cho mỗi test run

| Trường | Cần ghi |
| --- | --- |
| RabbitMQ broker release | Exact version/patch; Stream plugin và feature flags |
| Stream Java Client release | Exact artifact/version; Java runtime |
| Cluster layout | Node count, stream leader/replica placement, AZ, disk/FS |
| Protocol | **Stream Protocol** (TCP 5552/5551), không AMQP khác |
| Data profile | Payload size p50/p95/p99, schema, entropy, compression ratio |
| Producer count/connections | Số logical producer, shared connections/ports |
| Consumer count/groups | Concurrent consumers, initialCredits, flow strategy |
| Publishing knobs | batchSize, batchDelay, subEntrySize, compression, maxUnconfirmed, confirmTimeout |
| Broker knobs | stream.initial_credits, unblock threshold, frame limits |
| Processing mode | In-memory counter, mock DB, real DB; synchronous/async |
| Retention | Max-age/max-length/max-segment và tốc độ tăng disk |
| Resource budgets | Broker memory/disk/network/CPU, JVM heap/GC, consumer queue bytes |
| SLO & stop conditions | p99 latency, event loss/duplicate, CPU/memory/disk threshold |
| Test phases | Warm-up, steady-state, burst, recovery, cooldown |
| Repeat count | Nhiều lượt cùng cấu hình, median/dispersion |

**Thử nghiệm chỉ là benchmark nếu có sự khác biệt tải có kiểm soát.** Một lần chạy 10 giây trên laptop không chứng minh hệ thống sẽ giữ SLO trong 24 giờ có disk fragmentation, retention cleanup, failover và consumer lag.

### Các trục đo không được bỏ

```text
Producer:
  submitted messages/s
  confirmed messages/s
  confirmation p50/p95/p99 latency
  unconfirmed messages (count, bytes)
  send blocking/enqueue timeout
  callback execution latency
  compressed/uncompressed bytes

Broker/stream:
  append/persist/replication throughput
  stream leader and replicas health
  disk IOPS and latency, memory/disk alarms
  network throughput and connection status
  segment count and retained size

Consumer:
  received chunks/s
  messages/chunk distribution
  decoded messages/s, processed+committed messages/s
  processing p95/p99 and thread pool queue depth
  in-memory queued bytes, GC
  credit stalls or replenishment rate (client-side telemetry)
  last received offset and last durable checkpoint offset

Business:
  source unique event IDs
  terminal unique processed IDs
  duplicate physical deliveries
  duplicate business effects
  retry/quarantine rate
```

Các tên metrics này là **đề xuất instrument và kết quả benchmark**, không mặc nhiên là từng series Prometheus có sẵn trên RabbitMQ broker. Tên metric chính thức phụ thuộc RabbitMQ/Client exporter và Micrometer release. Đừng dùng `eventId` làm Prometheus label vì cardinality và privacy; lưu kết quả chi tiết trong DB/log có retention.

### Bảo vệ môi trường dùng chung

Chỉ tạo stream mới và synthetic data trong vhost lab. Không dùng mã benchmark để:

- Kết nối nhầm production vì copy URI/secret.
- Tăng producer credits đến mức làm broker OOM.
- Disable TLS hoặc mở cổng Stream Protocol không có firewall.
- Ghi payload khách hàng thật vào log không có retention.
- Chạy nhiều consumers đọc `first()` vô hạn mà không có stop conditions.
- Gây thử lỗi node/leader trên một cluster đang phục vụ dịch vụ khác.

## 20. Ma trận thí nghiệm theo giả thuyết

| Mã | Thay đổi **một biến** | Giữ cố định | Giả thuyết cần đo |
| --- | --- | --- | --- |
| P1 | `batchSize=32,100,256,1024` | subEntry=1, no compression, same source rate | Frame overhead giảm nhưng p99 thấp tải có thể tăng |
| P2 | `batchPublishingDelay=5,20,100 ms` | batchSize=256, same rate | Flush delay/latency ảnh hưởng low ingress |
| P3 | `subEntrySize=1,8,16,32` | payload/other knobs | Throughput vs duplicate/dedup tradeoff |
| P4 | `Compression.NONE/GZIP/ZSTD/SNAPPY/LZ4` | subEntry=16, same payload | Disk/network savings vs CPU/GC |
| P5 | `maxUnconfirmedMessages=512,2048,10000` | server credits mặc định, steady rate | Client blocking và heap pressure |
| P6 | Broker `stream.initial_credits` thấp/vừa/cao (lab) | client inflight/capacity | Throughput vs server memory risk |
| C1 | Consumer `initialCredits=2,5,10` | same handler/chunk profile | Prefetch chunks vs JVM memory |
| C2 | `creditOnChunkArrival` vs `creditWhenHalfMessagesProcessed` | consumer DB rate | Flow khi xử lý chậm và async workers |
| C3 | Worker pool queue size 32/128/512 | consumer strategy fixed | Task backlog và p99 commit |
| F1 | Producer reconnect khi unconfirmed | same IDs/outbox | UNKNOWN/recovery, duplicate windows |
| F2 | Consumer crash sau DB commit trước checkpoint | same stream/retention | Replay/idempotency |
| F3 | Consumer cố tình không `processed()` | process-based strategy | Credits cạn và ngừng dispatch |

Với P6, thay broker setting **chỉ ở môi trường lab riêng** vì tác động tới publisher connections khác. P5 có thể tăng `maxUnconfirmedMessages` mà **không cải thiện throughput** nếu broker disk/replication mới là nút nghẽn; lúc đó chỉ làm memory/latency xấu hơn.

### So sánh kết quả dưới nhiều tốc độ

Trong benchmark:

1. **Low rate:** 100–1.000 msgs/s để đo latency do batching wait.
2. **Steady rate:** gần mức sản xuất thực tế nhưng còn headroom.
3. **High rate:** vừa dưới và vừa trên năng lực broker/consumer, có stop conditions.
4. **Bursty rate:** một số đợt 3–5 lần tốc độ trung bình, kiểm tra peak buffers.
5. **Slow downstream:** DB/consumer có độ trễ tăng có kiểm soát.
6. **Recovery:** ngắt kết nối client/làm producer recover trong môi trường lab, không phá queue production.

Để lựa chọn, không chỉ nhìn p50:

| KPI | Có thể tăng tốt | Nhưng cần đi kèm |
| --- | --- | --- |
| Ingress throughput | batch/sub-entry lớn hơn | Broker memory và persist lag không tăng quá mức |
| Compression ratio | codec nén mạnh | CPU producer/consumer không quá tải |
| Consumer received rate | nhiều chunk credits hơn | Processed/committed rate không tụt, GC không tăng |
| Confirm rate | nhiều maxUnconfirmed hơn | p99 confirm/timeout và heap vẫn trong SLO |
| CPU broker thấp hơn | frame overhead giảm | Application end-to-end latency vẫn phù hợp |

**Tốt hơn ở producer không đồng nghĩa tốt hơn ở consumer.** Một producer có thể nâng ingress từ 40.000 lên 100.000/s khi consumer vẫn 10.000/s — backlog tăng nhanh và retention nguy cơ cắt mất dữ liệu chưa xử lý.

## 21. Theo dõi “lag” đúng: data đã dispatch, đã xử lý và đã checkpoint

Có ít nhất ba offset cần phân biệt:

```text
Stream tail offset            = cuối log hiện broker giữ
Consumer last received offset = message cuối đã dispatch tới client
Consumer last committed offset = message cuối đã áp dụng bền vững
Stored checkpoint offset      = offset đã lưu để resume
```

Trong consumer async, `lastReceivedOffset` có thể tiến nhanh nhờ initialCredits nhưng business commit vẫn chậm. Do đó:

- **Dispatch lag**: stream tail - last received (cần hiểu offsets có gaps).
- **Processing lag**: khoảng cách giữa last received và **contiguous committed checkpoint**, không chỉ max completed offset.
- **Checkpoint lag**: last committed - stored offset (replay window).
- **Time lag**: tuổi sự kiện cũ nhất chưa xử lý, thường dễ gắn SLO hơn phép trừ offsets nếu rate thay đổi.

**Không giả định offset liên tục từng message**: RabbitMQ stream có thể lưu tracking/metadata entries cùng offset space. Muốn tính số events business chưa xử lý, dùng event IDs, producer/outbox counters hoặc công cụ lag có hiểu stream semantics.

### Ví dụ xử lý hoàn tất khác thứ tự

```text
Last durable checkpoint: offset 100
Received offsets: 101, 102, 103, 104

Async completion:
  101 committed
  103 committed
  104 committed
  102 still pending

Sai:  checkpoint = 104
Đúng: checkpoint phải phản ánh "mọi events cần thiết
      đến mốc đã commit" (hiện tối đa 101).
Sau khi 102 commit và verify 103/104:
      có thể advance checkpoint đến 104.
```

Việc checkpoint vượt qua 102 có thể khiến một lần restart **bỏ qua business event chưa commit**, dù mọi chunks đều từng được dispatch. Với strict per-stream ordered processing, dùng một lane tuần tự hoặc contiguous offset tracker; nếu cho phép out-of-order, phải duy trì durable gap inbox/ledger đủ để khôi phục.

### Retention và nguy cơ không thể replay

Nếu consumer lag theo thời gian lâu hơn `stream max-age` hoặc stream bị truncate bởi max-length, các offsets cũ có thể **không còn trong log**. Tăng credits chỉ khiến client đọc nhanh hơn ở một thời điểm, không bảo đảm bắt kịp khi downstream commit rate nhỏ hơn ingress. Phải tăng processing capacity, phân vùng super streams, giảm ingress/backpressure, hoặc thay retention/backup theo SLO.

## 22. Multi-producer, deduplication và super streams

RabbitMQ Stream deduplication dựa trên **logical producer name + publishing ID** theo **từng stream/partition**. Điều đó tạo ra những ràng buộc:

1. Một producer name trên một stream nên có **một active producer instance** tại một thời điểm.
2. Publishing IDs phải **tăng nghiêm ngặt**, gửi có thứ tự; nhiều threads cùng dùng tên producer có thể đảo ID.
3. Nếu publisher B đã gửi publishing ID 200 trước publisher A gửi ID 198 với **cùng producer name**, broker có thể lọc 198 như đã cũ dù đó là business event chưa có ở log.
4. `subEntrySize > 1` thay đổi dedup granularity; **không được hứa dedup đầy đủ cho từng event**.
5. Với **super streams**, mỗi partition có log/offset và publisher dedup state riêng; muốn giữ thứ tự theo aggregate phải route **cùng key vào cùng partition** và kiểm tra thay đổi partition count.

### Ví dụ cấu hình named producer (không dùng sub-entry)

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Producer;

public final class NamedProducerFactory {
    public static Producer create(Environment environment) {
        return environment.producerBuilder()
                .stream("lab.stream.flow.008")
                .name("lab-flow-producer-008")
                .subEntrySize(1)
                .batchSize(256)  // vẫn có publishing frame batching
                .build();
    }
}
```

**Chỉ một instance đang sống với tên trên** trong cùng stream; khi restart phải hiểu cách truy vấn `getLastPublishingId()`/resume và bảo đảm mapping event IDs → publishing IDs theo business source, không sử dụng name này cho nhiều pods cạnh tranh. `batchSize` vẫn hoạt động khi không bật sub-entry. Nếu hệ thống cần nhiều writers, chia riêng producer names/partitions hoặc một leader/fenced dispatcher.

### Hệ quả với producer retries

Stream Java Client mặc định có `retryOnRecovery=true`, giúp republish unconfirmed sau khi khôi phục, nhưng:

- Nếu không có logical producer name/dedup phù hợp, **bản đã được lưu mà confirm thất lạc có thể bị gửi lại**.
- Nếu có dedup nhưng nhiều producer instances cùng tên, ID race có thể khiến broker lọc **một event hợp lệ**.
- Nếu bật sub-entry compression, không hứa dedup chính xác từng message.
- Đảm bảo consumer idempotency và không xóa nguồn business obligation khi callback status không chắc chắn.

**Exactly-once business processing không tự xuất hiện từ producer name hoặc credit.** Với transaction bên ngoài RabbitMQ (DB/HTTP), dùng idempotency key, outbox và reconciliation.

## 23. Flow control khi có broker restart/failover

Trong lúc stream leader/replica bị chậm hoặc đổi vai trò:

```mermaid
sequenceDiagram
    participant P as Stream Producer
    participant L as Stream Leader / broker
    participant R as Replica/Disk
    participant C as Stream Consumer
    P->>L: Batches of messages
    L->>R: Append/replicate
    Note over L,R: Lag/leader transition làm confirms chậm
    P->>P: maxUnconfirmed chạm trần -> send block
    L--xP: Some confirms may be lost
    Note over P: Outcome UNKNOWN, retryOnRecovery possible
    C->>L: Subscription with chunk credits
    L-->>C: Resumed chunks when available
    C->>C: Dedup/checkpoint after business commit
```

**Không tăng credits hoặc batchSize theo phản xạ khi broker đang election**. Tăng inflight có thể giữ thêm dữ liệu cần replay và đẩy cao memory, trong khi nguyên nhân thực là replication/network. Sau recovery, producer replay unconfirmed có thể làm burst; cần rate-limit và consumer idempotency.

### Những tín hiệu cần xem cùng nhau

- Stream leader/replica online, disk/replication lag và recovery logs.
- Producer confirmation latency và callbacks incomplete.
- Broker flow-control hoặc resource alarm flags.
- Client reconnects, number outstanding và enqueue timeout.
- Consumer subscription credit/dispatch rate, stream tail và stored offset.
- Business completion/loss/duplicate events được đối soát.

Đừng xóa stream hoặc reset consumer offset về `next()` để “giảm lag” nếu các business obligations chưa được thực thi; đó là **bỏ qua dữ liệu**, không phải chữa flow control.

## 24. Runbook: producer gửi chậm hoặc bị chặn

### A. `Producer#send` block hoặc enqueue timeout

1. Xác minh đúng **RabbitMQ Stream Java Client**, không nhầm với AMQP 0-9-1 producer.
2. Ghi `maxUnconfirmedMessages`, số confirmed/unconfirmed, `enqueueTimeout`, số producers và connections.
3. Kiểm tra callback có làm synchronous DB/HTTP hoặc công việc blocking quá lâu không.
4. Đo confirm p50/p95/p99 và broker resource alarms/stream replication/disk latency.
5. Nếu client maxUnconfirmed là bottleneck nhưng broker còn headroom, thử tăng **có kiểm soát**, đồng thời theo dõi JVM heap và queue bytes.
6. Nếu broker đang flow-control, **không nâng client limit để vượt backpressure**; xử lý bottleneck storage/replication, điều tiết ingress và producer rate.
7. Nếu enqueue timeout xảy ra, giữ source event trong outbox khi không biết publish đã tới broker hay chưa; retry bounded cùng event ID.
8. Xác nhận sau thay đổi: confirm p99, send blocking, memory, business outcome đều đạt SLO.

### B. Broker chặn publishing connection

1. Xem Stream Plugin `stream.initial_credits`/`credits_required_for_unblocking` và số connections đang publish.
2. Kiểm tra stream leader, replication traffic, disk throughput/latency, memory/disk alarms.
3. Tách ứng dụng nào gây burst; dùng quotas/rate limiting ở source.
4. Kiểm tra `batchSize`/sub-entry có thực sự làm giảm overhead, hay payload bytes/s vẫn quá cao.
5. Chỉ xem xét thay broker credits **ở staging/benchmark** sau khi có headroom memory và stop conditions.
6. Không thay tất cả nodes khác nhau khiến publishers phụ thuộc endpoint có behavior không nhất quán.
7. Kiểm tra mức blocked/unblocked, confirm rate và broker resource recovery trước khi rollout.

### C. Producer p99 latency tăng sau khi bật batching

1. Đo message arrival rate theo khoảng 1s/10s; có phải traffic đang thưa không?
2. Kiểm tra `batchSize` và `batchPublishingDelay` thực tế; dynamic batching có được client version áp dụng không?
3. Đo thời gian chờ trong client, network RTT, broker confirm latency riêng.
4. Giảm batch delay hoặc size cho latency-sensitive workload nếu p99 vi phạm.
5. Kiểm tra codec CPU/copy overhead nếu cùng lúc bật compression.
6. Dùng synthetic low-rate test để không chỉ tối ưu peak messages/s.

### D. Sau khi bật sub-entry thì duplicate tăng

1. Xác minh producer có `subEntrySize>1` và/hoặc `Compression` khác NONE.
2. Đọc log publish attempts/connection recovery và tên producer/publishing IDs.
3. Kiểm tra **một producer name có nhiều active writers** không.
4. Đối soát event IDs và business effects; không đánh đồng duplicate delivery với duplicate business commit.
5. Nếu hợp đồng cần dedup publish chặt, thử `subEntrySize=1` và ordered named producer.
6. Giữ consumer idempotency dù broker dedup hoạt động, vì DB side effects độc lập.

## 25. Runbook: consumer ngừng nhận hoặc heap tăng

### A. Consumer nhận vài chunks rồi đứng yên

1. Kiểm tra Stream Client **flow strategy**; có dùng `creditWhenHalfMessagesProcessed`/count-based strategy không?
2. Có gọi `context.processed()` **đúng một lần** sau khi hoàn thành mỗi message không?
3. Có lỗi handler bị swallow, future chưa complete hoặc DB transaction treo không?
4. Client có cấp lại credits sau processing progress không? Kiểm tra client telemetry/logs.
5. Đừng tăng `stream.initial_credits` ở broker: đó là **publisher control**, không phải consumer credits.
6. Nếu handler bị kẹt vì poison event, dùng bounded retry/quarantine hoặc supervised stop/resume.
7. Sau khi sửa, theo dõi consumer processed rate, chunk dispatch, credit stalls và stored offset.

### B. Consumer JVM heap/GC tăng nhanh

1. Đo `initialCredits`, messages/chunk p95/p99 và kích thước **decompressed** của payloads.
2. Kiểm tra handler có return ngay sau `executor.submit` và task queue có **unbounded** không.
3. Chuyển sang bounded queue/executor, tránh giữ nhiều bản payload hoặc decoding sang object graph lớn.
4. Áp `creditWhenHalfMessagesProcessed` khi cần feedback từ business processing.
5. Giảm `initialCredits` nếu chunk bytes lớn; không suy 5 credits = 5 messages.
6. Kiểm tra compression codec/decompression limits; một chunk có thể chứa dữ liệu lớn khi giải nén.
7. Cân nhắc isolation: tách consumers chậm khỏi connection dùng chung và limit threads/heap.
8. Kiểm tra event rate đã commit thật; nếu vẫn < ingress, cần tăng consumer capacity hoặc điều tiết source.

### C. Processed tốt nhưng mỗi lần restart lại đọc nhiều records

1. Xác minh consumer name, tracking strategy và `storeOffset` interval.
2. Kiểm tra ứng dụng có **commit business effect trước offset checkpoint** không.
3. Với batching checkpoint 2.000 records, một phần replay sau crash là bình thường.
4. Thiết kế idempotent processed-event ledger; không “giải quyết” bằng set offset `next()` và bỏ qua dữ liệu.
5. Đo checkpoint lag và retention window, chọn interval theo SLO/recovery overhead.
6. Nếu async tasks hoàn tất khác thứ tự, dùng **contiguous committed offset** thay vì offset cao nhất đã xong.

### D. Consumer CPU tăng sau khi bật compression

1. Xác minh codec producers gửi và phiên bản client consumers hỗ trợ.
2. Đo decompress CPU/time và heap allocation, chunk decompressed bytes p99.
3. Thử `NONE`/`SNAPPY`/`LZ4`/`ZSTD` trên workload đại diện, đo **end-to-end business throughput**.
4. Tăng số consumer partitions/super-stream partitions khi hợp đồng ordering cho phép, thay vì chỉ tăng threads cùng một stream mà gây out-of-order commits.
5. Nếu data đã nén ở nguồn, cân nhắc tắt sub-entry compression để tiết kiệm CPU.
6. Đặt max decompressed batch/chunk size đồng bộ broker/clients, không nâng vô hạn.

### E. Consumer lag vượt retention

1. Tính `oldest unprocessed event age` và stream retention/max-age.
2. Kiểm tra backlog growth = ingress - actual business commit rate.
3. Nếu tốc độ commit thấp hơn ingress liên tục, **thêm credits chỉ chuyển dữ liệu sang RAM**.
4. Tăng processing capacity/partitions có kiểm soát, sửa slow DB/consumer.
5. Điều tiết producer rate hoặc lưu nguồn durable ngoài stream trong lúc nâng cấp.
6. Xem retention/backup theo business RPO; nếu dữ liệu đã bị truncate, phải phục hồi từ source event store/outbox/backup, không mong offsets tự tạo lại.

## 26. Kịch bản lỗi và cách phân loại kết quả

| Sự cố | Hiện tượng | Xử lý đúng |
| --- | --- | --- |
| Producer đủ `maxUnconfirmedMessages` | `send` block hoặc enqueue negative | Backpressure/rate-limit; không xóa source event |
| Broker outstanding unconfirmed nhiều | Stream publisher connection bị chặn | Giảm ingress, điều tra disk/replication |
| Consumer thiếu credits | Không có chunks mới dù broker còn log | Kiểm tra replenishment/`processed()`, downstream progress |
| Chunk chứa rất nhiều messages | Consumer nhận burst lớn | Giảm credits/bounded decode+worker queue |
| Consumer cấp credit on arrival nhưng DB chậm | Heap/tasks tăng | Process-based strategy và bounded executor |
| Publisher sub-entry + reconnect | Duplicate messages hợp lệ có thể xảy ra | Event ID/consumer idempotency |
| Producer name dùng đồng thời ở hai pods | Publishing ID overlap, có thể lọc event chưa ghi | Single owner/fencing, names/partitions riêng |
| Confirm callback báo timeout | Kết quả gửi có thể UNKNOWN | Outbox/retry cùng event ID |
| Offset stored trước business commit | Có thể bỏ mất business work khi restart | Checkpoint sau contiguous commits |
| Offset stored chậm | Replay duplicate sau restart | Idempotent consumer, checkpoint SLO |
| Retention xóa offset cũ | Không thể replay từ stream | Rehydrate từ durable source/backup |
| Codec không được một client hỗ trợ | Consumer decode fail | Interoperability test, rollout có điều kiện |
| Compressed group quá lớn | Consumer OOM/decode limit fail | Byte/size caps ở producer/broker/consumer |
| Frame size vượt giới hạn | Publish bị broker từ chối | Chia batch phù hợp, xem `stream.frame_max` |
| Stream leader failover | Client reconnect, in-flight UNKNOWN | Recovery/backoff/offset+event reconciliation |
| Receiver logic dùng `basic.qos` trên Stream Client | Không điều chỉnh Stream chunk credit | Dùng ConsumerFlowStrategy |

### Frame max và heartbeat cũng là constraints

RabbitMQ Stream Plugin tài liệu nêu default `stream.frame_max` **1 MiB**; cấu hình frame tối đa phụ thuộc release. Tăng batchSize hoặc sub-entrySize **không được làm wire frame vượt giới hạn**. Client/broker có thể xử lý frame fragmentation/packing theo implementation; test kích thước tối đa thay vì suy chỉ từ tổng payload.

Stream Protocol heartbeat default server là **60 s** theo tài liệu plugin. Cấu hình quá thấp dưới mạng tắc nghẽn hoặc CPU nén cao có thể sinh false-positive connection loss, tạo thêm retry/UNKNOWN. Tài liệu lưu ý giá trị cực thấp khoảng 1 s dễ gây false positives; cần benchmark và thiết lập theo hạ tầng, không sửa heartbeat thành 1 s để “khôi phục nhanh”.

### Stream topology/advertised address

Stream Java Client dùng topology discovery để chọn **stream leader cho publish** và **member/replica phù hợp cho consume**, vì việc đọc chunks phụ thuộc dữ liệu trên node. Nếu broker quảng bá hostname không resolve được từ client (Docker/Kubernetes/LB), producer/consumer có thể không tạo được connection mặc dù cổng 5552 ở entry node mở. Cần kiểm tra `stream.advertised_host`/`advertised_port` và TLS tương ứng, hoặc client `addressResolver`. Đây là **connectivity bug**, không phải tín hiệu thiếu consumer credits.

## 27. Hướng vận hành để không tạo sự cố mới

- **Config pin:** ghi rõ RabbitMQ, Erlang/OTP, Java Stream Client và Spring AMQP versions.
- **TLS & permissions:** dùng `rabbitmq-stream+tls://` với trust/hostname verification; vhost riêng cho stream, credentials theo quyền tối thiểu.
- **Connection locality:** stream producer tới leader, consumer tới member có data; tránh LB làm mất locality hoặc trả địa chỉ không đến được.
- **Rate limits:** giới hạn publish/s và bytes/s cho từng nguồn/tenant để một tenant không chiếm hết stream cluster.
- **Quotas:** giới hạn outstanding messages, executor backlog bytes, total active streams/consumers và disk retention.
- **Persistence:** broker replication không thay nguồn business truth/outbox khi publish state UNKNOWN.
- **Monitoring:** đo resource alarms, latency và capacity trước khi tăng credit hoặc batching.
- **Change management:** không bật compression mới trên shared stream nếu mọi consumer platform chưa được test.
- **Recovery:** không reset offsets sang `next()`, không xóa stream chỉ để làm backlog bằng 0.
- **Privacy:** không log body có PII để debug chunk; dùng hashed event IDs, tracing và access controls.

## 28. Bài thực hành với mục tiêu và tiêu chí PASS

**Tiền điều kiện chung:** dùng cluster/vhost lab độc lập, stream synthetic `lab.stream.flow.008` và có quyền cấu hình plugin. Không điều chỉnh broker credit/retention trên production hoặc cluster đang phục vụ người khác. Mỗi lab nên ghi `runId`, phiên bản client/broker, số messages nguồn, số xác nhận và số unique business commits; khôi phục về baseline sau khi test.

### Lab A — Phân biệt Stream Protocol với AMQP 0-9-1

1. Xác minh broker lab có plugin `rabbitmq_stream` enabled và Stream Protocol port 5552.
2. Dùng `Environment.builder()` của Stream Java Client publish/consume synthetic events.
3. So sánh với một client AMQP 0-9-1 qua 5672 đọc queue stream trong một test riêng.
4. Xác định APIs nào có `batchSize`/`subEntrySize` và APIs nào có `basic.qos`.
5. **PASS:** giải thích đúng tại sao `basic.qos(prefetch)` không điều khiển Stream Protocol chunk credits.

### Lab B — Frame batching không cần sub-entry

1. Giữ `subEntrySize=1`, `Compression.NONE`.
2. Đo `batchSize=32,100,256,1024` dưới payload 512 B và 4 KiB.
3. Ghi confirmed msg/s, frame size distribution và p99 confirm latency.
4. **PASS:** nhận ra frame batching giúp throughput ngay cả khi mỗi message vẫn là một entry riêng.

### Lab C — Ảnh hưởng `batchPublishingDelay` ở low ingress

1. Giữ `batchSize=256`, workload 50 msgs/s.
2. Thử delay 5, 20, 100 ms.
3. Ghi p50/p95/p99 từ `send` tới publisher confirm.
4. Sau đó lặp lại ở 50.000 msgs/s.
5. **PASS:** có bảng thể hiện tradeoff giữa flush delay và overhead; không kết luận một delay tối ưu cho mọi rate.

### Lab D — Sub-entry và duplicate/recovery

1. Dùng stream mới trong lab, producer named với một active instance.
2. So sánh `subEntrySize=1,8,16` trong các lượt riêng.
3. Gây client reconnect khi có outstanding messages (chỉ lab).
4. Đối soát event IDs ở consumer, ghi duplicates và publish outcomes.
5. **PASS:** không tuyên bố dedup đầy đủ khi `subEntrySize>1` và có cơ chế idempotency.

### Lab E — Compression ratio thực tế

1. Tạo hai bộ payload: JSON schema lặp (có lợi cho nén) và dữ liệu random/high entropy.
2. Giữ `subEntrySize=16`.
3. Thử `NONE`, `GZIP`, `SNAPPY`, `LZ4`, `ZSTD` trên client có codec.
4. Đo wire bytes, storage growth, producer/consumer CPU, JVM allocation và p99 latency.
5. **PASS:** chọn codec dựa trên *end-to-end* throughput/latency và interoperability, không chỉ file nén nhỏ nhất.

### Lab F — Client `maxUnconfirmedMessages`

1. Giới hạn 256, 2048 rồi 10000 messages trong các lượt riêng.
2. Giảm năng lực confirm bằng tải broker **được kiểm soát** trong lab.
3. Đo khi nào `Producer#send` block, enqueue timeout và memory tăng.
4. **PASS:** phân biệt rõ giới hạn **producer client** và **broker stream.initial_credits**.

### Lab G — Broker publisher credits (chỉ cluster lab riêng)

1. Baseline với default server values.
2. Từng bước thay `stream.initial_credits`/`credits_required_for_unblocking` trên môi trường cô lập, theo cơ chế rollout của release.
3. Giữ nguyên producer Java limit và source rate.
4. Đo blocked/unblocked behavior, confirm p99 và broker memory.
5. **PASS:** báo cáo được lợi ích/chi phí memory; không đưa giá trị cực cao lên production chỉ vì peak throughput.

### Lab H — Consumer credit là chunk

1. Tạo stream có nhiều messages, bật metrics để đo chunks/messages per chunk.
2. Subscribe với initialCredits thấp trong các lượt và quan sát dispatch.
3. So sánh số chunks và số messages đã nhận; thử strategy có kiểm soát.
4. **PASS:** khẳng định được `5 credits` **không phải** `5 messages` bằng số liệu lab.

### Lab I — `processed()` không được gọi

1. Dùng strategy `creditWhenHalfMessagesProcessed()`.
2. Trong một consumer lab, cố tình **không gọi `processed()`** (chỉ synthetic).
3. Quan sát dispatch có thể dừng khi credits cạn, dù stream còn dữ liệu.
4. Bổ sung `processed()` đúng một lần sau durable processing trong lượt mới.
5. **PASS:** chứng minh sự khác nhau giữa “broker có messages” và “consumer còn flow credits”.

### Lab J — Default credit-on-arrival và async executor bị đầy

1. Cho handler chỉ submit task DB 100 ms rồi return.
2. Dùng default credit-on-arrival strategy và một unbounded executor **trong lab có memory guardrail**.
3. Quan sát queue task/heap có thể tăng.
4. Thay bằng bounded `ArrayBlockingQueue` và processed-based strategy.
5. **PASS:** chứng minh giảm memory backlog và giữ business commit rate ổn định hoặc giải thích tradeoff.

### Lab K — Checkpoint offset sau DB commit

1. Tạo subscriber DB idempotent.
2. Xử lý 10.000 events, store offset theo batch 2.000 messages.
3. Crash consumer sau DB commit nhưng trước checkpoint tiếp theo.
4. Khởi động lại và đo replay/duplicate physical events.
5. **PASS:** 0 duplicate business side effects, không skip uncommitted work.

### Lab L — Async out-of-order offsets

1. Gửi E101..E104, cho E102 xử lý chậm hơn E103/E104.
2. Ghi lại thứ tự completion.
3. Thử anti-pattern checkpoint offset 104 khi E102 chưa commit, chỉ trên lab.
4. Sau restart, quan sát nguy cơ mất E102.
5. Sửa thành **contiguous checkpoint** hoặc ordered worker lane.
6. **PASS:** mọi business event có terminal outcome và checkpoint không vượt gap.

### Lab M — Compression với consumer đa ngôn ngữ

1. Java producer bật `subEntrySize=16`, codec được phép.
2. Dùng một consumer khác (Go/.NET/Python tùy hệ thống) đọc cùng stream.
3. Kiểm tra codec hỗ trợ, payload bytes/hash, event count và memory.
4. **PASS:** mọi consumer decode được, không có silent data corruption.

### Lab N — Large decompressed chunk

1. Dùng synthetic payloads với kích thước tăng dần trong giới hạn an toàn.
2. Tạo sub-entry batches và xem max decompressed bytes.
3. So sánh producer/broker/consumer giới hạn kích thước.
4. **PASS:** quá-limit bị phát hiện/được xử lý rõ, không tạo OOM hoặc một consumer retry vô hạn.

### Lab O — Consumer chậm hơn producer và retention

1. Producer 10.000 messages/s, consumer thực hiện business commit tối đa 3.000/s trong lab có giám sát.
2. Ghi backlog growth theo thời gian và ước lượng thời gian drain.
3. Quan sát oldest unprocessed age và retention window.
4. Tăng credits trong một lượt nhưng giữ DB processing rate cố định.
5. **PASS:** giải thích vì sao tăng credits không chữa được processing capacity gap.

### Lab P — Failover trong khi còn unconfirmed

1. Publish synthetic event IDs từ outbox.
2. Tạo network disconnect hoặc leader failover chỉ trên lab.
3. Đối soát callback confirmed/negative/timeout và consumer committed IDs.
4. Cho client retry outstanding với cùng event IDs; nếu dùng named producer, giữ đúng publishing ID/ownership contract.
5. **PASS:** 0 lost business obligations và 0 duplicate side effects, dù có duplicate physical deliveries.

### Lab Q — Spring AMQP Stream vs RabbitTemplate

1. Tạo Spring app có `spring-rabbit-stream` tương thích.
2. Dùng `RabbitStreamTemplate` và `StreamRabbitListenerContainerFactory` với `ConsumerFlowStrategy`.
3. So sánh với `RabbitTemplate`/`SimpleRabbitListenerContainerFactory` trên AMQP 0-9-1.
4. **PASS:** xác định đúng config nào áp dụng native Stream Protocol, config nào thuộc AMQP prefetch/batching.

### Lab R — Bài toán tối ưu tổng thể

Cho hai workload: logging tốc độ cao 200.000 events/s và notifications 200 events/s cần p99 dưới ngưỡng lab. Với mỗi workload, chọn `batchSize`, delay, sub-entry, compression, inflight, consumer credits/strategy và retention. Viết lý do, failure modes, monitoring và bằng chứng benchmark.

**PASS:** không dùng một cấu hình chung cho cả hai nếu SLO khác nhau; có phương án quay lại cấu hình cũ khi memory/latency/duplicates vượt ngưỡng.

## 29. Câu hỏi tự kiểm tra

1. RabbitMQ Stream Protocol khác AMQP 0-9-1 ở đơn vị flow control consumer nào?
2. Vì sao một stream không xóa message khỏi log sau khi consumer xử lý?
3. Sự khác nhau giữa publishing frame, sub-entry và broker chunk là gì?
4. `batchSize=100` có bảo đảm một consumer credit trả đúng 100 messages không?
5. `batchPublishingDelay` có trì hoãn consumer delivery theo kiểu scheduled message không?
6. Vì sao batchSize quá lớn thường không tốt với stream ít events?
7. `subEntrySize=1` có nghĩa publishing frame batching bị tắt không?
8. Vì sao sub-entry batching có thể làm publisher dedup không còn bảo đảm hoàn toàn?
9. Compression sub-entry diễn ra trên broker hay ở producer/consumer clients?
10. Dùng Zstd cho payload đã là JPEG/gzip có luôn giảm disk/network nhiều không?
11. Khi tăng compression ratio, những chỉ số CPU/heap nào cần đo thêm?
12. Broker `stream.initial_credits` default tài liệu RabbitMQ 4.4 là bao nhiêu?
13. `stream.credits_required_for_unblocking` khác số initial credits ở chỗ nào?
14. Hai broker settings trên điều khiển consumer chunk credits không?
15. Java Client `maxUnconfirmedMessages` khác server publisher credits thế nào?
16. Nếu `Producer#send` bị block, có thể suy ngay broker đã bị lỗi không?
17. `enqueueTimeout` và `confirmTimeout` xảy ra ở hai giai đoạn nào?
18. Vì sao confirmation callback không nên gọi HTTP/DB blocking?
19. Một consumer credit cho phép broker gửi một message hay một chunk?
20. Nếu chunk có 800 messages và initialCredits=5, tối đa số messages đã dispatch có thể là hơn 5 không?
21. Vì sao consumer mặc định credit-on-arrival có thể không phù hợp callback submit async tasks?
22. `ConsumerFlowStrategy.creditWhenHalfMessagesProcessed()` hoạt động dựa trên tín hiệu nào?
23. Điều gì xảy ra nếu ứng dụng không gọi `context.processed()` với count-based strategy?
24. Điều gì nguy hiểm khi gọi `context.processed()` hai lần cho cùng một message?
25. `context.processed()` có tự đồng nghĩa business DB transaction đã commit không?
26. `context.storeOffset()` có xóa message khỏi log không?
27. Consumer mặc định bắt đầu từ offset nào và tại sao lab đọc dữ liệu cũ có thể cần `first()`?
28. Vì sao offset RabbitMQ Stream không nhất thiết liên tiếp với từng business message?
29. Với async workers, có thể checkpoint 104 khi 102 chưa commit không?
30. Khi restart consumer và replay messages đã commit, hệ thống cần cơ chế gì?
31. `ProducerBuilder.name` và publishing ID tạo dedup trong phạm vi nào?
32. Hai publisher instances cùng producer name có thể khiến một event mới bị lọc sai thế nào?
33. `retryOnRecovery=true` có bảo đảm đúng một business side effect không?
34. Với super stream, tại sao routing cùng aggregate key vào cùng partition quan trọng?
35. Vì sao chỉ tăng consumer initialCredits không sửa được DB commit rate thấp hơn producer rate?
36. Nếu ingress 20.000/s và consume 8.000/s, sau 5 phút backlog tăng khoảng bao nhiêu?
37. Khi retention xóa offsets cũ hơn checkpoint, điều gì có thể xảy ra?
38. `stream.frame_max` có tác động gì tới kích thước publish frames?
39. Tại sao client có thể fail connect tới stream leader dù entry node port 5552 vẫn mở?
40. Cấu hình `RabbitStreamTemplate` và `StreamListenerContainer` khác `RabbitTemplate`/`basic.qos` ở đâu?
41. Khi broker memory alarm và flow-control, có nên nâng ngay server credits để producer nhanh hơn?
42. Tại sao một benchmark cần cả low-rate latency và high-rate throughput?
43. Cần những bằng chứng nào để khẳng định một thay đổi batching không gây mất business obligations?
44. Khi producer nhận negative confirmation/timeout, lý do nào cần giữ event trong outbox?
45. Tại sao tên event ID/tenant ID không nên làm Prometheus labels có cardinality cao?
46. Mục tiêu của bounded executor ở consumer khác gì với `maxUnconfirmedMessages` phía producer?
47. Compression codec phải được thử trên những client platforms nào trước rollout?
48. Vì sao queue depth hoặc stream lag giảm không đủ chứng minh business correctness?

## 30. Tài liệu tham khảo chính thức

- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): cổng kết nối, publisher flow control/`initial_credits`, consumer chunk credit semantics, heartbeat và frame max.
- [RabbitMQ — Streams and Super Streams](https://www.rabbitmq.com/docs/streams): retention, offsets, stream queue semantics, super streams và quản lý topology.
- [RabbitMQ Stream Java Client — Reference, stable](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): producer batching, sub-entry compression, deduplication, `maxUnconfirmedMessages`, consumer flow strategies và offset tracking.
- [RabbitMQ Stream Java Client — ProducerBuilder API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/ProducerBuilder.html): builder defaults, `batchSize`, `batchPublishingDelay`, `subEntrySize`, `compression`, `enqueueTimeout`, `retryOnRecovery`.
- [RabbitMQ Stream Java Client — ConsumerFlowStrategy API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/ConsumerFlowStrategy.html): các phương thức cấp credit dựa trên arrival/progress, `processed()` semantics.
- [RabbitMQ — Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): stream leader/replica locality và cluster advertised host/port.
- [RabbitMQ — Stream Core vs Plugin](https://www.rabbitmq.com/docs/stream-core-plugin-comparison): sự khác biệt giữa Stream Protocol, AMQP 0-9-1 và các khả năng sub-entry/compression.
- [RabbitMQ — Effectively-Once Stream Processing](https://www.rabbitmq.com/docs/stream-effectively-once-processing): publishing IDs, sub-entry batching caveats và processing correctness.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): broker publisher backpressure và các trạng thái flow; phân biệt với Stream Protocol consumer chunk credits.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue/stream, node resource alarms, Management và Prometheus.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): network failures, publisher confirms, replay và message duplicates.
- [RabbitMQ — Stream PerfTest](https://github.com/rabbitmq/rabbitmq-stream-perf-test): công cụ đo throughput và latency của Stream Protocol.
- [RabbitMQ — Delivery Optimization for Streams (26/09/2025)](https://www.rabbitmq.com/blog/2025/09/26/stream-delivery-optimization): cách broker tạo chunks và tối ưu đọc stream theo lưu lượng, đặc biệt từ RabbitMQ 4.2.
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `spring-rabbit-stream`, `RabbitStreamTemplate`, `StreamListenerContainer`, `ProducerCustomizer` và `ConsumerCustomizer`.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): dùng để so sánh với đường AMQP truyền thống, **không** phải native Stream Protocol client.

## 31. Ghi nhớ

**RabbitMQ Stream Protocol có nhiều lớp batching.** `ProducerBuilder.batchSize` và `batchPublishingDelay` gom messages vào publishing frames; `subEntrySize` gom nhiều messages trong một entry và cho phép **client-side compression**; broker lại ghi và gửi **chunks** do nó điều phối. Ba lớp này không có cùng kích thước hay cùng đơn vị. Đặc biệt **sub-entry batching có giới hạn đối với broker-side deduplication**, nên phải thử recovery/duplicates trước khi bật cho dữ liệu quan trọng.

**Có hai loại credit khác nhau:** `stream.initial_credits`/`stream.credits_required_for_unblocking` phía broker bảo vệ **publisher connections với unconfirmed messages**; `ProducerBuilder.maxUnconfirmedMessages` tiếp tục giới hạn **producer client**. Ở phía consumer, **một credit cho phép dispatch một chunk**, có thể chứa rất nhiều messages. `ConsumerFlowStrategy` quyết định khi nào xin thêm credit; chiến lược theo progress cần gọi **`context.processed()` đúng một lần sau khi hoàn thành công việc**, không nhầm với offset checkpoint hoặc AMQP `basic.ack`.

**Tối ưu không chỉ là đẩy messages/s cao nhất.** Đánh giá cùng lúc p99 latency, confirmed/committed rate, broker disk/replication, JVM memory/GC, decompression CPU, offset lag, retention, unknown publish outcomes và business duplicates. Nếu producer nhanh hơn consumer lâu dài, backlog vẫn tăng; tăng batch hoặc credits không tự tăng năng lực DB commit. Dùng bounded queues, idempotency, contiguous offset checkpoints, backoff và có nguồn durable replay.

Khi kết hợp được **batching theo SLO → broker/client backpressure → consumer chunk credit theo năng lực xử lý → offset tracking và business commit đúng ranh giới**, Stream Protocol có thể phục vụ workload log/event throughput cao mà không biến bộ nhớ, replication hay downstream thành điểm nghẽn không kiểm soát. Chỉ coi tuning thành công khi **đo đầy đủ cả tốc độ, chi phí tài nguyên, độ trễ và kết quả nghiệp vụ sau sự cố**, không phải khi một biểu đồ throughput đơn lẻ tăng.
