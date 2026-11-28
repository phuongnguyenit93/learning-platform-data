# Ước lượng tồn đọng từ tốc độ đến, tốc độ xử lý và thời gian gián đoạn trong RabbitMQ

## Mục tiêu bài học

Trong hệ thống bất đồng bộ, publisher Java/Spring AMQP đưa sự kiện vào exchange; exchange định tuyến theo binding/routing key đến một hoặc nhiều queue; consumer xử lý và gửi acknowledgement. Nếu tốc độ message **đến queue** cao hơn tốc độ xử lý hoàn tất, backlog tăng. Khi consumer hoặc dịch vụ phụ thuộc ngừng hoạt động trong vài phút, lượng message chưa xử lý có thể tăng tới hàng triệu, kéo theo áp lực RAM, đĩa, quorum replicas và thời gian trễ nghiệp vụ.

Bài thuộc chương **Hiệu năng và dung lượng** của module RabbitMQ. Trọng tâm là biến ba biến số dễ quan sát — **tốc độ đến, tốc độ xử lý và thời gian gián đoạn** — thành dự báo dung lượng, thời gian phục hồi, cảnh báo sớm và phương án mở rộng.

Sau khi học, bạn có thể:

1. Xác định đúng phạm vi backlog trên **từng queue**, phân biệt message `ready`, `unacknowledged`, message đã ack và backlog đang nằm ngoài RabbitMQ.
2. Sử dụng công thức cân bằng luồng để ước lượng backlog sau một khoảng consumer outage, khi tốc độ thay đổi theo thời gian hoặc khi một phần consumer vẫn hoạt động.
3. Tính **thời gian xả backlog** và **công suất xử lý tối thiểu** để đáp ứng mục tiêu recovery time.
4. Ước tính ảnh hưởng lên byte lưu trữ, replication của quorum queue, headroom RAM/đĩa, queue limits và dead-letter/retry.
5. Đo đạc RabbitMQ thực tế bằng CLI, Management UI/API, Prometheus, RabbitMQ PerfTest cùng metric tại Java/Spring AMQP.
6. Xây dựng runbook cho consumer outage, publisher surge, backlog tăng không ngừng và khôi phục sau khi có resource alarm.

> Các số liệu trong bài là **bài toán giả định** để học phương pháp. Chúng không phải cam kết throughput của RabbitMQ. Khi triển khai, phải đo với đúng loại queue, số replica, message size, persistence, publisher confirms, consumer acknowledgements, network, CPU, storage và độ trễ của hệ thống nghiệp vụ.

## 1. Bản đồ luồng message và định nghĩa backlog

Ví dụ ứng dụng xử lý đơn hàng:

```text
Java / Spring publisher
        |
        | basic.publish(exchange="orders.events", routingKey="orders.created")
        v
RabbitMQ topic exchange
        |
        | binding "orders.created"
        v
orders.created.q   ---> consumer 1 ----> DB/API ----> basic.ack
  - messages_ready ---> consumer 2 ----> DB/API ----> basic.ack
  - messages_unacked-> consumer 3 ----> DB/API ----> basic.ack
        |
        +---- DLX / retry queue khi xử lý thất bại (nếu được cấu hình)
```

RabbitMQ thường trình bày hai trạng thái chính của message trong một queue AMQP:

| Metric | Ý nghĩa | Khi consumer ngừng |
| --- | --- | --- |
| `messages_ready` | Message đang ở queue, **sẵn sàng được giao** | Tăng khi publisher tiếp tục gửi, consumer không lấy |
| `messages_unacknowledged` | Message đã được giao cho consumer nhưng **chưa được broker ghi nhận ack** | Có thể giữ nguyên trước khi connection mất; sau khi connection/channel đóng, message chưa ack có thể được requeue |
| `messages` | Thông thường bằng `messages_ready + messages_unacknowledged` theo số liệu queue | Phản ánh số message chưa được ack trong queue, không chỉ ready |
| `message_bytes_ready` | Tổng byte của message body ở trạng thái ready (nếu metric có trên version đang chạy) | Hữu ích để ước lượng payload, **không** bao gồm mọi metadata/replication overhead |

**Quan trọng:** `messages_ready` tăng không đồng nghĩa consumer hoàn toàn không xử lý. Ngược lại, `messages_ready = 0` cũng chưa chắc hết việc: consumer có thể đang giữ nhiều message `unacknowledged` do prefetch lớn.

Trong bài, ta định nghĩa:

- **Backlog logic `B(t)`**: số message thuộc một queue chưa được xử lý **thành công và ack**, xấp xỉ `messages_ready + messages_unacknowledged`.
- **Queue depth (ready)**: riêng `messages_ready`; không thay thế cho backlog logic khi hệ thống có nhiều in-flight deliveries.
- **External backlog**: sự kiện ở transactional outbox, producer buffer, upstream broker/Federation link hoặc API request queue **chưa được RabbitMQ nhận**. Nó **không** nằm trong metric queue backlog của broker.

Trong quorum queues, các trạng thái bổ sung như delayed retries hoặc message giữ cho **at-least-once dead lettering** có thể ảnh hưởng queue length limits và chi phí lưu trữ. Vì vậy, số lượng message trên dashboard không thể thay thế việc đo **disk bytes thực tế**.

### 1.1. Một publisher event có thể tạo nhiều queue messages

Một exchange định tuyến tới ba queue:

```text
                             +--> orders.billing.q
Publisher --> exchange ------+--> orders.analytics.q
                             +--> orders.notification.q
```

Nếu publisher phát `1.000 event/s` và cả ba binding đều match, mỗi queue có thể nhận xấp xỉ `1.000 message/s`, nghĩa là **3.000 queue-message insertions/s** trên ba queue. **Không lấy tổng publish rate ở exchange làm ingress của một queue bất kỳ** nếu topology có fan-out, alternate exchange, unroutable message, TTL/DLX hoặc nhiều publisher.

Khi tính dung lượng và thời gian xả backlog, luôn lập bảng **riêng theo từng queue**, sau đó tổng hợp tài nguyên theo node/cluster.

## 2. Những biến số phải đo và đơn vị

| Ký hiệu | Đơn vị | Định nghĩa |
| --- | --- | --- |
| `λ(t)` (lambda) | message/giây | **Tốc độ message thật sự được chấp nhận vào queue** đang xét, sau routing; với mô hình đơn giản coi như arrivals mới |
| `μ(t)` (mu) | message/giây | **Tốc độ hoàn tất/ack message thành công**, không phải đơn thuần số lần deliver |
| `C` | consumer hoặc worker | Số consumer/worker có thể xử lý **đồng thời** |
| `r` | message/giây/worker | Tốc độ xử lý hữu ích thực nghiệm của mỗi worker |
| `T` | giây | Thời gian gián đoạn hoặc thời gian của một giai đoạn tải |
| `B_0` | message | Backlog tại lúc bắt đầu tính toán |
| `B_max` | message | Mức backlog tối đa vận hành muốn cho phép |
| `s_body` | byte/message | Kích thước payload trung bình/percentile; phải đo theo đúng workload |
| `s_effective` | byte/message/replica | Chi phí lưu trữ hiệu dụng đã **đo**, bao gồm phần overhead phù hợp |
| `R` | replica | Số replica của queue; với quorum queue cần biết replica placement |
| `T_clear` | giây | Thời gian kể từ khi consumer phục hồi đến lúc backlog mục tiêu được xả |
| `ρ` | không đơn vị | Mức tải tương đối `λ/μ` khi `μ > 0` và hệ thống đo ổn định |

