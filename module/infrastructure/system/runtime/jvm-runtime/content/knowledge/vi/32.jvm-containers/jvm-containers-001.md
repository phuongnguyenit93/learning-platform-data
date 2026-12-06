# Cgroup, CPU quota và giới hạn tài nguyên mà JVM nhận biết

## 1. Vì sao phải hiểu tài nguyên của container?

Một JVM chạy trong container vẫn là một tiến trình được hệ điều hành lập lịch và cấp phát bộ nhớ. Container tạo ra ranh giới tài nguyên bằng cgroup, namespace và các chính sách của runtime/orchestrator. Vì vậy, JVM có thể chạy trên host 64 CPU nhưng chỉ được cấp một phần năng lực CPU và một giới hạn bộ nhớ nhỏ hơn nhiều.

Nếu JVM không nhận biết đúng giới hạn này, nó có thể:

- Chọn heap tối đa quá lớn so với memory limit.
- Tạo số worker hoặc compiler thread dựa trên số CPU của host thay vì CPU quota của container.
- Bị CPU throttling dù host vẫn còn CPU nhàn rỗi.
- Không tạo được platform thread do PID/thread limit.
- Bị kernel/container runtime kết thúc vì vượt memory limit mà không kịp ném Java OutOfMemoryError.

**Cgroup** (control group) là cơ chế của Linux để tổ chức và giới hạn tài nguyên cho một nhóm process/task. JVM có thể đọc một số thông tin cgroup để điều chỉnh ergonomics, chẳng hạn số processor khả dụng và RAM dùng để tính heap size. Mức hỗ trợ phụ thuộc JDK, vendor, hệ điều hành và phiên bản cgroup.

Phạm vi bài học gồm CPU quota, CPU set, memory limit, PID/thread limit, cách HotSpot nhận biết container và cách xác minh JVM thực tế đang nhìn thấy những giới hạn nào.

## 2. Container không phải một máy có CPU và RAM riêng

Container thường chia sẻ kernel với host. Cgroup áp chính sách tài nguyên lên các process trong một nhóm; namespace cô lập cách process nhìn thấy PID, mount, network và một số tài nguyên khác.

~~~mermaid
flowchart TD
    H[Linux host: CPU va RAM vat ly] --> CG[Cgroup hierarchy]
    CG --> C1[Container A]
    CG --> C2[Container B]
    C1 --> J1[JVM A]
    C2 --> J2[JVM B]
    J1 --> L1[CPU quota, cpuset, memory limit]
    J2 --> L2[CPU quota, cpuset, memory limit]
~~~

Hai JVM trên cùng host có thể nhìn thấy các giới hạn khác nhau. Ngoài giới hạn trực tiếp của container, cgroup cha hoặc quota của pod có thể tiếp tục giới hạn tổng tài nguyên.

Một container không nhất thiết có một bộ CPU/RAM vật lý riêng. Nó có một phạm vi tài nguyên được phép sử dụng theo cấu hình cgroup và chính sách của nền tảng.

## 3. Cgroup v1 và cgroup v2

Linux có hai thế hệ cgroup thường gặp:

- **cgroup v1:** các controller như CPU, memory và pids có thể được mount ở các hierarchy riêng.
- **cgroup v2:** dùng một hierarchy thống nhất, các controller được quản lý trong cây cgroup thống nhất.

Tên file, vị trí mount và cách biểu diễn metric khác nhau. Không nên giả định mọi container đều có cùng đường dẫn như /sys/fs/cgroup/cpu.max.

Để xác định môi trường, có thể xem:

~~~bash
cat /proc/self/cgroup
cat /proc/self/mountinfo
~~~

Hai file này cho biết process hiện tại thuộc cgroup nào và các cgroup filesystem được mount ra sao. Trong container, đường dẫn có thể đã được namespace hoặc runtime điều chỉnh.

### 3.1. Các controller quan trọng với JVM

