# Ghi nhận môi trường JVM, phần cứng và cấu hình để giải thích số đo

## 1. Số đo hiệu năng luôn gắn với một môi trường cụ thể

Trong **Data Oriented Programming (DOP)**, ta thay đổi cách tổ chức dữ liệu để cải thiện tính cục bộ bộ nhớ, giảm cấp phát, tận dụng xử lý theo lô, ECS hoặc SIMD. Nhưng một kết quả như “phiên bản SoA nhanh hơn AoS 18%” chỉ có ý nghĩa khi biết **đã chạy trên JVM nào, máy nào, cấu hình nào và workload nào**.

Cùng một thuật toán Java có thể cho kết quả khác nhau khi:

- Chuyển từ một bản cập nhật JDK sang bản khác, khiến JIT tối ưu vòng lặp khác đi.
- Bật một garbage collector khác hoặc thay heap size.
- Chạy trên máy có số lõi, cache, băng thông RAM hoặc NUMA topology khác.
- Đặt process trong container bị giới hạn CPU quota dù host còn nhiều lõi.
- Thay số worker khiến CPU frequency, contention và false sharing thay đổi.
- Chạy sau khi máy đã nóng, đang cập nhật hệ điều hành hoặc chịu tải nền.
- Đổi seed dữ liệu benchmark, độ dài mảng, tỷ lệ nhánh hoặc kích thước working set.

Như vậy, **đo hiệu năng** không chỉ là lấy thời gian chạy; đó là một thí nghiệm cần ghi điều kiện và tìm bằng chứng giải thích chênh lệch.

~~~text
             CÂU HỎI HIỆU NĂNG
              Ví dụ: SoA vs AoS
                       |
              Khóa workload
          (size, seed, phép tính)
                       |
          +------------+------------+
          |                         |
        Code A                    Code B
          |                         |
          +------------+------------+
                       |
           Thu kết quả + metadata
                       |
              +--------+--------+
              |                 |
           JVM/JIT/GC       OS/CPU/RAM
              |                 |
              +--------+--------+
                       |
             So khác biệt, đặt giả thuyết
                       |
             Đo lại để kiểm giả thuyết
~~~

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **mã nguồn và workload**, **JVM**, **phần cứng**, **hệ điều hành/container** khi phân tích một số đo.
2. Lập một **manifest thí nghiệm** có thể tái lập, không lẫn giả thuyết với bằng chứng.
3. Ghi đúng vendor, phiên bản/build JDK, GC, heap, tùy chọn khởi động và cấu hình JMH.
4. Diễn giải số lõi logic, SMT, cache, frequency, memory bandwidth và NUMA đúng giới hạn dữ liệu thu thập.
5. Nhận ra CPU quota, cpuset, memory limit và affinity có thể khác tài nguyên của host.
6. Biết dùng các nguồn quan sát Java/JDK, JFR, GC logs, OS counters và profiler **có mục đích**.
7. Phân biệt correlation với nguyên nhân, hiểu overhead của công cụ chẩn đoán.
8. Bảo vệ thông tin nhạy cảm khi ghi command line, environment variables và paths.
9. Xây một báo cáo so sánh A/B có kết luận được giới hạn theo điều kiện đã đo.

Trong bài, các câu lệnh kiểm tra cấu hình chỉ mang tính **minh họa để thực hành trên hệ thống được phép quản trị**; chúng không đại diện cho kết quả đo thực tế của một máy cụ thể.

## 2. Bốn lớp thông tin không thể thiếu

| Lớp | Cần ghi nhận | Câu hỏi giải thích |
|---|---|---|
| **Workload và mã** | Commit, dữ liệu đầu vào, seed, phân bố, quy tắc đo, số luồng, output | Hai phép chạy có làm cùng việc không? |
| **JVM** | JDK vendor/build, flags, GC, heap, JIT, warm-up | Code được runtime biên dịch/quản lý khác nhau không? |
| **Phần cứng** | CPU model, topology, SMT, cache, RAM, NUMA, giới hạn thermal | Các luồng và bộ nhớ được phục vụ với tài nguyên nào? |
| **OS/triển khai** | Kernel/Windows build, scheduler, affinity, container quota, background load | Process thực sự được cấp bao nhiêu CPU/RAM và lúc nào? |

Một “bản ghi môi trường” chỉ nói `Java 17, 8 cores` là thiếu: Java 17 có nhiều bản cập nhật/vendor, “8 cores” có thể là tám logical processors được container thấy, và hai cấu hình heap/GC có thể khác hẳn.

### 2.1. Dữ liệu tĩnh và dữ liệu động

| Tương đối tĩnh trong một lượt | Có thể đổi trong lúc đo |
|---|---|
| Commit mã, tên CPU, topology, JDK build | CPU clock/turbo, nhiệt độ, power limit |
| Phiên bản OS/kernel | CPU utilization, run-queue, thread migration |
| JVM startup flags ban đầu | GC events, JIT compilations, heap occupancy |
| Container memory/cpu limit lúc khởi chạy | Quota throttling, memory pressure, contention |
| Fixture hash, seed và input size | Lượng allocation, cache misses, độ trễ I/O |

Ghi một snapshot metadata trước benchmark là cần thiết, nhưng chưa đủ khi nguyên nhân có thể xuất hiện **trong thời gian chạy**. Đôi khi cần ghi khoảng thời gian start/end và các chỉ số theo thời gian để liên hệ với kết quả.

### 2.2. Mục tiêu là khả năng giải thích, không phải thu mọi thứ

Một dump đầy đủ mọi environment variable, JVM system property, process command line và thread stack có thể chứa secret hoặc dữ liệu cá nhân. Ngoài ra quá nhiều dữ liệu không có mục tiêu có thể làm việc điều tra khó hơn.

Nên lập một **allowlist các trường liên quan** tới giả thuyết, thu chi tiết sâu hơn khi số đo thực sự cần. Ghi rõ thông tin nào là:

- **Observed:** lấy từ công cụ/counter tại thời điểm xác định.
- **Configured:** giá trị khai báo khi deploy, có thể chưa phải giá trị thực sự được áp dụng.
- **Derived:** phép tính từ số liệu, chẳng hạn số phần trăm throttled time.
- **Hypothesis:** nhận định cần thí nghiệm tiếp, không phải sự thật đã chứng minh.

## 3. Hồ sơ thí nghiệm: benchmark manifest

Manifest là một bản ghi **có cấu trúc**, đi kèm mỗi tập kết quả. Nó cho phép người khác phát hiện hai số đo khác nhau vì mã, dữ liệu, JVM hay phần cứng.

~~~yaml
experiment:
  id: "dop-locality-2026-12-13-a"
  goal: "So sánh cùng kernel AoS và SoA"
  codeRevision: "GHI_COMMIT_THUC_TE"
  timestampUtc: "GHI_THOI_DIEM_THUC_TE"

workload:
  generatorVersion: "particles-v2"
  seed: 20261213
  particleCount: 1000000
  activeRatio: 0.65
  passes: 20
  operation: "update x và y cho mọi particle được bật"
  fixtureHash: "GHI_CHECKSUM_DA_XAC_MINH"
  reset: "working state <- baseline trước mỗi invocation"

jvm:
  vendor: "GHI_VENDOR"
  version: "GHI_VERSION_DAY_DU_VA_BUILD"
  vmName: "GHI_VM_NAME"
  arch: "GHI_KIEN_TRUC"
  gc: "GHI_COLLECTOR_HIEU_LUC"
  heapInitial: "GHI_XMS_HOAC_EFFECTIVE"
  heapMaximum: "GHI_XMX_HOAC_EFFECTIVE"
  flags: "DANH_SACH_ALLOWLIST_DA_KIEM_TRA"

machine:
  cpuModel: "GHI_MODEL"
  cpuLogicalVisible: "GHI_SO_PROCESSOR_JVM_NHIN_THAY"
  cpuPhysicalCores: "GHI_TU_OS_NEU_CO"
  smt: "GHI_BAT_TAT_NEU_BIET"
  caches: "GHI_CACHE_LEVELS_NEU_CO"
  numa: "GHI_TOPOLOGY_NEU_CO"

environment:
  osNameVersion: "GHI_OS_BUILD"
  containerized: "GHI_CO_KHONG_NEU_BIET"
  cpuQuota: "GHI_QUOTA"
  cpuset: "GHI_ALLOWED_CPUS"
  memoryLimit: "GHI_LIMIT"
  cpuAffinity: "GHI_AFFINITY"

measurement:
  harness: "GHI_JMH_VERSION_HOAC_CONG_CU"
  unitOfWork: "GHI_DINH_NGHIA_1_OP"
  forks: "GHI_SO_FORK"
  warmup: "GHI_CONFIG"
  iterations: "GHI_CONFIG"
  threads: "GHI_SO_THREAD"
  metric: "GHI_NS_PER_OP_HOAC_OPS_PER_S"
  correctness: "PASS_HOAC_FAIL"
  resultsLocation: "GHI_NOI_LUU_DU_LIEU"
~~~

Các giá trị `GHI_...` là **chỗ cần điền từ máy chạy thật**, không phải báo cáo đo sẵn. Không thay chúng bằng suy đoán. Nếu không lấy được một trường, ghi `unknown` và nguyên nhân; tránh tự tạo một số lõi vật lý bằng cách chia đôi số logical CPUs.

### 3.1. Manifest phải gắn đúng kết quả

Một benchmark có thể chạy nhiều cấu hình. Nên đặt khóa phân biệt như `runId`, `forkId`, `parameterSet`, `timestampUtc`, `fixtureVersion`. Nếu kết quả A dùng seed X nhưng manifest tham số là seed Y, hồ sơ vẫn vô dụng dù có nhiều metadata.

Một cấu trúc thư mục kết quả *mang tính khái niệm*:

~~~text
experiment/
  manifest-per-run
  raw-measurements-per-fork
  summary-statistics
  optional-gc-jfr-perf-traces
  correctness-report
  environment-diff
~~~

Trong nhiệm vụ viết bài hiện tại, đây là gợi ý tổ chức chứ **không tạo các tệp thật**. Tên tệp, retention và quyền truy cập cần theo chính sách dự án.

### 3.2. Dấu thời gian và thay đổi môi trường

Ghi theo UTC với offset tường minh, ví dụ ISO 8601. Đồng hồ wall-clock phục vụ liên hệ với GC logs, scheduler logs và hệ giám sát; **thời gian elapsed** nên đo bằng clock monotonic của runtime/harness.

Không trừ hai wall-clock timestamps rồi coi độ chênh đó luôn là thời gian xử lý chính xác: NTP adjustment và clock change có thể ảnh hưởng thời gian tường.

## 4. JVM: vendor, phiên bản và bản build phải đủ chính xác

Hai lần đo đều ghi “Java 21” nhưng vẫn có thể dùng bản update khác, JIT/GC implementation khác và flags mặc định khác.

Metadata tối thiểu:

- `java.version` hoặc `Runtime.version()`, gồm build nếu có.
- `java.vendor` và `java.vendor.version` nếu được cung cấp.
- `java.vm.name`, `java.vm.vendor` và `java.vm.version`.
- `java.runtime.name`, `java.runtime.version`.
- `os.arch` hoặc kiến trúc JVM đang chạy, không tự đồng nhất với kiến trúc host.
- `java.home` chỉ khi thật sự cần và đã **ẩn đường dẫn nhạy cảm**.

Lệnh kiểm tra phổ biến:

~~~bash
java -version
java -XshowSettings:vm -version
~~~

Đầu ra của `java -version` thường gồm bản build/vendor; nhưng khi chạy nhiều JDK trên cùng máy, lệnh trong shell có thể trỏ đến **JDK khác** với JVM process của server. Phải ghi nhận **runtime của chính process đang benchmark**, không chỉ `JAVA_HOME` của terminal.

### 4.1. JDK, JRE, HotSpot và bytecode

Phân biệt:

- **JDK**: bộ công cụ phát triển và runtime.
- **JVM implementation**: HotSpot hoặc một implementation khác.
- **Bytecode target**: cấp tương thích dùng khi compile (`--release`), không xác định JIT đang chạy.
- **Runtime build**: bản chính xác thực thi benchmark.

