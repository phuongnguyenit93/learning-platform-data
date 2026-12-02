# Cấu hình JVM nhận biết giới hạn container và cân bằng heap với bộ nhớ ngoài heap

Một ứng dụng Java chạy ổn trên máy phát triển có thể liên tục bị Kubernetes khởi động lại khi triển khai vào Pod với giới hạn bộ nhớ `1Gi`. Trong log ứng dụng không hề có `java.lang.OutOfMemoryError`, nhưng `kubectl describe pod` cho thấy container trước đó kết thúc với `reason: OOMKilled`. Một nguyên nhân phổ biến là **JVM heap chỉ chiếm một phần bộ nhớ của tiến trình Java**: ngoài heap còn có metaspace, thread stack, direct buffer, code cache, cấu trúc của garbage collector (GC), thư viện native và các khoản bộ nhớ khác được tính vào giới hạn của container.

Vì vậy, đặt `-Xmx` bằng đúng `resources.limits.memory` không có nghĩa “tận dụng hết RAM”; cách làm đó thường **không để lại ngân sách cho phần ngoài heap** và làm tăng nguy cơ bị hệ điều hành kết thúc tiến trình. Ngược lại, đặt heap quá thấp có thể dẫn tới GC liên tục, tăng độ trễ hoặc `OutOfMemoryError: Java heap space` dù Pod còn dung lượng bộ nhớ chưa dùng.

Đây là bài thuộc chương **Ứng dụng Java** trong module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung nối kiến thức JVM với cgroup, `requests/limits`, Pod, Deployment, probes, autoscaling và quy trình quan sát–điều chỉnh–rollout an toàn trên Kubernetes.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa `memory request`, `memory limit` của Kubernetes và `max heap` của JVM.
- Xác định điều kiện để JVM nhận biết giới hạn container (container awareness) trên JDK/HotSpot đang sử dụng.
- Ước lượng ngân sách bộ nhớ cho heap và các nhóm ngoài heap, thay vì chỉ lấy một tỷ lệ phần trăm cố định.
- Chọn và kiểm chứng các tùy chọn `-Xms`, `-Xmx`, `-XX:MaxRAMPercentage`, `-XX:InitialRAMPercentage`, `-XX:MaxDirectMemorySize` và những giới hạn liên quan.
- Phân biệt container `OOMKilled` với `OutOfMemoryError` do JVM ném ra, cũng như lỗi thiếu native memory.
- Dùng `kubectl`, GC logs, `jcmd`, Native Memory Tracking (NMT) và metrics cgroup để khoanh vùng vấn đề.
- Thiết kế Deployment, probe và quá trình rollout có giới hạn tài nguyên, theo dõi thực tế trước khi điều chỉnh tiếp.

## 2. Ba lớp giới hạn khác nhau: scheduler, cgroup và JVM

Giả sử một container Java được khai báo:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

Ba khái niệm cần tách biệt:

| Lớp | Đại lượng | Ai sử dụng? | Ý nghĩa |
| --- | --- | --- | --- |
| **Kubernetes scheduling** | `requests.memory: 512Mi` | Scheduler | Dùng khi quyết định node có đủ tài nguyên để đặt Pod; không phải giới hạn RAM cứng của tiến trình. |
| **Container runtime / Linux cgroup** | `limits.memory: 1Gi` | Kernel và runtime | Giới hạn bộ nhớ mà container có thể dùng trong phạm vi cgroup; vượt giới hạn có thể kích hoạt OOM kill. |
| **JVM heap policy** | `-Xmx` hoặc `MaxRAMPercentage` | JVM | Giới hạn tối đa vùng **Java heap**, không phải trần tổng bộ nhớ tiến trình/container. |

`requests.memory` ảnh hưởng việc lập lịch và mức tài nguyên dành cho Pod theo cơ chế quản lý tài nguyên; nó **không** khiến JVM tự chọn `-Xmx = 512Mi`. `limits.memory` mới là trần thường được JVM có container awareness sử dụng khi tính heap mặc định hoặc theo tỷ lệ.

### 2.1. Từ Pod đến Linux cgroup

```mermaid
flowchart TD
    DEP["Deployment: replicas + Pod template"] --> POD["Pod"]
    POD --> SCHED["Scheduler dựa vào resource requests"]
    SCHED --> NODE["Node có capacity phù hợp"]
    NODE --> CG["Container runtime tạo cgroup"]
    CG --> LIM["Cgroup: giới hạn/accounting bộ nhớ"]
    LIM --> JVM["JVM: container awareness"]
    JVM --> HEAP["Java heap tối đa"]
    JVM --> NATIVE["Native / non-heap / threads"]
    HEAP --> OOM{"Tổng bộ nhớ chạm giới hạn?"}
    NATIVE --> OOM
    OOM -->|"Có, không thu hồi đủ"| KILL["Kernel OOM kill -> restart theo Pod policy"]
```

Trong Kubernetes hiện đại trên Linux, runtime thường thiết lập cgroup tương ứng với giới hạn của container. JVM có hỗ trợ container awareness có thể đọc cgroup để biết **giới hạn bộ nhớ hiệu dụng**; nó không cần lấy dung lượng RAM vật lý của toàn node làm cơ sở.

Tuy nhiên, việc phát hiện cgroup phụ thuộc **JDK distribution, bản vá, Linux, cgroup v1/v2 và cách JVM được khởi chạy**. Không được mặc định mọi `java -version` đều nhận biết container đúng, đặc biệt với JDK cũ hoặc image tùy biến.

### 2.2. Khi không khai báo memory limit

Nếu container không có `limits.memory`, JVM có thể tính heap theo bộ nhớ mà nó nhìn thấy từ hệ điều hành hoặc cgroup cha, tùy phiên bản và cấu hình. Trong cluster dùng chung node, kết quả có thể lớn hơn khả năng bộ nhớ thực sự an toàn cho workload. Container vẫn có thể chịu áp lực bộ nhớ của node hoặc bị loại bỏ khi node thiếu tài nguyên.

Do đó, “không khai báo limit để JVM dùng RAM thoải mái” **không phải** một chính sách khả dụng tự động. Phải đánh giá capacity, requests, QoS, chính sách eviction trên node, HPA/VPA (nếu có) và giới hạn tại tầng hạ tầng.

### 2.3. Điều gì xảy ra khi vượt giới hạn?

Khi usage được tính vào cgroup chạm giới hạn và kernel không thể thu hồi đủ bộ nhớ, tiến trình trong cgroup có thể bị OOM killer kết thúc. Ở Kubernetes, container thường xuất hiện `lastState.terminated.reason: OOMKilled` và hay có exit code `137` (bị `SIGKILL`). Nhưng **exit code 137 riêng lẻ không chứng minh nguyên nhân là memory OOM**; cần đối chiếu `reason`, Events và metrics.

