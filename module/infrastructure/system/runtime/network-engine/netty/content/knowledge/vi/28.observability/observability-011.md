# Kết hợp chỉ số JVM, tiến trình và TCP của hệ điều hành

> **Chương:** Quan sát hệ thống  
> **Học phần:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Phạm vi:** Xây dựng client/server mạng bất đồng bộ bằng Netty; sử dụng EventLoop, Channel, pipeline, codec, ByteBuf, backpressure và TLS. Bài học tập trung kết hợp dữ liệu quan sát từ Netty/JVM, tiến trình, container và ngăn xếp TCP của hệ điều hành để điều tra sự cố trên đường đi của request.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt các metric của **ứng dụng Netty**, **JVM**, **tiến trình**, **cgroup/container** và **TCP/kernel**, đồng thời biết phạm vi quan sát của từng loại.
2. Giải thích vì sao độ trễ request tăng nhưng **CPU JVM hoặc heap vẫn bình thường**, hoặc vì sao RSS tăng dù heap không tăng.
3. Thu thập và ghép các tín hiệu như **EventLoop lag, GC pause, CPU throttling, file descriptor, Send-Q/Recv-Q, RTT, retransmission và TCP reset** theo cùng khoảng thời gian.
4. Xây dựng một quy trình chẩn đoán có bằng chứng, tránh quy kết nhầm mọi timeout cho mạng hoặc mọi tăng bộ nhớ cho GC.
5. Thiết kế dashboard, cảnh báo và bài kiểm thử quan sát phù hợp với kiến trúc Netty triển khai qua nhiều instance và container.

## 1. Vì sao phải quan sát xuyên nhiều lớp?

Giả sử một Netty server có độ trễ p99 tăng từ 50 ms lên 900 ms trong 10 phút. Dashboard JVM cho thấy heap vẫn ổn định, không có đợt GC dài. Nếu chỉ theo dõi JVM, rất khó trả lời liệu hệ thống đang gặp:

- **EventLoop bị chặn** bởi đoạn mã blocking hoặc tác vụ CPU kéo dài;
- **container bị giới hạn CPU**, tiến trình không được scheduler cấp đủ thời gian chạy;
- **ByteBuf/direct memory hoặc hàng đợi gửi** tăng, tạo áp lực bộ nhớ ngoài heap;
- **socket Send-Q** tăng vì peer đọc chậm hoặc đường truyền nghẽn;
- **TCP retransmission/RTT** tăng do mạng hoặc endpoint phía bên kia;
- **accept backlog/file descriptor** cạn khiến kết nối mới chậm hoặc thất bại.

Một request đi qua nhiều hàng đợi và tài nguyên:

~~~mermaid
flowchart LR
    C[Client] --> K[TCP và network stack]
    K --> S[Socket / Channel Netty]
    S --> E[EventLoop / Pipeline]
    E --> B[Ứng dụng / DB / dịch vụ ngoài]
    B --> E2[Write queue Netty]
    E2 --> K2[TCP send buffer]
    K2 --> C
    J[JVM: Heap, GC, Direct memory, Threads] -.-> E
    P[Tiến trình: CPU, RSS, FD] -.-> S
    G[Cgroup / Scheduler / Kernel] -.-> K
~~~

**Một tín hiệu là một mảnh bằng chứng, không phải kết luận nguyên nhân.** Cách điều tra hiệu quả là tạo timeline chung cho từng lớp và kiểm tra tín hiệu nào tăng **trước**, tín hiệu nào tăng **sau** sự cố. Độ trễ ứng dụng và metric TCP cần được đọc cùng với tình trạng EventLoop, CPU và các phụ thuộc downstream.

## 2. Xác định phạm vi và danh tính của metric trước khi so sánh

Hệ thống quan sát cần trả lời metric thuộc tài nguyên nào. Các khái niệm sau không hoán đổi cho nhau:

| Phạm vi | Đơn vị quan sát | Ví dụ | Giới hạn khi diễn giải |
| --- | --- | --- | --- |
| Ứng dụng/Netty | Service, instance, EventLoop, listener, route | EventLoop lag, active channels, pending writes | Phụ thuộc instrumentation của ứng dụng |
| JVM | Một JVM/PID | Heap, GC pause, thread count, buffer pools | Không mô tả hết native memory và TCP |
| Tiến trình | PID trên host/namespace | CPU time, RSS, threads, open FDs | Không đồng nhất với cả host hoặc container |
| Container/cgroup | Một nhóm tiến trình | CPU quota, throttling, memory.current, OOM events | Có thể chứa nhiều PID; khác host total |
| TCP/socket | Socket hoặc ngăn xếp TCP trong network namespace | RTT, retrans, socket state, Send-Q/Recv-Q | Counter hệ điều hành có thể gộp nhiều tiến trình |
| Máy chủ/NIC | Host, giao diện mạng | CPU steal, network drops, bandwidth | Nhiều workload cùng chia sẻ |

Ví dụ một pod chứa JVM và sidecar. Metric TCP toàn node có thể tăng vì sidecar hoặc workload khác, trong khi **jvm_gc_pause** chỉ mô tả JVM của Netty. Hai metric tăng cùng lúc không đủ chứng minh quan hệ nhân quả nếu chưa kiểm tra host, network namespace, cgroup và hướng kết nối.

Đối với số liệu Prometheus, nên chuẩn hóa tập nhãn với cardinality hữu hạn, chẳng hạn **service, environment, cluster, namespace, pod, node, instance, listener, protocol**. Khi cần ghép với metric cấp host, lưu một phép ánh xạ từ **pod/container → node, PID, cgroup, network namespace** tại thời điểm xảy ra sự cố. Mapping phải tính đến pod thay thế, PID tái sử dụng và autoscaling.

