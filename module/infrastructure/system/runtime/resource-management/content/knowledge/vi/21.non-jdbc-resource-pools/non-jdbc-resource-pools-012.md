# Đo utilization, thời gian mượn và thời gian chờ của pool

## Mục tiêu

Pool giới hạn số tài nguyên đắt hoặc có giới hạn mà ứng dụng có thể sử dụng đồng thời. Ví dụ gồm HTTP connection, thread, buffer trực tiếp, object tái sử dụng và các tài nguyên native. Để biết pool có đủ capacity hay đang gây nghẽn, cần đo ít nhất ba khía cạnh: mức sử dụng, thời gian chờ lấy tài nguyên và thời gian giữ tài nguyên sau khi mượn.

Chỉ nhìn số tài nguyên đang hoạt động không cho biết request có phải chờ hay không. Chỉ nhìn thời gian chờ trung bình cũng có thể che giấu các đợt nghẽn ngắn. Cần kết hợp gauge, counter và histogram, rồi đọc chúng cùng queue depth, timeout, rejection và thời gian xử lý công việc.

Sau bài học, người học có thể:

- Định nghĩa capacity, in-use, idle, pending và utilization.
- Phân biệt acquire wait, lease/borrow duration, queue wait và task execution time.
- Dùng Little's Law để kiểm tra quan hệ giữa throughput, thời gian giữ và concurrency.
- Chọn metric phù hợp cho HTTP connection pool, thread pool và buffer pool.
- Instrument thời gian mượn/trả tài nguyên mà không làm thay đổi ownership.
- Theo dõi histogram, p95/p99, timeout, rejection và pool saturation.
- Thiết kế dashboard, cảnh báo và runbook dựa trên nhiều tín hiệu.
- Dùng load test để xác nhận pool capacity và phát hiện tài nguyên bị giữ lâu.

Các ví dụ dùng Java và một số thư viện phổ biến. Tên metric hoặc API cụ thể phụ thuộc implementation và phiên bản; hãy xác minh hợp đồng của pool đang dùng. Ngưỡng cảnh báo trong bài là ví dụ, không phải ngưỡng cố định cho mọi workload.

## 1. Pool quản lý một nguồn tài nguyên hữu hạn

Một pool thường có một số lượng resource có thể cấp phát hoặc cho mượn. Khi caller yêu cầu resource:

1. Pool tìm resource sẵn sàng.
2. Nếu có, pool cấp lease cho caller.
3. Nếu không có, caller có thể chờ, bị từ chối hoặc timeout theo chính sách.
4. Khi caller trả lease, resource được tái sử dụng hoặc bị loại bỏ.

~~~text
Caller
  |
  | acquire()
  v
Resource pool
  |                \
  | resource idle   \ no resource available
  v                  v
Lease to caller    Pending / wait / reject
  |
  | use resource
  v
  | release()/close()
  v
Pool makes resource available again
~~~

Pool có thể quản lý physical connection, worker thread, buffer hoặc object. Cách đo phải phản ánh đúng đơn vị tài nguyên mà pool cấp phát.

## 2. Các trạng thái cần đo

Với một pool có capacity hữu hạn, những đại lượng cơ bản gồm:

| Đại lượng | Ý nghĩa |
| --- | --- |
| Capacity / max | Số resource tối đa pool có thể cấp đồng thời |
| In-use / active / leased | Số resource hiện đang được caller giữ |
| Idle / available | Số resource sẵn sàng cấp ngay |
| Pending / waiters | Số caller đang chờ resource |
| Queue depth | Số công việc đang xếp hàng; thường áp dụng cho executor |
| Created / destroyed | Số resource được tạo mới hoặc loại bỏ |
| Timeout / rejection | Số yêu cầu không nhận được resource theo thời hạn hoặc bị từ chối |

Trong pool cố định, thường có quan hệ:

\[
C_{\text{total}} = C_{\text{in-use}} + C_{\text{idle}}
\]

Trong pool có khả năng tạo resource theo nhu cầu, tổng hiện tại có thể thấp hơn maximum. Trong pool có resource đang tạo hoặc đang bị loại bỏ, phép cộng các metric tại một thời điểm có thể không khớp tuyệt đối do chúng được lấy mẫu không đồng thời.

Không giả định mọi implementation đều cung cấp tất cả các metric này. Nếu một metric không có, cần instrument ở tầng ứng dụng hoặc dùng telemetry do thư viện hỗ trợ.

## 3. Utilization là tỷ lệ sử dụng capacity

Với pool có maximum capacity dương:

\[
U = \frac{C_{\text{in-use}}}{C_{\text{max}}}
\]

Ví dụ pool có maximum 20 resource và 15 resource đang được giữ:

\[
U = \frac{15}{20} = 0.75 = 75\%
\]

