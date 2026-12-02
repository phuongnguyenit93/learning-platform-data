# Lấy thread dump, heap dump và bản ghi Java Flight Recorder trên Alibaba Cloud

## 1. Tại sao cần chẩn đoán JVM khi vận hành ứng dụng Java?

Trong `CLOUD_PROVIDERS_ALIBABA`, ứng dụng Java có thể chạy trực tiếp trên **Elastic Compute Service (ECS)** hoặc dưới dạng container trên **Container Service for Kubernetes (ACK)**, kết nối đến cơ sở dữ liệu qua **VPC** và được giám sát bởi log, metric, trace. Khả năng triển khai, mở rộng và kiểm soát chi phí chỉ thực sự hữu ích khi đội vận hành còn có thể **thu thập bằng chứng kỹ thuật lúc sự cố đang xảy ra**.

Bài học thuộc chương **Triển khai và tối ưu ứng dụng Java**, tập trung vào ba loại chứng cứ từ JVM:

- **Thread dump:** ảnh chụp trạng thái các luồng tại một thời điểm, hữu ích khi API treo, request timeout, deadlock, khóa cạnh tranh hoặc CPU tăng.
- **Heap dump:** ảnh chụp các đối tượng trên Java heap, hữu ích khi nghi memory leak, tăng heap không giải thích được hoặc `OutOfMemoryError: Java heap space`.
- **Java Flight Recorder (JFR):** bản ghi sự kiện JVM theo khoảng thời gian, hữu ích để tìm nguồn CPU, GC pause, allocation rate, I/O và thay đổi hành vi trong lúc chịu tải.

Kết quả cần đạt là biết **chọn đúng bằng chứng**, chuẩn bị quyền truy cập và nơi lưu file, chạy lệnh trên ECS/ACK, tải file về để phân tích và bảo vệ dữ liệu chẩn đoán.

### 1.1. Chọn công cụ theo triệu chứng

| Triệu chứng | Ưu tiên thu thập | Điều muốn xác định | Tác động dự kiến |
| --- | --- | --- | --- |
| API treo, request chờ nhiều giây | 3–5 thread dump cách nhau vài giây + metric độ trễ | Luồng đang BLOCKED, WAITING, gọi I/O, giữ lock hay chạy vòng lặp | Thấp đến trung bình tùy số luồng |
| CPU JVM cao nhưng heap ổn định | JFR 2–5 phút + thread dump/CPU metric | Phương thức tiêu thụ CPU, lock contention, hot method | JFR thường thấp; profile có overhead cao hơn default |
| Heap tăng đều qua nhiều giờ | Heap dump theo hai mốc + GC/heap metric + JFR | Đối tượng bị giữ sống và chuỗi tham chiếu giữ chúng | Heap dump **cao**, có thể Full GC và dừng đáng kể |
| `OutOfMemoryError` do heap | Tự động heap dump lúc OOME; kiểm tra GC và log | Loại đối tượng chiếm bộ nhớ; root giữ tham chiếu | Dung lượng dump lớn, cần chuẩn bị trước |
| Pod bị `OOMKilled` | Kubernetes events + cgroup/RSS + metric + bản JFR/dump có sẵn | Vượt giới hạn bộ nhớ container, có thể do native memory | JVM có thể bị kill trước khi kịp tạo dump |
| GC pause, latency giật cục | JFR + GC log + metric p95/p99 | Độ dài/tần suất GC, mức allocation | Phụ thuộc cấu hình sự kiện |
| Ứng dụng dùng virtual thread | `Thread.dump_to_file` + JFR virtual-thread events | Tắc nghẽn carrier thread, pinning, backlog | Cần đúng JDK hỗ trợ và event config |

**Không coi “RAM tăng” đồng nghĩa “heap leak”.** Bộ nhớ process còn gồm metaspace, thread stack, direct buffer, code cache, JNI/native allocator, bộ đệm agent; vì vậy cần xem **heap used**, **RSS/working set**, giới hạn container và GC cùng một mốc thời gian.

```mermaid
flowchart TD
    A["Phát hiện sự cố từ log, metric, trace"] --> B{"Triệu chứng chính?"}
    B -->|Treo/timeout/lock| C["Thread dump liên tiếp"]
    B -->|Heap tăng / Java heap OOME| D["Heap dump + GC metric"]
    B -->|CPU/GC/I-O bất thường| E["JFR theo khoảng thời gian"]
    B -->|OOMKilled| F["Pod events + RSS + cgroup; tìm bản ghi trước khi bị kill"]
    C --> G["Phân tích + đối chiếu theo thời gian"]
    D --> G
    E --> G
    F --> G
    G --> H["Xác định giả thuyết, kiểm chứng sửa lỗi và so sánh lại"]
```

## 2. Điều kiện tiên quyết và các giới hạn quan trọng

