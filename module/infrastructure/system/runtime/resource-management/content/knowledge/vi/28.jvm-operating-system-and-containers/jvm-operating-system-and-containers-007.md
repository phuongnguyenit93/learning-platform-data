# Đọc chỉ số cgroup phù hợp với phiên bản môi trường triển khai

## 1. Vì sao phải đọc đúng chỉ số cgroup?

JVM chạy trong container vẫn chịu giới hạn do Linux kernel và runtime áp dụng. Các giới hạn này có thể bao gồm CPU time, tập CPU được phép chạy, memory, swap, số process/thread và I/O. JVM có thể nhìn thấy một số giới hạn qua cơ chế container awareness, nhưng ứng dụng và công cụ vận hành vẫn cần đọc đúng cgroup để xác nhận tài nguyên thực sự được cấp.

Nếu chỉ nhìn heap hoặc số CPU mà JVM báo cáo, có thể bỏ sót các tình huống:

- Heap còn trống nhưng container sắp chạm memory limit do direct memory, thread stack, metaspace, native allocation hoặc page cache.
- CPU usage trung bình thấp nhưng process bị throttling theo quota trong các khoảng ngắn, làm latency tăng.
- JVM báo nhiều processor hơn số CPU quota thực tế có thể dùng.
- Container không bị OOM trong heap nhưng bị kernel OOM kill vì tổng memory của cgroup vượt giới hạn.
- Một container con nhìn thấy limit ở cgroup hiện tại, trong khi cgroup cha hoặc pod có giới hạn chặt hơn.
- Metrics của hệ điều hành, JVM, Docker và Kubernetes đo các phạm vi khác nhau.

cgroup (control groups) là cơ chế Linux dùng để tổ chức process thành nhóm và áp dụng giới hạn hoặc accounting tài nguyên. Phiên bản cgroup v1 và v2 có cấu trúc file, tên metric và một số semantics khác nhau. Không thể lấy tên file của v2 rồi giả định chúng luôn tồn tại trên v1.

Bài học này tập trung vào cách xác định cgroup version và mount path, đọc CPU/memory/PID/I/O metrics, đối chiếu với JVM và container runtime, rồi dùng các số liệu đó để chẩn đoán saturation hoặc memory pressure.

## 2. Phân biệt metric process, JVM và cgroup

Ba lớp đo lường trả lời những câu hỏi khác nhau.

| Phạm vi | Ví dụ | Câu hỏi được trả lời |
|---|---|---|
| JVM | Heap used, non-heap, GC, thread count, BufferPoolMXBean | JVM đang dùng những tài nguyên nào mà nó quản lý hoặc quan sát được? |
| Process | RSS, virtual memory, CPU time, file descriptors | Process Java đang chiếm bao nhiêu tài nguyên ở mức hệ điều hành? |
| cgroup | memory.current, memory.max, cpu.stat, pids.current | Nhóm process/container bị tính tài nguyên và bị giới hạn như thế nào? |
| Node/host | CPU tổng, RAM, pressure, disk/network | Máy chủ hoặc node đang chịu tải gì từ tất cả workload? |

Không cộng hoặc so sánh trực tiếp các con số nếu chưa xác định phạm vi.

Ví dụ, heap used chỉ phản ánh phần heap đang được sử dụng theo cách JVM báo cáo. RSS của process bao gồm các trang resident thuộc process, có thể gồm heap, native memory, mapped pages và shared pages theo cách kernel tính. memory.current của cgroup có thể bao gồm memory được tính cho các process trong cgroup và descendants, cùng một số loại page cache/kernel memory theo cấu hình kernel.

Do đó:

- Heap used nhỏ không chứng minh container còn nhiều memory.
- RSS của một process không nhất thiết bằng memory.current của cgroup.
- memory.current không phải tổng heap của các JVM trong container.
- CPU usage của JVM không cho biết toàn bộ cgroup có bị quota hoặc ancestor limit khống chế hay không.

Khi chẩn đoán, hãy đặt các metric cạnh nhau theo cùng khoảng thời gian và ghi rõ đơn vị, phạm vi, thời điểm lấy mẫu.

## 3. Xác định cgroup version và hierarchy

### 3.1. Đọc /proc/self/cgroup

File /proc/self/cgroup mô tả process hiện tại thuộc cgroup path nào trong từng hierarchy.

Ví dụ dạng cgroup v2:

    0::/system.slice/my-service.service

Dòng có hierarchy ID 0 và controller list rỗng thường biểu thị unified hierarchy của cgroup v2.

Ví dụ dạng cgroup v1:

    5:cpu,cpuacct:/docker/abc123
    4:memory:/docker/abc123
    7:pids:/docker/abc123

Trong cgroup v1, mỗi controller hoặc nhóm controller có thể được mount ở hierarchy riêng. CPU, memory và pids vì vậy có thể có path hoặc mount point khác nhau.

Một số hệ thống dùng hybrid mode, trong đó một số controller chạy v1 và một số controller chạy v2. Không kết luận version chỉ từ một file metric xuất hiện hoặc không xuất hiện.

Có thể kiểm tra trong shell Linux:

    cat /proc/self/cgroup

