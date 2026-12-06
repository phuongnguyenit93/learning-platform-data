# Thu thập bằng chứng khi tiến trình container bị dừng hoặc khởi động lại

Khi một Java process trong container dừng hoặc khởi động lại, dấu hiệu nhìn thấy đầu tiên thường chỉ là một dòng log cuối cùng, exit code hoặc số lần restart tăng. Những dữ kiện đó chưa đủ để giải thích điều gì đã xảy ra. Process có thể tự thoát, JVM ném lỗi, kernel OOM killer gửi SIGKILL, kubelet restart do probe, Deployment thay pod, node bị shutdown hoặc runtime gặp sự cố.

Điều tra đáng tin cậy cần thu thập bằng chứng từ nhiều lớp độc lập:

- **Ứng dụng và JVM:** log startup/shutdown, exception, GC log, JFR, heap dump và fatal error log.
- **Container runtime:** container ID, exit code, signal, state, restart count, image digest và runtime events.
- **Orchestrator:** Pod status, previous container state, events, probe failures, rollout, eviction và termination timeline.
- **Kernel/cgroup/node:** memory pressure, OOM events, CPU throttling, PID limits, kernel logs và node conditions.
- **Hạ tầng quan sát bên ngoài:** log tập trung, metrics, traces, audit events và artifact được lưu ngoài filesystem của container.

Điểm quan trọng là bằng chứng phải sống lâu hơn process gặp sự cố. Khi container bị xóa hoặc process nhận SIGKILL, dữ liệu chỉ nằm trong memory, filesystem tạm hoặc JFR repository nội bộ có thể biến mất. Vì vậy, cần chuẩn bị cơ chế thu thập và lưu trữ trước khi xảy ra incident.

Bài học này hướng dẫn xác định đúng process instance, thiết kế evidence pipeline, thu thập log và trạng thái container, lưu dữ liệu JVM, lấy kernel/cgroup evidence, xây dựng timeline và thực hiện một runbook sau restart.

## 1. Bằng chứng cần trả lời những câu hỏi nào?

Mục tiêu của evidence collection không chỉ là biết process đã dừng. Cần trả lời:

1. Process nào đã dừng: PID, container ID, pod UID và instance start time là gì?
2. Ai yêu cầu hoặc thực hiện việc dừng: JVM, ứng dụng, kernel, container runtime, kubelet, operator hay node supervisor?
3. Process kết thúc như thế nào: exit bình thường, Java exception, fatal VM error, signal hay force kill?
4. Sự kiện xảy ra khi nào: startup, warm-up, traffic spike, GC pause, probe failure, rollout hay node pressure?
5. Tài nguyên nào thay đổi trước khi dừng: heap, RSS, cgroup memory, CPU, thread/PID, file descriptor hay disk?
6. Có request hoặc message nào đang xử lý dở không?
7. Bằng chứng nào còn thiếu và nguồn nào có thể cung cấp?
8. Nguyên nhân đã được xác nhận hay mới là giả thuyết?

### 1.1. Phân biệt sự kiện, dấu hiệu và kết luận

| Loại | Ví dụ | Giá trị |
|---|---|---|
| Sự kiện trực tiếp | JVM ghi OutOfMemoryError; kernel log ghi Killed process; Kubernetes báo OOMKilled | Bằng chứng mạnh về điều đã xảy ra |
| Dấu hiệu | Exit code 137; restart count tăng; log dừng đột ngột | Gợi ý hướng điều tra nhưng chưa đủ kết luận |
| Tương quan | RSS tăng trước restart; latency tăng cùng thời điểm | Gợi ý mối liên hệ cần xác minh |
| Giả thuyết | Native memory leak làm cgroup vượt limit | Cần thêm bằng chứng để xác nhận |
| Kết luận | cgroup oom_kill tăng, kernel log xác nhận PID bị kill, memory peak chạm limit | Có nhiều nguồn độc lập hỗ trợ |

Không nâng một dấu hiệu thành kết luận. Ví dụ exit code 137 thường biểu diễn SIGKILL, nhưng signal có thể do kernel, operator hoặc supervisor gửi. Cần xem runtime state, cgroup counters và node logs.

### 1.2. Một sự cố có thể có nhiều nguyên nhân liên tiếp

Ví dụ:
1. Native buffer usage tăng.
2. Cgroup memory tiến gần memory.max.
3. Kernel reclaim làm latency tăng.
4. Liveness probe timeout.
5. Kubelet restart container.
6. Container mới khởi động nhưng vẫn gặp memory pressure.

Trong chuỗi này, probe failure là trigger trực tiếp của restart, còn memory pressure có thể là nguyên nhân nền. Evidence phải giữ được toàn bộ timeline để tránh sửa sai lớp.

## 2. Xác định chính xác process instance

Một PID không phải định danh bền vững. PID có thể được tái sử dụng sau khi process kết thúc. Container restart thường tạo container ID mới; Pod có thể giữ cùng tên nhưng có UID hoặc container instance khác.

### 2.1. Bộ định danh nên ghi nhận

| Định danh | Ý nghĩa |
|---|---|
| Service/application name | Dịch vụ logic |
| Deployment/StatefulSet/Job | Workload controller |
| Namespace | Phạm vi Kubernetes |
| Pod name và pod UID | Tên và identity của một pod instance |
| Container name và container ID | Container trong pod và instance cụ thể |
| Image digest | Artifact image thực sự được chạy |
| Host/node name và node UID | Máy chạy container |
| Container PID và host PID | PID trong namespace và PID trên host nếu có |
| Process start time | Thời điểm process cụ thể được tạo |
| JVM runtime version | Vendor, feature version, patch/build |
| Application build/version | Git SHA hoặc artifact version |
| Restart count | Số lần container đã restart trong vòng đời pod |

Không chỉ lưu pod name. Một pod có thể restart container nhiều lần mà tên pod không đổi. Container ID và startedAt giúp phân biệt các lần chạy.

