# JMX, JConsole và giám sát từ công cụ bên ngoài

JVM cung cấp nhiều số liệu và thao tác quản trị thông qua Java Management Extensions (JMX). Các công cụ như JConsole có thể kết nối tới JVM để xem heap, garbage collection, thread, class loading và các MBean do ứng dụng đăng ký. Hệ thống monitoring bên ngoài có thể thu thập cùng dữ liệu đó, chuyển thành metric, lưu time series và đặt cảnh báo.

JMX hữu ích khi cần trả lời câu hỏi “JVM đang ở trạng thái nào?” trong lúc ứng dụng chạy. Tuy nhiên, JMX chỉ là giao diện quản trị/quan sát. Nó không tự định nghĩa dashboard phù hợp, không bảo đảm mọi số liệu đều có cùng semantics giữa các JDK, và không thay thế tracing, log, JFR hay OS metrics. Một kết quả JMX cần được hiểu theo nguồn, đơn vị, thời điểm lấy mẫu và phạm vi của MBean.

Bài học thuộc chương **Công cụ chẩn đoán** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Giải thích kiến trúc JMX, MBean server, MBean và MXBean.
- Nhận diện các platform MXBeans quan trọng cho chẩn đoán JVM.
- Kết nối process local bằng JConsole và đọc các tab chính.
- Cấu hình và kiểm tra remote JMX qua RMI.
- Bảo vệ JMX endpoint bằng authentication, TLS và network controls.
- Dùng JMX Exporter, Jolokia hoặc collector ngoài để đưa metric vào monitoring.
- Chọn metric heap, memory pool, GC, thread, class loading và direct buffer phù hợp.
- Thiết kế polling interval, label và alert tránh overhead/cardinality không cần thiết.
- Điều tra lỗi kết nối, metric bất thường và khác biệt giữa heap với RSS.
- Kết hợp JMX với JFR, GC log, thread dump, heap dump và OS metrics.

## 1. JMX là gì?

Java Management Extensions là bộ API và cơ chế quản trị cho phép quan sát, cấu hình hoặc gọi thao tác trên resource đang chạy. Resource được biểu diễn qua các management bean, thường gọi là MBean.

Một JVM có thể công bố MBean cho:

- Runtime information.
- Memory và memory pools.
- Garbage collectors.
- Thread management.
- Class loading.
- JIT compilation.
- Operating system/process information.
- Buffer pools.
- Các thành phần do ứng dụng hoặc thư viện tự đăng ký.

JMX có hai nhóm sử dụng chính:

1. **Monitoring:** đọc attributes như heap used, thread count, GC collection time.
2. **Management:** gọi operations hoặc thay đổi attributes nếu MBean cho phép.

Không phải mọi MBean đều chỉ đọc. Một số operation có thể thay đổi hành vi process, kích hoạt dump, thay đổi cấu hình hoặc gây tải. Quyền truy cập JMX vì vậy phải được kiểm soát như quyền quản trị.

### JMX không phải metrics backend

JMX định nghĩa cách truy cập dữ liệu quản trị trong process. Nó không tự đảm nhiệm lưu trữ lịch sử, truy vấn time series, dashboard, alert routing hoặc retention. Công cụ bên ngoài thường đọc JMX rồi chuyển dữ liệu vào hệ thống observability.

## 2. Kiến trúc JMX

Một mô hình đơn giản:

~~~text
Java application / JVM
        |
        v
  MBean objects
        |
        v
  MBeanServer
        |
        +---- Local connector / Attach
        |
        +---- Remote JMX connector (RMI)
        |
        +---- In-process client
                    |
                    v
             JConsole / JMX client
                    |
                    v
          Monitoring / operator tools
~~~

### MBean

MBean là object quản lý được đăng ký vào MBeanServer. Nó cung cấp attributes, operations và có thể phát notifications.

### MBeanServer

MBeanServer là registry và điểm truy cập tới MBean. Một JVM có thể có platform MBeanServer và các MBeanServer khác do ứng dụng tạo.

### JMX connector

Connector cung cấp giao thức để client truy cập MBeanServer. Remote JMX thường dùng RMI connector. Local tools có thể attach tới process theo cơ chế của JDK mà không cần mở remote port.

### Client

JConsole và các JMX client gửi yêu cầu đọc attribute hoặc gọi operation. Monitoring exporter cũng là client hoặc chạy trong process để chuyển dữ liệu ra endpoint khác.

## 3. MBean và MXBean

MBean có thể được xây dựng theo convention hoặc interface cụ thể. MXBean là kiểu MBean được thiết kế để ánh xạ kiểu dữ liệu Java sang các kiểu mở, dễ truyền qua JMX và ít phụ thuộc class cụ thể của ứng dụng.

### Attributes

Attribute là giá trị có thể đọc hoặc ghi tùy thiết kế. Ví dụ:

- HeapMemoryUsage.
- ThreadCount.
- LoadedClassCount.
- CollectionCount.
- CollectionTime.

### Operations

Operation là hành động có thể gọi. Ví dụ, một số MBean có operation dump hoặc GC. Không nên gọi operation chỉ vì thấy nó trong giao diện; hãy hiểu tác động và quyền hạn trước.

### Notifications

MBean có thể phát notification khi một sự kiện xảy ra. Client có thể đăng ký nhận notification thay vì polling liên tục. Ví dụ, memory threshold notification có thể báo khi pool vượt ngưỡng đã cấu hình, nếu implementation hỗ trợ.

### ObjectName

Mỗi MBean được nhận diện bằng ObjectName, thường gồm domain và key properties. Ví dụ:

~~~text
java.lang:type=Memory
java.lang:type=GarbageCollector,name=G1 Young Generation
java.lang:type=Threading
java.nio:type=BufferPool,name=direct
~~~