Một ứng dụng compile với `javac --release 17` vẫn có thể chạy trên một JVM đời sau nếu tương thích. Benchmark phải ghi **cả công cụ compile/cờ tối ưu liên quan và runtime thực tế** khi muốn tái lập.

### 4.2. Các khác biệt dễ bị bỏ sót

Trên cùng JDK major:

- GC mặc định có thể khác theo dòng bản build/cấu hình.
- Vector API, Panama/FFM hoặc thư viện dùng API đặc biệt có mức hỗ trợ khác.
- JIT heuristics, intrinsics và tối ưu vòng lặp có thể thay đổi theo patch.
- `UseCompressedOops`, kích thước reference và alignment có thể phụ thuộc heap/VM.
- Một container runtime cập nhật có thể thay cách JVM nhận diện tài nguyên bị giới hạn.

Không nên ghi “JDK giống nhau” chỉ vì cả hai đều bắt đầu bằng `21` hay `17`. Ghi **bản build đầy đủ** và tham số hiệu lực.

## 5. Cấu hình JVM: requested flags khác effective state

Các cờ JVM có thể đến từ script, container entrypoint, environment variables, launcher, defaults hoặc ergonomic decisions. Một số flags được suy ra tự động từ số CPU/heap và có thể khác giữa hai môi trường.

### 5.1. Nhóm cờ đáng xem khi đo DOP

| Nhóm | Ví dụ | Có thể ảnh hưởng |
|---|---|---|
| Heap size | `-Xms`, `-Xmx`, `-XX:MaxRAMPercentage` | GC frequency, footprint, page touches |
| GC | `-XX:+UseG1GC`, `-XX:+UseZGC`, cấu hình GC tương ứng | Pause, throughput, allocation |
| CPU heuristic | `-XX:ActiveProcessorCount` | GC threads, JIT threads và một số framework pools |
| Object layout | `-XX:+UseCompressedOops`, object alignment | Reference size, cache footprint |
| Compilation | tiered compilation, code cache, compiler threads | JIT warm-up và steady-state |
| Native memory | direct buffers, thread stacks, native allocations | RSS, OOM ngoài heap |
| Diagnostic logging | `-Xlog:gc*`, JFR, profiling | Quan sát và overhead |

Các ví dụ cờ là **minh họa**, không có một bộ flags tối ưu áp dụng cho mọi Java version/collector. Không chuyển flags từ bài hướng dẫn này vào production mà chưa hiểu tác dụng trên runtime đang dùng.

### 5.2. Ba nguồn dữ liệu nên phân biệt

1. **Startup intent:** cờ người dùng đưa vào launcher, ví dụ trong run configuration/deployment.
2. **Effective runtime flags:** những giá trị JVM thực sự dùng sau khi xử lý mặc định/ergonomics.
3. **Runtime observations:** heap occupancy, GC cycles, số compiler threads thực tế, CPU usage lúc đo.

Ví dụ, deploy có cấu hình `-XX:MaxRAMPercentage=75` nhưng heap maximum hiệu lực còn phụ thuộc memory limit JVM nhận diện. Đừng suy `Xmx` cuối cùng chỉ từ tỷ lệ phần trăm mà không xác minh.

Trên JDK có `jcmd` và quyền attach phù hợp, có thể dùng:

~~~text
jcmd <PID> VM.version
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
~~~

Các lệnh `jcmd` chỉ hoạt động khi tool, JVM implementation, quyền process và cơ chế attach cho phép. Một số tham số/đầu ra khác nhau giữa phiên bản. Nếu lệnh không khả dụng, ghi rõ limitation; không suy từ `java -version` của shell rằng PID dùng cùng runtime.

### 5.3. Hiểu đúng `PrintFlagsFinal`

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Lệnh này có thể in rất nhiều flags với giá trị theo runtime **được khởi động cho lệnh đó**, không nhất thiết bằng process ứng dụng đang benchmark. `PrintFlagsFinal` giúp xem giá trị và nguồn của nhiều flags; vẫn phải đối chiếu PID/process thật.

Một số output có thể chứa thông tin đường dẫn hoặc cấu hình không nên xuất công khai. Nên trích **những dòng liên quan** sau khi rà soát, và lưu bản thô trong vùng truy cập kiểm soát nếu được phép.

### 5.4. Không log nguyên command line để “giải thích cho đủ”

Các tham số như `-Dtoken=...`, `-Dpassword=...`, URL có credential, paths cá nhân, keystore locations hoặc secret injection có thể nằm trong runtime arguments. `RuntimeMXBean.getInputArguments()` **không tự lọc bí mật**.

Nên ghi **allowlist** những flags đã review hoặc một fingerprint cấu hình đã loại secrets. Việc thu log vào dashboard chung phải có quy tắc redaction trước khi gửi.

## 6. JIT, warm-up và profile: khác JVM build chưa chắc là nguyên nhân duy nhất

JVM có thể chạy code theo nhiều tầng: nạp class, interpret, compile, recompile hoặc deoptimize. Với các vòng lặp DOP, khác biệt JIT có thể ảnh hưởng:

- Inlining và khử overhead lời gọi hàm nhỏ.
- Bounds-check elimination cho array.
- Escape analysis và scalar replacement cho object ngắn sống.
- Loop unrolling và vectorization khi điều kiện phù hợp.
- Intrinsics cho một số thao tác arrays, strings, math.
- Compilation scheduling và code cache pressure.

### 6.1. Cùng mã nguồn, hai trạng thái warm-up

~~~text
Trial A:
  method chưa nóng -> interpret / chưa tối ưu -> thời gian cao

Trial B:
  method đã nóng -> optimized compiled code -> thời gian thấp
~~~

Không quy kết ngay cho cache locality nếu một phương án được warm-up 30 giây còn phương án kia được đo từ invocation đầu. Phải ghi warm-up iterations/time, forks và cấu hình harness.

### 6.2. Benchmark phải có trạng thái đầu vào nhất quán trong warm-up

Nếu kernel tăng mảng `counters[]` mà warm-up chạy nhiều lượt **không reset**, khi measurement bắt đầu mảng đã khác baseline. Lúc đó không chỉ JIT profile khác: **khối lượng công việc/miền giá trị đã đổi**.

Với một phép đo “xử lý cùng batch từ cùng trạng thái đầu”, reset theo đơn vị invocation ngay cả ở warm-up. Nếu mục tiêu là mô phỏng chuỗi stateful ticks, việc tích lũy là có chủ đích nhưng phải ghi trong manifest.

### 6.3. Diễn giải tín hiệu compiler

Khi nghi JIT:

1. Xác minh code và dữ liệu có thật sự giống nhau.
2. So warm-up curves, nhiều forks và cùng JDK build/cờ.
3. Thử profiler hoặc JFR compilation events phù hợp.
4. Chỉ sau đó xem compilation/inlining/assembly nếu được phép và có công cụ.

Một log compilation khác nhau **gợi ý** nguyên nhân, nhưng không tự chứng minh nó giải thích toàn bộ latency. GC, CPU clock và contention có thể cùng thay đổi. Công cụ ghi log compiler chi tiết cũng có overhead, cần đo riêng tác động của instrumentation.

## 7. GC và bộ nhớ: ghi đúng heap, allocation và áp lực ngoài heap

Nhiều tối ưu DOP muốn giảm object allocation, boxing, traversal qua reference và GC pressure. Nhưng **GC pause** không phải đại diện duy nhất cho chi phí cấp phát: ngay cả khi không có pause trong cửa sổ đo, allocation, object initialization, write barriers và CPU dùng cho concurrent GC vẫn có chi phí.

### 7.1. Các trường cần ghi

| Quan sát | Câu hỏi |
|---|---|
| Collector hiệu lực | Hai phép đo có cùng GC algorithm không? |
| Initial/max heap | Có cùng không gian quản lý heap không? |
| Heap used/committed/max | Mức chiếm dụng thực tế khác nhau thế nào? |
| Allocation bytes/op | Mỗi operation tạo bao nhiêu bộ nhớ heap? |
| GC collections và pause | Có sự kiện thu gom chồng lên khoảng đo không? |
| Young/old generation metrics, nếu có | Vật thể sống bao lâu, promotion ra sao? |
| Direct buffers/native memory | RSS tăng có phải do ngoài Java heap không? |
| Thread count và stack | Rất nhiều worker có tạo chi phí memory khác không? |

**Heap maximum** khác **RSS của process**. RSS có thể bao gồm heap đã commit, class metadata, code cache, thread stacks, native libraries, direct buffers và các vùng nhớ khác. Nói “heap chỉ dùng 1 GB nên container giới hạn 1.2 GB chắc đủ” là không an toàn.

### 7.2. GC ảnh hưởng từng loại thí nghiệm

**Microbenchmark kernel thuần:** nếu đường nóng ít allocation, pause GC có thể ít trong cửa sổ đo; cần xác minh, không chỉ suy từ code.

**Pipeline AoS nhiều object:** mỗi row có object/reference, có thể tăng heap footprint và GC; lợi ích SoA có thể đến từ cả locality lẫn giảm allocation.

**Batch lớn:** cấp phát một buffer lớn rồi dùng lại có thể giảm churn, nhưng giữ buffer quá lâu lại tăng retained heap hoặc direct memory và peak RSS.

**Service có nhiều thread:** concurrent GC và application threads tranh CPU; GC ergonomics có thể đổi khi container báo số processor khác.

### 7.3. Phân biệt tỷ lệ cấp phát với thời gian sống

Hai implementation đều cấp phát 1 MB/op nhưng có thể khác rất nhiều nếu:

- A tạo nhiều object nhỏ ngắn sống, B tạo vài buffer lớn sống lâu.
- B giữ tham chiếu đến dữ liệu không còn dùng, làm retained heap tăng.
- A allocate on-heap, B chuyển sang direct/off-heap và chi phí chuyển qua native boundary.
- Compiler có thể loại một số object tạm ở runtime sau escape analysis.

Vì thế, ghi **allocated bytes/op, live set, heap/GC behavior và peak memory** khi phù hợp. Không kết luận từ số `new` trong mã nguồn.

### 7.4. GC logs và JFR là bằng chứng, không phải cấu hình miễn phí

Trên các JVM hỗ trợ unified logging, ví dụ:

~~~text
-Xlog:gc*:file=gc.log:time,uptime,level,tags
~~~

Ví dụ chỉ mang tính tham khảo: cú pháp, log rotation, quyền ghi file và overhead cần kiểm trên JVM được dùng. Ghi log chi tiết hơn có thể làm thay đổi latency, disk I/O và resource use. Không bật hàng loạt logging mức debug trên production rồi coi số đo sau đó hoàn toàn tương đương trạng thái không logging.

## 8. CPU: model, topology, SMT và tần số không phải một con số

“Máy có 8 CPU” có thể có nhiều nghĩa:

- Tám **physical cores** không bật SMT.
- Bốn physical cores, mỗi lõi có hai **hardware threads**.
- JVM nhìn thấy tám **logical processors** do container/affinity.
- Host có 64 logical processors nhưng process bị cấp CPU quota tương đương 8 CPU.

Những trường hợp này khác về throughput, cache sharing và contention.

### 8.1. Những đặc trưng nên ghi

| Trường | Ý nghĩa |
|---|---|
| CPU vendor/model/microarchitecture | Bộ xử lý thực, tập chỉ thị và đặc tính tối ưu |
| Physical cores / sockets | Tài nguyên tính toán vật lý |
| Logical processors / SMT | Các hardware threads chia sẻ lõi |
| CPU affinity / cpuset | Những logical CPUs mà process thực sự có thể chạy trên |
| Quota/CPU shares/weight | Tài nguyên CPU được scheduler cấp trong môi trường chia sẻ |
| Base/max/current frequency nếu đo được | Clock có thể thay đổi theo tải và công suất |
| Governor/power plan | Chính sách scaling năng lượng |
| Thermal throttling và power limits | Tại sao throughput giảm sau khi chạy lâu |
| ISA extensions | AVX, AVX2, AVX-512, NEON, SVE nếu thật sự được hỗ trợ |
| Cache topology | L1/L2/L3, shared LLC giữa các lõi |

