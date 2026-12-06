# Đọc dòng lệnh, cờ hiệu lực, system property và thời gian chạy

Khi một ứng dụng Java chạy sai cấu hình, chỉ nhìn file cấu hình hoặc câu lệnh deploy chưa đủ để kết luận JVM đang sử dụng giá trị nào. Tùy cách khởi chạy, tham số có thể đến từ Java launcher, biến môi trường, script/container entrypoint, system property, file argument hoặc cơ chế ergonomics của JVM. Một số giá trị còn có thể được thay đổi trong lúc tiến trình đang chạy.

Cần phân biệt bốn lớp thông tin:

1. **Dòng lệnh khởi chạy:** những lệnh và tham số được dùng để tạo tiến trình Java.
2. **VM flags:** các tùy chọn điều khiển JVM như heap size, GC, JIT, thread và logging.
3. **System properties:** các cặp tên/giá trị mà ứng dụng đọc qua System.getProperty().
4. **Trạng thái runtime hiệu lực:** giá trị JVM thực sự đang dùng sau khi áp dụng mặc định, ergonomics, container limits và các thay đổi được phép trong lúc chạy.

Ví dụ, một manifest có thể khai báo Xmx, nhưng entrypoint lại truyền một Xmx khác. Một biến môi trường có thể bổ sung VM option mà người vận hành không nhìn thấy trong script. JVM cũng có thể tự chọn heap hoặc GC worker count theo tài nguyên quan sát được. Vì vậy, chẩn đoán cần đọc từ chính tiến trình đang chạy.

Bài học thuộc chương **Công cụ chẩn đoán** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cách đọc command line, xác minh VM flags và system properties, quan sát trạng thái runtime bằng các API và công cụ JDK.

## 1. Mô hình cấu hình của một tiến trình Java

### 1.1 Các lớp đầu vào

Một tiến trình Java có thể nhận cấu hình từ nhiều nơi:

~~~text
Deployment / shell / container entrypoint
              |
              +---- Java launcher arguments
              |
              +---- Environment-injected options
              |
              +---- Argument files (@file)
              |
              v
        Java launcher
              |
              +---- VM options and flags
              +---- Main class / -jar
              +---- Application arguments
              |
              v
             JVM
              |
              +---- Defaults and ergonomics
              +---- Container / OS resource detection
              +---- Runtime-manageable flag changes
              |
              v
        Running application
              |
              +---- System properties
              +---- RuntimeMXBean / Management APIs
              +---- Application configuration
~~~

Không phải mọi cấu hình đều là VM flag. Ví dụ:

- Xmx là VM option điều khiển giới hạn heap.
- Dapp.mode=prod là system property được đưa vào lúc khởi động.
- PORT=8080 có thể là environment variable mà ứng dụng tự đọc.
- MainClass arg như --tenant=blue là application argument.
- Số GC worker thực tế có thể là giá trị JVM chọn theo ergonomics.

### 1.2 Câu lệnh launcher có thứ tự rõ ràng

Cú pháp phổ biến:

~~~bash
java [options] <mainclass> [args...]
java [options] -jar <jarfile> [args...]
~~~

Các option dành cho JVM nằm trước tên class hoặc trước -jar. Phần sau main class hoặc tên JAR được truyền cho phương thức main dưới dạng application arguments.

Ví dụ:

~~~bash
java -Xms512m -Xmx2g -Dapp.mode=prod -jar service.jar --port=8080
~~~

Trong ví dụ:

- Xms512m và Xmx2g là VM options.
- Dapp.mode=prod là system property.
- service.jar là artifact được chạy.
- --port=8080 là application argument.

Ứng dụng có thể đọc application argument từ tham số String[] của main, còn system property được đọc bằng System.getProperty().

### 1.3 Đặt option sai vị trí

~~~bash
java -jar service.jar -Xmx2g
~~~

Trong cú pháp này, Xmx2g nằm sau tên JAR nên được truyền cho ứng dụng như một application argument. JVM không xem nó là heap option. Hãy đặt VM options trước -jar:

~~~bash
java -Xmx2g -jar service.jar
~~~

Khi chẩn đoán, luôn kiểm tra cả thứ tự tham số và cách script tạo command line cuối cùng.

## 2. Các nguồn có thể bổ sung VM options

### 2.1 JAVA_TOOL_OPTIONS

Biến môi trường JAVA_TOOL_OPTIONS có thể bổ sung tùy chọn cho VM khi JVM được tạo. Ví dụ:

~~~bash
JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=70 -Dregion=ap-southeast-1"
~~~

Nội dung biến này được JVM nhận diện khi khởi tạo VM; JVM thường in thông báo cho biết biến đã được áp dụng. Cách truyền biến môi trường và quoting phụ thuộc shell hoặc hệ điều hành.

Vì biến này có thể ảnh hưởng tiến trình dù script không thể hiện option, hãy kiểm tra environment của process/container khi cấu hình thực tế khác dự kiến.

### 2.2 JDK_JAVA_OPTIONS

Java launcher hiện đại hỗ trợ JDK_JAVA_OPTIONS để prepend các option vào command line launcher. Ví dụ:

~~~bash
JDK_JAVA_OPTIONS="-Xlog:gc -Dapp.profile=container"
~~~

Launcher thường in thông báo rằng JDK_JAVA_OPTIONS đã được sử dụng. Cú pháp và option được phép chịu quy tắc của launcher. Kiểm tra tài liệu đúng JDK khi dùng trong deployment.

### 2.3 _JAVA_OPTIONS

Một số HotSpot build nhận biến _JAVA_OPTIONS như cơ chế bổ sung option riêng của implementation. Đây không phải giao diện portable được mọi JVM vendor bảo đảm. Nếu xuất hiện trong môi trường, hãy ghi nhận nó khi tìm nguyên nhân một flag có giá trị khác dự kiến.

Không nên dùng nhiều cơ chế environment injection cùng lúc nếu không có lý do. Chúng làm cấu hình khó quan sát và dễ tạo option trùng lặp.

### 2.4 Argument files

Java launcher hỗ trợ argument file với cú pháp @filename trên các JDK hiện đại. Ví dụ:

~~~text
# jvm.args
-Xms512m
-Xmx2g
-Dapp.mode=prod
-Xlog:gc*:file=gc.log:time,uptime
~~~

Chạy:

~~~bash
java @jvm.args -jar service.jar
~~~

Argument file giúp quản lý command line dài, nhưng cần kiểm tra file thực tế trong image/container và đường dẫn mà entrypoint sử dụng. Một file trên máy developer không chứng minh file trong production giống hệt.

### 2.5 Script, orchestrator và wrapper

Lệnh thực tế có thể được tạo bởi:

- Shell script.
- Docker ENTRYPOINT/CMD.
- Kubernetes command/args.
- systemd unit.
- Service wrapper.
- Build tool hoặc application server launcher.

Đừng chỉ đọc Dockerfile hoặc YAML deploy rồi kết luận. Kiểm tra process command line đang chạy vì entrypoint có thể ghép thêm biến môi trường hoặc file argument.

## 3. Phân biệt VM options và application arguments

| Dạng | Ví dụ | Cách đọc |
|---|---|---|
| Heap option | -Xmx2g | JVM flag/option |
| GC option | -XX:+UseG1GC | JVM flag |
| Diagnostic logging | -Xlog:gc | JVM option |
| System property | -Dapp.mode=prod | System.getProperty("app.mode") |
| Main class | com.example.Main | Launcher target |
| JAR target | -jar service.jar | Launcher target |
| Application argument | --port=8080 | String[] args trong main |
| Environment variable | PORT=8080 | System.getenv("PORT") |

Các giá trị có tên giống nhau vẫn có thể thuộc lớp khác. Ví dụ PORT trong environment không tự động trở thành system property port. Ứng dụng cần đọc đúng nguồn hoặc chủ động ánh xạ.

## 4. VM flags: initial, default, ergonomic và effective

### 4.1 Một flag có thể có nhiều nguồn giá trị

Một VM flag có thể nhận giá trị từ:

- Default được định nghĩa trong JVM build.
- Ergonomics do JVM lựa chọn dựa trên heap, CPU hoặc môi trường.
- Explicit option trên command line.
- Environment-injected option.
- Thay đổi runtime qua management interface nếu flag cho phép.

Vì vậy, cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Initial/default value | Giá trị ban đầu do JVM định nghĩa trước khi áp dụng một số lựa chọn cấu hình. |
| Explicit value | Giá trị được người vận hành truyền qua option. |
| Ergonomic value | Giá trị JVM tự chọn theo môi trường và heuristics. |
| Current/effective value | Giá trị đang có hiệu lực tại thời điểm quan sát. |
| Writable flag | Flag mà runtime cho phép thay đổi khi đang chạy. |

Không phải mọi flag đều có thể thay đổi động. Một số flag chỉ được đọc khi startup hoặc chỉ có thể thay đổi trong điều kiện đặc biệt.

