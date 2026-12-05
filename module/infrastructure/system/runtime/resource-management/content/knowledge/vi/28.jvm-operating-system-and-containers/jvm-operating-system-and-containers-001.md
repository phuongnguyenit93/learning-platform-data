# CPU request, CPU limit và quota trong môi trường container

Trong môi trường container, CPU request và CPU limit là hai cấu hình khác nhau, phục vụ hai mục đích khác nhau. Request giúp Kubernetes scheduler quyết định Pod có thể được đặt lên node nào và ảnh hưởng phần CPU tương đối mà workload nhận được khi các container tranh chấp CPU. Limit đặt trần CPU time mà container được sử dụng trong một khoảng thời gian; trên Linux, Kubernetes thường thực thi trần này bằng CFS bandwidth control của cgroup.

Sự khác biệt này có tác động trực tiếp tới JVM. Một container có thể được cấp CPU request thấp nhưng CPU limit cao: scheduler chỉ tính phần request khi lập kế hoạch, còn container có thể dùng nhiều CPU hơn khi node còn capacity. Ngược lại, CPU limit thấp có thể khiến các thread JVM bị throttling dù host vẫn còn CPU rảnh. Khi quota bị tiêu thụ sớm trong chu kỳ, ứng dụng có thể phải chờ tới chu kỳ tiếp theo, làm tăng tail latency và giảm throughput.

Để cấu hình đúng, cần hiểu CPU được đo bằng core/vCPU và millicore, cách request/limit được chuyển thành cgroup settings, cách phân biệt quota với cpuset, và cách JVM nhận biết CPU khả dụng. Các giới hạn này ảnh hưởng tới GC threads, JIT compiler, ForkJoinPool, parallel streams và executor sizing.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học giúp người học đọc CPU budget ở Kubernetes/Linux, chẩn đoán throttling và contention, đặt request/limit theo workload thực tế, rồi xác minh JVM hoạt động đúng với CPU quota của container.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt CPU request, CPU limit, CPU quota, CPU weight và cpuset.
- Đọc CPU quantity theo core, millicore và phần quota trong một chu kỳ.
- Hiểu request ảnh hưởng scheduling và relative weight khi contention.
- Hiểu limit được thực thi bằng cgroup CPU bandwidth và gây throttling.
- Phân biệt throttling do quota với cạnh tranh CPU trên node.
- Đọc các chỉ số cgroup v1/v2 như quota, period, throttled periods và throttled time.
- Giải thích vì sao CPU limit thấp có thể làm p99 latency tăng dù CPU usage trung bình không cao.
- Hiểu container awareness của JVM và Runtime.availableProcessors().
- Đánh giá tác động lên GC, JIT, ForkJoinPool và thread pool.
- Chọn request/limit dựa trên CPU profile, SLO và kiểm thử dưới tải.
- Kiểm tra cấu hình qua Kubernetes, cgroup và JVM metrics.

## 1. CPU trong container được tính như thế nào?

CPU trong Kubernetes được biểu diễn bằng số core hoặc millicore:

| Quantity | Ý nghĩa gần đúng |
|---|---|
| 1 CPU | Một core/vCPU time đầy đủ |
| 500m | 0,5 CPU |
| 250m | 0,25 CPU |
| 1500m | 1,5 CPU |
| 2000m | 2 CPU |

Millicore là đơn vị biểu diễn lượng CPU time trung bình có thể sử dụng. 500m không có nghĩa container được ghim vào nửa core vật lý. Container có thể chạy trên một core trong một phần chu kỳ rồi bị throttled trong phần còn lại, hoặc chia CPU time qua nhiều core tùy scheduler và cgroup configuration.

### 1.1. CPU khác memory

CPU là tài nguyên có thể chia sẻ theo thời gian. Khi một container không dùng CPU, workload khác có thể sử dụng thời gian CPU đó. Memory thường được tính theo lượng byte đang giữ và limit memory có thể dẫn tới OOM kill khi vượt ngưỡng.

Vì vậy:

- CPU request là nhu cầu CPU dùng cho scheduling và relative share.
- CPU limit là trần CPU time trong một khoảng thời gian.
- CPU throttling làm chậm công việc; nó không trực tiếp giết process.
- Memory limit là cơ chế khác và có failure mode khác.

Không áp dụng tư duy memory request/limit cho CPU một cách máy móc.

## 2. CPU request

CPU request mô tả lượng CPU mà container cần để được scheduler tính vào capacity khi đặt Pod. Scheduler tính effective Pod request theo quy tắc cộng các application containers, xử lý init containers và Pod overhead của phiên bản Kubernetes đang chạy, rồi so sánh với allocatable CPU của node.

### 2.1. Request ảnh hưởng scheduling

