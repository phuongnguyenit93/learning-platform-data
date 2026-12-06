# Phân biệt JVM báo OOM với tiến trình bị OOM killer hoặc nền tảng dừng

Khi một dịch vụ Java biến mất hoặc khởi động lại vì thiếu bộ nhớ, cần xác định ai đã phát hiện lỗi và ai đã kết thúc tiến trình. Có ba tình huống rất khác nhau:

1. **JVM phát hiện không thể cấp phát:** JVM ném OutOfMemoryError (OOME), ví dụ Java heap space, Metaspace hoặc direct buffer memory. Ứng dụng có thể ghi stack trace, chạy shutdown logic nếu còn hoạt động và đôi khi tạo heap dump.
2. **Hệ điều hành hoặc cgroup kết thúc tiến trình:** kernel có thể chọn Java process làm nạn nhân của OOM killer. Tiến trình thường nhận SIGKILL, không có cơ hội ném Java exception, chạy shutdown hook hay tự ghi heap dump.
3. **Nền tảng hoặc người vận hành dừng tiến trình:** container runtime, orchestrator, liveness probe, rollout, node shutdown hoặc thao tác quản trị có thể gửi SIGTERM rồi SIGKILL sau thời gian grace period. Đây không nhất thiết là sự cố thiếu bộ nhớ.

Exit code 137, log Java bị cắt hoặc container restart không đủ để kết luận OOM killer đã hành động. Cần đối chiếu log ứng dụng, trạng thái container/pod, cgroup memory events, kernel logs, termination reason và timeline triển khai.

Bài học này cung cấp cách phân biệt ba loại sự cố, xác định nguồn bằng chứng theo Linux/container/Kubernetes và Windows, chuẩn bị JVM để thu thập dữ liệu, đồng thời xây dựng quy trình điều tra khi Java process dừng đột ngột.

## 1. Ba lớp lỗi cần phân biệt

| Tình huống | Ai phát hiện hoặc kết thúc? | Dấu hiệu thường gặp |
|---|---|---|
| JVM OutOfMemoryError | JVM không thể hoàn tất allocation theo một giới hạn hoặc điều kiện runtime | Java exception, OOME message, stack trace, có thể có heap dump |
| OS/cgroup OOM kill | Kernel hoặc memory controller kết thúc process | SIGKILL, exit code thường là 137, cgroup oom_kill tăng, kernel log |
| Platform-initiated stop | Container runtime, orchestrator, supervisor, probe hoặc operator | SIGTERM/SIGKILL, termination reason/event, rollout/probe/stop timeline |

Một sự cố có thể có nhiều lớp cùng lúc. Ví dụ, heap gần đầy làm RSS tăng, cgroup chạm memory.max, rồi kernel kill Java process trước khi JVM có thể ném OOME. Ngược lại, JVM có thể ném OOME do MaxDirectMemorySize dù container vẫn còn nhiều RAM.

### 1.1. JVM OOM không đồng nghĩa OS hết RAM

JVM có nhiều giới hạn nội bộ:
- -Xmx giới hạn Java heap.
- -XX:MaxDirectMemorySize giới hạn NIO direct-buffer pool trên HotSpot.
- -XX:MaxMetaspaceSize giới hạn Metaspace nếu được đặt.
- Compressed class space có vùng và giới hạn riêng.
- Native thread, native library, JNI và các allocator khác có điều kiện cấp phát riêng.

JVM có thể báo OOME khi chạm một giới hạn nội bộ dù hệ điều hành còn RAM. Ngược lại, OS có thể giết tiến trình khi tổng memory accounting vượt giới hạn dù Java heap vẫn thấp hơn -Xmx.

### 1.2. OS kill không phải Java exception

Khi kernel gửi SIGKILL, JVM không thể bắt tín hiệu đó để:
- Ném OutOfMemoryError trong Java.
- Chạy shutdown hooks.
- Flush log hoặc JFR recording theo quy trình shutdown.
- Tạo heap dump bằng HeapDumpOnOutOfMemoryError.
- Ghi một thông báo Java cuối cùng.

Vì vậy, việc không có OOME trong application log không loại trừ memory pressure. Hãy tìm bằng chứng ở kernel, cgroup và nền tảng điều phối.

## 2. Nhận diện các loại OutOfMemoryError của JVM

OOME là một Error của Java. Nội dung message thường chỉ ra allocator hoặc giới hạn đã thất bại, nhưng vẫn cần kiểm tra cấu hình và trạng thái runtime.

### 2.1. Java heap space

Ví dụ:

~~~text
java.lang.OutOfMemoryError: Java heap space
~~~

JVM không thể cấp phát object/array trong Java heap. Các giả thuyết thường gặp:
- Heap max quá nhỏ so với working set hợp lệ.
- Object bị giữ sống do cache, session, queue hoặc static references.
- Allocation burst hoặc object rất lớn.
- Leak khiến live set tăng theo thời gian.
- Ứng dụng giữ quá nhiều request/buffer đồng thời.

