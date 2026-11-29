# Chọn heap theo giới hạn tiến trình và container

Khi chạy **Apache Tomcat** để phục vụ ứng dụng web Java, nhiều kỹ sư thấy lỗi hết bộ nhớ rồi tăng ngay `-Xmx`. Cách đó đôi khi giải quyết được Java heap quá nhỏ, nhưng cũng có thể làm tình trạng tệ hơn: JVM dùng heap lớn hơn, trong khi **metaspace, thread stacks, direct buffers, bộ nhớ native và page cache** vẫn cần RAM. Trên máy có giới hạn cgroup hoặc Kubernetes, kernel có thể kết thúc cả tiến trình trước khi JVM kịp báo `java.lang.OutOfMemoryError`.

Vì vậy, chọn heap phải bắt đầu từ **ngân sách bộ nhớ thực sự dành cho tiến trình Tomcat**, không phải lấy toàn bộ RAM máy chủ làm heap. Một cấu hình tốt vừa đáp ứng live objects và allocation bursts của ứng dụng, vừa dành khoảng trống an toàn cho các thành phần ngoài heap và cho biến động tải.

Bài học thuộc chương **Bộ nhớ và JVM** trong lộ trình vận hành Apache Tomcat như một servlet container cho ứng dụng web Java. Mục tiêu là biết cách xác định hạn mức RAM trên host/container, giải thích `-Xms`, `-Xmx` và `-XX:MaxRAMPercentage`, dựng memory budget, đo RSS/cgroup/heap/GC/NMT, kiểm tra tác động của Connector threads và sessions, phân biệt các kiểu OOM và kiểm chứng bằng load/soak test trước khi đưa cấu hình vào production.

## 1. Đặt đúng câu hỏi trước khi chọn heap

### 1.1. Không có một giá trị -Xmx dùng cho mọi Tomcat

Hai ứng dụng cùng chạy Tomcat 11 có thể cần bộ nhớ rất khác:

- Website dùng Servlet/JSP với session nhỏ và response JSON ngắn.
- API tạo báo cáo lớn, nhiều byte arrays và object graphs.
- Ứng dụng WebSocket duy trì nhiều kết nối lâu dài.
- Ứng dụng upload file, streaming và xử lý dữ liệu ngoài heap.
- Nhiều WAR cùng deploy vào một JVM với classloaders và caches riêng.
- Ứng dụng có thread pool lớn, JDBC pool, compression hoặc thư viện native.

Vì vậy, các hướng dẫn kiểu “đặt heap bằng 80% RAM” **không phải quy tắc an toàn chung**. Heap tối đa cần phụ thuộc vào mô hình tải, live-set sau GC, bộ nhớ ngoài heap, hạn mức tài nguyên và khả năng chịu lỗi.

### 1.2. Bốn mục tiêu phải đạt đồng thời

| Mục tiêu | Câu hỏi |
|---|---|
| Không vượt ngân sách | JVM và các phần dùng chung cgroup có nằm dưới memory limit, kể cả spike? |
| Đủ chỗ cho ứng dụng | Live-set, allocations, caches và session có hoạt động mà không OOME không? |
| Độ trễ GC chấp nhận được | GC pause, allocation stalls và tail latency có đạt SLO? |
| Vận hành ổn định | Restart, redeploy, load spike, incident dump và monitoring có headroom? |

### 1.3. Bắt đầu từ số đo, không bắt đầu từ câu lệnh

Trước khi đổi heap, tối thiểu hãy thu:

- JVM vendor/version, Tomcat version và build WAR.
- Cấu hình hiện tại: `-Xms`, `-Xmx`, GC, thread stacks và direct-memory settings.
- Memory limit của host hoặc cgroup/container **thực sự có hiệu lực**.
- Heap used sau GC, heap committed/max, GC pauses và allocations.
- RSS của Tomcat và cgroup memory usage khi tải đại diện.
- Số platform threads, số WebSocket/HTTP sessions và direct buffers.
- Loại lỗi đang gặp: `Java heap space`, `Metaspace`, `Direct buffer memory`, native thread allocation hay `OOMKilled`.

Nếu chưa đo được những thông tin trên, mọi con số heap chỉ là giả thuyết ban đầu.

## 2. Ranh giới bộ nhớ: host, process, container và Pod

### 2.1. Mô hình một host vật lý hoặc VM

~~~text
Host / VM physical memory
├── Kernel, OS processes, filesystem cache
├── Reverse proxy / monitoring agent
├── Database / other services (nếu chạy cùng host)
├── Tomcat JVM process
│   ├── Java heap
│   ├── Metaspace, Code Cache, GC/JIT native
│   ├── Platform thread stacks
│   ├── Direct/native buffers
│   └── Other native allocations
└── Safety margin / available memory
~~~

Trên host không áp dụng giới hạn tài nguyên cho riêng Tomcat, tổng RAM máy có thể được cạnh tranh bởi nhiều tiến trình. Chọn `-Xmx` bằng gần hết RAM host dễ dẫn đến swap hoặc kernel OOM ngay khi OS/cache/process khác cần thêm.

### 2.2. Mô hình container/cgroup

~~~text
Node / host
└── Pod (nếu dùng Kubernetes)
    ├── Tomcat container (cgroup memory limit)
    │   ├── Tomcat JVM heap
    │   ├── JVM off-heap/native
    │   ├── OS/page cache & tmpfs charged to cgroup
    │   └── Other processes inside same cgroup
    └── Sidecar container (limits/cgroup riêng, tùy cấu hình)
~~~

Trên Linux, các giới hạn memory của container thường được runtime và kernel áp dụng qua **cgroups**. Cgroup có thể tính cả một số file cache/tmpfs thuộc container, không chỉ Java heap hay RSS riêng JVM.

Một container có memory limit 2 GiB **không có nghĩa JVM được phép đặt `-Xmx=2g`**. Khi heap phình tới 2 GiB, các allocation native và phần memory accounting khác có thể đã đẩy cgroup vượt ngưỡng.

### 2.3. Giới hạn tiến trình và giới hạn container khác nhau

| Giới hạn | Cái gì bị khống chế? | Có phải Java heap limit? |
|---|---|---|
| `-Xmx` | Dung lượng tối đa của Java heap | Có, đối với Java heap |
| `-XX:MaxRAMPercentage` | Cách JVM tự tính heap max theo RAM khả dụng | Tham số tính heap, không phải cgroup cap |
| cgroup `memory.max` (v2) | Memory accounting của cgroup | Không; có nhiều khoản ngoài heap |
| Kubernetes `limits.memory` | Giới hạn memory áp dụng cho container theo runtime/kernel | Không; có thể OOM kill trước Java OOME |
| Kubernetes `requests.memory` | Chủ yếu phục vụ scheduler và resource management | Không phải hard memory ceiling |
| OS RAM/swap | Tài nguyên chung của host | Không phải hạn mức JVM riêng |
| `-XX:MaxDirectMemorySize` | Một nhóm NIO direct-buffer allocations theo JVM implementation | Không giới hạn toàn bộ native memory |

### 2.4. Requests và limits trong Kubernetes

Ví dụ container có:

~~~yaml
resources:
  requests:
    memory: "1536Mi"
  limits:
    memory: "2Gi"
~~~

`requests.memory` chủ yếu ảnh hưởng scheduling và một số cơ chế QoS/resource hints. `limits.memory` mới là giới hạn bộ nhớ ở tầng container. Khi container vượt limit và kernel gặp memory pressure, tiến trình có thể bị **OOM kill**; không nhất thiết JVM sẽ ném `OutOfMemoryError` và ghi heap dump.

Memory request quá thấp so với mức resident thực tế còn làm tăng rủi ro eviction khi node thiếu tài nguyên. Không định nghĩa request bằng `-Xmx` rồi cho rằng nó phản ánh đầy đủ nhu cầu RAM của container.

### 2.5. Những thứ có thể cùng tiêu thụ cgroup memory

Ngoài JVM:

- File/page cache tính vào memory accounting.
- Volume `emptyDir.medium: Memory` (tmpfs) trong Kubernetes.
- Memory của tiến trình phụ chạy chung container.
- Buffers hoặc shared memory theo cơ chế kế toán của kernel.
- Một số filesystem writes, uploads và caches ở tầng OS.

Vì vậy phải quan sát **memory.current / container memory usage** thực tế bên cạnh heap/RSS để chọn biên an toàn.

## 3. Bộ nhớ JVM không chỉ có heap

### 3.1. Bản đồ cấu trúc bộ nhớ

~~~mermaid
flowchart TB
    C[Container / Process Memory Budget] --> H[Java Heap: objects, arrays, sessions]
    C --> M[Metaspace / Class metadata]
    C --> K[Code Cache / JIT]
    C --> T[Thread stacks and thread native state]
    C --> D[NIO direct buffers and native buffers]
    C --> G[GC data structures / JVM internal]
    C --> N[JNI, malloc, libraries, mmap and other native]
    C --> O[Page cache, tmpfs and cgroup charges]
~~~

Những phần này không luôn cộng được một cách hoàn hảo từ vài metric: heap `used`/`committed`, NMT `reserved`/`committed`, RSS và cgroup memory khác định nghĩa kế toán. Dùng chúng để **phát hiện xu hướng và kiểm tra ngân sách**, không cộng chồng số đếm trùng.

### 3.2. Java heap

Heap chứa phần lớn Java objects và arrays mà ứng dụng Tomcat sử dụng:

- HttpSession attributes và caches trong WAR.
- JSON object trees, DTOs và lists.
- Uploaded file data nếu library giữ trong RAM.
- Queued tasks/messages, servlet request state, WebSocket application state.
- Java objects dùng trong Jackson, Hibernate và các framework.