### 4.2 Vì sao phải xem giá trị hiệu lực?

Ví dụ deployment không truyền Xmx. JVM có thể chọn heap max dựa trên memory limit được nhận diện. Nếu container limit thay đổi, heap ergonomics có thể khác giữa hai môi trường dù command line giống nhau.

Tương tự, số GC worker, compiler thread hoặc parallelism có thể được chọn dựa trên số processor mà JVM nhận diện. Giá trị hiệu lực có thể không xuất hiện như một option rõ ràng trong script.

### 4.3 Tránh suy luận từ một nguồn cấu hình

Không nên kết luận:

- Không thấy Xmx trong script nghĩa là heap không có giới hạn.
- Thấy Xmx trong manifest nghĩa là JVM chắc chắn dùng giá trị đó.
- System.getProperty() có một giá trị nghĩa là cùng tên VM flag cũng có giá trị đó.
- RuntimeMXBean input arguments chứa mọi giá trị hiệu lực.
- Một option ghi trong environment luôn được launcher áp dụng thành công.

Đối chiếu command line, effective flags, system properties và runtime metrics.

## 5. Xem command line của tiến trình

### 5.1 jcmd

jcmd là công cụ JDK để gửi diagnostic command tới một JVM đang chạy. Trước hết liệt kê các JVM mà user hiện tại có thể attach:

~~~bash
jcmd -l
~~~

Sau đó đọc command line:

~~~bash
jcmd <pid> VM.command_line
~~~

Lệnh này hiển thị command line và launcher information mà JVM ghi nhận. Output cụ thể thay đổi theo JDK.

### 5.2 Xem flags đang hoạt động

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.flags -all
~~~

VM.flags hiển thị các VM flags đang được dùng; dạng -all có thể hiển thị thêm thông tin về flags. Khả năng và format phụ thuộc JDK. Đây là một trong những cách hữu ích để xem giá trị hiệu lực từ chính JVM.

### 5.3 Xem system properties

~~~bash
jcmd <pid> VM.system_properties
~~~

Lệnh này in các system properties mà JVM đang công bố. Output có thể chứa đường dẫn, username, endpoint hoặc giá trị nhạy cảm nếu ứng dụng đặt chúng trong property. Hạn chế quyền truy cập và không gửi output thô lên hệ thống ticket/log công khai.

### 5.4 Xem VM version và uptime

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.uptime
jcmd <pid> VM.info
~~~

Các lệnh này giúp xác định runtime đang chạy, thời gian hoạt động và thông tin VM bổ sung. VM.info thường hữu ích khi cần biết cấu hình heap, collector, container hoặc chi tiết build, nhưng output phụ thuộc implementation.

### 5.5 Quyền attach

jcmd thường yêu cầu chạy với cùng user/permission phù hợp với tiến trình JVM. Trong container, PID namespace có thể làm PID nhìn từ host khác PID bên trong container. Một số môi trường tắt attach mechanism hoặc không có JDK tools trong image runtime.

Nếu không attach được:

- Xác minh PID trong đúng namespace.
- Kiểm tra user và quyền truy cập.
- Xác minh tiến trình có hỗ trợ attach.
- Kiểm tra cấu hình tắt attach nếu có.
- Dùng công cụ từ JDK tương thích và cùng môi trường.

Không coi lỗi attach là bằng chứng JVM đã chết hoặc command line không tồn tại.

## 6. jinfo và các công cụ liên quan

### 6.1 jinfo

jinfo có thể hiển thị system properties và VM flags của một tiến trình:

~~~bash
jinfo -flags <pid>
jinfo -sysprops <pid>
~~~

Trên các JDK hiện đại, jcmd thường là công cụ được ưu tiên cho diagnostic commands. jinfo vẫn có thể hữu ích trong môi trường/JDK cụ thể, nhưng khả năng và hành vi thay đổi theo phiên bản.

### 6.2 jps

~~~bash
jps -lv
~~~

jps liệt kê các JVM process có thể quan sát được và một số thông tin về main class/arguments. Kết quả có thể bị giới hạn bởi user, container namespace, attach policy và cách tiến trình được khởi chạy.

### 6.3 ps và công cụ hệ điều hành

Trên Linux:

~~~bash
ps -p <pid> -o pid,ppid,user,args
tr '\0' ' ' < /proc/<pid>/cmdline
~~~