Lệnh này phải chạy trong đúng container/process namespace cần điều tra. Đọc từ host có thể trả về hierarchy path khác với path nhìn thấy bên trong container.

### 3.2. Đọc mount information

/proc/self/cgroup cho biết cgroup path, còn /proc/self/mountinfo cho biết filesystem cgroup được mount ở đâu và mount root là gì.

Có thể tìm các dòng liên quan:

    grep -E ' - cgroup2? ' /proc/self/mountinfo

Hoặc dùng findmnt nếu môi trường có cài:

    findmnt -t cgroup,cgroup2

Với cgroup v2, filesystem type thường là cgroup2. Với v1, filesystem type là cgroup và phần mount options/super options cho biết controller nào được gắn.

Không mặc định mọi hệ thống đều mount tại /sys/fs/cgroup. Runtime, systemd, Kubernetes, cgroup namespace và cấu hình delegation có thể làm mount point hoặc mount root khác nhau.

### 3.3. Kết hợp cgroup path với mount root

Khi tìm file metric:

1. Lấy path của controller từ /proc/self/cgroup.
2. Tìm mount tương ứng trong /proc/self/mountinfo.
3. Đọc mount root và mount point của filesystem đó.
4. Ánh xạ phần path thuộc hierarchy vào mount point.
5. Xác minh file thực sự tồn tại trước khi đọc.
6. Kiểm tra các cgroup cha nếu cần hiểu giới hạn kế thừa.

Nếu mount root không phải /, không thể nối nguyên văn cgroup path vào mount point. Phải loại bỏ phần hierarchy prefix tương ứng với mount root trước khi ghép. Trong cgroup namespace, process có thể nhìn thấy một subtree như thể nó là root; path trong namespace có thể khác path host.

### 3.4. Kiểm tra cả cgroup cha

Giới hạn có thể được đặt ở cgroup cha, ví dụ pod, slice hoặc workload group. Một container con có thể có memory.max là max nhưng vẫn chịu memory.max hữu hạn từ ancestor.

Khi điều tra capacity, không chỉ đọc leaf cgroup. Hãy đi lên các ancestor mà process có thể quan sát để tìm giới hạn chặt nhất. Một số mount namespace không cho phép nhìn toàn bộ host hierarchy; ghi nhận giới hạn quan sát được và dùng metrics từ runtime/orchestrator để bổ sung.

## 4. Đọc CPU metrics trong cgroup v2

### 4.1. cpu.max: quota và period

File cpu.max có hai trường:

    quota period

Ví dụ:

    150000 100000

Quota và period được tính bằng microsecond. Tỷ lệ quota/period biểu thị lượng CPU time trung bình tối đa tương đương số core mà cgroup có thể dùng trong chu kỳ.

\[
C_{\text{quota}} = \frac{\text{quota}}{\text{period}}
\]

Với ví dụ trên:

\[
C_{\text{quota}} = \frac{150000}{100000} = 1.5
\]

Cgroup có thể dùng trung bình tối đa khoảng 1,5 CPU core theo quota, dù cpuset có thể cho phép chạy trên nhiều CPU hơn.

Nếu trường quota là max, controller không áp quota CPU cứng ở cgroup đó. Điều này không có nghĩa workload không bị giới hạn bởi cpuset, ancestor quota hoặc tranh chấp CPU trên node.

### 4.2. cpu.stat: usage và throttling

cpu.stat trong cgroup v2 thường có các trường như:

- usage_usec: tổng CPU time được sử dụng.
- user_usec: CPU time ở user mode.
- system_usec: CPU time ở kernel mode.
- nr_periods: số chu kỳ quota đã trôi qua.
- nr_throttled: số chu kỳ bị throttling.
- throttled_usec: tổng thời gian throttling được ghi nhận.

Tên trường có thể phụ thuộc kernel/controller version. Đọc nội dung file thực tế trước khi viết parser.

Ví dụ:

    cat /sys/fs/cgroup/cpu.stat

Lấy hai mẫu cách nhau một khoảng thời gian để tính delta. Tỷ lệ chu kỳ bị throttling có thể ước lượng:

\[
R_{\text{throttled}} =
\frac{\Delta nr_{\text{throttled}}}
{\Delta nr_{\text{periods}}}
\]

Đây là tỷ lệ chu kỳ có throttling, không phải tỷ lệ CPU capacity bị mất. Cần đọc thêm delta throttled_usec, usage_usec và latency của workload. Không diễn giải tỷ lệ này như phần trăm CPU utilization.

### 4.3. cpu.weight và cpu.max khác nhau

cpu.weight là trọng số chia sẻ CPU tương đối giữa các cgroup khi tranh chấp. Nó không phải hard cap theo số core. cpu.max mới biểu diễn quota/period giới hạn CPU time.

Nếu cgroup có cpu.max là max nhưng cpu.weight thấp, workload vẫn có thể nhận ít CPU hơn khi node bận. Nếu node nhàn rỗi, workload có thể dùng nhiều CPU hơn tùy các giới hạn khác.

### 4.4. cpuset.cpus.effective

