# Phân tích song song và kiểm soát chi phí tài nguyên tổng

Một hệ thống CI cho dự án Java có thể chạy Checkstyle, phân tích nullability, kiểm tra bug patterns trên bytecode và taint analysis bảo mật. Khi codebase có hàng trăm module, cách chạy lần lượt từng công cụ có thể quá chậm. Giải pháp thường được đề xuất là **chạy song song**. Nhưng việc bật tất cả cờ `--parallel` hay tăng số worker tới số CPU lớn nhất không bảo đảm CI nhanh hơn: nhiều tiến trình JVM có thể tranh RAM, bộ nhớ ngoài heap, GC, I/O và cache; một phân tích liên phương thức bị chia sai có thể bỏ qua đường dữ liệu xuyên module; và kết quả không được thu gom đầy đủ sau timeout có thể tạo cảm giác **“0 cảnh báo”** giả.

**Phân tích song song và kiểm soát chi phí tài nguyên tổng** là bài toán thiết kế đồng thời hai thứ:

1. **Tính đúng đắn của phép phân tích**: các đơn vị công việc có được phân chia và hợp nhất mà vẫn giữ ngữ nghĩa của CFG, luồng dữ liệu, hợp đồng thư viện, call graph và trạng thái trừu tượng hay không?
2. **Tổng ngân sách tài nguyên của cả pipeline**: bao nhiêu CPU, RAM, disk, I/O, process, thời gian và khả năng phục vụ chung bị tiêu thụ **cùng một lúc**, chứ không chỉ từng worker riêng lẻ?

Bài học thuộc chương **Tối ưu phân tích** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Phạm vi là phân tích tĩnh mã nguồn và bytecode Java, từ CFG, dataflow, abstract interpretation đến phát hiện bug/security; đồng thời giải thích việc đưa analyzer vào **IDE, Maven/Gradle build và CI** mà không đánh đổi chất lượng hoặc tạo false positive/false negative vì thiếu kết quả.

> **Nguyên tắc:** Chỉ song song hóa các đơn vị **độc lập thật sự** hoặc có cơ chế trao đổi/hội tụ đã được thiết kế; cấp phát tài nguyên theo **giới hạn tổng và đỉnh đồng thời**, không theo cấu hình riêng của từng job.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **song song hóa trên nhiều job/tool**, **module/file/method**, **phân tích rule độc lập** và **worklist CFG hoặc interprocedural fixpoint**.
2. Giải thích **work, span, critical path, overhead và khả năng tăng tốc thực tế** khi tăng số worker.
3. Tính một ngân sách tổng cho **CPU, RAM, heap/non-heap, I/O, disk, process và timeout**, bao gồm phần dự phòng.
4. Nhận diện **oversubscription** khi Gradle, analyzer, CI matrix và hệ điều hành cùng tạo thread/worker.
5. Giữ đúng kết quả khi chạy dataflow song song bằng **join, công bố trạng thái an toàn, đồng bộ hóa và thuật toán hội tụ**; chỉ ra nguy cơ từ widening, cache và thứ tự xử lý.
6. Thiết kế **bounded queue, backpressure, memory admission và cancellation** thay vì khởi tạo vô hạn tiến trình phân tích.
7. Diễn giải đúng `OOMKilled`, timeout, result partial, solver `UNKNOWN` và failed shards; không đánh dấu chúng thành success hoặc `0 findings`.
8. Lập kế hoạch thử nghiệm với số liệu về **latency, throughput, CPU, RSS, GC, coverage, TP/FP và độ ổn định kết quả**.
9. Áp dụng nguyên tắc vào pipeline Java build/CI có nhiều module và nhiều analyzer, vẫn giữ truy vết kết quả theo đúng commit.

## 2. Từ phân tích tuần tự đến phân tích song song

### 2.1. Mô hình tuần tự

Giả sử một pipeline thực hiện:

```text
resolve dependencies
    -> compile Java classes
    -> run bytecode bug patterns
    -> run source maintainability rules
    -> run security taint analysis
    -> merge reports
    -> evaluate quality gate
```

Nếu mọi bước chạy lần lượt, thời gian xấp xỉ tổng các thời gian bước, chưa kể chi phí khởi tạo và đồng bộ:

\[
T_{\mathrm{seq}} \approx \sum_i T_i + T_{\mathrm{setup}}.
\]

Nhưng một số bước có **phụ thuộc thật**: bộ phân tích bytecode cần class files được biên dịch; scanner đọc generated code phải chạy sau generator; quyết định quality gate cần các báo cáo bắt buộc. Chạy song song sai thứ tự có thể làm **thiếu input** chứ không chỉ tạo lỗi build.

### 2.2. Đồ thị phụ thuộc

```mermaid
flowchart TD
    A["Khóa JDK / dependency / commit"] --> B["Generate source"]
    B --> C["Compile main Java"]
    A --> D["Source style check"]
    C --> E["Bytecode bug patterns"]
    C --> F["Nullness / dataflow scan cần binary"]
    C --> G["Deep security scan / extraction"]
    D --> H["Collect + validate results"]
    E --> H
    F --> H
    G --> H
    H --> I["Completeness check"]
    I --> J["Policy gate / publish"]
```

Sơ đồ là **một trường hợp**, không phải thứ tự bắt buộc của mọi analyzer: checker tích hợp `javac` chạy **trong bước compile**, còn source-only analyzer có thể đọc source trước compile. Muốn tối ưu, phải lấy **DAG thật của tool/build** làm cơ sở, không tự tạo cạnh hoặc bỏ cạnh chỉ vì muốn tăng concurrency.

### 2.3. Ba mục tiêu hiệu năng khác nhau

| Mục tiêu | Định nghĩa | Cách cải thiện thường gặp |
| --- | --- | --- |
| **Latency** | Thời gian một PR/build phải chờ kết quả | Song song các task độc lập, giảm critical path |
| **Throughput** | Số lượt quét/PR xử lý được trong một khoảng thời gian | Điều phối công bằng, chia ngân sách hợp lý, caching |
| **Resource efficiency** | Lượng tài nguyên cần để hoàn tất một lượng công việc | Tái sử dụng kết quả, giảm lặp lại, giới hạn JVM/GC/I/O |

Tăng throughput toàn hệ thống **không nhất thiết giảm latency từng job**. Ví dụ dùng tất cả CPU cho một PR có thể khiến PR khác xếp hàng lâu hơn. Một chính sách tốt phải nói rõ đang tối ưu điều nào và có SLA/fairness ra sao.

## 3. Những cấp độ có thể song song hóa

| Cấp độ | Đơn vị chia | Khi nào dễ thực hiện | Rủi ro nếu chia sai |
| --- | --- | --- | --- |
| **Giữa công cụ** | Style, bug patterns, taint, SCA | Các tool đọc cùng artifact bất biến và không ghi đè | Tranh CPU/RAM, ghi chung output, quét trước compile |
| **Giữa module** | `module-a`, `module-b` | Build graph và phụ thuộc rõ | Bỏ mất đường gọi/dataflow xuyên module |
| **Giữa source/class files** | Từng `.java`/`.class` | Các luật cục bộ hoặc có shared context đầy đủ | Không thấy ảnh hưởng liên file, duplicate finding |
| **Giữa rule** | Nhóm rule độc lập trên cùng IR | IR bất biến, rule không chia sẻ mutable state nguy hiểm | Tranh cache, điều kiện race ở shared summary |
| **Giữa method** | Method analysis tasks | Có call graph/summary ổn định hoặc cơ chế iteration | Thiếu ngữ nghĩa caller–callee, đích gọi ảo |
| **Trong CFG** | Worklist nodes/basic blocks | Transfer monotone và join thread-safe | Lost update, thoát trước khi hội tụ |
| **Giữa truy vấn/path solver** | Các path/query độc lập | Có thể tách constraint problems và giới hạn solver | Solver state không thread-safe, path cutoff không được báo |
| **Giữa CI jobs** | Matrix shards/runner khác nhau | Inputs/provenance bất biến, merge có kiểm chứng | Lệch commit/config, sharding thiếu coverage |

**Song song hóa không phải lúc nào cũng ở trong analyzer.** CI có thể chạy hai tool độc lập trên hai runner, trong khi từng tool chỉ dùng một thread. Ngược lại, một analyzer có thể tự có nhiều worker nội bộ; chạy thêm nhiều instance của nó trên cùng runner có thể **nhân số thread** ngoài dự kiến.

### 3.1. Independent scans khác compositional analysis

Với rule naming trên từng file, việc chia file rồi thu gom cảnh báo thường tương đối đơn giản. Với SQL injection, một đường có thể:

```text
HTTP Controller [module web]
    -> Validation Service [module core]
    -> Generated Mapper [module generated]
    -> Repository [module persistence]
    -> Statement.executeQuery(sql)
```

Nếu mỗi shard **chỉ đọc module riêng** và không dùng summary/call graph chung, không shard nào thấy toàn đường source–sink. **Gộp JSON reports sau đó không tự nối lại được luồng dữ liệu bị mất**.

Muốn phân tích compositional, cần summary/contract chính xác, exchange thông tin qua module boundaries hoặc bước phân tích liên phương thức trên toàn đồ thị. Nếu analyzer chỉ hỗ trợ phạm vi toàn project, phải **giữ ngữ cảnh toàn project** ngay cả khi chia việc báo cáo.

### 3.2. Direct target và analysis context

Một scanner có thể chỉ **phát cảnh báo** trong `module web` nhưng vẫn **đọc bytecode** của `module persistence` để phân giải call graph. Khi chia shard, nên xác định:

```text
reporting target: các file/method shard chịu trách nhiệm báo finding
analysis context: tất cả callee, generated classes, summaries cần để hiểu target
```

Một cách tránh duplicate là mỗi shard có reporting target **không chồng lấn**, trong khi có thể chia sẻ **context bất biến**. Nhưng cần kiểm tra tool có thật sự hỗ trợ cơ chế ấy không; nhiều tool phân tích toàn scope rồi lọc kết quả, không hỗ trợ chia internals đơn giản.

