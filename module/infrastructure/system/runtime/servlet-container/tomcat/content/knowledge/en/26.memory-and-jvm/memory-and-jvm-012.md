# Kiểm chứng cấu hình JVM thực sự được áp dụng

## 1. Tại sao “đã đặt JVM option” chưa có nghĩa “Tomcat đang dùng nó”?

Khi vận hành Apache Tomcat cho ứng dụng web Java, đội kỹ thuật thường đặt `-Xmx`, `-Xms`, collector GC, system properties hoặc những tùy chọn chẩn đoán qua script, image container hay service manager. Dễ xảy ra trường hợp cấu hình trong repository trông đúng nhưng tiến trình thực tế chạy bằng **đường khởi động khác** hoặc nhận một tập tùy chọn khác.

Ví dụ, trong `setenv.sh` có:

~~~bash
CATALINA_OPTS="-Xms512m -Xmx2g -XX:+UseG1GC"
~~~

Nhưng instance thật lại được systemd khởi động trực tiếp bằng `/usr/bin/java` với `-Xmx1024m`; hoặc image mới dùng `JAVA_TOOL_OPTIONS` do nền tảng inject, hoặc một Pod chỉ có memory limit 1 GiB. Kết quả: dòng cấu hình đã tồn tại **không chứng minh heap 2 GiB đang có hiệu lực**.

Có ba lớp phải kiểm chứng:

1. **Ý định cấu hình (desired):** file, manifest hoặc deployment spec yêu cầu gì?
2. **Tham số đưa vào tiến trình (actual input):** đúng Java process nhận những flags/environment nào khi được tạo?
3. **Giá trị hiệu dụng và hành vi runtime (effective/observed):** JVM chọn heap, GC, container awareness, native memory và các giới hạn thực là gì?

~~~text
Desired configuration
  - setenv.sh / service unit / manifest
                  |
                  v
Startup mechanism and environment
  - catalina.sh, systemd, container entrypoint,
    Windows service, launch agent
                  |
                  v
Actual Java process
  - java launcher options / env injection
                  |
                  v
JVM effective flags and runtime limits
  - heap, GC, threads, container memory
                  |
                  v
Observed process behavior
  - memory usage, GC pause, OOM, readiness
~~~

Bài trong chương **Bộ nhớ và JVM** trình bày cách xác minh từng bước, sử dụng chính tiến trình Tomcat đang chạy thay vì chỉ đọc một file cấu hình. Mục tiêu là vận hành ổn định các Connector, Servlet, session, JDBC pool và ứng dụng WAR, đặc biệt khi chạy nhiều Tomcat instance, container hoặc Kubernetes.

## 2. Các nguồn cấu hình JVM có thể xếp chồng

Tùy cách khởi động, một Tomcat instance có thể nhận JVM options từ nhiều nguồn:

| Nguồn | Ví dụ | Rủi ro phổ biến |
|---|---|---|
| `$CATALINA_BASE/bin/setenv.sh` | `CATALINA_OPTS="-Xmx2g"` | Service không chạy qua `catalina.sh` |
| `$CATALINA_HOME/bin/setenv.sh` | Flags chung | Nhầm instance khi có nhiều CATALINA_BASE |
| `JAVA_OPTS` | Heap/system property | Bị dùng cả lúc chạy tác vụ Tomcat stop |
| `CATALINA_OPTS` | Flags riêng khi chạy server | Không áp dụng nếu wrapper bỏ qua script |
| `JDK_JAVA_OPTIONS` | Tùy chọn Java launcher của JDK mới | Bị inject từ môi trường ngoài script |
| `JAVA_TOOL_OPTIONS` | JVM options cho công cụ/VM initialization | Bị quên khi đo command line hoặc thay môi trường |
| `_JAVA_OPTIONS` | Tùy chọn riêng của một số JVM/HotSpot | Không bảo đảm tính di động |
| systemd unit/drop-in | `EnvironmentFile`, `ExecStart` | Unit đã sửa nhưng chưa restart service |
| Docker ENTRYPOINT/CMD | `java -Xmx...` | Container dùng command override |
| Kubernetes Pod spec | `env`, `command`, `args` | Manifest mới chưa rollout tới Pod đang chạy |
| Windows Tomcat service | procrun Java options | `setenv.bat` không điều khiển service |
| Script do tổ chức tự viết | launch wrapper / CI variables | Thứ tự ghép flags khó nhìn thấy |

**Không kết luận thứ tự ưu tiên JVM flags chỉ từ bảng.** Java launcher, biến môi trường, wrapper và phiên bản JVM có các cách xử lý khác nhau; một số flags trùng có thể được ghi đè, một số flags xung đột khiến JVM từ chối khởi động. Cần kiểm tra **đầu vào cuối cùng và giá trị hiệu dụng của tiến trình thật**.

Không in công khai toàn bộ command line hoặc environment nếu chúng chứa password, truststore secret, token, endpoint nội bộ hoặc Java system properties nhạy cảm.

## 3. JAVA_OPTS khác CATALINA_OPTS

Trong các script chuẩn `catalina.sh`/`catalina.bat` của Tomcat, hai biến thường được dùng với mục đích khác nhau:

- `JAVA_OPTS` chứa tùy chọn Java được áp dụng trong nhiều thao tác do script khởi chạy, có thể gồm cả command hỗ trợ dừng server.
- `CATALINA_OPTS` dành cho các lệnh khởi chạy Tomcat server như `run` và `start`; thích hợp cho heap, GC hoặc cấu hình chỉ server cần.

Ví dụ `$CATALINA_BASE/bin/setenv.sh`:

~~~bash
#!/bin/sh
CATALINA_OPTS="$CATALINA_OPTS -Xms512m -Xmx2048m"
CATALINA_OPTS="$CATALINA_OPTS -XX:+UseG1GC"
CATALINA_OPTS="$CATALINA_OPTS -Dapp.environment=staging"
export CATALINA_OPTS
~~~

Đây là cấu hình minh họa. `-Dapp.environment` chỉ nên chứa dữ liệu không nhạy cảm. Không chuyển secret vào `-Dpassword=...` vì có thể lộ qua command line, JMX, thread/heap diagnostic hoặc công cụ quản trị.

Khi một unit systemd dùng chính `catalina.sh run`, `setenv.sh` có thể được đọc. Nếu unit gọi `java ... org.apache.catalina.startup.Bootstrap` trực tiếp, hai biến này **không tự động** được script Tomcat giải quyết.

Để biết hiệu lực thật, phải trả lời: “Tiến trình này được khởi động bằng **lệnh nào**, từ **script nào**, trong **môi trường nào**?” Sau đó đọc chính JVM flags đang có hiệu lực.

## 4. setenv.sh và nhiều Tomcat instances

Tomcat thường phân biệt:

- `CATALINA_HOME`: nơi cài đặt bản phân phối Tomcat, có thể dùng chung.
- `CATALINA_BASE`: thư mục cấu hình, logs, work và webapps riêng của instance.

~~~text
/opt/tomcat/                         CATALINA_HOME
/srv/tomcat-orders/                 CATALINA_BASE #1
    bin/setenv.sh
    conf/server.xml
    logs/
/srv/tomcat-reports/                CATALINA_BASE #2
    bin/setenv.sh
    conf/server.xml
    logs/
~~~

Nếu mỗi instance có yêu cầu heap khác nhau, `setenv.sh` riêng trong `CATALINA_BASE/bin` có thể phù hợp. Script chuẩn kiểm tra các vị trí tương ứng theo logic của nó; không giả định một file cùng tên đặt tùy ý trong hệ thống sẽ được đọc.

Ví dụ một node chạy hai Tomcat instances:

| Instance | CATALINA_BASE | Ý định heap |
|---|---|---|
| Orders | `/srv/tomcat-orders` | `-Xmx2g` |
| Reports | `/srv/tomcat-reports` | `-Xmx1g` |

Việc kiểm chứng phải gắn **PID với instance** trước khi gọi `jcmd`. Nếu chạy `jcmd` nhầm PID Reports rồi thấy 1 GiB, không thể kết luận Orders không nhận `-Xmx2g`.

Đừng chỉ chạy `java -version` từ shell cá nhân: lệnh đó có thể sử dụng một JDK khác với tiến trình Tomcat đang hoạt động.

## 5. Bước đầu tiên: xác định đúng PID và Java binary

