# Giới hạn prefetch, concurrency và buffer ở các toán tử bất đồng bộ

Các pipeline bất đồng bộ giúp nhiều công việc tiến triển đồng thời, nhưng mỗi tầng có thể giữ task, payload và resource trong lúc chờ. Nếu source phát nhanh hơn downstream xử lý, dữ liệu tích lũy trong queue; nếu concurrency quá cao, nhiều request cùng chiếm connection, thread, direct memory hoặc quota của dependency; nếu prefetch quá lớn, operator yêu cầu trước nhiều phần tử và giữ chúng trong bộ nhớ trước khi cần.

Prefetch, concurrency và buffer là ba giới hạn khác nhau. Concurrency giới hạn số operation đang hoạt động; prefetch giới hạn số phần tử được yêu cầu trước từ upstream hoặc mỗi inner publisher; buffer giới hạn số phần tử chờ giữa các tầng. Phải thiết kế cả ba theo một ngân sách end-to-end, đồng thời tính payload theo byte, cancellation, queue overflow và số replica. Chỉ giới hạn thread hoặc số task là chưa đủ nếu mỗi task giữ một payload lớn.

## 1. Vì sao pipeline bất đồng bộ cần giới hạn?

Một pipeline có thể gồm:
- Ingress nhận request hoặc message.
- Operator biến đổi dữ liệu.
- flatMap gọi nhiều dependency đồng thời.
- Scheduler chuyển công việc sang worker khác.
- Buffer giữ phần tử chờ downstream.
- Consumer xử lý kết quả, ghi database hoặc gửi message.

Mỗi async boundary có thể tạo queue hoặc giữ in-flight operation.

~~~text
Ingress
   |
   v
Source / upstream
   |
   v
Prefetch queue
   |
   v
flatMap (max concurrency = C)
   |        |        |
   v        v        v
 inner 1  inner 2  inner C
   |        |        |
   +--------+--------+
            |
            v
      downstream buffer
            |
            v
       slow consumer
~~~

Nếu upstream tạo 10.000 phần tử/giây nhưng downstream chỉ xử lý 2.000 phần tử/giây, backlog tăng khoảng 8.000 phần tử/giây cho đến khi queue đầy hoặc process hết memory. Tăng concurrency có thể cải thiện throughput nếu downstream còn capacity; nhưng nếu dependency đã bão hòa, concurrency cao chỉ làm nhiều request cùng chờ và giữ resource.

### 1.1. Ba khái niệm cần tách biệt

| Khái niệm | Câu hỏi được trả lời | Tài nguyên được giới hạn |
| --- | --- | --- |
| Concurrency | Có bao nhiêu operation đang chạy hoặc in-flight cùng lúc? | Connection, stream, thread, remote quota, CPU |
| Prefetch | Upstream được yêu cầu trước bao nhiêu phần tử? | Demand và số phần tử được giữ sớm |
| Buffer | Có bao nhiêu phần tử được phép chờ giữa các tầng? | Heap, direct memory, queue capacity, latency |

Ba giá trị có quan hệ nhưng không thể thay thế nhau. Concurrency thấp không bảo đảm memory thấp nếu mỗi operation giữ nhiều dữ liệu. Prefetch nhỏ không bảo đảm queue downstream nhỏ nếu một operator khác có buffer lớn. Buffer hữu hạn không bảo đảm downstream không bị quá tải nếu producer liên tục retry sau rejection.

## 2. Backpressure và Reactive Streams demand

Reactive Streams định nghĩa một cơ chế demand: Subscriber yêu cầu số phần tử bằng Subscription.request(n). Publisher tuân thủ contract không được gửi nhiều onNext hơn tổng demand đã được yêu cầu.

~~~java
subscription.request(32);
~~~

Lệnh này cho phép upstream phát tối đa 32 phần tử chưa được bù demand. Sau khi consumer xử lý, nó có thể yêu cầu thêm.

### 2.1. Demand không phải queue capacity

request(n) là tín dụng demand, không nhất thiết là một queue có đúng n slot. Operator có thể:
- Yêu cầu upstream trước.
- Giữ phần tử trong internal queue.
- Chia demand cho nhiều inner publisher.
- Replenish demand theo batch.
- Chuyển dữ liệu qua scheduler boundary.

Vì vậy, cần đọc semantics của từng operator và thư viện thay vì suy ra memory footprint chỉ từ một giá trị request.

### 2.2. Unbounded demand

request(Long.MAX_VALUE) thường được xem là demand không giới hạn. Khi downstream yêu cầu vô hạn, upstream không còn được điều tiết bởi demand ở boundary đó. Nếu upstream hoặc một operator phát nhanh, dữ liệu có thể tích lũy ở buffer phía sau.

Không dùng unbounded demand với nguồn dữ liệu có tốc độ không kiểm soát nếu downstream có thể chậm. Một số operator hoặc adapter chuyển nguồn push/hot thành Reactive Streams có thể phải buffer hoặc áp dụng overflow policy riêng.

### 2.3. Backpressure không tự làm chậm mọi nguồn

Cold publisher có thể tạo dữ liệu theo demand. Hot source như event listener, callback API, socket event hoặc broker callback có thể tiếp tục phát độc lập với demand downstream.