Tên và thuộc tính cụ thể có thể khác theo JDK, collector và implementation. Dùng MBean browser để khám phá trên runtime thật.

## 4. Platform MXBeans quan trọng

JVM cung cấp platform MXBeans để đọc các khía cạnh chuẩn của runtime.

| MXBean | Thông tin chính | Dùng để điều tra |
|---|---|---|
| MemoryMXBean | Heap/non-heap usage | Heap pressure và memory threshold |
| MemoryPoolMXBean | Usage theo từng pool | Eden/survivor/old/metaspace/code cache tùy collector/JDK |
| GarbageCollectorMXBean | Collection count/time | GC frequency và cumulative time |
| ThreadMXBean | Thread count, peak, CPU/time và deadlock detection tùy hỗ trợ | Thread growth, contention, deadlock |
| ClassLoadingMXBean | Loaded/unloaded/total loaded classes | Class loading và classloader behavior |
| RuntimeMXBean | Uptime, input arguments, system properties/runtime identity | Xác nhận process và cấu hình |
| CompilationMXBean | Compilation time nếu compiler cung cấp | JIT compilation activity |
| OperatingSystemMXBean | OS/process CPU và system info tùy JDK | CPU utilization và container/process context |
| BufferPoolMXBean | Direct/mapped buffer count, memory used, capacity | Off-heap buffer growth |

### Không giả định mọi field luôn có giá trị

Một số metric có thể trả về giá trị không xác định, không hỗ trợ hoặc phụ thuộc vendor/JDK. Ví dụ CPU time của thread có thể cần bật trước; process CPU load có thể là API mở rộng; collector pool names có thể đổi giữa phiên bản.

## 5. MemoryMXBean và MemoryPoolMXBean

MemoryMXBean cung cấp heap và non-heap memory usage ở mức tổng quát.

MemoryUsage thường có các trường:

- init: mức ban đầu nếu xác định được.
- used: dung lượng đang sử dụng theo định nghĩa pool.
- committed: dung lượng JVM đã commit để sử dụng.
- max: giới hạn tối đa nếu xác định được; có thể không xác định.

### Heap và non-heap

Heap chứa object. Non-heap bao gồm các vùng như class metadata và code cache theo cách JVM công bố. Không coi non-heap là toàn bộ native memory của process.

### Memory pools

MemoryPoolMXBean cho phép xem từng pool. Pool names và số lượng phụ thuộc collector. G1 có các pool riêng cho Eden, Survivor và Old Gen; collector khác có cách biểu diễn khác.

### Thresholds

Một số pool hỗ trợ usage threshold hoặc collection usage threshold. Có thể đặt threshold và đăng ký notification nếu pool hỗ trợ. Threshold không thay thế alerting dựa trên xu hướng, GC behavior và headroom.

### Ví dụ đọc usage

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public class MemorySnapshot {
    public static void main(String[] args) {
        MemoryUsage heap =
            ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        System.out.println("used=" + heap.getUsed());
        System.out.println("committed=" + heap.getCommitted());
        System.out.println("max=" + heap.getMax());
    }
}
~~~

Đây là snapshot tại một thời điểm. Không dùng một lần đọc để kết luận leak; hãy thu thập time series và đối chiếu với GC.

## 6. GarbageCollectorMXBean và diễn giải GC metrics

GarbageCollectorMXBean thường cung cấp collection count và collection time tích lũy kể từ khi collector được tạo.

### Collection count

Là số lần collection được ghi nhận bởi bean. Một số collector có nhiều bean hoặc phase; không cộng các giá trị mà chưa hiểu semantics.

### Collection time

Thường là thời gian tích lũy được collector báo cáo theo millisecond. Đây không nhất thiết là tổng stop-the-world pause hoặc CPU time. Concurrent collector có thể thực hiện công việc đồng thời; định nghĩa cụ thể tùy implementation.

### Tính delta và rate

Nếu đọc hai snapshot cách nhau một khoảng:

- GC count rate = delta count / elapsed time.
- GC time rate = delta collection time / elapsed time.

Nếu muốn tỷ lệ thời gian, cần hiểu đơn vị và semantics của collector. Không gọi collection time ratio là pause percentage nếu metric không biểu diễn pause.

### Kết hợp GC log

JMX cho dashboard nhanh; GC log cho sự kiện chi tiết, cause, before/after occupancy, pause và phase. Khi điều tra p99 spike, cần đối chiếu timestamp của request với GC/safepoint evidence.

## 7. ThreadMXBean và thread monitoring

ThreadMXBean cung cấp số thread hiện tại, peak thread count, total started thread count và một số khả năng lấy thread CPU time hoặc phát hiện deadlock.

### Các metric hữu ích

- ThreadCount.
- PeakThreadCount.
- TotalStartedThreadCount.
- DaemonThreadCount.
- CurrentThreadCpuTime nếu hỗ trợ và đã bật.
- Thread contention monitoring nếu hỗ trợ.
- Deadlocked thread IDs.

### Thread count tăng liên tục

Có thể do thread leak, executor tạo thread không giới hạn, request tạo thread mới hoặc dependency client tạo worker. So sánh ThreadMXBean với thread dump và OS thread count.

### Thread count ổn định không có nghĩa thread khỏe

Một pool có số thread ổn định vẫn có thể bị block, deadlock hoặc queue tăng. Cần thread dump nhiều thời điểm, executor metrics và JFR thread/lock events.

### Thread CPU time

CPU time của thread không phải wall-clock time. Một thread chờ database có wall time cao nhưng CPU time thấp. Khi đo, xác minh runtime hỗ trợ và quyền bật thread CPU timing.

## 8. ClassLoadingMXBean và CompilationMXBean

ClassLoadingMXBean cung cấp số class đang loaded, tổng số class đã load và số class đã unload.