Bằng chứng cần thu:
- Heap used/max và occupancy sau GC.
- GC log và allocation rate.
- Heap dump, dominator tree và Path to GC Roots.
- Request rate, concurrency, queue depth và cache size.

### 2.2. GC overhead limit exceeded

Ví dụ:

~~~text
java.lang.OutOfMemoryError: GC overhead limit exceeded
~~~

JVM dành phần lớn thời gian cho GC nhưng thu hồi rất ít heap. Đây thường là dấu hiệu live set quá lớn so với heap hoặc allocation/retention bất thường.

Không chỉ tắt GC overhead limit để che triệu chứng. Trước tiên hãy xem post-GC occupancy và heap dump. Nếu live set hợp lệ, đánh giá heap sizing và container headroom.

### 2.3. Metaspace và Compressed class space

Ví dụ:

~~~text
java.lang.OutOfMemoryError: Metaspace
java.lang.OutOfMemoryError: Compressed class space
~~~

Đây là vấn đề class metadata/class space, thường liên quan:
- Nạp quá nhiều class.
- Sinh class động không giới hạn.
- Class loader leak.
- Framework tạo proxy/adapter liên tục.
- Giới hạn MaxMetaspaceSize hoặc CompressedClassSpaceSize quá thấp.

Dùng ClassLoadingMXBean, jcmd VM.classloader_stats, NMT và heap dump để tìm class loader còn sống và đường tham chiếu giữ loader.

### 2.4. Direct buffer memory

Ví dụ:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
~~~

Thông báo này thường xuất hiện khi direct-buffer pool đạt giới hạn MaxDirectMemorySize hoặc allocation không thể hoàn tất theo accounting của JDK.

Kiểm tra:
- BufferPoolMXBean pool direct: count, totalCapacity và memoryUsed.
- MaxDirectMemorySize thực tế.
- Vòng đời ByteBuffer, slice/duplicate và pool.
- Process RSS và container memory.

Direct-buffer OOME có thể xảy ra khi heap còn nhiều chỗ. MaxDirectMemorySize không giới hạn mọi native allocation.

### 2.5. Native memory allocation failure

Một số lỗi có thể hiển thị dạng:

~~~text
Native memory allocation (malloc) failed to allocate ...
~~~

Hoặc JVM có thể ghi fatal error log với thông tin native allocation failure. Nguyên nhân có thể là:
- OS không cấp được native memory.
- Address space hoặc commit limit bị giới hạn.
- Container memory pressure.
- Native library/JNI allocation tăng.
- Thread stack hoặc JVM native structures tiêu thụ nhiều.
- Process memory limit hoặc kernel resource limit.

Đây là lỗi ở native allocation path. Không mặc định heap dump sẽ giải thích được toàn bộ vấn đề. Kết hợp NMT, RSS, cgroup metrics, native library diagnostics và hs_err_pid log nếu có.

### 2.6. Unable to create native thread

Ví dụ:

~~~text
java.lang.OutOfMemoryError: unable to create native thread: possibly out of memory or process/resource limits reached
~~~

Message này có thể xuất hiện khi JVM không tạo thêm platform thread. Nguyên nhân không chỉ là RAM:
- Quá nhiều thread.
- Native stack memory quá lớn.
- Process/thread limit như ulimit -u.
- cgroup pids.max đã chạm ngưỡng.
- Kernel không cấp được task structure hoặc memory.
- Thread leak hoặc pool không giới hạn.

Kiểm tra thread count, stack size (-Xss), pids controller, process limits và thread dump. Không chỉ tăng heap hoặc MaxDirectMemorySize.

### 2.7. Không phải mọi cảnh báo memory đều là OOME

Code cache đầy, GC pressure, allocation stall hoặc memory usage cao có thể ảnh hưởng hiệu năng mà chưa tạo OOME. Phân biệt:
- Java exception thực sự.
- Warning của JVM.
- Native allocation failure/fatal error.
- OS/container kill.
- Platform restart/eviction.

Ghi lại message nguyên văn, timestamp và process identity trước khi phân loại.

## 3. OOM killer và cgroup kill hoạt động thế nào?

Trên Linux, kernel quản lý memory của process và có thể chọn một process để kill khi hệ thống hoặc một memory cgroup không thể đáp ứng nhu cầu cấp phát theo giới hạn.

Trong container, giới hạn thường được áp dụng bằng cgroups. Java process có thể bị kill khi cgroup vượt memory limit hoặc kernel không thể thu hồi đủ memory trong phạm vi cho phép.

### 3.1. Container memory không chỉ là Java heap