Giả sử node có 8 CPU allocatable. Các Pod đã được schedule có tổng CPU requests là 6 CPU. Một Pod mới yêu cầu 3 CPU có thể không được đặt lên node đó dù CPU usage hiện tại của node chỉ là 2 CPU. Scheduler dùng request để lập kế hoạch capacity, không chỉ nhìn usage tức thời.

Request quá thấp có thể khiến scheduler đặt quá nhiều workload lên cùng node. Khi các workload cùng bận, chúng cạnh tranh CPU và latency tăng.

Request quá cao có thể làm Pod Pending dù node còn CPU usage thấp, vì phần capacity đã được reserve trong scheduling accounting cho các Pod khác.

### 2.2. Request ảnh hưởng CPU share khi contention

Trên Linux, Kubernetes chuyển request thành trọng số CPU tương đối của cgroup. Khi các container cạnh tranh CPU trên cùng node hoặc cùng hierarchy, workload có request cao hơn thường được phân bổ phần CPU tương đối lớn hơn workload có request thấp hơn.

Ở cgroup v1, trọng số thường được biểu diễn qua cpu.shares. Ở cgroup v2, trọng số được biểu diễn qua cpu.weight. Đây là trọng số tương đối, không phải số core được dành riêng tuyệt đối.

Ví dụ, hai container có request 500m và 1000m có thể được cấp tỷ lệ CPU tương đối khoảng 1:2 khi chúng cùng tranh chấp trong cùng phạm vi scheduling. Tỷ lệ thực tế còn phụ thuộc hierarchy, workload khác và kernel configuration.

### 2.3. Request không phải CPU cap

Nếu container có request 500m và không có CPU limit, nó có thể dùng nhiều hơn 500m khi node còn CPU capacity. Request không tự tạo một quota cứng ở mức 500m.

Nếu container có request 500m và limit 2 CPU, scheduler tính 500m khi đặt Pod, nhưng container có thể dùng tới 2 CPU time nếu cgroup quota cho phép và node có capacity.

### 2.4. Request quá thấp gây noisy neighbor

Khi request thấp hơn nhu cầu thực tế:

- Scheduler có thể overpack node.
- Container nhận CPU share tương đối thấp khi contention.
- CPU usage có thể thấp hơn nhu cầu dù application thread runnable.
- p95/p99 latency tăng khi nhiều Pod cùng bận.
- Autoscaler có thể phản ứng chậm nếu chỉ dựa trên CPU utilization so với request.

Đặt request dựa trên mức CPU cần thiết trong hoạt động bình thường và mục tiêu scheduling, không chỉ dựa vào CPU usage lúc idle.

## 3. CPU limit

CPU limit đặt trần CPU time mà container được phép tiêu thụ. Trên Linux, Kubernetes thường sử dụng CFS bandwidth control để giới hạn CPU time trong từng period.

### 3.1. Limit được chuyển thành quota và period

Hai tham số cơ bản:

- **Quota:** tổng CPU time được cấp trong một chu kỳ.
- **Period:** độ dài của chu kỳ tính quota.

Một limit 1 CPU với period 100 ms tương ứng quota khoảng 100 ms CPU time trong mỗi chu kỳ 100 ms. Limit 500m tương ứng khoảng 50 ms CPU time trong mỗi chu kỳ 100 ms. Đây là cách minh họa phổ biến; period thực tế lấy từ cgroup configuration.

Nếu limit là 2 CPU và period 100 ms, quota tương ứng khoảng 200 ms CPU time trong chu kỳ. Container có thể dùng CPU trên nhiều core song song để tiêu thụ quota nhanh hơn thời gian thực.

### 3.2. Vì sao có thể bị throttled trước khi hết period?

Giả sử container có limit 1 CPU, quota 100 ms trong period 100 ms. Nếu hai thread cùng chạy trên hai core, chúng có thể tiêu thụ tổng cộng 100 ms CPU time trong khoảng 50 ms wall-clock. Khi quota đã hết, cgroup bị throttled trong phần còn lại của period dù node có core rảnh.

~~~text
Period: 100 ms
Quota:  100 ms CPU time

Wall clock:
0 ms                50 ms                         100 ms
|--------------------|------------------------------|
2 core chạy song song: tổng 100 ms CPU time
                     quota exhausted
                     |----------------------------|
                     cgroup bị throttled tới kỳ mới
~~~

Đây là lý do một workload đa thread có thể thấy latency tăng theo nhịp quota. CPU usage trung bình có thể không hiển thị hết tác động của những khoảng bị throttled.

### 3.3. Limit thấp không đồng nghĩa CPU được chia đều theo thời gian

