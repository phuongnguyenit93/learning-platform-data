# Chẩn đoán lỗi tích hợp bằng công cụ JVM cùng công cụ hệ điều hành

Khi một ứng dụng Java gọi mã native qua JNI hoặc dùng thư viện native bên thứ ba, phạm vi lỗi không còn nằm hoàn toàn trong Java heap hay stack trace Java. Một request có thể treo trong system call, một thread có thể mắc ở native lock, tiến trình có thể crash do truy cập con trỏ sai, hoặc container có thể hết bộ nhớ dù heap chưa đầy. Muốn tìm nguyên nhân, cần kết hợp bằng chứng từ JVM với trạng thái tiến trình, thread, bộ nhớ và I/O của hệ điều hành.

Mỗi công cụ chỉ cho thấy một phần của sự cố. Thread dump cho biết stack Java và một số trạng thái thread; JFR ghi lại hoạt động theo thời gian; GC log mô tả các lần thu gom; Native Memory Tracking phân loại một phần bộ nhớ native của HotSpot. Công cụ hệ điều hành cho biết CPU, native thread, system call, mapping, file descriptor và trạng thái kernel. Core dump cùng symbol có thể giúp phân tích crash ở mức native instruction.

Bài học thuộc phần JNI và mã native của module RUNTIME_JVM_RUNTIME. Nội dung xây dựng quy trình điều tra cho bốn nhóm triệu chứng: JVM crash, thread bị treo hoặc chờ, CPU/latency bất thường và memory pressure. Trọng tâm là bảo toàn evidence, ghép PID/TID và timestamp, lần từ Java stack sang native stack, rồi kiểm chứng giả thuyết bằng công cụ phù hợp.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân loại sự cố ở Java layer, JNI boundary, native library, JVM hoặc hệ điều hành.
- Thu thập thread dump, GC log, JFR, heap information và NMT từ đúng JVM.
- Đọc fatal error log của HotSpot và xác định problematic frame.
- Thu thập core dump hoặc process dump để phân tích native crash.
- Dùng Linux tools như ps, top, pidstat, pmap, strace, lsof và perf.
- Dùng công cụ Windows như ProcDump, WinDbg, Process Explorer và Performance Monitor.
- Ghép Java thread với native thread bằng PID, nid/TID và timestamp.
- Phân biệt Java heap OOME, native allocation failure và container/OS OOM kill.
- Kiểm tra các lỗi JNI phổ biến như invalid reference, buffer lifetime, thread attach/detach và pending exception.
- Viết báo cáo incident có timeline, bằng chứng, giả thuyết và giới hạn kết luận.

## 1. Mô hình sự cố ở ranh giới Java và native

Một tiến trình JVM có nhiều lớp hoạt động:

~~~text
Application Java
      |
      v
Java libraries / framework
      |
      v
JNI boundary
      |
      v
Native library / C or C++ code
      |
      v
Operating system / kernel
      |
      v
CPU, memory, files, sockets, devices

JVM runtime nằm xuyên suốt:
threads, heap, GC, JIT, code cache, class loading,
native memory, signal handling và safepoints
~~~

Một lỗi có thể bắt đầu ở một lớp và biểu hiện ở lớp khác. Ví dụ, Java truyền một địa chỉ native đã hết vòng đời; lỗi chỉ xuất hiện khi C++ dereference pointer. JVM có thể ghi fatal error log, nhưng nguyên nhân nằm trong thư viện native. Ngược lại, native code có thể chờ vô hạn trên mutex, làm Java thread trông như bị treo dù JVM vẫn hoạt động.

### 1.1. Các nhóm triệu chứng

| Triệu chứng | Bằng chứng JVM cần lấy | Bằng chứng OS/native cần lấy |
|---|---|---|
| JVM process crash | hs_err log, command line, JDK version, JFR nếu còn | Core dump, native backtrace, signal, library mappings |
| Request treo | Nhiều thread dump, JFR, thread states | strace/system calls, socket/file state, OS thread status |
| CPU cao | Thread dump, JFR execution samples, compiler/GC events | top -H, pidstat, perf, scheduler/throttling |
| Memory tăng | Heap info, histogram, heap dump, NMT | RSS, smaps, pmap, cgroup counters, native allocator |
| I/O chậm | Thread dump, JFR socket/file events | strace, lsof, ss, disk/network metrics |
| JNI exception hoặc crash lặp lại | Java stack, -Xcheck:jni, logs | Native symbols, core dump, debugger |

Không bắt đầu bằng việc chạy mọi công cụ. Chọn công cụ theo triệu chứng và lấy các bằng chứng ít xâm lấn trước.

### 1.2. Xác định phạm vi tiến trình

Trước khi điều tra, ghi lại:

- Tên service và instance/container.
- PID của JVM trên host hoặc PID trong namespace.
- JDK vendor, version, VM name và kiến trúc.
- Image digest hoặc application build/commit.
- Thư viện native đã nạp và phiên bản của chúng.
- Thời điểm bắt đầu sự cố và timezone.
- Tải, error rate, latency và thay đổi triển khai gần nhất.

PID có thể khác giữa host và container namespace. Khi ghép với công cụ OS, xác định đúng PID mà công cụ đó nhìn thấy.

## 2. Bảo toàn evidence trước khi phân tích

Một số sự cố chỉ xuất hiện một lần. Trước khi restart hoặc xóa container, hãy lưu những dữ liệu có thể biến mất:

- Standard output/error và application logs.
- Fatal error log của JVM.
- GC log và safepoint log.
- JFR recording đang chạy hoặc file đã dump.
- Thread dump nếu tiến trình còn phản hồi.
- Container/Pod status và event.
- Core dump hoặc process dump nếu có.
- Phiên bản executable, JAR và native libraries.
- JVM command line, effective flags và OS limits.

### 2.1. Ghi timestamp thống nhất

Để ghép bằng chứng, dùng UTC hoặc timezone thống nhất. Ghi cả thời điểm wall-clock và thời gian tương đối từ lúc process start nếu có. JFR, GC log, application log và OS trace có thể dùng định dạng timestamp khác nhau.

Khi phân tích:

1. Xác định thời điểm request bắt đầu chậm.
2. Tìm GC pause, safepoint, native call hoặc OS event xảy ra gần thời điểm đó.
3. Đối chiếu PID và TID/nid.
4. Kiểm tra event xảy ra trước hay sau triệu chứng.

Tương quan thời gian giúp định hướng nhưng chưa tự chứng minh quan hệ nhân quả.

### 2.2. Core dump và dữ liệu nhạy cảm

Core dump hoặc process dump có thể chứa heap object, token, credential, request payload và dữ liệu native. Lưu chúng trong vùng có quyền truy cập giới hạn, đặt retention phù hợp và tránh gửi dump đầy đủ qua kênh không được phép. Nếu cần chia sẻ, ưu tiên trích xuất phần backtrace hoặc thông tin đã loại bỏ dữ liệu nhạy cảm.

### 2.3. Ghi manifest

Ví dụ evidence manifest:

~~~text
Incident: INC-2026-001
Service/build: <service and commit>
JVM: <vendor, version, VM name>
OS/container: <kernel, image, runtime>
PID: <host PID and namespace PID>
Start time: <UTC timestamp>
Symptom window: <start/end>
Native libraries: <names and versions>
JVM options: <relevant flags>
Evidence:
  hs_err: <path or not present>
  core: <path or not present>
  gc log: <path>
  JFR: <path or not captured>
  thread dumps: <paths>
  OS traces: <paths>
Notes: <observations>
~~~

Ghi rõ evidence nào không có và vì sao. Không giả định core dump tồn tại chỉ vì JVM crash.

## 3. Bắt đầu từ JVM: xác định đúng runtime và tiến trình

Với HotSpot, jcmd thường là điểm bắt đầu cho chẩn đoán runtime.

### 3.1. Liệt kê và xác định tiến trình

~~~bash
jcmd -l
~~~

Sau khi có PID:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.info
~~~

Các lệnh này giúp xác định JDK, command line, flags hiệu lực và một số thông tin VM. Nội dung và khả năng hỗ trợ phụ thuộc JDK/vendor. Dùng jcmd help để kiểm tra lệnh có sẵn.

### 3.2. Thu thập thread dump

~~~bash
jcmd <pid> Thread.print -l
~~~

Thread dump giúp tìm:

- Java thread đang ở RUNNABLE, BLOCKED, WAITING hay TIMED_WAITING.
- Stack frame Java gần JNI call hoặc native method.
- Thread đang giữ hoặc chờ monitor.
- Nhiều thread cùng chờ một resource.
- Thread pool worker không tiến triển.

Nếu nghi ngờ thread bị treo, lấy nhiều snapshot cách nhau một khoảng phù hợp và so sánh stack. Một dump đơn lẻ không chứng minh thread bị kẹt vĩnh viễn.

### 3.3. Thu thập GC và heap information

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

Heap histogram có thể tốn thời gian và có thể tác động đến tiến trình tùy cách lấy. Chỉ dùng khi cần và hiểu chi phí. Heap dump là thao tác nặng hơn, cần dung lượng đĩa và có thể ảnh hưởng latency; không tạo mặc định trong mọi incident.

### 3.4. Thu thập JFR

Nếu JVM còn chạy:

~~~bash
jcmd <pid> JFR.start name=native-incident settings=profile duration=5m filename=/evidence/native-incident.jfr
~~~

Nếu recording đã chạy:

~~~bash
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=native-incident filename=/evidence/native-incident.jfr
~~~

JFR giúp liên kết CPU samples, allocation, GC, thread park, monitor contention, exception và một số sự kiện I/O tùy JDK/configuration. Không phải mọi event native đều được ghi trong mọi profile. Kiểm tra recording metadata trước khi kết luận event không xảy ra.

## 4. Đọc fatal error log của HotSpot

Khi HotSpot gặp lỗi nghiêm trọng mà không thể tiếp tục an toàn, nó có thể tạo file fatal error log thường có tên dạng hs_err_pid<PID>.log. Đường dẫn mặc định phụ thuộc working directory và khả năng ghi; có thể cấu hình rõ ràng:

~~~bash
-XX:ErrorFile=/evidence/hs_err_pid%p.log
~~~

Fatal error log có thể được tạo khi native code gây lỗi truy cập bộ nhớ, JVM phát hiện lỗi nội bộ hoặc xảy ra một số lỗi nghiêm trọng khác.

### 4.1. Những phần cần đọc

Các phần thường hữu ích:

- Signal hoặc exception: loại lỗi mà tiến trình gặp.
- Problematic frame: frame mà JVM xác định là vị trí liên quan trực tiếp đến lỗi.
- Current thread: thread xảy ra lỗi.
- Native frames: call stack native nếu có.
- Registers: thanh ghi CPU tại thời điểm crash.
- Process memory map hoặc library information.
- Heap, VM arguments và runtime version.
- OS, CPU và đường dẫn core dump nếu có.