Các ví dụ sử dụng **Java 21 HotSpot**, Linux, Spring Boot, tài khoản Alibaba Cloud có quyền tương ứng, và giả định tiến trình Java là PID 1 bên trong container. Đây là **giả định cần xác minh**, không phải quy luật cho mọi image.

**Trước khi thu thập trong môi trường sản xuất:**

1. Xác định đúng ứng dụng, namespace/Pod hoặc ECS instance, version Java, thời điểm sự cố, request/trace ID và giới hạn tài nguyên.
2. Đảm bảo người thực hiện có quyền hợp lệ (RAM/SSH với ECS, Kubernetes RBAC với ACK) và quyền đọc file chẩn đoán. Không dùng tài khoản root hoặc quyền cluster-admin như giải pháp mặc định.
3. Kiểm tra **`jcmd` có được đóng trong runtime hay không**. Nhiều image JRE, distroless và `jlink` không có `jcmd`/`jfr`; thiếu công cụ không đồng nghĩa JVM không hỗ trợ chức năng.
4. Đảm bảo `jcmd` chạy trong cùng máy/PID namespace có thể tiếp cận JVM, dưới **effective UID/GID phù hợp**, phiên bản JDK/tool tương thích và cơ chế Attach không bị vô hiệu hóa. Đường dẫn `/tmp` phục vụ Attach và nơi xuất file phải có quyền ghi khi cần.
5. Chuẩn bị dung lượng/IO cho `.hprof`, `.jfr` và log. Tệp heap dump có thể lớn hàng GB; đừng đưa trực tiếp lên filesystem root của container vốn có thể chỉ đọc hoặc quota thấp.
6. Tạo cơ chế chuyển file qua kênh được kiểm soát, đặt thời hạn giữ và chính sách xóa. HPROF/JFR/thread dump có thể chứa URL, token, tên người dùng, chuỗi truy vấn, dữ liệu request hoặc dữ liệu cá nhân.
7. Ghi lại thời gian theo UTC hoặc timezone chuẩn của nhóm và cùng nhãn phát hành (commit, image digest). Thu thập từ replica đang có triệu chứng; replica khỏe có thể chỉ dùng làm đối chứng.

### 2.1. Quy trình xác minh JVM trên máy có JDK

Trên ECS hoặc trong container **có công cụ**, dùng shell của Linux:

```bash
java -version
command -v jcmd
id
ps -eo pid,user,args | grep '[j]ava'

# Trên Linux/ECS, jcmd -l có thể liệt kê JVM cùng máy.
# Trong container, có thể phải lấy PID từ ps.
jcmd -l

# Đổi 1 thành PID thật nếu java không phải PID 1.
jcmd 1 VM.version
jcmd 1 VM.command_line
jcmd 1 help
```

Nếu `jcmd 1` báo không tìm thấy PID, sai quyền, hoặc không thể attach, dừng và kiểm tra process namespace, user, cơ chế Attach, `/tmp` và runtime trước khi chạy lệnh tạo dump nặng.

## 3. Chuẩn bị nơi lưu chẩn đoán trong ACK

Trong kiến trúc production, image ứng dụng có thể chạy bằng UID 10001 và root filesystem ở chế độ read-only. Khi cần ghi dump, mount riêng một volume có đủ dung lượng cho **kịch bản dự kiến**. Ví dụ sau là **đoạn cấu hình Pod**, đặt vào `spec.template.spec` của một Deployment; nó không phải manifest Deployment độc lập:

```yaml
# spec.template.spec trong Deployment
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 10001
containers:
  - name: java-api
    image: <registry>/<namespace>/java-api@sha256:<digest-thuc>
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop: ["ALL"]
    volumeMounts:
      - name: diagnostics
        mountPath: /diagnostics
      - name: tmp
        mountPath: /tmp
    resources:
      requests:
        cpu: 250m
        memory: 512Mi
        ephemeral-storage: 1Gi
      limits:
        memory: 2Gi
        ephemeral-storage: 5Gi
volumes:
  - name: diagnostics
    emptyDir:
      sizeLimit: 4Gi
  - name: tmp
    emptyDir:
      sizeLimit: 256Mi
```

Giá trị `4Gi`, `2Gi`, `5Gi` chỉ để minh họa. **Ước lượng kích thước heap dump dựa trên heap thực tế** và kiểm tra node disk, quota, I/O, eviction threshold trước khi chọn. `emptyDir` trên disk tồn tại trong vòng đời Pod, **mất khi Pod bị xóa hoặc di chuyển sang node khác**; không coi đây là nơi lưu dài hạn. Bản dump phải được sao chép sang kho bảo mật trước khi Pod bị thay thế.

Không mount một volume ghi được lên mọi đường dẫn chỉ để tiện chẩn đoán; `/tmp` và `/diagnostics` thường đủ nếu ứng dụng được thiết kế phù hợp. Với dump lớn hoặc cần giữ qua lần restart/đổi Pod, xem xét PVC hoặc kênh xuất ra OSS/SLS qua quy trình có kiểm soát, xem kỹ hiệu năng, quyền truy cập, mã hóa và chi phí lưu trữ.