CFS quota giới hạn tổng CPU time trong period. Nó không bảo đảm ứng dụng được chạy liên tục ở một phần CPU trong mọi thời điểm. Một workload có burst ngắn có thể tiêu thụ quota nhanh rồi bị dừng, tạo latency spike.

### 3.4. Không có CPU limit

Nếu bỏ CPU limit, container không có hard quota riêng ở mức container theo cấu hình đó, nhưng vẫn bị giới hạn bởi CPU node, scheduling weight, cpuset và các cgroup cha. Workload có thể sử dụng CPU dư khi node còn capacity, song cũng có thể ảnh hưởng workload khác nếu request và fairness không được cấu hình phù hợp.

Không có một lựa chọn CPU limit đúng cho mọi service. Service latency-sensitive, batch job, shared cluster và workload có burst khác nhau cần đánh giá bằng SLO và chính sách cluster.

## 4. Request và limit trong Kubernetes

Ví dụ manifest:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: runtime-service
spec:
  containers:
    - name: app
      image: example/runtime-service:latest
      resources:
        requests:
          cpu: "500m"
        limits:
          cpu: "2"
~~~

Trong ví dụ:

- Scheduler tính 500m CPU request khi đặt Pod.
- Container có thể dùng tối đa khoảng 2 CPU time theo quota nếu node có capacity.
- Khi container cạnh tranh CPU, request ảnh hưởng relative share.
- Khi container chạm quota, nó có thể bị throttled cho tới period tiếp theo.

Đây là ví dụ minh họa; image và namespace policy phải được thay bằng cấu hình của môi trường thực tế.

### 4.1. Request và limit có thể bằng nhau

Nếu request bằng limit, scheduler biết mức CPU cần thiết và container có hard cap ở cùng mức. Điều này làm capacity dễ dự đoán hơn nhưng có thể gây throttling khi workload có burst vượt mức request.

### 4.2. Request thấp hơn limit

Đây là cấu hình cho phép burst khi node còn capacity:

- Request thấp giúp scheduler đặt nhiều workload hơn.
- Limit cao cho phép container dùng thêm CPU time khi có headroom.
- Khi node contention, request weight có thể làm workload nhận ít CPU hơn mong muốn.
- Khi đạt limit, CFS quota vẫn throttles container.

Khoảng cách request-limit cần dựa trên traffic profile và khả năng node, không phải đặt tùy ý.

### 4.3. Limit không được đặt

Nếu limits.cpu không có trong manifest, container có thể không có hard CPU quota ở cấp container, trừ khi admission policy như LimitRange thêm default limit hoặc một cgroup cha áp dụng giới hạn. Kiểm tra Pod spec sau admission và cgroup runtime thực tế.

Nếu container khai báo limit nhưng không khai báo request, Kubernetes thường mặc định request bằng limit, trừ khi admission policy như LimitRange đã cung cấp request mặc định khác. Hãy kiểm tra Pod spec sau admission thay vì suy ra request chỉ từ file manifest ban đầu.

### 4.4. QoS class

Kubernetes phân loại Pod thành Guaranteed, Burstable hoặc BestEffort dựa trên CPU và memory requests/limits của tất cả container:

- **Guaranteed:** mọi container có CPU và memory request/limit, và request bằng limit cho từng resource.
- **Burstable:** Pod có ít nhất một request/limit nhưng không thỏa điều kiện Guaranteed.
- **BestEffort:** không container nào khai báo CPU hoặc memory request/limit.

QoS class không thay thế CPU quota hay CPU share. Nó cũng ảnh hưởng cách Kubernetes xử lý Pod khi node chịu áp lực tài nguyên, đặc biệt là memory pressure. Không suy luận rằng Guaranteed tự động có CPU core riêng; điều đó còn phụ thuộc CPU Manager policy và cấu hình kubelet.

## 5. CFS quota và cgroup

cgroup là cơ chế Linux kernel dùng để tổ chức và giới hạn tài nguyên của nhóm process. Container runtime và Kubernetes cấu hình cgroup để áp dụng CPU accounting, CPU weight, quota, cpuset và memory controls.

### 5.1. Cgroup v1

Trong cgroup v1, các file CPU thường gặp:

| File | Ý nghĩa |
|---|---|
| cpu.cfs_quota_us | CPU time quota trong một period |
| cpu.cfs_period_us | Độ dài period |
| cpu.shares | Trọng số tương đối khi contention |
| cpu.stat | Số period, số lần throttled và throttled_time |
| cpuset.cpus | CPU được phép chạy theo cpuset |

cpu.cfs_quota_us có thể là giá trị âm để biểu thị không giới hạn quota trong một số cấu hình v1. Luôn đọc contract của kernel/runtime thay vì giả định một giá trị cố định.

### 5.2. Cgroup v2

Trong cgroup v2, các file thường gặp:

| File | Ý nghĩa |
|---|---|
| cpu.max | Quota và period; giá trị max biểu thị không giới hạn |
| cpu.weight | Trọng số CPU tương đối |
| cpu.stat | Usage, số period, số lần throttled và throttled_usec |
| cpu.pressure | CPU Pressure Stall Information của cgroup nếu kernel bật PSI |
| cpuset.cpus | CPU được phép chạy |
| cpuset.cpus.effective | CPU thực sự có hiệu lực sau khi xét hierarchy |

cpu.max thường có dạng quota period, ví dụ 50000 100000 tương ứng quota 50 ms trong period 100 ms, tức khoảng 0,5 CPU time trung bình. Giá trị max 100000 biểu thị không có quota hard ở cgroup đó.

### 5.3. Cgroup hierarchy

Container có thể nằm trong nhiều cấp cgroup: container, Pod, QoS class và system slice. Một cgroup con có thể không bị giới hạn riêng nhưng vẫn bị giới hạn bởi cgroup cha.

Khi CPU usage hoặc throttling bất thường, kiểm tra cả cgroup của container và parent cgroup liên quan. Không kết luận chỉ từ một file cpu.max hoặc cpu.cfs_quota_us.

### 5.4. CPU quota khác CPU weight

| Cơ chế | Mục đích | Hiệu ứng |
|---|---|---|
| Quota/period | Hard cap CPU time | Throttling khi tiêu thụ hết quota |
| Weight/shares | Chia CPU tương đối khi contention | Workload có weight cao nhận tỷ lệ lớn hơn |
| Cpuset | Giới hạn tập CPU được phép chạy | Thread chỉ chạy trên CPU trong tập đó |

Ba cơ chế có thể cùng tồn tại. Một container có cpuset 4 CPU nhưng quota 1 CPU vẫn chỉ được dùng tổng 1 CPU time trung bình qua period; cpuset không bỏ qua quota.

## 6. CPU throttling và contention

CPU throttling và CPU contention đều làm thread chậm nhưng nguyên nhân khác nhau.

### 6.1. Throttling do quota

Dấu hiệu:

- Cgroup có quota hữu hạn.
- cpu.stat tăng nr_throttled hoặc throttled_usec/throttled_time.
- Throttled periods tăng khi workload bận.
- CPU usage có thể thấp hơn mong muốn dù thread runnable.
- Latency có thể tăng theo chu kỳ quota.

Throttling là do cgroup đã dùng hết quota của period.

### 6.2. Contention do node bận

Dấu hiệu:

- CPU quota chưa hết hoặc throttling thấp.
- Runnable threads phải chờ scheduler.
- Node CPU utilization cao hoặc CPU pressure tăng.
- Container có request/weight thấp so với workload cạnh tranh.
- Latency tăng khi các Pod khác cùng bận.

Đây là cạnh tranh CPU trên node hoặc hierarchy, không nhất thiết là quota cap của chính container.

### 6.3. Cả hai cùng xảy ra

Một container có thể vừa có quota thấp vừa có request weight thấp. Khi workload burst, nó nhanh chóng tiêu thụ quota; khi quota được cấp lại, nó còn phải cạnh tranh CPU với workload khác. Cần đo cả throttling và pressure/usage ở node.

### 6.4. Vì sao CPU usage trung bình có thể đánh lừa?

Nếu container chạy nhanh trong một phần period rồi bị throttled phần còn lại, usage trung bình có thể gần limit nhưng request latency vẫn có spike. Một dashboard chỉ hiển thị CPU percentage theo phút có thể làm mờ các đợt throttling ngắn.

Quan sát throttled periods/time và latency histogram theo cửa sổ đủ ngắn để thấy tương quan. Không chỉ nhìn CPU usage trung bình.

## 7. Đọc CPU metrics

### 7.1. Cgroup v2 cpu.stat

Các trường thường gặp:

- usage_usec: tổng CPU time đã dùng.
- user_usec: CPU time ở user mode.
- system_usec: CPU time ở kernel mode.
- nr_periods: số quota periods đã đi qua.
- nr_throttled: số period có throttling.
- throttled_usec: thời gian bị throttled được kernel báo cáo.

Tỷ lệ period bị throttled có thể ước lượng:

\[
R_{\text{throttle}} =
\frac{\Delta nr\_throttled}{\Delta nr\_periods}
\]

Đây là tỷ lệ period có throttling trong khoảng đo, không phải phần trăm CPU bị mất. Throttled time cũng cần được diễn giải theo kernel metric semantics.

### 7.2. Cgroup v1 cpu.stat

Trong cgroup v1, cpu.stat thường có:

- nr_periods.
- nr_throttled.
- throttled_time (thường tính bằng nanosecond).

