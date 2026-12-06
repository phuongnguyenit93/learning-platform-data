# So sánh đúng phiên bản JDK, JVM flag và cấu hình máy

Khi benchmark Java, kết quả chỉ có thể được quy cho một thay đổi nếu các điều kiện còn lại đủ tương đương. Hai lần chạy cùng source code nhưng khác JDK build, garbage collector, heap ergonomics, CPU quota hoặc cấu hình NUMA có thể cho throughput và latency rất khác nhau. Ngược lại, hai lệnh khởi động trông giống nhau vẫn có thể dùng giá trị JVM mặc định khác nhau do JDK, vendor, container detection hoặc phần cứng.

Bài học này trình bày cách lập hồ sơ môi trường, xác minh JVM thực sự đang chạy với cấu hình nào và thiết kế phép so sánh JDK/flags/máy có thể tái lập. Trọng tâm là kiểm soát biến độc lập, ghi nhận defaults và ergonomics, phân biệt hiệu ứng runtime với hiệu ứng phần cứng, sau đó báo cáo kết quả cùng giới hạn suy luận. Phạm vi gồm HotSpot và các runtime Java phổ biến; flag cụ thể luôn phải được kiểm tra trên đúng vendor/build đang dùng.

## 1. Xác định câu hỏi so sánh

Trước khi chạy benchmark, hãy xác định rõ muốn trả lời câu hỏi nào:

- JDK mới có cải thiện throughput/latency so với JDK đang chạy production không?
- Bản patch update có sửa regression hoặc thay đổi GC/JIT behavior không?
- G1, Parallel GC, ZGC hoặc Shenandoah phù hợp hơn với workload này?
- Một JVM flag có tác động riêng hay chỉ có tác động khi kết hợp với flag khác?
- Cấu hình CPU/memory mới có cải thiện service hay thay đổi chỉ do quota/NUMA/frequency?
- Ứng dụng có tận dụng được CPU/memory được cấp phát khi chạy trong container không?

Viết giả thuyết với metric và workload cụ thể. Ví dụ:

> Với cùng artifact, request mix và giới hạn container, JDK build B giảm p99 latency ít nhất 5% so với build A mà không làm tăng error rate, RSS hoặc CPU cost trên mỗi request.

Giả thuyết cần xác định:

1. **Biến độc lập:** JDK build, collector, flag hoặc machine configuration nào được thay đổi.
2. **Metric chính:** throughput, p99, CPU/request, allocation/request, startup hoặc memory.
3. **Guardrail:** error rate, timeout, RSS, GC pause, CPU throttling và resource cost.
4. **Workload:** input mix, offered rate, concurrency, warmup và thời lượng.
5. **Điều kiện so sánh:** biến nào phải giữ nguyên và biến nào được phép thay đổi.

Không thay JDK, GC, heap size, CPU quota và dependency cùng lúc rồi kết luận một yếu tố cụ thể tạo ra khác biệt. Nếu cần đánh giá một gói cấu hình mới, có thể đo toàn gói trước; sau đó chạy thí nghiệm riêng để phân rã nguyên nhân.

## 2. Các lớp cấu hình ảnh hưởng tới hiệu năng

Một phép đo Java chịu tác động từ nhiều lớp:

```mermaid
flowchart TD
    A[Application artifact + dependencies] --> B[JDK distribution]
    B --> C[JVM implementation and defaults]
    C --> D[Runtime flags and ergonomics]
    D --> E[GC / JIT / heap / threads]
    E --> F[Observed application performance]
    G[OS / kernel / libraries] --> F
    H[CPU / memory / NUMA / firmware] --> F
    I[VM / container / cgroup limits] --> F
    J[Workload / data / dependencies] --> F
    K[Load generator / measurement method] --> F
```

| Nhóm | Thông tin cần ghi | Ví dụ tác động |
|---|---|---|
| Ứng dụng | Commit, artifact hash, dependency, config | Bytecode, allocation, request mix và library behavior. |
| JDK | Vendor, version, build, patch, architecture | Compiler, GC implementation, libraries, bug fixes và defaults. |
| JVM flags | Heap, collector, JIT, GC, thread, logging | Ergonomics, pause, throughput, memory footprint. |
| OS | Distribution, kernel, libc, limits, scheduler | Thread scheduling, memory mapping, I/O và system calls. |
| Hardware | CPU model, microcode, cores, cache, NUMA, RAM | Instruction throughput, memory latency/bandwidth, frequency. |
| Virtualization | Hypervisor, instance type, vCPU, steal time | CPU scheduling và memory overhead. |
| Container | Image, runtime, cgroup quota, cpuset, memory limit | CPU throttling, heap sizing, OOM risk. |
| Workload | Input mix, rate, concurrency, state | Allocation, contention, cache hit, downstream load. |
| Measurement | Generator, sampling, histogram, profiler | Coordinated omission, overhead và sai lệch thống kê. |

## 3. Xác minh chính xác JDK đang được dùng

### 3.1 Version string chưa đủ

`java -version` là điểm bắt đầu:

```bash
java -version
javac -version
```

Ghi lại toàn bộ output, bao gồm vendor/build string và architecture nếu được hiển thị. Không chỉ ghi “Java 21” hoặc “Java 17”. Cùng major version có thể có nhiều patch update, vendor build, backport và build options khác nhau.