| Controller | Tài nguyên | Ảnh hưởng tới JVM |
|---|---|---|
| cpu | CPU bandwidth và phân phối CPU | CPU quota, throttling, mức CPU tương đối |
| cpuset | Tập CPU được phép chạy | Giới hạn CPU cụ thể mà task có thể được lập lịch |
| memory | Bộ nhớ tính cho cgroup | Memory limit, reclaim và OOM kill |
| pids | Số task trong cgroup | Giới hạn process và thread ở kernel |

JVM không tự quản lý mọi controller hoặc mọi chính sách của container. Nó chỉ có thể điều chỉnh theo thông tin mà runtime/JDK hỗ trợ và đọc được.

## 4. CPU quota: giới hạn thời gian CPU

CPU quota giới hạn lượng CPU time mà một cgroup có thể tiêu thụ trong một chu kỳ. Nó thường được biểu diễn bằng quota và period.

### 4.1. Cgroup v2: cpu.max

File cpu.max có dạng:

~~~text
quota period
~~~

Ví dụ:

~~~bash
cat /sys/fs/cgroup/cpu.max
~~~

Đầu ra giả định:

~~~text
150000 100000
~~~

Ý nghĩa:

- Quota: 150.000 microsecond CPU time.
- Period: 100.000 microsecond wall-clock.
- Mức CPU trung bình được cấp: 150.000 / 100.000 = 1,5 CPU.

Nếu quota là max, cgroup không có quota CPU hard limit ở cấp đó. Cgroup cha vẫn có thể đặt giới hạn.

### 4.2. Cgroup v1: CFS quota và period

Trong cgroup v1, các file thường gặp:

- cpu.cfs_quota_us: quota CPU theo microsecond.
- cpu.cfs_period_us: độ dài period theo microsecond.
- cpu.stat: thống kê usage và throttling.

Ví dụ:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.stat
~~~

Nếu quota là -1, controller đó không đặt quota hard limit. Đường dẫn thực tế có thể khác do hierarchy và mount.

### 4.3. Quota không phải số core vật lý

Quota 1,5 CPU không có nghĩa container sở hữu một core rưỡi riêng biệt. Cgroup có thể chạy trên nhiều CPU trong một phần của period, tiêu thụ hết quota rồi bị throttled cho đến period tiếp theo.

Ví dụ, một workload có thể chạy đồng thời trên nhiều CPU trong một khoảng ngắn rồi bị dừng tạm thời khi hết quota. Điều này có thể làm latency p95/p99 tăng dù CPU trung bình không luôn ở mức cao.

CPU quota giới hạn tổng CPU time trong chu kỳ, còn cpuset giới hạn tập CPU mà task được phép chạy. Hai loại giới hạn có thể cùng tồn tại.

## 5. CPU set và CPU weight/share

### 5.1. Cpuset: CPU nào được phép chạy?

Cpuset chỉ định tập CPU mà task được phép chạy. Trong cgroup v2, file thường dùng là:

~~~bash
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Trong cgroup v1, file thường gặp là cpuset.cpus. Giá trị có thể là dải hoặc danh sách CPU, ví dụ:

~~~text
2-5
~~~

Điều này cho biết task có thể được lập lịch trên các CPU có ID 2, 3, 4 và 5, trong phạm vi hierarchy và cấu hình hiện tại.

### 5.2. CPU weight/share: phân phối tương đối khi tranh chấp

Trong cgroup v2, cpu.weight biểu diễn trọng số tương đối giữa các cgroup anh em khi chúng cạnh tranh CPU. Trong cgroup v1, cpu.shares có vai trò tương tự.

Weight/share không phải hard cap CPU như quota. Một cgroup có weight thấp vẫn có thể sử dụng nhiều CPU khi các cgroup khác không có nhu cầu; khi có tranh chấp, trọng số ảnh hưởng cách chia năng lực.

Không được nhầm:

| Cơ chế | Câu hỏi trả lời |
|---|---|
| CPU quota | Cgroup được tiêu thụ tối đa bao nhiêu CPU time trong mỗi period? |
| Cpuset | Task được phép chạy trên những CPU nào? |
| CPU weight/share | Khi các cgroup cạnh tranh, phần CPU tương đối được phân phối ra sao? |