`-Xmx` giới hạn **dung lượng Java heap** nhưng không giới hạn tổng memory của JVM process.

### 3.3. Metaspace và classloader

Metaspace chứa thông tin metadata về classes, thường dùng native memory. Một Tomcat chạy nhiều WAR hoặc thường redeploy có thể tạo/giữ nhiều classloaders. Nếu Webapp classloader cũ bị giữ bởi thread, ThreadLocal hoặc static registry, metadata và objects có thể không được giải phóng.

Dấu hiệu gồm Metaspace tăng qua mỗi redeploy, classloader counts tăng và old-generation heap không trở về mức kỳ vọng. **Tăng `-Xmx` không tự sửa classloader leak.**

### 3.4. Code Cache và JIT

JVM biên dịch các đoạn code nóng thành native machine code và lưu trong Code Cache. JVM còn có cấu trúc JIT, symbol tables và GC metadata. Đây là overhead nằm ngoài heap hoặc trong các vùng JVM quản lý riêng.

Không nên giới hạn Code Cache hoặc Metaspace quá thấp chỉ để “dành nhiều RAM cho heap”: khi chạm giới hạn, performance hoặc khả năng load class có thể giảm nghiêm trọng.

### 3.5. Platform thread stacks

Mỗi platform thread cần stack và metadata native. Những thread này có thể đến từ:

- Tomcat Connector hoặc shared `Executor`.
- Async tasks, scheduled jobs và app-managed executors.
- JDBC pool maintenance, logging handlers, HTTP client pools.
- GC/JIT/compiler và JVM service threads.

Tham số `-Xss` là kích thước stack của một Java thread theo cấu hình JVM; **không được tính đơn giản số threads × Xss như mức RSS chắc chắn**, vì stack có vùng reserved và các trang thực sự committed/touched khác nhau.

Tuy vậy, 1.000 platform threads với stack reservation 1 MiB có thể tạo áp lực địa chỉ ảo/native memory cao hơn nhiều so với 100 threads. Khi tăng `maxThreads`, nhớ kiểm tra budget ngoài heap.

### 3.6. Virtual threads

Ở những cấu hình Tomcat/JDK dùng virtual threads, mỗi virtual thread không tương đương một platform OS thread có stack native riêng. Phần stack/continuation có thể được quản lý trong heap; JVM vẫn có carrier threads và native overhead.

Virtual threads giúp thay đổi mô hình chi phí đồng thời, **không loại bỏ heap pressure, pinned threads, connection pool contention hoặc native memory**. Không sử dụng công thức “số virtual threads × Xss” như platform threads, và cũng không coi virtual threads là bộ nhớ miễn phí.

### 3.7. Direct buffers và native libraries

Java NIO `ByteBuffer.allocateDirect` dùng memory ngoài Java heap cho dữ liệu buffer, tùy JVM implementation. Tomcat NIO, TLS, HTTP clients hoặc WebSocket binary transfers có thể cần buffers; nhiều thư viện như Netty, compression và JNI có chiến lược native allocation riêng.

`-XX:MaxDirectMemorySize` có thể giới hạn một phạm vi direct-buffer memory do JVM quản lý, nhưng **không phải giới hạn mọi allocation native**. Một library có thể gọi native `malloc`/`Unsafe` hoặc dùng memory-mapped regions với semantics khác.

### 3.8. Reserved, committed và resident không giống nhau

| Khái niệm | Ý nghĩa ngắn | Có phải RAM đang dùng thực? |
|---|---|---|
| Virtual/reserved address space | Vùng địa chỉ ảo được dành, có thể chưa chạm trang | Không nhất thiết |
| Committed | Vùng bộ nhớ logic/OS đã commit theo subsystem | Không đồng nhất hoàn toàn với RSS |
| Resident Set Size (RSS) | Các trang vật lý hiện resident cho process theo OS metric | Gần hơn, nhưng không phải toàn cgroup usage |
| Java heap used | Bytes objects trong heap theo JVM | Không chứa native và phần heap trống đã committed |
| Cgroup memory usage | Memory được kernel tính cho cgroup | Có thể gồm page cache/tmpfs và nhiều tiến trình |

`VIRT` rất lớn trong `top` không tự chứng minh Java dùng ngần ấy RAM. Ngược lại, heap used thấp không loại trừ native leak hoặc cgroup OOM.

## 4. Hiểu đúng -Xms, -Xmx và các tùy chọn phần trăm

### 4.1. -Xmx: trần Java heap

~~~text
-Xmx1024m
-Xmx2g
~~~

Đây là ví dụ đặt heap tối đa. Ký hiệu `m`/`g` được JVM giải thích theo bội số nhị phân trong các tùy chọn heap thông dụng. Trần này không phải “JVM process sẽ dùng đúng ngần ấy RAM” và càng không phải hard limit của container.

### 4.2. -Xms: kích thước heap ban đầu

~~~text
-Xms512m
-Xmx1024m
~~~

`-Xms` đặt kích thước heap khởi tạo; JVM có thể mở rộng tới `-Xmx` theo nhu cầu. Nếu đặt `-Xms = -Xmx`, heap capacity có thể ổn định hơn theo thời gian, nhưng dễ tốn committed/resident memory sớm hơn, nhất là với `-XX:+AlwaysPreTouch`.

Trong môi trường container nhỏ, không nên tự động đặt `-Xms = -Xmx` nếu chưa đo peak, startup memory, GC behavior và khả năng sống chung với native allocations.

### 4.3. -XX:MaxRAMPercentage

Với HotSpot có container support, khi không đặt `-Xmx` tường minh, JVM có thể chọn heap maximum dựa trên memory khả dụng:

~~~text
-XX:MaxRAMPercentage=60.0
~~~

Ví dụ cgroup limit 2 GiB: tỷ lệ 60% gợi ý heap max xấp xỉ **1,2 GiB**, còn phải xét JVM ergonomics, rounding và flags khác. Phần 40% còn lại **không đương nhiên là dự phòng đủ**, vì ứng dụng có thể dùng off-heap lớn.

Theo Java 21 HotSpot documentation, mặc định `MaxRAMPercentage` là **25%**, nhưng đây là mặc định của JDK/version cụ thể, không nên dùng như một lời khuyên sizing. Đọc effective flags của đúng JVM đang chạy.

### 4.4. Tương tác với -Xmx

Khi `-Xmx` được đặt tường minh, nó quyết định trần heap; đừng mong `MaxRAMPercentage` tự giới hạn thêm `-Xmx`. Đặt đồng thời có thể gây hiểu nhầm; nên chọn một chiến lược và **xác minh giá trị MaxHeapSize thực tế**.

### 4.5. InitialRAMPercentage và MinRAMPercentage

- `-XX:InitialRAMPercentage` tham gia tính heap khởi tạo khi không dùng `-Xms` tường minh.
- `-XX:MaxRAMPercentage` tham gia tính maximum heap.
- `-XX:MinRAMPercentage` là tùy chọn dùng trong trường hợp heap nhỏ theo HotSpot ergonomics; tên gọi dễ khiến nhầm là “minimum heap”.

Đừng coi `MinRAMPercentage` là công cụ tương đương `-Xms`. Hiệu lực của các options phụ thuộc phiên bản JDK và tham số được đặt tường minh.

### 4.6. Container awareness của JVM

HotSpot JDK hiện đại trên Linux thường bật `-XX:+UseContainerSupport` theo mặc định. Nó giúp JVM biết hạn mức CPU/RAM theo cgroup khi hỗ trợ runtime và hệ thống cgroup tương ứng.

Các điều kiện cần xác minh:

- JDK vendor, version/update có hỗ trợ cgroup v1/v2 của host không?
- Có vô tình đặt `-XX:-UseContainerSupport` không?
- Cgroup thực tế có memory limit hay `max` (không giới hạn)?
- Có `-XX:MaxRAM` hay flag heap khác override cách tính không?
- Có JVM/container startup script inject thêm flags không?

**Không dựa vào việc JVM “tự hiểu container” mà bỏ bước kiểm chứng**. Trên các JDK cũ hoặc môi trường đặc biệt, JVM có thể suy theo RAM host, dẫn tới heap quá lớn cho container.

### 4.7. Khi nào chọn fixed Xmx hay percentage?

| Cách đặt | Ưu điểm | Cần tránh |
|---|---|---|
| `-Xmx1024m` | Dễ kiểm soát, tái lập kết quả giữa lần chạy cùng cấu hình | Quá lớn khi limit đổi hoặc deploy sang môi trường nhỏ |
| `-XX:MaxRAMPercentage=55.0` | Tự co giãn theo RAM khả dụng mà JVM nhận diện | Native memory/headroom thay đổi, sizing thiếu ổn định nếu limit không rõ |
| `-Xms512m -Xmx1024m` | Kiểm soát initial và maximum rõ ràng | Heap expansion/GC cần đo |
| `-Xms1024m -Xmx1024m` | Tránh thay capacity heap khi tải tăng | RSS/commitment sớm, ít elastic memory |
| Không đặt flags | Ít cấu hình, dựa JVM ergonomics | Mặc định có thể không phù hợp workload và container |

Ưu tiên **một cấu hình được đo, giải thích và có kiểm chứng**, không coi fixed hay percentage là luôn tốt hơn.

## 5. Xác định hạn mức khả dụng trước khi tính heap

### 5.1. Trên host Linux

Các lệnh chỉ đọc trong môi trường có quyền:

~~~bash
free -h
cat /proc/meminfo | head -n 15
ulimit -a
~~~

`free -h` phản ánh memory host, không nhất thiết là limit của container. `ulimit -a` có thể hiển thị resource limits ảnh hưởng tiến trình nhưng **không thay thế** cgroup memory limit.