### Class loading tăng liên tục

Có thể bình thường khi ứng dụng lazy-load hoặc tạo proxy/generated classes. Nếu loaded class count tăng không dừng sau khi workload ổn định, kiểm tra classloader lifecycle, dynamic generation và redeploy behavior.

### Class unload

Class chỉ có thể unload khi classloader định nghĩa nó đủ điều kiện được thu hồi. Một classloader còn reachable có thể giữ toàn bộ class metadata. JMX trend giúp phát hiện, nhưng heap dump/classloader analysis có thể cần thiết để tìm nguyên nhân.

### CompilationMXBean

Có thể cung cấp total compilation time nếu compiler hỗ trợ. Đây là metric tích lũy và không phải số liệu đầy đủ về JIT queue hoặc từng method. Dùng JFR/compiler logging khi cần phân tích sâu.

## 9. BufferPoolMXBean và direct memory

BufferPoolMXBean cung cấp thông tin về buffer pools như direct và mapped nếu runtime công bố.

Các trường thường gặp:

- Count: số buffer.
- MemoryUsed: bộ nhớ được pool sử dụng theo implementation.
- TotalCapacity: tổng capacity của buffer.

### Vì sao cần theo dõi?

DirectByteBuffer có wrapper object trên heap nhưng backing memory nằm ngoài heap. Heap used có thể ổn định trong khi direct memory tăng. BufferPoolMXBean là nguồn quan trọng để đối chiếu.

### Giới hạn diễn giải

MemoryUsed và TotalCapacity không nhất thiết bằng RSS hoặc toàn bộ native memory. Một số native allocation không thuộc buffer pool. Kết hợp NMT, OS mappings và cgroup memory khi cần.

### Ví dụ

Nếu count tăng liên tục cùng memoryUsed và request rate, có thể buffer được cấp phát nhiều hơn hoặc không được recycle/release đúng lifecycle. Kiểm tra code ownership, pooling, cleanup và backpressure.

## 10. JConsole là gì?

JConsole là công cụ GUI đi kèm JDK để kết nối tới JVM và hiển thị thông tin quản trị qua JMX.

JConsole thường có thể:

- Kết nối tới process Java local.
- Kết nối tới remote JMX endpoint.
- Hiển thị overview về heap, threads, classes và CPU.
- Xem biểu đồ memory/threads/classes.
- Duyệt MBean attributes, operations và notifications.
- Thực hiện một số thao tác quản trị nếu MBean cho phép.

JConsole phù hợp cho kiểm tra tương tác, debug nhanh và khám phá MBean. Với monitoring dài hạn hoặc nhiều instance, cần hệ thống thu thập metric tập trung.

## 11. Kết nối process local bằng JConsole

Khởi chạy JConsole từ JDK:

~~~bash
jconsole
~~~

Hoặc truyền PID:

~~~bash
jconsole <pid>
~~~

JConsole có thể liệt kê các Java process local mà user hiện tại có quyền attach. Chọn process để kết nối.

### Điều kiện thường gặp

- JConsole và process chạy trên cùng host.
- User có quyền truy cập process tương ứng.
- Attach mechanism không bị disable.
- JDK/runtime tương thích và tooling có thể attach.
- Container namespace/permissions cho phép nhìn thấy process.

### Khi process nằm trong container

PID trong container có thể khác PID trên host. JConsole chạy ngoài container có thể không nhìn thấy process nếu namespace hoặc attach restrictions ngăn truy cập. Có thể chạy JConsole trong cùng environment hoặc dùng remote JMX được cấu hình an toàn.

### Attach không hoạt động

Một số deployment tắt attach mechanism bằng JVM option hoặc chạy với quyền/namespace giới hạn. Không nên bật attach tùy tiện trong production nếu policy bảo mật không cho phép.

## 12. Các tab chính trong JConsole

### Overview

Hiển thị tóm tắt heap, threads, classes và CPU theo thời gian. Dùng để nhận diện xu hướng bất thường ban đầu.

### Memory

Hiển thị heap/non-heap và memory pool. Có thể yêu cầu GC hoặc thực hiện thao tác liên quan nếu runtime cho phép. Không bấm nút GC liên tục để “làm sạch” production; forced GC có thể làm gián đoạn service và không chứng minh leak đã được sửa.

### Threads

Hiển thị thread count và danh sách thread. Có thể xem stack trace và phát hiện deadlock tùy runtime. Với incident phức tạp, lưu nhiều thread dump để so sánh trạng thái theo thời gian.

### Classes

Hiển thị số class loaded/unloaded. Theo dõi class count sau deploy, warm-up và trong soak test.

### VM Summary

Hiển thị runtime identity, uptime, JVM arguments, class path, library path và thông tin môi trường tùy JDK.

### MBeans

Cho phép duyệt MBean domains, attributes, operations và notifications. Đây là nơi hữu ích để khám phá metric mà Overview không hiển thị.

## 13. Đọc MBeans trong JConsole

Mở tab MBeans và chọn domain, sau đó chọn MBean/ObjectName.

Ví dụ:

~~~text
java.lang
  Memory
  MemoryPool
  GarbageCollector
  Threading
  ClassLoading
  Runtime
  OperatingSystem

java.nio
  BufferPool
~~~

### Attributes

Đọc attribute để xem giá trị hiện tại. Một số attribute là composite data, ví dụ MemoryUsage có used, committed, max và init.

### Operations

Operation có thể thực hiện hành động. Trước khi gọi, đọc mô tả và hiểu tác động. Ví dụ, operation GC có thể yêu cầu collection; diagnostic operations có thể tạo artifact lớn.

### Notifications

Một số MBean có thể phát notification. JConsole có thể hiển thị notification nếu client đăng ký và MBean hỗ trợ.

### Không chỉnh attribute chỉ để thử

