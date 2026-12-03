# Backpressure, giới hạn công việc đang xử lý và độ dài hàng đợi

## 1. Vì sao hệ thống bất đồng bộ cần backpressure?

Trong một hệ thống bất đồng bộ, thành phần tạo công việc (producer) và thành phần xử lý công việc (consumer) thường chạy độc lập. Producer có thể nhận request, đọc message hoặc tạo task nhanh hơn tốc độ worker xử lý. Khi đó công việc chưa hoàn tất tích tụ trong queue, buffer hoặc danh sách task đang chờ.

Nếu hệ thống cứ nhận thêm việc mà không giới hạn, hàng đợi có thể tăng liên tục. Mỗi phần tử thường giữ dữ liệu đầu vào, metadata, callback, context, buffer hoặc tham chiếu tới tài nguyên khác. Bộ nhớ và các tài nguyên hữu hạn dần bị chiếm dụng; thời gian chờ tăng; request hết deadline trước khi được xử lý; retry làm tải tăng thêm. Cuối cùng, hệ thống có thể rơi vào tình trạng quá tải dây chuyền.

**Backpressure (áp lực ngược)** là cơ chế để một thành phần báo cho thành phần upstream rằng downstream đang gần hoặc đã đạt giới hạn năng lực, từ đó upstream giảm tốc, tạm ngừng gửi thêm việc, điều chỉnh lượng công việc đang bay hoặc từ chối nhận thêm. Mục tiêu là giữ lượng công việc trong hệ thống ở mức có thể xử lý, bảo vệ bộ nhớ và tài nguyên, đồng thời giữ latency trong giới hạn hợp lý.

Bài học thuộc chương **Bất đồng bộ** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là phân biệt backpressure với buffering, rate limiting và concurrency limiting; hiểu vai trò của bounded queue, giới hạn in-flight work, chính sách khi queue đầy và cách đo để điều chỉnh năng lực hệ thống.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Producer** | Thành phần tạo hoặc gửi công việc |
| **Consumer** | Thành phần nhận và xử lý công việc |
| **Queue** | Nơi giữ các work item đang chờ xử lý |
| **In-flight work / WIP** | Công việc đã được nhận nhưng chưa hoàn tất, gồm cả phần đang chờ và đang chạy theo phạm vi đo |
| **Backpressure** | Cơ chế truyền tín hiệu giới hạn năng lực từ downstream về upstream |
| **Bounded queue** | Hàng đợi có giới hạn số phần tử hoặc tổng dung lượng |
| **Admission control** | Quyết định nhận hay từ chối công việc mới dựa trên năng lực và chính sách |
| **Load shedding** | Chủ động loại bỏ hoặc từ chối một phần tải khi hệ thống quá tải |
| **Queueing latency** | Thời gian công việc nằm chờ trong queue trước khi được xử lý |
| **Saturation** | Trạng thái tài nguyên hoặc năng lực xử lý đã được sử dụng gần mức tối đa |

**Backpressure không làm downstream xử lý nhanh hơn.** Nó kiểm soát tốc độ đưa việc vào để lượng công việc không vượt quá khả năng xử lý và lưu giữ của hệ thống.

## 2. Producer và consumer có tốc độ khác nhau

### 2.1. Tốc độ đến và tốc độ xử lý

Gọi:

- \(\lambda\): tốc độ công việc đến (arrival rate), thường tính bằng request/giây.
- \(\mu\): tốc độ công việc hoàn tất (service/completion rate), cùng đơn vị.
- \(Q\): số công việc đang chờ trong queue.
- \(W\): thời gian trung bình một công việc nằm trong hệ thống, theo phạm vi đo.

Nếu trung bình \(\lambda < \mu\), hệ thống có cơ hội xử lý hết tải và queue có thể ổn định, dù burst ngắn vẫn có thể làm queue tăng tạm thời.

Nếu \(\lambda > \mu\) trong một khoảng đủ dài, backlog tăng. Trong mô hình đơn giản:

\[
\frac{dQ}{dt} \approx \lambda - \mu
\]

Khi producer tạo 1.200 item/giây còn consumer chỉ hoàn tất 900 item/giây, queue tăng trung bình khoảng 300 item mỗi giây nếu không có giới hạn hoặc cơ chế loại bỏ.

### 2.2. Burst khác với quá tải kéo dài

Một producer có thể gửi burst 5.000 item trong vài giây rồi trở lại tốc độ thấp. Buffer có thể hấp thụ burst nếu có đủ dung lượng và consumer có thể xử lý backlog sau đó.

Nếu tốc độ đến luôn cao hơn năng lực xử lý, tăng queue capacity chỉ trì hoãn thời điểm queue đầy. Nó không giải quyết mất cân bằng lâu dài.

| Mẫu tải | Hướng xử lý thường phù hợp |
|---|---|
| Burst ngắn, sau đó có thời gian rảnh | Buffer có giới hạn để hấp thụ burst |
| Tốc độ đến cao kéo dài | Giảm admission, tăng năng lực xử lý hoặc từ chối tải |
| Tải biến động theo thời gian | Backpressure động và giới hạn in-flight |
| Một tenant tạo phần lớn tải | Quota/fairness và giới hạn theo tenant |
| Downstream có giới hạn cứng | Giới hạn concurrency và queue theo năng lực downstream |