**Không suy ra CPU hỗ trợ một lệnh SIMD chỉ từ thương hiệu hoặc x86/ARM**; cần xem ISA flags/capabilities ở mức hệ điều hành/hardware và khả năng JVM/compiler sử dụng chúng. Một CPU có AVX-512 không bảo đảm kernel Java được vectorize bằng AVX-512.

### 8.2. `availableProcessors()` cho biết gì?

`Runtime.getRuntime().availableProcessors()` trả số processor **khả dụng cho JVM theo cách runtime diễn giải môi trường**, không hứa là physical cores, số CPU đang thực sự chạy hoặc CPU quota chính xác của toàn bộ cluster.

Giá trị này có thể khác:

- Số logical CPUs của host do `lscpu`/Windows báo.
- Số CPUs trong affinity mask.
- Số CPU trung bình tính từ quota/period của cgroup.
- Số thread thực sự có ích cho workload bị giới hạn băng thông RAM.

Trong báo cáo nên đặt tên cụ thể như `jvmVisibleProcessors`, `hostLogicalProcessors`, `affinityAllowedProcessors`, `cpuQuotaCores`. Không gộp tất cả thành một trường mơ hồ `cpuCount`.

### 8.3. Clock rate là biến động, không phải một giá trị mặc định

Tần số CPU có thể bị thay đổi do:

- Turbo boost khi có ít lõi hoạt động.
- Giới hạn công suất khi chạy nhiều lõi.
- Nhiệt độ, cooling và thermal throttling.
- Power governor, power plan, mức pin, virtualization.
- Nền hệ thống đang dùng tài nguyên.

Nếu A chạy đầu khi CPU mát, B chạy sau khi CPU nóng, chênh lệch có thể không do layout dữ liệu. Ghép cặp A/B, đảo thứ tự, ghi thời gian và CPU telemetry khi có công cụ phù hợp.

Không tự quy đổi `ns/op` thành số chu kỳ CPU bằng **tần số danh nghĩa** rồi xem đó là số cycles thực. Muốn phân tích cycles, dùng performance counters hay công cụ đặc thù và chú ý multiplex/virtualization.

### 8.4. Một chỉ số IPC có nghĩa gì?

Đối với profiling CPU:

\[
\mathrm{IPC} = \frac{\text{instructions retired}}
                    {\text{CPU cycles được đếm}}.
\]

IPC thấp **có thể** liên quan chờ memory, branch misses, phụ thuộc dữ liệu hoặc contention; nó **không trực tiếp chứng minh** cache locality kém. IPC cao cũng không tự bảo đảm workload hiệu quả hơn vì tổng số instructions có thể tăng.

Nên xem IPC cùng `instructions/op`, cache misses, branch misses, wall-clock throughput và giới hạn băng thông/CPU, thay vì chỉ một tỷ lệ.

## 9. Cache, memory hierarchy và NUMA: liên hệ trực tiếp với DOP

Một thay đổi từ AoS sang SoA thường nhắm giảm số byte/chuyến truy cập cần dùng khi quét các trường nóng. Do đó chẩn đoán cần quan tâm:

1. Bao nhiêu byte thật sự được đọc/ghi mỗi element?
2. Working set nằm trong L1/L2/LLC hay vượt cache?
3. Truy cập tuần tự hay nhảy theo con trỏ/index?
4. Có nhiều thread ghi cùng cache line hay không?
5. Có truy cập bộ nhớ khác NUMA node hay không?

### 9.1. Ước lượng working set trước khi đo

Giả sử cần tính trên `N=1_000_000` phần tử, mỗi phần tử có bốn số `float32`:

\[
S_{\text{SoA}} = N\times4\times4
               = 16{,}000{,}000\ \text{byte}.
\]

Nếu kernel chỉ cần hai trường, phần dữ liệu cần đọc về mặt logic có thể khoảng:

\[
S_{\text{hot columns}} = N\times2\times4
                       = 8{,}000{,}000\ \text{byte}.
\]

Đây **không** phải số byte DRAM traffic được đo: cache line granularity, write-allocate, prefetch, alignment, stores và reuse có thể làm khác. Mô hình chỉ giúp lập giả thuyết có căn cứ.

Với AoS object graph, footprint còn có thể gồm object headers, padding và references; kích thước đó phụ thuộc JVM object layout và cách code tổ chức. Không lấy một hằng số object header từ bài viết bất kỳ rồi coi là chân lý cho mọi JVM.

### 9.2. L1, L2, LLC và cache line

L1/L2 thường gần từng lõi hơn, LLC có thể chia sẻ giữa nhiều lõi; topology và dung lượng phụ thuộc CPU. Khi `workingSet` vượt mức cache có ích, truy cập random có thể chịu độ trễ lớn hơn.

Cache line thường chứa nhiều phần tử liền nhau, nhưng **kích thước thực tế cần xác minh trên CPU** thay vì mặc định toàn bộ phần cứng dùng cùng một cấu hình. Bố trí dữ liệu liên tục có thể tận dụng spatial locality; tuy nhiên, thuật toán thực tế và compiler quyết định có lợi hay không.

### 9.3. False sharing giữa worker

Hai thread có thể ghi **hai biến khác nhau nhưng nằm trong cùng cache line**, gây trao đổi ownership của cache line và giảm throughput dù không tranh cùng giá trị logic.

~~~text
Cache line X:
  [counterA][counterB][...]
      ^          ^
   Worker A   Worker B

Không có data race trên cùng biến,
nhưng có thể có cache coherence contention.
~~~

Thử phân chia vùng, padding hoặc sắp xếp lại layout, nhưng nhớ padding tăng footprint. Khi benchmark, không thay cả thuật toán lẫn số worker và distribution rồi chỉ quy cải thiện cho false sharing.

### 9.4. NUMA và first-touch

Trên máy nhiều NUMA nodes, bộ nhớ được cấp phát/chạm đầu tiên có thể nằm gần một nhóm CPU hơn nhóm khác tùy OS policy. Kết quả:

- Một worker đọc bộ nhớ local node nhanh hơn.
- Một worker bị ghim sang node khác có thể chịu remote memory latency.
- Reset hoặc initialize buffer trên thread nào có thể ảnh hưởng kết quả.

Ghi CPU affinity và NUMA policy khi có thể. Nếu A chạy gần dữ liệu còn B chạy remote, phép so A/B không cô lập được tác động của thuật toán.

## 10. Hệ điều hành, scheduler và tải nền

JVM không có toàn quyền với CPU. Scheduler, interrupts, page faults, I/O, các tiến trình khác và cấu hình năng lượng đều có thể thay đổi wall-clock.

### 10.1. Những thông tin nên lưu

- Hệ điều hành, build/kernel version và kiến trúc process.
- Trạng thái physical/virtual machine và hypervisor nếu biết.
- CPU affinity, thread priority, process priority và chính sách scheduler nếu có liên quan.
- Tỷ lệ CPU utilization, system load/run queue trong khoảng đo.
- Context switches, CPU migrations, page faults khi điều tra.
- Frequency/power plan hoặc governor, thermal/power telemetry khi có quyền.
- Mức memory pressure, swap/pagefile, I/O throughput và disk saturation.

Một benchmark “CPU-bound” có thể bị kéo dài vì process **không được schedule** trong khoảng đo. Wall-clock elapsed cao không có nghĩa CPU thực thi nhiều instructions hơn.

### 10.2. CPU time và elapsed time khác nhau

Ví dụ:

~~~text
Một request mất 40 ms wall-clock:
  12 ms thực thi CPU
  18 ms chờ lock/I/O
  10 ms không được schedule hoặc chờ khác
~~~

Các thành phần trên là minh họa. Để biết thật sự chờ ở đâu cần traces/counters phù hợp; không thể trừ bừa `elapsed - processCpuTime` rồi gán phần còn lại hết cho lock.

Đối với GC concurrent threads, sampling CPU của toàn process có thể gồm thời gian GC/JIT khác thời gian business kernel.

### 10.3. Pin CPU không luôn là biện pháp mặc định tốt

CPU affinity có thể giảm nhiễu thread migration và giúp so locality, nhưng cũng có thể làm process tranh cùng lõi với OS/kernel hoặc mất khả năng tận dụng tài nguyên. Ghi chính xác affinity, CPU topology và baseline khi so các phép chạy.

Trên máy dùng chung production, tự thay process priority, governor hoặc tắt SMT không phải một hoạt động chẩn đoán “vô hại”. Chỉ điều chỉnh trong môi trường và quyền được phép, với kế hoạch hoàn nguyên; nếu không thể, ghi nhận giới hạn thí nghiệm.

## 11. Container và máy ảo: tài nguyên nhìn thấy không bằng tài nguyên có thể dùng

Đây là một nguyên nhân phổ biến khiến benchmark Java thay đổi khi chuyển từ laptop sang CI/CD hoặc Kubernetes.

~~~text
Physical host:   nhiều logical CPUs, nhiều RAM
       |
       v
VM / hypervisor (có thể giới hạn vCPU)
       |
       v
Container / cgroups
  - cpu quota + period
  - allowed cpuset
  - cpu weight/shares
  - memory limit
       |
       v
JVM ergonomic view + process
       |
       v
GC/JIT threads, application pools,
heap sizing và throughput đo được
~~~

### 11.1. CPU quota, cpuset và CPU weight là ba cơ chế khác nhau

| Cơ chế | Ý nghĩa khái quát |
|---|---|
| **cpuset** | Tập CPUs mà task được phép chạy |
| **CPU quota** | Tổng CPU time được cấp trong một chu kỳ; có thể bị throttle |
| **CPU weight/shares** | Tỷ lệ ưu tiên tương đối khi các nhóm tranh CPU |

Ví dụ trên Linux cgroup v2:

~~~text
cpu.max = "200000 100000"
~~~

Thông thường biểu thị **200.000 microseconds CPU time mỗi chu kỳ 100.000 microseconds**, tức quota tương đương khoảng **2 CPU cores trung bình**, chứ không bảo đảm task chạy mãi trên chính xác hai physical cores. Nếu file chứa `max`, không có quota cố định theo cơ chế này; vẫn có thể bị giới hạn bởi cpuset, VM hoặc scheduler.

Trong cgroup v1, tên file và cách tổ chức khác, ví dụ `cpu.cfs_quota_us`/`cpu.cfs_period_us`; không áp dụng máy móc đường dẫn v2 ở mọi container.

### 11.2. CPU throttling diễn giải như thế nào?

Khi task tiêu hết quota của period, kernel có thể throttle task trong phần còn lại, dù host còn lõi rỗi. Điều này có thể gây:

- Throughput thấp hơn kỳ vọng từ host CPU model.
- Latency p95/p99 cao hoặc dao động theo period.
- Cấu hình pool quá nhiều thread làm CPU contention tăng mà không tăng quota.

Theo dõi các counters throttle phù hợp, ví dụ `cpu.stat` của cgroup v2 có thể cung cấp `nr_throttled` và `throttled_usec`. Đọc tại **đầu và cuối khoảng đo**, tính delta; không xem tổng giá trị từ khi container được tạo là số của một benchmark riêng.

Throttling counter tăng gợi ý ràng buộc quota, nhưng chưa chứng minh mọi sự chậm đều do quota. Cần xem concurrency, CPU usage, GC và cả wall-clock.

### 11.3. Memory limits, heap và OOM

Một cgroup memory limit có thể bao gồm bộ nhớ process ngoài heap, page cache và các thành phần accounting tùy kernel/chế độ. Vì thế phải ghi:

- Memory limit hiệu lực.
- Heap maximum và committed/used của JVM.
- RSS/working set và native/off-heap nếu điều tra.
- Memory pressure, swap/OOM kill events khi có.

JVM có thể nhận diện giới hạn container tùy phiên bản và cấu hình. Không giả định `-Xmx=8g` hợp lệ chỉ vì host có 64 GB nếu container limit thấp hơn.