**Đơn vị phải thống nhất.** Nếu `λ` được đo bằng message/phút còn `T` nhập bằng giây, phép nhân phải đổi đơn vị. Không trộn `MB` (10^6 byte), `MiB` (2^20 byte), `GB` (10^9 byte) và `GiB` (2^30 byte).

### 2.1. Phân biệt capacity với throughput thực đo

Một consumer có thể đọc 200 message/giây khi RabbitMQ có sẵn message, nhưng chỉ 60 message/giây nếu phải gọi API downstream đang chậm. Vì thế:

- **`μ_nominal`**: năng lực lý thuyết, ví dụ số worker × số message/giây/worker trong điều kiện hoàn hảo.
- **`μ_effective`**: tốc độ **ack thành công thực tế**, sau khi tính thời gian DB/API, CPU, network, retry, concurrency, queue leader bottleneck và các lỗi.
- **`μ_recovery`**: tốc độ xử lý hiệu dụng được đo **khi queue có backlog lớn sau outage**, có thể khác tốc độ bình thường.

Chỉ sử dụng `μ_effective` hoặc `μ_recovery` đã đo để cam kết thời gian xả backlog. `message delivery rate` có thể cao hơn `ack rate` vì message bị retry/redeliver liên tục.

### 2.2. Đừng nhầm “publisher đã gửi” với “queue đã nhận”

Nếu broker có memory/disk resource alarm, RabbitMQ có thể chặn các publishing connections; lúc đó:

- Ứng dụng vẫn **muốn** gửi `2.000 event/s` nhưng queue thực nhận ít hơn.
- Phần chưa vào broker có thể nằm tại **producer outbox** hoặc hệ thống upstream.
- Nếu chỉ nhìn queue ingress thấp, bạn dễ kết luận sai rằng nhu cầu đã giảm.

Khi cần sizing toàn tuyến, đo **cả arrival bên ngoài**, **publisher confirm thành công**, **ingress từng queue** và **outbox pending**.

## 3. Công thức cân bằng backlog căn bản

Nếu trong một khoảng đủ ngắn, arrival `λ` và ack throughput `μ` gần như không đổi, bỏ qua TTL, reject, DLX, redelivery net và các đường xóa khác:

```text
B(t + Δt) = max(0, B(t) + (λ - μ) × Δt)

Trong đó:
  B: message chưa ack của một queue
  λ: message được nhập vào queue mỗi giây
  μ: message được ack thành công mỗi giây
  Δt: số giây
```

Dạng liên tục, có điều kiện:

```text
B(t) ≈ max(0, B0 + ∫0..t [λ(τ) - μ(τ)] dτ)
```

Dấu `max(0, ...)` diễn tả queue không thể có backlog âm. Khi queue đã rỗng, tốc độ ack **thực tế** không thể lớn hơn số message sẵn sàng; dù worker còn năng lực, không có message để xử lý.

Bảng suy luận:

| Quan hệ | Khi còn message | Kết luận |
| --- | --- | --- |
| `λ < μ` | Capacity xử lý vượt tốc độ đến | Backlog giảm dần, có khả năng bắt kịp |
| `λ = μ` | Mỗi giây xử lý đúng số message mới vào | Backlog cũ **không giảm** |
| `λ > μ` | Message vào nhanh hơn được ack | Backlog tăng, nguy cơ đầy queue/disk/alarm |
| `μ = 0`, `λ > 0` | Consumer dừng nhưng broker còn nhận message | Backlog tăng gần `λ × thời gian` |
| `λ ≈ 0`, `μ > 0` | Tạm dừng publisher, consumer còn chạy | Backlog giảm gần bằng ack throughput |

Giới hạn của mô hình: không tính TTL, `drop-head`, `reject-publish`, dead-letter, priority, in-flight requeue, tiêu thụ bằng nhiều route khác nhau hoặc sự chênh lệch giữa thời điểm ack đến và message thực sự hoàn tất business transaction. Khi những yếu tố đó đáng kể, phải đo chúng riêng hoặc mở rộng phương trình.

### 3.1. Ví dụ tăng backlog đều

Giả sử queue đã có `B0 = 50.000` message, hiện tại:

```text
λ = 2.000 message/s
μ = 1.600 message/s
Δt = 600 giây (10 phút)

Net growth = 2.000 - 1.600 = 400 message/s
B(600) = 50.000 + 400 × 600 = 290.000 message
```

Trong 10 phút hệ thống đã thêm **240.000 message** vào backlog dù consumer vẫn ack đều. Nếu giữ nguyên, backlog tiếp tục tăng. Tăng chỉ số “số consumer đang kết nối” không giải quyết được khi `μ_effective` vẫn chỉ 1.600 message/giây.

### 3.2. Dự đoán thời gian chạm queue capacity

Nếu backlog tăng đều với `λ > μ`:

```text
T_to_Bmax = (Bmax - B0) / (λ - μ)
```

Ví dụ: `Bmax = 500.000` message, `B0 = 100.000`, net growth `400 message/s`:

```text
T_to_Bmax = (500.000 - 100.000) / 400
          = 1.000 giây ≈ 16 phút 40 giây
```

Đây là **thời gian dự báo theo tốc độ không đổi**, không phải đảm bảo broker sẽ giữ đúng `500.000` message. Queue length limits, memory/disk alarm, publisher blocked, message TTL và các loại queue khác nhau có thể thay đổi kết quả trước khi tới con số này.

## 4. Ước lượng backlog sau gián đoạn consumer

### 4.1. Trường hợp consumer dừng hoàn toàn, broker còn hoạt động

Nếu mọi consumer của queue ngừng xử lý trong `T_outage` giây, publisher vẫn gửi bình thường và RabbitMQ **tiếp tục nhận/route/confirm** message:

```text
μ_outage = 0

B_after = B_before + λ_outage × T_outage
```

**Ví dụ chuẩn xuyên suốt bài:**

- Arrival vào `orders.created.q`: `2.000 message/s`.
- Trước sự cố, queue gần như rỗng: `B_before = 0`.
- Database downstream không khả dụng trong `15 phút = 900 giây`.
- Producer vẫn publish và broker vẫn chấp nhận message.

```text
Backlog tăng = 2.000 × 900
             = 1.800.000 message
```

Tổng số message chưa ack tăng khoảng **1,8 triệu**. Một phần có thể ở `messages_unacknowledged` nếu consumer giữ delivery trước khi dừng, còn phần lớn mới đến nằm ở `messages_ready`. Khi connection của consumer bị mất, delivery chưa ack có thể được requeue; **không cộng số redelivery này thành message mới**.

### 4.2. Consumer chỉ mất một phần năng lực

Nếu vẫn còn worker hoạt động với `μ_outage = 500 message/s`:

```text
Net growth = 2.000 - 500 = 1.500 message/s
B_after   = B_before + 1.500 × 900
          = B_before + 1.350.000 message
```

Vẫn cùng 15 phút nhưng backlog chỉ tăng `1,35 triệu`. Khi làm capacity plan, mô hình nên có **nhiều mức suy giảm**: 0%, 25%, 50% và 100% capacity xử lý còn lại.

