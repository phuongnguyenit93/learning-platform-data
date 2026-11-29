# Thiết lập baseline về startup, latency, throughput và footprint trước nâng cấp

## 1. Vì sao phải đo **trước** khi thay JDK?

Khi nâng cấp ứng dụng từ một bản Java đang vận hành (ví dụ JDK 17 hoặc 21) lên **Java 24**, việc ứng dụng **biên dịch được** và **đạt unit tests** mới chỉ chứng minh một phần tính tương thích. JVM, JIT compiler, garbage collector, class loading, AOT/CDS, bảo mật, networking, scheduling và nhiều thư viện chuẩn đều có thể thay đổi. Một service có thể vẫn trả HTTP 200 nhưng **mất thêm 1 giây để sẵn sàng**, **p99 latency tăng**, **throughput giảm** hoặc **vượt hạn mức bộ nhớ container**.

Vì vậy, trước khi đổi JDK, cần thu thập một **baseline (đường chuẩn)**: một bộ số đo, cách đo, dữ liệu đầu vào, môi trường và tiêu chí thành công có thể **tái hiện**. Baseline không phải một con số từ `java -version`, một biểu đồ JVM heap hay một lần chạy benchmark trên máy lập trình viên.

Bài học **“Thiết lập baseline về startup, latency, throughput và footprint trước nâng cấp”** nằm trong chương **Nâng cấp ứng dụng lên Java 24**, thuộc module **JAVA_VERSION_JAVA24**. Mục tiêu là biết **đo cái gì, đo ở đâu, đo trong điều kiện nào, lưu những gì và kết luận ra sao** trước khi thử JDK mới.

> **Phạm vi cập nhật ngày 29/11/2026:** Java 24 là mốc lịch sử của các thay đổi đáng học trong module, **không phải bản JDK mới nhất**. **JDK 27 đã phát hành** và các công cụ được sử dụng trong bài như **GC unified logging, Java Flight Recorder (JFR), `jcmd` và Native Memory Tracking (NMT)** vẫn phù hợp trên JDK 24–27. Đối với dự án mới, hãy chọn **JDK/bản phân phối còn được vendor hỗ trợ** theo chính sách tổ chức. Không khuyến nghị trì hoãn bản vá bảo mật chỉ để giữ Java 24. Phương pháp ở đây cũng dùng được khi nâng từ JDK 17/21 sang JDK 25/27 hoặc một dòng JDK đang được bảo trì khác.

**Bốn nhóm bắt buộc phải có:**

1. **Startup** — từ lúc **khởi chạy process** đến lúc dịch vụ **thực sự sẵn sàng** nhận yêu cầu.
2. **Latency** — phân phối thời gian phản hồi, đặc biệt **p50/p95/p99** và đuôi chậm.
3. **Throughput** — số thao tác **hoàn thành thành công** trong một giây tại cùng khối lượng và giới hạn tài nguyên.
4. **Footprint** — dung lượng heap, native memory, **RSS/container working set** và headroom thực tế.

Hai nhóm nên thu thập kèm theo là **tỷ lệ lỗi/timeout** và **CPU/GC/safepoint activity**: chúng giúp giải thích biến động của bốn nhóm chính, đồng thời ngăn việc công bố số liệu “tốt hơn” vì chương trình không hoàn tất công việc.

