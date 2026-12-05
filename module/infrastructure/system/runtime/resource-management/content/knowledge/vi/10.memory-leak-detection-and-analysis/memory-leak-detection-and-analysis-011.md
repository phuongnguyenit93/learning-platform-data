# Xác minh bản sửa bằng kiểm thử kéo dài và xu hướng sau GC

## Vì sao một lần chạy thành công chưa chứng minh memory leak đã được sửa?

Một bản sửa có thể làm heap giảm ngay sau khi khởi động lại nhưng vẫn còn giữ object theo thời gian. Leak có thể chỉ xuất hiện sau nhiều request, nhiều lần tạo/hủy session, redeploy, reconnect hoặc khi một nhánh lỗi xảy ra. Ngược lại, heap tăng trong giai đoạn warm-up hoặc khi cache được lấp đầy chưa chắc là leak. Một snapshot trước và sau khi sửa không đủ để phân biệt các trường hợp này.

Muốn xác minh bản sửa, cần chạy workload kéo dài với điều kiện có thể lặp lại, quan sát bộ nhớ sau các chu kỳ GC tương đương, theo dõi số lượng object và tài nguyên theo thời gian, đồng thời so sánh với baseline hoặc phiên bản chưa sửa. Điều quan trọng là xu hướng của **live set sau GC** và khả năng quay về mức ổn định sau khi tải giảm, không phải chỉ nhìn heap peak trong lúc request đang chạy.

Trong quản lý runtime, một bản sửa leak chỉ đáng tin khi hệ thống xử lý được workload đại diện trong thời gian đủ dài, queue và pool trở về trạng thái bình thường, bộ nhớ sau GC không tiếp tục tăng ngoài mức tăng hợp lệ đã giới hạn, và các chỉ số latency/GC/native/container vẫn nằm trong ngưỡng vận hành.

## 1. Phân biệt leak với các dạng tăng bộ nhớ hợp lệ

### 1.1. Memory leak là gì trong ứng dụng Java?

Trong Java, GC thu hồi object không còn reachable từ GC roots. Một memory leak thường xảy ra khi ứng dụng giữ tham chiếu tới object lâu hơn nhu cầu nghiệp vụ, khiến object vẫn reachable dù không còn hữu ích.

Ví dụ, request đã hoàn tất nhưng object vẫn bị giữ bởi:

- Một `static Map` hoặc cache không có giới hạn/eviction.
- Listener, callback hoặc subscription không được unregister.
- `ThreadLocal` trên worker thread sống lâu giữ request context.
- Queue giữ task hoặc payload đã hết hạn.
- Session, connection registry hoặc map theo user không xóa entry.
- Classloader cũ bị giữ bởi thread, static reference hoặc thư viện.
- Future/callback không hoàn tất nhưng vẫn giữ object graph.

### 1.2. Không phải mọi xu hướng tăng đều là leak

| Hiện tượng | Dấu hiệu thường gặp | Cách phân biệt |
|---|---|---|
| Warm-up | Heap/class/code cache tăng rồi chậm lại | Theo dõi sau khi JIT, class loading và pool khởi tạo ổn định |
| Cache lấp đầy | Cache entries/size tăng rồi chạm giới hạn | Xác nhận có max size, TTL/eviction và số entry ổn định |
| Allocation churn | Allocation rate cao, GC thường xuyên nhưng heap sau GC tương đối ổn định | JFR allocation profile và GC logs |
| Backlog | Heap tăng cùng queue depth và tuổi item | Theo dõi queue drain sau khi giảm tải |
| Working set tăng hợp lệ | Tăng theo số session/user/dữ liệu đang hoạt động | Đo theo tải và quy mô nghiệp vụ; kiểm tra chính sách retention |
| Memory leak | Live set hoặc tài nguyên giữ lại tăng qua các chu kỳ tương đương mà không có giới hạn hợp lệ | So sánh heap sau GC, object count, dominator/reference chain và workload cycle |
| Native allocator giữ arena | RSS không giảm ngay dù task đã kết thúc | Đối chiếu NMT, native allocator metrics, pool active/idle và cgroup |

### 1.3. Leak thường biểu hiện qua xu hướng, không chỉ một giá trị