### 3.1. Lưu ý về image có công cụ chẩn đoán

Một image runtime JRE nhỏ thường **không có `jcmd`**. Có ba cách chuẩn bị:

- Dùng **biến thể image chẩn đoán** cùng phiên bản Java/distribution, có công cụ JDK trong môi trường được phép; thiết kế trước pipeline đổi image và quay lại phiên bản chuẩn.
- Tạo JFR từ **JVM startup flags**, để thu thập được các sự kiện đã cấu hình dù runtime không có CLI `jcmd`. Nếu cần kích hoạt giữa chừng vẫn phải có cơ chế chẩn đoán tương ứng.
- Dùng `kubectl debug` và ephemeral container trên ACK **khi chính sách cho phép**. Đây là lựa chọn điều tra chuyên sâu, không đảm bảo `jcmd` attach thành công chỉ vì debug container nhìn thấy PID.

Với ephemeral container, namespace, UID/GID, `/tmp`, mount namespace, Attach socket, khả năng nhìn tiến trình và quyền RBAC đều phải được kiểm tra; volume gắn cho ứng dụng cũng có thể không tự xuất hiện trong ephemeral container. `kubectl debug` cần quyền đối với subresource `pods/ephemeralcontainers`. Tránh hướng dẫn sao chép `jcmd` từ một distribution/JDK không tương thích vào container đang chạy.

## 4. Thu thập thread dump

Thread dump cho thấy stack của các luồng và trạng thái chờ tại thời điểm ghi. Một bản dump có thể chỉ là khoảnh khắc bình thường; để tìm luồng thực sự treo, nên lấy **nhiều snapshot trong cùng một cửa sổ sự cố**.

### 4.1. Trên ECS: `jcmd Thread.print`

Giả sử ứng dụng được chạy bằng tài khoản `app` và PID là `2481`:

```bash
ps -eo pid,user,%cpu,%mem,args | grep '[j]ava'
sudo -u app jcmd 2481 VM.version

# Luồng, stack và thông tin lock.
sudo -u app jcmd 2481 Thread.print -l \
  > /srv/diagnostics/threads-01.txt

# Lấy thêm bản 02 và 03 sau khoảng 5–10 giây khi sự cố còn xảy ra.
sudo -u app jcmd 2481 Thread.print -l \
  > /srv/diagnostics/threads-02.txt
```

Thư mục `/srv/diagnostics` phải tồn tại, đủ dung lượng và được bảo vệ; việc chuyển hướng `>` chạy dưới shell của người dùng gọi lệnh, nên người dùng đó cần quyền ghi vào thư mục đích. Nếu không có quyền, dùng thư mục được ủy quyền rồi chuyển file theo chính sách.

`jstack` vẫn có thể gặp trong runbook cũ, nhưng với HotSpot hiện đại nên ưu tiên `jcmd Thread.print` khi có thể. Dùng `jcmd <pid> help Thread.print` để xác minh option của JVM đang chạy.

**Phương án dự phòng qua signal:** trên HotSpot/Linux, tín hiệu `SIGQUIT` (thường viết `kill -3`) yêu cầu JVM in thread dump ra standard output/error mà JVM đang sử dụng.

```bash
# Chạy bằng user có quyền gửi signal đến tiến trình.
kill -QUIT 2481

# Đọc log service/journal tương ứng với nơi stdout/stderr được thu gom.
journalctl -u java-api.service --since "10 minutes ago"
```

Lệnh signal cần PID chính xác và JVM có signal handler mặc định; có thể không hoạt động như mong đợi nếu cấu hình handler hoặc `-Xrs` khác. Không gửi `SIGKILL` hoặc `SIGTERM` vì mục đích lấy thread dump.

### 4.2. Trên ACK: chẩn đoán đúng Pod

Các lệnh dưới đây dùng **Bash trên máy quản trị đã cấu hình kubectl**, thay namespace và Pod theo thực tế:

```bash
NS="learning"
POD="java-api-7f48bd8d7c-abcde"
CTN="java-api"

kubectl get pod -n "$NS" "$POD" -o wide
kubectl describe pod -n "$NS" "$POD"
kubectl exec -n "$NS" "$POD" -c "$CTN" -- jcmd 1 VM.version

# Ghi trực tiếp trong container để dễ chuyển file.
kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 Thread.dump_to_file -format=text /diagnostics/threads-01.txt

kubectl cp -n "$NS" -c "$CTN" \
  "$POD:/diagnostics/threads-01.txt" ./threads-01.txt
```