Một số attribute writable có thể thay đổi threshold hoặc cấu hình runtime. Ghi lại giá trị ban đầu và quy trình rollback nếu thay đổi được cho phép.

## 14. Remote JMX và RMI

Remote JMX cho phép client trên máy khác truy cập MBeanServer. HotSpot thường sử dụng JMX Remote connector qua RMI.

Một kết nối RMI có thể liên quan đến registry port và RMI server port. Nếu chỉ mở một port mà RMI stub quảng bá một port khác, client có thể kết nối registry thành công nhưng thất bại khi gọi tiếp.

### Các thành phần cần biết

- JMX connector port.
- RMI server port.
- Hostname/IP mà server quảng bá cho client.
- Authentication.
- TLS/SSL.
- Firewall/network policy.
- JMX access/password files nếu dùng file-based authentication.

### Remote JMX không nên mở công khai

JMX có thể cho phép đọc thông tin nhạy cảm hoặc gọi operation ảnh hưởng process. Chỉ mở trong mạng quản trị tin cậy, giới hạn nguồn truy cập và bật authentication/TLS theo policy.

## 15. Ví dụ cấu hình remote JMX

Ví dụ JVM arguments trên Linux:

~~~bash
-Dcom.sun.management.jmxremote
-Dcom.sun.management.jmxremote.port=9010
-Dcom.sun.management.jmxremote.rmi.port=9011
-Djava.rmi.server.hostname=10.20.30.40
-Dcom.sun.management.jmxremote.authenticate=true
-Dcom.sun.management.jmxremote.ssl=true
-Dcom.sun.management.jmxremote.password.file=/etc/java/jmxremote.password
-Dcom.sun.management.jmxremote.access.file=/etc/java/jmxremote.access
~~~

Đây là ví dụ minh họa. Kiểm tra option, file format, permission và behavior theo JDK/vendor/version đang dùng.

### Kết nối bằng JConsole

Từ máy quản trị, có thể chọn remote process trong giao diện JConsole hoặc chạy:

~~~bash
jconsole 10.20.30.40:9010
~~~

Một JMX client khác có thể dùng service URL dạng:

~~~text
service:jmx:rmi:///jndi/rmi://10.20.30.40:9010/jmxrmi
~~~

Port 9010 trong ví dụ là registry/connector endpoint; RMI stub sau đó phải quảng bá server port 9011 và hostname mà client truy cập được. Khi dùng authentication, client cần credential phù hợp với access policy.

### Ví dụ access và password file

Với cấu hình file-based authentication, access file có thể phân quyền như sau:

~~~text
monitorRole readonly
operatorRole readwrite
~~~

Password file chứa username và password tương ứng, ví dụ về cấu trúc:

~~~text
monitorRole <strong-secret>
operatorRole <another-secret>
~~~

Đây chỉ là định dạng minh họa; dùng secret được quản lý an toàn và đặt file permission theo yêu cầu của JDK. Không dùng các chuỗi ví dụ này làm credential thật.

### Port và firewall

Mở đúng các port cần thiết giữa monitoring host và JVM host. Với ví dụ trên, registry và RMI server dùng hai port riêng. Firewall cần cho phép client quản trị tới đúng host/port.

### java.rmi.server.hostname

Giá trị này ảnh hưởng địa chỉ host được quảng bá trong RMI stub. Nếu đặt sai hostname, registry có thể reachable nhưng client không kết nối được RMI server. Địa chỉ cần reachable từ phía client.

### Không dùng cấu hình không xác thực

Không tắt authentication/TLS chỉ để làm kết nối “dễ hơn” trong môi trường production. Nếu cần thử trong môi trường cô lập, giới hạn network interface/firewall và không để endpoint truy cập từ mạng không tin cậy.

## 16. Authentication, access file và TLS

Remote JMX cần được bảo vệ như một control plane.

### Authentication

JMX remote có thể dùng password file/access file. Password file chứa credential nên phải có permission chặt chẽ theo yêu cầu của JDK. Không commit password hoặc certificate private key vào source control.

### Access control

Access file phân biệt quyền read-only và read-write theo user. Monitoring account nên chỉ có quyền đọc nếu không cần thực hiện thao tác quản trị.

### TLS

TLS bảo vệ dữ liệu và xác thực peer theo cấu hình. Cần quản lý truststore/keystore, certificate lifecycle, hostname verification và rotation.

### Network controls

- Chỉ bind hoặc quảng bá địa chỉ quản trị cần thiết.
- Giới hạn firewall/security group theo source IP.
- Không publish JMX port ra Internet.
- Dùng VPN, bastion hoặc private management network nếu phù hợp.
- Theo dõi connection attempts và thay đổi quyền.
- Tách monitoring identity khỏi admin identity.

### Credential hygiene

Dùng secret manager hoặc cơ chế triển khai an toàn. Không truyền password dưới dạng command line dễ bị lộ qua process listing/log. Bảo vệ file và quyền truy cập endpoint.

## 17. Đưa metric JMX vào hệ thống monitoring

JConsole phù hợp với thao tác trực tiếp trên một JVM. Khi cần theo dõi nhiều instance, lưu lịch sử và cảnh báo, cần một pipeline thu thập metric.

Các mô hình thường gặp:

1. Monitoring server kết nối remote JMX tới từng JVM.
2. Agent chạy trong process, đọc MBean và xuất HTTP metrics endpoint.
3. Jolokia cung cấp HTTP/JSON bridge để client ngoài truy vấn JMX.
4. Collector hoặc agent của nền tảng observability đọc JMX rồi chuyển thành metric chung.

Chọn mô hình dựa trên network policy, khả năng vận hành, overhead, bảo mật và hệ thống monitoring đang dùng.

### Remote polling

