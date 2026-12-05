# Tái hiện heap leak qua cache và phân tích heap dump

## 1. Mục tiêu thực hành

Lab này tạo một cache không giới hạn trong một JVM riêng, quan sát heap tăng theo số entry, chụp heap dump ở nhiều thời điểm và dùng Eclipse Memory Analyzer (MAT) để tìm đường tham chiếu giữ object. Sau đó thay cache không giới hạn bằng cache có giới hạn weight/TTL và chạy lại để xác minh retained heap ổn định.

Sau bài thực hành, người học có thể:

- Phân biệt heap đang dùng cao tạm thời với object bị giữ lâu ngoài ý muốn.
- Tái hiện unbounded cache retention có thể dẫn tới `OutOfMemoryError: Java heap space`.
- Dùng `jcmd` lấy heap summary, class histogram và heap dump.
- Đọc Histogram, Dominator Tree và Path to GC Roots trong MAT.
- Xác định static cache là GC root path giữ map, entry và payload.
- Đặt giới hạn cache theo số lượng/weight, TTL và policy eviction.
- Kiểm chứng bản sửa bằng load test/soak test và metric cache.

Đây là lab cố ý tạo memory pressure. Chỉ chạy trong JVM/container cô lập, có `-Xmx` giới hạn và volume đủ chỗ cho heap dump. Không chạy đoạn code gây leak trên service production hoặc máy dùng chung.

## 2. Hiểu đúng heap leak qua cache

Garbage Collector chỉ thu hồi object không còn reachable từ GC roots. Nếu cache giữ strong reference tới entry, entry giữ strong reference tới payload, thì toàn bộ object graph vẫn reachable dù ứng dụng không còn cần dữ liệu đó.

Trong lab, đường tham chiếu có dạng:

```mermaid
flowchart TD
    A[GC root / classloader] --> B[Class CacheLeakLab]
    B --> C[static field CACHE]
    C --> D[ConcurrentHashMap]
    D --> E[Map Node]
    E --> F[CacheEntry]
    F --> G[byte[] payload 2 KiB]
```

Cache có thể là cấu trúc hợp lệ và giữ object có chủ đích. Vấn đề xuất hiện khi không có giới hạn kích thước, TTL, invalidation hoặc lifecycle phù hợp. Về mặt kỹ thuật, các object vẫn reachable; đây thường là *unbounded retention* hoặc *cache leak*, không phải object đã unreachable mà GC không thu được.

Phân biệt ba trường hợp:

| Trường hợp | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Allocation tạm thời | Heap tăng trong burst rồi giảm sau GC | Xem allocation rate, GC và workload |
| Cache tăng hợp lệ trong giới hạn | Cache đạt max size/weight rồi ổn định; eviction hoạt động | Kiểm tra sizing, hit rate và freshness |
| Cache giữ dữ liệu không giới hạn | Entry/retained heap tăng theo key cardinality, không plateau | Thêm bound, TTL, invalidation và ownership rõ ràng |

Một heap dump đơn lẻ cho thấy object đang tồn tại, nhưng chưa đủ kết luận leak. Cần so sánh nhiều snapshot cùng workload hoặc quan sát sau khi traffic giảm và GC hoàn tất.

## 3. Chuẩn bị môi trường

Yêu cầu:

- JDK 17 trở lên để biên dịch và chạy ví dụ.
- `jcmd` cùng major JDK hoặc bản tương thích với JVM đích.
- Eclipse Memory Analyzer (MAT) để mở file `.hprof`.
- Một thư mục làm việc riêng và đủ dung lượng cho nhiều heap dump.
- JVM chạy độc lập với heap max hữu hạn.

Kiểm tra công cụ:

```powershell
java -version
javac -version
jcmd -h
```