Khi nối hot source vào pipeline, cần xác định:
- Nguồn có hỗ trợ pause/resume không?
- Có thể giới hạn upstream production không?
- Có queue trung gian không?
- Khi queue đầy sẽ block, drop, reject hay ghi bền vững?
- Có thể yêu cầu upstream gửi lại message không?

Nếu nguồn không thể pause, backpressure cần được chuyển thành một policy cụ thể như bounded buffer, drop, latest, rejection hoặc durable queue.

## 3. Concurrency: giới hạn số operation đang hoạt động

Concurrency là số operation có thể tiến triển đồng thời. Ví dụ flatMap có thể subscribe nhiều inner publisher; mỗi inner có thể đang chờ HTTP response, đọc socket hoặc chạy một query.

### 3.1. Concurrency quá cao

Concurrency cao có thể:
- Làm cạn connection pool.
- Vượt giới hạn concurrent request của downstream.
- Tăng số socket và HTTP/2 stream.
- Giữ nhiều response body và buffer.
- Tăng context switching hoặc scheduler contention.
- Tạo nhiều query tranh lock.
- Tăng số operation còn chạy sau khi caller timeout.

Tăng concurrency không phải lúc nào cũng tăng throughput. Khi dependency đạt saturation, latency tăng làm mỗi operation giữ resource lâu hơn; số in-flight tăng thêm sẽ làm tình trạng xấu hơn.

### 3.2. Concurrency quá thấp

Concurrency thấp có thể:
- Không tận dụng được latency overlap của I/O.
- Để connection hoặc worker idle.
- Giảm throughput dù dependency còn capacity.
- Làm backlog upstream tăng.

Cần đo concurrency thực tế và service time, không đặt một con số theo cảm tính.

### 3.3. Ước lượng bằng Little's Law

Ở trạng thái ổn định:

~~~text
average in-flight work
    = arrival rate × average time in system
~~~

Ví dụ, dependency nhận 120 request/giây và thời gian xử lý trung bình là 200 ms:

~~~text
L = 120 requests/second × 0.2 second
  = 24 requests in flight on average
~~~

Concurrency limit có thể cần cao hơn mức trung bình để xử lý biến động, nhưng phải dựa trên p95/p99, capacity dependency và số replica. Nếu latency tăng lên 800 ms mà arrival rate không đổi, số in-flight trung bình có thể tăng lên khoảng 96.

Little's Law mô tả trung bình trong hệ thống ổn định; nó không tự xác định max concurrency an toàn và không thay thế load test.

### 3.4. Chọn concurrency theo loại công việc

| Workload | Cách chọn điểm bắt đầu |
| --- | --- |
| CPU-bound | Gần số CPU core khả dụng, sau đó đo throughput và contention |
| I/O-bound | Có thể cao hơn core count vì operation thường chờ I/O |
| Database | Theo connection pool và khả năng xử lý query của DB |
| HTTP dependency | Theo quota, concurrent stream/connection và latency |
| Native/device context | Theo số context/handle thiết bị cho phép |
| File/disk I/O | Theo throughput và queue depth thiết bị |
| Message consumer | Theo partition, broker prefetch và downstream capacity |

Một concurrency limit ở application cần phối hợp với pool/dispatcher bên dưới. Ví dụ, nếu HTTP client chỉ cho phép 50 request đồng thời mà flatMap cho 500 inner operation, 450 operation có thể nằm chờ trong queue nội bộ hoặc chờ connection/stream.

## 4. Prefetch: yêu cầu trước để che latency

Prefetch cho phép operator yêu cầu upstream một lượng phần tử trước khi downstream cần ngay lập tức. Mục tiêu là giữ pipeline bận và che latency giữa các lần request.

Prefetch có thể xuất hiện:
- Ở operator nhận upstream.
- Ở mỗi inner publisher của flatMap.
- Ở publishOn hoặc scheduler boundary.
- Ở adapter từ callback/hot source.
- Ở message broker consumer.

### 4.1. Prefetch lớn

Ưu điểm:
- Giảm khoảng trống khi chờ upstream phát thêm.
- Giữ worker/consumer có dữ liệu để xử lý.
- Có thể tăng throughput khi upstream latency cao.

Rủi ro:
- Nhiều phần tử được giữ trước trong queue.
- Tăng heap/direct memory.
- Task có thể chờ lâu hơn trước khi bắt đầu.
- Deadline có thể hết trong lúc phần tử nằm trong prefetch queue.
- Cancellation phải cleanup nhiều phần tử chưa được xử lý.

### 4.2. Prefetch nhỏ

Ưu điểm:
- Giảm dữ liệu giữ trước.
- Backlog và thời gian chờ thường dễ kiểm soát hơn.
- Giảm lượng payload cần cleanup khi cancel.

Rủi ro:
- Upstream có thể bị yêu cầu quá thường xuyên.
- Pipeline có thể thiếu dữ liệu khi latency cao.
- Throughput giảm nếu batching hoặc network round trip là chi phí lớn.

### 4.3. Prefetch không phải concurrency

