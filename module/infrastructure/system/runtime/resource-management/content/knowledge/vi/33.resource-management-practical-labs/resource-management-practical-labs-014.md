# Kiểm thử ứng dụng trong container bị giới hạn CPU và bộ nhớ

Chạy ứng dụng trong container với giới hạn CPU và bộ nhớ giúp kiểm tra hành vi của runtime gần với điều kiện triển khai thực tế. Một ứng dụng chạy tốt trên máy phát triển có thể bị chậm rõ rệt khi CPU quota thấp, bị throttling theo chu kỳ, tăng thời gian GC hoặc bị hệ điều hành kết thúc khi tổng bộ nhớ vượt giới hạn cgroup.

Bài kiểm thử cần kiểm tra cả ứng dụng và giới hạn mà container thực sự nhận được. CPU limit ảnh hưởng đến lượng thời gian xử lý mà tiến trình được phép sử dụng; memory limit giới hạn bộ nhớ được tính cho cgroup. Với JVM, heap chỉ là một phần của tổng bộ nhớ tiến trình. Vì vậy, phải đối chiếu heap, native memory, thread stack, direct buffer, page cache và số liệu cgroup trước khi kết luận ứng dụng có nằm trong ngân sách hay không.

## 1. Mục tiêu kiểm thử

Một bài kiểm thử container nên trả lời được:

- Ứng dụng có nhận diện đúng số CPU khả dụng trong container không?
- CPU quota có gây throttling khi tải tăng không?
- Throughput và latency thay đổi thế nào khi giảm CPU limit?
- Heap và native memory tăng ra sao theo kích thước request và concurrency?
- JVM có bị OOM do heap hay container bị cgroup OOM kill?
- Ứng dụng có giữ đủ headroom cho metaspace, thread stack, direct buffer và thư viện native không?
- Khi giảm tải, CPU, bộ nhớ và hàng đợi có trở về mức nền không?
- Kết quả có thể lặp lại trên cùng image, cấu hình, dữ liệu và workload không?

Mục tiêu là xác định vùng tài nguyên mà ứng dụng có thể phục vụ ổn định, hiểu cách hệ thống suy giảm khi bị giới hạn và phát hiện sớm tình trạng throttling, memory pressure hoặc OOM.

## 2. CPU limit và memory limit hoạt động thế nào

Container chia sẻ kernel của host. CPU và memory limit thường được thực thi bằng Linux control groups (cgroups). Cgroup gắn tiến trình vào một nhóm và áp dụng giới hạn tài nguyên cho nhóm đó.

### 2.1. CPU quota

CPU limit thường được biểu diễn bằng quota trong một chu kỳ thời gian. Ví dụ, quota 50.000 microsecond trong period 100.000 microsecond tương đương 0,5 CPU trung bình trong mỗi chu kỳ:

\[
\text{CPU capacity} = \frac{\text{quota}}{\text{period}}
\]

| Quota | Period | Năng lực CPU trung bình |
|---:|---:|---:|
| 100.000 µs | 100.000 µs | 1 CPU |
| 50.000 µs | 100.000 µs | 0,5 CPU |
| 200.000 µs | 100.000 µs | 2 CPU |

Đây là giới hạn thời gian CPU, không phải cam kết tiến trình luôn được chạy trên một core cố định. Khi nhóm container dùng hết quota trong chu kỳ, các thread có thể bị throttling cho tới chu kỳ tiếp theo. Nếu ứng dụng có nhiều thread chạy CPU-bound cùng lúc, quota có thể bị dùng hết rất nhanh rồi cả nhóm phải chờ.

Cần phân biệt ba khái niệm:

- **CPU quota/limit**: giới hạn tổng thời gian CPU mà cgroup được dùng trong chu kỳ.
- **CPU affinity/cpuset**: giới hạn các CPU mà tiến trình được phép chạy trên đó.
- **CPU request/weight**: mức CPU tương đối khi tranh chấp tài nguyên, tùy runtime và bộ điều phối.

CPU quota thấp có thể làm tăng latency dù CPU usage trung bình nhìn qua không quá cao. Hãy đo thời gian bị throttling và số chu kỳ bị throttling cùng với latency.

### 2.2. Memory limit