CPU weight/share không nên được dùng như phép đo trực tiếp số processor mà ứng dụng có thể dùng. Cách JVM diễn giải CPU shares có thay đổi theo JDK; hãy kiểm tra hành vi và flags của đúng runtime.

## 6. Đọc CPU throttling

Trong cgroup v2, cpu.stat có thể cung cấp các trường như:

- usage_usec: tổng CPU time đã sử dụng.
- user_usec và system_usec: CPU time ở user mode và kernel mode.
- nr_periods: số period đã diễn ra.
- nr_throttled: số period có throttling.
- throttled_usec: tổng thời gian bị throttled theo cách controller báo cáo.

Ví dụ:

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

Đầu ra giả định:

~~~text
usage_usec 98500000
user_usec 81200000
system_usec 17300000
nr_periods 12000
nr_throttled 3100
throttled_usec 184000000
~~~

Nếu nr_throttled và throttled_usec tăng nhanh trong lúc request latency tăng, CPU quota có thể đang giới hạn throughput. Cần so sánh delta theo cùng cửa sổ thời gian, không chỉ nhìn tổng tích lũy từ lúc container chạy.

## 7. JVM nhận biết CPU của container như thế nào?

HotSpot có cơ chế container awareness để đọc giới hạn CPU và memory trên Linux. Từ JDK 10, container support được bật mặc định trong các bản HotSpot phù hợp; một số bản JDK 8 đã backport hỗ trợ container, ví dụ các bản cập nhật từ 8u191. Cgroup v2 được hỗ trợ trong các JDK mới hơn, bắt đầu từ dòng JDK 15 trong HotSpot upstream; vendor có thể backport hoặc thay đổi chi tiết.

Vì vậy, luôn ghi nhận:

- JDK version và vendor/build.
- Cgroup v1 hay v2.
- JVM flags liên quan container.
- CPU quota và cpuset thực tế.
- Số processor mà chính JVM báo cáo.

### 7.1. UseContainerSupport

HotSpot trên Linux hỗ trợ flag:

~~~bash
-XX:+UseContainerSupport
~~~

Flag này bật container resource detection trên các runtime hỗ trợ. Trong nhiều JDK hiện đại, nó đã bật mặc định. Flag đối nghịch:

~~~bash
-XX:-UseContainerSupport
~~~

Khi tắt container support, JVM có thể dựa trên thông tin host thay vì giới hạn container cho một số phép tính ergonomics. Không nên tắt flag này tùy tiện trong container production.

### 7.2. availableProcessors()

Ứng dụng có thể xem số processor JVM hiện nhận diện:

~~~java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("JVM available processors = " + processors);
~~~

Giá trị này là số nguyên, không thể biểu diễn trực tiếp quota phân số như 1,5 CPU. Cách làm tròn và việc kết hợp quota với cpuset phụ thuộc JDK/implementation. Ví dụ quota 1,5 CPU có thể được JVM quy đổi thành số processor nguyên phù hợp cho ergonomics; không được suy ra chính xác quota chỉ từ giá trị này.

availableProcessors() cũng không phải phép đo CPU utilization. Nó cho biết số processor runtime xem là khả dụng, không cho biết CPU đang bận bao nhiêu hoặc cgroup đang bị throttled hay không.

### 7.3. ActiveProcessorCount

Có thể ghi đè số processor mà JVM dùng cho ergonomics bằng:

~~~bash
-XX:ActiveProcessorCount=2
~~~

Flag này hữu ích khi nền tảng cấp quota phân số hoặc khi cần kiểm soát số thread nội bộ của JVM/framework. Nó thay đổi cách JVM tính toán dựa trên processor count; nó không cấp thêm CPU và không thay đổi quota cgroup.

Nếu đặt quá cao, nhiều GC/JIT/application worker có thể tranh chấp CPU. Nếu đặt quá thấp, ứng dụng có thể không tận dụng hết quota. Hãy benchmark trong đúng container.

## 8. Memory limit của cgroup

CPU không phải giới hạn duy nhất. Container còn có memory controller để kiểm soát bộ nhớ được tính cho cgroup.