Một flatMap có concurrency 20 và prefetch 8 có thể có tối đa 20 inner publisher đang được subscribe; mỗi inner có thể có demand/prefetch riêng theo semantics của operator. Đây không có nghĩa chỉ có 8 operation đang chạy hoặc toàn pipeline chỉ giữ 8 phần tử.

Khi tính memory, phải xem prefetch ở outer source, mỗi inner publisher và các queue của scheduler/operator khác.

### 4.4. Tên prefetch không có cùng semantics ở mọi thư viện

Không suy ra một setting có tên prefetch ở broker hoặc client tương đương Reactive Streams request demand:
- Reactor prefetch thường điều khiển demand được yêu cầu trước từ upstream hoặc inner publisher.
- publishOn có prefetch gắn với queue ở scheduler boundary.
- RabbitMQ consumer prefetch/QoS giới hạn số delivery chưa được acknowledge theo phạm vi cấu hình.
- Kafka max.poll.records giới hạn số record trả về trong một lần poll; nó không phải giới hạn tổng byte fetch hoặc tổng backlog của consumer.

Khi cấu hình, đọc đúng API, phạm vi áp dụng (per subscription, per consumer, per channel hay per connection) và đơn vị (item, byte hoặc demand credit).

## 5. Buffer và queue capacity

Buffer giữ phần tử khi producer và consumer chạy ở tốc độ khác nhau. Buffer hữu hạn hấp thụ burst ngắn; nó không thể giải quyết chênh lệch tốc độ kéo dài.

### 5.1. Queue tăng khi arrival rate vượt service rate

Nếu arrival rate λ lớn hơn service rate μ trong một khoảng thời gian dài, queue depth tăng:

~~~text
queue growth ≈ arrival rate - service rate
~~~

Ví dụ:
- Producer phát 5.000 item/giây.
- Consumer xử lý 3.000 item/giây.
- Backlog tăng khoảng 2.000 item/giây.

Queue capacity 20.000 item sẽ đầy sau khoảng 10 giây nếu tốc độ không đổi và không có backpressure/drop. Khi queue đầy, hệ thống phải pause, reject, drop, persist hoặc fail theo policy.

### 5.2. Buffer hữu hạn chỉ hấp thụ burst

Buffer hữu ích khi producer có burst ngắn nhưng tốc độ trung bình không vượt khả năng consumer. Nếu producer liên tục nhanh hơn consumer, tăng buffer chỉ trì hoãn thời điểm quá tải và tăng latency.

Không tăng queue capacity để làm dashboard queue depth đẹp hơn. Queue age và thời gian xử lý quan trọng không kém số phần tử.

### 5.3. Giới hạn theo số phần tử và số byte

Một queue giới hạn 1.000 item vẫn có thể giữ:
- 1.000 object nhỏ, tổng vài MB.
- 1.000 payload 5 MB, tổng gần 5 GB.
- 1.000 ByteBuf direct memory, không thể hiện đầy đủ trong heap metrics.

Nên quản lý cả:
- Item count.
- Estimated retained bytes.
- Số resource handle/lease.
- Tuổi phần tử lâu nhất.
- Số task đang chạy và pending.

Công thức ngân sách gần đúng:

~~~text
pending memory
    ≈ sum(queue capacity × average retained bytes per item)
      + in-flight working set
      + operator/scheduler overhead
~~~

Với Netty ByteBuf hoặc object giữ native resource, dùng retained capacity/ước lượng footprint phù hợp thay vì chỉ dùng readableBytes.

### 5.4. Tính queue của toàn pipeline

Một pipeline có thể có queue ở nhiều vị trí:
- Source prefetch.
- Outer flatMap.
- Inner publisher prefetch.
- publishOn scheduler.
- Buffer/window/groupBy operator.
- Executor work queue.
- Client connection pending queue.
- Application retry queue.

Không chỉ đo một queue. Một queue nhỏ ở mỗi tầng vẫn có thể cộng thành backlog lớn khi có nhiều subscriber hoặc nested concurrency.

## 6. Tính ngân sách cho flatMap lồng nhau

Giả sử:
- Outer flatMap có concurrency 10.
- Mỗi inner flatMap có concurrency 5.
- Mỗi inner operation giữ trung bình 256 KiB payload.
- Có thêm prefetch và queue ở các boundary khác.

Số operation downstream tối đa theo concurrency có thể xấp xỉ:

~~~text
10 × 5 = 50 concurrent inner operations
~~~

Working set payload sơ bộ:

~~~text
50 × 256 KiB = 12.5 MiB
~~~

Đây mới là phần payload của operation đang chạy; chưa tính prefetch queues, response buffers, object overhead, scheduler queues, connection pools và retry attempts.

### 6.1. Concurrency lồng nhau nhân lên

Nếu một request fan-out tới nhiều dependency, giới hạn concurrency ở từng operator có thể nhân nhau. Ví dụ outer concurrency 40 và inner concurrency 8 có thể tạo đến 320 inner operation, tùy cách pipeline subscribe.

Hãy tính theo logical request, không chỉ nhìn từng flatMap riêng lẻ. Cần giới hạn tổng concurrency theo dependency bằng shared semaphore/bulkhead hoặc một dispatcher chung nếu nhiều pipeline cùng gọi một dependency.

### 6.2. Không chia sẻ một semaphore sai scope