Một heap snapshot ở mức 600 MiB không cho biết có leak hay không. Nếu heap sau GC giữ ổn định quanh 600 MiB sau warm-up, có thể đó là live set hợp lệ. Nếu heap sau GC tăng 600 → 650 → 700 → 750 MiB sau mỗi chu kỳ có cùng số request và cùng số user hoạt động, cần điều tra object retention.

Hãy xem đồng thời:

- Heap used trước và sau GC.
- Old-generation occupancy hoặc chỉ số live set phù hợp với collector.
- Allocation rate và GC frequency/pause.
- Số object/entry theo class hoặc subsystem.
- Queue depth, session count, cache size, listener count và pool active/idle.
- RSS/cgroup memory nếu nghi ngờ native/off-heap leak.

## 2. Thiết kế soak test có thể lặp lại

Soak test là kiểm thử tải kéo dài để quan sát hành vi khi ứng dụng chạy lâu. Một soak test hữu ích cần kiểm soát được workload, dữ liệu, thời gian, concurrency và trạng thái hệ thống.

### 2.1. Xác định giả thuyết trước khi chạy

Viết giả thuyết có thể kiểm chứng, ví dụ:

> Sau khi sửa việc giữ listener, số listener còn đăng ký sau mỗi chu kỳ tạo/hủy subscription sẽ quay về baseline; heap sau GC và số object listener không còn tăng theo số chu kỳ.

Hoặc:

> Sau khi sửa cleanup `ThreadLocal`, mỗi request kết thúc không còn giữ request context trên worker thread; live set sau GC ổn định khi chạy tải cố định.

Giả thuyết nên chỉ rõ:

- Subsystem hoặc loại object/tài nguyên bị nghi leak.
- Hành động lặp lại có thể kích hoạt leak.
- Metric xác nhận leak trước khi sửa.
- Metric mong đợi sau khi sửa.
- Điều kiện tải và thời gian cần kiểm thử.

### 2.2. Dùng workload đại diện và cố định dữ liệu

Chọn request mix gần production, bao gồm cả đường thành công, lỗi, timeout, cancel, reconnect, login/logout hoặc create/destroy resource nếu các đường này liên quan đến leak. Giữ ổn định:

- Phiên bản JDK, GC, JVM flags và container limits.
- Phiên bản ứng dụng và thư viện.
- Số user/session, request rate, concurrency và kích thước payload.
- Dữ liệu đầu vào hoặc seed để các lượt thử có thể so sánh.
- Cấu hình cache, pool, queue, timeout và retry.

Không chạy một lượt với payload nhỏ rồi so với lượt khác có payload lớn. Nếu cần kiểm tra nhiều kích thước, tách thành các profile riêng và ghi rõ.

### 2.3. Các pha của một soak test

```mermaid
flowchart TD
    A[Chuẩn bị môi trường và dữ liệu] --> B[Khởi động ứng dụng]
    B --> C[Warm-up JIT, class loading, pool, cache]
    C --> D[Lấy baseline sau warm-up]
    D --> E[Chạy workload lặp ở tải cố định]
    E --> F[Drain queue và kết thúc session/task]
    F --> G[Chờ chu kỳ GC/reclamation tương đương]
    G --> H[Đo heap sau GC, object count và resource count]
    H --> I{Đã đủ số chu kỳ/thời gian?}
    I -->|Chưa| E
    I -->|Đủ| J[So sánh trend, baseline và ngưỡng]
    J --> K[Đạt / cần điều tra / rollback]
```

Một chu kỳ có thể là: tạo session → xử lý một số request → đóng session → drain task → xác nhận listener/connection/queue đã kết thúc → đo trạng thái sau GC. Với ứng dụng không có ranh giới chu kỳ rõ ràng, chia thời gian chạy thành các cửa sổ có tải và trạng thái tương đương.

### 2.4. Warm-up trước khi lấy baseline

Warm-up nên đủ để:

- JIT biên dịch các method nóng.
- Class loading và proxy generation chính ổn định.
- Connection pool, HTTP client, buffer pool và worker pool đạt trạng thái dự kiến.
- Cache nghiệp vụ đạt mức dữ liệu nền đại diện.
- Các thread nền và scheduler đã được tạo.

Không lấy snapshot ngay sau khi process khởi động làm baseline chính. Nếu ứng dụng có cache chủ động tăng theo số tenant hoặc user, phải warm-up với quy mô đại diện và ghi rõ mức cache đó.