**Không đặt Channel ID, remote IP:port, request ID hoặc user ID làm nhãn metric theo từng chuỗi thời gian.** Những giá trị này có cardinality rất lớn; chuyển chúng sang log/tracing có sampling và giữ metric ở mức tổng hợp.

## 3. Các metric của Netty gắn với triệu chứng mạng

Netty không tự cung cấp một dashboard đầy đủ cho ứng dụng; cần bọc instrumentation quanh lifecycle Channel, handler, EventLoop, connect/read/write và allocator.

| Tín hiệu Netty | Đo gì | Khi tăng/giảm cần xem thêm |
| --- | --- | --- |
| Request rate theo route/status | Mức tải và tỷ lệ lỗi ứng dụng | So sánh p95/p99, saturation và lỗi upstream |
| Request duration histogram | Độ trễ end-to-end tại ranh giới đã xác định | Tách thời gian waiting/downstream/write |
| EventLoop lag | Tác vụ được hẹn chạy trên EventLoop bị thực thi muộn bao nhiêu | CPU quota, GC pause, blocking handler |
| Active Channels | Số Channel đang active | TCP ESTABLISHED, FD, reconnect rate |
| Connect/close rate, lý do lỗi | Tần suất tạo/ngắt kết nối | TCP resets, timeout, TLS handshake errors |
| channel.isWritable() / write-buffer occupancy | Tín hiệu backpressure của outbound buffer Netty | TCP Send-Q, peer nhận chậm, network throughput |
| Inbound/outbound byte rate | Lưu lượng thực sự qua pipeline | NIC bytes và TCP retransmissions |
| Pending task count / queue length có kiểm soát | Công việc chưa được EventLoop hoặc executor xử lý | CPU saturation, blocked handlers |
| TLS handshake duration/failures | Chi phí và lỗi TLS nếu TLS kết thúc tại Netty | CPU, chứng chỉ, overload, handshake timeout |
| ByteBuf allocator usedDirectMemory/usedHeapMemory | Bộ nhớ mà allocator Netty đang quản lý/ước lượng | RSS, GC, buffer pool, leak detection |

Các định nghĩa đo rất quan trọng:

- **EventLoop lag** là độ trễ giữa thời điểm một công việc được hẹn chạy và thời điểm nó thực sự bắt đầu. Đây là tín hiệu scheduling, **không** phải trực tiếp độ trễ mạng hoặc thời gian GC.
- **Request duration** cần có điểm bắt đầu/kết thúc nhất quán: nhận request, đọc hết body, bắt đầu nghiệp vụ, tạo response hay flush xong? Nếu so sánh hai dashboard với ranh giới khác nhau, kết luận dễ sai.
- **writeAndFlush() thành công** biểu thị Netty đã hoàn tất thao tác ghi theo hợp đồng tương ứng, **không có nghĩa peer đã xử lý hoặc nhận toàn bộ thông điệp ở tầng ứng dụng**.
- **Channel.isWritable()** chịu ảnh hưởng bởi write-buffer watermarks và các điều kiện writability liên quan; nó không tương đương trực tiếp với việc TCP peer đang sẵn sàng đọc.
- Không giả định **active Channels = TCP ESTABLISHED sockets** trong mọi thời điểm: Channel đang accept, half-close, HTTP/2 multiplexing, proxy connections, UDP Channel, thời điểm đọc metric và namespace đều làm hai số khác nhau.

Nếu server dùng HTTP/2, một TCP Channel có thể có **nhiều stream/request đồng thời**. Vì vậy cần đo cả active Channel lẫn active HTTP/2 streams và concurrency ở tầng ứng dụng.

### 3.1. Đo EventLoop lag bằng tác vụ nhẹ

Ví dụ Java với Netty 4.x dùng một phép đo định kỳ cho **mỗi EventLoop**, callback ghi metric phải cực nhẹ, không I/O chặn và không cấp phát vô hạn:

~~~java
import io.netty.channel.EventLoop;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.LongConsumer;

final class EventLoopLagProbe implements Runnable {
    private static final long PERIOD_NANOS =
            TimeUnit.MILLISECONDS.toNanos(250);

    private final EventLoop loop;
    private final LongConsumer recordLagNanos;
    private final AtomicBoolean stopped = new AtomicBoolean(false);
    private long expectedNanos;

    EventLoopLagProbe(EventLoop loop, LongConsumer recordLagNanos) {
        this.loop = loop;
        this.recordLagNanos = recordLagNanos;
    }

    // Gọi một lần cho mỗi EventLoop khi service khởi động.
    void start() {
        loop.execute(() -> {
            expectedNanos = System.nanoTime() + PERIOD_NANOS;
            loop.schedule(this, PERIOD_NANOS, TimeUnit.NANOSECONDS);
        });
    }

    @Override
    public void run() {
        if (stopped.get()) return;
        long now = System.nanoTime();
        long lag = Math.max(0L, now - expectedNanos);

        // Ví dụ: ghi vào histogram non-blocking, đổi nano -> giây khi export.
        recordLagNanos.accept(lag);

        expectedNanos = System.nanoTime() + PERIOD_NANOS;
        if (!stopped.get()) {
            loop.schedule(this, PERIOD_NANOS, TimeUnit.NANOSECONDS);
        }
    }

    void stop() {
        stopped.set(true);
    }
}
~~~