Tạo thư mục lab trong PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path out, dumps
```

Nếu chạy trên Linux/macOS, tạo hai thư mục bằng `mkdir -p out dumps`. Dùng cùng một host/namespace để `jcmd` nhìn thấy process đích; nếu JVM chạy trong container, các đường dẫn dump phải tồn tại và writable trong filesystem mà JVM nhìn thấy.

## 4. Tạo chương trình có cache không giới hạn

Tạo file `CacheLeakLab.java`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class CacheLeakLab {
    private static final int PAYLOAD_BYTES = 2 * 1024;
    private static final Map<String, CacheEntry> CACHE = new ConcurrentHashMap<>();
    private static long nextId;

    private static final class CacheEntry {
        private final long id;
        private final long createdAtMillis;
        private final byte[] payload;

        private CacheEntry(long id, byte[] payload) {
            this.id = id;
            this.createdAtMillis = System.currentTimeMillis();
            this.payload = payload;
        }

        private int payloadBytes() {
            return payload.length;
        }
    }

    private static void growTo(long targetSize) {
        while (nextId < targetSize) {
            long id = ++nextId;
            byte[] payload = new byte[PAYLOAD_BYTES];
            Arrays.fill(payload, (byte) (id & 0x7f));
            CACHE.put("entry-" + id, new CacheEntry(id, payload));
        }
    }

    public static void main(String[] args) throws IOException, InterruptedException {
        long[] checkpoints = {10_000, 30_000, 60_000, 90_000};

        try (BufferedReader input = new BufferedReader(new InputStreamReader(System.in))) {
            for (long checkpoint : checkpoints) {
                growTo(checkpoint);
                double payloadMiB = CACHE.size() * (double) PAYLOAD_BYTES
                        / (1024.0 * 1024.0);

                System.out.printf(
                        "entries=%d, payload-only~=%.1f MiB%n",
                        CACHE.size(), payloadMiB);
                System.out.println(
                        "Capture a heap dump in another terminal, then press Enter.");
                input.readLine();
            }

            System.out.println("Continuing unbounded growth; stop after OOME or Ctrl+C.");
            while (true) {
                growTo(nextId + 1_000);
                Thread.sleep(100);
            }
        }
    }
}
```

`CACHE` là static field và không có eviction. Mỗi entry giữ một `byte[]` 2 KiB cùng key và object metadata. Chương trình tạo checkpoint tại 10.000, 30.000, 60.000 và 90.000 entry rồi chờ Enter để người học chụp dump. Sau checkpoint cuối, chương trình tiếp tục tăng cache cho tới khi dừng thủ công hoặc heap hết.

Con số `payload-only` chỉ tính byte array, không tính key, `CacheEntry`, map node, table và object overhead. Heap thực tế lớn hơn. Số entry tại thời điểm OOME phụ thuộc JDK, object layout và heap size; không dùng số này làm benchmark.

## 5. Biên dịch và chạy trong JVM có giới hạn

Biên dịch:

```powershell
javac -d out CacheLeakLab.java
```

Chạy với heap max 384 MiB và bật heap dump khi Java heap OOME:

```powershell
java -Xms128m -Xmx384m `
  -XX:+HeapDumpOnOutOfMemoryError `
  -XX:HeapDumpPath=dumps/heap-on-oome.hprof `
  -cp out CacheLeakLab