Semaphore mới tạo trong mỗi request không giới hạn concurrency toàn service. Nếu mỗi request có semaphore 10 và có 100 request đồng thời, tổng có thể lên 1.000 operation.

Limiter cần nằm ở scope phù hợp:
- Per dependency trong process.
- Per tenant nếu cần fairness.
- Fleet-wide khi downstream có global quota.
- Per operation class nếu một loại request đắt hơn loại khác.

## 7. Chọn concurrency và prefetch theo ngân sách memory

Có thể bắt đầu từ memory budget dành cho pipeline:

~~~text
max pending items
    <= pending memory budget / average retained bytes per item
~~~

Sau đó trừ:
- Working set của operation đang chạy.
- Buffer do HTTP/JDBC/broker client quản lý.
- Scheduler/executor queues.
- Application heap cần cho request khác.
- Direct/native memory.
- Safety margin cho payload lớn và biến động.

Ví dụ:
- Pipeline được cấp 128 MiB cho pending data.
- Average retained payload 256 KiB.
- Giới hạn lý thuyết là 512 item.

Không nên dùng hết 512 item cho một queue duy nhất; cần chia ngân sách cho các stage và dự phòng item lớn hơn trung bình.

### 7.1. Dùng worst-case hoặc percentile phù hợp

Average payload có thể che giấu outlier. Nếu p99 payload lớn gấp 10 lần average, queue theo count có thể vượt byte budget khi gặp burst payload lớn.

Có thể:
- Giới hạn maximum payload size.
- Tính reservation theo kích thước thực tế trước khi enqueue.
- Dùng weighted semaphore/byte budget.
- Tách queue theo kích thước payload.
- Reject payload vượt capacity.

### 7.2. Concurrency cũng giữ working set

Mỗi operation in-flight có thể giữ request body, response body, parser state, tracing context và connection lease. Tăng concurrency từ 20 lên 200 có thể tăng working set ngay cả khi queue depth không đổi.

Tính cả active và pending:
~~~text
total retained resources
    = active operation resources + pending queue resources
~~~

## 8. Reactor: flatMap, prefetch và limitRate

Project Reactor cung cấp các operator để điều khiển concurrency và demand. Cần kiểm tra đúng version và overload đang dùng.

### 8.1. flatMap với concurrency và prefetch

~~~java
Flux<Result> results = ids.flatMap(
        id -> fetch(id)
                .timeout(Duration.ofSeconds(2))
                .map(this::transform),
        24,  // max concurrent inner publishers
        8    // prefetch per inner publisher
);
~~~

Trong ví dụ:
- concurrency 24 giới hạn số inner publisher được subscribe đồng thời.
- prefetch 8 điều khiển lượng demand được yêu cầu trước từ mỗi inner theo semantics của Reactor.
- timeout giới hạn thời gian operation theo semantics của publisher được bọc.

Đây không phải cam kết rằng toàn pipeline chỉ giữ 24 × 8 item. Còn outer source, operator queues, scheduler boundary, downstream demand và payload size.

### 8.2. limitRate cho upstream demand

~~~java
Flux<Item> limited = source.limitRate(64, 48);
~~~

limitRate chia demand downstream thành các request batch lên upstream. highTide là ngưỡng request batch; lowTide điều khiển thời điểm replenish trong overload có tham số tương ứng. Nó giúp điều tiết request upstream nhưng không thay thế giới hạn concurrency của flatMap hoặc capacity của mọi queue.

Giá trị phù hợp phụ thuộc publisher, latency, payload size và consumer throughput. Không tăng highTide chỉ để giữ upstream bận nếu memory budget không cho phép.

### 8.3. flatMapSequential và concatMap

| Operator | Concurrency | Thứ tự output | Rủi ro buffer |
| --- | --- | --- | --- |
| flatMap | Có thể chạy nhiều inner cùng lúc | Có thể interleave/không giữ thứ tự input | Các inner hoàn thành nhanh phát kết quả trước |
| flatMapSequential | Nhiều inner cùng lúc | Giữ thứ tự theo input | Kết quả của inner sau có thể phải chờ inner trước |
| concatMap | Xử lý inner tuần tự | Giữ thứ tự | Ít inner đồng thời nhưng có thể giảm throughput |

flatMapSequential có thể giữ nhiều kết quả đã sẵn sàng phía sau một inner chậm để chờ đúng thứ tự. Nếu thứ tự không bắt buộc, flatMap có thể giảm head-of-line blocking. Nếu cần thứ tự và throughput vừa phải, concatMap đơn giản hơn.

### 8.4. publishOn tạo async boundary và queue

publishOn chuyển xử lý downstream sang scheduler và có prefetch/queue nội bộ theo API. Mỗi boundary có thể giữ dữ liệu đang chờ worker. Thêm nhiều publishOn không tự động tăng throughput; nó có thể tạo thêm queue, context switch và memory retention.

Dùng scheduler phù hợp với loại công việc:
- CPU-bound: parallel scheduler hoặc executor có worker count hữu hạn.
- Blocking I/O: bounded elastic hoặc executor được giới hạn phù hợp.
- Event loop: không chạy blocking call hoặc cleanup chậm.

Không dùng scheduler queue không giới hạn để che downstream chậm.