`Thread.dump_to_file` phù hợp để xem **virtual threads** trên JDK hỗ trợ cú pháp này. Lệnh có thể trả về không được hỗ trợ ở một số JVM/phiên bản; khi đó dùng `jcmd 1 Thread.print -l` và thu kết quả văn bản. Lệnh `kubectl cp` thường cần chương trình `tar` trong container đích; image tối giản có thể không có nên phải chuẩn bị phương án xuất file khác (ví dụ tác vụ quản trị được cấp quyền sao chép từ volume).

Nếu ứng dụng chạy với JRE không có `jcmd` nhưng image có `kill`, có thể thử:

```bash
kubectl exec -n "$NS" "$POD" -c "$CTN" -- kill -QUIT 1
kubectl logs -n "$NS" "$POD" -c "$CTN" --timestamps \
  --since=10m > thread-from-stdout.log
```

Tín hiệu vào PID 1 chỉ đúng khi **Java là PID 1**. Với init wrapper hoặc shell entrypoint, xác định PID Java trước. Nếu distroless không có shell/`kill`, lệnh exec dự phòng này cũng không dùng được.

### 4.3. Đọc thread dump và tránh suy diễn

Tìm các dấu hiệu:

- **`BLOCKED`:** luồng đang chờ Java monitor/lock, xem luồng nào đang giữ khóa và có tạo tranh chấp kéo dài hay không.
- **`WAITING` / `TIMED_WAITING`:** thường hoàn toàn bình thường ở pool worker, queue, scheduler. Chỉ coi bất thường khi ngữ cảnh và nhiều snapshot cho thấy không có tiến triển.
- **`RUNNABLE`:** có thể thực sự chạy CPU hoặc đang trong một lời gọi I/O native; cần đối chiếu CPU metric, stack và JFR.
- **Deadlock:** nhận biết thông báo deadlock/lock owner (nếu JVM báo), xác định chu trình giữ và đợi khóa.
- **I/O hoặc pool chờ lâu:** tìm stack JDBC, HTTP client, lock contention, thread pool queue và giới hạn connection pool.

Ví dụ một luồng đang chờ lock:

```text
"request-worker-17" #121 ... BLOCKED
    at com.example.InventoryService.reserve(InventoryService.java:88)
    - waiting to lock <0x00000007c1...> (a java.lang.Object)
    at com.example.OrderController.checkout(OrderController.java:41)
```

Ví dụ này cho biết điểm chờ tại `reserve()`; nó **chưa chứng minh** phương thức đó là nguyên nhân gốc. Cần xem owner, thời gian giữ lock, transaction và log/trace liên quan.

Với Java 21 virtual threads, ưu tiên:

```bash
jcmd 2481 Thread.dump_to_file -format=json \
  /srv/diagnostics/threads-virtual.json
```

Kiểm tra khả năng hỗ trợ bằng `jcmd 2481 help Thread.dump_to_file`. Dump virtual-thread có đặc điểm khác dump truyền thống và **không cung cấp đầy đủ mọi thông tin lock/JNI**; có thể cần cả hai dạng khi phân tích.

## 5. Thu thập heap dump

Heap dump HPROF chứa graph các đối tượng Java ở thời điểm thu thập. Trong số ba kỹ thuật, thao tác này thường **tốn tài nguyên và nhạy cảm nhất**.

### 5.1. Ưu tiên kiểm tra số liệu nhẹ trước

```bash
# Không ghi dump: xem tổng quan heap của JVM.
jcmd 2481 GC.heap_info

# Native Memory Tracking chỉ hữu ích nếu JVM đã bật NMT từ trước.
jcmd 2481 VM.native_memory summary
```

`VM.native_memory` không hoạt động đầy đủ nếu không bật NMT khi JVM khởi động (`-XX:NativeMemoryTracking=summary` hoặc `detail`, tùy nhu cầu). NMT có overhead và chỉ phản ánh các phạm vi native memory mà HotSpot theo dõi; không thay thế RSS của hệ điều hành.

`GC.class_histogram` cho thống kê số lượng/kích thước đối tượng theo class:

```bash
jcmd 2481 GC.class_histogram > /srv/diagnostics/class-histogram.txt
```

Lệnh histogram cũng có thể có **tác động cao và yêu cầu GC**; không gọi liên tục trong thời gian cao điểm chỉ vì nó sinh ra file nhỏ hơn heap dump.

### 5.2. Tạo HPROF có chủ đích trên ECS

Trước khi chạy, kiểm tra `df -h` trên volume đích, dung lượng heap cực đại, log hiện tại, tải của instance và tác động chấp nhận được. Với PID `2481`:

```bash
# JDK 21, chạy dưới user được cấp quyền phù hợp.
sudo -u app jcmd 2481 GC.heap_dump \
  /srv/diagnostics/heap-incident-01.hprof

ls -lh /srv/diagnostics/heap-incident-01.hprof
sha256sum /srv/diagnostics/heap-incident-01.hprof
```

