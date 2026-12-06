# Kiểm tra collector đang dùng và các giá trị mặc định thực tế

Tên bộ thu gom rác (Garbage Collector, GC) được nhắc đến trong tài liệu JDK hoặc trong cấu hình triển khai chưa chắc là collector mà một tiến trình Java cụ thể đang sử dụng. Collector mặc định phụ thuộc JVM implementation, phiên bản JDK, kiến trúc, loại máy, tài nguyên mà JVM nhìn thấy và các cờ khởi chạy. Một service còn có thể nhận cờ từ script, container image, biến môi trường hoặc hệ thống triển khai.

Muốn chẩn đoán GC chính xác, cần trả lời ba câu hỏi riêng:

1. **JVM nào đang chạy?** Xác định vendor, tên VM, phiên bản, kiến trúc và môi trường thực thi.
2. **Collector nào đang hoạt động?** Xác nhận từ chính tiến trình đang phục vụ workload, bằng GC initialization log, runtime flags hoặc MXBean.
3. **Các giá trị hiệu lực là gì?** Đọc giá trị sau khi JVM áp dụng cờ người dùng và ergonomics, thay vì đoán từ một bảng mặc định chung.

Phân biệt ba câu hỏi này tránh các lỗi thường gặp như kiểm tra một lệnh java khác với JDK mà service đang dùng, nhầm giá trị mặc định ban đầu với giá trị đã được JVM tự điều chỉnh, hoặc kết luận collector chỉ từ một cờ đơn lẻ.

Bài học thuộc phần Các bộ thu gom của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cách kiểm tra collector đang dùng và các giá trị mặc định thực tế trên đúng runtime, cách đọc nguồn gốc cờ JVM, sự khác nhau giữa HotSpot và JVM khác, cũng như quy trình lưu bằng chứng để có thể tái hiện kết quả.

## Mục tiêu

Sau bài học, bạn có thể:

- Xác định đúng tiến trình Java và JVM implementation cần kiểm tra.
- Phân biệt giá trị mặc định ban đầu, giá trị ergonomic và giá trị hiệu lực sau khi áp dụng cấu hình.
- Kiểm tra collector thực tế qua GC initialization log, runtime flags và GarbageCollectorMXBean.
- Dùng java, jcmd, jstat và JMX để thu thập bằng chứng.
- Hiểu vì sao default collector có thể khác giữa JDK 8, JDK 17/21, vendor và nền tảng.
- Kiểm tra tác động của container memory limit, CPU quota và các cờ heap ergonomics.
- Tránh kết luận sai khi dùng lệnh kiểm tra trên một JVM khác với tiến trình production.
- Lập báo cáo ngắn có đủ phiên bản, collector, heap và các giá trị hiệu lực.

## 1. Ba khái niệm cần tách biệt

Khi nói về “default GC”, mọi người có thể đang đề cập đến ba điều khác nhau:

| Khái niệm | Ý nghĩa | Cách kiểm tra |
|---|---|---|
| Initial/default value | Giá trị ban đầu do JVM khai báo trước khi áp dụng ergonomics hoặc cấu hình khởi chạy | PrintFlagsInitial trên HotSpot |
| Ergonomic/effective value | Giá trị JVM chọn sau khi xem xét tài nguyên, phiên bản và chính sách runtime | PrintFlagsFinal, jcmd VM.flags |
| Active collector | Collector thực sự được tiến trình sử dụng khi chạy | GC initialization log, runtime flags và MXBean |

Ví dụ, một cờ heap có thể có giá trị ban đầu khác với giá trị cuối cùng vì JVM tự tính theo RAM khả dụng. Một collector có thể là lựa chọn mặc định của một phiên bản HotSpot, nhưng ứng dụng lại truyền cờ để chọn collector khác. Một service có thể được khởi chạy bằng JDK khác với JDK mà người vận hành gọi từ terminal.

Vì vậy, báo cáo nên ghi rõ “giá trị ban đầu”, “giá trị hiệu lực” hay “collector đang hoạt động”. Không dùng từ “default” cho cả ba.

## 2. Xác định đúng JVM đang chạy