### 2.3. Vì sao queue vô hạn nguy hiểm?

Queue vô hạn có vẻ giúp producer không bao giờ phải chờ hoặc nhận lỗi. Nhưng nó chuyển quá tải thành backlog trong bộ nhớ:

- Mỗi item giữ payload và metadata.
- Task chờ có thể giữ closure, stack state hoặc tham chiếu object.
- Request đã hết deadline vẫn chiếm slot.
- Worker tiếp tục xử lý việc cũ trong khi request mới chờ lâu hơn.
- GC có thể phải quét nhiều object hơn và heap có thể tăng.
- Khi hết bộ nhớ, cả process hoặc máy có thể mất ổn định.

Một hệ thống phản hồi “đã nhận” cho mọi công việc nhưng không thể hoàn thành đúng hạn có thể tệ hơn hệ thống từ chối sớm và rõ ràng.

## 3. Queue length, in-flight work và giới hạn concurrency

Ba đại lượng này liên quan nhưng không giống nhau:

| Đại lượng | Bao gồm | Câu hỏi |
|---|---|---|
| **Queue length** | Item đã enqueue nhưng chưa được worker lấy | Có bao nhiêu việc đang chờ? |
| **Active concurrency** | Item hiện đang được worker thực thi hoặc giữ tài nguyên xử lý | Có bao nhiêu việc đang chạy? |
| **In-flight work** | Việc đã được nhận nhưng chưa hoàn tất; có thể gồm queued + active + một số trạng thái trung gian | Hệ thống đang chịu trách nhiệm bao nhiêu việc? |

Ví dụ, worker pool có 20 worker, queue chứa 300 item và có 20 item đang chạy. Nếu phạm vi in-flight tính cả queue và active work, tổng là 320.

### 3.1. Giới hạn concurrency

Concurrency limit giới hạn số việc được xử lý đồng thời. Ví dụ, một service chỉ cho tối đa 40 truy vấn database cùng lúc. Những truy vấn còn lại phải chờ, được xếp hàng có giới hạn hoặc bị từ chối.

Giới hạn concurrency bảo vệ tài nguyên downstream, nhưng nếu queue phía trước không giới hạn thì số việc chờ vẫn có thể tăng vô hạn.

### 3.2. Giới hạn queue

Queue capacity giới hạn số item chờ. Khi đầy, hệ thống cần một chính sách rõ ràng: block producer, trả lỗi, drop, coalesce hoặc chuyển sang nơi lưu trữ khác.

Queue limit bảo vệ vùng chờ, nhưng nếu active concurrency không giới hạn thì worker/task đang chạy vẫn có thể chiếm quá nhiều tài nguyên.

### 3.3. Giới hạn tổng in-flight work

Một giới hạn WIP tổng thể có thể bao gồm cả queued và active work:

~~~text
if in_flight >= max_in_flight:
    stop_accepting_or_apply_backpressure()
else:
    in_flight += 1
    accept(work)

on_completion(work):
    in_flight -= 1
~~~

Đây là giả mã khái niệm. Việc tăng/giảm bộ đếm phải an toàn đồng thời và phải xử lý mọi đường kết thúc: thành công, lỗi, timeout, cancellation và từ chối sau khi đã reserve slot.

### 3.4. Vì sao nên có nhiều lớp giới hạn?

Một service có thể đồng thời áp dụng:

- Giới hạn số request đang được nhận.
- Giới hạn queue chờ.
- Giới hạn worker concurrency.
- Giới hạn kết nối tới database hoặc dịch vụ ngoài.
- Giới hạn tổng buffer bytes.

Mỗi giới hạn bảo vệ một tài nguyên khác nhau. Chỉ giới hạn số task có thể chưa đủ nếu payload mỗi task rất lớn; chỉ giới hạn byte có thể chưa đủ nếu mỗi task tiêu thụ một connection đắt tiền.

## 4. Bounded queue: giới hạn hàng đợi

### 4.1. Cách hoạt động

**Bounded queue** có capacity tối đa. Khi queue chưa đầy, producer có thể enqueue. Khi queue đạt capacity, producer phải tuân theo chính sách overflow.

~~~mermaid
flowchart TD
    P["Producer"] --> Q["Bounded queue"]
    Q --> W["Consumer / worker"]
    Q --> F{"Queue đã đầy?"}
    F -->|"Chưa"| A["Enqueue item"]
    F -->|"Rồi"| B["Block / reject / drop / coalesce"]
    A --> Q
    B --> P
~~~

Sơ đồ minh họa các lựa chọn. Trong triển khai, kiểm tra capacity và enqueue phải được thực hiện như một thao tác đồng bộ phù hợp để tránh nhiều producer cùng thấy còn một slot rồi cùng vượt giới hạn.

### 4.2. Capacity theo số item hay theo byte?

Giới hạn theo số phần tử dễ quản lý nhưng giả định kích thước item tương đối đồng đều. Nếu một queue chứa object 1 KiB và object 20 MiB, capacity 100 item không phản ánh chính xác memory footprint.

Có thể dùng:

- **Item-count bound:** giới hạn số work item.
- **Byte-size bound:** giới hạn tổng payload/ước lượng bộ nhớ.
- **Weighted capacity:** mỗi item tiêu thụ một số permit theo kích thước hoặc tài nguyên.
- **Multi-dimensional budget:** giới hạn đồng thời item count, bytes, connections hoặc cost units.