```

Giữ cửa sổ này mở. Chương trình dừng tại từng checkpoint và chờ Enter. Mở terminal thứ hai trên cùng host/namespace để chạy `jcmd`. Nếu dùng container, tạo thư mục `dumps` trong container và mount volume đủ dung lượng; path trên host không tự động tồn tại bên trong container.

`-Xmx384m` giới hạn Java heap, không giới hạn toàn bộ process RSS hoặc container memory. Đặt container memory limit cao hơn heap max đủ để JVM dùng metaspace, code cache, thread stack, direct/native memory và runtime overhead. Không đặt heap max bằng toàn bộ container limit.

Trước khi chạy, xác nhận thư mục dump còn đủ disk/quota. Heap dump có thể gần bằng dung lượng heap đang dùng và chứa dữ liệu nhạy cảm; chỉ dùng dữ liệu giả trong lab.

## 6. Xác định PID và kiểm tra JVM

Trong terminal thứ hai:

```powershell
jcmd -l
```

Chọn PID của `CacheLeakLab`, sau đó kiểm tra:

```powershell
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
jcmd <pid> GC.heap_info
```

Thay `<pid>` bằng PID thật, không gõ dấu ngoặc nhọn. Xác nhận `-Xmx384m`, `HeapDumpOnOutOfMemoryError` và class main đúng. `VM.command_line` có thể chứa thông tin nhạy cảm trong ứng dụng thực; redact trước khi chia sẻ.

## 7. Chụp heap dump tại nhiều checkpoint

Khi chương trình báo `entries=10000` và đang chờ Enter, lấy snapshot:

```powershell
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram > dumps/histogram-10k.txt
jcmd <pid> GC.heap_dump dumps/heap-10k.hprof
```

Sau khi dump hoàn tất, quay lại terminal chương trình và nhấn Enter để chuyển tới checkpoint kế tiếp. Lặp lại tại 30k, 60k và 90k, đổi tên file theo checkpoint:

```powershell
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram > dumps/histogram-60k.txt
jcmd <pid> GC.heap_dump dumps/heap-60k.hprof
```

Không bắt buộc chụp mọi checkpoint nếu disk hạn chế; tối thiểu nên giữ snapshot đầu và snapshot sau khi cache tăng rõ rệt. Dùng cùng command và cùng policy cho các snapshot để so sánh.

Trước khi chạy, hỏi command help của JVM đích:

```powershell
jcmd <pid> help GC.heap_dump
jcmd <pid> help GC.class_histogram
```

Trên HotSpot, `GC.heap_dump` mặc định thường yêu cầu Full GC trước khi ghi dump; option `-all` thay đổi hành vi và có thể bao gồm object unreachable. Kiểm tra help của target JDK vì option/semantics có thể khác. Full GC và heap traversal có thể gây pause dài, CPU và I/O; đây là lab cô lập nên có thể chấp nhận để có snapshot live object dễ so sánh.

`GC.class_histogram` cũng có thể yêu cầu safepoint/duyệt heap và gây overhead. Không chạy histogram hoặc heap dump lặp dày đặc trên production khi chưa đánh giá tác động.

## 8. Để JVM tạo heap dump khi OOME

Sau checkpoint 90k, nhấn Enter lần cuối để chương trình tiếp tục tăng cache. Khi heap không còn đủ chỗ, JVM thường phát `OutOfMemoryError: Java heap space`. Nếu JVM còn đủ khả năng và đường dẫn writable, `-XX:+HeapDumpOnOutOfMemoryError` sẽ yêu cầu tạo dump tại:

```text
dumps/heap-on-oome.hprof
```

Không đảm bảo dump luôn được tạo: disk/quota có thể đầy, process có thể bị OS OOM kill trước khi JVM xử lý OOME, hoặc lỗi thuộc vùng native khác. Nếu container bị `SIGKILL`, JVM không có cơ hội chạy heap dump handler. Vì vậy lab này giới hạn heap riêng và chừa memory/container headroom.

Sau khi OOME, chương trình có thể kết thúc hoặc ở trạng thái không ổn định tùy cách lỗi được xử lý. Không tiếp tục dùng process lỗi như service bình thường; ghi nhận log, dump và kết thúc lab.

## 9. Mở heap dump bằng Eclipse MAT

Mở MAT, chọn **File → Open Heap Dump** và mở `heap-10k.hprof` trước. Sau đó mở `heap-60k.hprof` hoặc dump OOME để so sánh. Nếu MAT hỏi tạo Leak Suspects Report, có thể tạo để có gợi ý ban đầu; kết luận cuối phải dựa trên Histogram, Dominator Tree và đường tham chiếu.

Các bước phân tích:

1. Mở **Histogram** và nhóm theo class.
2. Tìm `CacheLeakLab$CacheEntry`, `byte[]`, `String` và `ConcurrentHashMap$Node`.
3. Sắp xếp theo số lượng và shallow heap để thấy class tăng theo checkpoint.
4. Chọn các `CacheEntry` hoặc map object liên quan và mở **Dominator Tree**.
5. Tìm object có retained heap lớn; kiểm tra static map có dominator/retained subtree bao gồm payload hay không.
6. Chọn map/cache object và chạy **Path to GC Roots** để tìm strong reference path.
7. Xác nhận đường đi bắt đầu từ static field `CacheLeakLab.CACHE`.
8. So sánh object count/retained heap giữa snapshot 10k và 60k hoặc dump OOME.

Tên menu có thể hơi khác theo phiên bản MAT. Leak Suspects là heuristic, không phải bằng chứng tự động; cần kiểm tra root path và ownership.

## 10. Đọc Histogram

Trong histogram của lab, các class đáng chú ý:

| Class | Vì sao tăng |
|---|---|
| `byte[]` | Mỗi cache entry giữ một payload 2 KiB |
| `CacheLeakLab$CacheEntry` | Mỗi key map tới một entry |
| `String` | Key dạng `entry-N` và một số metadata |
| `ConcurrentHashMap$Node` | Node nội bộ của map giữ key/value reference |
| `ConcurrentHashMap` / table array | Cấu trúc chứa bucket và node của cache |

Shallow heap là kích thước trực tiếp của object/class instance; retained heap là tổng memory có thể được giữ lại nếu object đó không còn tồn tại trong graph theo quan hệ dominator. Với `CacheEntry`, shallow heap nhỏ nhưng nó giữ `byte[]` payload; retained heap mới cho thấy chi phí thực tế mà entry/cache đang giữ.

Đừng chỉ nhìn `byte[]` đứng đầu histogram rồi kết luận `byte[]` là nguyên nhân. Cần tìm object/container nào giữ reference tới chúng.

## 11. Đọc Dominator Tree và Path to GC Roots

Trong lab, đường giữ object dự kiến là:

```text
GC root / classloader
  -> class CacheLeakLab
    -> static field CACHE
      -> ConcurrentHashMap
        -> table / map node
          -> CacheEntry
            -> byte[] payload
