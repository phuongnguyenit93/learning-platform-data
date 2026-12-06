# Phân biệt bộ nhớ tăng bình thường, giữ dữ liệu hợp lệ và rò rỉ

## 1. Bộ nhớ tăng không đồng nghĩa với memory leak

Một tiến trình Java thường sử dụng nhiều bộ nhớ hơn sau khi khởi động. Ứng dụng nạp class, JIT biên dịch method nóng, tạo connection pool, khởi tạo cache, mở thread, tạo buffer và tiếp nhận dữ liệu từ request. Các hoạt động này làm heap hoặc native memory tăng lên ngay cả khi chương trình hoạt động đúng.

Khi điều tra, cần phân biệt ba hiện tượng:

1. **Tăng trưởng bình thường:** bộ nhớ tăng trong giai đoạn khởi động, warm-up hoặc khi tải tăng, sau đó ổn định hoặc dao động trong một khoảng phù hợp.
2. **Giữ dữ liệu hợp lệ (intentional retention):** ứng dụng chủ động giữ cache, session, connection, queue hoặc metadata vì chúng còn cần thiết. Dữ liệu có thể tồn tại lâu nhưng có giới hạn, chính sách hết hạn hoặc đường giải phóng rõ ràng.
3. **Rò rỉ bộ nhớ (memory leak):** object hoặc vùng nhớ tiếp tục được giữ/cấp phát sau khi ứng dụng không còn cần chúng, do thiếu cleanup, tham chiếu ngoài ý muốn hoặc lỗi quản lý vòng đời. Mức sử dụng có xu hướng tăng theo thời gian hoặc theo số lần thao tác và không trở về mức dự kiến.

Trong Java, một object vẫn có thể được GC thu hồi khi không còn reachable. Vì vậy, memory leak thường không phải là GC “quên” thu hồi object unreachable; nguyên nhân phổ biến là một đường reference vẫn giữ object sống dù nghiệp vụ đã kết thúc. Native memory leak có thể xảy ra ngoài heap khi code JNI/FFM hoặc thư viện native không giải phóng allocation.

Một lần đo heap cao hoặc RSS cao chưa đủ kết luận leak. Cần quan sát xu hướng qua nhiều chu kỳ tải/GC, xác định vùng nhớ tăng và tìm đường giữ hoặc nguồn allocation tương ứng.

## 2. Ba kiểu hành vi bộ nhớ

### 2.1. Tăng trưởng bình thường trong warm-up

Sau khi ứng dụng khởi động, bộ nhớ có thể tăng vì:

- Class và metadata được nạp.
- JIT compiler tạo mã máy và lấp đầy Code Cache.
- Framework khởi tạo singleton, serializer, reflection metadata và registry.
- Connection pool mở kết nối đến database hoặc dịch vụ ngoài.
- Cache nạp dữ liệu thường dùng.
- Thread pool tạo worker khi có tải.
- JVM mở rộng heap committed để đáp ứng allocation.

Khi workload và cấu hình ổn định, các nhóm này thường đạt mức tương đối ổn định. Tăng trưởng ban đầu không tự động là leak.

### 2.2. Giữ dữ liệu hợp lệ

Ứng dụng có thể giữ dữ liệu lâu một cách có chủ đích:

- Cache có giới hạn số entry/weight và chính sách eviction.
- Session còn hiệu lực theo TTL.
- Connection pool giữ số kết nối tối thiểu/tối đa đã cấu hình.
- Queue giữ task đang chờ xử lý nhưng có backpressure và giới hạn.
- Class metadata của các class loader còn được ứng dụng sử dụng.
- Buffer pool tái sử dụng vùng nhớ để giảm allocation.

Retention hợp lệ có thể làm heap baseline cao hơn. Điều quan trọng là số lượng/dung lượng có giới hạn, có quy tắc vòng đời và phản ứng đúng khi tải giảm hoặc dữ liệu hết hạn.

### 2.3. Rò rỉ hoặc tăng trưởng không kiểm soát

Ví dụ:

- Static map giữ session đã hết hạn mà không xóa.
- Listener đăng ký vào event bus nhưng không unregister.
- ThreadLocal trên worker thread sống lâu giữ request object sau khi task kết thúc.
- Queue không giới hạn tích lũy task nhanh hơn tốc độ consumer.
- Cache không có giới hạn và không có eviction.
- JNI global reference không được xóa.
- Native allocation hoặc direct buffer backing memory không được giải phóng.
- Class loader cũ vẫn reachable sau redeploy.

Trong các trường hợp này, lượng dữ liệu giữ lại có thể tăng theo số request, số lần reload hoặc thời gian chạy.

## 3. Nhìn xu hướng theo thời gian thay vì một con số

Để phân loại hiện tượng, cần thu thập chuỗi số liệu theo cùng một mốc thời gian. Một snapshot đơn lẻ không thể cho biết bộ nhớ đang tăng, giảm hay đã ổn định.

Các metric nên theo dõi:

| Metric | Điều nó cho biết |
|---|---|
| Heap used | Object đang chiếm bao nhiêu heap tại thời điểm đo |
| Heap committed | Heap JVM đã commit để sử dụng |
| Heap max | Giới hạn heap tối đa |
| Post-GC live set/used | Mức heap còn lại sau một chu kỳ GC phù hợp; là tín hiệu về object còn sống |
| Allocation rate | Tốc độ cấp phát object theo thời gian |
| Old-generation occupancy | Xu hướng object sống lâu hoặc được promote |
| Metaspace/class count | Metadata và số lớp/class loader được nạp |
| Thread count | Số platform thread và trạng thái thread |
| Direct/mapped buffer usage | Bộ nhớ buffer ngoài heap do JDK quản lý |
| Native memory/RSS/PSS | Bộ nhớ native và footprint tiến trình ở góc nhìn OS |
| Container memory | Mức sử dụng và giới hạn theo cgroup/container |

Một cách hình dung:

```mermaid
xychart-beta
    x-axis ["Start", "Warm-up", "Steady 1", "Steady 2", "Steady 3", "Later"]
    y-axis "Heap sau GC" 0 --> 100
    line [15, 55, 48, 50, 49, 51]
    line [15, 55, 62, 70, 79, 91]
```

Đường thứ nhất minh họa ứng dụng tăng trong warm-up rồi dao động quanh một baseline. Đường thứ hai minh họa live set tiếp tục tăng qua các chu kỳ. Đây là hình minh họa định tính, không phải dữ liệu đo thực tế.

### 3.1. Heap used có dạng răng cưa là bình thường

Trong nhiều workload, heap used tăng khi cấp phát object rồi giảm sau GC. Đồ thị có thể có dạng răng cưa. Điều cần quan sát là đáy sau GC và xu hướng của đáy đó qua nhiều chu kỳ.

- Đáy sau GC ổn định: có thể là workload ổn định, dù allocation rate cao.
- Đáy tăng nhẹ rồi ổn định: có thể là warm-up hoặc cache đạt mức sử dụng dự kiến.
- Đáy tăng đều qua nhiều chu kỳ với cùng tải: cần điều tra retention hoặc leak.
- Heap committed tăng nhưng used sau GC ổn định: có thể JVM mở rộng heap rồi giữ committed memory; không đủ bằng chứng leak.

Với collector concurrent hoặc collector có chính sách heap khác nhau, thời điểm và cách đo post-GC cần được diễn giải theo collector. Không so sánh các snapshot không cùng pha hoặc cùng workload.

### 3.2. Đo sau GC không có nghĩa phải gọi `System.gc()` trong production

Để hiểu live set, có thể phân tích GC log, JFR hoặc quan sát heap sau các chu kỳ GC tự nhiên. Không nên liên tục gọi `System.gc()` để ép ứng dụng tạo một đường biểu đồ đẹp: explicit GC có thể bị disable, có thể gây pause và thay đổi hành vi hệ thống.

Trong môi trường thí nghiệm có kiểm soát, explicit GC đôi khi được dùng như một thao tác hỗ trợ đo lường, nhưng phải ghi rõ điều kiện và không xem kết quả đó là hành vi production mặc định.

## 4. Phân biệt allocation pressure với retained memory