Memory accounting của container có thể bao gồm:
- Java heap resident pages.
- Metaspace và compressed class space.
- Code cache.
- Direct buffers.
- Platform thread stacks.
- GC/JIT/JVM native structures.
- JNI và native libraries.
- Memory-mapped pages và file cache theo accounting của cgroup.
- Các process khác trong cùng cgroup.

Vì vậy, đặt -Xmx bằng đúng container memory limit là rủi ro. JVM cần headroom cho native memory, stack, mapping, runtime overhead và burst.

### 3.2. Kernel OOM killer có thể chọn Java process

Khi memory pressure vượt khả năng xử lý, kernel có thể ghi log về OOM condition và process bị chọn làm nạn nhân. Tiến trình thường bị kết thúc bằng SIGKILL.

Các dấu hiệu:
- Kernel log ghi Out of memory hoặc Killed process.
- Cgroup memory events tăng, đặc biệt oom_kill.
- Container runtime báo OOMKilled.
- Java application log kết thúc đột ngột mà không có shutdown message.
- Exit code thường là 137 khi process nhận SIGKILL.

Exit code 137 chỉ cho biết process kết thúc do signal 9 theo quy ước shell/container. Nó không tự chứng minh kernel OOM killer là bên gửi signal. Operator, supervisor hoặc runtime cũng có thể gửi SIGKILL.

## 4. Phân biệt OOM kill với platform-initiated stop

Nền tảng có thể dừng process vì nhiều lý do:
- Rolling deployment hoặc scale-down.
- Người vận hành xóa pod/container.
- Liveness probe thất bại.
- Startup probe không hoàn tất.
- Graceful shutdown timeout.
- Node shutdown hoặc node maintenance.
- Pod eviction do node pressure.
- Job hoàn tất hoặc supervisor restart.
- Chính sách restart của process manager.

### 4.1. SIGTERM và SIGKILL

Trên Linux:
- SIGTERM là tín hiệu yêu cầu process kết thúc. JVM thường có thể chạy shutdown hooks nếu ứng dụng còn thời gian và không bị force kill.
- SIGKILL kết thúc process ngay; JVM không thể bắt hoặc xử lý signal này.

Exit code thường thấy:
- 143: shell/container thường biểu diễn SIGTERM (128 + 15).
- 137: thường biểu diễn SIGKILL (128 + 9).
- 0: process kết thúc bình thường, có thể sau shutdown hook.
- Các code khác có thể do ứng dụng, runtime hoặc supervisor quy định.

Đây là quy ước phổ biến, không phải bằng chứng tuyệt đối về nguyên nhân. Hãy xem termination reason, event timeline và log của orchestrator.

### 4.2. Grace period và force kill

Khi platform yêu cầu dừng container, quy trình thường là:
1. Gửi SIGTERM.
2. Chạy preStop hook nếu nền tảng hỗ trợ và cấu hình.
3. Chờ termination grace period.
4. Gửi SIGKILL nếu process chưa thoát.

Nếu Java log có shutdown hook bắt đầu nhưng không có dòng kết thúc, có thể process đã bị force kill sau grace period. Đây là một sự cố shutdown/lifecycle, không nhất thiết OOM.

### 4.3. Eviction không đồng nghĩa container OOMKilled

Kubernetes có thể evict pod do node memory pressure. Pod eviction là quyết định của kubelet về scheduling/resource pressure; nó khác với container bị cgroup OOM killer giết trực tiếp.

Hãy đọc pod status, reason và events. Đừng quy mọi restart hoặc exit code 137 thành container OOMKilled.

## 5. Exit code và termination reason: đọc đúng giới hạn

| Dấu hiệu | Có thể gợi ý | Không đủ để kết luận |
|---|---|---|
| Java log có OutOfMemoryError | JVM ném OOME | Không chứng minh process sau đó không bị OS kill |
| Exit code 137 | SIGKILL | Không chứng minh OOM killer gửi signal |
| Exit code 143 | SIGTERM theo quy ước phổ biến | Không chứng minh ai yêu cầu stop hoặc lý do |
| Kubernetes reason OOMKilled | Container được runtime báo bị OOM kill | Cần xem cgroup/node evidence để xác định phạm vi và nguyên nhân |
| Pod reason Evicted | Kubelet evict pod | Không đồng nghĩa container OOMKilled |
| Không có OOME trong log | Log có thể bị cắt hoặc JVM không kịp ghi | Không loại trừ memory pressure |
| Shutdown hook chạy | JVM có thời gian xử lý shutdown | Không tự xác định ai gửi SIGTERM |
| hs_err_pid file | JVM gặp fatal error được HotSpot ghi nhận | Không phải mọi OOM kill đều tạo file này |

Hãy dùng nhiều bằng chứng độc lập và cùng một timeline. Không suy luận từ một code hoặc một log line.

## 6. Điều tra trên Linux và cgroup v2

Trên hệ thống dùng cgroup v2, các file thường gặp nằm dưới /sys/fs/cgroup hoặc cgroup directory tương ứng của container.