Trên Windows có thể dùng PowerShell hoặc Process Explorer để xem command line của process. Command line hệ điều hành hữu ích để xác minh cách process được tạo, nhưng không thay thế VM.flags vì JVM có thể chọn thêm giá trị ergonomic hoặc nhận thay đổi runtime.

Lưu ý: command line có thể chứa secret. Hãy che token/password trước khi chia sẻ.

## 7. PrintFlagsInitial, PrintFlagsFinal và PrintCommandLineFlags

### 7.1 PrintFlagsInitial

~~~bash
java -XX:+PrintFlagsInitial -version
~~~

Lệnh này in giá trị ban đầu của các VM flags theo runtime. Nó hữu ích để hiểu default của build/JDK đang kiểm tra.

### 7.2 PrintFlagsFinal

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

PrintFlagsFinal in giá trị flags sau khi JVM áp dụng các lựa chọn startup và ergonomics. Output thường có tên flag, kiểu, giá trị, thuộc tính và nguồn/nhóm flag theo format của HotSpot.

Đây là snapshot trong lúc JVM khởi động, không phải truy vấn động tới một tiến trình khác. Nếu flag writable đã thay đổi sau startup, hãy dùng jcmd VM.flags -all hoặc management API để xem giá trị hiện tại.

### 7.3 PrintCommandLineFlags

~~~bash
java -XX:+PrintCommandLineFlags -version
~~~

Flag này in các VM flags được chọn/được đưa ra trong quá trình khởi động, thường hữu ích để thấy một số quyết định ergonomic. Nó không thay thế danh sách đầy đủ current flags.

### 7.4 So sánh output

| Công cụ | Dùng để trả lời |
|---|---|
| PrintFlagsInitial | JVM bắt đầu với giá trị ban đầu nào? |
| PrintFlagsFinal | Sau startup/ergonomics, các flag có giá trị gì? |
| PrintCommandLineFlags | Những flag nào được in ra như lựa chọn startup? |
| jcmd VM.flags -all | Tiến trình đang chạy hiện có các flag nào và giá trị gì? |
| HotSpotDiagnosticMXBean | Có thể đọc VM option và metadata về nguồn/writable trong process không? |

Không phải tất cả flag đều có cùng định dạng hoặc mức thông tin trên mọi vendor. Luôn ghi nhận JDK vendor/version khi lưu kết quả.

## 8. System properties

### 8.1 System property là gì?

System property là cặp key/value trong môi trường Java, có thể được truyền lúc khởi động bằng -D hoặc được ứng dụng cập nhật trong process.

Ví dụ:

~~~bash
java -Dapp.env=prod -Dapp.region=ap-southeast-1 -jar service.jar
~~~

Đọc trong Java:

~~~java
String environment = System.getProperty("app.env");
String region = System.getProperty("app.region", "local");
~~~

### 8.2 Một số property thường gặp

| Property | Ý nghĩa |
|---|---|
| java.version | Phiên bản Java runtime. |
| java.vendor | Vendor của runtime. |
| java.home | Thư mục Java runtime. |
| java.vm.name | Tên VM. |
| os.name | Tên hệ điều hành. |
| os.arch | Kiến trúc hệ thống theo runtime. |
| user.dir | Working directory của process. |
| user.name | User name mà runtime báo cáo. |
| file.separator | Ký tự phân tách path. |
| path.separator | Ký tự phân tách danh sách path. |
| line.separator | Line separator của runtime. |
| java.library.path | Đường tìm native library theo cơ chế JVM. |

Một số property phụ thuộc JDK, OS hoặc cấu hình startup. Không nên hardcode giả định rằng mọi property có cùng giá trị trên mọi máy.

### 8.3 System.getProperties()

~~~java
Properties properties = System.getProperties();
properties.forEach((key, value) ->
        System.out.println(key + "=" + value));
~~~

Danh sách property có thể dài và có thể chứa thông tin nhạy cảm do ứng dụng tự thêm. Không nên in toàn bộ properties vào log production nếu chưa lọc.

### 8.4 System.setProperty()

~~~java
System.setProperty("app.feature.enabled", "true");
~~~

System.setProperty thay đổi property trong process hiện tại. Nó không:

- Thay đổi environment variable của process.
- Sửa command line ban đầu.
- Tự thay đổi VM flag cùng tên.
- Tự cập nhật cấu hình đã được framework đọc và cache trước đó.
- Tự áp dụng lại mọi cấu hình JVM startup.

Một thư viện có thể đọc property chỉ một lần khi khởi tạo class. Đổi property sau đó không nhất thiết thay đổi hành vi của thư viện.

