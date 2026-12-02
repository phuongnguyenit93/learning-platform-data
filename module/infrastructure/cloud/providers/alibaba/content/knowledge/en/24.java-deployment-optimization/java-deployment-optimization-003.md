# Cấu hình JVM theo CPU và memory limit của container

## 1. Bài toán khi đưa Java lên container

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud qua mạng VPC, ECS, OSS, cơ sở dữ liệu, container và các dịch vụ tích hợp. Ở chương **Triển khai và tối ưu ứng dụng Java**, việc hiểu **JVM nhìn thấy tài nguyên CPU và RAM của container như thế nào** là điều kiện quan trọng trước khi tối ưu độ trễ, throughput và chi phí trên **Container Service for Kubernetes (ACK)**.

Hãy xét dịch vụ Spring Boot xử lý đơn hàng chạy trong một Pod trên ACK. Node ECS có 16 vCPU và 64 GiB RAM, nhưng **container Java** được cấu hình `limits.cpu: 1500m` và `limits.memory: 1Gi`. Nếu JVM hoặc thư viện ứng dụng cấp phát theo tài nguyên của **node** thay vì giới hạn container, ứng dụng có thể tạo quá nhiều GC threads, executor threads hoặc đặt heap quá lớn. Hậu quả thường gặp là CPU throttling, độ trễ tăng, container bị `OOMKilled` và Kubernetes liên tục khởi động lại Pod.

Bài học hướng dẫn:

- Phân biệt `requests` và `limits` của Kubernetes, cách Linux cgroups cưỡng chế tài nguyên.
- Kiểm tra JVM container-aware (JDK 17/21 là phạm vi chính) có nhận đúng giới hạn CPU/RAM không.
- Chọn `-XX:MaxRAMPercentage`, `-Xmx`, `-Xms`, giới hạn bộ nhớ native và số luồng hợp lý.
- Đặt CPU limit phù hợp với GC và thread pools; nhận biết CPU throttling.
- Viết Deployment YAML cho Java trên ACK, kiểm tra giá trị thực bên trong container.
- Phân biệt Java `OutOfMemoryError` với kernel/cgroup OOM kill; dùng metrics, GC logs và Native Memory Tracking.
- Xây dựng quy trình load test, tối ưu và triển khai cuốn chiếu có thể lặp lại.

Ví dụ dùng **OpenJDK/HotSpot 17 hoặc 21 trên Linux** và cú pháp Kubernetes thông dụng. Với JDK 8, Java distribution khác, architecture khác hoặc cgroup v1/v2 khác nhau, cần kiểm chứng phiên bản và khả năng nhận diện container thực tế; không sao chép máy móc kết quả từ một phiên bản sang phiên bản khác.

## 2. Hiểu đúng CPU request, CPU limit, memory request, memory limit

Kubernetes cung cấp hai nhóm tài nguyên cho mỗi container:

| Thuộc tính | Ảnh hưởng chính | Ví dụ |
| --- | --- | --- |
| `requests.cpu` | Scheduler dùng để bố trí Pod; khi tranh chấp CPU, request thường ảnh hưởng trọng số chia CPU. | `500m` tương đương **0,5 CPU** được yêu cầu. |
| `limits.cpu` | Giới hạn thời gian CPU bằng cơ chế quota/throttling; ứng dụng tiếp tục chạy nhưng có thể chậm hơn. | `1500m` tương đương hạn mức **1,5 CPU**. |
| `requests.memory` | Scheduler dùng để đặt Pod; ảnh hưởng xử lý áp lực bộ nhớ và QoS. | `512Mi` RAM được yêu cầu. |
| `limits.memory` | Giới hạn mức sử dụng bộ nhớ của cgroup/container; khi vượt trong điều kiện thích hợp có thể bị kernel OOM kill. | `1Gi` tương đương **1.024 MiB**. |

**CPU không giống RAM:** khi vượt `limits.cpu`, Linux thường *throttle* container; khi vượt `limits.memory`, quá trình cấp phát có thể dẫn đến **OOM kill**. Việc đặt memory request thấp không tự làm JVM giới hạn heap ở request; thông thường giới hạn bộ nhớ mà JVM có thể quan sát là **memory limit** của cgroup. Nếu limit không đặt, hệ thống có thể sử dụng tài nguyên của node hoặc mức giới hạn do namespace/runtime áp đặt, cần kiểm tra thực tế.

Đơn vị quan trọng:

- `1 CPU = 1000m`. Ví dụ `250m = 0,25 CPU`; đây là tỷ lệ thời gian CPU theo quota, **không** đồng nghĩa ứng dụng chỉ chạy trên 1/4 lõi vật lý duy nhất.
- `1Gi = 1.024Mi = 1.073.741.824 byte`. `1G` và `1Gi` là hai cách biểu diễn khác nhau; tránh nhầm khi tính heap.
- `resources` trong Pod áp dụng **theo từng container**. Một Pod có Java container và service-mesh sidecar cần budget riêng cho từng container, đồng thời tính tổng tài nguyên để scheduler và node đủ sức chứa.

Ví dụ:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1500m"
    memory: "1Gi"
```

Khi nhiều Pod cùng chạy, scheduler dựa trên request để sắp xếp; container có thể dùng hơn request trong giới hạn cho phép. Limit phải được chọn cùng với mục tiêu độ trễ và rủi ro cạn tài nguyên, không chỉ theo khả năng “ứng dụng có khởi động được hay không”.

```mermaid
flowchart LR
    A["Deployment trên ACK<br/>requests / limits"] --> B["Kubelet + container runtime"]
    B --> C["Linux cgroups<br/>CPU quota / memory limit"]
    C --> D["JVM container-aware<br/>heap + CPU ergonomics"]
    D --> E["GC / JIT / threads / heap"]
    D --> F["Spring Boot và thư viện<br/>pool, buffers, cache"]
    E --> G["CPU & memory thực tế"]
    F --> G
    G --> H["Kubernetes metrics<br/>GC logs / NMT"]