### 6.1. Xem memory hiện tại và giới hạn

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.peak
~~~

Ý nghĩa:
- memory.current: memory hiện đang được tính cho cgroup.
- memory.max: giới hạn cgroup; giá trị max nghĩa là không đặt giới hạn cứng ở cấp đó.
- memory.peak: mức peak được ghi nhận trên kernel hỗ trợ file này.

Đường dẫn thực tế có thể khác khi process nằm trong nested cgroup hoặc runtime dùng mount namespace riêng. Xác định cgroup của process trước khi đọc file.

### 6.2. Xem memory events

~~~shell
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.events.local
~~~

Các counter quan trọng trong cgroup v2 có thể gồm:
- low: số lần memory thấp hơn ngưỡng low.
- high: số lần vượt high và bị throttle/reclaim.
- max: số lần chạm memory.max.
- oom: số lần cgroup đi vào tình trạng OOM.
- oom_kill: số process bị OOM killer kết thúc trong cgroup.
- oom_group_kill: số lần group OOM kill nếu kernel hỗ trợ.

memory.events thường có semantics hierarchical, bao gồm descendants. memory.events.local chỉ phản ánh cgroup hiện tại. Hãy so sánh trước/sau sự cố hoặc dùng baseline được lưu từ trước; counter có thể tồn tại từ lần pressure cũ.

### 6.3. Xem kernel log

Tùy quyền truy cập và distribution:

~~~shell
dmesg -T
journalctl -k --since "2026-12-05 10:00:00"
~~~

Tìm thông điệp OOM, cgroup path, PID, process name và memory statistics. Trong container không đặc quyền, dmesg hoặc kernel journal có thể không truy cập được; khi đó cần node-level logs từ đội vận hành hoặc nền tảng.

Kernel log thường là bằng chứng mạnh để xác định OOM killer. Nếu chỉ có exit 137 mà không có cgroup event hoặc kernel evidence, ghi nhận kết luận ở mức chưa xác định.

## 7. Điều tra trên cgroup v1

Một số hệ thống cũ dùng cgroup v1. File và cách tổ chức khác cgroup v2.

Các file có thể gặp trong memory controller:
- memory.usage_in_bytes
- memory.limit_in_bytes
- memory.max_usage_in_bytes
- memory.failcnt
- memory.oom_control

Ví dụ:

~~~shell
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
cat /sys/fs/cgroup/memory/memory.oom_control
~~~

Đường dẫn phụ thuộc mount layout và container runtime. memory.failcnt tăng cho biết các lần charge gặp giới hạn, nhưng không phải bằng chứng duy nhất process đã bị kill. Đọc kernel log và trạng thái runtime để xác nhận.

Không áp dụng tên file cgroup v2 cho v1 hoặc ngược lại. Trước khi viết script giám sát, xác định phiên bản cgroup và path của process.

## 8. Điều tra container bằng Docker

Nếu dùng Docker, kiểm tra trạng thái container:

~~~shell
docker inspect <container>
~~~

Trong output, chú ý:
- State.OOMKilled.
- State.ExitCode.
- State.Error.
- State.FinishedAt.
- State.StartedAt.
- RestartCount.

Lấy log:

~~~shell
docker logs --timestamps <container>
~~~

Nếu container đã restart, kiểm tra log của lần chạy trước khi còn khả dụng và logging driver retention. Runtime có thể giữ trạng thái OOMKilled ngay cả khi application log không có OOME.

State.OOMKilled là bằng chứng runtime đã phân loại container bị OOM kill. Vẫn cần xem memory limit, cgroup metrics và node/kernel logs để tìm nguyên nhân memory tăng từ đâu.

## 9. Điều tra Kubernetes

Kubernetes cung cấp trạng thái container, pod events và log của lần chạy trước.

### 9.1. Xem pod và container state

~~~shell
kubectl get pod <pod> -n <namespace> -o wide
kubectl describe pod <pod> -n <namespace>
~~~

Trong phần container status, xem:
- Last State.
- Reason.
- Exit Code.
- Started/Finished time.
- Restart Count.

Reason OOMKilled cho biết container bị báo OOM kill. Reason Error hoặc Completed cần đọc thêm exit code và application behavior. Pod phase Failed không tự giải thích nguyên nhân.

### 9.2. Lấy log lần chạy trước

~~~shell
kubectl logs <pod> -n <namespace> -c <container> --previous
~~~

Dùng --previous khi container đã restart và runtime còn giữ log của instance trước. Log có thể bị thiếu nếu process bị SIGKILL hoặc logging pipeline chưa flush.

### 9.3. Xem events

~~~shell
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Tìm các event:
- Killing.
- OOMKilled hoặc memory-related event.
- Unhealthy và liveness probe failure.
- Evicted / node memory pressure.
- Scaling, rollout hoặc deletion.

