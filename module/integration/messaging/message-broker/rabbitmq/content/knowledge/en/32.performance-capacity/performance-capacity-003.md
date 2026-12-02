# Tính dung lượng đĩa theo kích thước thông điệp, retention và số bản sao

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Ước tính lượng dữ liệu RabbitMQ phải lưu từ **kích thước message thực tế**, lưu lượng ingress, backlog cao nhất, retention và số tài nguyên nhận cùng một event.
2. Phân biệt mức sử dụng đĩa của **classic queue không sao chép**, **quorum queue có replica và Raft WAL**, **stream append-only log có retention theo segment**.
3. Chuyển từ **dung lượng logic** sang **dung lượng vật lý từng node**, tính đúng replication factor thay vì mặc định “cluster có N node thì mọi queue có N bản sao”.
4. Tính kịch bản **consumer ngừng, broker/đích lỗi, retry/DLX, burst traffic, replica catch-up, compaction và retention tăng**.
5. Đặt **operational overhead, disk reserve, disk free alarms và ngưỡng lấp đầy an toàn** mà không nhầm chúng với dung lượng payload thuần.
6. Lập một capacity worksheet, tính bằng Java, đối chiếu bằng RabbitMQ CLI/Prometheus và hiệu chỉnh từ dữ liệu vận hành thật.
7. Lựa chọn chiến lược tối ưu: giới hạn backlog, giảm payload, đưa file lớn vào object storage, chọn queue type phù hợp và kiểm tra tính toàn vẹn với publisher confirms/consumer ACK.

Bài thuộc chương **Hiệu năng và dung lượng** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module tập trung hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, exchange, queue, binding, routing, Java/Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, DLX, quorum queue, giới hạn tải, bảo mật và vận hành cụm. **Bài toán dung lượng đĩa là một bài toán dữ liệu và khả năng phục hồi:** sai kích thước ở đầu vào có thể làm broker chặn publisher ngay giữa một đợt traffic cao, dù CPU và RAM vẫn còn.

> **Ngữ cảnh:** RabbitMQ 4.x (tháng 11/2026). Classic queue trong 4.x **không nhân bản message**. Quorum queue có các thành viên Raft; stream có replicated log và retention. Công thức ở đây là **mô hình dự toán**, không thay thế kết quả đo storage trên phiên bản broker, queue type, message shape và hạ tầng thật.

## 1. Đặt bài toán bằng những câu hỏi đo được

Một đề bài “mỗi ngày có 10 triệu sự kiện, cần bao nhiêu GB?” **chưa đủ** để tính đĩa RabbitMQ. Ít nhất cần biết:

| Nhóm dữ liệu đầu vào | Ký hiệu | Câu hỏi bắt buộc |
| --- | --- | --- |
| Traffic bình thường/đỉnh | `λ_avg`, `λ_peak` (message/s) | Bao nhiêu message đi vào **mỗi queue/stream** sau routing? |
| Kích thước message | `S_payload`, `S_props`, `S_effective` (byte) | Payload bao nhiêu, header/properties bao nhiêu, p95/p99 message size ra sao? |
| Thời gian giữ dữ liệu | `T_backlog`, `T_retention` (s) | Consumer có thể dừng bao lâu? Stream giữ log bao nhiêu ngày? |
| Tốc độ thoát queue | `μ` (message/s) | Consumer ACK hoàn tất được bao nhiêu message/s khi hệ thống bình thường và lỗi? |
| Số bản sao | `R_q` | Queue/stream có **bao nhiêu replica thực**, ở những node nào? |
| Routing fan-out | `F` | Một event được đưa vào một queue hay nhiều queue/stream? |
| Hệ số đĩa thực tế | `K_storage` | WAL, index, segment, snapshots, compaction, file overhead tạo thêm bao nhiêu? |
| Dung lượng dự phòng | `U_target`, `B_reserve` | Dự kiến sử dụng tối đa 65–70% đĩa? Cần bao nhiêu dung lượng còn trống để recovery? |
| Sự cố cần chịu | `T_outage` | Mất consumer, network partition, node, đĩa, vùng triển khai trong bao lâu? |

**Cần tính mỗi vhost/queue/stream riêng rồi cộng theo node**, không dùng tổng số message/s của ứng dụng rồi nhân đại với số node. Một event gửi vào exchange có thể đi đến *nhiều queues*; một stream có thể giữ cùng event nhiều ngày trong khi một quorum work queue chỉ giữ đến lúc consumer ACK.

### 1.1. Ba đại lượng không được trộn lẫn

~~~mermaid
flowchart TD
    A["Business events/s × bytes/event"] --> B["Logical data ingress"]
    B --> C["Thời gian tồn tại ở từng queue/stream"]
    C --> D["Logical live data bytes"]
    D --> E["Số replicas thực + resource placement"]
    E --> F["Physical copies trên các nodes"]
    F --> G["Index/WAL/segments/compaction + reserve"]
    G --> H["Dung lượng volume cần cấp từng node"]
~~~

- **Logical data:** số byte của những message/record cần giữ theo hợp đồng nghiệp vụ.
- **Physical data footprint:** số byte thật trên các volumes do replica, log, metadata, snapshot, compaction và nhiều copies của cùng event.
- **Provisioned disk capacity:** dung lượng volume cần cấp, lớn hơn physical footprint vì disk free watermark, recovery reserve, tăng trưởng và những workload khác.

Không coi `logical data × replicas` là kích thước đĩa chính xác: với classic queue có index/message store; quorum có Raft WAL/segment/snapshot; stream xóa theo **segment** và giữ lại ít nhất một segment có message. Hệ số `K_storage` là **giả định để lập dự toán**, phải hiệu chỉnh bằng benchmark, không phải hằng số của RabbitMQ.

## 2. Đơn vị byte: 1 GB khác 1 GiB

Các hệ thống cloud, filesystem và dashboard có thể hiển thị đơn vị khác nhau:

| Đơn vị | Giá trị byte | Ghi nhớ |
| --- | ---: | --- |
| 1 KiB | 1.024 | `2^10` bytes |
| 1 MiB | 1.048.576 | `2^20` bytes |
| 1 GiB | 1.073.741.824 | `2^30` bytes |
| 1 GB | 1.000.000.000 | Hệ thập phân |
| 1 TB | 1.000.000.000.000 | Hệ thập phân |

Ví dụ `2 KiB` là **2.048 bytes**, không phải 2.000 bytes. Nếu một dashboard ghi 100 GiB và báo cáo cloud capacity dùng 100 GB, chênh lệch đáng kể khi quy mô nhiều TB.

### 2.1. Kích thước hiệu dụng của message

Một message AMQP thường chứa:

~~~text
AMQP message
├── Body (JSON, Avro, Protobuf, ...)
├── Properties (messageId, timestamp, contentType, deliveryMode, ...)
├── Headers (traceparent, correlationId, eventType, ...)
└── Các cấu trúc lưu trữ của RabbitMQ (index/WAL/segment...)
~~~

Định nghĩa ban đầu:

\[
S_{\text{effective}} = S_{\text{payload}} + S_{\text{headers+properties}}
\]

Trong bài, `S_effective` **chưa** cộng toàn bộ per-record disk overhead nội bộ; những phần đó được ước lượng bằng `K_storage` và khoản segment/WAL reserve riêng. Khi đo thực tế, có thể thay mô hình bằng `disk_delta / number_of_live_messages` cho đúng workload.

**Lấy kích thước mẫu thế nào?**

1. Thu thập phân phối `body.length` và kích thước headers/properties **sau serialization** từ môi trường test/traffic mẫu, không dựa vào độ dài Java object trong heap.
2. Đo **trung bình có trọng số** để tính bytes/s, đồng thời xem P95/P99/max message size để đánh giá memory, network và worst-case.
3. Nếu cùng một exchange fan-out ra 4 queues, tính bốn **logical destinations**; tuy nhiên classic shared message store có thể chia sẻ một số bản ghi trên cùng vhost/node — không giả định vật lý luôn đúng `4 × payload`.
4. Tách event metadata nhỏ với message chứa file đính kèm; một vài message 1 MiB có thể chiếm phần lớn disk dù P50 chỉ 1 KiB.
5. Đối với stream, tính **bytes/record lưu trong log**, gồm các phần metadata/chunk/bloom filter/offset tracking theo đo thực tế.

Ví dụ sự kiện Orders:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "order.created",
  "occurredAt": "2026-11-28T00:00:00Z",
  "orderId": "ORD-1001",
  "items": [
    {"sku": "SKU-A", "quantity": 2},
    {"sku": "SKU-B", "quantity": 1}
  ]
}
~~~

Body trên chỉ minh họa; **không được tính kích thước bằng mắt**. Một hệ thống thật có thể thêm headers trace 300–1.000 bytes hoặc dùng nén/serialization khác. Để dự toán minh bạch, các ví dụ sau dùng giả định:

~~~text
S_payload            = 2 KiB = 2.048 byte
S_headers+properties =          256 byte
S_effective          =        2.304 byte/message
~~~

## 3. Công thức nền: tốc độ ghi, backlog và retention

Đối với một resource nhận `λ` message/s, mỗi message `S_effective` bytes:

\[
W_{\text{logical}} = \lambda \times S_{\text{effective}}\quad(\text{byte/s})
\]

Nếu message tồn tại trung bình `T` giây và lưu lượng gần ổn định, số message sống xấp xỉ:

\[
N_{\text{live}} \approx \lambda \times T
\]

Và số byte logic xấp xỉ:

\[
B_{\text{logical}} \approx \lambda \times T \times S_{\text{effective}}
\]

**Phải hiểu `T` theo loại tài nguyên:**

- Classic/quorum **work queue**: `T` là thời gian message còn **chưa hoàn tất** trong queue (ready, unacked, delayed/pending dead lettering tùy type), **không phải retention cố định**.
- Stream: `T` gần với **retention theo tuổi** hoặc số byte tối đa theo policy; record vẫn được giữ sau khi consumer đọc/ACK.
- Retry/DLX: một event có thể tồn tại thêm trong **các queues khác**, cần cộng byte footprint theo từng nơi đang giữ, không chỉ queue chính.

### 3.1. Work queue: backlog tăng khi consumer chậm

Với `λ_in` message/s được enqueue và `μ_ack` message/s hoàn tất (ACK):

\[
\Delta N_{\text{backlog}} \approx \max(0,\lambda_{\text{in}}-\mu_{\text{ack}})\times T_{\text{degraded}}
\]

Tổng backlog xấu nhất cần xét:

\[
N_{\text{peak}} \approx N_{\text{baseline}} + \Delta N_{\text{backlog}} + N_{\text{retry/inflight}}
\]

**Ví dụ:** Orders gửi 200 events/s, Inventory gặp lỗi DB 90 phút và không ACK được event nào:

~~~text
T_outage             = 90 phút = 5.400 giây
λ_in                 = 200 message/s
μ_ack                = 0 message/s
Backlog tăng         = (200 - 0) × 5.400
                     = 1.080.000 message
Logical bytes        = 1.080.000 × 2.304
                     = 2.488.320.000 byte
                     ≈ 2,49 GB ≈ 2,32 GiB
~~~

Nếu consumer vẫn xử lý được `μ_ack=120/s` trong sự cố:

~~~text
Backlog tăng = (200 - 120) × 5.400 = 432.000 message
Logical bytes = 432.000 × 2.304
              = 995.328.000 byte ≈ 0,995 GB
~~~

**Đừng bỏ qua catch-up:** sau khi DB phục hồi, nếu ingress vẫn 200/s và consumer xử lý 500/s, tốc độ giảm backlog chỉ là `500 − 200 = 300 message/s`. Với 1.080.000 messages tồn đọng, thời gian drain lý tưởng là `1.080.000 / 300 = 3.600 s` = **60 phút**, chưa tính các giới hạn broker/DB và retry. Nếu `μ_ack ≤ λ_in`, backlog sẽ **không giảm**.

### 3.2. Stream: retention theo thời gian

Với stream lưu message trong `T_retention` giây:

\[
B_{\text{stream,logical}} \approx \lambda\times T_{\text{retention}}\times S_{\text{effective}}
\]

Ví dụ cùng 200 events/s, retention **24 giờ**:

~~~text
T_retention         = 24 × 3.600 = 86.400 giây
Records             = 200 × 86.400 = 17.280.000
Logical log bytes   = 17.280.000 × 2.304
                    = 39.813.120.000 byte
                    ≈ 39,81 GB ≈ 37,08 GiB
~~~

Giả định stream luôn nhận đủ 200 events/s trong cửa sổ 24 giờ; nếu traffic có burst, phải tích phân bytes theo từng khoảng chứ không lấy một trung bình làm giới hạn trên.

### 3.3. Stream retention theo byte

RabbitMQ streams hỗ trợ `x-max-age` và `x-max-length-bytes` (hoặc policy tương ứng). Khi cấu hình cả hai, log được dọn khi vượt điều kiện retention, **theo các segments**.

Mô hình gần đúng ở trạng thái ổn định:

\[
B_{\text{stream,logical}} \approx
\min(W_{\text{logical}}\times T_{\text{age}},B_{\text{max-length}})
\]

**Không hiểu `min(...)` là hard disk quota chính xác:** RabbitMQ xóa **cả segments**, không xóa từng record; phải giữ ít nhất một segment có message. Segment hiện hành, chunk, indexes, offset tracking và thời gian background cleanup làm kích thước vật lý vượt mô hình. `max-length-bytes` áp dụng cho **một stream logic**, không phải tổng byte của cả ba replicas.

Ví dụ một stream đặt:

~~~text
x-max-age             = 7D
x-max-length-bytes    = 50.000.000.000
x-stream-max-segment-size-bytes = 500.000.000 (mẫu)
~~~

Nếu tốc độ tạo log tương đương 15 GB/ngày, retention theo tuổi cho phép 105 GB, nhưng ngưỡng dung lượng 50 GB sẽ chi phối. Tuy nhiên vẫn phải có thêm **segment slack, storage overhead và replica copies**. Nếu không đặt cả hai retention settings, stream có thể tiếp tục tăng đến khi đĩa cạn; việc consumer ACK không tự xóa record.

## 4. Mỗi loại RabbitMQ resource lưu dữ liệu khác nhau

| Đặc điểm | Classic queue 4.x | Quorum queue | Stream |
| --- | --- | --- | --- |
| Mô hình | Work queue không sao chép | Work queue với replicated Raft log | Replicated append-only log |
| Khi consumer ACK | Message hết vòng đời logic | Message hết vòng đời logic; WAL/segments được compact sau | Record **vẫn tồn tại** đến khi retention xóa |
| Replicas mặc định | 1 (không replicate) | Tùy queue members; thường hướng đến 3 | Tùy `x-initial-cluster-size`/replica set |
| Storage | Queue index, per-queue/shared message store | WAL, segment files, snapshots, compaction | Log chunks/segments, indexes/filter/offset metadata |
| Phụ thuộc tốc độ consumer | Quyết định backlog ready/unacked | Quyết định backlog và tốc độ reclaim log | Không trực tiếp quyết định retained log bytes |
| Cấu hình tuổi | Message TTL/queue TTL, không tương đương stream retention | TTL, delivery limit, delayed/retry, DLX | `x-max-age` và `x-max-length-bytes` |
| Cần dự toán | Peak unacked/ready backlog | Peak backlog × members + compaction/WAL spare | Retention window × replicas + segment spare |

### Classic queue: non-replicated, nhưng vẫn có disk overhead

Classic queues 4.x dùng storage implementation v2 với on-disk index, per-queue message store cho message nhỏ và shared message store cho message lớn. **Classic durable queue chỉ có dữ liệu trên node sở hữu**, dù nó nằm trong cluster ba node. Shared store có thể tối ưu khi nhiều queues trên cùng vhost/node tham chiếu cùng message, nhưng không được áp dụng như hệ số giảm chung cho mọi topology.

**Durable + persistent message** và publisher confirms là điều kiện quan trọng về data safety, nhưng không có bản sao cluster để tự khôi phục nếu **ổ đĩa node sở hữu bị mất**.

### Quorum queue: Raft WAL và compaction

Quorum queue giữ log cho các operations như enqueue, ACK; trên node có shared WAL cùng các segment files cho mỗi queue member. Dữ liệu của message chưa ACK và những entries log chưa compact có thể chiếm disk **lớn hơn** `live payload × replicas`.

RabbitMQ 4.3 cải tiến Raft log compaction: có thể thu hồi các segment không còn live entries và hợp nhất những segment thưa qua background major compaction, kể cả khi ACK không theo thứ tự. **Disk footprint vẫn không giảm ngay tức thì** sau khi consumer ACK; phải để headroom cho WAL rotation, snapshots, compaction, copy-on-write, replica catch-up và cả message còn pending at-least-once dead-lettering.

**Với payload lớn (cỡ MiB)**, overhead và write amplification có thể cao. RabbitMQ khuyến nghị dư đĩa đáng kể và cân nhắc gửi metadata/URL đến object storage thay vì nhét file lớn nguyên vẹn vào quorum messages.

### Stream: retention là giới hạn log, không phải “queue tự rỗng”

Streams luôn durable, giữ log theo `max-age`/`max-length-bytes` và dọn **segment cũ**. Default stream segment size trong tài liệu hiện hành là **500.000.000 bytes** trừ khi cấu hình khác; mỗi replica giữ files của stream trên node thành viên. Offset tracking được broker lưu cũng chiếm không gian.

Đừng lấy `messages_ready` của work queue để tính “số record chưa cần lưu” cho stream. Một consumer có thể đọc toàn bộ stream, nhưng đĩa vẫn chứa log tới khi retention được thực thi.

## 5. Từ logic sang vật lý: nhân số bản sao đúng chỗ

Với mỗi tài nguyên `i`:

\[
B_{\text{replicated},i} \approx B_{\text{logical},i}\times R_i
\]

Tổng byte thô cả cluster:

\[
B_{\text{raw,cluster}}\approx
\sum_{i=1}^{n} B_{\text{logical},i}\times R_i
\]

Đây là **số byte live data quy đổi sang replicas**, chưa có overhead và spare capacity. Nếu một event được route tới một quorum work queue và một stream, có **hai tài nguyên độc lập**, phải tính **cả hai**, rồi mới nhân replication factor của từng tài nguyên.

### 5.1. Không lấy số RabbitMQ nodes làm số replicas

| Cluster | Resource | Membership thật | Replication factor để tính |
| --- | --- | --- | ---: |
| 3 nodes A/B/C | Classic queue ở B | B | 1 |
| 3 nodes A/B/C | Quorum queue trên A/B/C | A, B, C | 3 |
| 5 nodes A/B/C/D/E | Quorum queue trên A/B/C | A, B, C | 3, **không phải 5** |
| 5 nodes A/B/C/D/E | Stream chỉ có A/C/E | A, C, E | 3 |
| 3 nodes A/B/C | Stream trên A/B/C | A, B, C | 3 |

**Quan trọng:** cấu hình `x-quorum-initial-group-size=3` hoặc `x-initial-cluster-size=3` là yêu cầu ở thời điểm declare, không tự chứng minh tất cả members đã tồn tại, healthy và đang đồng bộ. Dùng trạng thái RabbitMQ thực tế để xác minh.

~~~bash
# Đọc trạng thái queue/stream trong vhost lab:
rabbitmqctl list_queues -p capacity-lab \
  name type messages_ready messages_unacknowledged consumers

rabbitmq-queues quorum_status -p capacity-lab orders.capacity.quorum.q
rabbitmq-streams stream_status -p capacity-lab orders.capacity.stream

# Xác minh cluster có đúng những node cần thiết:
rabbitmq-diagnostics cluster_status
~~~

Nếu chỉ có **một** quorum member trên một cluster một node, dữ liệu vẫn thuộc một queue kiểu quorum nhưng **không chịu được sự cố mất node**. Không được nhân ba khi lập dự toán vì tên queue chứa từ `quorum`.

### 5.2. Phải tính theo từng node, không chỉ chia tổng cluster

Giả sử có ba RabbitMQ nodes A/B/C:

~~~mermaid
flowchart TB
    EV["Orders events"] --> X{"orders.events.x"}
    X --> QQ[("Quorum queue: 3 members")]
    X --> ST[("Stream: 3 replicas")]
    QQ --> A["Node A<br/>quorum member A"]
    QQ --> B["Node B<br/>quorum member B"]
    QQ --> C["Node C<br/>quorum member C"]
    ST --> A
    ST --> B
    ST --> C
~~~

Nếu mỗi resource có **một replica trên mỗi node**, dung lượng data thô sẽ gần giống nhau. Nhưng trong một cluster có **nhiều** quorum queues/streams, placement có thể lệch: A giữ 20 members, B giữ 11, C giữ 9. Khi đó:

\[
B_{\text{raw,node }j}\approx
\sum_{i:j\in\operatorname{members}(i)}
B_{\text{logical},i}
\]

Không có phép chia `B_cluster / số node` nào đúng nếu replicas của các resources không phân bố đều. Trong sizing production hãy lưu một **bảng member-placement** có resource, replica count, node names, phân bổ bytes và tốc độ disk I/O.

| Resource | Data logic | Members | Ước lượng node A | Node B | Node C |
| --- | ---: | --- | ---: | ---: | ---: |
| `orders.work.quorum` | 2,49 GB | A/B/C | 2,49 GB | 2,49 GB | 2,49 GB |
| `orders.events.stream` | 39,81 GB | A/B/C | 39,81 GB | 39,81 GB | 39,81 GB |
| `notifications.classic` | 8 GB | A | 8,00 GB | 0 | 0 |
| **Tổng raw** | — | — | **50,30 GB** | **42,30 GB** | **42,30 GB** |

Node A là rủi ro trước dù tổng cluster còn dư. Nếu có node A chứa classic queue, mất node ấy không được các node khác tự phục hồi dữ liệu queue chỉ bằng shared metadata.

### 5.3. Tại sao nhân replica không bằng số message gửi trên network?

Mỗi lần publish vào exchange có thể nhân bản vào nhiều queues (routing fan-out), và mỗi queue/stream lại nhân bản bằng cơ chế storage riêng. Cần phân biệt:

\[
\text{Event fanout copies} \ne \text{Quorum/stream replica copies}
\]

Ví dụ một event được route tới **2 quorum queues** (mỗi queue 3 members) và **1 stream** (3 replicas). Mô hình raw upper bound có thể chứa **9 copies logic** của payload, không phải 3. Nhưng actual disk có thể khác do shared stores, metadata, WAL và compression/chunking. Đừng lập công thức `cluster_nodes × fanout × retention` cho mọi topology khi thời gian giữ của từng queue khác nhau.

## 6. Hệ số lưu trữ, reserve và mục tiêu sử dụng đĩa

Công thức cấp dung lượng per-node là:

\[
C_{\text{node}}\gtrsim
\max\left(
\frac{B_{\text{raw,node}}\times K_{\text{storage}}}{U_{\text{target}}},
\;B_{\text{raw,node}}\times K_{\text{storage}}+B_{\text{reserve,absolute}}
\right)
\]

Trong đó:

- `B_raw,node`: byte live data theo replica membership thực tế.
- `K_storage`: hệ số đo từ disk footprint thực tế, bao gồm index/WAL/snapshots/compaction/segment slack; ví dụ **1,30** chỉ là giả định bài lab.
- `U_target`: tỷ lệ lấp đầy tối đa muốn chạm khi **đang ở peak**; ví dụ **0,70** tức không vượt 70%.
- `B_reserve,absolute`: mức **dung lượng trống tối thiểu** cần duy trì cho recovery, compaction, OS hoặc mục tiêu vận hành.

**Không cộng dự phòng hai lần.** Nếu chọn target 70%, công thức `B / 0,7` đã để lại 30% không gian **chưa sử dụng**. Thành phần `max(...)` giúp kiểm tra đồng thời mức dự phòng theo tỷ lệ và một mức tuyệt đối, không cộng thẳng thêm 30% vào kết quả rồi lại chia 0,7.

### 6.1. Overhead factor chỉ là giả định khi chưa đo

| Thành phần | Có thể làm tăng footprint vì sao? |
| --- | --- |
| Classic queue index/message store | Entry metadata, index segment, shared-store files chưa reclaim |
| Quorum WAL/segments | Enqueue/ACK operations, log compaction chưa xong |
| Quorum snapshots/checkpoints | Tạo, ghi và thay thế snapshot |
| Stream segments/chunks | Dọn theo segment, current segment chưa đủ tuổi/size |
| Stream offset/filter metadata | Offset tracking, index, filter files |
| Retry/DLQ | Event còn tồn tại trong nhiều resources hoặc pending dead-letter |
| Replication catch-up | Node/replica mới cần sao chép lại dữ liệu |
| Backup/snapshot tại volume | Có thể cần dung lượng **ngoài** active broker data |
| File system/data partition | Metadata, log files và tác vụ bảo trì |

Không có hệ số chung RabbitMQ công bố đúng cho mọi trường hợp, ví dụ “quorum luôn tốn 1,25 lần payload”. Với message nhỏ, metadata tỷ lệ cao; với message rất lớn, throughput và compaction biến động khác; stream có segment slack riêng.

**Quy trình thực tế:** lấy mức disk used trước benchmark, bơm một tập workload đại diện, giữ đúng retention/backlog và đợi ổn định/compaction, sau đó tính:

\[
K_{\text{measured}}=
\frac{\Delta\text{physical disk used}}
{\Delta\text{logical live payload bytes on this node}}
\]

Nếu numerator và denominator bao gồm nhiều resources, phải chú thích rõ. Chạy cùng RabbitMQ release, queue type, storage volume và traffic distribution để số đo có ý nghĩa. Đừng dùng kết quả của stream áp vào quorum queue.

### 6.2. Dự trữ cho disk alarm

RabbitMQ có **disk free alarm**: khi dung lượng trống dưới `disk_free_limit`, broker **chặn các kết nối publisher** để giảm nguy cơ hết disk. Giá trị mặc định có thể quá thấp so với production; nên đặt ngưỡng có ý nghĩa so với throughput, disk speed, memory và thời gian vận hành cần để phản ứng.

Ví dụ một cấu hình:

~~~ini
# rabbitmq.conf trên RabbitMQ lab; lựa chọn 10 GiB là ví dụ.
disk_free_limit.absolute = 10GB
~~~

Trên phiên bản RabbitMQ cần cú pháp size đúng theo tài liệu/config parser thực tế (các ví dụ chính thức dùng `1GB` hoặc giá trị bytes). Khi disk alarm kích hoạt, publishers có thể bị block dù consumer/monitoring vẫn hoạt động, không phải broker “đang crash và mất message” ngay lập tức.

**Headroom phải lớn hơn watermark.** Nếu một volume data 100 GB đang dùng 98 GB, một `disk_free_limit` 10 GB đã kích hoạt alarm; hệ thống không được thiết kế để “tiêu thụ sạch 100 GB”. Đồng thời disk alarm **không thay thế** quota/filesystem: dưới write spike rất lớn, disk có thể hết trước vòng kiểm tra tiếp theo.

Để chọn reserve thực:

1. Xác định peak write bytes/s cho **từng node**, gồm replication, file compaction và những workload khác.
2. Chọn khoảng thời gian phản ứng đủ để on-call tăng volume/giảm ingress/khôi phục consumer.
3. Tính lượng disk có thể tăng trong khoảng ấy, cộng WAL/segment/snapshot/catch-up overhead.
4. Đặt `disk_free_limit` ở mức giúp publisher block trước khi không còn không gian an toàn.
5. Đặt **alert sớm hơn** ngưỡng RabbitMQ: ví dụ free dưới 25%, hoặc dự báo free disk sẽ chạm watermark trong 60 phút.

### 6.3. Tính cả IO throughput, không chỉ capacity

Với logical ingress `λ×S`, replication factor `R`:

\[
\text{Replicated input bytes/s}\approx
\lambda\times S_{\text{effective}}\times R
\]

Đây là **ước lượng lưu lượng payload phải ghi qua replicas**, không phải số byte I/O chính xác: WAL, index, compaction, replication protocol, fsync, OS page cache, batching và readers còn tạo read/write amplification.

Trong ví dụ 200 message/s, 2.304 bytes/message, 3 replicas:

~~~text
Một resource:
200 × 2.304 × 3 = 1.382.400 B/s ≈ 1,38 MB/s (raw replicated payload)

Hai resources, quorum + stream độc lập:
2 × 1.382.400 = 2.764.800 B/s ≈ 2,76 MB/s trên toàn cluster
~~~

Storage cần đủ **IOPS, throughput, latency và capacity**. SSD/NVMe thường phù hợp hơn với quorum/streams có nhiều writes, nhưng benchmark với confirms, number of queues, message sizes và replication thật trước khi lựa chọn volume.

## 7. Case study hoàn chỉnh: quorum backlog 90 phút + stream retention 24 giờ

Một hệ thống thương mại điện tử gửi mỗi `order.created` vào **hai destinations riêng**:

- `orders.work.quorum.q`: Inventory xử lý work queue quan trọng; thiết kế chịu lỗi DB/ngừng consumer **90 phút**, số replica **3**.
- `orders.events.stream`: Analytics đọc lại event trong **24 giờ**, số replica **3**; consumer đọc không xóa record khỏi log.

Giả sử cả hai có **đúng ba members trên ba RabbitMQ nodes A/B/C** và mỗi node chứa một member của mỗi resource.

### 7.1. Tập giả định để học viên có thể tái tính

| Biến | Giá trị | Nguồn/ý nghĩa |
| --- | ---: | --- |
| Ingress vào **mỗi** resource | 200 message/s | Cùng event được exchange fan-out đến cả quorum + stream |
| Body trung bình | 2.048 B | 2 KiB sau serialization |
| Headers/properties trung bình | 256 B | Đã đo hoặc lấy làm giả định lab |
| Effective average | **2.304 B** | Payload + metadata app |
| Quorum backlog cao nhất | **5.400 s** | DB/consumer down 90 phút |
| Quorum members | **3** | A/B/C |
| Stream retention | **86.400 s** | 24 giờ |
| Stream replicas | **3** | A/B/C |
| `K_storage` giả định | **1,30** | WAL/index/segments/compaction/spare nội bộ (cần đo lại) |
| `U_target` | **70%** | Đỉnh sử dụng disk volume |
| Phân bổ | Đều | Mỗi resource có một member trên mỗi node |

~~~mermaid
flowchart LR
    P["Orders Publisher<br/>200 events/s"] --> X{"orders.events.x"}
    X --> QQ[("orders.work.quorum.q<br/>backlog 90 phút")]
    X --> ST[("orders.events.stream<br/>retention 24 giờ")]
    QQ --> Q3["3 × replicated members<br/>A/B/C"]
    ST --> S3["3 × replicated log<br/>A/B/C"]
~~~

### 7.2. Bước 1 — Tính số message/record và bytes logic

**Quorum queue trong sự cố:** 

~~~text
N_quorum_peak = 200 × 5.400 = 1.080.000 message
B_quorum_logic = 1.080.000 × 2.304 = 2.488.320.000 B
               = 2,48832 GB ≈ 2,3175 GiB
