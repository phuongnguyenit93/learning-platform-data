# Cấu hình bộ nhớ, CPU và số tác vụ đồng thời theo tải

Hiệu năng của hệ thống kiểm tra chất lượng mã liên tục phụ thuộc vào nhiều thành phần: CI runner, build tool, compiler, test process, scanner, kho artifact và máy chủ phân tích. Nếu cấp quá ít CPU hoặc RAM, build và scanner chậm, garbage collection tăng, test timeout hoặc process bị OOM. Nếu cấp quá nhiều worker và job đồng thời, các tác vụ tranh chấp CPU, bộ nhớ, disk I/O và network, khiến tổng thời gian hoàn tất thậm chí dài hơn.

Vì vậy, không nên chọn cấu hình chỉ dựa trên số core hoặc RAM của máy chủ. Cần đo tải thực tế, hiểu giới hạn container/runner, tách tài nguyên của các process, xác định mức song song phù hợp và điều chỉnh theo mục tiêu throughput, latency, chi phí và độ ổn định.

Trong module **Continuous Inspection Fundamentals**, mục tiêu là để build, test, scanner và quality gate hoàn tất ổn định trong thời gian phù hợp. Cấu hình bộ nhớ, CPU và số tác vụ đồng thời phải phản ánh kích thước repository, số module, độ nặng của test, số pipeline chạy cùng lúc và năng lực của analysis server.

## 1. Nhìn hệ thống kiểm tra như một chuỗi tài nguyên

Một lần kiểm tra chất lượng thường đi qua nhiều thành phần. Mỗi thành phần tiêu thụ tài nguyên theo cách khác nhau:

| Thành phần | Tài nguyên thường tiêu thụ | Dấu hiệu thiếu tài nguyên |
|---|---|---|
| Checkout và dependency download | Network, disk, CPU giải nén | Download chậm, nhiều thời gian chờ |
| Compile/build | CPU, RAM, disk I/O | Compile lâu, GC hoặc swap tăng |
| Unit/integration tests | CPU, heap/native memory, process và service phụ trợ | Test chậm, timeout, OOM hoặc flaky |
| Coverage instrumentation/report | CPU, RAM, disk I/O | Test chậm hơn, report generation kéo dài |
| Static analysis scanner | CPU, heap/native memory, disk | Scanner chậm, GC nhiều, OOM hoặc report không hoàn tất |
| Artifact upload/download | Network, disk | Job chờ truyền file, artifact timeout |
| Analysis server/compute engine | CPU, RAM, database, queue | Task chờ lâu, backlog tăng |
| CI orchestration | Runner slots, process, scheduler | Pipeline xếp hàng trước khi bắt đầu |

Tăng RAM cho scanner không giải quyết được tình trạng pipeline đang chờ runner. Tăng worker Gradle không giúp nếu server phân tích đang có queue dài. Cần xác định nút thắt (bottleneck) trước khi thay đổi cấu hình.

### 1.1. Phân biệt latency, throughput và queue time

- **Latency:** thời gian một pipeline hoặc một lần phân tích hoàn tất.
- **Throughput:** số pipeline/job/analysis hoàn tất trong một đơn vị thời gian.
- **Queue time:** thời gian chờ trước khi runner hoặc server bắt đầu xử lý.
- **Execution time:** thời gian thực thi công việc sau khi đã được cấp tài nguyên.

Ví dụ, PR check mất 18 phút từ lúc push đến lúc có kết quả. Trong đó 7 phút chờ runner, 6 phút build/test, 3 phút scanner và 2 phút chờ server. Tăng CPU runner có thể rút ngắn build nhưng không loại bỏ 7 phút queue và 2 phút chờ server. Nếu không phân tách các khoảng thời gian, nhóm dễ tối ưu sai thành phần.

## 2. Xác định mục tiêu trước khi cấp tài nguyên

Trước khi điều chỉnh CPU/RAM, cần thống nhất mục tiêu vận hành:

- Thời gian PR feedback mục tiêu (ví dụ p50/p95 của thời gian từ push đến kết quả).
- Throughput cần đạt vào giờ cao điểm.
- Số pipeline đồng thời tối đa cần hỗ trợ.
- Tỷ lệ job thất bại do OOM, timeout hoặc runner mất ổn định.
- Mức sử dụng tài nguyên và chi phí runner/server chấp nhận được.
- Thời gian xử lý backlog trên analysis server.

Không nên chỉ dùng thời gian trung bình. Một số ít pipeline rất chậm có thể làm developer phải chờ lâu dù average vẫn đẹp. Theo dõi median (p50), p90/p95 và tỷ lệ timeout để nhìn được tail latency.

### 2.1. Phân loại tải

Có thể chia tải thành các nhóm:

| Nhóm tải | Ví dụ | Đặc điểm cần xem |
|---|---|---|
| Nhẹ | PR nhỏ, ít module, unit test nhanh | Chi phí khởi động và queue có thể lớn hơn thời gian xử lý |
| Trung bình | Một vài module, test suite thông thường | Cân bằng CPU, RAM và số worker |
| Nặng | Monorepo, nhiều module, integration test | RAM đỉnh, disk I/O, service phụ trợ và thời gian chạy |
| Burst | Nhiều PR hoặc merge queue cùng lúc | Runner capacity, concurrency limit và server queue |
| Scheduled/full scan | Phân tích toàn project hoặc nightly build | Có thể dùng worker/runner riêng và lịch chạy khác PR checks |

Một cấu hình tốt cho PR nhỏ chưa chắc phù hợp với full scan. Có thể dùng runner class hoặc resource profile khác nhau cho từng loại tải.

## 3. CPU: số core nhìn thấy và CPU thực sự được cấp

Một runner có thể chạy trên máy chủ 32 core nhưng container chỉ được cấp quota tương đương 2 CPU. Build tool và JVM cần được cấu hình theo tài nguyên thực tế mà process được phép sử dụng, không chỉ theo thông tin phần cứng host.

### 3.1. CPU quota và CPU limit

Trong container, CPU có thể bị giới hạn bằng quota/cgroup hoặc CPU limit của nền tảng orchestration. Process có thể nhìn thấy nhiều processor hơn số CPU quota có thể dùng trong một khoảng thời gian. Khi đó, tăng số worker có thể khiến các thread tranh CPU và bị throttling.

Hãy kiểm tra:

- Số processor JVM nhìn thấy.
- CPU quota/limit thực tế của container.
- CPU throttling time hoặc throttled periods nếu nền tảng cung cấp.
- CPU utilization theo process/job.
- Run queue và thời gian chờ CPU.

Không mặc định `Runtime.availableProcessors()` phản ánh chính xác quota trong mọi runtime/container cũ. Xác minh trên phiên bản JDK và môi trường đang triển khai.

### 3.2. CPU-bound và I/O-bound

Compile, static analysis và một số test có thể tiêu thụ CPU cao. Dependency download, artifact transfer và test chờ database/network có thể bị giới hạn bởi I/O. Tăng worker hữu ích khác nhau tùy loại tải:

- CPU-bound: số worker vượt số CPU hiệu dụng thường làm tăng context switching và tranh chấp.
- I/O-bound: có thể dùng nhiều tác vụ đồng thời hơn số CPU vì một số task thường chờ I/O.
- Memory-bound: thêm worker có thể làm tăng RAM nhanh hơn throughput.
- Disk-bound: nhiều compiler/test cùng ghi file có thể tranh chấp filesystem và storage throughput.

Đo theo từng giai đoạn để xác định tác vụ đang bị giới hạn bởi CPU, I/O hay memory.

## 4. RAM: heap chỉ là một phần của bộ nhớ process

JVM có thể sử dụng nhiều vùng bộ nhớ:

- **Java heap:** object được quản lý bởi garbage collector.
- **Metaspace:** metadata của class và class loader.
- **Code cache:** mã native được JIT compiler tạo.
- **Direct/off-heap buffers:** buffer ngoài heap, thường dùng cho I/O và thư viện.
- **Thread stacks:** mỗi thread có stack riêng.
- **Native memory:** JVM, JNI, compression, crypto, mmap và thư viện native.

