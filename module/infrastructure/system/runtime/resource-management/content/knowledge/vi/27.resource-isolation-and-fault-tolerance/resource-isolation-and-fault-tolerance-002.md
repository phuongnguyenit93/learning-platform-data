# Tách ngân sách tác vụ tương tác với tác vụ nền

## 1. Vì sao phải tách ngân sách tài nguyên?

Một ứng dụng thường phục vụ hai nhóm công việc có đặc điểm rất khác nhau.

**Tác vụ tương tác** là những công việc người dùng hoặc hệ thống khác đang chờ kết quả, chẳng hạn đọc hồ sơ, tìm kiếm, xác nhận đơn hàng hoặc gọi API. Nhóm này thường cần latency thấp, thời gian phản hồi ổn định và khả năng phục vụ ngay cả khi tải tăng.

**Tác vụ nền** thường chạy theo lịch hoặc được kích hoạt sau một sự kiện, chẳng hạn xuất báo cáo, đồng bộ dữ liệu, gửi email hàng loạt, xử lý ảnh, tính chỉ số, nhập dữ liệu hoặc dọn dẹp. Nhóm này thường ưu tiên throughput tổng, khả năng tiếp tục sau lỗi và hoàn tất trong một khoảng thời gian cho phép. Một số tác vụ nền có thể trì hoãn khi hệ thống bận.

Nếu hai nhóm dùng chung một executor, queue, connection pool và memory budget mà không có giới hạn, một đợt batch lớn có thể chiếm hết tài nguyên. Request tương tác phải chờ sau các task nền, pool database không còn connection cho API và heap bị giữ bởi payload đang chờ xử lý. Người dùng cảm nhận dịch vụ chậm dù phần lớn CPU có thể đang làm công việc nền.

Hiện tượng một workload chiếm tài nguyên và làm ảnh hưởng workload khác thường được gọi là *noisy neighbor*. Cô lập tài nguyên giúp giới hạn phạm vi ảnh hưởng: tác vụ nền có thể bị giảm tốc hoặc tạm dừng trong khi phần ngân sách dành cho request tương tác vẫn còn.

Mục tiêu không phải chia đôi mọi tài nguyên. Mục tiêu là thiết lập ngân sách theo SLO, đặc điểm workload và năng lực dependency, sau đó bảo đảm một nhóm không thể tiêu thụ hết phần tài nguyên cần thiết của nhóm còn lại.

## 2. Phân biệt hai loại workload

| Thuộc tính | Tác vụ tương tác | Tác vụ nền |
|---|---|---|
| Người nhận kết quả | Người dùng hoặc caller đang chờ | Hệ thống, lịch chạy hoặc người dùng nhận kết quả sau |
| Mục tiêu chính | Latency và availability | Throughput, hoàn tất và khả năng phục hồi |
| Thời gian chờ | Thường ngắn, gắn với deadline request | Có thể dài hơn nhưng vẫn phải có giới hạn |
| Khi quá tải | Reject nhanh, degrade hoặc dùng fallback | Pause, defer, giảm tốc hoặc đưa vào durable queue |
| Retry | Phải nằm trong deadline và retry budget | Có thể retry có backoff, checkpoint và giới hạn số lần |
| Tài nguyên | Cần phần capacity được bảo vệ | Dùng phần capacity còn lại hoặc quota riêng |
| Hành vi khi shutdown | Kết thúc nhanh theo request lifecycle | Có thể drain, checkpoint hoặc tiếp tục ở lần chạy sau |

Không phải mọi tác vụ nền đều ít quan trọng. Một số tác vụ như cập nhật trạng thái thanh toán, xử lý sự kiện bảo mật hoặc đồng bộ dữ liệu có deadline nghiệp vụ rõ ràng. Khi đó cần phân loại theo mức ưu tiên và hậu quả nếu chậm, không chỉ theo việc task chạy đồng bộ hay bất đồng bộ.

Tương tự, một request tương tác có thể kích hoạt công việc dài. Có thể trả về mã job sau khi đã ghi nhận công việc bền vững, rồi xử lý phần nặng ở background. Ranh giới giữa hai nhóm cần được thiết kế trong hợp đồng API.

## 3. Cô lập ở những lớp nào?

Cô lập chỉ ở executor là chưa đủ nếu cả hai nhóm vẫn dùng chung mọi tài nguyên phía sau. Cần xem xét toàn bộ đường đi.

| Lớp tài nguyên | Rủi ro khi dùng chung | Cách cô lập hoặc giới hạn |
|---|---|---|
| Thread/executor | Task nền chiếm worker, request phải chờ | Executor riêng, worker cap và queue hữu hạn |
| Queue | Batch lấp đầy hàng đợi chung | Queue riêng, byte budget và admission control |
| CPU | Tính toán nền chiếm CPU trong giờ cao điểm | Giới hạn concurrency, rate và cgroup/container |
| Heap/direct memory | Payload nền giữ bộ nhớ lâu | Byte budget, max item size, pool và process isolation |
| Database connection | Batch giữ hết connection | Pool hoặc quota riêng, giới hạn tổng theo database |
| HTTP client connection | Background fan-out chiếm socket | Pool riêng hoặc giới hạn theo host/workload |
| Disk/network I/O | Export hoặc sync làm nghẽn I/O | Rate limit, concurrency cap và scheduling |
| Retry | Retry nền tạo tải dồn | Retry budget riêng và backoff |
| Scheduler | Batch chạy đồng thời sau deploy | Jitter, giới hạn số job và lịch ưu tiên |