~~~

**Stream với retention 24 giờ:**

~~~text
N_stream = 200 × 86.400 = 17.280.000 record
B_stream_logic = 17.280.000 × 2.304 = 39.813.120.000 B
               = 39,81312 GB ≈ 37,08 GiB
~~~

**Tổng logic live data của cả hai tài nguyên:**

~~~text
B_logic_total = 2.488.320.000 + 39.813.120.000
              = 42.301.440.000 B = 42,30144 GB
~~~

### 7.3. Bước 2 — Nhân số bản sao của từng tài nguyên

~~~text
Quorum physical raw  = 2.488.320.000 × 3
                     = 7.464.960.000 B ≈ 7,46 GB
Stream physical raw  = 39.813.120.000 × 3
                     = 119.439.360.000 B ≈ 119,44 GB

Cluster physical raw = 126.904.320.000 B ≈ 126,90 GB
Raw per node         = 42.301.440.000 B ≈ 42,30 GB
~~~

Nếu vì cấu hình stream chỉ có **hai replicas**, phải thay `R_stream=2`, không nhân theo ba nodes của cluster. Tuy nhiên hai members không chịu được mất một member mà vẫn duy trì majority theo mô hình quorum, nên đây không phải cách cắt capacity hợp lý nếu SLO HA yêu cầu chịu lỗi node.

### 7.4. Bước 3 — Thêm overhead và quy hoạch dung lượng

~~~text
Raw per node               = 42,30144 GB
Operational footprint      = 42,30144 × 1,30
                           = 54,991872 GB/node

Required provisioned disk  = 54,991872 / 0,70
                           ≈ 78,56 GB/node
~~~

**Dự toán khởi điểm:** chọn tối thiểu khoảng **80 GB usable data volume mỗi node** trong điều kiện giả định; thực tế nên cân nhắc **100 GB/node hoặc hơn** để có chỗ cho hệ điều hành/logs, tăng trưởng, compaction/catch-up, volume snapshots và SLA khôi phục của môi trường. `80 GB` là phép tính từ mô hình; **không phải đề xuất universal cho production**.

| Hạng mục | Per node | 3 nodes |
| --- | ---: | ---: |
| Quorum raw live data | 2,49 GB | 7,46 GB |
| Stream raw live data | 39,81 GB | 119,44 GB |
| Raw tổng | **42,30 GB** | **126,90 GB** |
| Sau `K_storage=1,30` | **54,99 GB** | **164,98 GB** |
| Capacity theo 70% target | **78,56 GB** | **235,68 GB** |
| Volume lab đề xuất thử | **100 GB/node** | **300 GB tổng provisioned** |

Ở volume data **100 GB/node**, footprint 54,99 GB chiếm khoảng **55%** disk, trước những workload khác không nằm trong mô hình. Dư khoảng 45 GB là khoảng trống cho vận hành và tăng trưởng; **không** được xem tất cả là free space có thể tiêu thụ đến 0.

### 7.5. Khi nào kết quả này sai?

Mô hình cần tính lại nếu:

- Ingress `λ` 200/s chỉ là trung bình, còn đỉnh kéo dài 2.000/s trong giờ sale.
- Thông điệp thực tế có P99 payload 1 MiB hoặc headers rất lớn.
- Analytics stream giữ 7 ngày thay vì 24 giờ, hoặc tạm tắt retention.
- Fan-out thêm ba retries/DLQ/business queues mang cùng event.
- Quorum queue chưa thực sự có ba members, hoặc node placement mất cân bằng.
- Compaction lag ở một phiên bản broker/workload làm `K_storage=1,30` không đủ.
- Một node đang phục hồi replica sau sự cố, cần đọc/ghi thêm cho catch-up.
- Có topology mirror/shovel đưa thêm một bản event sang cluster khác, phải tính disk ở cả hai clusters.

**Quy tắc sizing:** mô hình tính được là **baseline có thể giải thích**, không phải cam kết rằng disk usage thật sẽ dừng đúng con số đó.

## 8. Bộ tính dung lượng bằng Java 17: per-resource và per-node

Khi có nhiều queue/stream, cách an toàn hơn một công thức tổng là tính **mỗi resource** và đưa bản sao vào **đúng node member**. Lớp Java sau chạy độc lập, không cần RabbitMQ broker hoặc thư viện bên ngoài; nó nhận một danh sách workload mô phỏng và in dung lượng cluster/node.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class RabbitMqDiskCapacityCalculator {
    private static final BigDecimal ONE_GB =
        new BigDecimal("1000000000");
    private static final BigDecimal STORAGE_FACTOR =
        new BigDecimal("1.30");
    private static final BigDecimal TARGET_UTILIZATION =
        new BigDecimal("0.70");

    record Workload(
        String name,
        long messagesPerSecond,
        long effectiveBytesPerMessage,
        long liveSeconds,
        List<String> replicaNodes
    ) {
        Workload {
            if (messagesPerSecond < 0
                    || effectiveBytesPerMessage <= 0
                    || liveSeconds < 0
                    || replicaNodes == null || replicaNodes.isEmpty()) {
                throw new IllegalArgumentException(
                    "Invalid capacity model input");
            }
            // Các members của cùng resource phải khác node.
            if (replicaNodes.stream().distinct().count()
                    != replicaNodes.size()) {
                throw new IllegalArgumentException(
                    "One replica per node for a resource");
            }
        }

        BigDecimal logicalBytes() {
            return BigDecimal.valueOf(messagesPerSecond)
                .multiply(
                    BigDecimal.valueOf(effectiveBytesPerMessage))
                .multiply(BigDecimal.valueOf(liveSeconds));
        }
    }

    private static String gb(BigDecimal bytes) {
        return bytes.divide(
            ONE_GB, 2, RoundingMode.HALF_UP) + " GB";
    }

    public static void main(String[] args) {
        List<Workload> resources = List.of(
            new Workload(
                "Orders quorum backlog 90 min",
                200, 2304, 5400, List.of("A", "B", "C")),
            new Workload(
                "Orders stream retention 24 h",
                200, 2304, 86400, List.of("A", "B", "C"))
        );

        Map<String, BigDecimal> rawByNode =
            new LinkedHashMap<>();
        for (Workload resource : resources) {
            BigDecimal logical = resource.logicalBytes();
            BigDecimal replicated = logical.multiply(
                BigDecimal.valueOf(
                    resource.replicaNodes().size()));
            System.out.printf(
                "%s: logical=%s, replicated=%s%n",
                resource.name(), gb(logical), gb(replicated));

            for (String node : resource.replicaNodes()) {
                rawByNode.merge(
                    node, logical, BigDecimal::add);
            }
        }

        BigDecimal rawCluster = BigDecimal.ZERO;
        for (Map.Entry<String, BigDecimal> entry
                : rawByNode.entrySet()) {
            BigDecimal raw = entry.getValue();
            rawCluster = rawCluster.add(raw);

            BigDecimal footprint =
                raw.multiply(STORAGE_FACTOR);
            BigDecimal provisioned =
                footprint.divide(
                    TARGET_UTILIZATION, 0,
                    RoundingMode.CEILING);

            System.out.printf(
                "Node %s: raw=%s, footprint=%s, "
                    + "min_provisioned=%s%n",
                entry.getKey(), gb(raw),
                gb(footprint), gb(provisioned));
        }
        System.out.println(
            "Raw cluster total: " + gb(rawCluster));
    }
}
~~~

**Đầu ra kỳ vọng (xấp xỉ):**

~~~text
Orders quorum backlog 90 min: logical=2.49 GB, replicated=7.46 GB
Orders stream retention 24 h: logical=39.81 GB, replicated=119.44 GB
Node A: raw=42.30 GB, footprint=54.99 GB, min_provisioned=78.56 GB
Node B: raw=42.30 GB, footprint=54.99 GB, min_provisioned=78.56 GB
Node C: raw=42.30 GB, footprint=54.99 GB, min_provisioned=78.56 GB
Raw cluster total: 126.90 GB
~~~

**Giới hạn của calculator:**

- Các input là **average message rate và bytes** ổn định trong một cửa sổ; nó không tự mô phỏng burst theo thời gian.
- `liveSeconds` là **worst-case backlog age** với queue hoặc retention window với stream, không phải TTL chung.
- Không tự tính những dữ liệu đã chết nhưng chưa được WAL/segment compaction giải phóng; dùng `K_storage` đã hiệu chỉnh.
- Không tự đặt giới hạn disk-free tuyệt đối; phải dùng thêm công thức `max(...)` ở phần 6 nếu cần minimum free space cố định.
- Không tự phát hiện node members thật; operator phải đưa danh sách placement vào từ CLI/metrics.
- Nó không đưa ra **IOPS, disk latency, network bandwidth hoặc RTO**; capacity đủ không có nghĩa hiệu năng đủ.

### 8.1. Làm thế nào để đưa burst traffic vào calculator?

Thay một cặp `(messagesPerSecond, liveSeconds)` bằng nhiều **time buckets**:

~~~text
00:00–00:30    200 msg/s × 1.800 s × S
00:30–01:00  1.000 msg/s × 1.800 s × S
01:00–01:30    300 msg/s × 1.800 s × S
~~~

Sau đó cộng:

\[
B=\sum_k \lambda_k \times \Delta t_k \times S_k
\]

Đối với work queue, trừ số message **đã ACK** trong từng bucket, nhưng không để backlog nhỏ hơn 0. Đối với stream theo tuổi, lấy **những buckets còn nằm trong cửa sổ retention**, không trừ consumer ACK.

**Đừng dùng P99 message size × P99 messages/s × full retention** mà gọi đó là 99th percentile capacity: hai percentile có thể không đồng thời. Hãy lập kịch bản **reasonable worst case** từ traffic shape và message size distribution có liên hệ thực tế, rồi làm sensitivity analysis.

### 8.2. Kích thước thay đổi tác động ra sao?

Với bài toán trên, các thay đổi độc lập có tác động:

| Điều thay đổi | Hệ quả chính | Cần tính lại |
| --- | --- | --- |
| Message body tăng từ 2 KiB lên 4 KiB, header vẫn 256 B | `S_effective` từ 2.304 lên 4.352 B, tăng khoảng **1,89 lần** | Quorum + stream bytes và write bandwidth |
| Stream retention 24 h → 48 h | Raw stream bytes xấp xỉ **gấp đôi** nếu không bị size retention cắt trước | Stream per-replica data, segment reserve |
| Quorum members 3 → 5 | Raw quorum replicated bytes xấp xỉ **×5/3** | Placement và majority; không nhân stream nếu stream vẫn 3 |
| Consumer down 90 → 180 phút | Worst-case quorum backlog xấp xỉ **gấp đôi** | Queue peak + recovery drain time |
| Fan-out sang thêm một queue | Tăng footprint của **queue mới** | Thời gian giữ và replicas riêng của queue đó |
| Tăng ingress 200 → 400/s **liên tục** | Steady-state stream bytes/retention xấp xỉ gấp đôi | Cả disk, network, IO/CPU |
| Một node thêm 10 classic queues lớn | Node đó có thêm data, các node khác không | Placement và disk alarm node hotspot |

Điểm quan trọng: **quorum members và stream replicas không nhất thiết cùng tăng**, vì mỗi tài nguyên có membership riêng.

## 9. Khai báo topology lab để kiểm chứng phép tính

Để kiểm thử cùng một loại message được route vào **quorum queue** và **stream**, dùng Spring AMQP hoặc RabbitMQ Java Client. Ví dụ dưới đây áp dụng trên **cluster lab ba node thực sự** đã có vhost `capacity-lab` và account có quyền configure/write/read phù hợp.

### 9.1. Java Client khai báo hai tài nguyên

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.HashMap;
import java.util.Map;

public final class CapacityLabTopology {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("RMQ_USER");
        String password = System.getenv("RMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RMQ_USER and RMQ_PASSWORD for LAB");
        }

        ConnectionFactory f = new ConnectionFactory();
        f.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        f.setVirtualHost("capacity-lab");
        f.setUsername(user);
        f.setPassword(password);

        try (Connection connection =
                 f.newConnection("capacity-topology");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "orders.capacity.x",
                BuiltinExchangeType.FANOUT, true);

            Map<String, Object> quorum = Map.of(
                "x-queue-type", "quorum",
                "x-quorum-initial-group-size", 3);
            channel.queueDeclare(
                "orders.capacity.quorum.q",
                true, false, false, quorum);

            Map<String, Object> stream = new HashMap<>();
            stream.put("x-queue-type", "stream");
            stream.put("x-initial-cluster-size", 3);
            stream.put("x-max-age", "1D");
            // Mức 100 GB/stream logic: chỉ là một retention guardrail.
            stream.put("x-max-length-bytes", 100_000_000_000L);
            stream.put("x-stream-max-segment-size-bytes", 500_000_000);

            channel.queueDeclare(
                "orders.capacity.stream",
                true, false, false, stream);

            channel.queueBind(
                "orders.capacity.quorum.q",
                "orders.capacity.x", "");
            channel.queueBind(
                "orders.capacity.stream",
                "orders.capacity.x", "");
            System.out.println(
                "Quorum queue + stream provisioned in LAB");
        }
    }
}
~~~

Ví dụ cố ý có **một exchange fanout** để mỗi event được ghi tới hai destinations. Với queue đã tồn tại loại khác, RabbitMQ sẽ từ chối redeclare bằng `PRECONDITION_FAILED`; `x-queue-type` không phải một khóa policy thay đổi queue type in-place.

**Không nhầm `x-max-length-bytes=100 GB` với tổng dung lượng vật lý:** với stream ba replicas, 100 GB logical stream log có thể tạo ~300 GB raw replicated data cộng segment/metadata overhead. Thiết lập này không bảo vệ cluster nếu chỉ cấp 50 GB cho mỗi node.

### 9.2. Spring AMQP khai báo topology tương đương

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CapacityQueuesConfiguration {
    @Bean
    public Declarables capacityResources() {
        FanoutExchange exchange =
            new FanoutExchange("orders.capacity.x", true, false);

        Queue quorum = QueueBuilder.durable(
                "orders.capacity.quorum.q")
            .withArgument("x-queue-type", "quorum")
            .withArgument("x-quorum-initial-group-size", 3)
            .build();

        Queue stream = QueueBuilder.durable(
                "orders.capacity.stream")
            .withArgument("x-queue-type", "stream")
            .withArgument("x-initial-cluster-size", 3)
            .withArgument("x-max-age", "1D")
            .withArgument(
                "x-max-length-bytes", 100_000_000_000L)
            .build();

        return new Declarables(
            exchange, quorum, stream,
            BindingBuilder.bind(quorum).to(exchange),
            BindingBuilder.bind(stream).to(exchange));
    }
}
~~~

Hai snippets là **hai cách tạo cùng topology**; **không chạy cùng lúc trên một queue đã có arguments khác**, vì có thể phát sinh precondition mismatch. Spring snippet không đặt `x-stream-max-segment-size-bytes` như Java snippet; muốn cùng arguments thì phải thêm tham số tương ứng trước khi queue được tạo, hoặc chỉ chạy một biến thể.

Production thường **provision topology tách khỏi runtime** để publisher/consumer không cần configure permissions. Trong mô hình sizing, topology và queue type phải là đầu vào đã được phê duyệt, không phụ thuộc một service startup vô tình khai báo classic queue với cấu hình mặc định.

### 9.3. Kiểm tra loại queue và số replicas thật

~~~bash
# Xem RabbitMQ cluster, không giả định 3 containers là 1 cluster.
rabbitmq-diagnostics cluster_status

rabbitmqctl list_queues -p capacity-lab \
  name type messages_ready messages_unacknowledged consumers

rabbitmq-queues quorum_status \
  -p capacity-lab orders.capacity.quorum.q

rabbitmq-streams stream_status \
  -p capacity-lab orders.capacity.stream
~~~

**Đặt riêng nguồn và đích khi benchmark:** một stream có retention dài vẫn giữ log khi quorum queue ACK hết, vì vậy không so sánh trực tiếp `messages_ready` của hai tài nguyên để kết luận dung lượng sẽ giống nhau.

### 9.4. Producer mẫu cho phép đo bytes thực tế

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.util.Arrays;

public final class CapacityLabPublisher {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("RMQ_USER");
        String password = System.getenv("RMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException("Lab credentials required");
        }

        ConnectionFactory f = new ConnectionFactory();
        f.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        f.setVirtualHost("capacity-lab");
        f.setUsername(user);
        f.setPassword(password);

        // 2 KiB body; metadata properties có kích thước riêng.
        byte[] payload = new byte[2048];
        Arrays.fill(payload, (byte) 'A');

        try (Connection connection =
                 f.newConnection("capacity-producer");
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            // Chỉ 1000 events, tránh vô tình bơm backlog khổng lồ.
            for (int i = 0; i < 1000; i++) {
                channel.basicPublish(
                    "orders.capacity.x", "",
                    MessageProperties.PERSISTENT_BASIC,
                    payload);
            }
            channel.waitForConfirmsOrDie(15_000);
            System.out.println("1000 events confirmed by broker");
        }
    }
}
~~~

Producer mẫu có message size không phản ánh **256 bytes headers/properties** của công thức vì `PERSISTENT_BASIC` có metadata tối thiểu. Nếu muốn kiểm chứng đúng giả định `2.304 bytes`, thêm các headers/IDs có **kích thước đo được**, sau đó đọc delta disk. Không dùng 1.000 messages nhỏ rồi ngoại suy nguyên xi sang production millions of events với payload/header distributions khác.

**Publisher confirms** giúp xác định broker đã chấp nhận publish; chúng không chứng minh consumer đã ACK hoặc dữ liệu đã được compact. Khi đo disk footprint, phải phân biệt **đang ghi**, **backlog đã ổn định**, **sau consumer ACK**, **sau segment retention cleanup**.

## 10. Hiệu chỉnh mô hình bằng dữ liệu đĩa thật

Đừng chọn `K_storage=1,30` cho production chỉ vì bài toán ví dụ có hệ số đó. Một bài capacity test cần tái hiện đúng **queue type, replica count, số resources, payload distribution, publish confirms, consumer ACK và retention**.

### 10.1. Quy trình đo theo từng pha

1. **Chuẩn bị một cluster lab** với cùng RabbitMQ release, disk type/volume settings và vhost/queue types gần production.
2. **Đo baseline**: dung lượng dùng trên filesystem chứa RabbitMQ data của **từng node** sau khi broker khởi động ổn định.
3. **Ghi trong khi consumer tắt/chậm**: publish theo phân phối message-size và rates thực tế trong một cửa sổ được kiểm soát.
4. **Xác nhận số messages** qua publisher confirms + queue counters; đo `messages_ready`, `messages_unacknowledged`, số stream records trong cửa sổ và actual per-node disk used.
5. **Bật consumer drain**: ACK các work queue messages, đo bao lâu dữ liệu trên disk thực sự được reclaim. Đừng cho rằng footprint giảm ngay cùng thời điểm ACK.
6. **Đợi stream retention thực thi**: tiếp tục publish hoặc chờ dọn segment cũ, đo kích thước vật lý và thời gian dọn.
7. **Thử mất một node và cho replica catch-up**, đo disk write amplification và free space thấp nhất khi hệ thống phục hồi.
8. **Tính `K_storage` theo từng queue type và workload**, cập nhật worksheet, rồi thêm headroom theo failure SLO.

### 10.2. Thu thập từ RabbitMQ và hệ điều hành

~~~bash
# Trên mỗi RabbitMQ node của LAB (không chạy lệnh phá dữ liệu):
rabbitmq-diagnostics status
rabbitmq-diagnostics cluster_status

# Quan sát số lượng và loại queue trong vhost:
rabbitmqctl list_queues -p capacity-lab \
  name type messages_ready messages_unacknowledged consumers

# Thành viên replicated resource:
rabbitmq-queues quorum_status \
  -p capacity-lab orders.capacity.quorum.q
rabbitmq-streams stream_status \
  -p capacity-lab orders.capacity.stream

# Nếu RabbitMQ chạy trên Linux, kiểm tra volume thực tế:
# df -h /var/lib/rabbitmq
~~~

**Không xác định nơi RabbitMQ lưu database chỉ bằng cách đoán path `/var/lib/rabbitmq`:** deployments dùng containers, Kubernetes PVC, `RABBITMQ_MNESIA_DIR` hoặc cấu hình khác có thể đặt dữ liệu nơi khác. Tìm đúng data mount ở hạ tầng đã cấp quyền, sau đó đo usage của mount đó. Lệnh `df` báo **filesystem usable/free**, không chỉ bytes thuộc một queue; cần tính cả OS/filesystem overhead và workload chia sẻ mount.