```

## 3. JVM có tự nhìn thấy giới hạn container không?

### 3.1. Container awareness

Trên các bản HotSpot hiện đại, `-XX:+UseContainerSupport` được bật mặc định. JVM có thể phát hiện bộ nhớ và số CPU khả dụng trong container Linux, rồi dùng thông tin này để tính heap mặc định và kích thước một số nhóm luồng GC/JIT.

| JDK/JVM | Ghi chú thực hành |
| --- | --- |
| OpenJDK/HotSpot 17 và 21 còn được hỗ trợ | Thường bật container support mặc định; cần kiểm tra bản cập nhật và hỗ trợ cgroup v1/v2 của **image cụ thể**. |
| OpenJDK/HotSpot 11 còn được hỗ trợ | Có container support, nhưng các bản cập nhật/cgroup có thể khác đời mới. |
| Java 8 | Hỗ trợ container được bổ sung ở các bản 8u mới hơn (thường nhắc mốc 8u191); nhà phát hành/JVM build có thể khác, phải kiểm tra thực tế. |
| JVM khác HotSpot hoặc image đóng gói riêng | Không giả định chấp nhận mọi flag `-XX` hay cho kết quả tương tự; đọc hướng dẫn vendor. |

Tính năng nhận diện container **không** có nghĩa JVM tự giới hạn mọi vùng nhớ native, cũng không có nghĩa tất cả thread pool của framework tự điều chỉnh đúng khi workload thay đổi. Cần đo cả ứng dụng và cgroup.

### 3.2. Xem tài nguyên JVM nhận được

Chạy **trong đúng container/image, cùng JDK và cùng resource limits** với môi trường triển khai:

```bash
java -version

# OpenJDK/HotSpot hiện đại: in cấu hình hệ thống/container.
java -XshowSettings:system -version

# Đọc các cờ JVM hiện hành và giá trị cuối cùng do JVM quyết định.
java -XX:+PrintFlagsFinal -version 2>&1 | grep -E \
  'UseContainerSupport|MaxRAMPercentage|InitialRAMPercentage|MaxHeapSize|ActiveProcessorCount'

# Khi cần chẩn đoán cgroup sâu hơn, bật trace tạm thời:
java -Xlog:os+container=trace -version
```

Với ứng dụng đang chạy, một đoạn Java thuần giúp đối chiếu `availableProcessors` và giới hạn heap mà ứng dụng **thực sự** nhìn thấy:

```java
public final class RuntimeSizing {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        long mib = 1024L * 1024L;

        System.out.println("Available processors: "
                + runtime.availableProcessors());
        System.out.println("Maximum heap (MiB): "
                + runtime.maxMemory() / mib);
        System.out.println("Currently allocated heap (MiB): "
                + runtime.totalMemory() / mib);
        System.out.println("Free within allocated heap (MiB): "
                + runtime.freeMemory() / mib);
    }
}
```

**Không nhầm `maxMemory()` với tổng RAM của container:** nó biểu thị trần heap Java, không bao gồm metaspace, thread stacks, direct buffers hay vùng nhớ native khác. Tương tự, `availableProcessors()` là số CPU JVM báo cho mã Java, không đo mức CPU thực tế mà ứng dụng tiêu thụ.

### 3.3. Kiểm tra cgroup mà không phụ thuộc JVM

Trong container Linux dùng **cgroup v2**, có thể kiểm tra (đường dẫn tùy mount/layout runtime):

```bash
# cgroup v2: ví dụ "150000 100000" = quota 1,5 CPU.
cat /sys/fs/cgroup/cpu.max

# Bộ nhớ giới hạn và mức đang dùng, theo byte.
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current

# Thống kê các lần CPU bị throttle.
cat /sys/fs/cgroup/cpu.stat

# Theo dõi sự kiện OOM/OOM kill của cgroup.
cat /sys/fs/cgroup/memory.events
```

Với **cgroup v1**, đường dẫn phổ biến lần lượt là `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `memory.limit_in_bytes` và `memory.usage_in_bytes` dưới những mount riêng cho controller CPU/memory; vị trí thực tế còn tùy container runtime. Trên v2, chuỗi `max` trong `memory.max` hoặc phần quota của `cpu.max` cho biết **không có giới hạn trực tiếp ở tầng cgroup đó**; vẫn có thể tồn tại quota từ cgroup cha. Đừng áp đặt một đường dẫn cố định trên mọi node ACK.

Nếu JVM báo heap theo RAM node thay vì limit, kiểm tra JDK build, các cờ tắt container support, cgroup mount, phiên bản runtime và xem có flag `-Xmx`/`-XX:MaxRAM` can thiệp hay không.

## 4. Chia ngân sách bộ nhớ: heap chỉ là một phần của RSS

Một container Java dùng nhiều loại bộ nhớ:

| Thành phần | Chức năng | Flag/điểm quan sát |
| --- | --- | --- |
| **Java heap** | Object và mảng Java do GC quản lý. | `-Xms`, `-Xmx`, `-XX:InitialRAMPercentage`, `-XX:MaxRAMPercentage`; `jvm.memory.used`. |
| **Metaspace/class metadata** | Metadata lớp; tăng với số class, framework, classloader. | `-XX:MaxMetaspaceSize` nếu thật sự cần; NMT `Class` / `Metaspace`. |
| **Code cache/JIT** | Mã máy do JIT biên dịch và dữ liệu liên quan. | `-XX:ReservedCodeCacheSize`; JFR/NMT, compiler metrics. |
| **Thread stacks** | Stack cho Java/native threads; tăng theo số thread và mức sử dụng stack thực tế. | `-Xss`, số thread, NMT `Thread`; không giả định mỗi stack được commit đầy đủ ngay. |
| **Direct/off-heap buffers** | NIO/Netty, bộ đệm mạng, I/O, compression. | `-XX:MaxDirectMemorySize` **chỉ giới hạn nhóm direct buffer liên quan**, không phải mọi native allocation. |
| **GC/JVM runtime/JNI/libc** | Cấu trúc GC, thư viện native, malloc arenas, TLS, agents. | NMT theo phạm vi nó hỗ trợ; native profiling khi cần. |
| **Memory được tính vào cgroup ngoài JVM** | Page cache, tmpfs `emptyDir`, các tiến trình khác trong cùng container. | `memory.current`, `container_memory_working_set_bytes`/RSS theo hệ giám sát. |