Nếu kích thước item chỉ biết sau khi parse, hệ thống có thể cần giới hạn cả số request thô lẫn tổng dung lượng đã giải mã.

### 4.3. Queue capacity không phải mục tiêu để lấp đầy

Capacity là giới hạn an toàn, không phải mức sử dụng cần duy trì. Queue thường xuyên gần đầy có thể là dấu hiệu consumer không theo kịp, downstream bị nghẽn hoặc capacity đặt quá sát. Một queue lớn hơn có thể hấp thụ burst, nhưng cũng có thể làm queueing latency tăng.

## 5. Backpressure: truyền giới hạn về upstream

### 5.1. Backpressure propagation

Một pipeline có nhiều stage:

~~~mermaid
flowchart LR
    A["Source / producer"] --> B["Stage 1"]
    B --> C["Bounded queue"]
    C --> D["Stage 2"]
    D --> E["Downstream service"]
    E -. "capacity low / slow" .-> D
    D -. "queue near full" .-> B
    B -. "slow down / pause" .-> A
~~~

Nếu downstream chậm, queue trước nó tăng. Khi queue gần đầy hoặc đạt giới hạn, Stage 2 có thể ngừng yêu cầu thêm việc từ Stage 1. Stage 1 tiếp tục truyền tín hiệu ngược về source, giúp giảm tốc độ đầu vào.

### 5.2. Backpressure end-to-end

Backpressure chỉ thực sự bảo vệ toàn luồng nếu tín hiệu được truyền qua các tầng tới nơi có thể điều chỉnh tốc độ hoặc từ chối việc. Nếu một stage nhận tín hiệu “đang chậm” nhưng vẫn tiếp tục tạo task vào một queue không giới hạn ở tầng khác, backlog chỉ chuyển vị trí.

Hãy xác định toàn bộ nơi có thể tích tụ:

- Socket receive buffers.
- HTTP server request queues.
- Message broker subscriptions.
- Application work queues.
- Runtime task queues.
- Database connection wait queues.
- Client-side pending requests.

Một hệ thống có thể có nhiều queue độc lập; giới hạn một queue không bảo đảm tổng WIP toàn pipeline đã được giới hạn.

### 5.3. Pull-based và push-based flow

- **Push-based:** producer chủ động gửi item; consumer phải có cách báo tạm dừng, giới hạn hoặc từ chối.
- **Pull-based:** consumer chủ động yêu cầu item tiếp theo khi sẵn sàng; lượng yêu cầu có thể đóng vai trò backpressure tự nhiên.
- **Hybrid:** producer đẩy dữ liệu nhưng chỉ được gửi trong giới hạn credits/permits đã cấp.

Pull-based thường dễ điều chỉnh lượng công việc đang bay, nhưng nguồn dữ liệu có thể không hỗ trợ pull hoặc vẫn tạo tải ở tầng trước. Cần xem toàn bộ pipeline thay vì chỉ API gần consumer.

## 6. Backpressure khác buffering, rate limiting và concurrency limiting

Các kỹ thuật này thường phối hợp nhưng giải quyết những câu hỏi khác nhau:

| Cơ chế | Giới hạn điều gì? | Ví dụ |
|---|---|---|
| **Buffering** | Giữ dữ liệu tạm thời để hấp thụ chênh lệch tốc độ | Queue chứa 500 item |
| **Backpressure** | Yêu cầu upstream giảm hoặc ngừng gửi khi downstream thiếu năng lực | Consumer không request thêm item |
| **Rate limiting** | Giới hạn tốc độ nhận/xử lý theo thời gian | Tối đa 200 request/giây |
| **Concurrency limiting** | Giới hạn số thao tác đang chạy đồng thời | Tối đa 30 truy vấn DB |
| **Admission control** | Quyết định nhận thêm công việc hay từ chối | Từ chối request khi WIP đạt ngưỡng |
| **Load shedding** | Loại bỏ một phần tải để bảo vệ phần còn lại | Drop telemetry cũ khi quá tải |

### 6.1. Rate limit không nhất thiết giới hạn queue

Rate limiter cho phép 200 request mỗi giây. Nếu consumer chỉ xử lý được 100 request mỗi giây và rate limiter vẫn cho nhận 200, queue có thể tăng dù tốc độ đã bị giới hạn. Rate limit cần được đặt theo năng lực và kết hợp với queue/WIP bound.

### 6.2. Concurrency limit không giới hạn tốc độ dài hạn

Giới hạn 20 request đồng thời không tự giới hạn số request mỗi giây. Nếu mỗi request hoàn tất trong 1 ms, hệ thống có thể xử lý rất nhiều request/giây; nếu mỗi request mất 10 giây, throughput thấp hơn nhiều. Concurrency và throughput liên hệ qua thời gian xử lý.

### 6.3. Buffering không tự tạo backpressure

Một queue lớn chỉ hấp thụ chênh lệch tốc độ trong một khoảng thời gian. Nếu producer không được yêu cầu giảm tốc hoặc queue không có overflow policy, buffer có thể trở thành nơi tích tụ quá tải.

## 7. Little's Law: liên hệ WIP, throughput và thời gian chờ