RabbitMQ Management UI không bảo đảm có **cột disk-bytes chính xác, nhất quán cho mọi queue type** để thay phép đo filesystem. Dùng broker metrics làm bối cảnh (message count, queue type, throughput, leader/replicas) và filesystem metrics để ghi nhận footprint thật.

### 10.3. Prometheus metrics cho disk free và watermarks

Bật exporter trên node lab:

~~~bash
rabbitmq-plugins enable rabbitmq_prometheus
~~~

RabbitMQ có endpoint `/metrics` và `/metrics/detailed`; dưới nhóm metrics chi tiết:

| Metric | Nhóm `/metrics/detailed` | Ý nghĩa |
| --- | --- | --- |
| `rabbitmq_detailed_disk_space_available_bytes` | `node_coarse_metrics` | Số byte free mà node thấy trên disk |
| `rabbitmq_detailed_disk_space_available_limit_bytes` | `node_metrics` | Disk-free low watermark của node |
| `rabbitmq_detailed_io_write_bytes_total` | `node_persister_metrics` | Bytes I/O write được broker thống kê |
| `rabbitmq_detailed_io_read_bytes_total` | `node_persister_metrics` | Bytes I/O read được broker thống kê |
| Queue ready/unacked | `queue_coarse_metrics` | Số lượng message chưa delivered/chưa ACK |

Các metric names/labels và endpoint families còn tùy RabbitMQ version/export mode. Xem **metrics thật trên cluster** trước khi viết alert. Scrape node/queue metrics vừa đủ để không tạo quá nhiều Prometheus series; `/metrics/per-object` có thể tốn tài nguyên trên cluster nhiều queues.

Ví dụ Prometheus queries:

~~~promql
# Dung lượng disk free theo node (bytes).
rabbitmq_detailed_disk_space_available_bytes

# Ngưỡng disk alarm theo node (bytes).
rabbitmq_detailed_disk_space_available_limit_bytes

# Tốc độ disk writes (byte/s) theo node.
rate(rabbitmq_detailed_io_write_bytes_total[5m])
~~~

Khi Prometheus đã có các series cùng nhãn `node`, có thể tính khoảng cách đến alarm:

~~~promql
rabbitmq_detailed_disk_space_available_bytes
  - on (node)
rabbitmq_detailed_disk_space_available_limit_bytes
~~~

**Điều kiện:** hai metric có cùng định danh node và không gây many-to-many vector matching; trong cluster thực, kiểm tra thêm labels `cluster`, `job`, `instance` để không ghép nhầm những node có tên giống nhau từ các môi trường. Nếu không khớp, sửa scrape labels/PromQL cho đúng, không ép labels bỏ hết rồi cộng nhiều clusters thành một số.

### 10.4. Alert sớm hơn disk alarm

Một cảnh báo xu hướng, **chỉ là ví dụ**, dự báo dung lượng free sau một giờ bằng tốc độ giảm tuyến tính trong 30 phút:

~~~promql
predict_linear(
  rabbitmq_detailed_disk_space_available_bytes[30m],
  3600
) < 20000000000
~~~

Ở đây ngưỡng 20.000.000.000 bytes = **20 GB** chỉ là chính sách lab. Dự báo tuyến tính **không tin cậy khi retention/compaction giải phóng disk theo từng đợt**, lúc mở rộng volume hoặc khi traffic burst; phải kết hợp absolute free, disk alarms, backlog growth, message rate và lịch sử usage.

### 10.5. Disk alarm là cluster-wide

**Một node chạm disk alarm có thể khiến cả cluster chặn các kết nối publisher**, không chỉ node đó. RabbitMQ vẫn cố cho consumer tiếp tục xử lý để giảm backlog; các publisher có thể nhận connection blocked notifications, bị treo chờ hoặc timeout.

Vì vậy:

- Sizing theo **node bị đầy trước**, không theo tổng free space toàn cluster.
- Dùng publisher confirms và retry có kiểm soát; publisher không biết message đã commit hay chưa khi connection timeout phải xử lý outcome `UNKNOWN` và duplicate.
- Không đặt `disk_free_limit` cực thấp để “tăng throughput”; việc hết disk đột ngột nguy hiểm hơn nhiều.
- Khi một node hết disk, cần xử lý **nguồn tạo backlog** và kế hoạch capacity, không chỉ restart RabbitMQ.

## 11. Ảnh hưởng của retry, DLX, TTL, overflow và fan-out

### 11.1. Retry queue là một nơi lưu dữ liệu khác

~~~mermaid
flowchart LR
    EX{"orders.events.x"} --> Q[("orders.main.quorum.q")]
    Q -->|reject/retry| RX{"orders.retry.x"}
    RX --> RQ[("orders.retry.q<br/>TTL / backoff")]
    RQ -->|expire to DLX| EX
    Q -->|permanent failure| PX{"orders.parking.x"}
    PX --> PQ[("orders.parking.q")]
~~~

Nếu queue chính có 1 triệu messages, retry queue có 200.000 messages, parking có 50.000 messages:

~~~text
Main logical bytes    ≈ 1.000.000 × S_effective
Retry logical bytes   ≈   200.000 × S_effective
Parking logical bytes ≈    50.000 × S_effective
~~~

**Tính từng queue theo queue type và replica count riêng.** Nếu main quorum 3 replicas, retry classic 1 replica, parking quorum 3 replicas, nhân các hệ số tương ứng rồi cộng theo node placement.

Một event có thể được chuyển từ main sang retry rồi sang parking, không phải lúc nào nó tồn tại **ba lần cùng lúc**. Khi tính worst-case, phải mô hình hóa **trạng thái có thể cùng tồn tại**, bao gồm độ trễ dead-letter, duplicate publishes và pending at-least-once DLX. Đừng cộng ba queue sizes của ba thời điểm khác nhau rồi tuyên bố đó là snapshot chính xác.

### 11.2. At-least-once dead lettering có thêm dữ liệu pending

Với quorum queue dùng `dead-letter-strategy=at-least-once` và cấu hình phù hợp, message có thể tiếp tục được giữ ở source tới khi **đích xác nhận**. Khi destination DLX bị lỗi, source queue có thể tích lũy **pending dead-lettered messages**, chiếm disk trên các quorum replicas.

Lúc này, số message nhìn thấy trong một queue thường không đủ để suy ra footprint của toàn bộ quy trình. Cần theo dõi dead-letter backlog, source retention, target queue capacity, disk alarms và cùng một eventId trên các bước; **at-least-once có thể duplicate ở đích**.

### 11.3. TTL và queue length limits không phải disk quotas chính xác

| Cơ chế | Chặn điều gì? | Không bảo đảm điều gì? |
| --- | --- | --- |
| `x-message-ttl` | Message có thời gian sống giới hạn trong queue | Không bảo đảm bytes được reclaim ngay đúng mili-giây hết TTL |
| `max-length` | Giới hạn số lượng ready messages theo semantics queue type | Không tương đương số byte lưu trên disk |
| `max-length-bytes` trên work queue | Giới hạn byte-size của **ready messages** theo semantics RabbitMQ | Không phải giới hạn toàn bộ WAL/index, unacked và replicas |
| `overflow=reject-publish` | Có thể từ chối publish khi queue đạt limit | Không sửa được data đã tồn tại hoặc tăng disk reserve |
| `overflow=drop-head` | Bỏ message cũ nhất để nhường chỗ | Có thể **mất dữ liệu nghiệp vụ**, không nên dùng âm thầm cho event quan trọng |
| Stream `max-age`/`max-length-bytes` | Retention theo thời gian/kích thước log | Cleanup theo segment, không là hard volume quota |

Với quorum queue, một số giới hạn length còn tính delayed messages và những message pending at-least-once dead-lettering tùy RabbitMQ version. **Đọc semantics đúng queue type/version** trước khi coi `x-max-length-bytes` là một cơ chế giảm disk consumption.

### 11.4. Chống message quá lớn

Một publish 50 MiB có thể tốn nhiều RAM/disk/network và replication traffic hơn hàng nghìn events nhỏ. RabbitMQ có `max_message_size` và protocol limits, nhưng ngưỡng broker không thay thế kiểm soát từ producer.

Đối với payload lớn:

1. Lưu file/blob vào object storage với lifecycle/retention phù hợp.
2. Chỉ publish **object key/URL có quyền truy cập phù hợp**, checksum, version và metadata nhỏ qua RabbitMQ.
3. Xử lý tính nhất quán giữa blob commit và event publish qua outbox/transactional workflow.
4. Tính dung lượng blob storage **riêng** khỏi RabbitMQ; không giả định dữ liệu đã được bảo vệ chỉ vì queue có replica.

Việc giảm message body cũng giảm replicated network bytes, IO pressure, publisher confirm latency và thời gian catch-up sau lỗi node.

## 12. Sizing theo failure scenario và thời gian phục hồi

Một capacity plan chỉ dựa trên “consumer hoạt động bình thường” thường đánh giá thiếu đáng kể.

| Scenario | Message age/backlog | Sức ép lên disk |
| --- | --- | --- |
| Bình thường | Consumer ACK gần bằng ingress | Quorum backlog thấp; stream vẫn giữ retention |
| DB consumer dừng 90 phút | Quorum backlog tăng `λ×5.400` | Phải có sức chứa cho backlog + WAL/segments |
| Consumer chậm hơn producer suốt 6 giờ | Backlog tăng với `(λ−μ)×6h` | Dùng tốc độ chênh lệch, không lấy toàn ingress |
| Stream reader offline 3 ngày | Stream giữ log theo retention | Disk phụ thuộc retention/publish, không theo reader ACK |
| Node mất và phục hồi replica | Một member absent rồi catch-up | Tăng disk IO và tạm tăng file/temp space |
| DLQ destination offline | Pending dead-letter ở source tăng | Cần reserve ở source quorum và cảnh báo target |
| Region/network outage với Shovel | Dedicated source queue tích backlog | Cần tính backlog **ở cluster nguồn**, chưa phải đích |
| Ingress tăng gấp 5 lần trong flash sale | Bytes/s và potential backlog tăng | Phải tích phân burst, đo write bandwidth |
| Đặt stream retention 7 ngày thay 1 ngày | Live log window tăng | Stream per-replica storage tăng theo dữ liệu giữ |

### 12.1. Failure of one of three replicas

Với quorum/stream ba members, khi một node chết và hai members còn majority, dịch vụ có thể tiếp tục (sau failover) nhưng:

- **Mỗi member còn sống vẫn giữ bản sao đầy đủ dữ liệu logic cần thiết**; data không biến thành “2/3 kích thước” trên từng node.
- Khi node lỗi quay lại, nó cần bắt kịp log/segments, làm phát sinh **write traffic và thời gian phục hồi**.
- Khi thay node bằng node mới, bootstrap/catch-up có thể cần **toàn bộ dung lượng dữ liệu** cho replica mới.
- Disk reserve ở những node còn hoạt động và volume của node thay thế phải có kế hoạch riêng.

Không sử dụng replication factor 2 chỉ vì một node tạm down rồi giữ nguyên capacity plan lâu dài; vẫn cần phục hồi redundancy 3 members theo SLO.

### 12.2. Tính dung lượng theo failure domain

Ba replicas cùng một availability zone **không bảo vệ** khi cả zone mất. Nếu yêu cầu RPO/RTO bao gồm mất zone:

1. Thiết kế placement phân tán qua AZ theo khả năng của RabbitMQ version và cluster network.
2. Đảm bảo mỗi AZ/node có disk, bandwidth, CPU đủ cho recovery, leader election và catch-up.
3. Kiểm tra topology của **từng queue/stream**, không mặc định RabbitMQ tự chia members đều qua AZ.
4. Dùng nhiều clusters/Federation/Shovel khi topology xuyên vùng có latency quá cao để duy trì Raft consensus.
5. **Tính disk riêng ở mỗi cluster**, ví dụ source + destination + retention của bridge; Shovel không phải một replica nội bộ.

Capacity là một phần của tính sẵn sàng: một cluster có majority nhưng thiếu disk/free reserve vẫn có thể chặn traffic.

## 13. Runbook khi disk usage tăng nhanh

~~~mermaid
flowchart TD
    START["Disk free giảm / publisher blocked"] --> ALARM{"Có disk/memory alarm?"}
    ALARM -->|Có| PROTECT["Bảo vệ publisher state:<br/>confirm, timeout, retry tránh duplicate"]
    ALARM -->|Không| FORECAST["Xem tốc độ disk tăng<br/>và cảnh báo sớm"]
    PROTECT --> Q{"Ready/unacked tăng?"}
    FORECAST --> Q
    Q -->|Có| CONSUMER["Xem consumer ACK throughput,<br/>DB lỗi, prefetch và retry"]
    Q -->|Không| STREAM{"Có stream retention dài?"}
    STREAM -->|Có| RET["Kiểm tra max-age/max-length,<br/>segment cleanup và replay SLO"]
    STREAM -->|Không| WAL["Kiểm tra quorum WAL/compaction,<br/>replica catch-up và queues mới"]
    CONSUMER --> FIX["Khôi phục xử lý / giảm ingress<br/>hoặc tăng data volume an toàn"]
    RET --> FIX
    WAL --> FIX
~~~

### 13.1. Các bước điều tra an toàn

1. **Kiểm tra mức nghiêm trọng:** free disk còn bao nhiêu trên mỗi RabbitMQ node; `disk_free_limit` và alarm của node nào đã kích hoạt?
2. **Bảo vệ data safety:** publisher đang chờ confirms hay đã timeout? Không retry vô hạn bằng messageId mới; dùng event ID ổn định, outbox và idempotent consumers.
3. **Kiểm tra vhost/queues tăng:** ready/unacked tăng ở đâu, có DLQ, stream, retry queue, Shovel bridge hoặc quorum delayed messages nào tăng?
4. **Kiểm tra stream retention:** cấu hình tuổi/bytes và lịch segment cleanup; liệu thay retention gần đây khiến tăng dữ liệu có chủ đích?
5. **Kiểm tra WAL/compaction:** quorum consumers đã ACK nhưng files không shrink ngay có thể là background compaction; so sánh snapshot/log và I/O thay vì xóa file thủ công.
6. **Kiểm tra placement/catch-up:** một node có nhiều replicas mới hơn không? Có rolling restart, member rebalance hoặc node mới cần bootstrap?
7. **Chọn remediation:** khôi phục consumer, sửa DLX, áp dụng backpressure, mở rộng volume, giảm retention theo change control hoặc chuyển workloads.
8. **Xác minh hồi phục:** alarm clear, publisher unblock, confirms hoạt động, backlog giảm, không mất eventId, DB downstream idempotent.

**Không bao giờ** khắc phục nhanh bằng cách tự xóa các file WAL/snapshot/stream segments trong RabbitMQ data directory. Những file đó là một phần storage format và consensus; xóa trực tiếp có thể làm queue không thể phục hồi hoặc mất dữ liệu.

### 13.2. Khi nào được giảm retention?

Giảm stream retention có thể **xóa lịch sử mà consumer chưa kịp replay**. Trước khi thay:

- Xem consumer-group/offset lag, khả năng retention còn đủ để catch up.
- Xác nhận có bản lưu event ở hệ thống khác nếu lịch sử cần phục hồi.
- Phê duyệt giảm số ngày/bytes retention cùng nghiệp vụ, không chỉ đội vận hành broker.
- Có backup/đối soát phù hợp trước cutover; không dựa vào replication làm backup.
- Sau thay đổi, quan sát segment deletion, disk usage và consumer lỗi offset.

Với quorum/classic, giảm message TTL/overflow policies để xóa backlog cũng là một **thay đổi dữ liệu nghiệp vụ**, có nguy cơ làm mất event chưa xử lý. Giải pháp an toàn dài hạn thường là **tăng năng lực xử lý, phân tách luồng hoặc kiểm soát ingress**, thay vì âm thầm drop messages.

### 13.3. Khi nào cần nâng dung lượng volume?

Ưu tiên hành động khi:

- Predicted free disk chạm watermark trước khi sự cố có thể được xử lý.
- Hệ số `K_measured` cao hơn kế hoạch trong nhiều chu kỳ benchmark/retention.
- Số replica/stream partitions/queue mới làm per-node placement không còn cân.
- RPO/RTO tăng: phải giữ backlog hoặc retention dài hơn trong một outage.
- Kế hoạch rollout thêm workers làm tăng temporary retry/DLX hoặc warm-up data.

Nâng volume cũng cần kiểm tra giới hạn cloud provider, filesystem expansion, encryption, throughput/IOPS cấp phát và tính tương thích với RabbitMQ node lifecycle. Một volume lớn nhưng IOPS rất thấp vẫn có thể tạo publish confirm latency cao và khiến disk backlog tăng.

## 14. Ma trận kiểm thử dung lượng và bảo vệ dữ liệu

Một bài capacity test cần có **baseline + kịch bản lỗi + phép đo sau recovery**, không chỉ gửi vài message và nhìn queue count.

| Mã | Thử nghiệm | Điều phải đo | Kết quả mong đợi |
| --- | --- | --- | --- |
| C01 | Publish 1.000 events, size đã biết | Body/headers bytes, queue count | Message shape đúng hợp đồng |
| C02 | Tắt consumer quorum 10 phút | `λ`, ready/unacked, delta disk mỗi member | Disk tăng tương ứng backlog, không vượt mô hình quá bất thường |
| C03 | Bật consumer và ACK backlog | Drain rate, compaction delay, disk trend | Queue logic giảm trước, disk có thể giảm trễ |
| C04 | Stream giữ 1 ngày và reader đọc hết | Stream size/retention, reader offsets | ACK không tự xóa retained log |
| C05 | Đặt stream max-age ngắn trong lab | Segment deletion time/size | Cleanup theo segments, không chính xác từng record |
| C06 | Quorum 3 members và mất một node | Quorum status, disk writes, catch-up | Hai members còn majority, phục hồi replica cần I/O |
| C07 | Quorum chỉ một member | Status và chịu lỗi | Không được báo đã chịu lỗi node |
| C08 | Bơm 5× traffic peak trong thời gian giới hạn | Bytes/s, disk IOPS, confirm P95, free disk | Capacity model dùng burst, không chỉ daily average |
| C09 | Destination DLX unavailable | Pending DLX, source footprint | Phát hiện data còn retained và cần space |
| C10 | Một node nhận thêm 10 classic queues | Per-node bytes và free disk | Node placement skew nhìn thấy được |
| C11 | Low disk threshold trong isolated lab | Resource alarm, connection blocked | Publisher bị block, consumer vẫn có thể giúp drain |
| C12 | Stream retention 24h → 48h | Byte footprint theo thời gian | Dự toán tăng khi length cap chưa chi phối |
| C13 | Message size x2 | Bytes/s, physical disk, confirm latency | Chênh lệch disk gần model nhưng có overhead |
| C14 | Node mới nhận replica | Initial copy, free disk, catch-up duration | Có chỗ cho member data và recovery |
| C15 | Shovel nguồn/đích gián đoạn | Backlog ở mỗi cluster | Tính disk cho từng cluster, không nhầm một replicated queue |
| C16 | Disk alarm báo ở một node | Publisher trạng thái các nodes | Hiểu tác động cluster-wide và recover an toàn |

### 14.1. Không giả lập replication bằng container độc lập

Ba RabbitMQContainers tách rời nhau **không tự là một RabbitMQ cluster**. Để kiểm thử quorum/stream:

- Các RabbitMQ nodes phải thực sự join một cluster và hoạt động trên các storage volumes **độc lập**.
- Kiểm tra `cluster_status`, `quorum_status` và `stream_status` trước fault injection.
- Với test dữ liệu đã nhận publisher confirm, lưu tập `eventId` và đối chiếu sau khi node phục hồi.
- Không dùng consumer khác trên queue test khiến assertions sai vì competing consumers.
- Không dùng `Thread.sleep(1000)` làm tiêu chí chắc chắn segment retention đã dọn; chờ điều kiện quan sát được với timeout hữu hạn.
- Không xóa volume hoặc force-reset node để mô phỏng failure trên production.

### 14.2. Tính sai số từ phép đo

Ví dụ size model dự đoán node A phải dùng `10 GB` sau một batch, nhưng đo filesystem tăng `13 GB`:

\[
K_{\text{observed}} = \frac{13}{10}=1.30
\]

Để kết luận `K_observed=1,30` có thể dùng cho production:

1. Đo cùng thời điểm logical live-data, không lấy snapshot lúc queue count còn chưa đầy.
2. Đảm bảo baseline được trừ đúng, không có workloads khác trên data volume.
3. Lặp lại với message count lớn hơn, tránh overhead cố định lấn át mẫu quá nhỏ.
4. Lặp lại trong trạng thái steady, sau ACK/compaction và sau stream retention cleanup.
5. Đo theo từng node, không gom cluster; phân biệt raw payload, disk usage và **bytes written** (I/O counter).
6. Dùng percentile/worst-case `K` theo workload thay vì tin đúng một lần đo.