Trong môi trường Linux đã được cấp quyền quản trị, có thể bắt đầu bằng các lệnh đọc-only:

~~~bash
ps -eo pid,ppid,user,etime,comm,args | grep '[o]rg.apache.catalina.startup.Bootstrap'
jcmd -l
~~~

`jcmd -l` có thể liệt kê các Java processes mà tài khoản/JDK công cụ được phép quan sát. Nó không phải công cụ khám phá chắc chắn mọi JVM trong mọi container/namespace.

Sau khi chọn PID đúng:

~~~bash
PID=12345
readlink -f /proc/$PID/exe
ps -p "$PID" -o pid,ppid,user,etime,args
~~~

`12345` là PID ví dụ, **không phải PID của máy người học**. Trong Linux container, PID ở host và PID trong container có thể khác nhau. Phải thực hiện `jcmd` từ đúng PID namespace và tài khoản có quyền, hoặc dùng cơ chế attach được môi trường hỗ trợ.

Quan trọng:

- `/proc/<pid>/exe` cho biết Java executable đang được tiến trình sử dụng trên Linux.
- `ps args` có thể cho thấy flags được truyền qua command line, nhưng **không bao quát mọi nguồn options từ môi trường**.
- Command line có thể chứa secret: không paste nguyên output vào ticket/chat.
- Cần xác nhận cổng Connector, CATALINA_BASE, service name hoặc deployment metadata để không nhầm instance.
- Một số Java images tối giản không chứa `jcmd`; cần dùng công cụ phù hợp hoặc kênh monitoring an toàn.

Nếu phát hiện process không phải Tomcat dự kiến, hãy dừng kiểm chứng tại đây. Các bước sau phải dùng **đúng JVM đang phục vụ ứng dụng**.

## 6. Công cụ trọng tâm: jcmd VM.command_line

Với HotSpot/OpenJDK hỗ trợ attach và quyền thích hợp:

~~~bash
jcmd 12345 VM.command_line
~~~

Output thực tế tùy JVM/version, nhưng thường thể hiện Java command, launcher arguments và một số JVM arguments. Ví dụ minh họa:

~~~text
12345:
VM Arguments:
jvm_args: -Xms512m -Xmx2048m -XX:+UseG1GC
java_command: org.apache.catalina.startup.Bootstrap start
java_class_path (initial): ...
Launcher Type: SUN_STANDARD
~~~

Đây chỉ là **output giả lập** để giải thích, không phải kết quả được thu từ một hệ thống thật.

Giá trị của lệnh:

1. Xác nhận đối tượng Java process đang chạy là gì.
2. Nhìn JVM arguments được đưa vào theo cách HotSpot báo cáo.
3. Đối chiếu với ý định trong `setenv.sh`, service unit hay manifest.
4. Phát hiện một số trường hợp option bị thiếu hoặc có nhiều bản trùng.

**Giới hạn:** command-line report không thay thế kiểm tra **effective VM flags**. Một số giá trị được JVM suy ra theo CPU/memory/container, các flags có thể bị biến môi trường/wrapper tác động, và output có thể mang dữ liệu nhạy cảm. Hãy kiểm tra cả `VM.flags` và runtime memory metrics.

## 7. Công cụ trọng tâm: jcmd VM.flags

Để xem một tập flags hiện đang có hiệu lực:

~~~bash
jcmd 12345 VM.flags
~~~

Để xem thêm thông tin theo khả năng của HotSpot/JDK version:

~~~bash
jcmd 12345 VM.flags -all
~~~

Một số flags quan trọng cần đối chiếu:

| Nhóm | Flags/giá trị thường cần tìm |
|---|---|
| Heap | `InitialHeapSize`, `MaxHeapSize`, `MinHeapSize` khi có |
| Heap sizing tự động | `InitialRAMPercentage`, `MaxRAMPercentage` |
| Container awareness | `UseContainerSupport` trên các bản hỗ trợ |
| GC | `UseG1GC`, `UseZGC`, `UseParallelGC`, `UseSerialGC` hoặc collector tương ứng |
| Metaspace | `MaxMetaspaceSize`, `MetaspaceSize` |
| Direct buffers | `MaxDirectMemorySize` khi JVM hỗ trợ |
| Thread stack | `ThreadStackSize` và cách xử lý `-Xss` |
| Diagnostics | `NativeMemoryTracking` khi được bật |
| JIT/code cache | `ReservedCodeCacheSize` và flags liên quan |

`VM.flags -all` ở nhiều phiên bản HotSpot có thể cho thấy giá trị và dấu hiệu origin như command line, default hoặc ergonomic. Nhưng định dạng và tên flags có thể thay đổi giữa các JDK; trước khi parse tự động, hãy kiểm tra output thực tế.

Mẹo quan trọng: `-Xmx2048m` thường xuất hiện trong effective flag dưới tên `MaxHeapSize` với **đơn vị byte**, không phải chuỗi `-Xmx2048m`. Đừng tìm literal `-Xmx` rồi kết luận thiếu nếu thấy MaxHeapSize đúng.

## 8. Phân biệt “input arguments” và “effective values”

Không phải mọi flag JVM đều được truyền tường minh. Ví dụ nếu không khai báo `-Xmx`, JVM có thể tự chọn heap tối đa theo bộ nhớ khả dụng, container support và `MaxRAMPercentage`.

~~~text
Requested:
  -XX:MaxRAMPercentage=50

Observed effective:
  MaxHeapSize = 1610612736 bytes  (ví dụ 1.5 GiB)

Container memory:
  3 GiB
~~~

Trong minh họa, MaxHeapSize gần 50% giới hạn 3 GiB. Tuy nhiên, kết quả thực có thể chịu quy tắc alignment, giới hạn tối thiểu/tối đa và implementation/version; không lấy phép nhân giản đơn làm bằng chứng duy nhất.

Nếu đồng thời có:

~~~text
-Xmx2g
-XX:MaxRAMPercentage=50
~~~

Trong HotSpot thông dụng, `-Xmx` là giới hạn heap cụ thể, nên cấu hình phần trăm có thể **không quyết định MaxHeapSize**. Việc thấy `MaxRAMPercentage=50` trong output không chứng minh heap đang bằng 50% container.

Hãy kiểm tra `MaxHeapSize` đang có hiệu lực và đối chiếu `-Xmx`, container memory limit cùng trạng thái memory usage.

## 9. Đo heap hiện tại không chỉ đọc -Xmx

Trên HotSpot có hỗ trợ:

~~~bash
jcmd 12345 GC.heap_info
~~~

Lệnh này đưa ra thông tin về heap/GC theo collector và JDK đang dùng. Nó không có định dạng hoàn toàn giống nhau giữa G1, ZGC và các phiên bản khác.

Cần tách:

- **Heap used:** dữ liệu Java đang chiếm dụng tại thời điểm đo.
- **Heap committed:** vùng heap mà JVM đã cam kết hoặc quản lý để sử dụng theo semantics của collector.
- **Heap max:** giới hạn heap được phép mở rộng theo cấu hình/JVM.
- **Process RSS:** resident memory của toàn process, gồm heap và các vùng native khác.
- **Container memory usage:** mức dùng được cgroup tính, có thể bao gồm nhiều loại trang/bộ đệm và nhiều process tùy phạm vi.

Một JVM có `MaxHeapSize=2 GiB` nhưng `heap used=600 MiB` không có nghĩa “còn chính xác 1,4 GiB memory của Pod”. Phần native như metaspace, code cache, direct buffers, thread stacks và GC structures cũng cần ngân sách.

Đừng đồng nhất `heap committed` với `RSS`; đặc biệt với collector và cơ chế memory mapping hiện đại, hai đại lượng có thể khác nhau đáng kể.

## 10. Xác minh từ Java Management API

Với ứng dụng có quyền nội bộ và cần kiểm tra cấu hình trên chính JVM, có thể sử dụng Management API:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.lang.management.RuntimeMXBean;

public final class JvmRuntimeCheck {
    public static void main(String[] args) {
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        MemoryUsage heap = memory.getHeapMemoryUsage();

        System.out.println("JVM name: " + runtime.getVmName());
        System.out.println("JVM version: " + runtime.getVmVersion());
        System.out.println("Heap init bytes: " + heap.getInit());
        System.out.println("Heap used bytes: " + heap.getUsed());
        System.out.println("Heap committed bytes: " + heap.getCommitted());
        System.out.println("Heap max bytes: " + heap.getMax());

        // runtime.getInputArguments() có thể hữu ích
        // nhưng KHÔNG in bừa vì có thể chứa secret.
    }
}
~~~