## 3. Đo xu hướng bộ nhớ sau GC

### 3.1. Vì sao cần nhìn sau GC?

Heap used trước GC bao gồm cả object tạm thời chưa được thu hồi. Một đợt request lớn có thể tạo nhiều object rồi GC thu hồi chúng sau khi request kết thúc. Nếu chỉ nhìn heap peak, ta có thể nhầm allocation burst với leak.

Heap sau GC gần với lượng object còn sống tại thời điểm đo hơn. Khi workload và trạng thái ứng dụng tương đương, xu hướng heap sau GC tăng liên tục là tín hiệu đáng điều tra.

Tuy nhiên, “sau GC” không phải một thời điểm thống nhất trên mọi collector. G1 có chu kỳ young, concurrent marking và mixed collection; ZGC/Shenandoah có cơ chế concurrent reclamation; collector và phiên bản JDK khác nhau có cách báo occupancy khác nhau. Hãy dùng cùng collector/cấu hình trong các lượt so sánh và xác định một mốc đo tương đương, chẳng hạn sau khi chu kỳ thu hồi old generation hoàn tất hoặc sau một khoảng ổn định đã định nghĩa.

Không gọi `System.gc()` sau mỗi chu kỳ trong production để ép số liệu đẹp. Explicit GC có thể bị tắt, được xử lý khác nhau theo collector và làm thay đổi hành vi đang muốn đo. Trong môi trường kiểm thử cô lập, có thể dùng thao tác GC chẩn đoán nếu đã hiểu tác động và ghi rõ điều kiện; kết luận cuối vẫn cần được xác nhận với cấu hình vận hành thực tế.

### 3.2. Heap after GC và live set

Theo dõi heap used sau các mốc GC tương đương. Ví dụ:

| Chu kỳ | Heap peak | Heap sau GC | Session active | Cache entries | Listener còn đăng ký |
|---:|---:|---:|---:|---:|---:|
| Baseline | 780 MiB | 420 MiB | 500 | 20.000 | 500 |
| 1 | 860 MiB | 425 MiB | 500 | 20.000 | 500 |
| 2 | 910 MiB | 427 MiB | 500 | 20.000 | 500 |
| 3 | 890 MiB | 426 MiB | 500 | 20.000 | 500 |
| 4 | 920 MiB | 428 MiB | 500 | 20.000 | 500 |

Trong ví dụ minh họa, heap peak dao động theo allocation nhưng heap sau GC ổn định quanh 425–428 MiB. Nếu listener count cũng ổn định theo số session active, chưa có dấu hiệu leak từ hai chỉ số đó.

Nếu heap sau GC lần lượt là 420, 455, 490, 525 MiB trong khi session, cache và workload không đổi, đó là xu hướng tăng cần điều tra. Cần xác định class nào tăng và object được giữ bởi reference chain nào trước khi kết luận.

### 3.3. Tốc độ tăng và lượng tăng trên mỗi chu kỳ

Có thể tính mức tăng live set giữa hai chu kỳ:

\[
\Delta H_k=H_{afterGC,k}-H_{afterGC,k-1}
\]

Và ước lượng slope theo thời gian:

\[
s_H=\frac{H_{afterGC,last}-H_{afterGC,first}}{t_{last}-t_{first}}
\]

Nếu workload được mô tả bằng số chu kỳ hoặc số request, có thể tính retained bytes trên mỗi chu kỳ/request:

\[
r=\frac{H_{afterGC,last}-H_{afterGC,first}}{completedOperations}
\]

Đây là chỉ số sàng lọc, không phải bằng chứng leak tự thân. Cần xét dao động GC, cache warm-up, số session active, dữ liệu nghiệp vụ được giữ hợp lệ và sai số đo. Dùng nhiều điểm dữ liệu, đường trend và cửa sổ đủ dài thay vì chỉ so hai snapshot.

### 3.4. So sánh cùng trạng thái nghiệp vụ

Heap sau GC có thể tăng hợp lệ nếu số user active, cache entries hoặc dữ liệu được lưu tăng. Để so sánh chính xác, hãy chuẩn hóa theo trạng thái nghiệp vụ:

- Cùng số session/user active.
- Cùng số cache entries hoặc cùng working set.
- Cùng số task đang chạy và queue đã drain.
- Cùng số subscription/listener dự kiến.
- Cùng số connection lease đang được mượn.

Nếu không thể tạo trạng thái giống hệt, hãy ghi các biến này và giải thích phần tăng tương ứng. Không gọi một live set lớn hơn là leak chỉ vì nó lớn hơn baseline khi hệ thống đang giữ nhiều dữ liệu hợp lệ hơn.

## 4. Kiểm thử trước/sau bản sửa

### 4.1. Dùng baseline control

Khi có thể, chạy hai phiên bản:

- **Control**: phiên bản trước khi sửa hoặc một build tái hiện leak.
- **Candidate**: phiên bản đã áp dụng bản sửa.

Chạy cùng JDK, JVM flags, container limit, dữ liệu, request mix, concurrency và thời gian. Nếu control có xu hướng tăng còn candidate ổn định trong cùng điều kiện, bằng chứng mạnh hơn so với chỉ quan sát candidate một lần.

Nếu phiên bản cũ không thể chạy an toàn, có thể dùng workload tái hiện leak trên môi trường cô lập, hoặc tạo test harness tập trung vào lifecycle đã được sửa. Ghi rõ giới hạn khi không có control trực tiếp.

### 4.2. Lặp nhiều chu kỳ lifecycle

Leak thường gắn với một hành động tạo/hủy. Hãy lặp hành động đó đủ nhiều lần:

- Tạo và đóng request/session.
- Register rồi unregister listener.
- Tạo rồi cancel/complete future.
- Mở rồi đóng file/socket/connection.
- Tạo rồi shutdown executor hoặc scheduler.
- Load rồi unload plugin/classloader.
- Tạo rồi dispose subscription/stream.

Sau mỗi chu kỳ, xác nhận số resource còn hoạt động bằng đúng mức kỳ vọng. Ví dụ, nếu mỗi chu kỳ tạo 100 subscription rồi đóng tất cả, listener count phải quay về baseline sau khi callback completion và cleanup hoàn tất.

### 4.3. Kiểm thử đường lỗi

Không chỉ chạy happy path. Bản sửa cleanup cần được thử với:

- Exception giữa chừng khi đang xử lý.
- Timeout khi chờ dependency.
- Cancellation trước khi task chạy và trong lúc task chạy.
- Executor reject khi queue đầy.
- Connection reset hoặc response body đọc dở.
- Retry và shutdown trong lúc có request đang chạy.
- Một phần resource khởi tạo thành công, phần tiếp theo thất bại.

Nhiều leak chỉ xảy ra ở error path vì cleanup nằm sau đoạn code có thể ném exception. Soak test nên có tỷ lệ lỗi có kiểm soát nếu lỗi đó thuộc workload production.

## 5. Dùng heap dump để xác minh object retention

### 5.1. Khi nào cần heap dump?

Nếu heap after GC tăng qua nhiều chu kỳ, hãy lấy heap dump ở các mốc so sánh được, chẳng hạn sau warm-up và sau khi trend tăng rõ. Heap dump giúp trả lời:

- Class nào chiếm nhiều shallow/retained heap?
- Số instance của class nào tăng qua các snapshot?
- Object nào giữ cả một object graph lớn?
- Đường tham chiếu nào nối object nghi leak với GC root?
- Collection, static field, thread local, listener registry hoặc queue nào đang giữ object?

Heap dump có thể rất lớn, làm tăng I/O và tiêu thụ dung lượng đĩa; thao tác tạo dump có thể ảnh hưởng latency hoặc dừng ứng dụng tùy JVM/công cụ. Chỉ lấy trong môi trường và thời điểm đã đánh giá, bảo đảm đủ dung lượng lưu trữ và quyền truy cập file dump.

### 5.2. Class histogram

`jcmd` có thể lấy class histogram để xem số instance và tổng shallow bytes theo class:

```bash
jcmd <pid> GC.class_histogram
```

Histogram hữu ích để sàng lọc class tăng bất thường, nhưng không cho biết đầy đủ retained size hoặc reference chain. Một class có nhiều instance chưa chắc leak nếu số lượng tương ứng với tải hoặc cache hợp lệ.