```

Dominator Tree giúp tìm object giữ retained heap lớn. Path to GC Roots cho biết tại sao object vẫn reachable. Khi MAT cho thấy static field `CACHE` dẫn tới map, map dẫn tới entry và entry dẫn tới payload, ta có bằng chứng cache giữ object sống.

Kết luận không phải “GC bị lỗi”. GC đang làm đúng vì strong reference từ static cache vẫn tồn tại. Root cause là cache không có eviction/invalidation/TTL và không giới hạn số key.

Nếu Path to GC Roots đi qua thread local, listener, queue hoặc static registry khác, nguyên nhân retention sẽ khác. Luôn theo root path thật trong dump, không áp đặt sơ đồ lab lên ứng dụng khác.

## 12. So sánh nhiều heap dump

Lập bảng ghi lại số entry và retained heap theo snapshot:

| Snapshot | Cache entries | `CacheEntry` count | `byte[]` count | Cache retained heap |
|---|---:|---:|---:|---:|
| 10k | khoảng 10.000 | Ghi từ MAT | Ghi từ MAT | Ghi từ MAT |
| 30k | khoảng 30.000 | Ghi từ MAT | Ghi từ MAT | Ghi từ MAT |
| 60k | khoảng 60.000 | Ghi từ MAT | Ghi từ MAT | Ghi từ MAT |
| 90k | khoảng 90.000 | Ghi từ MAT | Ghi từ MAT | Ghi từ MAT |

Không điền số đo ước lượng vào báo cáo như kết quả thực nghiệm. Dùng số MAT thật của máy lab. Kỳ vọng số `CacheEntry`/payload tăng gần tỷ lệ với số key; retained heap của map tăng theo cache contents.

Heap dump mặc định có thể chạy Full GC trước khi ghi, giúp loại bớt object tạm không còn reachable. Tuy nhiên, khác biệt giữa hai dump vẫn có thể đến từ JIT, class loading, map resize, runtime metadata và thời điểm capture. So sánh đúng object graph/cache dominator, không chỉ tổng heap file size.

## 13. Phân biệt cache growth với memory leak khác

Một cache có thể tăng trong warm-up rồi ổn định ở max weight. Khi đó:

- Cache size/weight đạt trần và eviction bắt đầu.
- Retained heap của cache dao động quanh budget.
- Sau khi traffic giảm, cache có thể vẫn giữ dữ liệu trong TTL nhưng không tăng vô hạn.
- Heap live set sau GC có xu hướng plateau.

Một cache không giới hạn thường có:

- Key cardinality tăng theo thời gian.
- Entry count và retained heap tăng gần tuyến tính theo lượng dữ liệu đưa vào.
- Không có eviction/expiry hoặc invalidation đủ hiệu quả.
- Live set sau GC không giảm tương ứng khi traffic dừng vì cache vẫn giữ strong references.

Nếu cache đã bounded nhưng heap vẫn tăng, kiểm tra object giữ ngoài cache: request đang in-flight, queue, `ThreadLocal`, listener, future chưa hoàn tất, static registry hoặc task giữ payload. Heap dump cho phép truy vết từng root path.

## 14. Sửa lỗi bằng cache có giới hạn

Trong ứng dụng thực, dùng cache có policy rõ ràng thay vì `ConcurrentHashMap` không giới hạn. Một lựa chọn phổ biến là Caffeine với maximum weight và expiration. Thêm dependency Caffeine theo version đã được quản lý trong build của dự án.

Ví dụ:

Đặt phần khởi tạo cache trong class có quyền truy cập nested class `CacheEntry` của lab; method `payloadBytes()` trả kích thước payload để weigher không cần truy cập trực tiếp field private.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

private static Cache<String, CacheEntry> createBoundedCache() {
    return Caffeine.<String, CacheEntry>newBuilder()
            .maximumWeight(64L * 1024 * 1024)
            .weigher((String key, CacheEntry value) ->
                    value.payloadBytes() + key.length() * 2 + 128)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats()
            .build();
}
```

