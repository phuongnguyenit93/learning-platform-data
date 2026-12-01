# JVM nhận diện giới hạn container và cách dành bộ nhớ ngoài Java heap

Java Virtual Machine (JVM) chạy trong container phải lập kế hoạch bộ nhớ dựa trên giới hạn mà kernel áp dụng cho container, thay vì chỉ nhìn dung lượng RAM của máy host. Trên Linux, các giới hạn này thường được biểu diễn qua cgroups. Những phiên bản JVM có hỗ trợ container có thể đọc giới hạn CPU và memory từ cgroup để điều chỉnh heap mặc định, số bộ xử lý mà runtime báo cho ứng dụng và một số quyết định ergonomic khác.

Tuy nhiên, giới hạn bộ nhớ container áp dụng cho tổng mức sử dụng được kernel tính cho cgroup, không chỉ Java heap. Ngoài heap, JVM còn cần metaspace, code cache, thread stacks, direct buffers, cấu trúc dữ liệu của garbage collector, bộ nhớ native của thư viện và các vùng ánh xạ file. Nếu đặt Xmx gần bằng memory limit, tiến trình có thể bị kernel OOM killer dừng dù heap chưa đầy. Vì vậy, cần dành một phần ngân sách cho bộ nhớ ngoài heap, đo mức sử dụng thực tế và kiểm tra cách JVM nhận diện cgroup trên đúng phiên bản JDK.

Trong chương **Giới hạn tài nguyên và đọc hành vi của cgroups**, người học tìm hiểu cách kernel phân phối tài nguyên cho container và cách quan sát giới hạn có hiệu lực. Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

## 1. JVM nhìn thấy tài nguyên của container như thế nào?

Container Linux thường chạy trong các cgroup riêng. Cgroup cho phép kernel theo dõi và giới hạn mức sử dụng tài nguyên của một nhóm tiến trình. Với bộ nhớ, giới hạn có thể đặt ở memory controller; với CPU, cgroup có thể giới hạn thời gian CPU, trọng số cạnh tranh hoặc tập CPU được phép.

Trước đây, một số JVM chỉ dựa vào thông tin hệ thống host như tổng RAM và số CPU logic. Trong container, điều này có thể dẫn đến quyết định không phù hợp: JVM tưởng máy có hàng chục gigabyte RAM dù container chỉ được cấp vài gigabyte, hoặc tưởng có nhiều CPU hơn quota được phép sử dụng.

Các bản OpenJDK hiện đại có khả năng nhận diện container trên Linux. Tùy phiên bản JDK, vendor, kernel và cgroup version, JVM có thể đọc:

- Giới hạn memory của cgroup để tính dung lượng RAM mà JVM xem là có thể sử dụng.
- CPU quota và period để ước tính số CPU có sẵn.
- Cpuset để xác định tập CPU logic mà tiến trình được phép chạy.
- Các thông tin hệ thống liên quan khác phục vụ lựa chọn mặc định của runtime.

Trên các phiên bản hỗ trợ, tính năng container support thường được bật mặc định. Một số bản JDK cũ hoặc bản phân phối đã tùy biến có thể có hành vi khác. Cần xác minh đúng bản Java chạy trong image, không suy luận chỉ từ phiên bản Java ghi trong mã nguồn dự án.

### 1.1. Cgroup v1 và cgroup v2

Linux có hai thế hệ hierarchy cgroup thường gặp:

- **Cgroup v1:** các controller như memory, cpu và cpuset có thể được mount trên các hierarchy riêng.
- **Cgroup v2:** dùng một hierarchy thống nhất, với các file điều khiển và thống kê theo từng controller.

Các file bộ nhớ thường được dùng để kiểm tra:

| Cgroup | File giới hạn | File mức sử dụng hoặc sự kiện |
|---|---|---|
| v2 | memory.max | memory.current, memory.events |
| v1 | memory.limit_in_bytes | memory.usage_in_bytes, memory.failcnt |

Đường dẫn thực tế phụ thuộc cgroup mount, cgroup namespace, systemd và runtime. Container có thể chỉ nhìn thấy một phần hierarchy. Không giả định đường dẫn luôn là /sys/fs/cgroup/memory hoặc /sys/fs/cgroup của mọi hệ thống.

### 1.2. JVM container support và phiên bản JDK

Khả năng đọc cgroup phụ thuộc phiên bản JDK và bản build. Các JDK hiện đại đã cải thiện đáng kể việc nhận diện container và hỗ trợ cgroup v2. Một số bản Java 8 cũ có cơ chế hoặc tên tùy chọn khác với JDK mới.

Khi nâng cấp hoặc thay image nền, cần kiểm tra:

- Phiên bản Java thực tế và nhà cung cấp JDK.
- JVM có bật container support hay không.
- Cgroup version trên host.
- JVM có đọc đúng memory limit và CPU quota không.
- Các tùy chọn ergonomic có bị ghi đè bằng Xmx, MaxRAM hoặc ActiveProcessorCount không.

Không nên copy cờ JVM từ một bài hướng dẫn cũ mà chưa xác minh cờ đó còn được hỗ trợ trong bản JDK đang chạy.

## 2. Container memory limit không phải Java heap limit

Memory limit của container là giới hạn ở cấp kernel/cgroup. JVM heap chỉ là một thành phần của tổng mức sử dụng bộ nhớ. Một ứng dụng Java còn tiêu thụ bộ nhớ ở nhiều vùng khác:

| Vùng bộ nhớ | Nội dung |
|---|---|
| Java heap | Đối tượng Java được cấp phát và quản lý bởi garbage collector |
| Metaspace | Metadata của class, method và cấu trúc liên quan của JVM |
| Code cache | Mã máy được JIT compiler tạo ra |
| Thread stacks | Stack riêng của từng thread |
| Direct buffers | Bộ nhớ ngoài heap dùng bởi NIO và thư viện networking |
| GC native memory | Cấu trúc quản lý heap, remembered sets, mark bitmap và dữ liệu collector |
| JNI/native libraries | Bộ nhớ do thư viện native hoặc mã JNI cấp phát |
| Memory-mapped files | Các vùng file được ánh xạ vào không gian địa chỉ tiến trình |
| JVM internal | Cấu trúc runtime, symbol, compiler, class loader và dữ liệu nội bộ khác |

Kernel có thể tính nhiều loại trang bộ nhớ resident, cache và vùng native vào mức sử dụng cgroup. Chi tiết hạch toán phụ thuộc kernel và controller. Vì vậy, không thể lấy giá trị heap used trong JMX rồi coi đó là tổng RAM container đang dùng.

### 2.1. Heap used, heap committed và heap max

Ba giá trị heap cần phân biệt:

- **Used:** lượng heap hiện đang chứa đối tượng đã cấp phát.
- **Committed:** lượng heap JVM đã cam kết có thể sử dụng mà không cần xin thêm từ hệ điều hành ngay lập tức.
- **Max:** giới hạn heap tối đa mà JVM được phép mở rộng tới.

Heap committed có thể lớn hơn heap used. Heap max thường do Xmx hoặc ergonomic sizing quyết định. Dù heap used thấp, JVM vẫn có thể giữ vùng committed; tổng resident memory của tiến trình còn phụ thuộc native allocations và các vùng khác.

### 2.2. Vì sao Xmx bằng memory limit là cấu hình nguy hiểm?

Giả sử container có memory limit 1 GiB và JVM được đặt:

~~~bash
java -Xmx1g -jar app.jar
~~~

JVM có thể dùng gần 1 GiB cho heap. Khi cộng metaspace, thread stacks, direct buffers, code cache, GC metadata, thư viện native và các tiến trình phụ trong cùng cgroup, tổng memory usage có thể vượt 1 GiB. Kernel có thể kích hoạt OOM kill trước khi heap chạm Xmx.

Khi kernel gửi SIGKILL, JVM không có cơ hội tạo một OutOfMemoryError thông thường hoặc ghi heap dump. Vì vậy, log không nhất thiết có thông báo Java heap space dù container bị dừng vì thiếu bộ nhớ.

## 3. JVM tính heap theo giới hạn container

JVM có thể dùng thông tin memory khả dụng để chọn heap ban đầu và heap tối đa theo ergonomic defaults. Người vận hành có thể điều chỉnh bằng các tùy chọn:

- Xms: kích thước heap ban đầu hoặc tối thiểu được cam kết.
- Xmx: kích thước heap tối đa.
- MaxRAMPercentage: tỷ lệ phần trăm của RAM JVM nhận diện được dùng làm giới hạn heap tối đa khi không có Xmx ghi đè.
- InitialRAMPercentage: tỷ lệ dùng để tính heap ban đầu theo ergonomic sizing.
- MinRAMPercentage: tỷ lệ liên quan đến heap tối đa trong các trường hợp dung lượng RAM nhỏ theo quy tắc của JVM.
- MaxRAM: giới hạn RAM mà JVM dùng làm cơ sở tính ergonomic sizing.

Các cờ phần trăm được hỗ trợ trên nhiều JDK hiện đại; giá trị mặc định và quy tắc cụ thể có thể thay đổi theo phiên bản, kiến trúc và loại JVM. Hãy kiểm tra cờ thực tế bằng PrintFlagsFinal hoặc tài liệu của vendor.