Cần quản lý lifecycle probe khi EventLoopGroup shutdown; nếu callback ghi metric ném exception, cần bảo vệ và ghi nhận lỗi instrumentation để tránh probe ngừng âm thầm. Đo lag theo histogram p95/p99 từng instance/worker pool; có thể gắn slot EventLoop **hữu hạn, ổn định trong vòng đời instance**, tránh nhãn theo thread ID tăng liên tục qua restart. Chu kỳ quá dày gây overhead, quá thưa bỏ qua spike; hãy kiểm tra độ nhạy so với SLO thực tế.

### 3.2. ByteBuf, allocator và backpressure

Netty thường dùng **pooled direct ByteBuf** để giảm sao chép và cấp phát. Nếu bộ nhớ tiến trình tăng, theo dõi:

- **PooledByteBufAllocatorMetric.usedDirectMemory()** và **usedHeapMemory()** của chính allocator được ứng dụng sử dụng; một số triển khai/đường đi có thể không cung cấp giá trị đầy đủ.
- Số arena, cache, active allocations/deallocations nếu phiên bản Netty cho phép instrument; kiểm tra sự thay đổi dưới tải ổn định.
- Inbound aggregation, queue outbound, số message pending, số Channel active và tỷ lệ channelUnregistered/close.
- JVM direct buffer pool, heap và RSS để phát hiện chênh lệch giữa các lớp.

Ví dụ thu số liệu allocator:

~~~java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
PooledByteBufAllocatorMetric metric = allocator.metric();

long pooledDirectBytes = metric.usedDirectMemory();
long pooledHeapBytes = metric.usedHeapMemory();
// Chỉ phản ánh allocator đã đo; không phải tổng native memory của JVM.
~~~

Nếu ứng dụng tạo nhiều allocator hoặc dùng unpooled/third-party direct memory, lấy metric của đúng allocator thực tế. **RSS không được tính bằng heap + usedDirectMemory**, vì tiến trình còn có metaspace, code cache, thread stacks, thư viện native, memory mapping, allocator fragmentation và bộ nhớ khác.

Đối với leak, có thể bật **ResourceLeakDetector** ở môi trường kiểm thử hoặc lấy mẫu có kiểm soát; chế độ theo dõi rất chi tiết gây overhead khi bật rộng rãi trong production. Lỗi retain/release của ByteBuf có thể khiến direct memory tăng mà GC heap vẫn bình thường. Ngược lại, direct-memory pool giữ cache sau đợt tải lớn **chưa chắc** là leak: phải so sánh lượng cấp phát sống, mức ổn định sau khi giảm tải và dấu vết ownership.

## 4. Các chỉ số JVM cần ghép với tiến trình

### 4.1. Heap, GC và threads

Những metric JVM nên có:

| Nhóm | Metric | Cách dùng |
| --- | --- | --- |
| Heap | Used/committed/max theo pool, sau GC | Phân biệt áp lực đối tượng sống và việc JVM giữ heap đã commit |
| GC | Pause count, pause duration histogram, allocation rate | Kiểm tra pause xảy ra cùng thời điểm p99 spike |
| Threads | Live/daemon/peak, thread states | Phát hiện tăng luồng do blocking executors, deadlock hoặc cấu hình sai |
| JIT/metaspace | Class loading, metaspace, code cache | Điều tra native/non-heap growth |
| Direct/NIO | BufferPoolMXBean direct/mapped count, capacity, memory used | Bổ trợ dữ liệu direct buffer; không bao phủ mọi native allocation |
| Safepoint | Thời gian/độ trễ safepoint (nếu có thu thập) | Phân biệt pause ngoài GC với GC |

**Used heap, committed heap và RSS là ba đại lượng khác nhau**:

- **Used heap:** dung lượng heap chứa đối tượng theo phép đo của JVM tại thời điểm lấy mẫu.
- **Committed heap:** vùng heap JVM đã cam kết có thể sử dụng; không phải toàn bộ đã chứa đối tượng.
- **RSS (Resident Set Size):** số trang bộ nhớ vật lý đang resident cho tiến trình, gồm heap và nhiều vùng khác, đồng thời có thể chứa shared pages.

Ví dụ: RSS tăng thêm 1 GiB, heap sau GC gần như không đổi, allocator pooled direct tăng 850 MiB. Giả thuyết ưu tiên là direct buffer/cache hoặc áp lực outbound; cần kiểm tra channel count và lifetime ByteBuf. Không nên tự kết luận JVM memory leak hay tăng heap chỉ từ RSS.

### 4.2. Kiểm tra GC có phải nguồn tạo độ trễ hay không

Để chứng minh GC liên quan spike, nên so sánh:

1. **Pause timestamps** với khoảng request latency tăng.
2. **Duration và frequency** của pause, không chỉ heap used.
3. **EventLoop lag** quanh cùng thời điểm.
4. CPU của process/cgroup và work queue khi ứng dụng hoạt động trở lại.

Nếu p99 tăng 800 ms còn GC pause p99 chỉ 8 ms, nguyên nhân chính có thể nằm ở EventLoop blocking, queueing, network hoặc downstream. Ngược lại, một stop-the-world pause dài có thể làm nhiều EventLoop trễ đồng thời và dẫn đến timeout TCP/ứng dụng sau đó.

Khi cần điều tra sâu, dùng Java Flight Recorder (JFR), GC log hoặc thread dump có kiểm soát. Các công cụ này bổ trợ metric nhưng có chi phí vận hành; thu thập theo chính sách riêng của hệ thống.

## 5. Metric tiến trình và container: lớp dễ bị nhầm với JVM

Trên Linux, quan sát **cùng PID** chạy Netty:

| Tín hiệu | Ý nghĩa | Ví dụ nguyên nhân |
| --- | --- | --- |
| process CPU time / CPU usage | CPU thực tế tiến trình dùng | EventLoop quay nóng, codec, TLS, GC |
| CPU per-thread | Thread nào đang tiêu thụ CPU | EventLoop, GC worker, thread pool blocking |
| RSS, virtual size | Bộ nhớ resident và địa chỉ ảo của PID | Heap, native memory, memory mapping |
| Open file descriptors | Socket, file, eventfd và nhiều loại FD khác | Kết nối tăng, leak FD, giới hạn nofile |
| Threads / context switches | Hoạt động luồng và chuyển ngữ cảnh | Pool quá lớn, scheduler contention |
| Major/minor page faults | Lỗi trang; major có thể liên quan I/O | Áp lực bộ nhớ, memory mapping |
| I/O bytes/ops | Lượng I/O ở tiến trình | Log quá lớn, disk bottleneck |

Ở môi trường container, cần bổ sung **cgroup** vì JVM có thể bị throttle dù host còn CPU rảnh:

- **cpu.max** (cgroup v2): cấu hình quota/period; so sánh với số core được cấp.
- **cpu.stat:** thời gian CPU và thống kê throttling như **nr_throttled, throttled_usec** khi khả dụng.
- **memory.current, memory.max:** mức dùng và giới hạn bộ nhớ tính theo cgroup.
- **memory.events:** sự kiện như high, max, oom, oom_kill; diễn giải trong đúng phạm vi cgroup.
- **cpu.pressure, memory.pressure** khi hệ thống hỗ trợ PSI: phần thời gian workload bị trì hoãn do thiếu tài nguyên.
- **pids.current, pids.max:** giới hạn số task/process/thread trong cgroup.

Có thể xảy ra kịch bản host CPU chỉ 35% nhưng một container chỉ có quota tương đương một core đã bị throttle. Khi đó EventLoop có thể lag, p99 tăng, trong khi đồ thị CPU toàn host trông bình thường.

**Tránh so sánh sai mẫu số:** CPU process đo bằng core-seconds, CPU host đo theo toàn bộ core, CPU container có quota, còn %CPU do công cụ hiển thị có thể vượt 100% khi dùng nhiều core. Cần chú thích số core hoặc quota tương ứng.

Các counter/thông số cgroup v1 và v2 khác tên và ý nghĩa. Trước khi áp dụng dashboard, xác nhận phiên bản cgroup, cấu hình exporter và khả năng truy cập từ container.

## 6. Các chỉ số TCP của Linux: từ socket đến hệ điều hành

### 6.1. Các tín hiệu quan trọng

| Nhóm | Metric/công cụ | Cách diễn giải đúng |
| --- | --- | --- |
| Socket states | ESTABLISHED, SYN-RECV, TIME-WAIT, CLOSE-WAIT qua ss | Đếm lifecycle; TIME-WAIT cao có thể là đặc tính tải ngắn hạn, không tự chứng minh lỗi |
| Listen queue | Recv-Q/Send-Q của socket LISTEN trên Linux | Nhìn tải hàng đợi accept và backlog; cách hiển thị phụ thuộc kernel/tool |
| Established socket queue | Send-Q/Recv-Q từ ss -tin | Send-Q: byte chưa được TCP xác nhận hoàn tất (có thể gồm byte chưa gửi hoặc chưa được ACK); Recv-Q: byte chờ ứng dụng đọc; xem cùng RTT, peer và tốc độ xử lý |
| RTT/RTO/cwnd | Thông tin TCP_INFO/ss -ti | RTT tăng hoặc cửa sổ nghẽn thay đổi là dấu hiệu cần điều tra đường truyền |
| Retransmissions | TCP retransmission counters, per-socket nếu có | Có gửi lại segment; chưa khẳng định chắc chắn lỗi ở NIC nào |
| Resets | TCP RST counters hoặc capture có kiểm soát | Peer, load balancer, proxy hoặc ứng dụng đóng kết nối bất thường |
| ListenOverflows/ListenDrops | Bộ đếm TCP mở rộng của kernel | Backlog/khả năng accept có thể bị quá tải; cần ghép request rate |
| Network drops/errors | NIC, veth, driver, kernel counters | Gợi ý mất packet ở một lớp; không đồng nghĩa toàn bộ retrans do lớp đó |
| Conntrack/ephemeral ports | Đếm conntrack, lỗi connect/bind | NAT table hoặc cạn local port có thể làm connect thất bại |

**Send-Q cao** trên socket established có thể đi kèm peer đọc chậm, hạn chế TCP congestion window hoặc đường truyền gặp vấn đề. **Recv-Q cao** có thể cho thấy ứng dụng tiêu thụ dữ liệu chậm hoặc EventLoop/consumer phía nhận bị nghẽn. Đây là các giả thuyết cần kiểm tra với trace và rate của chính socket.

**Số TCP retransmission toàn host tăng** không tự chứng minh lỗi mạng của riêng Netty. Bộ đếm đó gộp nhiều kết nối; cần phân biệt cùng node, network namespace, interface và lưu lượng các workload khác. Một tỉ lệ ước lượng **retransmitted segments / outgoing segments** hữu ích để so xu hướng, nhưng không phải xác suất mất gói chính xác vì semantics counter, retransmission và sampling có khác biệt.

### 6.2. Không đồng nhất TCP, TLS và request

Một TCP socket có thể sống lâu và phục vụ nhiều HTTP/1.1 request theo thứ tự, nhiều HTTP/2 streams đồng thời hoặc nhiều message trong protocol tự định nghĩa. Nếu TLS đi qua **SslHandler**, lỗi bắt tay TLS có thể xảy ra trước khi request ứng dụng xuất hiện. Nếu TLS kết thúc tại reverse proxy, phía Netty chỉ thấy kết nối từ proxy.