Trên máy chạy nhiều process, cần thu RSS/working set của các tiến trình và chi phí OS vào thời điểm tải cao, không sử dụng riêng số RAM còn trống ở thời điểm ít tải.

### 5.2. Trên Linux cgroup v2

Các file thường có trong namespace cgroup phù hợp:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

`memory.max` cho limit (hoặc `max` nếu không đặt giới hạn tại level đó). `memory.current` cho memory đang được tính vào cgroup. `memory.events` hỗ trợ nhận diện `oom`/`oom_kill` và những sự kiện liên quan.

Đường dẫn thực tế phụ thuộc cgroup namespace, mount layout và quyền. Không khẳng định mọi hệ Linux đều có v2 ở đúng `/sys/fs/cgroup`. Một số kernel không cung cấp `memory.peak` ở bối cảnh bạn đang chạy.

### 5.3. Trên cgroup v1

Ví dụ đường dẫn thường gặp:

~~~bash
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
~~~

Với v1, giá trị limit có thể là số sentinel rất lớn biểu thị thực tế không giới hạn; không coi số đó là RAM vật lý để tính heap. Cần xác minh hierarchy và effective limit, đặc biệt nếu process chạy trong nested cgroups.

### 5.4. Xem JVM nhìn thấy gì

Trên JDK HotSpot có hỗ trợ:

~~~bash
java -XshowSettings:system -version
java -XshowSettings:vm -version
java -XX:+PrintFlagsFinal -version
~~~

Có thể lọc flags bằng công cụ OS, nhưng cần nhớ những lệnh gọi `java` mới **không phản ánh hoàn toàn startup args của Tomcat đã chạy**. Để kiểm tra runtime Tomcat thật, dùng `jcmd <PID> VM.flags` hoặc startup configuration đã xác minh.

### 5.5. Chẩn đoán container detection

Khi test JVM start trong môi trường có quyền, có thể bật:

~~~text
-Xlog:os+container=info
~~~

Hoặc dùng `-Xlog:os+container=trace` trong lab nếu cần chi tiết. Đừng bật verbose container tracing vĩnh viễn nếu logging overhead và dữ liệu diagnostic không cần thiết.

### 5.6. Kubernetes: đọc cấu hình và trạng thái

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl top pod <pod-name> -n <namespace> --containers
~~~

`describe` giúp xem resource requests/limits và trạng thái gần đây; `top` cung cấp snapshot theo metrics pipeline. Giá trị `top` không nhất thiết đồng nhất với `memory.current`, RSS của JVM hoặc `jcmd`.

Trong bài thực hành, thay placeholders bằng Pod/namespace được phép truy cập; không chạy stress hoặc thay manifests trên production mà không có quy trình phê duyệt.

## 6. Công thức memory budget thực dụng

### 6.1. Tư duy theo hạn mức và peak

Một mô hình để lập kế hoạch:

~~~text
Memory limit có hiệu lực (L)
  >= Java heap peak / maximum commitment (H)
   + Metaspace, Code Cache, JVM internals, GC (J)
   + Platform thread stacks/native state (T)
   + Direct/other off-heap & JNI/native allocations (D)
   + Other processes, page cache, tmpfs charged to cgroup (C)
   + Safety headroom cho spike, đo sai và rolling conditions (S)
~~~

Đây là **mô hình ước lượng**, không phải phương trình có thể cộng trực tiếp từ `RSS + heap committed + NMT` mà không gặp double-counting.

Trong giai đoạn thiết kế dùng giới hạn bảo thủ:

~~~text
Candidate Xmx <= L - (J_peak + T_peak + D_peak + C_peak + S)
~~~

Sau đó đo trên **tải đại diện và tình huống cực trị** để hiệu chỉnh các khoản. Không tính `L` từ Kubernetes `requests.memory` nếu container có `limits.memory` thấp/cao hơn.

### 6.2. Phải có headroom

Không nên dùng toàn bộ phần dư sau một lượt benchmark ngắn làm heap. Cần dự phòng cho:

- Startup/redeploy, classloading, JIT/Code Cache.
- HTTP burst, upload/binary buffers và WebSocket connections.
- GC metadata/tables biến động.
- Tăng temporary native allocations.
- Filesystem cache hoặc tmpfs trong cùng cgroup.
- Collector/metrics agents trong cùng container.
- Sự thay đổi của JDK, dependencies, traffic mix.

Không có con số safety margin cố định đúng cho mọi ứng dụng. Tỷ lệ dự phòng cần xuất phát từ **biến thiên đo được**, nguy cơ OOM, khả năng hồi phục và giới hạn SLO.

### 6.3. Cần phân biệt limit và target

Ví dụ cgroup limit là 2 GiB, ứng dụng có thể không nên liên tục dùng 2 GiB. Target vận hành có thể thấp hơn limit để hấp thụ spike và tránh kernel OOM. Nếu peak cgroup usage sát limit ngay trong workload bình thường, cấu hình không có đủ biên an toàn.

### 6.4. Native memory dự báo thường không cố định

Metaspace tăng khi classloading, thread stacks tùy concurrency, direct buffers tùy HTTP/WebSocket load, page cache tùy read/write. Dùng **số đo peak/upper-bound bảo thủ** thay vì lấy mean ở lúc ít tải.

## 7. Ví dụ sizing: Tomcat trong container 2 GiB

### 7.1. Giả định minh họa

Một container Tomcat có:

~~~text
resources.limits.memory = 2Gi = 2048 MiB
JDK: HotSpot 21, container support hoạt động
WAR: REST API, có JDBC và một số cache
Tomcat process: phần lớn memory trong container
~~~

Trong staging, đo ở tải có kiểm soát và ước tính:

| Khoản mục | Ngân sách giả định |
|---|---:|
| Candidate Java heap max | 1024 MiB |
| JVM internals, Metaspace, Code Cache, GC | 240 MiB |
| Platform threads và native thread state | 180 MiB |
| Direct/off-heap, TLS/native buffers | 200 MiB |
| Page cache/tmpfs/other cgroup charges | 150 MiB |
| Headroom chưa phân bổ | 254 MiB |
| **Tổng** | **2048 MiB** |

Các giá trị là **ví dụ về cách phân bổ**, không phải mặc định Tomcat, không phải dữ liệu đo thật và không phải bảo đảm rằng mọi workload có peak đúng như vậy.

### 7.2. Một cấu hình khởi đầu có thể thử

~~~text
-Xms512m
-Xmx1024m
~~~

Giải thích:

- `-Xmx1024m` giới hạn Java heap ở khoảng 1 GiB.
- `-Xms512m` để heap khởi tạo nhỏ hơn max.
- Phần memory còn lại dành cho native, direct, stack, cache và headroom theo ngân sách.

Đây là **candidate để kiểm thử**, không phải cấu hình production đã được chứng minh.

### 7.3. Nếu dùng MaxRAMPercentage

Trong cùng 2 GiB cgroup:

~~~text
-XX:MaxRAMPercentage=50.0
~~~

Nếu JVM nhận đúng memory limit và không có `-Xmx` override, trần heap dự kiến xấp xỉ 1 GiB. Cần kiểm tra `MaxHeapSize` thực tế bằng runtime flags vì heap sizing có thể chịu rounding/ergonomics.

**Không đặt đồng thời `-Xmx1024m` và `MaxRAMPercentage=50` rồi khẳng định cả hai cùng giới hạn heap.** Chọn cách diễn giải thống nhất.

### 7.4. Vì sao -Xmx1800m rủi ro?

Với limit 2048 MiB, `-Xmx1800m` chỉ để lại 248 MiB cho **mọi** native/direct/stack/cache và headroom khác. Một Tomcat có nhiều threads, JDBC/TLS buffers, Metaspace và native allocations có thể vượt ngân sách ngay cả khi heap chưa đầy.

Nếu container bị OOMKilled, **tăng -Xmx** thường chỉ làm rủi ro tăng. Cần phân loại lỗi và đo thành phần ngoài heap trước khi quyết định.

### 7.5. Nếu cache cần heap > 1 GiB?

Có thể xem xét:

- Nâng container memory limit theo capacity planning.
- Giảm cache hoặc đặt eviction/TTL.
- Giảm data retained trong HttpSession.
- Stream thay vì giữ toàn bộ response/file trong heap.
- Tối ưu allocations/liveness trước khi nâng heap.
- Điều chỉnh concurrency/buffers nếu đang giữ nhiều request cùng lúc.

Không bóp `Metaspace`, direct memory và thread stack quá mức để “nhường” heap một cách cơ học.

## 8. Ví dụ sizing: nhiều dịch vụ cùng một VM

### 8.1. RAM host không phải ngân sách riêng của Tomcat

Giả sử VM có 8 GiB RAM và chạy:

- OS/kernel/agents.
- Reverse proxy.
- Một cache hoặc database nhỏ.
- Một hoặc hai Tomcat instances.

Nếu lấy 8 GiB × 75% = 6 GiB làm `-Xmx` cho Tomcat, các process còn lại có thể thiếu RAM dù Tomcat không gặp `Java heap space`.

### 8.2. Phân bổ host-level memory

Ví dụ **giả định**, không phải số đo:

| Khoản | Dự toán |
|---|---:|
| RAM host | 8192 MiB |
| OS/cache/monitoring và biến động | 1536 MiB |
| DB/proxy/other services | 2048 MiB |
| Tổng budget cho Tomcat processes | 3072 MiB |
| Host safety headroom | 1536 MiB |

Sau đó phải phân bổ `3072 MiB` tiếp theo **mỗi Tomcat JVM**, vì mỗi instance có heap và native overhead riêng. Nếu là hai instances, không thể cả hai cùng đặt `-Xmx3g` trong budget này.

### 8.3. systemd MemoryMax

Trên một host áp dụng cgroup bằng systemd, `MemoryMax` có thể tạo giới hạn memory riêng cho unit/service phù hợp:

~~~ini
[Service]
User=tomcat
Group=tomcat
MemoryMax=3G
~~~

Đây chỉ là một đoạn unit minh họa. Khi Tomcat chạy dưới service wrapper hoặc có nhiều subprocess, phải xác minh cgroup membership và effective memory limit. `MemoryMax` là hạn mức unit, không tự đặt `-Xmx` cho JVM. Cần định nghĩa heap budget bên trong.

### 8.4. Docker không có limit rõ ràng

Một container Docker không được đặt memory limit có thể khiến JVM suy RAM host hoặc giới hạn từ cgroup cha. Khi deployment chuyển sang node lớn hơn/nhỏ hơn, `MaxRAMPercentage` có thể dẫn tới heap max thay đổi ngoài ý định.

Trước khi chọn percentage, hãy xác nhận container được cấp hạn mức **rõ ràng và ổn định**, hoặc chọn fixed heap với cơ chế kiểm soát memory ngoài JVM riêng.

## 9. Triển khai heap budget trong Kubernetes

### 9.1. Ví dụ Deployment tối giản về memory

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tomcat-shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: tomcat-shop
  template:
    metadata:
      labels:
        app: tomcat-shop
    spec:
      containers:
        - name: tomcat
          image: registry.example.test/apps/tomcat-shop:11-jdk21
          resources:
            requests:
              cpu: "500m"
              memory: "1536Mi"
            limits:
              memory: "2Gi"
          env:
            - name: CATALINA_OPTS
              value: "-Xms512m -Xmx1024m"
          ports:
            - containerPort: 8080
~~~

Đây là **ví dụ tập trung vào memory**, không phải một manifest production đầy đủ: còn thiếu readiness/liveness/startup probes, secret management, securityContext, volumes, rollout strategy và chính sách CPU phù hợp.

Quan trọng: `CATALINA_OPTS` được Tomcat startup scripts như `catalina.sh` đọc. Nếu container chạy JVM trực tiếp bằng custom entrypoint, biến này **có thể không được áp dụng**. Cần kiểm tra cách image khởi động Tomcat và effective VM flags.

### 9.2. Sao không đặt request bằng đúng heap max?

`requests.memory` phản ánh nhu cầu memory container cho scheduling/QoS, chứ không chỉ heap. Khi `-Xmx1024m`, container vẫn cần native allocations, buffers, page cache và headroom.

Ví dụ `requests.memory: 1536Mi` là một giả định scheduling dựa trên mức memory thường dùng; phải điều chỉnh theo **steady-state cgroup usage**. Nếu workload thường dùng 1,7 GiB, request 1,5 GiB có thể chưa phản ánh đúng nhu cầu khi node pressure.

### 9.3. Nếu dùng percentage thay cho fixed heap

Ví dụ trong `env` khi runtime hỗ trợ:

~~~yaml
env:
  - name: CATALINA_OPTS
    value: "-XX:InitialRAMPercentage=25.0 -XX:MaxRAMPercentage=50.0"
~~~

Đừng đồng thời thêm `-Xmx` nếu muốn `MaxRAMPercentage` quyết định heap max. Cần xác minh JVM đọc đúng cgroup limit: khi chạy trong container 2 GiB, heap trần dự kiến khoảng 1 GiB. Với image/JDK khác có thể có flags bổ sung.

### 9.4. Tmpfs và emptyDir có thể làm vượt limit

Một Pod có volume:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      medium: Memory
      sizeLimit: "256Mi"
~~~

Nếu Tomcat hoặc app ghi temporary files vào tmpfs đó, memory-backed files có thể được tính vào memory usage của container đang ghi. Có `sizeLimit` không có nghĩa tmpfs được cấp **thêm RAM ngoài cgroup limit**.

Khi upload/export lớn, cần xác minh staging path, `java.io.tmpdir` và volume mounting. Một container có heap vừa đủ vẫn có thể OOMKilled nếu file tạm chiếm memory-backed volume.

### 9.5. Pod có sidecar

Trong Pod có Tomcat và log collector sidecar, mỗi container thường có resource settings/cgroup riêng. Nếu một policy của tổ chức có Pod-level budgeting hoặc node memory pressure, cần đánh giá cả Pod và các containers.

Không tự động trừ memory của sidecar khỏi **container-specific** `limits.memory` của Tomcat như thể chúng có chung một giới hạn; nhưng phải cộng chúng khi lập kế hoạch tổng memory request/limit của Pod và node.

### 9.6. Lý do restart

Các lệnh chỉ đọc để điều tra:

~~~bash
kubectl get pod <pod-name> -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous
~~~

`OOMKilled` trong container last state là dấu hiệu quan trọng của kernel/container memory limit. Exit code `137` thường liên quan SIGKILL và có thể xuất hiện khi OOM, nhưng **một mình 137 không đủ chứng minh OOM**. Xem `Last State`, node events, cgroup OOM counters và monitoring cùng thời điểm.

## 10. Đặt tùy chọn JVM ở đâu khi chạy Tomcat?

### 10.1. Startup bằng catalina.sh/catalina.bat

Tomcat startup scripts hỗ trợ `CATALINA_OPTS` cho các tùy chọn JVM khi chạy Tomcat. Với Unix, có thể dùng `setenv.sh` ở vị trí được Tomcat scripts hỗ trợ, thường `CATALINA_BASE/bin/setenv.sh` hoặc `CATALINA_HOME/bin/setenv.sh` khi thích hợp.

Ví dụ đoạn shell:

~~~sh
CATALINA_OPTS="-Xms512m -Xmx1024m"
export CATALINA_OPTS
~~~

`CATALINA_OPTS` ưu tiên phù hợp hơn `JAVA_OPTS` cho heap của tiến trình server vì `JAVA_OPTS` còn có thể áp dụng cho các lệnh stop hoặc helper trong startup scripts.

**Không suy ra rằng file setenv.sh luôn có hiệu lực**. Custom launch scripts, Docker entrypoints, systemd units và Windows Service có thể bỏ qua nó.

### 10.2. systemd

Một systemd unit có thể dùng Environment/EnvironmentFile nếu `ExecStart` gọi Tomcat startup script đọc `CATALINA_OPTS`:

~~~ini
[Service]
User=tomcat
Group=tomcat
Environment="CATALINA_OPTS=-Xms512m -Xmx1024m"
MemoryMax=2G
~~~

Snippet không phải unit hoàn chỉnh. `MemoryMax` giới hạn memory của unit qua cgroup; `-Xmx` chỉ giới hạn heap. Nếu unit thực thi `/usr/bin/java` trực tiếp, hãy đảm bảo flags có mặt trong JVM command line thực tế thay vì chỉ đặt biến không được script đọc.

### 10.3. Docker

Một image có `catalina.sh run` làm entrypoint có thể đọc:

~~~dockerfile
ENV CATALINA_OPTS="-Xms512m -Xmx1024m"
~~~

Nếu image tự viết `ENTRYPOINT ["java", "..."]`, cách này chưa chắc có hiệu lực. Trong Docker/Kubernetes, `JAVA_TOOL_OPTIONS` thường được JVM đọc khi khởi tạo, nhưng nó có phạm vi rộng hơn và có thể ảnh hưởng cả các Java subprocess khác.

Đừng chọn flag injection theo giả định; dùng `VM.command_line`/`VM.flags` để xác minh.

### 10.4. Windows Service

Khi Tomcat chạy qua Windows Service/Apache Commons Daemon Procrun, `setenv.bat` và biến môi trường startup scripts có thể **không được service dùng**. Cần đặt initial/maximum heap và Java options ở cấu hình service wrapper được cài đặt, ví dụ bảng Java trong công cụ service configuration.

Không sửa giá trị registry/service tùy tiện trên production. Kiểm tra service name, account, process restart behavior và native/service memory limits.

### 10.5. Nếu dùng một file JVM option

Một số deployment chọn `JDK_JAVA_OPTIONS` hoặc một JVM options file qua launcher. Chúng có semantics/phạm vi khác nhau và không phải Tomcat properties. Kiểm tra JDK documentation và launch command thực tế; tránh để cùng option lặp lại tại nhiều nơi khó đoán thứ tự precedence.

### 10.6. Tránh để credentials trong arguments

`VM.command_line`, process inspection và crash diagnostics có thể làm lộ JVM system properties chứa password. Không đưa secret vào `-D...` để tiện debug nếu tổ chức không có chính sách bảo vệ process arguments.

Thông số heap bản thân không nhạy cảm, nhưng khi chụp toàn bộ startup command để lưu baseline phải redact credentials.

## 11. Xác minh cấu hình đã thực sự có hiệu lực

### 11.1. Kiểm tra startup args của Tomcat đang chạy

Trong môi trường có JDK tools và quyền attach:

~~~bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> VM.info
jcmd <PID> GC.heap_info
~~~

`<PID>` là PID của JVM Tomcat thực tế. `VM.command_line` có thể chứa secrets, nên giới hạn nơi lưu output và quyền truy cập.

Lưu ý: `VM.flags` hiển thị nhiều tham số runtime, nhưng không nhất thiết hiển thị mọi giá trị theo cách dễ hiểu ở tất cả JDK vendors/versions. Khi cần, kiểm tra `-XX:+PrintFlagsFinal` ở một JVM test có cùng flags và memory limit.

### 11.2. Đừng chỉ kiểm tra JAVA_OPTS trong shell

Bạn có thể mở terminal trong container và thấy:

~~~bash
echo "$CATALINA_OPTS"
~~~

Điều này **không chứng minh** biến đã tồn tại khi JVM Tomcat được start hoặc được launcher dùng. Một shell tương tác sau deploy có thể nhận môi trường khác.