Tên và nội dung event có thể khác theo phiên bản Kubernetes và runtime. Kết hợp describe pod, node condition và container status.

### 9.4. Phân biệt probe failure với OOM

Nếu liveness probe thất bại, kubelet có thể restart container. Dấu hiệu:
- Event Unhealthy hoặc liveness probe failed.
- Container restart tăng.
- Termination reason có thể là Error hoặc code do process/runtime.
- Cgroup oom_kill không tăng tương ứng.

Probe có thể thất bại do JVM bị stop-the-world, CPU starvation hoặc downstream timeout. Một probe quá nghiêm ngặt cũng có thể tạo restart loop dù không có OOM.

### 9.5. Kiểm tra resource requests và limits

Xem manifest/deployment đang áp dụng để xác định:
- memory request.
- memory limit.
- CPU request/limit.
- JVM heap sizing flags.
- Liveness/readiness/startup probes.
- terminationGracePeriodSeconds.

Memory request ảnh hưởng scheduling và QoS; memory limit thường là giới hạn cgroup. Không suy ra limit thực tế chỉ từ giá trị request.

## 10. Điều tra trên Windows

Windows không dùng Linux OOM killer hoặc cgroup v2. Cần phân biệt Java OOME với process bị Windows hoặc platform supervisor kết thúc.

Nguồn quan sát:
- Event Viewer, đặc biệt System và Application logs.
- Resource exhaustion hoặc commit-limit events.
- Windows Error Reporting (WER) nếu có crash.
- Task Manager/Resource Monitor.
- Performance Monitor.
- Container runtime/orchestrator events nếu Java chạy trong Windows container.

Các metric hữu ích:
- Process Private Bytes.
- Working Set.
- Virtual Bytes.
- System committed bytes và commit limit.
- Available memory.
- Thread count và handle count.

Working Set không bằng Java heap used. Private Bytes và commit accounting cũng không phải cùng khái niệm với RSS Linux. Dùng đúng semantics của Windows counter khi đối chiếu.

Nếu process biến mất mà không có Java OOME, kiểm tra Windows event logs, service manager, job object/container limits và supervisor logs.

## 11. Chuẩn bị JVM để thu thập bằng chứng trước sự cố

Chẩn đoán OOM cần chuẩn bị từ trước. Khi process đã bị SIGKILL, không thể yêu cầu JVM tạo dump hồi tố.

### 11.1. Heap dump khi JVM ném OOME

Có thể cấu hình:

~~~shell
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/diagnostics/heap
~~~

JVM có thể tạo heap dump khi gặp OOME mà HotSpot hỗ trợ cơ chế này. Hãy bảo đảm:
- Đường dẫn tồn tại và có quyền ghi.
- Volume còn đủ dung lượng.
- File dump được bảo vệ vì có thể chứa dữ liệu nhạy cảm.
- Có retention/cleanup policy.
- Có giới hạn vận hành để dump không làm đầy filesystem.

Heap dump thường có kích thước lớn và có thể làm sự cố nặng hơn nếu ổ đĩa đã gần đầy. HeapDumpOnOutOfMemoryError không giúp khi kernel giết tiến trình bằng SIGKILL trước khi JVM ném OOME.

### 11.2. Fatal error log

Có thể đặt đường dẫn:

~~~shell
-XX:ErrorFile=/diagnostics/hs_err_pid%p.log
~~~

HotSpot có thể tạo hs_err_pid log khi gặp fatal VM error/native crash. OOM killer không phải fatal error do JVM xử lý, nên không kỳ vọng file này luôn xuất hiện sau SIGKILL.

### 11.3. GC logging

Trên JDK 9+:

~~~shell
-Xlog:gc*=info,safepoint=info:file=/diagnostics/gc.log:time,uptime,level,tags
~~~

GC log giúp xem heap occupancy, collection frequency, pause, cause và thời điểm áp lực tăng. Với sự cố native/container, log này chỉ là một phần bằng chứng.

### 11.4. Native Memory Tracking

Bật khi JVM khởi động:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

Sau đó có thể truy vấn:

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
~~~

NMT giúp phân loại một số native memory do HotSpot quản lý. Nó không theo dõi đầy đủ mọi allocation của JNI hoặc thư viện native bên thứ ba và không bằng toàn bộ cgroup memory.

### 11.5. JFR recording

Có thể bật recording có thời hạn hoặc dùng cấu hình continuous recording theo chính sách vận hành. JFR giúp nối GC, allocation, thread, CPU và application events theo timeline.

Không dựa vào việc recording sẽ luôn được lưu hoàn chỉnh khi process nhận SIGKILL. Hãy cấu hình dump/retention phù hợp và dùng external monitoring để giữ bằng chứng độc lập với vòng đời JVM.

## 12. Đọc memory budget của JVM trong container