### 8.5 Environment variable khác system property

Đọc environment:

~~~java
String port = System.getenv("PORT");
~~~

Đọc system property:

~~~java
String portProperty = System.getProperty("server.port");
~~~

Environment được kế thừa từ process cha và không được System.setProperty thay đổi. System properties thuộc process Java và có thể được sửa trong runtime theo quyền của code.

## 9. RuntimeMXBean và ManagementFactory

### 9.1 RuntimeMXBean

RuntimeMXBean cung cấp thông tin về runtime đang chạy:

- VM name, vendor và version.
- Runtime name và process identifier theo format implementation.
- Uptime.
- Input arguments truyền cho VM.
- System properties mà MXBean công bố.
- Boot class path trên các runtime hỗ trợ.

Ví dụ:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;

RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();

System.out.println("vmName=" + runtime.getVmName());
System.out.println("vmVendor=" + runtime.getVmVendor());
System.out.println("vmVersion=" + runtime.getVmVersion());
System.out.println("uptimeMs=" + runtime.getUptime());
System.out.println("runtimeName=" + runtime.getName());
System.out.println("inputArguments=" + runtime.getInputArguments());
~~~

### 9.2 Input arguments không phải toàn bộ effective configuration

getInputArguments() trả về các input arguments được truyền cho VM theo góc nhìn runtime. Nó không phải danh sách đầy đủ mọi giá trị flag hiệu lực:

- Không nhất thiết liệt kê các flag JVM tự chọn qua ergonomics.
- Không thể hiện mọi thay đổi runtime đã xảy ra sau startup.
- Không phải application arguments của main().
- Không phải toàn bộ system properties.

Để xác minh flag hiện tại, dùng jcmd VM.flags -all hoặc HotSpotDiagnosticMXBean khi phù hợp.

### 9.3 Runtime name và PID

RuntimeMXBean.getName() thường có format gồm PID và thông tin khác, nhưng format không phải contract portable để parse PID. Java 9+ cung cấp ProcessHandle:

~~~java
long pid = ProcessHandle.current().pid();
System.out.println("pid=" + pid);
~~~

ProcessHandle.Info có thể cung cấp command, commandLine, arguments và startInstant dưới dạng Optional. Các trường có thể không được hệ điều hành cung cấp hoặc bị giới hạn quyền; không giả định luôn có đủ.

## 10. Đọc VM option bằng HotSpotDiagnosticMXBean

### 10.1 API HotSpot-specific

HotSpotDiagnosticMXBean thuộc API quản lý riêng của HotSpot, không phải API portable cho mọi JVM implementation. Nó cho phép truy vấn một số VM options và metadata liên quan.

~~~java
import com.sun.management.HotSpotDiagnosticMXBean;
import java.lang.management.ManagementFactory;
import com.sun.management.VMOption;

HotSpotDiagnosticMXBean bean =
        ManagementFactory.getPlatformMXBean(HotSpotDiagnosticMXBean.class);

if (bean != null) {
    VMOption option = bean.getVMOption("MaxHeapSize");
    System.out.println("name=" + option.getName());
    System.out.println("value=" + option.getValue());
    System.out.println("origin=" + option.getOrigin());
    System.out.println("writeable=" + option.isWriteable());
}
~~~

API và module availability phụ thuộc JDK; trên modular JDK, ứng dụng cần module jdk.management có mặt. Tên flag cần dùng đúng tên mà HotSpot công bố, ví dụ MaxHeapSize có thể tương ứng với Xmx ergonomics.

### 10.2 Origin và writeable

VMOption có thể cho biết origin của giá trị, ví dụ default, ergonomic, command line hoặc management tùy runtime. Nó cũng cho biết option có thể được thay đổi qua management hay không.

Origin hữu ích khi xác định vì sao giá trị khác dự kiến. Tuy nhiên, cách phân loại và giá trị enum phụ thuộc API/JDK. Không tự suy ra rằng một flag có thể thay đổi chỉ vì đọc được nó.

### 10.3 Đọc một số flag quan trọng

Có thể tạo diagnostic endpoint nội bộ chỉ đọc các flag cần thiết:

- MaxHeapSize.
- InitialHeapSize.
- UseG1GC hoặc collector-related flags.
- ActiveProcessorCount.
- MaxDirectMemorySize.

Không công khai endpoint này cho người dùng không tin cậy. Thông tin VM có thể tiết lộ cấu hình hạ tầng.

## 11. Snapshot tài nguyên runtime

### 11.1 Heap metrics từ Runtime