### 8.1. Cgroup v2

Các file thường gặp:

| File | Ý nghĩa |
|---|---|
| memory.max | Hard memory limit; giá trị max biểu thị không có giới hạn tại cấp đó |
| memory.current | Bộ nhớ hiện đang được tính cho cgroup |
| memory.high | Ngưỡng gây reclaim/throttling pressure trước hard limit nếu được cấu hình |
| memory.events | Bộ đếm sự kiện như high, max, oom, oom_kill |
| memory.swap.max | Giới hạn swap trong cgroup nếu controller hỗ trợ |

Đọc số liệu:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

### 8.2. Cgroup v1

Các file thường gặp:

- memory.limit_in_bytes: giới hạn memory.
- memory.usage_in_bytes: usage hiện tại.
- memory.failcnt: số lần chạm giới hạn theo controller.
- memory.oom_control: trạng thái/thông tin OOM controller.

Một số hệ thống dùng giá trị rất lớn làm sentinel cho “không giới hạn”. Không diễn giải một số lớn trong memory.limit_in_bytes như RAM thực sự có thể dùng.

### 8.3. Memory cgroup không đồng nghĩa Java heap

Memory cgroup tính bộ nhớ theo accounting của kernel, có thể bao gồm anonymous memory, page cache và các loại memory khác theo cấu hình kernel. Java heap chỉ là một phần.

Tổng footprint có thể gồm:

- Java heap.
- Metaspace và compressed class space.
- Platform thread stacks.
- JIT code cache và compiler structures.
- GC/runtime native structures.
- Direct buffers, mapped buffers.
- JNI/FFM và native libraries.
- Shared libraries, file mappings và page cache được tính vào cgroup.

Vì vậy, nếu memory.max là 2 GiB, không nên đặt -Xmx bằng 2 GiB. Cần dành headroom cho native memory, thread stacks, GC, code cache, direct buffers và dao động workload.

## 9. JVM sizing heap theo memory limit

HotSpot có thể dùng memory limit mà nó nhận biết để tính kích thước heap mặc định. Một số flags quan trọng:

| Flag | Mục đích |
|---|---|
| -Xms | Heap ban đầu/tối thiểu theo cấu hình |
| -Xmx | Giới hạn heap tối đa |
| -XX:MaxRAMPercentage | Tỷ lệ RAM JVM nhận biết dùng để tính heap max |
| -XX:InitialRAMPercentage | Tỷ lệ RAM dùng để tính heap ban đầu |
| -XX:MinRAMPercentage | Tỷ lệ sizing cho một số cấu hình RAM nhỏ theo quy tắc HotSpot |
| -XX:MaxMetaspaceSize | Giới hạn Metaspace |
| -XX:MaxDirectMemorySize | Giới hạn direct buffer memory do JDK quản lý |
| -Xss | Kích thước stack cho platform thread |

Ví dụ:

~~~bash
java -XX:MaxRAMPercentage=60 -jar app.jar
~~~

Flag MaxRAMPercentage ảnh hưởng heap max theo RAM mà JVM nhận biết. Nó không giới hạn tổng process memory ở 60% container limit và không đảm bảo RSS luôn thấp hơn phần trăm đó.

Giá trị mặc định của sizing flags phụ thuộc JDK và loại VM. Hãy đọc flags thực tế thay vì dựa vào giá trị nhớ từ một bản Java khác.

### 9.1. Lập ngân sách bộ nhớ

Giả sử container có memory.max là 2048 MiB. Một ngân sách minh họa:

| Nhóm | Ngân sách |
|---|---:|
| Java heap | 1200 MiB |
| Metaspace/class space | 160 MiB |
| Thread stacks | 120 MiB |
| Code cache và JIT | 100 MiB |
| GC/runtime native | 140 MiB |
| Direct/mapped/native buffers | 120 MiB |
| Native libraries và phần khác | 80 MiB |
| Headroom cho dao động/kernel accounting | 128 MiB |
| **Tổng** | **2048 MiB** |

Đây chỉ là ví dụ. Ngân sách thực tế cần dựa trên RSS/cgroup measurements, workload, số platform thread, direct memory, collector và native library.