**Không sử dụng `disk_write_bytes_total / message_count` làm “message footprint” trực tiếp:** I/O write counter có thể tính nhiều lượt ghi do WAL, snapshots, segment rewrite và các tác vụ nội bộ. Nó đo lưu lượng ghi, không phải bytes còn chiếm disk lúc khảo sát.

## 15. Lỗi capacity planning thường gặp

| Sai lầm | Tác hại | Cách sửa |
| --- | --- | --- |
| “Cluster 3 node = mọi queue có 3 copies” | Tính sai classic, quorum một member hoặc stream membership thực | Đọc leader/members từng resource |
| Nhân payload với retention nhưng bỏ header/properties | Ước tính thiếu message size | Đo bytes sau serialization/metadata |
| Dùng message size P50 làm byte trung bình | Các message lớn kéo disk usage lên | Dùng weighted mean + tail distribution |
| Lấy queue depth hiện tại làm peak capacity | Không tính consumer outage/burst | Mô hình `λ−μ` và duration lỗi |
| Với stream, trừ số message đã ACK | Hiểu sai append-only log | Tính giữ dữ liệu theo retention/segments |
| Với work queue, coi TTL là retention chính xác | Dọn message không tức thì, có unacked/retry | Quan sát actual queue state + disk usage |
| `x-max-length-bytes` = filesystem disk cap | Chưa tính replicas/WAL/unacked/index | Tính footprint vật lý và headroom riêng |
| Quorum queue ACK xong thì disk giảm ngay | WAL/compaction asynchronous | Đo hậu ACK và compaction window |
| Chỉ tính một queue sau exchange fanout | Bỏ các destination copies | Liệt kê từng binding và retention |
| Quorum 3 members tính trên 5 node rồi chia 5 | Phân bố bytes/node sai | Cộng theo actual membership |
| Quên retry/DLX/parking | Không đủ space trong lỗi nghiệp vụ | Tính các backlog riêng và overlap |
| Đặt disk free limit bằng vài chục MB | Publisher bị block quá muộn, có thể hết disk | Đặt reserve thực tế, cảnh báo sớm |
| Tính theo tổng free cluster | Một node đầy có thể chặn toàn cluster | Cảnh báo per-node và kiểm tra skew |
| Chọn 70% target rồi cộng thêm 30% tùy tiện | Double-count dự phòng | Dùng `max(B/U, B+absoluteReserve)` |
| Coi retention `max-age` là xóa record ngay đúng hạn | Stream cleanup theo segment | Chừa slack và quan sát cleaner |
| Coi data replication là backup | Không chống xóa nhầm/cấu hình retention sai | Thiết kế backup và disaster recovery riêng |
| Dùng disk GB và GiB lẫn lộn | Sai nhiều GB/TB khi scale | Ghi rõ base-10/base-2 trong worksheet |
| Chỉ cấp volume lớn mà bỏ IOPS/latency | Publish confirms chậm, throughput không đủ | Benchmark disk/network/CPU |
| Khi hết disk, xóa file WAL/stream thủ công | Có thể phá state machine/replication | Recovery theo runbook RabbitMQ, không sửa data dir |
| Dùng benchmark 1.000 message làm chắc chắn cho 50 triệu | Fixed overhead và compaction không đại diện | Load test đủ thời lượng và workload shape |

## 16. Checklist tính dung lượng trước triển khai

1. **Đo traffic** `λ_avg`, `λ_peak`, kích thước body/header/properties trung bình và tail theo từng loại event.
2. **Liệt kê fan-out**: một event được route đến các queues/streams nào? Có retry/DLQ/Shovel ở cluster khác không?
3. **Ghi rõ queue types** và số members/replicas thực, không suy đoán từ số node.
4. **Với classic/quorum**, chọn thời gian lỗi dài nhất phải chịu, tính `max(λ−μ,0)×T` và baseline/unacked/pending.
5. **Với stream**, chọn retention `max-age/max-length-bytes`, kích thước segment và consumer lag/replay policy.
6. **Tính bytes logic** của từng resource với đơn vị rõ ràng.
7. **Map copies tới từng node**, tìm node có disk risk cao nhất.
8. **Đo `K_storage`**, tính I/O amplification và growth của WAL/segments/catch-up.
9. **Đặt target utilization + absolute reserve** bằng công thức không double-count.
10. **Cấu hình disk free alarm**, alert sớm và kế hoạch mở rộng volume; nhớ alarm có tác động toàn cluster.
11. **Kiểm thử mất consumer, peak traffic, một node lỗi và replica recovery** trong môi trường cô lập.
12. **Đối chiếu event IDs, confirms, ACK và DLQ**, không đánh đổi độ an toàn dữ liệu để ép disk usage xuống.

## 17. Bài thực hành và câu hỏi tự đánh giá

### Bài A — Tính size của một quorum queue

Cho `λ=500 message/s`, body `1 KiB`, headers/properties `128 B`, consumer có thể dừng `2 giờ`, quorum queue có `3 members` trên các node riêng.

1. Tính `S_effective`, backlog count và logical bytes.
2. Tính raw replicated data trên cluster và mỗi member.
3. Với `K_storage=1,35` và `U_target=0,65`, tính dung lượng data volume tối thiểu mỗi node nếu không có workload khác.
4. Giải thích tại sao kết quả vẫn cần đo thật sau WAL compaction và disk reserve.

**Gợi ý kiểm tra:** `S_effective=1.152 B`; backlog `3.600.000 messages`; logical bytes `4.147.200.000 B`. Tính tiếp các bước còn lại.

### Bài B — Stream retention theo tuổi hoặc bytes

Một stream nhận `800 message/s`, trung bình `1.500 B`/record, retention `48 giờ` và `max-length-bytes=60 GB`; có 3 replicas, segment size 500 MB.

1. Tính bytes theo **48 giờ** nếu không có giới hạn kích thước.
2. Xác định retention condition nào có thể chi phối ở steady state.
3. Ước tính replicated logical bytes rồi nêu những nguồn overhead/segment slack.
4. Nếu một consumer chậm 72 giờ, liệu nó còn replay toàn bộ không? Cần kiểm tra thêm điều gì?
5. Vì sao cấu hình 60 GB không đồng nghĩa tổng disk cluster chỉ cần 60 GB?

### Bài C — Tính lệch placement

Cluster A/B/C có ba quorum queues:

~~~text
Queue Q1: 10 GB logic, 3 members A/B/C
Queue Q2: 20 GB logic, 3 members A/B/C
Queue Q3:  8 GB logic, 1 member A
~~~

1. Tính raw bytes riêng A/B/C.
2. Với hệ số overhead `1,3`, node nào dễ chạm disk alarm trước?
3. Có thể nói Q3 một member chịu lỗi node được không?
4. Nếu chuyển Q3 sang ba members thì raw footprint tăng thế nào?

### Bài D — Kiểm thử RabbitMQ cluster

1. Tạo vhost lab, quorum queue và stream theo `CapacityLabTopology`, kiểm tra `quorum_status`/`stream_status`.
2. Publish batch events, đo bodies/headers và actual disk delta trên mỗi node.
3. Tắt quorum consumer, đo backlog và disk growth sau 5 phút.
4. Bật consumer, theo dõi ACK → compaction và stream retention.
5. Dừng **một node trong cluster lab**, kiểm tra quorum/stream catch-up và I/O spike khi node trở lại.
6. Đưa số đo vào `RabbitMqDiskCapacityCalculator`, so sánh với phép tính và ghi lại `K_measured`.

**Đạt:** có phép tính lặp lại được, danh sách replicas rõ ràng và bằng chứng đo actual per-node disk footprint trước/sau failure.

### Câu hỏi tự đánh giá

1. Vì sao cùng throughput, classic queue và stream retention một ngày có thể dùng disk khác nhau rất lớn?
2. RabbitMQ 4.x classic queue có tự sao chép dữ liệu khi cluster ba node không?
3. Công thức backlog tăng khi `λ=300/s`, `μ=180/s` và consumer yếu đi 30 phút là gì?
4. Tại sao `S_payload` không bằng `S_effective`?
5. Stream `max-length-bytes` áp dụng cho một replica hay tổng vật lý của cluster?
6. Vì sao compaction có thể khiến disk chưa giảm ngay sau ACK?
7. Tại sao không nên dùng `raw_cluster_bytes / cluster_nodes` nếu placement bị lệch?
8. Thay retention từ 24h lên 72h tác động ra sao nếu `max-length-bytes` chưa chi phối?
9. Khi một node bị disk alarm, điều gì xảy ra với publisher connections trong cluster?
10. Vì sao replication không thay thế backup, và vì sao một data volume đủ lớn vẫn có thể không đủ IOPS?

## 18. Tài liệu tham khảo chính thức

- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): storage v2, non-replicated queue, per-queue/shared message stores và index.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft members, log, quorum WAL, snapshots/compaction, disk provisioning và at-least-once dead-lettering.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): retention `max-age/max-length-bytes`, segment size, stream replicas, log replay và disk semantics.
- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf): cấu trúc lưu trữ classic/quorum/streams và tuning hợp lệ.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): `disk_free_limit`, free disk watermark, publisher blocking và ngưỡng dự phòng.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): cluster-wide alarm behavior, notifications và ứng xử khi producer bị chặn.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `rabbitmq_prometheus`, node disk free/limit/IO metrics và scrape overhead.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, declaration equivalence và cluster placement.
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, overflow và các giới hạn không tương đương physical disk cap.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue expiry, tác động backlog và giới hạn cleanup.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing, retry/parking và pending data.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): metadata cluster, node membership và khác biệt replication.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ý nghĩa của publisher confirms/consumer ACK khi tính live backlog.
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist): storage planning, hạ tầng, bảo mật và giám sát vận hành.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `queueDeclare`, publish confirms, ACK và client reliability.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `Declarables`, `RabbitAdmin` và cấu hình topology.

> **Ghi nhớ:** Tính disk cho RabbitMQ là **bài toán từng resource + từng replica + từng node + từng tình huống lỗi**. Công thức `λ × S_effective × T` chỉ cho biết **live logical bytes**; để ra dung lượng cấp phát phải tính **số replicas thực, backlog/retention semantics, WAL/index/segment/compaction, placement, disk alarm và khoảng trống phục hồi**. Đo và hiệu chỉnh trên workload thật trước khi chốt volume production.