Memory limit đặt giới hạn bộ nhớ được tính cho cgroup. Khi mức sử dụng tiến gần giới hạn, kernel có thể thu hồi page cache hoặc yêu cầu cấp phát chờ. Khi không thể thu hồi đủ bộ nhớ, cgroup có thể kích hoạt OOM handling và kết thúc một hoặc nhiều tiến trình trong nhóm.

Với JVM, bộ nhớ container có thể bao gồm:

- Java heap.
- Metaspace và class metadata.
- JIT code cache.
- Thread stack của các thread Java và native.
- Direct ByteBuffer và các native buffer.
- JNI, thư viện native và allocator của hệ điều hành.
- Bộ nhớ memory-mapped file.
- Page cache và một số khoản kernel memory được cgroup tính phí.
- Các tiến trình phụ nếu chúng cùng nằm trong cgroup.

Do đó, cấu hình heap tối đa bằng memory limit là nguy hiểm: JVM có thể chưa dùng hết heap nhưng tổng memory của container đã vượt giới hạn.

### 2.3. Hai kiểu OOM cần phân biệt

| Kiểu lỗi | Dấu hiệu thường gặp | Nơi cần điều tra |
|---|---|---|
| Java heap OutOfMemoryError | Log JVM có java.lang.OutOfMemoryError: Java heap space hoặc lỗi heap tương tự | Heap usage, object retention, GC, heap max |
| Cgroup/container OOM kill | Container bị kill; Kubernetes có thể hiển thị OOMKilled; memory.events tăng oom/oom_kill | Tổng memory cgroup, native memory, memory limit và các process cùng nhóm |

OOMKilled thường đi kèm exit code 137 trong nhiều môi trường vì tiến trình nhận SIGKILL, nhưng exit code 137 riêng lẻ không chứng minh nguyên nhân chắc chắn là memory OOM. Cần kiểm tra trạng thái container, event của orchestrator và bộ đếm cgroup.

Nếu kernel kill tiến trình, JVM có thể không kịp ghi heap dump hoặc chạy shutdown hook. Không thể dựa vào cleanup trong ứng dụng để xử lý một cgroup OOM kill.

## 3. Kiểm tra giới hạn mà container thực sự nhận

Trước khi chạy workload, ghi lại giới hạn cấu hình và giá trị cgroup đang áp dụng. Không giả định cấu hình trong file triển khai luôn phản ánh đúng runtime sau khi scheduler, container runtime hoặc parent cgroup áp dụng thêm giới hạn.

### 3.1. Xác định cgroup version

Có thể xem cgroup membership và mount:

~~~bash
cat /proc/self/cgroup
grep cgroup /proc/mounts
~~~

Cgroup v2 thường có mount thống nhất tại /sys/fs/cgroup. Cgroup v1 có các hierarchy riêng cho CPU, memory và controller khác; đường dẫn mount phụ thuộc cấu hình host và container runtime.

### 3.2. Đọc các chỉ số cgroup v2

Các file phổ biến trong cgroup v2:

| File | Ý nghĩa |
|---|---|
| cpu.max | Quota và period; max nghĩa là không đặt quota tại cgroup này |
| cpu.stat | CPU usage, số period và thời gian bị throttling |
| cpuset.cpus.effective | Tập CPU hiệu lực nếu cpuset controller được bật |
| memory.max | Giới hạn memory; max nghĩa là không đặt giới hạn tại cgroup này |
| memory.current | Memory hiện đang được tính cho cgroup |
| memory.peak | Mức memory cao nhất nếu kernel hỗ trợ file này |
| memory.events | Bộ đếm sự kiện memory pressure và OOM |
| memory.stat | Phân rã một số loại memory đang được tính |
| memory.swap.max | Giới hạn swap riêng nếu controller được bật |
| memory.swap.current | Swap đang được dùng nếu controller được bật |

Đọc nhanh trong container cgroup v2:

~~~bash
for file in cpu.max cpu.stat cpuset.cpus.effective \
            memory.max memory.current memory.peak \
            memory.events memory.stat memory.swap.max \
            memory.swap.current; do
  path="/sys/fs/cgroup/$file"
  if [ -r "$path" ]; then
    echo "=== $file ==="
    cat "$path"
  fi
done
~~~

Một số file không tồn tại trên kernel hoặc cấu hình cgroup nhất định. Đường dẫn trong container cũng có thể khác nếu cgroup namespace hoặc mount layout được tùy chỉnh. Nếu /sys/fs/cgroup không hiển thị controller cần tìm, hãy đối chiếu /proc/self/cgroup với mount tương ứng thay vì kết luận không có giới hạn.