Hai khái niệm thường bị nhầm:

- **Allocation pressure:** ứng dụng tạo object với tốc độ cao. Object có thể chết nhanh và được thu hồi thường xuyên.
- **Retention:** object tiếp tục reachable và chiếm bộ nhớ sau khi lẽ ra nghiệp vụ đã kết thúc.

Ví dụ, một request tạo nhiều chuỗi tạm thời và DTO có thể làm allocation rate cao nhưng phần lớn object chết trẻ. Điều này gây GC activity nhưng không nhất thiết là leak.

Ngược lại, một static map chỉ thêm một entry nhỏ mỗi request có thể có allocation rate không quá cao, nhưng retained heap tăng dần vì mọi entry vẫn được giữ.

| Dấu hiệu | Allocation pressure | Retention/leak |
|---|---|---|
| Allocation rate | Thường cao | Có thể thấp hoặc cao |
| Object chết trẻ | Nhiều | Không phải đặc điểm chính |
| Heap sau GC | Có thể ổn định | Có thể tăng dần |
| Retained size | Không nhất thiết tăng | Tăng ở object graph bị giữ |
| GC frequency | Có thể tăng | Có thể tăng khi live set lớn dần |
| Hướng điều tra | JFR allocation, hot path, object churn | Heap dump, GC roots, dominator tree, lifecycle |

Không nên tối ưu allocation chỉ vì thấy nhiều object được tạo nếu latency, throughput và GC cost đang nằm trong mục tiêu. Ngược lại, retained heap tăng theo thời gian cần được giải thích bằng vòng đời dữ liệu.

## 5. Các nguyên nhân tăng bộ nhớ bình thường hoặc có chủ đích

### 5.1. Cache ấm dần

Cache thường tăng khi traffic truy cập các key mới. Một cache hợp lệ cần có giới hạn và chính sách quản lý:

- Maximum size hoặc maximum weight.
- TTL/expire-after-access hoặc expire-after-write nếu phù hợp.
- Eviction policy.
- Metric hit/miss, entry count và estimated weight.
- Cơ chế xóa dữ liệu khi tenant/session bị thu hồi.

Ví dụ cache không giới hạn:

```java
static final Map<String, byte[]> CACHE = new ConcurrentHashMap<>();

void remember(String key, byte[] value) {
    CACHE.put(key, value);
}
```

Map này giữ mọi key đã thấy. Nếu key đến từ request và số lượng không giới hạn, nó có thể gây retention không kiểm soát. Dùng cache có giới hạn hoặc thêm lifecycle/eviction rõ ràng.

Ví dụ minh họa cache có giới hạn bằng thư viện cache:

```java
Cache<String, UserProfile> cache = Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterAccess(Duration.ofMinutes(20))
        .build();
```

Giới hạn cần phù hợp với kích thước object và nhu cầu nghiệp vụ. `maximumSize` giới hạn số entry; nếu kích thước entry khác nhau đáng kể, cân nhắc maximum weight với weigher phù hợp.

### 5.2. Connection pool và thread pool

Pool thường giữ resource để tái sử dụng. Sau warm-up, số kết nối hoặc worker có thể tăng đến giới hạn cấu hình rồi ổn định.

Hãy theo dõi:

- Số connection active/idle/pending.
- Max pool size và min idle.
- Số thread hiện tại, peak thread và queue length.
- Task duration, rejection và timeout.
- Việc pool có co lại hay giữ mức đỉnh theo implementation.

Một pool giữ 40 connection trong suốt vòng đời ứng dụng có thể là hành vi hợp lệ nếu đó là cấu hình và workload mong muốn. Một pool tạo thêm thread hoặc connection không giới hạn qua mỗi lần reconnect là dấu hiệu cần điều tra.

### 5.3. Class loading, JIT và Metaspace

Trong giai đoạn đầu, class loading và JIT compilation có thể làm metadata, Code Cache và các cấu trúc runtime tăng. Nếu ứng dụng tạo class động liên tục hoặc class loader không được giải phóng sau redeploy, mức tăng có thể không còn là warm-up bình thường.