Utilization 75% cho biết ba phần tư capacity đang được sử dụng tại thời điểm đo. Nó không tự nói rằng pool đang nghẽn: nếu không có waiter và acquire latency thấp, pool có thể đang hoạt động bình thường.

Khi maximum bằng 0 hoặc không xác định, không tính phép chia. Ghi nhận trạng thái cấu hình riêng và xử lý metric theo quy ước của hệ thống quan sát.

### Utilization không phải tỷ lệ CPU

Utilization của pool mô tả mức chiếm dụng slot tài nguyên. Nó không có cùng ý nghĩa với CPU utilization:

- Pool utilization cao có thể là bình thường nếu tài nguyên được dùng hiệu quả và không có request chờ.
- CPU utilization thấp không chứng minh pool còn capacity.
- Pool có thể cạn dù CPU gần như rảnh, ví dụ mọi HTTP connection đang chờ response chậm.
- CPU có thể cao trong khi pool utilization thấp, ví dụ công việc CPU-bound không cần resource từ pool.

Đọc utilization cùng wait time, pending và thời gian giữ lease.

## 4. Utilization tại một thời điểm khác với mức sử dụng theo thời gian

Gauge utilization thường là ảnh chụp tại thời điểm scrape. Một lần đo mỗi 15 hoặc 30 giây có thể bỏ lỡ burst kéo dài 2 giây.

Nên quan sát:

- Giá trị hiện tại để phát hiện trạng thái ngay lúc này.
- Trung bình theo cửa sổ để hiểu tải thường xuyên.
- Maximum hoặc percentile theo cửa sổ để thấy peak.
- Thời gian liên tục ở vùng utilization cao.
- Tỷ lệ thời gian pool có pending waiter.

Ví dụ, utilization trung bình 40% nhưng có peak 100% trong các đợt ngắn vào đầu mỗi phút. Nếu request đến đúng thời điểm đó, acquire wait vẫn có thể tăng. Vì vậy, không chỉ xem average utilization.

## 5. Acquire wait: thời gian chờ mượn resource

Acquire wait là khoảng thời gian từ lúc caller bắt đầu yêu cầu resource đến lúc pool cấp resource thành công hoặc yêu cầu kết thúc bằng timeout/rejection.

\[
T_{\text{wait}} =
t_{\text{acquired}} - t_{\text{acquire started}}
\]

Nếu resource có sẵn, thời gian này thường rất ngắn. Nếu pool đã hết capacity, caller phải đợi resource được trả lại hoặc đợi pool tạo resource mới.

Acquire wait giúp trả lời:

- Caller có phải chờ pool không?
- Pool có thường xuyên hết resource sẵn sàng không?
- Thời gian chờ có vượt SLA của request không?
- Có burst khiến waiter tăng dù utilization trung bình thấp không?

Ghi nhận cả lần acquire thành công và thất bại. Với timeout, thời gian từ lúc bắt đầu tới lúc timeout là một mẫu wait thất bại, không được bỏ khỏi quan sát.

## 6. Lease duration: thời gian giữ resource sau khi mượn

Lease duration, borrow duration hoặc usage duration là khoảng thời gian từ khi pool cấp resource tới khi caller trả lại:

\[
T_{\text{lease}} =
t_{\text{returned}} - t_{\text{acquired}}
\]

Đây là khoảng thời gian resource không thể được caller khác mượn. Nó có thể bao gồm:

- Công việc thực tế sử dụng resource.
- Xử lý dữ liệu trong ứng dụng.
- Chờ một thao tác I/O khác.
- Chờ lock hoặc semaphore khác.
- Chờ callback hoặc remote service.
- Cleanup trước khi trả resource.

Lease duration dài không nhất thiết đồng nghĩa resource đang làm việc hữu ích trong toàn bộ khoảng đó. Một connection có thể bị giữ trong khi thread chờ HTTP; một buffer có thể nằm trong collection sau khi xử lý xong; một worker thread có thể bị block trên I/O.

### Phân biệt wait và lease

| Chỉ số | Đo khoảng nào? | Điều cần điều tra khi tăng |
| --- | --- | --- |
| Acquire wait | Trước khi nhận resource | Pool hết slot, burst, pool lock, creation chậm |
| Lease duration | Sau khi nhận tới khi trả | Công việc lâu, resource bị giữ nhàn rỗi, cleanup trễ |
| Queue wait | Từ lúc task được submit tới lúc bắt đầu chạy | Executor thiếu worker, queue lớn |
| Execution duration | Từ lúc task bắt đầu tới khi kết thúc | Công việc chậm, downstream hoặc CPU |

Không cộng hoặc so sánh các metric này nếu chúng không có cùng điểm bắt đầu/kết thúc.

## 7. Queue wait và execution time trong thread pool