Ở ví dụ này:

- `maximumWeight` đặt tổng weight tối đa ước lượng 64 MiB.
- `weigher` tính trọng số tương đối theo payload, key và overhead ước lượng.
- `expireAfterWrite` giới hạn thời gian giữ entry kể từ lần ghi gần nhất.
- `recordStats` bật thống kê hit/miss/eviction để quan sát.

Weight không phải phép đo retained heap chính xác. Hãy tính thêm key/object overhead, allocator behavior và headroom; chọn maximum weight thấp hơn ngân sách heap thực sự dành cho cache. TTL cũng không đảm bảo object được giải phóng đúng ngay tại thời điểm hết hạn; eviction/maintenance và các reference ngoài cache vẫn ảnh hưởng thời điểm thu hồi.

Nếu không cần TTL, có thể dùng maximum size/weight theo nghiệp vụ. Nếu dữ liệu thay đổi theo event, bổ sung explicit invalidation. Không dùng TTL thay cho giới hạn size vì tốc độ ghi cao vẫn có thể tạo lượng entry lớn trong cửa sổ TTL.

## 15. Kiểm tra ownership sau eviction

Eviction loại entry khỏi cache, nhưng object chỉ trở thành eligible for GC nếu không còn strong reference từ nơi khác. Ví dụ:

- Một request đang dùng value có thể tiếp tục giữ reference sau eviction.
- Một callback/listener có thể capture cache value.
- Một `CompletableFuture` chưa hoàn tất có thể giữ payload.
- Một queue hoặc thread local có thể giữ cùng object.

Không cố gọi `System.gc()` để ép memory giảm trong production. GC là cơ chế quản lý bộ nhớ, không phải cách sửa ownership. Xác minh rằng application không còn giữ reference ngoài cache và quan sát live heap qua nhiều chu kỳ GC.