Nếu cpuset controller được bật và expose, cpuset.cpus.effective liệt kê các CPU mà cgroup thực sự được phép chạy trên đó, sau khi tính ràng buộc từ hierarchy. File có thể không tồn tại nếu controller chưa được bật hoặc không được mount trong namespace hiện tại.

Ví dụ:

    cat /sys/fs/cgroup/cpuset.cpus.effective

Giá trị có thể là danh sách hoặc range như 0-3,8-9. Đếm số CPU trong tập này để biết giới hạn placement. Số CPU khả dụng hiệu dụng thường bị giới hạn bởi cả cpuset và quota:

\[
C_{\text{effective}} \le
\min(C_{\text{cpuset}}, C_{\text{quota}})
\]

Nếu quota không giới hạn, dùng cpuset làm giới hạn placement và vẫn xem CPU contention/weight. Ancestor có thể đặt quota chặt hơn.

## 5. Đọc CPU metrics trong cgroup v1

### 5.1. cpu.cfs_quota_us và cpu.cfs_period_us

Trong cgroup v1, controller cpu thường cung cấp:

- cpu.cfs_quota_us: quota CPU time trong mỗi period.
- cpu.cfs_period_us: thời gian của một period.
- cpu.shares: trọng số chia sẻ CPU tương đối.
- cpu.stat: số period và số lần throttling.

Ví dụ:

    cat cpu.cfs_quota_us
    cat cpu.cfs_period_us

Nếu quota là -1, cgroup không có CFS quota hard limit tại hierarchy đó. Nếu quota dương:

\[
C_{\text{quota}} =
\frac{\text{cpu.cfs\_quota\_us}}
{\text{cpu.cfs\_period\_us}}
\]

cpu.shares là trọng số tương đối khi tranh chấp CPU, không thể chuyển trực tiếp thành số core được bảo đảm.

### 5.2. cpu.stat và cpuacct

cpu.stat trong v1 thường có nr_periods, nr_throttled và throttled_time. throttled_time thường được tính bằng nanosecond, khác đơn vị throttled_usec trong cgroup v2.

Controller cpuacct cung cấp số liệu accounting như cpuacct.usage, thường tính bằng nanosecond CPU time tích lũy. Có thể lấy delta để tính số core trung bình đã dùng trong một khoảng:

\[
C_{\text{used}} =
\frac{\Delta CPU_{\text{time}}}
{\Delta t_{\text{wall}}}
\]

Hai đại lượng phải đổi về cùng đơn vị thời gian. Kết quả có thể lớn hơn 1 nếu process dùng nhiều core đồng thời.

### 5.3. cpuset.cpus

Trong cgroup v1, cpuset.cpus cho biết tập CPU được gán cho cgroup; kiểm tra cả ancestor và effective configuration nếu hệ thống cung cấp. Đừng dùng cpu.shares như thể nó là cpuset hoặc hard quota.

## 6. Đọc memory metrics trong cgroup v2

### 6.1. memory.current và memory.max

memory.current biểu thị lượng memory hiện đang được tính cho cgroup và descendants. memory.max là giới hạn cứng; giá trị max biểu thị không có hard limit ở cgroup đó.

Ví dụ:

    cat /sys/fs/cgroup/memory.current
    cat /sys/fs/cgroup/memory.max

Headroom ở mức cgroup có thể ước lượng:

\[
M_{\text{headroom}} =
M_{\text{max}} - M_{\text{current}}
\]

Chỉ dùng phép trừ khi memory.max là số hữu hạn và hai metric thuộc cùng cgroup/hierarchy. Nếu memory.max là max, cần tìm ancestor hoặc giới hạn từ orchestrator.

memory.current không chỉ là Java heap. Nó có thể bao gồm anonymous memory, file cache và các loại memory khác được kernel charge cho cgroup. Đọc memory.stat để hiểu thành phần.

### 6.2. memory.high và reclaim pressure

memory.high là ngưỡng áp lực mềm. Khi cgroup vượt ngưỡng này, kernel có thể reclaim memory và throttle allocation để điều tiết. Đây không giống hard limit memory.max.

Một workload có thể chưa chạm memory.max nhưng latency đã tăng vì memory.high gây reclaim pressure. Theo dõi memory.events và memory.pressure cùng latency để phân biệt tình trạng này.

### 6.3. memory.stat: thành phần memory

memory.stat cung cấp các thành phần accounting. Một số trường thường gặp gồm:

- anon: anonymous memory.
- file: file-backed memory và page cache theo accounting kernel.
- kernel: kernel memory được tính cho cgroup.
- slab: một phần memory slab.
- sock: memory liên quan socket trong các kernel hỗ trợ.
- file_mapped: file-backed pages đang được map.
- inactive_file/active_file và inactive_anon/active_anon.

Tên và tập trường có thể thay đổi theo kernel. Không giả định mọi trường đều có trên mọi node. Tổng các trường con không phải lúc nào cũng cộng đơn giản thành memory.current vì có quan hệ phân cấp và cách accounting riêng.

### 6.4. memory.events và OOM

memory.events cung cấp các counter như:

- low: số lần vượt ngưỡng low.
- high: số lần chạm memory.high.
- max: số lần chạm memory.max.
- oom: số lần cgroup rơi vào tình trạng OOM.
- oom_kill: số process bị OOM killer kết thúc.
- oom_group_kill: số lần group OOM kill nếu kernel hỗ trợ.

Ví dụ:

    cat /sys/fs/cgroup/memory.events

Đây là counter tích lũy. Lấy delta qua thời gian để biết sự kiện mới phát sinh; không kết luận chỉ từ giá trị khác 0 sau nhiều ngày chạy.

memory.events có thể phản ánh event ở cgroup và descendants theo semantics của kernel; memory.events.local (nếu có) giới hạn phạm vi local. Đọc đúng file và ghi rõ phạm vi khi xây dashboard.

### 6.5. Swap

cgroup v2 có thể cung cấp memory.swap.current và memory.swap.max. Chúng cho biết swap đang được charge và giới hạn swap của cgroup. Không phải môi trường nào cũng cho phép swap; memory.swap.max có thể là max hoặc 0 tùy cấu hình.

Nếu swap hoạt động, latency có thể tăng mạnh khi page bị đưa ra/vào swap. Đối chiếu swap metrics với memory pressure và latency, không chỉ nhìn memory.current.

## 7. Đọc memory metrics trong cgroup v1

### 7.1. memory.usage_in_bytes và memory.limit_in_bytes

Trong cgroup v1, các file thường gặp:

- memory.usage_in_bytes: lượng memory đang được charge.
- memory.limit_in_bytes: giới hạn memory.
- memory.failcnt: số lần charge thất bại do limit.
- memory.stat: phân rã memory theo loại.
- memory.memsw.usage_in_bytes và memory.memsw.limit_in_bytes: memory cộng swap nếu controller memsw được bật.

Ví dụ:

    cat memory.usage_in_bytes
    cat memory.limit_in_bytes
    cat memory.failcnt

memory.usage_in_bytes có thể là số liệu accounting gần đúng do cách kernel cập nhật per-CPU counters. Đọc xu hướng và đối chiếu memory.stat thay vì coi một mẫu đơn lẻ là số tuyệt đối chính xác.

Một số hệ thống dùng giá trị rất lớn làm sentinel cho unlimited trong memory.limit_in_bytes. Không diễn giải một giá trị cực lớn như giới hạn thực tế mà không kiểm tra cấu hình và ancestor.

### 7.2. memory.stat và cache

memory.stat trong v1 thường có các trường như cache, rss, mapped_file, pgfault, pgmajfault và một số loại inactive/active pages. Tên và ý nghĩa chi tiết phụ thuộc kernel và phiên bản controller.

Không so sánh trực tiếp trường rss của cgroup v1 với memory.current của v2 như hai metric tương đương. memory.current bao quát phạm vi accounting khác.

### 7.3. Fail count và OOM evidence

memory.failcnt tăng cho biết charge đã chạm giới hạn trong accounting của controller. Nó không đồng nghĩa mọi lần đều có process bị kill. Kết hợp với kernel logs, container state, exit code và orchestrator events để xác nhận OOM kill.

Khi container khởi động lại, counter có thể reset theo vòng đời cgroup mới. Ghi nhận container ID/pod UID cùng metric để không nối nhầm hai vòng đời.

## 8. Đọc PID và thread limits

### 8.1. pids.current và pids.max

Controller pids giới hạn số task trong cgroup. Trong Linux, thread cũng được tính vào số task theo semantics của pids controller, vì vậy một JVM có nhiều platform thread có thể tiến gần pids.max dù số process nhìn thấy ít.

Trong cgroup v2 thường có:

    cat /sys/fs/cgroup/pids.current
    cat /sys/fs/cgroup/pids.max

Trong cgroup v1, controller pids cũng có các file pids.current và pids.max khi được mount.

Nếu pids.current tiến sát pids.max, tạo thread hoặc process mới có thể thất bại. JVM có thể báo lỗi tạo native thread, trong khi heap vẫn còn nhiều. Kiểm tra thread count của JVM, số process phụ và limit của ancestor.

### 8.2. Phân biệt giới hạn pids với giới hạn thread của JVM

JVM có thể gặp lỗi tạo thread vì:

- pids.max của cgroup.
- ulimit hoặc RLIMIT_NPROC.
- Bộ nhớ native không đủ cho thread stack.
- Address space hoặc kernel limit.
- Thiết lập thread của ứng dụng tăng không kiểm soát.

Không quy mọi lỗi unable to create native thread cho pids.max. Đọc đồng thời cgroup pids, process limits và memory/stack usage.

## 9. Đọc I/O metrics khi controller hỗ trợ

### 9.1. cgroup v2 io.stat

io.stat có thể cung cấp accounting I/O theo thiết bị, thường gồm major:minor và các trường như rbytes, wbytes, rios, wios, dbytes, dios.

Ví dụ:

    cat /sys/fs/cgroup/io.stat

Các giá trị cho biết byte và số thao tác đọc/ghi được tính cho cgroup theo thiết bị. Lấy delta qua thời gian để tính throughput. Cách diễn giải latency I/O cần thêm metric từ block device, filesystem hoặc ứng dụng; io.stat không tự cho biết thời gian mỗi request hoàn tất.