Format thay đổi theo JDK, OS và loại crash. Đọc toàn bộ phần đầu của log trước khi tập trung vào một frame.

### 4.2. Problematic frame

HotSpot có thể dùng ký hiệu để phân biệt loại frame:

| Ký hiệu thường gặp | Ý nghĩa khái quát |
|---|---|
| C | Native C/C++ frame |
| j | Java interpreted frame |
| J | Java JIT-compiled frame |
| V | JVM/VM internal frame |

Ký hiệu và cách trình bày có thể thay đổi theo phiên bản. Nếu problematic frame nằm trong thư viện native, kiểm tra chính xác binary và symbol của thư viện đó. Nếu nằm trong libjvm, chưa thể kết luận ngay là bug JVM; native code trước đó có thể đã làm hỏng heap hoặc trạng thái VM.

### 4.3. Các signal thường gặp trên Unix-like

| Signal | Ý nghĩa thường gặp | Hướng điều tra |
|---|---|---|
| SIGSEGV | Truy cập địa chỉ bộ nhớ không hợp lệ | Null/dangling pointer, buffer overrun, use-after-free |
| SIGBUS | Truy cập bộ nhớ không hợp lệ theo bus/alignment hoặc mapping | File mapping, alignment, vùng nhớ bị truncate |
| SIGILL | Lệnh CPU không hợp lệ | Binary/CPU feature mismatch, code corruption |
| SIGFPE | Lỗi arithmetic hoặc floating-point signal | Phép toán, native code và signal handling |
| SIGABRT | Tiến trình tự abort | Assertion, fatal check hoặc abort từ thư viện |

Signal chỉ mô tả cách lỗi được báo cho tiến trình. Cần xem problematic frame, native stack, register và code tương ứng để tìm nguyên nhân.

### 4.4. Cấu hình fatal error log và core dump

Có thể chỉ định đường dẫn log:

~~~bash
java -XX:ErrorFile=/evidence/hs_err_pid%p.log -jar application.jar
~~~

Trên một số HotSpot build, tùy chọn sau yêu cầu tạo core dump khi JVM crash:

~~~bash
-XX:+CreateCoredumpOnCrash
~~~

Khả năng và hành vi phụ thuộc OS/JDK. Core dump còn phụ thuộc cấu hình hệ điều hành, quyền ghi, giới hạn file size và dung lượng volume. Trên Linux, kiểm tra ulimit và kernel core_pattern.

Không bật core dump dung lượng lớn một cách tùy tiện trên production. Hãy xác định trước dung lượng, vị trí lưu và chính sách bảo vệ dữ liệu.

## 5. Phân tích core dump và native backtrace

Core dump là ảnh chụp bộ nhớ tiến trình tại thời điểm crash. Nó có thể giữ register, stack, memory mappings và dữ liệu cần thiết để debugger tái dựng trạng thái.

### 5.1. Linux: chuẩn bị core dump

Kiểm tra giới hạn core file:

~~~bash
ulimit -c
cat /proc/sys/kernel/core_pattern
~~~

Trong môi trường lab, có thể cần cho phép core dump bằng:

~~~bash
ulimit -c unlimited
~~~

Thiết lập này áp dụng cho shell và tiến trình con được khởi chạy từ shell đó; nó không tự thay đổi giới hạn của service manager khác.

Trên hệ thống dùng systemd-coredump, có thể tìm core bằng:

~~~bash
coredumpctl list
coredumpctl info <PID>
~~~

Nếu được phép và cấu hình phù hợp, xuất core để phân tích:

~~~bash
coredumpctl dump <PID> --output=/evidence/java-core
~~~

Tên lệnh và quyền phụ thuộc bản phân phối Linux. Nếu service chạy trong container, core dump có thể cần cấu hình ở host và mount một đường dẫn có thể ghi.

### 5.2. Dùng gdb

Mở core cùng executable:

~~~bash
gdb /path/to/java /evidence/java-core
~~~

Các lệnh gdb hữu ích:

~~~text
info threads
thread apply all bt
thread <n>
bt
info registers
info sharedlibrary
frame <n>
info locals
~~~

Ý nghĩa:

- info threads: liệt kê native thread trong core.
- thread apply all bt: lấy backtrace cho mọi thread.
- bt: xem stack của thread đang chọn.
- info registers: xem register.
- info sharedlibrary: kiểm tra thư viện đã nạp.
- info locals: xem local variables nếu symbol/debug information đủ.

### 5.3. Cần đúng executable và symbol

Backtrace native chỉ đáng tin khi có đúng:

- Java executable tương ứng với tiến trình đã crash.
- libjvm.so cùng build.
- JNI shared libraries cùng phiên bản.
- Symbol/debug packages hoặc unstripped binaries nếu có.
- Source revision tương ứng với binary.

Nếu symbol không khớp, debugger có thể hiển thị tên hàm sai, địa chỉ thô hoặc stack không đầy đủ. Không phân tích core bằng libjvm từ một JDK khác rồi kết luận về bản đang chạy.

### 5.4. Java frames trong core

gdb chủ yếu hiểu native stack. Để xem Java-level information trong core của HotSpot, có thể dùng Serviceability Agent qua jhsdb nếu JDK và core tương thích:

~~~bash
jhsdb jstack --exe /path/to/java --core /evidence/java-core
~~~

Một số lệnh khác như jhsdb clhsdb hoặc jhsdb jmap có thể hỗ trợ kiểm tra sâu hơn. Cú pháp và khả năng phụ thuộc JDK. Dùng jhsdb help để xem lệnh hỗ trợ trên runtime cụ thể.

Không phải core nào cũng cho phép tái dựng đầy đủ Java thread hoặc heap. Core bị cắt, thiếu symbol, mismatch executable hoặc crash làm hỏng metadata có thể giới hạn kết quả.

## 6. Công cụ hệ điều hành trên Linux

Các công cụ OS cho biết tiến trình JVM đang dùng tài nguyên và tương tác với kernel như thế nào. Hãy chọn công cụ theo câu hỏi.

### 6.1. ps và top

Xem tiến trình:

~~~bash
ps -o pid,ppid,stat,etime,%cpu,%mem,rss,vsz,cmd -p <pid>
~~~

Xem thread:

~~~bash
top -H -p <pid>
~~~

ps giúp xem trạng thái, thời gian sống, RSS và command line. top -H hiển thị từng thread để tìm TID có CPU cao.

### 6.2. pidstat

~~~bash
pidstat -p <pid> -t 1
~~~

pidstat có thể cho biết CPU usage theo thread theo từng khoảng lấy mẫu. Cú pháp và package phụ thuộc bản phân phối.

### 6.3. /proc và pmap

Thông tin tiến trình:

~~~bash
cat /proc/<pid>/status
cat /proc/<pid>/limits
cat /proc/<pid>/maps
cat /proc/<pid>/smaps_rollup
~~~

Các file này giúp xem:

- Trạng thái và số thread.
- Giới hạn resource.
- Memory mapping và thư viện đã nạp.
- RSS/PSS và các thống kê mapping trên kernel hỗ trợ.

Có thể dùng:

~~~bash
pmap -x <pid>
~~~

để xem vùng memory mapping và mức sử dụng theo mapping. Không cộng tất cả giá trị một cách máy móc nếu các metric có semantics khác nhau.

### 6.4. strace

strace ghi lại system call và thời gian thực hiện:

~~~bash
strace -ff -ttT -p <pid> -o /evidence/strace
~~~

Các tùy chọn:

- -f theo dõi thread/process con tùy chế độ.
- -tt ghi timestamp.
- -T ghi thời lượng system call.
- -o ghi output ra file.

strace có overhead và có thể làm thay đổi timing. Chỉ dùng trong khoảng ngắn, có mục tiêu rõ ràng. Khi thấy thread bị kẹt trong read, futex, poll hoặc connect, đối chiếu với stack Java và trạng thái socket/file.

### 6.5. lsof và ss

Xem file descriptor:

~~~bash
lsof -p <pid>
~~~

Xem socket:

~~~bash
ss -tpn
~~~

Chúng giúp kiểm tra:

- Socket đang ESTABLISHED, CLOSE_WAIT hoặc SYN_SENT.
- File descriptor bị rò rỉ.
- Kết nối downstream tồn tại bất thường.
- Thread chờ network trong khi connection không tiến triển.

Không chỉ nhìn số lượng socket; cần đối chiếu remote endpoint, thời gian kết nối và application logs.

### 6.6. perf

Để lấy CPU profile trên Linux:

~~~bash
perf top -p <pid>
perf record -g -p <pid> -- sleep 30
perf report
~~~

perf có thể cho thấy native function, JVM runtime hoặc thư viện nào đang tiêu thụ CPU. Để có Java method names và mixed Java/native stack, cần cấu hình symbol/JIT integration phù hợp với JDK và perf. Nếu thiếu symbol, output có thể chỉ là địa chỉ hoặc tên hàm native.

Quyền perf_event_paranoid, container permissions và kernel configuration có thể giới hạn khả năng dùng perf.

## 7. Công cụ hệ điều hành trên Windows

Trên Windows, có thể kết hợp công cụ JVM với công cụ native/process.

### 7.1. Xác định process và thread

PowerShell:

~~~powershell
Get-Process java | Select-Object Id, ProcessName, CPU, WorkingSet64, StartTime
~~~

Task Manager hoặc Process Explorer có thể hiển thị thread, CPU, handles, DLLs và memory. Process Explorer hữu ích để kiểm tra thread list và module đã nạp.

### 7.2. ProcDump

ProcDump có thể tạo process dump khi crash hoặc theo điều kiện được chọn. Ví dụ tạo full dump của một PID trong môi trường lab:

~~~powershell
procdump -ma <pid> C:\evidence\java-full.dmp
~~~

Có thể dùng chế độ theo dõi exception hoặc hang theo tài liệu phiên bản ProcDump đang cài. Full dump có thể lớn và chứa dữ liệu nhạy cảm.

### 7.3. WinDbg

Mở dump bằng WinDbg và kiểm tra:

~~~text
!analyze -v
~* kb
!threads
lm
~~~

Các extension và lệnh cụ thể phụ thuộc debugger, symbol path và loại dump. WinDbg giúp phân tích native stack, exception, module và thread; Java-level inspection có thể cần công cụ Serviceability Agent hoặc extension phù hợp với JVM.

### 7.4. Performance Monitor và Windows Performance Recorder

Performance Monitor có thể thu thập CPU, private bytes, working set, handle count và thread count. Windows Performance Recorder/Analyzer (WPR/WPA) có thể cung cấp timeline CPU scheduling, disk, file và network I/O.