Có thể triển khai theo nhiều mức:

1. **Cô lập logic trong cùng process**: executor, queue, semaphore, byte budget và limiter riêng. Cách này ít tốn hạ tầng nhưng heap, CPU và native memory vẫn được chia sẻ.
2. **Phân vùng pool tài nguyên**: pool database, HTTP connection, buffer hoặc worker riêng. Cách này bảo vệ một số dependency khỏi việc nhóm khác chiếm hết slot.
3. **Cô lập process/container**: workload chạy ở process hoặc container riêng, có CPU, memory và PID limit riêng. Đây là mức mạnh hơn khi cần bảo vệ runtime của service tương tác.
4. **Cô lập hạ tầng**: instance, node hoặc dependency riêng cho workload có yêu cầu đặc biệt.

Chọn mức cô lập theo hậu quả của sự cố, chi phí vận hành và mức độ độc lập cần đạt. Một semaphore trong JVM không tạo ra ranh giới bộ nhớ cứng giữa hai nhóm.

## 4. Xây dựng ngân sách tổng thể

### 4.1. Không phân bổ toàn bộ capacity khả dụng

Một tiến trình cần tài nguyên cho request, background worker, framework, GC, monitoring, cleanup và các dao động tải. Nếu chia toàn bộ CPU hoặc heap cho hai nhóm, không còn headroom cho các hoạt động chung.

Có thể mô hình hóa ngân sách:

\[
R_{\text{available}} \ge
R_{\text{interactive}} +
R_{\text{background}} +
R_{\text{shared}} +
R_{\text{reserve}}
\]

Trong đó R có thể là CPU capacity, memory, connection count, queue bytes hoặc một tài nguyên cụ thể. Các thành phần phải cùng đơn vị và cùng phạm vi đo.

Phần reserve dành cho dao động, hệ điều hành, GC, health check, quản trị và công việc cleanup. Không lấy cùng một phần dự phòng rồi cộng lặp vào nhiều ngân sách.

### 4.2. Ví dụ ngân sách memory

Giả sử container có memory limit 2 GiB. Nhóm vận hành đã đo và dự kiến:

| Hạng mục | Ngân sách minh họa |
|---|---:|
| Runtime, framework và object dùng chung | 600 MiB |
| Request tương tác đang xử lý | 350 MiB |
| Tác vụ nền đang xử lý | 250 MiB |
| Queue và buffer được phép giữ | 300 MiB |
| Native/thread/side overhead dự kiến | 250 MiB |
| Headroom | 298 MiB |
| **Tổng** | **2 GiB** |

Đây là mô hình ngân sách, không phải cách JVM tự động chia heap thành các vùng riêng. Nếu tất cả object nằm trong cùng heap, một task nền vẫn có thể cấp phát vượt phần dự kiến nếu không có admission control hoặc giới hạn theo ứng dụng. Muốn có hard limit mạnh hơn, cần tách process/container hoặc dùng cơ chế quản lý tài nguyên bên ngoài JVM.

### 4.3. Ví dụ ngân sách connection

Giả sử database cho phép ứng dụng sử dụng tối đa 50 connection đồng thời sau khi đã trừ phần dành cho DBA và hệ thống khác. Có thể phân bổ:

- 28 connection cho request tương tác.
- 12 connection cho background worker.
- 4 connection cho tác vụ quản trị/health operation.
- 6 connection dự phòng hoặc cho nhu cầu tăng đột biến có kiểm soát.

Tổng quota không được vượt giới hạn mà database có thể chịu. Nếu có 4 replica, phải tính tổng connection của tất cả pool trên cả 4 replica; không cấu hình 28 + 12 trên từng instance rồi quên nhân với số replica.

### 4.4. Ngân sách phải dựa trên workload đo được

Để chọn ngân sách, cần đo:

- Request rate, latency histogram và concurrency.
- Background job arrival rate, duration và kích thước payload.
- CPU time và allocation trên mỗi loại task.
- Connection hold time và query latency.
- Queue depth, queue age và byte outstanding.
- Tỷ lệ retry, timeout, cancellation và job thất bại.
- Peak load, burst và khả năng drain backlog.

Không dùng average đơn lẻ. Một batch có payload lớn hoặc thời gian xử lý dài có thể chiếm tài nguyên nhiều hơn đáng kể so với task thông thường.