Các thông tin cần có:

- Vendor/distribution, ví dụ OpenJDK build hoặc vendor-supported distribution.
- Feature release, ví dụ 17, 21 hoặc 25.
- Update/patch/build number và build date nếu có.
- Runtime architecture: x86-64, AArch64 hoặc nền tảng khác.
- Runtime image/module set và native libraries liên quan.
- JVM implementation: HotSpot hay runtime khác.

### 3.2 Kiểm tra JVM của process đang chạy

Lệnh `java -version` có thể trỏ tới một executable khác với process production. Dùng `jcmd` trên đúng PID:

```bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
```

Ghi lại PID, process start time, command line và flags thực tế. Nếu host có nhiều JDK, kiểm tra executable path của process và service wrapper/container entrypoint.

Trên Linux:

```bash
readlink -f /proc/<pid>/exe
tr '\0' '\n' < /proc/<pid>/cmdline
```

Trong container, path trên host có thể phản ánh namespace/mount khác với đường dẫn nhìn từ container. Thu thông tin trong đúng container hoặc từ runtime inspection đã được kiểm soát.

### 3.3 Ghi lại build và runtime image

Hai image có cùng `java -version` vẫn có thể khác do:

- JDK modules bị loại bỏ bằng `jlink`.
- Native libraries và security providers khác.
- CA certificates, timezone database và locale data khác.
- libc/OS packages khác.
- Container base image hoặc startup script khác.

Lưu image digest hoặc package/build manifest bên cạnh kết quả benchmark. Tag như `latest` hoặc `21` không đủ để tái lập nếu image có thể được cập nhật.

### 3.4 JDK và JRE trong pipeline

Phân biệt compiler JDK dùng build artifact với runtime JDK dùng chạy benchmark. `javac` version khác có thể tạo bytecode/class metadata khác hoặc kích hoạt compiler behavior khác; runtime JDK khác có thể xử lý cùng bytecode theo compiler/GC/library khác.

Để so sánh runtime thuần túy, build một artifact duy nhất rồi chạy artifact đó trên từng runtime. Nếu mục tiêu là so sánh cả build toolchain, thiết kế thí nghiệm riêng và ghi compiler version, flags, dependency resolution và artifact hash.

## 4. Khác biệt giữa vendor, feature release và patch update

### 4.1 Feature release

Feature release có thể thay đổi:

- JIT compiler và compiler heuristics.
- GC implementation, collector availability và behavior.
- Runtime libraries, networking, crypto và class loading.
- Container awareness và default ergonomics.
- Default flags, removed/deprecated options và module behavior.
- JFR events, diagnostics và observability.

Một ứng dụng có thể nhanh hơn ở JDK mới nhờ compiler/runtime changes mà không cần thay code. Nhưng cũng có thể chậm hơn do workload kích hoạt behavior khác, dependency compatibility hoặc regression. Không suy ra kết quả chỉ từ release notes; phải đo trên workload đại diện.

### 4.2 Patch update và vendor build

Patch update thường chứa bug fixes, security fixes và backports. Một số thay đổi có thể tác động trực tiếp tới GC, JIT, class loading, TLS hoặc native runtime. Vendor có thể backport fix theo lịch riêng, vì vậy hai build cùng major/feature release không nhất thiết tương đương.

Khi báo kết quả, dùng version/build string chính xác. Nếu một vendor build có patch riêng, ghi vendor advisory hoặc build identifier; không rút gọn thành số major.

### 4.3 Không mặc định vendor A nhanh hơn vendor B

Vendor build có thể khác ở compiler flags lúc build, native libraries, backports, security provider và support policy. Hiệu năng phụ thuộc workload, CPU architecture, flags và build cụ thể. So sánh công bằng cần:

- Cùng feature release khi mục tiêu là vendor comparison.
- Cùng application artifact và dependency.
- Cùng heap/collector/flags nếu các flag có ý nghĩa và được hỗ trợ tương đương.
- Ghi rõ defaults khác nhau nếu không thể ép giống nhau.
- Lặp nhiều process runs và quan sát GC/JIT/OS metrics.

Nếu một flag không tồn tại hoặc có semantics khác giữa vendor, không giả vờ rằng cấu hình là tương đương. Ghi limitation và so sánh theo cấu hình được vendor hỗ trợ.

### 4.4 Compatibility và supported configuration

Không phải mọi flag nội bộ đều là API ổn định. Một số option có thể thay đổi, bị bỏ hoặc có behavior khác qua JDK/vendor. Dùng tài liệu của đúng runtime, kiểm tra `java -XX:+PrintFlagsFinal -version` hoặc diagnostic commands được hỗ trợ, và chạy smoke test trước benchmark dài.

Không sao chép danh sách flags từ một blog cũ mà không xác minh. Flag không được nhận diện có thể làm JVM không khởi động; flag được nhận nhưng không còn tác dụng có thể khiến benchmark chạy với cấu hình ngoài dự kiến.

## 5. JVM flags: khai báo và giá trị hiệu lực

### 5.1 Command line không kể hết defaults

Nếu command line chỉ có:

```bash
java -jar service.jar
```