## 9. Buffer overflow policy

Khi buffer đầy, hệ thống phải có policy rõ. Các lựa chọn thường gặp:

| Policy | Hành vi | Phù hợp khi |
| --- | --- | --- |
| Backpressure/pause | Yêu cầu producer chậm lại | Upstream hỗ trợ demand hoặc pause |
| ERROR/reject | Từ chối phần tử mới | Không được phép mất dữ liệu |
| DROP | Bỏ phần tử mới hoặc phần tử được chọn | Telemetry/metrics có thể mất |
| LATEST | Chỉ giữ giá trị mới nhất | State snapshot, UI progress |
| DROP_OLDEST | Bỏ phần tử cũ để nhận phần tử mới | Dữ liệu gần đây quan trọng hơn |
| Durable queue | Ghi ra broker/disk | Cần giữ dữ liệu qua restart |
| Block producer | Chặn producer đến khi có slot | Chỉ ở thread được phép block |

Tên policy và phần tử bị bỏ khác nhau theo thư viện. Đọc contract cụ thể trước khi chọn.

### 9.1. Drop không phù hợp cho mọi message

Có thể drop:
- Metrics lặp lại.
- UI state cũ.
- Progress update.
- Telemetry có thể lấy lại.

Không drop tùy tiện:
- Payment command.
- Audit record.
- Offset/ack quan trọng.
- Event làm thay đổi trạng thái nghiệp vụ.
- Resource handle mà không có cleanup.

Nếu drop message, phải ghi metric và cleanup resource mà message sở hữu.

### 9.2. Không block event loop

Block producer có thể tạo backpressure trực tiếp nhưng không được thực hiện trên Netty event loop hoặc thread xử lý callback quan trọng. Nếu event loop block chờ queue slot, nó có thể không đọc socket, gửi response hoặc xử lý timeout cho các connection khác.

Trên event loop, ưu tiên pause/read control, reject nhanh hoặc chuyển qua bounded handoff queue.

## 10. Ví dụ Reactor với bounded buffer và cleanup

Ví dụ dưới đây minh họa một pipeline có concurrency, prefetch và overflow policy:

~~~java
Flux<ByteBuf> processed = inbound
        .flatMap(this::processAsync, 16, 4)
        .onBackpressureBuffer(
                128,
                dropped -> ReferenceCountUtil.safeRelease(dropped),
                BufferOverflowStrategy.ERROR);
~~~

Cần chú ý:
- 16 giới hạn inner publisher đồng thời.
- 4 là prefetch mỗi inner publisher.
- 128 giới hạn số phần tử trong buffer ở operator này theo overload được chọn.
- Khi overflow callback được gọi, phần tử bị drop được release vì pipeline đang sở hữu reference đó.
- Buffer này không giới hạn các queue khác hoặc tổng byte của ByteBuf.
- Nếu source có thể phát ByteBuf rất lớn, cần thêm byte budget hoặc maximum frame size.

Trong pipeline thật, xác định rõ operator nào sở hữu ByteBuf tại thời điểm overflow. Không release một reference thuộc owner khác.

Ví dụ giả định processAsync có hợp đồng ownership rõ. Nếu nó chỉ đọc ByteBuf đồng bộ rồi trả Mono kết quả, handler phải release reference sau khi mapper dùng xong theo contract của source. Nếu nó giữ ByteBuf để xử lý bất đồng bộ, phải retain hoặc chuyển ownership cho inner operation và release khi inner kết thúc. Reactor không tự động gọi release cho mọi ByteBuf đã được tiêu thụ thành công.

### 10.1. doOnDiscard cho phần tử bị operator loại bỏ

Một số operator có thể discard phần tử khi filter, cancellation, prefetch queue cleanup hoặc error. Với loại payload reference-counted, có thể dùng doOnDiscard nếu operator hỗ trợ discard hook:

~~~java
Flux<ByteBuf> pipeline = inbound
        .filter(this::isValid)
        .flatMap(this::processAsync, 16, 4)
        .doOnDiscard(ByteBuf.class, ReferenceCountUtil::safeRelease);
~~~

doOnDiscard không phải hook toàn cục bắt mọi object bị mất. Nó chỉ áp dụng cho các operator hỗ trợ discard và theo vị trí/hợp đồng của Reactor version đang dùng. Test cancellation, filter, overflow và error để xác nhận mọi reference được release đúng một lần.

### 10.2. onBackpressureLatest có thể bỏ dữ liệu cũ

Nếu dùng LATEST cho ByteBuf, mỗi lần giá trị mới thay thế giá trị cũ, phần tử cũ bị bỏ phải được cleanup. Kiểm tra overload có callback discard hoặc dùng hook phù hợp. Không chỉ chọn policy rồi quên lifecycle của object bị loại.

## 11. Java Executor và CompletableFuture không có backpressure tự động

ExecutorService nhận task bằng execute/submit nhưng API cơ bản không có demand protocol như Reactive Streams. Nếu dùng queue unbounded, producer có thể submit nhanh hơn worker xử lý và giữ hàng triệu task.

### 11.1. Bounded ThreadPoolExecutor

~~~java
ThreadPoolExecutor workers = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy());
~~~