### 11.4. VM và virtual CPU

Trong máy ảo, `vCPU` không tương đương physical core độc quyền. Hypervisor có thể oversubscribe CPU; một VM có 8 vCPU có thể tranh tài nguyên với workload khác. Một số hardware performance counters/NUMA topology có thể bị ẩn hoặc ảo hóa.

Nếu hệ thống cloud đưa benchmark lên hai loại instance khác nhau, cần ghi instance/CPU model và đặc tính cấp phát ở mức được phép. **Không suy kết luận phần cứng chắc chắn giống nhau chỉ từ cùng số vCPU và RAM.**

## 12. Workload và harness cũng là một phần của “môi trường”

Sự khác biệt đôi khi nằm hoàn toàn ở phép đo chứ không phải JVM/phần cứng. Cần ghi:

| Trường | Ví dụ |
|---|---|
| Benchmark version/commit | `counter-kernel-v4` |
| Unit of work | Một invocation xử lý 200.000 event |
| Input generator và seed | `generator-v2, seed=42` |
| Tỷ lệ phân bố | 75% hot keys, 65% active |
| Kích thước dữ liệu | Số rows, bytes, working set |
| Reset policy | Copy baseline trước mỗi invocation |
| Warm-up | Số iteration/thời gian và input pattern |
| Measurement mode | Average time, throughput, sample time |
| Forks và threads | Số JVM process, threads mỗi phép đo |
| Profiler/instrumentation | Bật hay tắt JFR, GC logging, perf |
| Correctness | PASS trên oracle độc lập |

### 12.1. Một câu hỏi hay bị bỏ qua: “op” là gì?

Một method benchmark gọi kernel trên 100.000 rows khác với method gọi trên 1 row, dù cả hai báo `ns/op`. Khi báo kết quả, nên có mô tả:

~~~text
1 operation = xử lý 100,000 rows x 1 pass;
all rows were prevalidated;
working data reset outside timed body;
no serialization/network I/O included.
~~~

Nếu muốn tính rows/s:

\[
\mathrm{rows/s}
= \frac{\mathrm{rows/op}\times\mathrm{ops}}
        {\mathrm{elapsed\ seconds}}.
\]

Công thức chỉ có nghĩa khi `rows/op` thực sự tương đương, không có row bị bỏ xử lý mà test không biết. Với batch có filter, nên báo cả **rows visited**, **rows accepted** và work done khi các phương án có cùng semantics.

### 12.2. Seed và cách reset không thể thiếu

Một fixture ngẫu nhiên có thể tạo số lượng cache misses khác nhau tùy seed. Nếu A dùng seed 1 và B seed 2, số đo không còn là A/B matched trial. Nếu một thuật toán sửa input/working state nhưng benchmark không reset, các invocation sau đo workload khác.

Ghi rõ:

- Input bất biến hay mutable, ai sở hữu buffer?
- Reset theo invocation, iteration, trial, hay chuỗi stateful không reset?
- Reset có nằm trong vùng đo không?
- Tập dữ liệu có được chia sẻ giữa A và B không?
- Có kiểm kết quả sau warm-up và measurement không?

**Ghi cấu hình JVM rất chi tiết không cứu được một benchmark có workload khác nhau.**

## 13. Java 17: chương trình thu metadata JVM an toàn theo allowlist

Ví dụ `EnvironmentSnapshot.java` ghi một tập nhỏ các thuộc tính có ích, không in toàn bộ JVM system properties hoặc environment variables. Nó dùng API chuẩn của Java 17, không đòi thư viện bên ngoài.

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.lang.management.RuntimeMXBean;
import java.time.Instant;
import java.util.List;
import java.util.stream.Collectors;

public final class EnvironmentSnapshot {
    private EnvironmentSnapshot() {}

    private static void print(String key, Object value) {
        // Không cho newline làm hỏng định dạng key=value.
        String text = String.valueOf(value)
            .replace('\n', ' ')
            .replace('\r', ' ');
        System.out.println(key + "=" + text);
    }

    private static void property(String key) {
        print(key, System.getProperty(key, "unknown"));
    }

    // Chỉ giữ flags thật sự liên quan và đã kiểm tên/giá trị.
    // Không bao giờ log nguyên -Dsecret hoặc -Xlog:path tùy ý.
    private static boolean isAllowedArgument(String arg) {
        return arg.matches("-Xms[0-9]+[kKmMgG]?") ||
               arg.matches("-Xmx[0-9]+[kKmMgG]?") ||
               arg.matches("-XX:(\\+|-)(UseG1GC|UseZGC|UseParallelGC|UseSerialGC|UseCompressedOops)") ||
               arg.matches("-XX:ActiveProcessorCount=[0-9]+") ||
               arg.matches("-XX:MaxRAMPercentage=[0-9]+(\\.[0-9]+)?");
    }

    public static void main(String[] args) {
        RuntimeMXBean runtime =
            ManagementFactory.getRuntimeMXBean();
        MemoryUsage heap =
            ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        print("snapshotUtc", Instant.now());
        property("java.version");
        property("java.vendor");
        property("java.vm.name");
        property("java.vm.vendor");
        property("java.vm.version");
        property("java.runtime.name");
        property("java.runtime.version");
        property("os.name");
        property("os.version");
        property("os.arch");

        print("runtimeVersion", Runtime.version());
        print("jvmUptimeMs", runtime.getUptime());
        print("jvmVisibleProcessors",
              Runtime.getRuntime().availableProcessors());
        print("heapUsedBytes", heap.getUsed());
        print("heapCommittedBytes", heap.getCommitted());
        print("heapMaxBytes", heap.getMax());

        List<String> selected = runtime.getInputArguments()
            .stream()
            .filter(EnvironmentSnapshot::isAllowedArgument)
            .sorted()
            .collect(Collectors.toList());
        print("reviewedVmArguments", selected);

        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            String prefix = "gc." + gc.getName() + ".";
            print(prefix + "collections", gc.getCollectionCount());
            print(prefix + "collectionTimeMs",
                  gc.getCollectionTime());
        }
    }
}
~~~

Lệnh biên dịch và chạy:

~~~bash
javac --release 17 EnvironmentSnapshot.java
java EnvironmentSnapshot
~~~

Kết quả có dạng:

~~~text
snapshotUtc=<UTC thực tế>
java.version=<JDK version>
java.vendor=<vendor>
java.vm.name=<VM name>
...
jvmVisibleProcessors=<số theo JVM>
heapUsedBytes=<số byte>
heapCommittedBytes=<số byte>
heapMaxBytes=<số byte hoặc -1 khi không xác định>
reviewedVmArguments=[...]
gc.<collector>.collections=<count hoặc -1 khi không khả dụng>
~~~

**Đây là metadata của JVM chạy chính chương trình `EnvironmentSnapshot`**, chưa chắc trùng JVM đang thực thi benchmark/service. Để ghi đúng môi trường cần đo, có thể đưa logic thu thập vào **chính process benchmark** ở thời điểm xác định, hoặc truy vấn target PID bằng công cụ/JMX có phân quyền.

### 13.1. Những điều ví dụ cố tình không làm

- Không truy xuất mọi `System.getenv()`: có thể chứa secrets.
- Không in toàn bộ `ManagementFactory.getRuntimeMXBean().getInputArguments()`: có thể có credentials trong `-D...`.
- Không đoán host physical cores hoặc NUMA từ `availableProcessors()`.
- Không tuyên bố `getHeapMemoryUsage().getMax()` là memory limit của container.
- Không giả định mọi GC bean đều có collection count/time; `-1` có thể có nghĩa không được cung cấp.
- Không kết luận collector hiệu lực chỉ từ tên startup flag: nên xác minh qua GC MXBeans/logs/VM flags theo runtime.
- Không thu stack traces, classpaths, `user.home` hoặc toàn bộ process command line khi chưa cần.

Một phép đo JMH thật còn cần lưu **configuration của từng fork**. Chỉ chạy chương trình helper ngoài benchmark sẽ cho môi trường của helper, không chứng minh cấu hình fork benchmark giống hệt.

### 13.2. Đọc hiểu số liệu heap

`heapUsedBytes`, `heapCommittedBytes` và `heapMaxBytes` là ba đại lượng khác nhau:

- **Used:** lượng heap hiện đang dùng theo MXBean tại thời điểm đọc.
- **Committed:** lượng bộ nhớ JVM đã cam kết cho heap.
- **Max:** giới hạn heap báo theo bean, có thể không xác định.

Chúng thay đổi theo thời gian; snapshot đầu và cuối có thể bỏ lỡ đỉnh giữa hai thời điểm. Khi điều tra memory spikes, cần sampling phù hợp, GC logs/JFR hoặc profiler và memory metrics ở cấp process/container.

### 13.3. Cảnh báo về phân tích cờ JVM

Allowlist ví dụ chỉ nhận một nhóm rất nhỏ flags có cú pháp đơn giản. Một cờ không xuất hiện **không có nghĩa** nó không hiệu lực; có thể được đặt theo default/ergonomics, thông qua cơ chế khác, hoặc không nằm trong allowlist. Để chốt effective configuration, cần phối hợp snapshot với `VM.flags`/JVM logs của target process.

## 14. Thu thông tin từ hệ điều hành theo nền tảng

Java chỉ cung cấp một phần thông tin phần cứng. Với các chỉ số CPU topology, affinity, quota, NUMA, cần thêm công cụ hệ điều hành **khi được phép**.

### 14.1. Linux: các lệnh chỉ đọc thường gặp

~~~bash
# Phiên bản kernel và kiến trúc, không in toàn bộ hostname.
uname -srm

# CPU model, topology, caches/NUMA nếu được cung cấp.
lscpu

# Logical CPU, socket/core/node mapping nếu hỗ trợ.
lscpu --extended=CPU,SOCKET,CORE,NODE,ONLINE

# Memory pressure theo góc nhìn host/procfs.
free -h

# NUMA topology nếu đã cài numactl.
numactl --hardware
~~~

Những lệnh này có thể không có trong container image tối giản, hoặc mô tả **host** chứ không phản ánh mọi resource limit của process. Không dùng riêng `lscpu` để suy ra CPU quota của cgroup.

Đối với target process đã biết PID:

~~~bash
# Thay <PID> bằng PID của chính JVM benchmark được phép kiểm.
taskset -pc <PID>
grep '^Cpus_allowed_list' /proc/<PID>/status
~~~

`/proc/<PID>/status` và `taskset` mô tả affinity/allowed CPUs theo những góc nhìn liên quan; kết quả có thể bị giới hạn bởi namespaces và quyền truy cập. Không đọc nhầm `/proc/self/status` của shell rồi coi đó là affinity của JVM benchmark.

Nếu hệ thống dùng **cgroup v2** và các file có thể truy cập:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

Chú ý đường dẫn cgroup của một process có thể là **nhánh con** hoặc do mount namespace ánh xạ; các file tại `/sys/fs/cgroup` chỉ phản ánh đúng process nếu đó thực sự là hierarchy/đường dẫn gắn với JVM cần đo. Trên cgroup v1 cần truy tên controller và đường dẫn tương ứng; không coi file không tồn tại là “không có giới hạn”.

### 14.2. Windows PowerShell: các trường có ích

~~~powershell
# Chỉ ghi các field phục vụ chẩn đoán.
Get-CimInstance Win32_OperatingSystem |
  Select-Object Version, BuildNumber, OSArchitecture

Get-CimInstance Win32_Processor |
  Select-Object Name, NumberOfCores,
                NumberOfLogicalProcessors, MaxClockSpeed

# Thay giá trị này bằng PID của process JVM được kiểm.
$targetPid = 12345
Get-Process -Id $targetPid |
  Select-Object ProcessName, Id,
                ProcessorAffinity, WorkingSet64, CPU
~~~

Ở đây `CPU` của `Get-Process` thường là **tổng thời gian CPU tích lũy**, không phải phần trăm CPU hiện thời; `WorkingSet64` là working set tại thời điểm đọc, không phải giới hạn bộ nhớ. `MaxClockSpeed` do WMI/CIM báo cũng không phải tần số thực tức thời dưới turbo/throttling.

