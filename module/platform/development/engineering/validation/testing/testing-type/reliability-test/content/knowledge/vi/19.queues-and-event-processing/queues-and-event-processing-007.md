# Backpressure và giới hạn khi bộ đệm gần đầy

Trong một hệ thống xử lý bất đồng bộ, producer có thể tạo công việc nhanh hơn consumer xử lý. Các message, request hoặc job sẽ tích tụ trong buffer, queue, broker, thread pool hay connection pool. Khi bộ đệm gần đầy, hệ thống phải quyết định có tiếp tục nhận việc, làm chậm producer, từ chối công việc mới, lưu tạm sang nơi khác hay loại bỏ một phần tải. Nếu không có cơ chế điều tiết, bộ đệm có thể tăng đến giới hạn, làm cạn memory hoặc disk, tăng latency, gây timeout dây chuyền và cuối cùng làm nhiều thành phần cùng mất khả năng phục vụ.

Backpressure là cơ chế truyền tín hiệu áp lực từ nơi xử lý chậm về nơi tạo hoặc gửi công việc, để tốc độ đầu vào được điều chỉnh theo khả năng xử lý thực tế. Mục tiêu là giữ hệ thống trong vùng hoạt động có kiểm soát, bảo vệ tài nguyên và duy trì các bất biến nghiệp vụ khi tải tăng hoặc dependency suy giảm.

Trong kiểm thử độ tin cậy, cần chứng minh backpressure được kích hoạt trước khi buffer cạn, tín hiệu được truyền đúng qua các tầng, producer có phản ứng phù hợp, công việc không bị mất hoặc nhân đôi ngoài chính sách, và hệ thống có thể drain backlog sau khi tải trở lại bình thường. Bài học này tập trung vào bộ đệm gần đầy, giới hạn capacity, flow control, admission control, load shedding và các bằng chứng cần thu thập.

## 1. Buffer và backpressure trong luồng xử lý

Một luồng xử lý đơn giản gồm:

```text
Producer -> Buffer/Queue -> Consumer -> Dependency hoặc Storage
                 ^              |
                 |              |
                 +-- tín hiệu áp lực --+
```

Producer tạo công việc; buffer hấp thụ chênh lệch ngắn hạn giữa tốc độ đầu vào và đầu ra; consumer xử lý công việc. Buffer không làm tăng năng lực xử lý lâu dài. Nó chỉ trì hoãn thời điểm phải xử lý hoặc từ chối tải.

Ví dụ:

- API nhận request và đưa tác vụ vào queue.
- Event producer publish message đến broker.
- HTTP server giữ request trong thread pool.
- Database connection pool xếp hàng request chờ connection.
- Worker nhận job và giữ chúng trong bộ nhớ trước khi xử lý.
- Stream processor buffer record trong khi chờ downstream.

Nếu tốc độ producer cao hơn consumer trong một khoảng thời gian, backlog tăng. Nếu tình trạng kéo dài, buffer sẽ đầy. Khi đó, hệ thống cần giảm tốc độ đầu vào hoặc áp dụng một chính sách rõ ràng cho công việc mới.

## 2. Backpressure khác với buffering và load shedding

Ba khái niệm thường đi cùng nhau nhưng giải quyết các vấn đề khác nhau:

| Cơ chế | Vai trò | Hành vi điển hình |
|---|---|---|
| Buffering | Hấp thụ chênh lệch tải trong thời gian ngắn | Giữ công việc để consumer xử lý sau |
| Backpressure | Điều tiết tốc độ đầu vào theo năng lực xử lý | Yêu cầu producer chờ, giảm tốc hoặc tạm ngừng gửi |
| Admission control | Quyết định công việc mới có được nhận vào hệ thống không | Chấp nhận, trì hoãn hoặc từ chối trước khi chiếm thêm tài nguyên |
| Load shedding | Loại bỏ hoặc giảm một phần tải khi không thể xử lý hết | Từ chối request, bỏ telemetry không thiết yếu hoặc loại công việc theo ưu tiên |

Một queue lớn hơn không phải là giải pháp backpressure. Nó có thể kéo dài thời gian trước khi đầy, nhưng cũng làm tăng thời gian chờ và lượng dữ liệu cần phục hồi. Load shedding cũng không đồng nghĩa với backpressure: khi producer không thể giảm tốc hoặc buffer không thể mở rộng, hệ thống có thể phải từ chối một phần tải.

Một thiết kế tốt kết hợp buffer có giới hạn, backpressure ở ranh giới có thể kiểm soát và chính sách admission/load shedding phù hợp với nghiệp vụ.

## 3. Vì sao bộ đệm đầy gây ra sự cố dây chuyền?

Khi buffer tiến gần capacity:

1. Consumer xử lý chậm hoặc dependency phía sau bị suy giảm.
2. Message hoặc request tích tụ trong buffer.
3. Thời gian chờ tăng, công việc có thể hết deadline trước khi được xử lý.
4. Producer tiếp tục gửi và giữ thêm thread, connection hoặc memory.
5. Timeout khiến caller retry, làm tốc độ đầu vào tăng thêm.
6. Retry và queue backlog tiêu thụ tài nguyên của chính hệ thống đang quá tải.
7. Memory, disk, connection hoặc worker pool chạm giới hạn.
8. Một thành phần lỗi làm các thành phần upstream cũng timeout hoặc restart.