### 3.1. MaxRAMPercentage

Ví dụ:

~~~bash
java -XX:MaxRAMPercentage=60.0 -jar app.jar
~~~

Nếu JVM nhận diện memory limit là 1 GiB và không có cờ khác ghi đè, MaxRAMPercentage=60.0 đặt mục tiêu heap max theo tỷ lệ 60% của dung lượng RAM được JVM dùng cho ergonomic sizing. Phần còn lại phải đủ cho non-heap/native memory và headroom.

Không có một tỷ lệ tối ưu cho mọi ứng dụng. Ứng dụng dùng nhiều direct buffer hoặc nhiều thread có thể cần tỷ lệ heap thấp hơn. Ứng dụng tạo nhiều đối tượng Java nhưng ít native memory có thể cần tỷ lệ heap cao hơn sau khi đo.

### 3.2. Xmx và MaxRAMPercentage

Nếu Xmx được chỉ định rõ, nó thường quyết định heap max thay cho giá trị tính theo MaxRAMPercentage. Vì vậy, cấu hình cả hai có thể gây nhầm lẫn. Khi cần sizing theo tỷ lệ container, thường nên dùng MaxRAMPercentage và không đặt Xmx cố định, trừ khi có lý do vận hành rõ ràng.

Nếu ứng dụng cần Xmx cố định, hãy tính nó từ ngân sách tổng và kiểm tra khi memory limit thay đổi. Một Xmx phù hợp với container 4 GiB có thể không phù hợp khi cùng image được chạy trong container 1 GiB.

### 3.3. MaxRAM không phải giới hạn cgroup

MaxRAM cho JVM biết mức RAM tối đa cần dùng trong tính toán ergonomic. Nó không tạo memory limit cho container và không thay thế Docker memory limit hoặc cgroup configuration.

Nếu cgroup không có memory limit, JVM có thể dựa trên thông tin host hoặc MaxRAM tùy phiên bản và cấu hình. Không dùng MaxRAM để thay thế việc đặt resource limit ở runtime.

## 4. Dành ngân sách cho bộ nhớ ngoài Java heap

Khi thiết kế container Java, cần tính tổng bộ nhớ theo dạng ngân sách:

~~~text
Container memory limit
  = Java heap
  + Metaspace
  + Code cache
  + Thread stacks
  + Direct buffers
  + GC/JVM native memory
  + JNI và native libraries
  + Memory-mapped pages và cache được tính vào cgroup
  + Headroom
~~~

Đây là mô hình lập kế hoạch, không phải công thức hạch toán chính xác. Một số vùng có thể chia sẻ hoặc được kernel hạch toán theo cách khác; reserved virtual address space cũng không đồng nghĩa toàn bộ dung lượng đã trở thành resident memory.

### 4.1. Ví dụ ngân sách container 1 GiB

Giả sử service chạy trong container có giới hạn 1 GiB. Một cấu hình khởi đầu có thể dành khoảng 50% cho heap và giữ phần còn lại cho các vùng khác:

| Thành phần | Ngân sách minh họa |
|---|---:|
| Java heap max | 512 MiB |
| Direct memory cap | 128 MiB |
| Metaspace cap | 128 MiB |
| Thread stacks, code cache, GC, JNI/native và vùng khác | 160 MiB |
| Headroom cho dao động, page cache và hoạt động hệ thống | 96 MiB |
| Tổng | 1.024 MiB |

Các con số chỉ minh họa cách chia ngân sách. Không phải mọi thành phần đều đạt đúng mức cap cùng lúc; một số vùng có thể cần nhiều hơn. Nếu ứng dụng có hàng trăm thread, nhiều direct buffer hoặc thư viện native lớn, phải đo lại và điều chỉnh.

Không nên cộng kích thước reserved của code cache hoặc thread stack như thể toàn bộ đã resident. Ngược lại, cũng không được bỏ qua các trang native thực tế đã được cấp phát và tính vào cgroup.

## 5. Các vùng non-heap và cách giới hạn

### 5.1. Metaspace

Metaspace lưu metadata của class trong native memory. Ứng dụng có nhiều class, class loader động, proxy, framework hoặc hot reload có thể dùng metaspace đáng kể.

Có thể đặt giới hạn:

~~~bash
-XX:MaxMetaspaceSize=128m
~~~

Giới hạn quá thấp có thể gây OutOfMemoryError: Metaspace dù Java heap còn nhiều. Hãy quan sát metaspace used/committed và vòng đời class loader trước khi đặt cap.

### 5.2. Direct buffers

NIO và nhiều thư viện networking có thể cấp phát direct ByteBuffer ngoài Java heap. Các buffer này hữu ích để giảm copy trong I/O nhưng vẫn tiêu thụ native memory và bị tính vào ngân sách container.