### 4.3. Phân biệt consumer outage với broker outage

| Loại gián đoạn | Queue ở RabbitMQ còn nhận message? | Backlog chủ yếu tăng ở đâu? | Điều phải đo |
| --- | --- | --- | --- |
| **Consumer/DB down, broker khỏe** | Có thể **có** | RabbitMQ queue | `messages_ready + unacked`, rate ingress |
| **Một consumer instance down, còn instances khác** | Có | RabbitMQ queue, tốc độ tăng nhỏ hơn | Ack rate sau suy giảm |
| **Queue mất quorum** | Không tiếp tục commit an toàn trên queue đó | Producer outbox / upstream buffer; có thể pending publish chưa rõ kết quả | Confirm timeout/nack, external pending |
| **RabbitMQ node/broker unreachable** | Có thể không | External buffer/outbox; không thể giả định broker đã lưu message | Publisher confirms, recovery logic |
| **Publisher ngừng, consumer còn hoạt động** | Không có arrivals mới | Backlog RabbitMQ giảm | Ready/unacked, ack rate |

**Sai lầm nguy hiểm:** thấy DB dừng 15 phút thì tính `1,8 triệu message trong RabbitMQ` mà không kiểm tra broker có nhận được publisher confirms hay không. Nếu cả broker cũng down, dữ liệu chưa vào queue phải được giữ trong **outbox hoặc nguồn upstream khác**; nếu ứng dụng không có cơ chế lưu lại, event có thể **đã mất**, không phải chỉ “đang backlog”.

## 5. Tính thời gian xả backlog sau phục hồi

Sau khi consumer quay lại, publisher thường **vẫn tiếp tục gửi**. Vì vậy phải trừ tốc độ đến mới khi tính mức backlog giảm ròng:

```text
Net drain rate = μ_recovery - λ_after

Nếu μ_recovery > λ_after:
    T_clear ≈ B_after / (μ_recovery - λ_after)

Nếu μ_recovery <= λ_after:
    Backlog không thể tự xả bằng capacity hiện tại.
```

Trong ví dụ `1.800.000 message` của phần 4:

- Publisher vẫn gửi `λ_after = 2.000 message/s`.
- Hệ thống consumer phục hồi, ack được `μ_recovery = 3.000 message/s`.

```text
Net drain rate = 3.000 - 2.000 = 1.000 message/s

T_clear = 1.800.000 / 1.000
        = 1.800 giây = 30 phút
```

**Thời gian consumer outage 15 phút có thể tạo thời gian xả backlog 30 phút**, ngay cả khi consumer sau khi phục hồi xử lý **nhanh hơn** arrival bình thường.

### 5.1. Muốn xả trong đúng thời hạn?

Nếu có mục tiêu xả backlog trong `T_target` giây:

```text
μ_required >= λ_after + B_after / T_target
```

Vẫn ví dụ cũ, muốn xả toàn bộ trong **10 phút = 600 giây**:

```text
μ_required >= 2.000 + 1.800.000 / 600
            = 2.000 + 3.000
            = 5.000 message/s
```

Tăng tốc worker từ 3.000 lên 3.500 message/s **không đạt** mục tiêu 10 phút:

```text
T_clear = 1.800.000 / (3.500 - 2.000)
        = 1.200 giây = 20 phút
```

Không nên hứa SLA 10 phút nếu hệ thống thực tế mới đo được `3.500 ack/s` ở kịch bản có backlog/quorum/persistent messages.

### 5.2. Độ dự phòng và utilization

```text
ρ = λ / μ_capacity
```

Ở trạng thái bình thường, `ρ < 1` là điều kiện tối thiểu để queue có khả năng ổn định lâu dài (giả định arrival/service trung bình không thay đổi). Tuy nhiên:

- `ρ = 0,99` dù nhỏ hơn 1 vẫn **gần như không có headroom**, dễ tích backlog khi traffic burst.
- `ρ = 0,70` có thể để lại thêm năng lực hồi phục, nhưng không phải threshold chuẩn cho mọi dịch vụ.
- `μ_capacity` cần được đo khi backlog đủ lớn; nếu queue đang rỗng, **ack rate thấp không có nghĩa năng lực xử lý thấp**.

Chọn capacity target theo peak arrival windows, biến động độ trễ downstream, mức dự phòng cho node/consumer failure và mục tiêu xả backlog sau sự cố.

## 6. Tốc độ thay đổi theo giờ: tính backlog theo từng giai đoạn

Thực tế publisher không gửi đều cả ngày. Mạng chậm, database phụ thuộc quá tải, flash-sale hoặc batch import tạo những pha tải khác nhau.

Cách đơn giản là chia thành các đoạn thời gian mà `λ` và `μ` xấp xỉ cố định:

```text
B_next = max(0, B_current + (λ_phase - μ_phase) × duration_seconds)
```

Giả sử `B0 = 200.000` message:

| Giai đoạn | Thời gian | λ message/s | μ ack/s | ΔB | B cuối giai đoạn |
| --- | --- | ---: | ---: | ---: | ---: |
| Trước sự cố | Bắt đầu | — | — | — | 200.000 |
| DB down | 15 phút = 900 s | 2.000 | 0 | +1.800.000 | 2.000.000 |
| DB phục hồi, traffic cao | 10 phút = 600 s | 2.500 | 3.000 | −300.000 | 1.700.000 |
| Traffic hạ về 1.800/s | Đến khi hết backlog | 1.800 | 3.200 | −1.400/s | 0 sau ~1.214,3 s |

Thời gian xả kể từ khi database quay lại:

```text
Pha 1: 600 giây = 10 phút
Pha 2: 1.700.000 / 1.400 ≈ 1.214,3 giây ≈ 20 phút 14 giây

Tổng T_clear ≈ 30 phút 14 giây kể từ thời điểm phục hồi.
```

**Điểm mấu chốt:** không thể lấy trung bình `λ` toàn ngày rồi hứa consumer bắt kịp peak. Cần đo **theo khung thời gian phù hợp**: 1 phút, 5 phút, 15 phút, mùa vụ và khoảng peak liên tiếp.

### 6.1. Bảng tính tối thiểu

Có thể làm một bảng Excel/Google Sheets phục vụ capacity plan, mỗi hàng là một giai đoạn:

| Cột | Ý nghĩa | Công thức |
| --- | --- | --- |
| A: Start time | Bắt đầu đoạn tải | Giá trị nhập |
| B: Duration (s) | Số giây | Giá trị nhập |
| C: λ | Queue ingress/s | Giá trị đo/dự báo |
| D: μ | Successful ack/s | Giá trị đo/dự báo |
| E: Δ backlog | Message thay đổi | `=(C2-D2)*B2` |
| F: B end | Backlog cuối đoạn | `=MAX(0,F1+E2)` |
| G: Payload GiB | Ước lượng body bytes đang tồn | `=F2*size_bytes/1024^3` |

Thực tế nên có thêm cột về tỷ lệ retry, message expired/dead-lettered, queue routing fanout, disk byte multiplier và safety factor. **Không coi kết quả bảng tính là metric của broker**; kết quả cần đối chiếu test và monitoring.

### 6.2. Chú ý thời điểm queue trở về 0

