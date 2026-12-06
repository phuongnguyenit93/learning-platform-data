# -Xms, -Xmx và khác biệt giữa dung lượng ban đầu với giới hạn

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích vai trò của `-Xms` và `-Xmx` trong cấu hình Java heap.
- Phân biệt heap ban đầu/tối thiểu, heap tối đa, heap đang dùng và heap đã commit.
- Mô tả cách JVM tăng hoặc giảm dung lượng heap trong khoảng cho phép theo GC ergonomics.
- Hiểu tác động của việc đặt `-Xms` bằng `-Xmx` so với để heap có khoảng co giãn.
- Tính heap budget trong container khi phải dành chỗ cho Metaspace, thread stack, direct buffer, code cache, JNI và native memory.
- Chọn giá trị ban đầu và giới hạn tối đa dựa trên live set, allocation rate, latency, throughput và memory limit.
- Xác minh giá trị hiệu lực bằng JVM flags, `jcmd`, MXBean và GC logging.
- Nhận biết cấu hình heap sai có thể dẫn đến Java heap OOM, container OOM kill hoặc memory pressure ngoài heap.

## 1. Java heap là vùng nhớ nào?

Java heap là vùng bộ nhớ runtime dùng để cấp phát phần lớn object và array của ứng dụng. Garbage collector quản lý vòng đời object trên heap: object còn reachable được giữ lại, object không còn reachable có thể được thu hồi.

Trong một tiến trình Java, heap chỉ là một phần của tổng memory. Ngoài heap, JVM và ứng dụng còn dùng Metaspace, thread stack, JIT code cache, direct buffer, cấu trúc GC, JNI/native library, memory mapping và các vùng native khác.

Hai tùy chọn quan trọng nhất để đặt giới hạn heap là:

- `-Xms`: kích thước heap ban đầu; trên HotSpot cũng là mức heap tối thiểu mà JVM được phép duy trì.
- `-Xmx`: kích thước heap tối đa mà JVM có thể sử dụng.

Ví dụ:

```bash
java -Xms512m -Xmx2g -jar application.jar
```

Trong ví dụ này, JVM khởi động với heap ban đầu 512 MiB và có thể mở rộng heap đến tối đa 2 GiB nếu nhu cầu và chính sách collector yêu cầu. Hai con số này không nói rằng ứng dụng đang giữ 512 MiB object ngay khi startup, cũng không có nghĩa toàn bộ 2 GiB đã là RAM resident.

## 2. Phân biệt initial, minimum và maximum heap

### 2.1. `-Xms`: heap ban đầu và mức tối thiểu

`-Xms` đặt initial heap size. Với HotSpot, tùy chọn này đồng thời đặt minimum heap size. JVM có thể bắt đầu với dung lượng heap này và không thu nhỏ heap xuống dưới mức tối thiểu đã đặt.

Ví dụ:

```bash
java -Xms512m -jar application.jar
```

Ở đây chỉ có initial/minimum heap được đặt tường minh. Maximum heap vẫn được JVM xác định theo ergonomics và môi trường, trừ khi một tùy chọn khác đặt giới hạn.

`-Xms` không phải:

- Số byte object ứng dụng đã cấp phát.
- Số byte object còn sống sau GC.
- Cam kết rằng toàn bộ heap pages đã nằm resident trong RAM.
- Giới hạn trên của heap.

### 2.2. `-Xmx`: giới hạn tối đa của heap

`-Xmx` đặt maximum heap size. JVM không được mở rộng Java heap vượt quá giới hạn này.

Ví dụ:

```bash
java -Xmx2g -jar application.jar
```

Nếu chỉ đặt `-Xmx`, initial heap được JVM tính theo ergonomics, JDK, môi trường và các flag khác. Khi nhu cầu cấp phát tăng, heap có thể được mở rộng nhưng không vượt quá 2 GiB.

`-Xmx` giới hạn Java heap, không giới hạn toàn bộ memory của process. Một JVM có `-Xmx2g` vẫn có thể dùng tổng memory lớn hơn 2 GiB do native memory và các vùng khác.

### 2.3. Khoảng co giãn của heap

Khi cả hai giá trị được đặt, JVM có khoảng hoạt động:

\[
\text{Xms} \leq \text{heap size} \leq \text{Xmx}
\]