## 4. Work, span và giới hạn tăng tốc

Để lý giải vì sao tăng từ 2 lên 16 worker không luôn nhanh gấp 8, cần phân biệt:

- **Work** \(W\): tổng lượng công việc tính theo thời gian trên một bộ xử lý lý tưởng;
- **Span/critical path** \(S\): tổng thời gian của chuỗi phụ thuộc dài nhất không thể chạy chồng;
- **Số bộ xử lý** \(p\): tài nguyên tính toán thực sự dùng được, không chỉ số logical cores trên giấy.

Với mô hình DAG lý tưởng, thời gian có giới hạn dưới:

\[
T_p \ge \max\left(\frac{W}{p},\ S\right).
\]

Đây là **giới hạn dưới**, không phải cam kết bộ lập lịch đạt được. Thực tế còn chi phí tạo task, serialize data, cache misses, GC, queue, đồng bộ và I/O.

### 4.1. Amdahl: phần tuần tự giới hạn tốc độ

Nếu phần tuần tự là \(s\) và phần song song hóa được là \(1-s\), tốc độ tối đa lý tưởng:

\[
\operatorname{Speedup}(p)
\le \frac{1}{s+\frac{1-s}{p}}.
\]

Ví dụ 20% công việc không thể song song (\(s=0.2\)) và dùng 4 worker:

\[
\operatorname{Speedup}(4)\le\frac{1}{0.2+0.8/4}=2.5.
\]

Ngay cả với 100 worker, trần lý thuyết theo mô hình là \(1/0.2=5\), chưa tính overhead. Điều này giải thích vì sao tối ưu bước **compile/extract hoặc merge chung** đôi khi giá trị hơn việc tăng worker của các task còn lại.

### 4.2. Ví dụ critical path

Giả sử:

```text
Compile Java:              6 phút
Style scan:                3 phút  (có thể chạy song song với compile)
Bytecode scan:             7 phút  (sau compile)
Security extraction+scan: 12 phút  (sau compile)
Merge/gate:                2 phút  (sau tất cả)
```

Nếu chạy tất cả tuần tự: khoảng 30 phút. Nếu style chạy cùng compile, bytecode và security chạy chồng sau compile, critical path:

```text
max(Style 3, Compile 6 + max(Bytecode 7, Security 12)) + Merge 2
= max(3, 18) + 2
= 20 phút.
```

**Chưa tính contention**, nên 20 phút chỉ là ước lượng lý tưởng. Nếu security scanner cần 10 GiB và bytecode scanner cần 7 GiB trên runner chỉ có 12 GiB hữu dụng, việc chạy chồng có thể OOM hoặc đẩy dữ liệu vào swap và **chậm hơn 30 phút**.

### 4.3. Parallel efficiency

Nếu \(T_1\) là thời gian tuần tự và \(T_p\) khi dùng \(p\) worker:

\[
\operatorname{Speedup}=\frac{T_1}{T_p},\qquad
\operatorname{Efficiency}=\frac{T_1}{pT_p}.
\]

Ví dụ \(T_1=24\) phút, \(T_4=10\) phút:

\[
\operatorname{Speedup}=2.4,\qquad
\operatorname{Efficiency}=0.6.
\]

Hiệu suất 60% không tự là “xấu”: có thể phù hợp nếu rút ngắn PR đáng giá. Nhưng nếu dùng thêm nhiều CPU/RAM để chỉ nhanh hơn vài phần trăm, có thể giảm worker để tăng **tổng throughput**.

## 5. Ngân sách tài nguyên tổng, không phải ngân sách từng tool

### 5.1. Tập hợp tài nguyên

Một lượt phân tích thường dùng:

| Tài nguyên | Tác nhân tiêu thụ | Triệu chứng vượt ngưỡng |
| --- | --- | --- |
| **CPU** | Parser, solver, CFG/dataflow, JIT, GC | Run queue dài, latency tăng, throughput giảm |
| **RAM / resident memory** | JVM heap, metaspace, class metadata, solver state, native allocations | OOM, swap/thrashing, cgroup `OOMKilled` |
| **Disk I/O** | Đọc source/JAR, write cache, database extraction, reports | Wait I/O, queue depth lớn |
| **Disk capacity / inodes** | Extracted databases, class files, temporary IR, logs | Full disk, lỗi temp/cache |
| **File descriptors / processes** | JVM workers, sockets, mở JAR, child processes | `Too many open files`, spawn failure |
| **Network / remote services** | Download dependencies, remote cache, API advisory/reporting | Throttling, retry storm, timeout |
| **Wall-clock time** | Tổng thời gian tới quality gate | PR timeout, cancelled job |
| **CPU time / quota** | Tổng thời gian CPU được cấp | CFS throttling hoặc job quota exhaustion |

Đừng chỉ đo JVM heap: bộ nhớ process còn có **metaspace, thread stacks, direct buffers, memory-mapped files, native solver allocations**, và đôi khi nhiều JVM con.

### 5.2. Tổng đỉnh RAM phải tính những worker hoạt động chồng nhau

Một cách ước lượng bảo thủ:

\[
M_{\mathrm{peak,estimated}}
\approx M_{\mathrm{fixed}}
 + \sum_{i\in \mathrm{active}} M_i
 + M_{\mathrm{cache}}
 + M_{\mathrm{merge/buffers}}
 + M_{\mathrm{margin}}.
\]

Trong đó:

- `fixed` gồm OS/container overhead, coordinator, IDE/build daemon và dịch vụ nền;
- \(M_i\) là phần bộ nhớ đỉnh **tăng thêm** do worker \(i\);
- cache và merge có thể cùng đạt đỉnh với workers;
- margin dành cho biến động đầu vào, GC, native allocations và sai số ước lượng.

Đây **không phải đẳng thức đo đạc chính xác**. Các thư viện có bộ nhớ chia sẻ hoặc page cache khiến cộng RSS các process có thể đếm trùng; ngược lại `-Xmx` có thể **bỏ sót non-heap**. Để xác định có vượt giới hạn thật, phải theo dõi **cgroup/container memory**, peak RSS, GC và hiện tượng OOM.

### 5.3. Memory limit và CPU quota có thể khác tài nguyên host

Một máy host có 32 vCPU/64 GiB không có nghĩa mỗi job CI có thể dùng 32 vCPU/64 GiB. Container có thể bị giới hạn:

```text
host capacity:      32 vCPU, 64 GiB RAM
CI container limit:  8 vCPU, 12 GiB RAM
```

Lập kế hoạch theo **giới hạn hữu dụng của container/job**, cộng với cơ chế **concurrent jobs** mà runner cho phép. JVM nhận diện container tốt hơn ở nhiều phiên bản hiện đại nhưng vẫn cần đo số thread/GC/JIT và memory thực trong môi trường đang chạy; không lấy `Runtime.availableProcessors()` làm cam kết duy nhất về quota.

## 6. Ví dụ tính ngân sách CPU và RAM cho ba analyzer

Giả sử runner dành cho job có:

- **8 vCPU hiệu dụng** theo quota;
- **12 GiB RAM** theo giới hạn container;
- Dự phòng **2 GiB** cho hệ thống, biến động và headroom;
- Chi phí cố định của compiler/coordinator/cache khoảng **1 GiB**;
- Có thể chạy tối đa bốn scan tasks, mỗi task dùng khoảng **2 CPU threads** và có **đỉnh bổ sung 2,5 GiB RAM** khi chạy một mình.

### 6.1. Giới hạn theo CPU

\[
p_{\mathrm{CPU}}\le
\left\lfloor\frac{8}{2}\right\rfloor=4.
\]

Đây là cận **ước lượng theo nhu cầu CPU**; thực tế mỗi task có thể dùng thêm GC threads hoặc subprocess.

### 6.2. Giới hạn theo RAM

Ngân sách còn dành cho các tasks và buffers:

\[
M_{\mathrm{available}}=12-2-1=9\ \text{GiB}.
\]

Nếu dự kiến thêm 1 GiB cho report merge/cache tăng trưởng:

\[
p_{\mathrm{RAM}}\le
\left\lfloor\frac{9-1}{2.5}\right\rfloor=3.
\]

Vì ba task cần khoảng \(3\times 2.5=7.5\) GiB, cộng 1 GiB buffer bằng 8,5 GiB, vẫn dưới 9 GiB. Bốn task cần 10 GiB chưa kể buffer, vượt ngân sách.

### 6.3. Quyết định ban đầu

\[
p_{\mathrm{initial}}=
\min(p_{\mathrm{CPU}},p_{\mathrm{RAM}},p_{\mathrm{task}})
=\min(4,3,4)=3.
\]

**Đề xuất thử nghiệm ban đầu: 3 task đồng thời**, sau đó đo cgroup peak, CPU throttling, GC và scan latency. Nếu một analyzer có đỉnh **4 GiB** thay vì 2,5 GiB, không dùng con số trung bình: nên áp **trọng số RAM theo loại task**, điều chỉnh số task đồng thời, hoặc chuyển analyzer nặng sang runner riêng.

### 6.4. Tính cả nhiều CI jobs trên một host

Một runner host còn có thể nhận **2 job cùng lúc**, mỗi job tự cho phép 3 scan tasks. Tổng số task thực tế là **6**, chưa kể Gradle workers và subprocess. Nếu mỗi job có cgroup RAM 12 GiB nhưng host chỉ có 16 GiB hữu dụng cho cả hai, host vẫn có thể rơi vào contention.

Do đó:

```text
budget at analyzer level
    + budget at build/job level
    + budget at CI runner/host level
    + limits for shared disk/cache/network
```

**Không cộng quota được hứa cho từng job rồi giả định host có đủ**. Một chính sách concurrency phải áp trên phạm vi tài nguyên **thực sự chia sẻ**.