JVM vẫn chọn nhiều giá trị thông qua ergonomics: heap size, collector, compiler mode, thread counts và các giới hạn phụ thuộc runtime/host/container. Các defaults có thể khác theo JDK, vendor, memory budget và CPU count được JVM nhìn thấy.

Vì vậy, lưu cả:

- Startup command line.
- Effective JVM flags.
- JVM version/build.
- Heap/collector state sau khi process khởi động.
- Container/OS resource limits.

### 5.2 In giá trị flag

HotSpot hỗ trợ:

```bash
java -XX:+PrintFlagsFinal -version
```

Với process đang chạy, có thể dùng:

```bash
jcmd <pid> VM.flags
```

Một số build hỗ trợ:

```bash
jcmd <pid> VM.flags -all
```

Kiểm tra `jcmd <pid> help VM.flags` trên runtime cụ thể. `PrintFlagsFinal` hiển thị giá trị sau ergonomics và nguồn/loại flag theo format của HotSpot; đọc kỹ cột origin nếu có để phân biệt default, ergonomic và command line. Không coi một output đã chụp trên máy khác là cấu hình của process đang benchmark.

### 5.3 Heap flags

Các flag phổ biến:

```bash
-Xms2g
-Xmx2g
-XX:InitialRAMPercentage=25
-XX:MaxRAMPercentage=70
```

`-Xms` đặt heap initial; `-Xmx` đặt heap max. Percentage flags có thể ảnh hưởng ergonomics khi heap sizing dựa trên RAM mà JVM nhận diện. Cần kiểm tra tương tác giữa absolute size, percentage flags và container limits trên đúng JDK.

Nếu so sánh collector/JDK, cố định `-Xms/-Xmx` khi câu hỏi yêu cầu cùng heap budget. Nếu câu hỏi là hiệu quả mặc định trong container, để ergonomics hoạt động nhưng ghi effective heap size và container limit. Hai cách trả lời hai câu hỏi khác nhau.

### 5.4 GC flags

Ví dụ:

```bash
-XX:+UseG1GC
-XX:+UseParallelGC
-XX:+UseZGC
```

Collector availability và option support phụ thuộc JDK/vendor/platform. Một số collector có behavior, generational modes hoặc defaults thay đổi qua feature releases. Đừng so sánh tên flag mà không kiểm tra implementation thực tế và runtime logs.

Ghi:

- Collector thực tế được chọn.
- Heap size, region/space configuration nếu liên quan.
- GC worker/concurrent thread settings.
- Pause goal và các tuning flags.
- GC log, pause distribution, throughput và CPU cost.

Nếu chỉ thay collector, giữ heap budget, workload và CPU/memory limits tương đương. Sau đó chạy thêm một vòng tuning riêng nếu cần tối ưu từng collector.

### 5.5 JIT/compiler flags

Các flags liên quan compilation như tiered compilation, compiler threads, code cache hoặc diagnostic logging có thể thay đổi startup, warmup và steady-state. Ví dụ:

```bash
-XX:+TieredCompilation
-XX:CICompilerCount=4
```

Đây chỉ là ví dụ HotSpot; giá trị phù hợp phụ thuộc CPU và runtime. Thay compiler thread count có thể làm compilation nhanh hơn nhưng tranh CPU với application. Tắt tiered compilation hoặc ép compile mode có thể tạo kết quả khác production.

Khi benchmark steady-state, xác minh hot methods đã được compile theo trạng thái mong muốn. Khi benchmark startup, không bỏ chi phí JIT nếu nó nằm trong mục tiêu.

### 5.6 Diagnostic flags và instrumentation

GC logging, JFR, JMX, profilers và NMT có overhead khác nhau. Nếu chỉ bật profiler ở một biến thể, so sánh sẽ không còn đối xứng. Có hai cách:

- Bật cùng instrumentation cho mọi biến thể và ghi cấu hình.
- Chạy một vòng performance measurement ít instrumentation, một vòng diagnostic riêng để tìm nguyên nhân.

Không mặc định overhead bằng 0. Đo overhead bằng cách chạy cùng workload có và không có instrumentation.

## 6. Kiểm tra cấu hình OS và phần cứng

### 6.1 CPU identity và topology

Trên Linux:

```bash
lscpu
cat /proc/cpuinfo
uname -a
```

Ghi CPU vendor/model, stepping, microcode nếu có, sockets, physical cores, logical CPUs, SMT state, cache sizes và NUMA nodes. Hai máy cùng số vCPU có thể dùng CPU generation hoặc frequency policy khác nhau.

Nếu chạy trên cloud, ghi instance family/type, vCPU model nếu provider công bố, CPU credit/burst model và hypervisor class. Không chỉ ghi “4 vCPU”.

### 6.2 CPU frequency và power

CPU frequency có thể thay đổi theo turbo, power policy và nhiệt độ. Giữ nguồn điện/power mode, cooling và workload duration tương đương. Ghi frequency/temperature metrics khi benchmark dài hoặc CPU-bound.

Không so sánh run trên máy vừa khởi động, mát với run sau khi máy đã thermal throttle mà không nhận diện yếu tố này. Nếu không thể cố định frequency, randomize run order và thu telemetry để đánh giá mức biến thiên.

