# Thử nghiệm giới hạn container, dừng có kiểm soát và thu thập bằng chứng

Một JVM chạy trong container phải chia sẻ ngân sách CPU và bộ nhớ với giới hạn do container runtime hoặc nền tảng điều phối áp dụng. Heap Java chỉ là một phần của bộ nhớ tiến trình; ngoài heap còn có metaspace, code cache, thread stack, direct buffer, cấu trúc native của GC, thư viện JNI và các vùng native khác. Vì vậy, đặt Xmx bằng toàn bộ memory limit có thể khiến container bị hệ điều hành kết thúc dù heap chưa chạm Xmx.

Ứng dụng cũng cần kết thúc đúng cách khi container được dừng. Trong quá trình rollout hoặc scale down, nền tảng thường gửi SIGTERM rồi chờ trong một khoảng grace period. JVM có thể chạy shutdown hook trong quá trình shutdown bình thường, nhưng ứng dụng phải chủ động ngừng nhận request mới, drain request đang xử lý, đóng executor và flush dữ liệu. Nếu bị SIGKILL hoặc bị kernel OOM killer kết thúc, shutdown hook không có cơ hội chạy.

Bài thực hành này kết hợp ba kỹ năng vận hành runtime: chạy JVM dưới CPU/memory limit đại diện, kiểm chứng hành vi dừng có kiểm soát và thu thập bằng chứng đủ để giải thích kết quả. Mục tiêu là tạo một lần thử có thể tái hiện, phân biệt Java heap OutOfMemoryError với container OOM kill, đồng thời giữ lại GC log, thread dump, JFR và thông tin cgroup trước khi container biến mất.

## Mục tiêu

Sau bài thực hành, bạn có thể:

- Chạy ứng dụng Java trong container với CPU quota và memory limit có chủ đích.
- Kiểm tra JVM có nhận diện đúng giới hạn container hay không.
- Chọn heap budget có chừa chỗ cho native memory và phần overhead của tiến trình.
- Thiết kế shutdown hook và quy trình drain request an toàn.
- Phân biệt SIGTERM, SIGKILL, Java OutOfMemoryError và container OOM kill.
- Thu thập GC log, JFR, thread dump, heap dump và Native Memory Tracking khi phù hợp.
- Lưu bằng chứng ra volume bền vững trước khi container bị xóa.
- Đánh giá kết quả bằng metrics ứng dụng, JVM và container.
- Viết báo cáo thử nghiệm có cấu hình, timeline, bằng chứng và kết luận rõ ràng.

## 1. Bối cảnh và mô hình thử nghiệm

Giả sử một service Java xử lý request HTTP, gọi database hoặc dịch vụ khác, đồng thời chạy một số tác vụ nền. Service được triển khai trong container với:

- Memory limit hữu hạn.
- CPU quota nhỏ hơn hoặc bằng số CPU của host.
- Một khoảng thời gian cho phép kết thúc sau khi nhận tín hiệu dừng.
- Một thư mục hoặc volume để lưu log và recording.

Thử nghiệm cần trả lời bốn nhóm câu hỏi:

1. **Tài nguyên:** JVM nhìn thấy bao nhiêu CPU và RAM? Heap tối đa được chọn là bao nhiêu? RSS có nằm trong giới hạn container không?
2. **Tải:** Khi chịu tải đại diện, throughput, latency, GC pause, CPU và memory thay đổi thế nào?
3. **Shutdown:** Sau SIGTERM, service có ngừng nhận request mới, hoàn tất request đang chạy và đóng tài nguyên trước deadline không?
4. **Bằng chứng:** Có đủ log và dump để giải thích nếu service chậm, OOM hoặc không kết thúc đúng hạn không?

Sơ đồ tổng quát:

~~~text
Build ứng dụng và chuẩn bị thư mục evidence
                 |
                 v
Khởi chạy container với CPU/memory limit
                 |
                 v
Xác nhận JVM flags, heap và cgroup limits
                 |
                 v
Chạy workload đại diện và ghi metrics
                 |
                 v
Thu thập GC log, JFR và thread dump
                 |
                 v
Gửi SIGTERM để thử graceful shutdown
                 |
        +--------+--------+
        |                 |
        v                 v
Kết thúc đúng hạn     Quá grace period
        |                 |
        v                 v
Xác minh exit       SIGKILL / điều tra
        |                 |
        +--------+--------+
                 |
                 v
Đối chiếu evidence và lập báo cáo
~~~

Đây là bài lab trong môi trường dùng để thử nghiệm. Không cố tình làm cạn bộ nhớ hoặc gửi SIGKILL đến service production để kiểm tra phản ứng.

## 2. Hiểu giới hạn CPU và memory của container

Container không có một hệ điều hành riêng. Tiến trình Java vẫn chạy trên kernel của host, nhưng tài nguyên có thể bị giới hạn bằng cgroup và các cơ chế của container runtime.

### 2.1. CPU quota và CPU set

CPU limit có thể được biểu diễn bằng quota/period hoặc số CPU được phép chạy. Ví dụ, quota tương đương 1,5 CPU cho phép tiến trình dùng trung bình khoảng một lõi rưỡi trong chu kỳ quota; nó không tạo ra một CPU vật lý mới.

Khi tiến trình vượt quota trong một chu kỳ, kernel có thể throttling cho đến chu kỳ tiếp theo. Hệ quả:

- Thread có thể runnable nhưng không được cấp CPU ngay.
- Throughput giảm dù số thread tăng.
- GC worker và application thread cạnh tranh cùng ngân sách CPU.
- Pause hoặc latency có thể tăng nếu GC không được cấp đủ CPU.

