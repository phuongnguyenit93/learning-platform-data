# Chạy dài hạn để phát hiện tài nguyên tăng không giới hạn

Một dịch vụ có thể vượt qua unit test, integration test và cả bài load test ngắn nhưng vẫn suy giảm sau nhiều giờ hoặc nhiều ngày hoạt động. Bộ nhớ được giữ lại sau mỗi request, file descriptor không được đóng, thread tăng dần, cache không có giới hạn, queue tích lũy hoặc file tạm không được dọn có thể khiến tài nguyên tăng theo thời gian. Khi đạt giới hạn của process, container, host hoặc dịch vụ phụ thuộc, hệ thống bắt đầu timeout, restart, từ chối request hoặc mất khả năng phục hồi.

**Kiểm thử chạy dài hạn (soak/endurance test)** duy trì workload đại diện đủ lâu để quan sát vòng đời tài nguyên và phát hiện xu hướng tăng không được kiểm soát. Mục tiêu không chỉ là xem CPU hay memory có cao hay không. Cần xác định tài nguyên nào tăng, tăng trong điều kiện nào, phần tăng có được giải phóng sau khi công việc kết thúc không, mức tăng có tương xứng với lượng dữ liệu/công việc hợp lệ không và liệu tài nguyên có tiến đến giới hạn vận hành hay không.

Một đồ thị tăng rồi giảm theo chu kỳ có thể là hành vi bình thường của garbage collector hoặc cache warm-up. Một đồ thị tăng đều qua nhiều chu kỳ và không trở về vùng ổn định có thể chỉ ra leak hoặc backlog. Vì vậy, phải phân biệt tăng trưởng hợp lệ, tăng trưởng có giới hạn và tăng trưởng không giới hạn trước khi kết luận.

## 1. Mục tiêu của kiểm thử chạy dài hạn

Kiểm thử chạy dài hạn bổ sung cho load test ngắn bằng cách quan sát hành vi theo thời gian. Nó giúp trả lời:

- Bộ nhớ sau garbage collection có ổn định quanh một mức hay tăng dần?
- Số thread, socket, file descriptor và connection có trở về mức nền sau khi tải giảm không?
- Queue và backlog có được xử lý ít nhất nhanh bằng tốc độ phát sinh trong điều kiện bình thường không?
- Cache, map, registry hoặc metric label có tăng cardinality không giới hạn không?
- File log, file tạm, dump và dữ liệu cục bộ có được xoay vòng hoặc xóa đúng không?
- Retry, timer, listener, subscription và scheduled task có được hủy sau khi hoàn tất không?
- Sau nhiều chu kỳ lỗi và phục hồi, tài nguyên có trở lại trạng thái chấp nhận được không?
- SLI/SLO có suy giảm theo thời gian dù throughput đầu vào không đổi không?

Phạm vi cần bám theo mục tiêu của module kiểm thử độ tin cậy: duy trì SLI/SLO, quan sát lỗi phụ thuộc và quá tải, kiểm tra fault injection, failover và khả năng khôi phục. Một bài soak test có giá trị khi nối được xu hướng tài nguyên với hành vi người dùng và bằng chứng vận hành.

## 2. Phân biệt tăng trưởng hợp lệ, tăng trưởng có giới hạn và leak

Không phải mọi mức tăng tài nguyên đều là lỗi. Ứng dụng có thể cần thêm bộ nhớ khi số người dùng, dữ liệu hoặc cache tăng. Điều cần kiểm tra là mức tăng có nằm trong mô hình tài nguyên đã thiết kế và có giới hạn rõ ràng hay không.