Đây là overload cascade. Hệ thống có thể chuyển từ chậm sang mất khả năng phục vụ rất nhanh nếu không có giới hạn và tín hiệu điều tiết.

### 3.1. Buffer che giấu tình trạng quá tải

Một queue có thể giúp API trả thành công nhanh vì request chỉ được enqueue. Nhưng nếu consumer không theo kịp, queue age và backlog tăng liên tục. Success rate ở API ingress có thể vẫn cao trong khi thời gian hoàn tất nghiệp vụ ngày càng dài.

Vì vậy, không chỉ đo request acceptance. Cần đo cả thời gian từ lúc nhận công việc đến lúc hoàn tất, queue age, consumer lag và tỷ lệ công việc quá hạn.

### 3.2. Buffer quá lớn làm tăng rủi ro

Buffer lớn hơn có thể:

- Tăng memory hoặc disk sử dụng.
- Tăng thời gian chờ của công việc.
- Giữ lại công việc đã hết hạn hoặc không còn giá trị.
- Tạo một đợt tải lớn lên dependency khi consumer phục hồi.
- Làm thời gian drain backlog dài hơn.
- Khi restart, tạo nhiều công việc cần replay hoặc reconciliation.

Capacity cần dựa trên burst có thể chấp nhận, deadline nghiệp vụ, tốc độ xử lý và tài nguyên dành cho queue, không chỉ dựa vào khả năng cấp thêm memory.

## 4. Mô hình tốc độ đầu vào, tốc độ xử lý và backlog

Đặt:

- λ (lambda): tốc độ công việc đến, thường đo bằng message/giây hoặc request/giây.
- μ (mu): tốc độ consumer xử lý hoàn tất.
- B: số công việc đang chờ trong buffer.
- C: capacity tối đa của buffer.

Nếu λ lớn hơn μ trong một khoảng thời gian và không có điều tiết, backlog tăng xấp xỉ theo chênh lệch:

```text
backlog growth rate = λ - μ
```

Ví dụ, producer gửi 900 message/giây, consumer xử lý 700 message/giây. Backlog tăng khoảng 200 message/giây. Nếu còn 12.000 slot trống, thời gian ước tính đến khi đầy là:

```text
12.000 / 200 = 60 giây
```

Đây là ước lượng đơn giản. Tốc độ thực tế có thể thay đổi do batch size, thời gian xử lý, partition skew, retry, consumer scaling hoặc dependency latency.

### 4.1. Utilization và vùng gần bão hòa

Với một worker pool có năng lực xử lý μ, utilization có thể được ước lượng bằng λ/μ trong mô hình đơn giản. Khi tải tiến gần năng lực tối đa, thời gian chờ thường tăng mạnh và biến động lớn hơn. Hệ thống không nên vận hành sát 100% capacity liên tục nếu cần hấp thụ burst và biến động.

### 4.2. Little's Law

Trong một hệ thống ổn định, Little's Law liên hệ số công việc trung bình trong hệ thống (L), tốc độ hoàn tất trung bình (λ) và thời gian lưu lại trung bình (W):

```text
L = λ × W
```

Nếu throughput là 500 công việc/giây và thời gian lưu trung bình là 2 giây, số công việc trung bình trong hệ thống xấp xỉ 1.000. Công thức hữu ích để kiểm tra tính hợp lý của capacity và latency, nhưng không dự đoán đầy đủ tail latency hoặc hành vi khi hệ thống đang mất ổn định.

## 5. Xác định capacity và giới hạn buffer

Capacity cần được giới hạn theo nhiều chiều:

- Số message hoặc request.
- Tổng byte trong buffer.
- Kích thước tối đa của một message.
- Số request đang in-flight.
- Số connection hoặc worker đang chờ.
- Thời gian tối đa một công việc được phép nằm trong queue.
- Disk quota, memory budget và giới hạn theo tenant.

Chỉ giới hạn số lượng message có thể không đủ. Một nghìn message nhỏ và một nghìn message chứa file lớn có mức sử dụng tài nguyên rất khác nhau.

### 5.1. Chọn capacity theo burst và deadline

Khi chọn capacity, xác định:

1. Burst lớn nhất cần hấp thụ mà không làm hỏng SLO.
2. Tốc độ consumer thấp nhất vẫn được kỳ vọng trong kịch bản suy giảm.
3. Thời gian tối đa nghiệp vụ chấp nhận chờ.
4. Bộ nhớ hoặc disk thực sự dành cho buffer.
5. Kích thước phân vị cao của message.
6. Số tenant hoặc partition có thể tạo hot spot.
7. Thời gian cần để drain backlog sau khi tải giảm.

Không chọn capacity chỉ từ một lần benchmark lý tưởng. Dùng tải đại diện và fault scenarios như dependency latency tăng, consumer restart hoặc mất một phần worker.