Vì vậy:

```text
Sử dụng bộ nhớ container (khái quát)
  ≈ heap đã commit/chạm trang
  + native/off-heap được dùng
  + bộ nhớ các tiến trình khác
  + page cache / tmpfs được tính vào cgroup

Số liệu đo thực tế phụ thuộc kernel, cgroup và cách metric tính cache/shared pages.
```

**`-Xmx` là trần heap, không phải trần RAM của container.** Ví dụ `limits.memory=1Gi` và `-Xmx1g` có thể dẫn đến OOM kill ngay khi JVM dùng thêm bộ nhớ native. Một Java process có thể bị OOM kill dù `jvm_memory_used_bytes` cho heap chưa đầy.

### 4.1. Ví dụ tính ngân sách cho container 1Gi

Giả sử container chỉ chứa một ứng dụng Spring Boot, `limits.memory: "1Gi"`. Chọn thử `-XX:MaxRAMPercentage=55.0`:

```text
Container memory limit = 1024 MiB
Heap tối đa theo tỷ lệ tham khảo ≈ 1024 × 55% = 563,2 MiB
Phần còn lại để đáp ứng native + cache + headroom ≈ 460,8 MiB
```

Lượng **460,8 MiB** còn lại **không phải “RAM trống chắc chắn”**: metaspace, thread stacks, JIT, NIO buffers, JNI, agents, GC native và các phần được tính vào cgroup đều lấy từ đó. Ví dụ mô hình ngân sách ban đầu (chỉ là **mục tiêu đo đạc**, không phải các mức trần được JVM tự áp):

| Khoản dự trù | Dự toán minh họa |
| --- | ---: |
| Heap tối đa | ~563 MiB |
| Metaspace/class metadata | ~90 MiB |
| Code cache/JIT | ~50 MiB |
| Thread stacks | ~48 MiB |
| Direct buffers và native I/O | ~100 MiB |
| Phần native khác, libc, GC và cache | ~100 MiB |
| Khoảng đệm vận hành còn lại | ~73 MiB |
| **Tổng** | **1.024 MiB** |

Các giá trị trên không bảo đảm ứng dụng thực tế phù hợp 1Gi. Một ứng dụng có nhiều thư viện Spring, Netty, bộ nhớ native hoặc thread nhiều có thể cần heap nhỏ hơn hay limit lớn hơn. Một **headroom khoảng 7%** theo bảng này tương đối chật với workload dao động mạnh; cần kiểm chứng đỉnh sử dụng qua load test và có thể nâng headroom. Nếu đỉnh RSS/cgroup gần limit, **giảm heap** chỉ là một trong các phương án; phải xác định thành phần nào đang tăng.

## 5. Chọn flag heap phù hợp giới hạn container

### 5.1. Cách A: tính heap theo phần trăm tài nguyên container

Phù hợp khi cùng một image chạy ở nhiều môi trường có mức RAM khác nhau:

```bash
java \
  -XX:+UseContainerSupport \
  -XX:InitialRAMPercentage=15.0 \
  -XX:MaxRAMPercentage=55.0 \
  -XX:+ExitOnOutOfMemoryError \
  -jar app.jar
```

- `-XX:MaxRAMPercentage=55.0` yêu cầu JVM tính heap tối đa theo 55% lượng memory dùng cho ergonomic sizing (thường là giới hạn cgroup khi container-aware hoạt động). Đây là **mức khởi đầu minh họa**, không phải khuyến cáo cố định.
- `-XX:InitialRAMPercentage=15.0` đặt điểm khởi tạo heap theo tỷ lệ; giúp giảm dung lượng heap ban đầu với service nhỏ. Giá trị thực có thể chịu ảnh hưởng bởi ergonomic JVM.
- `-XX:+ExitOnOutOfMemoryError` yêu cầu tiến trình thoát khi JVM ném `OutOfMemoryError`, để hệ thống orchestration nhận biết và khởi động lại theo chính sách. **Nó không can thiệp được khi kernel SIGKILL container vì cgroup OOM.**
- `-XX:+UseContainerSupport` vốn mặc định bật trên HotSpot 17/21, viết rõ để thể hiện ý định cấu hình; cần kiểm tra flag có hỗ trợ trong JDK thực.

**Giới hạn:** đặt `-Xmx` rõ ràng cùng với `MaxRAMPercentage` khiến việc chọn heap tối đa phụ thuộc thứ tự/quy tắc flag; không nên trộn hai chiến lược mà không xác minh `MaxHeapSize` thực tế. Nếu đã dùng `-Xmx` cố định, `MaxRAMPercentage` không còn đóng vai trò xác định trần heap như dự kiến.

### 5.2. Cách B: cố định heap sau khi đã đo

Phù hợp với container có limit ổn định và workload đã được profile:

```bash
java -Xms256m -Xmx512m -XX:+ExitOnOutOfMemoryError -jar app.jar
```

`-Xms256m` đặt heap ban đầu, `-Xmx512m` là trần heap (đơn vị JVM `m` thường tính theo lũy thừa 2). Cần chừa RAM cho native và overhead như ở phần trước. Dùng `-Xms` sát `-Xmx` có thể phù hợp với workload ổn định, tránh mở rộng heap; đổi lại tăng memory footprint khởi đầu và giảm cơ hội tiết kiệm RAM khi tải thấp. Kiểm tra `Runtime.maxMemory()` thay vì suy từ tên cờ.

### 5.3. Khi nào cần giới hạn off-heap?

Nếu số liệu cho thấy direct buffer tăng mạnh, có thể thử:

```bash
-XX:MaxDirectMemorySize=128m
```