~~~java
Runtime runtime = Runtime.getRuntime();

long maxHeap = runtime.maxMemory();
long committedHeap = runtime.totalMemory();
long freeInCommitted = runtime.freeMemory();
long usedInCommitted = committedHeap - freeInCommitted;

System.out.printf(
        "heap used=%d committed=%d max=%d%n",
        usedInCommitted, committedHeap, maxHeap);
~~~

Các giá trị này mô tả heap theo cách JVM báo cáo:

- maxMemory: mức heap tối đa mà JVM có thể sử dụng theo cấu hình hiện tại.
- totalMemory: heap đã được cấp/commit tại thời điểm đo.
- freeMemory: phần còn trống trong heap đã cấp.
- used: hiệu committed trừ free.

Chúng không phải RSS, không phải tổng native memory và không bao gồm toàn bộ memory của tiến trình.

### 11.2 MemoryMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;

MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
System.out.println("heap=" + memory.getHeapMemoryUsage());
System.out.println("nonHeap=" + memory.getNonHeapMemoryUsage());
~~~

MemoryMXBean cung cấp usage cho heap và non-heap theo các pool/runtime được quản lý. Non-heap không đại diện đầy đủ mọi native allocation; direct buffers, native libraries và OS mappings cần metrics riêng.

### 11.3 MemoryPoolMXBean

~~~java
ManagementFactory.getMemoryPoolMXBeans().forEach(pool ->
        System.out.printf("%s: %s%n",
                pool.getName(), pool.getUsage()));
~~~

Tên memory pool phụ thuộc collector và JDK. G1 có thể công bố các pool khác với collector khác. Không hardcode tên pool như một API ổn định nếu ứng dụng cần chạy trên nhiều collector.

### 11.4 BufferPoolMXBean