## 7. Oversubscription: nhiều lớp song song hóa nhân nhau

Giả sử:

```text
CI parallel jobs:           4
Gradle workers per job:     3
Analyzer threads per task:  2

Potential running threads/tasks ≈ 4 × 3 × 2 = 24
```

Trên một host có 8 vCPU hiệu dụng, 24 luồng **CPU-bound** cạnh tranh cùng lúc có thể làm tăng context switching, cache misses, GC pauses và latency. Công thức là **ước lượng cấu trúc song song**; không phải mọi thread chạy CPU liên tục hoặc mỗi Gradle worker chắc chắn sinh một analyzer 2-thread.

### 7.1. Những nơi concurrency xuất hiện

- CI matrix và số jobs mà runner xử lý đồng thời;
- Maven/Gradle parallel module/task execution;
- Java compile workers và compiler daemons;
- Các analyzer có `threads/jobs/workers` nội bộ;
- SMT/path solver subprocesses;
- JVM GC, JIT/compiler threads;
- Upload/report consumers hoặc remote cache requests.

Nếu mỗi tầng đều tự “tối đa hóa CPU”, tổng tải có thể vượt xa budget. Chỉ nên bật nhiều tầng song song sau khi đã biết **một job thực sự tạo bao nhiêu process/thread/RSS đỉnh**.

### 7.2. Một cách điều phối có trách nhiệm

Đặt **một cấp làm scheduler chính**, các cấp còn lại giới hạn rõ. Ví dụ:

```text
CI runner: tối đa 2 scan jobs đồng thời
Mỗi scan job: tối đa 2 analyzer JVMs CPU-bound đồng thời
Analyzer nội bộ: 2 analysis threads/JVM
Tổng CPU-bound analysis threads dự kiến: 2 × 2 × 2 = 8
```

Nhưng **RAM vẫn là điều kiện đồng thời**. Nếu mỗi JVM dùng 3 GiB và host chỉ có 10 GiB hữu dụng, bốn JVM cùng lúc cần khoảng 12 GiB chưa tính overhead → phải giảm concurrency hoặc đổi runner.

### 7.3. Khi thêm thread không tăng tốc

Một số phần mềm có:

- Serial parser/index builder;
- Global graph merge hoặc shared cache lock;
- Tập rules đọc chung IR nhưng mỗi rule mất thời gian quá nhỏ;
- I/O từ cùng ổ đĩa/network khiến throughput đã bão hòa;
- Solver path workload quá lệch, một task rất dài quyết định critical path;
- Memory bandwidth hoặc GC trở thành nút cổ chai.

Khi benchmark, hãy nhìn **CPU utilization thực, runnable threads, memory bandwidth nếu đo được, I/O wait và thời gian các phase**, thay vì suy chỉ từ số luồng cấu hình.

## 8. Kỹ thuật phân chia work units: cân bằng tải và độ lớn task

### 8.1. Task quá nhỏ hoặc quá lớn đều có giá

**Task quá nhỏ:** tạo scheduler overhead, chi phí serialize/IPC, lock contention, số lượng artifacts khổng lồ. **Task quá lớn:** ít song song, một task nặng trở thành straggler, không có cơ hội cân bằng tải.

Ví dụ việc chia theo số file:

```text
Shard A: 100 files, chủ yếu DTO nhỏ -> 40 giây
Shard B: 100 files, code có nhiều paths -> 9 phút
Shard C: 100 files, generated stubs -> 25 giây
```

Ba shard **bằng số file nhưng không bằng chi phí**. Phân tích tĩnh phụ thuộc kích thước method, branch count, alias/heap complexity, call graph và độ khó của solver; số LOC chỉ là tín hiệu sơ bộ.

### 8.2. Work estimate có thể dùng

| Tín hiệu | Giúp dự đoán gì? | Giới hạn |
| --- | --- | --- |
| File/LOC count | Chi phí parse và bài toán nhỏ | Không phản ánh path explosion |
| AST/CFG nodes | Kích thước cấu trúc/luồng điều khiển | Chưa phản ánh call graph/global dependencies |
| Branches/loops | Số đường tiềm năng | Solver và abstraction có thể gộp đường |
| Methods/callees | Chi phí interprocedural | Dynamic dispatch làm tăng đích gọi |
| Heap/alias sites | Phức tạp points-to/dataflow | Heuristic và field sensitivity khác nhau |
| Historicals duration/RSS | Chi phí đã đo thực tế theo module/rule | Cache, input, tool version có thể đổi |
| Solver query count | Độ nặng path-sensitive checks | Một query có thể đắt hơn hàng trăm query khác |

**Dùng số liệu thực để tinh chỉnh**, không biến chi phí lịch sử thành cam kết cố định cho mọi commit.

### 8.3. Dynamic scheduling và work stealing

Thay vì chia cứng 8 shards “đều số file”, có thể tạo nhiều work units rồi dùng **hàng đợi động**: worker nhận task tiếp theo khi xong. Work stealing có thể giảm straggler nếu task độc lập và scheduler hỗ trợ.

**Nhưng** việc work stealing không tự giải quyết ràng buộc semantics: không được chuyển một phần fixpoint đang phụ thuộc trạng thái chung sang worker khác mà không có protocol chia sẻ/trạng thái bất biến.

### 8.4. Khi nào dùng shard tĩnh?

Shard tĩnh phù hợp khi:

- Cache/artifact mapping phải tái hiện được;
- Có boundary thật như module độc lập;
- Mỗi shard có công việc tương đối đồng đều;
- CI providers có giới hạn tạo job;
- Merge và deduplication được thiết kế rõ.

Với workload lệch, có thể dùng **historical-weighted partitions** hoặc tách “heavy modules” riêng, nhưng phải versioning partition policy để hiểu biến động runtime.

## 9. Dataflow song song không giống chạy nhiều regex song song

Một phân tích luồng dữ liệu cổ điển dùng các trạng thái vào/ra của CFG nodes:

\[
\operatorname{IN}[n]
=\bigsqcup_{p\in\operatorname{pred}(n)}\operatorname{OUT}[p],
\]
\[
\operatorname{OUT}[n]=F_n(\operatorname{IN}[n]),
\]

với `join` là phép hợp trạng thái trừu tượng đúng cho thuộc tính đang xét và \(F_n\) là transfer function của node \(n\).

Ví dụ abstract domain nullability:

```text
NON_NULL ⊔ NULL = MAYBE_NULL
NON_NULL ⊔ NON_NULL = NON_NULL
MAYBE_NULL ⊔ x = MAYBE_NULL
```

Một analyzer có thể song song tính transfer ở các nodes sẵn sàng, nhưng phải giữ **mọi update cần thiết và điều kiện hội tụ**.

### 9.1. Lost update là lỗi ngữ nghĩa

Giả sử hai predecessor cập nhật trạng thái của node `J`:

```text
Worker 1 computes OUT[P1] = NON_NULL
Worker 2 computes OUT[P2] = NULL

Correct IN[J] = NON_NULL ⊔ NULL = MAYBE_NULL.
```

Nếu hai worker cùng ghi đè thẳng `IN[J]` mà không join/synchronize, giá trị cuối có thể là `NON_NULL` hoặc `NULL` tùy thứ tự. Trường hợp `NON_NULL` có thể khiến analyzer **bỏ sót NPE** tại `J`. Đây là race làm **sai phân tích**, không chỉ thay đổi thời gian chạy.

### 9.2. Cập nhật trạng thái phải gắn phép join

Trong một mô hình phân tích may-analysis monotone, một cập nhật có thể là:

```text
old = state[J]
candidate = join(old, incoming)
if candidate != old:
    atomically publish candidate
    enqueue successors(J)
```

Pseudocode này bỏ qua cấu trúc lưu trạng thái, kiểm tra duplicate queue và loại domain; thông điệp chính là **atomicity của read–join–publish** và không bỏ mất thông báo cần reprocess.

Nếu CAS được dùng, khi thấy state đã đổi phải **đọc lại và tính join với bản mới**, không dùng candidate cũ để ghi đè.

### 9.3. Tại sao lịch xử lý có thể thay kết quả?

Với một hệ phương trình monotone trên lattice hữu hạn và worklist được triển khai đúng/fair, least fixpoint thường không phụ thuộc thứ tự cập nhật, dù chi phí hội tụ có thể khác. Nhưng trong phân tích thực tế:

- **Widening/narrowing** có thể phụ thuộc thứ tự và vị trí áp dụng;
- Context bounding, path cutoffs và timeout có thể cho kết quả khác;
- Solver heuristics có thể chọn đường khác;
- Cache/model state không thread-safe có thể tạo race;
- Floating point hoặc kết quả không sắp xếp ổn định có thể đổi output bytes;
- Worklist termination phát hiện sai có thể bỏ các updates còn pending.

Vì vậy **“song song hóa đúng” không tự đồng nghĩa “output bytes y hệt mỗi lần”** trong mọi analyzer. Phải kiểm tra **ngữ nghĩa bảo đảm**, các phần nondeterministic hợp lệ và sự ổn định của policy kết quả.

### 9.4. Widening và bảo đảm soundness

Trong abstract interpretation trên lattice không có chiều cao hữu hạn, widening được dùng để bảo đảm hội tụ. Nó có thể thay **độ chính xác** theo lịch áp dụng. Một thiết kế cần chỉ rõ:

1. Những nodes nào áp widening (ví dụ loop headers);
2. Thứ tự hoặc chiến lược xử lý có được ràng buộc không;
3. Bất biến/invariant nào vẫn đúng trên đường chấp nhận;
4. Có cần narrowing/refinement sau khi hội tụ không;
5. Regression tests có kiểm tra **không bỏ lỗi thật** khi thay scheduler không.

**Giảm precision** có thể làm tăng FP; **mất cập nhật hoặc giả định sai** có thể gây FN. Không gộp hai hiện tượng ấy thành “chạy song song nên có đôi chút khác biệt” mà thiếu đánh giá kỹ thuật.

