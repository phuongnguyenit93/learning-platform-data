# CPU throttling và ảnh hưởng tới GC, JIT, thời gian phản hồi

Một JVM chạy trong container chia sẻ CPU của node với các container và process khác. Trên Linux, cgroup có thể giới hạn tổng thời gian CPU mà container được phép sử dụng trong mỗi chu kỳ. Khi container dùng hết quota trước khi chu kỳ kết thúc, các threads runnable có thể bị kernel throttle và phải chờ đến chu kỳ tiếp theo mới được chạy tiếp.

CPU throttling ảnh hưởng trực tiếp tới thời gian thực thi của application threads và cả các hoạt động nội bộ của JVM. GC workers có thể cần nhiều thời gian wall-clock hơn để hoàn thành một pause; concurrent GC có thể không theo kịp allocation; JIT compiler có thể biên dịch chậm hơn; thread cần đến safepoint có thể bị trì hoãn; request queues tăng và p95/p99 latency xấu đi. Một container có thể chỉ sử dụng trung bình ít CPU trong một phút nhưng vẫn bị throttle nhiều trong các khoảng ngắn do quota đã cạn trong từng period.

Bài học thuộc chương **JVM trong container** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; bài này tập trung vào CPU throttling và cách nó tác động tới GC, JIT và thời gian phản hồi.

Sau bài học, bạn có thể:

- Phân biệt CPU quota/period, CPU weight và cpuset.
- Tính dung lượng CPU trung bình được cấp từ cgroup quota.
- Giải thích vì sao CPU usage trung bình thấp vẫn có thể đi kèm throttling.
- Hiểu Kubernetes CPU requests và limits trong quan hệ với cgroup.
- Kiểm tra cgroup v1/v2 CPU statistics và các metric throttling.
- Xác nhận JVM nhận diện CPU container như thế nào.
- Giải thích ảnh hưởng của throttling lên GC pauses, concurrent GC, JIT và safepoints.
- Đọc các dấu hiệu latency/throughput trong lúc CPU quota bị tiêu hết.
- Kết hợp GC logs, JFR, thread dumps, cgroup metrics và application metrics.
- Thiết kế thử nghiệm để phân biệt CPU throttling với các nguyên nhân latency khác.

## 1. CPU trong container được giới hạn như thế nào?

Container không nhất thiết có CPU vật lý riêng. Trên Linux, cgroup CPU controller điều phối thời gian CPU của các tasks thuộc một nhóm. Một container có thể bị giới hạn theo ba cơ chế khác nhau:

| Cơ chế | Mục đích | Hành vi |
|---|---|---|
| CPU quota và period | Đặt giới hạn cứng tổng CPU time trong một chu kỳ. | Khi dùng hết quota, tasks có thể bị throttle đến period kế tiếp. |
| CPU weight/shares | Chia tỷ lệ CPU tương đối khi nhiều nhóm cạnh tranh. | Nhóm có weight cao được ưu tiên tỷ lệ lớn hơn khi có contention; không phải giới hạn cứng theo số CPU. |
| CPU affinity/cpuset | Giới hạn tập CPU mà tasks được phép chạy trên. | Tasks chỉ chạy trên các CPU nằm trong tập được phép. |

Các cơ chế này có thể cùng tồn tại. Ví dụ container có cpuset cho phép chạy trên bốn CPU, nhưng quota chỉ tương đương 1.5 CPU trung bình. Khi đó tập CPU được phép rộng hơn mức CPU time mà quota cho phép sử dụng liên tục.

### 1.1. CPU quota và period

Quota là tổng thời gian CPU mà cgroup được phép tiêu thụ trong một period. Ví dụ:

- Period: 100 ms.
- Quota: 50 ms CPU time.
- CPU capacity trung bình: 50 / 100 = 0.5 CPU.

Nếu hai threads chạy song song trên hai CPU, chúng có thể tiêu thụ 50 ms CPU time chỉ trong khoảng 25 ms wall-clock. Khi quota đã hết, các tasks trong cgroup có thể bị throttle dù còn khoảng 75 ms trước khi period kế tiếp bắt đầu.

Công thức khái niệm:

~~~text
CPU capacity trung bình = quota / period
Số CPU tương đương = quota_us / period_us
~~~

Ví dụ:

| Quota | Period | Capacity trung bình |
|---:|---:|---:|
| 100,000 µs | 100,000 µs | 1 CPU |
| 50,000 µs | 100,000 µs | 0.5 CPU |
| 150,000 µs | 100,000 µs | 1.5 CPU |
| 200,000 µs | 100,000 µs | 2 CPU |

Đây là giới hạn CPU time trung bình theo chu kỳ. Nó không bảo đảm container luôn có thể sử dụng đúng số CPU đó tại mọi thời điểm; node contention, cpuset, CPU shares/weight và scheduling cũng ảnh hưởng khả năng thực thi.

### 1.2. CPU weight/shares không phải quota

CPU weight (cgroup v2) hoặc CPU shares (cgroup v1) quyết định tỷ lệ tương đối khi các cgroups cạnh tranh CPU. Nếu node còn nhiều CPU rảnh, một cgroup có weight thấp vẫn có thể chạy nhiều hơn mức tỷ lệ tương đối của nó. Khi có contention, weight ảnh hưởng cách chia CPU giữa các nhóm.

Không diễn giải CPU request hoặc CPU shares như một giới hạn cứng. Quota là cơ chế thường dùng để thực thi CPU limit cứng trong container runtimes trên Linux.

### 1.3. Cpuset và CPU affinity

Cpuset xác định những logical CPUs mà process có thể chạy trên. Nó có thể giới hạn container vào một tập CPU cụ thể, ví dụ CPU 2–3. Cpuset khác quota:

- Cpuset giới hạn vị trí chạy.
- Quota giới hạn tổng CPU time.
- Weight điều chỉnh tỷ lệ cạnh tranh.

Một container có thể có cpuset hai CPU và quota 1 CPU; hoặc cpuset tám CPU và quota 2 CPU. Cần xem cả ba cơ chế để hiểu CPU capacity thực tế.