Tốt hơn: đối chiếu PID thực tế, JVM flags và startup logs đã được bảo vệ.

### 11.3. Ví dụ xác minh MaxHeapSize

Khi phát hiện `MaxHeapSize` theo JVM flags, chuyển byte sang MiB:

~~~text
max_heap_MiB = MaxHeapSize_bytes / (1024 * 1024)
~~~

Một kết quả khoảng 1024 MiB chứng minh JVM chọn heap max gần `-Xmx1024m` hoặc tỷ lệ tương đương trong environment đó. Nó **không chứng minh native headroom đủ**; vẫn cần đo cgroup memory usage ở tải.

### 11.4. Kiểm tra JVM container support

~~~bash
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version
~~~

Nếu JVM lệnh test không chạy trong cùng cgroup/process environment như Tomcat, kết quả container detection có thể khác. Với runtime đã chạy, ưu tiên `jcmd VM.info` và metrics cgroup của đúng tiến trình.

### 11.5. Trình tự xác minh sau deploy

1. Xác định PID/process start time và container ID.
2. Đọc effective memory cgroup limit.
3. Đọc heap max/initial đã được JVM áp dụng.
4. Đọc current RSS và cgroup usage ở tải thấp.
5. Theo dõi startup, classloading, JIT và pool warmup.
6. Kiểm tra GC/heap used sau warmup.
7. Chạy representative load để xem peak và headroom.
8. Ghi kết quả vào deployment baseline.

Không xác nhận “đã cấu hình thành công” chỉ vì manifest hoặc environment file chứa giá trị mới.

## 12. Số đo cần thu để chọn heap

### 12.1. Ba tầng telemetry

| Tầng | Metric điển hình | Dùng để hiểu |
|---|---|---|
| JVM heap | Heap used, committed/max; old-gen/live-set sau GC | Có đủ heap cho Java objects không |
| JVM ngoài heap | Metaspace/code cache, direct buffer, NMT native categories, thread count | Thành phần nào tiêu thụ memory khác heap |
| OS/cgroup | RSS, cgroup current/peak, OOM events, page cache/tmpfs | Tiến trình/container có gần limit không |

Đừng lấy giá trị **heap used** rồi so trực tiếp với cgroup limit mà bỏ qua committed heap và native memory.

### 12.2. Độ đo live-set sau GC

Khi GC thu hồi object tạm, heap used có thể giảm. Mức used ổn định sau những lần thu hồi phù hợp giúp ước lượng **live-set** của ứng dụng.

Ví dụ giả lập:

~~~text
Heap max:             1024 MiB
Heap used before GC:   850 MiB
Heap used after GC:    430 MiB
Heap used peak:        940 MiB
~~~

Mức `430 MiB` sau GC có thể đại diện cho một phần live-set ở thời điểm đó, nhưng không bảo đảm live-set dưới tải cao nhất cũng chỉ 430 MiB. Cần xem các đợt tải, caches, sessions và thời gian dài.

### 12.3. Allocation rate và áp lực GC

Một ứng dụng có live-set nhỏ nhưng tạo rất nhiều object tạm có thể có allocation rate cao và GC pause/CPU đáng kể. Chọn heap quá nhỏ có thể khiến GC thường xuyên hơn, trong khi heap quá lớn có thể làm footprint tăng mà không cải thiện SLO.

Vì vậy so sánh các cấu hình bằng:

- Allocation rate bytes/s.
- GC pause p95/p99/max và total GC time.
- Frequency of young/mixed/full collections.
- Post-GC occupancy và old-generation trend.
- Throughput, error rate và tail latency.
- RSS/cgroup usage peak.

Đừng chọn heap lớn nhất chỉ vì Full GC hiếm nhất; phải xem tổng latency và chi phí bộ nhớ.

### 12.4. Java MemoryMXBean

JMX `java.lang:type=Memory` có `HeapMemoryUsage` và `NonHeapMemoryUsage`. Các `MemoryPoolMXBeans` phân rã theo heap pools/Metaspace/Code Cache tùy collector.

`NonHeapMemoryUsage` của JVM **không bao trùm mọi native allocation**. Nó không thay `RSS`, cgroup telemetry hoặc NMT.

### 12.5. Direct buffer metrics

JVM `BufferPoolMXBeans` có thể báo `direct` và `mapped`:

~~~text
java.nio:type=BufferPool,name=direct
java.nio:type=BufferPool,name=mapped
~~~

Các MBeans có `Count`, `MemoryUsed`, `TotalCapacity` tùy JDK. Dùng để theo dõi các buffer pools JVM biết, nhưng đừng khẳng định mọi native allocation của thư viện đều hiện ở đây.

### 12.6. Threads và connection load

Một Tomcat NIO với nhiều HTTP keep-alive connections có thể không cần platform thread riêng cho mỗi connection. Trong khi đó các application executors, scheduled jobs và blocking request handlers có thể tạo nhiều threads.

Ghi:

- Current Tomcat Connector/Executor busy threads.
- JVM platform thread counts.
- Number of open connections.
- Sessions/caches đang giữ references.
- Concurrency và request payload sizes.

Khi tăng `maxThreads` hoặc application concurrency, lặp lại memory sizing vì T_peak và live-set có thể tăng.

### 12.7. Telemetry gợi ý cho dashboard

~~~text
jvm_memory_used_bytes{area="heap"}
jvm_memory_committed_bytes{area="heap"}
jvm_memory_max_bytes{area="heap"}
jvm_threads_live_threads
jvm_gc_pause_seconds_count
jvm_gc_pause_seconds_sum
process_resident_memory_bytes
container_memory_usage_or_working_set_bytes
container_memory_limit_bytes
cgroup_memory_oom_kill_total
tomcat_connector_current_threads_busy
~~~

**Các tên trên chỉ là tên gợi ý theo hệ sinh thái metrics, không phải cam kết rằng một exporter cụ thể sẽ xuất đúng mọi tên.** Tên/thẻ của Micrometer, OpenTelemetry, Prometheus JMX Exporter và container metric collectors khác nhau. Ghi rõ metric source/semantics khi lập dashboard.

## 13. Native Memory Tracking (NMT)

### 13.1. NMT dùng để làm gì?

HotSpot Native Memory Tracking giúp phân loại một số vùng memory do JVM sử dụng, ví dụ Java Heap, Class/Metaspace, Thread, Code, GC, Compiler, Internal và các category khác.

NMT phân biệt **reserved** và **committed** memory. Nó có overhead và **không nhất thiết theo dõi mọi native allocation bên ngoài JVM**, như một số allocations của JNI hoặc third-party libraries.

### 13.2. Bật NMT từ lúc khởi động JVM

Ví dụ trong `CATALINA_OPTS` của staging:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Muốn granularity sâu hơn có `detail` với overhead lớn hơn. Bật NMT cần được tính vào chi phí đo; lựa chọn summary/detail phải phù hợp hoàn cảnh, không mặc định bật chế độ nặng cho mọi production instance.

### 13.3. Lấy báo cáo NMT

Với PID Tomcat:

~~~bash
jcmd <PID> VM.native_memory summary scale=MB
~~~

Nếu NMT chưa bật khi JVM khởi động, lệnh có thể báo tracking chưa được kích hoạt. Không xem đó là lỗi Tomcat; cần lên kế hoạch bật theo quy trình restart/deployment được phép.

### 13.4. So sánh NMT theo thời gian

Khi NMT bật, có thể lấy baseline:

~~~bash
jcmd <PID> VM.native_memory baseline
~~~

Sau representative load, xem phần thay đổi:

~~~bash
jcmd <PID> VM.native_memory summary.diff scale=MB
~~~

Kiểm tra cú pháp trên JDK đang chạy. Dữ liệu NMT là một nguồn phân tích xu hướng; không lấy chênh lệch giữa `NMT committed` và `RSS` rồi gọi toàn bộ phần còn lại là “memory leak” vì accounting khác nhau.

### 13.5. Nếu RSS tăng mà NMT không tăng?

Có thể liên quan page cache/cgroup accounting, memory-mapped allocations, thư viện native, allocator fragmentation hoặc đo ở mốc khác nhau. Cần kết hợp:

- `/proc/<PID>/status` và `/proc/<PID>/smaps_rollup` khi được phép.
- Cgroup `memory.stat` để xem loại memory charges.
- BufferPoolMXBeans.
- Load profile và native library usage.
- Profiler phù hợp với overhead đã đánh giá.

Không tăng heap để chữa native memory spike không liên quan heap.

## 14. GC và kích thước heap: độ trễ đổi lấy headroom

### 14.1. Heap nhỏ quá

Một heap quá nhỏ so với live-set hoặc allocation bursts có thể gây:

- GC thường xuyên, GC CPU tăng.
- Allocation stalls hoặc Full GC.
- Tail latency tăng theo đợt thu gom.
- `OutOfMemoryError: Java heap space`.
- Caches bị evict nhiều hơn (tùy app), throughput giảm.

### 14.2. Heap lớn quá

Heap quá lớn so với memory budget có thể:

- Làm container cạn headroom cho native memory.
- Tăng RSS khi heap được chạm/committed.
- Kéo dài một số GC phases tùy collector/workload.
- Làm startup/pre-touch tốn thời gian/RAM.
- Giữ nhiều garbage hơn mà không cải thiện business latency.
- Khi có memory pressure, tăng nguy cơ OOM kill thay vì OOME có thể xử lý.

Không đánh giá dựa vào `heap max` một mình; quan sát live-set, pause SLO và process/cgroup peak.

### 14.3. G1, ZGC và collector khác

Collector lựa chọn ảnh hưởng latency/throughput/footprint. Tomcat không tự quyết định một collector bắt buộc; JVM/JDK và startup flags mới quyết định.

