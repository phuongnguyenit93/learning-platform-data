# Kiểm chứng cấu hình JVM trong đúng image và giới hạn container

## 1. Vì sao phải kiểm chứng trong đúng môi trường chạy

Một cấu hình JVM có thể hoạt động trên máy phát triển nhưng sai khi chạy trong container. JVM nhìn thấy CPU và memory qua cơ chế của hệ điều hành; container runtime và orchestrator có thể giới hạn những tài nguyên đó bằng cgroup. JDK khác phiên bản hoặc vendor cũng có thể có default flag và khả năng nhận biết container khác nhau.

Kiểm chứng phải trả lời được:

- Image thực tế chứa JDK/JRE nào, phiên bản và build nào?
- Process khởi động bằng command, entrypoint và environment nào?
- JVM đã nhận những flag nào sau khi wrapper script mở rộng biến môi trường?
- JVM nhận diện memory limit, CPU quota và CPU set của container ra sao?
- Heap, native memory, thread và file descriptor có nằm trong ngân sách container không?
- Khi tải đại diện tăng, process có bị throttling, OOM kill hoặc cạn resource không?

Không kết luận từ một dòng java -version trên laptop. Cần kiểm tra đúng image digest, đúng cấu hình Pod/container và đúng process đang phục vụ request.

## 2. Image identity: kiểm tra artifact sẽ được deploy

Tag như service:latest có thể trỏ tới image khác nhau giữa hai lần deploy. Ghi nhận image digest bất biến cùng architecture trước khi kiểm chứng.

Thông tin cần lưu:

| Thành phần | Cần xác minh |
|---|---|
| Image reference | Registry, repository, tag và digest |
| Platform | Linux/Windows, amd64/arm64 |
| Base image | Distribution và version |
| Java runtime | Vendor, version, build, VM name |
| Runtime package | JRE/JDK, modules và diagnostic tools |
| Startup | ENTRYPOINT, CMD, wrapper script |
| Environment | JAVA_TOOL_OPTIONS, JDK_JAVA_OPTIONS và biến liên quan |
| Resource policy | CPU/memory request, limit, pids và ephemeral storage nếu có |

Ví dụ lấy image và digest của container trong Kubernetes:

~~~sh
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.imageID}{"\n"}{end}'
~~~

Đối chiếu imageID với image được build và phát hành. Nếu Pod dùng init container hoặc sidecar, kiểm tra riêng từng container; mỗi container có thể có image và resource limit khác nhau.

Với Docker, có thể kiểm tra cấu hình image và container:

~~~sh
docker image inspect IMAGE_REFERENCE
docker inspect CONTAINER_NAME
~~~

Không chỉ nhìn tag trong manifest. Admission controller, mutating webhook hoặc deployment template có thể thay đổi cấu hình trước khi Pod chạy. Trạng thái Pod đang chạy là bằng chứng cho cấu hình đã được áp dụng.

## 3. Kiểm tra JDK bên trong image

Chạy lệnh trong đúng image, không thay bằng JDK trên host:

~~~sh
java -version
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version
~~~

Các lệnh này giúp kiểm tra:

- Vendor và version được in bởi runtime.
- Operating system và thông tin hệ thống JVM nhìn thấy, nếu runtime hỗ trợ.
- Giá trị flag cuối cùng mà lệnh kiểm tra khởi tạo với bộ option hiện tại.

Chúng chưa chứng minh process production có cùng command và environment. Lệnh java chạy thử có thể không nhận cùng biến môi trường, wrapper arguments, mounted configuration hoặc security context.

Ghi nhận cả:

~~~sh
java -XshowSettings:properties -version
~~~

Chỉ chia sẻ các property cần thiết. Output có thể chứa đường dẫn, username hoặc thông tin môi trường không nên đưa vào log công khai.

JDK image tối giản có thể không chứa shell, package manager, jcmd hoặc jmap. Không cài thêm công cụ tùy tiện vào production container chỉ để chẩn đoán. Có thể dùng một image chẩn đoán tương thích hoặc quy trình debug được tổ chức cho phép, nhưng phải xác minh JDK và giới hạn resource thực sự giống workload đang kiểm tra.

## 4. Kiểm tra command, entrypoint và biến môi trường

Flag JVM có thể đến từ nhiều nơi:

- ENTRYPOINT hoặc CMD của image.
- Script wrapper như start.sh.
- Arguments trong Pod spec.
- JAVA_TOOL_OPTIONS.
- JDK_JAVA_OPTIONS.
- _JAVA_OPTIONS trên các HotSpot build hỗ trợ biến này.
- Environment do platform hoặc secret/config injection cung cấp.