Thread pool khác connection pool. Caller submit task; executor xếp task vào queue hoặc giao cho worker. Task không “mượn thread” theo cùng API lease/return như một connection, nhưng vẫn có thể đo:

- Task submission-to-start: thời gian task nằm trong queue.
- Task execution duration: thời gian từ khi worker bắt đầu tới khi task hoàn tất.
- Task end-to-end duration: tổng thời gian từ submit tới completion.
- Active worker count: số worker đang chạy task.
- Queue depth: số task đang chờ.
- Rejection count: số task bị từ chối khi executor không thể nhận thêm.

Quan hệ:

\[
T_{\text{end-to-end}} =
T_{\text{queue wait}} + T_{\text{execution}}
\]

Với task có nhiều giai đoạn, execution duration vẫn có thể bao gồm thời gian task block chờ I/O hoặc lock. Đừng coi đó là CPU time.

## 8. Little's Law cho pool

Little's Law mô tả quan hệ trong một hệ thống ổn định:

\[
L = \lambda \times W
\]

Trong đó:

- L là số phần tử trung bình đang ở trong hệ thống.
- \(\lambda\) là tốc độ đến/hoàn tất trung bình, tính theo đơn vị mỗi giây.
- W là thời gian trung bình một phần tử ở trong hệ thống.

Với pool resource:

\[
C_{\text{in-use, avg}} \approx
\lambda_{\text{acquire}} \times
T_{\text{lease, avg}}
\]

Nếu ứng dụng acquire 200 resource mỗi giây và giữ trung bình 30 ms:

\[
C_{\text{in-use, avg}} =
200 \times 0.030 = 6
\]

Trung bình khoảng 6 resource đang được giữ. Nếu lease duration tăng lên 100 ms trong khi acquire rate vẫn 200 mỗi giây:

\[
C_{\text{in-use, avg}} =
200 \times 0.100 = 20
\]

Concurrency trung bình tăng lên 20. Nếu pool chỉ có maximum 16, caller sẽ bắt đầu chờ hoặc bị từ chối trong điều kiện tương ứng.

Little's Law dùng giá trị trung bình trong hệ thống ổn định. Nó không dự đoán chính xác burst, percentile, retry hoặc workload thay đổi nhanh; dùng nó để kiểm tra tính hợp lý của metric và ước lượng baseline.

## 9. Đo acquire wait và lease duration trong code

Với pool có API acquire/release, có thể instrument hai khoảng riêng. Dùng đồng hồ monotonic như System.nanoTime() để đo elapsed time:

~~~java
long waitStarted = System.nanoTime();
ResourceLease lease;

try {
    lease = pool.acquire(timeout);
} finally {
    long waitNanos = System.nanoTime() - waitStarted;
    acquireWaitTimer.record(waitNanos, TimeUnit.NANOSECONDS);
}

long acquiredAt = System.nanoTime();
try {
    use(lease.resource());
} finally {
    try {
        lease.close();
    } finally {
        long leaseNanos = System.nanoTime() - acquiredAt;
        leaseDurationTimer.record(leaseNanos, TimeUnit.NANOSECONDS);
    }
}
~~~

Ví dụ là pseudocode vì kiểu lease và API timer phụ thuộc thư viện. Trong triển khai thực tế, cần bảo đảm:

- Nếu acquire thất bại, chỉ ghi wait duration; không ghi lease duration.
- Nếu acquire thành công, luôn ghi lease duration trong finally.
- close/release được gọi đúng một lần.
- Nếu close ném exception, metric vẫn được ghi.
- Không ghi nhận lease trước khi resource thực sự được cấp.

Nếu pool cấp resource qua callback hoặc asynchronous future, điểm đo bắt đầu/kết thúc phải theo thời điểm lease thực sự được giao, không phải lúc callback được đăng ký.

## 10. Không làm thay đổi ownership khi thêm metric

Instrumentation không được tự đóng resource thay caller, trả lease hai lần hoặc giữ reference lâu hơn cần thiết.

Một wrapper đo thời gian cần tuân thủ hợp đồng của resource:

- Nếu wrapper nhận ownership, wrapper chịu trách nhiệm delegate close và chỉ close một lần.
- Nếu wrapper chỉ quan sát borrowed resource, wrapper không được đóng nó.
- Nếu API pool trả lease có close() nghĩa là return, wrapper phải gọi đúng close() của lease.
- Nếu resource là thread pool task, không tạo wrapper giả lập việc release thread khi task kết thúc; executor quản lý worker lifecycle.

Không thêm metric bằng cách gọi close() trong một finally mới nếu code gốc đã có một owner khác đóng resource. Hãy đặt instrumentation tại đúng boundary acquire/release hiện hữu.