### 2.2. Gắn instance identity vào log

Mỗi log record nên có các field có thể lọc:
- service
- environment
- namespace
- pod
- pod_uid
- container
- container_id
- node
- process_id
- process_start_time
- application_version
- image_digest
- jdk_vendor
- jdk_version

Không cần lặp tất cả field trong mọi message nếu log collector có thể enrich metadata. Nhưng phải bảo đảm mọi record có thể liên kết tới đúng process/container instance.

### 2.3. PID namespace và host PID

Trong container, PID 1 thường là process đầu tiên trong PID namespace. Java có thể chạy dưới PID 1 hoặc là child process của entrypoint wrapper.

Trên host, PID của cùng process có thể khác. Khi thu thập kernel logs hoặc core dump, cần xác định đúng host PID và container ID. Tránh nối một dòng kernel log với một PID trong container mà không xác minh namespace mapping.

Nếu shell wrapper không dùng exec, shell có thể là PID 1 và JVM là child. Điều này ảnh hưởng signal forwarding, exit code và việc runtime theo dõi process chính.

## 3. Chuẩn bị evidence pipeline trước incident

Bằng chứng quan trọng nhất thường bị mất khi process chết. Hãy thiết kế pipeline để dữ liệu được chuyển ra ngoài container liên tục.

### 3.1. Log ra stdout/stderr

Trong container, cách phổ biến là ghi application logs ra stdout/stderr để runtime hoặc node agent thu thập. Tránh chỉ ghi log vào filesystem writable layer của container.

Nguyên tắc:
- Log có timestamp và timezone rõ ràng.
- Dùng structured logging khi có thể.
- Có level phù hợp, không ghi toàn bộ payload nhạy cảm.
- Ghi startup marker và shutdown marker.
- Ghi exception đầy đủ, giữ nguyên cause chain.
- Ghi duration của từng startup/shutdown phase.
- Đảm bảo log collector có buffer và retry policy phù hợp.
- Thiết lập retention, quota và cảnh báo khi log pipeline ngừng hoạt động.

Nếu process bị SIGKILL, các buffer chưa flush có thể mất. Ghi log quan trọng sớm, cấu hình logger phù hợp và không dựa vào một dòng cuối cùng làm bằng chứng duy nhất.

### 3.2. Log tập trung và node-level collection

Log collector chạy bên ngoài JVM có thể tiếp tục thu thập khi Java process đã chết. Tùy môi trường, đó có thể là:
- Container runtime logging driver.
- Node agent hoặc DaemonSet.
- Log forwarder.
- Sidecar collector.
- Platform-managed logging service.

Sidecar cũng có thể bị dừng cùng pod hoặc cùng node. Với incident quan trọng, cần biết buffer và retry của collector có tồn tại ngoài lifecycle của container hay không.

### 3.3. Metrics phải được scrape liên tục

Thu thập metrics theo chu kỳ để có baseline và peak:
- Container memory usage, working set, limit và peak.
- CPU usage, throttling và quota.
- Restart count, exit reason và probe failure.
- Heap used/committed/max.
- GC pause và allocation rate.
- Metaspace, direct buffer pools và thread count.
- Request rate, in-flight requests, latency và error rate.
- Queue depth, connection pool và downstream latency.

Nếu chỉ scrape metrics sau khi restart, trạng thái trước sự cố đã mất. Lưu time series bên ngoài node/container với retention đủ dài để điều tra.

### 3.4. Lưu trữ artifact ngoài container

Các artifact lớn như heap dump, JFR, core dump và hs_err_pid log cần được ghi vào volume hoặc storage có lifecycle phù hợp:
- Persistent volume.
- Object storage thông qua uploader/agent.
- Node-level artifact directory có retention.
- Diagnostic volume riêng có quota.

Không lưu duy nhất trong container writable layer nếu container có thể bị xóa. Bảo đảm process user có quyền ghi, dung lượng đủ và artifact được gắn đúng instance identity.

## 4. Đồng bộ timestamp và timeline

Một incident thường có dữ liệu từ JVM, kernel, container runtime, kubelet, control plane và monitoring. Nếu timestamp không thống nhất, thứ tự sự kiện có thể bị diễn giải sai.

### 4.1. Ghi cả wall clock và monotonic duration

Wall clock giúp liên kết giữa hệ thống:
- UTC timestamp.
- Timezone được chuẩn hóa.
- Clock synchronization status.
- Process/container start time.

Monotonic clock giúp đo duration bên trong process:
- Startup phase duration.
- Warm-up duration.
- Request duration.
- Shutdown phase duration.

Không dùng System.currentTimeMillis để đo elapsed time nếu clock có thể bị điều chỉnh. Dùng System.nanoTime cho duration trong cùng process.

### 4.2. Đừng trộn uptime và wall-clock timestamp

GC log có thể ghi time và uptime; JFR có thể lưu timestamp theo recording; application log có wall clock; kernel log có format riêng. Khi phân tích:
1. Xác định timezone của từng nguồn.
2. Ghi thời điểm JVM start.
3. Quy đổi uptime về wall clock bằng process start timestamp.
4. Xem clock skew giữa node và control plane.
5. Giữ nguyên timestamp gốc cùng timestamp đã chuẩn hóa.

### 4.3. Timeline mẫu

| Thời điểm UTC | Nguồn | Sự kiện |
|---|---|---|
| 10:00:00 | Application | JVM instance khởi động |
| 10:00:12 | Application | Readiness chuyển true |
| 10:04:30 | Metrics | Cgroup memory tăng nhanh |
| 10:04:42 | Kernel/cgroup | memory.max và oom counters thay đổi |
| 10:04:43 | Runtime | Container kết thúc |
| 10:04:44 | Kubernetes | LastState ghi nhận termination |
| 10:04:50 | Kubernetes | Container mới bắt đầu |
| 10:05:08 | Application | Instance mới readiness true |