JAVA_TOOL_OPTIONS được JVM đọc khi tạo VM, nên có thể thêm option ngay cả khi command khởi chạy nằm trong wrapper. JDK_JAVA_OPTIONS được launcher xử lý và thêm vào command line. _JAVA_OPTIONS là cơ chế phụ thuộc implementation và không nên là cách cấu hình portable.

Không giả định một thứ tự override chung cho mọi loại flag. Có flag dạng bật/tắt, flag nhận giá trị, flag lặp lại và flag bị launcher hoặc runtime từ chối. Hãy kiểm tra effective command line và effective flag của process đang chạy.

Ví dụ xem cấu hình container trong Kubernetes:

~~~sh
kubectl get pod POD_NAME -n NAMESPACE -o yaml
~~~

Tập trung vào container đúng tên, các trường command/args, env/envFrom, image, volume mount và resources. File YAML đầu vào của Deployment chỉ thể hiện mong muốn; Pod spec và trạng thái container đang chạy mới cho biết điều gì đã được áp dụng.

Không in toàn bộ environment vào ticket hoặc log vì có thể chứa password, token và secret. Chỉ kiểm tra các biến JVM liên quan và che giá trị nhạy cảm.

## 5. Xem flag thực sự của process đang chạy

Khi JDK image có jcmd và Attach API được phép, lấy PID Java trong container rồi kiểm tra process đó:

~~~sh
jcmd -l
jcmd PID VM.command_line
jcmd PID VM.flags
jcmd PID VM.flags -all
jcmd PID VM.system_properties
~~~

Các lệnh này trả lời các câu hỏi khác nhau:

- VM.command_line: command line mà VM ghi nhận.
- VM.flags: các flag đang có hiệu lực.
- VM.flags -all: thêm trạng thái và nguồn/default metadata của nhiều flag.
- VM.system_properties: system properties của process.

Kiểm tra tối thiểu các flag liên quan tới container và budget:

- UseContainerSupport.
- MaxRAM.
- MaxRAMPercentage.
- InitialRAMPercentage.
- MaxHeapSize.
- InitialHeapSize.
- ActiveProcessorCount.
- UseG1GC hoặc collector thực tế.
- MaxDirectMemorySize nếu ứng dụng dùng direct buffer.
- ThreadStackSize nếu đã cấu hình.

Tên và sự hiện diện của flag có thể thay đổi theo JDK/vendor. Nếu flag không tồn tại trong build đang dùng, đừng suy luận rằng nó có giá trị mặc định bằng zero; xác minh bằng tài liệu và output của chính runtime đó.

jcmd có thể thất bại do Attach API bị tắt, user khác nhau, PID namespace, security policy hoặc image không có tool. Ghi nhận giới hạn này và dùng phương pháp quan sát phù hợp với môi trường, thay vì kết luận process không có flag.

## 6. JVM nhận diện container và cgroup

Container thường dùng cgroup để giới hạn tài nguyên. Trên Linux, kiểm tra process và mount để biết nó thuộc cgroup nào:

~~~sh
cat /proc/self/cgroup
cat /proc/self/mountinfo
~~~

Không giả định mọi container đều dùng cùng đường dẫn cgroup. Cgroup v1 có controller mount riêng; cgroup v2 dùng hierarchy thống nhất. Runtime có thể mount namespace khác nhau hoặc expose một phần thông tin.

JVM có container support trong các bản phát hành phù hợp. Với HotSpot, UseContainerSupport điều khiển khả năng sử dụng giới hạn container để tính một số thông số runtime. Hỗ trợ và default phụ thuộc JDK version/vendor; một số bản Java 8 có backport theo update cụ thể, còn các bản JDK mới hơn có hành vi khác.

Kiểm tra flag hiệu lực và thông tin hệ thống mà JVM báo. Không suy ra rằng container support bật chỉ vì ứng dụng chạy trong Docker hoặc Kubernetes.

Nếu JVM không nhận diện được cgroup limit, nó có thể tính heap hoặc processor count theo host/namespace mà nó nhìn thấy. Khi đó Xmx percentage và pool sizing có thể lớn hơn khả năng container thực tế.

## 7. Đọc giới hạn memory trên cgroup v2

Trong cgroup v2, các file thường hữu ích gồm:

| File | Ý nghĩa |
|---|---|
| memory.max | Giới hạn memory cứng; max biểu thị không đặt giới hạn ở cấp này |
| memory.current | Lượng memory hiện đang được tính cho cgroup |
| memory.high | Ngưỡng pressure/throttling memory trước giới hạn cứng nếu được cấu hình |
| memory.events | Bộ đếm sự kiện như high, max, oom và oom_kill |
| memory.stat | Phân rã memory theo các loại kernel/cgroup |
| memory.swap.max | Giới hạn swap nếu controller được bật |
| pids.max | Giới hạn số process/thread trong cgroup |
| pids.current | Số process/thread hiện được tính |