Giới hạn container phải chứa nhiều nhóm memory cùng lúc:

~~~text
Container memory limit
    |
    +-- Java heap
    +-- Metaspace / compressed class space
    +-- Code cache
    +-- Direct buffers
    +-- Platform thread stacks
    +-- GC / JIT / JVM native structures
    +-- JNI / native libraries / FFM allocations
    +-- Mapped pages và file cache theo cgroup accounting
    +-- Agent, sidecar hoặc process khác trong cùng cgroup
    +-- Headroom cho burst
~~~

Không cộng cơ học mọi metric vì chúng có thể overlap hoặc đo những khía cạnh khác nhau. Nhưng cần bảo đảm tổng nhu cầu thực tế nằm trong giới hạn memory accounting của container.

### 12.1. JVM container awareness

Các JDK hiện đại trên Linux có hỗ trợ container awareness để nhận diện CPU/memory limits. Tuy nhiên, hãy xác minh đúng runtime, vendor, build và flags.

Có thể kiểm tra:

~~~shell
jcmd <pid> VM.flags -all
jcmd <pid> VM.system_properties
~~~

Startup logging của HotSpot có thể cung cấp thông tin container detection trên các build hỗ trợ:

~~~shell
-Xlog:os+container=info
~~~

Không giả định JVM luôn nhìn thấy limit chính xác nếu đang dùng JDK cũ, container runtime khác thường hoặc flags override ergonomics.

### 12.2. Xmx phải để lại native headroom

Ví dụ minh họa: container limit 8 GiB không có nghĩa nên đặt Xmx=8g. JVM còn cần Metaspace, direct buffers, code cache, thread stacks, GC/JIT structures, JNI/native libraries và headroom.

Lập ngân sách bằng số liệu peak:
1. Heap committed/used và live set.
2. Direct/mapped buffer pools.
3. NMT categories.
4. Thread count và stack usage.
5. RSS/cgroup memory peak.
6. Native library allocations chưa được NMT theo dõi.
7. Sidecar/process khác cùng cgroup.
8. Burst và deploy overlap.

Chọn Xmx sau khi đo các nhóm còn lại. MaxRAMPercentage cũng cần được hiểu trong bối cảnh container limit và native headroom; không phải một công thức tự động đảm bảo process luôn nằm dưới limit.

### 12.3. Native thread và PID limit

Nếu OOME là unable to create native thread, kiểm tra cả memory lẫn process limits:
- pids.current và pids.max trên cgroup v2.
- Thread count trong JVM.
- ulimit -u hoặc systemd TasksMax.
- -Xss.
- Executor/pool sizing.
- Thread leak.

Một process có thể chạm pids.max dù memory.current còn thấp hơn memory.max.

## 13. Xây dựng timeline bằng chứng

Khi process chết, cần đặt các nguồn dữ liệu lên cùng một trục thời gian.

| Nguồn | Câu hỏi |
|---|---|
| Application log | Có Java OOME, shutdown hook hay final log không? |
| GC log | Heap có gần max? Có Full GC, allocation failure hoặc post-GC live set cao? |
| JFR | Allocation, CPU, GC, thread và application event thay đổi ra sao? |
| Heap dump | Object nào giữ heap? Có thể xác định retained graph không? |
| NMT | Native memory category nào tăng? |
| cgroup memory | memory.current/peak có chạm memory.max? |
| cgroup events | oom, oom_kill hoặc max counters tăng không? |
| Kernel log | Có dòng OOM killer và PID/process name không? |
| Container runtime | OOMKilled, exit code, finish time và restart count? |
| Orchestrator events | Probe failure, eviction, rollout hoặc deletion? |
| Host metrics | Available memory, swap, commit pressure và node pressure? |

Dùng timestamp thống nhất hoặc quy đổi timezone rõ ràng. Log JVM có thể dùng uptime, trong khi platform events dùng wall clock. Cần liên kết PID/container ID và thời điểm start của đúng instance; PID có thể được tái sử dụng sau restart.

## 14. Quy trình phân loại sự cố

Khi Java process dừng bất thường:

1. **Xác định instance:** PID, container ID, pod UID, start/finish time và restart count.
2. **Kiểm tra termination state:** exit code, signal, reason và runtime error.
3. **Tìm Java OOME:** đọc application log, exception stack trace và heap dump.
4. **Nếu không có OOME:** không kết luận ngay; kiểm tra log có bị cắt hoặc process bị kill trước khi flush không.
5. **Kiểm tra cgroup:** memory.current/peak/max và memory.events trước/sau sự cố.
6. **Kiểm tra kernel/node:** tìm OOM killer message, node pressure và PID bị kill.
7. **Kiểm tra platform:** liveness/startup probe, rollout, scale-down, eviction, deletion và grace-period timeout.
8. **Đối chiếu JVM memory:** heap, Metaspace, direct buffers, stacks, NMT và native allocations.
9. **Đối chiếu CPU/PID:** throttling, scheduler pressure, thread count và pids limit.
10. **Xây dựng timeline:** nối JVM, cgroup, kernel, runtime và orchestrator.
11. **Phân loại mức chắc chắn:** JVM OOME, cgroup/OS OOM kill, platform stop hoặc chưa đủ bằng chứng.
12. **Sửa nguyên nhân:** heap/live set, native memory, concurrency, resource limit, probe hoặc shutdown behavior.
13. **Tái hiện và xác minh:** cùng workload, cùng limit và cùng JDK; theo dõi peak memory và restart reason.
14. **Lưu artifact:** logs, event snapshots, heap dump/JFR/NMT và cấu hình đã dùng theo retention policy.