Theo dõi class loading/unloading, Metaspace, số class loader và JFR class load events. Tăng Metaspace đơn lẻ chưa chứng minh leak; cần kiểm tra class loader có còn được giữ sau khi module/plugin kết thúc hay không.

### 5.4. Heap committed và RSS giữ mức cao sau GC

GC thu hồi object không đồng nghĩa JVM trả toàn bộ trang heap đã commit về hệ điều hành ngay lập tức. JVM có thể giữ committed memory để tái sử dụng cho allocation tiếp theo. Vì vậy:

- Heap used giảm sau GC.
- Heap committed có thể vẫn cao.
- RSS có thể vẫn cao vì trang đã resident.

Đây không tự động là leak. Cần xem used/live set, committed, RSS và chính sách của collector cùng lúc.

## 6. Các mẫu memory leak thường gặp trong Java

### 6.1. Static collection giữ object lâu hơn vòng đời nghiệp vụ

```java
class SessionRegistry {
    static final Map<String, Session> SESSIONS = new ConcurrentHashMap<>();

    void register(String id, Session session) {
        SESSIONS.put(id, session);
    }

    // Nếu không có unregister/expiry, session có thể được giữ vô thời hạn.
}
```

Đường giữ có thể là:

```text
GC root
  -> class/class loader
     -> static SESSIONS
        -> Session
           -> UserContext
              -> request payload / object graph
```

Giải pháp là xác định lifecycle session, xóa entry khi logout/expire và có cơ chế dọn dữ liệu không còn hiệu lực. Nếu cần cache session, phải có giới hạn và eviction phù hợp.

### 6.2. ThreadLocal trên thread sống lâu

Thread pool tái sử dụng worker thread. Một `ThreadLocal` value có thể sống lâu hơn request nếu code không xóa:

```java
private static final ThreadLocal<RequestContext> CONTEXT = new ThreadLocal<>();

void handle(Request request) {
    CONTEXT.set(new RequestContext(request));
    try {
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

`ThreadLocalMap` dùng weak reference cho key, nhưng value không tự động weak. Khi key bị thu hồi, stale entry có thể tiếp tục giữ value cho đến khi map được dọn. Luôn xóa giá trị trong `finally` nếu vòng đời gắn với một task/request.

Virtual thread thường kết thúc theo task, nhưng không nên lưu object rất lớn vào ThreadLocal mà không cân nhắc bộ nhớ và inheritance. ThreadLocal value vẫn tồn tại trong suốt vòng đời virtual thread.

### 6.3. Listener, callback và observer không được tháo

Một event bus hoặc singleton registry có thể giữ listener. Listener có thể tham chiếu controller, UI component, application context hoặc class loader cũ.

Mỗi lần đăng ký cần có đường unregister tương ứng. Khi component đóng, hủy subscription, timer, callback và scheduled task.

### 6.4. Queue hoặc backlog không giới hạn

Nếu producer tạo task nhanh hơn consumer, queue sẽ tích lũy object và payload. Đây có thể là thiếu backpressure hơn là lỗi GC.

Biện pháp:

- Dùng bounded queue.
- Thiết lập rejection/backpressure policy.
- Giới hạn kích thước payload.
- Theo dõi queue depth, enqueue/dequeue rate và task age.
- Xử lý timeout/cancellation để loại bỏ task đã hết giá trị.

### 6.5. Cache không có eviction

Cache lưu mọi key hoặc mọi kết quả theo user input có thể tăng theo cardinality. Đặt TTL hoặc maximum size/weight và theo dõi entry count. Nếu dữ liệu cần giữ lâu theo nghiệp vụ, hãy lưu trong hệ thống storage phù hợp thay vì giữ toàn bộ trong heap vô hạn.

### 6.6. Class loader leak sau redeploy

Một class loader cũ có thể không được unload nếu còn reference từ:

- Thread context class loader của thread sống lâu.
- Static registry hoặc cache toàn cục.
- ThreadLocal trên thread dùng chung.
- JNI global reference.
- Timer, executor, listener hoặc callback chưa dừng.
- Framework/plugin registry giữ class hoặc reflection metadata.

Hậu quả có thể gồm Metaspace tăng và các class cũ tiếp tục tồn tại qua nhiều lần redeploy. Hãy kiểm tra số class loader, class unloading và đường GC root đến class loader cũ.

## 7. Leak ngoài heap và process memory

Heap ổn định không loại trừ memory leak. Một số vùng ngoài heap có thể tăng:

| Vùng | Nguyên nhân có thể |
|---|---|
| Direct ByteBuffer | Buffer được giữ lâu, tạo nhiều buffer, cleanup chậm hoặc thiếu giới hạn |
| JNI/FFM/native allocation | Cấp phát native nhưng không giải phóng hoặc ownership không rõ |
| Native library allocator | Cache/arena riêng tăng, fragmentation hoặc leak trong thư viện |
| Thread stacks | Tạo platform thread không giới hạn hoặc thread không kết thúc |
| Metaspace | Nạp class/class loader liên tục, loader cũ vẫn reachable |
| Code Cache | JIT compiled code và runtime code cache tăng theo hoạt động; cần kiểm tra giới hạn/trạng thái |
| Memory-mapped files | Mapping/buffer giữ lâu hoặc phạm vi mapping không được đóng |

Đối chiếu NMT, `BufferPoolMXBean`, số thread, class loader stats và OS metrics. NMT không bao phủ mọi native allocation bên thứ ba; RSS tăng trong khi NMT ổn định vẫn cần kiểm tra mapping/native allocator.

## 8. Phân biệt heap leak với native memory leak

| Quan sát | Heap retention/leak | Native/off-heap leak |
|---|---|---|
| Heap used sau GC | Thường tăng nếu object graph bị giữ | Có thể ổn định |
| Heap dump | Có thể tìm thấy object và root path | Không mô tả đầy đủ native allocation |
| RSS/process memory | Có thể tăng | Thường tăng theo native allocation/residency |
| NMT | Có thể cho thấy một số nhóm JVM native tăng | Có thể không thấy allocation do thư viện ngoài NMT |
| BufferPoolMXBean | Có thể tăng direct/mapped buffer metrics | Hữu ích cho direct/mapped buffers được JDK quản lý |
| Công cụ bổ sung | MAT, JFR, GC log | NMT, OS mappings, native allocator profiler, thư viện-specific metrics |

Nếu heap dump không cho thấy retained heap tăng nhưng RSS vẫn tăng, đừng tiếp tục chỉ tìm object Java. Chuyển hướng sang native allocation, direct/mapped buffer, thread stack, Metaspace và OS memory mappings.

## 9. Đo allocation và retention bằng JFR

JFR giúp phân biệt object churn với object được giữ lại:

- Allocation events/samples cho biết call stack và loại object tạo allocation pressure.
- GC events giúp quan sát chu kỳ thu gom, pause và heap behavior.
- Class loading events giúp phát hiện class load bất thường.
- Thread/monitor/park events hỗ trợ tìm task hoặc thread tồn tại lâu.
- Custom events có thể nối hoạt động bộ nhớ với loại request hoặc workflow.

Ví dụ bắt recording ngắn:

```bash
jcmd 18420 JFR.start name=memory-investigation settings=profile duration=180s filename=/tmp/memory-investigation.jfr
```

Sau đó xem summary và lọc event:

```bash
jfr summary /tmp/memory-investigation.jfr
jfr print --events jdk.ObjectAllocationSample,jdk.GarbageCollection,jdk.ClassLoad /tmp/memory-investigation.jfr
```

Event names, availability và settings phụ thuộc JDK. Hãy kiểm tra `jfr metadata` hoặc JMC event browser nếu event không tồn tại trong recording.

JFR allocation sampling không ghi mọi allocation và không tự xác định object nào đang được giữ. Dùng heap dump để tìm retained object graph; dùng JFR để tìm call stack tạo allocation theo thời gian.

## 10. Heap dump và tìm đường giữ object

Khi nghi ngờ heap retention, chụp heap dump ở thời điểm phù hợp:

```bash
jcmd 18420 GC.heap_dump /tmp/memory-investigation.hprof
```

Heap dump có thể tốn dung lượng, I/O và gây pause tùy JVM/collector/cách tạo dump. Không nên chụp liên tục trong production. File có thể chứa dữ liệu người dùng, token, payload và thông tin nhạy cảm; cần bảo vệ quyền truy cập.

### 10.1. Phân tích bằng Eclipse MAT

Quy trình phổ biến:

1. Mở `.hprof` trong Eclipse Memory Analyzer Tool (MAT).
2. Xem Histogram để tìm class có instance count hoặc shallow size tăng bất thường.
3. Dùng Dominator Tree để tìm object giữ retained heap lớn.
4. Chọn object đáng ngờ và chạy **Path to GC Roots**.
5. Loại trừ weak/soft reference nếu mục tiêu là tìm đường giữ mạnh.
6. Xác định root thuộc thread, ThreadLocal, static field, class loader, JNI global reference, cache hoặc queue.
7. Đối chiếu đường giữ với vòng đời nghiệp vụ để xác định dữ liệu còn cần thiết hay đã stale.

### 10.2. Shallow size và retained size

- **Shallow size:** bộ nhớ bản thân object.
- **Retained size:** bộ nhớ có thể được giải phóng nếu object và các object chỉ còn được giữ qua nó không còn reachable.
- **Dominator:** object mà mọi đường từ GC roots đến một object khác đều phải đi qua.

Một `HashMap` có shallow size nhỏ nhưng có thể giữ hàng triệu entry và payload. Khi tìm leak, retained size và dominator thường hữu ích hơn việc chỉ sắp xếp theo shallow size.

### 10.3. So sánh nhiều heap dump

Một heap dump chỉ là snapshot. Nếu nghi ngờ leak tăng theo thời gian, chụp hai hoặc nhiều dump ở các thời điểm tương đương của workload và so sánh:

- Instance count theo class.
- Retained heap theo dominator.
- Số entry trong cache/queue/registry.
- Số class loader và class.
- Đường root giữ cùng loại object.

Hãy so sánh sau giai đoạn warm-up và dưới tải tương đương. Nếu dump thứ hai có nhiều object hơn chỉ vì traffic cao hơn, chưa thể kết luận leak.

## 11. Xây dựng thí nghiệm để xác nhận leak

Một cách hiệu quả là tạo workload có thể lặp lại:

1. Khởi động ứng dụng và chờ warm-up hoàn tất.
2. Ghi baseline heap, RSS, Metaspace, thread count, direct buffer và các pool metrics.
3. Gửi một batch request có kích thước/loại cố định.
4. Chờ request hoàn tất và các task nền xử lý backlog.
5. Quan sát GC tự nhiên và ghi post-GC live set.
6. Chờ hệ thống idle một khoảng thời gian đủ để TTL/cleanup hoạt động.
7. Lặp lại cùng batch nhiều lần.
8. So sánh baseline và post-GC live set sau từng vòng.
9. Nếu live set hoặc native memory tăng đều, chụp heap dump/NMT/OS snapshot ở các mốc tương ứng.
10. Sửa một đường giữ hoặc nguồn cấp phát, chạy lại đúng workload và so sánh.

Ví dụ bảng kết quả giả định:

| Vòng | Heap sau GC | Cache entries | Queue depth | RSS |
|---:|---:|---:|---:|---:|
| Baseline | 420 MiB | 8,000 | 0 | 1.1 GiB |
| 1 | 455 MiB | 12,000 | 0 | 1.2 GiB |
| 2 | 490 MiB | 16,000 | 0 | 1.2 GiB |
| 3 | 525 MiB | 20,000 | 0 | 1.3 GiB |
| 4 | 560 MiB | 24,000 | 0 | 1.3 GiB |

Nếu cache entries tăng đúng theo batch và không có eviction, dữ liệu có thể đang bị giữ không giới hạn. Cần kiểm tra yêu cầu nghiệp vụ: nếu cache phải có maximum size, đây là retention không kiểm soát; nếu cache được thiết kế lưu mọi record vĩnh viễn, cần xem liệu đó có phải trách nhiệm của database thay vì heap hay không.

## 12. Đọc các dấu hiệu thường gặp

| Dấu hiệu | Giả thuyết ban đầu | Bằng chứng cần tìm |
|---|---|---|
| Heap tăng khi khởi động rồi ổn định | Warm-up/cache/pool initialization | Post-GC live set ổn định, cache/pool đạt giới hạn |
| Heap used răng cưa nhưng đáy ổn định | Allocation churn bình thường | Allocation rate, GC frequency, latency trong mục tiêu |
| Đáy heap sau GC tăng đều dưới tải cố định | Object retention/leak | Heap dump comparison, dominator, GC root path |
| Cache entries tăng không dừng | Cache không giới hạn hoặc eviction lỗi | Entry count, key cardinality, expiry/eviction metrics |
| Queue depth tăng cùng heap | Consumer chậm hoặc thiếu backpressure | Producer/consumer rate, task age, payload retained size |
| Thread count tăng qua mỗi đợt tải | Thread leak hoặc pool không giới hạn | Thread dump, thread names, executor lifecycle |
| Metaspace tăng qua mỗi redeploy | Class loader leak hoặc dynamic class generation | Class loader stats, class unloading, root path |
| Heap ổn định nhưng RSS tăng | Native/direct/mapped/thread memory | NMT, BufferPoolMXBean, smaps/VMMap |
| Allocation cao nhưng post-GC ổn định | Object churn | JFR allocation samples, CPU/GC cost |
| OOME xảy ra dù heap chưa gần max | Metaspace/direct/native/thread hoặc OS/container limit | Exception type, NMT, process/cgroup metrics |

Đây là các giả thuyết khởi đầu, không phải kết luận tự động. Cần xác minh bằng nhiều nguồn dữ liệu.

## 13. Những phép so sánh dễ dẫn đến kết luận sai

- So sánh heap dump trước warm-up với dump sau khi cache đã nạp.
- So sánh hai dump có traffic, dataset hoặc số tenant khác nhau.
- So sánh heap used ở một thời điểm mà không xét GC vừa chạy hay chưa.
- Dùng RSS thay cho retained heap hoặc dùng heap dump để kết luận native memory.
- Coi heap committed không giảm sau GC là bằng chứng leak.
- Coi số object lớn là leak mà không xem object còn cần thiết hay không.
- Coi mọi cache giữ dữ liệu lâu là lỗi dù cache có giới hạn và mục đích rõ ràng.
- Gọi `System.gc()` liên tục làm thay đổi workload và kết luận từ một phép đo không đại diện.
- Chỉ nhìn `OutOfMemoryError` mà không phân loại loại OOME và vùng nhớ liên quan.

Để so sánh công bằng, giữ cùng JDK, collector, heap flags, container limit, workload, thời gian warm-up và cửa sổ quan sát.

## 14. Cách sửa theo loại nguyên nhân

| Nguyên nhân | Hướng sửa thường gặp |
|---|---|
| Static map giữ session hết hạn | Thêm unregister/TTL/eviction và metric entry count |
| ThreadLocal giữ request data | `remove()` trong `finally`; rà soát executor và lifecycle |
| Listener/callback không tháo | Unregister/cancel khi component hoặc context đóng |
| Queue không giới hạn | Bounded queue, backpressure, rejection và payload limit |
| Cache tăng vô hạn | Maximum size/weight, TTL và chính sách eviction |
| Thread/executor không dừng | Quản lý lifecycle, shutdown executor và giới hạn worker |
| Class loader cũ bị giữ | Dừng thread/timer, clear registry, unregister listener, xóa reference cũ |
| JNI global reference leak | `DeleteGlobalRef()` khi hết vòng đời; kiểm tra ownership |
| Direct/native allocation leak | Đóng/giải phóng theo API ownership; giới hạn pool; kiểm tra native allocator |
| Tăng trưởng hợp lệ do warm-up | Xác lập baseline sau warm-up và đặt alert theo steady-state |

Không sửa bằng cách tăng `-Xmx` trước khi hiểu nguyên nhân. Tăng heap có thể trì hoãn OOME nhưng làm tăng footprint container và không xử lý native leak hoặc đường reference giữ object.

## 15. Thiết kế cảnh báo bộ nhớ có ý nghĩa

Alert nên phản ánh xu hướng và mức độ rủi ro, không chỉ một ngưỡng snapshot:

- Heap after GC hoặc old-gen occupancy tăng liên tục qua nhiều chu kỳ.
- Metaspace tăng nhanh cùng class count/class loader count.
- Direct buffer usage tăng và không giảm sau khi workload kết thúc.
- RSS/container memory tiến gần limit dù heap ổn định.
- Queue depth hoặc cache size vượt giới hạn nghiệp vụ.
- Thread count tăng liên tục hoặc vượt ngưỡng dự kiến.
- GC frequency/pause tăng cùng post-GC live set.

Đặt cảnh báo theo baseline steady-state, mức tải, giới hạn container và headroom. Dùng cửa sổ thời gian để tránh alert do warm-up hoặc spike ngắn hợp lệ.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Heap tăng nghĩa là memory leak | Warm-up, cache, pool và heap expansion có thể làm heap tăng bình thường |
| GC không thu hồi object nghĩa là collector lỗi | Object có thể vẫn reachable qua root hợp lệ hoặc ngoài ý muốn |
| Allocation rate cao đồng nghĩa retained heap cao | Object churn có thể cao nhưng object chết trẻ và post-GC live set ổn định |
| Cache giữ object lâu luôn là leak | Cache bounded với eviction/TTL rõ ràng là retention có chủ đích |
| RSS cao chứng minh heap leak | RSS còn gồm native, mappings, stacks và trang resident khác |
| Heap dump đủ để tìm mọi memory leak | Heap dump không mô tả đầy đủ native allocation và process mappings |
| Heap committed không giảm sau GC là leak | JVM có thể giữ heap đã commit để tái sử dụng |
| Một snapshot đủ kết luận leak | Cần chuỗi số liệu và so sánh dưới workload tương đương |
| Tăng `-Xmx` giải quyết mọi OOME | Metaspace, direct/native memory, thread hoặc container limit có thể là nguyên nhân |
| Gọi `System.gc()` là cách kiểm tra leak đáng tin cậy | Explicit GC có thể bị disable, gây pause và làm thay đổi hành vi |

## 17. Tự kiểm tra kiến thức

1. Phân biệt tăng trưởng bình thường, intentional retention và memory leak.
2. Vì sao heap used có dạng răng cưa không nhất thiết là leak?
3. Post-GC live set giúp ích gì khi điều tra xu hướng bộ nhớ?
4. Allocation pressure khác retained memory như thế nào?
5. Cache, connection pool và thread pool có thể tăng bộ nhớ hợp lệ trong trường hợp nào?
6. Nêu các đường giữ phổ biến từ static collection, ThreadLocal, listener và queue.
7. Vì sao class loader cũ có thể làm Metaspace tăng sau redeploy?
8. Heap ổn định nhưng RSS tăng thì nên mở rộng điều tra sang đâu?
9. JFR allocation sample và heap dump trả lời hai câu hỏi khác nhau như thế nào?
10. MAT Path to GC Roots và Dominator Tree giúp xác nhận leak ra sao?
11. Thiết kế một thí nghiệm lặp lại để kiểm tra post-GC live set.
12. Vì sao cần giữ workload và cấu hình tương đương khi so sánh hai heap dump?

## 18. Ghi nhớ

Bộ nhớ tăng không tự động là leak. Warm-up, cache, pool, class loading, JIT và heap expansion có thể làm footprint tăng rồi ổn định. Retention có chủ đích là hợp lệ khi có giới hạn và lifecycle rõ ràng. Leak xảy ra khi object hoặc vùng native tiếp tục được giữ/cấp phát ngoài nhu cầu. Hãy theo dõi chuỗi heap used, post-GC live set, allocation rate, Metaspace, thread, direct buffer, NMT, RSS và container memory. Phân biệt allocation churn với retained heap; dùng JFR để tìm nguồn allocation, heap dump/MAT để tìm GC root path và dominator, NMT/OS metrics để điều tra native growth. Xác nhận bằng workload lặp lại, so sánh sau warm-up và sửa đúng đường giữ hoặc nguồn cấp phát.