Khi `B` giảm về 0 giữa một giai đoạn, công thức `max(0, ...)` giúp không âm. Phần năng lực `μ` còn dư sau thời điểm queue rỗng **không thể làm backlog âm**. Nếu cần tính SLA chính xác đến giây, xác định thời điểm xả xong trước khi sang giai đoạn tiếp theo.

## 7. Đổi số lượng message thành dung lượng lưu trữ

Ước lượng số message mới là bước đầu; capacity plan cần **bytes**, nhất là với durable/quorum queues.

### 7.1. Body bytes là mức ước lượng sơ bộ

```text
B_payload_bytes = B_messages × s_body_bytes
```

Trong ví dụ consumer outage 15 phút: `1.800.000 message`, body trung bình `1 KiB = 1.024 bytes`:

```text
Payload bytes = 1.800.000 × 1.024
              = 1.843.200.000 bytes
              ≈ 1,84 GB (thập phân)
              ≈ 1,72 GiB (nhị phân)
```

Đây là **payload body logic**; chưa có AMQP properties/headers, message index, storage representation, filesystem metadata, quorum Raft logs/segments, compaction, stream retention hoặc phần dữ liệu đã ack nhưng chưa được giải phóng.

### 7.2. Dùng `s_effective` đo trên workload thật

Để dự báo disk, dùng số liệu thực nghiệm:

```text
estimated_disk_per_replica
  ≈ B_messages × measured_effective_bytes_per_message

total_replica_data_across_nodes
  ≈ estimated_disk_per_replica × replica_count

planned_disk_capacity
  >= measured_peak_usage + operational_headroom + reserve_for_growth
```

Ví dụ kiểm thử cho thấy một message payload 1.024 bytes tạo ra **khoảng 1.400 bytes lưu trữ hiệu dụng trên một replica** trong giai đoạn test, giả sử ba replica và không có workload khác:

```text
1.800.000 × 1.400 = 2.520.000.000 bytes / replica (ước lượng)
Ba replica ≈ 7.560.000.000 bytes tổng trên ba node

Nếu áp dụng hệ số dự phòng 1,5 riêng cho lượng tăng này:
    7.560.000.000 × 1,5 = 11.340.000.000 bytes

Đây là phép tính planning, KHÔNG phải disk quota node.
```

**Quan trọng:** `1.400 bytes/message` và hệ số `1,5` là **giả định minh họa**, không phải hằng số nội bộ của RabbitMQ. Phải đo bằng traffic, message size distribution, queue type, replica settings, disk filesystem và phiên bản thực tế. Nếu ba replica đặt ở ba node, không cấp `11,34 GB` vào **mỗi node** theo cách máy móc; hãy phân bổ đúng workload của từng node, rồi cộng dung lượng cho các queue/replica khác và reserve trên từng filesystem.

### 7.3. Quorum queue, classic queue và stream

| Tài nguyên | Yếu tố ảnh hưởng disk | Cách ước lượng |
| --- | --- | --- |
| **Classic queue** | Message persistence, body/properties, queue store, queue index, requeue | Đo disk của node giữ queue, tính cả overhead và đỉnh RAM/disk |
| **Quorum queue** | **Mỗi replica** có dữ liệu/log, WAL, segment files, compaction, xử lý ack/delayed retries | Đo từng replica/node; thêm headroom cho log/compaction và recovery |
| **Stream** | Log segment theo retention, index, replication, thời gian/byte retention | Dùng ingest bytes/s × retention time × replicas, theo **semantics retention**, không lấy `messages_ready` như queue |
| **DLQ/retry queue** | Message chuyển sang queue khác, có thể giữ lâu; at-least-once DLX có thể giữ bản nguồn cho đến khi đích confirm | Tính backlog/TTL/replicas của **từng queue**, tránh bỏ sót hoặc double count khi tính storage |

**Không giả định mọi message trong RabbitMQ đều nằm trong RAM.** Quorum queue và stream có cấu trúc lưu trữ disk-centric, nhưng RAM vẫn được dùng cho kết nối, queue state, in-flight delivery, buffers, WAL và Erlang runtime. Disk đầy vẫn nguy hiểm ngay cả khi `messages_ready` thấp.

### 7.4. Độ lớn message không phân phối đều

Payload “trung bình 1 KiB” có thể che giấu một số message rất lớn. Nên đo:

- Trung bình, p50, p95, p99, max body size.
- Tỷ lệ message có headers lớn, persistent messages, message được nén hay chưa.
- Fan-out: một event tạo bao nhiêu bản ở các queue.
- Replication factor, retry loops, DLQ retention.
- Disk byte growth trong **kịch bản burst** và thời gian compaction/reclaim.

Đừng chỉ tăng disk dựa trên `N_messages × average_body`. Trong production, cần **forecast conservative** dựa trên percentiles, hiệu suất lưu trữ thực đo và reserve.

## 8. Tồn đọng và những giới hạn có thể khiến tính toán sai

### 8.1. Queue length limit không phải cơ chế lưu trữ vô hạn

RabbitMQ hỗ trợ policy `max-length` (số message) và `max-length-bytes` (body bytes), nhưng:

- Với **classic queue**, giới hạn độ dài thường tính các message **ready**, không tính unacked.
- Với **quorum queue**, có thêm delayed retries và message giữ cho at-least-once dead-lettering khi xét queue length; unacked consumer messages không tính vào giới hạn này.
- `max-length-bytes` đo **body bytes**, không đo toàn bộ overhead/replica disk footprint.
- Khi đạt limit, chính sách overflow có thể **drop-head** hoặc **reject-publish**; các outcome cần được quyết định theo semantics chứ không coi queue limit là “bảo đảm lưu đủ backlog”.

Ví dụ đặt policy giới hạn chỉ trong lab:

```bash
# Ví dụ lab: tối đa 2.000.000 message cho một queue; 
# reject-publish để producer biết nếu vượt capacity.
rabbitmqctl -p orders-prod set_policy \
  orders-capacity '^orders\.created\.q$' \
  '{"max-length":2000000,"overflow":"reject-publish"}' \
  --priority 10 --apply-to queues
```

**Không triển khai số 2.000.000 trực tiếp vào production**: nếu hệ thống yêu cầu tồn đọng lớn hơn, publisher sẽ bị từ chối và cần ứng dụng xử lý nack/confirm/return, lưu sự kiện ở outbox hoặc backpressure. Giá trị này cũng có thể xung đột với những policy TTL/DLX khác; hãy kết hợp và kiểm tra policy hiệu lực.

### 8.2. TTL, dead-letter, retry và poison messages

Nếu message có TTL 30 phút và consumer ngừng 1 giờ, số message còn lại có thể **ít hơn** `λ × T` vì message đã hết hạn. Nhưng đó là **mất tính kịp thời hoặc bị chuyển sang DLQ**, không có nghĩa hệ thống đã xử lý thành công.

Khi retry liên tục:

- Consumer có thể `nack/requeue` một message rất nhiều lần.
- **Delivery rate cao** nhưng **successful ack rate thấp**; mô hình cần dùng ack thành công chứ không lấy delivery rate.
- Một event có thể tồn tại trong retry queue, DLQ hoặc bị delayed; backlog nghiệp vụ toàn tuyến trải trên nhiều queue.
- Quorum queue có delivery limit và có thể dead-letter/drop sau số lần giao nhất định theo policy; logic capacity cần định nghĩa **tác vụ nào đã được giải quyết nghiệp vụ**, không chỉ queue depth.