Tên field và đơn vị khác v2. Không cộng hoặc so sánh trực tiếp throttled_time v1 với throttled_usec v2 nếu chưa đổi đơn vị và hiểu cách kernel đo.

### 7.3. Container metrics

Trong hệ thống thu thập metrics như cAdvisor/Prometheus, có thể gặp:

- container_cpu_usage_seconds_total.
- container_cpu_cfs_periods_total.
- container_cpu_cfs_throttled_periods_total.
- container_cpu_cfs_throttled_seconds_total.

Tên metric có thể khác theo phiên bản exporter và cgroup mode. Xác minh metric có tồn tại và labels đúng trước khi tạo alert.

### 7.4. CPU usage theo core

CPU usage seconds là counter CPU time. Lấy rate của counter để ước lượng số core đang dùng:

\[
CPU_{\text{cores}} = rate(container\_cpu\_usage\_seconds\_total)
\]

Ví dụ rate bằng 0,75 tương ứng khoảng 0,75 core time trung bình trong cửa sổ đo. Nếu muốn biểu diễn phần trăm so với limit 2 CPU, chia cho 2 rồi nhân 100. Luôn kiểm tra dashboard đang biểu diễn cores, millicores hay percentage.

## 8. CPU request/limit và JVM

JVM cần biết số CPU khả dụng để chọn mức song song cho runtime. Nếu JVM nhìn thấy số CPU của host thay vì CPU quota của container, nó có thể tạo quá nhiều GC thread, compiler thread hoặc common-pool worker.

### 8.1. Container awareness

Các JDK hiện đại có hỗ trợ nhận biết giới hạn container trên Linux. JDK 10 trở lên bật container support mặc định trong các bản phân phối OpenJDK phổ biến. Một số bản cập nhật JDK 8 đã backport hỗ trợ cgroup v1; cgroup v2 được hỗ trợ trong các JDK mới hơn (mainline từ JDK 15) và một số bản cập nhật vendor có backport. Hành vi phụ thuộc vendor, update level và cgroup mode.

Kiểm tra:

- JDK vendor và version/update.
- Container support có được bật không.
- Runtime.availableProcessors() trả về bao nhiêu.
- Cgroup version và quota/cpuset thực tế.
- Cgroup v2 CPU pressure nếu PSI được bật.
- JVM flags liên quan tới container support.

Không giả định mọi JDK 8 đều có cùng hành vi. Xác minh bằng chính runtime đang chạy trong container.

### 8.2. Runtime.availableProcessors()

Runtime.availableProcessors() trả về số processor mà JVM xem là khả dụng cho process. Trên runtime có container awareness, con số này có thể dựa trên CPU quota/cpuset thay vì số core của host.

Đây là số nguyên phục vụ quyết định mức song song; nó không thể biểu diễn mọi quota dạng fractional một cách chính xác. Ví dụ, limit 500m không có nghĩa JVM có nửa processor để mọi API sử dụng. JVM và framework có thể làm tròn hoặc áp dụng quy tắc riêng theo JDK version.

Request không nhất thiết làm giảm availableProcessors; CPU quota và cpuset mới là các thông tin trực tiếp liên quan tới số CPU khả dụng mà JVM phát hiện.

### 8.3. ActiveProcessorCount

JVM hỗ trợ flag -XX:ActiveProcessorCount để override số CPU mà JVM dùng cho các quyết định nội bộ. Flag này có thể hữu ích khi runtime/container detection không phản ánh đúng capacity hoặc cần thử nghiệm có kiểm soát.

Không đặt flag tùy tiện. Giá trị quá thấp có thể làm GC/JIT và parallel work thiếu thread; giá trị quá cao có thể tăng contention, context switching và throttling. Kiểm tra hỗ trợ của JDK cụ thể và xác minh các pool/framework có đọc JVM active processor count hay tự cấu hình riêng.

### 8.4. GC threads

Garbage collector có thể dùng nhiều thread cho parallel marking, evacuation, copying hoặc concurrent work tùy collector. Số GC thread thường phụ thuộc số CPU mà JVM phát hiện và các GC flags.

Nếu JVM nhìn thấy nhiều CPU hơn quota thực tế:

- GC parallel phase có thể tạo nhiều runnable thread.
- Các thread cạnh tranh quota trong cùng period.
- Quota có thể cạn nhanh, khiến application thread bị throttled.
- GC pause và application latency có thể tăng.

Nếu JVM nhìn thấy ít CPU hơn thực tế, GC có thể không tận dụng đủ CPU headroom. Cần đo pause, throughput, GC CPU và throttling cùng nhau.

### 8.5. JIT compiler và ForkJoinPool

JIT compiler dùng compiler thread để biên dịch code nóng. ForkJoinPool.commonPool() và parallel streams thường dựa vào số processor mà JVM nhận biết hoặc cấu hình riêng.

