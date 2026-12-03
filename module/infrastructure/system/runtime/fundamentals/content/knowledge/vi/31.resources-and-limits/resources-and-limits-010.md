# Định ngân sách tài nguyên cho chương trình và các thành phần phụ trợ

> **Chương:** Tài nguyên và giới hạn
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học giải thích cách xác định năng lực tài nguyên, phân bổ ngân sách cho chương trình và từng thành phần phụ trợ, đặt giới hạn, giữ phần dự phòng và xử lý khi tài nguyên gần cạn hoặc đã cạn.

## 1. Vì sao chương trình cần ngân sách tài nguyên?

Một chương trình không chỉ tiêu thụ CPU và bộ nhớ. Khi chạy, nó còn dùng file descriptor/handle, thread, process, socket, kết nối, queue, buffer, cache, file tạm, băng thông mạng, I/O và các dịch vụ nền. Các thành phần phụ trợ như logger, metrics exporter, worker pool, scheduler, cache manager, telemetry agent hoặc backup task cũng dùng chính những tài nguyên đó.

Nếu mỗi thành phần tự tăng số thread, mở thêm kết nối hoặc giữ thêm dữ liệu mà không có giới hạn chung, tổng mức sử dụng có thể vượt khả năng của máy hoặc giới hạn mà hệ điều hành/container cung cấp. Hệ quả có thể là latency tăng, queue phình to, cấp phát thất bại, process bị hệ điều hành dừng hoặc toàn bộ dịch vụ mất khả năng phục vụ.

**Định ngân sách tài nguyên (resource budgeting)** là quá trình xác định lượng tài nguyên một chương trình và từng thành phần được phép sử dụng, cách chia sẻ, phần dự phòng và hành vi khi chạm giới hạn.

Ngân sách giúp:

- Giữ mức sử dụng trong capacity có thể đáp ứng.
- Ngăn một thành phần phụ trợ chiếm hết tài nguyên của phần nghiệp vụ.
- Hạn chế tác động dây chuyền khi một dependency chậm hoặc ngừng hoạt động.
- Dự đoán khả năng phục vụ khi tải tăng.
- Tạo cơ sở cho quota, rate limit, autoscaling và capacity planning.
- Làm rõ trách nhiệm giữa ứng dụng, runtime, hệ điều hành và hạ tầng.

Sau bài học, bạn cần có khả năng:

1. Phân biệt capacity, allocation, usage, limit, quota và reservation.
2. Lập ngân sách theo từng loại tài nguyên và theo từng thành phần.
3. Tính phần dự phòng cho burst, tải nền và tình huống lỗi.
4. Thiết kế giới hạn cho thread, process, connection, queue, cache và log.
5. Dùng backpressure, rate limiting và graceful degradation khi thiếu tài nguyên.
6. Theo dõi, cảnh báo và điều chỉnh ngân sách dựa trên số liệu thực tế.

## 2. Resource budget là gì?

Resource budget là tập các mục tiêu và giới hạn định lượng cho một phạm vi xác định. Phạm vi có thể là toàn máy, container, VM, process, service, tenant hoặc một thành phần bên trong chương trình.

Một budget nên trả lời được:

- **Resource:** đang giới hạn loại tài nguyên nào?
- **Scope:** giới hạn áp dụng cho máy, process, service, tenant hay worker?
- **Amount:** số lượng, dung lượng, tốc độ hoặc tỷ lệ tối đa là bao nhiêu?
- **Time window:** giới hạn tức thời, theo giây, theo phút hay theo chu kỳ?
- **Owner:** thành phần nào chịu trách nhiệm sử dụng?
- **Policy:** khi gần chạm hoặc vượt ngưỡng thì hành động gì?
- **Reserve:** phần nào được giữ lại cho hệ điều hành, runtime và xử lý khẩn cấp?

### 2.1. Capacity, allocation và usage

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Capacity | Năng lực tổng có thể cung cấp trong một phạm vi | 8 CPU core, 16 GiB RAM |
| Allocation | Phần đã phân bổ hoặc cam kết cho thành phần | Worker pool được cấp tối đa 3 GiB |
| Usage | Mức đang sử dụng tại một thời điểm hoặc trong một khoảng đo | Process đang dùng 2,1 GiB |
| Limit | Mức trần không được vượt hoặc bị điều tiết khi chạm | Process memory limit 4 GiB |
| Quota | Lượng tài nguyên được phép tiêu thụ trong một phạm vi hoặc thời gian | 20.000 request mỗi phút |
| Reservation | Phần tài nguyên được giữ hoặc bảo đảm theo chính sách nền tảng | 2 CPU core dành cho service quan trọng |

Các nền tảng có thể định nghĩa allocation, reservation và quota khác nhau. Cần đọc đúng semantics của hệ điều hành, orchestrator hoặc nhà cung cấp thay vì coi chúng là cùng một khái niệm.

### 2.2. Budget không chỉ là limit

Đặt một giới hạn đơn lẻ không tạo thành kế hoạch tài nguyên đầy đủ. Ví dụ, giới hạn memory của process ở 8 GiB vẫn chưa trả lời logger, cache và worker pool được dùng bao nhiêu, còn bao nhiêu cho burst, và ứng dụng sẽ làm gì khi chạm giới hạn.

Budget kết hợp capacity, allocation, limit, reserve, ownership và policy phản ứng.

## 3. Xác định phạm vi và các bên sử dụng tài nguyên

Trước khi chia ngân sách, hãy liệt kê những thành phần cùng tiêu thụ tài nguyên:

- Phần xử lý request hoặc nghiệp vụ chính.
- Worker pool, scheduler và background job.
- Logger, audit trail và telemetry.
- Metrics exporter, health check và diagnostics.
- Cache, connection pool và message queue client.
- Thành phần retry, timeout, circuit breaker và recovery.
- Agent bảo mật, backup, update hoặc sidecar.
- Runtime, thư viện nền, hệ điều hành và hypervisor.

### 3.1. Phân biệt process và thành phần logic