### 6.3 NUMA và memory topology

Trên NUMA host:

```bash
numactl --hardware
numastat
```

Ghi node count, memory per node, CPU affinity và memory policy. JVM heap pages có thể được first-touch bởi các thread khác nhau; GC/application thread placement có thể làm memory locality thay đổi. Nếu benchmark nhạy memory bandwidth, hãy giữ placement policy giống nhau hoặc chủ động đo NUMA effect riêng.

### 6.4 OS/kernel và libc

Ghi distribution, kernel version, libc và container base image. Kernel scheduler, memory reclaim, networking, cgroup implementation và syscall behavior có thể ảnh hưởng runtime. Một số JDK/native libraries cũng phụ thuộc OS packages.

Nếu so sánh JDK trên hai OS khác nhau, đó là thí nghiệm nhiều biến. Nếu mục tiêu là JDK comparison, giữ OS image/kernel cố định. Nếu mục tiêu là platform comparison, dùng ma trận đầy đủ và không quy kết riêng cho JDK.

### 6.5 Firmware và microcode

BIOS/UEFI settings, CPU microcode, power limits, SMT configuration và memory speed có thể ảnh hưởng hiệu năng. Ghi thông tin có sẵn từ fleet/host inventory. Không thay firmware giữa hai nhánh benchmark nếu không phải biến đang nghiên cứu.

### 6.6 Storage và filesystem

Startup/class loading có thể phụ thuộc filesystem, page cache, storage type và image layer. Giữ storage class, mount options và cache state tương đương. Nếu benchmark startup, tách cold filesystem cache khỏi warm cache; không xóa page cache trên host dùng chung hoặc production.

## 7. VM và container: cấu hình JVM phải khớp resource thực tế

### 7.1 vCPU không đồng nghĩa CPU capacity cố định

VM có thể bị hypervisor scheduling delay hoặc steal time. Container có thể nhìn thấy nhiều logical CPU nhưng bị quota giới hạn. Ghi cpuset và quota, không chỉ CPU count.

Trên cgroup v2:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
```

Đường dẫn có thể ở cgroup con; cgroup v1 dùng tên file khác. `cpu.max` mô tả quota/period; `cpu.stat` có thể cho biết throttling counters. Chụp trước/sau benchmark để biết có throttling trong cửa sổ đo hay không.

### 7.2 Container memory limit

Trên cgroup v2:

```bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
```

Ghi memory limit, current usage, events và headroom. JVM có thể dùng container-aware ergonomics để chọn heap; hành vi phụ thuộc JDK và cấu hình. Xác minh `-Xmx`, effective heap và memory budget thực tế.

### 7.3 Tổng memory không chỉ là heap

Container memory budget phải bao gồm:

- Java heap committed/resident.
- Metaspace và compressed class space.
- Code cache.
- Thread stacks.
- Direct buffers và native libraries.
- GC/compiler/runtime native structures.
- Memory-mapped files và các process/sidecar trong cùng cgroup.

Một JDK build có thể có native footprint khác dù `-Xmx` giống nhau. Thu RSS/PSS, NMT nếu được bật, direct buffer metrics và cgroup memory cùng lúc.

### 7.4 Kubernetes resources và sidecars

Ghi requests/limits của container JVM và sidecars; node type, pod placement, CPU manager policy, QoS class và network/storage policy nếu liên quan. Sidecar proxy/agent có thể tranh CPU và memory. Hai pod có cùng JVM config nhưng khác node/sidecar load không phải cặp so sánh sạch.

### 7.5 Container detection theo JDK

Container support và cách JVM nhận diện cgroup có thể thay đổi theo JDK release/vendor và cgroup version. Dùng `jcmd VM.flags`, startup logs và các diagnostic outputs để xác minh JVM nhìn thấy bao nhiêu CPU/RAM và đã chọn heap/GC threads thế nào. Không giả định mọi JDK đọc cùng một resource limit.

## 8. Tạo ma trận so sánh công bằng

### 8.1 Baseline manifest

Trước mỗi run, tạo manifest lưu cùng raw result:

```text
run_id:
timestamp_utc:
git_commit:
artifact_sha256:
dependency_lock_hash:

JDK_vendor:
JDK_version_build:
JVM_implementation:
runtime_architecture:
java_executable:
JVM_command_line:
effective_flags:
GC_collector:
heap_initial_max:

OS_distribution_kernel:
libc:
CPU_model_stepping_microcode:
physical_logical_cores:
SMT_NUMA_topology:
memory_size_speed:
VM_instance_hypervisor:
container_image_digest:
cgroup_version_cpu_quota_cpuset:
container_memory_limit:

workload_config_hash:
load_generator_version:
offered_rate_concurrency_duration:
warmup_criteria:
measurement_window:
```

Không để trống thông tin quan trọng mà không ghi rõ “unknown” hoặc “not available”. Manifest cần được tạo tự động càng nhiều càng tốt để tránh copy/paste sai.

### 8.2 Ma trận một biến

Để đo riêng JDK:

| Yếu tố | Run A | Run B |
|---|---|---|
| Artifact | Cùng hash | Cùng hash |
| Dependency/config | Giống | Giống |
| JDK | Build A | Build B |
| Heap/collector flags | Cố định tương đương | Cố định tương đương |
| OS/kernel/CPU | Cùng host hoặc host tương đương | Cùng host hoặc host tương đương |
| Container quota | Giống | Giống |
| Workload/load generator | Giống | Giống |
| Warmup/measurement | Cùng protocol | Cùng protocol |

Để đo flag, giữ JDK build cố định và chỉ đổi flag mục tiêu. Để đo máy, giữ artifact/JDK/flags/workload cố định và đổi machine class; nếu machine khác topology, ghi rõ đây là một phần treatment.

### 8.3 Ma trận factorial khi có tương tác

Một flag có thể tương tác với JDK hoặc collector. Ví dụ flag X chỉ có tác dụng ở JDK B. Khi cần tách main effects và interaction, dùng factorial design:

| Run | JDK | Flag X |
|---|---|---|
| 1 | A | Off |
| 2 | A | On |
| 3 | B | Off |
| 4 | B | On |

So sánh:

- Hiệu ứng JDK khi flag off.
- Hiệu ứng JDK khi flag on.
- Hiệu ứng flag trong từng JDK.
- Interaction: tác động của flag có thay đổi theo JDK không.

Nếu còn collector, heap size và machine type, ma trận sẽ lớn hơn. Chọn các yếu tố có giả thuyết rõ và đủ tài nguyên; đừng thử hàng chục tổ hợp rồi chỉ báo tổ hợp đẹp nhất.

### 8.4 Khi không thể giữ cùng host

Nếu phải dùng hai host khác nhau:

- Chọn máy cùng model/CPU generation/firmware nếu có thể.
- Giữ kernel, image, memory, NUMA policy và quota tương đương.
- Chạy A/B luân phiên trên cả hai host nếu khả thi.
- Đưa host identity thành factor trong phân tích.
- Lặp nhiều lần để ước lượng host-to-host variation.
- Không gọi đó là pure JDK comparison nếu hardware/host vẫn khác đáng kể.

## 9. Thay đổi nhiều flags: tránh tuning bằng thử-sai thiếu kiểm soát

### 9.1 Thay một flag mỗi lần

One-factor-at-a-time (OFAT) dễ giải thích khi muốn kiểm tra một thay đổi cụ thể. Tuy nhiên, OFAT có thể bỏ lỡ interaction giữa flags. Dùng nó cho bước sàng lọc hoặc khi giả thuyết chỉ liên quan một flag; dùng factorial/response-surface design khi cần hiểu tương tác.

### 9.2 Flag phụ thuộc và xung đột

Một flag có thể:

- Chỉ hợp lệ với một collector.
- Bị deprecated/removed trong JDK mới.
- Bị override bởi một flag khác.
- Có default khác tùy CPU/memory/container.
- Là diagnostic/experimental option với support hạn chế.

Kiểm tra startup output và effective flags. Nếu JVM không khởi động, lưu stderr và version; không lặng lẽ bỏ flag rồi coi kết quả là cùng cấu hình.

### 9.3 Đừng ép flags nội bộ để làm hai JDK “giống nhau”

Một số default khác nhau là kết quả có chủ ý của runtime mới. Nếu mục tiêu là so sánh user experience với default ergonomics, giữ defaults và ghi chúng. Nếu mục tiêu là so sánh một thành phần cụ thể, cố định những yếu tố có thể kiểm soát mà không tạo cấu hình unsupported hoặc khác semantics.

### 9.4 Kiểm tra cả hiệu năng lẫn chi phí

Flag có thể cải thiện p99 nhưng tăng RSS, CPU, warmup time hoặc startup. Đặt guardrails:

- Throughput và latency percentiles.
- CPU time/request và CPU utilization.
- Allocation/request và GC CPU/pause.
- Heap live set, RSS/PSS và native memory.
- Startup/readiness time.
- Error/timeout/OOM rate.
- Cost per request hoặc resource cost theo SLA.

Không chọn flag chỉ dựa trên một metric đã tối ưu.

## 10. Thu thập JVM evidence cho mỗi cấu hình

### 10.1 Version, flags và heap

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
```

Lưu output cùng run ID. Nếu runtime hỗ trợ `VM.flags -all`, dùng để lấy thêm flags/defaults và xác minh option được nhận.

### 10.2 GC log

Với JDK hỗ trợ Unified Logging:

```bash
-Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

So sánh cùng loại sự kiện và cùng cửa sổ: GC count, pause distribution, heap before/after, concurrent work, Full GC và safepoint. JDK cũ có cú pháp logging khác; không dùng một command line cho mọi major version.

### 10.3 JFR

```bash
jcmd <pid> JFR.start name=compare settings=profile disk=true
jcmd <pid> JFR.dump name=compare filename=compare.jfr
```

Thu compilation, allocation, GC, thread CPU và lock/contention events phù hợp. Giữ JFR settings giống nhau giữa các biến thể và ghi overhead. Một số event/settings khác nhau theo JDK; xác minh event availability bằng metadata của recording.

### 10.4 OS/container evidence

Lưu các thông tin sau ở đầu và cuối run:

```bash
lscpu
uname -a
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
```

Đường cgroup thực tế có thể là cgroup con. Thu thêm RSS/PSS, process CPU time, run queue, frequency, temperature, swap/page faults và network/storage metrics khi phù hợp.

## 11. Quy trình benchmark A/B có thể tái lập

### Bước 1: khóa artifact

Build một artifact duy nhất; ghi commit, hash và dependency lock. Không rebuild riêng cho từng JDK nếu mục tiêu chỉ là runtime comparison.

### Bước 2: kiểm tra runtime matrix

Ghi JDK vendor/version/build, architecture, JVM implementation và effective flags. Xác minh đúng executable và process PID.

### Bước 3: chuẩn hóa host/container

Giữ OS/kernel, CPU class, memory, NUMA, cgroup quotas, container image và sidecars tương đương. Nếu máy khác nhau là biến độc lập, đưa nó vào thiết kế.

### Bước 4: xác minh defaults và flags

Lấy `VM.flags`, heap info, collector và startup logs. Kiểm tra flag support/version. Lưu output trước khi chạy tải.

### Bước 5: warmup đúng mục tiêu

Dùng cùng request mix và warmup criteria. Nếu đo cold start, dùng process mới và không warm trước. Nếu đo steady state, chờ JIT/cache/connection pool đạt trạng thái được xác định bằng dữ liệu.

### Bước 6: randomize/alternate run order

Không luôn chạy A trước B. Luân phiên hoặc randomize theo block để giảm bias từ nhiệt độ, page cache, host load và thời gian.

### Bước 7: chạy nhiều fork/instance

Lặp process độc lập, đủ số lần để ước lượng variation. Giữ generator capacity, offered load, concurrency và measurement duration như nhau.

### Bước 8: thu metrics đồng bộ

Lưu latency histogram, throughput, errors, CPU, RSS, GC log, JFR, cgroup throttling và dependency metrics. Đồng bộ timestamp và gắn run ID.

### Bước 9: phân tích kết quả và confounders

So sánh mean/median/p95/p99, confidence interval và resource cost. Kiểm tra GC/JIT state, CPU throttling, thermal, noisy neighbors, request mix và generator saturation trước khi quy kết.

### Bước 10: lặp lại và xác minh

Chạy lại với cùng protocol hoặc trên host khác tương đương. Nếu kết quả không ổn định, xác định noise floor và tăng số run hoặc cải thiện kiểm soát môi trường.

## 12. Ví dụ: so sánh hai JDK build

Giả sử cùng một service artifact được chạy trên hai JDK build, cùng host/container quota và cùng workload. Số liệu sau chỉ minh họa cách đọc kết quả:

| Metric | JDK A | JDK B |
|---|---:|---:|
| Throughput | 42.000 req/s | 44.100 req/s |
| p50 latency | 18 ms | 17 ms |
| p95 latency | 55 ms | 54 ms |
| p99 latency | 140 ms | 190 ms |
| CPU/request | 0,82 ms | 0,79 ms |
| Allocation/request | 4,8 KB | 4,7 KB |
| GC pause p99 | 18 ms | 31 ms |
| RSS | 2,4 GiB | 2,6 GiB |

JDK B có throughput cao hơn và CPU/request thấp hơn, nhưng p99 và GC pause p99 xấu hơn; RSS cũng tăng. Không thể kết luận B “nhanh hơn” mà không nêu metric ưu tiên. Nếu SLO nhạy với tail, p99 regression có thể không chấp nhận được dù throughput tăng.

Hướng điều tra:

1. Xác minh JDK B có cùng collector/heap flags và effective heap không.
2. So sánh GC log: live set, pause distribution, concurrent work và collection frequency.
3. So sánh JFR: allocation sites, compilation, deoptimization, lock contention và thread CPU.
4. Kiểm tra cgroup CPU throttling và RSS/native memory.
5. Phân đoạn theo endpoint/payload để xem tail tập trung ở operation nào.
6. Lặp nhiều fork và kiểm tra confidence interval trước khi kết luận.

Bảng chỉ cho thấy khác biệt quan sát được trong sample minh họa; nó không xác định nguyên nhân.

## 13. Ví dụ: so sánh một JVM flag

Giả sử muốn thử `-XX:MaxRAMPercentage` trong container. Thiết kế hai nhóm:

| Yếu tố | Control | Candidate |
|---|---|---|
| JDK build | Cùng build | Cùng build |
| Artifact | Cùng hash | Cùng hash |
| Container memory limit | 3 GiB | 3 GiB |
| CPU quota/cpuset | Giống | Giống |
| Heap sizing | Mặc định hiện tại | Percentage mới |
| Workload | Cùng request mix/rate | Cùng request mix/rate |
| Observability | Cùng GC/JFR settings | Cùng GC/JFR settings |

Đo effective `-Xmx`, heap committed, RSS, cgroup memory, GC pause, throughput và p99. Candidate có thể tăng heap và giảm GC frequency nhưng làm giảm native memory headroom. Nếu sidecar cùng cgroup hoặc native buffer lớn, process có thể tiến gần memory limit.

Kết luận phải dựa trên toàn bộ memory budget và SLO, không chỉ heap occupancy. Thử nghiệm flag phải xác minh giá trị hiệu lực trên đúng JDK và không dựa vào tên option trong manifest.

## 14. Diễn giải khi các cấu hình không thể giống hệt nhau

Không phải lúc nào cũng có thể giữ mọi yếu tố bằng nhau. Ví dụ JDK B bỏ một flag đã deprecated hoặc collector không tồn tại trên JDK A. Khi đó:

- Ghi rõ yếu tố không tương đương.
- Nêu lý do không thể cố định.
- Định nghĩa treatment là “JDK + supported defaults” thay vì “JDK thuần túy”.
- Tách phép đo cấu hình production-like khỏi phép đo component-level.
- Không ép một runtime vào flags unsupported chỉ để tạo vẻ giống nhau.
- Hạn chế kết luận và nêu confounders còn lại.

Nếu machine class khác nhau, có thể chạy cross-over design: chạy A và B trên cả hai host, randomize order, rồi phân tích JDK effect và host effect riêng. Nếu chỉ có một host cho mỗi JDK, JDK và host bị confounded; kết quả không thể tách hai nguyên nhân một cách đáng tin cậy.

## 15. Quản lý version và cấu hình trong CI/CD

### 15.1 Pin version rõ ràng

Trong CI/CD và container image:

- Pin image digest hoặc package build chính xác.
- Ghi JDK vendor/version/build trong artifact metadata.
- Không dùng mutable tag như `latest` cho benchmark reproducibility.
- Lưu JVM flags trong config/version control.
- Ghi container resources và machine class trong deployment manifest.
- Giữ benchmark script/load profile versioned.

### 15.2 Regression benchmark sau JDK update

Khi nâng JDK:

1. Chạy compatibility/smoke tests.
2. Chạy benchmark baseline trên JDK cũ và candidate trên JDK mới.
3. So sánh throughput, latency distribution, CPU, memory, GC và startup.
4. Kiểm tra warning/deprecated/removed flags.
5. Lưu JFR/GC logs khi có regression.
6. Chạy canary/staging với telemetry production-like.
7. Đặt rollback criteria rõ ràng.

Không nâng JDK chỉ dựa trên một microbenchmark method. Cần cả microbenchmark cho hotspot và service-level load test cho hành vi tổng thể.

### 15.3 Cấu hình runtime phải quan sát được

Expose hoặc log các thông tin hữu ích khi startup:

- JDK version/build và vendor.
- Effective heap size và collector.
- Các flags quan trọng.
- Container CPU/memory limits nếu runtime/app có thể đọc an toàn.
- Application commit/version và config hash.

Không log secrets hoặc toàn bộ environment variables. Cần có cách truy xuất configuration snapshot theo instance để điều tra drift.

## 16. Mẫu báo cáo so sánh JDK/flags/máy

```text
Experiment ID:
Question / hypothesis:
Primary metric / guardrails:
Run date/time (UTC):