Windows Job Objects, máy ảo hoặc các giới hạn do nền tảng orchestration tạo ra cần công cụ riêng để xác định resource limit. Không suy rằng `NumberOfLogicalProcessors` của máy chính là số vCPU/quota mà JVM có thể dùng.

### 14.3. Không làm thay đổi môi trường trong lúc thu thập

Những lệnh xem metadata ở trên thường ít tác động, nhưng các lệnh cấu hình governor, affinity, power plan, NUMA policy, BIOS settings hoặc tắt SMT **thay đổi điều kiện thí nghiệm**. Không chạy chúng chỉ để “làm sạch” phép đo khi chưa có quyền và kế hoạch.

Khi một thí nghiệm cần cố định CPU affinity, hãy ghi **trước/sau** của cấu hình và đảm bảo A/B được chạy trong điều kiện tương đương.

## 15. JMH: ghi đầy đủ điều kiện của benchmark JVM

JMH giúp đo microbenchmark JVM có warm-up, forks, measurement iterations và tham số rõ ràng. Nhưng JMH không biết rằng dữ liệu input của hai implementation khác nhau, hoặc một method bỏ qua logic nghiệp vụ.

### 15.1. Ví dụ bộ khung JMH

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Fork(3)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Threads(1)
public class SumColumnsBench {
    @State(Scope.Thread)
    public static class Data {
        @Param({"1024", "131072", "1048576"})
        public int n;

        @Param({"11", "29"})
        public long seed;

        int[] values;

        @Setup(Level.Trial)
        public void setup() {
            java.util.SplittableRandom random =
                new java.util.SplittableRandom(seed);
            values = new int[n];
            for (int i = 0; i < n; i++) {
                values[i] = random.nextInt(0, 100);
            }
        }
    }

    @Benchmark
    public long sum(Data d) {
        long total = 0;
        for (int v : d.values) total += v;
        return total;
    }
}
~~~

Đây là **đoạn JMH cần dependency JMH và build cấu hình phù hợp**, không chạy độc lập chỉ bằng lệnh `javac` nếu thiếu thư viện. Output của `sum` được trả cho harness sử dụng. `Data.values` chỉ đọc nên không cần reset mỗi invocation; nếu benchmark chuyển thành cập nhật mảng, phải thiết kế working copy/reset.

### 15.2. Ghi các thông số nào từ harness?

- Version của JMH và bản build/chế độ chạy.
- JDK/VM version của **fork JVM**.
- `@BenchmarkMode` và đơn vị time/throughput.
- Fork count, warm-up iteration/time, measurement iteration/time.
- Thread count, `Scope` state và các `@Param` cụ thể.
- Chương trình/flags của các JVM forks và flags JMH pass-through nếu có.
- Có bật profiler `-prof gc`, JFR hay perf không.
- Kiểm output bằng oracle trước khi xem performance result.

Ví dụ một lệnh **minh họa**, tên JAR và benchmark phải sửa theo project:

~~~bash
java -jar benchmarks.jar SumColumnsBench -f 3 -wi 5 -i 5 -t 1
~~~

**Cảnh báo:** không phải mọi tùy chọn command line của harness được biểu diễn trong annotation; lời gọi CLI, JMH configuration và cấu hình JVM fork đều cần ghi. Một thay đổi `-jvmArgs`, heap hoặc GC giữa hai đợt có thể làm kết quả khác.

### 15.3. Đọc số đo JMH đúng đơn vị

Nếu JMH báo `us/op`:

~~~text
sum, n=1024       : X us/op
sum, n=1048576    : Y us/op
~~~

`X` và `Y` là placeholder; để so throughput theo phần tử phải biết `n` của từng invocation. Không lấy `Y > X` làm bằng chứng code bị “tệ hơn” khi input lớn hơn: hai operation đang xử lý lượng dữ liệu khác nhau.

Khi cần so hiệu quả theo hàng, có thể báo `ns/element` hoặc `elements/s`, nhưng vẫn phải xem cache working set và overhead cố định (cách normalize theo số phần tử có thể che ảnh hưởng batch).

## 16. Thu dấu vết JVM theo khoảng đo: JFR, jcmd và GC logs

Một snapshot flags giải thích **cấu hình**, còn JFR/GC logs giúp quan sát **điều đã xảy ra**. Trên các JDK hỗ trợ Java Flight Recorder, có thể ghi các sự kiện được bật trong một cửa sổ phù hợp.

### 16.1. JFR dùng để trả lời câu hỏi nào?

Ví dụ:

- Có GC pauses hoặc safepoints trong những lượt chậm không?
- Allocation trong đường nóng có tăng không?
- Có lock contention hoặc thread parking đáng kể không?
- Có những method/hotspots CPU nổi bật không?
- JIT compilation xuất hiện trong measurement window không?
- Có I/O blocking hoặc OS scheduling triệu chứng liên quan không?

JFR là **công cụ sampling/event tracing**, cấu hình event và stack depth quyết định dữ liệu được thu; không mặc định mọi sự kiện luôn sẵn có. Các mẫu stack CPU không phải bản ghi đầy đủ từng instruction được thực thi.

### 16.2. Ví dụ dùng `jcmd` cho đúng PID

~~~text
jcmd <PID> VM.version
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info

# Khi có quyền, hỗ trợ JFR, và đã review tên file/quyền ghi:
jcmd <PID> JFR.start name=diagnostics settings=profile
jcmd <PID> JFR.dump name=diagnostics filename=/safe/path/diag.jfr
jcmd <PID> JFR.stop name=diagnostics
~~~

Các lệnh ở đây chỉ là minh họa cho JVM có hỗ trợ `jcmd`/JFR. Nên kiểm tên sự kiện/lệnh, đường dẫn hợp lệ và chính sách retention trên runtime cụ thể. Không chạy JFR profile bằng `settings=profile` trên hệ thống nhạy cảm mà chưa đánh giá overhead, dung lượng và tính riêng tư.

### 16.3. Instrumentation effect: người đo có thể làm thay đổi số đo

Profiler thu stack, allocation, locks hoặc hardware counters có thể:

- Chiếm CPU, buffer, I/O.
- Thay cache footprint và scheduling.
- Làm GC/phân bổ bộ nhớ thay đổi.
- Khiến một số code paths trở nên nóng hơn hoặc compiler profile khác.

Thiết kế ít nhất hai lượt khi nghi một bottleneck:

1. **Baseline không instrumentation nặng** để có số performance tham chiếu.
2. **Diagnostic run với JFR/profiler**, cố gắng giữ workload tương đương.

So phần chênh giữa hai lượt để ước lượng overhead; nếu profiler khiến kết quả thay đổi mạnh, coi thông tin trace là bằng chứng định tính/phân tích, không dùng số latency của diagnostic run để khẳng định baseline.

### 16.4. Ghi dấu thời gian đủ để đối chiếu

Lưu start/end UTC của benchmark, khoảng timestamp của JFR, GC logs, CPU/cgroup metrics và forkId. Nếu có nhiều fork song song, phải map đúng trace với đúng process/run. Trộn GC log của fork A với sample throughput của fork B tạo chẩn đoán sai ngay cả khi cả hai log đều chính xác.

## 17. Linux perf và counter phần cứng: diễn giải có điều kiện

Trên Linux được cấu hình cho phép truy cập performance events, `perf` có thể lấy các counters như cycles, instructions, cache misses, branch misses.

Một ví dụ minh họa, phải thay PID và có quyền sử dụng:

~~~bash
# Thống kê trong một cửa sổ 30 giây của process.
perf stat -e cycles,instructions,cache-misses,branch-misses \
  -p <PID> -- sleep 30
~~~

Không phải CPU/kernel/container nào cũng cấp đủ các counter này. Trên môi trường ảo hóa hoặc khi perf permissions hạn chế, công cụ có thể báo không hỗ trợ hoặc không cho phép. Không chỉnh cài đặt bảo mật toàn máy chỉ để làm benchmark nếu không được phép.

### 17.1. Ba vấn đề khi đọc counters

**(1) Multiplexing:** số events cần đếm có thể vượt số phần cứng counter, nên công cụ có thể phải luân phiên/ước lượng. Ghi phần trăm running/enabled hoặc cảnh báo của profiler.

**(2) Attribution:** counter theo process/thread, toàn host hay cgroup là các phạm vi khác nhau. CPU cycles của cả JVM có thể gồm GC/JIT threads, không chỉ application kernel.

**(3) Cache-miss semantics:** tên event phổ quát `cache-misses` không đảm bảo mọi microarchitecture đếm cùng loại misses hay có cùng định nghĩa. Đừng so tuyệt đối giữa hai CPU khác loại mà không nắm event definition.

### 17.2. Một ví dụ phân tích có giới hạn

Giả sử một thí nghiệm được đo hợp lệ:

| Chỉ số | AoS | SoA |
|---|---:|---:|
| Time/op | 14 ms | 10 ms |
| Instructions/op | 90 M | 65 M |
| Cache misses/op | 6 M | 3 M |

**Những con số trên là ví dụ giả định**, không phải kết quả thực tế. Chúng **phù hợp** với giả thuyết SoA giảm indirection và cache misses, nhưng vẫn chưa chứng minh cache misses là nguyên nhân duy nhất: instruction count cũng đổi. Có thể thiết kế thêm thí nghiệm trên nhiều working-set sizes, profiler và kiểm tính tương đương output để củng cố.

### 17.3. Memory bandwidth cũng cần đo đúng phạm vi

Nếu kernel quét nhiều GB trong thời gian ngắn, có thể chạm giới hạn memory bandwidth. Nhưng `bytes read logically` không bằng `DRAM bytes transferred`. Có cache hits, prefetch, write-allocate và các worker khác trên host.

Nếu có công cụ đo memory controller counters, cần xác định nó đo **toàn socket hay riêng process**. Một counter cấp host không thể tự quy toàn lượng DRAM traffic cho một JVM khi có tiến trình khác đang chạy.

## 18. Thu metadata theo ba thời điểm để phát hiện thay đổi

Một báo cáo chỉ có metadata lúc benchmark bắt đầu không thể giải thích mọi hiện tượng xảy ra sau đó. Nên phân biệt:

~~~text
T0: BEFORE
  - commit và fixture checksum
  - effective JVM flags
  - affinity, quota, memory limits
  - OS/JDK/CPU fingerprint
              |
              v
T1: DURING
  - benchmark operations/s, latency
  - GC/JIT/JFR hoặc profiler khi cần
  - cpu.stat, memory pressure, clock/thermal nếu có
  - timestamps/forkId để ghép dữ liệu
              |
              v
T2: AFTER
  - correctness và output checksum
  - delta counters (GC, cgroup throttling)
  - env changes/flags nếu thay đổi động
  - resource state và trace summary
~~~

### 18.1. Vì sao cần đọc counters thành delta?

Một bộ đếm GC hoặc `cpu.stat` thường tích lũy từ khi process/container tồn tại. Nếu đọc:

~~~text
before: nr_throttled = 2,000
after:  nr_throttled = 2,050
~~~

thì khoảng benchmark liên quan khoảng **50 lần throttled** trong phạm vi counter, **không phải 2.050 lần**. Giá trị ví dụ chỉ minh họa. Cần bảo đảm trước/sau đo đúng cùng cgroup/process; nếu process khởi động lại hoặc counter reset/overflow, không thể trừ đơn giản.

Một công thức thường dùng:

\[
\Delta C = C_{\mathrm{after}} - C_{\mathrm{before}}.
\]

Với tỷ lệ phần trăm hoặc tốc độ, phải biết thêm **khoảng thời gian đo**, số operations và ý nghĩa của counter. Không lấy `throttled_usec / elapsed_usec` rồi khẳng định đó là “phần trăm thời gian process bị throttle” trong mọi cấu hình multi-core: counters có semantics phụ thuộc cgroup/controller và workload.

### 18.2. Timestamp cần liên kết đúng process/fork