Một container limit nhỏ nhưng JVM nhìn thấy host có nhiều core có thể tạo pool lớn hơn mức workload thực sự cần. Điều này làm tăng runnable thread và cạnh tranh quota.

Kiểm tra:

- Runtime.availableProcessors().
- ForkJoinPool.commonPool().getParallelism().
- GC worker count qua JVM flags/log.
- Compiler thread activity qua JFR hoặc JVM diagnostics.
- Thread count và CPU profile trong lúc tải cao.

Không giả định mọi executor đều tự điều chỉnh theo availableProcessors; nhiều pool dùng kích thước hard-coded hoặc config riêng.

## 9. JVM flags và chẩn đoán

### 9.1. Kiểm tra flags

Trong môi trường có quyền chẩn đoán, có thể dùng:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Kết quả giúp xác nhận JVM flags và thông tin runtime. Tùy JDK và quyền attach, một số lệnh có thể không khả dụng trong container.

### 9.2. Kiểm tra số processor

Ứng dụng có thể ghi log:

~~~java
System.out.println(
    "availableProcessors=" +
    Runtime.getRuntime().availableProcessors());
~~~

Ghi nhận một lần khi startup và khi thay đổi JDK/config. Không log mỗi request.

### 9.3. Kiểm tra cgroup

Ví dụ lệnh Linux cho cgroup v2:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Với cgroup v1, đường dẫn thường nằm dưới hierarchy cpu, cpuacct hoặc cpuset và có thể khác theo container runtime. Không giả định đường dẫn cố định; xác định mount và cgroup path của process.

### 9.4. Kiểm tra Pod spec và trạng thái

~~~bash
kubectl get pod <pod-name> -o yaml
kubectl describe pod <pod-name>
kubectl top pod <pod-name> --containers
~~~

Pod YAML cho biết request/limit đã được khai báo và sau admission. Describe giúp xem scheduling events, node và trạng thái. kubectl top hiển thị usage trung bình theo metrics pipeline; nó không thay thế cgroup throttling metrics hoặc latency telemetry.

### 9.5. Thread dump và CPU profile

Khi CPU cao hoặc throttling:

- Lấy thread dump để phân biệt RUNNABLE, BLOCKED và WAITING.
- Dùng JFR hoặc profiler để tìm method tiêu thụ CPU.
- Đối chiếu GC thread, compiler thread và application worker.
- Xem thread nào runnable nhưng ít được scheduler cấp CPU.
- So sánh CPU time theo thread nếu công cụ hỗ trợ.

Thread dump chỉ là snapshot; cần kết hợp nhiều snapshot hoặc profile theo thời gian để kết luận.

## 10. CPU limit ảnh hưởng latency như thế nào?

CPU limit quá thấp có thể tạo một chuỗi tác động:

1. Request đến tạo nhiều runnable thread.
2. Thread cùng tiêu thụ quota trong period.
3. Cgroup dùng hết quota trước khi period kết thúc.
4. Runnable thread bị throttled dù node còn CPU.
5. Worker giữ request, connection và buffer lâu hơn.
6. Queue wait và p99 latency tăng.
7. Request timeout và retry có thể tạo thêm tải.

Vì vậy, CPU throttling không chỉ làm chậm CPU-bound code. Nó có thể làm kéo dài thời gian giữ database connection, socket và object trong heap.

### 10.1. Tác động của burst

Workload có burst ngắn có thể cần CPU cao trong vài millisecond để xử lý request nhanh. Limit thấp có thể cắt burst thành nhiều phần qua nhiều period, làm latency tăng dù tổng CPU usage trong một phút vẫn thấp.

### 10.2. Tail latency

Average latency có thể vẫn chấp nhận được trong khi một phần request bị kẹt ở các period throttled. Luôn xem p95/p99 và tương quan với throttled periods/time.

### 10.3. Autoscaling theo CPU

Horizontal Pod Autoscaler có thể tính CPU utilization theo request. Nếu request được đặt cao hơn nhu cầu hoặc usage bị quota-throttle, autoscaling signal có thể không phản ánh đúng offered load hoặc queue pressure. Dùng thêm custom metrics như queue depth, request rate, latency hoặc pending work khi phù hợp.

Autoscaling cần thời gian khởi động Pod và JVM warm-up; không thay thế admission control trong lúc scale-up.

## 11. CPU Manager và cpuset

CPU request/limit thường không đồng nghĩa với CPU pinning. Kubernetes CPU Manager có policy để phân bổ CPU cụ thể cho một số workload.

### 11.1. Static CPU Manager policy