Application:
- Git commit:
- Artifact SHA-256:
- Dependency lock hash:
- Application config hash:

JDK / JVM:
- Vendor / distribution:
- Feature release / update / build:
- JVM implementation / architecture:
- Java executable path:
- Command line:
- Effective flags:
- Collector / heap initial / heap max:

Host / OS:
- OS distribution / kernel / libc:
- CPU model / stepping / microcode:
- Physical cores / logical CPUs / SMT:
- NUMA topology / memory:
- Firmware / power policy:
- VM / hypervisor / instance type:

Container:
- Image digest:
- cgroup version:
- CPU quota / period / cpuset:
- CPU throttling counters:
- Memory limit / current / events:
- Sidecars / resource limits:

Workload / measurement:
- Workload config hash:
- Offered / achieved rate:
- Concurrency / duration:
- Warmup criteria:
- Forks / runs / order:
- Load generator version / host:
- Instrumentation settings:

Results:
- Throughput:
- Mean / p50 / p95 / p99:
- Error / timeout / dropped rate:
- CPU time per request:
- Allocation per request:
- GC count / pause / CPU:
- Heap live set / RSS / PSS:
- Startup/readiness time:
- Confidence interval / run variation:

Confounders / non-equivalent settings:
Interpretation:
Limitations:
Reproduction commands / artifact locations:
Rollback criteria:
```

## 17. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Chỉ cần ghi Java 21 là đủ. | Cần vendor, update/build, architecture và runtime image. |
| Cùng command line nghĩa cùng JVM configuration. | Defaults/ergonomics có thể khác theo JDK, CPU, RAM và container. |
| `java -version` xác nhận process production. | Cần kiểm tra executable/PID và `jcmd` trên process thật. |
| Hai vendor cùng major version là tương đương. | Backports, build options, libraries và defaults có thể khác. |
| Patch update không ảnh hưởng performance. | Fixes/backports có thể thay đổi GC, JIT, networking hoặc runtime behavior. |
| `-Xmx` giống nhau nghĩa memory budget giống nhau. | Native memory, stacks, direct buffers, code cache và RSS vẫn khác. |
| Container thấy 8 CPU nên có 8 core capacity. | CPU quota/cpuset có thể giới hạn thời gian CPU thực tế. |
| Tăng MaxRAMPercentage luôn an toàn. | Heap lớn hơn có thể làm native memory headroom giảm và gây container OOM. |
| Flag có tên giống nhau có semantics giống nhau. | Support/default/behavior có thể khác theo JDK/vendor/platform. |
| Bật profiler chỉ để debug, không ảnh hưởng benchmark. | Instrumentation có overhead và cần được cân bằng giữa biến thể. |
| Chạy A trên máy 1 và B trên máy 2 là JDK comparison. | JDK và host bị confounded nếu không có cross-over/control. |
| Chỉ throughput tăng là đủ để chọn cấu hình. | Cần xem p99, errors, CPU, memory, GC và cost guardrails. |
| Một lần chạy đủ kết luận. | Cần nhiều fork/run, randomize order và báo uncertainty. |
| Có thể ép mọi JDK dùng cùng flags dù flag đã bỏ. | Dùng cấu hình được hỗ trợ và ghi rõ non-equivalence. |

## 18. Checklist trước khi công bố kết quả

### JDK và JVM

- [ ] Vendor, distribution, feature release, update/build được ghi đầy đủ?
- [ ] Đúng executable/PID đã được xác minh?
- [ ] Runtime architecture và JVM implementation đã được ghi?
- [ ] Effective flags/defaults và collector thực tế đã được xác minh?
- [ ] Unsupported/deprecated/removed flags đã được phát hiện?

### Máy và container

- [ ] OS/kernel/libc và container image digest giống hoặc đã được ghi?
- [ ] CPU model/topology/SMT/NUMA/power policy đã được kiểm tra?
- [ ] VM/hypervisor/instance class đã được ghi?
- [ ] cgroup CPU quota/cpuset/throttling được thu thập?
- [ ] Memory limit, RSS/native memory và sidecar budget được kiểm tra?

### Benchmark design

- [ ] Artifact/dependency/workload hash giống nhau?
- [ ] Chỉ thay biến mục tiêu hoặc có factorial design cho interaction?
- [ ] Warmup/cold-start protocol giống mục tiêu?
- [ ] A/B order được randomize hoặc alternate?
- [ ] Có nhiều process forks/runs độc lập?
- [ ] Load generator và instrumentation tương đương?

### Kết luận

- [ ] Throughput, latency distribution và error rate được báo?
- [ ] CPU, allocation, GC, heap và RSS được so sánh?
- [ ] Có confidence interval/noise estimate?
- [ ] Confounders và non-equivalent settings được nêu?
- [ ] Có reproduction manifest và rollback criteria?

## 19. Những điểm cần ghi nhớ

- So sánh đúng bắt đầu từ câu hỏi rõ ràng và một biến độc lập được xác định.
- Ghi JDK vendor, feature release, update/build, architecture và runtime image; không chỉ ghi major version.
- `java -version` không đủ để xác nhận process thật; dùng executable path, PID và `jcmd`.
- JVM defaults/ergonomics thay đổi theo JDK, vendor, CPU, RAM và container limits; kiểm tra effective flags.
- `-Xms/-Xmx`, collector, JIT và diagnostic flags cần được ghi cùng behavior thực tế.
- Tổng memory gồm heap và nhiều vùng native; `-Xmx` không phải process/container memory limit.
- OS/kernel, CPU topology, frequency, thermal, NUMA, VM và cgroup quota có thể làm thay đổi kết quả.
- Container-aware ergonomics khác theo JDK/build; xác minh CPU/RAM mà JVM nhìn thấy.
- Muốn đo riêng JDK/flag/máy, giữ các yếu tố còn lại tương đương; nếu có interaction, dùng factorial design.
- Không ép runtime dùng flags unsupported chỉ để tạo cấu hình giống nhau; ghi rõ khác biệt và giới hạn suy luận.
- Dùng cùng artifact, workload, load generator, warmup và instrumentation; randomize run order và lặp nhiều forks.
- Đọc throughput cùng p95/p99, error rate, CPU, allocation, GC, heap, RSS và startup.
- Lưu manifest, raw data, GC log, JFR và command lines để người khác tái lập.

Một kết quả so sánh chỉ đáng tin khi ta biết chính xác binary, JDK, flags, máy, container và workload đã tạo ra nó. Hãy xác minh cấu hình hiệu lực thay vì chỉ đọc file cấu hình, kiểm soát một biến tại một thời điểm hoặc thiết kế factorial khi có tương tác, rồi lặp lại phép đo trên môi trường tương đương. Khi không thể làm các môi trường giống nhau, hãy ghi rõ khác biệt và giới hạn kết luận; điều đó có giá trị hơn một con số benchmark không thể tái lập.

## 20. Tài liệu tham khảo

- [Java Launcher and JVM Options](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html) — tùy chọn launcher, JVM flags và Unified Logging.
- [jcmd documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — kiểm tra version, flags và diagnostics của process đang chạy.
- [HotSpot VM Ergonomics](https://docs.oracle.com/en/java/javase/21/gctuning/ergonomics.html) — cách JVM lựa chọn cấu hình theo môi trường.
- [JEP 343: Packaging Tool](https://openjdk.org/jeps/343) — bối cảnh đóng gói runtime và image trong JDK.
- [OpenJDK JMH](https://github.com/openjdk/jmh) — harness benchmark Java với warmup và fork.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — thu thập runtime events để so sánh JDK/JVM behavior.