## 16. Chạy lại workload sau khi sửa

Sau khi thay cache, chạy lại cùng workload và cùng heap limit:

1. Giữ nguyên payload size và key generation để so sánh công bằng.
2. Tăng key count vượt cache maximum weight nhiều lần.
3. Ghi cache estimated size, hit/miss, eviction count và load latency.
4. Chụp heap dump ở các mốc tương tự.
5. So sánh retained heap của cache trong MAT.
6. Dừng workload, chờ TTL/maintenance phù hợp và quan sát live set.
7. Chạy soak test đủ lâu để xác nhận heap không tiếp tục tăng tuyến tính.

Kết quả mong đợi:

- Cache weight/size được eviction để duy trì quanh giới hạn đã định theo semantics và maintenance của thư viện.
- Eviction count tăng khi key cardinality vượt capacity.
- `CacheEntry` và payload count đạt plateau thay vì tăng theo tổng key đã từng thấy.
- Heap live set sau GC ổn định trong một khoảng dao động hợp lý.
- Không có queue/request/thread khác giữ payload vô thời hạn.

Không yêu cầu heap used ngay lập tức trở về mức ban đầu. JVM có thể giữ committed heap để tái sử dụng; hãy so sánh live set/retained heap và process/cgroup metrics, không chỉ nhìn một con số heap committed.

## 17. Thêm metric để phát hiện cache retention sớm

Theo dõi tối thiểu:

| Metric | Ý nghĩa |
|---|---|
| `cache_estimated_size` | Số entry cache ước lượng |
| `cache_estimated_weight` | Tổng weight theo weigher |
| `cache_hit_total` / `cache_miss_total` | Hit và miss count |
| `cache_eviction_total` | Số entry bị eviction |
| `cache_load_duration` | Thời gian load value |
| `cache_load_failure_total` | Lỗi khi load value |
| `cache_entry_age` | Tuổi entry khi được đọc/evict nếu ứng dụng đo được |
| `jvm_heap_used` | Heap used |
| `jvm_gc_pause` | Thời gian pause GC |
| `jvm_allocation_rate` | Tốc độ allocation |
| `process_rss` / `container_memory_current` | Memory process/container |

Đặt cảnh báo khi cache weight tăng kéo dài mà không eviction, hit ratio giảm bất thường, heap live set sau GC tăng qua nhiều chu kỳ hoặc container memory tiến gần limit. Metric label chỉ nên dùng cache name/region có cardinality hữu hạn; không gắn cache key, user ID hoặc object ID.

## 18. Kiểm tra bổ sung ngoài heap dump

Heap dump tập trung vào Java heap. Nếu process memory tăng nhưng heap live set ổn định, cần xem thêm:

- `jcmd <pid> VM.native_memory summary scale=MB` nếu NMT đã bật từ startup.
- `BufferPoolMXBean` cho direct/mapped buffer.
- `/proc/<pid>/smaps_rollup` và RSS/PSS trên Linux.
- Cgroup `memory.current`, `memory.max` và `memory.events`.
- Thread count, executor queue, connection pool và open FD.

Không kết luận cache heap leak chỉ vì container RSS tăng. Direct memory, native allocator, thread stack, file mapping hoặc page cache có thể làm process/container memory tăng mà heap dump không chỉ ra.

## 19. Bài tập mở rộng

1. Thay static `ConcurrentHashMap` bằng cache có maximum weight; đo retained heap sau 10k, 30k, 60k và 90k key.
2. Thử TTL ngắn nhưng bỏ maximum weight; tăng key rate để xem peak cache size trong TTL window.
3. Thử maximum size theo entry count với payload size biến thiên; giải thích vì sao count bound không tương đương byte budget.
4. Thêm một `List<CacheEntry>` static thứ hai giữ lại một phần entry sau eviction; dùng MAT tìm root path bổ sung.
5. Tạo một queue bounded và một queue không bounded; so sánh retained heap khi consumer chậm.
6. Chạy cùng lab với `-Xmx` khác nhau; phân biệt thời điểm OOME với root cause không thay đổi.
7. So sánh histogram trước/sau GC và giải thích object tạm với object được cache giữ.
8. Tạo báo cáo một trang gồm giả thuyết, bằng chứng MAT, root path, retained heap, bản sửa và kết quả soak test.