### 5.2. Bounded queue

Một bounded queue có giới hạn rõ ràng. Khi đầy, thao tác enqueue phải có hành vi được định nghĩa:

- Block producer trong thời hạn giới hạn.
- Trả kết quả từ chối hoặc overload.
- Chờ slot với deadline.
- Loại công việc theo policy.
- Ghi bền vững sang storage khác nếu thiết kế hỗ trợ.

Queue không giới hạn có thể làm vấn đề chuyển thành memory exhaustion. Bounded queue làm áp lực trở nên nhìn thấy được và cho phép hệ thống phản ứng trước khi cạn tài nguyên.

### 5.3. Giới hạn theo message count và byte

Nên cân nhắc cả hai:

- Max message count bảo vệ số lượng object và overhead quản lý.
- Max bytes bảo vệ memory/disk khi payload biến động.
- Max message size ngăn một payload bất thường chiếm phần lớn capacity.
- Max in-flight bảo vệ consumer và dependency downstream.

Kiểm thử cần tạo payload nhỏ, payload lớn và một payload sát giới hạn để xác minh các giới hạn áp dụng đúng.

## 6. High watermark, low watermark và hysteresis

Một hệ thống có thể dùng hai ngưỡng:

- High watermark: mức buffer bắt đầu kích hoạt backpressure hoặc ngừng nhận việc mới.
- Low watermark: mức backlog giảm đủ thấp để cho phép tăng tốc hoặc nhận tải trở lại.

Ví dụ, khi buffer đạt 80%, consumer hoặc producer nhận tín hiệu giảm tốc. Khi buffer giảm xuống dưới 50%, hệ thống mới gỡ chế độ hạn chế.

Khoảng cách giữa hai ngưỡng tạo hysteresis, tránh trạng thái bật/tắt liên tục khi backlog dao động quanh một điểm. Nếu chỉ dùng một ngưỡng, hệ thống có thể liên tục pause/resume, tạo dao động throughput và tải.

### 6.1. Các yếu tố của ngưỡng

Ngưỡng nên xét:

- Buffer count và bytes.
- Queue age và deadline của công việc.
- Consumer lag và tốc độ drain.
- Memory/disk pressure.
- Error rate và dependency latency.
- Khả năng mở rộng consumer.
- Thời gian propagation của tín hiệu backpressure.

80% không phải con số đúng cho mọi hệ thống. Buffer có message size rất biến động hoặc consumer có thời gian xử lý dài có thể cần ngưỡng thấp hơn. Cần đo và kiểm chứng bằng tải thực tế.

### 6.2. Thời gian giữ trạng thái

Có thể yêu cầu hệ thống duy trì dưới low watermark trong một khoảng thời gian trước khi resume hoàn toàn. Điều này giúp tránh resume ngay khi backlog giảm tạm thời rồi lại đầy khi burst tiếp theo đến.

Kiểm thử phải xác minh trạng thái, thời điểm chuyển và số lần chuyển. Một biểu đồ backlog đơn lẻ không đủ để chứng minh hysteresis hoạt động.

## 7. Các cách truyền backpressure

### 7.1. Synchronous blocking

Producer gửi công việc và chờ consumer hoặc buffer có slot. Khi downstream chậm, producer bị chặn hoặc nhận timeout. Cách này truyền áp lực trực tiếp nhưng có thể giữ thread và connection.

Giới hạn:

- Cần timeout rõ.
- Thread pool không được giữ vô hạn.
- Cancellation phải giải phóng tài nguyên.
- Không block event loop hoặc thread xử lý chung nếu framework yêu cầu non-blocking.

### 7.2. Non-blocking demand

Một số stream framework dùng mô hình demand: consumer yêu cầu một số lượng phần tử, producer chỉ gửi trong giới hạn đã yêu cầu. Khi consumer chậm, demand giảm hoặc dừng, nên producer không đẩy thêm dữ liệu vào buffer không giới hạn.

Kiểm thử cần xác minh:

- Producer tôn trọng demand.
- Không phát nhiều phần tử hơn giới hạn in-flight.
- Cancellation dừng việc phát mới.
- Buffer nội bộ có giới hạn.
- Lỗi downstream được truyền đúng về upstream.

### 7.3. Broker flow control

Message broker có thể điều tiết bằng:

- Pause/resume consumer hoặc partition.
- Giới hạn prefetch.
- Giới hạn unacknowledged message.
- Quota theo producer hoặc tenant.
- Broker-side throttling.
- Publish acknowledgment hoặc quota response.

Tên cấu hình và semantics khác nhau giữa broker. Cần đọc đúng hợp đồng của sản phẩm, đặc biệt khi acknowledgment có nghĩa là broker đã nhận, đã ghi bền vững hay đã replicate.

### 7.4. HTTP admission và phản hồi overload

API có thể từ chối request mới khi worker pool hoặc queue gần đầy. Một response overload thường dùng HTTP 429 hoặc 503 tùy ý nghĩa và contract:

- 429 thường biểu thị client gửi quá nhiều theo quota hoặc rate limit.
- 503 biểu thị service hiện không thể phục vụ.
- Retry-After có thể hướng dẫn thời điểm thử lại.