## 2. CFS bandwidth control và hiện tượng throttling

Trên Linux, CPU quota phổ biến được thực thi bởi CFS bandwidth control. Cgroup nhận một lượng runtime trong mỗi period. Khi runtime quota đã cạn, scheduler throttle các tasks thuộc cgroup cho tới khi quota được cấp lại ở period tiếp theo.

### 2.1. Một chu kỳ quota

~~~mermaid
sequenceDiagram
    participant K as Kernel scheduler
    participant C as Container tasks
    K->>C: Cấp quota đầu period
    C->>C: Threads chạy song song, tiêu thụ CPU time
    C->>K: Quota đã cạn
    K-->>C: Throttle, không được chạy CPU
    Note over C: Runnable threads vẫn có thể phải chờ
    K->>C: Cấp quota ở period kế tiếp
    C->>C: Tiếp tục thực thi
~~~

Hình dung workload có một request cần 30 ms CPU time trong khi các task khác cũng dùng chung cgroup. Với capacity trung bình 0.5 CPU, phép chia đơn giản gợi ý khoảng 60 ms wall-clock nếu CPU được cấp đều. Nhưng quota được cấp theo period và có thể bị các task khác tiêu hết trước khi request hoàn tất; request có thể phải chờ đến period tiếp theo. Thời gian thực tế còn phụ thuộc thời điểm request đến, parallelism, scheduling và tổng CPU demand của cgroup.

### 2.2. Vì sao CPU usage trung bình không cho thấy toàn bộ vấn đề?

Giả sử container có quota tương đương 1 CPU. Một workload burst sử dụng hai CPUs trong 50 ms rồi bị throttle phần còn lại của period. Trong cửa sổ một phút, average CPU usage có thể gần hoặc thấp hơn một CPU, nhưng request trong các burst vẫn trải qua khoảng chờ.

Do đó, cần quan sát:

- CPU usage theo cửa sổ ngắn.
- Số period có throttling.
- Tổng thời gian bị throttle.
- Tỷ lệ period bị throttle.
- Request latency ở cùng thời điểm.

Chỉ nhìn CPU utilization trung bình hoặc biểu đồ CPU đã làm mượt có thể bỏ qua các đợt throttle ngắn nhưng ảnh hưởng tail latency.

### 2.3. Runnable không đồng nghĩa đang chạy

Thread dump có thể cho thấy Java thread ở trạng thái RUNNABLE. Điều đó không chứng minh thread đang được CPU thực thi liên tục. Thread có thể đang runnable nhưng bị scheduler trì hoãn hoặc cgroup throttled.

Để phân biệt, đối chiếu thread dump với cgroup CPU statistics, process CPU time, host scheduler metrics và JFR. Thread state của Java không trực tiếp báo cgroup throttle state.

## 3. CPU limits trong Kubernetes

Trong Kubernetes, CPU resources thường được cấu hình qua requests và limits.

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "1"
    memory: "2Gi"
~~~

Trong ví dụ:

- CPU request 500m tương đương 0.5 CPU được dùng cho scheduling và chia sẻ tài nguyên tương đối.
- CPU limit 1 tương đương giới hạn một CPU trung bình; trên Linux thường được thực thi qua cgroup quota.
- Memory request/limit là tài nguyên khác, không phải nội dung của CPU throttling.

### 3.1. CPU request

CPU request giúp Kubernetes scheduler quyết định node có đủ capacity để đặt Pod hay không. Nó cũng tham gia vào cơ chế phân chia CPU tương đối khi node có contention.

Request không tự tạo ra một CPU vật lý độc quyền cho container. Nếu node rảnh, container có thể sử dụng nhiều CPU hơn request, miễn không vượt giới hạn cứng hoặc các giới hạn khác.

### 3.2. CPU limit

CPU limit là giới hạn cứng về CPU time trong Linux container runtime thông thường. Khi cgroup dùng hết quota, tasks bị throttle. Vì vậy, một limit thấp có thể tạo ra tail latency dù node còn CPU rảnh ở nơi khác; cgroup bị giới hạn theo quota của chính nó.

Một số môi trường có thể cấu hình chính sách CPU manager hoặc không áp dụng CPU limit theo cách thông thường. Hãy kiểm tra runtime/node policy thay vì giả định mọi cluster giống nhau.

### 3.3. Guaranteed QoS và static CPU Manager

Pod có CPU/memory requests bằng limits cho tất cả containers có thể thuộc QoS class Guaranteed. Trong một số cluster, CPU Manager với static policy có thể cấp exclusive CPUs cho containers đủ điều kiện, thường yêu cầu số CPU nguyên và cấu hình phù hợp.

Đây là cơ chế triển khai nâng cao, không tự động áp dụng chỉ vì Pod có QoS Guaranteed. Cần xác nhận kubelet policy, container requests/limits, CPU topology và runtime configuration.

### 3.4. Kiểm tra cấu hình Pod thực tế

~~~bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
kubectl top pod <pod-name> -n <namespace>
~~~

Các lệnh giúp xem requests/limits và usage snapshot. kubectl top không đủ để đo throttling theo period; cần metrics từ cAdvisor/Prometheus hoặc đọc cgroup statistics trong container/node.

## 4. Đọc cgroup CPU statistics

Linux có hai thế hệ cgroup thường gặp:

- cgroup v1: CPU controller thường cung cấp các file như cpu.cfs_quota_us, cpu.cfs_period_us và cpu.stat.
- cgroup v2: unified hierarchy dùng cpu.max, cpu.weight và cpu.stat.

Đường dẫn mount và quyền đọc phụ thuộc container runtime, namespace, systemd và cách cgroup được mount. Không hard-code một path duy nhất cho mọi image/node.

### 4.1. cgroup v1

Các file thường gặp:

| File | Ý nghĩa |
|---|---|
| cpu.cfs_quota_us | Quota CPU time trong mỗi period; giá trị âm thường biểu thị không giới hạn quota. |
| cpu.cfs_period_us | Độ dài period tính bằng microseconds. |
| cpu.shares | Weight tương đối kiểu cũ khi cạnh tranh CPU. |
| cpuset.cpus | Tập CPU được phép, nếu cpuset controller được cấu hình. |
| cpu.stat | Thống kê period, throttled periods và throttled time. |