Monitoring server dùng JMX client để kết nối tới remote connector. Cách này cần mở đường mạng tới JMX/RMI ports và quản lý credential/certificate. Nhiều JVM đồng nghĩa nhiều connection và cấu hình endpoint cần được quản lý.

### In-process exporter

Exporter chạy trong JVM, đọc MBean nội bộ và mở HTTP endpoint để Prometheus hoặc collector scrape. Mô hình này thường tránh phải mở remote JMX cho monitoring, nhưng endpoint metrics vẫn cần được bảo vệ bằng network policy và cấu hình phù hợp.

### HTTP bridge

Jolokia cung cấp giao diện HTTP/JSON cho JMX. Nó thuận tiện khi công cụ không hỗ trợ JMX client trực tiếp, nhưng bổ sung một endpoint quản trị mới và cần authentication, TLS, access policy và network restrictions.

## 18. JMX Exporter và Prometheus

Prometheus JMX Exporter có thể chạy như Java agent hoặc standalone collector. Agent mode đọc MBean trong cùng process và cung cấp HTTP endpoint metrics.

Ví dụ JVM argument:

~~~bash
-javaagent:/opt/agents/jmx_prometheus_javaagent.jar=9404:/etc/jmx-exporter.yml
~~~

Trong ví dụ, exporter mở endpoint HTTP trên port 9404 và dùng file cấu hình để ánh xạ MBean thành metric. Phiên bản exporter và cú pháp config cần được cố định, kiểm tra theo tài liệu đúng version đang triển khai.

### Ví dụ cấu hình rule tối giản

~~~yaml
lowercaseOutputName: true
lowercaseOutputLabelNames: true
rules:
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>(used|committed|max)'
    name: jvm_memory_heap_$1_bytes
    type: GAUGE
~~~

Đây là ví dụ minh họa cho cách ánh xạ attribute. MBean ObjectName và rule matching thực tế cần được kiểm tra trên JVM đích; không sao chép rule mà chưa xác minh metric output.

### Kiểm tra endpoint

~~~bash
curl http://127.0.0.1:9404/metrics
~~~

Khi chạy production, endpoint không nên mở công khai. Giới hạn bind/interface hoặc network access theo khả năng exporter và platform, dùng private network/firewall, reverse proxy có TLS/auth nếu cần, và tránh đưa endpoint ra Internet.

### Scrape interval

Chọn interval theo nhu cầu quan sát và chi phí. Poll quá dày có thể tăng overhead, tạo nhiều sample và gây tải cho MBean hoặc exporter. Poll quá thưa có thể bỏ lỡ spike ngắn. Đánh giá bằng thử nghiệm và yêu cầu alert.

## 19. Jolokia và các JMX client bên ngoài

Jolokia cung cấp HTTP/JSON access tới JMX. Client có thể truy vấn MBean attributes hoặc gọi operation thông qua endpoint được cấu hình.

### Khi phù hợp

- Hệ thống monitoring chỉ hỗ trợ HTTP.
- Cần bridge giữa JMX và API-based collector.
- Cần truy vấn MBean từ công cụ automation.
- Muốn chuẩn hóa cách truy cập JMX qua HTTP gateway.

### Điều cần bảo vệ

Jolokia vẫn là giao diện JMX. Nếu policy cho phép gọi operation hoặc ghi attribute, endpoint có thể tác động trực tiếp tới JVM. Giới hạn operation, MBean patterns, user, network và TLS theo đúng nhu cầu.

### So sánh nhanh

| Cách truy cập | Ưu điểm | Điểm cần cân nhắc |
|---|---|---|
| JConsole local | Dễ kiểm tra, không cần mở remote port | Phụ thuộc host/attach permission |
| Remote JMX | Truy cập MBean đầy đủ từ xa | RMI, firewall, authentication và TLS |
| JMX Exporter agent | Xuất metric dạng Prometheus trong process | Thêm agent/HTTP endpoint và config rules |
| JMX Exporter standalone | Thu thập remote JMX từ ngoài process | Cần remote JMX an toàn |
| Jolokia | HTTP/JSON dễ tích hợp | Thêm management endpoint và access policy |
| JMX client tùy chỉnh | Kiểm soát query và workflow | Phải tự vận hành, bảo mật và xử lý lỗi |

## 20. Thiết kế dashboard JVM

Dashboard tốt nên nối metric JVM với metric ứng dụng và container.

### Memory

- Heap used/committed/max.
- Memory pool usage.
- Metaspace và code cache nếu có.
- Direct/mapped buffer count, capacity và memory used.
- Process RSS/PSS.
- Cgroup memory current/limit.

### Garbage collection

- Collection count và time delta/rate.
- Pause duration từ GC logs hoặc JFR.
- Heap occupancy trước/sau collection.
- Allocation rate nếu có nguồn đo.
- GC CPU hoặc process CPU tương quan.

### Threads

- Live/peak/daemon thread count.
- Executor active threads và queue depth.
- Rejected task count.
- Deadlock detection signal nếu thu thập.
- Thread CPU hoặc lock wait khi cần.

### Class loading và runtime

- Loaded/unloaded class count.
- Compilation time delta nếu hỗ trợ.
- JVM uptime và restart count.
- JDK version, process identity và deployment revision.

### Application và dependency

- Request rate và success/error rate.
- p50/p95/p99 latency.
- Queue wait và backlog.
- Connection pool active/idle/wait.
- Database query latency và broker lag.

Một dashboard chỉ có heap chart sẽ bỏ sót nhiều nguyên nhân RSS cao, thread growth hoặc request latency xấu.

## 21. Metric semantics: gauge, counter và delta

Hiểu loại metric trước khi tạo dashboard hoặc alert.

### Gauge

Gauge là giá trị tại thời điểm lấy mẫu, ví dụ heap used, thread count, queue depth hoặc direct memory used. Gauge có thể tăng hoặc giảm.