## 15. Cây quyết định nhanh

~~~mermaid
flowchart TD
    A["Java process dừng hoặc restart"] --> B{"Có Java OutOfMemoryError trong log?"}
    B -->|Có| C["Phân loại OOME message"]
    C --> D["Heap / Metaspace / Direct / Native thread / Native allocation"]
    D --> E["Dùng heap dump, GC log, NMT, JFR và metrics phù hợp"]
    B -->|Không| F{"Container/runtime báo OOMKilled?"}
    F -->|Có| G["Kiểm tra cgroup events và kernel OOM log"]
    F -->|Không| H{"Có termination/probe/eviction/rollout event?"}
    H -->|Có| I["Điều tra platform stop và grace period"]
    H -->|Không| J["Kiểm tra SIGKILL, host logs, supervisor và log truncation"]
    G --> K["Xây dựng timeline và tính memory budget"]
    I --> K
    J --> K
    E --> K
~~~

Cây quyết định giúp chọn hướng điều tra, nhưng kết luận cuối cùng vẫn phải dựa trên bằng chứng có timestamp và đúng process instance.

## 16. Ví dụ sự cố

### 16.1. JVM ném Java heap space và tạo heap dump

Dấu hiệu:
- Application log có OutOfMemoryError: Java heap space.
- Process có thể tiếp tục chạy hoặc kết thúc tùy cách exception được xử lý.
- Heap dump được tạo tại đường dẫn cấu hình.
- GC log cho thấy post-GC heap occupancy cao.

Kết luận ban đầu: JVM đã phát hiện heap allocation failure. Tiếp theo phân tích heap dump để tìm retained object, cache hoặc working set hợp lệ. Không cần kernel OOM killer để tạo ra lỗi này.

### 16.2. Container exit 137 và cgroup oom_kill tăng

Dấu hiệu:
- Container exit code 137.
- Runtime báo OOMKilled.
- cgroup memory.events có oom_kill tăng.
- Kernel log ghi process Java bị kill.
- Application log dừng đột ngột, không có OOME hoặc shutdown hook.

Kết luận: bằng chứng phù hợp với cgroup/OS OOM kill. Phân tích memory.current/peak, heap sizing, direct buffers, NMT, native libraries và các process cùng cgroup để tìm nguồn vượt limit.

### 16.3. Exit 137 nhưng không có OOM evidence

Dấu hiệu:
- Exit code 137.
- Không có Java OOME.
- cgroup oom_kill không tăng.
- Có operator event hoặc supervisor log ghi gửi SIGKILL.

Kết luận: process bị SIGKILL nhưng chưa có bằng chứng OOM killer. Điều tra platform stop, grace period hoặc thao tác quản trị. Không gắn nhãn OOM chỉ từ code 137.

### 16.4. Kubernetes restart sau liveness probe failure

Dấu hiệu:
- Pod events ghi liveness probe failed.
- Container restart count tăng.
- Không có OOMKilled reason hoặc cgroup oom_kill mới.
- GC pause dài hoặc CPU starvation có thể trùng thời điểm.

Kết luận: kubelet restart container do probe. GC pause/CPU pressure có thể là yếu tố khiến probe timeout, nhưng termination trigger là health-check policy. Điều chỉnh probe sau khi đo startup time, pause và request behavior.

### 16.5. JVM báo unable to create native thread

Dấu hiệu:
- Application log có OutOfMemoryError: unable to create native thread.
- Heap còn thấp.
- Thread count cao hoặc pids.current gần pids.max.
- Có thể thấy nhiều thread pool không giới hạn.

Kết luận: đây là lỗi tạo platform thread. Điều tra thread lifecycle, pool sizing, stack size và process/PID limits; không xử lý như Java heap leak mặc định.

### 16.6. Java heap thấp nhưng cgroup memory chạm limit

Dấu hiệu:
- Heap used thấp hơn nhiều so với Xmx.
- Direct buffer pool hoặc NMT native categories tăng.
- cgroup memory.current gần memory.max.
- Container bị OOMKilled.