Cần dựng một **inventory luồng dữ liệu**: main queue → retry queue/delayed retry → DLQ → replay/manual repair, rồi xác định trạng thái nào được tính “đã hoàn tất”.

### 8.3. Publisher blocked vì memory/disk alarm

RabbitMQ có thể phát **memory/disk resource alarm** khiến các publisher connections trên cluster bị chặn. Lúc đó:

```text
Business events generated/s = 2.000
RabbitMQ queue admitted/s   = 0..2.000 (có thể giảm mạnh)
Consumer ack/s              = tùy tình trạng queue

Backlog bên ngoài RabbitMQ có thể tăng ngay cả khi queue depth đứng yên.
```

Không “khắc phục” bằng cách giảm `disk_free_limit` xuống sát 0 hoặc đẩy memory watermark quá cao. Capacity plan phải để **disk headroom/RAM headroom** đủ cho tốc độ tăng backlog và hoạt động của broker/OS.

## 9. Cách đo `λ` và `μ` từ RabbitMQ và ứng dụng

### 9.1. CLI và Management API

Dùng đúng vhost và queue, ví dụ:

```bash
# Lấy snapshot queue; chạy lại định kỳ để so sánh theo thời gian
rabbitmqctl -p orders-prod list_queues \
  name type state messages_ready messages_unacknowledged \
  message_bytes_ready consumers

# Node resource alarms; liên quan publish throughput
rabbitmq-diagnostics alarms
rabbitmq-diagnostics status
```

Nếu một trường không được hỗ trợ bởi bản RabbitMQ/loại queue hiện tại, kiểm tra danh sách trường được phép của CLI và thay bằng Management API tương ứng; không suy ra trường “0” khi lệnh thực tế báo unsupported.

Management API (cần `rabbitmq_management`):

```http
GET /api/queues/orders-prod/orders.created.q
GET /api/queues/orders-prod
GET /api/nodes
```

Các trường phổ biến:

```json
{
  "name": "orders.created.q",
  "vhost": "orders-prod",
  "messages": 1801000,
  "messages_ready": 1800000,
  "messages_unacknowledged": 1000,
  "message_stats": {
    "publish_details": { "rate": 2000.0 },
    "ack_details": { "rate": 3000.0 }
  }
}
```

JSON trên chỉ là **dữ liệu giả định** minh họa. Tên và sự tồn tại của các trường `message_stats` có thể khác theo phiên bản, trạng thái sampling và loại queue. Cần kiểm tra rate trên **queue** đã chọn, không lấy aggregate publish rate của exchange khi fanout. `ack_details.rate` cũng phải được đối chiếu với ack semantics thực và xử lý batch ack/redelivery.

**Chỉ số rate snapshot** có thể đã được làm mượt theo sampling interval; đo theo nhiều cửa sổ 1 phút/5 phút và đối chiếu lịch sử. Khi `B` gần 0, ack rate thấp vì thiếu message, không thể suy ra `μ_capacity` từ snapshot.

### 9.2. Prometheus: thu thập theo queue

Với plugin `rabbitmq_prometheus` trên mỗi node, RabbitMQ có endpoint `/metrics/detailed` và có thể chỉ định nhóm metric:

```text
http://rmq-a.internal:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics
```

Các metric RabbitMQ 4.x được ghi trong tài liệu:

| Metric | Dùng để |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Số message ready |
| `rabbitmq_detailed_queue_messages_unacked` | Số delivery chưa ack |
| `rabbitmq_detailed_queue_messages` | Ready + unacked |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter message được ack ở queue; có thể dùng `rate` |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter deliveries đã redeliver |
| `rabbitmq_detailed_queue_consumers` | Số consumer tại queue |

Ví dụ PromQL đo backlog và ack/s:

```promql
# Ví dụ label queue="orders.created.q"; điều chỉnh theo output thực.
rabbitmq_detailed_queue_messages{
  queue="orders.created.q",
  vhost="orders-prod"
}

rate(
  rabbitmq_detailed_queue_messages_acked_total{
    queue="orders.created.q",
    vhost="orders-prod"
  }[5m]
)
```

Cần kiểm tra **label labels và metric families** của exporter phiên bản đang chạy. Khi cùng queue được báo bởi nhiều node, tránh **cộng trùng** cùng một logical queue nếu exporter chia theo replica/leader; lựa chọn nguồn metric và aggregation phải đúng. Metric ack/s đo **mức đã ack quan sát** chứ không phải CPU capacity; muốn đo throughput tối đa cần chạy backlog load test.

Metric `rabbitmq_detailed_queue_messages` **không mặc nhiên xuất hiện trên endpoint `/metrics` với cùng tên và cùng labels**: đây là metric từ nhóm **detailed**. Scrape từng node để không bỏ sót alarm/queue leader, nhưng cân đối cardinality khi cluster có rất nhiều queue.

### 9.3. Đo thêm từ Java/Spring AMQP

Các metric ứng dụng quan trọng:

| Metric | Vì sao cần |
| --- | --- |
| Sự kiện mới tạo/s | Nhu cầu business độc lập với broker |
| Producer pending outbox | Message chưa được broker xác nhận |
| Publisher confirms ack/nack/timeout | Phân biệt đã nhận trách nhiệm với tình trạng không rõ |
| Consumer successfully committed/s | Gần nhất với **`μ` nghiệp vụ** |
| Consumer delivery/s và redelivery/s | Phát hiện retry loop hoặc duplicate |
| Consumer in-flight, prefetch và concurrency | Phân tích chưa ack, saturation |
| DB/API latency p95/p99, error rate | Tìm nút cổ chai làm giảm `μ` |
| Oldest event age / end-to-end lag | Đo trải nghiệm thực thay vì chỉ message count |

Đừng lấy `consumer.onMessage() được gọi 3.000 lần/s` làm `μ=3.000` nếu chỉ `2.000/s` được DB commit thành công, còn lại ném exception hoặc requeue.

## 10. Consumer capacity: vì sao tăng số worker không tăng tuyến tính?

Ước lượng ban đầu:

```text
μ_ideal ≈ C × r_worker

μ_effective ≈ min(
    C × r_worker × efficiency,
    queue_bottleneck,
    database_or_external_service_capacity,
    network_or_storage_capacity
)
```

Ví dụ mỗi worker xử lý trung bình 125 ms/message nếu làm việc tuần tự:

```text
r_worker_ideal = 1 / 0,125 = 8 message/s
C = 400 worker  => μ_ideal = 3.200 message/s
```

Nhưng nếu DB chỉ phục vụ tối đa `2.500 transaction/s`, `μ_effective` **không thể đạt 3.200/s** bằng cách tiếp tục tăng worker. Thậm chí throughput có thể giảm khi DB connection pool/scheduler bị quá tải. Giới hạn một queue hot path của RabbitMQ có thể trở thành nút cổ chai khi chỉ dùng một queue để xử lý khối lượng cực lớn.

### 10.1. Prefetch: giới hạn in-flight, không phải công suất xử lý