Không trả 200 chỉ vì request đã được nhận nếu hệ thống không thể lưu công việc bền vững. Nếu API chấp nhận bất đồng bộ, phải trả operation ID và có trạng thái truy vấn được.

### 7.5. Backpressure qua nhiều service

Trong chuỗi A → B → C, nếu C chậm, B cần giảm tốc nhận từ A; A cũng phải điều chỉnh theo tín hiệu từ B. Nếu B tiếp tục nhận vô hạn trong khi C không xử lý, backlog chỉ bị chuyển vị trí chứ không biến mất.

Mỗi hop cần:

- Capacity hữu hạn.
- Timeout/deadline.
- Giới hạn in-flight.
- Chính sách retry.
- Metric queue age và backlog.
- Cách truyền tín hiệu hoặc từ chối tải.

## 8. Admission control và load shedding khi buffer gần đầy

Admission control quyết định công việc mới có được vào hệ thống. Một quyết định có thể dựa trên:

- Số slot còn trống.
- Queue age.
- Consumer lag.
- Tài nguyên hiện tại.
- Deadline của request.
- Ưu tiên hoặc loại công việc.
- Quota theo tenant.
- Khả năng hoàn tất trước deadline.

### 8.1. Từ chối sớm

Từ chối sớm giúp client biết hệ thống chưa nhận trách nhiệm xử lý. Response cần phân biệt overload tạm thời với validation error hoặc business rejection.

Nếu request bị từ chối trước khi nhận vào queue, không được tạo side effect hoặc để lại trạng thái PENDING giả. Nếu request đã được nhận bền vững, response cần cung cấp operation ID để client truy vấn thay vì gửi lại bằng một identity mới.

### 8.2. Ưu tiên công việc

Khi capacity khan hiếm, có thể giữ công việc quan trọng và loại bỏ hoặc trì hoãn công việc ít ưu tiên:

- Giao dịch ghi nhận thanh toán có thể ưu tiên hơn refresh cache.
- Tác vụ người dùng đang chờ có thể ưu tiên hơn báo cáo nền.
- Telemetry debug có thể bị giảm trước audit record bắt buộc.

Ưu tiên cần được định nghĩa rõ để tránh starvation của nhóm thấp ưu tiên. Theo dõi thời gian chờ theo class và tenant.

### 8.3. Load shedding có kiểm soát

Không được loại bỏ tùy tiện message đã cam kết lưu bền vững. Nếu nghiệp vụ yêu cầu giữ message, khi đầy phải block, từ chối trước khi nhận hoặc lưu sang nơi bền vững có capacity và recovery policy rõ ràng.

Đối với dữ liệu có thể bỏ như một số metric hoặc refresh cache, cần xác định policy drop, đếm số item bị loại và cảnh báo khi vượt ngưỡng. Với audit, payment, order hoặc event bắt buộc, phải có chính sách bảo toàn.

## 9. Retry, timeout và backpressure

Retry có thể làm quá tải nặng hơn. Khi dependency chậm, caller timeout rồi retry, số request tăng dù năng lực xử lý không đổi. Nhiều lớp cùng retry có thể nhân số lần gọi.

Thực hành cần có:

- Retry chỉ cho lỗi có khả năng phục hồi.
- Exponential backoff và jitter.
- Max attempts và retry budget.
- Deadline tổng xuyên suốt các hop.
- Idempotency key cho thao tác có side effect.
- Giới hạn concurrency và in-flight request.
- Circuit breaker hoặc admission control khi dependency suy giảm.

### 9.1. Không xếp hàng retry vô hạn

Retry queue cũng chiếm capacity. Nếu retry liên tục trong lúc dependency chưa phục hồi, queue retry có thể cạnh tranh với công việc mới hoặc công việc có ưu tiên cao hơn.

Phân loại retryable và permanent failure. Đặt max age, retry count, backoff và dead-letter policy. Một message quá hạn có thể cần bỏ qua hoặc chuyển manual review theo nghiệp vụ.

### 9.2. Deadline và queue age

Một request có deadline 2 giây nhưng đã chờ trong queue 5 giây không còn giá trị nếu xử lý tiếp. Hệ thống cần kiểm tra deadline trước khi bắt đầu công việc, và có thể loại hoặc chuyển trạng thái EXPIRED theo policy.

Không giữ backlog gồm nhiều công việc đã hết hạn chỉ để tăng số liệu completion. Báo cáo nên phân biệt completed, expired, rejected, dead-lettered và unknown outcome.

### 9.3. Idempotency khi caller retry

Nếu API đã nhận công việc nhưng response bị mất, client có thể retry. Dùng cùng idempotency key để tra cứu operation cũ. Không tạo operation mới cho mỗi lần thử. Khi buffer gần đầy, cần tránh trường hợp request gốc được nhận nhưng retry lại bị nhận như một công việc độc lập.

## 10. Thiết kế buffer và queue an toàn

### 10.1. Bounded in-memory queue

Queue trong bộ nhớ cần giới hạn:

- Số phần tử.
- Tổng byte hoặc payload size.
- Thời gian chờ enqueue.
- Số consumer và concurrency.
- Hành vi khi đầy.

Không dùng một queue unbounded trong process server chỉ vì test tải thấp chưa thấy lỗi. Khi memory pressure tăng, GC có thể chạy thường xuyên, latency tăng và process có thể bị OOM.

### 10.2. Durable broker queue

Broker có thể lưu message xuống disk hoặc replicated log, nhưng vẫn có giới hạn:

- Disk quota và retention.
- Message size.
- Partition hoặc shard capacity.
- Replication bandwidth.
- Producer quota.
- Consumer lag và retention expiry.

Queue bền vững không đồng nghĩa capacity vô hạn. Khi retention bị vượt, message có thể hết hạn hoặc bị loại theo policy. Cần cảnh báo trước khi dữ liệu gần chạm giới hạn retention.

### 10.3. Prefetch và in-flight

Prefetch giới hạn số message consumer nhận trước khi ack. Prefetch quá lớn có thể làm nhiều message nằm trong memory của consumer và tăng số message bị redeliver khi process crash. Prefetch quá nhỏ có thể giảm throughput nếu round trip cao.

Chọn prefetch theo:

- Thời gian xử lý message.
- Kích thước payload.
- Số worker.
- Khả năng xử lý song song.
- Deadline và visibility timeout.
- Năng lực dependency downstream.

### 10.4. Batch size

Batch lớn giảm overhead nhưng tăng memory, thời gian xử lý và phạm vi retry khi batch thất bại. Batch nhỏ giảm lượng công việc in-flight nhưng có thể giảm throughput.

Kiểm thử cần đo cả throughput và tail latency, số item bị retry, memory, thời gian commit và khả năng resume.

## 11. Quan sát buffer và dấu hiệu sắp đầy

Không chỉ theo dõi phần trăm capacity. Các tín hiệu quan trọng:

| Metric | Ý nghĩa |
|---|---|
| Queue depth | Số công việc đang chờ |
| Queue bytes | Dung lượng payload đang lưu |
| Queue age / oldest age | Tuổi của công việc chờ lâu nhất |
| Arrival rate | Tốc độ công việc đến |
| Completion rate | Tốc độ xử lý hoàn tất |
| Consumer lag | Khoảng cách giữa dữ liệu đã tạo và đã xử lý |
| In-flight count | Công việc đã nhận nhưng chưa hoàn tất |
| Rejected/dropped count | Công việc bị từ chối hoặc loại bỏ |
| Enqueue wait | Thời gian producer chờ slot |
| Backpressure state | Trạng thái pause, throttle hoặc resume |
| Memory/disk usage | Tài nguyên lưu buffer |
| Retry/DLQ rate | Áp lực do lỗi xử lý và retry |

Queue depth thấp vẫn có thể nguy hiểm nếu consumer ngừng xử lý hoàn toàn hoặc queue có message rất lớn. Queue depth cao có thể chấp nhận tạm thời nếu age thấp và drain rate đủ nhanh. Kết hợp nhiều metric để quyết định.

### 11.1. Arrival rate và completion rate

Nếu arrival rate liên tục cao hơn completion rate, backlog tăng. Khi completion rate cao hơn arrival rate, backlog giảm. Theo dõi hai đường này giúp biết hệ thống đang tích tụ hay drain.

### 11.2. Queue age thường gần với trải nghiệm người dùng hơn

Một queue có 10.000 message nhưng consumer xử lý 20.000/giây có thể drain nhanh. Một queue chỉ có 100 message nhưng oldest age là 30 phút có thể đã vi phạm deadline nghiêm trọng.

### 11.3. Alert theo xu hướng và thời gian đến đầy

Cảnh báo có thể dựa trên:

- High watermark vượt ngưỡng trong một khoảng thời gian.
- Queue age vượt deadline.
- Arrival rate lớn hơn completion rate kéo dài.
- Dự báo time-to-full thấp hơn thời gian phản ứng.
- Memory/disk pressure tăng cùng backlog.
- Consumer lag không giảm dù đã scale worker.

Ước lượng time-to-full:

```text
time-to-full = free capacity / positive backlog growth rate
```

Chỉ dùng khi tốc độ tăng backlog tương đối ổn định; cập nhật dự báo theo cửa sổ quan sát và không coi đó là thời gian chính xác.

## 12. Kịch bản kiểm thử backpressure

### 12.1. Baseline

Ghi:

- Capacity theo count và bytes.
- High/low watermark.
- Arrival và completion rate.
- Queue age, depth và lag.
- Worker concurrency, prefetch và batch size.
- Memory, disk, CPU và connection pool.
- SLI/SLO và deadline nghiệp vụ.

Chạy tải bình thường đủ lâu để biết độ dao động tự nhiên trước khi tạo overload.

### 12.2. Tạo burst có kiểm soát

Tăng arrival rate theo từng bậc:

1. Dưới năng lực consumer.
2. Gần năng lực consumer.
3. Cao hơn năng lực consumer trong thời gian ngắn.
4. Duy trì tải cao đủ lâu để buffer tiến gần high watermark.
5. Dừng tăng tải hoặc giảm về mức bình thường.