Ngoài JVM scanner hoặc Gradle daemon, CI job có thể chạy nhiều process khác: forked test JVM, compiler daemon, database/container phụ trợ và shell. Tổng memory usage của container lớn hơn `-Xmx` của một JVM.

### 4.1. Không đặt heap bằng toàn bộ memory limit

Nếu container có memory limit 8 GiB, không nên đặt `-Xmx8g` cho một JVM rồi giả định process sẽ vừa. JVM còn cần metaspace, code cache, thread stacks, direct buffers và native memory; container còn có thể chạy process khác. Khi tổng memory vượt limit, kernel/container runtime có thể kill process dù heap chưa chạm ngưỡng tối đa.

Hãy dành headroom cho:

- Native memory và thread stacks.
- Gradle daemon và các JVM test fork.
- Scanner process nếu chạy riêng.
- OS/container runtime và agent monitoring.
- Biến động của workload và peak allocation.

Không có tỷ lệ heap cố định phù hợp cho mọi ứng dụng. Hãy dùng peak RSS/container memory, heap occupancy, GC logs và số process đồng thời để chọn giới hạn.

### 4.2. Heap quá nhỏ và heap quá lớn đều có thể gây chậm

Heap quá nhỏ có thể làm GC chạy thường xuyên, tăng pause hoặc gây `OutOfMemoryError`. Heap quá lớn có thể làm GC cần xử lý vùng nhớ lớn, kéo dài một số chu kỳ thu gom và khiến process chiếm tài nguyên mà job khác cần. Mục tiêu là heap đủ cho workload với GC ổn định và có headroom native.

### 4.3. OOM của JVM và OOM của container khác nhau

- `java.lang.OutOfMemoryError: Java heap space`: heap không đủ cho allocation.
- `OutOfMemoryError: Metaspace`: class metadata không đủ hoặc classloader giữ class quá nhiều.
- `unable to create native thread`: không tạo được thread do giới hạn process/native memory hoặc tài nguyên hệ điều hành.
- Container/pod bị OOMKilled: tổng memory của container vượt giới hạn, có thể không có stack trace Java.

Điều tra cần xem cả JVM log, process exit code, container events và peak memory. Tăng `-Xmx` chỉ phù hợp khi heap thực sự là bottleneck và còn headroom container.

## 5. Cấu hình JVM cho scanner và build tool

JVM options nên được cấu hình cho đúng process. Scanner, Gradle daemon và test JVM có thể là các process riêng với giới hạn heap khác nhau.

### 5.1. Heap cho scanner

Một số scanner JVM cho phép đặt heap qua biến môi trường hoặc JVM options theo tài liệu phiên bản cụ thể. Ví dụ dạng option:

```text
-Xms512m -Xmx2g
```

Đây chỉ là ví dụ cú pháp, không phải khuyến nghị mặc định. Giá trị phù hợp phụ thuộc kích thước source, số module, số rule, phiên bản analyzer, scanner implementation và memory limit của runner.

Nếu scanner chạy trong cùng process Gradle hoặc được plugin khởi chạy theo cách riêng, cần xác minh JVM nào nhận option. Đặt `JAVA_TOOL_OPTIONS` có thể ảnh hưởng mọi JVM con và vô tình làm mỗi process nhận cùng heap limit, khiến tổng memory vượt container limit.

### 5.2. Gradle daemon

Gradle daemon dùng JVM riêng. Có thể cấu hình qua `org.gradle.jvmargs` trong `gradle.properties`, ví dụ:

```properties
org.gradle.jvmargs=-Xmx2g -XX:MaxMetaspaceSize=768m -Dfile.encoding=UTF-8
```

Các giá trị chỉ minh họa. Cần điều chỉnh theo số module, plugin, project configuration và memory của runner. Thay đổi heap Gradle không tự thay đổi heap của test JVM forked hoặc scanner process độc lập.

### 5.3. Test JVM forked

Gradle test task có thể chạy test trong một hoặc nhiều forked JVM. Mỗi fork có heap và native memory riêng. Ví dụ:

```groovy
tasks.withType(Test).configureEach {
    maxHeapSize = '1g'
    maxParallelForks = 2
}
```

Nếu có 4 test task chạy đồng thời, mỗi task tạo 2 fork với heap tối đa 1 GiB, tổng heap limit tiềm năng của test process có thể lên tới 8 GiB, chưa kể Gradle daemon, scanner và native memory. Đây là lý do cần tính concurrency ở cấp toàn runner, không chỉ ở từng task.

### 5.4. Kiểm tra process thực tế

Không giả định mọi JVM đều dùng cùng option. Ghi lại process tree, command line (đã loại secret), heap flags, RSS và thread count. Khi cần, dùng công cụ chẩn đoán JVM phù hợp như GC logs, Native Memory Tracking hoặc `jcmd` trong môi trường được phép.

## 6. Điều chỉnh số tác vụ Gradle đồng thời

Gradle có thể thực thi nhiều task song song hoặc nhiều worker action. Số tác vụ đồng thời ảnh hưởng đến throughput và mức sử dụng CPU/RAM.

### 6.1. `org.gradle.workers.max`

`org.gradle.workers.max` giới hạn số worker process/action mà Gradle dùng cho các tác vụ hỗ trợ worker API. Nó không phải một giới hạn tổng quát cho mọi thread hoặc mọi process trong CI.

Ví dụ:

```properties
org.gradle.workers.max=2
```

Đây là cấu hình minh họa cho runner nhỏ. Với runner nhiều CPU/RAM, có thể tăng dần sau khi đo. Không nên đặt giá trị lớn hơn năng lực thực tế mà không kiểm tra memory và CPU throttling.

### 6.2. `--parallel`

Gradle có thể chạy task của các project độc lập song song khi bật `--parallel` hoặc cấu hình tương ứng. Điều này hữu ích trong multi-project build nhưng có thể làm nhiều compiler/test/report task hoạt động cùng lúc.

```bash
./gradlew build --parallel --max-workers=4
```

Lệnh minh họa này giới hạn worker tối đa và cho phép parallel project execution. Hãy xác minh plugin/task có an toàn khi chạy song song và không chia sẻ output mutable ngoài khai báo Gradle.

### 6.3. Không tăng workers chỉ vì CPU còn thấp

CPU utilization thấp có thể do build chờ network, lock, database, filesystem hoặc một task tuần tự. Thêm worker khi bottleneck là I/O có thể hữu ích, nhưng nếu RAM gần giới hạn thì nhiều worker sẽ làm tăng OOM risk. Trước khi tăng, kiểm tra task timeline, CPU, memory và disk/network wait.

### 6.4. Parallel test forks

`maxParallelForks` có thể rút ngắn test suite, nhưng mỗi fork là process JVM riêng. Test có thể tranh database, port, filesystem hoặc dữ liệu dùng chung, dẫn tới flaky tests. Tăng số fork chỉ khi test isolation và tài nguyên phụ trợ đáp ứng được.

## 7. Concurrency ở cấp CI runner

Ngay cả khi một pipeline được cấu hình hợp lý, nhiều pipeline cùng chạy trên runner cũng có thể vượt năng lực tổng.

### 7.1. Tổng concurrency quan trọng hơn concurrency riêng lẻ

Giả sử runner có 8 CPU và 16 GiB RAM. Nếu mỗi job có thể dùng 4 CPU và 6 GiB RAM, chạy 4 job đồng thời có thể đòi hỏi 16 CPU và 24 GiB RAM. Runner sẽ CPU-throttle, swap hoặc OOM tùy cấu hình.

Một ước lượng sơ bộ cho giới hạn số job đồng thời:

\[
N_{safe} \leq \min\left(\frac{CPU_{available}}{CPU_{job}},\frac{RAM_{available}}{RAM_{job}}\right)
\]

Trong đó các giá trị phải là mức sử dụng thực tế/đã dự phòng, không phải chỉ là heap max hoặc CPU request. Công thức là điểm bắt đầu; cần tính overhead hệ thống, biến động peak, I/O và các process không thuộc job.