Giới hạn này ảnh hưởng các direct buffer do JVM kiểm soát, có thể khiến ứng dụng ném lỗi cấp phát bộ nhớ trực tiếp khi tải tăng. Nó không hạn chế toàn bộ JNI/native malloc, không thay thế đo RSS và có thể gây lỗi Netty/NIO nếu đặt quá thấp. Chỉ đặt sau khi đã xác định mức dùng và kiểm thử peak throughput.

`-XX:MaxMetaspaceSize` cũng có thể áp trần metadata lớp, nhưng áp quá thấp có thể gây `OutOfMemoryError: Metaspace`. Không áp cứng chỉ để “đảm bảo tổng native memory” khi chưa đo; thêm các flag đó phải có test về class loading và tải thực.

### 5.4. Giới hạn bộ nhớ trong vận hành thực tế

- GC chọn theo môi trường/JDK và workload (JDK 17/21 thường dùng G1 trong nhiều cấu hình server, nhưng có thể chọn collector khác trong container nhỏ). Kiểm tra `-XX:+PrintFlagsFinal` và GC log để xác định thật.
- Đặt heap quá nhỏ tạo GC liên tục, tốn CPU và giảm throughput; quá lớn so với memory limit lại tăng nguy cơ `OOMKilled`.
- Stack size `-Xss` không nên giảm bừa bãi: quá nhỏ có thể gây `StackOverflowError` hoặc ảnh hưởng thư viện native. Đối chiếu số luồng và mức dùng.
- Nếu ứng dụng dùng tmpfs `emptyDir` hoặc tạo heap dump vào vùng nhớ được tính trong container, cần cộng phần đó vào budget.

## 6. Chọn CPU limit và số luồng cho JVM

### 6.1. CPU quota ảnh hưởng đến Java thế nào?

Linux thường dùng **CFS quota** để giới hạn CPU của Pod/container. Ví dụ khi `cpu.max` của cgroup v2 là `150000 100000`, container có quyền chạy tổng cộng tối đa khoảng **150 ms CPU time trên mỗi chu kỳ 100 ms**; tải sử dụng nhiều luồng song song có thể hết quota sớm rồi bị throttle cho đến chu kỳ kế tiếp.

Khi JVM container-aware, số CPU mà nó thấy ảnh hưởng đến:

- GC workers (ví dụ `ParallelGCThreads`, `ConcGCThreads` theo collector).
- Compilation threads/JIT, một số phép tính ergonomic.
- `Runtime.getRuntime().availableProcessors()`, được nhiều executor, `ForkJoinPool.commonPool()` và framework dùng để chọn concurrency mặc định.

**Số CPU báo trong JVM không phải bảo đảm được cấp nguyên lõi CPU**. Một container có limit `1500m` có thể hiển thị số processor được JVM làm tròn/tính từ quota/cpuset phù hợp với phiên bản JDK; cần đo giá trị thay vì giả định. Nếu CPU thực tế bị throttle nhiều, thêm thread không giúp tăng quota CPU.

### 6.2. Có nên đặt `-XX:ActiveProcessorCount`?

Đây là flag HotSpot **ghi đè số CPU logic** JVM sử dụng cho một số quyết định ergonomic:

```bash
java -XX:ActiveProcessorCount=2 -jar app.jar
```

Flag này hữu ích trong tình huống JVM nhận sai CPU, hoặc khi chủ động giới hạn số worker GC/JIT trong thử nghiệm. Nhưng nó **không đổi** `limits.cpu` của Kubernetes, cũng **không tự chỉnh** mọi thread pool của Netty, Tomcat, HikariCP hay ứng dụng. Trong vận hành thông thường, nên bắt đầu bằng container support tự nhận diện rồi đo. Chỉ override khi đã xác định vấn đề và có dữ liệu thử nghiệm chứng minh lợi ích.

Nếu ứng dụng có thread pools tự cấu hình, các số sau **cần được cân nhắc cùng nhau**:

| Thành phần | Vấn đề khi đặt quá lớn | Hướng xử lý |
| --- | --- | --- |
| Tomcat/Jetty worker threads | Nhiều request đồng thời cạnh tranh CPU, memory stack và DB pool. | Giới hạn concurrency theo latency và downstream, ưu tiên backpressure. |
| Executor cho tác vụ CPU-bound | Nhiều thread hơn CPU quota làm context switching/throttling tăng. | Bắt đầu gần CPU hữu hiệu, đo `p95/p99` và throughput. |
| Executor cho I/O-bound | Có thể cần concurrency cao hơn CPU nếu đa số thời gian chờ mạng. | Giới hạn theo DB/API pool, timeout và queue; không chỉ dựa vào số CPU. |
| Kafka/RabbitMQ consumers | Quá nhiều consumer có thể làm DB/API đích nghẽn. | Đặt concurrency theo partition/queue và khả năng xử lý của downstream. |
| GC/JIT threads | Overcommit trên container CPU quota nhỏ. | Theo dõi CPU time/GC pause, cân nhắc collector/flag phù hợp sau profiling. |

### 6.3. Ví dụ so sánh ba mức CPU

| CPU limit | Tình huống | Điều cần quan sát |
| --- | --- | --- |
| `500m` | Dịch vụ nhỏ, tải thấp; CPU quota bằng nửa core. | Startup/GC có thể chậm, CPU throttling khiến `p99` tăng khi burst. |
| `1500m` | Dịch vụ phổ biến có nhu cầu burst trung bình. | Số worker JVM, throttling, throughput và latency. |
| `4000m` | Service có nhiều việc CPU-bound hoặc throughput cao. | CPU utilization, giới hạn DB, thread pools, chi phí tài nguyên khi scale ngang. |

Không có công thức “1 CPU = N request/giây” đúng cho mọi ứng dụng. CPU request/limit nên xuất phát từ **đo workload thực** kết hợp SLO, khả năng mở rộng HPA và chi phí vCPU.

## 7. Deployment YAML mẫu trên Alibaba Cloud ACK