Trong một hệ thống ổn định, với phạm vi đo nhất quán, **Little's Law** cho biết:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số item trung bình trong hệ thống (WIP).
- \(\lambda\): throughput/arrival rate trung bình trong trạng thái ổn định.
- \(W\): thời gian trung bình một item ở trong hệ thống.

Ví dụ, một service hoàn tất trung bình 100 request/giây và mỗi request ở trong hệ thống trung bình 0,5 giây:

\[
L = 100 \times 0.5 = 50
\]

Trung bình có khoảng 50 request đang ở trong phạm vi hệ thống được đo, bao gồm queue và active work nếu định nghĩa WIP bao gồm cả hai.

### 7.1. Queue tăng làm latency tăng

Nếu throughput giữ nguyên nhưng WIP tăng, thời gian trung bình trong hệ thống tăng theo Little's Law. Một queue dài không chỉ tiêu thụ bộ nhớ; nó còn khiến công việc chờ lâu hơn.

### 7.2. Little's Law không dự đoán mọi tail latency

Định luật dùng các giá trị trung bình trong hệ thống ổn định. Nó không trực tiếp cho biết p95/p99, thời gian xử lý của từng request hoặc hành vi trong burst ngắn. Cần đo phân phối latency và queue age để hiểu tail behavior.

### 7.3. Phải dùng cùng một phạm vi đo

Không được lấy throughput toàn hệ thống nhưng chỉ đếm WIP ở một queue rồi suy ra latency end-to-end. Các đại lượng phải mô tả cùng một phạm vi: một stage, một queue hoặc toàn pipeline.

## 8. Queueing latency và hiệu ứng khi tải gần bão hòa

Khi utilization của một tài nguyên tiến gần 100%, chỉ một lượng biến động nhỏ trong thời gian xử lý cũng có thể làm queue tăng đáng kể. Nếu mọi worker luôn bận và request mới đến sát hoặc vượt năng lực hoàn tất, thời gian chờ có thể tăng nhanh.

### 8.1. Queue dài có thể làm request hết hạn trước khi chạy

Một request có deadline 2 giây nhưng nằm trong queue 3 giây đã hết giá trị trước khi worker bắt đầu. Xử lý request đó vẫn tiêu tốn CPU, database và network mà caller không còn nhận được kết quả hữu ích.

### 8.2. Queue age thường hữu ích hơn chỉ queue length

Queue length 100 có thể bình thường nếu consumer xử lý rất nhanh, nhưng có thể nghiêm trọng nếu item cũ nhất đã chờ 60 giây. Nên đo:

- Queue depth hiện tại.
- Thời gian chờ trung bình và p95/p99.
- Tuổi của item cũ nhất (oldest item age).
- Thời gian xử lý của consumer.
- Tỷ lệ item hết deadline trước khi được chạy.

### 8.3. Không phải queue nào cũng FIFO

Priority queue, deadline queue, per-tenant queue hoặc work-stealing deque có thứ tự khác FIFO. Queue length vẫn có ích, nhưng cần đo thêm độ trễ theo lớp ưu tiên và nguy cơ starvation.

## 9. Chọn chính sách khi queue đầy

Không có một overflow policy phù hợp cho mọi loại dữ liệu. Chính sách cần dựa trên semantics của công việc.

| Chính sách | Hành vi | Phù hợp khi | Rủi ro |
|---|---|---|---|
| **Block producer** | Producer chờ tới khi có slot | Producer có thể chờ và backpressure được truyền ngược | Có thể giữ thread/tài nguyên hoặc tạo deadlock nếu chặn sai tầng |
| **Reject new item** | Trả lỗi hoặc từ chối item mới | Request cần phản hồi rõ khi quá tải | Caller cần xử lý retry/fallback |
| **Drop newest** | Bỏ item mới đến | Item cũ có giá trị hơn item mới | Có thể bỏ dữ liệu vừa tạo |
| **Drop oldest** | Loại item cũ để nhận item mới | Dữ liệu mới quan trọng hơn, ví dụ trạng thái gần nhất | Có thể mất công việc cũ chưa xử lý |
| **Coalesce** | Gộp nhiều item thành trạng thái mới nhất | Nhiều update có thể hợp nhất | Không phù hợp nếu từng event đều phải được xử lý |
| **Sample** | Chỉ giữ một phần item | Telemetry/metrics không cần mọi mẫu | Có thể bỏ mất sự kiện hiếm |
| **Spill to durable storage** | Ghi backlog ra broker/disk | Có yêu cầu lưu bền và chấp nhận I/O | Chuyển áp lực sang storage, cần giới hạn dung lượng và retention |

### 9.1. Block producer có thể gây deadlock

Nếu producer đang giữ lock hoặc tài nguyên mà consumer cần để lấy item, việc block producer khi queue đầy có thể tạo deadlock. Không nên chờ capacity trong khi giữ lock không cần thiết hoặc giữ connection/transaction đắt tiền.

### 9.2. Drop cần có semantics rõ

Với thanh toán, giao dịch hoặc lệnh điều khiển, drop tùy tiện có thể làm mất nghiệp vụ. Với telemetry hoặc cập nhật trạng thái có thể thay thế, drop/coalesce có thể chấp nhận được. Chính sách phải được định nghĩa theo loại công việc, không chỉ theo tiện lợi triển khai.

### 9.3. Spill không phải dung lượng vô hạn