Ví dụ cpu.max:

~~~text
50000 100000
~~~

Giá trị này tương ứng 0,5 CPU quota. Nếu là:

~~~text
max 100000
~~~

thì cgroup hiện tại không có quota CPU được đặt trực tiếp; parent cgroup vẫn có thể áp dụng giới hạn.

cpu.stat trên cgroup v2 thường có các trường như usage_usec, user_usec, system_usec, nr_periods, nr_throttled và throttled_usec. So sánh các bộ đếm trước và sau bài test để biết thời gian CPU thực dùng và mức throttling tăng thêm.

### 3.3. Cgroup v1

Với cgroup v1, các file phổ biến có thể gồm:

- cpu.cfs_quota_us và cpu.cfs_period_us: quota và period.
- cpu.stat: số period và số period bị throttling; tùy kernel có trường thời gian throttling.
- cpuacct.usage: CPU time đã sử dụng tính bằng nanosecond.
- memory.limit_in_bytes: memory limit.
- memory.usage_in_bytes: memory usage hiện tại.
- memory.max_usage_in_bytes: mức sử dụng cao nhất nếu được hỗ trợ.
- memory.failcnt: số lần cấp phát chạm giới hạn theo semantics của controller.

Đường dẫn thường nằm dưới các mount như /sys/fs/cgroup/cpu,cpuacct và /sys/fs/cgroup/memory, nhưng không cố định. Hãy xác định mount thực tế trước khi đọc.

## 4. Tạo container với giới hạn CPU và memory

Bắt đầu với một image và workload cố định. Chỉ thay đổi giới hạn tài nguyên giữa các lần chạy để biết yếu tố nào gây ra khác biệt.

### 4.1. Docker

Ví dụ chạy container với nửa CPU và memory limit 768 MiB:

~~~bash
docker run --rm \
  --name runtime-limit-test \
  --cpus="0.5" \
  --memory="768m" \
  --memory-swap="768m" \
  -e JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=55" \
  my-app:tested
~~~

Trong Docker, --cpus đặt quota CPU tương ứng. --memory đặt memory limit. --memory-swap là tổng giới hạn memory cộng swap; khi đặt bằng --memory, container không có thêm ngân sách swap theo cấu hình này. Hành vi swap còn phụ thuộc kernel và cấu hình host.

Nếu muốn kiểm tra affinity riêng, có thể dùng --cpuset-cpus, nhưng hãy ghi nhận nó như một biến cấu hình khác với CPU quota. Không thay cả quota và cpuset trong cùng một phép thử nếu mục tiêu là cô lập nguyên nhân.

Có thể quan sát container từ host:

~~~bash
docker stats runtime-limit-test
docker inspect runtime-limit-test
~~~

docker stats hữu ích để quan sát nhanh nhưng không thay thế việc đọc cgroup counters và metric chi tiết. Số CPU hiển thị có thể được chuẩn hóa theo số core hoặc quota tùy công cụ và runtime.

### 4.2. Kubernetes

Trong Kubernetes, requests và limits có vai trò khác nhau. Request là lượng tài nguyên dùng để scheduler đặt Pod và tính mức ưu tiên tương đối; limit là giới hạn áp dụng khi container chạy.

Ví dụ Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: runtime-limit-test
spec:
  replicas: 1
  selector:
    matchLabels:
      app: runtime-limit-test
  template:
    metadata:
      labels:
        app: runtime-limit-test
    spec:
      containers:
        - name: app
          image: my-app:tested
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=55"
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "768Mi"
~~~

Trong ví dụ này, container được scheduler tính với request 500m CPU và 512Mi memory; runtime limit là 1 CPU và 768Mi memory. CPU limit có thể làm container bị throttling khi vượt quota. Vượt memory limit có thể dẫn tới OOM kill.

Kiểm tra cấu hình và trạng thái:

~~~bash
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o wide
kubectl top pod <pod-name> --containers
kubectl get pod <pod-name> -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'
~~~

kubectl top thường lấy số liệu theo chu kỳ từ metrics pipeline và phù hợp để quan sát tổng quan. Để điều tra throttling, memory events hoặc đỉnh ngắn, cần thêm cgroup/cAdvisor metrics hoặc số liệu từ node.