| Dạng hành vi | Dấu hiệu | Cách diễn giải |
| --- | --- | --- |
| Warm-up | Bộ nhớ/cache tăng lúc đầu rồi ổn định | Có thể là khởi tạo bình thường |
| Chu kỳ | Tài nguyên tăng khi tải lên rồi giảm khi tải xuống hoặc cleanup | Có thể là hành vi bounded nếu quay về vùng nền |
| Bounded cache | Cardinality tăng đến giới hạn rồi eviction giữ kích thước ổn định | Hành vi có giới hạn nếu dữ liệu bị loại đúng chính sách |
| Tăng theo dữ liệu hợp lệ | Storage tăng tương ứng với số bản ghi hoặc retention | Có thể là tăng trưởng dự kiến; cần kiểm tra capacity và retention |
| Backlog tích lũy | Queue depth/age tăng liên tục vì tốc độ xử lý thấp hơn tốc độ phát sinh | Năng lực không đủ hoặc consumer bị lỗi |
| Leak | Tài nguyên đã hết vòng đời nhưng vẫn được giữ lại | Tăng trưởng không mong muốn |
| Cardinality leak | Map, cache key, metric label hoặc registry tiếp tục thêm giá trị | Số lượng đối tượng/series tăng không giới hạn |
| Resource handle leak | Socket, file descriptor, connection hoặc thread không được giải phóng | Tài nguyên hệ điều hành tăng theo số lần thao tác |

Một leak có thể không làm đường memory tăng tuyến tính. Ví dụ, heap tăng theo từng đợt khi một loại request mới xuất hiện; thread chỉ tăng khi retry; file descriptor tăng sau mỗi lần reconnect. Phải quan sát theo loại tài nguyên và liên hệ với sự kiện tạo/giải phóng.

## 3. Xác định tài nguyên và giới hạn cần theo dõi

Trước khi chạy, lập danh sách tài nguyên có vòng đời trong ứng dụng và phụ thuộc. Không chỉ đo heap:

| Nhóm tài nguyên | Chỉ số nên theo dõi | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Java heap | Used/committed heap, sau GC, allocation rate, GC pause | Live set sau GC tăng qua các chu kỳ |
| Native memory | RSS, direct buffer, metaspace, thread stack, native allocation | RSS tăng dù heap ổn định |
| CPU | Utilization, throttling, time in GC, runnable threads | CPU tăng dần hoặc bị throttling kéo dài |
| Thread/task | Platform thread, virtual thread, executor active/queued, scheduled task | Số lượng tăng mà không có giới hạn hoặc không giảm |
| File descriptor | Open files, sockets, pipes và số handle | Số mở tăng theo request hoặc reconnect |
| Network | Connection, socket state, retransmission, ephemeral port use | TIME_WAIT/CLOSE_WAIT hoặc socket tồn đọng bất thường |
| Connection pool | Active, idle, pending, timeout, create/close rate | Pool cạn hoặc số kết nối vượt dự kiến |
| Queue | Depth, oldest age, enqueue/dequeue rate, retry/dead-letter | Backlog hoặc tuổi message tăng liên tục |
| Cache/registry | Entry count, byte size, eviction, key cardinality | Không có giới hạn hoặc eviction không hoạt động |
| Disk | Log, temp, spool, checkpoint, dump và volume usage | Dung lượng tăng không theo retention |
| External quota | API quota, cloud object, lease, subscription | Tài nguyên ngoài process không được thu hồi |

Đặt giới hạn theo từng lớp: application, container/cgroup, host và dịch vụ phụ thuộc. Một JVM có thể báo heap còn trống nhưng container đã gần giới hạn memory vì direct buffer, native library hoặc thread stack. Ngược lại, heap committed có thể cao nhưng live set sau GC ổn định; không nên kết luận leak chỉ từ committed heap.

## 4. Thiết lập baseline và ngân sách tài nguyên

Baseline cho biết trạng thái trước khi workload dài hạn bắt đầu. Cần ghi:

- Phiên bản ứng dụng, JDK, dependency, image và cấu hình.
- CPU/memory limit, container limit, JVM heap settings và GC.
- Số instance, pool size, thread/executor limit và queue capacity.
- Cache maximum size, TTL, eviction policy và retention.
- Dữ liệu ban đầu, số key/bản ghi và dung lượng volume.
- Workload rate, concurrency, tỷ lệ đọc/ghi và kích thước payload.
- Các tác vụ định kỳ, batch, rotation, backup và cleanup.
- Thời điểm bắt đầu đo và nguồn telemetry.

Ngân sách tài nguyên phải được xác định trước. Ví dụ, một service có memory limit 2 GiB có thể dành ngân sách cho heap, metaspace, direct memory, thread stack, native library và phần dự phòng của runtime. Không dùng toàn bộ memory limit làm heap max.