- G1 thường là mặc định trên nhiều cấu hình HotSpot server JDK hiện đại, nhưng phải xác minh.
- ZGC ưu tiên độ trễ thấp trong một số workload; footprint và CPU tradeoffs phụ thuộc JDK/version.
- Serial/Parallel/Shenandoah hoặc collectors khác có applicability riêng.

Không thay collector, heap size, request thread pool và JDK version **cùng một lần** rồi kết luận yếu tố nào làm performance thay đổi.

### 14.4. GC logging

Ví dụ với HotSpot JDK hỗ trợ unified logging:

~~~text
-Xlog:gc*:file=/srv/tomcat/secure-logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Tạo directory trước và cấp quyền ghi phù hợp. GC log không tự thay thế container OOM event logs. Ghi rõ cấu hình và giữ đồng nhất giữa before/after measurements.

### 14.5. Pause và tail latency

Nếu p99 HTTP latency tăng cùng thời điểm GC pause kéo dài, cần kiểm tra correlation. Tuy nhiên không được khẳng định “GC gây ra mọi p99 spike” khi chưa đối chiếu trace, CPU throttling, downstream waits và hàng đợi.

Với response streaming/async, duration đo ở AccessLogValve có semantics khác từng business operation; đo đúng lifecycle.

## 15. Cách Tomcat và ứng dụng làm tăng heap

### 15.1. HttpSession và retained objects

Nếu mỗi session giữ một object graph lớn:

~~~text
100,000 sessions × 20 KiB/session ≈ 1.9 GiB
~~~

Đây là phép ước lượng đơn giản, không tính JVM object overhead, sharing, serialization và GC fragmentation. Nó cho thấy không thể chọn heap chỉ theo requests/giây; **session count × retained size** cũng quan trọng.

Không lưu kết quả query lớn, file upload hoặc security credentials dạng raw trong session. Giới hạn session timeout, dọn attribute đúng lifecycle và cân nhắc external state store theo yêu cầu nghiệp vụ.

### 15.2. Nhiều WAR trên một Tomcat

Mỗi WAR có classloader và các caches/registries riêng. Khi chạy nhiều WAR trong cùng JVM, tổng memory có thể tăng theo số ứng dụng. Một cấu hình `-Xmx` đủ cho một WAR không nhất thiết đủ cho ba WAR khi tải độc lập.

Cần đánh giá:

- Metaspace/class count.
- Static caches và singleton references.
- HTTP sessions của từng Context.
- App-specific executors/schedulers.
- JDBC pools và library direct buffers.
- Classloader cleanup khi reload/undeploy.

### 15.3. Request concurrency và buffer amplification

Ví dụ ứng dụng tạm giữ 2 MiB dữ liệu mỗi request:

~~~text
200 concurrent requests × 2 MiB = 400 MiB
~~~

Chưa kể object headers, JSON parser allocations và các buffer khác. Tăng request concurrency có thể làm Java heap peak và native buffers tăng đồng thời. Vì vậy sizing heap phải phối hợp giới hạn concurrency, payload và queue.

### 15.4. Upload và response streaming

Tránh đọc file upload lớn thành một `byte[]` nếu nghiệp vụ có thể stream/ghi ra disk với limit. Multipart processing có thể dùng temp disk, nhưng library ứng dụng cũng có thể buffer một phần trong heap hoặc direct memory.

Với file download/report, chọn streaming phù hợp, không để hàng trăm request cùng materialize toàn bộ file trong RAM.

### 15.5. WebSocket và hàng đợi outbound

Một WebSocket session có thể chiếm memory bởi connection state, encoder/decoder buffers và application subscriptions. Nếu ứng dụng tạo queue vô hạn cho slow clients, heap sẽ tăng dù số request HTTP mới thấp.

Cần per-session bounded queues, cap số messages/bytes, overflow policy và cleanup ở `@OnClose`. `AsyncRemote` không tự bảo đảm queue không bao giờ phình.

### 15.6. ThreadLocal và classloader leak

`ThreadLocal` trên thread pool sống lâu có thể giữ reference tới object của webapp sau khi undeploy, ngăn classloader được giải phóng. Tăng heap có thể chỉ trì hoãn sự cố.

Dùng lifecycle cleanup, `ThreadLocal.remove()` trong finally, dừng app-managed threads/executors và theo dõi Metaspace/heap qua nhiều lần redeploy.

## 16. Phân loại OutOfMemoryError và OOMKilled

### 16.1. Không có một kiểu “hết RAM”

| Hiện tượng | Ý nghĩa thường gặp | Việc cần xác minh |
|---|---|---|
| `OutOfMemoryError: Java heap space` | Không cấp phát được object trong heap | Live-set, GC, Xmx, caches/leaks |
| `GC overhead limit exceeded` | GC quá nhiều nhưng thu hồi rất ít trong điều kiện JVM áp dụng | Heap occupancy, allocation, GC logs |
| `OutOfMemoryError: Metaspace` | Vượt khả năng cấp phát metadata/class | Classloaders, MaxMetaspaceSize, native limit |
| `Cannot reserve ... direct buffer memory` | Direct-buffer allocation chạm giới hạn hoặc không cấp phát được | BufferPool, MaxDirectMemorySize, leaks |
| `unable to create native thread` | Không tạo được OS thread | Thread count, stack/native RAM, PID/ulimit limits |
| Process bị kernel OOM kill | Memory pressure ở cgroup/host | OOMKilled, memory.events, host events |
| SIGKILL/exit 137 | Tiến trình bị kill, có thể do OOM hoặc lệnh khác | Kernel/kubelet/service events, không đoán từ code |

### 16.2. Java heap OOME không đồng nghĩa container OOMKilled

Một `OutOfMemoryError: Java heap space` có thể được JVM ném khi không đáp ứng một object allocation trong heap. Khi đó process có thể còn sống để ghi log/heap dump, tùy cấu hình và trạng thái.

Ngược lại, kernel kill có thể xảy ra khi **cgroup memory** vượt ngưỡng; JVM có thể bị dừng mà không có Java stack trace hoặc heap dump. Vì vậy cần monitor cả JVM và kernel/container.

### 16.3. Vì sao tăng -Xmx có thể làm sự cố nặng hơn?

Nếu nguyên nhân là direct buffer leak hoặc thread/native memory, tăng heap khiến tổng budget càng chật và tăng rủi ro kernel OOM kill. Nếu nguyên nhân là Java heap leak, tăng `-Xmx` chỉ trì hoãn thời điểm thất bại.

Chỉ nâng heap khi có bằng chứng live-set hợp lý vượt heap hiện tại và **cgroup/process budget có thể hỗ trợ**.

### 16.4. Xem lỗi thật trước khi thay flag

Quy trình:

1. Xác định lỗi xảy ra trong JVM hay bị kernel/kubelet kết thúc.
2. Gắn timestamp và process/container ID.
3. Xem recent GC/heap/cgroup usage.
4. Đo threads, metaspace, direct buffer, queues và app sessions.
5. Nếu nghi native, dùng NMT/tracing phù hợp.
6. Điều tra memory leak hoặc excessive buffering nếu có.
7. Tạo candidate configuration có headroom.
8. Test dưới representative load và theo dõi độ trễ/lỗi.

### 16.5. Heap dump cần bảo vệ nghiêm ngặt

Một heap dump có thể chứa passwords, cookies, JWTs, session attributes và dữ liệu người dùng. Trên JVM HotSpot, có thể cấu hình:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/srv/tomcat/secure-dumps
~~~

Thư mục dump cần được provision trước, quyền file chặt, đủ dung lượng, encryption/retention policy và runbook xử lý. Trên container nhỏ, heap dump có thể chiếm hàng GiB và làm đầy volume; không bật mà không tính disk/ephemeral storage. Khi kernel OOM kill, JVM **không có cơ hội chắc chắn** ghi heap dump.
## 17. Quy trình chọn heap dựa trên số đo

### 17.1. Ghi ngân sách thực tế

Bước đầu xác định phạm vi mà JVM phải tôn trọng: memory của VM dùng chung, `MemoryMax` của systemd, `limits.memory` của container, hoặc cgroup giới hạn theo hệ thống khác. Ghi đơn vị MiB/GiB và đo giới hạn đang có hiệu lực, không chỉ đọc file manifest.

### 17.2. Xác minh JVM flags

~~~text
Run ID:
JDK version/vendor:
Tomcat version và WAR build:
Container limit / cgroup version:
-Xms / InitialHeapSize:
-Xmx / MaxHeapSize:
UseContainerSupport:
GC algorithm:
Thread stack size:
Direct-memory setting:
Other native flags:
~~~

Nếu Tomcat được startup bằng container entrypoint tùy biến, không được suy flags từ `CATALINA_OPTS` mà chưa đọc effective `VM.flags`.

### 17.3. Đo live-set và chi phí ngoài heap

Khi hệ thống được warm-up và chạy representative load, thu:

- Heap used sau GC, heap committed/max, allocation rate và peak.
- GC pause duration, time ratio và HTTP latency p95/p99.
- Metaspace/Code Cache, BufferPool direct/mapped.
- Số platform threads và native memory nếu đã bật NMT.
- Process RSS và cgroup memory current/peak.
- Tmpfs/page cache và những memory charges khác khi phù hợp.
- HTTP sessions, concurrent requests, WebSocket clients và outbound queues.

Không dùng một ảnh chụp lúc ít tải làm đại diện cho peak.

### 17.4. Dự toán

~~~text
L = effective process/container memory budget
H = candidate heap maximum
J = JVM metadata/GC/CodeCache/native overhead peak
T = platform thread stacks/native thread overhead peak
D = direct and other off-heap peak
C = cgroup charges ngoài JVM (page cache/tmpfs/other)
S = safety margin

Check: H + J + T + D + C + S <= L
~~~