Ví dụ, nếu dành 6 CPU và 12 GiB cho job workloads, một job peak 2 CPU và 4 GiB thì ước lượng ban đầu là 3 job đồng thời. Nếu job có peak memory biến động lớn, nên bắt đầu thấp hơn và kiểm tra p95/peak trước khi tăng.

### 7.2. Runner slots và queue

Runner concurrency limit điều khiển số job được thực thi cùng lúc. Nếu giới hạn quá thấp, queue time tăng; nếu quá cao, mỗi job chậm hơn do tranh chấp và tỷ lệ lỗi tăng. Cần chọn mức cân bằng theo thời gian hoàn tất end-to-end và chi phí.

### 7.3. Tách runner theo loại tải

Có thể tạo pool riêng:

- Runner nhỏ cho lint hoặc PR rất nhẹ.
- Runner tiêu chuẩn cho build/test thường ngày.
- Runner memory-optimized cho monorepo hoặc scanner nặng.
- Runner dành cho integration test có service phụ trợ.
- Runner riêng cho nightly/full analysis.

Tách pool giúp workload nặng không chiếm toàn bộ slots của PR checks nhỏ. Tuy nhiên, tránh tạo quá nhiều loại runner làm tăng chi phí vận hành và phức tạp cấu hình.

## 8. Concurrency phía analysis server

Scanner local chỉ là một phần của quá trình. Nhiều nền tảng nhận analysis report rồi đưa vào compute engine/server queue để xử lý. Nếu số pipeline submit analysis vượt khả năng server, queue sẽ tăng dù runner hoàn tất nhanh.

Theo dõi:

- Thời gian từ submit đến task start.
- Thời gian compute engine xử lý một task.
- Queue depth và tuổi của task chờ lâu nhất.
- CPU/RAM của server worker.
- Database latency, connection pool và disk I/O.
- Tỷ lệ task fail/retry.

### 8.1. Phân biệt scanner time và server processing time

Một job có thể mất 4 phút để scan và upload, sau đó chờ server 6 phút để tính measures và gate. Nếu chỉ đo tổng thời gian job, nhóm không biết nên tăng runner hay capacity server.

Ghi timestamp của các mốc: scanner start, upload accepted, server task start, task complete và gate published.

### 8.2. Giới hạn số analysis submit đồng thời

Nếu server có capacity hạn chế, có thể giới hạn scanner job hoặc dùng queue/serialization theo project để tránh burst. Không nên giảm concurrency đến mức mọi PR phải chờ tuần tự nếu server còn capacity; hãy điều chỉnh theo queue latency và throughput thực tế.

### 8.3. Không giải quyết server backlog bằng cách tăng heap runner

Nếu scanner upload nhanh nhưng task server chờ lâu, tăng RAM runner gần như không cải thiện thời gian gate. Cần xem compute engine worker, database, server capacity hoặc chính sách scheduling.

## 9. Ví dụ sizing cho một runner Java

Giả sử runner có giới hạn 8 vCPU và 16 GiB RAM. Một job Java trung bình có mức sử dụng đo được:

| Process/nhóm | CPU peak gần đúng | Memory peak gần đúng |
|---|---:|---:|
| Gradle daemon/compile | 2 CPU | 2,5 GiB |
| Hai test JVM | 2 CPU | 3 GiB tổng |
| Scanner process | 1 CPU | 2 GiB |
| Runner agent, OS và tools | 0,5 CPU | 1,5 GiB |
| Tổng peak quan sát | 5,5 CPU | 9 GiB |

Đây là số minh họa, không phải định mức cho mọi Java build. Cần đo peak đồng thời thực tế vì các process có thể không đạt peak cùng lúc. Nếu runner cho phép 2 job cùng lúc, dự kiến có thể cần khoảng 11 CPU và 18 GiB ở trường hợp peak cộng dồn, vượt capacity 8 vCPU/16 GiB. Có thể giảm runner concurrency xuống 1, giảm test forks/Gradle workers, hoặc chuyển scanner/full scan sang pool khác.

### 9.1. Tối ưu theo dữ liệu

Sau khi chạy một workload đại diện:

1. Ghi lại CPU/memory theo process và container.
2. Xác định peak có trùng nhau giữa compile, test và scanner không.
3. Đo thời gian mỗi task và queue time.
4. Thử một thay đổi mỗi lần, ví dụ workers 2 lên 3 hoặc concurrency 1 lên 2.
5. So sánh p50/p95, peak memory, throttling, OOM và tỷ lệ flaky.
6. Giữ cấu hình mới nếu throughput hoặc latency cải thiện mà độ ổn định vẫn đạt.

## 10. Cấu hình container và Kubernetes

Nếu CI runner hoặc analysis service chạy trong container/Kubernetes, cần phân biệt request và limit.

- **CPU request:** lượng CPU dùng để scheduler đặt pod và tính tài nguyên yêu cầu.
- **CPU limit:** mức CPU tối đa container được phép sử dụng theo cơ chế runtime.
- **Memory request:** lượng memory dùng để scheduler đặt pod.
- **Memory limit:** ngưỡng memory; vượt ngưỡng có thể khiến container bị OOMKilled.

Ví dụ manifest minh họa:

```yaml
resources:
  requests:
    cpu: "2"
    memory: "6Gi"
  limits:
    cpu: "4"
    memory: "8Gi"
```

Đây chỉ là ví dụ cấu hình Kubernetes, không phải khuyến nghị mặc định. Nếu JVM heap được đặt gần 8 GiB trong container limit 8 GiB, native memory và process overhead có thể khiến pod bị OOMKilled. Cần đặt heap thấp hơn limit và xác minh bằng container metrics.

### 10.1. CPU throttling

Container có CPU limit thấp có thể bị throttled dù node còn CPU rảnh, tùy quota và scheduler. Theo dõi throttled time/periods để biết job chậm do giới hạn CPU hay do thiếu capacity toàn node.

### 10.2. Memory limit và OOMKilled

Khi container vượt memory limit, kernel có thể kill process. JVM có thể không kịp ghi heap dump hoặc stack trace. Hãy thu thập pod events, container exit reason, peak working set và memory metrics. Heap dump chỉ nên bật khi có đủ disk và bảo vệ dữ liệu nhạy cảm.

### 10.3. Requests/limits ảnh hưởng scheduling

Request quá thấp có thể làm scheduler đặt quá nhiều pod lên một node; request quá cao có thể làm giảm khả năng đặt pod và tăng queue. Limit quá thấp gây throttling/OOM; limit quá cao có thể làm một workload chiếm tài nguyên chung. Cần đặt theo peak và mức overcommit chấp nhận được của cluster.

## 11. Giám sát và đo lường trước khi tối ưu

Một dashboard hiệu năng inspection nên kết hợp thời gian, tài nguyên và chất lượng kết quả.

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Queue time p50/p95 | Job chờ runner hoặc analysis server bao lâu? |
| Build/test/scanner duration | Giai đoạn nào chiếm thời gian lớn nhất? |
| CPU utilization/throttling | Job có thiếu CPU hoặc bị limit không? |
| RSS/container memory peak | Tổng memory thực tế đạt bao nhiêu? |
| JVM heap occupancy | Heap có gần đầy hoặc dao động mạnh không? |
| GC count/pause/time | GC có chiếm tỷ lệ lớn trong thời gian chạy không? |
| Thread/process count | Có tạo quá nhiều worker/fork không? |
| Disk I/O and free space | Compile/report/cache có bị giới hạn bởi disk không? |
| Network throughput/retries | Dependency/artifact/server transfer có chậm không? |
| OOM/timeout/flaky rate | Cấu hình có làm giảm độ ổn định không? |
| Analysis server queue depth | Server có xử lý kịp lượng report submit không? |
| Cost per successful analysis | Mỗi kết quả phân tích hợp lệ tiêu tốn bao nhiêu tài nguyên? |

### 11.1. Theo dõi theo phân vị

Average có thể che giấu một nhóm job rất nặng. Theo dõi p50, p90/p95 và max cho duration, queue và memory. Phân nhóm theo project/module, loại pipeline và kích thước thay đổi để so sánh công bằng.