Không nhảy ngay đến mức tối đa nếu chưa có stop condition. Theo dõi tài nguyên và dừng khi đạt ngưỡng an toàn.

### 12.3. Làm chậm consumer

Giả lập dependency chậm hoặc tăng thời gian xử lý handler. Quan sát backlog, queue age và tín hiệu backpressure. Xác minh producer giảm tốc hoặc nhận response overload theo thiết kế.

### 12.4. Tạo buffer gần đầy

Đưa queue đến gần high watermark, sau đó gửi thêm công việc:

- Producer có bị pause hoặc throttle không?
- API có trả 429/503 hoặc kết quả accepted có operation ID đúng không?
- Không có queue vượt capacity.
- Memory/disk không vượt giới hạn.
- Công việc đã được chấp nhận vẫn được bảo toàn.
- Công việc bị từ chối không để lại trạng thái giả.

### 12.5. Đạt capacity tối đa

Tạo tải đến khi buffer đạt giới hạn trong môi trường test. Xác minh chính sách đầy:

- Block có deadline và cancellation.
- Reject trả kết quả rõ ràng.
- Drop chỉ áp dụng cho class được phép.
- Durable spill có thể đọc lại và có quota.
- Không có deadlock hoặc thread starvation.
- Không tạo retry storm.

### 12.6. Phục hồi và drain

Khôi phục consumer hoặc dependency:

- Completion rate tăng.
- Queue depth và oldest age giảm.
- Backpressure được gỡ theo low watermark.
- Producer resume không tạo burst vượt capacity.
- Backlog drain không làm dependency quá tải trở lại.
- Công việc hoàn tất đúng thứ tự nếu ordering là yêu cầu.
- Không mất hoặc nhân đôi business effect.

## 13. Ví dụ: API nhận yêu cầu xử lý bất đồng bộ

Giả sử API nhận yêu cầu tạo báo cáo và đưa job vào queue. Worker xử lý 100 job/giây. Bình thường producer tạo 60 job/giây; trong một burst, tốc độ tăng lên 180 job/giây.

Khi burst bắt đầu:

1. Queue depth tăng khoảng 80 job/giây.
2. High watermark kích hoạt throttle.
3. API giảm admission hoặc trả 429/503 cho request mới theo contract.
4. Request đã được nhận bền vững có operation ID và có thể truy vấn.
5. Client bị từ chối retry theo backoff và jitter, không gửi lại liên tục.
6. Khi burst giảm về 60 job/giây, worker xử lý nhanh hơn tốc độ đến và backlog giảm.
7. Khi queue xuống dưới low watermark, admission được mở lại dần.

Ví dụ này giả định worker capacity ổn định và không có hot partition. Trong thực tế, cần đo queue age, kích thước job, retry, worker concurrency và dependency downstream.

### 13.1. Điều kiện đúng

- Không nhận nhiều job hơn capacity đã cam kết.
- Job đã được nhận có trạng thái bền vững.
- Request bị từ chối không tạo job.
- Retry cùng idempotency key không tạo job thứ hai.
- Queue không vượt giới hạn count/bytes.
- Queue age không vượt deadline ngoài policy.
- Backlog drain trong thời gian mục tiêu.

## 14. Ví dụ: consumer của event broker

Một topic nhận 5.000 event/giây, trong khi consumer group chỉ xử lý 4.000 event/giây. Lag tăng 1.000 event/giây nếu tốc độ này duy trì.

Các biện pháp có thể:

- Scale consumer nếu partition và dependency cho phép.
- Giảm producer rate bằng quota hoặc broker flow control.
- Giảm prefetch hoặc giới hạn in-flight.
- Tạm pause partition ít ưu tiên.
- Tối ưu handler nếu CPU hoặc I/O là bottleneck.
- Dùng bounded retry và dead-letter cho message lỗi lâu dài.

Không scale consumer vô hạn. Nếu consumer ghi vào database đã bão hòa, tăng worker có thể làm connection pool và database quá tải hơn. Backpressure cần phản ánh năng lực của toàn pipeline, không chỉ số worker.

## 15. Kiểm tra tính đúng đắn của dữ liệu khi buffer đầy

Khi buffer gần đầy, hệ thống có thể từ chối, trì hoãn, retry hoặc drop công việc. Cần phân loại rõ:

- **Accepted:** hệ thống đã nhận trách nhiệm xử lý; cần lưu bền vững hoặc có cơ chế phục hồi.
- **Rejected:** hệ thống chưa nhận công việc; caller có thể thử lại theo contract.
- **Deferred:** công việc được nhận nhưng sẽ xử lý sau; phải có operation ID và trạng thái.
- **Dropped by policy:** công việc bị loại theo quy tắc được công bố; phải đo và audit nếu cần.
- **Expired:** công việc hết deadline trước khi xử lý.
- **Unknown outcome:** caller không biết công việc đã được nhận/commit chưa; cần tra cứu trước retry.