Khi JMH chạy ba forks, mỗi fork là một JVM process độc lập. Không được dùng GC logs của fork 1 để giải thích sample của fork 3.

Nên ghi:

- `runId`, `forkId`, PID (nếu được phép lưu) và khoảng UTC start/end.
- ID của fixture và parameter set.
- Một đường dẫn trace/log được liên kết đúng phiên chạy.
- Đánh dấu instrumentation bật/tắt và thời điểm sampling.

Một số hệ thống log không đồng bộ: thời điểm được ghi vào file có thể trễ so với sự kiện. Dùng event timestamps có nghĩa của công cụ, chứ không chỉ thời điểm file được tải lên.

### 18.3. Kế hoạch sampling phải phục vụ giả thuyết

| Câu hỏi | Chỉ số gợi ý | Tần suất/phạm vi |
|---|---|---|
| Có CPU throttling trong burst chậm? | `cpu.stat` trước/sau và series nếu có | Theo khoảng benchmark/period |
| Có GC pause chồng latency spikes? | GC logs/JFR GC events | Timestamps theo event |
| CPU clock giảm khi máy nóng? | Clock/thermal/power telemetry | Series trong cả warm-up và measurement |
| Working set vượt LLC? | Cache miss counters, kích thước/memory traffic | Theo từng size/param |
| JIT chưa ổn định? | Warm-up curves, compilation events | Theo iteration/fork |
| A/B có giống flags và quota? | Startup/effective manifest | Trước mỗi fork |

Sampling quá dày có thể tạo overhead, còn sampling quá thưa có thể bỏ lỡ spike. Chọn độ phân giải phù hợp với thời gian sự kiện cần quan sát.

## 19. Đối chiếu môi trường A/B có hệ thống

Khi thấy một benchmark thay đổi, đừng so từng dòng output thủ công theo trí nhớ. Xây **bảng khác biệt**:

| Nhóm | Run A | Run B | Điều cần điều tra |
|---|---|---|---|
| Commit | `abc123` | `abc123` | Mã nguồn giống nhau |
| Fixture hash | `F1` | `F1` | Dữ liệu giống nhau |
| JDK | Vendor X 17.x build A | Vendor X 17.x build B | Có JIT/GC thay đổi? |
| GC | G1 | G1 | Effective flags có khác? |
| Heap max | 4 GiB | 4 GiB | Có cùng live set/GC behavior? |
| JVM-visible CPUs | 8 | 2 | Container/quota/affinity? |
| CPU quota | Không giới hạn | 2 CPU average | Có throttling? |
| CPU model | Model A | Model A | Cùng host type, chưa chắc cùng clock |
| Threads | 8 | 8 | Over-subscription khi quota 2? |
| Result | 10 ms/op | 22 ms/op | Chênh lệch ở đâu? |

**Bảng này là tình huống giả định**, không phải số đo thực tế. Nó giúp ưu tiên điều tra quota/threads trước khi sửa code. Nhưng không được kết luận quota **chắc chắn** giải thích toàn bộ 12 ms chênh lệch nếu chưa đo throttling, saturation và các yếu tố khác.

### 19.1. Phân loại khác biệt theo khả năng tác động

1. **Khác workload:** kích thước, seed, tỷ lệ active, số iteration thực hoặc output. Đây là lỗi so sánh trực tiếp, cần sửa trước.
2. **Khác JVM/configuration:** vendor/build, GC, heap, activeProcessorCount, JIT flags.
3. **Khác tài nguyên:** CPU quota/affinity, vCPU type, memory limit, NUMA.
4. **Khác tình trạng hoạt động:** GC/JIT events, nhiệt độ, OS load, page faults, throttling.
5. **Khác instrumentation:** một run có JFR/perf, run kia không.
6. **Biến thiên thống kê:** nhiễu/độ phân tán chồng lấn, cần thêm bằng chứng trước kết luận.

Không thể xác định một nguyên nhân duy nhất chỉ từ việc tìm thấy một trường khác trong manifest. **Env diff giúp sinh giả thuyết**, còn kiểm chứng cần thí nghiệm kiểm soát.

### 19.2. Ưu tiên các mâu thuẫn làm invalid phép đo

Nếu checksum output khác hoặc một variant bỏ qua 30% rows, phép đo A/B **không công bằng** bất kể JDK hay CPU. Nếu một run có overhead profiler nặng còn run khác không, không dùng chúng làm baseline performance comparison.

Một checklist điều tra nhanh:

~~~text
Correctness FAIL? -> dừng so tốc độ, sửa nghĩa phép tính.
Fixture/operation khác? -> tạo lại matched workloads.
JVM flags/build khác? -> tạo controlled runs, đối chiếu hiệu lực.
Quota/affinity khác? -> so effective resource và throttling.
GC/JIT/thermal khác? -> thu traces/counters theo thời gian.
Số đo nhiễu? -> tăng sample/fork, kiểm background load.
~~~

### 19.3. Đừng đặt giả thuyết theo lựa chọn tối ưu sẵn có

Nếu người viết thích SoA, rất dễ giải thích mọi khác biệt là “AoS cache miss nhiều”. Nhưng nếu lần chạy SoA còn có `-Xmx` lớn hơn và process được cấp thêm CPU quota thì ta chưa cô lập được tác động của layout.

Hãy **ưu tiên phép đo phản chứng**: đổi lại một yếu tố, giữ các yếu tố còn lại, xem lợi ích có biến mất không. Dùng cùng môi trường và cùng workload khi so layout; nếu cần xét máy khác, xem đó là chiều tham số của nghiên cứu, không phải một cặp đối chứng hoàn toàn.

## 20. Năm ca chẩn đoán minh họa

### 20.1. Ca A — Latency p99 cao nhưng throughput trung bình gần như nhau

Giả định:

~~~text
Run A: p50=4ms, p99=20ms, throughput=10k req/s
Run B: p50=4ms, p99=75ms, throughput=9.8k req/s
~~~

Các con số hoàn toàn **giả định**. Những giả thuyết đáng thử:

- B có GC pauses/safepoints chồng lên p99.
- B chịu CPU throttling định kỳ trong container.
- B có lock contention, nhiều worker hơn khả năng CPU.
- B có I/O stall, page faults hoặc scheduling outliers.

**Quy trình:** giữ workload và concurrency tương đương; đối chiếu effective GC/heap/quota, thu timestamps latency và GC/cgroup counters, tìm sự trùng thời gian. Khi thấy GC pause chồng spike, vẫn phải xem **bao nhiêu phần** spike được giải thích và GC có phải do allocation/heap hay do overload khác.

**Không nên:** chỉ nhìn `p99` rồi tăng heap tùy tiện. Tăng heap có thể làm đổi GC pattern hoặc RSS/OOM trong container.

### 20.2. Ca B — Thêm worker nhưng throughput không tăng

Giả định:

~~~text
Host nhìn thấy 32 logical CPUs.
JVM visible processors = 4.
Container cpu.max tương đương 2 cores.
Benchmark tăng threads từ 2 lên 8.
Throughput gần như giữ nguyên, cpu.stat throttling tăng.
~~~

Giả thuyết chính là **CPU quota saturation**, có thể kèm scheduling overhead. Nhưng không đủ để nói thuật toán đã tối ưu tuyệt đối hay CPU model yếu.

Kiểm:

1. `cpu.max`, `cpu.stat` delta và affinity/cpuset của process.
2. CPU utilization và thread states.
3. Allocation/GC threads có tranh quota với application không.
4. Throughput trên cùng code khi quota tăng **trong môi trường thử nghiệm được cho phép**.

Nếu quota thay đổi giúp throughput tăng và throttling giảm, bằng chứng ủng hộ giả thuyết. Nếu không, cần xem memory bandwidth/lock contention hoặc giới hạn khác.

### 20.3. Ca C — SoA thắng rõ khi N lớn nhưng không thắng khi N nhỏ

Giả định:

~~~text
N=1,000:      AoS ≈ SoA
N=100,000:    SoA có vẻ nhanh hơn
N=5,000,000:  SoA nhanh hơn đáng kể
~~~

Đây có thể là hiệu ứng **working set vượt cache**, fewer pointer traversals hoặc giảm object footprint. Nhưng có thể còn:

- AoS allocation/setup được tính trong timer, SoA không.
- Hai version dùng số trường khác nhau.
- Một phiên bản không dùng đầy đủ kết quả khiến compiler bỏ việc.
- CPU clock/throttling khác do thứ tự đo.

Thiết kế:

- Cùng logical particles và cùng phương trình x/y.
- Cùng phạm vi timer và số phép tính.
- Kiểm output theo reference.
- Đo thêm bytes/op, GC và hardware counters nếu có.
- So **kernel-only** và **conversion + kernel** với reuse count thực tế.

Không chỉ vẽ đường “% nhanh hơn” mà thiếu thông tin cache sizes, data size, CPU và các cờ JVM liên quan.

### 20.4. Ca D — Benchmark chậm hơn sau nâng JDK

Giả định cùng commit và fixture, từ JDK build A sang build B thấy chậm hơn 8% trên một kernel. Các khả năng:

- JIT compilation/inlining/vectorization đã thay đổi.
- Default GC/heap/cpu ergonomics khác theo môi trường.
- Warm-up time hiện chưa đủ cho runtime mới.
- CPU clock/background load hoặc OS/container image cũng khác.
- JMH/harness hoặc compiler target khác.

**Cách kiểm:** tạo matched trials trên cùng máy/affinity/quota và từng JDK, giữ flags/harness/fixture tương đương; chạy nhiều forks, kiểm correctness và effective flags. Sau đó profile compilation/JIT, GC và cache behavior. Khi muốn kết luận “nâng JDK gây regression”, phải loại trừ các yếu tố thay đổi đồng thời.

### 20.5. Ca E — Bản không allocation vẫn có RSS cao

Giả định một kernel dùng direct buffers hoặc pool để giảm heap allocations, nhưng RSS của process cao hơn. Điều này không mâu thuẫn:

- Direct/off-heap buffers tiêu thụ bộ nhớ ngoài heap.
- Pool giữ retained buffers lâu.
- JVM vẫn giữ heap đã commit hoặc code cache/thread stacks.
- OS có thể báo resident memory/page cache theo định nghĩa metric.

Đo heap, direct/native, peak RSS và thời gian sống buffer cùng workload; không chỉ xem GC pause giảm rồi kết luận sử dụng RAM đã tối ưu.

## 21. Thí nghiệm phản chứng và kiểm soát biến

Chẩn đoán tốt cần một chuỗi:

\[
\text{Giả thuyết}
\rightarrow \text{Dự đoán có thể kiểm}
\rightarrow \text{Thí nghiệm}
\rightarrow \text{Bằng chứng}
\rightarrow \text{Kết luận có giới hạn}.
\]

Ví dụ giả thuyết: “B chậm vì cgroup CPU quota 2 cores trong khi benchmark dùng 8 threads”.

**Dự đoán kiểm tra được:** khi chạy cùng code, input và JVM dưới quota cao hơn trong môi trường được phép, throttling giảm và throughput có thể tăng. Nếu throughput vẫn không đổi hoặc memory bandwidth đã bão hòa, giả thuyết quota chưa đủ giải thích.

### 21.1. Tránh đổi nhiều biến cùng lúc

Không đồng thời:

- Nâng JDK.
- Đổi từ G1 sang ZGC.
- Tăng heap.
- Đổi instance CPU.
- Thay cấu trúc AoS thành SoA.

rồi quy toàn bộ kết quả cho layout. Có thể dùng factorial design khi thật sự muốn nghiên cứu tương tác nhiều biến, nhưng phải có kế hoạch ma trận thí nghiệm và phân tích thống kê tương ứng.

### 21.2. Matched A/B theo cùng điều kiện

Một protocol đối chứng khả thi:

1. Dùng cùng commit của benchmark harness, chỉ khác kernel A/B.
2. Giữ cùng seed, fixture hash, input size và constraints.
3. Cùng JVM build/flags/heap/GC và CPU affinity/quota.
4. Cùng warm-up, measurement mode, forks, số threads.
5. Xen kẽ thứ tự chạy A/B giữa các block hoặc forks khi phù hợp.
6. Kiểm output trước khi so tốc độ; thêm diagnostics để điều tra nếu cần.