Ví dụ:

```bash
java -Xms512m -Xmx4g -jar application.jar
```

JVM có thể bắt đầu ở 512 MiB và tăng dung lượng heap theo nhu cầu, nhưng không vượt quá 4 GiB. Khi workload giảm, một số collector/runtime có thể thu hồi hoặc uncommit một phần vùng heap theo chính sách của chúng, nhưng không xuống dưới mức minimum đã đặt.

Nếu `-Xms` lớn hơn `-Xmx`, cấu hình không hợp lệ và JVM thường từ chối khởi động. Luôn bảo đảm initial/minimum không vượt maximum.

### 2.4. Bảng phân biệt

| Khái niệm | Ý nghĩa | Flag/API thường liên quan |
|---|---|---|
| Initial heap size | Mức heap ban đầu khi JVM khởi động | `-Xms`, `InitialHeapSize` |
| Minimum heap size | Mức heap thấp nhất JVM được phép duy trì theo cấu hình | `-Xms` trên HotSpot |
| Maximum heap size | Giới hạn trên của Java heap | `-Xmx`, `MaxHeapSize` |
| Heap used | Lượng heap đang được dùng theo snapshot | `MemoryUsage.getUsed()` |
| Heap committed | Lượng heap JVM đã commit và có thể sử dụng | `MemoryUsage.getCommitted()` |
| Heap reserved | Vùng địa chỉ ảo dành cho heap | NMT/OS memory mapping |
| RSS | Trang memory của process đang resident trong RAM | OS/container metrics |

Đừng dùng các khái niệm này thay thế cho nhau. Chúng mô tả những khía cạnh khác nhau của bộ nhớ.

## 3. Phân biệt used, committed, reserved và RSS

### 3.1. Heap used

`used` là lượng heap đang được sử dụng tại thời điểm lấy snapshot. Nó có thể gồm object còn sống và object chưa được GC thu hồi. Vì vậy, `used` trước GC không phải live set.

### 3.2. Heap committed

`committed` là lượng heap JVM đã commit để runtime có thể sử dụng. Heap used thường không vượt committed. Committed có thể lớn hơn used vì JVM cần vùng trống cho allocation tiếp theo.

### 3.3. Heap reserved

`reserved` là vùng địa chỉ ảo JVM dành chỗ cho heap. Vùng reserved có thể lớn hơn committed. Việc reserve không có nghĩa toàn bộ vùng đó đang chiếm RAM vật lý.

### 3.4. RSS

RSS (Resident Set Size) là lượng trang của process đang resident trong RAM theo cách đo của hệ điều hành. RSS còn bao gồm native memory, thread stack pages, code cache pages, shared libraries và memory mappings.

```text
Virtual address space
  └── Heap reserved
       ├── Heap committed
       │    ├── Pages currently resident (part of RSS)
       │    └── Pages not currently resident
       └── Reserved but not committed

Process RSS also includes:
  Metaspace, code cache, thread stacks, direct buffers,
  JNI/native allocations, libraries and other mappings.
```

Đây là quan hệ khái niệm. Không thể lấy `Xmx` hoặc heap committed rồi kết luận RSS sẽ bằng đúng con số đó.

### 3.5. Ví dụ đọc snapshot

Giả sử một snapshot báo:

| Trường | Giá trị |
|---|---:|
| Initial heap | 512 MiB |
| Maximum heap | 2 GiB |
| Used | 700 MiB |
| Committed | 1 GiB |
| Reserved | 2 GiB |
| Process RSS | 1,65 GiB |

Các con số giả định này có thể cùng tồn tại. Heap đang dùng 700 MiB, JVM đã commit 1 GiB và có thể sử dụng đến 2 GiB. Process RSS 1,65 GiB bao gồm heap pages resident cùng native memory và các mapping khác.

## 4. JVM thay đổi dung lượng heap như thế nào?

### 4.1. JVM có thể mở rộng heap

Khi allocation demand tăng và collector cần thêm không gian, JVM có thể tăng committed heap trong giới hạn `-Xmx`. Việc tăng này phụ thuộc collector, heap state, allocation rate, GC ergonomics và memory khả dụng của hệ điều hành/container.

Heap không nhất thiết tăng từng bước cố định. Kích thước và thời điểm mở rộng là quyết định nội bộ của runtime.