## 11. Các metric cơ bản nên chuẩn hóa

Một schema chung có thể dùng các tên khái niệm sau:

| Metric | Loại metric | Đơn vị |
| --- | --- | --- |
| pool_capacity_max | Gauge | resource |
| pool_in_use | Gauge | resource |
| pool_idle | Gauge | resource |
| pool_pending | Gauge | caller |
| pool_utilization | Gauge | ratio 0..1 |
| pool_acquire_wait_seconds | Histogram/timer | giây |
| pool_lease_duration_seconds | Histogram/timer | giây |
| pool_acquire_timeouts_total | Counter | lần |
| pool_rejections_total | Counter | lần |
| pool_created_total | Counter | resource |
| pool_destroyed_total | Counter | resource |
| pool_queue_depth | Gauge | task |
| pool_task_execution_seconds | Histogram/timer | giây |

Không phải pool nào cũng có capacity cố định hoặc khái niệm idle. Với buffer pool, tổng byte và số buffer có thể hữu ích hơn một utilization ratio duy nhất. Với thread pool, queue depth và task duration thường quan trọng hơn lease duration.

Đặt tên metric theo đơn vị và ý nghĩa nhất quán giữa service. Nếu thư viện đã xuất metric chuẩn, ưu tiên dùng metric đó và ghi rõ mapping thay vì tạo metric trùng tên nhưng semantics khác.

## 12. Histogram và percentile quan trọng hơn average đơn lẻ

Average wait time có thể thấp dù một số caller phải chờ rất lâu. Ví dụ 99 lần acquire gần như tức thì và 1 lần chờ 2 giây có thể bị che khuất khi chỉ xem average ở dashboard có cửa sổ dài.

Theo dõi:

- p50: trải nghiệm điển hình.
- p90/p95: phần đuôi ảnh hưởng một nhóm request đáng kể.
- p99: tail latency.
- Maximum: mẫu chậm nhất trong cửa sổ, cần thận trọng vì nhạy với outlier.

Histogram cho phép tính percentile trên cửa sổ quan sát và tổng hợp giữa nhiều instance nếu bucket được cấu hình nhất quán. Summary percentile tại từng process thường không thể cộng hoặc lấy trung bình để ra percentile toàn cluster.

Chọn bucket phù hợp với timeout và SLA. Nếu timeout là 500 ms, histogram cần độ phân giải đủ gần vùng vài chục tới vài trăm mili giây.

## 13. Counter, gauge và timer trả lời câu hỏi khác nhau

- Gauge cho biết trạng thái hiện tại: active, idle, pending, queue depth.
- Counter tích lũy sự kiện: timeout, rejection, resource creation/destruction.
- Timer/histogram đo phân bố thời gian: acquire wait, lease duration, task wait và execution.

Counter thường được xem qua rate hoặc delta theo cửa sổ, không đọc tổng tích lũy như số sự cố hiện tại. Gauge có thể tăng giảm. Timer cần đủ mẫu để percentile có ý nghĩa.

Khi instance restart, counter có thể reset. Hệ thống monitoring cần xử lý counter reset theo quy ước của backend.

## 14. HTTP connection pool

HTTP connection pool thường quản lý connection vật lý tới host hoặc route. Các metric thường có:

- Leased: connection đang được request giữ.
- Available/idle: connection có thể tái sử dụng.
- Pending: request đang chờ connection.
- Max: giới hạn connection.

Một số thư viện như Apache HttpClient cung cấp PoolStats với các trường leased, pending, available và max. API và tên cụ thể phụ thuộc phiên bản.

### Ví dụ cách đọc

Pool có max 40, leased 36, available 4 và pending 12:

\[
U = \frac{36}{40} = 90\%
\]

Utilization 90% cùng 12 request pending là dấu hiệu áp lực rõ hơn so với utilization 90% nhưng pending bằng 0.

Với HTTP/1.1, một response body chưa được tiêu thụ/đóng có thể giữ connection và ngăn tái sử dụng. Theo dõi body lifecycle và thời gian request giữ connection.

Với HTTP/2, nhiều request stream có thể multiplex trên một connection. Số connection leased không phản ánh trực tiếp số request đang hoạt động; cần thêm metric stream/request concurrency nếu thư viện cung cấp hoặc instrument ở tầng ứng dụng.

### JDK HttpClient

java.net.http.HttpClient không cung cấp API public chung để đọc toàn bộ trạng thái connection pool như leased/available/pending. Không dựa vào property nội bộ làm hợp đồng ổn định. Có thể đo request in-flight, response body lifecycle, latency và dùng JFR hoặc telemetry phù hợp để điều tra transport.

## 15. Thread pool và executor

Với ThreadPoolExecutor, các thông tin thường có thể lấy gồm:

- getPoolSize(): số worker hiện tại.
- getActiveCount(): ước lượng số worker đang thực thi task.
- getCorePoolSize() và getMaximumPoolSize(): cấu hình giới hạn.
- getQueue().size(): số task đang chờ trong queue.
- getTaskCount() và getCompletedTaskCount(): số task đã nhận và hoàn tất theo bộ đếm của executor.
- getLargestPoolSize(): số worker lớn nhất từng đạt trong vòng đời executor.

Các giá trị như active count, task count, completed task count và queue size là snapshot gần đúng, có thể thay đổi ngay sau khi đọc. Không coi nhiều getter liên tiếp là một snapshot nguyên tử.

### Utilization cho thread pool

Một tỷ lệ tham khảo:

\[
U_{\text{workers}} =
\frac{\text{active workers}}{\text{maximum workers}}
\]

Nếu maximum workers bằng 0 hoặc executor không có giới hạn tương ứng, không áp dụng công thức này máy móc.

Đọc cùng queue depth, task wait, execution duration và rejection rate. Active worker 100% có thể là bình thường nếu queue bằng 0 và task hoàn tất đúng SLA. Active 100% cùng queue tăng và task wait p95 tăng là dấu hiệu executor thiếu capacity hoặc task bị block.

## 16. Queue depth và rejection trong executor

Queue depth cho biết công việc đang chờ worker. Queue tăng kéo dài có thể dẫn tới:

- Task chờ lâu trước khi bắt đầu.
- Request end-to-end latency tăng.
- Heap tăng do Runnable, closure và request context được giữ trong queue.
- Deadline hết trước khi task được thực thi.
- Rejection khi queue đầy hoặc executor shutdown.

Queue vô hạn không giải quyết thiếu capacity; nó chỉ giữ thêm công việc và bộ nhớ. Dùng bounded queue cùng chính sách rejection hoặc backpressure.

Đo task wait bằng timestamp tại lúc submit và lúc task bắt đầu. Đo execution duration từ lúc task bắt đầu tới khi kết thúc. Đừng lấy tổng thời gian Future tồn tại rồi gọi đó là execution time.

## 17. Buffer pool và off-heap memory

Buffer pool có thể quản lý direct buffer hoặc memory-mapped buffer. Ngoài số buffer đang dùng, cần quan sát dung lượng byte và bộ nhớ native được cấp phát.

Java cung cấp BufferPoolMXBean để quan sát một số buffer pool của JVM qua platform MBean:

- getName(): tên pool, thường có direct hoặc mapped.
- getCount(): số buffer đang được quản lý.
- getTotalCapacity(): tổng capacity của các buffer.
- getMemoryUsed(): bộ nhớ được dùng theo cách implementation báo cáo.

Các giá trị này không phải lúc nào cũng bằng dung lượng vật lý của heap hoặc resident memory của process. Buffer pool metric giúp theo dõi xu hướng direct/mapped memory nhưng không thay thế container memory metrics.

Ví dụ lấy metric:

~~~java
for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    long count = pool.getCount();
    long capacity = pool.getTotalCapacity();
    long memoryUsed = pool.getMemoryUsed();

    recordBufferPool(pool.getName(), count, capacity, memoryUsed);
}
~~~

BufferPoolMXBean không cung cấp acquire wait hoặc lease duration cho mọi buffer. Nếu ứng dụng có custom buffer pool, cần instrument tại API acquire/release của pool đó.

## 18. Object pool và resource lease

Với object pool, metric thường có:

- Active objects đang được mượn.
- Idle objects sẵn sàng.
- Số object tối đa.
- Số borrower đang chờ.
- Thời gian mượn object.
- Thời gian tạo object và validation.
- Số object bị loại bỏ do lỗi hoặc hết tuổi.

Không phải object nào cũng nên pool. Pool có thể thêm lock, contention, retained memory và phức tạp ownership. Chỉ dùng khi chi phí tạo object đáng kể hoặc object đại diện cho tài nguyên hữu hạn.

Với pooled object mutable, phải reset trạng thái trước khi trả về pool. Nếu không, dữ liệu từ borrower trước có thể rò sang borrower sau.

## 19. Metric theo route, tenant và loại công việc

Phân tách metric giúp tìm workload tạo áp lực. Ví dụ:

- HTTP pool theo upstream hoặc route group.
- Thread pool theo executor name.
- Buffer pool theo loại buffer hoặc mục đích.
- Object pool theo resource class.
- Request foreground và background.

Không gắn label có cardinality không giới hạn như user ID, request ID, session ID, full URL hoặc exception message. Các label đó có thể làm hệ thống metrics tiêu thụ quá nhiều memory và storage.

Ưu tiên label có tập giá trị nhỏ và ổn định:

- service
- pool_name
- resource_type
- upstream_group
- workload_class
- outcome