Kiểm thử phải đối chiếu số operation được chấp nhận, từ chối, hoàn tất, hết hạn và dead-letter. Không chỉ đếm số message còn trong queue.

### 15.1. Ordering

Nếu các event của cùng một entity cần thứ tự, backpressure và pause/resume không được làm đảo thứ tự. Khi scale consumer hoặc rebalance partition, xác minh sequence và offset.

### 15.2. Duplicate delivery

Consumer có thể xử lý message rồi crash trước ack. Khi message được giao lại, idempotency hoặc inbox/deduplication phải ngăn side effect trùng. Backpressure không thay thế idempotency.

### 15.3. Dead-letter queue

Message không thể xử lý sau retry budget có thể chuyển DLQ. Kiểm tra:

- DLQ có capacity và retention.
- Message giữ nguyên metadata cần điều tra.
- Alert được phát khi DLQ tăng.
- Re-drive có kiểm soát và có idempotency.
- Re-drive không tạo vòng lặp vô hạn.

## 16. Backpressure và công việc ưu tiên

Khi buffer gần đầy, có thể áp dụng priority queue hoặc quota theo class. Tuy nhiên, ưu tiên phải tránh starvation.

Thiết kế cần nêu:

- Class nào bắt buộc phải giữ.
- Class nào có thể trì hoãn.
- Class nào có thể drop.
- Fairness giữa tenant.
- Max wait time cho class thấp ưu tiên.
- Cách đo số công việc bị trì hoãn hoặc loại.

Một tenant tạo burst không nên chiếm toàn bộ capacity nếu hệ thống có isolation theo tenant. Kiểm thử noisy neighbor bằng cách tăng tải một tenant và xác minh tenant khác vẫn có latency và success rate trong giới hạn.

## 17. Backpressure trong stream và reactive pipeline

Trong reactive stream, demand hoặc request count thể hiện số phần tử downstream sẵn sàng nhận. Producer không nên phát vượt demand nếu framework cam kết điều đó.

Các điểm cần kiểm tra:

- Demand được truyền ngược qua operator chain.
- Operator có buffer nội bộ hữu hạn.
- Async boundary có capacity và overflow policy rõ.
- Cancellation dừng công việc mới.
- Error được truyền về subscriber theo contract.
- Không có queue ẩn tăng vô hạn.

Một pipeline có thể có backpressure ở đầu nhưng một operator trung gian dùng unbounded buffer, khiến áp lực không truyền đến nguồn. Kiểm tra từng async boundary và executor.

## 18. Tương tác với memory, disk và garbage collection

Buffer trong memory giữ object, payload, metadata và reference đến các tài nguyên khác. Khi backlog tăng:

- Heap usage tăng.
- Garbage collection có thể chạy thường xuyên hơn.
- Allocation rate và pause time tăng.
- Thread giữ object lâu hơn.
- Process có nguy cơ OOM.

Buffer trên disk tránh giữ toàn bộ payload trong heap nhưng vẫn có giới hạn disk, I/O, page cache, file descriptor và retention. Disk gần đầy có thể khiến broker hoặc service không ghi được message mới.

Theo dõi đồng thời:

- Queue bytes và payload size distribution.
- Heap/RSS và GC pause.
- Disk usage và write latency.
- File descriptor và connection count.
- Memory pressure và OOM event.
- Backlog age và drain rate.

Không chỉ nhìn queue count. Một queue có ít message nhưng mỗi message lớn có thể gây memory hoặc disk pressure nghiêm trọng.

## 19. Các lỗi thiết kế thường gặp

- **Queue không giới hạn:** backlog làm cạn memory hoặc disk.
- **Chỉ giới hạn count:** payload lớn vẫn làm vượt byte budget.
- **Không có queue age:** message hết hạn vẫn chiếm capacity.
- **Không truyền áp lực upstream:** backlog chỉ chuyển từ tầng này sang tầng khác.
- **High/low watermark quá gần:** pause/resume liên tục.
- **Retry không giới hạn:** retry làm tăng tải trong lúc dependency suy giảm.
- **Scale consumer mù quáng:** downstream bị quá tải hơn.
- **Block không timeout:** thread hoặc connection bị giữ vô hạn.
- **Drop message đã accepted:** mất công việc đã cam kết.
- **Ack trước commit:** message mất khi consumer crash.
- **Không idempotent:** redelivery tạo side effect trùng.
- **Không có fairness:** một tenant hoặc class chiếm toàn bộ buffer.
- **Không giới hạn DLQ:** lỗi lâu dài chuyển thành backlog khác.
- **Resume quá nhanh:** consumer phục hồi tạo burst lên dependency.
- **Chỉ theo dõi queue depth:** bỏ qua queue age, bytes, lag và completion rate.

## 20. Checklist kiểm thử