Theo mặc định, `GC.heap_dump` yêu cầu full GC trừ khi chọn các option đặc biệt như `-all`; có thể khiến service tạm dừng và mất đáng kể thời gian/disk I/O. `-all` đưa cả đối tượng unreachable vào dump, thường làm việc phân tích leak khó hơn; chỉ dùng khi có mục tiêu điều tra cụ thể. Một số phiên bản hỗ trợ nén `-gz=1`, xem `jcmd <pid> help GC.heap_dump` để kiểm chứng trước khi dùng.

**Không mặc định lấy hai heap dump liên tiếp trong giờ cao điểm.** Với memory leak tăng chậm, lựa chọn thời điểm và đối chiếu theo một khoảng quan sát đủ dài; có thể trước hết lấy JFR/GC metric và kiểm tra histograms ở giai đoạn thử nghiệm.

### 5.3. Tạo heap dump trên ACK

```bash
NS="learning"
POD="java-api-7f48bd8d7c-abcde"
CTN="java-api"

# Chạy trên Pod còn đủ memory, disk và có quyền ghi /diagnostics.
kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 GC.heap_dump /diagnostics/heap-incident.hprof

# Phải kiểm tra dung lượng và quyền trước khi tải.
kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  ls -lh /diagnostics/heap-incident.hprof

kubectl cp -n "$NS" -c "$CTN" \
  "$POD:/diagnostics/heap-incident.hprof" ./heap-incident.hprof
```

`kubectl cp` không hoạt động với image không có `tar`. Đồng thời cần tránh đẩy dump nhiều GB qua đường mạng hạn chế băng thông khi ứng dụng đang chịu tải. Có thể dùng PVC, một job xuất file được cấp quyền hoặc tải file lên **OSS bucket nội bộ có mã hóa/giới hạn quyền** thông qua quy trình đã chuẩn bị; tuyệt đối không hardcode AccessKey trong Pod hay shell history.

### 5.4. Tạo heap dump tự động khi Java ném `OutOfMemoryError`

Có thể cấu hình JVM lúc startup:

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/diagnostics
-XX:+ExitOnOutOfMemoryError
```

Trong deployment container, các option trên có thể đặt qua `JAVA_TOOL_OPTIONS` hoặc lệnh chạy Java, sau khi xác minh Java runtime thực tế hỗ trợ. Cần bảo đảm thư mục tồn tại, có quyền ghi và đủ dung lượng. Flag `HeapDumpOnOutOfMemoryError` kích hoạt khi JVM gặp OOME phù hợp (ví dụ Java heap space); **kernel/container OOMKill không bảo đảm JVM có cơ hội ghi HPROF**, và `ExitOnOutOfMemoryError` làm JVM kết thúc sau OOME — cần quan sát và chính sách restart/rollout phù hợp.

Không nên bật dump quá lớn trên mọi replica mà không thiết kế quota, retention và khả năng tiêu thụ hết ephemeral storage.

## 6. Thu thập Java Flight Recorder (JFR)

JFR ghi sự kiện JVM qua thời gian, liên kết stack với hoạt động CPU, allocation, GC, socket/file I/O, exception và synchronization. JFR được tích hợp trong HotSpot/JDK hiện đại; với runtime cắt bằng `jlink` phải kiểm tra module `jdk.jfr` và công cụ tương ứng.

### 6.1. Thu JFR theo yêu cầu trên ECS

Ví dụ PID `2481`, ghi trong 2 phút bằng profile:

```bash
sudo -u app jcmd 2481 JFR.start \
  name=incident settings=profile duration=2m \
  filename=/srv/diagnostics/incident.jfr

sudo -u app jcmd 2481 JFR.check

# Tiến hành tái hiện/quan sát sự cố trong cửa sổ ghi.
# Sau khi 2 phút kết thúc và JVM đã ghi file:
ls -lh /srv/diagnostics/incident.jfr
```

`settings=default` phù hợp hơn cho giám sát kéo dài với overhead thấp; `settings=profile` ghi nhiều sự kiện phục vụ phân tích ngắn hạn, overhead lớn hơn. Đặt tên file tuyệt đối, ở volume có quyền ghi. Lệnh `JFR.start` có `duration=2m` sẽ kết thúc theo thời lượng và xuất file khi hoàn tất; đừng tìm file ngay sau khi chạy lệnh rồi kết luận ghi thất bại.

### 6.2. Bắt đầu, dump giữa chừng và dừng JFR trên ACK

Ví dụ dùng phiên ghi tùy ý tên `triage`, giới hạn kích thước buffer trên disk:

```bash
kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 JFR.start name=triage settings=profile disk=true maxsize=128m

kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 JFR.check

# Sau khi có đủ dữ liệu trong khoảng tái hiện lỗi:
kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 JFR.dump name=triage \
  filename=/diagnostics/triage-incident.jfr

kubectl exec -n "$NS" "$POD" -c "$CTN" -- \
  jcmd 1 JFR.stop name=triage