Mẫu chạy như Java class là minh họa API, không phải yêu cầu đưa thêm class vào WAR production. Java code muốn kiểm tra trong Tomcat phải chạy **trong process Tomcat**, ví dụ một component chẩn đoán nội bộ được bảo vệ; chạy class này bằng `java JvmRuntimeCheck` ở shell sẽ tạo **JVM mới**, nên giá trị không đại diện JVM Tomcat.

`RuntimeMXBean.getInputArguments()` phản ánh một phần JVM input arguments, nhưng không bao gồm tất cả defaults/ergonomics. Nó cũng có thể chứa `-D...` nhạy cảm; tránh trả thẳng ra HTTP response hoặc log.

## 11. Flag origin: tại sao cùng flag vẫn có nguồn khác nhau?

Khi xem `VM.flags -all` hoặc công cụ HotSpot diagnostics, có thể có thông tin nguồn gốc giá trị:

- **Default:** giá trị mặc định của JVM.
- **Command line/VM creation:** giá trị do lệnh khởi tạo JVM truyền vào.
- **Environment:** giá trị xuất phát từ một số biến môi trường.
- **Ergonomic:** JVM chọn dựa trên thông tin như CPU, memory, collector.
- **Management:** có thể đã thay đổi qua cơ chế quản lý đối với những option writable.
- **Config file/other:** tùy JVM/version và cơ chế khởi động.

Không phải mọi Java implementation/JDK hiển thị origin giống nhau, và origin chỉ cho biết **lớp nguồn**, không luôn trỏ tới filename cụ thể. Một flag có origin command line vẫn có thể được wrapper xây dựng từ `setenv.sh` hoặc systemd environment.

Để chứng minh đầy đủ đường đi, dùng cả:

1. Manifest/service definition hiện hành.
2. Process command line và môi trường được kiểm soát.
3. Effective VM flags trên live JVM.
4. Runtime memory/GC measurements.

Nếu các nguồn mâu thuẫn, ưu tiên quan sát từ **live process** để xác định hiện trạng; sau đó sửa desired configuration và thực hiện một rollout an toàn để hai phía khớp nhau.

## 12. Quy đổi byte/MiB/GiB trước khi so sánh

Các output JVM có thể tính bằng **bytes**, trong khi `-Xmx2g` dùng hậu tố kích thước:

~~~text
1 KiB = 1024 bytes
1 MiB = 1024 KiB
1 GiB = 1024 MiB
2 GiB = 2147483648 bytes
~~~

Giả sử `jcmd VM.flags` có:

~~~text
-XX:MaxHeapSize=2147483648
~~~

Đây là **2 GiB**, phù hợp với `-Xmx2g` trong ngữ cảnh JVM thường dùng ký hiệu binary size. Không so sánh nhầm 2.000.000.000 byte với 2 GiB rồi báo cấu hình lệch.

Khi tạo automation, cần lấy giá trị byte, chuẩn hóa đơn vị rõ và có tolerance nếu VM làm tròn theo heap alignment. Với container limits, phân biệt MB thập phân và MiB nhị phân; đừng chỉ so chữ số.

## 13. Không dùng java -XX:+PrintFlagsFinal để chứng minh Tomcat đang chạy

Một lệnh thường được thấy:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Nó **khởi tạo JVM mới** trong shell đang dùng. Output cho thấy flags của JVM mới, với environment và resource limits của shell đó. Điều này hữu ích để khám phá defaults hoặc kiểm tra JDK, nhưng **không phải** bằng chứng rằng Tomcat đang chạy dùng cùng cấu hình.

Sai lầm điển hình:

~~~text
Terminal java -version: JDK 21
Terminal PrintFlagsFinal: MaxHeapSize 4 GiB

Live Tomcat process: JDK 17
Live Tomcat VM.flags: MaxHeapSize 2 GiB
~~~

Có thể có nhiều JDK trên cùng máy; systemd, Docker image và Windows service có thể dùng binary khác với `PATH` của người đăng nhập.

**Cách đúng:** xác định PID/Java binary thực, đọc `jcmd PID VM.command_line` và `jcmd PID VM.flags`, sau đó kiểm chứng heap usage/limits. Dùng `PrintFlagsFinal` của một JVM mới như **thử nghiệm đối chứng**, không phải nguồn sự thật duy nhất.

## 14. systemd: desired unit và process đang chạy không nhất thiết trùng nhau

Trên Linux, Tomcat thường chạy bằng systemd unit. Một unit có thể gọi `catalina.sh run` hoặc khởi tạo JVM trực tiếp.

Ví dụ **minh họa** của một service sử dụng script Tomcat:

~~~ini
[Unit]
Description=Tomcat orders instance
After=network.target

[Service]
Type=simple
User=tomcat-orders
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat-orders
EnvironmentFile=-/etc/tomcat/orders.env
ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

Nội dung `orders.env` có thể cung cấp `CATALINA_OPTS`; quyền truy cập file cần được giới hạn và không lưu credential bằng cách thiếu kiểm soát. Dấu trừ trước `EnvironmentFile` có nghĩa file có thể thiếu mà không khiến systemd coi đó là lỗi; với cấu hình JVM quan trọng, cần cân nhắc việc bỏ qua file thiếu có phù hợp hay không.

Lệnh kiểm tra từ hệ thống đã được ủy quyền:

~~~bash
systemctl status tomcat-orders
systemctl show tomcat-orders -p MainPID -p ExecStart
systemctl cat tomcat-orders
~~~

Chú ý:

- `systemctl cat` cho thấy unit/drop-ins hiện có; nó **không chứng minh** service đã restart và nạp cấu hình mới.
- `systemctl daemon-reload` nạp lại unit files vào systemd, **không tự restart JVM**.
- `systemctl show -p MainPID` chỉ hữu ích nếu unit theo dõi đúng Java PID; khi dùng daemonizing script, main PID có thể phải được cấu hình tương ứng.
- `ExecStart` và environment có thể chứa dữ liệu nhạy cảm; không chép nguyên output vào báo cáo.
- Một `EnvironmentFile` bị thiếu hoặc bị process khởi động từ wrapper khác có thể làm flags không được áp dụng.

Sau khi thay service config và rollout theo quy trình, bắt buộc đọc lại `jcmd` trên **PID mới**. Đừng coi hành động sửa unit là bằng chứng JVM đã đổi heap.

## 15. Docker: ENTRYPOINT, CMD và environment override

Khi dùng container, một Dockerfile có thể khởi động Tomcat qua script:

~~~dockerfile
FROM tomcat:10.1-jdk17-temurin

COPY orders.war /usr/local/tomcat/webapps/orders.war
COPY setenv.sh /usr/local/tomcat/bin/setenv.sh

CMD ["catalina.sh", "run"]
~~~

Đây chỉ là **ví dụ học thuật về quan hệ ENTRYPOINT/CMD**, không phải image đã hardening. Image tag và base distribution phải được chọn/ghim digest theo chính sách tổ chức.

Nếu image dùng `catalina.sh run` đúng cách, `setenv.sh` có thể có tác dụng. Nhưng một deployment override `command`/`args` để chạy Java trực tiếp có thể bỏ qua `setenv.sh`.

Mô hình khác:

~~~dockerfile
FROM eclipse-temurin:21-jre

# Entrypoint tùy biến có thể không chạy catalina.sh.
ENTRYPOINT ["java", "-Xmx1024m",
            "-cp", "/opt/tomcat/bin/bootstrap.jar",
            "org.apache.catalina.startup.Bootstrap", "start"]
~~~

Fragment này **không phải hướng dẫn đóng gói Tomcat đầy đủ**: classpath và các system properties cần thiết của Tomcat chưa được cấu hình. Nó chỉ minh họa rằng một Java entrypoint trực tiếp không tự hiểu `CATALINA_OPTS`.

Khi điều tra container thật, xem image/entrypoint/command/environment theo quyền được cấp, rồi kiểm tra JVM trong container. `docker inspect` có thể chứa biến môi trường và secret: hạn chế xuất log. Quan sát process/PID thực vẫn là bước quyết định.

## 16. Kubernetes: manifest desired khác với Pod đang chạy