Với manual acknowledgement, prefetch giới hạn số delivery chưa ack trên consumer/channel theo semantics RabbitMQ. Prefetch:

- Quá thấp có thể khiến consumer nhàn rỗi trong lúc đợi network/ack.
- Quá cao có thể làm tăng unacked, bộ nhớ và cạnh tranh không công bằng giữa consumer.
- **Không tự làm DB xử lý nhanh hơn**; tăng từ 100 lên 5.000 thường không biến `μ=2.000` thành `μ=10.000`.
- Một số loại queue, ví dụ quorum queue, áp giới hạn hoặc hành vi đặc thù.

Chọn prefetch dựa trên đo throughput, memory và latency. Tài liệu RabbitMQ nêu vùng khoảng 100–300 thường có hiệu quả cho nhiều workload nhưng đây **không phải giá trị bắt buộc**; với handler xử lý lâu, prefetch vài chục có thể phù hợp hơn.

### 10.2. Spring AMQP: mẫu cấu hình có kiểm soát

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_consumer
    password: ${RABBITMQ_PASSWORD}

    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 50
        concurrency: 8
        max-concurrency: 16
```

Đây là ví dụ **môi trường lab**; production nên dùng TLS 5671 và xác minh broker certificate/hostname. `concurrency` và `max-concurrency` quyết định số concurrent consumers do container quản lý, còn throughput cuối cùng phải được đo. Mỗi replica/instance của ứng dụng làm tăng concurrency tổng; nếu có 4 pod × 8 consumers = **32 consumers**, nhưng **không** suy ra 32 lần throughput.

Ví dụ listener minh họa ghi nhận xử lý thành công trước khi ack:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

import java.io.IOException;

public class OrdersConsumer {
    private final OrdersService ordersService;

    public OrdersConsumer(OrdersService ordersService) {
        this.ordersService = ordersService;
    }

    @RabbitListener(queues = "orders.created.q")
    public void receive(Message message, Channel channel) throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();

        try {
            // Hàm giả định: đọc eventId từ JSON, idempotent DB commit.
            // Chỉ khi transaction hoàn tất mới được ack.
            ordersService.processOnceFromJson(message.getBody());
        } catch (Exception failure) {
            // Ví dụ chỉ dùng nếu đã cấu hình DLX/retry queue và kiểm tra
            // việc trả message về retry/DLQ; nếu không có DLX,
            // requeue=false có thể khiến message bị loại bỏ!
            channel.basicNack(deliveryTag, false, false);
            return;
        }

        channel.basicAck(deliveryTag, false);
    }
}
```

Đoạn mã giả định `OrdersService` có phương thức idempotent; không phải triển khai đầy đủ retry/DLX. Trong thực tế cần phân loại lỗi transient/permanent, retry có delay và dead-letter policy; không `requeue=true` tức thì vô hạn gây bão redelivery. Delivery tag chỉ có hiệu lực trên **channel nhận message**, không giữ để ack trên channel mới sau reconnect.

Khi tính `μ`, đo **successful business commits/s** và **ack/s**, không chỉ số listener thread đang sống.

### 10.3. Quá tải một queue và chiến lược phân mảnh

Với luồng cần xử lý 50.000 message/s, một queue duy nhất có thể gây giới hạn CPU ở queue leader hoặc tạo tranh chấp nóng; nhiều consumers không nhất thiết vượt được nút cổ chai. Có thể:

- Chia thành nhiều queue theo business key/tenant/hash routing.
- Dùng consistent-hash exchange hoặc topic routing phù hợp.
- Cân nhắc RabbitMQ Streams/partitioned streams cho workload log/replay/throughput rất cao.
- Giữ thứ tự theo key nếu nghiệp vụ yêu cầu, không chỉ tăng partition để lấy tổng throughput.

Sau khi phân mảnh, tính `λ_i`, `μ_i`, `B_i` cho từng queue. **Một partition nóng** có thể tăng backlog trong khi tổng cluster utilization nhìn vẫn thấp.

## 11. Khi nào dùng Little's Law và message age?

Trong queueing theory, **Little's Law** phát biểu cho hệ thống ổn định theo trung bình dài hạn:

```text
L = λ_throughput × W

L: số job trung bình ở hệ thống
λ_throughput: throughput hoàn thành trung bình
W: thời gian job ở hệ thống (giây)
```

Nếu trung bình có `20.000` message đang chờ/xử lý, throughput ổn định `2.000 message/s`, có thể suy luận thời gian ở hệ thống trung bình `W ≈ 10 giây`, **nếu** điều kiện đo ổn định và xác định cùng phạm vi hệ thống.

**Không áp dụng Little's Law một cách máy móc khi outage đang diễn ra:** `λ` thay đổi nhanh, `μ=0` hoặc backlog tăng vô hạn, hệ thống không còn ở steady state. Dùng phương trình cân bằng backlog theo thời gian và **đo age trực tiếp** để đánh giá SLO.

### 11.1. Oldest message age có thể nghiêm trọng hơn queue depth

Một queue có 100.000 event nhưng xử lý 20.000/s có thể xả nhanh; queue có 10.000 event nhưng consumer xử lý 1/s có thể giữ event rất lâu.

Đối với mục tiêu nghiệp vụ “95% đơn hàng cập nhật trong 60 giây”, cần:

- Đóng timestamp tạo event hoặc bắt đầu xử lý trong payload/properties.
- Tại consumer đo `processing_completed_at - event_created_at`.
- Theo dõi p50/p95/p99 **end-to-end lag** và tuổi của **message cũ nhất chưa xử lý** nếu có cơ chế xác định an toàn.
- Phân biệt message bị delayed retry, TTL, DLX và message bị bỏ; consumer không nhận không có nghĩa task đã hoàn tất.
- Định nghĩa hành động khi event đã quá hạn nghiệp vụ: xử lý bù, DLQ có kiểm soát hoặc reconciliation, thay vì cố xả message lỗi thời bằng mọi giá.

`T_clear` là thời gian **hết backlog**, chưa chắc là thời gian end-to-end lag mọi message đạt SLA. Khi thiết kế recovery nên có **hai mục tiêu**: xả được backlog và giữ độ trễ nghiệp vụ trong phạm vi chấp nhận được.

## 12. Kiểm thử tải để biến dự báo thành capacity thực tế

### 12.1. Thiết kế phép thử có cùng semantics production

RabbitMQ PerfTest là công cụ benchmarking. Để kết quả có ý nghĩa, bài thử cần giống production ở các mặt:

- Quorum hay classic queue; số replicas và queue placement; durability.
- Kích thước body p50/p95/p99, headers/props, persistence.
- Publisher confirms (và max outstanding confirms), `mandatory`/returns nếu dùng.
- Manual consumer acknowledgements, prefetch, concurrency, batch ack nếu dùng.
- TLS, network, CPU, memory watermark, disk/PVC, storage IOPS và log compaction.
- Phần DB/API downstream nếu mục tiêu là **end-to-end processing rate**; PerfTest thuần RabbitMQ **không tự giả lập latency của DB**.

**Thử nghiệm publish không confirm hoặc auto-ack có thể cho throughput cao hơn hẳn hệ thống đơn hàng cần dữ liệu bền.** Không lấy kết quả tối đa đó làm `μ_recovery`.

### 12.2. Các bước đo