Nếu cần điều tra một request cụ thể, dùng trace hoặc log có sampling thay vì tạo một time series riêng cho mỗi request.

## 20. Instrumentation với Micrometer

Micrometer cung cấp Timer, Counter và Gauge để ghi nhận metric trong ứng dụng. Tên và cách export phụ thuộc registry được cấu hình.

Ví dụ đo thời gian acquire:

~~~java
Timer acquireTimer = registry.timer(
    "resource.pool.acquire",
    "pool", poolName
);

long started = System.nanoTime();
try {
    return pool.acquire(timeout);
} finally {
    acquireTimer.record(
        System.nanoTime() - started,
        TimeUnit.NANOSECONDS
    );
}
~~~

Ví dụ trên đo cả acquire thành công và thất bại nếu pool.acquire() ném exception sau khi chờ. Nếu cần phân biệt outcome, thêm một tag có tập giá trị nhỏ như success/timeout/rejected; tránh đưa exception message vào tag.

### Gauge cho trạng thái pool

~~~java
Gauge.builder(
    "resource.pool.in.use",
    pool,
    ResourcePool::inUseCount
).tag("pool", poolName)
 .register(registry);
~~~

Gauge nên đọc trực tiếp trạng thái hiện tại từ pool hoặc một snapshot an toàn. Không tạo object mới hoặc thực hiện I/O chậm trong callback đọc gauge.

### Lease duration

~~~java
long acquiredAt = System.nanoTime();
try {
    use(resource);
} finally {
    try {
        pool.release(resource);
    } finally {
        leaseTimer.record(
            System.nanoTime() - acquiredAt,
            TimeUnit.NANOSECONDS
        );
    }
}
~~~

Đặt timer ngay sau khi acquire thành công và ghi sau khi release hoàn tất. Như vậy lease duration bao gồm cả thời gian trả resource. Nếu cần tách riêng chi phí release, đo thêm một timer chỉ quanh lời gọi release.

## 21. JMX và metric từ thư viện

Nhiều pool và executor có thể xuất trạng thái qua JMX hoặc interface quản trị:

- ThreadPoolExecutor cung cấp getter cho worker và task.
- BufferPoolMXBean cung cấp count, total capacity và memory used.
- Một số HTTP pool cung cấp PoolStats.
- Một số object pool cung cấp active, idle, waiters và timing.

Ưu tiên metric native của thư viện nếu semantics rõ ràng. Trước khi đặt tên metric chung, kiểm tra:

- Active có nghĩa là leased hay đang thực thi?
- Pending là số caller chờ hay số task trong queue?
- Idle có sẵn ngay hay đang validation?
- Maximum có cố định hay thay đổi động?
- Usage duration có tính thời gian cleanup không?
- Timeout counter có bao gồm cancellation không?

Hai metric cùng tên nhưng khác semantics có thể làm dashboard tổng hợp sai.

## 22. Dashboard pool nên có gì?

Một dashboard hữu ích có thể chia thành bốn nhóm:

### Capacity và utilization

- Max capacity.
- In-use/active.
- Idle/available.
- Utilization hiện tại và peak theo cửa sổ.

### Waiting và saturation

- Pending/waiters hoặc queue depth.
- Acquire wait p50/p95/p99.
- Timeout và rejection rate.
- Tỷ lệ thời gian có waiter.

### Lifecycle và duration

- Lease duration p50/p95/p99.
- Task queue wait và execution duration.
- Resource creation/destruction rate.
- Resource bị loại bỏ hoặc validation failure.

### Ảnh hưởng tới ứng dụng

- Request latency và error rate.
- Thread count và blocked thread.
- Heap, direct memory và container memory.
- File descriptor/socket count.
- Upstream latency hoặc service time của resource bên dưới.

Luôn hiển thị capacity cạnh utilization. Utilization 90% trên pool max 10 có nghĩa khác pool max 1.000.

## 23. Cảnh báo dựa trên nhiều tín hiệu

Không cảnh báo chỉ vì utilization vượt một tỷ lệ cố định. Cần kết hợp thời gian duy trì và dấu hiệu người dùng thực sự phải chờ.

Ví dụ chính sách:

| Mức | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| Warning | Utilization trên 80% kéo dài và pending khác 0 | Kiểm tra hold duration và tải |
| Critical | Utilization gần 100%, acquire p95 vượt SLA hoặc timeout tăng | Giảm tải, kiểm tra pool và downstream |
| Queue pressure | Queue depth tăng liên tục và task wait p95 tăng | Giảm submit rate hoặc tăng worker trong budget |
| Resource leak suspicion | In-use không giảm sau khi workload kết thúc | Kiểm tra release/close path |
| Churn | Creation/destruction rate cao liên tục | Kiểm tra pool sizing, lifetime và upstream |