Đối chiếu TID trong JVM dump với thread ID trong công cụ Windows. Định dạng ID có thể khác; ghi lại cả decimal và hexadecimal nếu cần.

## 8. Nối Java thread với native thread

Đây là bước quan trọng khi một Java thread đang ở native method hoặc khi CPU profile OS chỉ ra một TID cụ thể.

### 8.1. PID và TID

- PID xác định process JVM.
- Java thread ID là định danh trong Java API/runtime.
- nid trong HotSpot thread dump thường là native thread ID được hiển thị dạng hexadecimal.
- OS tool thường hiển thị TID theo định dạng riêng, thường là decimal trên Linux.

Không đồng nhất Java Thread.getId(), thread name, nid và OS TID. Hãy kiểm tra cách runtime và OS tool biểu diễn ID.

### 8.2. Chuyển đổi nid

Ví dụ thread dump ghi nid=0x1a2b. Chuyển hexadecimal 1a2b sang decimal để so với TID của top hoặc /proc. Ghi lại phép chuyển đổi trong báo cáo để tránh nhầm thread.

Trên Linux, có thể xem danh sách thread:

~~~bash
ls /proc/<pid>/task
~~~

Mỗi thư mục con thường tương ứng một TID của tiến trình trong namespace hiện tại.

### 8.3. Correlate stack và CPU

Quy trình:

1. Dùng top -H hoặc pidstat tìm TID tiêu thụ CPU cao.
2. Chuyển TID sang dạng nid mà thread dump sử dụng.
3. Tìm thread entry tương ứng trong dump.
4. Đọc Java stack và native frames nếu có.
5. Lấy JFR execution samples hoặc perf profile để xác nhận hotspot.
6. Mở source Java và native source đúng build.

Nếu thread đang ở native code, Java stack có thể chỉ hiển thị một native method wrapper. Core dump hoặc native profiler cần thiết để thấy sâu hơn vào thư viện C/C++.

## 9. Chẩn đoán lỗi JNI phổ biến

JNI tạo một ranh giới giữa hai mô hình quản lý bộ nhớ và thread. Một lỗi ở ranh giới có thể làm JVM crash hoặc tạo hành vi không xác định.

### 9.1. Invalid local/global reference

JNI reference không phải raw pointer tùy ý. Local reference có phạm vi theo native call hoặc local frame; global reference tồn tại lâu hơn cho đến khi được xóa. Dùng reference sau khi hết vòng đời, xóa hai lần hoặc dùng sai loại có thể gây lỗi.

Kiểm tra:

- Local reference có thoát khỏi native method không?
- Global reference có được DeleteGlobalRef đúng lúc không?
- Có giữ reference trong native static/global state mà quên giải phóng không?
- Reference có được dùng từ thread phù hợp không?

Trong lab, có thể bật kiểm tra JNI:

~~~bash
java -Xcheck:jni -jar application.jar
~~~

Tùy chọn này thêm kiểm tra và overhead, có thể phát hiện một số lỗi JNI sớm hơn. Chỉ bật có chủ đích trong môi trường thử nghiệm hoặc khi đã đánh giá tác động.

### 9.2. Pending exception

Một JNI function có thể đặt pending Java exception. Native code cần kiểm tra ExceptionCheck hoặc xử lý exception theo đúng quy tắc JNI. Không tiếp tục gọi các JNI function không được phép trong trạng thái pending exception.

Mẫu kiểm tra:

~~~c
(*env)->CallVoidMethod(env, object, method_id);
if ((*env)->ExceptionCheck(env)) {
    return;
}
~~~

Nếu native code nuốt exception hoặc tiếp tục thao tác sai, lỗi có thể xuất hiện muộn hơn và khó liên hệ với lời gọi ban đầu.

### 9.3. Thread attach/detach

Thread được tạo từ native code không tự động có JNIEnv. Thread cần attach vào JVM trước khi gọi JNI và detach khi kết thúc nếu thread đó đã được native code attach.

Các lỗi thường gặp:

- Dùng JNIEnv từ thread khác.
- Lưu JNIEnv rồi dùng lại sau khi thread kết thúc.
- Attach cùng một thread nhiều lần mà không hiểu semantics.
- Không detach native-created thread khi vòng đời kết thúc.
- Dùng JNI sau khi JVM đang shutdown.

JNIEnv là thread-specific. Không chia sẻ nó giữa các thread.

### 9.4. Buffer lifetime và direct buffer

Native code có thể giữ địa chỉ của buffer hoặc vùng nhớ được cấp phát từ Java. Nếu Java giải phóng hoặc tái sử dụng vùng nhớ trước khi native operation kết thúc, native code có thể truy cập vùng nhớ không còn hợp lệ.

Kiểm tra:

- Native pointer có được dùng sau khi Java object hết reachable không?
- Direct ByteBuffer có còn được giữ sống trong suốt native operation không?
- Native code có giữ pointer sau khi ReleaseByteArrayElements không?
- Có xử lý đúng mode release như 0, JNI_ABORT hoặc JNI_COMMIT không?
- Có overflow khi tính offset/length không?

Không lưu pointer lấy từ GetPrimitiveArrayCritical hoặc GetByteArrayElements rồi dùng sau khi release. Tuân thủ hợp đồng JNI của API tương ứng.

### 9.5. Pinning và thời gian giữ critical array