Chuyển queue sang disk hoặc message broker giúp hấp thụ backlog lâu hơn, nhưng storage vẫn hữu hạn và có latency/throughput riêng. Cần giới hạn retention, dung lượng, số consumer và hành vi khi broker cũng quá tải.

## 10. Admission control và load shedding

### 10.1. Admission control

Admission control kiểm tra năng lực trước khi nhận công việc:

~~~text
handle_request(request):
    if deadline_expired(request):
        reject(too_late)
    if in_flight >= max_in_flight:
        reject(overloaded)
    if downstream_budget_unavailable:
        defer_or_reject()
    reserve_capacity()
    enqueue_or_start(request)
~~~

Đây là giả mã. Việc reserve capacity và enqueue phải có tính nhất quán; nếu kiểm tra rồi mới reserve bằng hai thao tác không đồng bộ, nhiều request có thể cùng vượt giới hạn.

### 10.2. Load shedding

Load shedding chủ động bỏ bớt công việc khi hệ thống quá tải để phần còn lại tiếp tục hoạt động. Có thể:

- Từ chối request mới.
- Bỏ telemetry không quan trọng.
- Hủy công việc đã hết deadline.
- Giảm chất lượng hoặc dùng kết quả cache.
- Ưu tiên request quan trọng hơn.
- Tạm dừng feature phụ.

Mục tiêu không phải hoàn thành mọi việc bằng mọi giá; mục tiêu là duy trì dịch vụ cốt lõi trong điều kiện tài nguyên giới hạn.

### 10.3. Overload response cần rõ ràng

Một request bị từ chối nên có tín hiệu phù hợp để caller phân biệt overload với lỗi nghiệp vụ hoặc lỗi tạm thời khác. Có thể dùng status/error code, retry-after hoặc metadata về capacity nếu giao thức hỗ trợ.

Caller không nên tự động retry tức thì mọi lỗi overload; retry đồng loạt có thể làm hệ thống quá tải nặng hơn.

## 11. Giới hạn concurrency theo từng tài nguyên

Một request có thể sử dụng nhiều tài nguyên:

- CPU worker.
- Database connection.
- Network socket.
- File descriptor.
- GPU queue.
- Memory buffer.
- API quota của dịch vụ ngoài.

Giới hạn tổng số task có thể chưa đủ. Ví dụ, 50 task cùng chạy nhưng mỗi task mở 4 connection sẽ tạo 200 connection; database chỉ cho phép 100.

### 11.1. Semaphore hoặc permit budget

Có thể dùng semaphore/permit để giới hạn tài nguyên:

~~~text
acquire(database_permit)
try:
    query_database()
finally:
    release(database_permit)
~~~

Mỗi thao tác chỉ bắt đầu khi có permit. Permit phải được trả trong mọi đường kết thúc, kể cả lỗi, timeout và cancellation.

### 11.2. Nhiều budget cùng lúc

Một task có thể cần cả CPU slot và database permit. Nếu lấy các permit theo thứ tự khác nhau ở các đường code, có thể tạo deadlock hoặc giữ tài nguyên trong lúc chờ tài nguyên khác. Cần xác định thứ tự acquire, timeout và cơ chế release rõ ràng.

### 11.3. Budget theo tenant hoặc loại công việc

Giới hạn toàn cục bảo vệ hệ thống nhưng một tenant lớn có thể chiếm hết capacity. Có thể kết hợp:

- Global maximum.
- Per-tenant maximum.
- Per-priority-class budget.
- Per-downstream concurrency.
- Reserved capacity cho công việc quan trọng.

Giới hạn riêng cần được cân bằng để tránh một tenant ít tải không sử dụng hết quota trong khi tenant khác bị từ chối dù hệ thống còn capacity toàn cục.

## 12. Fairness và cô lập tải

### 12.1. Một queue chung

Một queue chung đơn giản và dễ tận dụng worker. Nhưng tenant tạo nhiều item có thể chiếm phần lớn queue, khiến tenant khác phải chờ lâu.

### 12.2. Per-tenant queues

Có thể tách queue theo tenant hoặc workload class rồi dùng scheduler round-robin, weighted fair queueing hoặc quota để phân phối worker. Cách này tăng fairness nhưng cần quản lý nhiều queue và xử lý queue rỗng/đầy.

### 12.3. Priority queue

Priority queue giúp công việc quan trọng được xử lý trước. Tuy nhiên, nếu item ưu tiên cao đến liên tục, item ưu tiên thấp có thể starvation. Cần aging, quota hoặc reserved worker để bảo đảm tiến triển cho lớp thấp.

### 12.4. Isolation không chỉ là queue

Tenant có thể dùng chung CPU, memory, database pool và network. Tách queue mà không giới hạn tài nguyên downstream chưa chắc tạo isolation thực sự. Cần đo và giới hạn tại các điểm tài nguyên bị chia sẻ.

## 13. Deadline, timeout và cancellation

### 13.1. Không xếp hàng việc đã hết hạn

Nếu request mang deadline, hệ thống có thể kiểm tra deadline trước khi enqueue, trước khi worker bắt đầu và trước khi gọi downstream. Công việc hết hạn không nên tiếp tục tiêu tốn tài nguyên nếu kết quả không còn giá trị.

### 13.2. Propagate deadline