Trong ví dụ:
- Có tối đa 8 worker thread.
- Queue chờ tối đa 256 task.
- Khi queue đầy, task mới bị reject.
- Caller phải xử lý RejectedExecutionException và cleanup resource đã reserve.

Không dùng queue unbounded chỉ để tránh rejection. Nếu producer không bị điều tiết, queue sẽ tăng đến khi heap cạn.

### 11.2. CompletableFuture không tự giới hạn số task

~~~java
CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(() -> callDependency(), workers);
~~~

Đưa executor bounded vào supplyAsync giới hạn worker và queue. Nhưng caller vẫn có thể tạo vô hạn CompletableFuture trước khi submit hoặc giữ chúng trong một collection. Cần admission control trước khi tạo/capture payload lớn.

### 11.3. Semaphore giới hạn operation in-flight

~~~java
if (!dependencyPermits.tryAcquire()) {
    throw new RejectedExecutionException("dependency is busy");
}

try {
    return callDependency();
} finally {
    dependencyPermits.release();
}
~~~

Ví dụ đồng bộ này giới hạn operation đang gọi dependency. Với async operation, không release permit ngay sau khi method trả Future; release khi Future thực sự hoàn tất hoặc bị hủy và underlying operation đã dừng. Permit cần được release đúng một lần trên mọi đường success/failure/cancel.

### 11.4. Rejection policy phải phù hợp thread context

AbortPolicy giúp reject rõ ràng. CallerRunsPolicy có thể tạo backpressure bằng cách bắt submitter chạy task, nhưng nếu submitter là event loop hoặc callback thread thì nó có thể block thread quan trọng.

DiscardPolicy và DiscardOldestPolicy có thể làm mất task/resource cleanup nếu không có hook. Nếu task giữ ByteBuf, file hoặc connection lease, rejection/drop phải gọi cleanup.

## 12. Bounded buffer cho payload lớn: byte budget

Khi payload có kích thước biến động, giới hạn count chưa đủ. Dùng weighted semaphore hoặc byte budget:
1. Xác định retained size hoặc maximum payload size.
2. Reserve số byte trước khi enqueue.
3. Nếu không đủ budget, reject/pause.
4. Khi consumer hoàn tất hoặc discard, release reservation.
5. Không release reservation khi buffer còn được async operation sử dụng.

Mô hình:

~~~text
available bytes = total budget - reserved bytes

enqueue(payload):
    reserve(payload.retainedBytes)
    if reserve fails:
        reject or pause producer
    else:
        queue(payload, reservation)

complete/discard(payload):
    release resource ownership
    release reservation
~~~

Byte budget cần atomic và không âm. Nếu một payload được fan-out sang nhiều consumer, tính shared memory một lần nếu thực sự dùng chung, nhưng tính các bản copy/retained allocation riêng.

### 12.1. Không dùng readableBytes làm toàn bộ footprint

Với ByteBuf, readableBytes là số byte từ readerIndex đến writerIndex. Capacity là dung lượng vùng buffer; pooled allocator có thể giữ chunk lớn hơn. Khi ước lượng memory, cân nhắc capacity/retained allocation và số slice giữ parent.

Một slice nhỏ có thể giữ cả allocation lớn sống lâu hơn. Copy phần nhỏ sang buffer độc lập đôi khi giảm memory retention, dù tốn CPU và allocation.

## 13. Cancellation và cleanup trong pipeline

Khi downstream cancel subscription:
- Upstream nhận cancel signal theo Reactive Streams.
- Operator dừng phát thêm phần tử khi có thể.
- Inner publisher có thể được cancel.
- Queue nội bộ cần discard phần tử chưa xử lý.
- Resource trong phần tử bị discard phải được cleanup theo contract.

Không giả định cancellation làm mọi operation nền dừng ngay. HTTP request, JDBC query hoặc native call có thể cần cancellation API riêng.

### 13.1. Task đang chạy khác phần tử đang chờ

Với phần tử còn trong queue, operator có thể discard và cleanup nếu có hook. Với task đã được worker claim, không release payload trong khi worker còn sử dụng. Worker cleanup trong finally sau khi operation dừng.

### 13.2. Cancellation không tự đóng mọi resource

Nếu một element giữ:
- Netty ByteBuf: release đúng reference owner.
- InputStream/FileChannel: close khi reader dừng.
- HTTP response body: cancel/close theo client API.
- Connection lease: trả sau khi exchange kết thúc.
- Native handle: destroy sau khi native call dừng.
- Semaphore/byte reservation: release đúng một lần.

Mỗi stage phải biết resource được transfer hay chỉ borrow.

### 13.3. Discard hook và double-release

Nếu operator tự động discard và application cũng release trong finally, có thể double-release. Xác định operator nào sở hữu element và hook nào chạy. Dùng ownership wrapper hoặc test refCnt trong môi trường kiểm soát; không dựa vào kiểm tra refCnt để che lỗi lifecycle.

## 14. Nested queues và nhiều tầng async boundary

Một pipeline thường có queue ở nhiều tầng. Ví dụ:
- Reactor flatMap có inner queues.
- publishOn có scheduler queue.
- Executor có work queue.
- HTTP client có pending acquire queue.
- Retry scheduler có delayed queue.
- Broker consumer có prefetch buffer.