### 4.2. JVM có thể thu nhỏ hoặc uncommit heap

Khi workload giảm, một số collector có thể giảm phần heap committed hoặc uncommit các trang không cần thiết theo chính sách runtime. Tuy nhiên:

- Không phải collector nào cũng co heap theo cùng cách.
- Thời điểm co heap không được bảo đảm ngay sau khi workload giảm.
- `-Xms` đặt mức tối thiểu, nên JVM không co xuống thấp hơn mức đó.
- Heap committed, reserved và RSS có thể thay đổi theo cách khác nhau.

Một số collector có chính sách trả memory về OS rõ rệt hơn; một số workload cần giữ headroom để tránh mở rộng/thu nhỏ liên tục.

### 4.3. GC ergonomics tham gia quyết định

JVM và collector xem xét các yếu tố như:

- Tốc độ cấp phát object (allocation rate).
- Tỷ lệ object sống sót qua GC và live set.
- Khoảng trống còn lại trước `-Xmx`.
- Pause-time target hoặc throughput policy.
- Số CPU khả dụng và mức cạnh tranh CPU.
- Memory limit của container/host.
- Lịch sử collection và khả năng thu hồi.

Vì vậy, cùng `-Xms` và `-Xmx`, hai workload khác nhau có thể có heap committed và GC behavior khác nhau.

## 5. So sánh hai cách cấu hình phổ biến

### 5.1. Heap co giãn: `-Xms` thấp hơn `-Xmx`

```bash
java -Xms512m -Xmx4g -jar application.jar
```

Ưu điểm:

- JVM khởi động với mức heap ban đầu thấp hơn.
- Có thể tiết kiệm memory khi workload nhỏ hoặc instance ít tải.
- Cho phép heap mở rộng khi workload tăng.
- Hữu ích khi nhiều instance cùng chia sẻ một host hoặc container memory budget.

Trade-off:

- Khi tải tăng, heap có thể cần mở rộng và commit thêm memory.
- Trong lúc heap còn nhỏ, GC có thể xảy ra thường xuyên hơn.
- Nếu workload tăng đột ngột, heap có thể cần thời gian để thích ứng.
- Không thể giả định việc mở rộng luôn miễn phí hoặc không ảnh hưởng latency.

### 5.2. Heap cố định: `-Xms` bằng `-Xmx`

```bash
java -Xms2g -Xmx2g -jar application.jar
```

Ưu điểm:

- Không có khoảng tăng/giảm heap size giữa hai mức cấu hình.
- Có thể làm hành vi capacity dễ dự đoán hơn trong workload ổn định.
- Tránh một số biến động do heap mở rộng trong thời gian tải tăng.

Trade-off:

- JVM phải giữ mức heap tối thiểu lớn ngay từ đầu.
- Có thể làm tăng memory commitment và áp lực lên container/host.
- Giảm khả năng chia sẻ memory linh hoạt giữa nhiều instance.
- Không giải quyết leak hoặc allocation churn.
- Không bảo đảm RSS bằng `-Xms`/`-Xmx`, vì residency và native memory vẫn khác.

Không có cấu hình nào tốt cho mọi service. Chọn theo memory budget, startup behavior, tải thực tế và mục tiêu vận hành.

### 5.3. Khi nào nên dùng mỗi kiểu?

| Điều kiện | Cách tiếp cận nên đánh giá |
|---|---|
| Nhiều instance trên host có memory giới hạn | Heap co giãn, nhưng cần đặt Xmx phù hợp |
| Workload ổn định, yêu cầu capacity dễ dự đoán | Có thể đánh giá Xms gần Xmx hoặc bằng Xmx |
| Workload tăng giảm theo giờ | Khoảng Xms–Xmx rộng có thể giúp tiết kiệm memory |
| Startup cần footprint thấp | Xms thấp hơn Xmx, sau đó đo thời gian warm-up/expansion |
| Container có memory limit chặt | Tính process budget trước, không đặt Xmx sát limit |
| Ứng dụng đang có memory leak | Điều tra retained object; không dùng Xms/Xmx để che triệu chứng |

## 6. Tác động đến GC và hiệu năng

### 6.1. Xms thấp có thể làm GC xuất hiện sớm hơn