Có thể giới hạn tổng dung lượng direct buffer được JVM quản lý bằng:

~~~bash
-XX:MaxDirectMemorySize=128m
~~~

Giới hạn này không bao phủ mọi allocation native. Một thư viện JNI hoặc native networking có thể cấp phát ngoài cơ chế direct buffer của JVM. Nếu cap quá thấp, ứng dụng có thể gặp OutOfMemoryError: Direct buffer memory dù heap còn trống.

### 5.3. Thread stacks

Mỗi thread Java thường có stack riêng. Kích thước stack được điều chỉnh bằng Xss:

~~~bash
-Xss512k
~~~

Giảm Xss có thể giảm ngân sách stack khi ứng dụng có nhiều thread, nhưng stack quá nhỏ có thể gây StackOverflowError trong code có call depth lớn hoặc framework dùng nhiều stack frame. Kích thước stack được reserve và commit theo cách phụ thuộc JVM/OS; không nên nhân Xss với số thread rồi coi đó là mức resident memory chính xác.

Tối ưu số thread thường quan trọng không kém việc giảm Xss. Thread pool không giới hạn có thể làm tăng stack memory, native thread metadata và áp lực scheduler.

### 5.4. Code cache

JIT compiler lưu mã máy đã biên dịch trong code cache. JVM có thể reserve một vùng địa chỉ cho code cache và commit theo nhu cầu. Có thể điều chỉnh bằng ReservedCodeCacheSize, nhưng giới hạn quá thấp có thể làm JIT không biên dịch thêm được hoặc ảnh hưởng hiệu năng.

Chỉ điều chỉnh code cache khi có số liệu và hiểu hành vi compiler. Không lấy dung lượng reserve làm mức RSS thực tế.

### 5.5. GC và JVM internal

Garbage collector cần các cấu trúc native để theo dõi vùng heap, marking, remembered set, card table, region metadata và các dữ liệu nội bộ khác. Mức sử dụng phụ thuộc collector, kích thước heap, số CPU và đặc tính workload.

G1, ZGC, Shenandoah và các collector khác có đặc tính bộ nhớ khác nhau. Chuyển collector có thể làm thay đổi cả heap layout và native overhead. Khi chọn collector cho container nhỏ, cần benchmark trên đúng memory limit thay vì chỉ dựa vào heap size.

### 5.6. JNI và thư viện native

Thư viện native có thể cấp phát qua malloc hoặc allocator riêng, tạo thread native, ánh xạ file hoặc giữ cache ngoài heap. Những allocation này không nhất thiết xuất hiện trong chỉ số Java heap hay toàn bộ báo cáo heap dump.

Nếu RSS/cgroup memory cao hơn nhiều so với heap và các vùng JVM đã biết, kiểm tra JNI, native library, allocator, memory-mapped file và số thread. Không kết luận ngay đó là memory leak trong Java heap.

## 6. Cấu hình Java container bằng Docker

Ví dụ chạy ứng dụng với memory limit 1 GiB và giới hạn heap theo phần trăm:

~~~bash
docker run -d \
  --name orders-api \
  --memory=1g \
  -e JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=50.0 -XX:MaxDirectMemorySize=128m -XX:MaxMetaspaceSize=128m" \
  example/orders-api:1.0
~~~

JAVA_TOOL_OPTIONS được JVM đọc khi khởi động, giúp truyền tùy chọn mà không cần sửa command trong image. Giá trị ở ví dụ là điểm bắt đầu để minh họa ngân sách, cần điều chỉnh theo workload và JDK thực tế.

Nếu image đã định nghĩa JAVA_TOOL_OPTIONS, hãy kiểm tra cách biến được ghép hoặc ghi đè trong môi trường triển khai. Tránh vô tình xóa các cờ cần thiết như truststore, timezone hoặc cấu hình runtime khác.

### 6.1. Cấu hình trong Docker Compose

~~~yaml
services:
  app:
    image: example/orders-api:1.0
    mem_limit: 1g
    environment:
      JAVA_TOOL_OPTIONS: >-
        -XX:MaxRAMPercentage=50.0
        -XX:MaxDirectMemorySize=128m
        -XX:MaxMetaspaceSize=128m
    restart: unless-stopped
~~~

mem_limit đặt giới hạn memory cho service theo khả năng Compose/runtime. Cần kiểm tra cấu hình đã render và giới hạn thực tế trong container. Nếu dùng nền tảng điều phối hoặc Compose triển khai theo Swarm, cách khai báo resource limits có thể khác.

### 6.2. Đặt heap cố định khi cần

Nếu vận hành yêu cầu Xmx cố định, có thể dùng:

~~~yaml
services:
  app:
    image: example/orders-api:1.0
    mem_limit: 1g
    environment:
      JAVA_TOOL_OPTIONS: >-
        -Xms256m
        -Xmx512m
        -XX:MaxDirectMemorySize=128m
        -XX:MaxMetaspaceSize=128m
~~~

Xmx 512 MiB không có nghĩa phần còn lại chắc chắn đủ. Cần đo stack, code cache, GC, JNI, memory-mapped pages và headroom. Khi tăng số thread hoặc thay đổi collector, ngân sách cần được đánh giá lại.

## 7. JVM nhận diện CPU container

Container support không chỉ liên quan đến memory. JVM cũng có thể xem CPU quota và cpuset để quyết định số bộ xử lý khả dụng. Điều này ảnh hưởng đến:

- Runtime.availableProcessors().
- Kích thước mặc định của một số thread pool.
- Số worker của garbage collector.
- Mức song song của JIT compiler và các tác vụ runtime.
- Các thư viện tự chọn concurrency dựa trên số processor.

Nếu container được giới hạn bằng cpuset-cpus hoặc CPU quota, JVM hiện đại có thể điều chỉnh số processor mà runtime báo cho ứng dụng. Tuy nhiên, cách làm tròn quota và nhận diện cgroup phụ thuộc phiên bản JDK.

### 7.1. ActiveProcessorCount

Có thể ép JVM dùng số processor nhất định bằng:

~~~bash
-XX:ActiveProcessorCount=2
~~~

Tùy chọn này hữu ích khi cần điều chỉnh số CPU mà JVM dùng cho ergonomic decisions. Nó không tạo CPU quota, không pin thread vào CPU cụ thể và không thay thế cgroup CPU limit. Kernel vẫn áp dụng quota/cpuset đã cấu hình cho container.

Không đặt ActiveProcessorCount lớn hơn năng lực CPU thực tế chỉ để tăng thread pool. Điều đó có thể khiến JVM tạo quá nhiều worker và làm tăng tranh chấp CPU.

### 7.2. Kiểm tra processor count trong Java

Một đoạn code đơn giản:

~~~java
public class CpuInfo {
    public static void main(String[] args) {
        System.out.println(
            "Available processors: " +
            Runtime.getRuntime().availableProcessors()
        );
    }
}
~~~

Chạy trong đúng container để biết JVM đang báo bao nhiêu processor cho ứng dụng. So sánh kết quả với cpuset và CPU quota mà runtime áp dụng.

## 8. Kiểm tra JVM đang nhận diện memory limit nào

Không nên chỉ nhìn file cấu hình. Cần kiểm tra từ JVM đang chạy và cgroup của container.

### 8.1. Xem thông tin hệ thống JVM

Trên các JDK hỗ trợ:

~~~bash
java -XshowSettings:system -version
~~~

Output có thể hiển thị provider container, memory limit, CPU quota hoặc số processor khả dụng. Các mục cụ thể phụ thuộc phiên bản JDK và nền tảng.

### 8.2. Xem các JVM flags

~~~bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'UseContainerSupport|MaxRAM|InitialRAMPercentage|MaxRAMPercentage|MaxHeapSize|ActiveProcessorCount'
~~~

Lệnh giúp xem giá trị cuối cùng của một số cờ. Cần đọc cả trạng thái default/command-line trong output. Một số cờ không tồn tại trên bản Java cũ hoặc có tên khác.

Với tiến trình đang chạy, dùng jcmd:

~~~bash
jcmd 1 VM.flags
jcmd 1 VM.info
~~~

PID 1 chỉ đúng nếu JVM là tiến trình PID 1 trong container. Nếu ứng dụng chạy dưới supervisor hoặc shell wrapper, xác định PID JVM thực tế trước.

### 8.3. Kiểm tra cgroup memory trực tiếp

Trên cgroup v2, trong container có thể xem:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

memory.max thể hiện giới hạn tối đa; giá trị max biểu thị không có giới hạn cứng tại cgroup đó. memory.current là mức sử dụng hiện tại được kernel hạch toán. memory.events có các bộ đếm như high, max, oom và oom_kill tùy kernel.

Trên cgroup v1, các file thường gặp:

~~~bash
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
~~~

Đường dẫn có thể khác theo mount layout và cgroup namespace. Nếu file không có trong container, kiểm tra từ host bằng cách xác định cgroup path tương ứng.

### 8.4. Xem giới hạn qua Docker

Có thể xem cấu hình memory của container:

~~~bash
docker inspect -f 'memory={{.HostConfig.Memory}} memorySwap={{.HostConfig.MemorySwap}}' orders-api
~~~