## 10. Liên phương thức: call graph, summaries và strongly connected components

Một chương trình Java có thể có:

```java
static String clean(String input) {
    return input == null ? "" : input.strip();
}

static String map(String input) {
    return clean(input);
}
```

Với nguồn input không tin cậy, `strip()` chỉ loại whitespace, không tự là SQL sanitizer. Nếu một taint analyzer theo nguồn qua `map → clean`, nó cần **summary return phụ thuộc tham số** và call graph đúng.

### 10.1. Summary cho callee

```text
Summary clean:
  on normal return:
      output depends on input
      output is non-null
      taint may propagate from input to return
  exceptional behavior:
      according to actual method semantics
```

Summary ở đây là **mô tả khái niệm của ví dụ**, không phải format tool cụ thể. Nếu các callee được phân tích song song, caller chỉ nên dùng một summary **đủ ổn định theo giao thức engine**, hoặc phải tự được reanalyze khi summary callee tăng/thay đổi.

### 10.2. Phân tích phụ thuộc lẫn nhau

Nếu method `a` gọi `b` và `b` gọi lại `a`, có **recursive SCC** trong call graph. Không thể xếp cả hai vào hai shard hoàn toàn độc lập rồi “merge ở cuối” mà vẫn bảo đảm summary fixpoint đúng.

Một hướng thiết kế:

1. Xây call graph phù hợp và tìm strongly connected components;
2. Phân tích SCC không phụ thuộc song song khi có thể;
3. Trong SCC đệ quy, giải hệ summary tới fixpoint bằng iteration/worklist;
4. Khi summary đổi, đánh thức caller/successor phụ thuộc;
5. Hợp nhất báo cáo sau khi những dependencies bắt buộc đã hội tụ hoặc được đánh dấu incomplete.

Không phải mọi engine đều triển khai như thế. Phải kiểm tra **khả năng compositional/incremental/parallel thật của công cụ**, không suy chỉ vì nó có option nhiều thread.

### 10.3. Shared cache và version keys

Nếu nhiều worker dùng chung summary cache, key không nên chỉ là:

```text
methodName = "normalize"
```

Một key đáng tin có thể cần:

```text
fully qualified method + descriptor
class / library version or artifact digest
analysis domain and context abstraction
rule/model version
relevant configuration
input dependencies or snapshot identity
```

Nếu summary cũ từ phiên bản thư viện khác được tái sử dụng không kiểm chứng, một worker có thể báo dư hoặc bỏ sót lỗi. **Cache invalidation là vấn đề tính đúng đắn**, không chỉ hiệu năng.

## 11. Kế hoạch tăng tốc mà không mất coverage

### 11.1. Tách các công việc thực sự độc lập

Với các rule cục bộ trên Java AST, một kiến trúc có thể:

```text
parse/type resolution of project
     |
     v
immutable shared AST/type index
     |
     +--- worker A: style rules for file subset
     +--- worker B: API misuse rules for file subset
     +--- worker C: dataflow rules using read-only context
     |
     v
stable result collection + policy evaluation
```

Nhưng nếu worker C cần mutable global call graph hoặc cross-file propagation, phần shared model phải được xây đúng và có synchronization. **Read-only IR** giảm race và memory duplication khi chia thread trong **cùng process**, trong khi nhiều JVM tách biệt có thể mỗi JVM giữ một bản index.

### 11.2. Chọn worker threads hay worker processes

| Kiểu | Ưu điểm | Đổi lại |
| --- | --- | --- |
| **Threads chung JVM** | Dễ chia immutable IR/cache, ít fork overhead | Cần thread safety; lỗi/OOM của một worker có thể ảnh hưởng JVM |
| **Processes/JVM riêng** | Cách ly heap, config, timeout và crash tốt hơn | Nhân bản class metadata/IR, IPC và RAM; khó chia cache |
| **CI jobs/containers** | Cách ly tài nguyên, scale trên runners, logs riêng | Startup/network/artifact cost, cần provenance và report merge |

**Không chọn threads chỉ vì tiết kiệm RAM** nếu analyzer hoặc solver không thread-safe. Ngược lại, không spawn nhiều JVM khi một shared IR lớn khiến tổng RAM bùng nổ.

### 11.3. Quy tắc tối ưu đầu tiên: giảm công việc lặp

Trước khi tăng concurrency, kiểm tra:

- Có parse/build index nhiều lần cho cùng revision không?
- Có quét cả test/generated mặc dù rule chỉ áp production không?
- Có phân tích lại toàn bộ library body khi summary đủ chính xác không?
- Có build source/extract database nhiều lần trong các CI jobs không?
- Có thể tái sử dụng cache **đúng phiên bản** không?
- Có step trùng hoặc report được import hai lần không?

**Giảm total work \(W\)** đôi khi tiết kiệm hơn nhiều so với tăng \(p\), đặc biệt khi RAM và I/O đã là nút cổ chai.

## 12. Bounded queue, backpressure và memory admission

Song song hóa một tập task hữu hạn không đồng nghĩa **gửi tất cả công việc vào hàng đợi vô hạn**. Nếu mỗi PR tạo 5.000 đơn vị phân tích và 20 PR chạy cùng lúc, bộ lập lịch có thể giữ hàng trăm nghìn đối tượng task, paths, futures và intermediate artifacts dù chỉ có vài worker thực sự xử lý.

### 12.1. Ba cơ chế nên phân biệt

| Cơ chế | Nó giới hạn điều gì? | Không tự giới hạn điều gì? |
| --- | --- | --- |
| **Worker pool size** | Số thread/task có thể chạy ở tầng đó | RAM đỉnh của từng task, task đang xếp hàng, subprocess |
| **Bounded queue / in-flight limit** | Số task chờ hoặc đã được nộp chưa hoàn tất | Bản thân task nặng có thể vượt memory limit |
| **Memory admission control** | Tổng nhu cầu RAM được ước lượng trước khi cho task bắt đầu | Estimate sai, native memory, page cache, giới hạn host ngoài process |

**Cần cả ba** nếu muốn quản lý tải trong hệ thống có nhiều PR và nhiều analyzer.

### 12.2. Backpressure

Khi hàng đợi đạt ngưỡng, producer cần **chờ, giảm tốc hoặc trả thông báo quá tải** theo policy. Nếu tiếp tục nộp task vô hạn, memory usage tăng ở coordinator dù số worker vẫn cố định.

Ví dụ:

```text
Producer of analysis units
    |
    v
Bounded pending queue (capacity Q)
    |
    v
Scheduler (CPU slots + RAM tokens)
    |
    +--> Java analysis worker 1
    +--> Java analysis worker 2
    +--> Java analysis worker 3
    |
    v
Bounded result stream / durable output
```

**Backpressure cũng cần ở phía kết quả**. Nếu mỗi worker tạo hàng triệu path steps mà consumer/merge stage xử lý chậm, giữ toàn bộ findings trong heap có thể OOM dù hàng đợi input đã được giới hạn. Có thể ghi từng phần ra artifact/stream với manifest và kiểm tra completeness; tránh kết luận từ file còn đang ghi.

### 12.3. RAM tokens có trọng số

Giả sử bộ lập lịch có **8 tokens**, mỗi token tượng trưng khoảng 1 GiB ngân sách bổ sung theo mô hình đã đo.

```text
Style shard:          1 token
Bytecode shard:       2 tokens
Taint analysis shard: 5 tokens
```

Một taint shard 5 tokens có thể chạy cùng bytecode shard 2 và style shard 1 (tổng 8). Hai taint shards 5+5 **không** được chạy cùng lúc trong budget 8. Nếu một task yêu cầu 10 tokens, scheduler phải **từ chối/chuyển sang runner lớn hơn**, không chờ vô hạn điều kiện bất khả thi.

Tokens chỉ là **ước lượng admission**, không phải quota cưỡng bức bộ nhớ. Phải phối hợp với **container/process memory limit** và theo dõi peak thực.

### 12.4. Pseudocode scheduler tổng

```text
while pending work exists or workers are running:
    receive completed results and release reservations
    update observed CPU, memory, I/O and deadlines

    while pending job fits CPU + RAM + queue limits:
        reserve resources for this job
        start a worker on an immutable input snapshot

    if no job can start:
        wait for a completion, budget release, or cancellation

on failure/timeout:
    mark task FAILED/INCOMPLETE
    release reservations after termination is confirmed
    keep diagnostics; never interpret missing results as zero findings
```

**Quan trọng:** Không được **giải phóng reservation** trong khi tiến trình con vẫn sống và còn dùng bộ nhớ. Với cancellation, phải xác nhận process/container đã dừng hoặc bị thu hồi; nếu chỉ hủy một `Future` nhưng subprocess tiếp tục chạy, scheduler có thể overcommit.

## 13. Ví dụ Java 17: giới hạn CPU workers và lượt chạy theo RAM

Đoạn dưới đây minh họa **ý tưởng admission bằng `Semaphore`** cho một tập task nhỏ, hữu hạn. Nó **không gọi scanner thật** và không phải scheduler production hoàn chỉnh. Method `analyze` được thay bằng công việc tính toán giả định.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;

final class BoundedAnalysisDemo {
    record Unit(String name, int ramTokens) {}

    static String analyze(Unit unit) {
        // Placeholder for a short, finite, in-process analysis task.
        return "analyzed: " + unit.name();
    }