Trong Kubernetes, có ít nhất ba nơi cần xác nhận:

1. **Deployment/StatefulSet template** đang được quản lý mong muốn điều gì?
2. **ReplicaSet/Pod spec hiện hành** có đúng revision và environment không?
3. **Java process** trong Pod thật đã nạp những flags nào?

Ví dụ fragment:

~~~yaml
spec:
  containers:
    - name: tomcat
      image: registry.example.com/orders-tomcat:approved
      env:
        - name: CATALINA_OPTS
          value: "-Xms512m -Xmx1536m -XX:+UseG1GC"
      resources:
        requests:
          memory: "1Gi"
          cpu: "500m"
        limits:
          memory: "3Gi"
          cpu: "2"
~~~

Đây chỉ là **fragment Pod/Deployment**, không phải manifest hoàn chỉnh. Nó yêu cầu `CATALINA_OPTS` và memory limit, nhưng **không chứng minh entrypoint đang dùng biến**.

Lệnh kiểm tra theo quyền của team:

~~~bash
kubectl get pod -n staging
kubectl describe pod -n staging orders-example-pod
kubectl exec -n staging orders-example-pod -c tomcat -- jcmd 1 VM.flags
~~~

`orders-example-pod` và PID 1 chỉ là ví dụ. Trong nhiều container Java là PID 1, nhưng không phải luôn đúng. Nếu có `tini`, shell wrapper hoặc sidecar, phải tìm đúng PID Java. Image JRE tối giản cũng có thể không có `jcmd`; không sửa image production vội chỉ để có tool chẩn đoán.

Pod spec có thể hiển thị dữ liệu environment nhạy cảm, kể cả values được khai báo trực tiếp. Không paste `kubectl describe`/`get -o yaml` đầy đủ vào nơi không được phép.

Sau khi thay Deployment template, Pod cũ có thể vẫn đang chạy nếu rollout chưa hoàn tất hoặc bị chặn readiness. Chỉ coi kết quả PASS khi **các Pod mục tiêu đang phục vụ traffic** có effective flags đúng.

## 17. Windows Tomcat service có đường cấu hình riêng

Trên Windows, Tomcat có thể chạy bằng script `catalina.bat` hoặc dưới dạng Windows Service qua Apache Commons Daemon **procrun**.

Nếu chạy bằng `catalina.bat`, `setenv.bat` có thể là nguồn options. Nhưng khi chạy dưới dạng Windows Service, các Java Options/Java Home/initial–maximum memory có thể được cấu hình trong **service wrapper**.

Ví dụ công cụ GUI thường có tên theo nhánh cài đặt:

~~~text
tomcat10w.exe //ES//Tomcat10
~~~

Đây là cú pháp tham khảo cho một service tên `Tomcat10`; tên executable/service phải khớp cài đặt thực tế. Trong giao diện procrun, có thể kiểm tra JVM path, Java options và các giới hạn memory. Không tự cho rằng `setenv.bat` đang điều khiển service.

Quy trình:

1. Xác định service name và PID Java thực.
2. Kiểm tra procrun configuration/Windows service arguments bằng công cụ quản trị được cấp phép.
3. Kiểm tra JVM đang chạy bằng phương tiện JMX/diagnostics tương thích với cách procrun khởi chạy.
4. Đối chiếu với heap/GC thực tế sau khi restart service có kiểm soát.

Một số chế độ procrun có thể tạo JVM trong process wrapper, nên cách attach và tên process khác so với lệnh `java.exe` thông thường. Không kết luận thiếu JVM chỉ vì `tasklist` không thấy `java.exe`.

## 18. Container memory limit không phải Java heap max

Trong một Pod, bộ nhớ thực tế bao gồm cả Java heap và nhiều vùng native:

~~~text
Pod memory limit = 3 GiB
       |
       +-- Java heap used / committed
       +-- Metaspace / class metadata
       +-- Code cache / JIT compiled code
       +-- Direct / NIO buffers
       +-- Java and native thread stacks
       +-- GC data structures
       +-- JNI / native libraries / malloc
       +-- Memory-mapped files and other allocations
       +-- Other processes in container if present
~~~

`-Xmx` giới hạn **Java heap**, không phải toàn bộ RSS/process memory. Nếu container limit là 3 GiB và đặt `-Xmx3g`, các vùng native có thể làm Pod vượt memory limit dù heap chưa chạm Xmx.

Một budget minh họa:

| Vùng | Dự trù ví dụ |
|---|---:|
| Heap max | 1.75 GiB |
| Metaspace và code cache | 0.30 GiB |
| Direct/native buffers | 0.30 GiB |
| Thread stacks, GC/JNI/native | 0.35 GiB |
| Headroom | 0.30 GiB |
| **Tổng dự tính** | **3.00 GiB** |

Các số trên **không phải baseline**. Native memory phụ thuộc JDK, GC, threads, TLS/NIO/JDBC, workload và libraries. Mục tiêu là thấy rằng cần đo **peak RSS/cgroup usage** và đặt headroom, không chỉ chia 3 GiB theo một tỷ lệ cố định.

Một ứng dụng WebSocket hoặc reverse-proxy backend có nhiều NIO/direct buffers có thể có profile khác ứng dụng xử lý batch object nhiều trên heap.

## 19. JVM có đang nhận diện cgroup limits?

Trên các JDK hiện đại, HotSpot có container-aware ergonomics, thường liên quan flag `UseContainerSupport`. Mức hỗ trợ phụ thuộc **JDK distribution và update version**, nhất là Java 8 có nhiều backport; không nói chung “mọi Java 8 đều hỗ trợ container”.

Kiểm tra trong container đúng process:

~~~bash
jcmd 1 VM.flags -all
jcmd 1 GC.heap_info
~~~

Nếu có `UseContainerSupport`, kiểm tra giá trị hiệu dụng. Trên một số JDK, thông tin container còn có thể được quan sát qua diagnostic command được hỗ trợ như:

~~~bash
jcmd 1 VM.info
~~~

Output và mức thông tin container thay đổi theo JDK; không giả định có một trường giống nhau ở mọi version.

Về phía Linux cgroups, nếu có quyền và file phù hợp:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
~~~

Hai file trên thường liên quan **cgroup v2**; với cgroup v1 đường dẫn/filename khác (ví dụ `memory.limit_in_bytes`). Giá trị `max` trong `memory.max` có nghĩa không đặt hard limit tại cgroup đó; một số môi trường v1 có sentinel rất lớn để thể hiện unlimited.

Đừng tính theo tổng RAM của host nếu JVM đang bị cgroup giới hạn. Đồng thời không mặc định `-XX:+UseContainerSupport` đã nhận đúng quota nếu JDK quá cũ hoặc môi trường không được hỗ trợ; cần kiểm tra effective flags và memory behavior.

## 20. Xmx, Xms, MaxRAMPercentage và MemoryLimit: thứ tự suy luận

Cách suy luận có kiểm chứng:

1. Tìm trên live JVM xem `-Xmx` có được cung cấp tường minh không.
2. Đọc `MaxHeapSize` hiệu dụng.
3. Đọc `InitialHeapSize` hoặc thông tin heap init.
4. Nếu heap được chọn tự động, xem `MaxRAMPercentage`/`InitialRAMPercentage` và `UseContainerSupport` khi có.
5. Kiểm tra container memory limit và active processor count.
6. Đo RSS/container working set dưới workload thực.

Ví dụ:

~~~text
Kubernetes memory limit: 4096 MiB

Desired:
  -XX:MaxRAMPercentage=50
  (no explicit -Xmx)

Observed:
  MaxHeapSize roughly 2 GiB
~~~

Nếu lại thấy:

~~~text
Desired:
  -XX:MaxRAMPercentage=50
  -Xmx3072m

Observed:
  MaxHeapSize roughly 3 GiB
~~~

Đó không phải lỗi bắt buộc: explicit `-Xmx` có thể đã quyết định giới hạn heap. Một flag phần trăm có mặt không đủ để chứng minh nó được dùng để tính heap.

Các tỷ lệ heap cần được điều chỉnh theo native memory, workload và SLO; đừng đặt 100% Pod memory cho Java heap. Với Java có container support, CPU limit và `ActiveProcessorCount` cũng có thể ảnh hưởng số GC/compile threads, vì thế cần kiểm tra CPU cùng memory khi thay Pod resources.