Bảng chỉ là ví dụ. Khi điều tra thật, mỗi mốc cần có nguồn và identity cụ thể.

## 5. Thu thập bằng chứng từ JVM

JVM có thể cung cấp dữ liệu rất hữu ích khi nó còn sống hoặc khi lỗi được JVM phát hiện. Nhưng không phải cơ chế nào cũng hoạt động nếu kernel gửi SIGKILL.

### 5.1. Application startup và shutdown markers

Ghi các mốc:
- JVM/application process started.
- Application main entered.
- Framework initialization completed.
- Listener opened.
- Dependency connections ready.
- Warm-up completed.
- Readiness changed.
- SIGTERM received.
- Drain started/completed.
- Shutdown hooks started/completed.
- Process exit.

Mỗi marker nên ghi process instance ID và duration. Nếu có shutdown hook, log ngay khi bắt đầu và sau từng bước cleanup; một dòng “shutdown started” không chứng minh cleanup đã hoàn tất.

### 5.2. Heap dump khi JVM ném OOME

Có thể cấu hình:

~~~shell
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/diagnostics/heap
~~~

Cơ chế này hữu ích khi JVM ném OutOfMemoryError và HotSpot có thể tạo heap dump. Nó không chạy khi process bị SIGKILL trước khi JVM xử lý OOME.

Chuẩn bị:
- Volume có đủ dung lượng.
- Directory tồn tại và writable.
- Tên artifact có thể phân biệt instance.
- Retention và upload policy.
- Quyền truy cập hạn chế vì heap dump có thể chứa dữ liệu nhạy cảm.
- Theo dõi disk pressure để dump không làm đầy volume.

Heap dump có thể rất lớn. Đừng tạo dump liên tục khi restart loop; cân nhắc sampling/trigger có kiểm soát và lưu lại một số artifact đại diện.

### 5.3. Fatal error log

Đặt đường dẫn:

~~~shell
-XX:ErrorFile=/diagnostics/hs_err_pid%p.log
~~~

HotSpot có thể tạo hs_err_pid log khi gặp fatal VM error hoặc native crash. File này có thể chứa:
- Signal hoặc exception.
- Problematic frame.
- Native và Java stack.
- Loaded libraries.
- JVM flags và runtime version.
- OS/CPU information.
- Thread state và memory summary tùy trường hợp.

OOM killer gửi SIGKILL không phải fatal error được JVM xử lý; không kỳ vọng hs_err_pid log sẽ luôn xuất hiện.

### 5.4. GC unified logging

Trên JDK 9 trở lên, có thể bật log có rotation:

~~~shell
-Xlog:gc*=info,safepoint=info:file=/diagnostics/gc-%t.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Kiểm tra cú pháp và tag trên JDK mục tiêu bằng:

~~~shell
java -Xlog:help -version
~~~

GC log giúp xác định:
- Heap occupancy trước/sau collection.
- Cause và loại GC.
- Pause duration.
- Concurrent phase duration.
- Safepoint synchronization.
- Thời điểm memory pressure tăng.

Log file phải nằm trên volume hoặc được ship ra ngoài. Nếu chỉ ghi trong container filesystem, artifact có thể mất khi container bị xóa.

### 5.5. Native Memory Tracking

Bật NMT khi JVM khởi động:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

Khi process còn sống:

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT có thể giúp phân loại một số native memory do HotSpot quản lý như Thread, Class, Code, GC và Internal. Nó không bao phủ đầy đủ mọi allocation của JNI hoặc thư viện native bên thứ ba và không bằng cgroup memory.

Không thể bật NMT đầy đủ hồi tố sau khi process đã chạy. Nếu cần bằng chứng native memory, bật từ startup và lưu baseline/diff theo chu kỳ.

### 5.6. JFR và recording liên tục

JFR có thể ghi GC, allocation, compilation, thread, CPU và custom application events. Ví dụ bật recording khi JVM khởi động:

~~~shell
-XX:StartFlightRecording=name=container-runtime,settings=profile,disk=true,maxage=30m,maxsize=512m,filename=/diagnostics/runtime.jfr
~~~

Cấu hình thực tế cần được kiểm tra trên JDK mục tiêu. Có thể dùng jcmd khi process còn sống:

~~~shell
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=container-runtime filename=/diagnostics/runtime-snapshot.jfr
~~~

JFR hữu ích để xem xu hướng trước restart nếu recording được lưu và dump ra volume bền vững. Tuy nhiên:
- SIGKILL có thể ngăn JVM đóng recording hoặc thực hiện dumponexit.
- Recording chỉ nằm trong repository nội bộ của process có thể mất khi process chết.
- Event lifecycle tần suất cao có thể làm file lớn.
- JFR không thay thế external metrics và platform events.

Với sự cố nghiêm trọng, cân nhắc periodic dump hoặc cơ chế external trigger để lưu snapshot khi có cảnh báo, trước khi process bị kết thúc.

### 5.7. Thread dump trước khi process chết

Nếu process còn phản hồi, có thể lấy:

~~~shell
jcmd <pid> Thread.print
jcmd <pid> Thread.dump_to_file -format=json /diagnostics/threads.json
~~~

Thread dump giúp tìm:
- Deadlock hoặc lock contention.
- Thread pool exhaustion.
- Blocked I/O.
- Virtual-thread backlog.
- Shutdown hook bị treo.
- Worker không tiến triển.

Thread dump là snapshot. Nên lấy một vài snapshot cách nhau một khoảng ngắn khi nghi ngờ hang để xem stack có tiến triển không. Tránh tạo quá nhiều dump trong restart loop.

## 6. Container runtime: trạng thái và events

Container runtime là nguồn bằng chứng quan trọng vì nó quan sát lifecycle process từ bên ngoài JVM.

### 6.1. Docker inspect

Lấy trạng thái:

~~~shell
docker inspect <container-id>
~~~

Các field cần lưu:
- Id.
- Image và image digest nếu runtime expose.
- State.Status.
- State.Running.
- State.ExitCode.
- State.OOMKilled.
- State.Error.
- State.StartedAt.
- State.FinishedAt.
- RestartCount.
- HostConfig memory settings.
- Config.Entrypoint và Config.Cmd.

Lưu output trước khi container bị remove. Sau khi container bị xóa, inspect có thể không còn trả về metadata instance đó.

### 6.2. Docker logs và log của lần chạy trước

~~~shell
docker logs --timestamps <container-id>
~~~

Nếu dùng restart policy, cần xác định container ID mới và cũ. Log driver có thể lưu output riêng với container lifecycle; chính sách retention và rotation quyết định dữ liệu còn hay mất.

Không chỉ xem log của container mới. Incident thường nằm trong log của instance trước đó.

### 6.3. Docker events

~~~shell
docker events --since 30m --until 0s
~~~

Events có thể giúp xác định:
- Container die/start/restart.
- OOM event nếu runtime phát ra.
- Stop/kill signal.
- Image pull và create.
- Network hoặc volume lifecycle.

Event history không phải kho lưu trữ dài hạn. Hãy forward runtime events ra hệ thống log/audit tập trung.

### 6.4. Container runtime khác

Trong Kubernetes, runtime có thể là containerd hoặc CRI-O. Công cụ như crictl và runtime logs có thể hữu ích khi điều tra node-level. Cú pháp và quyền truy cập phụ thuộc môi trường; thường cần node access hoặc quyền vận hành.

Không giả định Docker CLI tồn tại trên node Kubernetes. Dùng công cụ và API của runtime thực tế.

## 7. Kubernetes: Pod status, previous logs và Events

Kubernetes có nhiều nguồn thông tin về lần container trước và lý do pod thay đổi trạng thái.

### 7.1. Lưu pod YAML và describe output

~~~shell
kubectl get pod <pod> -n <namespace> -o yaml
kubectl describe pod <pod> -n <namespace>
~~~

Các trường cần xem:
- metadata.uid.
- metadata.creationTimestamp.
- spec.nodeName.
- container image và resources.
- startup/readiness/liveness probes.
- terminationGracePeriodSeconds.
- status.containerStatuses.
- restartCount.
- state và lastState.
- reason, exitCode, signal, startedAt, finishedAt.
- containerID và imageID.

Lưu cả YAML và describe output ngay sau incident. Một pod có thể bị xóa hoặc thay thế, khiến việc truy xuất sau đó khó hơn.

### 7.2. Previous container logs

~~~shell
kubectl logs <pod> -n <namespace> -c <container> --previous --timestamps
~~~

Tùy chọn --previous lấy log của instance container trước trong cùng pod nếu runtime còn giữ. Nếu pod đã bị thay bằng pod UID mới hoặc container log đã bị rotate/cleanup, dữ liệu có thể không còn.

Thu log ngay sau restart, trước khi có nhiều lần restart tiếp theo làm mất dấu instance cần điều tra.

### 7.3. Pod events và namespace events

~~~shell
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl describe pod <pod> -n <namespace>
~~~

Tìm:
- BackOff.
- Killing.
- Unhealthy.
- Liveness probe failed.
- Startup probe failed.
- OOMKilled hoặc memory-related messages.
- Evicted.
- FailedScheduling.
- NodeNotReady.
- Preempting hoặc disruption liên quan.
- Rollout, scale-down và deletion.

Events có retention hữu hạn và có thể bị aggregate. Forward events ra hệ thống lưu trữ tập trung nếu cần điều tra dài hạn.

### 7.4. Node condition và node events

~~~shell
kubectl describe node <node>
kubectl get node <node> -o yaml
~~~

Xem:
- MemoryPressure.
- DiskPressure.
- PIDPressure.
- Ready condition.
- Node shutdown/maintenance events.
- Kubelet status.
- Allocatable resources.
- Node capacity và taints.

Một pod có thể bị evict do node pressure mà không phải container bị cgroup OOM kill. Cần xem pod reason và node timeline.

### 7.5. Probe failures

Nếu kubelet restart do liveness/startup probe:
- Lưu event Unhealthy.
- Lưu probe configuration.
- Kiểm tra timeoutSeconds, periodSeconds, failureThreshold.
- Ghép với GC pause, CPU throttling và request latency.
- Xem endpoint health có phụ thuộc remote service không.

Readiness failure thường chỉ làm pod ngừng nhận traffic; liveness/startup failure đủ ngưỡng có thể restart container. Không gộp tất cả probe failures thành một loại.

### 7.6. Rollout và operator actions

Kiểm tra Deployment/StatefulSet history và audit events:
- Rollout mới.
- Scale-down.
- Pod deletion.
- Node drain.
- Manual restart.
- Controller reconciliation.
- Admission policy hoặc automation thay pod.

Kubernetes Events không phải audit log đầy đủ. Nếu cần biết user hoặc controller nào thực hiện action, cần audit logging của API server hoặc platform control plane.

## 8. Linux kernel và cgroup evidence

Nếu nghi ngờ process bị kill do memory pressure, cần bằng chứng từ kernel và cgroup.

### 8.1. Kernel logs

Trên node Linux:

~~~shell
journalctl -k --since "30 minutes ago"
dmesg -T
~~~

Tìm:
- Out of memory.
- Killed process.
- Memory cgroup out of memory.
- PID và process name.
- Cgroup path.
- Memory statistics.
- Node-level OOM hoặc kernel fault.

Container thường không có quyền đọc kernel logs. Thu thập ở node hoặc qua platform observability agent.

### 8.2. Cgroup v2 memory events

Các file thường gặp:

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

Counter quan trọng:
- high: số lần vượt memory.high.
- max: số lần chạm memory.max.
- oom: số lần cgroup vào OOM condition.
- oom_kill: số process bị OOM killer kết thúc.
- oom_group_kill: số group kill nếu kernel hỗ trợ.