kubectl cp -n "$NS" -c "$CTN" \
  "$POD:/diagnostics/triage-incident.jfr" ./triage-incident.jfr
```

`JFR.dump` **sao chép nội dung phiên đang ghi ra file mà không tự dừng phiên**; vì vậy lệnh `JFR.stop` ở bước sau giúp giải phóng tài nguyên. `JFR.stop` không kèm `filename` có thể không lưu thêm file, nên cần xác minh bản dump đã có kích thước hợp lệ trước khi dừng nếu còn nghi ngờ.

Trong production, nên ghi nhãn artifact theo timestamp, release, Pod/instance và khu vực; không ghi đè bản của sự cố trước.

### 6.3. Ghi JFR từ lúc JVM khởi động

Khi container dùng runtime không chứa `jcmd` nhưng JVM có module JFR, có thể cấu hình khi start:

```bash
java \
  -XX:StartFlightRecording=name=baseline,settings=default,disk=true,maxage=1h,maxsize=128m \
  -jar app.jar
```

Ví dụ này dùng cấu hình **vòng đệm** theo thời gian/kích thước. JFR lưu data trong repository nội bộ trong lúc JVM chạy; để xuất một file `.jfr` từ phiên đang hoạt động thường vẫn cần `jcmd JFR.dump` hoặc cơ chế ứng dụng/điều khiển JFR đã thiết kế từ trước. Nếu JVM bị kill đột ngột, **không bảo đảm** có file hoàn chỉnh. Cần bảo đảm thư mục repository JFR mặc định (thường dưới `/tmp`) được cấp dung lượng/quyền; có thể cấu hình `JFR.configure repositorypath=...` khi dùng công cụ phù hợp.

Với ghi trong một khoảng cố định từ lúc startup, có thể thêm `duration=...` và `filename=...` vào `-XX:StartFlightRecording` theo cú pháp JDK; trước khi áp dụng kiểm thử trên đúng distribution/phiên bản đang chạy.

## 7. Xem và phân tích dữ liệu đã tải về

Tài liệu chẩn đoán có giá trị khi liên kết được với timeline và metric của **đúng replica/digest**. Mỗi loại cần cách đọc khác nhau.

### 7.1. Phân tích thread dump

So sánh các snapshot cùng incident:

1. Nhóm theo thread name, thread ID và stack prefix; tìm stack lặp lại qua nhiều lần.
2. Kiểm tra deadlock/lock owner, `java.util.concurrent` lock, connection pool, HTTP client, database driver.
3. Đối chiếu với p95/p99 latency, CPU và request count: nhiều luồng chờ database có thể là hệ quả của query chậm hoặc network, không nhất thiết lỗi đồng bộ Java.
4. Nếu dùng virtual threads, đối chiếu JFR events như `jdk.VirtualThreadPinned` hoặc `jdk.VirtualThreadSubmitFailed` khi chúng được bật trong recording config.

Ví dụ, 80 luồng WAITING ở connection pool khi DB slow query và pool size 20 có thể là **sự cố phụ thuộc database**. Tăng thread pool một cách mù quáng có thể khiến hàng đợi lớn hơn.

### 7.2. Phân tích HPROF

Dùng **Eclipse Memory Analyzer Tool (MAT)** hoặc công cụ chuyên dụng, trên máy phân tích có đủ RAM/disk:

- Xem **Dominator Tree**, retained heap, histogram và **Paths to GC Roots** để tìm ai đang giữ đối tượng.
- So sánh đối tượng tăng giữa các mốc đo và log/GC pattern; chú ý `Map` cache không giới hạn, event listener không hủy, `ThreadLocal`, byte arrays, response buffers.
- Đối chiếu object graph với code và lifetime mong đợi. Nhiều đối tượng cùng class chưa đủ chứng minh rò rỉ; chúng có thể là cache hợp lệ hoặc đang chờ GC.
- HPROF chủ yếu phản ánh Java heap. Nếu RSS tăng mà Java heap ổn định, kiểm tra direct memory, mmap, native allocation, thread stack và agent; có thể cần NMT, JFR native/event hoặc công cụ OS chuyên sâu.

**Ví dụ:** MAT cho thấy `ConcurrentHashMap` giữ 1,2 triệu `SessionCacheEntry` qua một singleton bean, mỗi entry giữ byte array 8 KiB. Giả thuyết là thiếu eviction/TTL; cần chứng minh bằng retention path, tình huống workload và thử sửa trong staging trước khi kết luận.

### 7.3. Phân tích JFR

JDK chứa lệnh `jfr` để xem file offline:

```bash
jfr summary ./triage-incident.jfr

# Chỉ hiện một số loại sự kiện thông dụng đã bật trong recording.
jfr print \
  --events jdk.ExecutionSample,jdk.CPULoad,jdk.GarbageCollection \
  ./triage-incident.jfr