`GC.class_histogram` có impact cao và có thể yêu cầu full GC tùy tùy chọn/JDK. Kiểm tra `jcmd <pid> help GC.class_histogram` trên đúng JDK, tránh chạy liên tục trong production và ghi lại việc lệnh có thể làm thay đổi trạng thái heap dùng để đo.

### 5.3. Heap dump và dominator tree

Có thể tạo heap dump trong môi trường được kiểm soát:

```bash
jcmd <pid> GC.heap_dump /path/to/heap-after-cycle.hprof
```

Mở file bằng Eclipse Memory Analyzer (MAT), VisualVM hoặc công cụ tương đương. Xem:

- **Dominator tree**: object nào thống trị và giữ lại lượng heap lớn.
- **Retained size**: lượng heap có thể được giải phóng nếu object đó không còn được giữ.
- **Path to GC roots**: chuỗi tham chiếu khiến object vẫn reachable.
- **Histogram**: số instance và shallow size theo class.
- **Leak suspects**: các nhóm object có dấu hiệu giữ bộ nhớ bất thường để điều tra tiếp.

Shallow size là kích thước bản thân object; retained size bao gồm object mà nó giữ độc quyền qua reference graph theo cách phân tích của công cụ. Khi tìm leak, retained size và đường tới GC roots thường có giá trị hơn việc chỉ nhìn object lớn nhất.

Lệnh `GC.heap_dump` có impact cao và mặc định có thể yêu cầu full GC trước khi dump; tùy chọn `-all` thay đổi phạm vi object được ghi. Kiểm tra `jcmd <pid> help GC.heap_dump` trên đúng JDK, cân nhắc pause và dung lượng file, đồng thời ghi rõ tùy chọn đã dùng để các snapshot có thể so sánh được.

### 5.4. So sánh hai heap dump

Khi so sánh snapshot trước và sau bản sửa:

1. Lấy snapshot sau warm-up ở cùng trạng thái nghiệp vụ.
2. Chạy cùng số chu kỳ lifecycle hoặc cùng lượng công việc.
3. Drain queue và chờ mốc GC/reclamation tương đương.
4. Lấy snapshot thứ hai.
5. So sánh số instance, retained size và reference chain của class nghi vấn.
6. Xác nhận object cũ đã biến mất hoặc số lượng quay về mức hợp lệ.

Nếu class count giảm nhưng retained size vẫn tăng, có thể một số instance còn giữ graph lớn hơn. Nếu số instance tăng nhưng mỗi instance nhỏ và số lượng gắn với user/session active, cần đánh giá theo quy mô nghiệp vụ.

## 6. Dùng JFR và GC logs trong soak test

### 6.1. JFR allocation và old object samples

Java Flight Recorder có thể ghi allocation, GC, thread, class loading và một số sự kiện về object sống lâu tùy JDK/settings. JFR giúp xác định:

- Method nào tạo nhiều object.
- Allocation rate thay đổi theo thời gian ra sao.
- Class nào được cấp phát thường xuyên.
- Thread nào giữ hoạt động hoặc bị block.
- Object sample nào còn sống lâu và có thể cần kiểm tra reference path.

Old Object Sample có thể hữu ích để tìm object sống lâu, nhưng là dữ liệu sampling và phụ thuộc cấu hình/JDK. Không coi một sample là bằng chứng đầy đủ; kết hợp heap dump để xác nhận dominator và GC root.

Ví dụ khởi động một bản ghi JFR có thời lượng:

```bash
jcmd <pid> JFR.start name=memory-soak settings=profile duration=30m filename=/path/to/memory-soak.jfr
```

Cú pháp và tùy chọn chi tiết phụ thuộc JDK. Profile settings có overhead; với soak test dài, hãy chọn recording duration, event và sampling phù hợp để không làm thay đổi đáng kể workload.

### 6.2. GC logs

Với JDK hiện đại, có thể bật unified logging:

```bash
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
```

Theo dõi:

- Tần suất và thời gian pause của GC.
- Heap occupancy sau các chu kỳ thu hồi.
- Old-generation occupancy hoặc mốc concurrent cycle theo collector.
- Promotion và allocation pressure.
- Humongous allocation hoặc evacuation failure với collector có khái niệm tương ứng.
- Full GC và nguyên nhân kích hoạt nếu có.