Nếu heap bắt đầu nhỏ trong khi ứng dụng cấp phát nhanh, vùng trống có thể cạn sớm và collector phải thu gom thường xuyên. JVM có thể mở rộng heap trong giới hạn, nhưng tần suất GC và thời gian mở rộng phụ thuộc workload và collector.

Điều này không có nghĩa cứ tăng Xms là GC sẽ nhanh hơn. Nếu live set đã lớn, heap ban đầu cao chỉ trì hoãn thời điểm áp lực xuất hiện.

### 6.2. Xmx thấp có thể gây allocation failure

Nếu ứng dụng cần heap vượt quá maximum, GC phải cố gắng thu hồi object không còn reachable. Khi không đủ memory để đáp ứng allocation, JVM có thể ném `OutOfMemoryError: Java heap space`.

Các nguyên nhân thường gặp:

- Live set gần hoặc vượt khả năng heap.
- Object retention hoặc memory leak.
- Allocation burst quá lớn.
- Heap sizing không phù hợp với workload.
- GC không thể thu hồi đủ nhanh so với tốc độ cấp phát.

Tăng Xmx có thể giúp nếu workload hợp lệ cần thêm headroom, nhưng không sửa lỗi giữ object vô hạn.

### 6.3. Xmx lớn không tự động làm GC tốt hơn

Heap lớn hơn có thể giảm tần suất collection trong một số workload, nhưng cũng có thể:

- Cho phép object tồn tại lâu hơn trước khi áp lực GC xuất hiện.
- Làm tăng lượng dữ liệu cần scan/copy/mark.
- Tăng thời gian hoặc chi phí của một số pha GC.
- Làm process vượt memory limit nếu native memory không được tính.

Phải đánh giá cả pause, throughput, CPU, live set và RSS.

### 6.4. Xms = Xmx không loại bỏ mọi pause

Đặt initial bằng maximum loại bỏ khoảng co giãn heap size theo hai flag, nhưng không loại bỏ garbage collection, safepoint, allocation slow path hoặc các hoạt động runtime khác. Pause vẫn phụ thuộc collector và object graph.

## 7. Tính heap budget trong container

### 7.1. Đừng đặt Xmx bằng toàn bộ memory limit

Giả sử container có memory limit 4 GiB. JVM cần ngân sách cho:

- Java heap.
- Metaspace và class metadata.
- Thread stack của platform threads.
- Direct/mapped buffers.
- JIT code cache.
- GC structures và compiler memory.
- JNI/native libraries và allocator.
- Shared mappings, agents và phần headroom cho process.

Ví dụ ngân sách giả định:

| Thành phần | Ngân sách minh họa |
|---|---:|
| Java heap max | 2,4 GiB |
| Metaspace + code cache | 0,25 GiB |
| Thread stacks | 0,35 GiB |
| Direct/native buffers | 0,35 GiB |
| GC/JIT/JNI/allocator và mapping khác | 0,35 GiB |
| Headroom | 0,30 GiB |
| **Tổng** | **4,0 GiB** |

Đây là ví dụ minh họa cách lập ngân sách, không phải tỷ lệ mặc định. Số thực cần đo theo application, số thread, direct buffer, class count, native library và JDK.

### 7.2. Container-aware ergonomics

Các JDK hiện đại của HotSpot có khả năng nhận biết container memory limit trên nền tảng được hỗ trợ. Khi không đặt `-Xmx`, JVM có thể tính maximum heap dựa trên memory mà runtime nhìn thấy và các phần trăm ergonomic.

Các flag liên quan gồm:

- `-XX:MaxRAMPercentage`: tỷ lệ memory cơ sở dùng để tính maximum heap.
- `-XX:InitialRAMPercentage`: tỷ lệ dùng để tính initial heap khi không đặt `-Xms`.
- `-XX:MaxRAM`: giới hạn RAM cơ sở dùng trong phép tính ergonomics.
- `-XX:+UseContainerSupport`: bật container support trên các JDK/platform có hỗ trợ; nhiều bản hiện đại bật mặc định.

Nếu đặt `-Xmx` hoặc `-Xms` tường minh, các giá trị đó trở thành giới hạn được chỉ định thay cho phần tính ergonomic tương ứng. Không giả định mặc định percentage giống nhau giữa các JDK/vendor.

### 7.3. Ví dụ cấu hình trong container