Counter thường là cumulative và hierarchical. Lưu baseline hoặc scrape liên tục để biết counter tăng trong incident window. Đọc đúng cgroup path của process, không chỉ root cgroup.

### 8.3. Cgroup v1

Trên hệ thống cũ, memory controller có thể dùng:

~~~shell
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
cat /sys/fs/cgroup/memory/memory.oom_control
~~~

Tên file và semantics khác cgroup v2. Xác định version trước khi viết collector hoặc so sánh metrics.

### 8.4. CPU throttling và PID limits

Container restart không chỉ do memory. Thu thêm:
- cgroup CPU usage/throttling counters.
- CPU quota và cpuset.
- pids.current và pids.max trên cgroup v2.
- Thread count của JVM.
- File descriptor count.
- Disk usage và inode pressure.

CPU throttling có thể khiến liveness probe timeout hoặc shutdown không hoàn tất. PID limit có thể làm JVM không tạo thêm platform thread. Disk full có thể khiến log/JFR/heap dump không ghi được.

## 9. Core dump và fatal crash artifacts

Một số JVM/native failures có thể tạo core dump hoặc hs_err_pid log. Đây là dữ liệu rất giá trị khi process crash trong native code.

### 9.1. Core dump

Trên Linux, core dump phụ thuộc:
- ulimit -c.
- Kernel core_pattern.
- systemd-coredump hoặc core handler.
- Container runtime và mount namespace.
- Disk quota và quyền ghi.
- Host security policy.

Kiểm tra:

~~~shell
ulimit -c
cat /proc/sys/kernel/core_pattern
coredumpctl list
coredumpctl info <PID>
~~~

Với systemd-coredump, có thể dùng coredumpctl để xem metadata và xuất core dump theo chính sách vận hành.

Core dump có thể rất lớn và chứa toàn bộ hoặc phần lớn process memory. Cần bảo vệ quyền truy cập, mã hóa, retention và xóa an toàn. Không bật core dump vô hạn trên node có dung lượng nhỏ.

### 9.2. hs_err_pid log

Cấu hình ErrorFile khi JVM khởi động:

~~~shell
-XX:ErrorFile=/diagnostics/hs_err_pid%p.log
~~~

Nếu HotSpot gặp fatal error, file có thể cung cấp problematic frame, native stack, loaded libraries, JVM arguments và môi trường. Đảm bảo path nằm trên volume tồn tại qua restart.

Không phải mọi process termination đều tạo hs_err_pid. SIGKILL, power loss hoặc runtime force stop có thể không cho JVM cơ hội ghi file.

### 9.3. Symbol files và binary provenance

Để phân tích core dump/native stack, cần giữ:
- Exact JDK build.
- Exact application binary.
- Native library binaries.
- Debug symbols tương ứng.
- Compiler/build metadata.
- Image digest.
- Dependency versions.

Không phân tích core dump bằng binary mới hơn hoặc library đã thay đổi rồi coi stack là chính xác. Artifact phải khớp image digest và process instance gặp lỗi.

## 10. Lưu trữ và bảo vệ diagnostic artifacts

Heap dump, core dump, JFR và logs có thể chứa dữ liệu nhạy cảm. Evidence pipeline cần cân bằng khả năng điều tra và bảo mật.

### 10.1. Storage design

- Dùng volume có lifecycle rõ ràng.
- Tách diagnostic artifacts khỏi writable layer của container.
- Dùng thư mục theo service/container ID/process start time.
- Đặt quota và cảnh báo disk usage.
- Upload bất đồng bộ tới object storage nếu cần.
- Xác minh upload thành công trước khi xóa bản local.
- Có retention theo loại artifact và mức độ incident.

### 10.2. Access control

Giới hạn người có thể đọc:
- Heap dump.
- Core dump.
- Thread dump.
- JFR recording.
- Application logs.
- Environment/config snapshots.

Các file có thể chứa token, URL nội bộ, request metadata, dữ liệu khách hàng hoặc nội dung buffer. Không gửi nguyên artifact vào ticket công khai hoặc chat không được phép.

### 10.3. Integrity và chain of custody

Với incident nghiêm trọng, lưu:
- SHA-256 checksum.
- Artifact size.
- Capture timestamp.
- Host/container identity.
- Collector version.
- Source path.
- Upload destination.
- Người hoặc automation thực hiện capture.
- Metadata về redaction hoặc transformation.

Giữ bản gốc read-only nếu cần điều tra pháp chứng. Khi tạo bản đã redacted, ghi rõ đó là bản dẫn xuất.

## 11. External collector và sidecar

Process bị kill không thể tự thu thập bằng chứng sau khi chết. External collector cần hoạt động độc lập với JVM.

### 11.1. Node agent hoặc DaemonSet

Một agent chạy trên node có thể:
- Scrape cgroup metrics.
- Thu kernel logs.
- Lưu container runtime events.
- Thu process metadata.
- Forward logs và events.
- Phát hiện container die/restart.
- Trigger artifact upload nếu process vẫn còn sống.

Agent cần quyền phù hợp và phạm vi truy cập tối thiểu. Không cấp privileged hoặc host PID access rộng nếu không cần.

### 11.2. Sidecar collector

Sidecar có thể đọc shared volume và forward diagnostics. Tuy nhiên, sidecar trong cùng pod cũng chịu pod lifecycle:
- Có thể bị dừng khi pod bị xóa.
- Không bảo đảm còn sống sau node failure.
- Có thể mất buffer khi cùng node mất điện.
- Cần termination ordering và grace period được thiết kế.

Nếu cần bằng chứng bền vững, đẩy dữ liệu định kỳ ra ngoài node hoặc dùng platform-managed logging/metrics.

### 11.3. PreStop không thu thập được mọi loại termination