    static List<String> run(
            List<Unit> units,
            int maxWorkers,
            int totalRamTokens)
            throws InterruptedException, ExecutionException {

        if (maxWorkers <= 0 || totalRamTokens <= 0) {
            throw new IllegalArgumentException("Positive budgets required");
        }

        for (Unit unit : units) {
            if (unit.ramTokens() <= 0 ||
                    unit.ramTokens() > totalRamTokens) {
                throw new IllegalArgumentException(
                        "Invalid RAM estimate: " + unit.name());
            }
        }

        ExecutorService executor =
                Executors.newFixedThreadPool(maxWorkers);
        Semaphore availableRam = new Semaphore(totalRamTokens);
        try {
            List<Future<String>> futures = new ArrayList<>();

            for (Unit unit : units) {
                Callable<String> task = () -> {
                    availableRam.acquire(unit.ramTokens());
                    try {
                        return analyze(unit);
                    } finally {
                        availableRam.release(unit.ramTokens());
                    }
                };
                futures.add(executor.submit(task));
            }

            List<String> results = new ArrayList<>();
            for (Future<String> future : futures) {
                results.add(future.get());
            }
            return results;
        } finally {
            // If an exception occurs, request termination.
            // Real scanners may need explicit subprocess termination
            // and confirmation before resources can be reused.
            executor.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        List<Unit> units = List.of(
                new Unit("style", 1),
                new Unit("bug-patterns", 2),
                new Unit("taint", 5),
                new Unit("resource", 2));

        run(units, 3, 8).forEach(System.out::println);
    }
}
```

### 13.1. Những điều ví dụ làm được

- Giới hạn **số task thực thi đồng thời** bằng `maxWorkers`;
- Cho các task có **trọng số RAM khác nhau** cạnh tranh cùng ngân sách tokens;
- Kiểm tra task không yêu cầu nhiều tokens hơn toàn bộ budget;
- Dùng `finally` để trả tokens sau khi công việc **trong cùng thread** kết thúc;
- Đọc đầy đủ `Future` để biết task thành công hay ném exception.

### 13.2. Những điều ví dụ chưa làm được

`Executors.newFixedThreadPool` sử dụng **hàng đợi task không có giới hạn dung lượng**. Với danh sách bốn task mẫu thì chấp nhận được, nhưng nếu áp cho hàng triệu methods, nó có thể tiêu thụ nhiều bộ nhớ. Trong production cần:

1. **Bounded task queue hoặc bounded submissions**; làm rõ chính sách khi đầy.
2. Ước lượng RAM dựa trên số liệu đo, tránh dùng một token size cho mọi loại rule khi chênh lớn.
3. **Deadline/timeout** và quản lý interrupted status, gồm việc dừng subprocess nếu analyzer chạy ngoài JVM.
4. Retry có giới hạn và phân biệt **lỗi hạ tầng** với **lỗi từ code**.
5. Hủy task còn lại theo policy nếu một task bắt buộc thất bại, thu gom worker trước khi trả tài nguyên.
6. Report manifest chứa **kết quả cho tất cả units**, không chỉ những futures đã thành công.
7. Phát hiện **head-of-line blocking** khi worker nhẹ chiếm slot chờ RAM của job nặng; có thể cấp tokens ngay tại coordinator trước dispatch.
8. Metrics và tracing để biết task nào đang chạy, chờ, bị hủy hoặc hoàn tất.

**Đặc biệt:** Với external analyzer process, `Future.cancel(true)` hoặc `shutdownNow()` chỉ tạo yêu cầu gián đoạn với thread Java; nó **không bảo đảm mọi child process đã chết**. Phải quản lý process tree/container lifecycle riêng.

### 13.3. Đặt bộ nhớ cấp phát vào nơi nào?

Nếu mỗi worker là JVM riêng, có thể có cấu hình heap như:

```text
Worker A JVM heap maximum: 2 GiB
Worker B JVM heap maximum: 2 GiB
Worker C JVM heap maximum: 3 GiB
```

Tổng `-Xmx` là **7 GiB**, nhưng không phải RSS tổng chắc chắn bằng 7 GiB: heap có thể chưa dùng hết, hoặc metaspace/native/thread stacks khiến RSS vượt tổng heap. Đừng đặt container limit đúng bằng tổng `-Xmx` mà không có margin.

## 14. Timeout, cancellation và kết quả phân tích chưa hoàn tất

### 14.1. Bốn loại kết cục cần lưu

| Kết cục | Có thể chứa findings? | Cách diễn giải |
| --- | --- | --- |
| **COMPLETE** | Có hoặc không | Analyzer đã hoàn tất scope/rule theo hợp đồng |
| **PARTIAL / TIMED_OUT** | Thường có một phần | Chưa biết các task/paths còn lại có lỗi hay không |
| **FAILED** | Có thể không có report | Không có phép kiểm tra hợp lệ cho phần yêu cầu |
| **CANCELLED / SUPERSEDED** | Có thể có một phần | Lượt quét bị dừng, có thể vì PR có commit mới |

**Không được coi PARTIAL là “COMPLETE với ít findings hơn”**. Một rule deep taint có thể trả zero vì solver chưa khám phá tới sink, không phải vì đã chứng minh đường an toàn.

### 14.2. Hard timeout và cooperative cancellation

- **Soft deadline:** yêu cầu worker dừng ở checkpoint, flush diagnostics và đánh dấu chưa hoàn tất.
- **Hard timeout:** buộc kết thúc process/container sau khoảng grace nếu không hợp tác.
- **Worker crash/OOM:** controller nhận tín hiệu bất thường, ghi lại tài nguyên và phần công việc bị mất.

Với Java in-process worker, không nên dùng cách dừng thread không an toàn để “cưỡng chế” ở giữa shared state mutation. Với process worker, OS-level kill có thể bỏ lại **report chưa đóng hoặc cache chưa hoàn chỉnh**; nên ghi output vào vị trí tạm, chỉ **publish atomically sau kiểm tra thành công**.

### 14.3. Đừng dùng cùng một timeout cho mọi shard

Một shard 3 files local style khác hẳn shard liên phương thức có hàng nghìn paths. Có thể đặt:

```text
per-task budget
per-analyzer budget
per-CI-job deadline
per-PR total latency target
release scan hard deadline
```

Các deadline phải có thứ tự hợp lý: tổng job cần đủ thời gian cho merge/report/gate, không chỉ các scanners. Nếu mọi task đồng loạt hết hạn đúng lúc CI job kết thúc, có thể không còn thời gian **xác minh hoặc công bố completeness status**.

### 14.4. Retry không tự an toàn

Retry một task lỗi mạng có thể hợp lý. Retry cùng path solver luôn vượt thời gian nhưng không đổi budget/heuristic có thể chỉ gây thêm chi phí. Nếu CI retry một shard, phải bảo đảm:

- Không trộn hai artifacts thuộc **hai commit/config**;
- Không đếm cùng finding hai lần vì hai attempts;
- Không để một attempt cũ **ghi đè** report của attempt mới;
- Failure reason và số attempts được lưu;
- Retry budget không vượt giới hạn host và quota.

**Idempotence ở report ingestion** là một yêu cầu vận hành, không phải thuộc tính có sẵn của mọi analyzer.

## 15. Hợp nhất kết quả nhiều worker mà vẫn đúng

Một lượt phân tích chia shard cần có một **manifest của công việc bắt buộc**:

```text
scanRunId: R-2026-001
repository: example-repository
analyzedRevision: <exact-commit>
toolVersion: analyzer-x
ruleProfile: profile-v3
requiredShards: [web, core, persistence, generated-context]
completedShards: [web, core, persistence]
failedOrMissingShards: [generated-context]
```

Các giá trị là **dữ liệu giả định**. Nếu `generated-context` là shard bắt buộc nhưng thiếu, không được chỉ gộp findings của ba shard đã xong rồi cho `PASS`.

### 15.1. Điều kiện độ bao phủ

Gọi \(R\) là tập targets bắt buộc, \(S_i\) là tập targets **đã phân tích hợp lệ** ở shard \(i\). Một điều kiện tối thiểu:

\[
R \subseteq \bigcup_{i\in\mathrm{successful}} S_i.
\]

Đây là điều kiện **độ bao phủ về targets**, chưa chứng minh các callee, source–sink paths hay summaries được xử lý đầy đủ. Nếu phân tích interprocedural yêu cầu context chung, còn phải kiểm tra **điều kiện ngữ nghĩa của phân hoạch**.

### 15.2. Result merge không phải semantic join

Phân biệt:

- **Semantic join** trong dataflow: hợp abstract states để tính fixpoint, phải phù hợp lattice.
- **Report merge**: thu gom những findings đã được engine tính xong, chuẩn hóa vị trí, deduplicate theo policy, rồi đưa vào dashboard.

Gộp hai file SARIF không tự hợp hai trạng thái abstract interpretation còn thiếu. Nếu mỗi shard không nhìn thấy nửa đường taint, report merge không thể tạo ra trace mà không có analyzer tổng hợp mới.

### 15.3. Định danh finding và tính ổn định

Khi nhiều workers cùng phân tích một method làm context, cả hai có thể báo giống nhau. Nên lưu:

```text
source tool + rule ID + rule pack
module / reporting target
primary location + method signature
path evidence / source-sink trace if relevant
producer fingerprint and run ID
```

**Không deduplicate theo mỗi `file:line`**: cùng một dòng có thể chứa SQL injection và resource leak khác nhau. Không coi hai findings cùng CWE là trùng. Khi gộp trùng có xác minh, giữ liên kết tới các raw occurrences.

### 15.4. Stable ordering và reproducibility

Khi kết quả được stream về theo thứ tự task hoàn thành, danh sách findings có thể đổi thứ tự giữa các lần chạy dù tập finding giống hệt. Nếu hệ thống dùng thứ tự làm ID, baseline sẽ dao động.

Nên:

1. Lưu **result identity độc lập với completion order**;
2. Sắp xếp kết quả theo key có định nghĩa sau khi merge (ví dụ rule + path + position + fingerprint);
3. Gắn report với **commit, tool/model/profile versions và scan run**;
4. Đánh dấu partial results riêng;
5. So **semantic findings** trước khi so số byte của file report.

**Stable report bytes** có thể cần chuẩn hóa timestamps, IDs và thứ tự; không phải điều kiện duy nhất cho kết quả đúng. Với thuật toán có widening/solver nondeterminism, cần test mức ổn định ngữ nghĩa mà công cụ cam kết.

## 16. CI và Maven/Gradle: tránh nhân song song vô tình

### 16.1. Gradle

Gradle có thể thực hiện tasks song song theo cấu hình, và một số plugin/analyzer có worker pool riêng. Tính đúng của lệnh/cờ và khả năng tương thích phụ thuộc **phiên bản Gradle/plugin**; câu lệnh sau chỉ minh họa một lựa chọn build-level:

```bash
./gradlew --parallel --max-workers=2 check
```

`--max-workers=2` giới hạn worker concurrency mà Gradle quản lý theo cơ chế của nó; **không tự đặt giới hạn tổng** cho mọi JVM con, scanner threads, container jobs hoặc service ở runner. `check` cũng chỉ chạy những tasks được cấu hình và nối vào lifecycle.

Trước khi tăng số workers, cần đo:

- Gradle daemon và workers có dùng bao nhiêu RAM;
- Những analyzer tự spawn subprocess hay thread pool riêng;
- Task dependencies có cho phép chạy song song an toàn không;
- Generated sources và compiled classes đã sẵn sàng khi scanner cần chưa;
- Có nhiều tasks cùng ghi vào **một thư mục report/cache** hay không.

### 16.2. Maven

Một số Maven builds dùng parallel project builds; với một cấu hình thích hợp có thể có lệnh dạng:

```bash
mvn -T 2 verify
```

Nhưng plugin phải hỗ trợ chạy cùng các module song song một cách an toàn; plugin sử dụng global mutable state hoặc shared report path có thể gặp lỗi/race. Ngoài ra, chạy phase `verify` thành công **không chứng minh analyzer đã được cấu hình**.

**Quan trọng:** Không thêm cờ song song vào build production/CI chỉ vì nó hợp lệ về cú pháp. Hãy kiểm tra thread-safety của plugin, đường dẫn output theo module và báo cáo thực tế sau khi nâng cấp.

### 16.3. CI matrix

Nếu chia theo module:

```text
job scan-web:         web module targets
job scan-core:        core module targets
job scan-persistence: persistence module targets
job aggregate:        verify 3 shards; merge; gate
```

Một kiến trúc đúng cần bảo đảm:

1. Cả ba jobs checkout **cùng analyzed commit hoặc snapshot được định nghĩa**;
2. Cùng tool/rule/model/profile versions phù hợp;
3. Các dependency/callee contexts được cấp đầy đủ;
4. Mỗi job xuất **report và scan health** riêng;
5. Job aggregate **thất bại/INCOMPLETE** nếu thiếu required shard;
6. Report upload/gate gắn đúng commit, không gộp với run khác.

Nếu security taint cần global call graph không hỗ trợ phân hoạch, **không nên ép nó chạy per-module shards** chỉ để trông có vẻ song song. Có thể để rule toàn project chạy riêng trên một runner lớn, trong khi các rule cục bộ chạy parallel.

### 16.4. CI cache phải đúng revision và cấu hình

Cache cho:

```text
dependency artifacts
compiler outputs
parsed source index
IR and call graph
method summaries
solver results
```

có **độ nhạy invalidation khác nhau**. Dependency cache bất biến theo digest có thể an toàn, nhưng method summary có thể phụ thuộc rule/model version, classpath, source revision, config và call context.

Một cache key kiểu `"java-analysis-cache"` dùng chung mọi nhánh có nguy cơ **đọc kết quả cũ**. Dùng content hashes/version keys phù hợp, kiểm tra integrity, và không coi cache hit là bằng chứng đủ coverage nếu phần chạy bị skip.

## 17. Đo lường: tối ưu cả thời gian lẫn chất lượng phát hiện

### 17.1. Bộ chỉ số nên có

| Nhóm | Chỉ số | Câu hỏi |
| --- | --- | --- |
| **Latency** | End-to-end CI wall time, critical path, per-phase time | PR chờ bao lâu? |
| **Throughput** | Completed scans/hour, queue wait time | Runner xử lý bao nhiêu PR? |
| **CPU** | CPU utilization, CPU time, throttling, active threads | Có oversubscription? |
| **RAM** | cgroup peak, RSS, JVM heap, GC pause, OOM | Có đủ headroom khi các peaks chồng nhau? |
| **I/O / disk** | Read/write throughput, temp directory size, I/O wait | Disk/cache có trở thành bottleneck? |
| **Coverage** | Targets, methods, unresolved calls, skipped/timeout units | Chỗ nào chưa kiểm tra? |
| **Correctness** | TP/FP/FN regression cases, invariant checks | Parallel mode có bỏ sót hoặc báo dư khác bất thường? |
| **Reproducibility** | Finding sets across reruns, baseline stability | Thứ tự/tình trạng có dao động không? |
| **Reliability** | Crash/OOM/retry rates, incomplete scans | Có đạt yêu cầu CI? |
| **Cost** | Runner-minutes, memory-seconds, cloud spend nếu có | Tăng tốc có đáng chi phí? |

**Đừng đặt mục tiêu duy nhất là số cảnh báo giảm**. Chia sai context hoặc timeout nhiều hơn có thể làm số findings ít đi vì analyzer không thấy lỗi thật.

### 17.2. Throughput và tổng chi phí

Nếu dùng 4 runners để chạy một scan nhanh hơn 2 lần, tổng số **runner-minutes** có thể tăng. Ví dụ minh họa:

```text
1 runner × 20 minutes = 20 runner-minutes
4 runners × 10 minutes = 40 runner-minutes
```

Thời gian chờ một PR giảm 20 xuống 10 phút, nhưng mức sử dụng tài nguyên được tính phí có thể tăng. Nếu nhiều PR cùng xếp hàng, chi phí này còn ảnh hưởng công bằng và capacity.

Không nên dùng runner-minutes làm proxy duy nhất cho năng lượng hoặc chi phí: machines có kích thước/giá khác nhau, cache/network và thời gian chuẩn bị khác nhau.

### 17.3. Đo trên đúng môi trường

Benchmark trên laptop 16-core không đủ dự đoán container bị 4-vCPU quota. Nên dùng:

- Cùng commit và dependencies;
- Cùng JDK, tool/rule/model/profile;
- Cùng target scopes;
- Tương đồng về cache warm/cold;
- Cùng container limits và mức tải nền;
- Nhiều lượt chạy để xem độ dao động;
- Báo cáo số scans complete, failures/timeouts và finding diffs.

Đừng đánh giá speedup bằng cách so một lần chạy **cold-cache** với một lần **warm-cache** rồi quy tất cả cho parallelism.

## 18. Thiết kế một thí nghiệm tuning có kiểm soát

Giả sử muốn chọn số workers cho scanner Java chạy trên một runner có **8 vCPU và 12 GiB RAM**.

### 18.1. Giữ cố định

```text
Commit / source revision: fixed
JDK and compiler flags:   fixed
Analyzer and rule pack:   fixed
Classpath and model pack: fixed
Reporting targets:        fixed
Input cache state:        controlled/documented
Container quotas:         8 vCPU / 12 GiB
```

### 18.2. Thay đúng một biến

Chạy các cấu hình \(p \in \{1,2,3,4,6,8\}\) worker với cùng đầu vào. Nếu analyzer đã có luồng nội bộ, phải ghi rõ `p` đang là **số worker cấp nào**; không dùng giá trị `p=8` để mô tả tám JVM và tám threads/JVM lẫn lộn.

### 18.3. Bảng minh họa số liệu, không phải số đo thật

| Workers | Wall time | Peak memory | Scan health | Nhận xét |
| ---: | ---: | ---: | --- | --- |
| 1 | 22 phút | 4,0 GiB | COMPLETE | Baseline |
| 2 | 13 phút | 6,0 GiB | COMPLETE | Tăng tốc tốt |
| 3 | 10 phút | 8,5 GiB | COMPLETE | Điểm ứng viên |
| 4 | 9,5 phút | 10,9 GiB | COMPLETE | Lợi ích nhỏ, headroom thấp |
| 6 | — | Đụng 12 GiB | OOM/FAILED | Không dùng kết quả như scan sạch |
| 8 | — | Đụng 12 GiB | OOM/FAILED | Không có speedup hợp lệ |

Với bảng giả định, **3 workers** là ứng viên tốt vì giảm latency đáng kể nhưng có thêm headroom. Không có nghĩa luôn chọn 3: nếu security scan cần deadline 9 phút có thể phải dùng runner lớn hơn, cải thiện thuật toán, cache hoặc phân chia việc khác, chứ không ép 6 workers trên container 12 GiB.

### 18.4. So sánh tập findings

Để kiểm tra parallel mode:

```text
Run 1 worker:  [F1, F2, F3, F4]  COMPLETE
Run 3 workers: [F1, F2, F3, F4]  COMPLETE
```

Cùng tập finding trên cùng đầu vào là tín hiệu tốt. Nếu 3 workers chỉ có `[F1,F3]`, cần điều tra:

- Có shard bị timeout/skip không?
- Có lost updates/data races không?
- Có model/cache khác không?
- Có fingerprint/merge nhầm hoặc output bị ghi đè không?
- Analyzer có xấp xỉ khác do widening/scheduling được công bố không?

**Không tự kết luận F2/F4 đã được sửa** khi cùng commit. Mọi khác biệt phải được giải thích trước khi đưa chế độ mới vào quality gate.

## 19. Failure modes đặc trưng của song song hóa

| Lỗi | Hậu quả | Kiểm soát |
| --- | --- | --- |
| **OOM do nhiều JVM cùng đạt đỉnh** | Job fail hoặc trả partial report | Memory budget/weighted admission, headroom, isolation |
| **CPU oversubscription** | Chậm dù tăng workers | Giới hạn ở cả CI, build, analyzer; đo quota/throttling |
| **Unbounded queue** | Coordinator OOM trước khi worker xử lý | Bounded queue, backpressure, streaming |
| **Shared file/report path** | Ghi đè hoặc JSON/SARIF hỏng | Output riêng mỗi shard/attempt, atomic publish |
| **Lost state update** | Dataflow fixpoint sai, gây FN/FP | Atomic join, fair worklist, thread-safe analysis state |
| **Stale library summary** | Kết luận sai trên dependency mới | Versioned cache keys và invalidation |
| **Cross-module cut** | Taint path biến mất | Shared context/compositional summaries hoặc full-project scan |
| **Unbounded retries** | Retry storm, vượt ngân sách | Retry policy có giới hạn, backoff và circuit breaker |
| **Cancel nhưng process con còn chạy** | Vượt memory budget sau retry | Process lifecycle tracking, confirmed termination |
| **Incomplete shards merged as complete** | Quality gate xanh giả | Required shard manifest, completion validation |
| **Nondeterministic finding IDs** | Baseline chập chờn | Stable identities, sorting, occurrence matching |
| **CI dùng sai commit** | Findings liên kết nhầm code | Commit/digest/provenance validation |
| **Log/report quá lớn** | I/O và RAM tăng mạnh | Bounded output/retention, compression phù hợp |
| **Thread-unsafe plugin** | Crash, dữ liệu sai, khó tái hiện | Verify thread-safety hoặc process isolation |

### 19.1. False positive do phân hoạch quá bảo thủ

Giả sử shard A có caller, shard B có callee:

```java
static int safeLength(String raw) {
    String s = java.util.Objects.requireNonNullElse(raw, "x");
    return s.length();
}
```

Nếu shard A thiếu model cho `requireNonNullElse` và coi return `MAYBE_NULL`, nó có thể báo NPE dư. Tăng số shard rồi làm mất library summaries có thể **tăng FP**, ngay cả khi rule không đổi.

### 19.2. False negative do bỏ qua hiệu ứng callee

```java
final class Box {
    String label;
}

interface Updater {
    void update(Box box);
}

static int afterUpdate(Box box, Updater updater) {
    java.util.Objects.requireNonNull(box);
    java.util.Objects.requireNonNull(box.label);
    updater.update(box);
    return box.label.length();
}
```

Một implementation của `update` có thể gán `box.label = null`. Nếu analyzer chạy trong shard thiếu callee và tự giả định `update` không sửa heap, nó có thể không báo NPE thật. **Kết quả ít findings hơn do phân tích bị cắt không phải cải tiến chất lượng.**

## 20. Chiến lược theo mục tiêu và giai đoạn CI

### 20.1. IDE: nhanh nhưng rõ giới hạn

Trong IDE, mục tiêu thường là **phản hồi nhanh** cho file/method đang sửa. Có thể sử dụng:

- Các rule cục bộ nhẹ, nullability checks đủ thông tin;
- Index/cache cục bộ được invalidation đúng;
- Phân tích incremental/demand-driven;
- Background tasks với CPU/memory limit để không làm UI mất phản hồi.

Không được đồng nhất `0 warnings` trong IDE khi chỉ quét file đang mở với kết luận cả repository an toàn. Deep taint liên phương thức có thể được chuyển sang build/CI.

### 20.2. Local build: tránh tranh với developer

Build local có thể đang compile, chạy tests và làm static analysis. Tăng parallelism cần xét dung lượng laptop và phần RAM dùng cho IDE, browser, Docker. Trong môi trường resource-constrained, một cấu hình **ít workers và ít RAM** có thể cho trải nghiệm ổn định hơn cấu hình nhiều worker thường xuyên swap.

### 20.3. PR CI: kết quả kịp thời và đủ bằng chứng

Đề xuất cách phân cấp:

```text
Fast PR checks:
    source style and low-cost correctness
    required scanner health
    selected security checks by risk

Deeper analysis:
    larger interprocedural taint and symbolic paths
    broad artifact/context coverage
    scheduled or release gate as required
```

Nếu một security risk bắt buộc phải được kiểm tra trước merge, không được **đẩy nó ra nightly rồi coi PR pass là đủ**. Hãy cấu hình required deep scan cho những thay đổi/areas liên quan hoặc dùng release blocking policy được tổ chức phê duyệt.

### 20.4. Full/release scan: đúng hơn không đồng nghĩa nhanh hơn

Một full scan có thể cần nhiều bộ nhớ và thời gian để bao phủ call graph toàn chương trình. Có thể đặt trên runner lớn hơn, dùng cache/summary, hoặc chia những rule độc lập chạy song song. Vẫn phải:

1. Khóa đúng commit/artifact;
2. Kiểm tra toàn bộ required targets và models;
3. Lưu run manifest và completion status;
4. Có quality gate phù hợp trước release;
5. Không trộn báo cáo PR head với merge-result hoặc release artifact khác.

## 21. Bài tập tình huống có đáp án

### Bài 1. Tính giới hạn theo RAM

Runner có 12 GiB RAM, dành 3 GiB cho overhead/headroom. Mỗi worker chiếm thêm tối đa 2,5 GiB và merge cần 1 GiB.

**Câu hỏi:** Tối đa bao nhiêu worker đồng thời theo mô hình tính ngân sách này?

**Đáp án:** \(M_{\mathrm{available}}=12-3-1=8\) GiB. Lấy \(\lfloor 8/2.5\rfloor=3\) worker. Đây là ước lượng; cần đo đỉnh thật, vì `-Xmx` và RSS khác nhau, đồng thời xét host/container limits.

### Bài 2. Oversubscription

Một host 8 vCPU chạy 3 CI jobs; mỗi job có 4 Gradle workers, mỗi worker có analyzer 2 CPU threads.

**Câu hỏi:** Tải song song có thể cao tới mức nào? Có chắc nhanh hơn không?

**Đáp án:** Mức đồng thời lý thuyết theo cấu trúc là \(3\times4\times2=24\) CPU-bound analysis threads/task equivalents, chưa kể GC/JIT và các bước khác. Trên 8 vCPU có thể oversubscription; cần hạ concurrency ở một số tầng, đo CPU quota/throttling, RSS và thời gian end-to-end. Không thể suy chắc nhanh hơn chỉ vì nhiều threads.

### Bài 3. Amdahl

20% thời gian scan là bước tuần tự, phần còn lại song song hoàn hảo. Có 4 processors.

**Câu hỏi:** Speedup tối đa lý tưởng là bao nhiêu?

**Đáp án:** \(1/(0.2+0.8/4)=2.5\). Overhead và I/O có thể làm speedup thấp hơn.

### Bài 4. Critical path

Compile 5 phút, sau compile hai scanners độc lập mất 6 và 11 phút, merge 2 phút.

**Câu hỏi:** Nếu hai scanners chạy song song không tranh tài nguyên, tổng thời gian tối thiểu theo chuỗi này?

**Đáp án:** \(5+\max(6,11)+2=18\) phút. Không phải \(5+6+11+2=24\) phút, nhưng thực tế vẫn có thể chậm hơn 18 do contention và startup.

### Bài 5. Shard bằng số file

Ba shards đều có 100 Java files nhưng hoàn tất sau 30 giây, 1 phút và 12 phút.

**Câu hỏi:** Vì sao không cân tải?

**Đáp án:** Số file không đo được CFG/path/alias/solver complexity. Cần dùng runtime lịch sử, AST/CFG nodes, method/callgraph và tách heavy units khi semantics cho phép; dùng dynamic queue có giới hạn để giảm straggler.

### Bài 6. Cross-module SQL injection

HTTP source ở `web`, mapping ở `core`, SQL sink ở `persistence`. Mỗi scanner shard chỉ thấy source của module riêng.

**Câu hỏi:** Gộp ba file SARIF có tự tạo trace source–sink không?

**Đáp án:** Không. Report merge không phải semantic dataflow join. Cần phân tích toàn chương trình hoặc compositional summaries/context exchange có hỗ trợ; không cắt call graph mà không có cơ chế thay thế.

### Bài 7. Lost update trong nullability

Hai predecessors vào node J mang trạng thái `NON_NULL` và `NULL`. Hai worker lần lượt ghi đè trạng thái node J, không dùng join.

**Câu hỏi:** Lỗi nào có thể xảy ra?

**Đáp án:** Giá trị đúng ở J là `MAYBE_NULL`. Ghi đè có thể khiến J giữ `NON_NULL`, tạo FN với NPE. Cần atomic join, re-enqueue successors và thuật toán hội tụ đúng; race này là sai ngữ nghĩa chứ không chỉ sai timing.

### Bài 8. Widening

Một abstract interpreter parallel cho ra tập cảnh báo khác khi đổi scheduler; cả hai lượt scan đều complete.

**Câu hỏi:** Có thể kết luận một scheduler bị race không?

**Đáp án:** Chưa. Widening và context/path bounds có thể làm precision phụ thuộc thứ tự ngay cả khi implementation tuân soundness; cũng có thể có race hoặc cache bug. Cần kiểm tra thuật toán, invariants, regression TP/FP, điều kiện hội tụ và tài liệu độ ổn định của engine.

### Bài 9. Memory token

Scheduler có 8 tokens; taint task dùng 5, bug-pattern task 2, style task 1.

**Câu hỏi:** Có thể chạy cả ba cùng không? Có thể chạy hai taint tasks cùng không?

**Đáp án:** Có thể chạy \(5+2+1=8\) tokens nếu cả ba dự đoán đúng và CPU cho phép. Hai taint tasks cần 10 tokens nên không cùng chạy trong ngân sách 8. Memory tokens là admission estimate, không thay container limit.

### Bài 10. Task lớn hơn budget

Một solver shard ước lượng cần 12 tokens, scheduler chỉ có 8.

**Câu hỏi:** Nên cho task chờ tới khi trống hết queue không?

**Đáp án:** Không; vì 12 lớn hơn tổng 8, chờ mãi sẽ không đạt. Phải phát hiện yêu cầu bất khả thi và **tách task có căn cứ, đổi thuật toán/budget hoặc chuyển runner có RAM lớn hơn**.

### Bài 11. `Future.cancel` và process ngoài

Một Java coordinator hủy `Future` của job gọi external analyzer, nhưng JVM subprocess vẫn chạy.

**Câu hỏi:** Có được giải phóng reservation RAM ngay không?

**Đáp án:** Không khi process con còn tồn tại và dùng RAM. Cần quản lý, hủy và xác nhận process/container đã kết thúc; nếu không, job mới có thể overcommit.

### Bài 12. Partial shards

Run yêu cầu modules A, B, C; A và B xong, C timeout. A/B báo `0 security findings`.

**Câu hỏi:** Có thể cho security gate PASS dựa vào findings đã gộp không?

**Đáp án:** Không nếu C là target bắt buộc. Scan `INCOMPLETE`, không có bằng chứng từ C. Cần chạy lại/điều chỉnh budget hoặc xử lý theo policy chính thức; không gộp như full scan.

### Bài 13. Heap limit

Hai analyzer JVM mỗi cái cấu hình `-Xmx3g`, container giới hạn 6 GiB.

**Câu hỏi:** Có chắc chạy song song an toàn vì tổng heap đúng 6 GiB không?

**Đáp án:** Không. `-Xmx` không bao gồm metaspace, thread stacks, native solver allocations, direct buffers, overhead container, v.v. Cần headroom và quan sát cgroup RSS/peak; có thể phải giảm heap, số processes hoặc dùng runner lớn hơn.

### Bài 14. Cache sai phiên bản

Một summary của method `sanitize` từ library v1 được dùng cho v2 khi dependency vừa thay đổi.

**Câu hỏi:** Hậu quả là gì?

**Đáp án:** Nếu behavior/contract thay đổi, stale summary có thể gây FP hoặc FN. Cache key và invalidation phải xét library artifact/version, method descriptor, model/rule/config và nguồn phụ thuộc liên quan; không dùng tên method làm khóa duy nhất.

### Bài 15. Report trùng thứ tự

Hai lượt chạy cùng commit cho cùng finding set, nhưng thứ tự output khác do workers hoàn thành khác nhau. Dashboard xem thứ tự là ID.

**Câu hỏi:** Cần sửa gì?

**Đáp án:** Dùng stable result identity/fingerprint và sorting sau merge; lưu run ID riêng. Không gắn finding identity vào completion order; so set/semantic evidence thay vì raw list order.

### Bài 16. Benchmark warm vs cold

Chạy 1 worker với cold cache mất 25 phút; 4 workers với warm cache mất 9 phút.

**Câu hỏi:** Có thể khẳng định speedup parallelism là \(25/9\) không?

**Đáp án:** Không. Sự khác biệt còn do cache. Cần benchmark cùng cache condition hoặc phân tách cold/warm experiments, cùng commit/tool/model/scope và lặp nhiều lần.

### Bài 17. Runner-minutes

Một scan dùng 1 runner trong 20 phút hoặc 4 runners trong 10 phút.

**Câu hỏi:** Cách nào tốt hơn?

**Đáp án:** Bốn runners giảm latency từ 20 xuống 10 phút, nhưng tăng mức sử dụng từ 20 lên 40 runner-minutes (nếu runner tương đương). Quyết định tùy SLA, queue wait, chi phí và nhu cầu throughput; không có lựa chọn chung cho mọi nhóm.

### Bài 18. IDE xanh, CI báo taint

IDE chỉ chạy quick AST rules và không có security warnings. Nightly full scan phát hiện SQL injection xuyên nhiều modules.

**Câu hỏi:** Có mâu thuẫn không?

**Đáp án:** Không. Hai lượt quét khác scope, depth và rule/profile. IDE `0 warnings` không chứng minh full-project taint an toàn. Cần quy định thời điểm deep scan bắt buộc trước release/merge theo risk policy.

### Bài 19. OOM và finding biến mất

Tăng workers từ 2 lên 8 trên cùng commit; số findings giảm từ 40 còn 12, log ghi `OOMKilled` cho hai shards.

**Câu hỏi:** Có nên ghi 28 findings đã được sửa?

**Đáp án:** Không. Scan thiếu phần bắt buộc; findings biến mất có thể do missing results. Đánh dấu `INCOMPLETE`, giảm concurrency/đổi budget, chạy lại rồi so cùng scope và phiên bản.

### Bài 20. Chọn concurrency có kiểm chứng

Pilot trên runner 8 vCPU/12 GiB cho 1, 2, 3, 4, 6 workers: 22 phút/4 GiB, 13 phút/6 GiB, 10 phút/8,5 GiB, 9,5 phút/10,9 GiB, rồi OOM ở 6.

**Câu hỏi:** Chọn phương án ban đầu nào và cần kiểm chứng thêm gì?

**Đáp án:** Có thể bắt đầu với 3 workers: tăng tốc rõ, còn headroom hơn 4. Cần kiểm tra nhiều lần, workload khác, cache, GC, cgroup peak, scan health, finding sets và số CI jobs đồng thời trên host. Không dùng 6 workers vì OOM.

## 22. Checklist trước khi bật phân tích song song trong CI

1. **Property:** Từng nhóm rule kiểm tra gì, có cần dataflow liên phương thức hoặc global state không?
2. **DAG:** Có thật sự độc lập về đầu vào, generated source, compile, extraction và report merge không?
3. **Partition:** Reporting targets và analysis contexts được phân biệt; có mất source–sink path xuyên module không?
4. **Correctness:** Shared abstract states, join, worklist, fixpoint và widening có được triển khai/kiểm chứng đúng không?
5. **Thread/process safety:** Plugin, parser, solver và caches có hỗ trợ chạy đồng thời không?
6. **CPU quota:** Số worker toàn bộ CI/build/analyzer có vượt số CPU hữu dụng không?
7. **RAM peak:** Tính heap + non-heap, coordinator, buffers, cache, GC và headroom trong giới hạn thật?
8. **I/O/disk:** Temp files, extraction databases, report artifacts và shared cache có đủ dung lượng/throughput?
9. **Admission:** Có bounded queue, backpressure, memory tokens và policy cho task quá budget?
10. **Cancellation:** Có dừng thật subprocess/container, thu hồi resource và ghi kết quả `CANCELLED`?
11. **Timeout:** Mọi task chưa hoàn tất có được đánh dấu `PARTIAL/UNKNOWN` thay vì 0 findings?
12. **Completeness:** Có required-shard manifest và xác minh toàn bộ mục tiêu bắt buộc?
13. **Report merge:** Có stable IDs, dedup hợp lý và không làm mất evidence/source–sink trace?
14. **Reproducibility:** Commit, JDK, analyzer/rule/model versions và cache keys có được lưu?
15. **Baseline:** So findings trên cùng scope; nhận diện changes vì model/worker scheduling?
16. **Metrics:** Có đo end-to-end latency, throughput, CPU throttling, cgroup memory peak, GC, I/O, OOM?
17. **Regression:** Positive và negative cases kiểm tra FP/FN, interprocedural và exceptional paths?
18. **Gate:** Scan incomplete hoặc failed có chặn/đòi review theo chính sách?
19. **Rollout:** Có pilot nhiều mức concurrency, đo theo workload thực và rollback nếu bất ổn?
20. **Governance:** Có owner cho resource policy, upgrade và quyết định trade-off về precision/completeness?

## 23. Tổng kết

1. **Phân tích song song có nhiều tầng**: giữa tools, modules, files, rules, methods, CFG worklists và CI jobs. Không phải tầng nào cũng độc lập.
2. **Work, span và critical path** giới hạn speedup; tăng workers không loại được phần tuần tự và có thể làm overhead/GC/I/O tăng.
3. **Chi phí tài nguyên là tổng hợp**: CPU, RAM đỉnh, heap/non-heap, cache, disk và subprocess cùng lúc. Giới hạn thật có thể đến từ container hoặc host shared.
4. **Oversubscription** phát sinh khi CI, Gradle/Maven và analyzer đều tự bật parallelism; cần đo tổng process/thread, không chỉ chỉnh một cờ.
5. **Chia module/file** chỉ an toàn cho thuộc tính phù hợp hoặc khi có shared context/compositional summaries; report merge không thể tự tái tạo đường dataflow đã bị cắt.
6. **Worklist song song** phải thực hiện join/synchronization và convergence đúng; lost update có thể trực tiếp tạo false negative. Widening, cutoffs và scheduler cũng có thể thay precision.
7. **Bounded queue và backpressure** bảo vệ coordinator; **weighted memory admission** giảm việc chạy chồng những task quá nặng, nhưng cần limit và monitoring thực.
8. **Timeout, OOM, crash và cancellation** phải là trạng thái incomplete/failure minh bạch, không phải `0 findings` hoặc gate `PASS` giả.
9. **Cache và report merge** cần version/commit binding, stable finding identities, đúng provenance, tránh dùng stale models hoặc missing shards.
10. **Tối ưu có kiểm chứng** đo đồng thời latency, throughput, resource peak, coverage, TP/FP/FN và kết quả giữa các lượt chạy. Chọn mức song song dựa trên dữ liệu thực, không mặc định càng nhiều worker càng tốt.

**Kết luận:** Song song hóa phân tích tĩnh Java thành công không chỉ là rút ngắn thời gian chạy. Nó phải giữ đúng **ngữ nghĩa của luồng điều khiển, luồng dữ liệu và trạng thái trừu tượng**, đồng thời điều phối **tổng ngân sách CPU, RAM, I/O và thời gian** của cả build/CI. Khi chia việc theo phụ thuộc thật, giới hạn concurrency có chủ đích, theo dõi scan completeness và kiểm thử chất lượng findings qua các lần chạy, nhóm có thể tăng tốc đáng kể mà không biến timeout, cache sai hoặc đường dữ liệu bị cắt thành một báo cáo “xanh” thiếu căn cứ.