Định luật Little có thể giúp ước lượng concurrency trung bình: L = λ × W, trong đó λ là throughput thực tế và W là thời gian một công việc ở trong hệ thống. Ví dụ, 60 request/giây với thời gian xử lý trung bình 200 ms tương ứng khoảng 12 request đang hoạt động trong điều kiện ổn định. Đây là giá trị trung bình để bắt đầu sizing; cần thêm headroom theo tail latency, burst và mức concurrency mà dependency chịu được.

## 5. Tách executor và queue

### 5.1. Vì sao không nên dùng chung một executor mặc định?

Nếu request tương tác và batch cùng submit vào một executor, task nền có thể lấp đầy worker và queue. Request mới dù cần xử lý nhanh cũng phải chờ sau batch đã được nhận.

Một executor riêng cho từng nhóm tạo ranh giới về:

- Số worker tối đa.
- Queue capacity.
- Chính sách từ chối.
- Tên thread và metric.
- Shutdown/drain behavior.
- Khả năng điều chỉnh độc lập.

Không dùng Executors.newFixedThreadPool() một cách mặc định cho tải không giới hạn vì implementation thường sử dụng queue không giới hạn. Queue không giới hạn chỉ trì hoãn việc từ chối, đồng thời cho phép backlog và bộ nhớ tăng không kiểm soát.