Do đó:

- **connect timeout:** điều tra SYN, backlog, TCP connect latency, DNS, routing và firewall.
- **TLS handshake timeout:** xem kết quả TCP connect, TLS version, cipher, cert, CPU và handshake queue.
- **read/response timeout:** xem request đã gửi hết chưa, EventLoop, queue ứng dụng, downstream, TCP RTT/retrans.
- **write timeout/backpressure:** xem write buffer Netty, Send-Q, peer Recv-Q nếu có, đường truyền và traffic shaping.

Các lỗi timeout không có cùng ý nghĩa. Tên metric nên nói rõ giai đoạn: **tcp_connect**, **tls_handshake**, **request_headers**, **request_body**, **business_processing**, **write_response**.

## 7. Thu thập số liệu thực tế trên Linux

Các lệnh dưới đây mang tính **quan sát, không làm thay đổi cấu hình**. Thực hiện trong host/container/net namespace được ủy quyền, chọn PID thực tế và lưu lại thời điểm đo. Một số lệnh cần quyền truy cập phù hợp.

~~~bash
# Một JVM Netty: CPU, RSS (KiB), số thread và trạng thái tiến trình.
ps -p "$PID" -o pid,%cpu,%mem,rss,nlwp,etime,stat

# Đếm FD thuộc PID. Không đồng nghĩa đếm TCP connections.
ls "/proc/$PID/fd" | wc -l

# Trạng thái TCP tổng quan trong network namespace hiện tại.
ss -s

# Socket TCP established: queue + các chỉ số mở rộng theo socket.
ss -tin state established

# Socket đang LISTEN: backlog/accept queue.
ss -lnt

# Bộ đếm TCP/kernel network trong namespace hiện tại.
nstat -az

# Cgroup v2 nếu được mount ở đây; đường dẫn có thể khác.
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

Để kiểm tra JVM khi được phép attach:

~~~bash
jcmd "$PID" GC.heap_info
# Native Memory Tracking chỉ có dữ liệu hữu ích nếu JVM đã bật NMT.
jcmd "$PID" VM.native_memory summary
~~~

**Cảnh báo diễn giải:** lệnh **ss** trong container có thể chỉ thấy network namespace của container; **nstat** thường chứa bộ đếm TCP cấp namespace và **không tự lọc theo PID**. Lệnh **ps**, **jcmd** và đường dẫn **/proc** cũng phụ thuộc PID namespace và quyền attach. Khi node chạy nhiều pod, nên sử dụng metric theo đúng node và namespace thay vì lấy counter host rồi gắn cho một JVM.

Một số counter không sẵn có trên mọi bản kernel, và thời điểm lấy mẫu hiển thị từ các lệnh không hoàn toàn nguyên tử. Chụp nhiều mẫu với timestamp giúp kiểm tra **xu hướng**, tránh đo một lần rồi suy luận nguyên nhân.

## 8. Biến số thô thành chuỗi thời gian dùng được

### 8.1. Phân biệt gauge, counter và histogram

| Loại | Ví dụ | Cách dùng |
| --- | --- | --- |
| Gauge | JVM heap used, process RSS, active channels, TCP Send-Q | Đọc giá trị và xu hướng trực tiếp |
| Counter đơn điệu | Bytes sent, TCP retrans segments, request total, GC pause count | Tính tốc độ theo thời gian; lưu ý reset |
| Histogram | Request duration, EventLoop lag, GC pause duration | Tính phân vị theo bucket trong cửa sổ quan sát |

Với counter tăng dần, tốc độ ước lượng trong cửa sổ là:

\[
\text{rate} \approx \frac{\Delta \text{counter}}{\Delta t}
\]

Counter có thể **reset** sau JVM/container/node restart; công cụ như PromQL **rate()** có xử lý reset trong điều kiện phù hợp, nhưng không được trừ thô hai giá trị từ hai tiến trình khác nhau. Với counter TCP cấp host, reboot và thay đổi namespace cũng ảnh hưởng chuỗi số liệu.

Ví dụ PromQL khi hạ tầng dùng tên metric phổ biến của Prometheus/node_exporter (phải kiểm tra collector/version thực tế):

~~~promql
# TCP retransmitted segments mỗi giây theo target node_exporter.
rate(node_netstat_Tcp_RetransSegs[5m])

# TCP out segments mỗi giây, dùng cùng namespace và target.
rate(node_netstat_Tcp_OutSegs[5m])

# Rate network receive drop theo interface, nếu collector được bật.
rate(node_network_receive_drop_total[5m])

# CPU seconds/second của một JVM có process exporter tương ứng.
rate(process_cpu_seconds_total{job="netty"}[5m])
~~~

Ở ví dụ cuối, nếu rate = 1.5, tiến trình tiêu thụ xấp xỉ **1,5 CPU-core giây mỗi giây** trong cửa sổ đo; không diễn giải đó là 150% quota nếu chưa biết quota.

Một histogram chuẩn của ứng dụng có thể dùng query sau, với giả định ứng dụng thực sự xuất các bucket có tên đó:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(netty_request_duration_seconds_bucket[5m])
  )
)
~~~

Tên metric **netty_request_duration_seconds_bucket** trong ví dụ là **quy ước instrumentation đề xuất**, không phải metric tự sinh mặc định từ Netty. Nếu metric thực tế dùng tên khác hoặc native histogram, phải điều chỉnh câu truy vấn.

### 8.2. Căn chỉnh thời gian và nhãn để tránh kết luận sai