Nếu benchmark cần cả heap/GC và kernel, có thể làm **hai thí nghiệm riêng**, một đo kernel trên dữ liệu đã dựng, một đo end-to-end có allocation/reset. Không thay đổi phạm vi công việc sau khi thấy một variant không nhanh như mong đợi.

### 21.3. Thay đổi máy là một biến, không phải lỗi

Một thiết kế DOP có thể tốt trên CPU cache lớn nhưng kém trên máy giới hạn bandwidth. Vì vậy có thể cố ý chạy ma trận phần cứng:

| Máy | A | B | Câu hỏi |
|---|---|---|---|
| CPU cache nhỏ | Đo A | Đo B | Layout có bị memory-bound sớm? |
| CPU cache lớn | Đo A | Đo B | Working set được giữ trong cache bao lâu? |
| NUMA multi-socket | Đo A | Đo B | First-touch và affinity ảnh hưởng thế nào? |
| Container CPU quota thấp | Đo A | Đo B | Lợi ích có giữ dưới quota không? |

Kết quả nên chia theo nhóm môi trường; không gộp tất cả số đo thành một speedup duy nhất nếu phân bố phần cứng/cấu hình khác nhau.

## 22. Thống kê và chất lượng bằng chứng

Một benchmark chỉ có một lượt nhanh và một lượt chậm gần như không đủ để đánh giá chênh lệch nhỏ. Ghi:

- Số forks/process độc lập.
- Số iterations và mẫu mỗi cấu hình.
- Average/median theo đúng mode đã chọn.
- Độ phân tán như min/max, standard deviation, percentile hoặc confidence interval khi phù hợp.
- Có drift theo thời gian hoặc outlier trùng GC/throttling không.
- Kích thước chênh lệch so với noise.

### 22.1. Ví dụ báo cáo minh họa, không phải số đo thật

| Run | Median time/op | Range giữa các forks | Correctness | Chẩn đoán |
|---|---:|---:|---|---|
| A | 12.0 ms | 11.6–12.5 ms | PASS | Baseline |
| B | 11.8 ms | 11.2–12.6 ms | PASS | Chênh nhỏ, phân bố chồng lấn |
| C | 8.0 ms | 7.8–8.3 ms | PASS | Có chênh lớn cần xác minh điều kiện |

Không đủ bằng chứng tuyên bố B nhanh hơn A có ý nghĩa khi variance lớn so với chênh. C có thể là cải thiện đáng quan tâm, nhưng vẫn phải kiểm A/C cùng môi trường, workload và instrumentation trước khi quy cho mã.

### 22.2. Ratio và đơn vị cần diễn đạt rõ

Nếu cùng operation, cùng đơn vị và thời gian:

\[
\mathrm{speedup}_{B/A}
= \frac{T_A}{T_B}.
\]

Nếu `T_A=12\,ms` và `T_B=8\,ms`, ratio là **1.5×** (B thực hiện operation trong 2/3 thời gian A). Không nói “nhanh hơn 50% về thời gian” một cách mơ hồ: thời gian giảm khoảng **33.3%**, còn throughput lý tưởng với công việc tương đương tăng **50%**.

Với throughput, chiều tốt hơn là số lớn; với latency/time là số nhỏ. Không đảo công thức khi ghép kết quả từ hai loại metric.

### 22.3. Confidence interval không cứu được thiết kế sai

Một ước lượng có sai số thống kê rất nhỏ vẫn có thể **bị bias có hệ thống**:

- A luôn đo sau một full GC, B luôn đo lúc cache nóng.
- A dùng nhiều work hơn B.
- Một phiên bản chạy trong quota CPU nhỏ hơn.
- Fixture không tương đương giữa hai lần.

Giải quyết những lỗi thiết kế này **trước khi** tính interval hay thống kê nhiều mẫu.

## 23. Bảo mật và quyền riêng tư khi thu thông tin môi trường

Metadata kỹ thuật không phải lúc nào cũng vô hại. Những thành phần dễ vô tình lộ:

- `-Dpassword=...`, `-DapiKey=...` và command-line arguments có token.
- Biến môi trường chứa secret, database URL hoặc thông tin tenant.
- `java.class.path`, `java.home`, working directory và đường dẫn chứa tên người dùng.
- Hostname, IP nội bộ, container ID, tên cluster và topology production.
- Thread dump có tên request/tenant, object/string trong heap dump.
- JFR stack trace hoặc event metadata có phương thức/tên class nội bộ.
- File GC/JFR/perf được lưu ở thư mục public hoặc giữ không có hạn.

### 23.1. Nguyên tắc thu tối thiểu và có mục đích

Một manifest phục vụ benchmark thường chỉ cần:

~~~text
java.version/build + vendor + VM name/version
GC collector + heap effective bounds
CPU model + logical/physical resources khi biết
CPU quota/cpuset + memory limit nếu có
OS/kernel build
benchmark config + seed + code revision
performance samples + counters liên quan
~~~

Không cần log toàn bộ hệ thống network interfaces, process command line, mọi environment variable hay heap dump chỉ để giải thích vì sao một vòng lặp `for` chậm hơn.

### 23.2. Allowlist và redaction ở nguồn

Tốt nhất là **không thu** giá trị nhạy cảm, thay vì gửi tới nơi lưu kết quả rồi mới che. Nếu bắt buộc thu một đầu ra dài để chẩn đoán, phải:

1. Xác định owner và phạm vi truy cập.
2. Rà soát command line, arguments, system properties và paths.
3. Redact trước khi gửi ra khỏi máy/vùng bảo mật.
4. Bảo vệ file tạm và đặt retention.
5. Ghi những trường đã bỏ, để người đọc không ngầm hiểu dữ liệu thiếu là giá trị 0.

Redaction theo vài từ khóa như “password” không thể bảo đảm phát hiện mọi secret. Dùng **allowlist** sẽ giảm phạm vi rủi ro tốt hơn.

### 23.3. Metadata giả danh và fingerprint

Để so hai môi trường mà không tiết lộ hostname, có thể tạo một fingerprint của **các trường an toàn đã chuẩn hóa**, ví dụ JDK build + CPU model + GC + quota class. Nhưng:

- Fingerprint không thay thế các trường có ý nghĩa để **giải thích** khác biệt.
- Hash một hostname hoặc ID bí mật dễ đoán không tự làm nó vô danh an toàn.
- Nếu fingerprint thay sau mỗi run, cần biết thành phần nào đổi.

Nên lưu một bản manifest đọc được đã rà soát, và nếu cần, một mã fingerprint để tìm các nhóm cấu hình tương đương.

## 24. Bảng lỗi chẩn đoán thường gặp

| Cách làm sai | Vì sao kết luận có thể sai | Cách sửa |
|---|---|---|
| Chỉ ghi “Java 17” | Không có vendor/update/build | Ghi full runtime fingerprint |
| Xem `java -version` của shell rồi coi là JVM server | Có thể trỏ JDK khác | Kiểm target PID/process/fork |
| Chỉ ghi `-Xmx` trong script | Không thấy effective heap/ergonomics | Đối chiếu runtime flags và heap |
| Coi `availableProcessors()` là physical cores | Có thể là logical/quota-adjusted count | Ghi host/affinity/quota riêng |
| Lấy `lscpu` của host làm CPU allocation container | Không biết cgroup | Ghi cpu.max/cpuset/cpu.stat |
| Giả định 8 vCPU = 8 cores độc quyền | VM có thể oversubscribed | Ghi topology/instance và contention |
| Dùng RAM host làm memory limit | Container có limit riêng | Kiểm memory.max/actual RSS |
| Coi `heapUsed` là toàn RSS | Bỏ qua native/direct memory | Đo cả heap và process memory |
| Dùng CPU base frequency làm clock thực | Turbo/throttle/power scaling | Thu telemetry nếu cần, không suy cứng |
| Thấy IPC thấp rồi kết luận cache miss | Có nhiều nguyên nhân stall | Xem instruction count/counters/workload |
| Không kiểm instruction semantics | Hai thuật toán có thể làm khác việc | Kiểm oracle và cùng operation |
| Đổi seed/size giữa A và B | Không matched trial | Cố định fixture/version |
| Không reset state warm-up | Measurement xử lý dữ liệu đã đổi | Reset theo operation contract |
| Chỉ lấy kết quả một fork | Có thể phụ thuộc JIT/GC/noise | Nhiều samples/forks |
| Luôn chạy A trước B | Cache/thermal drift | Xen kẽ thứ tự và ghi thời điểm |
| Bật JFR/perf chỉ cho phiên bản A | Measurement overhead khác | So baseline tắt instrumentation |
| Đọc `cpu.stat` một lần, báo số tổng là của benchmark | Counter tích lũy từ trước | Đọc đầu/cuối, kiểm same cgroup |
| Coi GC pause là mọi chi phí GC | Concurrent GC và allocation có overhead | Xem CPU/allocation/pause |
| Dùng `System.gc()` để “làm lạnh cache” | Không liên quan trực tiếp CPU cache | Thiết kế controlled locality experiment |
| Coi một cache-misses counter là cùng nghĩa trên mọi CPU | Event semantics khác | Ghi CPU/event definition |
| Quên thread affinity và NUMA | Memory locality thay đổi | Ghi topology/first-touch policy |
| Mọi sample đều gộp một median, không chia fork | Che biến thiên giữa forks | Lưu raw per-fork và summary |
| Dùng JFR log không cùng fork với sample | Chứng cứ không gắn đúng phép đo | Có runId/PID/timestamp |
| Tự công bố speedup từ ví dụ giả định | Không có thực nghiệm | Gắn nhãn ví dụ hoặc đo thật |
| Log toàn bộ VM args/environment | Có thể lộ secrets | Thu allowlist, redact và kiểm access |
| Không lưu điều kiện benchmark | Không thể tái lập | Manifest + source/fixture fingerprint |

### 24.1. Khác cấu hình không nhất thiết làm số đo khác

Hai JVM có một flag khác **không tự chứng minh** flag đó giải thích performance. Một flag có thể không ảnh hưởng code path đang đo, hoặc runtime có thể chưa sử dụng tính năng đó. Sau khi tìm được khác biệt, cần nêu **dự đoán có thể kiểm**, rồi đo lại trong thử nghiệm cô lập.

### 24.2. Cùng cấu hình cũng không bảo đảm số đo giống

Hai runs có cùng manifest vẫn có thể khác vì:

- Nhiễu scheduler/background load.
- Vị trí heap pages/NUMA first-touch.
- JIT compilation timing và GC events.
- Clock/power/thermal variation.
- Bộ dữ liệu thay đổi nhưng checksum/version không được ghi.
- Hệ thống bị memory pressure hoặc I/O contention.

Vì vậy manifest là **điều kiện cần**, không phải bằng chứng tuyệt đối rằng mọi biến vật lý đã được kiểm soát.

## 25. Quy trình chẩn đoán từ một kết quả bất thường

### Bước 1 — Xác định hiện tượng và đơn vị

Viết câu hỏi cụ thể: “`updatePosition` tăng từ 6 lên 9 ms cho một batch 1 triệu particles khi đổi runtime image”, thay vì “Java chậm hơn”.

Ghi `6 ms/op` và `9 ms/op` là ví dụ cho cách phát biểu; số thực phải đến từ phép đo được lưu. Xác nhận **mỗi op** vẫn là cùng một batch/số phép cập nhật.

### Bước 2 — Kiểm tính đúng của output

So canonical results, số records processed, invariants và side effects. Nếu không tương đương, **dừng so hiệu năng**.

### Bước 3 — Khóa workload và manifest

Ghi commit, generator version/seed, fixture hash, input shape, reset policy, JMH config, GC/JVM flags, CPU/OS/cgroup metadata.

### Bước 4 — Tách khác biệt tĩnh và động

Tĩnh: JDK build, code commit, CPU model, cgroup quota, heap options.