preStop hook hữu ích trong graceful termination do kubelet quản lý. Nó không được bảo đảm chạy khi:
- Kernel OOM kill.
- Node power loss.
- Runtime crash.
- SIGKILL trực tiếp.
- Host kernel failure.

Không dùng preStop làm cơ chế duy nhất để lưu bằng chứng. Thu thập liên tục và external telemetry mới có thể giữ dữ liệu khi process biến mất đột ngột.

## 12. Runbook ngay sau khi container restart

Khi alert báo restart, ưu tiên bảo toàn bằng chứng trước khi container tiếp tục restart nhiều lần hoặc pod bị thay thế.

### 12.1. Các bước đầu tiên

1. Ghi service, namespace, pod name, pod UID, node và thời điểm alert.
2. Lấy pod YAML và describe output.
3. Lưu containerStatuses, lastState, reason, exitCode, signal, startedAt, finishedAt, containerID và restartCount.
4. Lấy previous logs của đúng container.
5. Lưu namespace events và node conditions.
6. Lưu runtime inspect/events nếu quyền truy cập cho phép.
7. Kiểm tra cgroup memory/CPU/PID counters và kernel logs ở node.
8. Lấy metrics time series trước, trong và sau incident.
9. Thu heap dump/JFR/core dump/hs_err nếu artifact đã được tạo.
10. Tạo incident timeline với nguồn cho từng mốc.
11. Đánh dấu dữ kiện đã xác nhận, giả thuyết và phần còn thiếu.
12. Chỉ sau khi bảo toàn evidence mới tiến hành cleanup hoặc thay đổi cấu hình có thể làm mất dữ liệu.

### 12.2. Lệnh Kubernetes mẫu

~~~shell
kubectl get pod <pod> -n <namespace> -o yaml
kubectl describe pod <pod> -n <namespace>
kubectl logs <pod> -n <namespace> -c <container> --previous --timestamps
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl describe node <node>
~~~

Lưu output vào nơi có quyền truy cập phù hợp và ghi lại thời điểm capture. Nếu pod đã bị xóa, tìm bằng label, owner reference, audit logs và centralized telemetry; không giả định tên pod vẫn đại diện đúng instance.

### 12.3. Lệnh Linux mẫu

Trên node có quyền:

~~~shell
journalctl -k --since "30 minutes ago"
dmesg -T
cat /sys/fs/cgroup/<path>/memory.events
cat /sys/fs/cgroup/<path>/memory.current
cat /sys/fs/cgroup/<path>/memory.peak
coredumpctl list
~~~

Đường dẫn cgroup phải được xác định từ process/container thực tế. Không sao chép một path cố định giữa mọi runtime hoặc cgroup version.

## 13. Phân loại nguyên nhân từ bằng chứng

| Bằng chứng nổi bật | Hướng phân loại | Bước tiếp theo |
|---|---|---|
| Application log có Java OutOfMemoryError | JVM-detected allocation failure | Xem message, GC log, heap dump hoặc direct/native metrics |
| Kernel log ghi Killed process và cgroup oom_kill tăng | OS/cgroup OOM kill | Phân rã cgroup memory, RSS/PSS, NMT và memory budget |
| LastState reason OOMKilled | Runtime báo container OOM kill | Đối chiếu cgroup/kernel evidence và resource limit |
| Event liveness probe failed, không có OOM evidence | Probe-triggered restart | Ghép probe timing với GC pause, CPU throttling và endpoint behavior |
| Event Evicted và node MemoryPressure | Kubelet eviction | Xem node pressure, QoS, requests/limits và workload placement |
| Exit 143 và rollout/deletion event | Graceful termination được yêu cầu | Kiểm tra shutdown hook, drain duration và grace period |
| Exit 137 nhưng không có OOM evidence | SIGKILL, caller chưa xác định | Kiểm tra audit/runtime/supervisor events và host logs |
| hs_err_pid và core dump | Fatal JVM/native crash | Phân tích problematic frame với exact binaries/symbols |
| Container restart sau node NotReady | Node/runtime disruption | Kiểm tra node events, kubelet/runtime và infrastructure logs |
| Không có log cuối nhưng metrics dừng đột ngột | Abrupt process/node termination hoặc logging loss | Kiểm tra external telemetry, kernel và collector health |

Không phải mọi nguồn đều tồn tại trong mọi môi trường. Ghi rõ nguồn không có quyền truy cập hoặc retention đã hết thay vì xem thiếu dữ liệu là bằng chứng không có sự kiện.

## 14. Ví dụ điều tra

### 14.1. Container OOMKilled nhưng application log không có OOME

Dấu hiệu:
- Pod LastState báo OOMKilled.
- Exit code 137.
- Application log dừng đột ngột.
- Cgroup memory peak gần limit.
- memory.events oom_kill tăng.
- Kernel log ghi PID Java bị kill.

Kết luận: bằng chứng phù hợp với cgroup/OS OOM kill. JVM không có cơ hội ném OOME hoặc chạy shutdown hook.

Bước tiếp theo:
1. Đối chiếu heap used/max và GC log.
2. Kiểm tra RSS/PSS và cgroup memory.stat.
3. Xem direct buffers, Metaspace, thread stacks và NMT.
4. Kiểm tra sidecar/process khác trong cgroup.
5. Tính lại Xmx và native headroom.

### 14.2. Restart do liveness probe trong lúc Full GC

Dấu hiệu:
- Kubernetes event ghi liveness probe failed.
- Container exit/restart nhưng không có OOMKilled.
- GC log có pause dài cùng thời điểm.
- CPU throttling tăng.

Kết luận: kubelet restart do liveness probe. GC pause hoặc CPU throttling có thể khiến health endpoint không phản hồi đúng hạn.