1. Chuẩn bị cluster staging độc lập, đủ disk dự phòng; tạo đúng queue type và replica layout.
2. Chạy baseline publisher/consumer với λ gần traffic bình thường, đo stable queue depth, publish confirm, ack rate, disk/RAM.
3. Tăng λ tới các bậc có kiểm soát, tìm ngưỡng `μ_effective` và độ trễ xử lý p95/p99 bắt đầu tăng.
4. Giả lập consumer outage **không xóa queue và không làm đầy disk**; đo `B(t)` tăng, publisher vẫn nhận confirm.
5. Khôi phục consumer, đo `μ_recovery`, `λ_after` và **thời gian thực** đến khi backlog đạt mục tiêu; đối chiếu với `B/(μ−λ)`.
6. Đo disk per node trước/sau, sự thay đổi RAM/FD, compaction/reclaim, network/DB bottlenecks, redelivery/DLQ.
7. Lặp lại cho peak bursts, một node/consumer bị mất, queue leader thay đổi, producer backpressure.
8. Lưu test configuration, sample metrics và chênh lệch giữa dự báo/thực tế để hiệu chỉnh hệ số capacity.

Một lệnh minh họa chạy PerfTest **giới hạn tốc độ và thời gian** trong lab, theo tùy chọn được tài liệu chính thức xác nhận (`-x` publishers, `-y` consumers, `-u` queue, `--rate` publish/s và `-z` giây):

```bash
java -jar perf-test.jar \
  -u capacity.test.q -x 1 -y 2 \
  --rate 2000 -z 60 \
  -f persistent -q 100 -c 100
```

Chỉ chạy trong staging khi PerfTest kết nối tới đúng node/vhost bằng tùy chọn `--uri` hoặc cấu hình môi trường được phê duyệt; tránh để credentials trong command line hoặc history. Kiểm tra `--help` của phiên bản sử dụng. `-f persistent` bật persistence; `-q 100` là prefetch, `-c 100` là giới hạn publisher confirms đang outstanding. PerfTest không thay cho test với database thật.

**Không chạy benchmark không giới hạn thời gian/tốc độ vào production**, đặc biệt khi cả disk và RAM đã gần watermark.

## 13. Monitoring và cảnh báo backlog/capacity

Một dashboard RabbitMQ phục vụ capacity nên có ít nhất:

| Nhóm | Chỉ số | Điều cảnh báo |
| --- | --- | --- |
| Nhu cầu | Business events generated/s; outbox pending | Sự kiện chưa được broker nhận do publisher blocked/down |
| Queue arrival | Queue ingress rate/s theo queue | λ tăng nhanh hơn baseline/peak |
| Processing | Ack success rate/s; business commit rate/s | μ giảm, DB/API chậm hoặc consumer down |
| Backlog | Ready, unacked, tổng message, message bytes | B vượt budget hoặc tăng liên tục |
| Độ trễ | Oldest event age; end-to-end p95/p99 | Vi phạm SLO dù B còn nhỏ |
| Nguồn lực | RAM/watermark, disk free/disk limit, CPU, FD, I/O latency | Resource alarm, cạn headroom |
| Replication | Quorum queue leader/member online, recovery/compaction | Không đủ quorum hoặc sync chậm |
| Kết nối/độ tin cậy | Publisher confirm nack/timeout, blocked state, consumer reconnect, redelivery/DLQ | Message chưa rõ kết quả, retry loop |

### 13.1. Một số ngưỡng cảnh báo từ mô hình

**Cảnh báo tăng backlog bền vững**:

```text
backlog_growth_rate = λ_5min - μ_5min

Nếu backlog_growth_rate > 0 kéo dài > N phút
và B > ngưỡng kinh doanh:
    Cảnh báo capacity hoặc dependency bottleneck
```

**Cảnh báo không kịp xả backlog**:

```text
if μ_recovery <= λ_after:
    status = "cannot catch up"
else:
    predicted_clear_time = B / (μ_recovery - λ_after)

if predicted_clear_time > recovery_SLO:
    cảnh báo "recovery objective at risk"
```

**Cảnh báo gần limit**:

```text
if λ > μ and Bmax > B:
    time_to_queue_budget = (Bmax - B) / (λ - μ)

if time_to_queue_budget < response_lead_time:
    phát cảnh báo trước khi queue / disk bắt đầu bị giới hạn
```

Cần tránh alert nhiễu: chỉ tính trong cửa sổ dài phù hợp, ưu tiên metric đã quan sát, cộng logic kiểm tra `λ`/`μ` có đủ samples. Nếu consumer chỉ chạy theo lịch, không báo critical chỉ vì `μ=0` ngoài khung hoạt động dự kiến.

### 13.2. Khi nào cần tính theo **bytes/second** thay vì messages/second?

Nếu message size dao động mạnh, `messages/s` không dự báo chính xác disk/network I/O. Bổ sung:

```text
incoming_payload_bytes_per_second
    ≈ λ × average_body_bytes

net_disk_growth_bytes_per_second
    = measured_actual_disk_usage_growth_rate
      (sau khi tính replica layout, overhead và compaction)
```

Dùng **byte metrics thực của broker/disk** để đánh giá headroom cho quorum queues/stream; đừng nhân payload trung bình với replication factor rồi cho đó là disk write rate cam kết.

## 14. Runbook theo tình huống

### 14.1. Consumer ngừng 15 phút, producer vẫn hoạt động

**Dấu hiệu:** `consumer count` giảm, `messages_ready` tăng, publisher confirms vẫn bình thường.

**Các bước:**

1. Xác nhận nguyên nhân dừng (DB/API, deploy, lỗi auth, consumer crash), tính `λ_actual` và `μ_actual`.
2. Dự báo backlog bằng `B_after = B0 + λ × outage_seconds`; cập nhật mỗi 1–5 phút nếu tốc độ thay đổi.
3. So sánh số message/disk tăng với **capacity safe budget** của RabbitMQ, đặc biệt quorum replicas.
4. Kiểm tra nguồn lực RAM, disk free limit, quorum status và confirm latency; nếu gần alarm, điều tiết producer và mở rộng an toàn.
5. Khi consumer trở lại, đo `μ_recovery`, dự báo `T_clear = B/(μ−λ)` và điều chỉnh concurrency **chỉ nếu DB và queue cho phép**.
6. Theo dõi p95 lag/oldest age, DLQ/duplicates, xác định kết thúc incident khi cả throughput và SLO đã phục hồi.

### 14.2. Publisher surge khiến backlog tăng dù consumer đang chạy

**Dấu hiệu:** consumer count ổn, ack rate cao nhưng publish rate cao hơn; `messages_ready` tăng liên tục.

**Các bước:**

1. So sánh arrival theo khung 1–5 phút, peak × duration, percentiles message size.
2. Tính `λ−μ`, dự báo thời gian đến capacity budget.
3. Thử giảm burst tại publisher bằng rate limiting/outbox, hoặc tăng consumer capacity nếu DB còn headroom.
4. Nếu một queue hot path, xem xét partition/sharding hoặc kiến trúc stream phù hợp.
5. Kiểm tra policy queue length/overflow, TTL và DLX để không âm thầm đánh mất sự kiện.
6. Đánh giá lại forecast sau thay đổi, không chỉ kiểm tra “consumer tăng lên”.