Ví dụ đọc trong môi trường có các file này:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.stat
~~~

Không phải container nào cũng mount controller tại đường dẫn trên. Tìm cgroup path của process trong /proc/self/cgroup và đối chiếu mount layout nếu cần.

### 4.2. cgroup v2

Các file thường gặp:

| File | Ý nghĩa |
|---|---|
| cpu.max | Hai giá trị quota và period; max ở vị trí quota biểu thị không giới hạn. |
| cpu.weight | Weight tương đối khi cạnh tranh CPU. |
| cpuset.cpus.effective | CPUs thực tế được phép sau khi xét cấu hình cha/con, nếu được mount/expose. |
| cpu.stat | Usage và các bộ đếm throttling. |
| cpu.pressure | CPU pressure stall information nếu kernel hỗ trợ và mount cho phép. |

Ví dụ:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

Nếu cpu.max là:

~~~text
50000 100000
~~~

thì quota tương đương 0.5 CPU trung bình. Nếu là:

~~~text
max 100000
~~~

thì cgroup không có quota cứng ở controller đó; vẫn có thể chịu giới hạn bởi cpuset, ancestor cgroup, node contention hoặc chính sách khác.

### 4.3. Đọc cpu.stat theo chênh lệch

cgroup CPU counters thường là số tích lũy kể từ khi cgroup được tạo. Hãy chụp hai lần cách nhau một cửa sổ quan sát và tính delta.

Ví dụ cgroup v2 có thể báo:

~~~text
usage_usec 120000000
user_usec 90000000
system_usec 30000000
nr_periods 1200
nr_throttled 360
throttled_usec 18000000
~~~

Diễn giải:

- usage_usec: tổng CPU time đã dùng.
- nr_periods: số period đã được xử lý.
- nr_throttled: số period có throttling.
- throttled_usec: thời gian throttled được kernel ghi nhận theo semantics của cgroup.

Tên field và đơn vị có thể khác giữa cgroup versions/kernel. Trên cgroup v1, cpu.stat thường có nr_periods, nr_throttled và throttled_time; throttled_time thường được báo bằng nanoseconds. Hãy xác nhận file format thực tế.

Tỷ lệ period bị throttle có thể ước lượng:

~~~text
throttled period ratio = delta(nr_throttled) / delta(nr_periods)
~~~

Đây không phải tỷ lệ CPU capacity bị mất. Nó chỉ cho biết bao nhiêu period có ít nhất một lần throttling. Cần xem thêm throttled time, CPU usage và latency.

### 4.4. Đo delta thay vì chỉ đọc một snapshot

Ví dụ:

| Counter | Lần 1 | Lần 2 | Delta |
|---|---:|---:|---:|
| nr_periods | 10,000 | 10,600 | 600 |
| nr_throttled | 2,000 | 2,480 | 480 |
| throttled_usec | 30,000,000 | 42,000,000 | 12,000,000 |

Trong cửa sổ đó, 480/600 = 80% periods có throttling. Đây là dấu hiệu đáng chú ý nếu trùng với latency spikes, nhưng cần kiểm tra cùng workload, quota và node conditions trước khi kết luận.

## 5. JVM nhận diện CPU container như thế nào?

JVM dùng số processor khả dụng cho nhiều quyết định ergonomics:

- Số GC worker threads.
- Số concurrent GC threads.
- Số JIT compiler threads.
- ForkJoinPool common parallelism và một số framework defaults.
- Một số quyết định sizing và parallel execution khác.

Nếu JVM nhìn thấy số CPU của host thay vì CPU capacity của container, nó có thể tạo quá nhiều worker threads. Nếu JVM nhận diện đúng quota nhưng quota quá thấp, thread counts có thể hợp lý nhưng toàn bộ hoạt động vẫn bị throttle.

### 5.1. Container awareness

HotSpot có khả năng nhận diện container limits trên các phiên bản JDK phù hợp. Hỗ trợ container được đưa vào các phiên bản JDK hiện đại và được backport cho một số bản update của JDK 8. Chi tiết phụ thuộc vendor, update release, Linux kernel và cgroup version.

Trên các bản HotSpot hiện đại, UseContainerSupport thường được bật mặc định trên Linux. Không nên giả định mọi JDK cũ hoặc mọi vendor build có cùng hành vi.

### 5.2. Kiểm tra Runtime.availableProcessors()

Có thể log số processor JVM nhìn thấy:

~~~java
public final class CpuInfo {
    public static void main(String[] args) {
        System.out.println(
                "availableProcessors=" +
                Runtime.getRuntime().availableProcessors());
    }
}
~~~

So sánh kết quả với:

- CPU quota/period.
- cpuset effective.
- CPU request/limit trong Pod.
- CPU count trên host.

Runtime.availableProcessors() trả về số nguyên; nó không thể biểu diễn trực tiếp quota phân số như 0.5 CPU. Cách JVM ánh xạ quota phân số sang processor count phụ thuộc phiên bản và implementation. Hãy kiểm tra kết quả trên runtime thực tế.

### 5.3. Xác nhận JVM flags và container detection

~~~bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> VM.info
~~~

Trên các bản HotSpot hỗ trợ unified logging và container tags, có thể dùng log startup liên quan container, ví dụ:

~~~bash
java -Xlog:os+container=trace -version
~~~

Tag cụ thể và mức log phụ thuộc JDK. Dùng java -Xlog:help để xác nhận. Các lệnh trên giúp kiểm tra runtime/flags; chúng không thay thế việc đọc cgroup files của process trong container.

### 5.4. ActiveProcessorCount

HotSpot có flag:

~~~bash
-XX:ActiveProcessorCount=2
~~~

Flag này yêu cầu JVM sử dụng số processor đã chỉ định cho các quyết định dựa trên số CPU khả dụng, kể cả một số ergonomics của GC và compiler. Khả năng hỗ trợ phụ thuộc JDK/vendor; kiểm tra flag trên runtime đang chạy.