Các khoản là **ước lượng theo nguồn đo có thể trùng kế toán**, không phải cộng thẳng một dòng từ `top` với NMT và `RSS`. Nếu phần dư cho H nhỏ hơn live-set và allocation needs, phải sửa ứng dụng hoặc cấp thêm resources thay vì đặt heap quá nhỏ.

### 17.5. Thay một biến, kiểm tra, rollback

Sau khi chọn `-Xmx` hoặc `MaxRAMPercentage`, thay **một nhóm cấu hình có mục tiêu rõ**. Giữ app build, JDK, GC, dataset, traffic mix, node limits và observability tương đương. Restart/redeploy theo runbook, xác minh flags mới rồi đo lại.

Chỉ giữ candidate nếu không có OOME/OOMKilled, memory peak có headroom, p95/p99 và HTTP errors đạt SLO, và số liệu tương đối ổn định qua nhiều runs. Nếu không, rollback, phân tích sự khác biệt trước khi thử cấu hình tiếp.

## 18. Kiểm chứng bằng load test và soak test

### 18.1. Những workload cần chọn

| Kịch bản | Rủi ro bộ nhớ cần kiểm tra |
|---|---|
| Cold start | Classloading, heap khởi tạo và JVM native setup |
| Warm steady state | Heap live-set, GC và RSS bình thường |
| Burst traffic | Object allocation, HTTP body và queue spikes |
| Nhiều HttpSessions | Session-retained objects và expiration |
| Payload lớn | Upload, JSON, compression và streaming |
| WebSocket slow consumer | Per-session queues, direct buffers, retained state |
| Slow database | Nhiều requests đang chờ và heap buffers được giữ |
| Soak kéo dài | Leak trong heap/native/metaspace |
| Redeploy/restart | Classloader cleanup, startup memory và readiness |

Không cần chạy mọi loại test trên mọi ứng dụng; chọn các workload phản ánh production thật.

### 18.2. Đừng làm test thiếu an toàn

Ở staging:

1. Dùng data không nhạy cảm và endpoint an toàn.
2. Đặt giới hạn RPS/concurrency/duration.
3. Theo dõi CPU, GC, cgroup usage, OOM events và DB pool.
4. Có ngưỡng dừng khi gần container limit hoặc error rate tăng.
5. Giữ generator đủ tài nguyên, ghi offered và completed throughput.
6. Không chạy stress-to-OOM trên production đang phục vụ người dùng.

Nếu thử thay heap tại production, ưu tiên canary/rolling change có giám sát và rollback, không làm nhiều replicas cùng lúc khi chưa có chứng cứ.

### 18.3. Heap sawtooth chưa phải leak

~~~text
Heap used
  ^
  |       /|        /|        /|
  |      / |       / |       / |
  |_____/  |______/  |______/  |___> time
          GC         GC        GC
~~~

Dạng tăng rồi giảm khi GC có thể hoàn toàn bình thường. Nghi leak khi **post-GC retained heap**, Metaspace hoặc native usage tăng bền vững dưới tải tương đương, không trở về mức ổn định sau thời gian đủ dài.

### 18.4. Khi test dài và redeploy

Theo dõi nhiều chu kỳ allocation/GC, cache growth, session expiration, application schedulers và WebSocket disconnect. Nếu workflow có deploy WAR lại trên cùng JVM, kiểm tra classloaders, Metaspace và threads sau mỗi lần redeploy.

Không cố ép Full GC lặp lại trên production chỉ để tạo đường biểu diễn đẹp; việc đó ảnh hưởng hiệu năng và không tự sửa memory leak.

### 18.5. Phải báo cả độ trễ và độ bền

Một cấu hình heap có cgroup peak thấp nhưng p99 tăng gấp đôi có thể không đạt yêu cầu. Báo cáo:

~~~text
offered_rps / completed_rps
p50 / p95 / p99 request duration
HTTP 5xx and client timeouts
heap used after GC / heap committed / heap max
GC pauses / CPU time
Metaspace and direct memory
native thread count
process RSS and cgroup peak
OOM events and restart count
~~~

Nếu có nhiều replicas, phân tích riêng từng JVM chứ không chỉ average cluster.

## 19. Capacity planning, autoscaling và rolling updates

### 19.1. Tăng replicas không sửa memory leak

Thêm Tomcat instances giúp chia tải, nhưng leak trong `ThreadLocal`, classloader hoặc direct-buffer lifecycle vẫn tồn tại ở từng instance. HPA không thay việc sửa nguồn giữ references và native allocations.

### 19.2. Heap lớn ảnh hưởng mật độ triển khai

Khi tăng container limit từ 2 GiB lên 4 GiB, số Pods đặt được lên node có thể giảm và chi phí hạ tầng tăng. Cần cân nhắc throughput mỗi JVM, memory per request/session, node capacity, số replicas và độ sẵn sàng khi mất node.

### 19.3. Resource requests và node pressure

Memory request là một yếu tố scheduling và QoS. Nếu request thấp hơn rất nhiều so với nhu cầu thực, Pod có thể dễ bị eviction khi node thiếu bộ nhớ dù container chưa chạm own memory limit. Cần quan sát steady/peak resident usage và đặt requests phù hợp chính sách vận hành.

### 19.4. Rolling deployment có surge

Lúc update, replicas cũ và mới có thể tồn tại đồng thời. Cluster cần đủ node memory để schedule surge Pods theo Deployment strategy. Nhưng điều đó **không làm thay đổi cgroup limit riêng của mỗi container**.

## 20. Các lỗi tư duy phổ biến

### 20.1. Đặt Xmx bằng đúng container limit

~~~text
Container limit = 2Gi
-Xmx2g
~~~

Heap không phải toàn bộ memory JVM. Không còn ngân sách đủ tin cậy cho Metaspace, thread stacks, direct buffers và memory khác.

### 20.2. Tin rằng Xmx luôn ngăn process dùng nhiều RAM

`-Xmx1024m` không ngăn process RSS vượt 1024 MiB. Heap committed, native allocation, buffer và mappings vẫn tồn tại.

### 20.3. Tăng Xmx khi container OOMKilled

Nếu process bị kernel kill vì cgroup usage gần limit trong khi heap used còn thấp, tăng `-Xmx` có thể làm tình trạng tệ hơn. Cần kiểm tra `memory.events`, direct buffers, native allocations và tmpfs.

### 20.4. Đặt Xms=Xmx và AlwaysPreTouch ngay từ đầu

~~~text
-Xms1800m -Xmx1800m
-XX:+AlwaysPreTouch
~~~

Với container limit 2 GiB, điều này có thể khiến memory áp lực ngay khi JVM startup. Không dùng cấu hình này nếu chưa dự toán startup heap và native overhead.

### 20.5. Bóp Metaspace hoặc stack quá thấp

`-XX:MaxMetaspaceSize` và `-Xss` có tradeoffs. Đặt quá thấp có thể gây OOME Metaspace hoặc `StackOverflowError`; không áp dụng bừa để ép JVM vào ngân sách nhỏ.

### 20.6. Tăng maxThreads mà không đo native memory

Một HTTP thread pool lớn hơn có thể tăng thread stacks và số request-scoped objects bị giữ. Tăng Connector threads nhưng không đo DB pool và request concurrency có thể khiến memory, queue hoặc latency tăng.

### 20.7. Nhầm memory host với memory container

`free -h` trên host 64 GiB không chứng minh một container 2 GiB có thể dùng 64 GiB. Dùng cgroup actual limit và JVM container detection.

### 20.8. Quên tmpfs trong container

Một volume memory-backed chứa file tạm có thể tiêu thụ cgroup memory, dù Java heap không tăng tương ứng. Dùng disk volume phù hợp và giới hạn upload/temp file.

## 21. Case study: phân tích trước khi đổi heap

### 21.1. Case A — Java heap OOME khi cgroup còn trống

~~~text
Container limit:          2048 MiB
Heap max:                  768 MiB
Heap used after GC:        735 MiB
Cgroup peak:              1380 MiB
Failure: OutOfMemoryError: Java heap space
~~~

Có thể heap thực sự thiếu cho live-set, nhưng cũng có thể có leak/queue retention. Điều tra object graph và GC trước; nếu live-set hợp lý, thử tăng `-Xmx` trong ngân sách còn headroom và so sánh latency/GC.

### 21.2. Case B — OOMKilled dù heap used thấp

~~~text
Container limit:          2048 MiB
Heap max:                 1200 MiB
Heap used near failure:    620 MiB
Direct buffers:           rising
Cgroup memory.current:    near limit
Last State:               OOMKilled
~~~

Nghi áp lực **ngoài heap**. Kiểm tra cgroup events/stat, BufferPoolMXBeans, NMT nếu bật, tmpfs và native libraries. Không tăng `-Xmx` như biện pháp đầu tiên.

### 21.3. Case C — Metaspace tăng qua redeploy

~~~text
After deploy 1: Metaspace 180 MiB
After deploy 3: Metaspace 275 MiB
After deploy 6: Metaspace 430 MiB
~~~

Nếu app không thay và số classloaders cũ còn bị giữ, nghi lifecycle leak. Điều tra threads, ThreadLocal, schedulers, static references và JDBC driver cleanup. Tăng heap không giải phóng classloader.

### 21.4. Case D — Giảm Xmx nhưng GC p99 xấu đi

~~~text
Before: Xmx=1536 MiB, p99=220 ms, peak cgroup=1900 MiB
After:  Xmx=1024 MiB, p99=600 ms, peak cgroup=1500 MiB
~~~

Cấu hình mới giảm footprint nhưng tăng độ trễ trong ví dụ. Không coi “RAM thấp hơn” là thành công nếu SLO không đạt. Có thể cần tối ưu retained objects, cấp thêm cgroup memory hoặc thử heap khác.