Một thành phần logic có thể chạy trong cùng process với ứng dụng hoặc trong process/container riêng. Nếu cùng process, nhiều thành phần chia sẻ giới hạn file descriptor, address space, CPU scheduling và một số tài nguyên toàn cục. Nếu tách process, mỗi process có một số giới hạn riêng nhưng vẫn cùng cạnh tranh CPU, RAM, disk và network của host.

Không được cộng các limit của từng process rồi mặc định đó là capacity vật lý. Tổng allocation của các process vẫn phải nằm trong ngân sách chung của máy hoặc môi trường triển khai.

### 3.2. Xác định owner

Mỗi loại tài nguyên cần có một owner chịu trách nhiệm. Ví dụ, connection pool quản lý số kết nối DB; worker supervisor quản lý số worker; logger quản lý queue và dung lượng log; cache manager quản lý memory cache.

Nếu nhiều thành phần cùng tự tạo pool mà không có owner chung, rất khó dự đoán tổng mức sử dụng. Một resource manager hoặc cấu hình tập trung có thể giúp đặt tổng limit và chia phần cho các consumer.

### 3.3. Tài nguyên ẩn và tài nguyên dùng chung

Không phải tài nguyên nào cũng xuất hiện trực tiếp trong code nghiệp vụ. Runtime, allocator, TLS, DNS resolver, logging framework, monitoring agent và thư viện mạng có thể mở handle, cấp phát memory hoặc tạo thread. Hãy tính cả phần nền và phần dùng chung vào ngân sách.

## 4. Quy trình xây dựng ngân sách

Một quy trình thực tế có thể thực hiện theo thứ tự:

1. **Kiểm kê:** xác định tài nguyên, process và thành phần phụ trợ đang dùng.
2. **Đo baseline:** đo mức dùng ở tải bình thường, tải đỉnh và khi có lỗi.
3. **Xác định capacity:** lấy giới hạn thực tế từ máy, OS, container, VM và dependency bên ngoài.
4. **Đặt mục tiêu:** xác định SLO, mức tải cần phục vụ và headroom.
5. **Chia budget:** phân bổ cho phần chính, thành phần phụ trợ và phần dự phòng.
6. **Đặt guardrail:** cấu hình hard limit, quota, pool size, timeout và queue bound.
7. **Định nghĩa phản ứng:** từ chối, xếp hàng, giảm chất lượng, retry có giới hạn hoặc dừng thành phần.
8. **Kiểm thử:** tạo tải, burst, dependency failure và resource exhaustion.
9. **Theo dõi:** so sánh usage với budget, cảnh báo trước khi chạm trần.
10. **Điều chỉnh:** cập nhật theo tải thực tế, thay đổi sản phẩm và tăng trưởng.

### 4.1. Không dùng một con số duy nhất cho mọi thời điểm

Usage thay đổi theo giờ, loại request, kích thước dữ liệu và tình trạng dependency. Cần xem trung bình, peak, p95/p99, burst duration và tốc độ tăng. Một queue có thể thấp trong phần lớn thời gian nhưng tăng không giới hạn khi dependency chậm.

### 4.2. Phân biệt giới hạn ứng dụng và giới hạn nền tảng

Ứng dụng có thể đặt tối đa 100 connection, trong khi OS hoặc container chỉ cho process mở thêm 60 file descriptor. Khi đó limit thực tế thấp hơn là giới hạn của nền tảng. Ngân sách phải xét giới hạn chặt nhất trên đường đi.

### 4.3. Budget theo lớp

Có thể tổ chức ngân sách theo thứ bậc:

~~~mermaid
flowchart TD
    A[Capacity của host hoặc môi trường] --> B[Budget của service hoặc VM]
    B --> C[Phần xử lý chính]
    B --> D[Thành phần phụ trợ]
    B --> E[Headroom và dự phòng]
    C --> F[Request workers]
    C --> G[Connection pools]
    D --> H[Logging và telemetry]
    D --> I[Cache và background jobs]
~~~

Ngân sách cấp dưới không được vượt tổng ngân sách cấp trên. Khi có shared resource, cần tránh tính cùng một phần capacity hai lần.

## 5. Ngân sách CPU

CPU budget có thể được biểu diễn bằng số core, tỷ lệ CPU, thời gian CPU trong một cửa sổ, mức concurrency hoặc số tác vụ đang chạy. Cần phân biệt số CPU nhìn thấy với năng lực CPU thực tế được bảo đảm.

### 5.1. Chia CPU cho các loại công việc

Một chương trình có thể dành CPU cho:

- Request và tác vụ tương tác cần latency thấp.
- Worker xử lý nền hoặc batch.
- Garbage collection, allocator và runtime maintenance.
- Logging, metrics, tracing và health check.
- Retry, recovery và tác vụ quản trị.

Nếu worker nền dùng hết CPU, request chính có thể bị chậm dù tổng CPU usage vẫn nằm dưới mức tối đa của host. Có thể dùng scheduler priority, CPU quota, worker concurrency hoặc tách process để kiểm soát ảnh hưởng.

### 5.2. Giới hạn concurrency

Số thread lớn không đồng nghĩa throughput cao hơn. Thread tiêu thụ stack memory, scheduler overhead và tài nguyên đồng bộ. Với workload I/O-bound, có thể cần nhiều tác vụ chờ; với workload CPU-bound, concurrency lớn hơn số CPU được cấp thường làm tăng context switching.

Chọn thread pool theo loại công việc, số CPU khả dụng, thời gian chờ I/O và latency mục tiêu. Đo queue wait, active worker, context switch và CPU time trước khi tăng pool.

### 5.3. CPU quota và throttling

Một quota CPU có thể giới hạn thời gian CPU mà process hoặc container được dùng trong một cửa sổ. Khi chạm quota, tác vụ có thể bị throttled cho đến cửa sổ tiếp theo. CPU usage trung bình có thể trông vừa phải trong khi latency tăng theo chu kỳ quota.

Theo dõi throttled time và latency cùng nhau. Nếu cần đáp ứng latency nghiêm ngặt, hãy đặt quota và headroom theo burst thực tế thay vì chỉ theo mức CPU trung bình.