### 9.2. Vì sao OOM kill có thể xảy ra trước Java OutOfMemoryError?

Nếu tổng memory accounting của cgroup vượt memory.max, kernel có thể kích hoạt OOM killer và kết thúc một process trong cgroup. JVM có thể không có cơ hội ném OutOfMemoryError, ghi heap dump hoặc chạy shutdown hook.

Trong Kubernetes, container có thể được báo trạng thái OOMKilled. Khi đó, cần xem memory.events, pod/container lastState, restart count và kernel/runtime logs.

## 10. PID và giới hạn số thread

Trên Linux, cgroup pids controller giới hạn số task trong cgroup. Task accounting thường tính cả thread, không chỉ process độc lập.

Trong cgroup v2:

~~~bash
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
~~~

Trong cgroup v1, file thường gặp là pids.max và pids.current trong hierarchy của pids controller.

Nếu JVM không tạo được platform thread, có thể xuất hiện lỗi:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

Nguyên nhân có thể gồm:

- Chạm pids.max hoặc giới hạn PID ở cấp cha.
- Giới hạn process/thread của user hoặc OS.
- Native memory không đủ cho stack/structures.
- Quá nhiều thread được tạo và không kết thúc.
- Container memory limit quá thấp.

Tăng -Xmx không giải quyết được PID limit; thậm chí heap lớn hơn còn làm giảm headroom cho stack và native structures.

Virtual thread không tạo một OS thread riêng cho mỗi virtual thread. Tuy vậy, carrier và các platform thread khác vẫn tiêu thụ native thread/PID quota. Hàng triệu virtual thread còn tiêu thụ heap và object state, nên không phải tài nguyên miễn phí.

## 11. Xác minh JVM thực sự nhìn thấy giới hạn nào

Không suy ra container awareness chỉ từ việc ứng dụng chạy trong Docker/Kubernetes. Hãy kiểm tra cả cgroup và JVM.

### 11.1. Kiểm tra bằng cờ và diagnostic command

Trên target JVM:

~~~bash
jcmd 18420 VM.version
jcmd 18420 VM.command_line
jcmd 18420 VM.flags -all
jcmd 18420 VM.info
~~~

Tìm các thông tin:

- UseContainerSupport có bật không.
- ActiveProcessorCount có bị override không.
- MaxRAMPercentage, InitialRAMPercentage và MaxRAM.
- Xms/Xmx và GC selection.
- Thông tin container/CPU/memory nếu VM.info của JDK đó cung cấp.

Nội dung VM.info và tên flag phụ thuộc JDK/vendor. Dùng help và flags của chính tiến trình đích.

### 11.2. In system settings lúc khởi động

Một số JDK hỗ trợ:

~~~bash
java -XshowSettings:system -version
~~~

Output có thể hiển thị container configuration như CPU quota, CPU set và memory limit. Đây là cách kiểm tra Java executable được gọi trong lệnh. Với ứng dụng đang chạy, cần xác minh executable và flags của target process.

### 11.3. Bật log container detection

Trên JDK hỗ trợ unified logging:

~~~bash
java -Xlog:os+container=trace -jar app.jar
~~~

Log ở mức trace có thể cho biết HotSpot phát hiện cgroup, đọc quota, cpuset và memory limit như thế nào. Nó có thể tạo nhiều log; chỉ bật trong cửa sổ cần điều tra và kiểm tra tag/level có hỗ trợ ở đúng JDK.

### 11.4. So sánh với Java API

Trong ứng dụng:

~~~java
Runtime runtime = Runtime.getRuntime();
System.out.println("availableProcessors="
        + runtime.availableProcessors());
System.out.println("heapMax="
        + runtime.maxMemory());
System.out.println("heapTotal="
        + runtime.totalMemory());
~~~

Các số liệu này cho biết JVM đang báo cáo processor count và heap. Chúng không trực tiếp cho biết memory.current, CPU throttling hoặc toàn bộ native memory. Hãy so sánh với cgroup files và OS metrics.

## 12. Docker và Kubernetes: request khác limit