## 21. Metaspace và classloader khi triển khai WAR

Tomcat chứa nhiều classloader:

~~~text
Common classloader
       |
Tomcat container classes
       |
Webapp classloader: orders v1
       |
  classes, JSP, libraries

Redeploy:
Webapp classloader: orders v2
~~~

Metaspace lưu metadata class. Khi một WAR bị redeploy, classloader cũ lý tưởng có thể được GC nếu không còn tham chiếu. Nhưng thread không dừng, static registry, JDBC driver, ThreadLocal, timer hoặc listener không được dọn có thể giữ classloader cũ, khiến metaspace tăng dần.

Một số flags liên quan:

- `MetaspaceSize`: ngưỡng kích hoạt một số GC behavior liên quan metadata, **không phải hard max metaspace**.
- `MaxMetaspaceSize`: giới hạn tối đa metaspace nếu được cấu hình theo JVM.
- `CompressedClassSpaceSize`: giới hạn/vùng liên quan class metadata khi compressed class pointers được dùng.

Nếu đặt `MaxMetaspaceSize` quá thấp, có thể nhận `OutOfMemoryError: Metaspace` dù heap còn nhiều chỗ. Nếu không đặt, metaspace vẫn chịu memory availability của process/container.

Để chẩn đoán, xem classloader metrics, số classes loaded/unloaded, metaspace usage, Tomcat logs và NMT (nếu được bật từ startup). Không vội tăng `-Xmx` để chữa một memory leak nằm ở classloader/metaspace.

## 22. Direct buffers và native memory của NIO/TLS

Tomcat sử dụng NIO connectors, có thể dùng direct buffers và các cấu trúc native cho socket/TLS/transport. JDBC driver, HTTP client và thư viện ngoài cũng có thể phân bổ bộ nhớ không thuộc Java heap.

Một số JVM có flag `MaxDirectMemorySize`, nhưng cách tính default và enforcement có thể phụ thuộc JDK/implementation. Không mặc định direct memory budget bằng một con số cố định chỉ từ `-Xmx`.

Dấu hiệu cần theo dõi:

- RSS hoặc cgroup memory tăng nhưng heap used ổn định.
- NIO/direct buffer metrics tăng theo connection/throughput.
- WebSocket/keep-alive/TLS connections tăng.
- Native memory allocation tăng hoặc direct buffer OOM.
- Worker threads và thread stacks lớn.
- JVM/GC/native structures khác với dự kiến.

Nếu RSS tăng mà heap metrics bình thường, đừng kết luận “heap leak”. Điều tra native allocations, direct buffers, file mappings và memory-accounting đúng phạm vi.

NMT có thể giúp nhìn một phần native memory của JVM, nhưng nó không thể giải thích chính xác **mọi byte RSS hoặc mọi allocation của mọi native library**.

## 23. Thread stacks và Xss: tăng threads có chi phí RAM

Mỗi Java platform thread thường có native stack và metadata. Khi tăng `maxThreads` từ 200 lên 800, memory footprint có thể tăng dù heap max giữ nguyên.

`-Xss` quy định kích thước stack theo cơ chế JVM:

~~~text
-Xss1m
~~~

Đây chỉ là ví dụ. Stack size thích hợp tùy JDK, OS, call depth, thư viện và loại thread. Đặt quá thấp có thể làm `StackOverflowError`; đặt quá cao tăng native memory pressure khi có nhiều threads.

Cần cân nhắc:

- Tomcat Connector/Executor worker threads.
- JDBC/HTTP client/background workers.
- Scheduler threads.
- GC/JIT/compiler threads.
- Native threads do libraries tạo.
- Virtual threads nếu ứng dụng/JDK hỗ trợ: mô hình stack/cost khác platform threads, nhưng không loại bỏ mọi giới hạn concurrency.

Đừng lấy phép tính `number_of_threads × Xss` như một mô hình hoàn chỉnh về process RSS, nhưng dùng nó để nhận ra native memory không miễn phí khi tăng thread count.

## 24. Xác minh GC collector thực tế

Một cấu hình có thể yêu cầu:

~~~text
-XX:+UseG1GC
~~~

hoặc một collector khác tùy JDK được hỗ trợ. Thay vì chỉ đọc flag mong muốn, kiểm tra:

~~~bash
jcmd 12345 VM.flags
jcmd 12345 VM.flags -all
jcmd 12345 GC.heap_info
~~~

Các flags như `UseG1GC`, `UseZGC`, `UseParallelGC`, `UseSerialGC` hoặc collector được chọn theo version cho biết hướng xác minh. Một số collector cũ đã bị loại bỏ hoặc thay đổi tên/behavior giữa các JDK.

Lưu ý:

- Nếu không chọn collector, HotSpot có thể chọn theo ergonomic policy.
- `PrintFlagsFinal` trên JVM mới có thể khác collector của process Tomcat.
- Một JVM khởi động lỗi vì cờ GC không hỗ trợ sẽ không có live process tương ứng để đọc.
- GC collector hiệu dụng cần được xem cùng GC logs, pauses và live metrics; chỉ thấy flag đúng không đủ kết luận GC tuning tốt.
- Khi tăng Pod CPU quota hoặc heap, ergonomic GC threads/behavior có thể thay đổi.

Không chuyển `UseG1GC` sang `UseZGC` chỉ vì đọc thấy collector mới; cần benchmark latency, throughput, native memory và compatibility trên chính workload.

## 25. GC logging: chứng minh JVM có sinh dữ liệu theo cấu hình

Trên JDK 9+ với Unified Logging, một ví dụ:

~~~text
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20m
~~~

Đoạn này chỉ minh họa cú pháp cho HotSpot hỗ trợ Unified Logging; cần xác minh phiên bản, quyền thư mục và rotation policy.

Sau rollout:

1. Kiểm tra PID và effective JVM command line để xác nhận `-Xlog` đã được nạp.
2. Xác nhận file log được tạo đúng `CATALINA_BASE`/volume mong muốn, không phải path khác.
3. Kiểm tra timestamp và dữ liệu GC mới xuất hiện, không nhầm log cũ từ PID trước.
4. Theo dõi GC pause, heap occupancy, allocation và full GC khi có.
5. Bảo vệ log, dung lượng disk và rotation; GC logs có thể tiết lộ topology/memory behavior.

Trên Java 8, GC logging thường dùng một bộ `-XX:+PrintGC...` flags và cách rotation khác; không copy nguyên `-Xlog` từ Java 17 sang Java 8.

Đừng để log file chồng nhau giữa nhiều Tomcat instances, vì một instance có thể truncate/ghi chồng dữ liệu của instance khác. Cần naming/path riêng theo service hoặc instance.

## 26. Native Memory Tracking: phải bật từ lúc khởi động

HotSpot **Native Memory Tracking (NMT)** có thể hỗ trợ phân loại một số native memory do JVM quản lý. NMT thường được kích hoạt bằng startup flag:

~~~text
-XX:NativeMemoryTracking=summary
~~~

hoặc chế độ chi tiết hơn khi cần và đã cân nhắc overhead:

~~~text
-XX:NativeMemoryTracking=detail
~~~

Sau khi JVM chạy với NMT:

~~~bash
jcmd 12345 VM.native_memory summary scale=MB
~~~

Có thể đặt baseline, rồi xem chênh lệch trong cùng một process:

~~~bash
jcmd 12345 VM.native_memory baseline
jcmd 12345 VM.native_memory summary.diff scale=MB
~~~

**Điểm cốt lõi:** Không thể kỳ vọng bật NMT từ một lệnh `jcmd` vào một JVM được khởi động với NMT off rồi lấy được toàn bộ lịch sử allocation. Nếu chưa bật đúng startup option, phải lên kế hoạch restart/rollout để có NMT theo chính sách.

NMT có chi phí theo dõi và giới hạn phạm vi; không nên bật `detail` liên tục trên mọi node nếu chưa đo overhead. Các vùng native do thư viện bên ngoài phân bổ không phải lúc nào cũng được phân loại đầy đủ; NMT committed/reserved cũng không thể so sánh trực tiếp như RSS.

Khi thấy NMT output hợp lý mà container vẫn bị OOM, tiếp tục kiểm tra cgroup accounting, RSS, page cache, memory-mapped files và các process khác trong phạm vi limit.

## 27. JVM OutOfMemoryError khác kernel OOM kill