Nếu mỗi queue có capacity 1.000 và có 10 subscriber, tổng pending có thể lớn hơn nhiều so với 1.000. Phải tính capacity theo từng subscription và số instance.

### 14.1. Buffer budget toàn service

Tạo một bảng ngân sách:

| Stage | Queue/count limit | Byte limit | Owner |
| --- | ---: | ---: | --- |
| Ingress | 200 requests | 32 MiB | API admission |
| Decode | 64 items | 16 MiB | Decoder |
| flatMap inner | 16 concurrent × prefetch 4 | 24 MiB | Reactive operator |
| Worker executor | 128 tasks | 32 MiB | Worker pool |
| HTTP pending | 40 waiters | Payload cap | HTTP client |
| Retry delay queue | 100 tasks | 16 MiB | Retry scheduler |

Số liệu là ví dụ minh họa. Tổng budget phải nằm trong memory limit và dependency quota, có safety margin cho active working set, GC, native memory và burst.

### 14.2. Queue capacity không thể cộng đơn giản nếu cùng reference

Một ByteBuf có thể được tham chiếu bởi nhiều queue/owner nhưng chỉ chiếm một allocation vật lý. Ngược lại, copy hoặc encode mới có thể tạo allocation riêng. Khi tính memory, phân biệt:
- Số reference.
- Số object.
- Số allocation vật lý.
- Retained capacity.
- Số queue giữ reference đến cùng allocation.

Một queue giữ reference có thể kéo dài lifetime của allocation dù queue khác đã xử lý xong.

## 15. Công bằng và cô lập giữa tenant/dependency

Một tenant gửi payload lớn hoặc một dependency chậm có thể chiếm toàn bộ concurrency và buffer budget.

Các biện pháp:
- Per-tenant queue hoặc quota.
- Weighted fair scheduling.
- Per-dependency semaphore/bulkhead.
- Giới hạn payload size.
- Per-tenant byte budget.
- Priority class có giới hạn.
- Aging để tránh starvation.
- Separate worker pool cho workload latency-sensitive và batch.

Không tạo một queue unbounded cho mỗi tenant; số tenant lớn cũng tiêu tốn memory. Dùng quota tổng và giới hạn số queue hoạt động.

## 16. Multi-instance và fleet-wide limits

Concurrency limit trong một process không giới hạn tổng tải toàn fleet.

Ví dụ:
- 10 replica.
- Mỗi replica flatMap concurrency 40.
- Tổng có thể lên 400 operation tới dependency.

Nếu dependency chỉ chịu 200 concurrent request, cần:
- Chia local limit theo maximum replica count.
- Dùng distributed rate/concurrency limiter nếu cần.
- Điều chỉnh autoscaling và rollout surge.
- Có quota riêng cho batch/background traffic.
- Theo dõi tổng attempt/in-flight ở downstream.

Khi rolling deployment, số replica tạm thời có thể cao hơn desired count. Capacity planning phải tính surge và autoscaling maximum.

## 17. Observability cho prefetch, concurrency và buffer

Theo dõi từng stage thay vì chỉ đo CPU:

| Metric | Ý nghĩa |
| --- | --- |
| active_inner_subscriptions | Inner publisher đang hoạt động |
| requested_demand | Demand đã yêu cầu upstream |
| prefetch_in_use | Phần tử được yêu cầu/giữ trước |
| queue_depth | Số phần tử pending |
| queue_bytes | Tổng retained bytes pending |
| oldest_queue_age | Tuổi phần tử chờ lâu nhất |
| in_flight_operations | Operation đang chạy |
| concurrency_limit | Giới hạn cấu hình |
| concurrency_rejections | Operation bị từ chối do hết slot |
| buffer_overflow_total | Số lần buffer đầy |
| dropped_items_total | Số phần tử bị drop |
| discarded_resource_cleanup_failure | Cleanup thất bại khi discard |
| executor_active_threads | Worker đang chạy |
| executor_queue_remaining | Capacity queue còn lại |
| pool_pending_acquires | Caller chờ connection |
| downstream_latency | Latency dependency |
| cancellation_completion_time | Thời gian operation dừng sau cancel |
| pending_payload_bytes | Byte đang được task/queue giữ |

Đặt label theo stage, dependency và workload class. Tránh label có cardinality cao như request ID, raw URL hoặc tenant ID không giới hạn.

### 17.1. Queue depth cần đi cùng queue age

Queue depth 100 có thể bình thường nếu consumer xử lý nhanh; queue depth 20 có thể nghiêm trọng nếu item chờ 30 giây và deadline chỉ 2 giây. Theo dõi p95/p99 queue wait và oldest age.

### 17.2. Đo cả heap và off-heap

Payload có thể giữ:
- Java object/byte[] trên heap.
- Netty direct ByteBuf.
- Direct ByteBuffer.
- Native context.
- Socket/file handle.
- Connection lease.

Kết hợp heap usage, allocation rate, direct buffer pool, allocator metrics, process RSS, container memory và open FD/socket.

## 18. Quy trình tuning