### 9.2. cgroup v1 blkio

Trong cgroup v1, controller blkio có thể cung cấp các file như blkio.throttle.io_service_bytes, blkio.throttle.io_serviced và các số liệu service time/wait tùy cấu hình kernel.

Không giả định mọi hệ thống đều bật throttle hoặc cung cấp cùng tập file. Kiểm tra mount/controller và đọc file thực tế.

### 9.3. I/O pressure

Một ứng dụng có thể có CPU và memory headroom nhưng vẫn chậm do storage. Kết hợp I/O accounting với PSI (Pressure Stall Information) nếu kernel và cgroup mount hỗ trợ. Các file pressure thường biểu diễn thời gian task bị stall vì CPU, memory hoặc I/O.

Trên hệ thống hỗ trợ PSI, các file thường gặp là cpu.pressure, memory.pressure và io.pressure. PSI có thể tồn tại ở mức system và cgroup; xác định đúng phạm vi trước khi so sánh. Cgroup v1 hoặc kernel/build không bật tính năng này có thể không expose pressure files.

## 10. JVM container awareness theo phiên bản JDK

### 10.1. JVM cần nhận biết giới hạn container

JVM dùng thông tin hệ điều hành để chọn một số mặc định như số processor hiệu dụng và giới hạn memory cho heap. Nếu JVM không nhận biết cgroup hoặc đọc sai hierarchy, nó có thể tính theo host thay vì container.

Hệ quả có thể là:

- Garbage collector hoặc common pool giả định có quá nhiều CPU.
- Heap mặc định quá lớn so với memory limit.
- Thread pool tăng theo số processor của host.
- GC và scheduling không phù hợp với quota thực tế.

Container awareness phụ thuộc JDK distribution, update level, OS và cgroup version. Không chỉ nhìn major version rồi kết luận mọi vendor build có cùng hành vi.

### 10.2. HotSpot JDK 10 trở lên

HotSpot có container support trên Linux từ JDK 10. Trong các bản phát hành phổ biến, UseContainerSupport được bật mặc định khi nền tảng hỗ trợ, nhưng cần xác minh đúng vendor/build và flags đang chạy.

Có thể kiểm tra flags:

    java -XX:+PrintFlagsFinal -version

Tìm UseContainerSupport, ActiveProcessorCount, MaxRAMPercentage, InitialRAMPercentage và các flag liên quan. Nếu process đang chạy, dùng jcmd với PID phù hợp để xem flags và thông tin JVM:

    jcmd <pid> VM.flags
    jcmd <pid> VM.info

Ở các JDK hỗ trợ unified logging, có thể bật log container để xem JVM nhận diện cgroup:

    -Xlog:os+container=trace

Unified logging có từ JDK 9; tag và mức log cụ thể cần xác nhận với build đang chạy. Không áp dụng cú pháp này cho JDK 8.

### 10.3. HotSpot JDK 8 và các bản backport

Một số bản OpenJDK/HotSpot 8u đã backport container awareness, thường được nhắc tới từ nhánh 8u191 trở đi trên Linux x64. Tuy nhiên, nhà cung cấp có thể backport khác nhau hoặc bổ sung patch riêng. JDK 8 cũ hơn có thể chỉ nhìn host memory/CPU hoặc hỗ trợ hạn chế.

Điểm cần kiểm tra riêng là cgroup v2. Hỗ trợ container awareness ban đầu và hỗ trợ đọc unified cgroup v2 không xuất hiện đồng thời trong mọi nhánh JDK. Hỗ trợ cgroup v2 được bổ sung ở các bản phát hành/update muộn hơn và backport khác nhau theo vendor. Vì vậy, một JVM có UseContainerSupport không đồng nghĩa chắc chắn đọc đúng cpu.max hoặc memory.max trên mọi host cgroup v2. Phải kiểm tra release notes của đúng vendor/build, bật log chẩn đoán nếu có và so sánh processor/memory JVM nhận diện với cgroup files thực tế.

Vì vậy cần kiểm tra:

- Nhà cung cấp và build đầy đủ từ java -version.
- Các flag thực tế trong PrintFlagsFinal.
- Runtime.availableProcessors() từ process chạy trong container.
- JVM log hoặc VM.info nếu build hỗ trợ.
- So sánh với cgroup CPU/memory limit đã đọc trực tiếp.

Không thêm flag cũ như UseCGroupMemoryLimitForHeap một cách máy móc cho mọi JDK 8. Flag này thuộc một số bản phát hành cũ/experimental và có thể không tồn tại hoặc không còn phù hợp ở build mới.

### 10.4. ActiveProcessorCount

Một số HotSpot JDK hỗ trợ flag ActiveProcessorCount để override số processor mà JVM dùng cho sizing và một số pool nội bộ. Flag này hữu ích khi cần cấu hình có chủ đích trong môi trường có quota đặc biệt hoặc khi runtime không đọc được cgroup như mong muốn.