Không so sánh trực tiếp số “after GC” giữa hai collector khác nhau mà không hiểu semantics của metric. Trong một lượt xác minh, giữ cùng JDK/GC/flags để tránh thay đổi cách thu hồi làm nhiễu kết luận.

## 7. Xác minh leak ngoài heap

Một bản sửa có thể giải quyết heap leak nhưng vẫn để native hoặc OS resource leak. Soak test nên có metric cho các tài nguyên thuộc module runtime.

| Tài nguyên | Metric theo dõi | Dấu hiệu cần điều tra |
|---|---|---|
| Direct buffer | BufferPool count/capacity/used | Capacity hoặc số buffer tăng qua chu kỳ dù lease đã trả |
| Native allocation | NMT summary/diff, allocator metric, RSS | Native committed/RSS tăng mà workload và pool không giải thích được |
| Thread | JVM live/peak thread, process thread count | Thread count tăng sau mỗi chu kỳ tạo/hủy service/task |
| File descriptor | `/proc/<pid>/fd` count, open/close metric | FD tăng liên tục hoặc không giảm sau request |
| Socket | Socket count/state, connection metric | Socket/time-wait/established tăng bất thường, connection không được đóng |
| Connection pool | Active/idle/pending, acquisition timeout | Active lease không quay về baseline sau khi request kết thúc |
| Queue | Depth, oldest age, queued payload bytes | Queue không drain sau khi tải giảm |
| Cache | Entry count, estimated size, eviction | Cache vượt giới hạn hoặc không có eviction |
| Classloader | Loaded/unloaded class, metaspace, classloader count nếu có | Redeploy lặp nhưng classloader cũ vẫn reachable |

### 7.1. NMT và RSS

Nếu heap sau GC ổn định nhưng RSS/cgroup tăng, bật Native Memory Tracking từ lúc JVM khởi động và so sánh baseline/diff. NMT theo dõi nhiều nhóm native do HotSpot quản lý nhưng không bao quát mọi allocation từ thư viện native bên thứ ba.

Đối chiếu thêm `BufferPoolMXBean`, thread count, `/proc/<pid>/smaps_rollup` và cgroup `memory.current`/`memory.stat`. Không dùng `RSS - heap used` làm native memory chính xác.

### 7.2. File descriptor và socket

Trên Linux, có thể đếm descriptor đang mở:

```bash
ls /proc/<pid>/fd | wc -l
```

Lấy nhiều mẫu theo chu kỳ. Nếu FD tăng cùng số request đã hoàn tất, kiểm tra stream, socket, file channel và error path. Với socket, kết hợp `ss -tanp` hoặc metric mạng phù hợp để xem trạng thái và tiến trình sở hữu; không kết luận leak chỉ từ số socket ở một thời điểm vì connection pool/keep-alive có thể giữ socket hợp lệ.

## 8. Xác định tiêu chí chấp nhận bản sửa

Không nên đặt tiêu chí kiểu “heap phải giảm 30%” nếu chưa có cơ sở. Tiêu chí phải gắn với hành vi leak đã sửa và SLO của dịch vụ.

### 8.1. Tiêu chí về xu hướng sau GC

Một bộ tiêu chí tham khảo:

- Sau warm-up, heap after GC dao động quanh một plateau khi tải và trạng thái nghiệp vụ giữ ổn định.
- Slope live set qua các chu kỳ tương đương nằm trong biên nhiễu đã xác định từ baseline/control.
- Số instance của class nghi vấn không tăng theo số chu kỳ đã hoàn tất.
- Retained size và reference chain của object nghi vấn không còn cho thấy đường giữ ngoài ý muốn.
- Cache/session/listener/queue count quay về mức kỳ vọng sau cleanup.

Không đòi hỏi heap phải trở về đúng một byte sau mỗi chu kỳ. GC, allocator và cache có thể tạo dao động; hãy xác định biên chấp nhận từ dữ liệu nhiều lần chạy.

### 8.2. Tiêu chí vận hành

Ngoài bộ nhớ, xác nhận:

- Throughput không giảm đáng kể ở cùng tải.
- p95/p99 latency và error rate đạt mục tiêu.
- GC pause/frequency không tăng ngoài ngưỡng chấp nhận.
- CPU usage và throttling ổn định.
- Direct memory/RSS/cgroup có headroom phù hợp.
- Connection pool, file descriptor và thread count không tăng không giới hạn.
- Queue drain sau burst và sau khi dừng producer.
- Không có task, callback hoặc resource lease còn treo sau shutdown.