### 12.1. Docker

Docker có thể đặt CPU quota, CPU set và memory limit khi tạo container. Ví dụ minh họa:

~~~bash
docker run --cpus=1.5 --memory=2g my-java-app
~~~

--cpus thường được triển khai qua CFS quota/period; --memory đặt giới hạn memory của container. Cấu hình thực tế phụ thuộc Docker, cgroup version và runtime.

Có thể xem cấu hình container:

~~~bash
docker inspect orders-container
docker stats orders-container
~~~

docker stats là góc nhìn tổng quan; để hiểu throttling và cgroup accounting, đọc trực tiếp controller files trong đúng namespace/hierarchy.

### 12.2. Kubernetes

Trong Kubernetes, request và limit có ý nghĩa khác nhau:

| Resource | Request | Limit |
|---|---|---|
| CPU | Lượng CPU dùng để scheduling và phân phối tương đối | Hard CPU bandwidth limit thường được triển khai bằng quota |
| Memory | Lượng memory dùng để scheduling | Hard memory limit được enforce qua cgroup; vượt giới hạn có thể dẫn đến OOM kill |

Ví dụ manifest rút gọn:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "1500m"
    memory: "2Gi"
~~~

Request CPU 500m không có nghĩa JVM chỉ được dùng 0,5 CPU nếu node còn capacity và policy cho phép. CPU limit 1500m tương ứng quota khoảng 1,5 CPU. Memory request không phải hard memory cap; memory limit mới là giới hạn enforce.

Pod có nhiều container có thể có giới hạn riêng từng container và các ràng buộc cấp pod/node. Hãy kiểm tra đúng container đang chạy JVM.

## 13. Cách diễn giải các trường hợp thường gặp

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
|---|---|---|
| JVM báo availableProcessors lớn hơn CPU quota | Container support tắt, JDK không hỗ trợ cgroup hiện tại, PID ở namespace khác hoặc runtime detection lỗi | VM.flags, VM.info, os+container log, cpu.max, cpuset |
| CPU utilization thấp nhưng latency cao | CPU quota throttling hoặc tác vụ bị chờ | cpu.stat delta, queue wait, throttled_usec |
| Host còn CPU nhưng container chậm | Quota hoặc cpuset giới hạn container | cpu.max, cpuset.cpus.effective, cpu.stat |
| Heap còn trống nhưng container OOMKilled | Native memory, direct buffers, stacks, page cache hoặc tổng cgroup usage vượt limit | memory.current/events, NMT, RSS/PSS, BufferPoolMXBean |
| JVM chọn Xmx quá lớn | Container memory không được nhận diện hoặc sizing percentage quá cao | UseContainerSupport, MaxRAMPercentage, VM.flags |
| Không tạo được platform thread | pids.max, OS limits, native memory hoặc thread leak | pids.current/max, thread count, ulimit, NMT |
| Virtual thread nhiều nhưng PID count thấp | Virtual thread chủ yếu là Java object; carrier count nhỏ hơn nhiều | Thread dump, JFR, heap metrics, carrier count |

Đây là các giả thuyết điều tra. Không kết luận chỉ từ một metric.

## 14. Quy trình chẩn đoán JVM trong container

1. **Xác định container:** pod/container ID, node, PID namespace và đúng JVM process.
2. **Ghi nhận JDK:** vendor, version, build, command line và flags.
3. **Xác định cgroup version:** xem /proc/self/cgroup và mountinfo.
4. **Đọc CPU constraints:** cpu.max hoặc CFS quota/period, cpuset, cpu.weight/shares và cpu.stat.
5. **Đọc memory constraints:** memory.max/current/events hoặc v1 memory limit/usage/failcnt.
6. **Đọc PID constraints:** pids.max/current và thread count.
7. **Xác minh JVM view:** availableProcessors, VM.info, VM.flags và container logging.
8. **So sánh heap với process/cgroup memory:** heap used/committed/max, RSS/PSS, NMT và direct buffers.
9. **Đối chiếu latency/throughput:** CPU throttling, GC pause, queue depth và thread behavior.
10. **Thay đổi một yếu tố:** CPU limit, heap percentage, thread pool hoặc native memory budget.
11. **Benchmark trong container giống production:** cùng cgroup version, quota, memory limit và workload.
12. **Thiết lập alert:** CPU throttling, memory headroom, OOM events, PID usage và JVM metrics.