Tương tự, nếu giới hạn file descriptor là 16.384, cần dành phần cho socket inbound, outbound, file log, file dữ liệu và tài nguyên hệ thống. Số kết nối tối đa phải phù hợp với capacity của database và broker. Những con số này phải lấy từ cấu hình triển khai hoặc yêu cầu vận hành, không lấy ví dụ minh họa làm ngưỡng mặc định.

## 5. Thiết kế workload dài hạn

Workload cần đủ đại diện để kích hoạt vòng đời tài nguyên thật. Một test chỉ gửi cùng một request đơn giản trong nhiều giờ có thể bỏ sót leak chỉ xuất hiện ở một endpoint, loại dữ liệu hoặc nhánh lỗi.

Thiết kế workload nên bao gồm:

- **Tải ổn định:** throughput và concurrency gần mức vận hành thường xuyên để quan sát xu hướng nền.
- **Tải biến thiên:** giờ cao điểm, thấp điểm và burst để kiểm tra tài nguyên tăng/giảm theo tải.
- **Hỗn hợp thao tác:** đọc, ghi, cập nhật, xóa, tìm kiếm, upload hoặc xử lý message theo tỷ lệ thực tế.
- **Dữ liệu tăng dần:** key, tenant, session hoặc bản ghi mới để kiểm tra cache, map và index.
- **Tác vụ định kỳ:** scheduler, batch, token refresh, log rotation, cleanup và checkpoint.
- **Lỗi phụ thuộc có kiểm soát:** timeout, reset kết nối, broker unavailable hoặc API chậm để quan sát retry và cleanup.
- **Giai đoạn nhàn rỗi:** giảm hoặc ngừng tải để kiểm tra tài nguyên có được thu hồi hay backlog có được drain.
- **Chu kỳ phục hồi:** khôi phục dependency, failover hoặc reconnect để phát hiện rò rỉ sau nhiều lần chuyển trạng thái.

Không cần bật mọi loại fault cùng lúc. Trước tiên chạy baseline dài hạn không fault; sau đó thêm từng fault profile hoặc thiết kế ma trận riêng để quy nguyên nhân. Nếu nhiều lỗi được kích hoạt đồng thời, rất khó xác định loại tài nguyên nào tăng do cơ chế nào.

## 6. Chọn thời lượng theo vòng đời tài nguyên

Thời lượng không nên được chọn chỉ vì “chạy qua đêm”. Nó cần bao phủ các chu kỳ có thể tạo hoặc giải phóng tài nguyên:

- Chu kỳ GC và các đợt tải có allocation cao.
- TTL và eviction của cache.
- Thời gian hết hạn token, lease và connection.
- Log rotation, temp cleanup và checkpoint.
- Batch theo giờ/ngày hoặc lịch đối soát.
- Retry/backoff tối đa và circuit breaker recovery.
- Chu kỳ refresh của credential hoặc DNS cache.
- Retention và cleanup của message, object hoặc dữ liệu tạm.

Nếu một cleanup chạy mỗi 24 giờ, test kéo dài 2 giờ không thể xác nhận cleanup đó. Nếu mục tiêu là phát hiện leak tích lũy chậm, cần chạy đủ lâu để mức tăng dự kiến vượt nhiễu đo nhưng vẫn nằm trong giới hạn an toàn.

Nên chia test thành các giai đoạn có mốc:

1. Startup và warm-up.
2. Baseline ổn định.
3. Tải dài hạn.
4. Chu kỳ burst hoặc tác vụ định kỳ.
5. Giai đoạn giảm tải/idle.
6. Fault và recovery nếu nằm trong phạm vi.
7. Drain, cleanup và đo trạng thái cuối.

Ghi rõ thời lượng thực của từng giai đoạn. Không tính warm-up vào cửa sổ steady-state nếu mục tiêu là ước lượng xu hướng sau khi hệ thống đã ổn định.

## 7. Phân biệt heap leak với hành vi garbage collection

Heap thường tăng khi ứng dụng tạo đối tượng rồi giảm khi garbage collector thu hồi. Đồ thị heap used có dạng răng cưa là bình thường trong nhiều ứng dụng. Cần quan sát **live set sau các chu kỳ GC tương đương**, không chỉ điểm cao nhất.