### 21.5. Case E — Queue WebSocket tăng mãi

Nếu mỗi slow WebSocket client có queue không giới hạn, heap có thể tăng tuyến tính với số events bị giữ. Cần bounded queue, coalescing/drop policy và cleanup theo `@OnClose`; tăng `-Xmx` chỉ trì hoãn OOME.

## 22. Bài thực hành: từ container limit tới cấu hình heap

### 22.1. Môi trường giả định

Một Tomcat 11 trên HotSpot JDK 21, staging Kubernetes container limit `2Gi`, request `1536Mi`, chạy WAR REST API có JDBC pool và HttpSessions.

Mục tiêu: chọn heap có cơ sở, giữ p95/p99 dưới SLO và còn cgroup headroom.

### 22.2. Bài 1: xác minh tài nguyên

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
java -XshowSettings:system -version
~~~

Nếu hệ thống dùng cgroup v1 hoặc đường dẫn khác, phải dùng files đúng mount/hierarchy. Ghi limit thật và JDK version trước khi tính.

### 22.3. Bài 2: kiểm tra flags hiệu lực

~~~bash
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
~~~

Giới hạn quyền đọc output vì command line có thể chứa credential. Đổi `MaxHeapSize` byte thành MiB và đối chiếu với `-Xmx`/`MaxRAMPercentage` đã cấu hình.

### 22.4. Bài 3: lập ngân sách

Điền bảng:

| Thành phần | Giá trị đo hoặc dự toán |
|---|---|
| Effective cgroup limit | ... MiB |
| JVM internal/Metaspace/Code/GC peak | ... MiB |
| Thread stacks/native peak | ... MiB |
| Direct/native buffers peak | ... MiB |
| Cache/tmpfs/other cgroup charges | ... MiB |
| Safety headroom | ... MiB |
| Remaining candidate Xmx | ... MiB |
| Live-set/GC evidence | ... |
| Phạm vi workload đã thử | ... |

Không tự đặt các khoản chưa đo bằng 0. Nếu chưa có NMT, dùng sự kết hợp BufferPool, cgroup, RSS và estimate có ghi rõ bất định.

### 22.5. Bài 4: chạy thử hai candidates

Ví dụ A:

~~~text
-Xms384m -Xmx768m
~~~

Ví dụ B:

~~~text
-Xms384m -Xmx1024m
~~~

Trong vòng thử so tác động `-Xmx`, giữ `-Xms` cố định để giảm số biến thay đổi. Mỗi cấu hình dùng cùng build, traffic mix, warm-up, dataset, GC và memory limit.

Thu:

- Offered/completed RPS, 5xx/timeouts.
- Client p95/p99.
- Post-GC heap, GC pauses.
- Direct buffers, Metaspace, threads.
- Peak cgroup memory và OOM events.
- Drift khi soak và sau reconnect/redeploy.

### 22.6. Tiêu chí hoàn thành

Người học phải giải thích:

1. Vì sao `-Xmx2g` không an toàn khi limit là 2Gi.
2. Khi nào `MaxRAMPercentage` có hiệu lực và cách kiểm tra.
3. Vì sao `RSS > heapUsed` không tự là leak.
4. Khác nhau giữa `Java heap space` và `OOMKilled`.
5. Khi nào tăng heap giúp, khi nào làm native headroom xấu đi.
6. Tại sao một cấu hình chỉ được chấp nhận khi latency, errors và memory budget cùng đạt.

## 23. Troubleshooting nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| Manifest có `-Xmx` nhưng runtime khác | Launcher không đọc biến hoặc flag bị override | `VM.command_line` và `VM.flags` |
| JVM chọn heap lớn hơn container budget | JDK container support/limit chưa đúng | cgroup, UseContainerSupport, MaxHeapSize |
| OOMKilled với heap chưa đầy | Native/direct/tmpfs/cgroup charges | memory.events/stat, NMT, BufferPool |
| `Java heap space` | Heap quá nhỏ hoặc leak/retained queue | GC/live-set, heap analysis |
| `Metaspace` OOME | Classloader leak hoặc limit thấp | Classes, NMT, redeploy lifecycle |
| Direct-buffer allocation failure | Direct memory cap hoặc leak | BufferPoolMXBeans, MaxDirectMemorySize |
| `unable to create native thread` | PID/memory limits, thread stacks | Threads, cgroup pids.max, native budget |
| Startup kill sớm | Xms/pre-touch/native setup | Startup logs, memory.events |
| GC quá thường xuyên | Heap thiếu hoặc allocation cao | GC logs, heap after GC, p99 |
| RSS lớn dù heap used nhỏ | Committed heap + native allocations | Heap committed, NMT, direct/thread |
| VIRT lớn | Virtual address reservation | RSS, cgroup, committed |
| `kubectl top` khác memory.current | Metric source/sampling/cache khác nhau | Định nghĩa metric và thời gian |
| Evicted nhưng không OOMKilled | Node pressure/resource QoS | Pod events, node conditions, requests |
| WebSocket clients tăng làm heap tăng | Session/queue/buffer retention | Counters, per-session queue sizes |
| Metaspace không giảm sau redeploy | Classloader references còn sống | Lifecycle cleanup, heap analysis |
| Tăng heap làm p99 xấu đi | GC hoặc cgroup headroom thay đổi | A/B test, GC timestamps, CPU |

## 24. Checklist production

1. Xác định đúng host/process/container/cgroup memory limit.
2. Phân biệt Kubernetes `requests.memory` và `limits.memory`.
3. Xem cgroup usage, peak và OOM events cùng thời điểm.
4. Có định nghĩa vùng nhớ native và cgroup charge ngoài heap.
5. Xác minh JVM vendor/version và container-awareness.
6. Xác minh flags heap thật sự được process Tomcat sử dụng.
7. Chọn một trong fixed `Xmx` hoặc percentage có chủ đích.
8. Không đặt `Xmx` gần bằng hard memory limit.
9. Dự toán Metaspace, CodeCache, GC và JVM internals.
10. Dự toán thread stacks/number of platform threads.
11. Có direct buffer và native library usage metrics.
12. Có chính sách giới hạn upload, session size và outbound queues.
13. Cân nhắc page cache/tmpfs/other cgroup charges.
14. Có headroom đủ cho spikes, startup và các biến nhiễu.
15. Chọn `Xms` dựa trên đo startup/GC, không theo quy tắc mù.
16. Có heap after-GC/live-set và GC pause metrics.
17. Có process RSS và container memory metrics.
18. Có test warmup, steady, burst và soak khi phù hợp.
19. Không tăng `maxThreads` mà bỏ qua native/heap budget.
20. Có SLO latency p95/p99, throughput và HTTP errors.
21. Có baseline trước và sau mỗi lần đổi flags.
22. Đã phân loại `OutOfMemoryError` với `OOMKilled`.
23. Heap dumps/GC logs/NMT reports có permissions và retention.
24. Không chạy stress-to-OOM trên production.
25. Có rollback khi memory/latency/errors vi phạm policy.
26. Có monitoring memory pressure ở Pod và node.
27. Xem capacity khi tăng replicas/rolling updates.
28. Định kỳ tái đo sau thay JDK, Tomcat, WAR hoặc traffic mix.

## 25. Tổng kết

Chọn heap cho Apache Tomcat là bài toán **phân bổ memory cho toàn bộ JVM/process/container**, không phải lấy ngẫu nhiên một phần trăm RAM host. Java heap sống cùng Metaspace, Code Cache, thread stacks, direct/native buffers, GC internals và các khoản cgroup memory như tmpfs/page cache. Cả `-Xmx` lẫn `-XX:MaxRAMPercentage` đều **không tự đặt hard limit cho RSS hoặc toàn bộ memory của container**.

Quy trình bền vững: xác minh effective memory limit và JVM flags; đo live-set, GC, direct/native, RSS/cgroup usage dưới tải thực tế; lập ngân sách có headroom; chọn `Xms/Xmx` hoặc MaxRAMPercentage; kiểm tra bằng nhiều lần load/soak test với latency, lỗi và OOM counters. Nếu container `OOMKilled` khi heap còn trống, ưu tiên điều tra ngoài heap thay vì tăng heap tự động.

**Một heap vừa đủ, có headroom và đạt SLO đáng tin hơn heap lớn sát limit.** Nếu heap nhỏ gây GC pressure, cải thiện không phải luôn là tăng heap: có thể cần giảm retained state, chỉnh concurrency, tối ưu ứng dụng hoặc cấp memory limit phù hợp. Quyết định phải dựa trên số đo và có phương án rollback rõ ràng.

## Tài liệu tham khảo

- [Oracle Java 21 — The java Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `-Xms`, `-Xmx`, `MaxRAMPercentage`, `InitialRAMPercentage` và `UseContainerSupport`.
- [Oracle JDK 21 — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): JVM flags, heap info và Native Memory Tracking commands.
- [Oracle Java 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html): phân loại JVM native memory và giới hạn đo.
- [Apache Tomcat 11 — RUNNING.txt](https://tomcat.apache.org/tomcat-11.0-doc/RUNNING.txt): `CATALINA_OPTS`, `setenv.sh`, startup flags.
- [Apache Tomcat — Memory FAQ](https://cwiki.apache.org/confluence/spaces/TOMCAT/pages/103098949/Memory): memory settings và OOME trong Tomcat.
- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): Connectors, threads và connection behavior.
- [Apache Tomcat 11 — Executor](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html): platform/virtual Executors.
- [Apache Tomcat 11 — Monitoring](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html): JMX runtime monitoring.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, OOM kill và memory-backed volumes.
- [Kubernetes — Assign Memory Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/): container memory limits và OOMKilled.
- [Linux kernel — Cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory): memory.max/current/stat/events.