### Counter

Counter tích lũy, ví dụ total started threads, collection count hoặc collection time. Muốn biết tốc độ, tính delta theo thời gian hoặc dùng hàm rate trong hệ thống time-series.

### Cumulative time

GarbageCollectorMXBean collection time thường là giá trị tích lũy. Không vẽ trực tiếp như thể đó là pause mỗi giây. Tính delta trong cửa sổ rồi đối chiếu với uptime/window.

### Reset và restart

Counter có thể reset khi process restart. Dùng process identity/uptime hoặc metric labels phù hợp để tránh tính delta âm hoặc ghép hai vòng đời process.

### Đơn vị

Tên metric nên thể hiện đơn vị như bytes, seconds, milliseconds hoặc count. Tránh trộn byte với MiB hoặc milliseconds với seconds trong cùng biểu đồ mà không chuyển đổi rõ ràng.

## 22. Thiết kế alert từ JMX metrics

Không alert chỉ vì heap used vượt một tỷ lệ đơn lẻ. GC có thể làm heap used dao động tự nhiên. Cần kết hợp mức sử dụng, xu hướng, collection behavior và headroom.

### Heap pressure

Theo dõi heap occupancy và mức sau collection. Nếu post-GC live occupancy tăng liên tục qua nhiều chu kỳ, có thể có retention hoặc live set tăng.

### GC activity

Alert khi GC time rate tăng bất thường cùng p99/throughput degradation, hoặc collection frequency tăng mạnh so với baseline. Collection count đơn lẻ không nói lên mức độ nghiêm trọng.

### Thread growth

Alert khi thread count tăng kéo dài, tiến gần OS/container PID limit hoặc đi cùng queue/CPU/memory growth. Một thread count cao cố định có thể bình thường với workload cụ thể.

### Direct memory

Theo dõi BufferPoolMXBean memory used/capacity và RSS/cgroup. Alert theo budget và trend, không chỉ theo max heap.

### Mất metric

Nếu scrape thất bại hoặc MBean biến mất, cần alert cho telemetry gap. Không coi “không có data” là “JVM khỏe”.

### Alert có ngữ cảnh

Gắn alert với service, instance, environment, JDK version và deployment revision. Tránh labels có cardinality rất cao như thread name, request ID, session ID hoặc mỗi object name động.

## 23. Custom MBean cho metric của ứng dụng

Platform MXBeans không biết queue nghiệp vụ, cache riêng, batch progress hoặc số task bị từ chối. Ứng dụng có thể đăng ký custom MBean/MXBean để công bố các số liệu đó.

Ví dụ interface:

~~~java
public interface QueueMonitorMXBean {
    int getQueueDepth();
    long getRejectedCount();
    long getCompletedCount();
}
~~~

Implementation có thể đọc từ queue/executor thực:

~~~java
public class QueueMonitor implements QueueMonitorMXBean {
    private final java.util.concurrent.ThreadPoolExecutor executor;

    public QueueMonitor(java.util.concurrent.ThreadPoolExecutor executor) {
        this.executor = executor;
    }

    public int getQueueDepth() {
        return executor.getQueue().size();
    }

    public long getRejectedCount() {
        return rejectedCount;
    }

    public long getCompletedCount() {
        return executor.getCompletedTaskCount();
    }

    private long rejectedCount;
}
~~~

Ví dụ rút gọn: trong ứng dụng thật, cập nhật rejectedCount cần thread-safe và gắn với rejection handler thực tế.

### Đăng ký MBean

~~~java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;
import javax.management.ObjectName;

MBeanServer server = ManagementFactory.getPlatformMBeanServer();
ObjectName name = new ObjectName("com.example:type=QueueMonitor");
server.registerMBean(new QueueMonitor(executor), name);
~~~

Đăng ký một lần trong lifecycle khởi động và unregister khi component dừng nếu cần. Tránh đăng ký lặp cùng ObjectName sau mỗi redeploy/reinitialization.

### Thiết kế MBean tốt

- Chỉ công bố metric có semantics rõ.
- Attribute getter không làm công việc nặng hoặc blocking.
- Không trả object graph lớn.
- Không tạo label động theo từng request.
- Tách read-only metrics khỏi management operations.
- Viết rõ đơn vị, reset behavior và lifecycle.

## 24. Overhead và tần suất polling

JMX access thường nhẹ với các attribute đơn giản, nhưng không phải miễn phí.

Overhead có thể đến từ:

- Polling quá thường xuyên.
- Nhiều client cùng truy vấn một MBean.
- Getter thực hiện tính toán hoặc lock.
- Composite data lớn hoặc danh sách object dài.
- Remote RMI serialization/network.
- Exporter rule quét quá nhiều MBean.
- Profiling/monitoring kết hợp cùng lúc.

### Chọn polling interval

Chọn theo tốc độ biến động và mục tiêu phát hiện. Thread count hoặc heap occupancy có thể lấy mẫu định kỳ; incident cần event-level detail có thể cần JFR/GC log thay vì giảm polling xuống mức rất dày.

### Getter không nên block

Custom MBean getter nên trả snapshot hoặc đọc metric có chi phí thấp. Không gọi database, scan toàn bộ cache hoặc khóa critical section dài trong getter vì monitoring có thể làm ảnh hưởng application.

### Kiểm tra overhead

So sánh CPU, allocation, latency và GC khi bật/tắt exporter hoặc thay đổi scrape interval trong môi trường test. Ghi rõ overhead nếu profiler/agent chạy cùng JVM.

## 25. Troubleshooting kết nối JMX

### Local process không xuất hiện trong JConsole

Kiểm tra:

- JConsole chạy cùng host và user phù hợp.
- PID đúng namespace.
- Attach mechanism có bị disable không.
- Process có chạy bằng user khác không.
- JDK/tooling có tương thích không.
- Container security policy có chặn attach không.

### Remote connection timeout

Kiểm tra DNS/hostname, routing, firewall, security group, registry port và RMI server port. Xác minh port mà RMI stub quảng bá có thể truy cập từ client.

### Registry kết nối được nhưng MBean call thất bại

Một nguyên nhân thường gặp là registry port mở nhưng RMI server port không mở hoặc hostname trong stub không reachable. Cố định RMI port và hostname theo topology, sau đó kiểm tra cả hai đường kết nối.

### Authentication failure

Kiểm tra username/password, access file, password file format, file permissions và credential được client gửi. Không tắt authentication để bỏ qua lỗi trong production.

### TLS handshake failure

Kiểm tra certificate chain, truststore, keystore, hostname/SAN, expiry, protocol/cipher compatibility và đồng hồ hệ thống. Không tắt TLS verification như cách sửa lâu dài.

### MBean không tồn tại

ObjectName có thể khác theo JDK, collector hoặc vendor. Duyệt MBeans trên runtime thật, không hard-code pool name từ một máy khác.

### Metric không đổi hoặc bằng -1

Kiểm tra metric có được hỗ trợ, có cần bật trước, có bị cache trong exporter hoặc có semantics tích lũy hay không. Đối chiếu bằng JConsole và API trực tiếp.

## 26. Quy trình điều tra một JVM bằng JMX

Một workflow thực tế:

1. Xác nhận đúng service, PID, host, container và JDK.
2. Kết nối local bằng JConsole hoặc remote JMX an toàn.
3. Ghi JVM arguments, uptime, heap max và collector.
4. Thu snapshot MemoryMXBean/MemoryPoolMXBean.
5. Thu GC count/time và đối chiếu GC log.
6. Thu thread count, peak và executor queue.
7. Thu class loading và buffer pools.
8. Đối chiếu RSS/PSS và cgroup memory.
9. Nếu có p99 spike, nối timestamp với tracing/JFR.
10. Nếu có retention, tạo heap dump theo quy trình phù hợp.
11. Lưu snapshot, logs và deployment revision.
12. Kết luận dựa trên xu hướng và nhiều nguồn bằng chứng.

### JMX là điểm bắt đầu

JMX giúp thấy trạng thái hiện tại và trend metric. Khi cần nguyên nhân sâu hơn, chuyển sang công cụ phù hợp: JFR cho CPU/lock/allocation, GC log cho collection detail, thread dump cho stack/wait, heap dump cho object retention và OS tools cho native/RSS.

## 27. Ví dụ: heap ổn định nhưng RSS tăng

Giả sử dashboard JMX cho thấy heap used dao động trong khoảng ổn định, nhưng RSS tăng đều qua vài giờ.

### Bước 1: xác nhận heap

Xem MemoryMXBean và từng MemoryPoolMXBean. So sánh post-GC occupancy nếu có GC log.

### Bước 2: direct buffer

Xem BufferPoolMXBean count, memory used và total capacity. Nếu direct pool tăng, tìm nơi cấp phát buffer và lifecycle cleanup.

### Bước 3: thread và class

Xem ThreadMXBean current/peak/total started thread count; xem ClassLoadingMXBean loaded/unloaded count. Tăng liên tục có thể chỉ ra thread hoặc classloader lifecycle bất thường.

### Bước 4: native và OS

Đối chiếu NMT summary/diff nếu đã bật, process RSS/PSS, smaps và cgroup memory. NMT không bao phủ mọi third-party native allocation.

### Bước 5: kết luận

Không gọi đây là heap leak chỉ vì RSS tăng. Cần xác định phần tăng thuộc direct buffer, thread stack, metaspace, native library, mapped file, allocator hoặc shared/file-backed memory.

## 28. Ví dụ: p99 tăng cùng GC và thread count

Một service có p99 tăng, GC collection time rate tăng và thread count cũng tăng.

### Không kết luận chỉ từ tương quan

GC có thể là nguyên nhân, hệ quả của allocation burst, hoặc chỉ xảy ra cùng thời điểm. Thread growth có thể tạo memory pressure hoặc queueing.

### Thu thập

- JMX: heap pools, GC count/time, thread count, class count, direct buffers.
- GC log: cause, pause, occupancy before/after.
- JFR: allocation, CPU, lock, thread park và compilation.
- Thread dump: nhiều snapshot để xem thread state và stack.
- Application metrics: request rate, p99, queue và dependency wait.

### Giả thuyết cần kiểm tra

- Request burst làm tăng allocation và thread creation.
- Executor queue không bounded, giữ nhiều request.
- Dependency chậm làm thread chờ lâu.
- Một code path tạo object lớn hoặc buffer không được release.

Giữ lại timestamp và deployment revision để đối chiếu sự kiện.

## 29. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Mở remote JMX không auth/TLS | Lộ dữ liệu và quyền điều khiển JVM | Private network, auth, TLS, least privilege |
| Chỉ xem heap used | Bỏ sót native/direct/thread memory | Kết hợp pools, buffers, NMT, RSS và cgroup |
| Coi GC collection time là pause time | Diễn giải sai collector | Đối chiếu GC log/JFR |
| Alert trên một sample heap cao | False positive do GC cycle | Dùng trend/post-GC occupancy và guardrail |
| Poll quá dày | Tạo overhead và nhiều time series | Chọn interval theo mục tiêu |
| Custom MBean getter làm việc nặng | Monitoring gây ảnh hưởng service | Getter rẻ, snapshot và không blocking |
| Dùng JConsole thay monitoring dài hạn | Không có history/alert/fleet view | Dùng exporter/collector và time-series backend |
| Coi mọi MBean giống nhau giữa JDK | Metric missing hoặc sai tên | Khám phá MBean trên runtime đích |
| Gọi GC từ JConsole để chữa memory | Có thể tạo pause, không sửa retention | Phân tích live set và GC evidence |
| Cho monitoring quyền read-write mặc định | Tăng blast radius | Read-only account khi có thể |
| Không theo dõi scrape failure | Telemetry gap bị hiểu nhầm là khỏe | Alert cho target down/no data |