Giá trị Memory bằng 0 thường cho biết không đặt giới hạn memory ở cấu hình container; điều đó không đồng nghĩa host không có giới hạn từ cgroup cha hoặc hệ thống điều phối. Hãy đối chiếu với file cgroup hiệu lực.

Docker stats:

~~~bash
docker stats orders-api
~~~

docker stats cung cấp góc nhìn vận hành về memory usage và giới hạn hiển thị cho container. Cách tính cache và cách trình bày có thể khác với số liệu JVM. Dùng nó cùng cgroup files và JVM metrics thay vì xem một chỉ số là nguồn duy nhất.

## 9. Đo heap và native memory trong JVM

### 9.1. Heap metrics

JMX MemoryMXBean và các garbage collector metrics cho biết heap used, committed và max. Có thể dùng JConsole, VisualVM, JMX exporter hoặc công cụ giám sát runtime để thu thập.

Heap dump giúp phân tích đối tượng Java còn được giữ tham chiếu. Nó không mô tả đầy đủ mọi allocation native và không thay thế đo RSS/cgroup memory.

### 9.2. Native Memory Tracking

HotSpot có Native Memory Tracking (NMT) để theo dõi nhiều nhóm cấp phát native nội bộ của JVM. Cần bật khi JVM khởi động:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Sau đó có thể truy vấn:

~~~bash
jcmd 1 VM.native_memory summary
~~~

Có thể dùng detail thay cho summary để thu thập thông tin sâu hơn, nhưng mức chi tiết và overhead cao hơn. NMT có overhead bộ nhớ và CPU; chỉ bật mức phù hợp với nhu cầu chẩn đoán.

NMT không theo dõi mọi allocation của thư viện native bên thứ ba hoặc mọi trang được kernel hạch toán. Nếu tổng cgroup memory cao hơn NMT đáng kể, tiếp tục kiểm tra JNI, native allocator, memory-mapped file, page cache và các tiến trình khác trong cùng cgroup.

### 9.3. Direct buffer metrics

Có thể quan sát các BufferPoolMXBean để xem số lượng buffer, memory used và capacity của pool direct/mapped. Những chỉ số này giúp phát hiện direct memory tăng mà heap không tăng tương ứng.

Nếu dùng thư viện networking như Netty, kiểm tra thêm allocator metrics riêng vì thư viện có thể quản lý pool và cache ngoài heap theo cách riêng.

### 9.4. Thread count và stack

Theo dõi số thread Java và native thread cùng thời gian. Một thread mới thường kéo theo stack và cấu trúc native liên quan. Số thread tăng không kiểm soát có thể làm bộ nhớ ngoài heap tăng và gây lỗi tạo native thread trước khi heap đầy.

Các thông báo thường gặp gồm unable to create native thread hoặc OutOfMemoryError: unable to create native thread. Điều tra giới hạn PID, giới hạn user process trên host, memory dành cho stack và thread pool.

## 10. Phân biệt Java OutOfMemoryError với cgroup OOM kill

Không phải mọi sự cố bộ nhớ đều tạo cùng một loại lỗi:

| Triệu chứng | Ý nghĩa có thể có | Nơi kiểm tra |
|---|---|---|
| Java heap space | Không cấp phát được đối tượng trong heap | Heap metrics, heap dump, Xmx |
| GC overhead limit exceeded | JVM dành tỷ lệ lớn thời gian cho GC nhưng thu hồi ít | Heap sizing, allocation rate, object retention |
| Metaspace | Không đủ metadata space | Class loading, classloader leak, metaspace cap |
| Direct buffer memory | Hết ngân sách direct buffer JVM quản lý | BufferPoolMXBean, MaxDirectMemorySize |
| Unable to create native thread | Không tạo thêm được native thread | Thread count, PID limit, stack và native memory |
| Container bị OOMKilled | Kernel/cgroup kết thúc tiến trình vì áp lực memory | Docker inspect, memory.events, kernel logs |
| Exit code 137 | Tiến trình có thể đã nhận SIGKILL | Kiểm tra OOMKilled và sự kiện kernel; 137 tự nó không chứng minh OOM |

### 10.1. OOM trong Java heap

Khi heap đạt Xmx và không thể cấp phát thêm sau GC, JVM thường ném OutOfMemoryError. Nếu cấu hình phù hợp, có thể tạo heap dump để phân tích:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/java
~~~

Heap dump có thể lớn gần bằng heap và cần dung lượng lưu trữ đủ. Nếu filesystem container chỉ đọc, phải mount một thư mục ghi riêng cho dump. Heap dump có thể chứa dữ liệu nhạy cảm trong bộ nhớ ứng dụng; cần bảo vệ quyền truy cập.

### 10.2. Cgroup OOM kill