Hãy ghi nhớ bốn điều:

1. **Đồng hồ:** Đồng bộ giờ của node, proxy và hệ thống quan sát; bảo đảm timestamp được diễn giải theo cùng timeline.
2. **Cửa sổ:** So sánh rate 5 phút với rate 5 phút, histogram p99 theo cùng window; đừng đặt giá trị 1 phút cạnh biểu đồ smoothing 15 phút rồi kết luận cái nào đến trước.
3. **Danh tính:** Ghép pod/JVM PID với đúng node, cgroup, network namespace và interface; cập nhật mapping khi rolling restart.
4. **Đơn vị:** Byte với KiB/MiB, nano với giây, core-seconds với %, host CPU với cgroup quota; ghi đơn vị ngay trên trục.

Ví dụ một record sự cố có thể chứa:

~~~json
{
  "time": "2026-11-30T04:00:00Z",
  "service": "netty-api",
  "instance": "netty-api-7b5d",
  "pod": "netty-api-7b5d",
  "node": "node-a",
  "jvmPid": 1,
  "networkNamespace": "pod-netns",
  "windowSeconds": 300,
  "symptom": "p99 request latency increased"
}
~~~

Đây là **schema minh họa** để ghi đủ thông tin correlation, không phải lời khẳng định dữ liệu thật từ một cluster. Trong môi trường production, cần bổ sung identity theo namespace/container/runtime ID và nguồn timestamp.

### 8.3. Correlation, causation và hướng thời gian

Nếu mỗi lần RTT tăng, request latency cũng tăng, đó là mối liên quan đáng điều tra; nó chưa chứng minh TCP là nguyên nhân. Có thể app xử lý chậm, không đọc socket kịp, dẫn đến Recv-Q tăng và làm peer phản ứng theo TCP flow control.

Hãy phân biệt **thời điểm bắt đầu**:

~~~text
t0: CPU throttling bắt đầu tăng
t1: EventLoop lag tăng
t2: Request duration p99 tăng
t3: Client timeout/reconnect tăng
t4: TCP reset / retry tăng
~~~

Chuỗi trên gợi ý hướng điều tra CPU quota, **không** chứng minh chắc chắn nếu thiếu dữ liệu đối chứng. Bằng chứng mạnh hơn là khi giảm tải, thay đổi quota trong môi trường kiểm thử hoặc loại bỏ blocking task thì EventLoop lag và p99 cùng phục hồi.

## 9. Playbook chẩn đoán theo từng triệu chứng

### 9.1. Độ trễ p99 tăng trong khi heap không tăng

**Bước 1:** Xác nhận lượng request, tỷ lệ lỗi, loại route và nơi đo p99. Kiểm tra backlog ứng dụng hoặc downstream queue.

**Bước 2:** Ghép EventLoop lag với GC pause và CPU. Nếu một số EventLoop lag tăng liên tục, kiểm tra blocking I/O trong handler, CPU-bound codec hoặc quá nhiều tác vụ trên EventLoop.

**Bước 3:** Kiểm tra CPU cgroup throttle và per-thread CPU. Nếu host còn CPU nhưng **nr_throttled/throttled_usec** tăng mạnh, có thể service chạm quota.

**Bước 4:** Nếu EventLoop khỏe, xem TCP RTT, retrans, Send-Q và các dependency downstream. Nếu mọi thứ bình thường mà DB query p99 tăng, root cause nhiều khả năng ở downstream.

**Bước 5:** Lấy trace đại diện có span: accept/read → decode → business → downstream → write. Không gán một timestamp duy nhất cho toàn bộ giai đoạn.

### 9.2. RSS tăng nhưng GC và heap bình thường

Cùng thời điểm đó, kiểm tra:

- Pooled ByteBuf direct memory, active buffer và allocated/deallocated bytes nếu có.
- Direct BufferPoolMXBean, metaspace, thread count/stacks, native memory.
- Số active Channel và pending outbound bytes; **peer đọc chậm** có thể giữ nhiều ByteBuf.
- cgroup memory.current/memory.events và OOM events.
- Tốc độ tăng RSS dưới tải ổn định, sau khi hủy request, đóng Channel và qua giai đoạn giảm tải.

Nếu direct memory tăng cùng pending writes rồi trở lại bình thường khi tải giảm, đó có thể là pressure/backpressure. Nếu pending bytes đã giảm, Channel đóng nhưng bộ nhớ live-allocated tiếp tục tăng, điều tra retain/release leak và long-lived cache.

### 9.3. Kết nối mới chậm hoặc timeout

Chia nhỏ **TCP connect**, **TLS handshake**, **auth** và thời gian đến request đầu tiên:

| Quan sát | Giả thuyết cần kiểm tra |
| --- | --- |
| SYN-RECV tăng, listen overflows/drops tăng | Accept backlog/CPU xử lý accept không đủ |
| Open FDs tiến sát nofile, accept/connect lỗi EMFILE | Hết FD của tiến trình |
| Connect thất bại với lỗi cạn địa chỉ/port, NAT dày đặc | Ephemeral port/conntrack capacity |
| TCP connect bình thường, TLS handshake tăng | Chi phí TLS, CPU quota, handshake timeout |
| TCP + TLS bình thường, request latency tăng | EventLoop, business handler, downstream hoặc write queue |

**TIME-WAIT cao** một mình chưa phải lỗi; cần kiểm tra port range, tốc độ mở kết nối, reuse policy và lỗi connect thực tế trước khi thay đổi kernel tuning.

### 9.4. Client nhận response chậm, server tưởng đã ghi xong