Trước khi đọc GC flags, hãy xác định đúng tiến trình và runtime. Nếu kiểm tra nhầm Java executable trên PATH, kết quả có thể không liên quan đến service đang điều tra.

### 2.1. Kiểm tra Java executable trong terminal

Các lệnh cơ bản:

~~~bash
java -version
java -XshowSettings:vm -version
~~~

Trên Windows có thể xác định executable được shell tìm thấy:

~~~powershell
Get-Command java
where.exe java
~~~

Trên Linux hoặc macOS:

~~~bash
which java
readlink -f "$(which java)"
~~~

Các lệnh này chỉ cho biết Java được tìm thấy trong môi trường shell hiện tại. Chúng chưa chứng minh service đang chạy bằng đúng executable đó.

### 2.2. Xác định tiến trình Java

Trên HotSpot, jcmd có thể liệt kê các tiến trình Java mà công cụ có thể attach:

~~~bash
jcmd -l
~~~

Sau khi xác định PID:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.info
~~~

Các lệnh này giúp xác định phiên bản VM, command line và thông tin runtime của chính tiến trình. Dùng jcmd từ JDK tương thích với tiến trình và chạy bằng tài khoản có quyền attach phù hợp.

### 2.3. Vì sao cần kiểm tra chính tiến trình?

Một máy có thể đồng thời chạy:

- Service dùng JDK 17 trong thư mục cài đặt riêng.
- Công cụ quản trị dùng JDK 21 trên PATH.
- Một job batch chạy trong container với memory limit khác.
- Một tiến trình dùng JVM vendor khác dù cùng báo phiên bản ngôn ngữ Java.

Kết quả java -version từ terminal chỉ phản ánh executable được gọi trong terminal. Để xác định cấu hình service, hãy lấy thông tin từ PID của service.

## 3. Xác định JVM implementation và phiên bản

Java là nền tảng và bộ API; JVM là implementation thực thi bytecode. HotSpot, Eclipse OpenJ9 và các JVM khác có thể chọn collector, đặt tên cờ và cung cấp công cụ chẩn đoán khác nhau.

### 3.1. Các thuộc tính trong ứng dụng

Có thể in thông tin runtime ngay trong service:

~~~java
public class RuntimeDetails {
    public static void main(String[] args) {
        System.out.println("java.version = " +
                System.getProperty("java.version"));
        System.out.println("java.runtime.version = " +
                System.getProperty("java.runtime.version"));
        System.out.println("java.vm.name = " +
                System.getProperty("java.vm.name"));
        System.out.println("java.vm.vendor = " +
                System.getProperty("java.vm.vendor"));
        System.out.println("java.vm.version = " +
                System.getProperty("java.vm.version"));
        System.out.println("os.arch = " +
                System.getProperty("os.arch"));
    }
}
~~~

Các thuộc tính này giúp ghi nhận runtime mà ứng dụng thực sự đang dùng. Không nên chỉ dựa vào java.version vì hai vendor có thể cung cấp cùng phiên bản ngôn ngữ nhưng khác JVM implementation và chính sách GC.

### 3.2. HotSpot và OpenJ9 không dùng cùng một bộ cờ

Trên HotSpot, các cờ chọn collector thường gặp gồm:

- UseSerialGC
- UseParallelGC
- UseG1GC
- UseZGC
- UseShenandoahGC nếu bản build hỗ trợ

OpenJ9 có các chính sách GC và cờ riêng, chẳng hạn lựa chọn policy bằng tùy chọn Xgcpolicy. Không áp dụng máy móc cờ HotSpot như UseG1GC cho OpenJ9.

Trước khi dùng một lệnh chẩn đoán, hãy xác định VM implementation. Nếu jcmd hoặc một cờ HotSpot không tồn tại trên JVM khác, đó có thể là khác biệt công cụ chứ không phải tiến trình không dùng GC.

## 4. Collector mặc định thay đổi theo JDK và JVM

Không có một collector mặc định chung cho mọi JVM. Một số xu hướng thường gặp trên HotSpot:

| Môi trường | Xu hướng mặc định thường gặp | Lưu ý |
|---|---|---|
| HotSpot JDK 8 trên server-class machine | Parallel GC thường là lựa chọn mặc định | Ergonomics và loại máy ảnh hưởng lựa chọn |
| HotSpot JDK 8 trên client-class machine | Serial GC có thể được chọn | Phụ thuộc build và phân loại máy |
| HotSpot JDK 9 trở lên | G1 là collector mặc định phổ biến trên cấu hình server | Vendor, nền tảng và cấu hình có thể làm khác |
| HotSpot với ZGC hoặc Shenandoah | Thường cần chọn rõ hoặc phụ thuộc build/policy cụ thể | Kiểm tra hỗ trợ của JDK và flags thực tế |
| Eclipse OpenJ9 | Gencon thường là policy mặc định phổ biến | Dùng công cụ và cờ OpenJ9 tương ứng |

Đây là định hướng lịch sử và triển khai phổ biến, không phải hợp đồng áp dụng cho mọi bản phân phối. Vendor có thể thay đổi build, nền tảng có thể có lựa chọn khác và cấu hình khởi chạy có thể override default.

### 4.1. JDK 8 và JDK 9+ là mốc cần chú ý

Trên HotSpot JDK 8, Parallel GC thường được chọn mặc định cho server-class machine; Serial GC có thể được chọn trong cấu hình client-class. G1 đã tồn tại nhưng chưa là mặc định chung.

Từ HotSpot JDK 9, G1 trở thành lựa chọn mặc định phổ biến cho cấu hình server thông thường. Do đó, nâng cấp từ JDK 8 lên JDK 17 hoặc 21 mà không chỉ định collector có thể làm collector mặc định thay đổi.

Đừng suy ra collector đang dùng chỉ từ phiên bản JDK. Hãy kiểm tra GC initialization log hoặc runtime flags của chính tiến trình.

### 4.2. Các collector có sẵn phụ thuộc bản build

Không phải mọi bản JDK đều hỗ trợ mọi collector trên mọi nền tảng. Ví dụ, ZGC hoặc Shenandoah có thể có giới hạn theo phiên bản, kiến trúc hoặc vendor build. Cờ không được hỗ trợ có thể khiến JVM từ chối khởi động hoặc báo tùy chọn không hợp lệ.

Trước khi triển khai cờ mới:

1. Kiểm tra tài liệu của đúng vendor và JDK.
2. Chạy thử bằng đúng binary dự kiến.
3. Xác nhận collector trong GC initialization log.
4. Kiểm tra workload và hành vi pause/throughput sau khi bật.

## 5. Kiểm tra giá trị ban đầu và giá trị cuối cùng bằng PrintFlags

HotSpot cung cấp hai lệnh rất hữu ích để phân biệt giá trị ban đầu với giá trị sau khi JVM áp dụng ergonomics.

### 5.1. PrintFlagsInitial

~~~bash
java -XX:+PrintFlagsInitial -version
~~~

Lệnh này in các giá trị ban đầu của cờ JVM theo implementation đang chạy. Nó hữu ích để xem giá trị mặc định khai báo bởi runtime.

Tuy nhiên, các giá trị ban đầu không nhất thiết là giá trị được dùng trong service sau khi JVM áp dụng heap ergonomics, container detection hoặc cờ dòng lệnh.

### 5.2. PrintFlagsFinal

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Lệnh này in các giá trị cuối cùng sau khi JVM xử lý ergonomics và các tùy chọn của lần chạy đó. Output HotSpot thường hiển thị tên cờ, kiểu, giá trị và thông tin nguồn hoặc nhóm cờ.

Ví dụ minh họa:

~~~text
bool UseG1GC = true {product} {ergonomic}
size_t MaxHeapSize = ... {product} {ergonomic}
uintx ParallelGCThreads = ... {product} {ergonomic}
~~~

Định dạng và tên nguồn có thể khác giữa các JDK. Thông tin ergonomic cho biết giá trị được JVM tự chọn; command line cho biết giá trị được người dùng truyền rõ ràng; default biểu thị giá trị mặc định ban đầu theo cách runtime báo cáo.

### 5.3. PrintCommandLineFlags

~~~bash
java -XX:+PrintCommandLineFlags -version
~~~