Không dùng một Pod đang phục vụ production để cố tình tạo memory pressure hoặc OOM trong bài thực hành. Tạo namespace hoặc môi trường kiểm thử riêng với quota, giới hạn số replica và dữ liệu có thể khôi phục.

## 5. Cấu hình JVM phù hợp với container

### 5.1. Heap phải để lại headroom cho native memory

Heap max đặt giới hạn heap tối đa. MaxRAMPercentage đặt tỷ lệ heap tối đa theo lượng RAM mà JVM nhận diện được. Ví dụ:

~~~bash
java \
  -XX:MaxRAMPercentage=55 \
  -XX:InitialRAMPercentage=30 \
  -XX:NativeMemoryTracking=summary \
  -Xlog:os+container=info \
  -jar app.jar
~~~

Các tùy chọn trên minh họa cho HotSpot JDK hiện đại, chẳng hạn JDK 17. Khả năng và mặc định của cờ JVM phụ thuộc vendor và phiên bản JDK; cần xác nhận bằng java -XX:+PrintFlagsFinal -version và log startup. Nếu JVM không nhận diện container memory, phần trăm RAM có thể được tính theo giới hạn khác dự kiến.

Không đặt MaxRAMPercentage ở 100%. Hãy dành headroom cho metaspace, code cache, thread stack, direct buffer, native library, allocator và các khoản memory khác được cgroup tính. Tỷ lệ thích hợp phụ thuộc ứng dụng, số thread, framework, thư viện native và kích thước tải.

ActiveProcessorCount có thể dùng để cố định số CPU mà JVM sử dụng cho việc sizing một số pool và runtime subsystem khi cần kiểm thử một giả thuyết cụ thể. Ví dụ ActiveProcessorCount=1. Hãy ghi rõ cờ này trong kết quả vì nó thay đổi cách JVM tính số processor khả dụng; không dùng nó để che giấu việc JVM phát hiện sai CPU quota.

### 5.2. Heap không phải tổng memory của JVM

Có thể lập ngân sách gần đúng như sau:

| Thành phần | Nguồn tiêu thụ |
|---|---|
| Heap | Object Java, collection, buffer nằm trên heap |
| Metaspace | Class metadata và class loader |
| Code cache | Mã máy do JIT biên dịch |
| Thread stack | Stack của mỗi thread |
| Direct memory | Direct ByteBuffer và một số buffer I/O |
| JNI/native | Thư viện native, allocator và cấu trúc dữ liệu native |
| Mapped files | File được map vào address space |
| Page cache/kernel | Phần memory được cgroup tính cho cache và kernel |

Đây là mô hình để lập ngân sách, không phải phép cộng chính xác từ mọi chỉ số JVM. Một số vùng có thể được commit hoặc resident khác nhau; cgroup accounting và RSS cũng có semantics riêng.

Nếu container limit là 768 MiB và heap tối đa được đặt 55%, heap max danh nghĩa khoảng 422 MiB. Phần còn lại khoảng 346 MiB phải đủ cho tất cả vùng memory khác và headroom. Không nên xem 346 MiB là phần chắc chắn còn trống; hãy đo peak thực tế và các đỉnh khi workload chạy.

### 5.3. Đọc thông tin JVM

Có thể kiểm tra các flag và heap:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
jcmd <pid> GC.heap_info
~~~

Nếu bật Native Memory Tracking lúc khởi động:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT có overhead và không ghi nhận mọi vùng memory do thư viện native bên ngoài JVM quản lý. Dùng nó để phân tích xu hướng và nhóm cấp phát, rồi đối chiếu với cgroup memory, RSS và số liệu hệ điều hành.

Đối với JDK hiện đại, -Xlog:os+container=trace có thể cung cấp thông tin chẩn đoán quá trình JVM nhận diện cgroup. Log chi tiết chỉ nên bật khi cần điều tra vì lượng log có thể lớn.

## 6. Thiết kế ma trận kiểm thử

Không nên thay đổi CPU, memory, heap và workload cùng lúc ngay từ lần chạy đầu. Bắt đầu bằng baseline rồi thay một biến mỗi lần.

Ví dụ ma trận:

| Lần chạy | CPU limit | Memory limit | Heap policy | Mục tiêu |
|---|---:|---:|---|---|
| A | 2 CPU | 1.5 GiB | Cấu hình cơ sở | Baseline |
| B | 1 CPU | 1.5 GiB | Giữ nguyên | Đo tác động CPU quota |
| C | 0,5 CPU | 1.5 GiB | Giữ nguyên | Tìm điểm tăng throttling/latency |
| D | 2 CPU | 1 GiB | Giữ nguyên | Đo tác động memory limit |
| E | 2 CPU | 768 MiB | Giữ nguyên | Xác định memory headroom |
| F | 1 CPU | 768 MiB | Cấu hình heap đã điều chỉnh | Xác minh cấu hình kết hợp |

Các con số chỉ là ví dụ. Chọn giới hạn dựa trên request/limit của môi trường triển khai và ngân sách của ứng dụng. Khi so sánh CPU, giữ memory limit và workload không đổi. Khi so sánh memory, giữ CPU quota và workload không đổi.

Với mỗi cấu hình, chạy ít nhất các giai đoạn:

1. **Baseline/idle**: ghi nhận memory nền và số thread sau khi ứng dụng khởi động.
2. **Warm-up**: làm nóng JIT, cache và connection pool theo kịch bản đã chọn.
3. **Ramp-up**: tăng tải có kiểm soát.
4. **Steady state**: giữ tải đủ lâu để quan sát CPU throttling, GC và memory trend.
5. **Peak/burst**: mô phỏng đỉnh tải nếu mục tiêu yêu cầu.
6. **Cool-down**: giảm tải và quan sát tài nguyên có trở về mức nền không.

Ghi lại image digest, JDK vendor/version, JVM flags, container runtime, kernel, cgroup version, CPU/memory request-limit, dataset, workload version và thời gian chạy. Nếu những yếu tố này thay đổi, kết quả giữa các lần chạy có thể không so sánh trực tiếp được.

## 7. Chọn workload để làm lộ giới hạn

Dùng workload có các lớp request đã được xác định từ hành vi thực tế. Trong bài kiểm thử container, cần có ít nhất một số loại tải có thể giải thích:

| Loại tải | Mục đích | Dấu hiệu cần quan sát |
|---|---|---|
| CPU-bound | Kiểm tra quota và throttling | CPU usage, throttled periods/time, throughput, latency |
| Allocation-heavy | Kiểm tra heap allocation và GC | Allocation rate, GC frequency/pause, heap after GC |
| Memory-resident | Kiểm tra working set và memory limit | memory.current, RSS, heap, native memory |
| Thread/blocking | Kiểm tra stack và thread pool | Thread count, stack memory, blocked/waiting |
| I/O/network | Kiểm tra direct buffer và socket | Direct memory, active socket, network bytes |
| Mixed workload | Mô phỏng tải thực kết hợp | Resource saturation và request latency theo lớp |

Không cần chạy mọi loại tải trong cùng một kịch bản. Tách các bài test cô lập để hiểu nguyên nhân, sau đó chạy mixed workload để xác nhận tương tác giữa các tài nguyên.

Bộ sinh tải nên chạy ở container hoặc máy riêng có đủ headroom. Nếu generator bị giới hạn CPU hoặc network, tốc độ request phát ra có thể thấp hơn cấu hình và làm kết quả của ứng dụng đích sai lệch.

## 8. Theo dõi CPU throttling

### 8.1. Thu thập trước và sau mỗi lần chạy

Trên cgroup v2, ghi lại cpu.stat trước và sau workload. Ví dụ:

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

So sánh chênh lệch:

- usage_usec: thời gian CPU đã dùng.
- nr_periods: số chu kỳ quota đã diễn ra.
- nr_throttled: số chu kỳ có throttling.
- throttled_usec: thời gian bị throttling được kernel ghi nhận.

Tỷ lệ chu kỳ bị throttling có thể ước tính:

\[
\text{Throttled period ratio} =
\frac{\Delta nr\_throttled}{\Delta nr\_periods}
\]

Đây là tỷ lệ chu kỳ có throttling, không phải tỷ lệ CPU capacity bị mất. Dùng thêm chênh lệch throttled_usec, CPU usage, latency và throughput để hiểu tác động. Không diễn giải throttled_usec như một phép đo trực tiếp thời gian request chờ.