## 20. Những sai lầm thường gặp

- **Gọi mọi heap tăng là leak:** heap có thể tăng trong warm-up hoặc burst. So sánh live set sau GC qua thời gian.
- **Chỉ nhìn shallow heap:** object nhỏ có thể giữ payload lớn. Dùng retained heap và Dominator Tree.
- **Chỉ xem Leak Suspects:** báo cáo là heuristic. Xác minh Path to GC Roots.
- **Cho rằng GC không thu hồi object bị cache giữ:** object vẫn reachable qua strong reference. Sửa retention policy.
- **Dùng TTL mà không có size/weight bound:** tốc độ ghi cao có thể tạo peak lớn trước expiry.
- **Dùng entry count làm byte budget:** payload size biến thiên. Dùng weight ước lượng và headroom.
- **Cho rằng eviction lập tức giải phóng object:** reference ngoài cache vẫn có thể giữ value.
- **So sánh heap dump khác cách capture:** Full GC, `-all`, JDK và workload khác nhau làm kết quả khó so sánh.
- **Chạy heap dump trên production không chuẩn bị:** dump gây pause/I/O và có thể làm đầy disk; có thể chứa dữ liệu nhạy cảm.
- **Cho rằng `-Xmx` là container memory limit:** process còn native/off-heap/thread stack và runtime overhead.
- **Chỉ nhìn heap committed sau khi sửa:** JVM có thể giữ committed memory để tái sử dụng. Theo dõi live set/retained heap.
- **Gọi `System.gc()` để sửa leak:** không loại bỏ strong reference và không thay thế cache eviction.

## 21. Checklist hoàn thành lab

- [ ] Chạy chương trình trong JVM cô lập với `-Xmx` hữu hạn.
- [ ] Xác nhận đúng PID/JDK bằng `jcmd`.
- [ ] Chụp ít nhất hai heap dump ở các checkpoint khác nhau.
- [ ] Lưu histogram và heap summary cùng timestamp/checkpoint.
- [ ] Tìm `CacheEntry`, `byte[]`, key và map node trong MAT.
- [ ] Xác định Dominator Tree và retained heap của cache.
- [ ] Xác nhận Path to GC Roots qua static field `CACHE`.
- [ ] Phân biệt unbounded cache retention với allocation tạm thời.
- [ ] Thay bằng cache có maximum size/weight và TTL/invalidation phù hợp.
- [ ] Chạy lại cùng workload và xác nhận cache weight/retained heap plateau.
- [ ] Kiểm tra reference ngoài cache và metric eviction.
- [ ] Bảo vệ/xóa heap dump theo policy vì file có thể chứa dữ liệu nhạy cảm.

## 22. Kết luận

Lab tái hiện một cache static không có giới hạn, giữ strong reference tới hàng chục nghìn entry và payload. Heap dump cho thấy object nào chiếm memory; Histogram tìm class tăng, Dominator Tree xác định retained heap và Path to GC Roots giải thích vì sao object vẫn reachable. Khi root path đi từ static cache tới map node, entry và payload, nguyên nhân là cache retention không có bound phù hợp.

Sửa lỗi bằng maximum size/weight, TTL và invalidation theo semantics nghiệp vụ; sau đó chạy lại workload và xác nhận entry count/weight cùng retained heap đạt plateau. Eviction chỉ loại reference từ cache, vì vậy vẫn cần kiểm tra owner khác có giữ value hay không. Kết luận leak phải dựa trên nhiều snapshot, root path và xu hướng live set sau GC, không dựa vào một heap usage sample hoặc một Leak Suspects report.