Không dùng override để che giấu cgroup limit sai. Chọn giá trị dựa trên quota và cpuset hiệu dụng, sau đó đo thread pool, GC, common pool và throughput. Xác minh flag có trong đúng JDK build trước khi đưa vào startup options.

## 11. Đối chiếu heap và container memory

### 11.1. Xmx không phải container memory limit

-Xmx chỉ giới hạn Java heap tối đa. Container còn phải chứa:

- Metaspace và class metadata.
- Code cache và JIT compiler data.
- Thread stack của platform threads.
- Direct ByteBuffer và native allocator.
- GC structures và JVM native structures.
- JNI/native library allocations.
- Memory-mapped files và resident pages.
- Page cache và các khoản memory khác được cgroup charge.

Do đó, đặt Xmx bằng memory.max có thể khiến container OOM trước khi heap đạt Xmx.

### 11.2. Ví dụ ngân sách memory

Giả sử memory.max của container là 2 GiB. Một cấu hình thử nghiệm có thể dành:

| Thành phần | Ngân sách minh họa |
|---|---:|
| Java heap max | 1.2 GiB |
| Metaspace/code cache/GC/JVM native | 180 MiB |
| Thread stacks | 160 MiB |
| Direct buffers và native libraries | 180 MiB |
| File-backed/kernel charges dự kiến | 80 MiB |
| Headroom | 248 MiB |
| **Tổng** | **2 GiB** |

Các con số không phải công thức mặc định. Đo actual memory.current, memory.stat, RSS, heap và direct pools dưới tải đại diện. Để headroom cho burst, GC, class loading, thread growth và hoạt động cleanup.

### 11.3. MaxRAMPercentage và heap sizing

Một số HotSpot JVM dùng MaxRAMPercentage để tính heap tối đa dựa trên lượng memory mà JVM nhận diện. Nếu container awareness hoạt động, JVM có thể dùng giới hạn container thay vì host memory; nếu không, heap có thể được tính quá lớn.

Kiểm tra giá trị thực tế bằng PrintFlagsFinal và VM.flags. Đừng chỉ nhìn giá trị cấu hình trong manifest hoặc Dockerfile. Cũng cần nhớ MaxRAMPercentage không tự tính đầy đủ ngân sách native ngoài heap.

### 11.4. Direct memory

Direct buffer pool có thể được quan sát qua BufferPoolMXBean. Tuy nhiên, không phải mọi native allocation của thư viện đều nằm trong các pool JVM này. Đối chiếu:

- BufferPoolMXBean direct/mapped.
- Metric allocator của thư viện.
- RSS process.
- memory.current và memory.stat.
- NMT nếu được bật và có phạm vi hỗ trợ.

Nếu memory.current tăng nhưng heap/direct pools ổn định, mở rộng điều tra sang native libraries, page cache, thread, socket và các process khác trong cgroup.

## 12. Kubernetes, Docker và phạm vi container

### 12.1. Requests và limits trong Kubernetes

CPU request thường ảnh hưởng tới scheduling và mức chia sẻ CPU tương đối khi tranh chấp; CPU limit được runtime/kernel thực thi qua quota nếu cấu hình hỗ trợ. Memory request chủ yếu giúp scheduler đặt pod; memory limit thường được áp dụng bằng cgroup và có thể dẫn tới OOM kill khi vượt.

Không coi CPU request là số core được bảo đảm độc quyền. Không coi memory request là hard memory cap.

### 12.2. Pod cgroup và container cgroup

Tùy phiên bản Kubernetes, runtime, cgroup driver và pod-level resource configuration, có thể tồn tại cgroup cho pod và cho từng container. Pod-level metrics có thể cộng nhiều container, trong khi process Java chỉ nằm trong một container.

Khi so sánh memory.current với JVM metrics, xác định cgroup đang đo thuộc container hay pod. Nếu pod có sidecar, memory của sidecar có thể nằm trong pod cgroup tổng nhưng không thuộc Java process.

### 12.3. Docker và công cụ hiển thị

docker stats hoặc kubectl top có ích để xem nhanh xu hướng, nhưng cách tổng hợp, sampling interval và phạm vi metric có thể khác nhau. Khi cần chẩn đoán chính xác, đọc cgroup files tương ứng và đối chiếu runtime/orchestrator.

Trong Kubernetes, dùng describe pod và events để xem OOMKilled, restart reason, resource requests/limits và scheduling. kubectl top phụ thuộc metrics pipeline và có thể trễ so với sự kiện ngắn.

### 12.4. Exit code và OOM evidence

Exit code 137 thường gợi ý process bị SIGKILL, nhưng không tự chứng minh nguyên nhân là cgroup OOM. Xem container state reason, pod events, memory.events, kernel logs nếu có quyền và trạng thái của các process trong cùng cgroup.

Một process có thể bị kill bởi operator hoặc hệ thống khác. Cần ghép nhiều bằng chứng trước khi kết luận OOM.

## 13. Quy trình đọc cgroup metrics có thể lặp lại

### 13.1. Bước 1: ghi nhận môi trường

Thu thập:

- java -version và vendor/build.
- Kernel version.
- Container runtime và orchestrator.
- Cgroup v1, v2 hay hybrid.
- Cgroup path và mount path.
- CPU/memory/pids limits ở leaf và ancestor.
- Số replica và số container trong pod nếu có.

Không ghi secret hoặc token vào log khi thu thập thông tin môi trường.

### 13.2. Bước 2: lấy baseline

Khi workload ở trạng thái bình thường, ghi:

- cpu.max hoặc quota/period của v1.
- cpuset effective.
- cpu.stat và CPU accounting.
- memory.current, memory.max, memory.high.
- memory.stat và memory.events.
- memory.swap metrics nếu có.
- pids.current/max.
- io.stat hoặc blkio metrics nếu có.
- JVM heap, non-heap, direct pools, thread count và availableProcessors.
- Process RSS và CPU time.

Ghi timestamp và sampling interval. Counter tích lũy cần được giữ ít nhất hai mẫu để tính delta.

### 13.3. Bước 3: lấy mẫu trong tải

Lấy mẫu ở các giai đoạn:

1. Nhàn rỗi.
2. Tải bình thường.
3. Peak load.
4. Burst.
5. Downstream chậm.
6. Sau khi tải giảm và queue drain.

So sánh delta usage, throttling, OOM events, memory pressure và latency. Một mẫu duy nhất không đủ để phân biệt giới hạn cấu hình với xu hướng tăng.

### 13.4. Bước 4: đối chiếu các lớp

Nếu CPU latency tăng:

- So sánh cpu.stat throttling delta.
- Kiểm tra cpu.max/cpu.cfs quota và cpuset.
- Xem ancestor quota và cpu.weight.
- So sánh process CPU time, JVM thread states và host contention.
- Đối chiếu CPU throttling với request latency.

Nếu memory pressure tăng:

- So sánh memory.current với memory.max và memory.high.
- Đọc memory.events delta.
- Phân rã memory.stat.
- Đối chiếu heap, direct pools, RSS và số thread.
- Kiểm tra ancestor/pod cgroup và sidecar.

Nếu không tạo được thread:

- Kiểm tra pids.current/max.
- Kiểm tra RLIMIT_NPROC và process count.
- Kiểm tra native memory và stack allocation.
- Kiểm tra thread count và thread dump của JVM.

### 13.5. Bước 5: xác nhận sau thay đổi

Sau khi thay đổi Xmx, MaxRAMPercentage, CPU quota, worker count hoặc thread pool:

- Xác nhận JVM nhận đúng processor/memory limit.
- Kiểm tra memory.current không tiến sát hard limit trong peak.
- Kiểm tra throttling và latency.
- Kiểm tra GC pause và allocation pressure.
- Kiểm tra OOM/failcnt counters.
- Kiểm tra thread creation và pids headroom.
- Chạy lại cùng workload để so sánh.

Không chỉ xác nhận manifest đã thay đổi. Cần xác nhận cgroup thực tế và JVM process đang chạy nhận được giới hạn mong muốn.

## 14. Ví dụ chẩn đoán CPU throttling

Một API chạy trong container có CPU quota tương đương 1,5 core và cpuset cho phép 4 CPU. JVM báo availableProcessors là 2. Khi peak traffic, CPU usage trung bình quanh 1,4 core nhưng p99 latency tăng mạnh.

Nhóm lấy hai mẫu cpu.stat và thấy nr_throttled cùng throttled_usec tăng nhanh trong peak. cpu.max cho thấy quota/period = 1,5. cpuset không phải giới hạn chặt hơn. Điều này cho thấy process có thể chạy song song trên nhiều CPU nhưng bị giới hạn tổng CPU time theo quota.

Nhóm kiểm tra thêm:

- Worker count và common pool parallelism.
- CPU-bound task trong request path.
- Queue wait và executor active count.
- CPU usage của sidecar hoặc process khác trong cùng cgroup.
- CPU quota của ancestor.

Sau thử nghiệm, họ giảm concurrency của background worker và chuyển một số công việc nặng sang queue nền có giới hạn. Request p99 cải thiện dù tổng CPU quota không đổi. Nếu cần tăng quota, nhóm phải xác minh node capacity và giới hạn workload khác trước khi thay đổi.

Các số liệu là minh họa. Một tỷ lệ throttling cao không tự chứng minh CPU quota là nguyên nhân duy nhất; cần đối chiếu host contention, lock, GC và dependency latency.

## 15. Ví dụ chẩn đoán memory pressure và OOM

Một Java service có Xmx 1,4 GiB trong container memory limit 2 GiB. Heap dashboard hiển thị khoảng 900 MiB sau GC, nhưng container restart với trạng thái OOMKilled.

Nhóm kiểm tra memory.current và thấy usage tiến sát memory.max. memory.events có delta oom_kill. memory.stat cho thấy anon và file memory đều đáng kể. BufferPoolMXBean direct pool tăng, số platform thread cũng tăng so với baseline.

Điều tra tiếp phát hiện:

- Heap chưa chạm Xmx.
- Một số request giữ direct buffer lâu.
- Thread pool có số worker cao hơn dự kiến.
- File cache tăng trong giai đoạn export.
- Headroom cho native memory và burst không đủ.