Cờ này in các tùy chọn command line liên quan mà JVM báo cáo. Nó hữu ích để nhận diện một số quyết định ergonomics và cờ được áp dụng trong lần khởi chạy.

Không coi PrintCommandLineFlags là bản thay thế đầy đủ cho PrintFlagsFinal. Muốn biết giá trị hiệu lực của một cờ cụ thể, hãy xem PrintFlagsFinal hoặc runtime flags của tiến trình đang chạy.

### 5.4. So sánh ba lệnh

| Lệnh | Câu hỏi trả lời |
|---|---|
| PrintFlagsInitial | Giá trị ban đầu mà JVM công bố là gì? |
| PrintFlagsFinal | Giá trị sau khi áp dụng cờ và ergonomics là gì? |
| PrintCommandLineFlags | Những cờ nào JVM báo cáo trong lần khởi chạy này? |

Các lệnh trên khởi chạy một JVM mới. Nếu muốn biết giá trị của service đã chạy, hãy dùng jcmd trên PID của service.

## 6. Đọc cờ hiệu lực của tiến trình bằng jcmd

Với HotSpot, jcmd là một trong những công cụ tốt nhất để kiểm tra runtime của tiến trình đang chạy.

### 6.1. Xem command line và flags

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.flags -all
~~~

VM.command_line hiển thị command line mà JVM nhận. VM.flags hiển thị các cờ đang áp dụng; tùy phiên bản, tùy chọn -all có thể yêu cầu in toàn bộ cờ và giá trị.

Hãy chú ý các cờ:

- UseSerialGC
- UseParallelGC
- UseG1GC
- UseZGC
- UseShenandoahGC
- InitialHeapSize
- MaxHeapSize
- MinHeapSize
- MaxGCPauseMillis
- GCTimeRatio
- ParallelGCThreads
- ConcGCThreads
- G1HeapRegionSize
- MaxRAMPercentage
- InitialRAMPercentage
- ActiveProcessorCount
- UseContainerSupport

Không phải mọi cờ đều có trên mọi JDK hoặc mọi collector. Một số cờ chỉ có ý nghĩa với collector cụ thể.

### 6.2. Xem thông tin VM

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.info
jcmd <pid> GC.heap_info
~~~

VM.info có thể cung cấp thông tin về JVM, heap, GC và môi trường. GC.heap_info cung cấp thông tin heap tại thời điểm truy vấn. Nội dung cụ thể phụ thuộc HotSpot version.

### 6.3. Xem các lệnh mà tiến trình hỗ trợ

~~~bash
jcmd <pid> help
~~~

Không nên giả định mọi phiên bản jcmd có cùng tập lệnh. Dùng help để kiểm tra trước khi gọi các lệnh đặc thù.

### 6.4. Hạn chế khi attach

Attach có thể thất bại nếu:

- Tiến trình chạy dưới user khác.
- JVM tắt attach mechanism.
- Tiến trình nằm trong container hoặc namespace mà công cụ không nhìn thấy.
- Công cụ jcmd không tương thích hoặc không cùng môi trường JDK.
- Chính sách bảo mật của hệ thống chặn attach.

Nếu attach không được, hãy thu thập GC initialization log ngay từ lần khởi chạy tiếp theo và kiểm tra cấu hình service/container. Không suy luận collector từ việc jcmd không kết nối được.

## 7. Xác nhận collector bằng GC initialization log

Flags cho biết cấu hình, còn GC initialization log cung cấp bằng chứng trực tiếp hơn về collector được JVM khởi tạo.

### 7.1. Unified logging trên JDK 9+

Khi khởi chạy HotSpot JDK 9 trở lên:

~~~bash
java -Xlog:gc+init=info,gc+heap=info -jar application.jar
~~~

Hoặc ghi log ra file:

~~~bash
java -Xlog:gc+init=info,gc+heap=info:file=gc-init.log:time,uptime,level,tags -jar application.jar
~~~

Trong log khởi tạo có thể thấy thông báo tương tự:

~~~text
[info][gc,init] Using G1
~~~

Hoặc tên collector tương ứng. Cú pháp và chi tiết output phụ thuộc JDK. Có thể dùng gc*=info để thu thập rộng hơn, nhưng log sẽ nhiều hơn.