Trong Prometheus/cAdvisor, có thể quan sát các metric tương tự như container_cpu_cfs_periods_total, container_cpu_cfs_throttled_periods_total và container_cpu_cfs_throttled_seconds_total nếu phiên bản runtime/exporter cung cấp chúng. Tên metric và semantics có thể khác giữa cgroup v1/v2 và phiên bản exporter.

### 8.2. Dấu hiệu CPU quota quá thấp

- Latency p95/p99 tăng rõ khi tải đạt một mức nhất định.
- Throughput không tăng dù số request đến tăng.
- nr_throttled và throttled_usec tăng nhanh.
- Runnable thread hoặc hàng đợi tăng.
- GC và các tác vụ nền mất nhiều thời gian hơn do tranh chấp CPU.
- CPU usage có thể xuất hiện dạng trần theo quota, trong khi workload vẫn có backlog.

CPU-bound request thường làm throttling dễ thấy. Với workload I/O-bound, quota có thể chưa phải giới hạn chính. Hãy phân tích theo request class và đo CPU time thực tế thay vì chỉ nhìn tổng CPU.

### 8.3. Phân biệt throttling với CPU contention trên host

CPU contention có thể xảy ra khi nhiều container cùng tranh chấp CPU vật lý. CPU quota là giới hạn của cgroup; contention là việc CPU khả dụng bị chia sẻ giữa các workload. Hai hiện tượng có thể cùng tồn tại.

Nếu cgroup chưa dùng hết quota nhưng latency tăng, kiểm tra CPU pressure của node, scheduler, run queue và các workload lân cận. Không kết luận mọi latency tăng dưới CPU limit đều do quota throttling.

## 9. Theo dõi memory pressure và OOM

### 9.1. Ghi nhận memory cgroup

Trên cgroup v2, lấy các giá trị trước và sau test:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

Các trường trong memory.events thường gồm:

- low: sự kiện liên quan tới ngưỡng low.
- high: số lần chạm ngưỡng high và bị reclaim/throttle theo cơ chế memory.high.
- max: số lần chạm memory.max.
- oom: số lần cgroup đi vào trạng thái OOM.
- oom_kill: số tiến trình bị OOM killer kết thúc.
- oom_group: sự kiện OOM group kill nếu cơ chế này được dùng.

Các trường thực tế phụ thuộc kernel và cấu hình. So sánh delta của counters để biết sự kiện có phát sinh trong lần chạy hiện tại hay đã tồn tại từ trước.

memory.current là tổng memory đang được tính cho cgroup. memory.stat giúp phân biệt một số nhóm như anonymous memory và file cache. Không đồng nhất memory.current, RSS và Java heap used; chúng đo các phạm vi khác nhau.

### 9.2. Xác định heap hay native memory tăng

Nếu heap used tăng liên tục và heap after GC không giảm, điều tra object retention, cache không giới hạn hoặc leak. Nếu heap ổn định nhưng memory.current hoặc RSS tăng, kiểm tra direct buffer, thread stack, metaspace, native library, mapped file và page cache.

Một vài dấu hiệu:

| Quan sát | Hướng điều tra |
|---|---|
| Heap used tăng, after-GC cũng tăng | Object retention, cache, collection không giới hạn |
| Heap ổn định, RSS tăng | Native memory, direct buffer, thread stack, mmap |
| Thread count tăng cùng memory | Thread leak hoặc pool không giới hạn |
| memory.events có oom_kill tăng | Cgroup OOM kill |
| JVM log có heap OOME nhưng cgroup còn headroom | Heap max, heap pressure hoặc allocation pattern |
| memory.current cao do file cache | I/O và page cache; xem reclaim và memory.stat |

### 9.3. Kiểm tra trạng thái container sau OOM

Với Kubernetes:

~~~bash
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'
kubectl get events --sort-by=.lastTimestamp
~~~

Với Docker:

~~~bash
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}}' runtime-limit-test
docker logs runtime-limit-test
~~~

Log có thể không chứa nguyên nhân nếu tiến trình bị SIGKILL trước khi flush. Hãy đối chiếu container state, kernel/node log và cgroup counters. Nếu container tự restart, thu thập trạng thái của lần terminated trước khi bộ điều phối thay thế thông tin đó.

## 10. Thiết lập ngân sách bộ nhớ cho JVM

Một cách thực tế là xác định ngân sách tổng trước, rồi phân bổ heap tối đa và các vùng còn lại.

Ví dụ minh họa với memory limit 768 MiB:

| Thành phần | Ngân sách minh họa |
|---|---:|
| Java heap tối đa | 420 MiB |
| Metaspace và code cache | 70 MiB |
| Thread stack | 80 MiB |
| Direct/native buffer và JNI | 90 MiB |
| Runtime/allocator/mapped file và headroom | 108 MiB |
| Tổng | 768 MiB |

Các giá trị chỉ dùng để minh họa cách lập ngân sách. Không dùng bảng này như cấu hình mặc định cho mọi ứng dụng. Thread stack phụ thuộc số thread và Xss; direct memory phụ thuộc I/O; metaspace phụ thuộc class loading; page cache và kernel memory phụ thuộc workload và kernel.

Để xác minh, chạy workload với đúng memory limit rồi so sánh:

- Heap used, committed, max và after-GC.
- Metaspace và code cache.
- Thread count và cấu hình stack.
- Direct buffer pool.
- NMT summary nếu được bật.
- RSS và cgroup memory.current.
- Memory events và OOM counters.

Nếu cần giảm heap để dành headroom, thay đổi MaxRAMPercentage hoặc heap max có chủ đích rồi chạy lại cùng workload. Đừng đồng thời thay heap, thread pool và request mix nếu muốn biết biến nào cải thiện kết quả.

## 11. Đo hiệu năng và tiêu chí đạt

Mỗi lần chạy nên ghi nhận các nhóm số liệu:

| Nhóm | Chỉ số |
|---|---|
| Tải vào | Arrival rate, request mix, concurrency, request/response bytes |
| Kết quả | Completed throughput, error rate, timeout, dropped iteration |
| Latency | p50, p95, p99 theo request class |
| CPU | Usage, throttled periods, throttled time, CPU time theo lớp |
| Memory | Heap, RSS, cgroup memory current/peak, memory events |
| GC | Allocation rate, collection count, pause duration, after-GC heap |
| Thread | Live/peak thread, blocked/waiting, queue length |
| Pool | Active/idle/pending, acquire latency, timeout |
| Container | Restart count, OOMKilled, exit reason, limit thực tế |

Một lần chạy chỉ được xem là đạt nếu đồng thời thỏa các điều kiện đã định trước, chẳng hạn:

- Throughput đạt mục tiêu và không có dropped request ngoài ngưỡng.
- Latency p95/p99 nằm trong SLO của từng lớp request.
- CPU throttling nằm trong ngưỡng chấp nhận được.
- Memory peak có headroom đủ và không tăng liên tục qua thời gian soak.
- Không có OOM kill hoặc restart ngoài dự kiến.
- GC pause và allocation rate không gây suy giảm phục vụ.
- Thread pool và connection pool không có hàng đợi tăng không kiểm soát.
- Sau cool-down, tài nguyên trở về vùng nền hợp lý.

Không đặt ngưỡng chung cho mọi dịch vụ. SLO, request mix, thời gian phục vụ và ngân sách của deployment mới là cơ sở xác định ngưỡng.

## 12. Kịch bản thực hành

Thực hiện bài test trong môi trường cô lập với image và dữ liệu có thể tái tạo.

### Bài A: CPU quota

1. Chạy baseline với 2 CPU và workload CPU-bound cố định.
2. Giảm xuống 1 CPU, sau đó 0,5 CPU; giữ memory limit không đổi.
3. Ghi cpu.stat, throughput và latency p50/p95/p99.
4. So sánh delta nr_throttled, throttled_usec và số request đang chờ.
5. Xác định điểm mà throughput ngừng tăng hoặc latency vượt SLO.

Câu hỏi: CPU quota giảm có làm throttling tăng theo tải không? Có bao nhiêu request class bị ảnh hưởng nhiều nhất? GC hoặc tác vụ nền có bị chậm theo không?

### Bài B: Memory limit

1. Chạy workload allocation-heavy với memory limit đủ rộng.
2. Ghi heap, RSS, memory.current và memory.events.
3. Giảm memory limit theo từng mức, giữ CPU và request mix không đổi.
4. Quan sát heap after-GC, direct memory, thread count và memory peak.
5. Dừng bài test nếu container bắt đầu có OOM event hoặc ứng dụng vượt ngưỡng an toàn đã đặt.

Câu hỏi: Heap có phải nguồn memory lớn nhất không? Có bao nhiêu headroom cho native memory? Cgroup OOM xuất hiện trước hay sau Java heap OOME?