Các dấu hiệu:

- Heap used tăng rồi giảm về vùng tương tự: có thể là allocation churn bình thường.
- Heap sau GC tăng dần qua nhiều chu kỳ với workload và dữ liệu tương đương: nghi ngờ đối tượng bị giữ lại.
- Allocation rate cao nhưng live set ổn định: có thể là áp lực GC, không nhất thiết là leak.
- GC pause và old-generation occupancy tăng: cần điều tra object retention, promotion và khả năng thu hồi.
- Heap ổn định nhưng RSS tăng: có thể là native memory, direct buffer, thread stack hoặc allocator fragmentation.

Để điều tra, có thể thu thập class histogram, heap dump tại các checkpoint tương đương hoặc Java Flight Recorder (JFR). So sánh số lượng và retained size của loại đối tượng qua thời gian. Heap dump có thể chứa dữ liệu nhạy cảm; cần giới hạn quyền truy cập, thời gian lưu và nội dung chia sẻ.

Không ép full GC liên tục trong test chỉ để tạo đồ thị đẹp. Full GC có thể làm thay đổi hành vi hệ thống và che đi tác động thực tế. Chỉ dùng thao tác đó trong một phép đo chẩn đoán có kiểm soát, ghi rõ thời điểm và mục đích.

## 8. Native memory, thread và file descriptor

Một số leak không nằm trong Java heap:

- Direct byte buffer được cấp ngoài heap và giữ tham chiếu lâu hơn dự kiến.
- JNI hoặc native library không giải phóng vùng nhớ.
- Metaspace tăng khi classloader cũ không được thu hồi.
- Thread mới được tạo cho mỗi request hoặc retry nhưng không kết thúc.
- Executor, timer, listener hoặc callback không được shutdown/unregister.
- Socket hoặc file handle không được đóng trong nhánh lỗi.

Nếu heap sau GC ổn định nhưng container RSS tiếp tục tăng, cần đối chiếu native memory và số thread. Với JVM hỗ trợ, Native Memory Tracking (NMT) có thể cung cấp số liệu phân bổ theo nhóm khi được bật phù hợp. Việc bật NMT có overhead và phải được ghi trong cấu hình test.

File descriptor cần đo theo process và loại handle nếu hệ điều hành hỗ trợ. Một số socket ở trạng thái TIME_WAIT có thể tồn tại hợp lệ sau khi đóng kết nối; CLOSE_WAIT kéo dài thường gợi ý ứng dụng chưa đóng socket sau khi peer đã đóng. Cần xem xu hướng, tuổi và trạng thái, không chỉ tổng số socket ở một thời điểm.

## 9. Queue, retry và backlog tăng không giới hạn

Queue tăng liên tục có thể không phải memory leak truyền thống nhưng vẫn là tăng tài nguyên không giới hạn. Nếu tốc độ enqueue lớn hơn tốc độ xử lý trong thời gian dài, backlog, disk spool và tuổi message sẽ tăng cho đến khi đạt giới hạn.

Đo:

- Enqueue rate và completion/dequeue rate.
- Queue depth và tuổi của message cũ nhất.
- Consumer concurrency, lỗi xử lý và retry count.
- Dead-letter count và số message bị poison.
- Thời gian chờ, timeout và số request bị backpressure.
- Dung lượng disk hoặc bộ nhớ dùng cho queue.

Trong tải ổn định, backlog cần ổn định quanh vùng dự kiến hoặc có thể drain sau burst trong thời gian mục tiêu. Nếu backlog tăng tuyến tính dù throughput đầu vào không đổi, năng lực xử lý không theo kịp hoặc consumer đang bị kẹt.

Retry có thể khuếch đại vấn đề. Khi dependency chậm, mỗi request có thể tạo nhiều attempt, timer và bản ghi retry. Cần giới hạn số lần, thời gian retry, concurrency và queue capacity; kiểm tra retry có được xóa khi request kết thúc hoặc deadline hết hạn không.

## 10. Cache, registry và cardinality

Cache và registry thường tăng theo số key, tenant, user, URL hoặc label. Tăng trưởng có thể hợp lệ nếu dữ liệu tăng, nhưng cần có chính sách giới hạn:

- Maximum entry count hoặc byte size.
- TTL hoặc time-to-idle.
- Eviction policy và metric eviction.
- Giới hạn key cardinality.
- Cleanup khi tenant/session/user hết vòng đời.
- Cách xử lý entry không còn được tham chiếu.

Metric label có cardinality cao cũng tiêu thụ memory và disk trong hệ thống telemetry. Không dùng request ID, user ID hoặc giá trị tự do làm label nếu số giá trị không bị giới hạn. Kiểm thử dài hạn nên theo dõi số time series và dung lượng telemetry khi workload tạo nhiều định danh mới.

Một cache có thể đạt hit rate cao nhưng vẫn tăng vô hạn nếu không eviction. Một registry có thể giữ callback hoặc listener sau khi component bị dỡ. Hãy tạo nhiều key/session/subscription theo vòng đời thực, sau đó xác minh số entry trở về giới hạn hoặc giảm sau cleanup.

## 11. Disk, log và file tạm

Disk growth thường bị bỏ sót khi chỉ xem metric JVM. Log, trace, heap dump, core dump, temp file, spool, checkpoint và dữ liệu test có thể làm đầy volume.

Kiểm tra:

- Log rotation theo kích thước/thời gian và retention.
- Xóa file tạm sau khi request/job kết thúc, kể cả khi có exception.
- Dọn multipart upload hoặc file chưa hoàn tất.
- Retention cho trace, audit và dữ liệu debug.
- Giới hạn dung lượng spool và dead-letter.
- Cleanup checkpoint cũ sau khi checkpoint mới được xác nhận.
- Volume usage và inode count nếu nền tảng có giới hạn inode.

Không xóa file log hoặc dữ liệu bằng script ngoài ứng dụng trong lúc test nếu đó không phải hành vi vận hành thật. Bài test nên xác minh chính sách rotation/cleanup của hệ thống. Nếu cần dọn môi trường sau test, ghi riêng thao tác teardown để không nhầm với cleanup tự động của sản phẩm.

## 12. Đo xu hướng và phát hiện tăng trưởng không giới hạn

Một ảnh chụp metric tại thời điểm cuối không đủ để kết luận. Cần lưu chuỗi thời gian và đánh giá xu hướng:

1. Chia workload thành các cửa sổ có điều kiện tương đương.
2. Ghi median, p95 hoặc mức sau GC cho từng cửa sổ tùy loại tài nguyên.
3. Tính độ dốc tăng theo thời gian hoặc theo số thao tác.
4. So sánh với giai đoạn warm-up và baseline.
5. Kiểm tra tài nguyên sau giai đoạn idle/cleanup.
6. Ước lượng thời gian đến giới hạn nếu xu hướng dương tiếp tục.

Ví dụ, nếu RSS tăng trung bình 12 MiB mỗi giờ trong steady-state và headroom còn 600 MiB, phép chiếu tuyến tính đơn giản cho thấy khoảng 50 giờ đến headroom bằng không. Đây chỉ là cảnh báo định hướng; tốc độ có thể thay đổi theo workload, GC, fragmentation hoặc cache eviction. Không dùng phép chiếu đơn giản như dự báo chắc chắn.

Có thể dùng hồi quy tuyến tính cho một đoạn steady-state nếu quan hệ gần tuyến tính và residual không có cấu trúc rõ. Với dữ liệu có chu kỳ, dùng cửa sổ theo chu kỳ hoặc mô hình có thành phần mùa vụ. Nếu xuất hiện bước nhảy, hãy xác định sự kiện tương ứng thay vì ép toàn bộ chuỗi vào một đường thẳng.

Các dấu hiệu cần đánh giá cùng nhau:

- Độ dốc dương kéo dài qua nhiều cửa sổ.
- Không quay về vùng nền sau idle hoặc cleanup.
- Số lượng đối tượng/handle tăng tương ứng với số thao tác đã hoàn tất.
- SLI xấu dần hoặc headroom giảm đều.
- Sự tăng trưởng lặp lại sau mỗi lần fault/recovery.

Không kết luận leak chỉ từ một điểm tăng đột biến. Xác minh dữ liệu telemetry, restart ngoài kế hoạch, thay đổi tải, scale event và tác vụ định kỳ trước khi quy nguyên nhân.