CPU set và CPU quota là hai khái niệm khác nhau. CPU set giới hạn tập CPU mà tiến trình được phép chạy; quota giới hạn lượng CPU time. Một container có thể có CPU set rộng nhưng quota thấp.

### 2.2. Memory limit

Memory limit của container áp dụng lên bộ nhớ mà cgroup tính cho các tiến trình trong nhóm, không chỉ Java heap. Các thành phần quan trọng gồm:

| Thành phần | Ví dụ |
|---|---|
| Java heap | Object, array, heap region |
| Metaspace | Metadata của class |
| Code cache | Mã máy do JIT biên dịch |
| Thread stacks | Stack native của platform thread |
| Direct/native buffers | ByteBuffer.allocateDirect và thư viện |
| GC/runtime native | Remembered sets, mark bitmaps, cấu trúc collector |
| JNI/native libraries | Handle, buffer và vùng nhớ do thư viện cấp phát |
| Memory-mapped data | File mapping và vùng ánh xạ khác |

RSS hoặc memory.current của cgroup vì vậy có thể cao hơn heap used đáng kể. Một lần heap dump chỉ mô tả object heap; nó không giải thích toàn bộ memory footprint.

### 2.3. Heap phải nhỏ hơn memory limit

Không đặt Xmx bằng toàn bộ memory limit. Cần chừa ngân sách cho:

- Metaspace và class metadata.
- Code cache và JIT.
- Thread stacks, đặc biệt khi có nhiều platform thread.
- Direct buffer và native allocation.
- GC structures và runtime overhead.
- Agent, profiler, TLS/native library và phần biến động của hệ thống.

Ví dụ minh họa: container có memory limit 1 GiB có thể đặt Xmx ở mức 512 MiB để bắt đầu đo, sau đó xem heap, native memory và RSS trong workload. Con số này không phải công thức chung; workload có thể cần heap nhỏ hơn hoặc lớn hơn tùy live set và native usage.

### 2.4. Container awareness của JVM

Các bản HotSpot hiện đại có khả năng nhận diện tài nguyên container trên nền tảng được hỗ trợ. JVM có thể dùng memory limit và CPU quota để chọn heap ergonomics và số worker. Mức hỗ trợ phụ thuộc JDK vendor, version, update và cờ cấu hình.

Các cờ thường cần kiểm tra:

- UseContainerSupport: bật/tắt hỗ trợ container trên những bản HotSpot có cờ này.
- MaxRAMPercentage: tỷ lệ RAM được dùng để tính heap maximum khi không override bằng Xmx.
- InitialRAMPercentage: tỷ lệ RAM dùng để tính heap ban đầu trong những trường hợp áp dụng.
- ActiveProcessorCount: override số CPU mà JVM dùng cho ergonomics và một số quyết định runtime.
- InitialHeapSize và MaxHeapSize: giá trị heap hiệu lực sau ergonomics.

Không chỉ nhìn biến môi trường hoặc cấu hình deployment. Hãy xác nhận giá trị từ chính JVM đang chạy.

## 3. Chuẩn bị môi trường lab

Chuẩn bị:

- Một ứng dụng Java có endpoint hoặc task tạo tải đại diện.
- JDK/JRE và container image đúng phiên bản sẽ triển khai.
- Docker hoặc Kubernetes với quyền xem giới hạn và trạng thái container.
- Một thư mục evidence được mount vào container.
- Một workload generator có thể giữ tải trong khoảng thời gian xác định.

Ví dụ cấu trúc thư mục trên host:

~~~text
lab/
  app/
    application.jar
  evidence/
    run-001/
  Dockerfile
~~~

Thư mục evidence phải tồn tại và có quyền ghi phù hợp với user trong container. Nếu container bị xóa, file nằm trong writable layer có thể mất; mount volume giúp giữ bằng chứng bên ngoài vòng đời container.

### 3.1. Ghi lại phiên bản trước khi chạy

Trên host hoặc trong image, ghi:

~~~bash
java -version
~~~

Khi container chạy, lấy thêm thông tin từ PID thực tế bằng jcmd nếu image có công cụ:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

Nếu production image là JRE tối giản không có jcmd, có thể dùng một image chẩn đoán tương thích hoặc bật logging/recording từ startup. Không thay đổi binary production chỉ để có công cụ mà chưa đánh giá ảnh hưởng.

### 3.2. Cấu hình ví dụ cho Docker

Ví dụ minh họa một container có giới hạn 1 GiB và 1,5 CPU:

~~~bash
docker run -d \
  --name jvm-lab \
  --memory=1g \
  --memory-swap=1g \
  --cpus=1.5 \
  -p 8080:8080 \
  -v "$PWD/evidence/run-001:/evidence" \
  my-jvm-app:lab
~~~

Giá trị memory-swap bằng memory trong ví dụ Docker này yêu cầu giới hạn tổng memory+swap bằng memory limit, tức không cấp thêm swap allowance. Hành vi cấu hình swap phụ thuộc Docker, kernel và môi trường host; kiểm tra kết quả thực tế.

Không dùng một lệnh giống hệt cho mọi hệ điều hành shell. Đường dẫn volume và cách quote khác nhau giữa PowerShell, CMD và shell Unix.

### 3.3. Cấu hình ví dụ cho Kubernetes

Một Pod có thể khai báo requests và limits:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "768Mi"
  limits:
    cpu: "1500m"
    memory: "1Gi"
terminationGracePeriodSeconds: 45
~~~