Cần phân biệt hai loại sự cố hay bị gộp chung thành “Tomcat hết RAM”:

| Tình huống | Nơi phát hiện | Dấu hiệu |
|---|---|---|
| `java.lang.OutOfMemoryError: Java heap space` | JVM | Không cấp phát được Java object trên heap |
| `OutOfMemoryError: Metaspace` | JVM | Không cấp phát được class metadata theo giới hạn |
| `OutOfMemoryError: Direct buffer memory` | Java/NIO | Không đáp ứng được yêu cầu direct buffer theo giới hạn/cơ chế |
| `unable to create native thread` | JVM/OS | Không tạo được native thread do memory, process/thread limit hoặc tài nguyên |
| Container OOMKilled | Kernel/cgroup/orchestrator | Process bị kill khi vượt memory limit theo cơ chế OS |
| Host OOM killer | Kernel | OS giết một process để giải phóng memory ở mức host |

Với Kubernetes, có thể kiểm tra trạng thái container sau khi bị kill:

~~~bash
kubectl describe pod -n staging orders-example-pod
kubectl get pod -n staging orders-example-pod
~~~

Trường `Last State` có thể báo `OOMKilled` cùng exit code phổ biến 137, nhưng **exit code 137 không phải bằng chứng duy nhất**: SIGKILL có thể phát sinh do nhiều nguyên nhân. Cần xem reason/event/cgroup/host logs và timeline.

Ngược lại, JVM ném `OutOfMemoryError` **không nhất thiết** bị kernel OOM kill ngay. Ứng dụng có thể rơi vào trạng thái lỗi, hoặc tiến trình có thể kết thúc tùy JVM flags và cách lỗi được xử lý.

Đừng chỉ tăng `-Xmx` để chữa OOMKilled nếu chính heap đã chiếm gần toàn bộ container limit; có thể làm sự cố xảy ra sớm hơn do native memory không còn headroom.

## 28. Heap dump khi OOM: hữu ích nhưng nhạy cảm

Một số tùy chọn HotSpot thường dùng trong quy trình chẩn đoán:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/lib/tomcat/diagnostics
~~~

Heap dump có thể giúp xác định đối tượng chiếm bộ nhớ, reference chains và dấu hiệu leak. Tuy nhiên:

- Dump có thể rất lớn, cần dung lượng disk/PVC đủ và file permissions an toàn.
- Dump thường chứa object/session/token/PII/credential trong heap. **Đây là artifact cực kỳ nhạy cảm.**
- JVM có thể không có đủ thời gian hoặc tài nguyên để ghi dump khi bị **kernel OOM kill**.
- Một số trường hợp OutOfMemoryError xảy ra ở vùng native hoặc metaspace mà heap dump không giải thích toàn bộ nguyên nhân.
- Cấu hình chỉ có tác dụng nếu đã áp dụng vào đúng JVM trước thời điểm sự cố.

Không thiết lập heap dump path trong thư mục Tomcat webapps, không publish lên URL công khai và không tải lên ticket không được phép. Có chính sách retention, redaction, encryption và quyền truy cập phù hợp.

Các thao tác như `jcmd PID GC.heap_dump` có thể gây pause/IO pressure và lộ dữ liệu. Chỉ chạy trong quy trình incident đã được phê duyệt, có đánh giá rủi ro; không dùng nó như một health check định kỳ.

## 29. Kiểm tra flags chẩn đoán có thực sự bật

Ví dụ cấu hình dự kiến:

~~~text
-Xms512m
-Xmx2048m
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/lib/tomcat/diagnostics
-XX:NativeMemoryTracking=summary
-Xlog:gc*:file=/var/log/tomcat/gc.log:time,uptime,level,tags
~~~

Trước hết đối chiếu Java version: `-Xlog` ở ví dụ áp dụng với các JDK hỗ trợ Unified Logging; không copy vào JDK 8.

Kiểm tra:

~~~bash
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 VM.flags -all
jcmd 12345 VM.native_memory summary scale=MB
~~~

Sau đó kiểm tra **hệ quả quan sát**:

- GC logs có timestamp mới và đúng instance.
- NMT trả dữ liệu chứ không báo tracking disabled.
- Heap dump path tồn tại và có quyền/không nằm ở vị trí công khai.
- MBean/JMX heap max khớp `MaxHeapSize`.
- PID vẫn đang chạy bằng JDK/Tomcat version được phê duyệt.

Không chủ động tạo OOM trên production chỉ để xác minh heap dump flag. Có thể kiểm thử trong lab với giới hạn tài nguyên và dữ liệu giả, sau đó xác nhận runbook hoạt động.

## 30. System properties (-D) khác môi trường OS và Tomcat Context

Java system property:

~~~text
-Dapp.environment=production
-Dfile.encoding=UTF-8
~~~

khác với environment variable:

~~~text
APP_ENVIRONMENT=production
~~~

và khác với Context parameter:

~~~xml
<Context>
    <Parameter name="application.mode"
               value="production"
               override="false" />
</Context>
~~~

Các nguồn có đường truy cập và vòng đời riêng. Một Java system property có thể được đọc qua `System.getProperty(...)`; env var qua `System.getenv(...)`; Context parameter qua cơ chế Servlet/Context.

Để kiểm tra system property từ process có thể dùng:

~~~bash
jcmd 12345 VM.system_properties
~~~

**Cảnh báo:** lệnh này có thể in credential, truststore password, API key hoặc đường dẫn nội bộ. Không đưa output nguyên vẹn vào log/ticket/public chat. Nếu chỉ cần xác minh một property không nhạy cảm, dùng kênh nội bộ có lọc và quyền phù hợp, hoặc một diagnostic endpoint được bảo vệ trả chính xác một giá trị đã được phê duyệt.

Đừng giả định đổi environment variable trong shell **sau khi process đã chạy** sẽ thay `System.getProperty` hoặc các biến môi trường mà JVM đã nạp khi khởi động.

## 31. Dynamic flags: có thể thay đổi một số giá trị, nhưng không phải tất cả

Một số HotSpot VM options có thể được đánh dấu manageable/writeable trong công cụ chẩn đoán. Tuy nhiên:

- Nhiều tùy chọn quan trọng như `-Xmx`, `-Xms`, collector choice và NativeMemoryTracking mode là **startup-time configuration** trong ngữ cảnh thông thường.
- Thay file `setenv.sh` không làm JVM đang chạy tự đổi heap.
- Một số flag quản lý có thể đổi qua HotSpotDiagnosticMXBean, nhưng phải kiểm tra hỗ trợ và quyền theo phiên bản.
- Chỉnh option live không thay thế việc sửa desired configuration; khi restart nó có thể trở lại giá trị cũ.

Nếu phát hiện config drift, quy trình đáng tin cậy là sửa nguồn cấu hình có thẩm quyền, triển khai lại theo canary/rolling, xác minh PID mới và lưu kết quả.

Không chạy thử `jcmd` để thay đổi flags trên production chỉ vì muốn hiểu cú pháp. Trong bài này ưu tiên **diagnostic commands đọc-only**.

## 32. Trường hợp jcmd không attach được

Các lỗi thường gặp:

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| `jcmd: command not found` | Image chỉ có JRE hoặc không có JDK tools | Dùng image/debug tooling phù hợp theo policy |
| Không thấy PID | Khác namespace, user, JVM không hỗ trợ listing | Xác định PID thực và quyền attach |
| Attach permission denied | User khác hoặc policy/hardening hạn chế | Dùng đúng UID và quyền được phép; không mở rộng quyền tùy tiện |
| Attach bị tắt | JVM có option/policy tắt attach mechanism | Dùng JMX/MXBeans/metrics đã chuẩn bị, rollout kế hoạch diagnostics |
| PID đúng nhưng VM.command_line thất bại | JVM/tool version hoặc socket attach bị lỗi | Kiểm tra JDK compatibility, filesystem, security context |
| Process đã restart trong khi đo | PID cũ không còn, metrics bị reset | Lấy PID mới và đối chiếu deployment timestamp |

Một số JVM có `-XX:+DisableAttachMechanism`. Nếu flag này được dùng như hardening, không nên gỡ trên production chỉ để lấy `jcmd`. Có thể chuẩn bị một endpoint/agent giám sát nội bộ được bảo vệ hoặc thu thập dữ liệu cần thiết qua JMX/MXBeans ngay từ đầu.