Ví dụ dùng image ứng dụng đã xây dựng từ JDK 21 và có file `app.jar`, dành cho container Java duy nhất (nếu có sidecar, đặt `resources` riêng). Tên image/namespace chỉ là **giá trị minh họa**, cần thay bằng image đã được đẩy lên ACR và endpoint bảo mật của môi trường:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: orders-api
          image: registry.example.invalid/team/orders-api:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1500m"
              memory: "1Gi"
          env:
            - name: JAVA_TOOL_OPTIONS
              value: >-
                -XX:+UseContainerSupport
                -XX:InitialRAMPercentage=15.0
                -XX:MaxRAMPercentage=55.0
                -XX:+ExitOnOutOfMemoryError
                -Xlog:gc=info:stdout:time,uptime,level,tags
          command: ["java"]
          args: ["-jar", "/app/app.jar"]
```

Ở đây:

1. `requests` giúp ACK scheduler tính tài nguyên tối thiểu, `limits` áp trần thực thi. Khi scale từ 2 lên 10 replica, CPU/memory request được đặt theo từng container và **tổng số request tăng theo số replica**.
2. `JAVA_TOOL_OPTIONS` cho phép truyền flag JVM vào quá trình khởi động. Dùng trong ví dụ vì hỗ trợ nhiều cách launch Java; runtime thường in thông báo đã nhận tùy chọn. **Không đặt credential vào biến này** vì có thể hiển thị trong log lúc khởi động.
3. `-Xlog:gc=info:stdout:time,uptime,level,tags` xuất bản ghi GC cơ bản ra stdout; hệ thống logging của ACK có thể thu thập chúng. Trước khi bật verbose logging, tính đến kích thước log và retention để không làm tăng chi phí bất ngờ.
4. `command/args` minh họa khởi động trực tiếp `java` làm PID 1. Với image thật, phải đảm bảo đường dẫn `/app/app.jar` và Java binary tồn tại. Nếu image có entrypoint shell cần kiểm tra biến có được chuyển vào JVM và tín hiệu SIGTERM được chuyển tiếp đúng không.
5. Đây là **mẫu tuning**, chưa có readiness/liveness/startup probes, securityContext, secret mounts, service account, topology spread hay policy network. Khi triển khai production phải bổ sung theo thiết kế ACK và kiến trúc ứng dụng.

**Không có một giá trị heap percentage áp dụng cho mọi service**: ứng dụng dùng Netty/WebFlux, JNI, image processing, nhiều thread hoặc in-memory cache có nhu cầu native/off-heap khác một CRUD service. Điều chỉnh sau khi quan sát `RSS`, heap sử dụng và GC.

## 8. Kiểm tra cấu hình đã thật sự áp dụng trong Pod

### 8.1. Lệnh Kubernetes

Các lệnh ví dụ chạy từ máy quản trị đã có quyền truy cập cluster ACK qua `kubectl`:

```bash
# Xem các request/limit thực tế đã áp vào Deployment.
kubectl -n demo describe deployment orders-api

# Xem Pod đã được tạo và tình trạng restart.
kubectl -n demo get pods -l app=orders-api

# Xem usage tức thời nếu cluster có Metrics Server/metrics pipeline.
kubectl -n demo top pods -l app=orders-api --containers

# Xem events và container status (thay pod name thật).
kubectl -n demo describe pod <orders-api-pod>

# In cgroup quota và memory limit từ đúng container.
kubectl -n demo exec <orders-api-pod> -c orders-api -- \
  cat /sys/fs/cgroup/memory.max
```

Khi kiểm tra CPU, đọc thêm `cpu.max`/`cpu.stat` như phần 3. Các đường dẫn dùng trong ví dụ giả định cgroup v2; nếu file không tồn tại, tìm mount/controller phù hợp thay vì kết luận ACK không đặt limit.

### 8.2. Đối chiếu JVM runtime

Nếu image có `jcmd` (thường là JDK image, không phải mọi JRE/runtime image đều có):

```bash
# Chạy ngay trong container, thường PID của Java là 1.
kubectl -n demo exec <orders-api-pod> -c orders-api -- \
  jcmd 1 VM.flags

# Nếu NMT đã được bật khi JVM khởi động:
kubectl -n demo exec <orders-api-pod> -c orders-api -- \
  jcmd 1 VM.native_memory summary scale=MB