## 13. Thiết kế checkpoint và bằng chứng

Checkpoint giúp so sánh trạng thái tài nguyên ở các mốc tương đương. Mỗi checkpoint nên ghi:

- Timestamp và phase của test.
- Release, config, JDK, image và dependency version.
- Workload rate, concurrency, số request/message hoàn tất và dữ liệu đã tạo.
- Heap used/committed và live set sau GC nếu có.
- RSS/container memory, native memory, thread và file descriptor.
- Connection pool, queue, cache entry và disk usage.
- CPU, GC pause, latency, throughput và error rate.
- Sự kiện fault, failover, retry, cleanup và deployment.

Đặt checkpoint ở cuối warm-up, đầu steady-state, các mốc định kỳ, sau burst, sau idle, sau recovery và cuối test. Cùng một quy tắc lấy mẫu giúp so sánh có ý nghĩa.

Log và metric nên có Run ID/Experiment ID. Không gắn ID duy nhất vào metric label nếu làm tăng cardinality; giữ ID trong log hoặc trace. Lưu histogram hoặc phân vị theo cửa sổ cùng dữ liệu thô cần thiết cho điều tra, theo chính sách retention.

## 14. Quy trình thực hiện soak test

Một quy trình tổng quát:

1. Xác định tài nguyên có nguy cơ tăng, giới hạn vận hành và SLI/SLO liên quan.
2. Chọn workload, dữ liệu, chu kỳ tác vụ và thời lượng theo vòng đời cần bao phủ.
3. Cố định release, config, JDK, image và dependency version.
4. Kiểm tra telemetry, alert, dashboard và điều kiện dừng trước khi bắt đầu.
5. Chạy warm-up; ghi checkpoint và loại giai đoạn này khỏi phân tích steady-state nếu phù hợp.
6. Chạy tải ổn định đủ lâu, thu thập checkpoint định kỳ.
7. Thêm burst, idle hoặc tác vụ định kỳ theo lịch test.
8. Nếu có fault injection, thực hiện từng fault profile có giới hạn và ghi thời điểm.
9. Khôi phục dependency; kiểm tra retry, pool, queue và resource handle được dọn đúng.
10. Giảm tải hoặc dừng đầu vào; quan sát drain, cleanup và trạng thái tài nguyên cuối.
11. Đối chiếu xu hướng, độ dốc, headroom, SLI/SLO và các giới hạn còn lại.
12. Lưu log, metric, cấu hình và bằng chứng đủ để tái hiện.

Không restart ứng dụng giữa bài test nếu mục tiêu là phát hiện tài nguyên tích lũy trong cùng process. Nếu restart là một phần kịch bản, hãy ghi rõ vì restart có thể che leak và reset bộ đếm.

## 15. Điều kiện dừng an toàn

Soak test có thể gây cạn tài nguyên nếu để leak chạy đến khi process hoặc host sập. Đặt điều kiện dừng tự động trước khi chạy:

- Memory hoặc disk vượt ngưỡng bảo vệ.
- File descriptor, thread hoặc connection tiến gần giới hạn.
- Queue age/backlog vượt mức tối đa cho phép.
- Error rate, timeout hoặc latency vượt hard limit.
- Database, broker hoặc dịch vụ dùng chung bị ảnh hưởng ngoài phạm vi.
- Telemetry mất đủ lâu khiến không thể quan sát an toàn.
- Thời lượng tối đa hoặc ngân sách test đã hết.

Điều kiện dừng phải có người chịu trách nhiệm, cách giảm tải, cách ngắt fault và cách thu thập bằng chứng. Dừng an toàn không có nghĩa test pass; nếu dừng do tài nguyên tăng đến ngưỡng, đó có thể là failure hoặc inconclusive tùy tiêu chí đã định.

## 16. Ví dụ: phát hiện listener không được hủy

Giả sử mỗi lần người dùng mở một phiên theo dõi, ứng dụng đăng ký một listener vào event bus. Khi phiên đóng, listener đáng lẽ phải được gỡ. Một lỗi ở nhánh timeout khiến callback không được unregister.

Trong test ngắn, số phiên ít nên memory tăng không đáng kể. Trong soak test:

1. Tạo và đóng phiên theo tốc độ ổn định.
2. Ghi số listener đã đăng ký và đã gỡ.
3. Theo dõi listener count, heap live set và số callback được giữ.
4. Sau mỗi cửa sổ, so sánh số phiên đã kết thúc với listener còn tồn tại.
5. Chạy một giai đoạn idle để xác minh cleanup.

Nếu số listener còn lại tăng theo số phiên đã đóng, đây là bằng chứng mạnh cho resource retention. Heap dump có thể cho thấy đường tham chiếu từ registry đến callback và đối tượng session. Sau sửa, chạy lại cùng workload và xác minh số listener quay về vùng nền.

## 17. Ví dụ: queue tăng dù request vẫn thành công

Một API nhận sự kiện và trả HTTP 202 ngay khi đưa message vào queue. Consumer xử lý chậm hơn tốc độ enqueue. Trong load test 10 phút, queue chỉ tăng nhẹ; trong soak test 8 giờ, queue depth và oldest message age tăng liên tục.

Điều tra cần so sánh enqueue rate với completion rate, consumer lag, retry và lỗi downstream. Nếu API success rate vẫn cao nhưng queue age vượt mục tiêu, dịch vụ chưa đáp ứng mục tiêu nghiệp vụ. Có thể cần backpressure, giới hạn nhận mới, tăng năng lực consumer hoặc sửa lỗi khiến consumer bị kẹt.

Sau khi dừng tải, quan sát queue có drain không và mất bao lâu. Nếu queue không giảm, kiểm tra poison message, retry loop, consumer deadlock hoặc giới hạn downstream. Ghi rõ message nào đã hoàn tất, đang chờ và bị dead-letter để bảo đảm không mất hoặc xử lý trùng.

## 18. Ma trận tình huống cần kiểm tra

| Tình huống | Cách tạo | Bằng chứng mong đợi |
| --- | --- | --- |
| Heap retention | Tạo/đóng đối tượng theo workload dài hạn | Live set sau GC ổn định hoặc có xu hướng được giải thích |
| Native memory growth | Tạo nhiều buffer hoặc gọi native path hợp lệ | RSS/NMT không tăng vô hạn; native resource được giải phóng |
| Thread leak | Tạo task, timeout hoặc retry lặp lại | Thread/task count có giới hạn và giảm sau cleanup |
| File descriptor leak | Mở/đóng file và socket qua request | Open handle không tăng liên tục; nhánh lỗi cũng đóng tài nguyên |
| Connection leak | Tạo tải DB và lỗi giữa transaction | Pool active/pending trở về vùng bình thường |
| Queue backlog | Enqueue nhanh hơn hoặc làm consumer chậm có kiểm soát | Backpressure, backlog và queue age tuân theo giới hạn |
| Cache cardinality | Tạo nhiều key/session/tenant | Max size, TTL và eviction giữ cache trong ngân sách |
| Metric cardinality | Tạo nhiều request ID hoặc label value | Số time series không tăng theo định danh không giới hạn |
| Disk growth | Tạo log, temp và spool trong nhiều chu kỳ | Rotation, retention và cleanup giữ volume trong ngân sách |
| Retry accumulation | Làm dependency timeout theo đợt | Retry có giới hạn; timer và request chờ được dọn |
| Cleanup theo lịch | Chạy qua một hoặc nhiều chu kỳ scheduler | Tài nguyên hết vòng đời được thu hồi đúng lúc |
| Fault/recovery lặp lại | Lặp restart, reconnect hoặc failover có kiểm soát | Không có tăng trưởng tích lũy sau mỗi chu kỳ |

Mỗi kịch bản cần có workload, thời lượng, ngưỡng, điều kiện dừng và tiêu chí pass/fail. Chỉ dùng một loại tài nguyên làm đại diện nếu có bằng chứng nó bao phủ đúng rủi ro; thường cần kết hợp nhiều tín hiệu.

## 19. Tiêu chí đánh giá kết quả

Một bài soak test có thể được đánh giá theo các nhóm:

**Tính ổn định tài nguyên**