~~~java
ManagementFactory.getPlatformMXBeans(
        java.lang.management.BufferPoolMXBean.class)
    .forEach(pool -> System.out.printf(
            "%s count=%d capacity=%d used=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed()));
~~~

Các pool direct và mapped có thể được công bố. Số liệu này hữu ích để theo dõi NIO buffers, nhưng không phải tổng native memory của tiến trình.

### 11.5 CPU và thread snapshot

~~~java
int processors = Runtime.getRuntime().availableProcessors();
int liveThreads = ManagementFactory.getThreadMXBean().getThreadCount();
long peakThreads = ManagementFactory.getThreadMXBean().getPeakThreadCount();

System.out.println("availableProcessors=" + processors);
System.out.println("liveThreads=" + liveThreads);
System.out.println("peakThreads=" + peakThreads);
~~~

availableProcessors là số processor JVM xem là khả dụng, không phải CPU utilization. ThreadMXBean đếm thread JVM theo semantics của API; nó không thay thế số process/thread hệ điều hành hoặc PID cgroup metrics.

## 12. Thay đổi runtime có kiểm soát

### 12.1 Không phải flag nào cũng writable

Một số VM option có thể được thay đổi khi JVM đang chạy; nhiều option khác chỉ có hiệu lực khi startup. HotSpotDiagnosticMXBean có thể cho biết isWriteable() đối với option được hỗ trợ.

Không thể đổi Xmx tùy ý qua mọi phiên bản JVM sau khi process đã chạy. Thay đổi heap limit thường phải được quyết định lúc khởi động. Một số diagnostic flags có thể được bật/tắt runtime nếu JVM cho phép.

### 12.2 jcmd VM.set_flag

Trên HotSpot, một số phiên bản hỗ trợ diagnostic command:

~~~bash
jcmd <pid> VM.set_flag <flag_name> <value>
~~~

Ví dụ một flag diagnostic được hỗ trợ có thể được bật trong lúc điều tra. Cú pháp, quyền và danh sách flag có thể thay đổi theo JDK. Kiểm tra:

~~~bash
jcmd <pid> help VM.set_flag
jcmd <pid> VM.flags -all
~~~

Chỉ thay đổi flag khi đã xác nhận nó writable, hiểu tác động và có kế hoạch khôi phục. Một số thay đổi có thể tăng overhead hoặc tạo lượng log lớn.

### 12.3 System.setProperty không tương đương đổi VM flag

~~~java
System.setProperty("MaxHeapSize", "4g");
~~~

Lệnh này chỉ đặt một system property có tên MaxHeapSize. Nó không đổi heap max của JVM. VM flags và system properties là hai namespace khác nhau dù chuỗi tên có thể giống nhau.

### 12.4 Ghi nhận thay đổi

Khi thay đổi runtime, ghi lại:

- PID/process identity.
- JDK vendor/version.
- Flag/property trước và sau.
- Thời điểm thay đổi.
- Người hoặc automation thực hiện.
- Lý do và thời hạn.
- Tác động lên GC, CPU, memory, latency và log volume.

Nếu thay đổi là tạm thời, phải có kế hoạch khôi phục hoặc restart theo cấu hình chuẩn.

## 13. Bảo mật khi đọc command line và properties

Command line và system properties có thể chứa:

- Database password hoặc token.
- Access key.
- Internal hostname và endpoint.
- Đường dẫn file cấu hình nhạy cảm.
- User name hoặc thông tin môi trường.

Không nên truyền secret qua -D hoặc command line nếu có lựa chọn secret manager/environment injection an toàn hơn, vì process listing, diagnostic command, crash report hoặc support bundle có thể để lộ giá trị.

Khi thu thập output:

- Chỉ lấy các flag/property cần thiết.
- Che secret trước khi gửi log/ticket.
- Giới hạn quyền attach và quyền đọc process metadata.
- Không mở diagnostic endpoint công khai.
- Bảo vệ GC log, JFR, heap dump và thread dump theo chính sách dữ liệu.

## 14. Quy trình chẩn đoán cấu hình thực tế

Khi ứng dụng không chạy với cấu hình mong đợi:

1. **Xác định đúng process:** lấy PID trong đúng host/container namespace.
2. **Ghi nhận JDK:** vendor, version, VM name và OS/architecture.
3. **Đọc command line:** dùng jcmd VM.command_line và công cụ OS.
4. **Kiểm tra environment injection:** JAVA_TOOL_OPTIONS, JDK_JAVA_OPTIONS và _JAVA_OPTIONS nếu có.
5. **Đọc effective flags:** dùng jcmd VM.flags -all.
6. **So sánh initial/final flags:** dùng PrintFlagsInitial/PrintFlagsFinal trong reproduction tương đương.
7. **Đọc system properties:** dùng jcmd VM.system_properties hoặc RuntimeMXBean.
8. **Phân biệt application args và environment:** kiểm tra main args và System.getenv().
9. **Đọc runtime metrics:** heap, memory pools, buffer pools, availableProcessors và thread count.
10. **Kiểm tra container limits:** đối chiếu CPU/memory/PID quota với giá trị JVM nhận diện.
11. **Xác minh dynamic changes:** xem flag có writable không và có ai thay đổi runtime không.
12. **Đối chiếu log triển khai:** so sánh command line của process với manifest, script, service unit và image.
13. **Lưu snapshot có thời điểm:** giữ JDK, flags, properties đã lọc và runtime metrics để so sánh.

## 15. Ví dụ: Xmx trong deployment không khớp runtime

Giả sử file deployment có:

~~~bash
java -Xmx2g -jar service.jar
~~~

Nhưng trong container:

- Wrapper thực tế truyền Xmx3g dù file deployment đang xem ghi Xmx2g.
- JAVA_TOOL_OPTIONS bổ sung một số diagnostic/system options.
- Process đang chạy là phiên bản cũ chưa restart.

Quy trình:

1. Dùng jcmd -l để xác định PID.
2. Dùng jcmd PID VM.command_line để xem command line JVM ghi nhận.
3. Dùng jcmd PID VM.flags -all để xem MaxHeapSize hiện tại.
4. Dùng jcmd PID VM.system_properties để xem property liên quan.
5. Kiểm tra environment của đúng process/container.
6. Kiểm tra entrypoint, script và thời điểm rollout.
7. Xác minh heap max bằng Runtime.maxMemory() hoặc MemoryMXBean.

Không dùng riêng System.getProperty("Xmx") để xác minh heap. Nếu không có property tên Xmx, điều đó không nói gì về heap limit.

## 16. Ví dụ: property thay đổi nhưng ứng dụng không đổi hành vi

Ứng dụng khởi tạo pool lúc startup:

~~~java
final class WorkerConfig {
    static final int WORKERS =
            Integer.parseInt(System.getProperty("app.workers", "4"));
}
~~~

Sau đó một endpoint chạy:

~~~java
System.setProperty("app.workers", "8");
~~~

System.getProperty có thể trả về 8, nhưng static field WORKERS vẫn là 4 vì class đã khởi tạo và giá trị được cache. Đổi system property không tự resize executor hoặc chạy lại static initializer.

Khi chẩn đoán, cần đọc cả nguồn property lẫn trạng thái component đã tiêu thụ property đó. Cấu hình runtime của ứng dụng có thể đã được chuyển thành object nội bộ và không còn phản ánh property hiện tại.

## 17. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Mọi tham số sau chữ java đều là VM options. | Sau main class hoặc JAR là application arguments. |
| -Xmx đặt sau -jar vẫn thay đổi heap. | Nó được truyền cho ứng dụng như argument, không phải VM option. |
| Không thấy flag trong script nghĩa là JVM dùng default. | Environment injection, argument file, wrapper hoặc ergonomics có thể thêm giá trị. |
| RuntimeMXBean input arguments là danh sách effective flags. | Nó là input arguments, không gồm mọi giá trị ergonomic hoặc runtime change. |
| PrintFlagsFinal luôn phản ánh giá trị hiện tại của process đang chạy. | Nó in snapshot trong lúc JVM startup; dùng jcmd/management API để đọc current state. |
| System.getProperty("Xmx") cho biết heap max. | Xmx là VM option; dùng VM.flags, HotSpotDiagnosticMXBean hoặc Runtime.maxMemory(). |
| System.setProperty thay đổi VM flag. | Nó chỉ thay đổi property trong process. |
| System.setProperty tự cập nhật framework đã đọc config. | Framework có thể cache giá trị lúc startup hoặc class initialization. |
| availableProcessors là CPU utilization. | Đây là processor count JVM xem là khả dụng. |
| Runtime.maxMemory là RSS. | Đây là giới hạn heap; RSS còn chứa native/non-heap memory. |
| jcmd luôn attach được từ host. | User, PID namespace, attach policy và JDK availability có thể hạn chế. |
| Command line không chứa secret nếu không có password flag. | Token, URL, path hoặc property khác cũng có thể nhạy cảm. |

## 18. Checklist vận hành

- Xác định đúng PID và container namespace.
- Ghi JDK vendor, version, VM name và OS/architecture.
- Đọc VM.command_line từ tiến trình đang chạy.
- Kiểm tra JAVA_TOOL_OPTIONS, JDK_JAVA_OPTIONS và _JAVA_OPTIONS.
- Kiểm tra argument file và entrypoint/wrapper.
- Đọc current VM flags bằng jcmd VM.flags -all.
- Phân biệt initial, explicit, ergonomic và current/effective values.
- Đọc system properties và tách khỏi environment variables/application args.
- Dùng RuntimeMXBean đúng mục đích; không coi inputArguments là toàn bộ effective config.
- Dùng HotSpotDiagnosticMXBean chỉ khi runtime hỗ trợ và flag được công bố.
- Đọc heap, memory pools, buffer pools, processor count và thread count.
- Xác minh runtime changes và quyền writable trước khi thay đổi flag.
- Che secret trong command line/properties trước khi chia sẻ output.
- Lưu snapshot có timestamp và JDK/container context.

## 19. Những điểm cần ghi nhớ

- Chẩn đoán cấu hình phải đọc từ đúng JVM process đang chạy; file deployment không phải bằng chứng cuối cùng.
- VM options, system properties, environment variables và application arguments là các lớp khác nhau.
- Thứ tự launcher quan trọng: VM options đứng trước main class hoặc -jar; phần sau là application arguments.
- JAVA_TOOL_OPTIONS, JDK_JAVA_OPTIONS, _JAVA_OPTIONS, argument files và wrapper có thể bổ sung cấu hình ngoài script chính.
- Initial/default, explicit, ergonomic và current/effective flag values có thể khác nhau.
- jcmd VM.command_line, VM.flags -all và VM.system_properties giúp quan sát process; jinfo/jps/OS tools là các lựa chọn bổ trợ theo JDK và môi trường.
- PrintFlagsInitial/Final là output startup; không thay thế việc đọc current state của process đang chạy.
- RuntimeMXBean.getInputArguments không phải danh sách đầy đủ mọi flag hiệu lực; HotSpotDiagnosticMXBean là API đặc thù HotSpot.
- System.setProperty không đổi VM flag, environment variable hoặc cấu hình mà framework đã cache.
- Runtime memory/CPU/thread APIs mô tả các khía cạnh khác nhau; heap metrics không phải RSS và availableProcessors không phải CPU utilization.
- Command line, properties và diagnostic output có thể chứa secret; phải lọc trước khi chia sẻ.
- Một snapshot hữu ích cần kèm PID, timestamp, JDK vendor/version, container limits và workload context.