Đọc hai luồng metric:

- Ở Netty: write buffer occupancy, channel.isWritable(), số request đang xuất response, write latency.
- Ở kernel: Send-Q, RTT, RTO, retrans và throughput của đúng socket hoặc nhóm endpoint.

Nếu Netty write buffer nhỏ nhưng Send-Q cao, byte có thể đã chuyển tới kernel nhưng chưa được gửi/ACK kịp. Nếu Netty write buffer lớn còn TCP metrics bình thường, kiểm tra backpressure/producer, ghi response quá nhanh so với năng lực socket và các channel dùng chung EventLoop.

Một **ChannelFuture thành công** ở bước write **không phải ACK nghiệp vụ** phía client. Nếu protocol yêu cầu xác nhận xử lý, phải thiết kế message ID, response/ACK ở tầng ứng dụng, timeout và retry phù hợp.

## 10. Dashboard mẫu ghép đủ ba lớp và lớp container

Bố cục dashboard nên dựa trên thứ tự điều tra:

| Nhóm panel | Nên vẽ cùng timeline | Câu hỏi |
| --- | --- | --- |
| Trải nghiệm | Request rate, p50/p95/p99, 4xx/5xx, timeout | Người dùng bị ảnh hưởng ra sao? |
| Netty scheduler | EventLoop lag p95/p99, pending tasks, active Channels | Tác vụ mạng có được xử lý kịp không? |
| Netty memory/backpressure | Pooled direct bytes, pending writes, writable ratio | Dữ liệu có đang xếp hàng hoặc bị giữ lâu không? |
| JVM | Heap used/committed, GC pause, allocation rate, threads | JVM có stop-the-world hoặc áp lực phân bổ không? |
| Process/container | CPU core usage, CPU throttling, RSS, memory.current, FDs | Tiến trình/cgroup đang chạm giới hạn nào? |
| TCP | Established, TIME-WAIT, RTT, retrans/sec, resets, Send-Q | Đường kết nối hoặc peer có bất thường gì? |
| Host/network | NIC drops/errors, bandwidth, node CPU, PSI | Host/đường mạng chia sẻ có đang nghẽn? |
| Downstream | DB pool, queue, p99 dependency, lỗi | Nguồn chậm có nằm sau Netty không? |

Chọn một **service instance/pod/node** làm bộ lọc chung. Trên dashboard tổng hợp, hiển thị distribution giữa các instance để tránh một instance bất thường bị che dưới giá trị trung bình của cụm.

**Cảnh báo nên gắn với tác động và bằng chứng:** chẳng hạn p99 vượt SLO trong nhiều cửa sổ **đồng thời** có lỗi/timeouts tăng; rồi dùng EventLoop lag, throttle, GC và TCP panel để phân loại. Chỉ cảnh báo theo một ngưỡng RSS hoặc retrans tuyệt đối dễ gây nhiễu vì baseline khác nhau giữa traffic patterns và cấu hình host.

## 11. Các lỗi quan sát thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng heap làm đại diện cho toàn bộ memory | Bỏ sót direct/native leak và RSS pressure | Ghép heap, allocator, RSS và cgroup |
| Dùng host TCP retrans để kết luận lỗi của một JVM | Quy trách nhiệm nhầm cho service | Ghép namespace, socket/peer và node traffic |
| Không phân biệt counter với gauge | Tính sai tốc độ khi counter reset | Sử dụng rate/increase theo cửa sổ |
| Gom metrics với label Channel ID/request ID | Time-series cardinality bùng nổ | Chuyển ID sang trace/log và sampling |
| Xem p99 của các instance trung bình như một p99 toàn cụm | Che spike cục bộ hoặc tổng hợp sai phân vị | Tổng hợp bucket histogram đúng cách |
| Dùng 5 phút CPU host để so 5 giây spike EventLoop | Mất tín hiệu ngắn | Chọn cửa sổ hợp lý và lưu độ phân giải đủ |
| Đo từ network namespace khác | Kết luận sai về số kết nối hoặc TCP errors | Xác nhận PID/netns/cgroup của service |
| Log raw body/token khi debug timeout | Lộ dữ liệu và tăng I/O | Redact/sampling, giới hạn kích thước log |
| Chạy GC heap dump/tracing dày đặc trong giờ cao điểm | Chính instrumentation gây quá tải | Thu thập theo ngân sách và kế hoạch an toàn |
| Dùng một chart để khẳng định nhân quả | Chẩn đoán sai và chỉnh kernel bừa bãi | Kiểm tra thứ tự thời gian, kiểm thử giả thuyết |

**Quy tắc tổng hợp phân vị:** không lấy trung bình các giá trị p99 riêng lẻ rồi gọi đó là p99 của toàn cụm. Nếu dùng histogram bucket có schema tương thích, tổng hợp các **bucket rates** theo cùng nhãn **le** trước khi áp dụng histogram_quantile.

## 12. Thực hành chẩn đoán một sự cố giả lập

Giả sử hệ thống nhận khoảng 2.000 request/s ổn định. Trong cùng cửa sổ 5 phút:

| Chỉ số | Trước sự cố | Khi sự cố |
| --- | ---: | ---: |
| HTTP request p99 | 70 ms | 780 ms |
| Netty EventLoop lag p99 | 3 ms | 260 ms |
| JVM GC pause p99 | 6 ms | 7 ms |
| JVM used heap | 1,2 GiB | 1,3 GiB |
| Process RSS | 2,8 GiB | 2,9 GiB |
| CPU container | ~0,8 core | ~1,0 core |
| CPU throttled time (rate theo cửa sổ) | Gần 0 | Tăng mạnh |
| TCP RTT p95 | 12 ms | 13 ms |
| TCP retrans/sec | Ổn định | Ổn định |