Nếu chính sách cấm attach, báo rằng **chưa thể chứng minh live effective flags bằng jcmd** và dùng phương pháp được phép khác; không đánh dấu PASS dựa vào mong muốn cấu hình.

## 33. Sai lệch thường gặp giữa Java home ở shell và trong service

Một ví dụ:

~~~text
Interactive shell:
  JAVA_HOME=/opt/jdk-21
  java -version -> 21

Systemd Tomcat service:
  ExecStart uses /opt/jdk-17/bin/java
  Live JVM -> 17
~~~

Điều này có thể ảnh hưởng:

- GC defaults/collectors và các flags hỗ trợ.
- Container-aware ergonomics và memory limit detection.
- Metaspace/NMT/GC logging syntax.
- TLS/ALPN và native libraries.
- Servlet framework/library compatibility.
- Hiệu năng JIT, GC pause và footprint.

Không so sánh `PrintFlagsFinal` từ JDK 21 ở terminal với Tomcat Java 17 rồi kết luận JVM không tôn trọng flag. Hãy truy đúng executable qua PID và lấy `RuntimeMXBean`/`VM.command_line` của tiến trình.

Khi nâng Tomcat hoặc Java, phải đo cả **runtime version đang có hiệu lực** trên từng node, không chỉ version trong Dockerfile/Git.

## 34. Phát hiện drift giữa các replica Tomcat

Một cluster có thể cùng dùng image tag nhưng chạy các revision hoặc resource limits khác nhau:

| Node | Desired heap | Effective heap | JDK | Trạng thái |
|---|---|---|---|---|
| A | 2 GiB | 2 GiB | 17 | Khớp |
| B | 2 GiB | 1 GiB | 17 | Lệch |
| C | 2 GiB | 2 GiB | 21 | JDK khác |
| D | 2 GiB | 2 GiB | 17 | Khớp |

Bảng là dữ liệu giả. Một node lệch có thể gây GC thường xuyên, latency p99 cao hoặc OOM dù các node khác khỏe. Load balancer có thể vô tình dồn traffic vào node có cấu hình khác.

Thu thập metadata an toàn:

- Service/instance ID và deployment revision.
- Java vendor/version; Tomcat version.
- MaxHeapSize, InitialHeapSize, collector hiệu dụng.
- Container memory/CPU limits.
- Process start time và PID.
- Flag NMT/GC logging cần thiết; không ghi toàn bộ JVM args nếu có secret.

Những nhãn này nên có cardinality thấp/kiểm soát. Khi có nhiều replicas, có thể tự động kiểm tra drift trong bước rollout thay vì phát hiện sau sự cố.

## 35. Một quy trình kiểm chứng sau deploy theo từng tầng

~~~text
1. Desired config được phê duyệt
       |
2. Deployment/Service tạo process mới
       |
3. Xác nhận đúng Pod/instance và PID
       |
4. Xác nhận Java executable/version
       |
5. Đọc live VM.command_line / effective VM.flags
       |
6. Đo heap/GC/native/container metrics
       |
7. Kiểm tra readiness và workload smoke test
       |
8. So với policy và ghi kết quả PASS/FAIL
~~~

Các câu hỏi kiểm chứng:

1. PID nào đang nhận request từ backend pool?
2. Process đó khởi động lúc nào và từ revision nào?
3. Flag mong muốn đã được truyền vào chưa?
4. `MaxHeapSize`/`InitialHeapSize`/collector có đúng không?
5. Container memory/CPU limits có phù hợp?
6. Native memory/headroom có đủ cho peak workload?
7. GC logs, NMT hoặc diagnostics có thực sự hoạt động nếu được yêu cầu?
8. Cấu hình trên **mọi replica đang phục vụ traffic** có khớp hay không?

Nếu một bước FAIL, ghi sự khác biệt và xử lý ở nguồn cấu hình. Không đánh dấu rollout thành công chỉ vì HTTP health endpoint trả 200.

## 36. Mẫu bảng kiểm trước/sau khi thay JVM flags

| Hạng mục | Desired | Observed live | Kết luận |
|---|---|---|---|
| Instance/PID | Orders staging | PID và startup time thực | PASS/FAIL |
| Java version | JDK được phê duyệt | VM name/version + binary | PASS/FAIL |
| Xms | 512 MiB | InitialHeapSize/heap init | PASS/FAIL |
| Xmx | 2048 MiB | MaxHeapSize (bytes) | PASS/FAIL |
| Collector | G1 | Effective GC flag / heap info | PASS/FAIL |
| Container memory limit | 3 GiB | Cgroup/Pod limit | PASS/FAIL |
| GC log | Bật, đường dẫn riêng | Có file và entry mới | PASS/FAIL |
| NMT | summary | VM.native_memory trả dữ liệu | PASS/FAIL |
| MaxMetaspaceSize | Theo policy | VM.flags -all khi có | PASS/FAIL |
| RSS/headroom | Dưới budget peak | Process/cgroup metrics | PASS/FAIL |
| Readiness và smoke test | Đạt SLO tối thiểu | Probe và request nghiệp vụ | PASS/FAIL |

Không dùng cột “PASS” chỉ vì đúng tên file. Bằng chứng phải gắn với **live process** và thời điểm sau restart/rollout. Nếu không đủ quyền xác minh, ghi `UNKNOWN` hoặc `BLOCKED` thay vì tự suy đoán.

## 37. Bài thực hành 1: hai instance với Xmx khác nhau

**Mục tiêu:** thấy rõ CATALINA_BASE, startup mechanism và JVM effective flags.

### Chuẩn bị

1. Có hai instance Tomcat trên staging/lab thuộc quyền quản trị.
2. Mỗi instance có CATALINA_BASE và cổng Connector riêng.
3. Dùng cùng Java version, nhưng đặt `-Xmx768m` cho instance A, `-Xmx1536m` cho instance B.
4. Đảm bảo chúng thực sự dùng `catalina.sh run` hoặc wrapper đã biết.
5. Không chạy benchmark tải lớn; chỉ kiểm tra cấu hình.

### Kiểm tra

~~~bash
jcmd -l
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 23456 VM.command_line
jcmd 23456 VM.flags
~~~

Thay `12345`/`23456` bằng PID đã xác minh. Ghi:

- Instance nào có MaxHeapSize gần 768 MiB và 1536 MiB?
- JVM startup command tương ứng chứa flags dự kiến không?
- `jcmd GC.heap_info` cho biết heap used/committed/max ra sao?
- Process start time có mới hơn thời điểm thay `setenv.sh`?
- Nếu chạy `java -XX:+PrintFlagsFinal -version` ở terminal, kết quả khác hai Tomcat thế nào?

Không đặt hai instance chung logs/work/temp hoặc cùng Connector port. Không đưa production secret vào lab.

## 38. Bài thực hành 2: container-aware heap sizing

**Mục tiêu:** phân biệt heap % và explicit Xmx trong một Pod staging.

Hai cấu hình giả định:

~~~text
Case A:
  Pod memory limit = 3 GiB
  -XX:MaxRAMPercentage=50
  no explicit -Xmx

Case B:
  Pod memory limit = 3 GiB
  -XX:MaxRAMPercentage=50
  -Xmx2560m
~~~

Với mỗi Pod:

1. Xác minh JDK distribution/version và khả năng container awareness.
2. Xác minh process PID và các effective flags.
3. Đọc memory limit cgroup và thông tin heap.
4. So sánh MaxHeapSize giữa A và B.
5. Tạo **workload an toàn giới hạn** trên staging và đo heap used, committed, RSS/cgroup usage, GC pauses.
6. Xác nhận còn headroom native memory khi app hoạt động.

Không cố tình OOMKilled một Pod chung của nhóm khác. Không kết luận từ một phép nhân 50% đơn giản nếu JVM có alignment hoặc resource limit khác dự kiến.

## 39. Bài thực hành 3: thay unit nhưng quên restart

**Tình huống giả định:**

~~~text
09:00 Tomcat khởi động với -Xmx1024m
10:00 Ops sửa setenv.sh thành -Xmx2048m
10:01 Ops chạy systemctl daemon-reload
10:02 Dashboard vẫn báo heap max gần 1 GiB
~~~

Câu hỏi: vì sao?

**Phân tích:** `daemon-reload` chỉ nạp lại unit configuration của systemd, không restart JVM đang chạy. Sửa `setenv.sh` không có tác dụng hồi tố. PID cũ vẫn dùng heap max cũ.