## 6. Ngân sách bộ nhớ

Memory budget cần tính cả memory resident, virtual allocation, heap, stack, memory-mapped files, shared memory, buffer, cache và bộ nhớ mà runtime hoặc thư viện nền giữ lại.

### 6.1. Chia memory budget

Một cách chia khái niệm:

| Thành phần | Ví dụ sử dụng |
|---|---|
| Core application | Object nghiệp vụ, request state và working set |
| Worker/thread | Stack, task state và buffer riêng |
| Cache | Dữ liệu tái sử dụng, index và metadata |
| I/O | Network buffer, file buffer và serialization |
| Logging/telemetry | Queue log, span, metric aggregation |
| Runtime/system | Allocator metadata, runtime heap, shared library và hệ thống |
| Reserve | Burst, cleanup, shutdown và xử lý lỗi |

Đây là cách phân loại để lập budget; các vùng memory thực tế có thể dùng chung hoặc được allocator quản lý theo cách khác.

### 6.2. Heap, stack và native memory

Giới hạn heap không nhất thiết giới hạn toàn bộ memory của process. Thread stack, native allocation, memory mapping, shared library, GPU/device buffer hoặc page cache có thể nằm ngoài một heap limit cụ thể.

Khi process bị OOM, cần xác định giới hạn đang áp dụng ở tầng nào và loại memory nào được tính. Đo RSS, virtual size, working set, heap committed, native allocation và cgroup/container memory theo đúng semantics của nền tảng.

### 6.3. Cache phải có budget và chính sách eviction

Cache không nên tăng vô hạn theo số key hoặc kích thước object. Cần giới hạn theo byte hoặc số entry, đặt TTL/eviction policy, theo dõi hit rate và eviction rate. Cache có hit rate cao nhưng chiếm gần hết RAM có thể gây memory pressure và làm phần xử lý chính bị OOM.

### 6.4. Memory reserve và phản ứng khi gần cạn

Giữ một phần memory cho request đang hoàn tất, ghi log tối thiểu, giải phóng tài nguyên và shutdown có trật tự. Khi memory pressure tăng, có thể giảm cache, từ chối request mới, giảm kích thước batch hoặc tạm dừng background job.

Không nên chỉ dựa vào việc cấp phát thất bại để bắt đầu recovery. Khi hệ thống đã gần hết memory, chính handler và logger cũng có thể không cấp phát được.

## 7. Ngân sách lưu trữ và I/O

Storage budget không chỉ là dung lượng đĩa. Cần xét dung lượng, tốc độ ghi, IOPS, băng thông, queue depth, số file, dung lượng file tạm và thời gian giữ dữ liệu.

### 7.1. Phân loại dữ liệu

- Dữ liệu nghiệp vụ bền vững.
- Log và audit.
- File tạm, spool và staging.
- Cache hoặc dữ liệu có thể tái tạo.
- Dump, trace và diagnostic artifact.
- Backup, snapshot và dữ liệu migration.

Mỗi nhóm cần chính sách retention, quota, cleanup và mức durability khác nhau. Không để file tạm hoặc log chiếm hết volume chứa dữ liệu chính.

### 7.2. Giới hạn tốc độ và queue I/O

Một chương trình có thể ghi nhanh hơn storage backend xử lý. Khi đó queue tăng, memory buffer phình to và latency tăng. Dùng bounded queue, batch phù hợp, write throttling hoặc backpressure để giới hạn lượng dữ liệu đang chờ.

### 7.3. Dung lượng và inode/file count

Một volume có thể còn byte trống nhưng hết inode hoặc chạm giới hạn số file. Thành phần tạo nhiều file nhỏ, temporary file hoặc log rotation cần tính cả số lượng object và metadata storage.

### 7.4. Cleanup có giới hạn an toàn

Cleanup cần phân biệt file tạm có thể xóa với dữ liệu nghiệp vụ hoặc file đang được process khác sử dụng. Dùng naming/ownership rõ ràng, tuổi tối thiểu, lock hoặc manifest khi phù hợp. Tránh xóa theo wildcard rộng mà không xác định phạm vi.

## 8. Ngân sách network và kết nối

Network budget gồm băng thông, packet rate, số socket, số kết nối đồng thời, connection establishment rate, retry traffic và dung lượng buffer.

### 8.1. Connection pool

Pool giới hạn số kết nối tới dependency như database, cache hoặc API. Tổng số kết nối từ nhiều replica phải nằm trong khả năng của dependency:

~~~text
total_connections = replicas * pool_size_per_replica
~~~

Ví dụ, 8 replica với pool tối đa 20 kết nối có thể tạo tới 160 kết nối. Cần tính cả connection dành cho admin, migration, monitoring và các client khác.

### 8.2. Socket và file descriptor

Trên nhiều hệ điều hành, socket tiêu thụ file descriptor hoặc handle. Nếu chỉ giới hạn connection pool mà logger, file watcher, pipe hoặc client khác vẫn mở handle không giới hạn, process vẫn có thể cạn descriptor.

### 8.3. Rate limit và retry budget

Rate limit giới hạn tốc độ request hoặc packet trong một khoảng thời gian. Retry budget giới hạn số lượng hoặc tỷ lệ retry để một dependency lỗi không tạo thêm traffic vượt mức tải ban đầu.

Dùng exponential backoff, jitter, timeout và giới hạn retry. Retry chỉ nên áp dụng cho lỗi có thể thử lại an toàn; tránh retry đồng loạt ngay khi dependency phục hồi vì có thể tạo thundering herd.

### 8.4. Network buffer

Buffer quá nhỏ có thể làm mất packet hoặc giảm throughput; buffer quá lớn làm tăng memory use và queueing latency. Theo dõi packet drop, retransmission, socket queue và latency để chọn giới hạn.

## 9. Ngân sách process, thread và handle

Các tài nguyên dạng đếm có thể cạn dù CPU hoặc RAM vẫn còn:

- Process và child process.
- Thread và task đang hoạt động.
- File descriptor, socket và OS handle.
- Timer, event, semaphore và synchronization object.
- Database connection và connection pool.
- Shared memory segment, mapping và kernel object.

### 9.1. Giới hạn process và worker

Mỗi process mới có chi phí khởi động, memory baseline, handle và giám sát. Nếu một request có thể tạo process tùy ý, tải tăng có thể làm host cạn process table hoặc memory. Dùng worker pool có kích thước tối đa và queue bounded thay vì spawn không giới hạn.

### 9.2. Thread leak và handle leak

Thread hoặc handle bị giữ sau khi công việc kết thúc sẽ làm usage tăng theo thời gian. Theo dõi số lượng đang mở, số lượng được tạo/đóng, tuổi của resource và xu hướng tăng. Cleanup phải gắn với lifecycle và có owner rõ ràng.

### 9.3. Thread stack budget

Mỗi thread có thể cần stack reservation và committed pages. Tạo quá nhiều thread có thể tiêu thụ address space hoặc memory đáng kể ngay cả khi thread ít hoạt động. Chọn stack size theo nhu cầu và giới hạn số thread, đồng thời giữ đủ độ sâu cho call stack hợp lệ.

### 9.4. Child process và tác vụ bên ngoài

Nếu chương trình gọi công cụ ngoài, shell command hoặc helper process, hãy tính số process đồng thời, thời gian chạy, output buffer, file tạm và cleanup khi timeout. Cần tránh tạo process mới cho từng request nếu có thể dùng pool hoặc service chuyên biệt.

## 10. Ngân sách queue, buffer và cache

Queue hấp thụ chênh lệch tốc độ giữa producer và consumer. Nhưng queue không tạo thêm năng lực xử lý; nó chỉ trì hoãn thời điểm phải xử lý hoặc từ chối công việc.

### 10.1. Queue phải có giới hạn

Queue không giới hạn có thể tăng memory liên tục khi producer nhanh hơn consumer hoặc dependency bị chậm. Đặt giới hạn theo số message, tổng byte, tuổi message hoặc kết hợp các tiêu chí.

### 10.2. Chọn kích thước queue

Queue quá nhỏ có thể từ chối burst ngắn; queue quá lớn làm tăng memory và thời gian chờ. Có thể ước lượng số phần tử đang chờ bằng định luật Little:

~~~text
L = lambda * W
~~~

Trong đó L là số phần tử trung bình trong hệ thống (đang chờ và đang được xử lý), lambda là tốc độ đến trung bình (phần tử/giây), W là thời gian trung bình một phần tử ở trong hệ thống (giây). Công thức áp dụng khi hệ thống ổn định và các đại lượng được đo trên cùng phạm vi. Nếu chỉ đo thời gian chờ trong queue thì cần dùng số phần tử trung bình đang chờ và thời gian chờ tương ứng.

Ví dụ, nếu 200 message/giây đi qua một hệ thống và thời gian trung bình từ lúc nhận đến lúc xử lý xong là 0,25 giây, số message trung bình đang chờ hoặc được xử lý trong hệ thống xấp xỉ 50. Đây là ước lượng trung bình; capacity thực tế cần thêm headroom cho burst và tail latency.

### 10.3. Backpressure

Backpressure truyền tín hiệu rằng consumer không thể nhận thêm công việc. Producer có thể chờ, giảm tốc độ, từ chối hoặc ghi vào một hàng đợi bền vững có giới hạn. Nếu producer vẫn tiếp tục gửi, queue chỉ chuyển áp lực sang memory hoặc storage.

### 10.4. Buffer budget

Buffer xuất hiện ở nhiều tầng: request body, serialization, network, file I/O, compression, message queue và logging. Nếu mỗi request giữ nhiều buffer cùng lúc, memory tiêu thụ có thể tăng theo concurrency.

Ước lượng sơ bộ:

~~~text
buffer_memory = concurrent_operations * buffers_per_operation * average_buffer_size
~~~

Hãy tính thêm overhead allocator, metadata, buffer pooling và trường hợp buffer lớn nhất. Pool có thể giảm allocation churn nhưng nếu pool giữ lại quá nhiều vùng nhớ thì vẫn cần giới hạn.

### 10.5. Cache budget

Đặt giới hạn theo byte thường an toàn hơn chỉ đếm entry vì kích thước mỗi entry có thể khác nhau. Theo dõi hit/miss, eviction, item size, stale entry và thời gian sống. Khi memory pressure tăng, cache có thể là thành phần được giảm trước nếu dữ liệu có thể tái tạo.

## 11. Ngân sách cho logger, metrics và telemetry

Thành phần quan sát giúp vận hành nhưng cũng tiêu thụ CPU, memory, disk và network. Nếu log hoặc telemetry tăng theo tốc độ lỗi, chính hệ thống quan sát có thể làm sự cố nặng hơn.

### 11.1. Logging

- Giới hạn queue log theo byte hoặc số record.
- Đặt chính sách khi sink chậm: block, drop có chọn lọc, sample hoặc ghi vào spool giới hạn.
- Giới hạn kích thước một record và tránh log payload quá lớn.
- Đặt retention, rotation và quota dung lượng.
- Dùng sampling hoặc rate limit cho log lặp lại.
- Giữ đường log khẩn cấp tối thiểu cho lỗi quan trọng.

Blocking logger có thể làm request chờ theo disk/network; logger bất đồng bộ có thể làm queue đầy hoặc mất log khi process dừng. Cần chọn semantics phù hợp với loại log: debug, operational, security audit hay transaction record.

### 11.2. Metrics

Metrics có cardinality cao có thể tiêu thụ memory và làm backend lưu trữ tăng nhanh. Tránh đưa user ID, request ID hoặc giá trị không giới hạn vào label. Đặt giới hạn số series, sampling interval và retention theo yêu cầu quan sát.

### 11.3. Tracing