### 8.3. Chọn thời lượng kiểm thử

Thời lượng phải dựa trên chu kỳ leak dự kiến. Nếu leak tăng 1 KiB mỗi request, cần đủ số request để vượt noise. Nếu leak chỉ xảy ra mỗi lần redeploy, phải lặp nhiều vòng redeploy. Nếu leak xuất hiện sau một ngày, test 30 phút không đủ.

Một test nên có đủ:

- Warm-up.
- Nhiều chu kỳ workload/lifecycle.
- Thời gian steady-state.
- Ít nhất một giai đoạn giảm tải/drain.
- Thời gian quan sát cleanup/reclamation sau tải.

## 9. Ví dụ: xác minh bản sửa listener leak

Giả sử một service đăng ký listener cho mỗi subscription nhưng trước đây quên unregister khi subscription kết thúc. Heap sau GC tăng theo số subscription đã tạo dù số subscription active không đổi.

### 9.1. Giả thuyết và metric

- Trước sửa: số listener còn đăng ký tăng theo tổng subscription đã tạo.
- Sau sửa: listener count quay về số subscription active sau mỗi chu kỳ.
- Heap after GC và retained size của listener/subscription không tăng tuyến tính theo số chu kỳ.
- Không còn reference path từ registry hoặc static collection tới subscription đã kết thúc.

### 9.2. Workload

1. Warm-up service với 500 subscription active.
2. Lặp 100 chu kỳ; mỗi chu kỳ tạo thêm 100 subscription, phát event, rồi đóng toàn bộ subscription mới.
3. Giữ số subscription active nền ở 500.
4. Drain event queue và chờ callback kết thúc.
5. Lấy listener count, heap after GC, class histogram và các metric queue/cache.
6. Lặp cùng workload trên control và candidate nếu có thể.

### 9.3. Kết quả minh họa

| Mốc | Tổng subscription đã tạo | Subscription active | Listener còn đăng ký | Heap sau GC |
|---|---:|---:|---:|---:|
| Baseline | 500 | 500 | 500 | 420 MiB |
| 20 chu kỳ | 2.500 | 500 | 500 | 424 MiB |
| 40 chu kỳ | 4.500 | 500 | 500 | 423 MiB |
| 60 chu kỳ | 6.500 | 500 | 500 | 426 MiB |
| 80 chu kỳ | 8.500 | 500 | 500 | 425 MiB |
| 100 chu kỳ | 10.500 | 500 | 500 | 424 MiB |

Số liệu trên chỉ minh họa cách đọc kết quả. Listener count bám theo active subscriptions, còn heap sau GC dao động trong một vùng hẹp thay vì tăng theo tổng số subscription đã tạo. Để xác nhận, vẫn cần kiểm tra heap dump/reference chain và chạy đủ lâu với workload production-like.

## 10. Các nguyên nhân làm kết quả soak test sai lệch

| Sai lệch | Hậu quả | Cách kiểm soát |
|---|---|---|
| Lấy baseline trước warm-up | Nhầm JIT/class loading/pool growth là leak | Warm-up rồi mới đo baseline |
| Chỉ nhìn heap peak | Nhầm allocation burst với retained object | Theo dõi heap after GC và live-set trend |
| Gọi `System.gc()` liên tục | Thay đổi hành vi GC và latency | Dùng mốc GC tự nhiên/tương đương, ghi rõ diagnostic GC nếu có |
| Workload trước/sau khác nhau | Không so sánh được | Cố định request mix, payload và concurrency |
| Số session/cache khác nhau | Live set tăng hợp lệ bị xem là leak | Chuẩn hóa trạng thái nghiệp vụ |
| Test quá ngắn | Không kích hoạt leak chậm | Chọn duration theo trigger/cycle leak |
| Chỉ test happy path | Bỏ sót leak ở exception/cancel/reject | Thêm fault injection có kiểm soát |
| Chỉ đo heap | Bỏ sót direct/native/FD/socket/thread leak | Đo nhiều lớp tài nguyên |
| RSS không giảm ngay | Kết luận nhầm allocator/pool retention là leak | Phân biệt active, idle, reusable và retained |
| Chỉ lấy hai snapshot | Không thấy dao động và slope | Lấy time series qua nhiều chu kỳ |
| Heap dump ở trạng thái khác nhau | Dominator/retained size khó so sánh | Chụp ở cùng pha workload và GC |
| Bỏ qua overhead profiler | Kết quả bị thay đổi bởi công cụ | Ghi rõ cấu hình và so sánh run có/không profiling |