Đây là override để xử lý trường hợp JVM nhận diện sai hoặc cần cấu hình số processor có chủ đích. Không dùng nó để “tạo thêm CPU”. Nếu container quota chỉ là 0.5 CPU mà đặt ActiveProcessorCount=4, JVM có thể tạo nhiều worker hơn nhưng cgroup vẫn throttle theo quota.

### 5.5. Các flags liên quan worker counts

Một số HotSpot flags có thể ảnh hưởng số threads:

- ParallelGCThreads: số GC worker threads cho các pha parallel.
- ConcGCThreads: số concurrent GC worker threads trong các collector hỗ trợ.
- CICompilerCount: số compiler threads theo cấu hình/runtime.
- ActiveProcessorCount: số processor JVM dùng cho ergonomics.

Tên, default và khả năng điều chỉnh phụ thuộc collector/JDK. Không điều chỉnh tất cả cùng lúc; trước hết xác nhận JVM đang thấy bao nhiêu CPU và đo thread counts/CPU throttling.

## 6. CPU throttling ảnh hưởng tới GC

GC cần CPU để quét roots, đánh dấu object, xử lý references, copy/evacuate object, compact và cập nhật metadata. Khi container bị throttle, GC workers có thể bị trì hoãn ngay cả khi JVM đã tạo đủ worker threads.

### 6.1. Parallel GC phases và STW pause

Trong STW pause, application threads đã dừng và GC workers thực hiện công việc. Nếu cgroup quota cạn giữa pause, GC workers không thể tiếp tục chạy cho đến khi được cấp CPU time ở period tiếp theo.

Điều này làm pause wall-clock tăng. Một collection vốn cần một lượng CPU work tương tự có thể hoàn thành chậm hơn vì:

- GC workers cùng tiêu thụ quota nhanh.
- Container bị throttle giữa chừng.
- Các worker phải chờ nhiều period.
- CPU contention trên node làm giảm thời gian thực thi hữu ích.

Ví dụ, GC log cho thấy pause tăng từ 20 ms lên 80 ms trong lúc throttled periods tăng mạnh. Đây là tương quan cần điều tra; chưa đủ để khẳng định throttling là nguyên nhân duy nhất. Heap size, live bytes, collection set và CPU contention cũng có thể thay đổi.

### 6.2. Quá nhiều GC workers có thể làm quota cạn sớm

Nhiều GC workers có thể giảm wall-clock khi đủ CPU capacity. Nhưng nếu quota thấp, nhiều workers chạy song song có thể tiêu thụ quota nhanh hơn rồi tất cả bị throttle. Tăng ParallelGCThreads trong container CPU-limited không mặc nhiên làm pause ngắn hơn.

Mặt khác, đặt quá ít workers có thể kéo dài GC work. Cần benchmark với cùng workload và quan sát:

- Pause duration.
- GC worker utilization.
- cgroup throttled periods/time.
- CPU usage và run queue.
- Allocation rate và live bytes.

### 6.3. Concurrent GC có thể bị chậm tiến độ

Concurrent collectors cần CPU trong khi application threads vẫn chạy. Khi quota thấp:

- Application threads và GC threads cạnh tranh cùng quota.
- Concurrent marking/relocation có thể kéo dài.
- Application allocation tiếp tục trong khi collector tiến triển chậm.
- Heap headroom có thể giảm trước khi cycle hoàn tất.
- Có thể xuất hiện allocation stalls, evacuation pressure hoặc fallback tùy collector.

Concurrent GC giảm công việc STW nhưng không miễn phí CPU. Nếu giới hạn CPU quá chặt, collector có thể không theo kịp tốc độ allocation.

### 6.4. G1 và concurrent marking

G1 dùng concurrent marking để xác định old regions có thể thu gom trong mixed collections. CPU throttling có thể kéo dài concurrent mark cycle và làm giảm thời gian headroom còn lại trước khi allocation pressure tăng.

Hãy theo dõi:

- Thời gian từ concurrent start đến cycle completion.
- Old region occupancy.
- Allocation rate trong cycle.
- Mixed pause frequency và phase costs.
- Evacuation failure hoặc Full GC fallback nếu xuất hiện.

Không suy ra G1 cần đổi collector chỉ từ một incident. Trước hết xác nhận quota, cgroup throttling, live set và allocation workload.

### 6.5. ZGC và Shenandoah

ZGC và Shenandoah thực hiện nhiều pha concurrent để duy trì pause ngắn. Các pha concurrent vẫn cần CPU và memory bandwidth. Nếu CPU quota thấp, relocation/marking có thể không bắt kịp allocation; application có thể gặp stalls dù các pause riêng lẻ vẫn ngắn.

Khi phân tích, xem cả pause duration lẫn cycle duration, allocation stalls, relocation/evacuation metrics và CPU throttling. Không dùng riêng p99 pause để kết luận collector không chịu ảnh hưởng.

## 7. CPU throttling ảnh hưởng tới JIT compiler

HotSpot JIT compiler chạy trên các compiler threads. Tiered compilation thường có nhiều mức thực thi/biên dịch; code có thể bắt đầu ở interpreter hoặc C1 rồi được biên dịch tối ưu hơn khi method đủ hot.

### 7.1. Warm-up chậm hơn

Khi compiler threads bị throttle hoặc cạnh tranh CPU:

- Compile queues có thể xử lý chậm hơn.
- Method hot có thể ở interpreter/C1 lâu hơn.
- Code tối ưu được cài đặt muộn hơn.
- Startup/warm-up throughput có thể thấp hơn.
- Latency trong giai đoạn đầu có thể cao hơn so với môi trường CPU rộng rãi.

Đây là một lý do benchmark ngắn có thể cho kết quả sai nếu không kiểm soát warm-up.

### 7.2. JIT cạnh tranh CPU với request threads

JIT compilation tiêu thụ CPU. Trong container có quota nhỏ, compiler threads có thể chiếm một phần quota mà request threads cần. Khi workload có burst, cả compiler và application threads có thể bị trì hoãn.