Đường dẫn cụ thể phụ thuộc kết quả từ /proc/self/cgroup và /proc/self/mountinfo. Không mặc định file nằm ở /sys/fs/cgroup root; cgroup của process có thể ở thư mục con.

Ví dụ đọc các file khi đã xác định đúng directory:

~~~sh
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
~~~

Nếu memory.max là max, kiểm tra ancestor cgroup và limit của orchestrator. Limit hiệu lực có thể được áp dụng ở cấp cha. Trong Kubernetes, đối chiếu với resources.limits.memory của đúng container.

memory.current không đồng nghĩa Java heap đang dùng. Nó có thể tính cả anonymous memory, page cache và những loại memory khác theo controller/kernel. So sánh nó với heap usage để tìm phần native và phần ngoài heap.

## 8. Đọc giới hạn memory trên cgroup v1

Cgroup v1 dùng các file có tên khác, thường trong memory controller:

| File | Ý nghĩa |
|---|---|
| memory.limit_in_bytes | Giới hạn memory |
| memory.usage_in_bytes | Memory usage được controller tính |
| memory.failcnt | Số lần chạm giới hạn theo semantics của controller |
| memory.stat | Phân rã memory |
| memory.memsw.limit_in_bytes | Giới hạn memory + swap nếu controller hỗ trợ |

Một số kernel biểu diễn unlimited bằng giá trị số rất lớn. Không coi mọi giá trị lớn là limit thực tế; so sánh với cấu hình container và cách kernel/runtime biểu diễn unlimited.

Ví dụ:

~~~sh
cat memory.limit_in_bytes
cat memory.usage_in_bytes
cat memory.failcnt
cat memory.stat
~~~

Vị trí file phải lấy từ mountinfo và cgroup membership. Không hard-code path của một distro hoặc Docker version.

## 9. Đọc CPU quota và CPU set

Trên cgroup v2, các file thường dùng:

| File | Ý nghĩa |
|---|---|
| cpu.max | Quota và period; max biểu thị không có quota ở cgroup đó |
| cpu.weight | Trọng số chia sẻ CPU tương đối |
| cpu.stat | Thời gian sử dụng và thống kê throttling |
| cpuset.cpus.effective | CPU logical mà cgroup có thể chạy trên đó |

Ví dụ:

~~~sh
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Nếu cpu.max chứa hai số, số thứ nhất là quota và số thứ hai là period. Tỷ lệ quota/period biểu diễn mức CPU tương đương được phép dùng trung bình, có thể là số thập phân như 1.5 CPU. Đây không nhất thiết là số CPU logic mà process có thể thấy trong cpuset.

cpu.weight là trọng số cạnh tranh khi có nhiều cgroup chia sẻ CPU, không phải hard CPU quota. cpuset giới hạn tập CPU được phép chạy. Ba khái niệm này không thể thay thế cho nhau.

Trên cgroup v1, kiểm tra cpu.cfs_quota_us, cpu.cfs_period_us, cpu.shares và cpuset.cpus trong controller tương ứng. Quota âm hoặc giá trị đặc biệt có thể biểu thị không giới hạn theo controller.

## 10. CPU mà JVM nhìn thấy

JVM dùng số processor khả dụng cho nhiều heuristic như GC, JIT và ForkJoinPool common pool. Kiểm tra:

~~~java
System.out.println(Runtime.getRuntime().availableProcessors());
~~~

Có thể dùng OperatingSystemMXBean hoặc diagnostic command phù hợp với JDK để xem thông tin hệ điều hành. Đối chiếu số processor JVM báo với CPU quota/period của cgroup, cpuset.cpus.effective, CPU request và limit trong Pod, CPU throttling từ cpu.stat và CPU thực sự được cấp trên node khi có contention.

Quota tương đương 1.5 CPU không nhất thiết được biểu diễn bằng một số CPU logic nguyên trong mọi API. JVM có thể làm tròn hoặc dùng quy tắc riêng tùy version. Đừng chỉ so sánh availableProcessors với quota bằng mắt; kiểm tra các pool được JVM tạo ra và hiệu năng dưới quota thực.

HotSpot có flag ActiveProcessorCount để điều chỉnh số processor JVM dùng cho sizing/heuristic khi cần. Flag này không thay đổi CPU quota của cgroup và không làm process được cấp thêm CPU. Nếu đặt thủ công, phải ghi rõ lý do, kiểm tra trên đúng JDK và kiểm thử GC/JIT/ForkJoinPool cùng workload.