### Bài C: CPU và memory cùng bị giới hạn

1. Chọn một cấu hình CPU và memory đã thử riêng.
2. Chạy mixed workload với request mix đại diện.
3. Theo dõi CPU throttling, GC, heap, RSS, pool và latency đồng thời.
4. Kiểm tra tương tác: CPU quota thấp có làm GC kéo dài trong khi memory gần limit không?
5. Chạy cool-down để xác minh hàng đợi và memory trend.

Câu hỏi: Khi hai giới hạn cùng tác động, bottleneck nào xuất hiện trước? Có hiệu ứng khuếch đại giữa CPU throttling, GC và memory pressure không?

### Bài D: Khả năng phục hồi

1. Giữ tải ở mức nominal.
2. Tăng burst ngắn trong thời gian kiểm thử.
3. Trở về tải nominal rồi giảm về idle.
4. Quan sát thời gian hàng đợi drain, thread/pool trở về bình thường và memory sau GC.
5. Lặp lại để kiểm tra tính ổn định.

Câu hỏi: Ứng dụng có phục hồi sau burst không? Có thread, connection hoặc cache entry tăng dần sau mỗi vòng không?

## 13. Những lỗi dễ gặp khi kiểm thử container

- **Đặt heap max bằng memory limit:** không để headroom cho native memory và các vùng ngoài heap.
- **Chỉ nhìn CPU usage:** bỏ qua throttled periods và thời gian throttling.
- **Nhầm CPU request với CPU limit:** request ảnh hưởng scheduling; limit mới đặt trần CPU runtime trong cấu hình thông thường.
- **Nhầm cpuset với quota:** affinity và quota có tác động khác nhau.
- **Chỉ nhìn heap used:** không thấy direct buffer, thread stack, JNI hoặc page cache.
- **Coi exit code 137 luôn là OOM:** cần xác nhận trạng thái container và cgroup counters.
- **Không kiểm tra cgroup version:** đọc sai đường dẫn hoặc semantics của counters.
- **Bỏ qua parent cgroup:** giới hạn hiệu lực có thể chặt hơn giá trị nhìn thấy ở container.
- **Dùng kubectl top làm bằng chứng duy nhất:** sampling có thể bỏ qua đỉnh ngắn và không giải thích throttling.
- **Để generator bị giới hạn:** tải phát ra thấp hơn cấu hình, kết quả sai lệch.
- **Thay nhiều biến cùng lúc:** không xác định được nguyên nhân thay đổi.
- **Thử OOM trên môi trường thật:** có thể làm gián đoạn workload khác hoặc mất dữ liệu kiểm thử.

## 14. Quy trình kiểm thử có thể lặp lại

1. Ghi lại image digest, JDK, kernel, container runtime và cgroup version.
2. Xác nhận CPU/memory request-limit hiệu lực từ runtime và cgroup.
3. Ghi JVM flags, heap policy, thread policy và cấu hình pool.
4. Chuẩn bị workload và dataset cố định; đặt generator ở máy riêng.
5. Chạy baseline và ghi metric nền.
6. Thay đổi CPU limit riêng, đo throttling và latency.
7. Thay đổi memory limit riêng, đo heap, native memory và OOM events.
8. Chạy mixed workload để xác minh tương tác giữa các giới hạn.
9. Chạy cool-down/recovery và kiểm tra tài nguyên trở về nền.
10. Lưu cấu hình, lệnh chạy, metric, log và kết quả theo từng lần thử.

Báo cáo mỗi lần chạy nên nêu rõ giới hạn cấu hình và giới hạn cgroup thực tế, JVM flags, workload, achieved throughput, latency theo lớp, CPU throttling, memory peak, GC, pool và trạng thái container. Khi có OOM hoặc throttling, ghi cả bằng chứng và thời điểm xảy ra để liên hệ với request mix.

Kiểm thử trong container bị giới hạn CPU và bộ nhớ giúp biến ngân sách runtime thành điều kiện có thể đo và tái lập. Khi đọc đồng thời số liệu cgroup, JVM và workload, có thể xác định rõ ứng dụng đang thiếu CPU, thiếu headroom bộ nhớ, bị GC kéo dài hay bị OOM kill, từ đó điều chỉnh cấu hình và giới hạn tải dựa trên bằng chứng.