### 5.2. Ví dụ tạo bounded executor trong Java

    import java.util.concurrent.ArrayBlockingQueue;
    import java.util.concurrent.ThreadFactory;
    import java.util.concurrent.ThreadPoolExecutor;
    import java.util.concurrent.TimeUnit;
    import java.util.concurrent.atomic.AtomicInteger;

    static ThreadPoolExecutor boundedExecutor(
            String prefix,
            int workerCount,
            int queueCapacity) {

        if (workerCount <= 0 || queueCapacity <= 0) {
            throw new IllegalArgumentException("invalid executor limits");
        }

        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory factory = task -> {
            Thread thread = new Thread(
                task,
                prefix + "-" + sequence.incrementAndGet()
            );
            thread.setDaemon(false);
            return thread;
        };

        return new ThreadPoolExecutor(
            workerCount,
            workerCount,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(queueCapacity),
            factory,
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

Có thể tạo hai executor độc lập:

    ThreadPoolExecutor interactiveExecutor =
        boundedExecutor("interactive", 24, 120);

    ThreadPoolExecutor backgroundExecutor =
        boundedExecutor("background", 6, 80);

Các con số chỉ minh họa. Worker count phải được chọn từ CPU, mức blocking, thời gian xử lý và capacity của dependency. Queue capacity phải phù hợp với latency/deadline và memory budget, không chỉ để giảm số lần reject.

Đặt đoạn helper trong một class quản lý executor và quản lý vòng đời executor khi ứng dụng khởi động/dừng. Thread không daemon giúp JVM không âm thầm thoát khi worker còn việc; đổi lại ứng dụng phải gọi shutdown, chờ drain trong thời hạn và xử lý task còn lại nếu buộc phải dừng.

AbortPolicy làm execute() ném RejectedExecutionException khi executor đã đầy hoặc shutdown. Caller phải xử lý lỗi đó theo loại workload. Với request tương tác, có thể trả overload response. Với background job, có thể giữ job trong durable queue hoặc đánh dấu chưa được nhận để scheduler thử lại theo chính sách.

### 5.3. Không dùng CallerRunsPolicy một cách tùy tiện

CallerRunsPolicy chạy task trên thread submit khi executor đầy. Điều này tạo backpressure trong một số ứng dụng, nhưng có thể phá vỡ mục tiêu cô lập:

- Nếu thread submit là event loop, event loop bị block bởi tác vụ nền.
- Nếu thread submit phục vụ request tương tác, nó phải chạy batch và làm tăng latency của request.
- Nếu task chạy trong lock hoặc transaction của caller, có thể gây contention hoặc deadlock.

Chỉ dùng CallerRuns khi đã biết rõ loại thread submit, giới hạn thời gian chạy và tác động tới tài nguyên. Với event-driven server, thường nên reject hoặc schedule sang một executor phù hợp.

### 5.4. Queue riêng vẫn cần giới hạn

Queue của từng executor cần có capacity hữu hạn. Có thể đặt giới hạn bổ sung theo byte và tuổi phần tử. Một queue 80 task vẫn có thể giữ nhiều GiB nếu mỗi task chứa payload lớn.

Khi worker lấy task ra, kiểm tra deadline. Nếu task đã hết hạn hoặc không còn giá trị, bỏ qua và giải phóng payload/lease. Không để worker xử lý backlog cũ chỉ vì task đã được enqueue thành công trước đó.

## 6. Chia concurrency và CPU budget

### 6.1. Thread count không đồng nghĩa CPU reservation

Tách executor giới hạn số task chạy đồng thời trong từng nhóm, nhưng hai executor vẫn dùng chung CPU nếu chạy trong cùng JVM/container. Background worker có thể chiếm CPU khi request tương tác cần được xử lý.

Với tác vụ CPU-bound, số worker đồng thời nên gắn với số CPU hiệu dụng và phần CPU cần bảo vệ cho request tương tác. Có thể bắt đầu bằng một giới hạn bảo thủ rồi đo CPU utilization, run queue, throttling và latency.

Một ước lượng đơn giản:

\[
N_{\text{background CPU}} \le
\max(0,\ C_{\text{effective}} - C_{\text{interactive reserve}} - C_{\text{system}})
\]

Đây là mô hình khởi đầu, không phải công thức đảm bảo CPU reservation. availableProcessors() cho biết số CPU JVM nhìn thấy, nhưng không thể tự tạo phân vùng CPU cứng giữa hai executor.

### 6.2. Tác vụ CPU-bound và I/O-bound cần cách tính khác nhau

Tác vụ CPU-bound liên tục chạy tính toán. Tăng số worker quá số CPU có thể làm tăng context switching, contention và latency mà không tăng throughput.

Tác vụ I/O-bound thường chờ network, database hoặc file. Có thể cần nhiều worker hơn số CPU, nhưng mỗi worker vẫn giữ request context, buffer, socket hoặc connection trong lúc chờ. Do đó phải giới hạn concurrency theo tài nguyên bị giữ, không chỉ theo CPU.

Phân loại workload giúp chọn worker count và pool phù hợp. Không dùng một công thức thread count cho cả xử lý ảnh CPU-bound và đồng bộ dữ liệu chờ network.

### 6.3. Cgroup và container

Nếu cần bảo vệ CPU mạnh hơn, có thể chạy background worker trong container riêng với CPU request/limit hoặc cgroup quota/weight phù hợp. CPU weight điều chỉnh mức ưu tiên tương đối khi tranh chấp; CPU quota giới hạn lượng CPU time mà container được dùng trong một khoảng thời gian.

Cần hiểu rõ cấu hình nền tảng triển khai. Một container có CPU limit thấp có thể bị throttling khi chạy batch liên tục; nếu hai workload nằm trong cùng container, quota vẫn áp dụng cho tổng CPU của cả hai.

Tách container tạo ranh giới CPU rõ hơn nhưng không tự bảo vệ database, network hoặc storage dùng chung. Các dependency đó vẫn cần quota và admission control riêng.

## 7. Tách database và connection pool

### 7.1. Vì sao batch có thể làm API hết connection?

Một tác vụ nền có thể chạy nhiều query, export dữ liệu hoặc xử lý hàng loạt. Nếu nó giữ connection lâu, request tương tác có thể không lấy được connection dù worker và CPU vẫn còn.

Pool riêng giúp đặt trần số connection mà từng nhóm được sử dụng. Ví dụ:

- Pool tương tác có giới hạn đủ để đáp ứng tải API.
- Pool background nhỏ hơn để batch không chiếm hết database.
- Một phần capacity được giữ cho migration, health check hoặc thao tác quản trị.

### 7.2. Tổng pool không được vượt capacity database

Nếu có nhiều replica, tổng connection cần tính:

\[
C_{\text{total}} =
N_{\text{replicas}} \times
(C_{\text{interactive}} + C_{\text{background}})
+ C_{\text{other}}
\]

Trong đó Cother gồm connection từ service khác, migration, monitoring và quản trị. Phải để lại phần dự phòng cho failover hoặc tăng replica nếu hệ thống cần scale.

Ví dụ, 3 replica, mỗi replica có pool tương tác 16 và pool background 4, tạo tổng 60 connection. Nếu database chỉ dành 50 connection cho service, cấu hình này đã vượt capacity trước khi tính các client khác.

### 7.3. Không giữ connection trong lúc chờ việc khác

Một task nền không nên lấy connection rồi chờ queue, rate token, network hoặc file I/O không liên quan. Lấy connection sát thời điểm query và trả ngay khi thao tác database hoàn tất.

Với batch dài, chia thành transaction/chunk có giới hạn. Tránh giữ transaction mở trong khi xử lý CPU hoặc gọi remote service. Transaction dài giữ lock và connection, làm request tương tác bị ảnh hưởng dù pool đã được tách.

### 7.4. Quota theo query và thời gian

Pool riêng không ngăn background chạy query quá nặng. Cần kết hợp:

- Statement/query timeout.
- Giới hạn batch size.
- Giới hạn số query đồng thời.
- Rate limit cho job nền.
- Lịch chạy tránh giờ cao điểm nếu nghiệp vụ cho phép.
- Query plan và index phù hợp.
- Cancellation/rollback đúng cách.

Nếu database bị quá tải, giảm background concurrency hoặc pause job trước khi tăng pool maximum.

## 8. Chia memory, buffer và byte budget

### 8.1. Heap trong cùng JVM vẫn là vùng dùng chung

Java heap không tự chia thành một vùng cho request và một vùng cho background. Một semaphore hoặc counter ở tầng ứng dụng chỉ giới hạn những allocation mà code chủ động đăng ký. Nó không ngăn một thư viện hoặc code khác cấp phát ngoài budget.

Để kiểm soát memory trong cùng process:

- Giới hạn kích thước mỗi payload.
- Dùng byte budget cho dữ liệu queued và in-flight.
- Hạn chế số task nền đang giữ object graph lớn.
- Stream thay vì materialize toàn bộ file/response.
- Trả buffer và lease đúng vòng đời.
- Đặt giới hạn cache riêng.
- Đo retained heap và allocation bằng profiler/JFR.

Nếu background task cần memory lớn hoặc có thể tăng đột biến, chạy nó trong process/container riêng sẽ tạo ranh giới mạnh hơn.

### 8.2. Tách byte budget theo workload

Có thể có hai ngân sách:

- Interactive outstanding bytes: dành cho request tương tác và buffer cần phản hồi nhanh.
- Background outstanding bytes: giới hạn payload của batch và job đang chờ.

Ngoài ra có global cap để tổng của hai nhóm không vượt ngân sách pipeline. Một admission controller có thể yêu cầu cả quota riêng và quota toàn cục trước khi nhận payload.

Giữ reservation tới khi dữ liệu không còn được queue, consumer hoặc callback giữ. Nếu trả reservation ngay khi dequeue nhưng consumer vẫn đang xử lý buffer, metric sẽ thấp hơn bộ nhớ thực.

### 8.3. Direct memory và buffer pool

Nếu hai nhóm dùng chung direct buffer allocator, background có thể giữ nhiều buffer trong pool hoặc in-flight. Cần theo dõi allocator metrics, số buffer đang mượn và thời gian giữ.

Tách allocator hoặc pool theo workload có thể giúp giới hạn dung lượng được giữ, nhưng cần kiểm tra API và overhead của thư viện. Pool riêng cũng có thể làm tổng memory tăng vì mỗi pool có phần reserve/cache riêng.

Không coi direct memory là bộ nhớ ngoài ngân sách container. RSS, direct memory và native allocation vẫn tính vào giới hạn memory của process/container.

## 9. Cô lập I/O, network và storage

### 9.1. HTTP client và outbound connection

Background sync hoặc fan-out có thể mở nhiều outbound request tới cùng dependency. Nếu dùng chung connection pool, các tác vụ nền có thể chiếm socket và pending acquisition slot.

Có thể dùng pool riêng hoặc giới hạn per-host/per-workload. Tổng connection tới dependency vẫn phải nằm trong quota mà peer chấp nhận. Cần đặt connect, response và acquisition timeout; hủy request hết deadline và đóng response body để trả connection.

### 9.2. Disk và object storage

Export hoặc import lớn có thể chiếm băng thông disk, file descriptor và network. Dùng giới hạn đồng thời, chunk size, byte rate và lịch chạy để giảm ảnh hưởng.

Nếu ghi file tạm, cần quota dung lượng, giới hạn số file và cleanup khi job thất bại. Một queue job bền vững vẫn có thể làm đầy disk nếu không giới hạn tổng dữ liệu lưu.

### 9.3. Logging và telemetry

Một batch tạo log hoặc metric với tốc độ cao có thể gây áp lực lên CPU, heap và disk. Dùng sampling, async appender có bounded queue và giới hạn kích thước log event. Không để logging queue vô hạn hoặc block event loop khi sink chậm.

Tách log quan trọng phục vụ request và audit khỏi log chẩn đoán khối lượng lớn theo chính sách lưu trữ và độ ưu tiên.

## 10. Ưu tiên, fairness và phần capacity được bảo vệ

### 10.1. Reserved capacity cho interactive

Có thể giữ một phần worker, connection hoặc byte budget dành riêng cho request tương tác. Background chỉ được dùng phần quota đã cấp; không được mượn phần reserved khi hệ thống cần bảo đảm latency.

Một số hệ thống cho phép background mượn tạm capacity đang rảnh, nhưng phải có cơ chế thu hồi hoặc admission stop khi interactive load tăng. Chỉ cho mượn nếu tài nguyên có thể giải phóng đủ nhanh và không làm request đang chạy mất tài nguyên giữa chừng.

### 10.2. Tránh starvation cho background

Nếu luôn ưu tiên tuyệt đối interactive, background có thể không bao giờ chạy trong giờ cao điểm liên tục. Hậu quả là backlog tăng, dữ liệu trễ và job không đạt deadline nghiệp vụ.

Có thể đặt minimum service rate hoặc một phần capacity tối thiểu cho background, miễn là không làm vi phạm SLO tương tác. Khi hệ thống tiến gần saturation, giảm background rate theo từng mức thay vì dừng mọi job không phân biệt.

### 10.3. Weighted fair scheduling

Khi nhiều lớp workload cùng dùng một worker pool, có thể dùng weighted fair scheduling hoặc queue riêng với trọng số. Ví dụ, scheduler phân bổ 80% lượt xử lý cho interactive và 20% cho background khi cả hai đều có backlog.

Trọng số là tỷ lệ phục vụ khi có tranh chấp, không phải CPU reservation cứng. Với task có thời gian xử lý khác nhau, cần tính theo cost hoặc thời gian sử dụng tài nguyên thay vì chỉ đếm số task.

### 10.4. Phân loại ưu tiên có kiểm soát

Không cho client tùy ý tự gắn nhãn high priority. Ưu tiên phải được xác định ở server theo endpoint, tenant tier hoặc loại công việc đã được cấp quyền. Nếu mọi request đều có thể tự khai báo ưu tiên cao, cơ chế ưu tiên sẽ mất ý nghĩa.

Theo dõi thời gian chờ theo class và cảnh báo khi một nhóm bị starvation.

## 11. Backpressure và chế độ suy giảm

### 11.1. Giảm background trước khi interactive mất SLO

Khi CPU, database hoặc memory tiến gần giới hạn, hệ thống có thể giảm tải theo thứ tự:

1. Ngừng nhận batch mới không khẩn cấp.
2. Giảm số background worker hoặc rate.
3. Pause consumer hoặc giảm prefetch.
4. Tạm dừng export/report lớn.
5. Giảm retry và các tác vụ phụ.
6. Giữ phần capacity cần thiết cho request tương tác và cleanup.

Thứ tự thực tế phụ thuộc nghiệp vụ. Một tác vụ nền có thể quan trọng hơn một endpoint tương tác không thiết yếu; cần định nghĩa trước mức ưu tiên và hậu quả của việc trì hoãn.

### 11.2. Không bỏ task bền vững một cách âm thầm

Nếu background job phải được hoàn tất, khi không đủ capacity hãy giữ job trong durable queue hoặc scheduler store, có trạng thái retry và deadline rõ ràng. Không giữ vô hạn payload trong heap để chờ.

Nếu job không thể tiếp tục trước deadline, đánh dấu trạng thái phù hợp và thông báo qua kênh vận hành. Retry cần backoff, jitter, max attempts và idempotency để tránh lặp tác động nghiệp vụ.

### 11.3. Circuit breaker và dependency health

Nếu database hoặc downstream đang lỗi, background worker có thể tiếp tục retry và làm tăng tải. Circuit breaker có thể tạm ngăn các request mới tới dependency đang suy giảm. Khi mở circuit, background job nên pause/defer theo chính sách; interactive path có thể dùng fallback hoặc trả lỗi nhanh.

Không để mỗi tầng tự retry độc lập. Retry budget cần được phân bổ để một job không khuếch đại tải trên toàn dependency chain.

### 11.4. Deadline khác nhau nhưng đều hữu hạn

Request tương tác thường có deadline ngắn gắn với trải nghiệm người dùng. Background job có thể có deadline dài hơn hoặc SLA hoàn tất theo giờ, nhưng vẫn cần timeout cho từng lần gọi dependency và giới hạn tổng tuổi job.

Job nền nên checkpoint tiến độ nếu công việc dài, để có thể dừng khi capacity giảm rồi tiếp tục sau. Không giữ connection hoặc buffer trong suốt thời gian chờ lịch chạy lại.

## 12. Ví dụ thiết kế ngân sách cho một dịch vụ

Một dịch vụ xử lý đơn hàng có hai luồng:

- API tương tác đọc và cập nhật trạng thái đơn.
- Background worker tổng hợp báo cáo và đồng bộ dữ liệu sang kho phân tích.

Sau khi đo tải đại diện, nhóm vận hành đặt ngân sách minh họa cho mỗi replica:

| Tài nguyên | Interactive | Background | Shared/reserve |
|---|---:|---:|---:|
| Executor workers | 24 | 6 | 2 cho housekeeping |
| Queue items | 120 | 80 | Không dùng queue chung |
| Outstanding payload | 96 MiB | 48 MiB | 32 MiB headroom |
| Database connections | 16 | 4 | 2 cho health/admin |
| Concurrent downstream calls | 30 | 8 | 2 cho retry/control |
| Rate | Theo API quota | 120 cost/s | Global admission cap |

Đây là số liệu giả định để minh họa. Trước khi triển khai, nhóm phải kiểm tra tổng connection trên tất cả replica, heap/container budget và throughput database.

Khi batch báo cáo chạy, nó chỉ dùng tối đa 6 worker, 4 database connections và 48 MiB payload outstanding trên mỗi replica. Nếu queue background đầy, job mới ở durable queue chờ hoặc bị defer. API tương tác vẫn có phần worker, connection và byte budget đã được bảo vệ.

Khi database latency tăng và pool waiters tăng, hệ thống giảm background concurrency trước. Nếu tình trạng kéo dài, background consumer pause; job vẫn nằm trong durable queue và tiếp tục khi dependency phục hồi. Request tương tác có thể dùng timeout/fallback phù hợp với hợp đồng API.

Sau khi tải giảm, nhóm kiểm tra queue age, job completion lag, connection hold time, heap/direct memory và thời gian drain. Cấu hình chỉ được chấp nhận khi API giữ SLO và backlog nền vẫn hoàn tất trong SLA nghiệp vụ.

## 13. Triển khai trong cùng JVM và khi cần hard isolation

### 13.1. Cùng JVM: logical bulkhead

Trong cùng process, có thể tạo bulkhead bằng:

- Executor và queue riêng.
- Semaphore/concurrency cap riêng.
- Byte budget riêng.
- Connection pool riêng.
- Rate limiter riêng.
- Deadline và retry budget riêng.

Ưu điểm là đơn giản, dễ truyền dữ liệu trong bộ nhớ và không cần giao tiếp giữa process. Nhược điểm là CPU, heap, GC, metaspace, thread stack và một số native allocator vẫn dùng chung. Một memory leak hoặc CPU loop trong background vẫn có thể ảnh hưởng cả JVM.

### 13.2. Process/container riêng: hard boundary mạnh hơn

Nếu batch có thể cấp phát memory lớn, chạy code không tin cậy hoặc dùng CPU kéo dài, cân nhắc chạy trong worker process/container riêng.

Có thể đặt:

- CPU request/limit riêng.
- Memory limit riêng.
- PID/thread limit.
- Network policy và connection quota.
- Disk ephemeral storage quota.
- Restart policy và health check riêng.

Cách này giúp OOM hoặc crash của worker không trực tiếp làm chết JVM phục vụ request. Tuy nhiên, database, broker, object storage và network vẫn có thể là dependency dùng chung. Cần quota và admission control ở các hệ thống đó.

### 13.3. Chọn mức cô lập theo rủi ro

Dùng cùng JVM khi workload đã được kiểm soát, payload bounded và cần chia sẻ object hiệu quả. Dùng process/container riêng khi cần hard memory/CPU boundary, fault containment hoặc khả năng deploy/scale độc lập. Không cần tách hạ tầng chỉ vì hai loại task có tên khác nhau; cần dựa trên mức ảnh hưởng và chi phí thực tế.

## 14. Metrics cần theo dõi

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Request tương tác | Latency p50/p95/p99, SLO success ratio | Xác nhận đường phục vụ người dùng |
| Background | Queue age, completion lag, job duration | Theo dõi độ trễ hoàn tất và backlog |
| Executor | Active workers, queue depth, rejected tasks | Phát hiện nhóm nào chiếm hết worker/queue |
| Memory | Heap, direct memory, outstanding bytes theo class | Phát hiện workload giữ bộ nhớ |
| Database | Pool active/idle/waiters, acquisition latency | Phát hiện tranh chấp connection |
| CPU | CPU usage, throttling, run queue | Xác định contention hoặc quota |
| I/O | Network/disk throughput, pending operations | Phát hiện batch gây nghẽn I/O |
| Retry | Attempts, backoff, exhausted budget | Phát hiện retry amplification |
| Fairness | Wait time theo workload class/tenant | Phát hiện starvation |
| Cleanup | Resource hold time, cancellation lag | Xác nhận tài nguyên được trả đúng hạn |

Dùng label có cardinality giới hạn như workload class, operation class, dependency và instance pool. Không gắn request ID hoặc job ID không giới hạn vào metric label; dùng trace/log correlation cho điều tra cụ thể.

Đừng chỉ nhìn tổng CPU hoặc tổng heap. Nếu có thể, ghi metric riêng theo executor, pool, queue và workload class để xác định nhóm nào tạo áp lực.

## 15. Kiểm thử cô lập và khả năng chịu lỗi

### 15.1. Kiểm thử noisy neighbor

Tạo tải nền cao trong khi duy trì tải tương tác ổn định. Quan sát latency p95/p99, error rate và connection wait của API. Tăng dần background concurrency hoặc payload cho tới khi chạm giới hạn đã cấu hình.

Kết quả cần chứng minh rằng background bị giới hạn/reject/pause trước khi interactive SLO bị phá vỡ.

### 15.2. Kiểm thử pool exhaustion

Làm chậm database hoặc downstream để background worker giữ connection lâu. Xác nhận:

- Pool background chạm giới hạn của nó.
- Pool interactive vẫn còn capacity đã dự trữ.
- Background không thể mở rộng vượt quota.
- Timeout và cancellation trả connection đúng vòng đời.
- Không có transaction hoặc connection bị giữ sau khi task kết thúc.

### 15.3. Kiểm thử memory pressure

Gửi payload lớn hoặc nhiều batch đồng thời. Xác nhận max item size, byte budget và queue capacity được thực thi trước khi heap/container cạn. Kiểm tra cả direct memory, RSS và thời gian release buffer.

Với hard isolation, thử OOM hoặc restart worker trong môi trường kiểm thử để xác nhận process tương tác vẫn phục vụ được.

### 15.4. Kiểm thử shutdown và phục hồi

Khi deploy hoặc shutdown:

- Ngừng nhận job nền mới.
- Drain trong thời gian cho phép hoặc checkpoint job.
- Hủy task đã hết deadline.
- Đóng/rollback tài nguyên theo ownership.
- Để job chưa hoàn tất ở durable queue.
- Xác nhận request tương tác không bị chặn bởi bước drain dài.

Sau khi dependency phục hồi, background worker phải tiếp tục với concurrency/rate đã giới hạn, không tạo một burst retry lớn.

### 15.5. Kiểm thử fairness

Tạo tải từ nhiều tenant hoặc job class. Xác nhận một tenant không chiếm hết queue, connection hoặc byte budget. Đo thời gian chờ tối đa và throughput tối thiểu của từng nhóm theo chính sách.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ tách executor nhưng dùng chung connection pool không giới hạn | Batch vẫn chiếm hết database connection | Phân quota/pool và tính tổng theo replica |
| Dùng queue không giới hạn | Backlog giữ heap vô hạn | Bounded queue, byte budget và deadline |
| Dùng CallerRuns trên event loop | Event loop chạy task nền và bị block | Reject hoặc schedule sang executor phù hợp |
| Coi worker count là CPU reservation | Hai executor vẫn tranh chấp CPU | Cgroup/container hoặc CPU budget thực tế |
| Chia toàn bộ memory cho hai nhóm | Không còn headroom cho GC/runtime | Dành shared reserve và đo RSS |
| Trả byte budget ngay khi dequeue | In-flight payload không được tính | Giữ reservation tới khi xử lý xong |
| Chạy batch với connection/transaction mở lâu | Lock và pool bị giữ | Chia chunk, transaction ngắn |
| Ưu tiên interactive tuyệt đối | Background starvation, backlog tăng mãi | Đặt minimum service rate hoặc lịch chạy |
| Cho mượn phần reserved không thể thu hồi nhanh | Interactive không còn capacity khi burst đến | Chỉ cho mượn tài nguyên có thể nhả an toàn |
| Mỗi replica tự cấu hình quota toàn cục | Tổng tài nguyên vượt capacity khi scale | Tính tổng hoặc dùng distributed quota |
| Retry job nền không giới hạn | Retry storm khi dependency lỗi | Retry budget, backoff, jitter và circuit breaker |
| Tách container nhưng bỏ qua dependency chung | Database/broker vẫn quá tải | Quota tại dependency và admission control |
| Không đo workload class | Không biết nhóm nào gây saturation | Metrics riêng theo class/pool/queue |

## 17. Checklist thiết kế ngân sách tương tác và nền

- [ ] Phân loại workload theo SLO, hậu quả chậm và khả năng defer.
- [ ] Đo latency, throughput, concurrency, payload và resource hold time của từng nhóm.
- [ ] Lập ngân sách CPU, memory, thread, connection, queue và I/O.
- [ ] Dành headroom cho runtime, GC, cleanup và dao động tải.
- [ ] Dùng executor và bounded queue riêng cho hai nhóm khi cần cô lập scheduling.
- [ ] Tránh queue không giới hạn và CallerRuns trên event loop.
- [ ] Giới hạn concurrency theo CPU hoặc dependency bị giữ.
- [ ] Phân quota connection và tính tổng trên mọi replica.
- [ ] Dùng byte budget và max item size cho payload đang chờ/in-flight.
- [ ] Giữ reservation tới khi resource thực sự được giải phóng.
- [ ] Đặt timeout, deadline, retry budget và cancellation riêng theo workload.
- [ ] Có durable queue/checkpoint cho background job cần hoàn tất.
- [ ] Có chính sách pause, defer hoặc reject khi background chạm quota.
- [ ] Đặt fairness/minimum service cho job nền nếu có SLA.
- [ ] Cân nhắc process/container riêng khi cần hard CPU/memory isolation.
- [ ] Theo dõi metric riêng theo workload class.
- [ ] Kiểm thử noisy neighbor, pool exhaustion, memory pressure và shutdown.
- [ ] Xác nhận interactive giữ SLO và background vẫn hoàn tất trong SLA.

## 18. Kết luận

Tách ngân sách tác vụ tương tác với tác vụ nền giúp một batch lớn không chiếm hết worker, connection, queue và bộ nhớ mà request đang chờ cần sử dụng. Cần phân bổ giới hạn theo từng loại tài nguyên, giữ headroom cho runtime và kiểm soát tổng quota trên mọi replica.

Khi thiết kế:

1. Phân loại workload theo SLO và mức độ có thể trì hoãn.
2. Đo resource usage thực tế trước khi chia ngân sách.
3. Tách executor, queue, concurrency và connection pool khi chúng tạo ra điểm tranh chấp.
4. Giới hạn memory bằng max item size, byte budget và ownership rõ ràng.
5. Dùng backpressure để giảm hoặc dừng background khi interactive cần capacity.
6. Dùng process/container riêng khi cần hard isolation cho CPU, memory hoặc fault containment.
7. Theo dõi latency tương tác, backlog nền, saturation và cleanup riêng theo workload.
8. Kiểm thử noisy neighbor và dependency failure trước khi triển khai.

Cô lập hiệu quả khi mỗi nhóm có giới hạn rõ ràng, phần capacity được bảo vệ có thể dự đoán và mọi công việc đã nhận đều có đường hoàn tất, trì hoãn hoặc từ chối có kiểm soát.