## 11. Kiểm chứng heap sizing

Heap là một phần của memory budget container, không phải toàn bộ memory process. Các flag thường gặp:

- Xms: kích thước heap ban đầu.
- Xmx: kích thước heap tối đa.
- InitialRAMPercentage: tỷ lệ memory JVM dùng để tính heap ban đầu trong một số cấu hình.
- MaxRAMPercentage: tỷ lệ memory tối đa JVM dùng để tính max heap khi không có giới hạn Xmx tường minh.
- MaxRAM: giới hạn memory đầu vào cho một số phép tính sizing.

Giá trị mặc định và cách áp dụng phụ thuộc JDK/vendor. Xmx tường minh có thể quyết định MaxHeapSize thay cho phép tính percentage. Hãy xem flag cuối cùng, không suy ra heap chỉ từ file cấu hình hoặc biến môi trường.

Với HotSpot, kiểm tra:

~~~sh
jcmd PID VM.flags -all
jcmd PID GC.heap_info
~~~

Đối chiếu MaxHeapSize và InitialHeapSize với memory limit thực tế. Nếu dùng Xmx, ghi nhận giá trị byte chính xác sau khi launcher parse option.

Không đặt Xmx bằng toàn bộ memory limit của container. JVM còn cần native memory, thread stack, code cache, metaspace, direct buffer, GC structures, JNI và memory khác của process. Container còn có thể tính page cache hoặc memory của process phụ thuộc cách cgroup được cấu hình.

## 12. Lập memory budget cho container

Bắt đầu bằng phương trình ngân sách:

\[
M_{limit} \geq M_{heap} + M_{native} + M_{other} + M_{headroom}
\]

Trong đó:

| Thành phần | Ví dụ |
|---|---|
| Heap | Object, array, class instance, heap buffer |
| Metaspace | Class metadata và class loader data |
| Code cache | JIT compiled code |
| Thread stacks | Stack của platform thread |
| Direct/off-heap buffers | NIO, Netty và thư viện native |
| GC/JIT/VM native | Region metadata, compiler và runtime structures |
| JNI/native library | Allocation từ thư viện bên thứ ba |
| Mapped/file-backed memory | Memory-mapped file và page cache được tính vào cgroup |
| Process/runtime overhead | libc allocator, TLS, agent, profiler |
| Headroom | Burst, fragmentation, warm-up và dao động tải |

Không có một tỷ lệ headroom cố định phù hợp cho mọi service. Đo peak memory trong workload đại diện, bao gồm warm-up, traffic burst, GC cycle, số thread cực đại và payload lớn.

memory.current của cgroup có thể cao hơn RSS của Java process vì cgroup còn tính các loại memory khác. Ngược lại, RSS riêng của process không cho biết toàn bộ memory được charge vào cgroup. So sánh nhiều nguồn cùng lúc.

Nếu container bị OOM kill dù heap chưa đạt Xmx, hãy tìm phần native, direct memory, thread stack, page cache và process phụ. Nếu heap thường xuyên sát Xmx, giảm heap không phải giải pháp duy nhất; cần xem allocation rate, retention và GC.

## 13. Native Memory Tracking và giới hạn quan sát

HotSpot Native Memory Tracking (NMT) giúp phân loại một số native allocation do JVM quản lý. Có thể bật khi JVM khởi động:

~~~sh
-XX:NativeMemoryTracking=summary
~~~

Sau khi process chạy:

~~~sh
jcmd PID VM.native_memory summary scale=MB
~~~

Có thể lấy baseline rồi so sánh:

~~~sh
jcmd PID VM.native_memory baseline
jcmd PID VM.native_memory summary.diff scale=MB
~~~

NMT có overhead và không bao quát mọi allocation của thư viện native bên ngoài JVM. Nó cũng không thay thế cgroup memory.current, process RSS hoặc memory.stat.

Nếu cần chẩn đoán sâu, có thể dùng detail mode ở môi trường kiểm thử để quan sát call site, nhưng overhead và dữ liệu thu được phụ thuộc JDK. Không bật profiler hoặc NMT detail trong production chỉ theo thói quen; đánh giá overhead và chính sách vận hành trước.

Dùng NMT cùng các nguồn:

- cgroup memory.current và memory.stat.
- /proc/PID/status, đặc biệt VmRSS và Threads.
- /proc/PID/smaps_rollup nếu kernel cho phép.
- jcmd GC.heap_info.
- JFR hoặc profiler phù hợp khi cần phân tích allocation.

Heap dump có thể chứa dữ liệu nhạy cảm của ứng dụng và tiêu thụ nhiều disk. Chỉ tạo theo quy trình có kiểm soát, đủ dung lượng và quyền truy cập.