Bước tiếp theo:
1. So sánh timestamp probe failure với GC pause và safepoint log.
2. Xem timeoutSeconds/failureThreshold.
3. Đánh giá health endpoint có thực hiện công việc nặng hay không.
4. Kiểm tra CPU request/limit và throttling.
5. Điều chỉnh probe sau khi đo, không tăng threshold để che deadlock thật.

### 14.3. Process bị SIGKILL sau rollout

Dấu hiệu:
- Deployment revision mới xuất hiện.
- Pod cũ có termination timestamp.
- Log ghi shutdown bắt đầu nhưng không có shutdown complete.
- Exit code 137.
- Không có cgroup oom_kill tăng.
- Audit/event timeline cho thấy rollout và grace period hết hạn.

Kết luận: có khả năng process bị force kill sau thời gian graceful shutdown. Xác minh termination grace period, preStop duration và shutdown coordinator logs.

Bước tiếp theo:
1. Đo thời gian drain request.
2. Kiểm tra executor và message consumer còn task.
3. Tính lại shutdown budget.
4. Kiểm tra entrypoint có forward SIGTERM.
5. Thiết kế recovery cho task bị ngắt.

### 14.4. JVM crash trong native library

Dấu hiệu:
- Không có Java exception cuối cùng.
- hs_err_pid log có problematic frame trong thư viện native.
- Core dump được lưu.
- Runtime state cho thấy process kết thúc bất thường.

Kết luận: điều tra native crash. Dùng đúng binary, symbols, JDK build và image digest để phân tích stack, pointer lifetime, ABI và concurrency.

### 14.5. Pod bị Evicted do node pressure

Dấu hiệu:
- Pod status/event cho biết Evicted.
- Node có MemoryPressure.
- Container không có reason OOMKilled tương ứng.
- Nhiều pod trên node bị ảnh hưởng.

Kết luận: đây là node-level pressure và eviction. Điều tra node capacity, requests/limits, QoS, DaemonSets và memory usage của workload khác.

## 15. Thiết kế incident evidence bundle

Một bundle tối thiểu cho mỗi restart incident nên có cấu trúc:

~~~text
incident-<id>/
  incident.json
  timeline.csv
  application/
    current.log
    previous.log
    startup-shutdown-markers.jsonl
  jvm/
    gc.log
    hs_err_pid.log
    jfr/
    heap-dump-metadata.json
    thread-dump/
    nmt/
  container/
    inspect.json
    runtime-events.jsonl
    container-status.json
  orchestrator/
    pod.yaml
    pod-describe.txt
    namespace-events.txt
    node-describe.txt
    audit-events.jsonl
  host/
    kernel.log
    cgroup-memory-events.txt
    cgroup-memory-stat.txt
    process-status.txt
    core-dump-metadata.txt
  metrics/
    memory.csv
    cpu.csv
    gc.csv
    latency.csv
  manifest/
    image-digest.txt
    jdk-version.txt
    jvm-flags.txt
    dependency-sbom.json
  checksums.sha256
~~~

Không phải incident nào cũng cần mọi file. Bundle nên ghi:
- Artifact nào đã thu.
- Artifact nào không có.
- Vì sao không có: chưa bật, process bị kill, retention hết, thiếu quyền hoặc không áp dụng.
- Timestamp và source.
- Checksum.
- Mức độ nhạy cảm và retention class.

### 15.1. Manifest ví dụ

~~~json
{
  "incidentId": "INC-2026-0042",
  "service": "jvm-service",
  "namespace": "production",
  "podName": "jvm-service-abc123",
  "podUid": "pod-uid-example",
  "containerName": "app",
  "containerId": "container-id-example",
  "node": "worker-node-07",
  "imageDigest": "sha256:example",
  "jdk": "vendor and exact build",
  "processStartTimeUtc": "2026-12-05T10:00:00Z",
  "terminationTimeUtc": "2026-12-05T10:04:43Z",
  "exitCode": 137,
  "reason": "OOMKilled",
  "evidence": [
    {
      "path": "container/container-status.json",
      "capturedAtUtc": "2026-12-05T10:05:00Z",
      "sha256": "example-checksum"
    }
  ]
}
~~~

Các giá trị trong ví dụ chỉ minh họa. Không dùng một ID hoặc checksum giả làm bằng chứng thật.

## 16. Bảo mật, quyền truy cập và retention

Diagnostic evidence có thể chứa:
- Heap objects và application data.
- Request/response metadata.
- Token hoặc secret nếu ứng dụng log sai.
- Internal URLs, hostnames và stack traces.
- Environment variables hoặc JVM arguments.
- Core dump chứa memory của process.

Chính sách cần xác định:
- Ai được capture và ai được đọc.
- Artifact nào cần mã hóa khi lưu/truyền.
- Retention theo mức độ incident.
- Redaction trước khi chia sẻ.
- Quy trình xóa an toàn.
- Audit trail của thao tác truy cập.
- Giới hạn dung lượng và quota.
- Cách xử lý artifact khi incident được đóng.

Không đưa toàn bộ environment dump vào ticket hoặc log công khai. Nếu cần giữ JVM flags, loại bỏ secret được truyền qua command line hoặc environment trước khi lưu bản chia sẻ.

## 17. Các lỗi evidence collection thường gặp