Giả sử container có limit 4 GiB và phép đo cho thấy 1,2 GiB cần dành cho native/other memory cùng headroom. Có thể bắt đầu benchmark với:

```bash
java -Xms512m -Xmx2800m -jar application.jar
```

Con số 2800 MiB chỉ là giá trị minh họa dựa trên giả định trên. Cần đo RSS/working set và native memory trong tải đỉnh trước khi chấp nhận cấu hình.

Nếu nhiều container chạy trên cùng node, cần tính tổng memory request/limit và mức overcommit của cluster, không chỉ xem từng JVM riêng lẻ.

## 8. Cách chọn Xms và Xmx dựa trên dữ liệu

### 8.1. Đo live set

Live set là lượng object còn reachable sau khi collector đã có cơ hội thu hồi rác phù hợp. Theo dõi heap after GC qua GC log hoặc JFR để ước lượng mức dữ liệu sống.

Đừng dùng heap used trong lúc workload đang chạy làm live set. Snapshot trước GC có thể bao gồm nhiều object sắp được thu hồi.

### 8.2. Đo allocation rate

Allocation rate cho biết ứng dụng tạo object nhanh đến mức nào. Một service có live set vừa phải nhưng allocation rate cao vẫn có thể GC thường xuyên.

Dùng JFR allocation events/samples hoặc profiler để xác định allocation rate và các call path tạo nhiều object.

### 8.3. Xác định headroom

Heap cần khoảng trống để hấp thụ allocation burst, biến động request concurrency và thời gian collector thu hồi. Headroom không nên được chọn bằng một phần trăm cố định cho mọi ứng dụng.

Đánh giá:

- Peak live set.
- Allocation rate và burst duration.
- Thời gian một GC cycle.
- Pause-time objective.
- Tỷ lệ promotion và old-generation occupancy.
- Memory limit và native memory peak.

### 8.4. Đặt Xmx trước, rồi chọn Xms

Một quy trình thực tế:

1. Xác định container/process memory budget.
2. Ước lượng và đo native memory ngoài heap.
3. Dành headroom cho biến động và các process khác.
4. Chọn Xmx không vượt ngân sách còn lại.
5. Đo live set và allocation dưới tải đại diện.
6. Chọn Xms phù hợp với startup footprint và độ ổn định của workload.
7. Chạy load test, kiểm tra GC log, RSS, pause và throughput.
8. Điều chỉnh từng giá trị một và đo lại.

Không chọn Xms chỉ bằng một tỷ lệ tùy ý của Xmx nếu chưa có dữ liệu về startup và workload.

## 9. Cú pháp và các flag liên quan

### 9.1. Cú pháp cơ bản

```bash
java -Xms<size> -Xmx<size> -jar application.jar
```

Các hậu tố dung lượng phổ biến:

| Hậu tố | Ý nghĩa |
|---|---|
| `k` hoặc `K` | KiB |
| `m` hoặc `M` | MiB |
| `g` hoặc `G` | GiB |

Ví dụ:

```bash
java -Xms768m -Xmx3g -jar application.jar
```

Dùng đơn vị rõ ràng và tránh nhập nhầm `m` với `g`. Kiểm tra command line cuối cùng do script/container entrypoint tạo ra; biến môi trường hoặc wrapper có thể bổ sung JVM flags.

### 9.2. Tên flag tương ứng

Các flag nội bộ thường thấy trong output:

- `InitialHeapSize`: giá trị tương ứng với initial heap size.
- `MaxHeapSize`: giới hạn maximum heap.
- `MinHeapSize`: mức minimum heap trong các bản HotSpot có hiển thị flag này.

Tên và trạng thái flag có thể khác theo JDK/vendor. Với HotSpot, `-Xms` và `-Xmx` là cách viết ngắn phổ biến, dễ đọc.

### 9.3. Không nhầm với các flag khác

| Flag | Tác động |
|---|---|
| `-Xms` | Initial/minimum Java heap |
| `-Xmx` | Maximum Java heap |
| `-Xss` | Stack size cho mỗi platform thread |
| `-XX:MaxMetaspaceSize` | Giới hạn Metaspace |
| `-XX:MaxDirectMemorySize` | Giới hạn direct buffer memory theo cơ chế JDK |
| `-XX:ReservedCodeCacheSize` | Giới hạn code cache |
| `-XX:MaxRAMPercentage` | Cơ sở ergonomic để tính maximum heap khi không đặt Xmx |