## 30. Checklist triển khai JMX monitoring

### Trước khi bật

- [ ] Xác định metric và câu hỏi vận hành cần trả lời.
- [ ] Kiểm tra JDK/vendor/version và MBean thực tế.
- [ ] Chọn local attach, remote JMX hay exporter.
- [ ] Chỉ mở endpoint trong management network.
- [ ] Bật authentication/TLS theo policy.
- [ ] Dùng read-only identity cho monitoring.
- [ ] Quản lý credential/certificate an toàn.
- [ ] Kiểm tra port, hostname và firewall.

### Khi thiết kế metric

- [ ] Phân biệt gauge, counter và cumulative time.
- [ ] Ghi unit và reset behavior.
- [ ] Chọn heap pools, GC, threads, classes và buffer pools.
- [ ] Kết hợp process/cgroup metrics.
- [ ] Hạn chế label cardinality.
- [ ] Thiết kế alert theo trend và SLO.
- [ ] Theo dõi exporter/scrape failure.

### Khi vận hành

- [ ] Kiểm tra overhead của polling/exporter.
- [ ] Lưu JDK version và deployment revision.
- [ ] Dùng JFR/GC/thread/heap diagnostics theo giả thuyết.
- [ ] Bảo vệ dump và recording có thể chứa dữ liệu nhạy cảm.
- [ ] Kiểm tra lại JMX sau nâng JDK hoặc thay collector.
- [ ] Có quy trình thu hồi endpoint/credential khi không còn cần.

## 31. Bài tập tự kiểm tra

### Bài 1: Heap ổn định, direct memory tăng

JMX cho thấy heap used không tăng, nhưng BufferPoolMXBean direct memory used tăng đều.

**Câu hỏi:** Những metric và code path nào cần kiểm tra? Vì sao heap dump có thể không cho thấy đầy đủ backing memory?

**Gợi ý:** DirectByteBuffer wrapper, buffer ownership, cleanup, pool lifecycle, NMT và RSS.

### Bài 2: Remote JMX timeout

Client kết nối được registry port nhưng không đọc được MBean từ xa.

**Câu hỏi:** Vì sao có thể xảy ra? Bạn kiểm tra port và hostname nào?

**Gợi ý:** RMI server port, stub advertised hostname, firewall và network route.

### Bài 3: Thread count tăng liên tục

ThreadMXBean cho thấy ThreadCount tăng mỗi phút, trong khi heap used gần như ổn định.

**Câu hỏi:** Bạn kết hợp thread dump, executor metrics và OS PID limit thế nào?

**Gợi ý:** Thread lifecycle, thread factory, unbounded task creation, native stack và thread leak.

### Bài 4: GC collection time tăng

GarbageCollectorMXBean collection time tăng nhanh nhưng p99 chưa thay đổi.

**Câu hỏi:** Có nên alert ngay? Cần thêm metric nào để đánh giá impact?

**Gợi ý:** GC time delta/rate, pause distribution, throughput, allocation rate, CPU và request latency.

### Bài 5: MBean biến mất sau nâng JDK

Dashboard không còn metric của một memory pool sau khi nâng JDK hoặc đổi collector.

**Câu hỏi:** Làm sao xác định metric đã đổi tên, không còn được cung cấp hay exporter rule bị lỗi?

**Gợi ý:** Duyệt MBeans bằng JConsole, xem exporter scrape output và kiểm tra runtime version.

### Bài 6: Bảo vệ JMX remote

Một nhóm muốn mở JMX port để monitoring từ mạng dùng chung.

**Câu hỏi:** Hãy đề xuất authentication, TLS, firewall, read-only access và phương án exporter thay thế.

**Gợi ý:** Management network riêng, credential/certificate lifecycle và least privilege.

### Bài 7: Điều tra p99 spike

p99 tăng cùng lúc heap pool usage, GC time và thread count.

**Câu hỏi:** Thiết kế một timeline thu thập JMX, GC log, JFR, thread dump và application traces. Những giả thuyết nào cần kiểm tra trước?

**Gợi ý:** Request burst, allocation, queue, dependency wait, thread growth và GC pause.

## 32. Ghi nhớ khi dùng JMX, JConsole và công cụ bên ngoài

JMX cung cấp giao diện quản trị/quan sát thông qua MBeanServer. Platform MXBeans giúp đọc memory, GC, thread, class loading, compilation, runtime và buffer pools. JConsole là công cụ GUI hữu ích để kiểm tra local/remote process và khám phá attributes, operations, notifications. Remote JMX thường dùng RMI nên cần cấu hình đúng registry port, RMI server port và hostname được quảng bá.

Trong môi trường vận hành, exporter hoặc collector chuyển MBean thành metric tập trung. JMX Exporter, Jolokia và JMX clients có cách triển khai khác nhau; tất cả đều cần network controls, authentication, TLS và quyền tối thiểu. Thiết kế dashboard phải hiểu gauge/counter/cumulative time, đơn vị, reset behavior, polling overhead và label cardinality.

JMX cho biết JVM đang báo cáo điều gì; nó không tự giải thích nguyên nhân. Hãy nối JMX time series với GC log, JFR, thread dump, heap dump, NMT, OS/cgroup metrics và request traces. Khi nhiều nguồn bằng chứng cùng chỉ về một giả thuyết, bạn mới có cơ sở kết luận và chọn hành động vận hành phù hợp.