Java không nhất thiết có cơ hội in stack trace, ghi heap dump hoặc thực hiện shutdown hook khi bị `SIGKILL`. Đây là điểm khác biệt cốt lõi với một `OutOfMemoryError` mà chính JVM ném ra.

## 3. JVM container awareness: kiểm tra thay vì phỏng đoán

### 3.1. Hỗ trợ theo phiên bản JVM

Ở các bản HotSpot mới, `-XX:+UseContainerSupport` thường được bật mặc định, cho phép JVM sử dụng thông tin cgroup khi xác định giới hạn bộ nhớ/CPU. Hỗ trợ container được đưa vào dòng JDK hiện đại và backport cho một số nhánh JDK 8; hỗ trợ đầy đủ cgroup v2 còn tùy mốc bản vá và vendor.

Quy tắc thực hành:

1. Ghi **đầy đủ** vendor, major, minor, patch/build bằng `java -version`, không chỉ nói “Java 8” hay “Java 17”.
2. Kiểm tra runtime đang dùng cgroup v1 hay v2, và JVM có phát hiện đúng giới hạn của container không.
3. Kiểm tra giá trị **MaxHeapSize thực tế** trên image production; đừng suy ra từ một bảng mặc định của JDK khác.
4. Nếu runtime cũ không hỗ trợ cgroup hiện tại, ưu tiên nâng lên bản JDK được hỗ trợ theo kế hoạch phát hành; các flag `-Xmx` cố định chỉ là một cách kiểm soát tạm thời, không sửa mọi vấn đề nhận biết CPU/bộ nhớ.

Ví dụ các lệnh có thể dùng **trong container Java có JDK và shell**:

```bash
java -version

# Giá trị flag theo JVM mới được tạo trong cùng container/cgroup
java -XX:+PrintFlagsFinal -version 2>&1 \
  | grep -E 'UseContainerSupport|MaxHeapSize|InitialHeapSize|MaxRAMPercentage|InitialRAMPercentage'

# Với JDK có hỗ trợ lệnh này, xem thông tin tài nguyên OS/container
java -XshowSettings:system -version
```

`java -XshowSettings:system` có thể không được hỗ trợ trên mọi JDK cũ. Một số image dạng distroless không có shell, `grep` hoặc lệnh `java` trên PATH; lúc đó dùng cơ chế debug/JDK image thích hợp theo chính sách vận hành, không tự thêm công cụ vào production container chỉ để kiểm tra.

Kết quả chạy `java -XX:+PrintFlagsFinal` trong container là **cấu hình của tiến trình Java mới**, không nhất thiết là cấu hình của ứng dụng đang chạy (có thể khác flags/entrypoint). Để đọc tiến trình thật, dùng `jcmd` nếu khả dụng, như phần chẩn đoán bên dưới.

### 3.2. Cgroup v1 và v2

Trên Linux, có thể kiểm tra **đường dẫn cgroup khả dụng từ container**:

```bash
# Thường dùng ở cgroup v2; giá trị "max" nghĩa là không có giới hạn tại mức đó
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current

# Trên môi trường dùng cgroup v1, đường dẫn có thể khác tùy cách mount
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
```

Các đường dẫn trên **không nhất thiết đều tồn tại** và có thể cần diễn giải hierarchy cgroup/namespace; chạy từng lệnh phù hợp với hệ thống. Đừng coi một con số rất lớn từ cgroup v1 là memory limit hữu dụng nếu nó đang biểu thị “unlimited”.

Khi kiểm tra Java đang chạy trong container giới hạn `1Gi`, ta mong JVM dùng một giới hạn hiệu dụng tương ứng, không lấy toàn bộ RAM node `64Gi` để tự tính heap. Nếu số liệu khác, kiểm tra version JDK, cgroup v2 support, flag `UseContainerSupport`, `MaxRAM` được cấu hình tay và topology cgroup.

### 3.3. CPU cũng ảnh hưởng bộ nhớ JVM

Container awareness không chỉ liên quan heap. Số CPU hiệu dụng có thể ảnh hưởng tới:

- Số GC worker thread và hoạt động của các GC khác nhau.
- Số luồng JIT compiler và các thread nền của JVM.
- Giá trị `Runtime.availableProcessors()` mà ứng dụng/framework dùng để tự tạo thread pool.

Với hạn mức CPU thấp, ứng dụng có thể chạy GC hoặc startup chậm hơn, trong khi quá nhiều thread cũng tăng tiêu thụ bộ nhớ native. `-XX:ActiveProcessorCount` có thể được dùng trong một số tình huống để điều chỉnh số processor JVM nhìn thấy, nhưng **không nên đặt tùy tiện** vì thay đổi hành vi GC và concurrency. Cần đo latency, throughput, số thread và CPU throttling.

## 4. Bộ nhớ Java không chỉ có heap

### 4.1. Sơ đồ ngân sách bộ nhớ của container

```mermaid
flowchart TD
    LIMIT["Container memory limit: 1Gi"] --> HEAP["Java heap: objects, arrays"]
    LIMIT --> META["Metaspace + class metadata"]
    LIMIT --> THREADS["Thread stacks + TLS"]
    LIMIT --> DIRECT["NIO direct buffers / native allocations"]
    LIMIT --> CODE["JIT code cache"]
    LIMIT --> GC["GC structures + JVM internals"]
    LIMIT --> OTHER["JNI, malloc, mmap, filesystem cache, tmpfs..."]
    HEAP --> TOTAL["Tổng bộ nhớ được cgroup tính"]
    META --> TOTAL
    THREADS --> TOTAL
    DIRECT --> TOTAL
    CODE --> TOTAL
    GC --> TOTAL
    OTHER --> TOTAL
```

Đây là sơ đồ tư duy, không phải một phép cộng đo lường trực tiếp. Một số nhóm có nhiều cách accounting hoặc chia sẻ trang bộ nhớ; `reserved` virtual memory khác với `committed` và memory resident thực tế. Khi điều tra phải đối chiếu **JVM metrics**, **process RSS** và **cgroup usage** để tránh cộng trùng.

### 4.2. Các vùng chính