```

`jcmd` cần quyền attach vào JVM và công cụ phải hiện diện trong image; `PID=1` chỉ đúng nếu Java thực sự là process số 1. Nếu lệnh thất bại, kiểm tra tiến trình, user quyền và image thay vì kết luận JVM không nhận cgroup.

Để đo native memory, bật **Native Memory Tracking** cho môi trường kiểm thử bằng flag lúc khởi động:

```bash
-XX:NativeMemoryTracking=summary
```

Sau đó dùng `jcmd <pid> VM.native_memory summary` để xem phân bổ theo khu vực JVM; NMT có overhead và **không bao quát mọi malloc JNI/thư viện bên thứ ba**. Không mặc định bật `detail` trên production tải cao; dùng khi cần điều tra có kiểm soát.

### 8.3. Cần kiểm chứng những giá trị nào?

| Nơi đọc | Giá trị cần thấy | Mục đích |
| --- | --- | --- |
| Kubernetes Deployment/Pod | `limits.cpu=1500m`, `limits.memory=1Gi` | Xác minh manifest đã áp dụng. |
| cgroup | CPU quota, memory max, throttling và OOM events | Kiểm chứng kernel thực thi. |
| JVM | `UseContainerSupport=true`, `MaxHeapSize`/`Runtime.maxMemory()`, `availableProcessors()` | Kiểm tra ergonomic và override flags. |
| JVM/GC logs | Collector thực tế, heap trước/sau GC, pause, allocation pressure | Đánh giá áp lực heap/CPU. |
| Container metrics | Memory working set/RSS, CPU usage, throttled periods/seconds | Đo toàn bộ quá trình ngoài heap. |

Nếu số liệu không khớp, kiểm tra thêm `LimitRange`, Helm values, thứ tự args/entrypoint, init containers, namespace và các override flag trong image.

## 9. Phân biệt các kiểu “hết bộ nhớ”

### 9.1. Java `OutOfMemoryError: Java heap space`

**Dấu hiệu:** exception từ JVM; heap đã cạn hoặc GC không thu hồi đủ; có thể có `GC overhead limit exceeded` tùy collector. Nguyên nhân thường là cache không giới hạn, giữ object quá lâu, batch quá lớn hoặc heap đặt quá nhỏ.

**Điều tra:** heap usage, allocation rate, GC logs, heap dump được quản lý an toàn, object retention. Nếu bật `ExitOnOutOfMemoryError`, JVM thoát ngay khi ném OOME; Pod restart theo policy. Không thể xem đây là bằng chứng container đã vượt giới hạn cgroup.

### 9.2. Java `OutOfMemoryError: Metaspace` hoặc `Direct buffer memory`

**Dấu hiệu:** lỗi khu vực metadata lớp hoặc direct buffer, dù heap còn trống. Có thể xảy ra khi quá nhiều classloader, dependency tạo class động hoặc giới hạn `MaxDirectMemorySize` bị đặt quá thấp.

**Điều tra:** NMT, classloader metrics, thread count, direct buffer metrics và bộ nhớ native. Không chỉ tăng `-Xmx`, vì có thể làm phần trống cho native nhỏ hơn.

### 9.3. Container `OOMKilled` / exit code 137

**Dấu hiệu:** `kubectl describe pod` hoặc `containerStatuses[].lastState.terminated.reason` thể hiện `OOMKilled`; exit code thường là **137** khi tiến trình nhận SIGKILL. Tuy nhiên, exit code 137 **không một mình chứng minh OOM**, vì tiến trình có thể bị SIGKILL từ nguyên nhân khác.

**Điều tra:** đối chiếu `memory.max`, `memory.current`, `memory.events`/`oom_kill`, container RSS/working set, JVM heap và thời điểm restart. Khi bị kernel kill, JVM không nhất thiết ghi được stack trace hay heap dump: kernel có thể kết thúc tiến trình trước khi JVM xử lý lỗi.

```bash
# Lấy trạng thái lần kết thúc gần nhất của container.
kubectl -n demo get pod <orders-api-pod> \
  -o jsonpath='{.status.containerStatuses[?(@.name=="orders-api")].lastState.terminated.reason}'