## 14. Thread stack và PID limit

Mỗi platform thread thường có stack native riêng. Tổng memory cho stack phụ thuộc số thread và stack size hiệu lực; Xss là một yếu tố quan trọng nhưng không phải toàn bộ overhead của thread.

Một ước lượng sơ bộ:

\[
M_{stack} \approx N_{platform} \times S_{stack}
\]

Đây không phải phép tính chính xác vì stack có thể commit theo mức sử dụng, có guard page và native overhead. Dùng để nhận diện rủi ro khi thread count tăng cao.

Kiểm tra:

~~~sh
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
cat /proc/PID/status
~~~

Trong /proc/PID/status, xem Threads. Có thể dùng jcmd PID Thread.print để xem Java thread và trạng thái của chúng.

Cgroup pids controller thường đếm task/thread ở cấp kernel, không chỉ process Java. Sidecar và process phụ trong cùng cgroup có thể cùng tiêu thụ budget tùy cấu hình container runtime.

Nếu dùng virtual threads, không nhân số virtual thread với Xss như platform thread. Virtual thread không tương ứng một native thread cố định; chúng chạy trên carrier platform threads và có stack được quản lý theo cơ chế JVM. Tuy vậy, virtual thread vẫn giữ object/state trên heap và vẫn có thể giữ socket, buffer hoặc permit. Kiểm tra carrier pool, pinning và resource concurrency riêng.

Không giải quyết lỗi pids.max bằng cách tăng thread limit mà không tìm lý do thread count tăng. Có thể đang có thread leak, blocking pool không giới hạn hoặc concurrency thiếu kiểm soát.

## 15. CPU quota, throttling và JVM pool

Một JVM có thể nhìn thấy nhiều processor nhưng bị cgroup quota giới hạn thời gian CPU. Khi workload dùng hết quota trong period, thread có thể bị throttle dù node còn CPU ở nơi khác.

Trong cgroup v2, cpu.stat có thể có các counter như nr_periods, nr_throttled và throttled_usec. So sánh delta theo thời gian, không chỉ đọc một snapshot.

Throttling có thể kéo theo:

- Request latency tăng dù CPU usage trung bình không cao.
- GC concurrent phase chậm hơn.
- JIT compilation và background task tranh CPU với request.
- Worker giữ request lâu hơn, làm in-flight concurrency tăng.
- Queue age và timeout tăng.
- Client retry tạo thêm tải.

JVM pool sizing cần dựa trên CPU quota hiệu lực và đặc tính workload. Tăng số worker không tạo thêm CPU budget; có thể chỉ làm context switch và contention tăng.

Khi kiểm chứng, quan sát CPU usage, throttling, request latency, GC pause/concurrent duration và queue depth trong cùng cửa sổ thời gian.

## 16. File descriptor, socket và giới hạn hệ điều hành

Container có thể có đủ heap nhưng vẫn lỗi do file descriptor hoặc socket cạn. Kiểm tra giới hạn process:

~~~sh
cat /proc/PID/limits
ls /proc/PID/fd | wc -l
~~~

Xem giới hạn Max open files và số FD hiện dùng. Có thể kiểm tra socket state bằng công cụ hệ điều hành nếu image hoặc debug environment cung cấp.

Các tình huống thường gặp:

- HTTP client không đóng response body.
- Connection pool giữ quá nhiều idle connection.
- Retry tạo nhiều socket ngắn hạn.
- File stream hoặc log file không được close.
- DNS hoặc TLS connection bị tạo lặp.
- Thread bị block khiến connection không được release.

Giới hạn FD thường chịu ảnh hưởng bởi RLIMIT_NOFILE và cấu hình runtime/host; không thể suy ra chỉ từ memory limit của Pod. Kiểm tra trong đúng process/container vì shell debug có thể có limits khác.

Nếu FD count tăng đều theo thời gian, điều tra leak trước khi nâng limit. Nâng limit chỉ trì hoãn lỗi nếu ownership và cleanup vẫn sai.

## 17. Đối chiếu Kubernetes request và limit

Trong Kubernetes, request và limit có vai trò khác nhau:

- CPU request ảnh hưởng việc scheduler đặt Pod và trọng số chia sẻ CPU khi cạnh tranh.
- CPU limit là giới hạn thời gian CPU mà container có thể sử dụng theo quota.
- Memory request ảnh hưởng việc scheduler tính toán tài nguyên.
- Memory limit là ngưỡng cgroup có thể dẫn tới OOM kill khi memory usage vượt khả năng được cấp.

Đối chiếu cấu hình mong muốn và cấu hình đang chạy:

~~~sh
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl describe pod POD_NAME -n NAMESPACE
~~~

Xem đúng container trong spec.containers và status.containerStatuses. Kiểm tra image, imageID, command, args, env, resources.requests, resources.limits, volumeMounts và securityContext.

Không lấy request làm memory limit. Không coi CPU request là hard cap. Không giả định Pod luôn có cùng limit với từng container; kiểm tra resource configuration và cgroup thực tế của container cụ thể. Sidecar, init container và process phụ có thể có budget riêng hoặc ảnh hưởng ngân sách cấp Pod/node theo cấu hình cluster.

Khi memory limit bị vượt, kernel có thể OOM kill process trong cgroup. Java có thể không kịp ném OutOfMemoryError hoặc ghi heap dump. Khi CPU quota bị chạm, process thường bị throttle thay vì bị kill. Phân biệt hai kiểu failure này khi điều tra.

## 18. Kiểm thử bằng đúng image và resource envelope

Một phép thử có giá trị cần giữ nguyên:

- Image digest và platform architecture.
- JDK vendor/version/build.
- Entrypoint, command và args.
- JAVA_TOOL_OPTIONS, JDK_JAVA_OPTIONS và cấu hình liên quan.
- Mount, security context và user.
- CPU/memory/pids limit.
- JVM flags và application configuration.
- Workload, concurrency, payload và thời gian chạy.

Có thể dùng Docker để tạo môi trường kiểm tra có giới hạn:

~~~sh
docker run --rm --memory=2g --cpus=1.5 --pids-limit=512 IMAGE_DIGEST
~~~

Đây là ví dụ minh họa; phải thêm command, env, volume và network đúng với ứng dụng. Docker host/kernel có thể khác cluster production, nên phép thử này không thay thế kiểm chứng trên Kubernetes.

Trong staging, deploy đúng image digest với cùng resource settings và workload đại diện. Quan sát ít nhất:

- Startup flags và JVM container detection.
- Heap initial/max thực tế.
- CPU count JVM thấy và CPU throttling.
- Cgroup memory current/peak và memory events.
- Thread count, pids usage và file descriptor.
- GC pause, allocation rate, queue depth và latency.
- OOM/restart/termination reason.

Không chỉ chạy smoke test vài giây. Cần chạy đủ lâu để có warm-up, JIT, GC cycles, connection pool growth, traffic burst và background task.

## 19. Kiểm tra cấu hình lúc startup

Có thể ghi một bản tóm tắt không nhạy cảm khi ứng dụng khởi động:

~~~java
Runtime runtime = Runtime.getRuntime();

long maxHeapBytes = runtime.maxMemory();
long totalHeapBytes = runtime.totalMemory();
long freeHeapBytes = runtime.freeMemory();
int availableProcessors = runtime.availableProcessors();

logger.info(
    "JVM runtime: processors={}, heapMaxMiB={}, heapCommittedMiB={}, heapFreeMiB={}",
    availableProcessors,
    maxHeapBytes / (1024 * 1024),
    totalHeapBytes / (1024 * 1024),
    freeHeapBytes / (1024 * 1024)
);
~~~

Các giá trị này giúp xác nhận JVM đang báo bao nhiêu processor và heap. maxMemory thường phản ánh max heap hiệu lực, nhưng không phải memory limit container.

freeMemory là vùng trống trong heap đã commit tại thời điểm lấy mẫu; không phải toàn bộ phần heap còn có thể tăng tới maxMemory và càng không phải memory headroom của container.

Kết hợp startup report với:

- Runtime.version() và VM vendor/name.
- Với Java 8, dùng system property java.version và java.vm.vendor thay cho Runtime.version().
- Effective JVM flags lấy từ diagnostic command hoặc cơ chế quan sát phù hợp.
- Cgroup memory/CPU/pids limit.
- Image digest và application build ID.

Không ghi toàn bộ system properties hoặc environment vào log. Chỉ ghi các giá trị cần cho vận hành, không bao gồm token, password, private path hoặc thông tin định danh nhạy cảm.

Nếu diagnostic command không có trong image, có thể expose một startup configuration report có kiểm soát qua log hoặc internal diagnostics endpoint. Endpoint phải được bảo vệ và không tiết lộ secrets.

## 20. Ma trận kiểm chứng theo resource