## 11. Quy trình xác minh bản sửa từ đầu đến cuối

1. **Mô tả leak**: xác định object/resource, owner dự kiến và đường lifecycle gây giữ lại.
2. **Tạo reproduction**: viết workload lặp lại hành động tạo/hủy và có thể chạy ở tải cố định.
3. **Ghi control**: nếu an toàn, chạy phiên bản trước sửa để xác nhận trend hoặc resource count tăng.
4. **Warm-up candidate**: chờ JIT, class loading, pool và cache ổn định.
5. **Lấy baseline**: heap after GC, class histogram, JFR, NMT/JMX, resource count và cgroup/process metrics.
6. **Chạy soak test**: lặp nhiều chu kỳ ở concurrency/request mix cố định; thêm đường lỗi liên quan.
7. **Drain và đo sau GC**: kết thúc session/task, drain queue, chờ mốc reclamation tương đương và lấy nhiều snapshot.
8. **So sánh trend**: xem slope live set, số instance, retained size, resource count và operational metrics.
9. **Phân tích heap dump/JFR**: xác nhận object không còn bị giữ bởi reference chain ngoài ý muốn.
10. **Kiểm tra native/resource leak**: direct buffer, NMT, RSS/PSS, cgroup, FD, socket, thread và pool.
11. **Chạy tải hỗn hợp/burst**: kiểm tra p99, GC, queue drain và khả năng phục hồi sau giảm tải.
12. **Chấp nhận hoặc rollback**: chỉ chấp nhận khi xu hướng nằm trong biên, tài nguyên được cleanup và SLO không suy giảm.

## 12. Checklist kết luận bản sửa đã hiệu quả

- [ ] Đã xác định rõ loại object/tài nguyên và lifecycle gây leak.
- [ ] Workload test tái hiện được hành vi trước sửa hoặc có reproduction đủ tin cậy.
- [ ] Điều kiện control/candidate giống nhau về JDK, GC, flags, tải và dữ liệu.
- [ ] Đã warm-up trước khi lấy baseline.
- [ ] Đã chạy đủ chu kỳ và thời lượng theo tốc độ leak dự kiến.
- [ ] Heap after GC/live-set trend không còn tăng ngoài biên nhiễu đã xác định.
- [ ] Class histogram và retained size của object nghi vấn không tăng theo chu kỳ.
- [ ] Reference chain tới GC roots không còn giữ object đã hết vòng đời.
- [ ] Cache, listener, session, queue, pool và resource count quay về mức kỳ vọng.
- [ ] Đã kiểm tra exception, timeout, cancellation, rejection và shutdown path.
- [ ] Native/RSS/cgroup/FD/socket/thread metrics không có xu hướng tăng bất thường.
- [ ] Throughput, p95/p99, GC pause, CPU và error rate vẫn đạt mục tiêu.
- [ ] Đã kiểm tra post-load drain/reclamation và có phương án rollback nếu trend quay lại.

## Kết luận

Xác minh bản sửa memory leak cần kiểm thử kéo dài và so sánh xu hướng ở các trạng thái tương đương. Warm-up trước khi lấy baseline; chạy workload lặp có cả đường thành công và lỗi; drain queue/session/task; sau đó theo dõi heap sau các chu kỳ GC tương đương, số instance, retained size và reference chain. Một live set ổn định sau warm-up thường đáng tin hơn việc heap peak giảm trong một lần chạy.

Đừng chỉ nhìn heap. Hãy theo dõi direct buffer, native memory, thread, file descriptor, socket, connection pool và cgroup để phát hiện leak ngoài heap. Chỉ chấp nhận bản sửa khi xu hướng bộ nhớ nằm trong biên đã xác định, tài nguyên quay về mức kỳ vọng, hệ thống phục hồi sau burst và latency/throughput/GC vẫn đạt yêu cầu. Soak test, heap dump/JFR và metric theo lifecycle cần bổ trợ cho nhau để kết luận có căn cứ.