Khi kubelet được cấu hình CPU Manager static policy, một số container thuộc Pod QoS Guaranteed với CPU request là số nguyên có thể được cấp exclusive CPUs theo điều kiện policy. Điều này có thể giảm contention và cải thiện tính dự đoán cho workload latency-sensitive.

Đây không phải hành vi mặc định của mọi cluster. Cần xác minh kubelet policy, topology, NUMA và điều kiện QoS/request của Pod.

### 11.2. Cpuset không phải quota

Cpuset giới hạn CPU nào process được phép chạy. Quota giới hạn tổng CPU time. Ví dụ:

- Cpuset cho phép CPU 0-3.
- Quota tương đương 1 CPU.

Process có thể chạy trên bất kỳ CPU được phép trong cpuset, nhưng tổng CPU time vẫn bị quota giới hạn. Ngược lại, quota 2 CPU với cpuset chỉ có một CPU cũng không thể chạy song song trên hai CPU.

### 11.3. NUMA và locality

Workload memory-intensive có thể chịu ảnh hưởng của NUMA locality. CPU pinning, memory placement và thread affinity cần được xem cùng nhau. Chỉ tăng CPU request không đảm bảo dữ liệu nằm gần CPU đang chạy.

Đối với JVM thông thường, không tùy chỉnh affinity hoặc NUMA flags trước khi có profiling và hiểu biết về topology.

## 12. Chọn CPU request và limit bằng phép đo

### 12.1. Đo baseline

Chạy workload đại diện và ghi:

- CPU usage theo core/container.
- Offered rate, goodput và latency p50/p95/p99.
- Cgroup throttled periods/time.
- Node CPU pressure và contention.
- CPU profile theo method/thread.
- GC CPU, pause và allocation rate.
- Thread count và executor queue.
- Database/HTTP pool wait.

### 12.2. Chọn request

Request nên phản ánh nhu cầu CPU trong điều kiện hoạt động bình thường và mục tiêu scheduling. Nếu request quá thấp, scheduler có thể overpack node và workload nhận CPU share thấp khi contention.

So sánh request với CPU usage trong giờ cao điểm và khi node contention. Không dùng mức idle hoặc average thấp để đặt request nếu workload có burst rõ.

### 12.3. Chọn limit

Limit cần bảo vệ node và các workload khác nhưng không làm throttling quá mức so với latency SLO. Kiểm tra:

- CPU quota có bị tiêu thụ hết thường xuyên không?
- Throttled periods/time có tương quan với p99 không?
- CPU profile cho thấy workload có thể dùng thêm CPU để hoàn tất nhanh hơn không?
- Node có headroom và fairness policy nào?
- Dependency có chịu được throughput tăng khi CPU limit cao hơn không?

Không tăng limit nếu bottleneck là database, lock hoặc remote API. Khi đó CPU quota không phải giới hạn chính.

### 12.4. So sánh request và limit qua các profile

| Workload | Request | Limit | Điều cần xác minh |
|---|---|---|---|
| CPU-bound latency-sensitive | Đủ gần nhu cầu ổn định | Tránh quota quá chặt so với burst | Throttling và p99 |
| I/O-bound service | Theo CPU thực tế, không theo số thread | Có thể đặt hard cap theo policy | Pool/socket wait và CPU |
| Batch job | Theo throughput và fairness mục tiêu | Có thể dùng cap để bảo vệ node | Completion time và node contention |
| Shared multi-tenant | Theo nhu cầu/weight công bằng | Hard cap nếu cần isolation | Noisy neighbor và per-tenant fairness |

Đây là hướng đánh giá, không phải cấu hình mặc định. Mỗi cluster có chính sách quota và capacity khác nhau.

## 13. Ví dụ chẩn đoán throttling

Giả sử một JVM Pod có:

- CPU request: 500m.
- CPU limit: 1 CPU.
- JVM phát hiện 1 processor khả dụng.
- Có 8 worker thread xử lý I/O và một số tác vụ CPU ngắn.
- p99 tăng mạnh khi arrival rate tăng, dù CPU usage dashboard quanh 70-80%.

Quy trình:

1. Kiểm tra cgroup quota/period và cpu.stat.
2. Tính delta nr_throttled/nr_periods trong cùng cửa sổ p99 tăng.
3. Xem CPU profile và runnable thread.
4. Kiểm tra GC/JIT/ForkJoinPool parallelism.
5. Kiểm tra node CPU pressure để phân biệt quota throttling và contention.
6. Chạy test có kiểm soát với limit cao hơn hoặc quota khác, giữ nguyên request/workload.
7. So sánh goodput, p99, throttled time, node pressure và downstream pool.

Nếu throttling giảm và p99 tốt lên mà node còn headroom, limit cũ có thể quá chặt. Nếu throttling thấp nhưng DB wait tăng, tăng CPU limit có thể không giúp.