**Phân tích có cơ sở:**

1. Sự cố có thật ở **p99**; throughput gần như giữ nguyên, nên lỗi có thể là saturation thay vì lưu lượng đột biến.
2. **EventLoop lag p99** cùng tăng lớn; request có thể nằm chờ trên EventLoop.
3. **GC pause** chỉ tăng nhẹ; chưa có chứng cứ GC là nguyên nhân chính.
4. **CPU throttled** tăng trong khi CPU usage gần quota; đây là giả thuyết mạnh về cgroup CPU throttling hoặc công việc EventLoop tiêu tốn CPU.
5. RTT/retrans gần như không đổi; mạng ít được dữ liệu này ủng hộ như nguyên nhân chính.

**Bước kiểm chứng:** xem per-thread CPU, log/trace khoảng lag, queue executor và cơ chế codec; tái hiện tải trong staging với quota và benchmark tương đương. Nếu tăng quota hoặc loại bỏ blocking task giúp EventLoop lag/p99 giảm rõ, giả thuyết được củng cố. Vẫn phải kiểm tra các dependency và thay đổi lưu lượng để tránh nhầm tương quan với nguyên nhân.

### Trường hợp đối chứng: nguyên nhân nghiêng về TCP/peer

Nếu EventLoop lag và GC ổn định nhưng **RTT, retrans, Send-Q cùng tăng**, đồng thời network interface drops tăng và response throughput giảm, hướng điều tra chuyển sang đường mạng, peer nhận, proxy hoặc giới hạn congestion. Vẫn cần xem **socket cụ thể và namespace tương ứng**, đặc biệt khi node chạy nhiều ứng dụng.

## 13. Bài tập và tiêu chí đánh giá

**Đề bài:** Một ứng dụng chat dựa trên Netty TCP + TLS, chạy ở Kubernetes. Sau triển khai phiên bản mới, một phần client thường xuyên reconnect và mất vài giây mới nhận được phản hồi. GC dashboard vẫn “xanh”, còn số socket toàn node tăng.

Hãy lập kế hoạch điều tra gồm:

1. **Sơ đồ điểm đo:** xác định metric ở Netty, JVM, process, cgroup và TCP; ghi rõ metric là counter, gauge hay histogram.
2. **Chuỗi correlation:** chỉ ra cách tìm đúng pod, PID, node và network namespace; liên kết với trace ID hoặc connection log có sampling.
3. **Ba giả thuyết cạnh tranh:** EventLoop blocking/CPU throttle; direct buffer/backpressure; TCP/network/peer. Nêu metric nào bác bỏ hoặc ủng hộ từng giả thuyết.
4. **Dashboard và ngưỡng cảnh báo:** chọn các panel và cửa sổ đo, chú thích đơn vị, SLO, cách hạn chế metric cardinality.
5. **Kiểm thử:** trong staging, tạo tải tăng dần, giả lập peer đọc chậm, gây một đoạn handler blocking có kiểm soát, và giới hạn CPU container. Quan sát thứ tự thay đổi giữa EventLoop lag, RSS/direct memory, CPU throttle, Send-Q và p99.

**Tiêu chí đạt:** Người học giải thích được mỗi metric đến từ đâu, biết cách đối chiếu đúng **cùng instance và cùng thời điểm**, không dùng một số đo đơn lẻ để xác nhận nguyên nhân, và đề xuất bước kiểm chứng có thể tái lập.

## 14. Checklist triển khai observability cho Netty

- [ ] Đo request/connection/TLS lifecycle ở đúng vị trí pipeline, gắn nhãn hữu hạn.
- [ ] Đo EventLoop lag và backlog bằng cơ chế không chặn EventLoop.
- [ ] Theo dõi heap/GC, direct buffer allocator và process RSS tách biệt.
- [ ] Có số liệu per-process CPU/FD và container CPU throttling/memory events.
- [ ] Có socket/TCP/netns metrics (RTT, retrans, queue, resets, backlog) cùng ánh xạ tới node.
- [ ] Chuẩn hóa timestamp, cửa sổ, đơn vị, metric type và counter reset.
- [ ] Dashboard có đối chiếu latency → Netty → JVM → process/cgroup → TCP → downstream.
- [ ] Kiểm thử gián đoạn mạng, slow peer và CPU/memory pressure để xác nhận metric phản ánh đúng sự kiện.
- [ ] Giới hạn overhead và che thông tin nhạy cảm trong logs/traces.

## Ghi nhớ

Một Netty service cần được quan sát như **một luồng công việc xuyên các tầng**: TCP/socket cung cấp dữ liệu, EventLoop thực thi handler, JVM quản lý nhiều loại bộ nhớ và luồng, tiến trình tiêu thụ CPU/RSS/FD, còn kernel và cgroup quyết định lịch chạy, hạn mức và hành vi mạng. Phân tích đáng tin cậy đến từ việc ghép đúng **thời gian, đơn vị và phạm vi của từng metric**, rồi kiểm chứng giả thuyết bằng trace hoặc thử nghiệm có kiểm soát.

**Tài liệu tham khảo khi triển khai:** Tài liệu API Netty **EventLoop/Channel/PooledByteBufAllocatorMetric**, tài liệu giám sát JVM/JFR của OpenJDK, tài liệu Linux **ss(8), proc(5), tcp(7)**, tài liệu cgroup v2 của Linux kernel, Prometheus **metric types/rate/histogram_quantile** và hướng dẫn metrics/labels của hệ thống telemetry đang dùng.