Giảm compiler threads có thể làm giảm cạnh tranh trong một số workload nhưng cũng làm chậm compilation. Không tắt tiered compilation hoặc ép compiler count thấp chỉ dựa trên giả thuyết; cần đo compile activity, throughput và latency.

### 7.3. Deoptimization và recompilation

Deoptimization có thể xảy ra do assumptions của compiled code không còn đúng; JVM quay về execution level phù hợp và có thể biên dịch lại sau đó. CPU throttling không trực tiếp có nghĩa deoptimization tăng, nhưng có thể làm việc phục hồi/biên dịch lại chậm hơn và kéo dài tác động lên latency.

Khi nghi JIT-related latency, dùng JFR/compilation logs để xem compile activity, compilation time, code cache và deoptimization events nếu runtime ghi nhận.

## 8. CPU throttling và safepoint latency

Để thực hiện một số VM operations, JVM cần Java threads đạt trạng thái an toàn tại safepoint. Thread đang chạy cần có cơ hội đi qua safepoint poll hoặc cơ chế tương ứng.

Nếu cgroup throttles CPU, thread runnable có thể không được schedule để tiến đến safepoint đúng lúc. Điều này có thể kéo dài time-to-safepoint hoặc làm thời gian phối hợp VM operation tăng.

Phân biệt:

- **Time to safepoint/synchronization:** thời gian từ khi VM yêu cầu đến khi threads cần thiết đạt trạng thái an toàn.
- **At safepoint/VM operation:** thời gian VM thực hiện công việc sau khi đã đồng bộ.
- **GC phase duration:** thời gian collector thực hiện các pha GC được log.

Nếu synchronization tăng cùng throttling nhưng GC phase duration không tăng tương ứng, hãy điều tra thread scheduling/CPU availability. Nếu synchronization ổn định nhưng GC work tăng, xem phase costs và live bytes.

Thread dump chỉ là snapshot; một thread ở RUNNABLE có thể đang chờ CPU do cgroup throttling. Ghép nhiều dump với cgroup counters và safepoint logs để có bằng chứng.

## 9. Tác động tới thời gian phản hồi và throughput

CPU throttling làm giảm CPU time hữu ích trong các khoảng ngắn. Request phải chờ lâu hơn để được xử lý; queue tăng và tail latency có thể xấu đi nhanh hơn average latency.

### 9.1. Latency trung bình che giấu tail latency

Một số request có thể hoàn tất trước khi quota cạn, trong khi request đến cuối period phải chờ quota được cấp lại. Do đó p95/p99 có thể tăng mạnh dù average CPU usage không quá cao.

Theo dõi:

- p50, p95, p99 và max latency.
- Request rate và concurrency.
- Queue depth và time-in-queue.
- CPU usage theo cửa sổ ngắn.
- Throttled periods/time.
- GC pause/cycle durations.
- JIT compilation/warm-up.

### 9.2. Queueing và hiệu ứng dây chuyền

Khi service xử lý chậm hơn tốc độ request đến, queue tăng. Queue lớn làm tăng memory retention, timeout và retry. Retry có thể tạo thêm CPU work, làm quota cạn nhanh hơn và khiến latency tăng tiếp.

Đây là vòng lặp có thể xảy ra:

~~~mermaid
flowchart TD
    A[CPU quota cạn] --> B[Threads bị throttle]
    B --> C[Request và GC/JIT tiến triển chậm]
    C --> D[Queue depth và latency tăng]
    D --> E[Timeout/retry tăng]
    E --> F[Thêm CPU work]
    F --> A
~~~

Giới hạn concurrency, queue size, retry budget và timeout có thể giúp tránh khuếch đại sự cố. Các giới hạn này cần được thiết kế theo semantics của ứng dụng.

### 9.3. CPU usage không bằng CPU demand

Nếu container bị quota cap, CPU usage có thể đứng ở mức limit trong khi demand cao hơn nhiều. CPU utilization hiển thị 100% của quota có thể che giấu việc workload muốn dùng thêm CPU.

Throttling counters, queue growth và latency giúp nhận ra demand bị cắt. So sánh CPU usage với request rate và thời gian xử lý để ước lượng hiệu quả CPU.

## 10. Quan sát CPU throttling trong production

Không có một metric duy nhất đủ để kết luận. Nên ghép các nhóm bằng chứng.

### 10.1. cgroup counters

Đọc cpu.stat và tính delta cho:

- Số periods.
- Số throttled periods.
- Tổng throttled time.
- Tổng CPU usage.

Trên cgroup v1, xem cpu.cfs_quota_us, cpu.cfs_period_us và cpu.stat. Trên cgroup v2, xem cpu.max, cpu.weight, cpu.stat và cpu.pressure nếu có.

### 10.2. Prometheus/cAdvisor metrics

Các metric thường gặp trong môi trường Kubernetes/cAdvisor gồm:

- container_cpu_usage_seconds_total
- container_cpu_cfs_periods_total
- container_cpu_cfs_throttled_periods_total
- container_cpu_cfs_throttled_seconds_total

Tên và availability phụ thuộc cAdvisor version, runtime và metric pipeline. Một số metric cfs có thể không có hoặc không mang cùng semantics trên mọi môi trường cgroup v2. Xác nhận series thực tế trước khi viết alert.

Ví dụ PromQL khái niệm:

~~~promql
rate(container_cpu_cfs_throttled_periods_total[5m])
/
rate(container_cpu_cfs_periods_total[5m])
~~~

Biểu thức này ước lượng tỷ lệ period bị throttle trong cửa sổ 5 phút, nếu hai series tồn tại và label selection khớp. Cần lọc đúng namespace/pod/container và tránh chia cho 0.

Throttled seconds rate:

~~~promql
rate(container_cpu_cfs_throttled_seconds_total[5m])
~~~

Metric throttled seconds có thể cộng dồn trên các CPUs/threads theo semantics cgroup; không diễn giải trực tiếp nó như wall-clock downtime của toàn container.

### 10.3. Kubernetes usage

~~~bash
kubectl top pod <pod-name> -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
~~~