Các ngưỡng chỉ là ví dụ. Một pool có utilization 95% ổn định và không có waiter có thể đang được sử dụng hiệu quả. Một pool có utilization 60% nhưng acquire wait tăng có thể có giới hạn theo route, lock nội bộ hoặc metric không phản ánh đúng capacity thực.

## 24. Chẩn đoán các mẫu metric thường gặp

| Quan sát | Khả năng cần kiểm tra |
| --- | --- |
| Utilization cao, pending bằng 0, wait thấp | Pool đang được dùng hiệu quả; theo dõi peak và headroom |
| Utilization cao, pending tăng, wait p95 tăng | Pool saturation hoặc resource bị giữ lâu |
| Lease duration tăng, acquire wait cũng tăng | Công việc giữ resource lâu hơn; tìm downstream chậm hoặc cleanup trễ |
| Acquire wait tăng nhưng lease duration ổn định | Burst, pool cap, resource creation chậm hoặc giới hạn theo route |
| Pending cao nhưng in-use thấp | Pool creation/validation chậm, lock nội bộ hoặc metric snapshot không đồng bộ |
| Utilization thấp nhưng queue task cao | Executor thiếu worker, task bị block hoặc queue thuộc tầng khác |
| Creation/destruction tăng liên tục | Pool churn, lifetime quá ngắn hoặc upstream đóng resource |
| In-use tăng và không giảm sau khi tải hạ | Leak, task treo hoặc lease không được trả |
| Buffer count thấp nhưng memoryUsed cao | Một số buffer lớn; cần xem total capacity và byte usage |

Đây là hướng điều tra, không phải kết luận tự động. Đối chiếu trace, log, stack dump và metric của tài nguyên phụ thuộc.

## 25. Ví dụ: pool bị nghẽn do lease duration tăng

Giả sử pool có maximum 24. Ở baseline:

- Acquire rate: 120 lần/giây.
- Lease duration trung bình: 100 ms.
- In-use trung bình theo Little's Law: 12.

Khi một upstream chậm, lease duration tăng lên 250 ms trong khi acquire rate vẫn 120:

\[
C_{\text{in-use, avg}} = 120 \times 0.25 = 30
\]

Nhu cầu trung bình lý thuyết là 30 lease, cao hơn maximum 24. Caller sẽ chờ hoặc timeout.

Nếu chỉ nhìn acquire rate, tải không tăng. Nếu chỉ nhìn pool maximum, có thể nghĩ pool cấu hình đủ lớn. Metric lease duration chỉ ra rằng resource bị giữ lâu hơn là nguyên nhân làm concurrency tăng.

Hành động nên bắt đầu bằng việc tìm vì sao lease kéo dài: response body chưa đóng, task chờ remote service, lock contention, xử lý dữ liệu trong khi giữ resource hoặc resource cleanup chậm. Chỉ tăng pool nếu downstream còn capacity và ngân sách tài nguyên cho phép.

## 26. Ví dụ: thread pool queue tăng nhưng worker không bận CPU

Một executor có 20 worker và active count luôn gần 20. Queue depth tăng, task wait p95 tăng nhưng CPU process chỉ 25%.

Điều này có thể cho thấy worker đang block chờ I/O, lock hoặc semaphore. Thêm worker có thể tạm tăng concurrency nhưng cũng có thể làm downstream quá tải.

Kiểm tra:

- Thread dump để xác định worker đang block ở đâu.
- Task execution duration và task wait duration.
- Số request đang chờ HTTP/JDBC hoặc lock.
- Rejection count và queue capacity.
- CPU time của thread nếu có profiler hoặc JFR.

Phân biệt wall-clock execution duration với CPU time. Một task chạy 2 giây nhưng chỉ tiêu thụ 20 ms CPU có thể đang chờ tài nguyên.

## 27. Kiểm tra metric với load test

Load test cần tạo workload đủ gần production:

1. Bắt đầu ở tải thấp và ghi baseline.
2. Tăng arrival rate theo từng bước.
3. Ghi acquire wait, lease duration, utilization và pending.
4. Ghi queue wait/execution nếu là thread pool.
5. Ghi timeout, rejection và lỗi.
6. Ghi latency của upstream hoặc tài nguyên phụ thuộc.
7. Tăng tải tới khi throughput không tăng hoặc SLA bị vi phạm.
8. Giảm tải và quan sát pool có trở lại idle hay không.

Kiểm tra cả burst ngắn, tải kéo dài, response chậm, cancellation và lỗi giữa chừng. Một pool có thể ổn ở steady load nhưng cạn khi nhiều request đồng thời giữ resource lâu.

Không dùng load test chỉ để tìm utilization 100%. Mục tiêu là tìm concurrency mà throughput và latency vẫn đáp ứng SLA với headroom phù hợp.