### 7.2. Unified logging trên JDK 8

JDK 8 chưa dùng unified logging theo cú pháp -Xlog. Với HotSpot JDK 8, các tùy chọn thường gặp:

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar application.jar
~~~

Format GC log cũ khác với JDK 9+. Không áp dụng cú pháp -Xlog của JDK mới cho JDK 8.

### 7.3. Vì sao initialization log có giá trị?

Log khởi tạo thường ghi rõ collector được chọn, số worker, cấu hình heap và một số đặc điểm runtime. Đây là bằng chứng hữu ích khi:

- Cờ được truyền qua script hoặc môi trường triển khai.
- JVM tự chọn collector theo ergonomics.
- Cấu hình giữa staging và production khác nhau.
- Cần lưu bằng chứng trước khi thay đổi JDK hoặc container limit.

Nếu log không ghi tên collector ở mức đang bật, hãy kết hợp flags, VM.info và GarbageCollectorMXBean.

## 8. Xác nhận collector qua JMX

Java cung cấp GarbageCollectorMXBean thông qua ManagementFactory. Mỗi bean đại diện cho một collector hoặc một phần collector theo cách implementation công bố.

Ví dụ:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public class GcBeans {
    public static void main(String[] args) {
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("name = " + gc.getName());
            System.out.println("valid = " + gc.isValid());
            System.out.println("collections = " +
                    gc.getCollectionCount());
            System.out.println("collectionTimeMs = " +
                    gc.getCollectionTime());
            System.out.println("pools = " +
                    String.join(", ", gc.getMemoryPoolNames()));
            System.out.println();
        }
    }
}
~~~

Tên bean có thể gợi ý collector đang hoạt động. Ví dụ HotSpot có thể hiển thị các tên như:

- G1 Young Generation và G1 Old Generation.
- PS Scavenge và PS MarkSweep với Parallel GC.
- Copy và MarkSweepCompact trong một số cấu hình Serial GC.

Tên cụ thể là implementation detail và có thể thay đổi theo JDK. Không hardcode tên bean để quyết định logic ứng dụng nếu không có lớp abstraction riêng.

### 8.1. Collection count và collection time

GarbageCollectorMXBean cung cấp:

- getCollectionCount(): số lần collection được bean ghi nhận; có thể trả về -1 nếu không khả dụng.
- getCollectionTime(): thời gian collection tích lũy theo mili giây; có thể trả về -1 nếu không khả dụng.
- getMemoryPoolNames(): các memory pool liên quan theo implementation.

Các giá trị là số liệu tích lũy từ khi JVM khởi chạy hoặc từ thời điểm runtime bắt đầu theo dõi. Muốn tính tốc độ, hãy lấy hai snapshot và tính delta theo khoảng thời gian.

Collection time từ MXBean không thay thế pause distribution. Nó có thể tổng hợp thời gian theo định nghĩa của implementation, không nhất thiết cung cấp p95/p99 từng pause.

### 8.2. MemoryPoolMXBean

Có thể xem các memory pool mà JVM công bố:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

public class MemoryPools {
    public static void main(String[] args) {
        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {
            System.out.println("pool = " + pool.getName());
            System.out.println("type = " + pool.getType());
            System.out.println("usage = " + pool.getUsage());
            System.out.println("peak = " + pool.getPeakUsage());
        }
    }
}
~~~

Tên pool như Eden Space, Survivor Space, Old Gen hoặc G1 Eden Space phụ thuộc collector và JVM. Không giả định mọi collector đều có các pool giống nhau.

## 9. Dùng jstat để quan sát hoạt động GC

Trên HotSpot, jstat có thể hiển thị thống kê GC của một tiến trình:

~~~bash
jstat -gcutil <pid> 1000 10
~~~

Lệnh trên lấy mẫu khoảng mỗi 1.000 ms, 10 lần. Các cột có thể bao gồm mức sử dụng survivor, Eden, old generation, metadata và số lần/tổng thời gian GC. Tập cột phụ thuộc collector và JDK.

jstat hữu ích để quan sát xu hướng:

- Eden tăng dần rồi giảm sau young GC.
- Old generation tăng qua nhiều chu kỳ.
- Số lần young/full collection.
- Thời gian GC tích lũy.