Tracing có thể tạo nhiều span cho một request. Sampling, giới hạn attribute, giới hạn event và batch exporter giúp kiểm soát chi phí. Khi hệ thống đang quá tải, telemetry nên có chế độ giảm tải có chủ đích để không cạnh tranh tài nguyên sống còn.

### 11.4. Health check và diagnostics

Health check cần nhẹ, có timeout và giới hạn concurrency. Một health check gọi sâu vào mọi dependency với tần suất cao có thể tự tạo tải. Diagnostics như heap dump hoặc profile cần giới hạn tần suất, dung lượng và quyền truy cập.

## 12. Ngân sách cho các thành phần phụ trợ

Thành phần phụ trợ thường không nằm trên đường nghiệp vụ chính nhưng có thể ảnh hưởng toàn hệ thống:

| Thành phần | Tài nguyên chính | Budget hoặc guardrail |
|---|---|---|
| Logger | CPU, queue memory, disk, network | Queue bound, record size, retention, sampling |
| Metrics/tracing | CPU, memory, network, backend series | Cardinality, sampling, batch size, export rate |
| Cache | Memory, CPU và disk | Byte limit, TTL, eviction, admission policy |
| Worker pool | CPU, stack memory, queue | Worker max, queue max, timeout, concurrency |
| Scheduler/timer | Thread, timer object, CPU | Số timer, tick rate, coalescing |
| Backup/snapshot | Disk, network, CPU | Schedule, bandwidth cap, retention |
| Retry/recovery | CPU, network, queue | Retry budget, backoff, jitter, deadline |
| Security/monitoring agent | CPU, memory, handles, network | Sampling, polling interval, resource cap |

### 12.1. Thành phần phụ trợ cần phần ngân sách riêng

Không nên coi logger, telemetry hoặc backup là miễn phí. Hãy dành một phần capacity cho chúng và đặt giới hạn rõ. Nếu chúng dùng chung pool với request chính, cần đảm bảo chúng không chiếm hết pool trong tình huống lỗi.

### 12.2. Ưu tiên khi thiếu tài nguyên

Có thể phân lớp công việc:

1. Công việc thiết yếu để duy trì correctness và an toàn dữ liệu.
2. Request nghiệp vụ quan trọng.
3. Tác vụ nền cần thiết nhưng có thể trì hoãn.
4. Cache warm-up, prefetch, debug telemetry và công việc có thể bỏ.

Thứ tự thực tế phụ thuộc sản phẩm. Ví dụ audit bắt buộc có thể cần ưu tiên cao hơn request không thiết yếu; không được drop loại log hoặc dữ liệu mà chính sách yêu cầu phải lưu.

## 13. Hard limit, soft limit, quota và reservation

Các loại giới hạn có semantics khác nhau:

| Cơ chế | Ý nghĩa khái quát | Tình huống sử dụng |
|---|---|---|
| Hard limit | Trần cứng; vượt ngưỡng có thể bị từ chối, kill hoặc fail | Ngăn process dùng vượt mức tối đa |
| Soft limit | Ngưỡng mục tiêu/cảnh báo hoặc giới hạn có thể vượt tạm thời | Phát hiện sớm và điều chỉnh trước khi chạm hard limit |
| Quota | Giới hạn lượng tiêu thụ trong một scope hoặc time window | Request rate, disk space, CPU time hoặc API usage |
| Reservation | Phần capacity được giữ cho consumer theo chính sách | Bảo vệ thành phần quan trọng khi contention |
| Throttle | Điều tiết tốc độ hoặc thời gian được sử dụng | Giảm CPU, I/O hoặc request rate |
| Admission control | Quyết định có nhận công việc mới hay không | Từ chối request khi không còn capacity |

Tên gọi và semantics có thể khác giữa OS, container runtime, hypervisor, database và dịch vụ cloud. Cần kiểm tra limit có áp dụng cho process, nhóm process, user, container hay toàn host.

### 13.1. Soft limit và cảnh báo sớm

Soft threshold nên thấp hơn hard limit đủ để có thời gian phản ứng. Nếu chỉ cảnh báo khi đã cạn file descriptor hoặc memory, ứng dụng có thể không còn tài nguyên để ghi log hoặc xử lý request lỗi.

### 13.2. Reservation và headroom

Reservation giúp thành phần quan trọng có phần capacity được bảo đảm theo chính sách nền tảng. Headroom là phần năng lực chưa phân bổ hoặc chưa sử dụng để hấp thụ burst, biến động và recovery. Không nên coi headroom là tài nguyên thừa có thể cấp hết cho workload thường xuyên.

### 13.3. Hierarchical quota

Quota có thể được áp dụng theo thứ bậc: host, tenant, service, process và component. Tổng quota của các nhóm con phải phù hợp quota của nhóm cha. Nếu một tenant dùng hết quota của nó, các tenant khác vẫn cần có phần capacity riêng theo chính sách fairness.

## 14. Ước lượng ngân sách bằng số liệu

Ngân sách nên bắt đầu từ tải cần phục vụ và chi phí quan sát được trên mỗi đơn vị công việc. Các công thức dưới đây là ước lượng để lập kế hoạch; cần kiểm chứng bằng benchmark và số liệu production.

### 14.1. Memory theo concurrency

Nếu mỗi request đang hoạt động giữ trung bình M byte và có C request đồng thời, phần memory theo request có thể ước lượng:

~~~text
request_memory = C * M
~~~

Tổng memory còn phải cộng working set dùng chung, cache, thread stack, runtime, buffer, native allocation và phần reserve. Nên dùng p95/p99 hoặc kích thước lớn đại diện thay vì chỉ dùng trung bình khi request có kích thước biến động mạnh.

### 14.2. Connection pool

Nếu mỗi replica có pool tối đa P kết nối và có N replica:

~~~text
max_connections = N * P + admin_connections + other_clients
~~~

Con số phải nhỏ hơn khả năng chịu tải của database hoặc dependency, đồng thời chừa kết nối cho quản trị, migration và monitoring.

### 14.3. CPU theo throughput

Nếu một request tiêu thụ trung bình t giây CPU và hệ thống cần phục vụ R request mỗi giây, nhu cầu CPU lý thuyết là:

~~~text
cpu_cores_required = R * t
~~~

Ví dụ, 500 request/giây với 0,004 giây CPU mỗi request tương đương khoảng 2 core CPU trước khi tính runtime overhead, background work, burst và headroom. Phép tính này không phản ánh queueing, lock contention hoặc khả năng song song thực tế.

### 14.4. Headroom

Có thể định nghĩa headroom theo tỷ lệ capacity còn lại sau khi cấp budget:

~~~text
headroom = capacity - planned_peak_usage
headroom_ratio = headroom / capacity
~~~

Không có một tỷ lệ headroom phù hợp cho mọi hệ thống. Workload ổn định, workload bursty, hệ thống có autoscaling và hệ thống phải chịu host failure cần mức dự phòng khác nhau.

### 14.5. Budget theo tenant hoặc request class

Nếu có nhiều tenant hoặc loại request, chia quota theo mức dịch vụ và fairness. Tránh để một tenant dùng toàn bộ queue, connection pool hoặc memory cache. Có thể đặt quota cứng theo tenant và một pool chung có giới hạn cho capacity chưa sử dụng.

## 15. Hành vi khi tài nguyên gần cạn hoặc đã cạn

Một budget chỉ hữu ích khi hệ thống có phản ứng xác định. Không nên đợi đến khi OS từ chối cấp phát hoặc kill process mới quyết định phải làm gì.

### 15.1. Admission control

Admission control quyết định có nhận công việc mới hay không. Trước khi nhận request, hệ thống có thể kiểm tra worker slot, queue depth, connection capacity, memory reserve hoặc trạng thái dependency. Nếu không đủ capacity, trả lỗi quá tải sớm hoặc yêu cầu caller thử lại sau.

Từ chối sớm thường tốt hơn nhận request rồi giữ memory, socket và deadline trong lúc không thể xử lý.

### 15.2. Backpressure

Backpressure điều tiết producer theo tốc độ mà consumer có thể xử lý. Cơ chế có thể là tín hiệu pause, giới hạn số request in-flight, điều chỉnh pull rate, giảm batch hoặc trả về trạng thái busy.

Backpressure cần truyền ngược đủ xa. Nếu queue phía trước bị giới hạn nhưng producer vẫn giữ buffer lớn trong memory, áp lực chỉ bị chuyển sang một nơi khác.

### 15.3. Load shedding

Load shedding loại bỏ có chủ đích một phần công việc khi hệ thống quá tải. Có thể từ chối request ưu tiên thấp, bỏ tác vụ có thể chạy lại, giảm sampling telemetry hoặc trì hoãn batch job. Phải giữ lại công việc thiết yếu cho correctness, audit và an toàn dữ liệu.

### 15.4. Graceful degradation

Graceful degradation giảm mức dịch vụ để giữ chức năng cốt lõi. Ví dụ, tắt gợi ý cá nhân hóa, giảm kích thước kết quả, bỏ cache warm-up hoặc giảm tần suất refresh trong khi vẫn phục vụ thao tác chính.

Cần định nghĩa trước tính năng nào có thể giảm, điều kiện kích hoạt và cách phục hồi về chế độ bình thường. Không nên tự ý giảm các bước kiểm tra bảo mật hoặc durability để đổi lấy throughput.

### 15.5. Bulkhead isolation

Bulkhead chia resource pool hoặc concurrency limit theo loại công việc/dependency. Nếu một dependency chậm, chỉ pool dành cho dependency đó bị đầy; các request không liên quan vẫn còn worker hoặc connection để tiếp tục.

Bulkhead có thể được thực hiện bằng pool riêng, queue riêng, process riêng hoặc quota riêng. Đổi lại, chia pool quá nhỏ có thể làm capacity bị phân mảnh và không tận dụng được phần rảnh.

### 15.6. Timeout, deadline và cancellation

Timeout giới hạn thời gian một thao tác chờ; deadline giới hạn tổng thời gian từ đầu đến cuối của request. Khi request hết deadline, cần truyền cancellation xuống các thao tác con nếu có thể để giải phóng CPU, connection và buffer.

Một timeout ở caller không bảo đảm công việc phía dưới đã dừng. Nếu không hủy hoặc xác nhận hoàn tất, worker vẫn có thể giữ tài nguyên và tạo tác dụng phụ sau khi caller đã bỏ cuộc.

### 15.7. Retry budget

Retry có thể khuếch đại tải khi dependency đang yếu. Đặt giới hạn tổng retry theo request, tenant hoặc service; dùng backoff và jitter; không retry vượt deadline. Với thao tác không idempotent, cần xác định trạng thái trước khi thử lại để tránh tác dụng phụ trùng lặp.

## 16. Theo dõi và cảnh báo ngân sách

Budget cần được đối chiếu với usage theo thời gian. Một snapshot hiện tại không cho biết hệ thống có đang tăng dần tới giới hạn hay đã trải qua các đợt burst.

### 16.1. Chỉ số cần theo dõi

| Resource | Chỉ số gợi ý |
|---|---|
| CPU | Usage, throttled time, run queue, ready/steal time, CPU time theo component |
| Memory | RSS/working set, allocation, peak, page fault, swap, OOM event |
| Storage | Free bytes, inode/file count, IOPS, queue, latency, write rate |
| Network | Throughput, packet rate, drops, retransmission, open sockets |
| Process/thread | Process count, active thread, thread creation/exit, handle count |
| Connection | Pool active/idle, waiters, timeout, connection creation rate |
| Queue | Depth, bytes, oldest age, enqueue/dequeue rate, rejected item |
| Cache | Bytes, entries, hit/miss, eviction, item size |
| Logging/telemetry | Queue depth, dropped records, export latency, cardinality, disk use |

### 16.2. Đo theo component và theo tổng thể

Đo tổng process giúp phát hiện giới hạn toàn cục nhưng không chỉ ra consumer nào gây tăng. Đo theo component giúp attribution, nhưng phải tính shared allocation và resource không thể gán chính xác. Có thể kết hợp số đo trực tiếp, tracing, pool metrics và ước lượng theo request.