Cách kiểm chứng:

1. Xác minh PID/start time.
2. Đọc live `VM.flags` và `GC.heap_info`.
3. Xác minh service khởi chạy qua script đọc `setenv.sh`.
4. Lên lịch rolling restart theo policy nếu cần áp dụng heap mới.
5. Sau restart, kiểm chứng PID mới và MaxHeapSize.
6. Theo dõi p95/p99, GC và RSS; không xem heap max tăng là thành công nếu Pod OOMKilled.

Nếu sau restart vẫn thấy 1 GiB, quay lại nguồn startup thực tế, environment overrides, service wrapper và container limits.

## 40. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm chứng |
|---|---|---|
| `setenv.sh` có Xmx mới nhưng JVM giữ Xmx cũ | Chưa restart hoặc không chạy `catalina.sh` | PID/start time, unit ExecStart, VM.flags |
| `java -version` là 21, Tomcat là 17 | JAVA_HOME/PATH khác service | `/proc/PID/exe`, RuntimeMXBean |
| Cùng image nhưng node B heap nhỏ hơn | Pod revision/env/entrypoint khác | Pod spec, VM.flags theo từng node |
| Có MaxRAMPercentage nhưng heap không theo % | Explicit Xmx hoặc limits khác | VM.command_line, MaxHeapSize, cgroup |
| Container OOMKilled khi heap chưa đầy | Native memory, RSS/cgroup budget | NMT, direct buffers, OS/cgroup metrics |
| `OutOfMemoryError: Metaspace` | Classloader leak hoặc metaspace limit | Classloader/Metaspace, Tomcat logs |
| Direct buffer OOM | NIO/client buffers hoặc direct memory constraints | Buffer metrics, NMT, network workload |
| `unable to create native thread` | Native memory, PID/thread limit | Thread count, OS/cgroup limits |
| GC pause vẫn dài dù G1 đã bật | Heap pressure, allocation hoặc CPU throttling | GC logs, JFR, workload |
| NMT báo disabled | Chưa bật NativeMemoryTracking khi startup | Startup args và NMT flag |
| Heap dump không có sau OOMKilled | Kernel kill không chạy JVM OOM handler | Pod Last State, events, disk/logs |
| JMX heap max khác mong muốn | Đọc nhầm JVM hoặc flag bị override | PID, process name, VM.flags |
| jcmd không tìm được process | Namespace/UID/JDK tool/attach disabled | Pod/user/PID, security policy |
| Java options đúng nhưng ứng dụng lỗi startup | Option không hợp version hoặc non-VM issue | Catalina logs, Java version, stack trace |
| Cùng Xmx nhưng memory footprint khác | GC, direct buffers, metaspace, threads | RSS/NMT/FD/GC metrics |
| Đổi -Xlog nhưng file không xuất hiện | Không restart, sai JDK, quyền/path | PID/flags, GC log path |
| Unit YAML đã đổi nhưng Pod không đổi | Rollout chưa hoàn tất hoặc replica cũ còn | Pod revision, creation timestamp |

Trình tự điều tra nên là **đúng instance → đúng Java executable → đúng startup path → JVM arguments → effective flags → heap/native/container metrics → GC/logs → ứng dụng/dependency**. Không bắt đầu bằng việc tăng Xmx hoặc restart toàn cluster khi chưa xác định nguyên nhân.

## 41. Bảo mật quá trình xác minh cấu hình JVM

Công cụ diagnostics rất hữu ích nhưng cũng có thể làm lộ thông tin:

- Command line có thể chứa `-Ddb.password`, `-Djavax.net.ssl.trustStorePassword` hoặc token.
- `VM.system_properties` có thể xuất toàn bộ system properties, trong đó có secret.
- Environment dumps có thể lộ API keys và secret references.
- Thread dump có thể lộ tên endpoint, query hoặc dữ liệu request.
- Heap dump có thể chứa toàn bộ object session và dữ liệu nhạy cảm trong bộ nhớ.
- JMX remote có thể có quyền gọi operations, không chỉ đọc.
- Metrics labels có thể lộ hostname, environment hoặc user nếu thiết kế thiếu kiểm soát.

Chính sách nên áp dụng:

1. Dùng kênh quản trị nội bộ, tài khoản đúng quyền; không public attach/JMX/diagnostics.
2. Chỉ thu thập những flags/giá trị cần thiết, mask/loại bỏ secrets.
3. Không đưa raw command line, properties hoặc heap dumps vào ticket công khai.
4. Mã hóa, phân quyền, gắn retention và audit cho diagnostic artifacts.
5. Tách monitoring thông thường (heap metrics, GC pause) khỏi diagnostic sâu (heap dump/NMT detail).
6. Khi sửa config drift, sử dụng release workflow có approval và rollback.
7. Không thêm endpoint public có thể chạy `jcmd` hoặc execute commands theo user input.

Cấu hình JVM đúng nhưng kênh quan sát bị phơi bày có thể tạo sự cố bảo mật nghiêm trọng hơn cả lỗi hiệu năng ban đầu.

## 42. Checklist vận hành trước khi đánh dấu cấu hình đã áp dụng

**Danh tính và nguồn startup**

- Xác nhận service, instance, Host/Pod, PID và process start time.
- Xác nhận Java executable, vendor/version và Tomcat version.
- Xác định `catalina.sh`, systemd, procrun, Docker entrypoint hoặc Kubernetes command đang dùng.
- Xác nhận đúng CATALINA_BASE và `setenv.sh`/environment source.
- Không coi file trong repository là bằng chứng live process.

**JVM effective configuration**

- Đọc `VM.command_line` trên đúng JVM khi được phép.
- Đọc `VM.flags`/`VM.flags -all` để xác minh MaxHeapSize, InitialHeapSize, GC collector, metaspace và các flags cần thiết.
- Phân biệt explicit Xmx với MaxRAMPercentage và JVM ergonomic defaults.
- Kiểm tra container awareness, CPU/memory limits và version support.
- Chuẩn hóa đơn vị byte/MiB/GiB khi đối chiếu.
- Đối chiếu JMX/MemoryMXBean heap max để xác minh độc lập.

**Bộ nhớ và ổn định**

- Theo dõi heap used/committed/max, process RSS và cgroup memory usage.
- Kiểm tra metaspace/classloader, direct buffers, thread count và GC.
- Xác nhận GC logging, NMT và heap dump path nếu chính sách yêu cầu.
- Phân biệt JVM OutOfMemoryError với kernel OOMKilled.
- Đảm bảo native memory headroom và capacity của node trong peak/rolling update.
- Không dùng thông số Xmx như giới hạn RSS của process.

**Rollout và bảo mật**

- Thực hiện canary/rolling restart theo chính sách, không thay JVM flags rồi bỏ qua restart.
- Kiểm chứng trên **mọi replica đang nhận traffic**, không chỉ một Pod.
- Ghi desired vs effective vs observed cùng deployment revision.
- Có rollback cho Java options và Pod/container resource limits.
- Không lưu raw JVM args, properties, environment hoặc heap dump vào nơi không được phép.
- Đặt cảnh báo cho config drift, GC pauses, RSS/headroom và lỗi khởi tạo JVM.

## 43. Kết luận

**Cấu hình JVM chỉ thực sự được áp dụng khi tiến trình Java đang phục vụ Tomcat đã nhận và sử dụng nó.** Một dòng `-Xmx` trong `setenv.sh`, một value trong Kubernetes manifest hoặc một `-XX:+UseG1GC` trong Dockerfile chỉ thể hiện **ý định**, không phải bằng chứng runtime.

Quy trình đáng tin cậy là xác định **đúng PID và Java binary**, kiểm tra startup path, đọc `jcmd VM.command_line` và `VM.flags` khi được phép, đối chiếu `MaxHeapSize`/GC với JMX và đánh giá cả **heap, native memory, thread stacks, container limits và GC behavior**. Cuối cùng, sau canary/rolling restart phải xác minh lại trên những replicas đang nhận traffic, bảo vệ dữ liệu diagnostic và có rollback. Nhờ vậy, nhóm vận hành không chỉ biết “đã sửa cấu hình”, mà có thể **chứng minh Tomcat đang chạy với các giới hạn JVM mong muốn và vẫn còn đủ headroom để phục vụ production ổn định**.