### 14.3. Broker blocked nhưng queue backlog không tăng

**Dấu hiệu:** RabbitMQ memory/disk alarm, publisher confirm trễ/timeout, queue ingress sụt; application outbox pending tăng.

**Các bước:**

1. Xác định node gây alarm, disk/RAM headroom và trạng thái quorum; xử lý nguồn pressure.
2. Đo **external backlog** ở outbox/producer buffer, không chỉ `messages_ready` trong broker.
3. Bảo đảm producer giữ event chưa confirm và retry idempotently, có backoff; không bỏ message khi confirm outcome chưa rõ.
4. Sau khi alarm clear, **điều tiết replay** từ outbox để tránh một đợt peak mới lại làm broker alarm.
5. Kết hợp λ live + λ replay khi tính `μ_required` và disk headroom sau phục hồi.

### 14.4. Retry storm: delivery rate cao nhưng completion rate thấp

**Dấu hiệu:** queue delivery/redelivery rate lớn, DB commits thấp, unacked/ready xoay vòng, disk/quorum Raft log có áp lực.

**Các bước:**

1. Đo `μ_success` độc lập với delivery rate.
2. Phân loại lỗi transient/permanent; dùng delayed retry và DLQ với số lần thử có giới hạn.
3. Cân nhắc tạm dừng nhóm message độc hại hoặc giảm tốc producer theo nghiệp vụ, không tạo vòng `basicNack(requeue=true)` liên tục.
4. Kiểm tra idempotency key, duplicate business writes, TTL và retention của retry/DLQ.
5. Tính backlog nghiệp vụ trên **tất cả queue trong pipeline** rồi xác định kế hoạch xử lý phần tồn.

## 15. Bài tập và đáp án

### Bài 1 — Consumer down 12 phút

Một queue hiện không có backlog. Ingress `λ=750 message/s`. Tất cả consumer dừng đúng 12 phút, RabbitMQ vẫn nhận publish thành công. Ước lượng backlog mới.

```text
12 phút = 720 s
B = 750 × 720 = 540.000 message
```

**Đáp án:** `540.000` message, chưa tính retry/DLX và message đã expired.

### Bài 2 — Muốn xả trong 6 phút

Từ bài 1, sau khi consumer phục hồi, `λ=750 message/s`. Cần `μ` bao nhiêu để xả `540.000` message trong 6 phút?

```text
T_target = 360 s
μ_required = 750 + 540.000 / 360
           = 750 + 1.500
           = 2.250 message/s
```

**Đáp án:** ít nhất `2.250 successful ack/s` trong mô hình lý tưởng; cần thêm dự phòng cho biến động và lỗi.

### Bài 3 — Tốc độ xử lý thấp hơn tốc độ đến

Producer gửi `1.200/s`, consumer thực xử lý `1.000/s`, queue ban đầu có `60.000` message. Sau 20 phút backlog bao nhiêu?

```text
Net growth = 200/s
20 phút = 1.200 s
B = 60.000 + 200 × 1.200 = 300.000 message
```

**Đáp án:** `300.000` message; backlog không tự xả nếu giữ nguyên tốc độ.

### Bài 4 — Fan-out

Một exchange nhận `3.000 event/s`, mỗi event được định tuyến tới hai queue độc lập. Consumer A ack `3.500/s`, consumer B ack `2.000/s`. Bên nào tăng backlog?

> Queue A có capacity vượt ingress và có thể xả backlog cũ. Queue B tăng khoảng **1.000 message/s**, nếu mọi event đều đến cả hai queue. Toàn cluster có **6.000 queue-message ingress/s** dù exchange publish rate là 3.000/s.

### Bài 5 — Dung lượng body và replicas

Sau sự cố, quorum queue có `900.000` message chưa ack, payload trung bình `2 KiB`, ba replica. Payload bytes logic bằng bao nhiêu? Tổng payload replica tối thiểu là bao nhiêu?

```text
Một bản: 900.000 × 2.048 = 1.843.200.000 bytes ≈ 1,72 GiB
Ba bản: 3 × 1.843.200.000 = 5.529.600.000 bytes ≈ 5,15 GiB
```

**Đáp án:** ~`1,72 GiB` payload logic, ~`5,15 GiB` payload qua ba replica **chưa tính** WAL/index/headers/compaction/reserve.

### Bài 6 — Queue ready thấp, có thể nói không backlog?

Queue báo `messages_ready=0` và `messages_unacknowledged=80.000`.

> Không. Có tới **80.000 delivery chưa được ack**. Nếu nhiều consumer đã mất connection, RabbitMQ có thể requeue các message này. Phải theo dõi xử lý nghiệp vụ/ack và redelivery.

### Bài 7 — Broker mất quorum và publisher confirm timeout

Ứng dụng tạo `500 event/s` trong 5 phút khi quorum queue không ghi được. Bạn thấy `messages_ready` không tăng. Có thể báo “không có backlog” không?

> Không. Có thể có tối đa **150.000 event phát sinh** đang ở external outbox/producer buffer, hoặc event đã bị mất nếu ứng dụng không có cơ chế lưu. Phải kiểm tra publisher confirm và external pending trước khi xác định số lượng thật.

### Bài 8 — Little's Law

Hệ thống ổn định với throughput `1.000 message/s`, có trung bình `5.000` message trong phạm vi đo. Thời gian trung bình W theo Little's Law?

```text
W = L / λ = 5.000 / 1.000 = 5 s
```

**Đáp án:** khoảng `5 giây` **khi** các giả định ổn định và phạm vi đo nhất quán. Không áp dụng con số này trực tiếp vào giai đoạn outage/catch-up.

## Tài liệu tham khảo

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue ready/unacked, concurrency, queue bottlenecks, prefetch và metrics.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): `messages`, `messages_ready`, `messages_unacknowledged`, rate từ HTTP API và các chỉ số node/queue.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): queue coarse/delivery metrics, `/metrics/detailed` và metric names.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, overflow và cách RabbitMQ tính queue limit.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replica, Raft/WAL, giới hạn và chi phí lưu trữ, dead-letter/delayed retry.
- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf): đặc điểm lưu trữ classic/quorum/stream và ý nghĩa của disk throughput.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): prefetch, successful acknowledgements, redelivery và publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn in-flight deliveries trên consumer.
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms): memory/disk alarm và ảnh hưởng đến tốc độ publish.
- [RabbitMQ — RabbitMQ PerfTest](https://perftest.rabbitmq.com/): đo throughput, persistence, publisher confirms, consumer rate và message size.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirms, flow control và kết nối bị blocked.

**Ghi nhớ:** ước lượng backlog bắt đầu bằng phương trình **`B_next ≈ max(0, B_current + (λ−μ)×Δt)`**, nhưng chỉ đúng nếu `λ` và `μ` được đo **trên cùng queue và cùng phạm vi thời gian**. Khi consumer dừng, backlog tích lũy theo arrival đã được broker chấp nhận; khi phục hồi, backlog chỉ giảm theo **phần công suất dư `μ−λ`**. Muốn dự báo sát thực tế phải bổ sung **fan-out, backlog ngoài RabbitMQ, redelivery/DLX, queue type/replicas, disk/ram headroom và xác nhận nghiệp vụ thành công**, rồi đối chiếu số tính với đo tải.