| Nhóm | Câu hỏi xác minh |
|---|---|
| Capacity | Buffer có giới hạn count, bytes, item size và in-flight không? |
| Baseline | Arrival rate, completion rate, queue age và resource đã được ghi chưa? |
| Watermark | High/low watermark có hysteresis và thời gian giữ trạng thái không? |
| Propagation | Áp lực có truyền đến producer/upstream hay chỉ chuyển backlog? |
| Admission | Request mới được accept, defer hoặc reject theo contract không? |
| Full behavior | Khi đầy, block/reject/drop/spill có đúng policy và deadline không? |
| Retry | Retry có budget, backoff, jitter và idempotency không? |
| Consumer | Prefetch, concurrency, batch size và dependency capacity có được giới hạn không? |
| Ordering | Pause/resume, scale và rebalance có giữ ordering cần thiết không? |
| Data | Accepted, rejected, expired, DLQ và unknown outcome có được đối soát không? |
| Recovery | Backlog có drain, watermark có gỡ và producer resume có kiểm soát không? |
| Resource | Memory, disk, GC, connection và thread có nằm trong giới hạn không? |
| SLI/SLO | Success rate, latency, queue age và completion time có đạt mục tiêu không? |
| Fairness | Một tenant hoặc class có chiếm hết capacity không? |
| Evidence | Queue metrics, request/message ID, timestamps và reconciliation có lưu được không? |

## 21. Mẫu báo cáo

**Phạm vi:** [producer, buffer, broker, consumer, dependency và luồng nghiệp vụ].

**Capacity:** [max count, max bytes, max item size, in-flight và retention].

**Watermark:** [high/low threshold, hysteresis, thời gian giữ trạng thái].

**Baseline:** [arrival/completion rate, queue depth/age, lag, memory/disk và SLI].

**Fault/load:** [burst, consumer slowdown, dependency latency, worker loss hoặc broker quota].

**Backpressure:** [tín hiệu, thời điểm kích hoạt, producer response, admission và load shedding].

**Full behavior:** [block/reject/drop/spill, deadline, operation ID và số lượng từng loại].

**Retry/ordering:** [attempt, backoff, idempotency, offset, partition và duplicate].

**Recovery:** [consumer capacity, thời gian drain, thời điểm gỡ watermark và backlog cuối].

**Data correctness:** [accepted, rejected, expired, DLQ, unknown outcome và business invariant].

**SLI/SLO:** [success rate, p95/p99, queue age, completion time và resource].

**Kết luận:** [đạt/không đạt, giới hạn, bằng chứng, owner và hành động tiếp theo].

## 22. Quy trình thực hành từ đầu đến cuối

**Bước 1 — Chọn pipeline.** Xác định producer, buffer, consumer, downstream dependency và hành trình nghiệp vụ.

**Bước 2 — Đặt invariant.** Viết rõ công việc nào phải được giữ, công việc nào được từ chối hoặc drop, và cách nhận diện duplicate.

**Bước 3 — Chốt capacity.** Ghi max count/bytes, item size, in-flight, high/low watermark và deadline.

**Bước 4 — Thu baseline.** Đo arrival/completion rate, queue age, resource, latency và backlog.

**Bước 5 — Tạo burst.** Tăng tải theo bậc và ghi thời điểm queue vượt các ngưỡng.

**Bước 6 — Làm chậm consumer.** Tạo dependency delay hoặc giảm worker để buộc backlog tăng.

**Bước 7 — Xác minh backpressure.** Kiểm tra producer throttle/pause, API rejection, broker flow control và admission decision.

**Bước 8 — Đạt buffer limit.** Xác minh hành vi block/reject/drop/spill, không vượt resource budget và không mất accepted work.

**Bước 9 — Phục hồi consumer.** Khôi phục dependency/worker và quan sát drain rate, hysteresis, retry và fairness.

**Bước 10 — Đối soát.** Kiểm tra toàn bộ operation ID/message ID, business invariant, DLQ, duplicate và unknown outcome.

**Bước 11 — Đánh giá SLO.** Tính queue age, completion time, latency, error rate và thời gian trở lại trạng thái ổn định.

**Bước 12 — Lưu bằng chứng.** Lưu dashboard, log, trace, cấu hình capacity, experiment ID và báo cáo đối soát.

## 23. Ghi nhớ

Buffer chỉ hấp thụ chênh lệch tải trong thời gian hữu hạn; nó không tạo thêm năng lực xử lý. Khi producer gửi nhanh hơn consumer, backlog và queue age tăng. Backpressure truyền tín hiệu áp lực về upstream để giảm tốc; admission control quyết định công việc mới có được nhận; load shedding loại một phần tải theo policy khi hệ thống không thể xử lý hết.

Một thiết kế an toàn cần capacity hữu hạn theo count và bytes, giới hạn in-flight, deadline, high/low watermark có hysteresis, retry budget và chính sách rõ khi buffer đầy. Kiểm thử phải làm chậm consumer, tạo burst, đưa buffer gần đầy rồi phục hồi, đồng thời đối soát công việc accepted, rejected, expired, dead-lettered và UNKNOWN. Sau phục hồi, backlog phải drain trong giới hạn, producer resume có kiểm soát và dependency không bị quá tải lần nữa. Chỉ khi dữ liệu nghiệp vụ được bảo toàn, resource nằm trong ngân sách và SLI/SLO trở lại mục tiêu, backpressure mới được chứng minh là hoạt động đúng.