### 16.3. Cảnh báo trước khi chạm hard limit

Cảnh báo nên dựa trên ngưỡng và xu hướng: usage vượt soft threshold, tốc độ tăng bất thường, headroom giảm nhanh hoặc queue age tăng. Với resource có thể cạn đột ngột như file descriptor, cần cảnh báo theo số còn lại và tỷ lệ tiêu thụ.

### 16.4. Alert cần gắn với hành động

Một cảnh báo tốt nêu resource, scope, mức hiện tại, giới hạn, xu hướng và owner. Runbook cần chỉ rõ có thể giảm background work, scale out, từ chối tải, dọn file tạm hoặc tăng capacity theo quy trình nào.

### 16.5. Tránh tạo thêm tải từ monitoring

Polling quá thường xuyên, label cardinality cao hoặc diagnostic dump liên tục có thể làm tăng chính resource đang thiếu. Cần giới hạn tần suất, kích thước và sampling của hệ thống giám sát.

## 17. Ngân sách ở các tầng triển khai

Giới hạn tài nguyên có thể được đặt ở nhiều tầng. Cấu hình ứng dụng phải khớp với giới hạn thực tế mà các tầng bên ngoài áp dụng.

### 17.1. Hệ điều hành

Hệ điều hành có thể giới hạn số process, thread, file descriptor, memory mapping, socket, signal hoặc tài nguyên kernel khác. Một số giới hạn áp dụng theo process, user, nhóm process hoặc toàn máy. Cần đọc giới hạn hiệu lực trong môi trường chạy, không chỉ giá trị mặc định của máy phát triển.

### 17.2. Container và nhóm tài nguyên

Container thường dùng cơ chế của kernel để giới hạn CPU, memory, process count và I/O. Trên Linux, cgroups là một ví dụ về cơ chế nhóm và đo lường tài nguyên; các hệ điều hành khác có cơ chế tương đương. Container limit có thể thấp hơn capacity của host và có thể gây throttling hoặc OOM dù máy vật lý vẫn còn tài nguyên.

### 17.3. VM và hypervisor

Guest chỉ nhìn thấy CPU, RAM và thiết bị ảo được cấp. Hypervisor có thể overcommit, đặt reservation, limit hoặc share. Vì vậy, capacity mà guest nhìn thấy không nhất thiết luôn sẵn sàng nếu host đang contention hoặc reclaim tài nguyên.

### 17.4. Orchestrator và scheduler

Orchestrator có thể dùng resource request để lập lịch và resource limit để giới hạn container hoặc workload. Request thường ảnh hưởng placement/capacity planning; limit thường ảnh hưởng mức sử dụng tối đa. Cần hiểu semantics cụ thể của nền tảng, đặc biệt với CPU throttling, memory limit và eviction.

### 17.5. Dependency bên ngoài

Database, message broker, API bên thứ ba và object storage có quota riêng. Tăng số replica của ứng dụng có thể làm tổng connection hoặc request rate vượt quota của dependency. Budget phải tính tổng trên toàn bộ replica và các client khác.

### 17.6. Nguyên tắc giới hạn hiệu lực

Với mỗi resource, hãy xác định tất cả các giới hạn trên đường đi. Mức khả dụng thực tế thường bị chi phối bởi giới hạn chặt nhất, nhưng một số nền tảng có quota theo thời gian, burst hoặc nhóm tài nguyên nên cần hiểu cách chúng tương tác.

## 18. Tình huống thực tế: service cạn tài nguyên khi dependency chậm

Một API service có nhiều replica. Mỗi replica nhận request, gọi database, ghi log và phát metrics. Khi database chậm, request giữ connection lâu hơn; worker và queue tăng; logger bất đồng bộ cũng tích lũy record vì sink chậm. CPU trung bình không quá cao nhưng memory và số connection tăng liên tục.

### 18.1. Xác định chuỗi tiêu thụ tài nguyên

1. Database latency tăng làm connection được giữ lâu hơn.
2. Request đang chờ giữ worker slot, buffer và request state.
3. Queue tăng vì producer nhận request nhanh hơn consumer hoàn tất.
4. Retry làm tăng thêm request lên database.
5. Logger tích lũy record trong queue và chiếm memory.
6. Khi memory hoặc connection limit bị chạm, request mới thất bại và recovery cũng khó chạy.

### 18.2. Thiết lập budget

- Giới hạn request in-flight và queue depth cho từng replica.
- Đặt connection pool theo tổng số replica và capacity của database.
- Truyền deadline/cancellation để request hết hạn giải phóng connection.
- Đặt retry budget, backoff và circuit breaker cho database.
- Giới hạn queue log theo byte, sampling log lặp và giữ audit bắt buộc.
- Giữ memory headroom cho request đang hoàn tất và shutdown.
- Tách background job khỏi pool request chính bằng bulkhead.

### 18.3. Phản ứng khi quá tải

Khi queue hoặc connection pool vượt soft threshold, hệ thống giảm tốc producer và trì hoãn batch job. Khi chạm hard threshold, admission control từ chối request ưu tiên thấp. Retry dừng khi hết budget hoặc deadline. Nếu database phục hồi, hệ thống tăng tải dần để tránh thundering herd.

### 18.4. Kết quả mong muốn

Hệ thống có thể từ chối một phần tải nhưng giữ được chức năng cốt lõi, không để queue tăng vô hạn và không làm logger hoặc retry chiếm hết tài nguyên. Budget giúp chuyển một sự cố dependency thành tình trạng quá tải có kiểm soát.