Tăng `-Xmx` không tăng `-Xss`, không trực tiếp tăng Metaspace limit và không thay thế giới hạn direct memory.

### 9.4. `-XX:+AlwaysPreTouch` là tùy chọn khác

`-XX:+AlwaysPreTouch` yêu cầu JVM chạm các trang heap trong quá trình khởi tạo theo semantics của HotSpot. Nó có thể làm startup lâu hơn và khiến memory pages resident sớm hơn. Đây không phải flag thay thế `-Xms`/`-Xmx`, và chỉ nên dùng sau khi hiểu tác động lên startup time, RSS và container memory.

## 10. Xác minh cấu hình thực tế

### 10.1. PrintFlagsFinal

Có thể xem giá trị cuối cùng của JVM flags:

```bash
java -XX:+PrintFlagsFinal -version
```

Lọc các giá trị liên quan trên PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
  Select-String 'InitialHeapSize|MaxHeapSize|MinHeapSize|MaxRAMPercentage|InitialRAMPercentage'
```

Output giúp phân biệt giá trị cuối cùng và nguồn giá trị theo cách JDK hiển thị. Chạy lệnh này với cùng JDK và môi trường tương tự ứng dụng.

### 10.2. jcmd trên JVM đang chạy

```bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
jcmd <pid> GC.heap_info
```

- `VM.flags` cho biết flags của tiến trình đang chạy.
- `VM.info` cung cấp thông tin runtime/build và một số dữ liệu môi trường.
- `GC.heap_info` cho biết trạng thái heap tại thời điểm truy vấn.

Cú pháp và nội dung output phụ thuộc JDK. Dùng `jcmd <pid> help` nếu command không được hỗ trợ.

### 10.3. RuntimeMXBean

Trong Java code:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;

RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
System.out.println(runtime.getInputArguments());
```

`getInputArguments()` giúp xem các VM arguments đã truyền khi khởi động. Không log toàn bộ nếu command line có thể chứa secret hoặc thông tin nhạy cảm.

### 10.4. MemoryMXBean

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
MemoryUsage heap = memory.getHeapMemoryUsage();

System.out.printf(
    "used=%d committed=%d max=%d init=%d%n",
    heap.getUsed(),
    heap.getCommitted(),
    heap.getMax(),
    heap.getInit()
);
```

`MemoryUsage` có thể trả `-1` cho trường không xác định. Không đổi `-1` thành zero trong dashboard. Các giá trị là snapshot và có thể thay đổi ngay sau khi đọc.

## 11. Quan sát heap expansion và GC ergonomics

### 11.1. Bật GC logging

Trên JDK 9 trở lên:

```bash
java -Xlog:gc*,gc+heap=info,gc+ergo=debug:file=gc-heap-sizing.log:time,uptime,level,tags \
  -Xms512m -Xmx4g -jar application.jar