Không nên chỉ chạy benchmark trên host rồi suy ra hiệu năng container. Quota, CPU placement, memory reclaim và cgroup hierarchy có thể làm hành vi khác đáng kể.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Container có 1,5 CPU nghĩa là có 1,5 core vật lý riêng | Đây là quota CPU time trung bình, không phải core vật lý riêng |
| CPU quota và cpuset là một | Quota giới hạn CPU time; cpuset giới hạn CPU được phép chạy |
| CPU shares/weight là hard cap | Đây là trọng số phân phối tương đối khi tranh chấp |
| Host còn CPU nên container không thể bị throttled | Container vẫn có thể hết quota dù host còn capacity |
| availableProcessors() cho biết CPU utilization | Nó báo processor count JVM nhận diện, không phải mức CPU đang dùng |
| JVM luôn nhận diện đúng container limits | Còn phụ thuộc JDK, vendor, cgroup version, flags và namespace |
| MaxRAMPercentage giới hạn tổng process memory | Nó dùng để tính heap max; native memory vẫn cần headroom |
| -Xmx bằng memory limit là cấu hình an toàn | Heap có thể chiếm gần hết ngân sách và để native/stack/GC thiếu memory |
| Heap dump giải thích mọi container OOM | Heap dump không mô tả toàn bộ native memory, page cache hoặc cgroup accounting |
| memory.current chỉ là Java heap | Nó là memory accounting của cgroup theo kernel, không chỉ heap |
| pids.max chỉ đếm process | Pids controller thường tính cả thread/task |
| Mỗi virtual thread tiêu thụ một PID | Virtual thread không có OS thread riêng; carrier/platform threads mới tiêu thụ native thread |
| Kubernetes request giống limit | Request phục vụ scheduling/relative allocation; limit là giới hạn enforce |

## 16. Tự kiểm tra kiến thức

1. Cgroup là gì và nó liên quan thế nào đến tài nguyên JVM?
2. Phân biệt cgroup v1 và v2 ở góc nhìn controller/filesystem.
3. Đọc cpu.max và tính quota CPU từ quota/period.
4. CPU quota khác cpuset và CPU weight/share ra sao?
5. Vì sao container có thể bị throttled dù host còn CPU?
6. HotSpot container awareness được hỗ trợ từ các dòng JDK nào và vì sao cần kiểm tra vendor/build?
7. availableProcessors() có thể và không thể cho biết điều gì về quota phân số?
8. ActiveProcessorCount thay đổi điều gì và không thay đổi điều gì?
9. Phân biệt memory.max, memory.current, memory.high và memory.events.
10. Vì sao -Xmx phải để headroom cho native memory?
11. pids.max ảnh hưởng việc tạo platform thread như thế nào?
12. Thiết kế quy trình xác minh JVM trong Kubernetes đang nhận biết đúng CPU/memory limit.

## 17. Ghi nhớ

Cgroup giới hạn tài nguyên của nhóm process trong Linux. CPU quota giới hạn CPU time theo period; cpuset giới hạn CPU được phép chạy; CPU weight/share phân phối tương đối khi tranh chấp. Memory controller giới hạn memory accounting của cgroup, còn pids controller thường tính cả thread. HotSpot container awareness có thể điều chỉnh processor count và heap ergonomics, nhưng phụ thuộc JDK/vendor, cgroup version, flags và namespace. Hãy xác minh bằng cgroup files, VM.info, VM.flags, availableProcessors() và container logs. -Xmx chỉ giới hạn heap; cần dành headroom cho Metaspace, stacks, code cache, GC, direct buffers và native libraries. Khi điều tra OOM hoặc latency trong container, đối chiếu CPU throttling, memory events, PID limits, heap metrics và process/container memory trong cùng cửa sổ thời gian.