## 19. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| Chỉ cần giới hạn CPU và RAM. | Handle, thread, connection, queue, storage và network cũng có thể cạn. |
| Limit của ứng dụng là limit thực tế. | OS, container, VM hoặc dependency bên ngoài có thể áp dụng limit chặt hơn. |
| Queue càng lớn càng chịu tải tốt. | Queue lớn có thể giữ memory lâu và làm latency tăng; cần bound và backpressure. |
| Cache là memory có thể dùng tùy ý. | Cache cần byte limit, eviction và chính sách khi memory pressure tăng. |
| Logger và telemetry không ảnh hưởng request. | Chúng dùng CPU, memory, disk và network; queue telemetry có thể làm sự cố nặng hơn. |
| Tăng thread luôn tăng throughput. | Thread thêm có thể tăng stack, scheduling và contention. |
| Retry giúp dependency phục hồi nhanh hơn. | Retry không giới hạn có thể khuếch đại tải và tạo thundering herd. |
| Tăng replica không ảnh hưởng database. | Tổng connection và request rate thường tăng theo số replica. |
| Soft limit và hard limit giống nhau. | Soft threshold cảnh báo hoặc cho phép vượt tạm thời; hard limit là trần cưỡng chế. |
| Có thể dùng hết headroom trong vận hành bình thường. | Headroom dành cho burst, biến động và recovery. |
| OOM chỉ ảnh hưởng thành phần gây lỗi. | OOM killer hoặc host pressure có thể ảnh hưởng process khác tùy phạm vi và chính sách. |
| Timeout ở caller nghĩa là tài nguyên đã được giải phóng. | Công việc phía dưới có thể vẫn chạy nếu cancellation không được truyền xuống. |

## 20. Checklist định ngân sách tài nguyên

Trước khi đưa chương trình vào vận hành hoặc tăng tải, hãy hỏi:

1. Đã liệt kê CPU, memory, storage, network và tài nguyên dạng đếm chưa?
2. Đã tính runtime, OS, agent và các thành phần phụ trợ chưa?
3. Capacity thực tế ở host, VM, container và dependency là bao nhiêu?
4. Đã phân biệt allocation, usage, limit, quota và reservation chưa?
5. Mỗi resource có owner chịu trách nhiệm không?
6. Có budget theo component và tổng budget theo service không?
7. CPU concurrency và worker pool có giới hạn không?
8. Memory budget có tính heap, stack, native memory, buffer và cache không?
9. Cache có byte limit, TTL và eviction policy không?
10. Storage budget có tính log, file tạm, inode, snapshot và retention không?
11. Network budget có tính connection pool trên tất cả replica không?
12. Process, thread, file descriptor, socket và handle có giới hạn không?
13. Queue có giới hạn số phần tử, tổng byte và tuổi message không?
14. Logger, metrics, tracing và diagnostics có budget riêng không?
15. Có headroom cho burst, cleanup, shutdown và recovery không?
16. Hard/soft limit, quota, throttle và admission control có semantics rõ không?
17. Có backpressure, load shedding, bulkhead và graceful degradation không?
18. Có timeout, cancellation và retry budget không?
19. Metrics và alert có thể phát hiện xu hướng cạn tài nguyên trước hard limit không?
20. Có kiểm thử resource exhaustion và runbook cho từng tình huống không?

## 21. Bài tập vận dụng

### Bài 1 — Phân biệt capacity và budget

Một máy có 16 GiB RAM và một service được đặt memory limit 8 GiB. Hãy giải thích vì sao 8 GiB không đồng nghĩa service luôn có đủ 8 GiB và các thành phần nào cần nằm trong budget.

### Bài 2 — Tính tổng connection

Một service có 6 replica, mỗi replica dùng pool tối đa 24 connection. Database còn phải phục vụ 20 connection cho admin và 30 connection từ các client khác. Hãy tính tổng connection tối đa và đề xuất cách đặt pool nếu database chỉ chịu được 160 connection.

### Bài 3 — Queue và backpressure

Producer gửi 300 message mỗi giây, consumer xử lý 240 message mỗi giây. Hãy giải thích queue sẽ thay đổi thế nào theo thời gian và đề xuất giới hạn cùng chính sách backpressure.

### Bài 4 — Memory budget

Mỗi request đang hoạt động giữ trung bình 2 MiB buffer và service cho phép 400 request đồng thời. Hãy ước lượng memory cho buffer, sau đó liệt kê những khoản cần cộng thêm trước khi đặt process memory limit.

### Bài 5 — Logger gây áp lực memory

Một log sink chậm khiến queue log tăng liên tục. Hãy so sánh blocking, dropping có chọn lọc, sampling và spool giới hạn; xác định loại log nào cần được bảo toàn.

### Bài 6 — Soft limit và hard limit

Một process có file descriptor hard limit là 4.000 và soft limit là 3.000. Hãy giải thích cách dùng soft threshold để cảnh báo, cùng những tài nguyên khác có thể làm process thất bại trước khi chạm hard limit.

### Bài 7 — Retry làm khuếch đại tải

Một dependency bắt đầu timeout và client tự retry ba lần cho mọi request. Hãy mô tả cách retry làm tăng tải, rồi thiết kế retry budget, backoff, jitter và deadline phù hợp.

### Bài 8 — Chia ngân sách cho thành phần phụ trợ

Một service cần request worker, cache, logger, metrics và backup. Hãy lập bảng chia CPU, memory, storage, network và headroom; nêu thành phần nào có thể giảm tải trước khi request chính bị ảnh hưởng.

## 22. Kết luận

Định ngân sách tài nguyên là cách biến capacity hữu hạn thành các giới hạn, phần dự phòng và chính sách sử dụng có thể quản lý. Ngân sách cần bao quát CPU, memory, storage, network, process, thread, handle, connection, queue và cả những thành phần phụ trợ như logger, telemetry, cache, backup và retry.

Một budget tốt có phạm vi và owner rõ ràng, dựa trên số liệu tải thực tế, tính cả giới hạn của OS/container/VM và dependency bên ngoài, đồng thời quy định hành vi khi gần cạn hoặc đã cạn. Headroom, bounded queue, backpressure, admission control, load shedding, bulkhead và graceful degradation giúp bảo vệ chức năng thiết yếu khi tải biến động hoặc dependency gặp sự cố. Theo dõi usage so với budget và kiểm thử resource exhaustion là phần không thể thiếu để ngân sách tiếp tục phù hợp khi chương trình phát triển.