Trong pipeline nhiều stage, mỗi stage nên nhận deadline còn lại hoặc deadline tuyệt đối theo clock phù hợp. Không nên cấp lại toàn bộ timeout cho từng stage vì tổng thời gian có thể vượt deadline end-to-end.

### 13.3. Cancellation phải giải phóng capacity

Khi task bị hủy, hệ thống cần:

- Loại item khỏi queue nếu chưa chạy và cấu trúc cho phép.
- Báo cancellation cho worker nếu đang chạy.
- Nhả semaphore/permit.
- Giải phóng buffer và tài nguyên tạm.
- Giảm in-flight counter đúng một lần.
- Xử lý kết quả đến muộn từ downstream.

Nếu cancellation chỉ đánh dấu task nhưng không giải phóng slot hoặc tài nguyên, hệ thống có thể tiếp tục bị coi là đầy dù công việc không còn hữu ích.

### 13.4. Timeout không tự dừng công việc ở downstream

Caller timeout không nhất thiết hủy được query database, RPC hoặc job đã được gửi đi. Cần propagate cancellation qua giao thức hỗ trợ; nếu không, downstream vẫn tiếp tục tiêu thụ tài nguyên và có thể trả kết quả không còn ai nhận.

## 14. Retry và khuếch đại tải

Khi hệ thống quá tải, client có thể retry vì timeout hoặc lỗi tạm thời. Nếu nhiều client retry cùng lúc, số request thực tế tăng lên dù số yêu cầu nghiệp vụ ban đầu không đổi. Đây là **retry amplification**.

### 14.1. Ví dụ

Giả sử 1.000 request ban đầu timeout. Mỗi request retry 2 lần ngay lập tức. Hệ thống có thể nhận tới 3.000 lần thử trong khoảng thời gian ngắn, làm queue và downstream càng quá tải.

### 14.2. Retry an toàn hơn

- Exponential backoff.
- Jitter để tránh retry đồng loạt.
- Giới hạn số lần retry.
- Tôn trọng Retry-After hoặc deadline.
- Dùng idempotency key cho thao tác có side effect.
- Retry ở một tầng được chọn, tránh nhiều tầng cùng retry nhân số lần.
- Dừng retry khi lỗi cho thấy capacity đã cạn.

### 14.3. Retry budget

Một hệ thống có thể đặt retry budget: chỉ cho phép một tỷ lệ hoặc số lượng retry nhất định so với request gốc. Khi budget cạn, trả lỗi hoặc chờ khoảng thời gian thích hợp. Điều này giúp retry không chiếm hết capacity dành cho request mới.

## 15. Backpressure trong asynchronous stream và credit-based flow

### 15.1. Demand-based stream

Một số API stream cho consumer yêu cầu số item mà nó sẵn sàng nhận, thường gọi là **demand**. Consumer chỉ cấp credits cho một lượng item hữu hạn; producer không gửi vượt quá demand đã cấp theo hợp đồng.

~~~text
consumer:
    request(10)

producer:
    emit tối đa 10 items theo demand hiện tại

consumer:
    xử lý xong một số items
    request thêm credits
~~~

Đây là mô hình khái niệm. Reactive Streams là một ví dụ về giao thức demand/backpressure giữa publisher và subscriber; chi tiết về request count, cancellation và signaling được định nghĩa bởi specification/API tương ứng.

### 15.2. Credits

Credit-based flow control cấp cho producer một số permit để gửi dữ liệu. Khi consumer xử lý xong item, nó có thể trả credit hoặc cấp thêm demand. Số item đang bay được giới hạn bởi số credit còn lại.

Credits có thể được tính theo item, byte hoặc đơn vị tài nguyên. Với payload có kích thước biến động, byte-based credit phản ánh memory pressure tốt hơn item count.

### 15.3. Pull không loại bỏ mọi queue

Ngay cả khi consumer pull, các tầng khác vẫn có thể buffer: network stack, client library, broker, runtime hoặc adapter. Cần xác định demand được truyền tới đâu và mỗi tầng có capacity bao nhiêu.

## 16. Backpressure trong network: flow control và congestion control

Backpressure trong ứng dụng có liên hệ với các cơ chế mạng nhưng không nên đánh đồng:

- **Flow control:** điều chỉnh lượng dữ liệu sender gửi dựa trên khả năng nhận của receiver. Trong TCP, receive window giúp receiver báo lượng dữ liệu còn có thể nhận vào buffer.
- **Congestion control:** điều chỉnh tốc độ gửi dựa trên tình trạng tắc nghẽn của mạng, nhằm tránh làm quá tải đường truyền.
- **Application backpressure:** điều chỉnh việc tạo/nhận công việc dựa trên năng lực xử lý của ứng dụng hoặc downstream service.

TCP flow control bảo vệ receiver buffer; congestion control bảo vệ mạng; application backpressure bảo vệ queue, worker và tài nguyên nghiệp vụ. Một ứng dụng vẫn có thể nhận dữ liệu qua socket nhanh hơn tốc độ xử lý logic dù TCP hoạt động đúng.

## 17. Thiết kế pipeline với capacity ở từng stage

Một pipeline nhiều stage cần xác định capacity riêng:

~~~mermaid
flowchart LR
    A["Source"] --> Q1["Queue 1<br/>max 200"]
    Q1 --> P["Parse<br/>4 workers"]
    P --> Q2["Queue 2<br/>max 100"]
    Q2 --> C["Compute<br/>8 workers"]
    C --> Q3["Queue 3<br/>max 40"]
    Q3 --> D["Database<br/>max 10 concurrent"]
    D --> O["Completed"]
~~~

Các con số chỉ là ví dụ. Nếu database chỉ xử lý 10 thao tác đồng thời, tăng compute workers lên 100 có thể chỉ làm queue 3 tăng nhanh hơn. Cần điều chỉnh capacity theo năng lực stage downstream và bộ nhớ mà mỗi item giữ.

### 17.1. Bottleneck quyết định throughput

Trong pipeline ổn định, throughput dài hạn bị giới hạn bởi stage có năng lực thấp nhất, trừ khi có batching, caching hoặc resource sharing làm thay đổi mô hình. Thêm worker ở stage không phải bottleneck thường không tăng throughput end-to-end.

### 17.2. Queue giữa stage hấp thụ biến động

Queue có thể tách nhịp thực thi giữa các stage và hấp thụ burst ngắn. Nhưng queue phải bounded; nếu downstream chậm kéo dài, upstream cần nhận backpressure.

### 17.3. Tránh queue chồng queue không rõ chủ

Một request có thể đi qua queue của web server, queue của runtime, queue của worker pool, queue của client database và queue của database server. Nếu mỗi tầng đều lớn, tổng latency và memory footprint khó dự đoán. Cần biết queue nào giữ request, ai chịu trách nhiệm timeout/cancel và nơi nào áp dụng admission control.

## 18. Ví dụ: API server bảo vệ database

Giả sử API server có thể nhận 2.000 request/giây trong khi database chỉ chịu được khoảng 300 truy vấn/giây ở mức latency mục tiêu.

Một thiết kế có thể:

1. Giới hạn tối đa 40 truy vấn database đồng thời.
2. Giữ queue chờ database có capacity hữu hạn.
3. Gắn deadline cho request.
4. Nếu queue đầy hoặc request đã hết deadline, từ chối sớm.
5. Dùng backpressure để giảm tốc độ nhận hoặc yêu cầu client retry sau.
6. Dùng circuit breaker nếu database đang lỗi hoặc latency tăng kéo dài.
7. Không retry đồng loạt ngay lập tức.

~~~text
Incoming request
       |
       v
Admission control
       |
       +-- over capacity --> reject / retry-after
       |
       v
Bounded DB queue
       |
       v
Semaphore: max 40 active queries
       |
       v
Database
       |
       v
Release permit + complete request
~~~

Giới hạn 40 không phải con số mặc định đúng cho mọi database. Nó cần được xác định bằng benchmark, connection limit, query duration, CPU/I/O của database và latency mục tiêu.

## 19. Chọn capacity và điều chỉnh theo tải

### 19.1. Những yếu tố cần biết

- Tốc độ đến trung bình và peak.
- Phân phối thời gian xử lý, không chỉ trung bình.
- Kích thước payload và bộ nhớ mỗi item.
- Số worker và CPU quota thực tế.
- Giới hạn database, network, file descriptor hoặc API quota.
- Deadline và latency mục tiêu.
- Khả năng retry, drop hoặc defer.
- Mức burst cần hấp thụ và thời gian consumer có thể bắt kịp.

### 19.2. Ước lượng queue capacity

Có thể bắt đầu bằng một ngân sách bộ nhớ:

\[
queue\_capacity \leq \frac{queue\_memory\_budget}{average\_retained\_bytes\_per\_item}
\]

Đây chỉ là ước lượng ban đầu. Kích thước giữ lại thực tế có thể lớn hơn payload vì object metadata, buffer, references và allocator overhead. Nếu kích thước item biến động mạnh, nên giới hạn bytes hoặc dùng weighted permits thay vì chỉ item count.

### 19.3. Capacity và latency budget

Queue capacity cũng nên phù hợp với thời gian chờ tối đa. Nếu consumer hoàn tất 100 item/giây, backlog 1.000 item tương đương khoảng 10 giây công việc theo tốc độ đó trong mô hình đơn giản. Nếu deadline end-to-end chỉ 2 giây, queue capacity lớn như vậy có thể giữ nhiều request đã mất giá trị.

Không thể suy ra latency chính xác chỉ bằng `queue length / throughput` khi thời gian xử lý biến động, nhiều worker hoặc nhiều lớp queue; nhưng phép tính giúp phát hiện capacity phi thực tế.

### 19.4. Điều chỉnh theo feedback

Một controller có thể quan sát queue depth, oldest age, worker utilization và downstream latency để điều chỉnh admission hoặc concurrency. Tăng concurrency quá nhanh có thể làm downstream quá tải; giảm quá mạnh có thể để tài nguyên rảnh. Cần smoothing, hysteresis và giới hạn thay đổi để tránh hệ thống dao động liên tục.