### 11.2. Correlate theo run ID

Mỗi metric cần gắn với pipeline/run ID, commit SHA, runner type và task ID. Điều này giúp đối chiếu log scanner, Gradle task timeline, container metrics và server processing.

### 11.3. Thu thập dữ liệu mà không lộ thông tin nhạy cảm

Log command line và environment có thể chứa token hoặc credential. Khi bật debug, heap dump hoặc process inspection, cần lọc secret và bảo vệ artifact chẩn đoán theo chính sách lưu trữ.

## 12. Quy trình điều chỉnh CPU, RAM và concurrency

Thực hiện điều chỉnh theo vòng lặp có kiểm soát:

1. **Đặt baseline:** đo một workload đại diện và ghi p50/p95, CPU, memory, queue, GC và failure rate.
2. **Xác định bottleneck:** CPU-bound, memory-bound, I/O-bound, runner queue hay server queue.
3. **Chọn một biến:** heap size, Gradle workers, test forks, runner concurrency hoặc server capacity.
4. **Thử nghiệm có kiểm soát:** chạy cùng nhóm workload và điều kiện tương đương.
5. **So sánh kết quả:** latency, throughput, peak memory, throttling, OOM và chi phí.
6. **Đặt giới hạn an toàn:** giữ headroom và concurrency cap để tránh burst vượt capacity.
7. **Triển khai dần:** áp dụng cho một runner pool/project trước, theo dõi rồi mở rộng.
8. **Ghi cấu hình và lý do:** lưu version, owner, ngày thay đổi và tiêu chí rollback.

Không thay heap, worker count, runner concurrency và server worker cùng lúc. Nếu kết quả thay đổi, sẽ khó xác định biến nào tạo ra cải thiện hoặc hồi quy.

## 13. Các mẫu điều chỉnh theo triệu chứng

| Triệu chứng | Khả năng cần điều tra | Hướng thử nghiệm |
|---|---|---|
| CPU gần 100%, memory còn dư, build CPU-bound | Thiếu CPU hoặc task có thể song song | Tăng CPU quota/runner size hoặc workers từng bước |
| CPU thấp, job chờ network | Dependency/artifact server hoặc egress chậm | Kiểm tra mirror, cache và network latency |
| CPU thấp, disk wait cao | Storage throughput hoặc workspace contention | Dùng disk nhanh hơn, giảm concurrent writes, xem cache |
| Heap gần đầy và GC nhiều | Heap thiếu hoặc object retention | Phân tích GC/log, tăng heap nếu container còn headroom, tìm leak |
| Container OOMKilled nhưng heap chưa đầy | Native memory, forked JVM hoặc process khác | Giảm tổng concurrency/forks, xem RSS và native memory |
| `unable to create native thread` | Quá nhiều thread/process hoặc giới hạn OS | Giảm worker/forks, kiểm tra process/thread limits và memory |
| Một pipeline nhanh nhưng queue dài | Runner slots thiếu hoặc burst | Tăng capacity có kiểm soát hoặc điều chỉnh scheduling |
| Scanner upload nhanh nhưng gate chậm | Analysis server queue/compute engine | Xem server queue, database và worker capacity |
| Thêm worker nhưng tổng throughput giảm | Contention, memory pressure hoặc I/O bottleneck | Giảm concurrency và đo lại |
| Integration test flaky khi tăng forks | Shared state, port, database hoặc resource contention | Cải thiện isolation, giới hạn forks và service capacity |

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Đặt `-Xmx` bằng memory limit | Container OOM do native/process overhead | Dành headroom và đo RSS/heap riêng |
| Tăng workers tối đa | CPU/RAM contention, GC và thời gian tổng tăng | Tăng dần theo bottleneck và capacity |
| Chỉ xem số core của host | Container thực tế có quota thấp hơn | Đo CPU quota/throttling và processor visibility |
| Chỉ tối ưu scanner | Build/test hoặc queue vẫn là bottleneck | Đo toàn bộ pipeline và server task |
| Đặt cùng heap cho mọi JVM con | Tổng memory vượt giới hạn | Cấu hình Gradle, scanner và test JVM riêng |
| Chạy quá nhiều test forks | OOM, database contention và flaky tests | Cân bằng forks với CPU/RAM và isolation |
| Coi `org.gradle.workers.max` là giới hạn mọi process | Bỏ sót scanner/test/container process | Theo dõi process tree và runner concurrency |
| Tăng runner concurrency mà không tính peak | Nhiều job cùng OOM hoặc chậm | Tính tổng CPU/RAM và giữ headroom |
| Dùng average duration duy nhất | Không thấy tail latency và queue burst | Theo dõi p50/p95 và phân nhóm workload |
| Bỏ qua server-side queue | Tăng runner không cải thiện gate latency | Đo scanner submit và server processing riêng |
| Thay nhiều tham số cùng lúc | Không biết nguyên nhân cải thiện/hồi quy | Thử từng biến và ghi kết quả |