| Resource | Cấu hình cần xem | Runtime evidence | Dấu hiệu cần điều tra |
|---|---|---|---|
| Heap | Xms, Xmx, RAM percentages | MaxHeapSize, GC.heap_info | Heap sát max, allocation/GC tăng |
| Container memory | Memory request/limit | memory.max/current/events | OOM kill, memory peak sát limit |
| Native memory | Direct memory, NMT, library config | NMT, RSS, memory.stat | Container OOM khi heap còn dư |
| CPU | Request/limit, quota, cpuset | cpu.max, cpu.stat, availableProcessors | Throttling và latency tăng |
| Thread/PID | Pool size, Xss, pids limit | Threads, pids.current/max | Thread leak, create thread failed |
| File/socket | RLIMIT_NOFILE, pool bounds | /proc/PID/limits, FD count | Too many open files, socket growth |
| Startup flags | Image args và env options | VM.command_line, VM.flags | Local và production có effective flags khác |
| Runtime identity | Image digest và JDK build | imageID, Runtime.version | Behavior khác giữa build/platform |

Mỗi lần thay image, JDK, base image hoặc resource limit cần chạy lại ma trận liên quan. Không cần lặp toàn bộ performance suite cho thay đổi tài liệu, nhưng thay đổi runtime artifact phải có evidence mới.

## 21. Quy trình kiểm chứng trước khi phát hành

Thực hiện theo thứ tự để mỗi kết luận có bằng chứng tương ứng:

1. Ghi lại image digest, platform architecture và JDK vendor/version/build.
2. Đọc Pod đang chạy để xác nhận command, args, env, mount, security context và resource request/limit.
3. Chạy java -version và kiểm tra system settings bên trong đúng image.
4. Xác định PID Java thực tế; lấy VM.command_line và VM.flags -all.
5. Xác nhận UseContainerSupport và các flag heap/processor đang có hiệu lực.
6. Đọc cgroup membership/mount, memory limit/current/events, CPU quota/throttling và pids limit.
7. Đối chiếu heap max với memory budget gồm native, direct buffer, thread stack và headroom.
8. Chạy workload đại diện trong staging với cùng image digest và resource envelope.
9. Quan sát peak memory, GC, CPU throttling, queue/latency, thread/PID và FD.
10. Lưu kết quả cùng image digest, manifest revision, JDK build và thời điểm kiểm thử.

Ví dụ chạy lệnh trong đúng container của Pod:

~~~sh
kubectl exec POD_NAME -n NAMESPACE -c CONTAINER_NAME -- java -version
kubectl exec POD_NAME -n NAMESPACE -c CONTAINER_NAME -- jcmd PID VM.flags -all
kubectl exec POD_NAME -n NAMESPACE -c CONTAINER_NAME -- cat /proc/self/cgroup
~~~

Lệnh thứ hai cần PID Java đúng trong PID namespace của container và Attach API được phép. Nếu image không có shell hoặc tool, chạy command trực tiếp như trên hoặc dùng quy trình diagnostic được phê duyệt.

Khi Pod restart, lấy cả trạng thái hiện tại và trạng thái trước đó:

~~~sh
kubectl describe pod POD_NAME -n NAMESPACE
kubectl logs POD_NAME -n NAMESPACE -c CONTAINER_NAME --previous
~~~

Tìm OOMKilled, exit code, restart count, eviction event và JVM OutOfMemoryError. Thiếu log không chứng minh không có OOM; kernel có thể kill process trước khi JVM flush log.

## 22. Chẩn đoán theo triệu chứng

| Triệu chứng | Bằng chứng cần xem | Hướng điều tra |
|---|---|---|
| Java báo OutOfMemoryError: Java heap space | GC.heap_info, heap dump nếu an toàn, allocation/retention | Heap pressure, leak, object retention, Xmx |
| Container bị OOMKilled nhưng heap còn dư | memory.events, memory.current, RSS, NMT, memory.stat | Native/direct memory, thread stack, page cache, process phụ |
| Startup báo không đủ memory hoặc heap quá lớn | Effective MaxHeapSize, cgroup memory.max, UseContainerSupport | JVM không nhận container limit hoặc Xmx override percentage |
| Latency cao, CPU usage có vẻ thấp | cpu.stat throttling delta, cpu.max, cpuset | CPU quota bị throttle hoặc node contention |
| ForkJoinPool/GC có quá nhiều worker | availableProcessors, ActiveProcessorCount, VM flags | JVM nhận diện processor khác quota thực |
| Failed to create new native thread | pids.current/max, Threads, memory headroom, Xss | PID limit, thread leak hoặc native memory thiếu |
| Too many open files | /proc/PID/limits, FD count, socket state | File/socket leak hoặc pool không bounded |
| JVM flag trong production khác staging | VM.command_line, VM.flags, image digest, env | Wrapper, env injection, command/args khác |
| Heap ổn nhưng memory.current tăng | memory.stat, NMT, RSS, direct buffer | Native allocation, page cache hoặc process khác |