| Lỗi | Vì sao gây khó điều tra | Cách khắc phục |
|---|---|---|
| Chỉ lưu log trong container filesystem | Container bị xóa thì log mất | Ship stdout/stderr ra ngoài |
| Chỉ xem container mới | Log của instance lỗi bị bỏ qua | Thu previous logs và lastState ngay |
| Chỉ lưu pod name | Không phân biệt các lần container restart | Lưu pod UID, container ID và start time |
| Chỉ dựa vào exit code | Exit code không xác định caller | Ghép runtime, cgroup, kernel và orchestrator evidence |
| Không scrape metrics liên tục | Không có peak hoặc baseline trước sự cố | Lưu time series bên ngoài |
| Chỉ bật HeapDumpOnOutOfMemoryError | Không có dump khi SIGKILL | Bổ sung external telemetry và native/cgroup metrics |
| JFR chỉ nằm trong process repository | Recording mất khi process bị kill | Periodic dump hoặc lưu ra volume bền vững |
| preStop là nguồn evidence duy nhất | Không chạy với mọi abrupt termination | Thu thập liên tục từ node/platform |
| Không lưu image digest/JDK build | Không tái hiện được môi trường lỗi | Gắn artifact provenance vào incident |
| Core dump không có symbols | Stack khó giải mã | Lưu exact binaries và debug symbols |
| Event retention quá ngắn | Event biến mất trước khi điều tra | Forward events/audit ra hệ thống tập trung |
| Clock không đồng bộ | Timeline sai thứ tự | Chuẩn hóa UTC, lưu monotonic duration và clock status |
| Artifact không có checksum | Khó xác minh integrity | Lưu SHA-256 và capture metadata |
| Không kiểm tra collector health | Tưởng không có sự kiện trong khi collector bị lỗi | Alert khi log/metrics pipeline mất dữ liệu |

## 18. Quy trình kiểm thử evidence pipeline

Không chờ production incident mới kiểm tra khả năng thu thập. Tạo các bài diễn tập trong môi trường test:

1. **Graceful stop:** gửi SIGTERM và xác nhận shutdown markers, drain logs và exit status được lưu.
2. **Probe restart:** làm health endpoint thất bại có kiểm soát và xác nhận Kubernetes events, previous logs và restart count.
3. **JVM OOME test:** trong môi trường riêng, tạo allocation failure có giới hạn để xác nhận heap dump và OOME log.
4. **Container OOM test:** dùng workload/limit kiểm soát để xác nhận runtime và cgroup evidence; tránh thực hiện trên node dùng chung.
5. **Force kill test:** kết thúc process bằng SIGKILL trong test và xác nhận external logs/metrics vẫn tồn tại.
6. **Native crash test:** chỉ trong sandbox, xác nhận hs_err/core dump pipeline nếu ứng dụng có native code.
7. **Node disruption simulation:** diễn tập node drain hoặc node failure theo quy trình platform.
8. **Artifact upload test:** xác minh heap dump/JFR/core được upload, checksum khớp và retention đúng.
9. **Restart-loop test:** xác nhận alert grouping phân biệt container instances và không ghi đè artifact.
10. **Recovery test:** chứng minh task/message dở dang có thể được phục hồi hoặc xử lý lại an toàn.

Mỗi diễn tập cần có expected evidence, owner, thời gian capture và tiêu chí pass/fail. Không tạo OOM hoặc core dump lớn trên production để thử pipeline.

## 19. Ghi nhớ

- Thu thập bằng chứng phải được thiết kế trước incident và tồn tại ngoài lifecycle của process/container.
- Phân biệt sự kiện trực tiếp, dấu hiệu, tương quan, giả thuyết và kết luận.
- Lưu pod UID, container ID, image digest, node, PID, process start time và JDK build để xác định đúng instance.
- PID có thể được tái sử dụng; pod name có thể giữ nguyên qua nhiều container restarts.
- Ghi log ra stdout/stderr và forward tới hệ thống tập trung; không chỉ lưu trong container writable layer.
- Scrape metrics liên tục để giữ baseline và peak trước restart.
- JVM OOME có thể tạo heap dump; SIGKILL không cho JVM chạy shutdown hook hoặc dumponexit.
- ErrorFile/hs_err_pid hỗ trợ fatal VM/native crash, không phải mọi termination.
- GC log, NMT, JFR và thread dump cần được cấu hình và lưu trữ trước khi process chết.
- Container runtime cung cấp state, exit code, OOMKilled, start/finish time và events.
- Kubernetes cần lưu Pod YAML, describe output, lastState, previous logs, events, node conditions và audit events khi có.
- Kernel/cgroup evidence cần được thu ở node; memory events và kernel logs có thể biến mất hoặc hết retention.
- preStop chỉ hỗ trợ graceful termination do kubelet quản lý; không bảo đảm chạy khi OOM kill, SIGKILL hoặc node failure.
- Đồng bộ UTC timestamps và giữ monotonic durations để xây dựng timeline.
- Lưu exact image digest, JDK build, native libraries và symbols để tái hiện crash.
- Heap/core/JFR artifacts có thể chứa dữ liệu nhạy cảm; cần access control, encryption, checksums và retention.
- Diễn tập graceful stop, probe restart, OOME, OOM kill và force kill trong môi trường an toàn để xác minh pipeline.

Khi container restart, hãy bắt đầu bằng việc xác định đúng instance và bảo toàn dữ liệu của lần chạy trước. Sau đó ghép application/JVM logs với runtime state, Kubernetes events, cgroup/kernel metrics và time series bên ngoài. Một incident bundle có timestamp, provenance và checksum sẽ giúp phân biệt process tự thoát, JVM crash, OOM kill, probe restart, rollout và node disruption, đồng thời giữ đủ bằng chứng để xác minh nguyên nhân và phòng ngừa tái diễn.

## Tài liệu tham khảo

- Kubernetes Pod lifecycle and container states: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes logging architecture: https://kubernetes.io/docs/concepts/cluster-administration/logging/
- Kubernetes debugging Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kubernetes Events and API concepts: https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/
- Docker inspect reference: https://docs.docker.com/reference/cli/docker/inspect/
- Docker logs reference: https://docs.docker.com/reference/cli/docker/container/logs/
- Linux cgroup v2 memory controller: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Linux OOM handling: https://docs.kernel.org/mm/oom.html
- systemd-coredump: https://www.freedesktop.org/software/systemd/man/latest/systemd-coredump.html
- Java launcher and VM options: https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html
- Java Flight Recorder: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- HotSpot Native Memory Tracking: https://docs.oracle.com/en/java/javase/24/vm/native-memory-tracking.html