Kết luận: tổng process/container memory mới là giới hạn thực tế. Điều tra direct buffers, Metaspace, thread stacks, JNI/native libraries, mapped pages và sidecar; tính lại Xmx để dành native headroom.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Exit code 137 chứng minh OOM killer | Nó thường biểu diễn SIGKILL; phải kiểm tra cgroup/kernel/runtime evidence |
| Không có OOME nghĩa là không có memory pressure | SIGKILL có thể kết thúc JVM trước khi Java ghi exception |
| Heap dump luôn được tạo khi process hết memory | HeapDumpOnOutOfMemoryError chỉ hoạt động khi JVM xử lý OOME; không chạy sau SIGKILL |
| -Xmx là giới hạn tổng memory process | Heap chỉ là một phần; native memory và container accounting còn nhiều nhóm |
| Container memory chỉ tính Java heap | Cgroup có thể tính native memory, mapped pages, file cache và process khác |
| OOMKilled và Evicted giống nhau | OOMKilled là container OOM kill; Evicted là quyết định eviction của kubelet |
| Exit 143 luôn có nghĩa deploy | Nó thường biểu diễn SIGTERM; cần event timeline để biết caller và lý do |
| Shutdown hook không chạy chứng minh OOM kill | SIGKILL, crash, host failure hoặc force stop đều có thể bỏ qua hook |
| NMT bằng toàn bộ RSS | NMT chỉ theo dõi một số nhóm JVM; native library và OS accounting có thể khác |
| Thread OOME luôn do thiếu heap | Có thể do pids limit, process limit, stack hoặc native resources |
| Tăng Xmx sẽ tránh container OOM | Tăng Xmx có thể làm tổng memory vượt cgroup limit |
| DisableExplicitGC giải quyết OOM killer | Explicit GC và cgroup OOM là hai vấn đề khác nhau |
| JFR luôn flush khi JVM bị kill | SIGKILL có thể ngăn recording được đóng/dump hoàn chỉnh |
| Restart count tăng nghĩa ứng dụng bị crash | Restart có thể do probe, rollout, eviction hoặc operator action |

## 18. Ghi nhớ

- Phân biệt JVM OOME, OS/cgroup OOM kill và platform-initiated stop trước khi chọn cách sửa.
- OOME có message cụ thể như Java heap space, Metaspace, direct buffer memory hoặc unable to create native thread.
- Kernel OOM kill thường gửi SIGKILL; JVM không thể bắt signal, chạy shutdown hook hoặc tạo heap dump sau đó.
- Exit 137 thường biểu diễn SIGKILL nhưng không tự chứng minh OOM killer là bên gửi.
- Exit 143 thường biểu diễn SIGTERM; kiểm tra grace period và platform events.
- Container memory gồm heap và nhiều nhóm native/OS-accounted memory; -Xmx phải để lại headroom.
- Cgroup v2: xem memory.current, memory.max, memory.peak và memory.events/oom_kill.
- Cgroup v1 dùng file memory controller khác; xác định version trước khi đọc metrics.
- Kernel log, Docker State.OOMKilled và Kubernetes termination reason là các nguồn bằng chứng quan trọng.
- Kubernetes Evicted, probe failure, rollout và OOMKilled là các tình huống khác nhau.
- HeapDumpOnOutOfMemoryError hữu ích cho JVM OOME nhưng không chạy sau SIGKILL.
- NMT, GC log, JFR, BufferPoolMXBean, RSS và cgroup metrics đo những phạm vi khác nhau; cần đối chiếu thay vì cộng cơ học.
- OOME unable to create native thread có thể do pids/process limits chứ không chỉ RAM.
- Xây dựng timeline từ đúng process/container instance, timestamp và termination reason trước khi kết luận.
- Sửa theo bằng chứng: retained heap, native memory, concurrency, container limit, probe hoặc shutdown lifecycle.

Khi Java process biến mất, hãy tìm termination reason và bằng chứng ở cả JVM lẫn nền tảng. Java exception cho biết JVM đã phát hiện allocation failure; cgroup/kernel log cho biết OS đã kill process; orchestrator events cho biết nền tảng đã yêu cầu dừng hoặc evict. Chỉ khi nối được các nguồn này trên cùng timeline mới có thể phân biệt chính xác OOM trong JVM với OOM killer hoặc một lần platform stop.

## Tài liệu tham khảo

- Java Virtual Machine options and troubleshooting: https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html
- HotSpot Garbage Collection Tuning Guide: https://docs.oracle.com/en/java/javase/24/gctuning/
- Native Memory Tracking: https://docs.oracle.com/en/java/javase/24/vm/native-memory-tracking.html
- Linux cgroup v2 memory controller: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Linux Out Of Memory handling: https://docs.kernel.org/mm/oom.html
- Docker container inspect reference: https://docs.docker.com/reference/cli/docker/inspect/
- Kubernetes Pod lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes resource management: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/