# Ví dụ dành cho ứng dụng dùng virtual threads, khi event có dữ liệu.
jfr print \
  --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed \
  ./triage-incident.jfr
```

Để phân tích trực quan, mở `.jfr` bằng **JDK Mission Control (JMC)** để xem flame graph/call tree, allocation, GC pause, locks và I/O. Không phải recording nào cũng có tất cả events; phụ thuộc `default`, `profile`, sampling, ngưỡng sự kiện và custom `.jfc`. Một event không xuất hiện **chưa chứng minh** hiện tượng không xảy ra.

Giải thích theo mốc thời gian: CPU peak lúc 14:10, execution sample tập trung tại một hàm tính toán, latency tăng và GC không tăng là bằng chứng mạnh hơn so với chỉ nhìn một stack trace.

## 8. Tích hợp runbook với Alibaba Cloud

Quy trình có thể chuẩn hóa để phù hợp nhiều nền tảng triển khai của module.

| Thành phần | Vai trò trong điều tra | Ghi chú vận hành |
| --- | --- | --- |
| **ECS** | Xác định instance, PID, user, cpu/memory/disk, chạy `jcmd` hoặc signal | SSH/Session Manager theo policy, hạn chế root, giữ file ở ổ đĩa mã hóa |
| **ACK** | Xác định Pod/replica, events, resource limits, exec/cp/debug | RBAC, namespace, image digest và volume dùng cho dump |
| **ACR** | Tra lại image/digest và JDK distribution của replica | Tránh tái build từ một tag có thể bị cập nhật |
| **VPC** | Khoanh vùng network, connection timeouts, dịch vụ phụ thuộc | Kết hợp metric từ DB/load balancer/network thay vì chỉ suy từ stack |
| **CloudMonitor / ARMS** | Theo dõi CPU, memory, latency, GC, trace và cảnh báo | Tên tính năng/phạm vi metric phụ thuộc dịch vụ/gói đang dùng |
| **Simple Log Service (SLS)** | Thu thập log sự cố, timestamp, message từ ứng dụng/Pod nếu đã cấu hình | Log chuẩn giúp tương quan thread dump với request ID |
| **OSS** | Lưu artifact chẩn đoán đã mã hóa khi cần chia sẻ/giữ lại | Bucket private, IAM/RAM tối thiểu, kiểm soát tải xuống, lifecycle |
| **RAM / KMS** | Hạn chế quyền đọc/ghi artifact và secret | Tách quyền thu thập với quyền phân tích/đọc dữ liệu nhạy cảm |

Trên ACK, tổng hợp thời gian **Pod restart, OOMKilled, pending, image pull failure**, JVM GC/RSS và request latency trước khi kết luận root cause. Thread dump của một Pod khác hoặc một Pod đã khởi động lại có thể không đại diện cho thời điểm lỗi.

## 9. Bảo vệ và quản lý artifact chẩn đoán

Thread dump, HPROF và JFR là dữ liệu vận hành có thể rất nhạy cảm. Áp dụng quy tắc tương ứng với dữ liệu ứng dụng:

1. **Đặt quyền đọc tối thiểu** trên file và nơi lưu; không gắn file dump lên issue công khai, kênh chat rộng hoặc bucket OSS public.
2. **Mã hóa khi truyền và khi lưu**, dùng cơ chế quản lý khóa/secret được tổ chức phê duyệt. Ưu tiên truyền qua VPC/private network khi có thể.
3. **Không ghi credential trong command history**; artifact dump có thể chứa giá trị secret trong Java heap, vì vậy người đọc dump phải được cấp quyền cụ thể.
4. Ghi **metadata**: mốc thời gian UTC, instance/Pod, image digest, JDK vendor/version, incident ID, lệnh đã chạy, checksum, người thu thập và vị trí lưu.
5. Đặt thời hạn lưu, dọn `emptyDir`/PVC/OSS theo quy trình, xác minh quyền xóa; cân nhắc tác động chi phí OSS, mạng và ổ disk.
6. Không lặp lại thao tác heap dump trong vòng giám sát nóng nếu chưa đánh giá ảnh hưởng đến latency/availability.

Đối với bản dump nhiều GB, tính thêm chi phí network, băng thông ra/vào, lưu trữ và thời gian phân tích; việc tải dump đồng thời của mọi replica có thể làm hệ thống chịu sự cố nặng hơn.

## 10. Các lỗi thường gặp khi thu thập

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh/xử lý |
| --- | --- | --- |
| `jcmd: command not found` | Runtime JRE/distroless không chứa công cụ | Dùng image chẩn đoán tương thích hoặc JFR từ startup |
| `Could not attach to target VM` | Sai UID/GID, namespace, `/tmp`, JVM không cho Attach | `id`, `ps`, securityContext, writable `/tmp`, `VM.version`, runtime flags |
| `No such process` với PID 1 | Java không phải PID 1 hoặc đã restart | Lấy PID từ `ps`; kiểm tra restart count, container đúng |
| `Permission denied` khi tạo file | Volume root-owned hoặc filesystem read-only | `fsGroup`, UID, volumeMount, quyền thư mục |
| `No space left on device` | `emptyDir`, node disk, PVC hoặc quota đầy | Ước lượng heap, kiểm tra disk/ephemeral-storage, dùng volume phù hợp |
| `kubectl cp` lỗi `tar: not found` | Image tối giản thiếu `tar` | Xuất qua volume/Job có công cụ hoặc cơ chế sao chép được phê duyệt |
| HPROF rất lớn, service dừng lâu | Full GC, serialization và IO | Thu lúc tải phù hợp; hạn chế số replica thao tác đồng thời |
| Không có HPROF dù `OOMKilled` | Kernel kill trực tiếp container | Xem Pod events/cgroup RSS; chuẩn bị continuous JFR/metric |
| JFR file trống hoặc không tồn tại | Recording chưa kết thúc, đường dẫn sai, thiếu quyền, JVM bị kill | `JFR.check`, `JFR.dump`, kiểm tra disk/repository |
| Không thấy event muốn phân tích | `default.jfc`/`profile.jfc` không bật event hoặc threshold quá cao | `JFR.check verbose=true`, kiểm tra `.jfc` và metadata file |
| Thread dump không cho thấy deadlock | Chỉ có snapshot tức thời hoặc lock nằm ngoài monitor Java | Lấy nhiều mẫu, kết hợp JFR/trace/DB và native metrics |
| OOM do native memory | Heap ổn định nhưng RSS vẫn tăng | NMT, direct buffer, thread count, JNI và resource limits |

## 11. Bài tập thực hành có nghiệm thu

**Bối cảnh:** một dịch vụ Spring Boot Java 21 phục vụ `GET /orders` trên ECS hoặc ACK đang xuất hiện ba hiện tượng trong môi trường **staging**: request chậm do tranh chấp lock, memory tăng do cache thiếu giới hạn và CPU tăng khi xử lý batch. Dùng tải thử có kiểm soát; không cố ý tạo deadlock hoặc OOM trên production.

**Nhiệm vụ A — thread dump:**

1. Xác định đúng PID/Pod và quyền truy cập.
2. Ghi ba thread dump cách nhau 5–10 giây trong lúc request chậm; nếu dùng virtual threads, thêm bản `Thread.dump_to_file`.
3. Chỉ ra ít nhất hai stack lặp lại, trạng thái của chúng, lock hoặc điểm I/O liên quan và lý do giả thuyết cần đối chiếu thêm với metric/trace.

**Nhiệm vụ B — heap dump:**

1. Xác minh disk quota, mức heap, quyền ghi thư mục `/diagnostics` hoặc `/srv/diagnostics`.
2. Tạo một HPROF trong staging, lấy checksum và chuyển về máy phân tích có quyền.
3. Mở bằng MAT, ghi `retained size` của nhóm nghi ngờ, GC roots, và đề xuất cách kiểm tra cache TTL/eviction.

**Nhiệm vụ C — JFR:**

1. Ghi `profile` trong 2 phút dưới tải thử, tải file `.jfr`.
2. Dùng `jfr summary` và JMC xác định ba loại sự kiện có dữ liệu, một vị trí CPU hot và tương quan với p95 latency/GC.
3. Chạy lại sau sửa lỗi với cùng tải, so sánh CPU, latency, allocations và thời gian GC; không kết luận từ một mẫu ngắn duy nhất.

**Tiêu chí hoàn thành:** có đủ ba artifact (thread text/JSON, HPROF và JFR), metadata nguồn gốc và checksum; chỉ rõ tác động của mỗi lệnh, phân biệt heap OOME với OOMKilled, giải thích các phát hiện bằng bằng chứng; file được lưu ở vị trí giới hạn quyền và có kế hoạch xóa sau điều tra.

## Tài liệu tham khảo

- [Oracle JDK 21: `jcmd` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — cú pháp, tác động và option của `Thread.print`, `GC.heap_dump`, `JFR.start/dump/stop`.
- [Oracle JDK 21: Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) — `Thread.dump_to_file` và JFR events cho virtual threads.
- [Oracle JDK 21: `jfr` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html) — `summary`, `print`, `view` đối với recording.
- [Kubernetes: Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — debug Pod và ephemeral containers.
- [Kubernetes: Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — điều kiện và giới hạn container debug.
- [Alibaba Cloud: Integrate ECS with CloudMonitor](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/monitor-alibaba-cloud-ecs-instances-in-cloudmonitor) — giám sát ECS, tích hợp log và metrics.
- [Eclipse Memory Analyzer](https://eclipse.dev/mat/) — phân tích retained heap, dominator tree và GC roots.