| Thành phần | Chứa gì? | Dấu hiệu/rủi ro |
| --- | --- | --- |
| **Java heap** | Object, array, dữ liệu ứng dụng do GC quản lý. | `OutOfMemoryError: Java heap space`, GC tăng cao; có thể bị cgroup kill nếu footprint tổng vượt limit. |
| **Metaspace** | Metadata class, class loader và nhiều cấu trúc native liên quan. | `OutOfMemoryError: Metaspace`; tăng theo số class/class loader hoặc leak trong runtime reload. |
| **Code cache** | Mã máy do JIT compiler tạo. | Khi đầy có thể giảm hiệu năng vì JIT không biên dịch thêm được; mức dùng ảnh hưởng footprint native. |
| **Thread stacks** | Stack cho Java thread/native thread, phụ thuộc `-Xss` và runtime. | Rất nhiều thread tăng nhu cầu native memory; có thể gặp `unable to create native thread` do memory hoặc giới hạn số process/thread. |
| **Direct buffers / off-heap** | `ByteBuffer.allocateDirect`, Netty, NIO và những allocator ngoài heap. | `OutOfMemoryError: Direct buffer memory` hoặc tăng memory RSS dù heap không tăng. |
| **GC/JVM native structures** | Bookkeeping, remembered sets, GC threads, compiler/runtime metadata. | Footprint tăng theo heap, collector, cấu hình và workload. |
| **JNI/native libraries** | `malloc`, compression, SSL, thư viện image/data, allocator. | Có thể leak ngoài heap; không nhất thiết hiện trong heap dump. |
| **Filesystem cache, `tmpfs`, memory-backed `emptyDir`** | Cache file và dữ liệu lưu trên filesystem dùng RAM. | Cgroup usage có thể tăng dù `jcmd GC.heap_info` bình thường. |

Heap dump chủ yếu mô tả **object trên heap**; nó không giải thích đầy đủ mọi native allocation, kernel page cache hay dữ liệu `emptyDir.medium: Memory`.

### 4.3. Thread: cấu hình heap nhỏ vẫn có thể hết RAM

Ví dụ ứng dụng tạo hàng trăm thread nền hoặc một HTTP framework cấp phát quá nhiều thread do cấu hình pool. Mỗi thread cần native stack và các cấu trúc điều khiển khác. `-Xss1m` là kích thước cấu hình stack cho Java thread ở nhiều HotSpot setup, nhưng **không được hiểu** rằng mọi thread luôn chiếm đúng 1Mi RSS; stack có phần reserved và phần thực sự được chạm vào.

Giảm `-Xss` hoặc số thread có thể giảm áp lực bộ nhớ, nhưng giảm stack quá mạnh có thể gây `StackOverflowError`. Ưu tiên giới hạn thread pool phù hợp CPU và workload, đo số thread thực tế rồi thử thay đổi dưới tải.

### 4.4. Direct memory và framework

Một số Java server dùng Netty/NIO để xử lý network buffer ngoài heap. Direct memory có thể tăng mạnh ở tải cao, connection count lớn hoặc khi buffer bị giữ quá lâu. Tùy JVM/framework, giới hạn direct memory mặc định có thể liên quan tới heap limit nhưng **không phải** một bảo đảm tổng bộ nhớ native sẽ bị khống chế bằng `-Xmx`.

`-XX:MaxDirectMemorySize=128m` có thể giới hạn phần direct buffer được JVM quản lý theo cơ chế này; **không phải** giới hạn toàn bộ off-heap hoặc mọi thư viện JNI/malloc. Nếu đặt thấp hơn nhu cầu thực tế, ứng dụng có thể ném `Direct buffer memory`; nếu đặt quá cao, cgroup vẫn có thể kill trước khi ứng dụng chạm giới hạn direct memory.

## 5. Tính ngân sách heap dựa trên memory limit

Nguyên tắc thiết kế là:

```text
Container memory limit
  >= peak Java heap resident/committed
   + peak native/non-heap memory
   + memory khác được cgroup tính
   + headroom cho biến động và sai số đo
```

Không có một tỷ lệ `-Xmx` phổ quát đúng cho mọi Java service. Tỷ lệ phụ thuộc framework, số thread, metaspace, mức direct buffer, collector, classpath, traffic và các thành phần trong container.

### 5.1. Ví dụ 1Gi: vì sao Xmx 1Gi nguy hiểm?

Giả sử giới hạn container là `1Gi = 1024Mi`.

| Cấu hình | Heap max lý thuyết | Ngân sách còn lại trước native và các khoản khác | Đánh giá |
| --- | ---: | ---: | --- |
| `-Xmx1024m` | 1024Mi | 0Mi | Hầu như không để chỗ cho non-heap, GC, stack, cache; rủi ro OOMKilled cao. |
| `-Xmx768m` | 768Mi | 256Mi | Có thể phù hợp ứng dụng nhỏ gọn nhưng dễ thiếu nếu nhiều thread/direct buffers. |
| `-Xmx512m` | 512Mi | 512Mi | Điểm khởi đầu thận trọng hơn để đo native footprint. |
| `-XX:MaxRAMPercentage=50.0` | Xấp xỉ 512Mi nếu JVM dùng giới hạn hiệu dụng 1Gi | Xấp xỉ 512Mi | Thích hợp để thử nghiệm, nhưng còn phụ thuộc runtime và flag khác. |
| `-XX:MaxRAMPercentage=60.0` | Xấp xỉ 614Mi | Xấp xỉ 410Mi | Có thể tốt nếu native footprint thấp và đã xác minh dưới tải. |

`-Xmx512m` và `MaxRAMPercentage=50.0` có thể cho giá trị gần nhau **khi giới hạn hiệu dụng thật sự là 1Gi**, nhưng về bản chất khác nhau: `-Xmx` là số cố định, còn percentage sẽ thay đổi theo memory mà JVM thấy. Khi đã khai báo `-Xmx` rõ ràng, giá trị max heap cố định ấy thường chi phối thay vì tỷ lệ `MaxRAMPercentage`.

Đừng chọn tỷ lệ 50% chỉ vì bảng này. Với ứng dụng có hàng nghìn class, nhiều thread và Netty direct buffer lớn, ngay cả 50% cũng có thể quá cao; với ứng dụng batch ít thread, 50% có thể lãng phí heap và gây GC không cần thiết.

### 5.2. Một cách chia ngân sách để lập giả thuyết

Giả sử container `1Gi`, khởi đầu với heap cap `512Mi` và lập *dự toán* (không phải số liệu được JVM cam kết):

| Nhóm | Dự toán để đo trong tải đỉnh |
| --- | ---: |
| Heap có thể tăng đến max | 512Mi |
| Metaspace/class loading | 96Mi |
| Direct buffers/NIO | 96Mi |
| Thread stacks và cấu trúc liên quan | 64Mi |
| Code cache/JIT | 64Mi |
| GC/JVM native khác | 64Mi |
| Headroom cho cache/tmpfs, dao động và sai số | 128Mi |
| **Tổng dự toán** | **1024Mi** |