Số liệu trên là ví dụ giả định để minh họa phương pháp, không phải khuyến nghị request/limit chung.

## 14. Những sai lầm thường gặp

- **Coi request là hard reservation:** request chủ yếu phục vụ scheduling và relative weight.
- **Coi limit là CPU pinning:** quota không ghim process vào core cụ thể.
- **Coi 500m là nửa core riêng:** đó là budget CPU time trung bình, không phải nửa core vật lý.
- **Chỉ nhìn CPU usage:** bỏ qua throttled periods/time và node contention.
- **Giả định host còn CPU thì container không bị throttle:** quota cgroup vẫn có thể hết.
- **Đặt request quá thấp:** workload bị overpack và nhận share thấp khi tranh chấp.
- **Đặt limit quá thấp:** burst tiêu thụ quota sớm và p99 tăng.
- **Bỏ limit mà không xét fairness:** workload có thể ảnh hưởng container khác.
- **Đồng nhất cpuset với quota:** một giới hạn tập CPU, một giới hạn CPU time.
- **Giả định mọi JDK đều container-aware giống nhau:** vendor/update level khác nhau.
- **Tin availableProcessors là capacity tuyệt đối:** đây là số processor JVM dùng cho quyết định song song.
- **Tăng GC/worker thread khi quota thấp:** tạo thêm runnable threads và contention.
- **Dùng kubectl top để kết luận không throttling:** usage trung bình không thay thế cgroup metrics.
- **Chỉ kiểm tra container cgroup:** parent cgroup có thể áp giới hạn bổ sung.
- **Tăng CPU limit để chữa DB bottleneck:** chỉ tăng số caller chờ database.

## 15. Quy trình kiểm tra CPU budget của một JVM Pod

**1. Đọc Pod resource spec.** Xác định request/limit của từng container và mọi default được admission thêm.

**2. Xác định node và allocatable.** Kiểm tra scheduling pressure, Pod density và CPU request đã được đặt.

**3. Xác định cgroup version/path.** Tìm cgroup của process và parent hierarchy.

**4. Đọc quota và period.** Dùng cpu.max với v2 hoặc cpu.cfs_quota_us/cpu.cfs_period_us với v1.

**5. Đọc weight và cpuset.** Phân biệt cpu.weight/cpu.shares với cpuset.cpus.effective.

**6. Đọc throttling metrics.** So sánh delta throttled periods/time với latency và offered load.

**7. Kiểm tra JVM awareness.** Ghi JDK vendor/version, container support, availableProcessors và ActiveProcessorCount.

**8. Kiểm tra parallelism.** Xem GC, JIT, common pool và executor thread count.

**9. Profile bottleneck.** Dùng JFR/profiler, thread dump và distributed trace.

**10. Thay một cấu hình.** Thử request hoặc limit riêng biệt, giữ workload và các điều kiện khác không đổi.

**11. Xác nhận trên node contention.** Kiểm tra cả lúc node rảnh và khi workload khác cạnh tranh.

**12. Theo dõi sau rollout.** Canary, kiểm tra p99, throttling, node pressure và downstream capacity.

## 16. Checklist vận hành

- [ ] CPU request và CPU limit được hiểu và cấu hình riêng.
- [ ] CPU quantities được đọc đúng theo core/millicore.
- [ ] Request phản ánh nhu cầu scheduling và relative share.
- [ ] Limit được đánh giá theo quota/period và burst profile.
- [ ] Đã phân biệt quota, weight/shares và cpuset.
- [ ] Đã kiểm tra cgroup v1/v2 và parent hierarchy.
- [ ] Có metric usage, throttled periods/time và node CPU pressure.
- [ ] Latency p95/p99 được đối chiếu với throttling.
- [ ] JVM vendor/version và container awareness được xác minh.
- [ ] Runtime.availableProcessors() được ghi nhận trong container.
- [ ] GC/JIT/ForkJoinPool/executor parallelism phù hợp CPU budget.
- [ ] Không tăng worker/GC threads khi chưa đo contention.
- [ ] Request/limit được thử dưới node contention, không chỉ node rảnh.
- [ ] Database/HTTP pool được kiểm tra trước khi tăng CPU.
- [ ] Có canary, rollback và theo dõi sau thay đổi.

CPU request giúp scheduler đặt workload và quyết định trọng số tương đối khi tranh chấp; CPU limit thường tạo quota cgroup giới hạn CPU time theo period. Quota có thể làm JVM bị throttled dù node còn CPU rảnh, đặc biệt khi nhiều thread tiêu thụ budget song song. Để chọn cấu hình ổn định, cần đo request/limit, cgroup throttling, node pressure và latency cùng lúc, rồi xác minh JVM container awareness cùng parallelism của GC, JIT và executor.