## 15. Checklist cấu hình hiệu năng inspection

- [ ] Đã xác định mục tiêu latency, throughput và số pipeline đồng thời.
- [ ] Đã tách queue time, build/test time, scanner time và server processing time.
- [ ] Đã xác minh CPU quota/limit mà runner thực sự nhận.
- [ ] Đã đo CPU utilization, throttling và I/O wait.
- [ ] Đã đo peak RSS/container memory và heap occupancy.
- [ ] Heap có headroom cho metaspace, native memory, stacks và process khác.
- [ ] Gradle daemon, scanner JVM và forked test JVM được cấu hình đúng process.
- [ ] `org.gradle.workers.max`, project parallelism và test forks được điều chỉnh theo tải.
- [ ] Tổng concurrency của runner không vượt capacity dự phòng.
- [ ] Runner pool phù hợp với PR, integration test và full scan.
- [ ] Analysis server queue và compute capacity được theo dõi riêng.
- [ ] Container requests/limits phù hợp với peak và scheduling policy.
- [ ] Có cảnh báo cho OOM, timeout, GC pressure, queue backlog và throttling.
- [ ] Thay đổi được thử nghiệm với workload đại diện và có tiêu chí rollback.
- [ ] Log/heap dump/manifest không làm lộ secret hoặc dữ liệu nhạy cảm.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Latency | Thời gian hoàn tất một lần kiểm tra hoặc pipeline |
| Throughput | Số công việc hoàn tất trong một đơn vị thời gian |
| Queue time | Thời gian chờ trước khi công việc bắt đầu |
| CPU quota/throttling | Giới hạn và tình trạng process bị hạn chế thời gian CPU |
| Heap | Vùng nhớ JVM dùng cho object |
| Metaspace | Vùng native memory lưu metadata class |
| Native memory | Bộ nhớ ngoài Java heap của process |
| RSS | Lượng bộ nhớ resident của process trong RAM |
| GC pause | Khoảng dừng do garbage collection |
| Worker | Đơn vị thực thi task/action song song |
| Forked test JVM | JVM riêng được tạo để chạy test task |
| Concurrency | Số công việc được thực thi đồng thời |
| Backpressure | Cơ chế hạn chế đầu vào khi hệ thống phía sau không xử lý kịp |
| OOMKilled | Process/container bị hệ điều hành kill do vượt giới hạn memory |
| p95 | Giá trị mà 95% quan sát không vượt quá |

Cấu hình CPU, RAM và concurrency cần dựa trên workload đo được. Hãy phân biệt tài nguyên của Gradle, test JVM, scanner, runner và analysis server; đặt heap thấp hơn giới hạn container để dành chỗ cho native memory và process overhead; điều chỉnh worker/fork theo CPU, RAM và loại tải; đồng thời giới hạn tổng số pipeline chạy cùng lúc. Theo dõi p50/p95, queue time, GC, throttling, peak memory và tỷ lệ lỗi để biết thay đổi có thực sự cải thiện throughput và latency hay chỉ chuyển bottleneck sang nơi khác. Một cấu hình tốt là cấu hình hoàn tất phân tích ổn định, cung cấp feedback đúng hạn và sử dụng tài nguyên có kiểm soát.