Các số này chỉ minh họa **phương pháp lập ngân sách**. Có workload metaspace vượt 96Mi, hoặc direct buffers tăng mạnh ở tải đỉnh. Thread stack có reserved virtual memory không đồng nghĩa mức RSS bằng toàn bộ kích thước stack. Không thể dùng bảng để bảo đảm không OOM: phải đo trong môi trường thật, tránh cộng trùng phần memory đã được tính ở nhiều metric.

### 5.3. Khi giới hạn thay đổi do môi trường

Nếu Deployment cùng image chạy ở môi trường test `1Gi`, staging `2Gi` và production `4Gi`, dùng percentage có thể giúp heap tự co giãn theo limit. Nhưng tổng thread pool, direct memory, connection count và metaspace **không tự tăng giảm tỷ lệ chính xác như heap**.

Ví dụ tại `2Gi`, `MaxRAMPercentage=60.0` cho max heap gần `1229Mi`, còn khoảng `819Mi` để cho các khoản khác và headroom. Chỉ nên chọn 60% khi đã quan sát peak RSS/cgroup và hiệu năng thực tế.

Một workload batch có spike native lớn, cần thư viện nén, mapping file hoặc hàng nghìn thread có thể phải dùng tỷ lệ thấp hơn. Với Kubernetes HPA hoặc VPA, cũng cần kiểm tra thay đổi limit có làm hành vi heap/GC biến động ngoài dự kiến không.

## 6. Các tùy chọn JVM thường dùng

| Tùy chọn HotSpot | Điều khiển | Cách dùng và lưu ý |
| --- | --- | --- |
| `-Xmx512m` | Giới hạn heap tối đa tuyệt đối. | Dễ dự đoán trong một cấu hình; cần chỉnh khi thay container limit. |
| `-Xms256m` | Heap ban đầu/mức tối thiểu theo cơ chế JVM. | `Xms` quá lớn có thể tăng footprint đầu kỳ; quá nhỏ có thể gây nhiều lần mở rộng heap. |
| `-XX:MaxRAMPercentage=50.0` | Tính max heap theo RAM hiệu dụng JVM nhìn thấy. | Không bảo vệ non-heap; phải xác minh container awareness và flag cuối cùng. |
| `-XX:InitialRAMPercentage=20.0` | Tính heap khởi đầu theo tỷ lệ RAM hiệu dụng. | Tác động startup/GC; cần đo cùng workload. |
| `-XX:MinRAMPercentage` | Chính sách heap theo phần trăm cho trường hợp giới hạn bộ nhớ nhỏ. | Tên dễ gây hiểu nhầm: không đơn giản là “min heap”; xem đúng tài liệu HotSpot version. |
| `-XX:MaxDirectMemorySize=128m` | Giới hạn nhóm direct buffer được HotSpot quản lý. | Không giới hạn mọi JNI/native allocation; có thể gây OOME Direct buffer memory nếu quá thấp. |
| `-XX:MaxMetaspaceSize=...` | Trần metaspace. | Chỉ cân nhắc nếu có số đo rõ; trần quá thấp gây OOME Metaspace. |
| `-Xss...` | Kích thước stack Java thread. | Điều chỉnh cẩn thận, cần kiểm tra deep recursion và `StackOverflowError`. |
| `-XX:ReservedCodeCacheSize=...` | Vùng code cache cho JIT. | Giới hạn quá nhỏ có thể ảnh hưởng biên dịch và throughput. |
| `-XX:+UseContainerSupport` | Sử dụng thông tin container, nếu JVM hỗ trợ. | Thường bật mặc định trên HotSpot mới; phải kiểm tra bản runtime, cgroup. |
| `-XX:+ExitOnOutOfMemoryError` | Thoát JVM khi xảy ra `OutOfMemoryError` được JVM xử lý. | Có thể giúp restart theo policy; **không** biến OOMKilled thành Java OOME. |
| `-XX:+HeapDumpOnOutOfMemoryError` | Tạo heap dump khi một số Java OOME xảy ra. | Cần dung lượng, quyền và bảo mật file; OOMKilled do kernel thường không tạo dump. |
| `-XX:NativeMemoryTracking=summary` | Bật NMT để chẩn đoán memory native JVM. | Tăng overhead; phải bật khi JVM khởi động, không bao phủ mọi native allocation. |

### 6.1. Cố định Xmx hay dùng tỷ lệ?

**Dùng `-Xmx` cố định** khi workload, Pod memory limit và capacity ổn định; bạn cần ngân sách rõ ràng và muốn nâng limit mà không vô tình làm heap tăng. Ví dụ `limits.memory=1Gi`, `-Xmx512m`.

**Dùng `MaxRAMPercentage`** khi cùng artifact chạy ở nhiều size container và bạn muốn heap tỷ lệ với giới hạn hiệu dụng. Ví dụ `limits.memory=1Gi`, `-XX:MaxRAMPercentage=50.0`; cần kiểm tra JDK đang đọc đúng cgroup và JVM không có `-Xmx` khác được áp bởi wrapper hoặc biến môi trường.