Nguồn nền tảng: [Oracle JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html), [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html), [Oracle JDK 24 `java` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), [Oracle JDK 24 Diagnostic Tools](https://docs.oracle.com/en/java/javase/24/troubleshoot/diagnostic-tools.html).

## 2. Định nghĩa chỉ số sao cho hai lần đo **thực sự so sánh được**

Một baseline hữu ích phải có **định nghĩa, đơn vị, cửa sổ quan sát và nguồn số liệu** thống nhất.

| Nhóm | Chỉ số tối thiểu | Đơn vị | Lưu ý |
| --- | --- | --- | --- |
| Startup | **Process launch → readiness** | ms hoặc giây | Đo **từ ngoài JVM**; không dùng riêng thời gian trong `main()` |
| Startup | Launch → **first successful business request** | ms | Readiness 200 không chứng minh kết nối DB/cache và request thật đã ấm |
| Startup | **Warmup time** tới steady-state | giây | Khác với readiness: ứng dụng có thể ready khi JIT/class loading còn tiếp diễn |
| Latency | **p50, p95, p99, max** theo endpoint/transaction | ms | Lấy trên **requests thành công**, báo lỗi/timeout **riêng**, không giấu thất bại |
| Latency | **Timeout/error rate** | % hoặc count | Timeout cần được tính trong hệ quả SLA, không tự xóa khỏi dashboard |
| Throughput | **Successful operations per second** | req/s, jobs/s, records/s | “Thành công” phải cùng định nghĩa nghiệp vụ |
| Throughput | **Sustained throughput at specified load** | req/s | So ở **cùng arrival rate và concurrency/capacity** |
| Footprint | **Java heap used/committed/max** | MiB | `-Xmx` là giới hạn, **không phải** số RAM JVM đang dùng |
| Footprint | **RSS / container memory working set** | MiB | Còn có stacks, metaspace, code cache, direct/native memory |
| Footprint | **Peak memory và OOM count** | MiB, lần | Trung bình RSS thấp nhưng peak vượt cgroup limit vẫn hỏng |
| Chẩn đoán | GC pauses, GC CPU, safepoints, CPU throttling | ms, %, lần | Chỉ để tìm nguyên nhân, không thay thế chỉ số ứng dụng |

**Không dùng trung bình thay cho phân vị.** Nếu 99% yêu cầu rất nhanh nhưng 1% chậm hàng trăm mili giây, average có thể vẫn đẹp trong khi SLO p99 thất bại. **P95/P99 tính trên cùng một cửa sổ và cùng tập thao tác** mới có ý nghĩa; đừng so p99 của endpoint tìm kiếm với p99 của toàn API.

### 2.1. Công thức và đơn vị

Với tổng số `N_ok` giao dịch thành công trong khoảng đo **`T_seconds`**:

\[
\text{Successful throughput} = \frac{N_{\mathrm{ok}}}{T_{\mathrm{seconds}}}
\]

Với `N_total` giao dịch được phát:

\[
\text{Error rate} = \frac{N_{\mathrm{failed}}}{N_{\mathrm{total}}} \times 100\%
\]

Ví dụ minh họa: trong **120 giây** hoàn thành **144.000** requests thành công, throughput là **1.200 req/s**. Nếu có **800 timeout** cùng cửa sổ, **không** được chỉ ghi “1.200 req/s” mà bỏ tỷ lệ thất bại. Một kết quả “nhiều req/s hơn nhưng tỷ lệ lỗi cao” có thể là **hồi quy**, không phải cải tiến.

**Latency p99** là mức thời gian sao cho xấp xỉ **99% số quan sát không vượt quá mức đó**. Các thư viện thống kê có quy tắc nội suy/ước lượng khác nhau; ghi rõ phương pháp và dùng **cùng công cụ** cho mọi lần chạy.

## 3. Khóa những biến số nào trước benchmark?

Nếu môi trường khác nhau, kết quả có thể phản ánh **khác biệt cấu hình**, không phải khác biệt của JDK.

| Biến số | Cần cố định/ghi lại | Tại sao |
| --- | --- | --- |
| **Artifact** | Git commit, checksum JAR, dependencies, schema DB, configuration version | Thay source/library đồng thời sẽ không thể quy kết hiệu ứng JDK |
| **JDK** | Vendor, `java --version`, exact build, architecture, VM options | Mỗi build và provider có thể khác nhau |
| **CPU** | Core count, CPU model, CPU quota/period, cpuset, SMT, throttling | JIT/GC/thread scheduling phụ thuộc tài nguyên |
| **Memory** | Container limit, `-Xms`/`-Xmx`, direct memory policy, page size | Heap size và native headroom thay latency/RSS |
| **GC** | Collector thực tế, GC-specific flags và log setup | G1/ZGC/Shenandoah có thuật toán khác nhau |
| **CDS/AOT** | Cache nào đã tồn tại, còn hợp lệ hay không, train/profile mode | Tác động mạnh lên startup/warmup |
| **Concurrency** | Số client connections, inflight requests, workers, virtual/platform threads | Chênh lệch contention và queueing |
| **Dữ liệu** | DB snapshot, tỷ lệ cache hits, payload distribution, key cardinality | Cold/warm cache thay hiệu năng |
| **Network** | Load generator, RTT, TLS, DNS, proxy/load balancer | p99 thường nằm ngoài JVM |
| **JVM instrumentation** | JFR, GC logs, NMT, profiler, agents, metrics exporters | Việc đo **cũng** tạo overhead |
| **OS & runtime** | Kernel, filesystem, container runtime, image digest, cgroups v1/v2 | Thay đổi memory/cpu accounting |
| **Thời gian** | Time window, background jobs, cron, compaction, deploy events | Nhiễu do công việc ngoài benchmark |

**Có hai kiểu so sánh khác nhau, phải ghi nhãn rõ:**

- **Isolation run:** A = JDK cũ, B = JDK mới, cố giữ **artifact, GC selection, heap, CPU, flags tương thích, load** như nhau. Dùng để phát hiện tác động nâng JDK.
- **Realistic target run:** B = JDK mới **theo cấu hình khuyến nghị sau migration**, có thể dùng defaults/tính năng mới. Dùng để đánh giá triển khai cuối cùng.

Không suy diễn “một cải tiến do JDK 24” nếu cùng lúc bật AOT cache, đổi G1 sang ZGC, đổi `-Xmx` hoặc thay client HTTP.

### 3.1. Tạo manifest để kết quả có thể truy nguyên

Ví dụ biểu mẫu lưu **cùng** mỗi lượt:

```yaml
run_id: baseline-oldjdk-steady-01
app_git_sha: "<commit-hash>"
artifact_sha256: "<sha256>"
jdk_vendor: "<vendor>"
jdk_version_output: "<complete java --version>"
vm_options: "<non-secret effective options>"
gc: G1
heap_xms: "512m"
heap_xmx: "512m"
cpu_limit: "2 CPU"
memory_limit: "1024 MiB"
machine_and_container_image: "<recorded identifiers>"
database_snapshot: "<test dataset version>"
cache_state: "warm"
load_profile: "steady-state, 400 req/s"
warmup_duration_seconds: 120
measurement_duration_seconds: 300
observability: "GC log on, JFR off, NMT off"
```

Các giá trị trong biểu mẫu là **placeholder**, không phải số liệu thực nghiệm hay cấu hình bắt buộc. Đừng ghi **password, access token, private key, full JVM system properties chứa secrets** vào manifest. Bảo vệ logs, JFR files và command lines vì chúng có thể chứa đường dẫn, endpoints hoặc tham số nhạy cảm.

## 4. Startup baseline: đo từ đúng điểm bắt đầu tới đúng điểm kết thúc

### 4.1. Ba định nghĩa startup khác nhau

```text
Process launch
  │
  ├── JVM initialization, class loading, dependency injection, services
  │
  ├── Application logs "started" ──────┐ có thể CHƯA sẵn sàng
  │                                     │
  ├── Readiness check thành công <──────┘ T_ready
  │
  ├── First business request thành công           T_first_request
  │
  └── JIT/cache/connection pools ấm dần ──────── T_steady
```

**Ba mốc thường khác nhau:** `time-to-ready`, `time-to-first-request` và `time-to-steady-state`. Một service HTTP có thể báo readiness = 200 nhưng yêu cầu đầu vẫn chậm vì lazy initialization, TLS handshake, DNS, class loading hoặc connection pool chưa ấm.

Với **batch/CLI programs**, thay readiness bằng **thời gian từ process launch tới khi xuất kết quả hợp lệ hoặc exit code 0**. Không gắn health probe HTTP vào một chương trình không phải server.

**Đo từ bên ngoài JVM** nếu muốn so startup toàn phần: `System.nanoTime()` được gọi trong `main` **không** tính thời gian JVM khởi tạo trước `main`. Có thể dùng stopwatch trong process để tách các giai đoạn, nhưng không lấy nó thay `process-start-to-ready`.

### 4.2. Cold start và warm start

**Cold start** cần quy định rõ cold ở lớp nào:

- **New JVM process**, không giữ application objects — nhưng OS page cache có thể vẫn ấm.
- **Cold application caches** như connection pools, local cache, DB cache.
- **Cold OS filesystem/page cache**, khác hoàn toàn với một JVM restart thông thường.
- **CDS/AOT cache** tồn tại từ lần chạy trước hay được tạo/không sử dụng.

Trong thực tế, “cold” không nhất thiết là “xóa mọi cache của OS” — việc ép drop caches có thể ảnh hưởng cả máy và làm test xa điều kiện production. Thay vì cố hủy toàn bộ hệ thống cache, **định nghĩa trạng thái cache chính xác** và dùng cùng quy tắc cho cả A/B.

**Thực hành đề xuất:** ít nhất **10–20 lần launch độc lập** theo một quy trình có thể tái lập, ghi median, p95 và từng outlier; chạy cold-like và warm riêng. Đây là **ví dụ về kế hoạch đo**, không phải một chuẩn số lần cố định cho mọi SLA; tăng repetitions nếu biến động lớn.

### 4.3. Cấu hình AOT/CDS là một biến số thực sự

**JDK 24 có AOT cache (JEP 483)** hỗ trợ cải thiện startup/warmup khi training và deployment phù hợp. Cache có thể phụ thuộc **application/classpath, đúng JDK release, OS và CPU architecture**, nên **không mặc định tái sử dụng archive giữa các JDK**. Các bản JDK sau còn phát triển AOT theo các mốc riêng.

Nếu baseline JDK cũ không dùng AOT còn target dùng AOT, kết quả là **“JDK mới + AOT rollout”**, không chỉ là thay VM version. Nên đo **bước A/B cô lập** và **bước tối ưu** tách biệt:

1. JDK cũ với cấu hình nguồn hiện hành.
2. JDK mới với flags tương ứng, **chưa thêm cơ chế AOT mới**.
3. JDK mới với AOT/CDS được cấu hình, training và cache hợp lệ theo docs của release đó.

Không chuyển nguyên bộ flags AOT/CDS của JDK 24 sang JDK 27 mà không kiểm tra `java --help-extra` và release manual, vì default/định dạng cache có thể thay đổi theo phiên bản.

Nguồn: [JEP 483](https://openjdk.org/jeps/483), [Oracle `java` JDK 24 — Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), [Oracle `java` JDK 27 — AOT Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 5. Latency baseline: phân phối theo **nghiệp vụ** và trạng thái tải

### 5.1. Chọn giao dịch đại diện

Không gom tất cả requests vào một latency histogram chung rồi dùng một p99. Hãy chọn các nhóm:

- `GET /catalog/items/{id}` — read path, có cache, nhiều request nhỏ.
- `POST /orders` — write path, DB transaction, idempotency và contention.
- `POST /search` — CPU-heavy, serialization và payload lớn.
- Consumer message/job — thời gian **từ nhận job tới hoàn tất thành công**.

Với mỗi nhóm, dùng **cùng payload distribution, authentication model, dữ liệu, response validation và phía downstream** giữa hai JDK. Một endpoint chỉ trả response từ cache nóng sẽ bỏ sót tác động lên DB, networking hoặc allocation profile.

**Nguồn số liệu lý tưởng:** load generator đo **end-to-end** tại client, kết hợp server-side spans/histograms để phân tách. Dấu mốc server trong `main`/controller không bao gồm network, queue trước JVM hoặc retry ở client.

### 5.2. Percentiles không thay thế tỷ lệ lỗi

Một service trả 90% request rất nhanh, còn 10% timeout, có thể hiển thị p99 của **những request thành công** rất thấp. Vì vậy mỗi điểm latency phải đi kèm:

- Requests gửi/hoàn thành/thất bại, timeout, status 4xx/5xx (phân biệt lỗi client có chủ ý và lỗi server).
- **Response-size và business outcome**: việc bỏ xử lý/không trả payload không phải tối ưu hợp lệ.
- **Cửa sổ quan sát, arrival rate, inflight concurrency**.

Đừng chỉ nhìn p99 trên **tổng toàn thời gian**: có thể chia **warmup, steady, peak, recovery**; một p99 tổng làm mờ regression chỉ xảy ra khi traffic burst.

### 5.3. Tránh coordinated omission

Nếu load generator dùng mô hình **closed-loop**, nó chỉ gửi request tiếp theo sau khi request trước kết thúc. Khi server chậm, tốc độ gửi tự giảm và latency đã đo có thể **đẹp hơn** so với hệ thống thật vẫn nhận yêu cầu ở arrival rate cố định.

Trong thử tải nghiêm túc, nếu traffic production theo lịch đến **open-loop**, dùng công cụ/thiết lập mô phỏng **arrival rate cố định** và ghi nhận queueing/timeout trong toàn hệ thống. Một bài thử closed-loop vẫn có ích để tìm capacity nhưng phải ghi nhãn như vậy. **Không** so p99 của open-loop ở JDK cũ với closed-loop ở JDK mới.

## 6. Throughput baseline: đo **hoàn tất thành công** ở cùng tải

Throughput nên được chia thành ít nhất ba chế độ:

1. **Steady-state:** tỷ lệ yêu cầu dưới mức bão hòa, ví dụ một service ở 50–70% capacity ước tính.
2. **At-target-load:** arrival rate và payload đúng peak dự kiến trong SLA.
3. **Saturation test:** tăng tải có kiểm soát tới khi throughput ngừng tăng hoặc p99/errors vượt ngưỡng — thực hiện trên **môi trường thử nghiệm được phép**, không tự động gây quá tải production.

Ghi **số request phát**, **số thành công**, **error/timeout**, **retries**, **request size** và **độ dài cửa sổ**; không chỉ ghi raw HTTP RPS từ reverse proxy. Với batch job, đơn vị là **records/s có kết quả đúng**; với ingestion, có thể thêm lag/backlog để phát hiện việc “tăng throughput” do bỏ bước xử lý.

**Đảm bảo downstream không trở thành nút thắt khác nhau giữa A/B:** DB connection pool, circuit breakers, rate limits, API quota, storage IOPS và cache hit rate phải được ghi nhận. Nếu DB saturation giống nhau ở cả A và B, một cải tiến JVM CPU có thể **không hiện ra** trong throughput, nhưng có thể hiện ra ở CPU/headroom.

### 6.1. Cùng CPU quota không có nghĩa cùng CPU thật

Trong Kubernetes/container:

- CPU limits/throttling quyết định lượng CPU JVM thực sự có thể sử dụng.
- `availableProcessors()`, JVM container ergonomics và số GC/JIT workers có thể phụ thuộc **cgroup settings**.
- Host noisy neighbors, turbo frequency, NUMA locality và container placement làm kết quả thay đổi.

Trong manifest cần ghi **CPU limit, CPU throttled time, CPU saturation và node characteristics**. Lặp các test xen kẽ A/B (ví dụ A-B-B-A), hoặc chạy trên node chuẩn có kiểm soát để giảm ảnh hưởng thay đổi theo thời gian.

## 7. Footprint baseline: **heap, native, RSS** không phải một chỉ số

### 7.1. Các vòng bộ nhớ

```text
Container / process memory footprint
  ├── Java heap (đối tượng sống, vùng heap committed)
  ├── Metaspace, class metadata và code cache
  ├── JVM/native runtime allocations và GC bookkeeping
  ├── Thread stacks và bộ đệm runtime
  ├── DirectByteBuffer, off-heap, malloc/JNI/FFM/native libraries
  ├── Memory-mapped files, shared libraries, pages
  └── Các vùng memory được OS/container accounting tính theo chính sách

-Xmx: giới hạn Java heap, KHÔNG phải tổng RSS hay tổng container limit.
```

**Đừng cộng đơn giản `heap used + native committed = RSS`**: cơ chế virtual memory mapping, shared pages, page cache và container accounting không trùng nhau. **NMT** theo dõi phần memory **được HotSpot quản lý**, nhưng **không bao phủ toàn bộ allocations do native third-party/JNI code thực hiện**. Để biết memory limit sẽ OOM hay không, phải đo thêm từ **OS/container**.

### 7.2. Bốn cách nhìn bổ sung nhau

| Thước đo | Công cụ | Điều nó thực sự mô tả |
| --- | --- | --- |
| `heap used/committed/max` | JFR GCHeapSummary, GC logs, `jcmd GC.heap_info` | Java heap; committed khác với occupied/live set |
| `NMT reserved/committed` | `-XX:NativeMemoryTracking=summary` + `jcmd VM.native_memory` | Memory/virtual address space do HotSpot theo dõi; **reserved không phải RSS** |
| `Process RSS` | `ps`/`/proc`/OS metrics/`Get-Process` | Resident pages của process theo OS; có thể tính shared pages khác nhau |
| `Container memory.current / working set` | cgroup metrics, runtime/container monitoring | Memory theo container/cgroup, gồm những phần không nằm trong Java heap |

**Ví dụ giả định:** Một container có memory limit **1.024 MiB**, `-Xmx=768m`. Không nên suy “còn dư 256 MiB cho native chắc đủ”. Metaspace, code cache, thread stacks, direct memory, libc, JIT/GC và workload peaks có thể vượt mức đó. **Headroom** phải dựa trên **peak RSS/container memory và OOM history** của bài test thật, không dựa vào phép trừ cứng.

### 7.3. Các mốc footprint cần ghi

- **Sau JVM launch** nhưng trước readiness (startup peak).
- **Ngay sau readiness**.
- **Sau warmup**, khi JIT/class loading và caches đã ổn.
- **Steady load**, ví dụ median và p95 of container working set theo chuỗi thời gian.
- **Peak load**, **peak RSS/container memory** và **khả năng phục hồi sau peak**.
- **Sau một giai đoạn kéo dài**, để tìm memory growth/leak hoặc tụt headroom.

Với **NMT**, nên đo trên **một lượt profiling riêng** vì bật tính năng này có **overhead**; không so thẳng throughput của “JDK cũ không NMT” với “JDK mới có NMT” rồi quy lỗi cho Java mới.

Nguồn: [Oracle JDK 24 Diagnostic Tools — Native Memory Tracking](https://docs.oracle.com/en/java/javase/24/troubleshoot/diagnostic-tools.html), [Oracle JDK 27 Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html).

## 8. Thu thập dữ liệu bằng **JDK tools** còn áp dụng trên JDK 24–27

### 8.1. Ghi đúng phiên bản và startup flags

```bash
# Lệnh đọc-only, chạy với JDK dùng cho từng lượt benchmark.
java --version
javac --version
java -XshowSettings:vm -version
java -XshowSettings:system -version

# Khi service đang chạy: thay PID bằng process id thật.
jcmd PID VM.command_line
jcmd PID VM.flags
jcmd PID GC.heap_info
```

**`PID` chỉ là placeholder**, không phải một từ khóa tự động của `jcmd`. Dùng `jcmd -l` hoặc công cụ OS để tìm process ID, lưu ý trong container PID namespace có thể khiến `jcmd -l` ngoài container không thấy JVM. `jcmd` cần chạy với quyền phù hợp, thường **cùng effective user** với target JVM.

**Bảo mật:** `VM.command_line` và các system properties có thể lộ endpoint, password, token hoặc credentials nếu được truyền vào JVM args. Không upload nguyên output lên issue tracker công khai hoặc log store không bảo vệ; cần redaction theo chính sách.

### 8.2. GC logs và safepoints

Tạo folder `logs` trước, rồi launch cùng flags ở mọi lượt nếu muốn so sánh trực tiếp:

```bash
mkdir -p logs
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -Xlog:gc*,safepoint=info:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
     -jar service.jar
```

**Lệnh là mẫu cho một service có `service.jar` thật**, không phải JAR được cung cấp trong bài. `-Xms512m`/`-Xmx512m`/`UseG1GC` chỉ là **ví dụ cố định tham số**: **không tự thay collector hoặc heap thực tế của sản phẩm** mà chưa ghi nhận, và chỉ dùng trên môi trường đủ RAM. Trên PowerShell, đặt lệnh trên một dòng hoặc dùng ký tự nối dòng hợp lệ của PowerShell thay dấu `\` cuối dòng của Bash.

Thu thập **GC pause duration, Full GC count, concurrent GC CPU, safepoint time, heap after GC, allocation pressure** và correlate với p99. Nhưng một **GC pause 10 ms không đồng nghĩa request p99 = 10 ms** — latency còn chứa queue, DB, IO, CPU scheduling, locks và application logic.

Oracle mô tả **Unified Logging `-Xlog:gc*`** và ý nghĩa GC log ở [Java 24 GC Tuning Guide](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-collector-implementation.html). Nếu dùng ZGC/Shenandoah ở source/target, log event structure có thể khác; **đừng so “young GC count” trực tiếp như cùng một metric giữa collectors**.

### 8.3. JFR cho phần việc trong JVM

**JFR** cung cấp recording các sự kiện runtime như garbage collection, safepoints, thread scheduling, allocations và CPU, tùy settings/events được bật. Với một JVM đang chạy:

```bash
# Bắt đầu profiling window trên cùng JVM có PID thật.
jcmd PID JFR.start name=upgrade_baseline settings=profile

# Chạy load test / traffic được phép trong cửa sổ đã định.

# Xuất file mà không buộc phải restart service.
jcmd PID JFR.dump name=upgrade_baseline filename=logs/steady.jfr
jcmd PID JFR.stop name=upgrade_baseline

# Kiểm tra recording bằng JDK tool.
jfr summary logs/steady.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.CPULoad \
    logs/steady.jfr
```

Tại startup có thể dùng:

```bash
java -XX:StartFlightRecording=filename=logs/startup.jfr,settings=default,dumponexit=true \
     -jar service.jar
```

Lưu ý: `dumponexit=true` chỉ viết file khi JVM **kết thúc** nếu recording vẫn chạy và cấu hình cho phép; **không** kỳ vọng file đã tồn tại ngay khi service ready. Nếu cần snapshot giữa lúc chạy, dùng `jcmd JFR.dump`. File `.jfr` có thể chứa tên class/method, host, URL hoặc dữ liệu nhạy cảm; quản lý retention và quyền truy cập.

**JFR không thay thế request metrics từ phía client.** Nó giải thích nguồn gây latency, không tự biết tất cả các nghiệp vụ/SLO nếu ứng dụng không emit custom JFR events hoặc telemetry của framework.

Nguồn: [Oracle JDK 24 `jfr` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html), [Oracle JDK 24 `jcmd` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html).

### 8.4. Native Memory Tracking để chẩn đoán footprint

**Bật NMT lúc khởi động** một lượt riêng:

```bash
java -XX:NativeMemoryTracking=summary \
     -Xms512m -Xmx512m \
     -jar service.jar
```

Khi đã warmup xong và có process ID:

```bash
jcmd PID VM.native_memory summary scale=MB
jcmd PID VM.native_memory baseline

# Sau 5-15 phút ở load cố định:
jcmd PID VM.native_memory summary.diff scale=MB
```

Nếu cần call sites, `NativeMemoryTracking=detail` cung cấp dữ liệu sâu hơn nhưng có thể thêm overhead; tránh bật như mặc định production mà chưa đánh giá chi phí. **Không thể bật full NMT tracking hồi tố** trong JVM đã khởi động với mode `off` rồi kỳ vọng có lịch sử allocations đầy đủ. NMT cũng **không** đo toàn bộ native memory của thư viện bên thứ ba.

**Các mốc số liệu NMT:** `reserved` = vùng địa chỉ ảo được giữ chỗ; `committed` = memory JVM đã cam kết sử dụng, không phải toàn bộ **RSS**. Vì thế báo cáo phải giữ cột NMT và RSS/container measurements **riêng biệt**.

### 8.5. Tránh những lệnh có thể làm méo bài đo

`jcmd PID GC.class_histogram` và đặc biệt `GC.heap_dump` có **impact cao**, có thể pause hoặc yêu cầu GC và tạo rất nhiều IO. `jcmd PID GC.heap_info` cũng có impact theo môi trường. Nếu phải dùng, hãy thực hiện trong **lượt điều tra riêng** hoặc ngoài cửa sổ throughput/latency, đánh dấu thời điểm vào biểu đồ. Không kích hoạt `System.gc()` để “chuẩn hóa” trạng thái heap rồi coi nó là workload đại diện.

## 9. Lab startup: đo **process launch → readiness** bằng Bash trên Linux

Ví dụ sau dùng **GNU `date`** (hỗ trợ `%s%N` để lấy nanoseconds), `curl` và Bash. Nó **chỉ chạy khi bạn đã có một service JAR** với endpoint **`http://127.0.0.1:8080/ready`**, và **chỉ dùng trên môi trường thử nghiệm được phép**. Không chạy script này lặp nhiều lần trên production.

Tạo file `measure-readiness.sh` ở workspace thử nghiệm:

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p logs
start_ns=$(date +%s%N) # GNU date; macOS/BSD cần cách đo khác.

# Chính xác những flags này phải nhất quán cho các lượt so sánh.
java -Xms512m -Xmx512m -XX:+UseG1GC -jar service.jar \
  > logs/service-startup.log 2>&1 &
pid=$!
ready=0

for attempt in $(seq 1 600); do
  if ! kill -0 "$pid" 2>/dev/null; then
    echo "JVM exited before readiness; inspect logs/service-startup.log" >&2
    wait "$pid" || true
    exit 1
  fi

  # Readiness phải chỉ thành công khi dependency/health đã thật sự sẵn sàng.
  if curl --fail --silent --show-error \
      --connect-timeout 1 --max-time 1 \
      --output /dev/null http://127.0.0.1:8080/ready 2>/dev/null; then
    ready=1
    break
  fi
  sleep 0.1
done

if [ "$ready" -ne 1 ]; then
  echo "Readiness did not succeed within probe window" >&2
  # Không kill production service; ở môi trường lab thì dọn process riêng.
  exit 1
fi

end_ns=$(date +%s%N)
elapsed_ms=$(( (end_ns - start_ns) / 1000000 ))
printf 'pid=%s ready_ms=%s\n' "$pid" "$elapsed_ms"
# Service vẫn tiếp tục chạy để bạn đo first request / warmup.
# Khi kết thúc lab, dừng chính process này qua deployment/test harness.
```

**Lưu ý về độ chính xác:** phép đo bao gồm thời gian tạo process và **chu kỳ polling** (tối đa có sai số/độ trễ phụ thuộc khoảng 100 ms và timeout). `curl` kết nối localhost nên có network stack overhead. Muốn so p95 startup ở mức vài chục ms, giảm poll interval và dùng công cụ đo chuyên dụng; **giữ khoảng polling giống nhau** giữa A/B. GNU `date +%s%N` không phổ biến trên macOS mặc định; script này **không được quảng bá là portable POSIX**.

**Bắt buộc dừng và cô lập:** trước lần launch sau, **dừng instance cũ** và chắc chắn port 8080 được trả lại; nếu không, probe có thể đọc readiness từ **process cũ** rồi cho startup “0 ms”. Ghi process ID, container ID và port của chính lần đo; trên Kubernetes, xác định probe thực sự trỏ tới pod mới chứ không phải service load balancer đang dùng replica cũ.

Trên Windows PowerShell, có thể dùng `[System.Diagnostics.Stopwatch]::StartNew()` để đo monotonic elapsed time, `Start-Process -PassThru` và `Invoke-WebRequest -UseBasicParsing` để polling readiness. Đảm bảo `-ArgumentList`, paths có dấu cách và cổng gắn đúng **process thử nghiệm**. Đây là workflow tương đương, không cần sao chép cú pháp Bash sang PowerShell.

## 10. Lab Java 24: đo latency và throughput trên **GET endpoint được phép**

Chương trình độc lập dưới đây dùng **Java 24 API chuẩn**: `HttpClient`, `ExecutorService`, `System.nanoTime()`, thu thập **số thành công/lỗi**, **p50/p95/p99 của requests thành công** và **successful throughput**.

**Quan trọng:** Đây là **closed-loop load generator đơn giản** để học cách thu số. Nó **không** kiểm soát arrival rate theo open-loop, không đo phối hợp nhiều endpoints, không thay thế công cụ thử tải chuyên nghiệp. **Chỉ gọi một HTTP GET idempotent trên endpoint mà bạn sở hữu/được phép thử**; không gửi hàng loạt requests tới site hoặc dịch vụ người khác.

Tạo `HttpBaseline24.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class HttpBaseline24 {
    record Sample(long durationNanos, boolean success) { }

    private static double millis(long nanos) {
        return nanos / 1_000_000.0;
    }

    private static double percentile(List<Long> sorted, double fraction) {
        if (sorted.isEmpty()) return Double.NaN;
        int rank = (int) Math.ceil(fraction * sorted.size()) - 1;
        int index = Math.max(0, Math.min(rank, sorted.size() - 1));
        return millis(sorted.get(index));
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            System.err.println(
                "Usage: java HttpBaseline24 <GET-URL> <requests> <concurrency>");
            System.exit(2);
        }

        URI uri = URI.create(args[0]);
        if (!"http".equalsIgnoreCase(uri.getScheme())
                && !"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException("Only HTTP(S) URLs allowed");
        }
        int requests = Integer.parseInt(args[1]);
        int parallelism = Integer.parseInt(args[2]);
        if (requests < 1 || requests > 100_000
                || parallelism < 1 || parallelism > 128) {
            throw new IllegalArgumentException("Out of lab safety bounds");
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .timeout(Duration.ofSeconds(10))
                .build();

        try (HttpClient client = HttpClient.newBuilder()
                        .connectTimeout(Duration.ofSeconds(3))
                        .followRedirects(HttpClient.Redirect.NEVER)
                        .build();
             ExecutorService workers =
                        Executors.newFixedThreadPool(parallelism)) {

            List<Future<Sample>> pending = new ArrayList<>();
            long start = System.nanoTime();

            for (int i = 0; i < requests; i++) {
                pending.add(workers.submit(() -> {
                    long begin = System.nanoTime();
                    try {
                        HttpResponse<Void> response = client.send(
                                request, HttpResponse.BodyHandlers.discarding());
                        int status = response.statusCode();
                        boolean ok = status >= 200 && status < 300;
                        return new Sample(System.nanoTime() - begin, ok);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        return new Sample(System.nanoTime() - begin, false);
                    } catch (Exception ex) {
                        return new Sample(System.nanoTime() - begin, false);
                    }
                }));
            }

            List<Long> successfulLatencies = new ArrayList<>();
            int failed = 0;
            for (Future<Sample> future : pending) {
                Sample sample = future.get();
                if (sample.success()) {
                    successfulLatencies.add(sample.durationNanos());
                } else {
                    failed++;
                }
            }
            double seconds = (System.nanoTime() - start) / 1_000_000_000.0;
            Collections.sort(successfulLatencies);
            int ok = successfulLatencies.size();

            System.out.printf("sent=%d ok=%d failed=%d%n",
                    requests, ok, failed);
            System.out.printf("duration=%.3f s success_rps=%.2f%n",
                    seconds, ok / seconds);
            System.out.printf("success_latency_ms p50=%.3f p95=%.3f p99=%.3f%n",
                    percentile(successfulLatencies, 0.50),
                    percentile(successfulLatencies, 0.95),
                    percentile(successfulLatencies, 0.99));
        }
    }
}
```

Ví dụ sử dụng với **dịch vụ thử nghiệm thuộc quyền kiểm soát của bạn**:

```bash
javac --release 24 HttpBaseline24.java

# Warmup RIÊNG, bỏ số liệu này khỏi steady measurement.
java HttpBaseline24 http://127.0.0.1:8080/api/test-read 500 8

# Steady measurement; thay URL và load theo giới hạn được phê duyệt.
java HttpBaseline24 http://127.0.0.1:8080/api/test-read 5000 8
```

**Chỉ số được tạo ra:**

- `sent`: tổng requests đã gửi; `ok`: chỉ **HTTP 2xx**; `failed`: HTTP không 2xx hoặc exception/timeout.
- `success_rps`: requests **thành công** chia tổng thời gian đo.
- `success_latency_ms`: p50/p95/p99 **chỉ của 2xx** theo phương pháp *nearest-rank*.

**Không coi latency của 2xx là toàn bộ SLO:** nếu timeout/failed tăng, các requests đó bị loại khỏi percentile. Khi đánh giá release, kết hợp histogram có timeout budget hoặc công cụ open-loop ghi độ trễ của **mọi scheduled arrival**, và đặt **ngưỡng error/timeout riêng**. Chương trình cũng **đặt 5.000 tasks trong queue rồi chờ**, nên latency báo về không bao gồm thời gian **chờ trong queue load generator** — không dùng số này làm một phép đo arrival-to-completion. Với hệ thống thật, đo thêm request correctness, payload, retries, HTTP status và metrics từ gateway.

**Tính an toàn/khả năng tái lập:** Không tự nâng `parallelism`/`requests` để tìm saturation trên production. Dừng test nếu có phản hồi lỗi tăng hoặc endpoint cần authentication không được cấu hình; dùng công cụ/thư viện HTTP được phê duyệt cho giao dịch thật. Mã không xuất dữ liệu nhạy cảm và không gửi POST, nhưng URL có thể bị lưu trong shell history; tránh đưa token vào query string.

## 11. Quy trình baseline trước và sau nâng cấp

### 11.1. Chọn ba môi trường/kịch bản đo

| Kịch bản | JDK / flags | Câu hỏi trả lời |
| --- | --- | --- |
| **A — Before** | **JDK nguồn** đang vận hành với config thật | Hôm nay startup, p99, RPS, RSS là bao nhiêu? |
| **B — Isolated JDK change** | **JDK mục tiêu** trên **cùng app artifact, load, quota và GC/heap flags tương thích** | Thay JDK đơn thuần làm thay đổi gì? |
| **C — Intended deployment** | JDK mục tiêu + các tối ưu/chính sách mới được chọn riêng (ví dụ AOT hợp lệ) | Nếu thực sự triển khai config đích, SLO có đạt không? |

Khi baseline một hệ thống đang ở JDK 17/21 để **học nâng lên JDK 24**, target B có thể là Java 24. **Trong năm 2026**, nếu sản phẩm muốn nâng lên JDK 27 hoặc một JDK được vendor hỗ trợ dài hạn, dùng **JDK đó làm target** thay vì triển khai Java 24 chỉ vì cấu trúc module học tập.

### 11.2. Trình tự một run điển hình

```text
1. Freeze artifact + data + JVM/OS/container configuration
2. Khởi động process riêng → đo startup/readiness/first request
3. Warmup fixed duration hoặc warmup tới steady criteria
4. Steady load window → thu latency, throughput, errors, CPU, RSS
5. Peak/burst load window → đo tail latency, peak RSS, throttling
6. Recovery window → đo GC/memory/backlog quay về bình thường
7. Export GC logs, JFR (diagnostic runs), metrics và manifest
8. Tear down instance, ghi lại run result và lặp với run ID khác
```

**Không đo trực tiếp trong lúc mở JFR `profile`, NMT `detail` hoặc heap dump rồi so với lượt không bật chúng.** Có thể thu **GC log, low-overhead metrics** trong tất cả runs; thực hiện **diagnostic runs** có thêm instrumentation để giải thích hồi quy. Nếu tổ chức quyết định JFR luôn-on production, bật cùng một cấu hình JFR ở cả A/B.

### 11.3. Lặp run và giảm nhiễu

- Lặp A/B trên **cùng phần cứng chuẩn** hoặc các node có profile tương đương, không để jobs nền không kiểm soát làm lệch kết quả.
- Sắp thứ tự **A-B-B-A** hoặc randomize và lưu timestamp/node để giảm hiệu ứng thời gian/cache.
- Lưu **raw time series và histogram** bên cạnh các percentiles tổng hợp; không chỉ ghi một số trung bình.
- Với startup, báo **cold-like** và **warm OS cache** riêng; với throughput, báo từng mức arrival rate.
- Tách **time window warmup** khỏi **measurement** theo điều kiện được định nghĩa trước; không nhìn kết quả rồi tùy ý loại outliers bất lợi.

## 12. Scorecard minh họa: đặt ngưỡng trước, không chỉnh theo kết quả

Một scorecard nên được review **trước khi nâng JDK** bởi đội ứng dụng, SRE và chủ sở hữu SLO. Dữ liệu dưới đây **hoàn toàn giả định**, để thấy cách ra quyết định:

| Chỉ số | A — JDK nguồn | B — JDK mục tiêu | Ngưỡng giả định | Đánh giá |
| --- | ---: | ---: | --- | --- |
| Startup p95 (process → ready) | 3.0 s | 3.2 s | **≤ 4.0 s** | Đạt |
| First-request p99 | 110 ms | 118 ms | **≤ 150 ms** | Đạt |
| Steady request p99 ở 400 req/s | 74 ms | 89 ms | **≤ 80 ms** | **Không đạt** |
| Successful throughput ở test capacity | 1.200 req/s | 1.260 req/s | **≥ 1.140 req/s** | Đạt |
| Error/timeout rate ở peak | 0.05% | 0.05% | **≤ 0.10%** | Đạt |
| Peak container working set | 720 MiB | 805 MiB | **≤ 900 MiB** | Đạt |
| Full GC hoặc container OOM | 0 | 0 | **0** | Đạt |

Mặc dù target throughput tăng, một **p99 tại đúng tải SLO** đã vượt 80 ms: **không rollout theo ngưỡng hiện tại**. Cần tìm nguyên nhân và đo lại **cùng workload**, hoặc được chủ sở hữu SLO phê duyệt một thay đổi yêu cầu có căn cứ.

**Phân biệt “đạt ngưỡng tuyệt đối” và “hồi quy so với baseline”:** Một p99 89 ms có thể vẫn thấp hơn một SLO khác, nhưng đã tăng khoảng **20%** từ 74 ms. Nếu tổ chức có *regression budget* (ví dụ không tăng quá 10%), cũng cần so với ngưỡng đó. Ngưỡng là **quyết định kỹ thuật/nghiệp vụ**, không phải giá trị mặc định do JDK cung cấp.

### 12.1. Baseline thực tế cần kèm uncertainty

Thay vì ghi “startup = 2.314 s” từ một lần chạy, báo **median + p95 + min/max hoặc confidence interval** qua nhiều lần. Với percentile p99 ở tập chỉ vài chục requests, ước lượng rất không ổn định; cần nhiều quan sát hơn, đặc biệt khi mục tiêu là tail latency. Không áp dụng statistical significance máy móc từ một số ít lượt benchmark có môi trường không độc lập.

## 13. Khi số liệu xấu đi: ghép triệu chứng với nguyên nhân có thể

| Hồi quy thấy được | Dữ liệu kiểm tra tiếp | Gợi ý điều tra |
| --- | --- | --- |
| **Startup tăng** | Class loading/JIT/JFR startup, CDS/AOT logs, dependency initialization | AOT/CDS cache không hợp lệ, app cold cache, DNS/TLS/DB lazy init |
| **First request chậm** | Trace đầu tiên, JIT, connection pool, TLS handshake | Service ready nhưng chưa warmup hoặc downstream cold |
| **p99 tăng, throughput giữ nguyên** | GC/safepoint logs, CPU throttling, locks, IO spikes | Tail bị chi phối bởi GC, contention hoặc OS/network |
| **Throughput giảm ở cùng arrival rate** | CPU per request, JFR allocation/compilation, DB saturation | Hot path regression, backpressure, JIT changes hoặc bottleneck downstream |
| **Throughput tăng nhưng error rate tăng** | HTTP outcomes, retries, queue depth, validation | Không thật sự hoàn thành nghiệp vụ; không công nhận tối ưu |
| **Heap used tăng nhưng RSS ổn định** | GC logs, object allocations, heap after-GC, NMT | Thay đổi live set/GC; chưa chắc tăng container footprint |
| **RSS/container memory tăng nhưng heap tương đương** | NMT committed, thread stacks, code cache, direct/JNI native, OS stats | Native/off-heap hoặc memory accounting; không chữa bằng tăng `-Xmx` |
| **OOM với `-Xmx` dưới limit** | Peak container working set, native memory, cgroup events | Heap không phải phần dùng RAM duy nhất |
| **Số GC giảm nhưng p99 xấu hơn** | GC pause distributions, concurrent CPU, request latency, scheduling | Đếm GC không phản ánh toàn bộ độ trễ ứng dụng |
| **Test lúc đầu tốt, càng chạy càng chậm** | Time-series RSS, live heap, GC frequency, queue/backlog | Leak, cache growth, memory pressure hoặc saturation |

### 13.1. Những thay đổi JDK 24 có thể làm lệch phép đo

Trong module **JAVA_VERSION_JAVA24**, các chủ đề như **AOT Class Loading & Linking (JEP 483)**, **Stream Gatherers**, **Class-File API**, **virtual threads/pinning (JEP 491)** và các cải tiến GC có thể có tác động tới một ứng dụng **nếu ứng dụng hoặc VM thực sự dùng chúng**.

Ví dụ, **JEP 491** thay đổi việc virtual threads tương tác với `synchronized` trong JDK 24; nó có thể cải thiện khả năng mở rộng của một workload có nhiều virtual threads thường bị pin trước đó. Nhưng việc nâng JDK **không tự bảo đảm** ứng dụng sử dụng virtual threads hoặc rằng p99 sẽ giảm. Đo **thread counts, blocking, throughput và p99** dưới cùng tải thay vì trích một phần trăm cải tiến từ tài liệu tính năng.

Tương tự, nếu đổi sang một collector khác (ZGC/Shenandoah/G1), không kết luận chỉ từ **GC pause trung bình**; collector có overhead CPU/heap khác và có thể ảnh hưởng throughput. Khi benchmark, giữ collector ổn định ở bước cô lập, rồi thử tuning/collector switch riêng.

**JDK release notes là input cho giả thuyết, không phải thay thế baseline thực tế**. Nhiều thay đổi chỉ có hiệu ứng khi code kích hoạt đúng đường chạy; một số thay đổi bảo mật/compatibility có thể phá startup trước cả bước đo.

## 14. Khi nào phải dừng rollout và rollback?

**Một kế hoạch nâng JDK thành công có điều kiện dừng rõ ràng:**

- **Startup/readiness:** process crash, JVM options bị loại, readiness vượt ngưỡng, first request không đáp ứng chức năng.
- **Chức năng:** kết quả nghiệp vụ khác baseline, serialization/protocol lỗi, TLS hoặc cryptography provider thay đổi không tương thích.
- **Latency:** p95/p99 vượt SLO hoặc regression budget ở các workload ưu tiên.
- **Throughput:** giảm khả năng xử lý sustained load hoặc backlog tăng nhanh.
- **Memory:** peak container memory tiến sát limit, OOMKill, Full GC lặp lại, native growth không kiểm soát.
- **Reliability:** tỷ lệ lỗi/timeout tăng, stuck threads, deadlocks, connection saturation.

**Canary rollout** nên đo cùng metrics cho nhóm JDK mới và nhóm baseline **đồng thời**, với cùng tỉ lệ endpoint/payload và điều kiện node; không chỉ so phiên sáng nay với trung bình tuần trước. Định nghĩa rõ ngưỡng và cửa sổ đánh giá, ví dụ **p99 vượt ngưỡng liên tục qua nhiều cửa sổ ở cùng tải** hoặc **OOMKill dù chỉ một lần**. Không kéo dài canary bằng cách loại các data points xấu.

Khi rollback, khôi phục **JDK artifact, flags, container image, startup config và release config** của baseline. Nếu đã nâng schema/protocol trước, **không** suy rằng việc đổi lại JVM tự đảo ngược thay đổi dữ liệu.

## 15. Những lỗi đo lường phổ biến

| Cách làm sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| `time java -version` rồi gọi là startup của service | Không load app/classpath/dependencies/network | Đo process launch → readiness/first transaction |
| Đo `System.nanoTime()` trong `main` thay startup toàn phần | Bỏ qua thời gian JVM trước `main` | Dùng stopwatch ngoài process và health probe thật |
| Chỉ chạy một lượt rồi kết luận | Nhiễu OS/JIT/cache lớn | Lặp runs và lưu phân phối kết quả |
| So JDK 21 + G1 với JDK 24 + ZGC + AOT rồi gọi là “hiệu ứng nâng JDK” | Thay nhiều biến đồng thời | Isolation run và optimization run riêng |
| So steady load của A với cold start của B | Khác giai đoạn đời sống JVM | Tách startup/warmup/steady/peak/recovery |
| So p99 mà không xem failures | Timeout có thể bị loại khỏi histogram | Ghi errors/timeouts cùng latency |
| Dùng closed-loop để khẳng định p99 ở fixed arrival rate | Coordinated omission | Dùng open-loop nếu mô hình traffic yêu cầu |
| Thay payload nhỏ đi khi dùng JDK mới | Nghiệp vụ xử lý ít việc hơn | Dùng dataset và response correctness giống nhau |
| Chỉ đo heap used, bỏ RSS/container limit | Native/off-heap có thể làm OOM | Đo heap + NMT + RSS/container working set |
| Cộng NMT reserved vào RSS | Reserved là địa chỉ ảo, không phải resident RAM | Báo separate reserved/committed/RSS |
| Bật NMT `detail` riêng ở B | Instrumentation overhead làm sai số | Lượt chẩn đoán riêng hoặc bật giống nhau A/B |
| Thu heap dump trong steady p99 window | Có thể pause mạnh và gây IO | Đưa sang investigation run |
| “GC count giảm nên release chắc nhanh” | GC concurrent CPU/latency có thể khác | So throughput, p99, CPU và headroom |
| Không biết đang dùng JVM flags nào | Env/launcher/agent tự tiêm flags | Lưu effective options đã redact và JDK build |
| Test readiness trên load balancer cũ | Có thể đang kiểm tra replica cũ | Probe chính instance/pod vừa launch |
| Reuse AOT cache từ JDK khác | Cache bị ràng buộc với app/release/platform | Xây/retrain cache theo docs bản đích |

## 16. Checklist bàn giao baseline và nguồn chính thức

### Checklist thực hiện

1. **Chọn JDK đích có hỗ trợ bảo mật** theo chính sách vendor; giữ Java 24 làm mốc kiến thức khi phù hợp.
2. **Lưu artifact SHA, configuration, JDK vendor/build, flags, CPU/memory quotas, GC/CDS/AOT state và dữ liệu test** cho mỗi run.
3. **Định nghĩa readiness và first business transaction**, đo từ **process launch** với cùng polling/harness.
4. **Tách cold-like, warmup, steady-state, peak và recovery**, không gộp p99 các giai đoạn.
5. **Lấy p50/p95/p99 và failures/timeouts** theo transaction/endpoint, đo từ client hoặc telemetry end-to-end đúng.
6. **Đo successful throughput** ở cùng arrival rate, concurrency và correctness, phân biệt closed/open-loop.
7. **Đo heap, NMT, RSS/container working set và peak/OOM**, không đồng nhất `-Xmx` với RAM toàn JVM.
8. **Sử dụng GC logs, JFR và `jcmd` đúng impact**, không bật NMT/JFR profiling lệch giữa hai runs.
9. **Lặp A/B và đổi thứ tự run**, ghi cả kết quả chi tiết, timestamp, nodes và error budgets.
10. **Tạo scorecard trước khi đo** với absolute SLO và regression budget, không chỉnh thresholds sau khi xem số.
11. **Chạy isolation run trước, intended-configuration run sau**; thử AOT/CDS, collector/tuning theo các bước riêng.
12. **Dùng canary và rollback có điều kiện**, theo dõi readiness, p99, RPS, errors, peak memory và OOM.

### Các nguồn chính thức còn áp dụng

1. [Oracle Java 24 Migration Guide — Preparing for Migration](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html): thử ứng dụng trên JDK đích, cập nhật dependencies, kiểm tra flags, APIs và behavior.
2. [Oracle Java 27 Migration Guide — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): xác minh quy trình tương thích và kiểm thử vẫn phù hợp với JDK mới.
3. [Oracle Java 24 — `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) và [Oracle Java 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xlog`, JFR startup flags, container ergonomics, CDS/AOT và JVM tuning.
4. [Oracle Java 24 — `jcmd` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html): `VM.command_line`, `VM.flags`, `GC.heap_info`, `JFR.start/dump`, `VM.native_memory` và impact warnings.
5. [Oracle Java 24 — `jfr` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html): `summary`, `print`, `view`, `metadata` và việc phân tích recording.
6. [Oracle Java 24 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/24/troubleshoot/diagnostic-tools.html): NMT reserved/committed, `baseline`/`summary.diff`, chi phí công cụ, quản lý heap/threads.
7. [Oracle Java 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): kiểm chứng NMT/JFR/`jcmd` tiếp tục là công cụ phù hợp.
8. [Oracle Java 24 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-collector-implementation.html): đọc `-Xlog:gc*`, GC durations, young/full cycles và memory before/after GC.
9. [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): cache AOT và tác động tới startup/warmup của **JDK 24**.
10. [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): ví dụ về tác động runtime **chỉ khi workload có virtual threads và locking patterns tương ứng**.
11. [Oracle Java 24 — Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshooting-memory-leaks.html): GC logs/JFR và giới hạn của các phép đo leak/footprint.

**Kết luận:** Một baseline tốt không phải bảng liệt kê `java --version` cùng số p99 lấy một lần, mà là **một phép đo tái lập được**: cùng công việc, cùng điều kiện, đủ bốn nhóm **startup, latency, throughput, footprint**, có **errors/CPU/GC** giải thích, có raw data và **ngưỡng rollout/rollback được xác định trước**. Chỉ khi đó mới có thể phân biệt tác động của việc **nâng JDK** với tác động của **thay đổi ứng dụng hoặc hạ tầng**.