Không sửa triệu chứng bằng cách tăng Xmx, thread count hoặc file limit trước khi xác định resource thực sự bị cạn. Tăng một budget có thể làm giảm headroom của resource khác.

## 23. Những sai lầm thường gặp

- **Chỉ chạy java -version:** biết version nhưng chưa biết flag và limit của process production.
- **Kiểm tra image tag thay cho digest:** hai lần deploy có thể dùng artifact khác nhau.
- **Chạy JDK host để kết luận cho container:** runtime vendor/version và cgroup view có thể khác.
- **Đọc manifest thay vì Pod đang chạy:** admission mutation hoặc rollout có thể làm cấu hình thực tế khác.
- **Bỏ qua JAVA_TOOL_OPTIONS/JDK_JAVA_OPTIONS:** effective flags có thể được thêm từ environment.
- **Giả định thứ tự override flag chung cho mọi option:** launcher và VM có semantics riêng.
- **Đặt Xmx bằng memory limit:** không còn ngân sách cho native memory và headroom.
- **Coi memory.current là heap usage:** cgroup memory bao gồm các thành phần ngoài heap.
- **Coi RSS là toàn bộ cgroup usage:** page cache và memory khác có thể được tính riêng.
- **Coi CPU request là hard limit:** request và quota có semantics khác nhau.
- **Coi cpu.weight là quota:** weight chỉ ảnh hưởng chia sẻ tương đối.
- **Đếm cpuset như CPU quota:** CPU được phép chạy và thời gian CPU được cấp là hai giới hạn khác nhau.
- **Giả định container support luôn bật:** default phụ thuộc JDK/vendor/build.
- **Coi NMT là toàn bộ native memory:** thư viện native ngoài JVM có thể không được theo dõi.
- **Đếm virtual thread như platform thread:** hai loại thread có chi phí native khác nhau.
- **Dùng debug image khác JDK để kết luận:** diagnostic process không đại diện runtime đang chạy.
- **Bỏ qua sidecar và process phụ:** resource có thể bị tiêu thụ ngoài Java process.
- **Chỉ smoke test startup:** chưa quan sát warm-up, GC, burst và steady-state.

## 24. Checklist kiểm chứng JVM trong container

- [ ] Ghi nhận image digest và platform architecture.
- [ ] Xác minh JDK vendor, version, build và runtime package trong image.
- [ ] Kiểm tra ENTRYPOINT, CMD, wrapper, command và args thực tế.
- [ ] Kiểm tra JAVA_TOOL_OPTIONS, JDK_JAVA_OPTIONS và biến option khác.
- [ ] Lấy VM.command_line và VM.flags của process production.
- [ ] Xác minh UseContainerSupport theo đúng JDK build.
- [ ] Đọc cgroup membership và mount thay vì hard-code đường dẫn.
- [ ] Xác minh memory.max hoặc memory.limit_in_bytes hiệu lực.
- [ ] Xem memory.current, memory.events, memory.stat và peak usage.
- [ ] Xác minh cpu.max/quota, cpu.weight, cpuset và throttling.
- [ ] So sánh availableProcessors với quota và CPU set.
- [ ] Đối chiếu MaxHeapSize với native memory và headroom.
- [ ] Xem direct buffer, metaspace, code cache và thread stack.
- [ ] Kiểm tra NMT cùng RSS/cgroup memory; hiểu giới hạn quan sát.
- [ ] Kiểm tra pids.max, thread count, RLIMIT_NOFILE và FD count.
- [ ] Kiểm thử đúng image digest với cùng resource envelope.
- [ ] Chạy workload đủ lâu để quan sát warm-up, GC và burst.
- [ ] Ghi lại OOMKilled, throttling, latency và restart reason.
- [ ] Lưu evidence cùng image digest, JDK build và manifest revision.
- [ ] Chạy lại kiểm chứng khi đổi image, JDK hoặc resource limit.

## 25. Nguyên tắc áp dụng

Cấu hình JVM chỉ được xem là đã kiểm chứng khi biết chính xác image digest, JDK build, startup options và giới hạn cgroup của process đang chạy. Đọc manifest hoặc chạy java -version riêng lẻ chưa đủ để xác nhận effective heap, processor count hay native memory budget.

Hãy kết hợp VM flags, cgroup metrics, process diagnostics và workload test trong cùng resource envelope. Heap phải chừa ngân sách cho native memory và headroom; CPU pool phải phù hợp quota thực; thread, PID và file descriptor phải có giới hạn quan sát được. Lặp lại quy trình sau mỗi thay đổi image, JDK hoặc resource limit để tránh cấu hình đúng ở staging nhưng sai trong container production.