Tránh khai báo đồng thời nhiều nguồn flags mâu thuẫn trong Docker entrypoint, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` và command line mà không kiểm tra **effective flags**. Thứ tự và cách launcher xử lý có thể ảnh hưởng tùy chọn cuối cùng; không suy đoán chỉ từ giá trị trong manifest.

### 6.2. Có nên đặt Xms bằng Xmx?

`-Xms = -Xmx` có thể giảm việc heap mở rộng ở tải ổn định nhưng cũng khiến JVM duy trì vùng heap lớn hơn từ sớm, có khả năng tăng footprint/commit và thời gian startup. Với Pod nhỏ hoặc workload co giãn mạnh, nên cân nhắc `Xms` thấp hơn `Xmx` và đo tác động GC. Không có một quy tắc “bắt buộc Xms bằng Xmx” cho ứng dụng Kubernetes.

### 6.3. Cảnh báo về giới hạn cứng ngoài heap

Giảm `MaxDirectMemorySize`, `MaxMetaspaceSize` hoặc `Xss` chỉ nên thực hiện khi đã có bằng chứng vùng tương ứng là thủ phạm. Một giới hạn chặt có thể chuyển sự cố từ **OOMKilled do cgroup** sang **OutOfMemoryError** ngay trong ứng dụng, chưa chắc cải thiện khả dụng.

Nói cách khác, các trần memory không thay thế việc sửa memory leak, cấu hình thread pool hoặc lượng dữ liệu được ứng dụng nạp vào bộ nhớ.

## 7. Manifest minh họa cho Spring Boot trên Kubernetes

Giả sử image ứng dụng chạy **JDK 17 hoặc 21 phù hợp**, lắng nghe cổng `8080` và có Spring Boot Actuator readiness/liveness endpoints được kích hoạt. Đây là manifest **minh họa có placeholder**, không phải image thật để chạy ngay.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: app
          image: registry.example.com/team/orders-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: JAVA_TOOL_OPTIONS
              value: >-
                -XX:MaxRAMPercentage=50.0
                -XX:InitialRAMPercentage=20.0
                -XX:MaxDirectMemorySize=128m
                -XX:+ExitOnOutOfMemoryError
                -Xlog:gc*:stdout:time,level,tags
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
          resources:
            requests:
              cpu: "250m"
              memory: "768Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: shop
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Điều kiện của ví dụ:** namespace `shop` phải tồn tại; image trong `registry.example.com` chỉ là placeholder; ứng dụng phải thật sự phục vụ các endpoint Actuator và dùng phiên bản Spring Boot/JDK hiểu các flags trên. Nếu Actuator ở management port riêng hoặc đường dẫn khác, phải sửa probes tương ứng. Dấu `-Xlog` là cú pháp của JVM hiện đại, **không dùng nguyên xi cho HotSpot Java 8 cũ**.

### 7.1. Ý nghĩa từng lựa chọn

- `limits.memory=1Gi` giới hạn cgroup của **container app**; `requests.memory=768Mi` giúp scheduler dự trù, không quyết định `-Xmx`.
- `MaxRAMPercentage=50.0` tạo max heap khoảng `512Mi` khi JVM thấy limit 1Gi; phần còn lại phải đủ cho non-heap, memory khác và headroom.
- `MaxDirectMemorySize=128m` là một guard cho direct buffers, không loại bỏ việc đo native memory.
- `InitialRAMPercentage=20.0` không buộc heap commit toàn bộ max khi startup.
- `ExitOnOutOfMemoryError` hữu ích trong một số chính sách phục hồi ứng dụng, nhưng cũng khiến container restart khi JVM tự phát hiện OOME. Cần có log/metrics để tìm nguyên nhân, không xem restart tự thân là sửa lỗi.
- `startupProbe` cho phép ứng dụng có khoảng khởi động chậm trước khi liveness/readiness được đánh giá; `readinessProbe` kiểm soát backend có được nhận traffic từ Service hay không.
- `maxUnavailable=0` và `maxSurge=1` cho rollout hướng tới duy trì số Pod cũ cho tới khi Pod mới sẵn sàng, nhưng còn phụ thuộc capacity, scheduling, readiness và thời gian khởi động. Không bảo đảm không gián đoạn nếu không có tài nguyên dự phòng.

Trong môi trường thực tế, cân nhắc `securityContext`, image digest, PodDisruptionBudget, topology spread, metrics và hướng dẫn liveness của framework. **Không** dùng việc probe thất bại do GC pause làm lý do đơn giản tăng memory limit; cần xác định heap pressure/CPU throttling hoặc lỗi dependency trước.

### 7.2. Nếu muốn cố định heap

Có thể thay hai percentage flags bằng:

```yaml
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-Xms256m -Xmx512m -XX:MaxDirectMemorySize=128m"
```

Đây là **phương án thay thế**, không cộng thêm không kiểm soát vào flags cũ. Đo JVM effective flags sau startup, rồi so sánh thời gian warm-up, heap occupancy, GC pauses, throughput và peak cgroup memory.

### 7.3. Sidecar và tổng bộ nhớ Pod

Nếu Pod có sidecar proxy, log agent hoặc monitoring agent, **mỗi container** thường có requests/limits riêng. Memory usage của sidecar không nằm trong Java heap và không được `-Xmx` của container app kiểm soát. Khi lên kế hoạch capacity, cần tính **tổng requests/limits và footprint thực của các container trong Pod**, đồng thời xem cơ chế giới hạn Pod-level nếu cluster đang bật tính năng tương ứng.

## 8. Quan sát JVM và Kubernetes: theo thứ tự từ ngoài vào trong

### 8.1. Thu thập trạng thái Pod và container

```bash
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe pod POD_NAME -n shop
kubectl logs POD_NAME -n shop -c app --tail=200
kubectl logs POD_NAME -n shop -c app --previous --tail=200
kubectl get events -n shop --sort-by=.metadata.creationTimestamp

# Thông tin lần kết thúc trước của mỗi container, nếu có
kubectl get pod POD_NAME -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.lastState.terminated.reason}{"\t"}{.lastState.terminated.exitCode}{"\n"}{end}'
```

Thay `POD_NAME` bằng tên Pod thực tế. `--previous` chỉ có ý nghĩa khi container có lần chạy trước còn log; không thấy log trước không loại trừ OOM. Trong `describe pod`, xem `Last State`, `Reason`, `Exit Code`, restart count, `Events`, probes và resource limits.

Nếu Metrics Server có sẵn:

```bash
kubectl top pod -n shop
kubectl top pod -n shop --containers
```

`kubectl top` cung cấp số liệu gần hiện tại, không nhất thiết bắt được đỉnh vài giây ngay trước lần OOM. Dùng time-series metrics (ví dụ usage/working set/RSS và cgroup OOM events theo thời gian) để xem peak và tương quan với traffic, deployment, GC và startup.

### 8.2. Đọc JVM đang chạy

Trong container có JDK và công cụ `jcmd`:

```bash
# Giả sử tiến trình Java là PID 1; kiểm tra PID thực tế trước
kubectl exec -n shop POD_NAME -c app -- jcmd 1 VM.flags
kubectl exec -n shop POD_NAME -c app -- jcmd 1 GC.heap_info
kubectl exec -n shop POD_NAME -c app -- jcmd 1 VM.command_line
```

Không phải Java process nào cũng là PID 1; một số image khởi chạy qua shell/wrapper. `jcmd` có thể không có trong JRE/distroless image, hoặc không attach được do user/PID namespace/security policy. Không chỉnh image production bừa bãi để có công cụ debug; dùng môi trường staging hoặc phương án debug được phê duyệt.

Đối chiếu:

- `MaxHeapSize` với `resources.limits.memory`.
- Cấu hình runtime thực tế với giá trị `JAVA_TOOL_OPTIONS`, JVM command line, JDK vendor/version.
- Heap **used/committed/max** và GC pause/promotion; không chỉ nhìn một biểu đồ heap usage%.
- Số thread, direct buffers và memory cgroup so với heap, nhất là khi cgroup gần limit còn heap thấp.

### 8.3. Native Memory Tracking (NMT)

Để dùng NMT, thường phải khởi động JVM với:

```text
-XX:NativeMemoryTracking=summary
```

Sau đó có thể đọc:

```bash
kubectl exec -n shop POD_NAME -c app -- \
  jcmd 1 VM.native_memory summary scale=MB