GetPrimitiveArrayCritical có thể pin array hoặc cung cấp pointer theo cơ chế implementation. Trong khoảng critical access, native code phải tuân thủ hạn chế của JNI và không thực hiện thao tác có thể block lâu hoặc gọi các JNI function không được phép.

Giữ critical section quá lâu có thể ảnh hưởng GC hoặc runtime. Nếu thấy thread dừng trong native code và GC bị ảnh hưởng, kiểm tra thời gian giữ array và cách release.

### 9.6. Native memory leak

Native code có thể cấp phát bằng malloc/new hoặc allocator riêng mà không giải phóng. Heap dump Java có thể không chỉ ra allocation đó.

Điều tra bằng:

- NMT nếu allocation đi qua vùng HotSpot có instrument.
- RSS/PSS và memory mapping.
- Native allocator profiling hoặc heap profiler phù hợp.
- Code review các cặp allocate/free.
- Theo dõi số lần tạo/hủy native handle.

NMT không nhìn thấy mọi allocation do thư viện native tự quản lý. RSS tăng nhưng NMT không tăng tương ứng là lý do cần xem allocator và OS mapping.

## 10. Phân biệt Java heap OOME, native allocation failure và OS OOM kill

Các tình huống memory failure khác nhau:

| Tình huống | Dấu hiệu JVM | Dấu hiệu OS/container |
|---|---|---|
| Java heap OOME | OutOfMemoryError: Java heap space hoặc thông báo tương ứng; GC/heap occupancy cao | Process vẫn có thể sống hoặc tự thoát |
| Metaspace OOME | OutOfMemoryError liên quan Metaspace | Class loading/metaspace metrics tăng |
| Direct/native allocation failure | OOME: Direct buffer memory hoặc lỗi native allocation | RSS/native memory có thể cao |
| Native crash | Fatal error log, signal và problematic frame | Core dump, native backtrace |
| OS/container OOM kill | Có thể không có Java exception hoặc shutdown hook | OOMKilled, cgroup oom_kill, kernel/runtime event |

Exit code 137 thường cho biết SIGKILL theo quy ước shell; nó không tự chứng minh OOM. Phải kiểm tra container state, cgroup counters và kernel logs.

### 10.1. Heap dump không giải thích toàn bộ memory

Heap dump giúp tìm object Java giữ heap sống. Nó không bao gồm đầy đủ:

- Native malloc/new của thư viện.
- Thread stacks.
- Code cache và metaspace theo cùng cách nhìn object heap.
- Memory-mapped files.
- Một số vùng nội bộ của collector.

Khi RSS cao nhưng heap used thấp, cần kết hợp NMT, cgroup, smaps và native allocator tools.

## 11. Điều tra thread bị treo trong native call

Nếu Java thread nằm trong native method hoặc system call, thread dump có thể chỉ cho thấy một phần call chain. Kết hợp với OS trace:

1. Lấy thread dump và ghi tên thread, nid, Java stack.
2. Dùng top -H hoặc pidstat xác định thread đang dùng CPU hay không.
3. Dùng strace hoặc công cụ tương đương để xem system call đang chờ.
4. Dùng lsof/ss để kiểm tra file/socket liên quan.
5. Nếu native library có lock riêng, dùng core dump hoặc native debugger khi cần.
6. Đối chiếu timeout, retry và cancellation trong code Java.

Một thread ở poll/epoll_wait có thể đang chờ socket bình thường. Một thread ở futex có thể chờ mutex/condition. Cần xem thời lượng, stack và tiến triển của request trước khi coi đó là deadlock.

### 11.1. I/O timeout và cancellation

Native I/O có thể không phản ứng với Thread.interrupt như một số API Java. Nếu native library có API cancel riêng, ứng dụng cần gọi đúng cơ chế đó. Đặt timeout ở lớp Java không bảo đảm native operation bị dừng nếu thư viện không hỗ trợ cancellation.

Kiểm tra:

- API có timeout thật hay chỉ timeout phía caller?
- Native call có thể bị interrupt không?
- Có file descriptor hoặc socket bị giữ sau timeout không?
- Có thread cleanup để đóng resource không?
- Có race khi đóng handle trong lúc native call đang dùng không?

## 12. Điều tra CPU cao

Khi CPU tiến trình cao, cần xác định CPU đến từ Java code, JIT, GC hay native library.

### 12.1. JVM evidence

- Thread dump nhiều snapshot để xem stack nóng.
- JFR execution samples và native method samples nếu có.
- GC log để xem GC worker có tiêu thụ CPU đáng kể không.
- Compiler/JIT events nếu nghi ngờ compilation activity.

### 12.2. OS evidence

Trên Linux:

~~~bash
top -H -p <pid>
pidstat -p <pid> -t 1
perf top -p <pid>
~~~

Trên Windows, dùng Process Explorer, Performance Monitor hoặc WPR/WPA để xác định thread và module tiêu thụ CPU.

### 12.3. Đọc kết quả

- Một TID nóng, stack lặp lại trong native library: điều tra vòng lặp hoặc thuật toán native.
- Nhiều GC worker nóng cùng lúc: kiểm tra allocation rate, live set và GC pressure.
- Một Java worker nóng trong cùng method: kiểm tra input, vòng lặp và algorithmic complexity.
- CPU thấp nhưng latency cao: kiểm tra I/O, lock, queue và throttling.

Không kết luận từ một sample. Hãy lặp lại profile trong cùng cửa sổ sự cố.