Động: JIT warm-up, GC pauses, CPU clock, thermal, throttle events, background load và thread migrations.

### Bước 5 — Thu bằng chứng theo mục tiêu

Nếu nghi memory:

- So working-set byte, allocation và GC.
- Xem heap/RSS, cache counters nếu có.
- Dùng nhiều kích thước data để phát hiện bước chuyển cache hierarchy.

Nếu nghi CPU quota:

- Kiểm cpuset/`cpu.max`, delta `cpu.stat`, utilization và concurrency.

Nếu nghi JIT:

- So JDK build/effective flags, warm-up curves, nhiều forks và compilation diagnostics.

Nếu nghi lock/contention:

- Thu thread states, lock events/profiler và kiểm partition/ownership.

### Bước 6 — Làm một thí nghiệm phản chứng

Chỉ đổi một yếu tố đang nghi trong môi trường thử nghiệm được phép. Nếu thay quota làm kết quả đổi theo dự đoán và các biến còn lại giữ tương đương, giả thuyết có bằng chứng mạnh hơn.

### Bước 7 — Diễn giải có giới hạn

Viết:

> Trong workload `N`, JVM build X và CPU quota Y, phương án B đạt time/op thấp hơn A theo các forks đã đo. Dữ liệu profiling phù hợp với giả thuyết giảm cache misses; chúng tôi chưa tách hoàn toàn ảnh hưởng instruction count và cache warm-up.

Không viết:

> SoA luôn nhanh hơn vì cache.

### Bước 8 — Lưu artifact và bài học

Lưu manifest đã rà soát bảo mật, raw samples, correctness report, profiler traces được phép giữ, environment diff và kết luận có thể kiểm chứng. Khi code hoặc generator đổi, tạo run/version mới thay vì ghi đè kết quả cũ.

## 26. Bài tập thực hành

### Bài tập A — Một báo cáo bị thiếu thông tin

Một báo cáo viết: “Trên Java 21, 8 CPU, cách B chạy 0.8 ms và A 1.0 ms.” Hãy chỉ ra tối thiểu **mười trường** còn thiếu để tái lập/diễn giải kết quả, và phân loại theo workload, JVM, hardware, OS/container.

**Tiêu chí đạt:** không chỉ liệt kê vendor/heap; có cả đơn vị công việc, seed/fixture, GC, CPU quota/affinity, warm-up/forks và kiểm kết quả.

### Bài tập B — Ghi hiệu lực JVM, không chỉ cờ khai báo

Trong một project Java 17 được phép kiểm, chạy helper `EnvironmentSnapshot`, sau đó thu thông tin JVM/heap qua công cụ tương ứng target PID. So những trường nào hiện ở helper, trường nào cần `jcmd` hoặc OS tools.

**Tiêu chí đạt:** phân biệt process helper và JVM benchmark; không log nguyên VM arguments chứa secrets; không suy effective collector chỉ từ startup script.

### Bài tập C — Cgroup CPU quota và throughput

Giả sử host có 16 logical processors, container `cpu.max="200000 100000"`, JVM báo availableProcessors=2 và workload dùng 8 threads. Giải thích ba con số và đề xuất phép đo chứng minh việc CPU throttling có ảnh hưởng.

**Tiêu chí đạt:** quota tương đương ~2 cores trung bình, không phải hai physical cores độc quyền; dùng delta `cpu.stat` và cùng workload dưới cấu hình được phép thay đổi.

### Bài tập D — Phân tích GC và RSS

Một implementation có allocated bytes/op giảm đáng kể nhưng peak RSS tăng. Đưa ra ít nhất bốn giả thuyết và danh sách metric cần lấy để phân biệt.

**Tiêu chí đạt:** xét direct/native buffers, retained heap, pools, thread stacks và GC; không coi heapUsed là toàn bộ bộ nhớ.

### Bài tập E — JMH metadata và reset

Thiết kế benchmark cho một kernel cập nhật `int[] counters`, mỗi invocation nhận cùng baseline. Chọn `@State`, `@Setup` và các thông số `@Param`; giải thích tại sao setup theo iteration không đủ nếu method bị gọi nhiều lần trong iteration.

**Tiêu chí đạt:** reset ở phạm vi đúng, phân biệt timer scope và cache side effect; có output oracle trước khi đo.

### Bài tập F — CPU cache và working-set size

Với 1 triệu phần tử có bốn cột `float32`, tính tổng byte logic và số byte cần cho kernel chỉ đọc hai cột. Thử các `N` nhỏ/lớn trên AoS/SoA và ghi cache/CPU metadata.

**Tiêu chí đạt:** biết 16 MB tổng bốn cột, 8 MB cho hai cột ở 1 triệu phần tử; không xem đó là DRAM traffic đo được; kiểm AoS/SoA làm cùng phép tính.

### Bài tập G — Tìm điểm khác biệt trong hai manifest

Run A và B có cùng commit/fixture/JDK, nhưng A dùng 8 threads trong quota 8 CPUs còn B dùng 8 threads trong quota 2 CPUs. Độ trễ B cao hơn.

**Yêu cầu:** viết bảng env diff, giả thuyết, dự đoán cần kiểm và thí nghiệm phản chứng. Nêu ít nhất một nguyên nhân khác vẫn có thể cùng tồn tại.

**Tiêu chí đạt:** không xem quota là nguyên nhân đã chứng minh; có kế hoạch đọc `cpu.stat`/CPU utilization và kiểm GC/contended locks.

### Bài tập H — Ghép JFR với benchmark forks

JMH chạy ba forks và có GC/JFR traces được thu riêng. Thiết kế cách đặt `runId/forkId` và timestamps để gắn mỗi log đúng sample. Nêu vì sao một trace duy nhất của fork 1 không giải thích kết quả fork 3.

**Tiêu chí đạt:** trace attribution đúng, phân biệt baseline và diagnostic run, xem instrumentation overhead.

### Bài tập I — Thiết kế chương trình so sánh có phản chứng

So hai implementation xử lý batch events cùng một bộ dữ liệu. Cố ý tạo một lần chạy chỉ sửa một biến (ví dụ `-Xmx`, quota hoặc working-set size) và đo lại. Xây bảng phương pháp, số liệu và kết luận có giới hạn.

**Tiêu chí đạt:** cùng correctness/seed, chỉ một biến kiểm soát đổi; dùng nhiều samples/forks, có ghi noise và không tuyên bố speedup nếu thiếu bằng chứng.

### Bài tập J — Thu metadata nhưng không rò bí mật

Một bản dump JVM có cả `-Dpassword`, hostname nội bộ và paths người dùng. Viết một **allowlist manifest** chỉ giữ các trường cần chẩn đoán GC/JIT/locality; đề xuất quy trình bảo vệ trace tạm, retention và khả năng audit.

**Tiêu chí đạt:** không chỉ tìm rồi xóa chữ “password”; tránh thu tràn lan từ đầu, không chia sẻ raw logs ngoài phạm vi được phép.

### Bài tập K — Phân biệt biến thiên với thay đổi thuật toán

Ba forks của A có time/op 11.6, 12.0, 12.5 ms; của B là 11.2, 11.8, 12.6 ms. Hãy mô tả điều **có thể** và **không thể** kết luận; đề xuất phép đo bổ sung.

**Tiêu chí đạt:** nhận thấy phân bố chồng lấn và mẫu ít; không tuyên bố B chắc chắn nhanh; cần kiểm các điều kiện và tăng số mẫu/forks, phân tích chênh lệch cặp nếu thiết kế paired.

## 27. Checklist tự đánh giá

- [ ] Biết kết quả đo cần gắn với workload, JVM, hardware và OS/container.
- [ ] Không gọi khác biệt thời gian là khác biệt thuật toán trước khi kiểm correctness.
- [ ] Ghi commit, generator/version, seed, data distribution, fixture fingerprint.
- [ ] Biết đơn vị `op` của mỗi benchmark và số hàng/byte mỗi invocation.
- [ ] Ghi reset policy và phạm vi timer (kernel-only, reset+kernel, end-to-end).
- [ ] Phân biệt metadata observed, configured, derived và hypothesis.
- [ ] Biết JDK major không đủ, cần vendor/update/build và JVM version.
- [ ] Không nhầm shell JDK với JVM process/fork đang benchmark.
- [ ] Ghi heap/GC/effective flags thay vì chỉ startup intent.
- [ ] Biết `heapUsed`, `heapCommitted`, `heapMax` và RSS khác nhau.
- [ ] Xem allocation, GC, safepoint và native memory khi liên quan.
- [ ] Hiểu JIT warm-up, tiered compilation/deoptimization có thể gây chênh lệch.
- [ ] Không để state mutated giữa các invocation sai hợp đồng.
- [ ] Không coi `availableProcessors()` là số physical cores.
- [ ] Phân biệt physical cores, SMT/logical processors, cpuset và CPU quota.
- [ ] Kiểm CPU affinity, clock/power/thermal khi phân tích chênh lệch lớn.
- [ ] Biết RAM bandwidth/cache locality liên hệ với AoS/SoA/ECS/SIMD.
- [ ] Ước lượng working set bằng byte, không chỉ số phần tử.
- [ ] Không coi cache-miss/IPC là bằng chứng đủ của nguyên nhân.
- [ ] Xét NUMA locality/first-touch và false sharing khi có nhiều threads.
- [ ] Biết host CPU/RAM có thể khác giới hạn container/VM.
- [ ] Biết cách đọc quota/period và delta của `cpu.stat` khi chạy cgroup v2.
- [ ] Biết memory limit có thể thấp hơn heap + native requirements.
- [ ] Ghi JMH mode, forks, warm-up, iterations, threads, params và profiler.
- [ ] Không lấy `ns/op` có đơn vị công việc khác nhau để so trực tiếp.
- [ ] Hiểu JFR/jcmd/GC logs dùng đúng target PID và có overhead/permissions.
- [ ] Có baseline không profiler khi phân tích tác động instrumentation.
- [ ] Gắn traces với đúng runId/forkId và timestamp.
- [ ] Đọc counters tích lũy bằng trước/sau khi thích hợp.
- [ ] Xem ý nghĩa event và mức hỗ trợ của hardware counters/perf.
- [ ] Lưu nhiều samples/forks, độ phân tán và không chọn chỉ lần nhanh nhất.
- [ ] So environments bằng bảng diff trước khi lập giả thuyết nguyên nhân.
- [ ] Làm thí nghiệm phản chứng với biến được kiểm soát.
- [ ] Biết chênh lệch thống kê nhỏ không khắc phục benchmark bị bias.
- [ ] Không thu toàn bộ environment variables/system properties/VM arguments có secrets.
- [ ] Lưu manifest/log trong vùng truy cập kiểm soát với retention phù hợp.
- [ ] Báo cáo kết luận theo phạm vi môi trường và workload thực đã đo.

## Kết luận

**Ghi nhận môi trường JVM, phần cứng và cấu hình để giải thích số đo** là nền tảng của chẩn đoán hiệu năng có thể tái lập. Một con số latency hay throughput không tồn tại độc lập với **mã nguồn, dữ liệu đầu vào, JDK/JVM build, GC/JIT, heap, CPU/cache/NUMA, OS scheduler và giới hạn container**. Thu đủ thông tin có mục đích giúp tìm ra những khác biệt đáng kiểm tra thay vì gán mọi kết quả cho một tối ưu mình kỳ vọng.

Theo tinh thần DOP, hãy định nghĩa **hợp đồng workload và dữ liệu chuẩn**, kiểm kết quả tương đương, tách kernel khỏi việc chuẩn bị/reset, rồi lưu manifest môi trường và số đo gắn đúng từng fork. Khi thấy khác biệt, đối chiếu effective configuration, quan sát những sự kiện xảy ra trong cửa sổ đo và làm thí nghiệm phản chứng. Báo cáo tốc độ với **điều kiện và độ bất định rõ ràng**, bảo vệ metadata nhạy cảm và chỉ tối ưu layout, batch, SIMD hoặc GC/JIT khi có bằng chứng phù hợp với workload thực tế.