```

Trong output NMT, phân biệt **reserved** (địa chỉ ảo đã đặt trước) với **committed** (bộ nhớ đã cam kết theo phân loại NMT). Đừng cộng mọi giá trị reserved rồi so trực tiếp với `limits.memory`; một lượng virtual address lớn chưa chắc đã nằm trong cgroup resident footprint.

NMT có overhead và **không theo dõi đầy đủ mọi cấp phát native ngoài HotSpot**, chẳng hạn một số JNI/third-party allocator và page cache. Dùng NMT kết hợp RSS/cgroup/metrics ứng dụng; chỉ bật trên môi trường hoặc thời điểm chẩn đoán phù hợp rồi đánh giá tác động.

### 8.4. Đọc bộ nhớ của kernel và process

Nếu container có shell, có thể xem:

```bash
# PID 1 chỉ đúng khi Java là tiến trình chính
grep -E 'VmRSS|VmSize|Threads' /proc/1/status

# Với cgroup v2 nếu được mount tại đường dẫn thông dụng
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

`VmRSS` là resident set size của process, `VmSize` là kích thước virtual memory; cả hai **khác** `max heap`. `memory.current` thể hiện usage theo cgroup bao gồm những nhóm memory mà kernel tính, có thể khác RSS vì page cache, kernel memory và nhiều tiến trình. `memory.events` (nếu có) cho thấy các bộ đếm như `oom`/`oom_kill` nhưng cần xem scope của cgroup và mốc thời gian để gắn với một sự cố cụ thể.

Nếu dùng cgroup v1, đường dẫn/tên metric khác; không hardcode một lệnh duy nhất cho mọi node. So sánh metrics từ **cùng container và cùng thời điểm**; Pod đã restart có thể làm số liệu hiện tại khác hoàn toàn đỉnh gây OOM.

### 8.5. Metrics nên theo dõi ở dashboard

| Nhóm | Metric/tín hiệu gợi ý | Câu hỏi trả lời |
| --- | --- | --- |
| Kubernetes/container | Memory usage/working set/RSS, limit, OOM kill events, restart count. | Tổng footprint có gần trần 1Gi không, có spike trước restart? |
| Java heap | Used/committed/max, old-gen occupancy, GC pause, allocation rate. | GC có thu hồi kịp? Heap cap có quá thấp so với live set? |
| Non-heap/native | Metaspace, code cache, direct/mapped buffers, NMT committed theo nhóm. | Bộ nhớ ngoài heap tăng do vùng nào? |
| Threads | Live thread count, thread pool queue, thread stack, native thread creation failures. | Có thread leak, quá nhiều concurrency hoặc pool thiếu giới hạn? |
| CPU | CPU usage, throttling, GC CPU, request latency. | GC lâu do CPU quota/throttling hay do heap? |
| Workload | RPS, concurrent requests, queue depth, response size, cache size. | Bộ nhớ tăng theo tải hay theo thời gian dù tải không đổi? |
| Service availability | Readiness, liveness/startup failures, backend endpoints, error rate. | Gián đoạn do restart, rollout, probe hay thiếu replica Ready? |

Không dùng `container_memory_working_set_bytes` làm phép thay thế tuyệt đối cho bộ đếm dùng để kích hoạt cgroup OOM. Đây là metric hữu ích cho xu hướng nhưng thuật toán và hạng mục memory khác với total cgroup usage.

## 9. Phân biệt các loại lỗi bộ nhớ

| Dấu hiệu | Lỗi nhiều khả năng | Chứng cứ/động tác ưu tiên |
| --- | --- | --- |
| `lastState.terminated.reason=OOMKilled`; có thể exit `137` | Cgroup/kernel OOM kill do footprint vượt khả năng chịu tải. | Xem `limit`, memory usage/peak/OOM event, native vs heap, traffic, page cache, sidecar. |
| Log `java.lang.OutOfMemoryError: Java heap space` | Heap không đủ cho live objects hoặc có memory leak/large allocation. | Heap metrics, GC logs, heap dump khi an toàn, leak/retention, xem `-Xmx`. |
| Log `OutOfMemoryError: GC overhead limit exceeded` (nếu JVM dùng cơ chế này) | Phần lớn thời gian GC, rất ít memory được thu hồi. | GC logs, live set, heap sizing và logic giữ object. |
| Log `OutOfMemoryError: Metaspace` | Metadata class/class-loader vượt vùng khả dụng hoặc cap. | Class loader count, metaspace metrics/NMT, cap và class-loader leak. |
| Log `OutOfMemoryError: Direct buffer memory` | Direct buffer allocation vượt giới hạn JVM/quy mô khả dụng. | Direct/mapped buffer metrics, Netty leak detector/allocator, connection/buffer pool. |
| `unable to create native thread` | JVM/OS không tạo được thread do memory, `pids` limit hoặc giới hạn hệ thống. | Thread count, `-Xss`, process/pids limits, thread pool và native footprint. |
| Pod Ready chuyển false, liveness restart nhưng không có OOM | Probe timeout, GC pause/CPU throttling, startup chậm hoặc dependency. | Events, probe endpoint, startup/readiness/liveness, GC & CPU metrics. |
| Exit code `143` sau rollout/drain | Thường là tiến trình nhận `SIGTERM`. | Xem event rollout/eviction và lifecycle; không tự kết luận là OOM. |

Một ứng dụng có thể gặp **nhiều lỗi đồng thời**: heap quá nhỏ dẫn tới GC dày đặc, liveness timeout gây restart; hoặc heap vừa phải nhưng native leak làm kernel OOM kill. Cần phân tích theo timeline, không chọn một nhãn “thiếu RAM” rồi chỉ tăng `limits.memory`.

### 9.1. Kịch bản: heap thấp nhưng container vẫn OOMKilled

**Hiện trạng:** `limits.memory=1Gi`, `-Xmx512m`. Heap used trong dashboard chỉ `300Mi` khi Pod đột ngột restart với `OOMKilled`.

**Giả thuyết:** direct buffers/native allocation/thread stacks, mmap, page cache hoặc dữ liệu trên memory-backed volume tăng mạnh; có thể metric heap trước sự cố không bắt được spike.