Requests ảnh hưởng việc lập lịch và mức tài nguyên được yêu cầu; limits giới hạn mức sử dụng theo cơ chế của runtime. CPU limit thường được thực thi bằng throttling; memory limit có thể dẫn đến OOM kill khi vượt ngưỡng cgroup.

terminationGracePeriodSeconds đặt khoảng thời gian Kubernetes cho Pod kết thúc bình thường trước khi cưỡng bức kết thúc. Thời gian của preStop hook, nếu có, cũng nằm trong quy trình termination và cần được tính vào ngân sách.

Đoạn YAML chỉ minh họa phần cấu hình liên quan; manifest thực tế còn cần image, command, ports, probes, volumes và các thuộc tính ứng dụng.

## 4. Cấu hình JVM phù hợp với memory limit

Giả sử lab dùng memory limit 1 GiB. Có thể bắt đầu với một heap cap thấp hơn limit và quan sát phần native:

~~~bash
java \
  -Xms256m \
  -Xmx512m \
  -XX:NativeMemoryTracking=summary \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/evidence \
  -Xlog:gc*,safepoint:file=/evidence/gc.log:time,uptime,level,tags \
  -XX:StartFlightRecording=name=runtime-lab,settings=profile,disk=true,maxage=15m,maxsize=256m,filename=/evidence/runtime-lab.jfr \
  -jar /app/application.jar
~~~

Các tùy chọn logging và JFR ở trên phù hợp với các bản HotSpot hiện đại; cần kiểm tra cú pháp theo JDK cụ thể. Nếu không muốn bật JFR ngay từ đầu, có thể khởi động recording sau bằng jcmd.

Native Memory Tracking phải được bật lúc JVM khởi chạy. Nó có overhead và chỉ theo dõi các nhóm native memory mà HotSpot instrument; nó không thay thế số liệu cgroup hoặc RSS.

### 4.1. Khi nào dùng Xmx và khi nào dùng RAM percentage?

Có hai cách cấu hình thường gặp:

- Đặt Xmx cố định để giới hạn heap rõ ràng trong môi trường đã biết memory budget.
- Dùng MaxRAMPercentage để JVM tính heap maximum theo RAM khả dụng mà JVM nhận diện.

Không kết hợp một cách thiếu chủ đích. Khi Xmx được chỉ định, nó thường quyết định giới hạn heap thay cho tính toán percentage tương ứng. Hãy kiểm tra MaxHeapSize cuối cùng trong VM.flags.

### 4.2. Đo heap và native memory

Khi JVM đang chạy:

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
~~~

Nếu muốn so sánh mức tăng native memory, có thể lấy baseline và diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT chỉ hoạt động nếu được bật từ startup. Cú pháp chi tiết và các category được báo cáo phụ thuộc HotSpot version.

### 4.3. Theo dõi cgroup

Trong Linux cgroup v2, các file thường gặp gồm:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

Tên và vị trí file có thể khác trong cgroup v1, container namespace hoặc môi trường Kubernetes. Với cgroup v2:

- memory.max thường cho biết giới hạn memory.
- memory.current cho biết mức sử dụng hiện tại.
- memory.events có bộ đếm sự kiện như oom và oom_kill.
- cpu.max thể hiện quota/period.
- cpu.stat có thể có số liệu throttling.

Hãy lưu snapshot trước và sau workload. Một giá trị hiện tại đơn lẻ không cho biết memory peak hoặc thời điểm throttling.

## 5. Thiết kế workload đại diện

Trước khi thử giới hạn, xác định tải nào cần đại diện cho production:

- Request mix và payload size.
- Concurrency và burst pattern.
- Allocation rate và object lifetime.
- Cache cold/warm.
- Số kết nối database/HTTP.
- Tác vụ nền và queue depth.
- Thời lượng đủ để quan sát nhiều chu kỳ GC.

Không chỉ tạo một vòng lặp cấp phát object nếu production chủ yếu chờ database hoặc giữ cache lâu. Workload thử phải tái hiện phần tạo tải lên heap, native memory, CPU và I/O.

### 5.1. Các giai đoạn của một lần chạy

1. Khởi động container và xác nhận JVM flags.
2. Chờ startup và warmup hoàn tất.
3. Chạy tải thông thường.
4. Chạy tải cao hoặc burst trong giới hạn đã định.
5. Giữ tải đủ lâu để quan sát xu hướng heap/RSS.
6. Dừng workload generator hoặc giảm tải.
7. Thu thập dump/recording cuối trước khi gửi tín hiệu dừng.
8. Gửi SIGTERM và quan sát thời gian shutdown.

Giữ lại timestamp cho từng giai đoạn để ghép với GC log, JFR và container metrics.

### 5.2. Các chỉ số phải ghi

| Nhóm | Chỉ số |
|---|---|
| Ứng dụng | Throughput, p50/p95/p99 latency, error rate, timeout, in-flight request |
| Heap | Used, committed, max, post-GC occupancy |
| GC | Collection count, pause duration, total GC time, allocation/promotion nếu có |
| Native | NMT categories, direct buffer, thread count |
| Container | memory.current/peak, memory.events, CPU usage, throttling |
| Vòng đời | Thời điểm SIGTERM, thời gian drain, thời điểm exit, exit code |

Không đánh đồng heap used với container memory. Hai số liệu trả lời hai câu hỏi khác nhau.

## 6. Thiết kế graceful shutdown

Khi nhận yêu cầu dừng bình thường, ứng dụng cần có trình tự kết thúc rõ ràng:

1. Chuyển trạng thái readiness sang không nhận traffic mới.
2. Ngừng accept request hoặc đóng listener theo cơ chế server.
3. Chờ request đang xử lý hoàn tất trong một khoảng drain budget.
4. Yêu cầu executor ngừng nhận task mới.
5. Chờ task hiện tại hoàn tất trong giới hạn thời gian.
6. Nếu hết hạn, interrupt các task còn lại và ghi nhận task chưa hoàn tất.
7. Flush log, metrics và telemetry.
8. Đóng database pool, HTTP client và tài nguyên ứng dụng.
9. Kết thúc tiến trình trước khi hết termination grace period.

Thứ tự thực tế phụ thuộc framework và loại tài nguyên. Ví dụ server có thể cần đóng listener trước rồi drain request đang chạy; một số framework cung cấp lifecycle callback để thực hiện việc này.

### 6.1. Shutdown hook của JVM

Có thể đăng ký một hook:

~~~java
public final class ShutdownExample {
    public static void main(String[] args) throws Exception {
        Runtime.getRuntime().addShutdownHook(
                new Thread(() -> {
                    System.out.println("Shutdown requested");
                    stopAcceptingRequests();
                    drainRequests();
                    closeApplicationResources();
                }, "application-shutdown")
        );

        startApplication();
    }

    private static void stopAcceptingRequests() {
        // Chuyển readiness sang false và đóng listener.
    }

    private static void drainRequests() {
        // Chờ các request đang chạy trong giới hạn thời gian.
    }

    private static void closeApplicationResources() {
        // Đóng executor, client, pool và tài nguyên khác.
    }

    private static void startApplication() {
        // Khởi chạy server.
    }
}
~~~

Shutdown hook chạy khi JVM đi vào quy trình shutdown bình thường, chẳng hạn nhận SIGTERM trên các nền tảng được hỗ trợ hoặc khi gọi System.exit. JVM có thể chạy nhiều hook đồng thời; thứ tự giữa các hook không được bảo đảm. Vì vậy, không nên chia một chuỗi phụ thuộc nhiều bước thành các hook riêng mà giả định thứ tự.

Hook nên kết thúc nhanh và có timeout nội bộ. Không nên gọi System.exit trong shutdown hook, vì có thể gây hành vi shutdown lặp hoặc không mong muốn. Không nên dựa vào hook để hoàn tất một công việc có thể chờ vô hạn.

### 6.2. Đóng ExecutorService có giới hạn

Một mẫu quản lý executor:

~~~java
static void stopExecutor(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();
            System.err.println(
                    "Tasks not started: " + neverStarted.size());

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

shutdown() ngừng nhận task mới nhưng cho task đã submit tiếp tục chạy. shutdownNow() yêu cầu interrupt task đang chạy và trả về các task chưa bắt đầu; nó không cưỡng bức kết thúc code không phản hồi interrupt.

Task phải có timeout cho I/O và phải xử lý interruption đúng cách. Nếu task bỏ qua interrupt hoặc đang ở native call không thể ngắt, executor có thể không dừng trước deadline.

### 6.3. Drain request trước khi đóng dependency

Nếu đóng database pool khi request vẫn đang xử lý, request có thể thất bại giữa chừng. Nếu tiếp tục nhận request trong lúc đóng executor, task mới có thể bị reject.

Một shutdown coordinator nên:

- Ngừng nhận request mới.
- Theo dõi số request in-flight.
- Chờ số request in-flight về 0 hoặc hết drain deadline.
- Sau đó đóng executor và dependency.
- Ghi số request/task bị hủy hoặc chưa hoàn tất.

Readiness và liveness có mục đích khác nhau. Khi shutdown, readiness thường phải chuyển false để traffic không được route đến instance; liveness không nhất thiết phải fail ngay lập tức nếu tiến trình vẫn đang drain hợp lệ.

## 7. SIGTERM, SIGKILL và termination grace period

Trong container, lệnh dừng hoặc nền tảng điều phối thường gửi tín hiệu yêu cầu kết thúc trước, rồi cưỡng bức kết thúc nếu tiến trình vượt thời gian cho phép.

### 7.1. SIGTERM

SIGTERM là yêu cầu kết thúc có thể xử lý. HotSpot trên Unix-like thường chuyển tín hiệu này thành quá trình shutdown JVM, trong đó shutdown hooks có thể chạy.

Ứng dụng cần sử dụng thời gian còn lại để:

- Ngừng nhận traffic.
- Drain request và task.
- Đóng tài nguyên.
- Flush evidence cần thiết.

Không giả định shutdown hook có thể chạy vô hạn; orchestrator vẫn có deadline.

### 7.2. SIGKILL

SIGKILL không thể bị bắt hoặc xử lý bởi ứng dụng. JVM không có cơ hội chạy shutdown hook. File buffer chưa flush, heap dump chưa hoàn tất hoặc JFR chưa được dump có thể mất.

Vì vậy, evidence quan trọng nên được ghi liên tục hoặc lưu định kỳ ra volume bền vững, thay vì đợi đến shutdown hook mới bắt đầu thu thập.

### 7.3. Docker stop

docker stop thường gửi tín hiệu dừng (mặc định là SIGTERM) và chờ timeout. Nếu container không dừng trước timeout, runtime có thể gửi SIGKILL.

Ví dụ:

~~~bash
docker stop --time 45 jvm-lab
~~~

Sau đó kiểm tra trạng thái:

~~~bash
docker inspect jvm-lab
docker logs jvm-lab
~~~

Nếu container đã bị xóa bằng --rm, một số metadata và log từ writable layer có thể không còn. Trong lab, giữ container hoặc lưu evidence ra volume trước khi xóa.

### 7.4. Kubernetes termination

Trong Kubernetes, khi Pod bị terminate, kubelet bắt đầu quy trình graceful termination và gửi tín hiệu đến container theo cấu hình runtime. terminationGracePeriodSeconds đặt thời gian tổng cho quy trình này. preStop hook, nếu cấu hình, tiêu thụ một phần grace period.

Cần đảm bảo:

- preStop không chờ quá lâu hoặc vô tình giữ traffic.
- readiness chuyển false đủ sớm.
- Ứng dụng có thời gian drain request.
- Thời gian đóng executor và dependency nằm trong ngân sách.
- Không để grace period quá ngắn so với request timeout lớn nhất.

Nếu request timeout dài hơn thời gian còn lại của Pod, request có thể bị cắt khi container bị cưỡng bức dừng.

## 8. Phân biệt Java OutOfMemoryError với container OOM kill

Hai sự cố này thường bị nhầm lẫn nhưng có bằng chứng và cách xử lý khác nhau.

### 8.1. Java heap OutOfMemoryError

JVM có thể ném java.lang.OutOfMemoryError khi không thể cấp phát object trong heap theo giới hạn heap hoặc điều kiện runtime. Nếu bật:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/evidence
~~~

HotSpot có thể ghi heap dump khi gặp OOME tương ứng. File dump có thể rất lớn; cần đủ disk space và quyền ghi. Một số loại OOME không nhất thiết tạo heap dump hữu ích hoặc có thể không hoàn tất được quá trình ghi.

Các bằng chứng cần tìm:

- Stack trace có OutOfMemoryError.
- GC log cho thấy heap occupancy và collection trước lỗi.
- Heap dump và histogram nếu được tạo.
- JFR allocation/GC events.
- Exit code và application log.

### 8.2. Container OOM kill

Nếu cgroup vượt memory limit, kernel có thể chọn tiến trình và gửi SIGKILL. JVM không thể chạy shutdown hook và có thể không có OutOfMemoryError trong log.

Dấu hiệu có thể gồm:

- Container status cho biết OOMKilled.
- Exit code thường là 137 khi tiến trình kết thúc do SIGKILL, nhưng 137 đơn lẻ không chứng minh nguyên nhân là OOM.
- memory.events tăng bộ đếm oom hoặc oom_kill trên cgroup v2.
- Kernel/container runtime logs ghi nhận OOM kill.
- Không có shutdown hook completion log.
- Không có heap dump dù container bị kết thúc.

Exit code 137 thường tương ứng tiến trình bị SIGKILL (128 + 9 theo quy ước shell), nhưng SIGKILL có thể do người vận hành hoặc runtime gửi vì nhiều lý do. Phải đối chiếu OOMKilled state, cgroup counters và kernel/runtime events.

### 8.3. RSS cao nhưng heap chưa đầy

Nếu heap used thấp nhưng container memory gần limit, hãy điều tra:

- Direct buffer và native allocation.
- Thread count và stack memory.
- Metaspace hoặc class loader retention.
- Code cache.
- GC native structures.
- JNI hoặc thư viện bên thứ ba.
- Memory mapping.

NMT có thể giúp phân loại một phần native memory của HotSpot. Cgroup memory và RSS vẫn là bằng chứng cần thiết để nhìn tổng footprint.

## 9. Thu thập bằng chứng trước, trong và sau thử nghiệm

Evidence cần được thu thập theo timeline. Nếu chỉ bắt đầu dump sau khi sự cố đã xảy ra, container có thể đã bị kill và không còn cơ hội attach.

### 9.1. Trước khi chạy tải

Lưu:

- Image digest hoặc application build/commit.
- JDK vendor/version.
- Container CPU/memory limits.
- JVM command line và effective flags.
- GC initialization log.
- NMT baseline nếu đã bật NMT.
- Thời gian bắt đầu và ID lần thử.

Các lệnh HotSpot hữu ích:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.info
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
~~~

### 9.2. Trong lúc chịu tải

Thu thập:

- GC log và safepoint log.
- JFR recording.
- Throughput, latency percentiles và error rate.
- CPU usage và throttling.
- cgroup memory.current, memory.events và CPU statistics.
- Thread dump nếu có dấu hiệu treo hoặc CPU bất thường.

Thread dump:

~~~bash
jcmd <pid> Thread.print -l > /evidence/threads-before-stop.txt
~~~

JFR có thể chạy từ startup hoặc bắt đầu khi ứng dụng đang chạy:

~~~bash
jcmd <pid> JFR.start name=container-lab settings=profile duration=5m filename=/evidence/container-lab.jfr
~~~

Tên event và khả năng recording phụ thuộc JDK. Hãy kiểm tra recording đã bắt đầu và file có được ghi ra đúng volume.

### 9.3. Trước khi gửi SIGTERM

Khi workload đã dừng hoặc đang ở trạng thái ổn định:

1. Ghi timestamp và mức tải cuối.
2. Chụp thread dump nếu cần biết task nào đang chạy.
3. Ghi heap info và NMT summary.
4. Lưu snapshot cgroup memory/CPU.
5. Dump hoặc stop JFR recording nếu chưa tự hoàn tất.
6. Đảm bảo log được flush ra volume.

Không chạy heap dump mặc định trong mọi lần shutdown. Heap dump có thể tốn nhiều thời gian, CPU, disk và có thể khiến tiến trình vượt termination grace period. Chỉ tạo khi có câu hỏi điều tra cụ thể và đã dự trù dung lượng.

### 9.4. Trong và sau shutdown

Ghi các mốc:

- Thời điểm SIGTERM được gửi.
- Thời điểm readiness chuyển false.
- Thời điểm ngừng accept request.
- Số request in-flight tại thời điểm bắt đầu drain.
- Thời điểm drain hoàn tất hoặc timeout.
- Thời điểm executor kết thúc.
- Thời điểm tài nguyên đóng xong.
- Thời điểm process exit và exit code.

Nếu shutdown không hoàn tất, giữ lại log cuối, container state, cgroup events và thread dump cuối cùng có thể thu được.

## 10. Lệnh kiểm tra trong một lần thử

### 10.1. Docker

Xem trạng thái và cấu hình container:

~~~bash
docker inspect jvm-lab
docker stats --no-stream jvm-lab
docker logs --timestamps jvm-lab
~~~

Xem exit code và OOMKilled:

~~~bash
docker inspect --format='{{.State.ExitCode}} {{.State.OOMKilled}} {{.State.Error}}' jvm-lab
~~~

Giữ lại output của inspect trước khi xóa container.

### 10.2. Kubernetes

Xem trạng thái Pod và event:

~~~bash
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o yaml
kubectl logs <pod-name> -c <container-name> --timestamps
~~~

Nếu container đã restart:

~~~bash
kubectl logs <pod-name> -c <container-name> --previous --timestamps
~~~

Status có thể ghi reason OOMKilled và exit code. Event và previous logs có thể biến mất theo retention hoặc vòng đời Pod; hãy chuyển log/evidence ra hệ thống lưu trữ phù hợp.

### 10.3. JVM

Các lệnh jcmd phải chạy trong môi trường có thể attach đến đúng PID:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print -l
jcmd <pid> JFR.check
~~~

Một số lệnh chỉ có trên HotSpot hoặc một số JDK. Dùng jcmd <pid> help để xác nhận khả năng của runtime.

## 11. Bài lab A: giới hạn container và quan sát ergonomics

Mục tiêu: chứng minh JVM nhìn thấy CPU/memory limit và heap maximum không vượt toàn bộ memory budget.

### Bước 1: chạy container có giới hạn

Chọn một image lab đã có ứng dụng và thư mục /evidence được mount. Ví dụ dùng memory 1 GiB và CPU 1,5:

~~~bash
docker run -d --name jvm-lab \
  --memory=1g --memory-swap=1g --cpus=1.5 \
  -v "$PWD/evidence/run-001:/evidence" \
  my-jvm-app:lab
~~~

### Bước 2: xác nhận JVM

Ghi:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

Kiểm tra MaxHeapSize, InitialHeapSize, ActiveProcessorCount, UseContainerSupport và các cờ RAM percentage nếu có.

### Bước 3: đối chiếu cgroup

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

Đối chiếu số CPU và memory mà JVM báo với cgroup. Nếu khác nhau, kiểm tra JDK support, cgroup version, container namespace và cờ override.

### Bước 4: chạy tải và theo dõi

Chạy cùng một workload đã chuẩn hóa. Lấy GC log, heap info, NMT summary và cgroup metrics theo chu kỳ. Ghi memory peak và CPU throttling.

### Bước 5: kết luận

Trả lời:

- JVM nhận diện bao nhiêu CPU?
- MaxHeapSize chiếm bao nhiêu phần của memory limit?
- Heap committed/used tăng thế nào dưới tải?
- RSS/cgroup memory cao hơn heap used bao nhiêu?
- CPU có throttling không?
- Có đủ headroom cho native memory và shutdown evidence không?

## 12. Bài lab B: dừng có kiểm soát

Mục tiêu: xác minh service nhận SIGTERM và kết thúc trước grace period.

### Bước 1: chuẩn bị shutdown instrumentation

Ứng dụng cần log các mốc shutdown: signal/hook bắt đầu, readiness false, stop accept, số request in-flight, drain complete, executor terminated và resource closed.

Không ghi secret hoặc dữ liệu cá nhân vào evidence. Request ID nên là mã tương quan không chứa thông tin nhạy cảm.

### Bước 2: tạo request kéo dài có kiểm soát

Gửi một request lab có thời gian xử lý xác định, chẳng hạn vài giây, rồi gửi yêu cầu stop khi request đang chạy. Không dùng request vô hạn hoặc phụ thuộc một dịch vụ production.

### Bước 3: gửi SIGTERM

Với Docker:

~~~bash
docker stop --time 45 jvm-lab
~~~

Quan sát log để xác nhận ứng dụng ngừng nhận request mới và request đang chạy được xử lý theo chính sách.

### Bước 4: xác minh thời gian

So sánh:

- Thời gian từ SIGTERM đến khi hook bắt đầu.
- Thời gian drain request.
- Thời gian đóng executor và dependency.
- Thời gian process exit.
- Grace period cấu hình.

Tổng thời gian phải nằm trong ngân sách với một khoảng dự phòng. Không đặt timeout từng bước bằng toàn bộ grace period.

### Bước 5: xác minh tính đúng đắn

- Request đã bắt đầu được hoàn tất hoặc trả lỗi có chủ đích.
- Request mới không được nhận sau khi readiness false/stop accept.
- Không còn worker hoặc executor cần thiết chạy nền sau shutdown.
- Log và metrics được flush.
- Container exit bình thường và không có OOMKilled.

## 13. Bài lab C: phân biệt OOME và OOM kill

Mục tiêu: hiểu hai đường lỗi khác nhau. Chỉ thực hiện trong container dùng để thử nghiệm, có giới hạn nhỏ và không gắn với dữ liệu production.

### 13.1. Tình huống Java heap OOME

Chạy một workload lab có heap cap nhỏ và cấp phát object đến khi JVM ném OutOfMemoryError. Bật HeapDumpOnOutOfMemoryError và ghi dump vào volume có đủ dung lượng.

Quan sát:

- Có stack trace OutOfMemoryError không?
- Heap dump có được tạo không?
- GC log trước lỗi cho thấy điều gì?
- Container có bị OOMKilled không?
- Process exit code là gì?

### 13.2. Tình huống container OOM kill

Trong môi trường disposable, có thể dùng một workload lab tạo native/direct memory pressure hoặc tổng memory pressure vượt cgroup limit. Không thực hiện trên production.

Quan sát:

- Cgroup memory.events có tăng oom_kill không?
- Container runtime báo OOMKilled hay không?
- Có log shutdown hook hoàn tất không?
- Heap dump có xuất hiện không?
- Exit code có phải 137 không?

Không kết luận OOM chỉ từ exit code 137. Phải đối chiếu OOMKilled state hoặc cgroup/kernel evidence.

### 13.3. Bảng phân biệt

| Dấu hiệu | Java heap OOME | Container OOM kill |
|---|---|---|
| JVM ném OutOfMemoryError | Thường có | Không bắt buộc, thường không |
| Shutdown hook | Có thể chạy nếu JVM vẫn xử lý shutdown bình thường; OOME không bảo đảm mọi hook hoàn tất | Không chạy nếu bị SIGKILL |
| Heap dump | Có thể được tạo nếu cấu hình và còn khả năng ghi | Thường không có cơ hội tạo khi bị kill |
| Container OOMKilled | Không nhất thiết | Thường có |
| Cgroup oom_kill counter | Không nhất thiết tăng | Thường tăng trên cgroup v2 |
| Exit code | Phụ thuộc cách ứng dụng/JVM thoát | Thường 137 nếu kết thúc do SIGKILL |

Hai loại sự cố cũng có thể xảy ra gần nhau: heap OOME làm ứng dụng tiếp tục giữ nhiều memory hoặc một native allocation làm tổng cgroup memory vượt giới hạn. Cần đọc timeline và tất cả nguồn evidence.

## 14. Mẫu evidence manifest

Mỗi lần chạy nên có một thư mục riêng và manifest ghi lại nội dung, thời điểm, nguồn và trạng thái file.

Ví dụ:

~~~text
run-001/
  manifest.txt
  runtime-version.txt
  command-line.txt
  vm-flags.txt
  vm-info.txt
  heap-before.txt
  nmt-baseline.txt
  nmt-after.txt
  cgroup-before.txt
  cgroup-after.txt
  gc.log
  runtime-lab.jfr
  threads-before-stop.txt
  shutdown.log
  container-inspect.json
  container-stats.txt
  pod-describe.txt
  heapdump.hprof
~~~

Không phải lần chạy nào cũng có tất cả file. Ví dụ heapdump.hprof chỉ tồn tại nếu được tạo; pod-describe.txt chỉ áp dụng với Kubernetes. Manifest cần ghi rõ file không được tạo và lý do, thay vì giả định nó tồn tại.

Nội dung manifest gợi ý:

~~~text
Run ID: run-001
Application build: <commit-or-image-digest>
JVM vendor/version: <exact-value>
Container runtime: <exact-value>
CPU limit: <value>
Memory limit: <value>
JVM options: <relevant-options>
Workload: <scenario-and-duration>
Start time: <timestamp-with-timezone>
SIGTERM time: <timestamp-with-timezone>
Process exit time: <timestamp-with-timezone>
Exit code / reason: <value>
Evidence directory: <persistent-volume-path>
Operator notes: <observations>
~~~

Lưu timestamp có timezone hoặc dùng UTC thống nhất để ghép log giữa JVM, container runtime và hệ thống metrics.

## 15. Diễn giải kết quả

### 15.1. Heap ổn định nhưng cgroup memory tăng

Điều tra native memory, direct buffer, thread stack, metaspace, code cache và memory mapping. So sánh NMT baseline/diff, thread count, direct buffer pool và RSS.

### 15.2. CPU thấp hơn dự kiến nhưng latency cao

Kiểm tra CPU throttling. Một container có quota nhỏ có thể bị throttled dù host còn CPU rảnh. Cũng cần xem thread dump để tìm worker đang chờ I/O, lock hoặc queue.

### 15.3. JVM thấy nhiều CPU hơn limit

Kiểm tra JDK/container support, cgroup version, CPU set/quota và ActiveProcessorCount. Nếu cần, cấu hình ActiveProcessorCount rõ ràng sau khi đánh giá tác động lên GC/JIT và thread pools.

### 15.4. Shutdown vượt grace period

Kiểm tra:

- Request timeout có dài hơn drain budget không?
- Executor task có block vô hạn ở I/O không?
- Task có xử lý interrupt không?
- Hook có chờ lock hoặc gọi dependency đang đóng không?
- preStop có dùng phần lớn grace period không?
- Có nhiều hook chạy song song và cạnh tranh tài nguyên không?

Đặt deadline cho từng giai đoạn và giữ buffer cho JVM exit. Nếu một dependency không phản hồi, cần timeout và chính sách hủy rõ ràng.

### 15.5. Không có heap dump sau OOMKilled

Đây không phải bằng chứng HeapDumpOnOutOfMemoryError bị cấu hình sai. Kernel có thể đã gửi SIGKILL trước khi JVM nhận được cơ hội xử lý. Kiểm tra OOMKilled, cgroup events, runtime events và memory peak.

## 16. Các lỗi vận hành thường gặp

1. **Đặt Xmx bằng memory limit.** Native memory và runtime overhead không còn ngân sách; container có thể bị OOM kill trước khi heap đạt Xmx.
2. **Chỉ theo dõi heap used.** RSS và cgroup memory có thể tăng do direct buffer, stacks, metaspace hoặc native library.
3. **Cho rằng JVM luôn nhận diện container limits.** Hỗ trợ phụ thuộc JDK/vendor/version và cấu hình.
4. **Tăng thread count để bù CPU limit.** Nhiều thread hơn không tăng CPU quota và có thể tăng context switching, stack memory.
5. **Chỉ đăng ký shutdown hook rồi coi là graceful shutdown.** Hook cần dừng accept, drain, đóng tài nguyên và có deadline.
6. **Giả định shutdown hooks chạy theo thứ tự đăng ký.** Thứ tự giữa các hook không được bảo đảm.
7. **Chờ task vô hạn trong hook.** Orchestrator có thể gửi SIGKILL khi hết grace period.
8. **Đóng database pool trước khi drain request.** Request đang chạy có thể thất bại vì dependency đã đóng.
9. **Dựa vào hook để ghi mọi evidence.** SIGKILL và OOM kill không chạy hook; evidence quan trọng cần được ghi trước hoặc liên tục.
10. **Xem exit code 137 là bằng chứng duy nhất của OOM.** Nó cho biết SIGKILL theo quy ước shell; cần kiểm tra OOMKilled và cgroup/kernel events.
11. **Kỳ vọng heap dump luôn được tạo khi container OOM kill.** Tiến trình có thể bị kill mà không có cơ hội ghi dump.
12. **Lưu evidence trong writable layer rồi xóa container.** File có thể mất; dùng volume hoặc hệ thống log/recording bền vững.
13. **Tạo heap dump trong mọi shutdown.** Dump có thể tốn nhiều thời gian, disk và khiến shutdown vượt deadline.
14. **Không đồng bộ timestamp giữa log và metrics.** Khó ghép sự kiện GC, SIGTERM, OOM và latency nếu đồng hồ không nhất quán.

## 17. Báo cáo kết quả thực hành

Một báo cáo tốt nên trả lời rõ:

### Cấu hình

- Application build và image digest.
- JDK vendor/version.
- Collector và các JVM flags hiệu lực.
- CPU quota/CPU set.
- Memory limit và swap policy.
- Xms/Xmx hoặc RAM percentage.
- termination grace period.

### Kết quả tải

- Workload và thời lượng.
- Throughput và latency percentiles.
- GC pause/count/time.
- Heap used/committed và live set.
- RSS/cgroup memory peak.
- CPU usage và throttling.
- Error/timeout rate.

### Kết quả shutdown

- Thời điểm SIGTERM.
- Thời điểm ngừng nhận request.
- Drain duration và số request chưa hoàn tất.
- Executor/resource close duration.
- Process exit time và exit code.
- Có OOMKilled hoặc SIGKILL hay không.

### Evidence

- GC log.
- JFR recording.
- Thread dump.
- Heap dump nếu có lý do và đã tạo thành công.
- NMT baseline/diff nếu được bật.
- Container inspect/stats hoặc Pod status/events.
- Manifest với timestamp và đường dẫn file.

### Kết luận

Nêu giả thuyết ban đầu, bằng chứng ủng hộ hoặc bác bỏ, nguyên nhân có khả năng nhất, giới hạn của phép thử và hành động tiếp theo. Phân biệt rõ quan sát trực tiếp với suy luận.

## 18. Checklist hoàn thành capstone

- Đã chạy đúng image và JDK cần thử.
- Đã áp dụng CPU quota và memory limit có ghi nhận.
- Đã xác minh JVM nhận diện CPU/memory và heap maximum.
- Đã đo cả heap, native memory, RSS và cgroup memory.
- Đã chạy workload đại diện với warmup và thời lượng phù hợp.
- Đã lưu GC log và JFR vào volume bền vững.
- Đã lấy thread dump khi cần và ghi timestamp.
- Đã thử SIGTERM khi có request đang xử lý.
- Đã xác nhận readiness/stop accept, drain và executor shutdown.
- Đã kết thúc trước grace period hoặc lưu đủ bằng chứng khi không đạt.
- Đã phân biệt Java OOME với container OOM kill bằng nhiều nguồn evidence.
- Đã lưu container/Pod status, exit code và cgroup events.
- Đã lập evidence manifest và báo cáo kết quả.

## Kết luận

Thử nghiệm JVM trong container cần nhìn đồng thời ba lớp: ngân sách CPU/memory của cgroup, cách JVM phân bổ heap/native memory và vòng đời shutdown của ứng dụng. Heap không đại diện cho toàn bộ RSS; CPU quota có thể throttling thread dù host còn CPU; và một container OOM kill có thể kết thúc JVM trước khi shutdown hook hoặc heap dump chạy.

Một capstone có thể tái hiện phải xác nhận giới hạn từ container lẫn runtime flags, chạy tải đại diện, ghi GC/JFR/thread/native-memory evidence và lưu file ra volume bền vững. Khi dừng, ứng dụng cần ngừng nhận request mới, drain công việc, đóng executor và dependency trong grace period. Cuối cùng, đối chiếu log ứng dụng, JVM, cgroup và container status để phân biệt OOME, OOM kill, CPU throttling và shutdown timeout. Bằng chứng theo timeline giúp kết luận có cơ sở và biến lần thử thành quy trình vận hành có thể lặp lại.