Tuy nhiên, jstat không phải công cụ duy nhất để xác định collector. Dùng GC initialization log, flags và MXBean để xác nhận tên collector; dùng jstat làm dữ liệu vận hành bổ sung.

## 10. Giá trị heap thực tế và ergonomics

Collector chỉ là một phần của cấu hình. Các giá trị heap và số worker cũng được JVM tự chọn dựa trên tài nguyên và chính sách.

### 10.1. InitialHeapSize và MaxHeapSize

Hai cờ thường cần kiểm tra:

- InitialHeapSize: dung lượng heap ban đầu mà JVM chọn.
- MaxHeapSize: giới hạn heap tối đa mà JVM áp dụng.

Các giá trị này có thể được tính từ RAM khả dụng, giới hạn container, phiên bản JVM và các cờ như Xms, Xmx hoặc MaxRAMPercentage.

Nếu command line không có Xmx, không có nghĩa heap max là một giá trị cố định giống nhau trên mọi máy. JVM có thể dùng tỷ lệ RAM hoặc quy tắc ergonomics để chọn.

### 10.2. MaxRAMPercentage và InitialRAMPercentage

Trên HotSpot hiện đại, các cờ như:

- MaxRAMPercentage
- InitialRAMPercentage
- MinRAMPercentage

có thể ảnh hưởng cách JVM tính kích thước heap dựa trên RAM mà runtime nhìn thấy. Giá trị và ý nghĩa chính xác phụ thuộc phiên bản.

Nếu triển khai trong container, JVM có thể dùng memory limit thay vì RAM vật lý của host khi tính heap, nếu phiên bản và cấu hình hỗ trợ container awareness.

### 10.3. CPU count và số GC worker

Các giá trị như ParallelGCThreads hoặc ConcGCThreads có thể được chọn dựa trên số CPU mà JVM nhận diện. Trong container, số CPU khả dụng có thể bị giới hạn bởi CPU quota hoặc ActiveProcessorCount.

Nếu JVM nhìn thấy nhiều CPU hơn thực tế container được cấp, số worker có thể không phù hợp và gây CPU throttling. Hãy kiểm tra cả:

- Runtime.availableProcessors().
- ActiveProcessorCount nếu được cấu hình.
- CPU quota/limit của container.
- Số GC worker trong initialization log hoặc flags.

### 10.4. Container awareness

HotSpot hiện đại có hỗ trợ nhận diện tài nguyên container trên những nền tảng và phiên bản phù hợp. Cờ UseContainerSupport và các giá trị RAM/CPU có thể ảnh hưởng ergonomics.

Không mặc định mọi JDK 8 build đều có cùng mức hỗ trợ container. Tính năng này đã được bổ sung và backport khác nhau theo bản phát hành. Kiểm tra đúng vendor, update level và cờ thực tế.

## 11. Cấu hình triển khai có thể override mặc định

Ngay cả khi JVM có default rõ ràng, cấu hình thực tế có thể được thay đổi bởi nhiều lớp:

1. Script start service hoặc systemd/Windows service wrapper.
2. Dockerfile, container entrypoint hoặc Kubernetes manifest.
3. Biến môi trường như JAVA_TOOL_OPTIONS hoặc JDK_JAVA_OPTIONS.
4. Cờ được truyền trực tiếp vào java command.
5. Cấu hình runtime hoặc management interface có thể thay đổi một số cờ manageable.

Các biến môi trường này có thể chèn cờ vào mọi tiến trình Java con. Hãy kiểm tra cấu hình triển khai có kiểm soát và tránh in toàn bộ environment nếu nó chứa secret.

### 11.1. Kiểm tra command line thực tế

Với HotSpot:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

Đối chiếu với script hoặc cấu hình deployment. Nếu command line không hiển thị một số tùy chọn được inject từ môi trường, hãy kiểm tra startup output của JVM và cấu hình service/container.

### 11.2. Phân biệt cờ chọn collector với cờ tuning