kubectl top hữu ích để xem CPU usage snapshot và memory usage. Nó không trực tiếp hiển thị mọi cgroup throttle counters. Dùng Prometheus/cAdvisor hoặc đọc cgroup files khi cần.

### 10.4. CPU pressure

Linux Pressure Stall Information (PSI) có thể cho biết mức thời gian tasks bị trì hoãn do CPU contention. Trên môi trường hỗ trợ, xem /proc/pressure/cpu hoặc cgroup cpu.pressure.

PSI và cgroup quota throttling là các tín hiệu liên quan nhưng không giống nhau. PSI phản ánh stall pressure theo semantics kernel; throttling counters phản ánh quota enforcement. Đọc cả hai khi cần phân biệt contention trên node với quota cạn của cgroup.

## 11. Ghép GC logs, JFR và thread dumps

### 11.1. GC logs

Trên HotSpot JDK 9+, bật GC và safepoint logging:

~~~bash
java -Xlog:gc*=info,safepoint=info:file=logs/gc.log:time,uptime,pid,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

Khi cần phase detail:

~~~bash
java -Xlog:gc*=info,gc+phases=debug,gc+heap=debug,safepoint=info:file=logs/gc-detail.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

Kiểm tra tags trên runtime bằng java -Xlog:help. JDK 8 dùng legacy GC logging flags; không áp dụng cú pháp unified logging cho runtime không hỗ trợ.

### 11.2. JFR

JFR có thể cung cấp:

- Garbage collection events và phase information.
- CPU load/thread CPU load nếu runtime/profile hỗ trợ.
- Execution samples và native method samples.
- Compilation events và compiler activity.
- Thread scheduling/park/monitor events tùy JDK.
- Socket/file I/O events.

Ví dụ ghi một recording ngắn:

~~~bash
jcmd <pid> JFR.start name=cpu-gc settings=profile duration=120s filename=cpu-gc.jfr
jfr summary cpu-gc.jfr
jfr metadata cpu-gc.jfr
~~~

Event names/fields và mặc định phụ thuộc JDK. Xem metadata trước khi viết filter; JFR không trực tiếp thay thế cgroup throttling counters.

### 11.3. Thread dumps

~~~bash
jcmd <pid> Thread.print -l
~~~

Lấy nhiều thread dumps cách nhau một khoảng ngắn khi incident xảy ra. So sánh:

- Worker nào tiếp tục tiến triển?
- Có nhiều threads runnable nhưng CPU usage chạm quota không?
- Có threads BLOCKED/WAITING do lock hoặc downstream dependency không?
- Có GC/compiler threads runnable nhưng không được cấp CPU đủ không?
- Có deadlock hay pool starvation độc lập với throttling không?

Thread dump không ghi cgroup throttled state. Cần timestamp và ghép với cgroup counters.

## 12. Một quy trình điều tra CPU throttling

1. **Xác nhận container:** Pod, container, node, JDK vendor/version và thời gian incident.
2. **Đọc resources:** CPU requests/limits, QoS, cpuset và quota/period thực tế.
3. **Kiểm tra JVM CPU view:** Runtime.availableProcessors(), container support và ActiveProcessorCount.
4. **Lấy cgroup counters:** chụp cpu.stat hai lần và tính delta.
5. **Đối chiếu CPU usage:** so CPU usage, throttled periods/time và CPU pressure.
6. **Ghép latency:** p50/p95/p99, request rate, queue depth, timeout và retry.
7. **Ghép GC:** pause duration, cycle duration, allocation rate, phase costs và safepoint synchronization.
8. **Ghép JIT:** warm-up, compilation events, compiler thread activity và throughput.
9. **Lấy thread dumps:** xem thread states và pool/lock bottlenecks.
10. **Xác định nguyên nhân cạnh tranh:** node contention, CPU limit, cpuset, oversubscription hoặc downstream waits.
11. **Thử nghiệm có kiểm soát:** thay một biến như CPU limit, worker count hoặc concurrency.
12. **So sánh cùng workload:** giữ request mix, data set, JDK, heap và warm-up tương đương.
13. **Theo dõi regression:** kiểm tra cả latency, throughput, throttling, GC và chi phí node.

## 13. Ví dụ: GC pause tăng cùng CPU throttling

Một service có cấu hình:

- CPU request: 500m.
- CPU limit: 1 CPU.
- Heap: 2 GiB.
- G1 GC.

Trong lúc traffic tăng, quan sát:

- p99 latency tăng từ 180 ms lên 700 ms.
- GC pause p99 tăng từ 25 ms lên 90 ms.
- Tỷ lệ throttled periods tăng từ 5% lên 75%.
- CPU usage gần chạm quota trong các burst.
- Heap used sau GC không tăng đáng kể.

Giả thuyết hợp lý là container CPU-limited trong burst; GC workers và application threads cùng tiêu thụ quota, dẫn đến thời gian wall-clock của pause tăng và request bị trì hoãn. Tuy nhiên cần kiểm tra:

1. GC phase breakdown có tăng do live bytes/evacuation work hay không.
2. Safepoint synchronization có tăng không.
3. CPU pressure trên node có tăng không.
4. JIT warm-up hoặc compilation backlog có trùng thời điểm không.
5. Downstream latency có tăng độc lập không.

Một thử nghiệm có thể tăng CPU limit hoặc chạy canary với quota cao hơn trong khi giữ workload tương đương. Nếu throttling giảm và latency/GC pause cải thiện mà live bytes/phase work không đổi đáng kể, giả thuyết được củng cố.

Không kết luận heap phải tăng chỉ vì GC pause tăng. Nếu heap usage sau GC ổn định và throttling tăng mạnh, CPU capacity có thể là biến quan trọng hơn.

## 14. Ví dụ: JIT warm-up chậm trong container nhỏ

Một service mới khởi động với quota 0.5 CPU. Request traffic bắt đầu ngay sau startup.

Có thể xảy ra:

- Application threads và compiler threads chia sẻ quota nhỏ.
- Compile queues xử lý chậm.
- Một số method tiếp tục chạy ở interpreter/C1 lâu hơn.
- Request latency đầu đời cao hơn.
- Sau warm-up, throughput cải thiện khi hot methods được compile.