# Truy xuất log của lần chạy trước nếu container đã restart.
kubectl -n demo logs <orders-api-pod> -c orders-api --previous
```

### 9.4. Memory pressure ở node và eviction

Một Pod có thể bị **Evicted** do áp lực tài nguyên trên node, khác với một container `OOMKilled` khi vượt cgroup limit. Khi đó xem `kubectl describe node`, Pod events, usage của node và request/limit toàn workload. Với bộ nhớ, việc đặt `requests` quá thấp so với mức sử dụng ổn định có thể tăng rủi ro bị eviction khi node thiếu RAM.

## 10. Đọc metric CPU và xử lý CPU throttling

Trên ACK có thể kết hợp CloudMonitor/Managed Service for Prometheus hoặc hệ thống metrics tương thích, tùy cluster và tiện ích đã cài. Những tín hiệu quan trọng:

| Tín hiệu | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `container_cpu_usage_seconds_total` | Tổng CPU time container đã sử dụng. | Tính rate để xem CPU thực tế theo thời gian. |
| `container_cpu_cfs_throttled_periods_total` | Số chu kỳ CFS bị throttle (nơi metric được cung cấp). | So sánh rate với số chu kỳ để nhận biết quota gây chờ. |
| `container_cpu_cfs_throttled_seconds_total` | Tổng thời gian bị throttle theo thống kê CFS. | Đối chiếu với latency, không trực tiếp coi là “mất N CPU giây” cho mọi workload. |
| `container_memory_working_set_bytes` | Ước lượng working set do container metrics cung cấp. | Đối chiếu memory limit, không đồng nhất với Java heap. |
| `container_memory_rss` | Resident memory của container theo nguồn exporter. | Hữu ích để phân biệt native/heap và biến động page cache. |
| `jvm_memory_used_bytes` / `jvm_memory_max_bytes` | Bộ nhớ JVM theo pool (Micrometer/JMX exporter tùy naming). | Đo heap/metaspace theo nhóm; không thay container metrics. |
| GC pause / allocation / thread count | Cường độ GC, pauses, số luồng. | Đánh giá heap, contention và hành vi JVM. |

Ví dụ PromQL **chỉ là minh họa khi cluster xuất những metric trên**, hãy thay label phù hợp với hệ thống:

```promql
# Phần trăm CPU quota periods bị throttled trên cửa sổ 5 phút.
100 * rate(container_cpu_cfs_throttled_periods_total{
  namespace="demo", container="orders-api"
}[5m])
/
clamp_min(rate(container_cpu_cfs_periods_total{
  namespace="demo", container="orders-api"
}[5m]), 1e-9)
```

Tỷ lệ throttle cao khi workload CPU-bound và `p95/p99 latency` tăng là tín hiệu cần xem lại CPU limit, mức song song và GC/JIT. Tuy nhiên, một tỷ lệ throttled periods không tự chỉ ra mức ảnh hưởng latency; cần xem thêm **throttled time**, CPU usage, burst và traces của request.

### Xử lý khi CPU throttling cao

1. Đối chiếu `cpu.max` và `cpu.stat` với Kubernetes limit, kiểm tra đã bật quota hay chưa.
2. Xác định CPU thời gian ở đâu: ứng dụng xử lý nghiệp vụ, GC, JIT, serialization, TLS hay busy loop. Dùng JFR/profiler/trace có kiểm soát.
3. Giảm công việc lãng phí, gộp batch hợp lý, tối ưu truy vấn và giới hạn thread pools/concurrency.
4. Thử tăng CPU limit hoặc scale ngang nếu ngân sách và downstream cho phép. **Tăng CPU request** chỉ giúp scheduler/độ ưu tiên chia CPU; nó không tự tăng CPU quota khi `limits.cpu` vẫn giữ nguyên.
5. Chạy lại load test dưới điều kiện tương đương và so sánh `p95/p99`, throughput, throttling và chi phí.

Không sửa CPU bằng cách tăng `-XX:ActiveProcessorCount` lên cao hơn quota: điều đó chỉ làm JVM nghĩ có nhiều CPU, không cấp thêm CPU thực. Ngược lại, đặt quá thấp có thể làm GC chậm dù container có headroom.

## 11. Các rủi ro khi áp dụng và cách chẩn đoán nhanh

| Triệu chứng | Khả năng nguyên nhân | Việc kiểm tra trước |
| --- | --- | --- |
| Container restart, `OOMKilled` | Tổng heap + native + page cache vượt limit. | `kubectl describe`, cgroup `memory.events`, RSS/working set, heap/native metrics. |
| `Java heap space` nhưng container chưa tới limit | Heap đặt quá thấp hoặc leak/object retention. | GC logs, heap usage, allocation/retained objects, `-Xmx`. |
| RSS cao nhưng heap thấp | Direct buffers, metaspace, thread stacks, JNI, mmap hoặc cache. | NMT, buffer pools, classloaders, thread count, cgroup metrics. |
| Latency p99 cao, CPU usage gần limit | CPU throttling hoặc GC/JIT sử dụng CPU. | `cpu.stat`, CPU throttled periods/time, GC logs/traces. |
| CPU usage thấp nhưng request chậm | I/O wait, thread pool/DB pool cạn, lock, external API. | Thread dump, pool metrics, traces, network latency. |
| Dùng 1Gi memory limit mà heap vượt 1Gi | JVM không nhận cgroup hoặc có flag `-Xmx`/`-XX:MaxRAM` override. | `-XshowSettings:system`, `PrintFlagsFinal`, image JDK và cgroup. |
| Sau khi bật `MaxDirectMemorySize` xuất hiện OOME direct buffer | Trần off-heap đặt quá thấp hoặc buffering bất thường. | Metrics NIO/Netty, NMT, peak traffic, revert/tune sau load test. |
| Pod Pending, không được schedule | Tổng requests vượt allocatable CPU/RAM của node/quota. | `kubectl describe pod` và node allocatable, namespace ResourceQuota. |
| Pod Evicted dù JVM không ném OOME | Node memory pressure, QoS/requests, kubelet eviction. | Pod events, node pressure và requests so với usage. |

### Một vài lỗi cấu hình thường gặp

- **Sai 1:** đặt `-Xmx1024m` với `limits.memory=1Gi` vì tưởng heap chính là tổng RAM. Phải chừa native/cgroup headroom.
- **Sai 2:** dùng JDK không nhận diện cgroup mà cho rằng memory limit luôn tự áp vào heap. Phải kiểm tra thật bằng `Runtime.maxMemory()` và lệnh cgroup.
- **Sai 3:** tăng mọi thread pool để tận dụng CPU khi container chỉ có quota `500m`. Cần đo contention/throttling và giới hạn concurrency.
- **Sai 4:** tăng memory request nhưng giữ nguyên memory limit rồi chờ OOM biến mất. Request ảnh hưởng placement; limit vẫn là trần.
- **Sai 5:** đặt `-XX:MaxRAMPercentage=85` cho mọi ứng dụng. Nhiều Java service cần native overhead lớn; tỉ lệ an toàn phụ thuộc workload.
- **Sai 6:** thay đổi đồng thời collector, heap size, CPU limit, thread pools và HPA policy. Làm vậy rất khó biết yếu tố nào tạo thay đổi.
- **Sai 7:** bật heap dump vào `emptyDir.medium=Memory` trong container đã sát limit. Dump có thể làm cgroup tốn RAM hơn, gây OOM sớm; heap dump còn có thể chứa thông tin nhạy cảm.

## 12. Quy trình tuning có số liệu

### Bước 1 — Xác định SLO và chi phí

Ghi rõ target throughput (request/giây), `p95/p99`, thời gian startup, tỉ lệ restart, chi phí vCPU/RAM và mức scale tối đa. Workload có HTTP, messaging, batch hoặc job chạy định kỳ sẽ có profile khác nhau.

### Bước 2 — Đo baseline trước khi tuning

Với image/JDK/ACK node pool hiện tại, ghi lại:

- Requests/limits, CPU/memory limit thực trong cgroup và `availableProcessors()`.
- `Runtime.maxMemory()`, heap used after GC, GC pause/rate, allocation rate.
- Container memory peak (working set, RSS, cgroup events) và CPU throttling.
- Kết nối DB, thread pools, thread count, memory native, traffic burst.

### Bước 3 — Đặt giả thuyết và đổi một biến quan trọng

Ví dụ: “OOMKilled xuất hiện khi heap đỉnh ~600Mi và native ~500Mi trên container 1Gi”. Thử **giảm MaxRAMPercentage từ 65 xuống 50**, hoặc tăng memory limit nếu workload cần RAM và cost cho phép. Một trường hợp khác: “p99 cao tương quan với 40% throttled periods”; thử tăng CPU limit từ 500m lên 1000m hoặc giảm concurrency CPU-bound. Chỉ thực hiện sau khi có số liệu xác nhận vấn đề.

### Bước 4 — Load test trên cấu hình tương đương production

Chạy ít nhất ba loại tải: idle/startup, tải ổn định và burst/peak; có thể thêm soak test để phát hiện cache/classloader/native leak. Đo p95/p99, GC, OOM/restart, throttle, pool saturation và chi phí. Kết quả trong môi trường local không có cgroup quota không đại diện cho ACK production.

### Bước 5 — Triển khai cuốn chiếu và theo dõi

Áp thay đổi qua Deployment/Helm/IaC; rollout ít Pod trước hoặc canary theo thực tiễn hệ thống. Theo dõi OOMKilled, restart count, CPU throttling, GC, throughput và latency. Có cấu hình rollback sẵn khi KPI xấu đi, tránh tăng tài nguyên vô điều kiện gây tăng chi phí.

## 13. Bài thực hành

### Thực hành A — Nhìn thấy giới hạn container

Chuẩn bị cluster ACK/test Kubernetes có quyền deploy, JDK 17/21 image và ứng dụng `RuntimeSizing`:

1. Deploy container với `requests.cpu=500m`, `limits.cpu=1500m`, `requests.memory=512Mi`, `limits.memory=1Gi`.
2. Chạy `java -XshowSettings:system -version` hoặc chương trình `RuntimeSizing` **trong cùng limit**, ghi lại `availableProcessors()` và heap tối đa.
3. Đọc `cpu.max` và `memory.max` (hoặc đường dẫn cgroup v1 tương ứng).
4. Đặt `MaxRAMPercentage` lần lượt **40**, **55**, **65** trong môi trường test, redeploy và so sánh `MaxHeapSize`. Không đo bằng giá trị ước lượng duy nhất.
5. Giải thích tại sao `MaxHeapSize` thay đổi nhưng `limits.memory` giữ nguyên.

### Thực hành B — Phân biệt lỗi heap và cgroup OOM

1. Bật GC logging và metrics ở môi trường thử nghiệm; dùng workload tạo allocation có giới hạn điều khiển được.
2. Với `-Xmx` nhỏ và memory limit còn dư, tạo áp lực heap để quan sát `OutOfMemoryError`; **không chạy trên cluster production**.
3. Trong bài test riêng, quan sát trạng thái `OOMKilled` trên container có memory limit chật và native/memory consumption cao; kiểm tra Pod events và `memory.events`.
4. Lập bảng so sánh: stack trace JVM có/không, kernel kill có/không, heap usage, RSS, restart reason.

### Thực hành C — Kiểm tra CPU throttling

1. Đặt `limits.cpu=500m` rồi chạy tải CPU-bound có kiểm soát, đo `cpu.stat`, p95 latency và throughput.
2. Tăng limit lên `1500m` với cùng tải và giữ nguyên JVM flag; so sánh số CPU JVM báo, CPU usage và throttling.
3. Chỉ khi có bằng chứng concurrency không phù hợp, thử `-XX:ActiveProcessorCount=1` hoặc `2` và đo lại.
4. Ghi rõ cấu hình có latency và chi phí tốt nhất, không dựa vào cảm giác “nhiều thread sẽ nhanh hơn”.

### Thực hành D — Lập ngân sách bộ nhớ

Với container `1Gi`, lập ngân sách ban đầu cho heap, metaspace, threads, direct buffers, overhead native và headroom. Dùng NMT trên môi trường test và metrics container để so sánh dự toán với thực tế. Nếu có thư viện native như Netty hoặc JNI, xác nhận phạm vi mà NMT **không** bao phủ và điều tra từ RSS/cgroup.

### Tiêu chí nghiệm thu

- [ ] Phân biệt đúng requests và limits; hiểu CPU throttle khác memory OOM kill.
- [ ] JVM đang chạy nhận đúng JDK, cgroup và resource limit; có bằng chứng từ flags/runtime.
- [ ] Heap tối đa có khoảng trống thực tế cho native/off-heap và headroom, không đặt heap bằng toàn bộ memory limit.
- [ ] CPU concurrency, GC và thread pools được đo cùng với quota; không override `ActiveProcessorCount` tùy tiện.
- [ ] Có metrics heap/native/container memory, GC, CPU throttling và Pod restart reason.
- [ ] Biết phân biệt `OutOfMemoryError`, `OOMKilled` và `Evicted` từ bằng chứng quan sát.
- [ ] Tuning đã được load test và có phương án rollback, không làm lộ heap dump hoặc thông tin nhạy cảm trong logs.

## 14. Câu hỏi tự kiểm tra

1. Tại sao container có memory limit `1Gi` vẫn có thể bị `OOMKilled` nếu `-Xmx=768m`?
2. Với `requests.cpu=500m` và `limits.cpu=1500m`, CPU request và CPU limit phục vụ mục đích khác nhau thế nào?
3. Vì sao `Runtime.maxMemory()` không dùng để đo RSS hoặc toàn bộ cgroup memory?
4. Nếu JVM báo 16 CPU trên node nhưng container được limit 2 CPU, cần kiểm tra những gì trước khi đặt `ActiveProcessorCount`?
5. Lệnh nào giúp phân biệt Java heap OOME và kernel cgroup OOM kill khi Pod đã restart?
6. Việc giảm `MaxRAMPercentage` có luôn chữa được OOMKilled không? Nêu các trường hợp không.
7. Tại sao tăng thread pool từ 50 lên 500 có thể khiến latency xấu hơn dù CPU node còn rảnh?
8. Tại sao NMT không thể thay thế metrics cgroup khi ứng dụng dùng nhiều thư viện JNI?
9. Khi thay đổi `limits.memory` qua rolling update, vì sao nên so sánh GC pause, working set, throughput và chi phí thay vì chỉ nhìn restart count?
10. Một Pod dùng sidecar và `emptyDir.medium=Memory`; những khoản bộ nhớ nào cần cộng vào ngân sách cho từng container/Pod?

## 15. Tài liệu tham khảo

Đối chiếu tài liệu với **phiên bản ACK, Kubernetes, JDK/JVM và image** đang triển khai:

1. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests, limits, cgroups, throttling và OOM kill.
2. [Kubernetes — Assign CPU Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/) — CPU quota, request/limit và thử nghiệm.
3. [Kubernetes — Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — QoS và rủi ro eviction.
4. [Alibaba Cloud ACK — Best practices for production-ready workloads](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/recommended-configurations-for-high-reliability) — requests, limits, đo profile tài nguyên và vận hành đáng tin cậy.
5. [Alibaba Cloud ACK — View and modify pod configurations](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/manage-pods) — quản lý requests/limits từ ACK console.
6. [Alibaba Cloud EDAS — Configure Java startup parameters for Kubernetes applications](https://www.alibabacloud.com/help/en/edas/user-guide/configure-java-startup-parameters) — JVM heap, GC và hiệu năng trên ACK.
7. [Oracle JDK 21 — The java Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html) — `UseContainerSupport`, `MaxRAMPercentage`, `ActiveProcessorCount`, `-Xlog:os+container` và các flag JVM.
8. [Oracle JDK 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html) — phạm vi NMT, `jcmd` và overhead.