Ví dụ:

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| Chọn collector | UseG1GC, UseParallelGC, UseSerialGC, UseZGC | Chọn implementation GC |
| Heap sizing | Xms, Xmx, MaxRAMPercentage | Điều chỉnh dung lượng heap |
| Pause/throughput goal | MaxGCPauseMillis, GCTimeRatio | Hướng dẫn chính sách collector có hỗ trợ |
| Worker count | ParallelGCThreads, ConcGCThreads | Điều chỉnh số worker |
| Logging | Xlog:gc* | Quan sát hoạt động GC |

Một cờ tuning không nhất thiết thay đổi collector. Ví dụ MaxGCPauseMillis không tự chuyển Parallel GC thành G1.

## 12. Quy trình kiểm tra collector của một service

Quy trình thực tế nên bắt đầu từ PID và kết thúc bằng bằng chứng có thể lưu lại.

### Bước 1: Xác định đúng PID

~~~bash
jcmd -l
~~~

Xác nhận PID thuộc service cần kiểm tra bằng command line hoặc thông tin triển khai.

### Bước 2: Xác định JVM

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.info
~~~

Ghi vendor, VM name, version, kiến trúc và thông tin heap.

### Bước 3: Đọc command line và flags

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

Ghi cờ chọn collector, heap sizing, số worker và các giá trị ergonomic quan trọng.

### Bước 4: Xác nhận collector khởi tạo

Đọc GC initialization log. Nếu chưa có log, bật unified logging trong lần khởi chạy kế tiếp:

~~~bash
-Xlog:gc+init=info,gc+heap=info
~~~

Với JDK 8, dùng các tùy chọn GC logging cũ tương ứng.

### Bước 5: Đối chiếu JMX

Đọc GarbageCollectorMXBean và MemoryPoolMXBean để xác nhận tên collector/memory pool và lấy số liệu collection count/time.

### Bước 6: Quan sát xu hướng

Dùng jstat hoặc GC log để kiểm tra collector có hoạt động như kỳ vọng không: tần suất young/full GC, occupancy, pause và thời gian tích lũy.

### Bước 7: Lưu điều kiện đo

Ghi JDK, JVM, collector, command line, flags, container limit, CPU quota và thời điểm lấy mẫu. Nếu thiếu những thông tin này, kết quả khó tái hiện.

## 13. Ví dụ báo cáo cấu hình thực tế

Một báo cáo ngắn có thể có dạng:

~~~text
Process: service-api, PID <pid>
JVM: OpenJDK HotSpot, version <exact version>
Architecture: <architecture>
Collector: G1
Evidence: GC initialization log + GarbageCollectorMXBean
Selection: ergonomic/default (verified from effective flags)
InitialHeapSize: <value>
MaxHeapSize: <value>
MaxGCPauseMillis: <value>
ParallelGCThreads: <value>
Container memory limit: <value>
Container CPU limit: <value>
Command line: <relevant JVM options>
Timestamp: <time of capture>
~~~

Không điền giá trị suy đoán. Hãy dùng output thực tế của tiến trình.

## 14. Những tình huống dễ dẫn đến kết luận sai

### 14.1. Chạy java -version từ terminal rồi kết luận cho service

Terminal có thể dùng JDK khác với service. Luôn xác minh PID và runtime thực tế.

### 14.2. Chỉ đọc một cờ UseG1GC

Một cờ đơn lẻ không đủ để chứng minh collector đang hoạt động. Có thể có cờ khác, khác biệt implementation hoặc cờ không được hỗ trợ. Đối chiếu GC initialization log và MXBean.

### 14.3. Dùng PrintFlagsInitial để báo cáo cấu hình production

PrintFlagsInitial cho giá trị ban đầu. JVM có thể thay đổi heap và worker qua ergonomics. Dùng PrintFlagsFinal hoặc jcmd trên PID để biết giá trị hiệu lực.

### 14.4. Giả định default không thay đổi sau khi nâng JDK

Nâng JDK có thể đổi default collector, heap sizing hoặc số worker. Sau nâng cấp, thu thập lại flags và GC initialization log.

### 14.5. Bỏ qua container limits

JVM có thể nhìn thấy tài nguyên khác với tài nguyên vật lý của host. Heap và worker count có thể được tính theo cgroup hoặc cờ override. Kiểm tra memory limit, CPU quota và container support.