Để kiểm tra:

- So sánh cold-start latency và steady-state latency.
- Xem JFR compilation events hoặc compilation logs.
- Quan sát CPU throttling trong cùng cửa sổ.
- Chạy benchmark với warm-up được kiểm soát.
- So sánh cấu hình quota khác nhau.

Không nên chỉ tăng CICompilerCount. Nhiều compiler threads hơn có thể tiêu thụ quota nhanh hơn và cạnh tranh với application threads. Cần thử nghiệm với compiler count phù hợp và đo thời gian warm-up lẫn steady-state.

## 15. Chọn cấu hình CPU và JVM

### 15.1. Đặt requests/limits theo workload

Đánh giá CPU demand từ load test và production metrics:

- CPU time/request.
- Peak concurrency.
- Burst duration.
- p95/p99 latency objective.
- GC/JIT background CPU.
- Node capacity và contention.

CPU request nên phản ánh nhu cầu scheduling và baseline consumption. CPU limit cần đủ headroom cho burst nếu workload nhạy tail latency. Một limit quá thấp có thể làm CPU throttling thường xuyên; không limit cũng cần được đánh giá theo policy, fairness và capacity của cluster.

Không có một tỷ lệ request/limit đúng cho mọi Java service.

### 15.2. Xác nhận container support trước khi override

Trước khi dùng ActiveProcessorCount hoặc chỉnh GC/compiler worker flags:

1. Kiểm tra JDK vendor/version.
2. Xác nhận UseContainerSupport và CPU count JVM nhìn thấy.
3. Đọc cgroup quota/period/cpuset.
4. Đối chiếu worker counts thực tế.
5. Đo throttling và latency.

Nếu JVM đã nhận diện đúng quota, override processor count có thể làm heuristics kém phù hợp hơn. Nếu JVM cũ nhìn thấy CPU host thay vì container, nâng JDK hoặc cấu hình phù hợp có thể giải quyết gốc vấn đề.

### 15.3. Điều chỉnh GC workers có mục tiêu

Nếu quota thấp và GC workers oversubscribed, thử giảm ParallelGCThreads hoặc ConcGCThreads theo collector/JDK. Nhưng:

- Quá ít workers làm GC work kéo dài.
- Quá nhiều workers làm quota cạn nhanh và tăng contention.
- Concurrent threads cần CPU ngoài pause nhưng vẫn cạnh tranh quota.
- Default ergonomics có thể đã phù hợp hơn cấu hình thủ công.

Chỉ thay đổi một flag mỗi lần và đo trên workload đại diện.

### 15.4. Đừng dùng ActiveProcessorCount để che quota quá thấp

ActiveProcessorCount ảnh hưởng cách JVM tính worker defaults; nó không đổi cgroup quota và không cấp thêm CPU. Nếu đặt quá thấp, GC/JIT có thể dùng ít worker hơn nhưng throughput giảm; nếu đặt quá cao, thread contention và throttling có thể tăng.

### 15.5. Giới hạn concurrency và queue

Nếu CPU quota là giới hạn cố định:

- Giới hạn request concurrency.
- Dùng bounded queues.
- Đặt backpressure.
- Giới hạn retry và retry concurrency.
- Đặt deadline cho downstream calls.
- Tách background work khỏi request-critical path khi phù hợp.

Các biện pháp này giúp workload không tạo lượng runnable work vượt quá capacity trong thời gian dài.

## 16. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| CPU request 1 CPU là hard cap. | Request chủ yếu phục vụ scheduling/relative share; CPU limit thường là quota cứng. |
| CPU weight là quota. | Weight chỉ ảnh hưởng tỷ lệ khi cạnh tranh. |
| cpuset hai CPU nghĩa container có thể dùng hai CPU liên tục. | Quota có thể thấp hơn; cpuset chỉ giới hạn nơi chạy. |
| CPU usage trung bình thấp nghĩa không bị throttle. | Burst có thể tiêu hết quota trong period rồi bị throttle. |
| Thread dump RUNNABLE nghĩa thread đang chạy CPU. | Thread có thể runnable nhưng bị scheduler/cgroup trì hoãn. |
| Tăng GC workers luôn giảm pause. | Với quota thấp, nhiều workers có thể tiêu quota nhanh hơn và bị throttle. |
| Concurrent GC không cần CPU nhiều. | Concurrent phases tiêu thụ CPU song song với ứng dụng. |
| CPU throttling chỉ ảnh hưởng application threads. | GC, JIT, safepoint coordination và runtime threads cũng chịu ảnh hưởng. |
| ActiveProcessorCount tăng số CPU container. | Flag chỉ override CPU count JVM dùng cho ergonomics; không thay đổi quota. |
| GC pause tăng chứng minh heap quá nhỏ. | Có thể do throttling, phase work, safepoint synchronization hoặc node contention. |
| kubectl top đủ để xác định throttling. | Cần cgroup counters hoặc metrics throttling chuyên biệt. |
| Throttled seconds là wall-clock downtime của container. | Counter có semantics cgroup/kernel riêng; cần đọc đúng đơn vị và cách cộng dồn. |

## 17. Bài thực hành: đo CPU throttling và GC/JIT

Mục tiêu là quan sát sự khác nhau giữa CPU usage, throttling và JVM runtime behavior. Thực hiện trên môi trường test có giới hạn CPU rõ ràng.

### 17.1. Chuẩn bị hai cấu hình

Tạo hai lần chạy cùng image/JDK/heap/workload:

| Thử nghiệm | CPU limit | Mục đích |
|---|---:|---|
| A | 500m | Quan sát quota thấp và throttling. |
| B | 2 CPU | Có thêm CPU headroom để so sánh. |

Giữ CPU request, memory, JVM flags và workload càng tương đương càng tốt. Nếu thay limit đồng thời thay request hoặc node, ghi lại để tránh nhầm biến.

### 17.2. Ghi nhận môi trường

~~~bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
kubectl top pod <pod-name> -n <namespace>
~~~