**Điều tra:** Đối chiếu peak cgroup usage, RSS, NMT, direct buffer pool, thread count, `memory.events` và biểu đồ load. Nếu nhiều thread do pool không giới hạn hoặc Netty leak, điều chỉnh chính nguyên nhân thay vì hạ `Xmx` vô căn cứ.

### 9.2. Kịch bản: không OOMKilled nhưng latency tăng cao

**Hiện trạng:** Container `2Gi` nhưng JVM bị ghim `-Xmx256m`. Heap gần đầy, GC liên tục, P99 latency tăng, readiness đôi lúc thất bại.

**Giả thuyết:** Heap cap quá thấp so với live set hoặc có object leak.

**Điều tra:** GC log, allocated bytes/sec, old-gen after GC, request sizes, cache, heap dump (bảo vệ dữ liệu nhạy cảm). Nếu live set hợp lý và native headroom đủ, tăng heap **có kiểm soát** có thể cải thiện throughput/latency. Nếu leak, tăng heap chỉ kéo dài thời gian trước sự cố.

### 9.3. Kịch bản: restart sau thay đổi version JDK

**Hiện trạng:** Cùng manifest `1Gi` và `MaxRAMPercentage=60.0` chạy tốt với image cũ, nhưng image mới bị OOMKilled hoặc có effective max heap khác.

**Giả thuyết:** Thay JDK vendor/patch, cgroup support, GC collector, native memory footprint, base image, JVM flags hoặc thread model.

**Điều tra:** So `java -version`, `VM.flags`, cgroup version, NMT, direct memory và memory metrics trên cả hai image dưới cùng tải. Đừng mặc định sự khác biệt là “lỗi Kubernetes”; cũng đừng giữ mãi một JDK cũ không được vá chỉ vì cấu hình bộ nhớ trước đó tình cờ hoạt động.

### 9.4. Kịch bản: sidecar làm Pod thiếu capacity

**Hiện trạng:** Container app có limit `1Gi` nhưng Pod còn chứa sidecar proxy `256Mi`, log agent `256Mi`; scheduler chỉ thấy requests nhỏ, node bị quá tải.

**Phân tích:** Heap app chỉ tính theo giới hạn container app; Pod có thêm tiêu thụ của các container khác. Tổng requests thấp so với peak có thể dẫn tới node memory pressure, eviction hoặc thiếu headroom khi có nhiều Pod đồng thời.

**Hướng xử lý:** Xác định limits/requests từng container, peak node/Pod, QoS và topology. Điều chỉnh resource planning toàn Pod/node, không chỉ một flag `-Xmx`.

## 10. Quy trình tuning an toàn: một thay đổi, một bằng chứng

### Bước 1: Lập baseline trước thay đổi

Ghi JDK vendor/version, Kubernetes manifest, resource requests/limits, replicas, heap flags, JVM GC, workload load profile và p95/p99 latency. Lấy memory usage/peak, OOM count, GC logs, native/non-heap measurements và số thread. Thu thập cả khi Pod vừa khởi động và khi tải lớn.

```bash
kubectl get deployment orders-api -n shop -o yaml
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe deployment orders-api -n shop
kubectl top pod -n shop --containers
```

Đừng chỉ xem mức dùng tại một thời điểm. Cần ghi nhận thời gian xảy ra restart so với rollout, spike traffic, batch job, GC pause và dependency.

### Bước 2: Chọn giả thuyết theo nhóm lỗi

Nếu là `Java heap space` và heap after-GC liên tục gần `Xmx`, điều tra object retention rồi mới tăng heap. Nếu là `OOMKilled` nhưng heap thấp, đo native/cgroup, không đổ lỗi cho GC. Nếu là `Metaspace`, kiểm tra class loading. Nếu là `Direct buffer memory`, kiểm tra framework và direct buffer allocation. Nếu là timeout probe, kiểm tra startup/GC/CPU/dependency.

### Bước 3: Tính lại ngân sách

Đối với container limit `L`, chọn `heap cap H` sao cho:

```text
H + native peak + other accounted memory + headroom <= L
```

Ví dụ `L=1Gi` và native+khác đo được có peak khoảng `360Mi` ở tải đại diện, một heap cap `512Mi` để lại khoảng `152Mi` về mặt tính toán. Con số này vẫn phải được kiểm chứng với peak thực, các hạng mục bị bỏ sót, biến động workload và measurement overhead. Nếu peak native tăng bất thường khi tải nhân đôi, ngân sách có thể không còn phù hợp.

### Bước 4: Thử trên môi trường đại diện

Giữ cố định JDK/image/traffic pattern khi so sánh flag. Thử lần lượt:

- Thay `MaxRAMPercentage` hoặc `-Xmx` nhưng không đổi cùng lúc limits và thread pool nếu không cần.
- Đo heap after-GC, GC pause, allocation rate, native footprint, RSS/cgroup peak và latency.
- Kiểm tra probes, khởi động, stress test với concurrent connections/large payloads và graceful shutdown.
- Lặp lại với tải xấu nhất dự kiến, không chỉ startup idle.

Nếu chỉ tăng `limits.memory` mà không nâng `requests.memory` phù hợp với peak, scheduler có thể đặt quá nhiều Pod trên node; cần cân nhắc availability/QoS và capacity toàn cluster.

### Bước 5: Rollout theo wave, theo dõi và sẵn sàng rollback

Tạo một thay đổi cấu hình được quản lý bằng GitOps/IaC hoặc quy trình rollout của nhóm. Dùng canary/nhóm replica nhỏ nếu hệ thống hỗ trợ. Theo dõi:

```bash
kubectl rollout status deployment/orders-api -n shop
kubectl get pods -n shop -l app=orders-api -o wide
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders-api
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Kiểm tra Pod mới Ready và được Service chọn trước khi loại Pod cũ; đủ node capacity để chạy `maxSurge`; số lỗi 5xx, GC pause, memory peak và OOM count không tăng. Nếu có biến cố, rollback qua **bản cấu hình ứng dụng đã kiểm thử** theo quy trình tổ chức, không chỉnh nhiều flag sống trong production để “thử vận may”.

### Bước 6: Duy trì cảnh báo và tài liệu hóa

Ghi lại ngưỡng cảnh báo dựa trên peak memory/limit, restart và OOMKilled, heap pressure, GC latency, native memory, thread count và tình trạng Service endpoints. Theo dõi khi nâng Java, Spring Boot, Netty, GC hoặc chuyển cgroup/OS/runtime; các thay đổi này có thể thay footprint dù resource manifest không đổi.

## 11. Bài thực hành tính ngân sách và chẩn đoán

### Bài A: Chọn heap với container 1Gi

Deployment có `limits.memory=1Gi`, `requests.memory=512Mi` và cấu hình `-Xmx1024m`. Dưới tải, metaspace/direct/thread/native chiếm thêm khoảng `280Mi`.

**Câu hỏi:** Vì sao rủi ro OOMKilled lớn? Thử hai cấu hình heap nào để bắt đầu đo?

**Đáp án định hướng:** Heap max có thể chạm `1024Mi`, còn native khoảng `280Mi`, tổng có thể vượt `1Gi` (chưa kể khoản khác). Có thể bắt đầu thử `-Xmx512m` hoặc `MaxRAMPercentage=50.0` khi container awareness đã được kiểm chứng, đo peak heap/native/GC và tăng requests nếu scheduling cần. Đây là **điểm thử**, không phải lời hứa không OOM.

### Bài B: OOMKilled nhưng không có Java OOME

Pod chạy JDK 21, memory limit `768Mi`, heap cap `384Mi`. Lúc container chết, `Reason=OOMKilled`, `ExitCode=137`; heap graph trước đó chỉ lên `220Mi`.

**Câu hỏi:** Tại sao không nên kết luận heap leak? Hãy nêu ít nhất bốn bằng chứng phải xem.

**Đáp án định hướng:** OOM do cgroup xét tổng memory; cần đo cgroup peak/`memory.events`, RSS, NMT/native buffers, direct memory và thread count; kiểm tra page cache/tmpfs, tải mạng và thời điểm metric. Heap thấp không loại trừ native leak hoặc spike bị metrics bỏ lỡ.

### Bài C: Chọn phần trăm hay Xmx cố định

Một image Java chạy ở hai môi trường:

| Môi trường | Container limit | Cấu hình |
| --- | --- | --- |
| Test | `1Gi` | `MaxRAMPercentage=50.0` |
| Production | `2Gi` | `MaxRAMPercentage=50.0` |

**Câu hỏi:** Heap cap lý thuyết ở từng môi trường là bao nhiêu? Phải đo thêm gì?

**Đáp án:** Xấp xỉ `512Mi` và `1024Mi` khi JVM nhìn thấy đúng các giới hạn trên. Cần kiểm tra JDK/cgroup, effective `MaxHeapSize`, native footprint, direct memory/thread pools, GC và peak container usage; non-heap không nhất thiết thay đổi tuyến tính theo limit.

### Bài D: Tìm nguyên nhân tạo thread thất bại

Ứng dụng không có `Java heap space` nhưng log xuất hiện `unable to create native thread`. Memory limit chưa chạm hẳn; thread count tăng dần qua nhiều giờ.

**Câu hỏi:** Có nên tăng `-Xmx`? Nhóm điều tra nào phù hợp?

**Đáp án định hướng:** Không ưu tiên tăng heap, vì lỗi liên quan tạo native thread; xem thread dump/number, thread pool, stack size, `pids` cgroup/ulimit, native memory và khả năng leak thread. Tăng heap có thể còn làm **giảm** headroom dành cho stacks.

### Bài E: Probes sau khi thay đổi GC

Sau khi tăng heap và đổi JDK, ứng dụng khởi động mất 75 giây, nhưng liveness probe bắt đầu kiểm tra và restart container sau 30 giây. Không có `OOMKilled`.

**Câu hỏi:** Cấu hình nào cần được xem trước, và vì sao?

**Đáp án định hướng:** Xem startupProbe, readiness/liveness thresholds, log startup và GC/CPU throttling. Cần đủ startup budget để ứng dụng hoàn tất khởi tạo; readiness chỉ cho phép nhận traffic khi sẵn sàng. Không dùng tăng memory limit làm lời giải mặc định cho restart do probe.

## 12. Checklist triển khai Java trong container

- [ ] Xác nhận **JDK vendor/version/patch**, cgroup v1/v2 và `UseContainerSupport` thực tế.
- [ ] Đọc `requests.memory`, `limits.memory` và resource limits của **mọi container** trong Pod.
- [ ] Kiểm chứng `MaxHeapSize` effective thay vì suy từ `JAVA_TOOL_OPTIONS` hay phần trăm trên giấy.
- [ ] Chừa ngân sách cho metaspace, code cache, thread stacks, direct buffers, GC/JNI và cache/tmpfs.
- [ ] Hiểu `-Xmx` là trần heap, **không** phải trần RSS hay cgroup memory.
- [ ] Xác định có sử dụng Netty/NIO, off-heap cache, file mapping, thư viện native hoặc thread pool lớn không.
- [ ] Với OOM, đối chiếu `reason=OOMKilled`, Java OOME, exit code, logs trước đó và metrics theo thời gian.
- [ ] Dùng GC logs, heap metrics, NMT (khi có kế hoạch), RSS và cgroup events để tìm đúng nhóm bộ nhớ.
- [ ] Đánh giá startup/readiness/liveness probe, CPU quota/throttling và hành vi rolling update.
- [ ] Điều chỉnh flags/limits/requests có kiểm soát, test tải đỉnh và xác nhận khả năng scheduling trước rollout.
- [ ] Theo dõi error rate, latency, restart, OOM count, heap after-GC, direct memory, metaspace và thread count.
- [ ] Bảo vệ heap dump/log chẩn đoán như dữ liệu nhạy cảm; có retention, quota và quyền đọc phù hợp.
- [ ] Đánh giá lại khi nâng JDK, container base image, framework, GC hoặc chuyển hệ điều hành/cgroup.

## 13. Tài liệu tham khảo

- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): `requests`, `limits`, memory accounting và hành vi resource management.
- [Kubernetes — Assign Memory Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/): cách khai báo memory request/limit và quan sát OOM.
- [Oracle JDK 21 — java launcher documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): các tùy chọn HotSpot, heap sizing và chẩn đoán phù hợp với JDK 21.
- [Oracle JDK 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html): công cụ theo dõi bộ nhớ native của JVM; tham chiếu kỹ thuật và giới hạn của NMT.

**Ghi nhớ:** Kubernetes giới hạn **bộ nhớ container**, còn `-Xmx` giới hạn **Java heap**. Một JVM nhận biết cgroup có thể chọn heap theo phần trăm memory limit, nhưng ứng dụng vẫn tiêu thụ metaspace, stacks, direct buffers và nhiều vùng ngoài heap. Cấu hình đáng tin cậy phải dựa trên **tổng ngân sách bộ nhớ, số đo thực tế dưới tải và quy trình rollout an toàn**, không phải một tỷ lệ heap cố định hay một lần chạy thử không bị OOM.