## 28. Runbook khi acquire wait hoặc pending tăng

Khi caller phải chờ pool:

1. Xác định đúng pool và loại resource.
2. Xem maximum, in-use, idle và pending.
3. So sánh acquire wait p50/p95/p99 với baseline và SLA.
4. Kiểm tra lease duration và các lease lâu nhất.
5. Xem resource có đang chờ remote I/O, lock hoặc callback không.
6. Kiểm tra queue, timeout và rejection.
7. Đọc metric của upstream hoặc database/device liên quan.
8. Giảm submit rate hoặc background concurrency nếu downstream bão hòa.
9. Chỉ tăng capacity khi resource bên dưới còn năng lực và budget cho phép.
10. Xác nhận pending và wait giảm sau thay đổi.

Không tăng pool chỉ vì pending tăng. Nếu resource được giữ lâu do upstream chậm, tăng pool có thể làm thêm request dồn vào upstream và làm sự cố lan rộng.

## 29. Runbook khi nghi ngờ resource leak

Khi in-use tăng và không giảm:

1. Xác nhận tải đã giảm hoặc các công việc liên quan đã hoàn tất.
2. Xem lease duration distribution và số lease vượt ngưỡng.
3. Tìm acquire/release path thiếu finally hoặc try-with-resources.
4. Kiểm tra cancellation, timeout và executor rejection.
5. Xem thread dump hoặc stack trace của caller đang giữ resource.
6. Kiểm tra wrapper có đóng/trả resource đúng owner không.
7. Kiểm tra resource được lưu trong collection/cache ngoài dự kiến.
8. Sửa lifecycle và test cả đường thành công, lỗi, timeout, cancellation.

Không force-release resource từ thread khác nếu pool không hỗ trợ thao tác đó. Đóng hoặc trả resource sai owner có thể làm hỏng công việc đang chạy.

## 30. Cardinality và chi phí của observability

Metric cũng tiêu thụ tài nguyên. Nếu tạo một time series cho từng request, URL đầy đủ, user hoặc connection ID, số series có thể tăng không giới hạn.

Giữ label có cardinality thấp. Dùng trace sampling hoặc log có correlation ID cho điều tra chi tiết. Đặt retention và histogram bucket phù hợp; không xuất mọi sự kiện acquire/release thành log đồng bộ nếu volume cao.

Đo metric nên nhẹ:

- Dùng monotonic clock.
- Tránh lock toàn cục trong đường acquire/release.
- Không thực hiện network I/O khi ghi metric.
- Tránh format chuỗi hoặc stack trace cho mọi lần mượn.
- Dùng histogram/counter thread-safe của thư viện metrics.
- Kiểm tra overhead bằng benchmark.

## 31. Checklist đo lường pool

- [ ] Đã xác định đúng đơn vị resource và capacity tối đa.
- [ ] Có metric in-use/active, idle/available và pending.
- [ ] Utilization được tính với denominator đúng và xử lý capacity bằng 0.
- [ ] Có acquire wait histogram, bao gồm cả timeout.
- [ ] Có lease/usage duration histogram cho resource pool hỗ trợ borrow/return.
- [ ] Với executor, đo task queue wait và execution duration riêng.
- [ ] Có queue depth, timeout và rejection counter.
- [ ] Có resource creation/destruction hoặc churn metric nếu phù hợp.
- [ ] Theo dõi p50/p95/p99 thay vì chỉ average.
- [ ] Đọc utilization cùng pending và wait time.
- [ ] Đo bằng monotonic clock và đặt instrumentation đúng ownership boundary.
- [ ] Không close hoặc release resource hai lần khi thêm wrapper metric.
- [ ] Dùng metric native của thư viện khi semantics đã được xác minh.
- [ ] Có metric riêng cho direct/mapped buffer khi workload sử dụng.
- [ ] Label có cardinality thấp và ổn định.
- [ ] Dashboard hiển thị capacity cạnh utilization.
- [ ] Alert kết hợp saturation, wait, timeout và SLA.
- [ ] Có load test và runbook cho pool pressure, leak và downstream slowdown.

Quan sát pool cần kết hợp utilization, acquire wait và lease duration. Utilization cho biết bao nhiêu capacity đang bị chiếm; acquire wait cho biết caller phải chờ bao lâu để nhận resource; lease duration cho biết resource bị giữ bao lâu trước khi trả lại. Với thread pool, đo queue wait và execution time; với buffer pool, theo dõi count và byte capacity; với HTTP pool, theo dõi leased, available và pending. Histogram, timeout, rejection và metric của downstream giúp phân biệt pool thiếu capacity với resource bị giữ lâu hoặc hệ thống phụ thuộc đang bão hòa.