Trong container, đọc cgroup files phù hợp với v1/v2:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

Nếu cgroup v1, tìm controller mount và đọc quota/period/stat tương ứng. Không giả định path v2 tồn tại.

### 17.3. Ghi JVM diagnostics

Log:

- Runtime.availableProcessors().
- JDK vendor/version.
- GC selection và JVM flags.
- GC logs có timestamp/uptime.
- JFR recording trong cửa sổ test.

Ví dụ:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> JFR.start name=container-cpu settings=profile duration=180s filename=container-cpu.jfr
~~~

### 17.4. Chạy workload

Chạy cùng request mix, concurrency và thời lượng. Bắt đầu từ tải thấp, tăng dần và ghi:

- Throughput.
- p50/p95/p99 latency.
- CPU usage.
- Throttled period ratio.
- Throttled time delta.
- GC pause/cycle durations.
- Compilation/warm-up duration.
- Queue depth và timeout/retry counts.

### 17.5. Bảng kết quả

| Chỉ số | A: 500m | B: 2 CPU |
|---|---:|---:|
| CPU usage | Đo thực tế | Đo thực tế |
| Throttled period ratio | Tính từ delta | Tính từ delta |
| Throttled time | Tính từ delta | Tính từ delta |
| Throughput | Đo | Đo |
| p95 latency | Đo | Đo |
| p99 latency | Đo | Đo |
| GC pause p99 | Đo | Đo |
| Concurrent GC cycle duration | Đo | Đo |
| JIT warm-up time | Đo | Đo |
| Queue depth | Đo | Đo |

Không kết luận chỉ từ một lần chạy. Lặp lại đủ lần để kiểm soát JIT warm-up, GC state, node noise và workload variation.

## 18. Checklist chẩn đoán CPU throttling trong JVM

1. CPU request/limit của container là bao nhiêu?
2. Cgroup version và quota/period thực tế là gì?
3. cpuset effective có giới hạn CPU nào?
4. CPU weight/share có ảnh hưởng khi node contention không?
5. nr_throttled/nr_periods và throttled time tăng bao nhiêu trong incident?
6. CPU usage có chạm quota trong burst không?
7. JVM Runtime.availableProcessors() báo bao nhiêu?
8. Container support có được bật/hỗ trợ trên JDK này không?
9. ActiveProcessorCount có override không?
10. GC worker/concurrent worker counts có phù hợp quota không?
11. GC pause tăng do phase work hay safepoint synchronization?
12. Concurrent GC có bị kéo dài hoặc allocation stalls không?
13. JIT compilation/warm-up có chậm hơn không?
14. p95/p99 latency, queue depth, retry và timeout có trùng thời gian throttling không?
15. Node CPU contention/PSI có tăng không?
16. Đã chạy canary với một biến CPU thay đổi và cùng workload chưa?

## 19. Tự kiểm tra

**Tình huống 1:** cgroup quota 50,000 µs và period 100,000 µs tương đương bao nhiêu CPU?

**Gợi ý:** 0.5 CPU trung bình. Đây là quota theo thời gian, không phải một CPU vật lý được giữ riêng.

**Tình huống 2:** Container có cpuset 4 CPUs và quota 1 CPU. Có thể dùng cả 4 CPUs liên tục không?

**Gợi ý:** Không. Cpuset giới hạn nơi chạy; quota giới hạn tổng CPU time trung bình.

**Tình huống 3:** CPU usage trung bình chỉ 60% limit nhưng throttled periods vẫn tăng. Điều gì có thể giải thích?

**Gợi ý:** Workload burst tiêu hết quota trong một số periods rồi bị throttle; average window che mất burst.

**Tình huống 4:** GC pause tăng cùng throttled time. Có thể kết luận GC algorithm regression không?

**Gợi ý:** Chưa. Cần so phase work, live bytes, safepoint synchronization và CPU quota/pressure.

**Tình huống 5:** Tăng ParallelGCThreads làm pause dài hơn trong container 0.5 CPU. Vì sao?

**Gợi ý:** Nhiều worker có thể tiêu quota nhanh, tăng contention và cùng bị throttle. Cần benchmark worker count phù hợp.

**Tình huống 6:** G1 concurrent cycle kéo dài khi quota thấp nhưng pause vẫn ngắn. Có vấn đề không?

**Gợi ý:** Có thể concurrent GC không theo kịp allocation dù STW pauses ngắn. Xem cycle duration, headroom và allocation stalls.

**Tình huống 7:** Runtime.availableProcessors() báo số CPU lớn hơn quota thực tế. Cần kiểm tra gì?

**Gợi ý:** JDK/container support, cgroup visibility, cpuset và ActiveProcessorCount; không tăng worker counts trước khi xác nhận.

**Tình huống 8:** Thread dump có nhiều RUNNABLE threads trong lúc cgroup bị throttle. Có mâu thuẫn không?

**Gợi ý:** Không. RUNNABLE là trạng thái Java; thread có thể chưa được scheduler cấp CPU.

## Kết luận

CPU throttling xuất hiện khi cgroup dùng hết quota CPU trong một period và phải chờ quota được cấp lại. CPU quota/period đặt giới hạn cứng, CPU weight điều chỉnh tỷ lệ cạnh tranh và cpuset giới hạn CPU được phép chạy; Kubernetes requests và limits tham gia vào các cơ chế này theo runtime/node policy. Khi container bị throttle, application threads, GC workers, concurrent collectors, JIT compiler và thread cần đến safepoint đều có thể bị trì hoãn. Kết quả có thể là GC pause/cycle dài hơn, JIT warm-up chậm, queue tăng và p95/p99 latency xấu đi dù CPU usage trung bình không quá cao. Chẩn đoán cần đọc cgroup counters theo delta, xác nhận JVM CPU view, ghép GC logs/JFR/thread dumps với latency và queue metrics, rồi thử thay đổi CPU capacity hoặc worker/concurrency một biến mỗi lần. ActiveProcessorCount và GC worker flags chỉ điều chỉnh ergonomics của JVM; chúng không tạo thêm CPU time ngoài quota container.