- Tài nguyên có giới hạn ổn định hoặc tăng theo mô hình đã dự kiến.
- Không có xu hướng dương kéo dài sau khi đã loại warm-up và chu kỳ hợp lệ.
- Sau idle/cleanup, tài nguyên quay về vùng nền hoặc mức được định nghĩa.
- Headroom còn đủ cho tải mục tiêu và biến động dự kiến.

**Hành vi phục vụ**

- SLI/SLO duy trì trong ngưỡng suốt cửa sổ kiểm thử.
- Latency và error rate không suy giảm theo thời gian.
- Queue và backlog không tích lũy ngoài giới hạn.
- Retry, timeout và circuit breaker không tạo vòng lặp khuếch đại.

**Khả năng phục hồi**

- Sau lỗi phụ thuộc, resource handle cũ được giải phóng.
- Pool, worker, queue và cache trở lại trạng thái hoạt động.
- Nhiều chu kỳ fault/recovery không tạo tăng trưởng tích lũy.
- Dữ liệu và công việc được đối soát đúng.

Nếu telemetry thiếu, test bị dừng do hạ tầng ngoài phạm vi hoặc thời lượng chưa bao phủ chu kỳ cần thiết, kết quả có thể là inconclusive. Không đánh dấu pass chỉ vì không thấy crash.

## 20. Những sai lầm thường gặp

- Chạy lâu nhưng workload không đại diện và không kích hoạt vòng đời tài nguyên thật.
- Dùng heap committed thay cho live set sau GC để kết luận leak.
- Bỏ qua native memory, thread, socket, file descriptor và disk.
- Coi cache tăng là leak mà không kiểm tra giới hạn/eviction.
- Không theo dõi queue age và completion rate.
- Restart process giữa bài test, làm mất dấu tài nguyên tích lũy.
- Không có baseline hoặc checkpoint nên không tính được xu hướng.
- Gộp warm-up, burst và steady-state vào một đường xu hướng.
- Dùng hồi quy tuyến tính cho chuỗi có chu kỳ hoặc điểm gãy mà không kiểm tra.
- Không có điều kiện dừng, làm test ảnh hưởng host hoặc dependency dùng chung.
- Chỉ kiểm tra tài nguyên cuối cùng, bỏ qua giai đoạn tăng và phục hồi.
- Coi test không crash là pass dù headroom đã gần cạn hoặc SLO suy giảm.

## 21. Checklist kiểm thử chạy dài hạn

- [ ] Tài nguyên và giới hạn theo process, container, host và dependency được liệt kê.
- [ ] Baseline, ngân sách tài nguyên và SLI/SLO được xác định trước.
- [ ] Workload bao phủ thao tác, dữ liệu, burst, idle và tác vụ định kỳ.
- [ ] Thời lượng bao phủ các chu kỳ TTL, cleanup, rotation, retry và batch liên quan.
- [ ] Warm-up được tách khỏi cửa sổ steady-state.
- [ ] Heap live set, native memory, RSS, thread, FD, socket và pool được theo dõi.
- [ ] Queue, cache, registry, metric cardinality và disk được theo dõi.
- [ ] Checkpoint và Run ID cho phép so sánh các giai đoạn tương đương.
- [ ] Xu hướng được đánh giá cùng workload, chu kỳ và sự kiện thay đổi.
- [ ] Giai đoạn idle/cleanup xác minh tài nguyên hết vòng đời được thu hồi.
- [ ] Fault/recovery lặp lại không tạo tăng trưởng tích lũy.
- [ ] Điều kiện dừng an toàn và người chịu trách nhiệm được xác định.
- [ ] SLI/SLO, headroom và bằng chứng dữ liệu được đối chiếu.
- [ ] Giới hạn của thời lượng và telemetry được nêu trong báo cáo.

Kiểm thử chạy dài hạn có giá trị khi chứng minh được tài nguyên ổn định theo thời gian dưới workload đại diện, hoặc chỉ ra rõ tài nguyên nào đang tăng và vì sao. Hãy đo cả heap lẫn native/system resource, quan sát queue/cache/disk, đi qua các chu kỳ cleanup và fault recovery, rồi đối chiếu xu hướng với headroom và SLI/SLO. Như vậy, nhóm có thể phát hiện sớm leak và backlog trước khi chúng trở thành sự cố ảnh hưởng người dùng.