## 13. Điều tra memory growth

Khi memory tăng theo thời gian, trước tiên xác định metric nào tăng:

- Heap used.
- Heap committed.
- Metaspace.
- Direct buffer pool.
- NMT category.
- RSS/PSS.
- Cgroup memory.

### 13.1. Nếu heap used tăng

Dùng GC log, histogram và heap dump để tìm object retention:

~~~bash
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump /evidence/heap.hprof
~~~

Heap dump có thể gây pause và cần nhiều disk. Lấy khi có kế hoạch và đủ dung lượng.

### 13.2. Nếu native memory tăng

Bật NMT từ startup trong lần chạy kế tiếp:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Sau đó:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
~~~

NMT có thể phân loại một phần native memory do HotSpot quản lý. Nếu RSS tăng mà NMT không giải thích được, kiểm tra native libraries, direct buffers, mmap và allocator riêng.

### 13.3. Nếu thread count tăng

Thread mới thường cần native stack và kernel resources. Kiểm tra:

- Số platform thread.
- Số virtual thread và carrier thread.
- Thread creation rate.
- Thread pool lifecycle.
- Thread stack size.
- Native-created threads và JNI attach/detach.

Trên Linux, số thư mục trong /proc/<pid>/task phản ánh native threads hiện có của process trong namespace.

## 14. Công cụ bổ trợ và giới hạn

| Công cụ | Dùng để | Giới hạn cần nhớ |
|---|---|---|
| jcmd | JVM flags, thread, heap, JFR, NMT | Chủ yếu HotSpot; cần attach permission |
| jstack | Thread dump | Khả năng khác theo JDK/vendor |
| jhsdb | Phân tích core/live process qua Serviceability Agent | Cần tương thích executable/core và symbol |
| JFR/JMC | Timeline, CPU, allocation, GC, thread events | Event phụ thuộc JDK và recording settings |
| gdb/lldb | Native stack, registers, shared libraries | Cần đúng binary và symbol |
| strace | System calls và thời gian syscall | Overhead, Linux-specific |
| perf | CPU profiling và stack sampling | Cần kernel permissions và symbol/JIT support |
| pmap/smaps | Memory mapping và RSS/PSS | OS/kernel-specific, không phải Java object view |
| ProcDump/WinDbg | Process dump và native analysis trên Windows | Cần đúng symbol và debugger configuration |
| NMT | Phân loại native memory HotSpot instrument | Không bao phủ mọi allocation của thư viện native |

Không công cụ nào thay thế hoàn toàn công cụ khác. Hãy ghi rõ công cụ, phiên bản và cấu hình lấy mẫu trong báo cáo.

## 15. Quy trình điều tra theo triệu chứng

### 15.1. JVM crash

1. Giữ lại hs_err log, stdout/stderr và container status.
2. Ghi JDK, VM version, command line và native library versions.
3. Kiểm tra signal, problematic frame và current thread.
4. Tìm core dump; nếu có, phân tích bằng gdb/lldb và jhsdb phù hợp.
5. Xác minh symbol và binary đúng build.
6. Đối chiếu JNI call path, buffer lifetime, references và thread lifecycle.
7. Tái hiện trong môi trường lab với -Xcheck:jni nếu phù hợp.
8. Xác minh bản sửa bằng workload và recording tương đương.

### 15.2. Thread treo hoặc request timeout

1. Lấy nhiều thread dump.
2. Tìm Java thread đang ở native method hoặc WAITING/BLOCKED.
3. Ghép nid với TID.
4. Dùng strace/lsof/ss để xem I/O và file descriptor.
5. Kiểm tra native mutex hoặc system call nếu cần core/live debugger.
6. Kiểm tra timeout/cancellation trong JNI wrapper.
7. So sánh stack và request trace theo timeline.

### 15.3. CPU cao

1. Dùng top -H/pidstat hoặc Process Explorer để tìm thread nóng.
2. Ghép TID với nid trong thread dump.
3. Dùng JFR/perf để tìm hot stack.
4. Phân biệt Java method, GC worker, JIT và native function.
5. Kiểm tra input và workload tạo CPU spike.

### 15.4. Memory tăng

1. Đối chiếu heap used, committed, RSS và cgroup memory.
2. Kiểm tra GC log và post-GC live set.
3. Nếu heap tăng, lấy histogram/heap dump.
4. Nếu native tăng, dùng NMT và OS mappings.
5. Kiểm tra direct buffers, JNI allocation, thread count và native allocator.
6. Phân biệt OOME với OS/container OOM kill.

## 16. Ví dụ incident: Java thread bị kẹt trong thư viện native

Một service gọi thư viện nén dữ liệu C++ qua JNI. Request bắt đầu timeout, nhưng heap và GC log vẫn bình thường.

Thread dump cho thấy nhiều request worker ở RUNNABLE và stack dừng tại:

~~~text
at com.example.compress.NativeCompressor.compress0(Native Method)
at com.example.compress.NativeCompressor.compress(NativeCompressor.java:48)
at com.example.upload.UploadService.store(UploadService.java:121)
~~~

OS tool cho thấy các native TID tương ứng không tiêu thụ nhiều CPU. strace cho thấy một số thread đang chờ futex. Core dump từ một tiến trình lab có native backtrace dẫn đến mutex trong thư viện nén.

Quy trình phân tích:

1. Thread dump xác định Java call path đi vào native method.
2. nid/TID correlation nối thread Java với OS thread.
3. CPU metrics cho thấy thread không phải vòng lặp tính toán.
4. strace cho thấy thread chờ futex thay vì chờ socket.
5. Native backtrace xác định mutex và function đang giữ/chờ.
6. Source native cho thấy callback gọi ngược vào Java trong lúc mutex vẫn được giữ; callback lại gọi compressor và chờ cùng lock.
7. Đây là chu trình lock/reentrancy trong native integration, không phải GC issue.

Hướng sửa có thể là không gọi callback ra Java khi đang giữ mutex, hoặc tách critical section và xác định thứ tự lock rõ ràng. Sau khi sửa, cần chạy test concurrency, timeout và shutdown để xác nhận không còn deadlock và không tạo race mới.

Ví dụ này minh họa cách phối hợp JVM và OS evidence. Một dòng RUNNABLE trong dump không đủ để kết luận thread đang chạy CPU; cần đối chiếu native TID và system call.

## 17. Những nhầm lẫn thường gặp

1. **“Mọi JVM crash đều là bug JVM.”** Không đúng. JNI hoặc thư viện native có thể làm hỏng memory rồi khiến lỗi lộ ra trong libjvm.
2. **“Heap dump giải thích mọi loại memory growth.”** Không đúng. Heap dump không bao phủ toàn bộ native memory.
3. **“Thread RUNNABLE chắc chắn đang dùng CPU.”** Không đúng. Native call có thể đang chờ kernel hoặc I/O.
4. **“Java thread ID bằng OS TID.”** Không đúng. Phải dùng nid/TID mapping theo runtime và OS.
5. **“Không có hs_err nghĩa là không có crash.”** Không đúng. Tiến trình có thể bị SIGKILL/OOM kill hoặc crash trước khi ghi log.
6. **“Exit code 137 chứng minh OOM.”** Không đúng. Nó thường biểu thị SIGKILL; cần thêm OOMKilled/cgroup/kernel evidence.
7. **“NMT bao phủ mọi malloc của JNI library.”** Không đúng. Thư viện native có thể cấp phát ngoài vùng HotSpot theo dõi.
8. **“Core dump luôn có thể mở bằng bất kỳ gdb nào.”** Không đúng. Cần đúng executable, library và symbol.
9. **“strace không ảnh hưởng ứng dụng.”** Không đúng. Tracing syscall có overhead và có thể thay đổi timing.
10. **“JFR luôn ghi mọi native event.”** Không đúng. Event phụ thuộc JDK và recording settings.
11. **“Một thread dump đủ xác định deadlock.”** Không phải lúc nào cũng vậy. Cần owner/waiter cycle hoặc bằng chứng từ nhiều snapshot và native debugger.
12. **“JNI pointer có thể dùng sau khi release array.”** Không đúng. Pointer phải tuân theo lifetime và release contract của JNI.
13. **“JNIEnv có thể chia sẻ giữa các thread.”** Không đúng. JNIEnv gắn với thread hiện tại.
14. **“Shutdown hook sẽ chạy khi process bị SIGKILL.”** Không đúng. SIGKILL không thể được xử lý bởi JVM.

## 18. Checklist chẩn đoán tích hợp JVM và OS

- Đã xác định đúng PID, namespace, JDK vendor/version và application build.
- Đã ghi native library names, versions và symbol/build IDs nếu có.
- Đã bảo toàn hs_err, stdout/stderr, GC log, JFR và container status.
- Đã lấy thread dump khi tiến trình còn phản hồi.
- Đã ghi timestamp và đồng bộ timezone.
- Đã phân loại triệu chứng: crash, hang, CPU, memory hay I/O.
- Đã nối Java thread với native TID bằng nid.
- Đã kiểm tra process/thread CPU và OS state.
- Đã kiểm tra mappings, RSS/PSS, file descriptors và sockets khi cần.
- Đã lấy core/process dump nếu có crash và đủ điều kiện lưu trữ.
- Đã xác minh đúng executable, library và symbols trước khi debug.
- Đã kiểm tra JNI references, pending exception, buffer lifetime và attach/detach.
- Đã phân biệt heap OOME, native allocation failure và OS OOM kill.
- Đã ghi rõ công cụ, phiên bản, giới hạn và evidence chưa thu được.
- Đã lập timeline, giả thuyết và bước xác minh sau khi sửa.

## Kết luận

Chẩn đoán lỗi tích hợp JVM và mã native cần kết hợp góc nhìn của runtime với góc nhìn của hệ điều hành. JVM tools cho biết Java stack, GC, heap, flags và một phần native memory; OS tools cho biết native thread, system call, CPU scheduling, memory mapping, file descriptor và trạng thái kernel. Với crash, fatal error log và core dump giúp nối problematic frame với native source. Với hang, thread dump cần được ghép với TID, system call và lock trong thư viện. Với memory growth, heap dump phải được đối chiếu với NMT, RSS và cgroup counters.

Quy trình đáng tin cậy bắt đầu bằng việc xác định đúng tiến trình và bảo toàn evidence, sau đó phân loại triệu chứng, thu thập dữ liệu JVM/OS tương ứng, ghép PID/TID và timestamp, rồi kiểm chứng giả thuyết bằng source và symbol đúng phiên bản. Cách làm này giúp tránh quy lỗi cho GC hoặc JVM khi nguyên nhân nằm trong JNI/native code, đồng thời tạo báo cáo có thể tái hiện và xác minh sau khi sửa.