## 20. Đo lường backpressure và quá tải

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| **Arrival rate** | Tốc độ công việc đến |
| **Completion rate** | Tốc độ công việc hoàn tất |
| **Queue depth** | Số item đang chờ |
| **Queue capacity utilization** | Tỷ lệ capacity đã sử dụng |
| **Oldest queue age** | Item cũ nhất đã chờ bao lâu |
| **In-flight count/bytes** | Tổng số item hoặc dung lượng đang được giữ |
| **Active concurrency** | Số thao tác đang chạy |
| **Queue wait time** | Thời gian chờ trước khi xử lý |
| **Service time** | Thời gian consumer thực hiện một item |
| **Reject/drop rate** | Tỷ lệ công việc bị từ chối hoặc loại bỏ |
| **Timeout/cancellation rate** | Tỷ lệ công việc hết hạn hoặc bị hủy |
| **Retry rate** | Tỷ lệ thao tác được gửi lại |
| **Downstream saturation** | Mức sử dụng tài nguyên ở dependency |

### 20.1. Cách đọc một số mẫu metric

- Arrival rate cao hơn completion rate kéo dài: backlog sẽ tăng nếu không có shedding hoặc backpressure.
- Queue depth thấp nhưng active concurrency luôn đạt trần: worker/downstream đang bão hòa.
- Queue gần đầy và oldest age tăng: consumer không theo kịp hoặc có straggler.
- Reject rate tăng nhưng latency của request được nhận vẫn ổn: admission control có thể đang bảo vệ phần tải được phục vụ.
- Retry rate và arrival rate cùng tăng: cần kiểm tra retry amplification.
- In-flight bytes tăng dù item count ổn định: payload hoặc retained state có thể đang lớn hơn.

### 20.2. Dashboard không chỉ hiển thị queue length

Nên hiển thị cùng lúc:

- Arrival và completion rate.
- Queue depth cùng capacity.
- Oldest item age và p95/p99 queue wait.
- Active workers và concurrency limit.
- In-flight bytes.
- Reject/drop/timeout/retry.
- Downstream latency và error rate.

Queue length đơn lẻ không cho biết queue đang tăng, đang giảm hay có item bị kẹt quá lâu.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Queue càng lớn càng tốt.” | Queue lớn hấp thụ burst nhưng tăng memory và queueing latency. |
| “Bounded queue tự tạo backpressure.” | Nó chỉ giới hạn capacity; cần policy khi đầy và cơ chế truyền tín hiệu upstream. |
| “Backpressure làm consumer xử lý nhanh hơn.” | Nó điều chỉnh tốc độ đưa việc vào, không tăng năng lực downstream. |
| “Rate limit và concurrency limit giống nhau.” | Một cái giới hạn tốc độ theo thời gian, một cái giới hạn số thao tác đồng thời. |
| “Giới hạn worker là đủ.” | Queue, payload bytes và downstream resource vẫn có thể tăng vượt giới hạn. |
| “Async nghĩa là có backpressure.” | Async chỉ tách thời điểm thực thi/chờ; queue và task vẫn có thể tăng vô hạn nếu không giới hạn. |
| “Queue đầy thì cứ block producer.” | Block có thể giữ lock/tài nguyên hoặc gây deadlock; cần chọn policy phù hợp. |
| “Tăng queue capacity giải quyết sustained overload.” | Nếu arrival rate dài hạn lớn hơn service rate, queue lại đầy. |
| “Notify upstream là đủ dù vẫn có queue ẩn.” | Backpressure phải được theo dõi qua mọi tầng tích tụ công việc. |
| “Timeout ở caller tự hủy downstream work.” | Cancellation phải được propagate; downstream có thể vẫn chạy. |
| “Retry giúp request chắc chắn thành công.” | Retry đồng loạt có thể khuếch đại tải và làm hệ thống sụp đổ hơn. |
| “Queue length cho biết đầy đủ latency.” | Cần đo queue age, wait time và phân phối latency. |
| “Load shedding là mất dữ liệu tùy tiện.” | Đó là chính sách có chủ đích, chỉ áp dụng với loại công việc có semantics cho phép. |
| “TCP flow control bảo vệ queue ứng dụng.” | TCP bảo vệ receive buffer/network flow; ứng dụng vẫn cần backpressure riêng. |

## 22. Cách tư duy về backpressure và giới hạn công việc

~~~text
       PRODUCER / SOURCE
              |
       ADMISSION CONTROL
              |
       BOUNDED QUEUE
              |
       CONCURRENCY LIMIT
              |
       CONSUMER / DOWNSTREAM
              |
       COMPLETION / RELEASE
              |
       CAPACITY TRỞ LẠI
              |
       UPSTREAM ĐƯỢC PHÉP GỬI THÊM
~~~

Backpressure kiểm soát tốc độ công việc đi vào dựa trên năng lực downstream. Bounded queue giới hạn phần việc chờ; concurrency limit giới hạn phần việc đang chạy; in-flight limit giới hạn tổng công việc mà hệ thống đang giữ trách nhiệm. Admission control quyết định có nhận thêm hay không, còn load shedding loại bỏ tải mà hệ thống không thể phục vụ an toàn.

Khi thiết kế pipeline bất đồng bộ, hãy xác định **queue nằm ở đâu, item giữ bao nhiêu bộ nhớ, giới hạn nào bảo vệ từng tài nguyên, tín hiệu backpressure truyền tới producer ra sao, queue đầy thì xử lý thế nào và deadline/cancellation có giải phóng capacity không**. Theo dõi arrival rate, completion rate, queue age, in-flight work và downstream saturation để điều chỉnh. Cách làm này giúp hệ thống giữ được độ ổn định và latency có thể kiểm soát khi tải biến động, độc lập với một ngôn ngữ lập trình cụ thể.