Khi cgroup vượt memory limit, kernel có thể chọn một hoặc nhiều tiến trình để kill. JVM có thể bị dừng đột ngột và không kịp ghi log, heap dump hoặc shutdown hook.

Kiểm tra:

~~~bash
docker inspect -f '{{.State.OOMKilled}} {{.State.ExitCode}}' orders-api
~~~

Trên cgroup v2, kiểm tra memory.events để xem bộ đếm oom và oom_kill. Trên host, log kernel có thể ghi nhận tiến trình bị OOM killer chọn. Dữ liệu cần được đối chiếu với thời điểm container dừng.

Exit code 137 thường tương ứng SIGKILL nhưng cũng có thể do người vận hành hoặc hệ thống khác gửi tín hiệu. Không kết luận OOM chỉ dựa vào mã 137.

## 11. Ví dụ tính heap theo memory limit

Giả sử service có memory limit 1 GiB và cần chạy khoảng 100 thread, dùng NIO direct buffer và một framework có nhiều class.

Một cấu hình ban đầu có thể:

~~~bash
-XX:MaxRAMPercentage=50.0
-XX:MaxDirectMemorySize=128m
-XX:MaxMetaspaceSize=128m
-Xss512k
~~~

Ý nghĩa:

- Heap max được tính theo 50% dung lượng RAM mà JVM nhận diện cho ergonomic sizing.
- Direct buffer JVM quản lý bị giới hạn ở 128 MiB.
- Metaspace có cap 128 MiB; cần xác minh ứng dụng đủ class metadata trong giới hạn này.
- Stack mỗi thread được cấu hình 512 KiB; phải kiểm thử stack depth và số thread thực tế.

Phần còn lại phải chứa code cache, GC structures, JVM internal, native libraries, memory-mapped pages, các tiến trình cùng cgroup và headroom. Nếu số liệu thực tế cho thấy cần thêm bộ nhớ native, giảm heap percentage hoặc tăng container memory limit.

Không coi cấu hình trên là khuyến nghị chung cho mọi ứng dụng. Một service dùng Netty, compression, cryptography hoặc JNI có thể cần ngân sách ngoài heap lớn hơn nhiều. Một ứng dụng ít thread và ít direct buffer có thể có profile khác.

## 12. Quy trình sizing cho Java container

Một quy trình thực tế:

1. Xác định memory limit thật của container từ Docker, orchestrator và cgroup.
2. Xác nhận JDK nhận diện đúng giới hạn bằng XshowSettings hoặc thông tin container của JVM.
3. Xác định heap usage, allocation rate và heap max cần thiết dưới tải đại diện.
4. Đo metaspace, direct buffers, thread count, code cache và NMT.
5. Ước lượng JNI/native library, mapped files và page cache.
6. Dành headroom cho peak load, startup, JIT warmup và GC.
7. Chọn MaxRAMPercentage hoặc Xmx dựa trên ngân sách tổng.
8. Đặt cap cho direct memory/metaspace/stack chỉ khi có số liệu và hiểu giới hạn của ứng dụng.
9. Chạy load test trong container có cùng memory/cpu limits với production.
10. Theo dõi cgroup memory, JVM metrics, GC pause và OOM events.
11. Thử nghiệm restart, rolling update và hành vi khi memory pressure tăng.
12. Ghi lại cấu hình theo JDK version, base image và loại host.

### 12.1. Đừng sizing chỉ từ startup

Ứng dụng Java có thể tăng memory sau startup do JIT compilation, cache warmup, tải class động, connection pool, request concurrency và direct buffer. Đo ngay sau khi process khởi động có thể đánh giá thấp peak memory.

Hãy chạy workload đại diện đủ lâu để quan sát steady state và burst. Thu thập cả peak memory cgroup, heap committed/used, non-heap metrics và GC behavior.

### 12.2. Dành headroom cho hoạt động bất thường

Startup, redeploy, tải dữ liệu lớn, tạo heap dump hoặc xử lý request đồng thời có thể tạo peak memory. Nếu container luôn chạy sát memory limit trong điều kiện bình thường, một đợt tăng tải nhỏ có thể kích hoạt OOM kill.

Headroom cần dựa trên biến động đã đo và mức rủi ro chấp nhận được. Không dùng một con số phần trăm cố định cho mọi service.

## 13. Chẩn đoán JVM không nhận diện đúng container

Nếu JVM báo heap max lớn hơn nhiều so với memory limit:

- Kiểm tra JDK vendor và version có hỗ trợ container/cgroup hiện tại không.
- Xác nhận UseContainerSupport được bật trên phiên bản hỗ trợ.
- Kiểm tra cgroup v1/v2 và các file memory limit có hiển thị với tiến trình không.
- Kiểm tra Docker hoặc orchestrator có thực sự đặt memory limit không.
- Kiểm tra Xmx, MaxRAM hoặc các biến JAVA_TOOL_OPTIONS/JDK_JAVA_OPTIONS có ghi đè ergonomic sizing không.
- Xác minh tiến trình đang chạy trong đúng container và đúng Docker context.
- Kiểm tra container cgroup namespace hoặc quyền đọc file cgroup.

Nếu JVM báo số CPU lớn hơn mong đợi:

- Kiểm tra cpuset-cpus, CPU quota và cgroup hierarchy.
- Kiểm tra JDK có hỗ trợ nhận diện cgroup version của host không.
- Xem Runtime.availableProcessors() trong chính container.
- Kiểm tra ActiveProcessorCount hoặc cấu hình JVM do image đưa vào.

Không giải quyết bằng cách giảm Xmx hoặc ActiveProcessorCount một cách mù quáng trước khi xác định JVM đang đọc sai nguồn nào. Sửa nguyên nhân ở runtime hoặc cấu hình JVM để các môi trường tương tự có hành vi nhất quán.

## 14. Những lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Xmx bằng memory limit | Non-heap làm tổng memory vượt cgroup limit | Dành ngân sách cho native/off-heap và headroom |
| Tin rằng heap used là tổng RAM | Bỏ sót direct memory, stacks và native allocations | Kết hợp JVM metrics với cgroup memory |
| JDK cũ không nhận diện cgroup | JVM sizing theo host hoặc thông tin sai | Nâng JDK hoặc dùng cấu hình tương thích đã xác minh |
| Dùng MaxRAM như memory limit | Không giới hạn mức kernel cho phép | Đặt limit ở Docker/orchestrator |
| MaxDirectMemorySize quá thấp | Lỗi Direct buffer memory | Đo direct buffers và điều chỉnh |
| MaxMetaspaceSize quá thấp | Lỗi Metaspace khi load class | Đo metadata và classloader lifecycle |
| Xss quá nhỏ | StackOverflowError | Kiểm tra call depth và thread stack requirement |
| Thread pool không giới hạn | Native memory và PID tăng | Giới hạn concurrency và thread pool |
| Coi exit 137 là bằng chứng OOM | Chẩn đoán sai nguyên nhân SIGKILL | Kiểm tra OOMKilled, memory.events và kernel log |
| Không có headroom | Container bị kill khi peak load hoặc warmup | Benchmark peak và dành vùng dự phòng |

## 15. Checklist trước khi phát hành Java container

- Đã xác định memory limit thực tế của cgroup/container.
- JDK version và vendor hỗ trợ cgroup version đang dùng.
- JVM container support được bật và đã xác minh.
- Heap max được tính từ ngân sách tổng, không bằng toàn bộ memory limit.
- Đã dự trù metaspace, code cache, thread stacks, direct buffers và native libraries.
- MaxDirectMemorySize và MaxMetaspaceSize chỉ được đặt khi có số liệu.
- Số thread và thread pool có giới hạn phù hợp.
- CPU count mà JVM nhận diện phù hợp với quota/cpuset.
- Đã kiểm tra bằng XshowSettings, PrintFlagsFinal hoặc jcmd.
- Đã theo dõi cgroup memory cùng JVM heap/non-heap metrics.
- Có khả năng phân biệt Java OutOfMemoryError và cgroup OOM kill.
- Heap dump và log có đường dẫn ghi cùng quyền truy cập an toàn.
- Đã load test trong container có giới hạn giống production.
- Đã dành headroom cho startup, warmup và peak traffic.

## 16. Nguyên tắc kết luận

JVM container awareness giúp runtime nhận diện giới hạn CPU và memory mà cgroup áp dụng, từ đó điều chỉnh heap sizing và một số quyết định ergonomic. Khả năng này phụ thuộc phiên bản JDK, vendor, kernel và cgroup v1/v2; luôn xác minh bằng chính JVM đang chạy trong container.

Memory limit là ngân sách cho toàn bộ tiến trình trong cgroup. Java heap chỉ là một phần; metaspace, code cache, thread stacks, direct buffers, GC structures, JNI/native libraries và các trang được ánh xạ cũng tiêu thụ bộ nhớ. Đặt Xmx sát memory limit có thể khiến kernel OOM kill tiến trình dù heap chưa đầy.

Hãy đo cả heap lẫn non-heap, dành headroom theo workload, chọn MaxRAMPercentage hoặc Xmx dựa trên ngân sách tổng và xác minh bằng cgroup metrics. Khi container bị dừng, phân biệt OutOfMemoryError của JVM với OOM kill của kernel trước khi điều chỉnh cấu hình.