### 14.6. Nhầm tên MemoryPool với tên collector

Memory pool như Eden Space hoặc G1 Old Gen cho biết vùng nhớ, còn GarbageCollectorMXBean mô tả collector. Tên pool có thể thay đổi và không phải bằng chứng độc lập đủ mạnh.

## 15. Checklist khi xác minh collector và defaults

- Đã xác định đúng PID của service.
- Đã ghi JVM vendor, VM name, version và kiến trúc.
- Đã đọc command line của tiến trình.
- Đã kiểm tra flags hiệu lực, không chỉ initial defaults.
- Đã xác nhận collector qua GC initialization log hoặc bằng chứng runtime tương đương.
- Đã đối chiếu GarbageCollectorMXBean.
- Đã ghi InitialHeapSize, MaxHeapSize và các cờ sizing quan trọng.
- Đã kiểm tra container memory limit, CPU quota và container awareness.
- Đã phân biệt cờ mặc định, ergonomic và command line.
- Đã ghi thời điểm và môi trường lấy số liệu.
- Đã xác nhận các lệnh dùng đúng JDK/vendor và phiên bản.

## 16. Những nhầm lẫn thường gặp

1. **“Java có một GC mặc định cho mọi môi trường.”** Không đúng. Default phụ thuộc JVM, phiên bản, nền tảng và ergonomics.
2. **“JDK 8 và JDK 21 luôn dùng cùng collector nếu không truyền cờ.”** Không đúng. HotSpot đã thay đổi lựa chọn mặc định phổ biến qua các phiên bản.
3. **“java -version trong terminal cho biết JVM của service.”** Không nhất thiết. Service có thể dùng executable hoặc container image khác.
4. **“PrintFlagsInitial cho biết mọi giá trị production đang dùng.”** Không đúng. Đây là giá trị ban đầu, trước khi xét đầy đủ cấu hình và ergonomics.
5. **“PrintFlagsFinal luôn phản ánh tiến trình đang chạy.”** Không đúng nếu lệnh được chạy trên một JVM mới. Muốn xem tiến trình hiện hữu, dùng jcmd đúng PID.
6. **“Một cờ UseG1GC đủ xác nhận G1 đang hoạt động.”** Không nên kết luận từ một cờ đơn lẻ; đối chiếu initialization log và MXBean.
7. **“Mọi JVM đều hỗ trợ jcmd và các cờ HotSpot.”** Không đúng. Công cụ và cờ phụ thuộc implementation.
8. **“Xmx mặc định là một hằng số cố định.”** Không đúng. Heap ergonomics có thể dựa trên RAM và container limit.
9. **“Số GC worker luôn bằng số lõi CPU của host.”** Không đúng. JVM có thể nhìn CPU khả dụng trong container hoặc áp dụng ActiveProcessorCount và chính sách riêng.
10. **“Tên MemoryPoolMXBean chính là tên collector.”** Không đúng. Memory pool và GC bean là hai loại thông tin khác nhau.
11. **“Collector mặc định tốt nhất cho mọi workload.”** Không đúng. Default là lựa chọn tổng quát của runtime, không thay thế benchmark và SLA của ứng dụng.

## Kết luận

Muốn biết collector nào đang chạy và các giá trị mặc định thực tế, hãy xác định đúng JVM và PID trước. Sau đó phân biệt initial defaults với giá trị hiệu lực sau ergonomics và cấu hình khởi chạy. Trên HotSpot, PrintFlagsInitial, PrintFlagsFinal, jcmd VM.flags, GC initialization log và GarbageCollectorMXBean cung cấp các góc nhìn bổ sung. jstat giúp quan sát xu hướng, còn GC log cho biết collector thực sự khởi tạo và các lần collection diễn ra.

Collector mặc định có thể thay đổi theo JDK, vendor, kiến trúc và tài nguyên container. Không kết luận từ phiên bản Java hoặc một cờ đơn lẻ. Hãy lưu command line, runtime flags, heap sizing, CPU/memory limits và bằng chứng collector trong cùng một báo cáo. Khi đó, cấu hình GC có thể được giải thích và tái hiện chính xác trên môi trường đang vận hành.