Nhóm giảm background concurrency, đặt byte budget cho buffer, giới hạn thread pool và điều chỉnh Xmx sau khi đo lại native footprint. Sau thử nghiệm, memory.current giữ khoảng cách an toàn với memory.max và không còn tăng oom_kill counter trong workload tương đương.

Bài học là heap usage đơn lẻ không thể giải thích toàn bộ memory pressure của container. Cần dùng cgroup memory accounting cùng JVM và process metrics.

## 16. Những lỗi đọc metric thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Giả định mọi hệ thống dùng cgroup v2 | Nhiều môi trường vẫn dùng v1 hoặc hybrid | Đọc /proc/self/cgroup và mountinfo |
| Hardcode /sys/fs/cgroup | Mount point và namespace có thể khác | Resolve từ mountinfo và controller path |
| Chỉ đọc leaf cgroup | Ancestor có thể đặt limit chặt hơn | Kiểm tra hierarchy cha |
| Coi cpu.shares/cpu.weight là core limit | Đây là trọng số chia sẻ | Đọc quota/period và cpuset |
| Coi quota là số CPU được pin | Quota giới hạn CPU time, cpuset giới hạn placement | Đọc cả cpu.max và cpuset |
| Chỉ xem CPU utilization | Có thể bỏ sót throttling theo chu kỳ | Đọc cpu.stat delta |
| Coi memory.current là heap | Nó tính nhiều loại memory của cgroup | Đối chiếu memory.stat, JVM và RSS |
| Đặt Xmx bằng memory.max | Native memory và overhead có thể gây OOM | Dành budget ngoài heap và headroom |
| Coi memory.high là hard limit | Nó kích hoạt reclaim/throttle, semantics khác memory.max | Theo dõi high events và pressure |
| So sánh trực tiếp v1 usage với v2 current | Semantics/accounting khác nhau | Ghi version và metric definition |
| Coi exit 137 luôn là OOM | SIGKILL có thể do nguyên nhân khác | Kiểm tra events, OOM counters và runtime state |
| Coi availableProcessors luôn đúng | JVM build hoặc container awareness có thể khác | So sánh với cgroup và flags thực tế |
| Chỉ dùng kubectl top | Sampling và phạm vi tổng hợp có thể che sự kiện ngắn | Đọc cgroup files và events |
| Không tính sidecar/pod scope | Pod cgroup có thể bao gồm nhiều container | Xác định đúng cgroup level |

## 17. Checklist đọc cgroup trước khi điều chỉnh JVM

- [ ] Ghi nhận JDK vendor, build, kernel và container runtime.
- [ ] Xác định cgroup v1, v2 hay hybrid từ /proc/self/cgroup và mountinfo.
- [ ] Resolve đúng mount point và controller path.
- [ ] Kiểm tra cgroup leaf và ancestor.
- [ ] Đọc CPU quota/period, weight và cpuset.
- [ ] Lấy delta cpu.stat để nhận biết throttling.
- [ ] Đọc memory.current/max/high và memory.stat trên v2.
- [ ] Đọc memory.usage_in_bytes/limit_in_bytes/failcnt trên v1.
- [ ] Đọc memory.events hoặc failcnt/OOM evidence theo version.
- [ ] Kiểm tra swap, pids và I/O controller nếu được bật.
- [ ] Đối chiếu JVM heap/non-heap/direct pool/thread count với process RSS và cgroup memory.
- [ ] Xác minh UseContainerSupport và processor count thực tế của JVM.
- [ ] Không đặt Xmx bằng toàn bộ container memory limit.
- [ ] Tính memory của sidecar và pod scope khi phù hợp.
- [ ] Lấy mẫu nhiều thời điểm và dùng delta cho counter tích lũy.
- [ ] Xác nhận lại cgroup và JVM metrics sau mọi thay đổi cấu hình.

## 18. Kết luận

Đọc cgroup đúng phiên bản giúp hiểu giới hạn mà Linux thực sự áp dụng cho JVM trong container. cgroup v1 và v2 có cấu trúc, tên file và semantics khác nhau; hybrid mode, mount namespace và ancestor limits khiến việc hardcode path dễ dẫn tới kết luận sai.

Quy trình đáng tin cậy là:

1. Xác định cgroup version và mount path từ process đang chạy.
2. Đọc controller tương ứng cho CPU, memory, pids và I/O.
3. Kiểm tra cả cgroup cha để tìm giới hạn kế thừa.
4. Dùng delta của counter để phát hiện throttling, pressure và OOM events.
5. Đối chiếu cgroup với JVM flags, heap, direct buffers, thread và process RSS.
6. Xác nhận container awareness theo đúng JDK vendor/build.
7. Kiểm thử dưới tải và xác nhận runtime nhận đúng giới hạn sau thay đổi.

Không có một metric JVM đơn lẻ nào đại diện cho toàn bộ tài nguyên container. Khi hiểu đúng phạm vi và phiên bản của từng chỉ số, nhóm vận hành có thể phân biệt CPU throttling, heap pressure, native memory growth và giới hạn cgroup trước khi chúng biến thành lỗi phục vụ.