1. Đo arrival rate, service rate và latency theo stage.
2. Xác định dependency hoặc consumer chậm nhất.
3. Đo active concurrency và queue depth/age.
4. Ước lượng retained bytes trên mỗi phần tử.
5. Lập budget tổng cho active và pending resources.
6. Đặt max concurrency theo capacity dependency.
7. Đặt prefetch đủ che latency nhưng không vượt byte budget.
8. Đặt bounded queue và overflow policy theo semantics dữ liệu.
9. Thử tải bình thường, burst và downstream degradation.
10. Kiểm tra cancellation/discard cleanup.
11. Tăng hoặc giảm từng tham số một và so sánh p95/p99, throughput, memory.
12. Xác minh giới hạn trên toàn fleet và khi autoscaling/rolling deployment.

### 18.1. Tuning khi queue tăng liên tục

Nếu queue tăng:
- So sánh λ và μ.
- Nếu producer có thể pause, giảm demand hoặc pause upstream.
- Nếu downstream bị bão hòa, giảm concurrency/admission.
- Nếu queue chỉ hấp thụ burst ngắn, tăng capacity trong memory budget.
- Nếu payload quá lớn, giảm byte budget hoặc giới hạn payload.
- Nếu consumer bị block, tìm blocking call/event-loop misuse.
- Nếu retries tạo thêm traffic, giảm retry budget.

### 18.2. Tuning khi throughput thấp nhưng queue rỗng

Có thể concurrency hoặc prefetch quá thấp, hoặc pipeline thiếu worker. Tăng từng bước nhỏ và quan sát:
- Dependency còn capacity không?
- Connection pool có idle không?
- Worker CPU có bận không?
- Upstream round trip có quá thường xuyên không?
- p99 và memory có tăng không?

Không tăng concurrency nếu downstream đã bão hòa.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ giới hạn worker thread | Queue và payload vẫn tăng vô hạn | Bounded queue và byte budget |
| Nhầm prefetch với concurrency | Số operation in-flight không như dự kiến | Đặt và đo riêng từng giá trị |
| Prefetch lớn cho payload lớn | Giữ nhiều heap/direct memory | Giảm prefetch hoặc byte budget |
| Concurrency lồng nhau không tính tổng | Fan-out tạo quá nhiều downstream call | Tính tích concurrency và bulkhead chung |
| Thêm publishOn ở mọi bước | Nhiều queue và context switch | Chỉ thêm async boundary có ích |
| Dùng queue unbounded để tránh reject | OOM và latency tăng | Bounded queue/admission |
| Buffer lớn để che consumer chậm | Backlog chỉ bị trì hoãn | Sửa service rate hoặc backpressure |
| Block event loop khi queue đầy | Tắc toàn bộ connection trên loop | Reject/pause hoặc worker handoff |
| Drop ByteBuf không release | Direct memory leak | Discard cleanup hook |
| Release khi worker vẫn dùng | Use-after-release | Worker cleanup sau completion |
| CallerRuns trên event loop | Event loop chạy task nặng | Abort hoặc dedicated executor |
| Giới hạn local nhưng quên replica | Vượt quota downstream toàn fleet | Fleet budget |
| Chỉ đo queue count | Không thấy payload size và age | Queue bytes và oldest age |
| Cancel subscription nhưng không cancel I/O | Operation nền vẫn giữ connection | Propagate cancellation tới client |
| Retry sau rejection liên tục | Tạo thêm queue và tải | Backoff/budget hoặc fail fast |

## 20. Checklist triển khai

- [ ] Xác định từng async boundary và queue nội bộ.
- [ ] Phân biệt concurrency, prefetch và buffer capacity.
- [ ] Hiểu Reactive Streams demand và nguồn hot/push.
- [ ] Đặt max concurrency theo dependency capacity.
- [ ] Tính concurrency lồng nhau và fan-out.
- [ ] Chọn prefetch theo latency và retained payload size.
- [ ] Đặt bounded buffer cho từng stage.
- [ ] Giới hạn cả item count và pending bytes.
- [ ] Có overflow policy phù hợp: pause, reject, drop, latest hoặc durable queue.
- [ ] Không block event loop hoặc callback thread quan trọng.
- [ ] Bảo đảm drop/discard/rejection cleanup resource đúng ownership.
- [ ] Cancellation dừng operation nền và chỉ release sau khi worker ngừng dùng.
- [ ] Dùng bounded executor thay queue unbounded.
- [ ] Giới hạn semaphore/connection theo dependency.
- [ ] Tính local limit trên toàn fleet và rollout surge.
- [ ] Theo dõi queue depth, bytes, age, concurrency và downstream latency.
- [ ] Test burst, slow consumer, queue overflow, cancellation và shutdown.

Concurrency giới hạn số operation đang hoạt động; prefetch giới hạn lượng demand được yêu cầu trước; buffer giới hạn phần tử đang chờ. Một pipeline an toàn phải tính cả ba trên toàn bộ async boundary, bao gồm queue của scheduler, executor, client và retry. Chọn giới hạn theo capacity downstream, latency, payload bytes và số replica; dùng bounded queue, byte budget và overflow policy rõ ràng. Khi cancellation hoặc drop xảy ra, cleanup phải theo đúng ownership và chỉ release resource sau khi operation cuối cùng đã ngừng sử dụng nó.