```

Log có thể cho thấy heap capacity, occupancy, collection cause, thay đổi dung lượng và các quyết định ergonomic tùy collector/JDK. `gc+ergo=debug` có thể tạo nhiều log; chỉ bật chi tiết khi cần và quản lý rotation/dung lượng.

### 11.2. Dấu hiệu cần xem

- Heap committed tăng theo workload: JVM có thể đang mở rộng trong khoảng Xms–Xmx.
- Heap used tăng nhưng giảm sau GC: có allocation/garbage bình thường; cần theo dõi xu hướng.
- Heap after GC tăng qua nhiều chu kỳ: live set có thể đang tăng hoặc object retention.
- Heap committed gần Xmx và allocation thất bại: có thể thiếu heap headroom.
- Heap used thấp nhưng RSS cao: điều tra native memory, thread stacks, direct buffers và mapping.
- Heap committed cao sau khi tải giảm: collector có thể chưa uncommit hoặc minimum heap đang cao.

Không kết luận memory leak chỉ từ việc committed không giảm. Collector có thể giữ committed memory để phục vụ allocation tiếp theo, và OS residency có chính sách riêng.

## 12. Chẩn đoán lỗi liên quan Xms/Xmx

### 12.1. `OutOfMemoryError: Java heap space`

JVM không thể cấp phát object trong Java heap dù đã thực hiện các bước thu hồi cần thiết. Kiểm tra:

- Heap used/committed/max.
- Live set sau GC.
- Allocation rate và object size.
- Histogram/heap dump để tìm object retention.
- GC log để xem collection có thu hồi được memory không.

Nếu live set hợp lệ gần maximum, có thể cần tăng Xmx trong memory budget. Nếu object bị giữ ngoài ý muốn, cần sửa ownership/cache/reference lifecycle.

### 12.2. Container bị OOMKilled dù heap chưa chạm Xmx

Container memory limit áp dụng cho tổng memory mà cgroup tính, không chỉ Java heap. Có thể process bị kill khi RSS/charged memory của native allocations, direct buffers, thread stacks, Metaspace hoặc mapping tăng cao.

Kiểm tra:

- Cgroup memory usage và limit.
- NMT summary/detail nếu đã bật từ startup.
- BufferPoolMXBean.
- Thread count và `-Xss`.
- Metaspace/code cache.
- JNI/native library và OS memory maps.

Tăng Xmx trong trường hợp này thường làm giảm headroom và có thể khiến lỗi xảy ra sớm hơn.

### 12.3. `GC overhead limit exceeded`

Đây là tín hiệu JVM dành phần lớn thời gian cho GC nhưng thu hồi được rất ít heap trong điều kiện policy tương ứng. Nó khác với một thông báo đơn giản rằng Xmx đã chạm giới hạn.

Xem GC log, live set, allocation rate và heap dump. Tăng Xmx có thể giúp một số workload nếu cần headroom, nhưng không giải quyết retention hoặc allocation churn.

### 12.4. Native memory OOM

Ứng dụng có thể gặp lỗi cấp phát native memory dù Java heap còn nhiều. Kiểm tra direct memory, Metaspace, thread stack, JNI và giới hạn container/OS. `-Xmx` không phải giới hạn của các vùng này.

## 13. Các ví dụ cấu hình và cách đánh giá

### Ví dụ A: service có tải biến động

Giả sử service có tải thấp ban đêm và tăng mạnh theo giờ cao điểm. Container có memory limit tương đối chặt.

Có thể bắt đầu bằng heap co giãn:

```bash
java -Xms512m -Xmx2500m -jar service.jar
```

Theo dõi heap expansion, GC pause, RSS và native memory ở cả tải thấp lẫn tải đỉnh. Nếu heap thường xuyên mở rộng gây biến động hoặc GC quá dày, đánh giá tăng Xms dựa trên baseline.

### Ví dụ B: batch job có workload ổn định

Batch job chạy một workload gần như cố định, có memory budget rõ và cần thời gian xử lý dự đoán được.

Có thể benchmark:

```bash
java -Xms3g -Xmx3g -jar batch.jar
```

So sánh với cấu hình Xms thấp hơn và cùng Xmx. Đo startup time, GC frequency, total runtime, peak RSS và container headroom. Chỉ giữ fixed heap nếu số liệu cho thấy lợi ích phù hợp.

### Ví dụ C: heap nhỏ nhưng RSS tăng

Ứng dụng có heap used khoảng 600 MiB nhưng RSS đã gần memory limit. Không tăng Xmx ngay.

Kiểm tra NMT, direct buffer pool, thread count, `-Xss`, code cache, JNI/native allocation và OS memory maps. Xác định vùng ngoài heap đang tăng trước khi thay heap budget.

## 14. Quy trình tuning Xms/Xmx

1. **Xác định môi trường:** JDK vendor/version, collector, CPU/memory limit và cách khởi chạy JVM.
2. **Lập process memory budget:** ước lượng heap, Metaspace, stacks, direct buffers, code cache, JNI/native và headroom.
3. **Đo workload:** warm-up, steady state, peak concurrency, allocation rate và live set.
4. **Chọn Xmx:** đặt giới hạn tối đa theo budget và peak live set có headroom.
5. **Chọn Xms:** quyết định mức khởi tạo phù hợp với startup footprint và biến động tải.
6. **Giữ các GC ergonomic defaults:** không đồng thời chỉnh nhiều worker/generation flags nếu chưa có bằng chứng.
7. **Chạy load test:** dùng workload tương đương production.
8. **Thu thập GC log/JFR:** xem pause, heap resize, allocation, CPU và GC phases.
9. **Theo dõi process memory:** RSS, cgroup usage, NMT và direct buffer metrics.
10. **Thay từng giá trị:** so sánh Xms thấp/cao với cùng Xmx hoặc Xmx khác nhau trong các lần test riêng.
11. **Đánh giá trade-off:** latency p95/p99, throughput, GC CPU, peak RSS và OOM margin.
12. **Ghi lại cấu hình:** nêu rõ lý do, số liệu, JDK và workload đã dùng.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `-Xms` là lượng object đã được cấp phát | Đây là heap size ban đầu/tối thiểu, không phải heap used |
| `-Xmx` là giới hạn memory toàn process | Nó chỉ giới hạn Java heap |
| `-Xms` luôn bằng RSS ban đầu | Reserved/committed/resident là các khái niệm khác nhau |
| `-Xmx` lớn nghĩa JVM luôn dùng hết | Heap có thể chỉ commit một phần và used còn thấp hơn |
| `-Xms` = `-Xmx` loại bỏ GC pause | Nó chỉ loại bỏ khoảng co giãn heap size giữa hai mức |
| Xms thấp luôn tốt vì tiết kiệm memory | Heap nhỏ có thể GC thường xuyên và phải mở rộng khi tải tăng |
| Xms cao luôn tốt vì tránh resize | Có thể tăng memory commitment và làm thiếu headroom container |
| Tăng Xmx luôn sửa OutOfMemoryError | Không sửa leak, retention hoặc native memory exhaustion |
| Heap committed không giảm nghĩa là leak | Collector có thể giữ vùng committed để tái sử dụng |
| Heap used trước GC là live set | Cần xem sau collection phù hợp hoặc phân tích heap |
| `-Xss` được tính vào Xmx | Thread stacks nằm ngoài Java heap |
| `MaxRAMPercentage` luôn quyết định Xmx kể cả khi đặt `-Xmx` | Xmx tường minh đặt giới hạn maximum heap trực tiếp |

## 16. Tự kiểm tra sau bài học

1. `-Xms` và `-Xmx` khác nhau ở mục đích nào?
2. Vì sao `-Xms` trên HotSpot vừa là initial vừa là minimum heap size?
3. Nếu chỉ đặt `-Xms`, JVM lấy maximum heap từ đâu?
4. Heap used, committed, reserved và RSS khác nhau như thế nào?
5. Với `-Xms512m -Xmx4g`, heap có thể thay đổi trong khoảng nào?
6. Lợi ích và trade-off của `-Xms = -Xmx` là gì?
7. Vì sao `-Xmx` không được đặt bằng toàn bộ container memory limit?
8. Những vùng native memory nào cần được tính ngoài heap?
9. Khi nào Xms thấp có thể làm GC xuất hiện thường xuyên hơn?
10. Vì sao heap lớn không tự động giải quyết memory leak?
11. Dùng `PrintFlagsFinal`, `jcmd` và `MemoryMXBean` để xác minh cấu hình ra sao?
12. Khi RSS cao nhưng heap used thấp, cần điều tra những vùng nào?
13. Làm thế nào chọn Xms/Xmx dựa trên live set, allocation rate và headroom?
14. Vì sao cần giữ workload tương đương khi so sánh hai cấu hình heap?

## Ghi nhớ

`-Xms` đặt heap ban đầu và mức tối thiểu; `-Xmx` đặt giới hạn tối đa của Java heap. JVM có thể thay đổi heap trong khoảng hai mức theo GC ergonomics và workload. Heap used là memory đang dùng, committed là phần đã commit, reserved là vùng địa chỉ ảo dành cho heap, còn RSS là resident memory của toàn process. Đặt Xms bằng Xmx làm heap capacity cố định theo hai giới hạn nhưng tăng mức memory tối thiểu và không loại bỏ GC pause. `-Xmx` không giới hạn Metaspace, thread stacks, direct buffers, code cache hoặc JNI/native allocations. Khi cấu hình trong container, hãy lập ngân sách toàn process và giữ headroom. Chọn Xmx theo peak live set, allocation rate và memory limit; chọn Xms theo startup footprint và biến động tải. Xác minh bằng `PrintFlagsFinal`, `jcmd`, MXBean, GC log, JFR và OS/container metrics trước khi giữ cấu hình.
