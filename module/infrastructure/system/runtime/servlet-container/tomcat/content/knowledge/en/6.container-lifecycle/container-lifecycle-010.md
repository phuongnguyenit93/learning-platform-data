# Shutdown hook, tín hiệu hệ điều hành và cơ chế dừng bằng script

Một Tomcat instance không nên được dừng bằng cách kết thúc tiến trình Java ngay khi người vận hành muốn ngừng dịch vụ. Trước khi JVM thoát, Tomcat cần dừng nhận công việc mới, dừng các thành phần container, thông báo cho ứng dụng web đóng tài nguyên và giải phóng các kết nối, thread cùng tài nguyên runtime. Nếu tiến trình bị kết thúc cưỡng bức, những bước dọn dẹp này có thể không chạy.

Tomcat hỗ trợ nhiều cách dừng: gửi lệnh qua shutdown port bằng `shutdown.sh`/`shutdown.bat`, yêu cầu JVM dừng bằng tín hiệu hệ điều hành như `SIGTERM`, hoặc dùng service manager của Windows/Linux/container. Java shutdown hook và lifecycle callback của ứng dụng tham gia vào quá trình này ở những phạm vi khác nhau. Hiểu rõ từng cơ chế giúp thiết kế thời gian chờ, xử lý request đang chạy và tránh mất dữ liệu khi deploy hoặc bảo trì.

## 1. Một lần shutdown gồm những giai đoạn nào?

### 1.1. Mục tiêu của graceful shutdown

Graceful shutdown là quá trình dừng dịch vụ có kiểm soát. Một quy trình tốt thường cần:

1. Ngừng đưa request mới tới instance sắp dừng.
2. Cho request đang xử lý có thời gian hoàn thành trong giới hạn đã định.
3. Yêu cầu Tomcat dừng Server và các Service/Connector/Container.
4. Cho ứng dụng thực hiện cleanup: dừng scheduler, executor, consumer, flush dữ liệu và đóng resource.
5. Xác nhận tiến trình Java đã thoát và service manager ghi nhận trạng thái stopped.

Graceful shutdown không có nghĩa Tomcat chờ vô hạn cho mọi request. Hệ thống phải đặt giới hạn thời gian; khi quá hạn, service manager hoặc người vận hành có thể phải kết thúc tiến trình. Vì vậy, thời gian chờ cần phù hợp với thời lượng request dài nhất được hỗ trợ và thời gian cleanup thực tế.

### 1.2. Luồng dừng ở mức kiến trúc

Sơ đồ sau mô tả luồng tổng quát của một Tomcat standalone:

```mermaid
sequenceDiagram
    participant LB as Load balancer
    participant OP as Script / Service manager
    participant S as Tomcat Server
    participant C as Connector và Container
    participant A as Web application
    participant J as JVM

    LB->>LB: Drain instance, ngừng gửi request mới
    OP->>S: Gửi shutdown command hoặc SIGTERM
    alt Shutdown port nhận đúng command
        S-->>OP: Server.await() kết thúc chờ
        S->>C: Catalina yêu cầu dừng Server
    else JVM nhận tín hiệu dừng
        J->>J: Bắt đầu JVM shutdown sequence
        J->>S: Catalina shutdown hook dừng Server nếu cần
    end
    S->>C: Dừng Service, Connector và Container
    C->>A: Dừng Context và thành phần ứng dụng
    A-->>C: Callback cleanup và đóng tài nguyên
    C-->>S: Hoàn tất các bước stop/destroy
    S-->>J: Hoàn tất vòng đời Catalina
    J->>J: JVM kết thúc
```

Đây là sơ đồ giản lược để hiểu các ranh giới. Thứ tự lifecycle nội bộ chi tiết phụ thuộc phiên bản Tomcat và cấu hình thành phần. Điểm quan trọng là shutdown port, JVM shutdown hook và callback của ứng dụng thực hiện công việc ở các lớp khác nhau.

### 1.3. Shutdown toàn Tomcat khác với stop một ứng dụng

Tomcat Manager có thao tác Stop để dừng một Context, tức một web application. Khi đó JVM và các ứng dụng khác vẫn chạy. Ngược lại, `shutdown.sh` hoặc lệnh dừng service yêu cầu dừng toàn bộ Tomcat instance, gồm tất cả Host/Context và Connector thuộc Server đó.

Do đó:

- Dùng lifecycle callback của ứng dụng để xử lý stop/redeploy một Context.
- Dùng shutdown hook của JVM hoặc cơ chế dừng Server để xử lý kết thúc toàn bộ tiến trình Tomcat.
- Không dùng thao tác Stop trên Tomcat Manager để thay thế việc dừng JVM khi cần bảo trì cả instance.

## 2. Shutdown hook của Java là gì?

### 2.1. JVM shutdown sequence

Java cung cấp API `Runtime.addShutdownHook(Thread)` để đăng ký một thread chạy khi JVM bắt đầu quá trình shutdown. Có thể lấy Runtime hiện tại bằng `Runtime.getRuntime()`.

JVM có thể bắt đầu shutdown sequence trong các trường hợp chính:

- Các non-daemon thread kết thúc hết và JVM không còn công việc để chạy.
- Ứng dụng gọi `System.exit()` hoặc `Runtime.exit()`.
- JVM nhận một số sự kiện bên ngoài, chẳng hạn tín hiệu interrupt hoặc tín hiệu hệ điều hành mà JVM xử lý như yêu cầu shutdown.

Khi shutdown sequence bắt đầu, JVM khởi chạy các hook đã đăng ký. Các hook chạy đồng thời; thứ tự khởi chạy không được bảo đảm. Sau khi các hook hoàn tất, JVM mới kết thúc.

### 2.2. Ví dụ đăng ký shutdown hook

Ví dụ sau phù hợp với một chương trình Java độc lập có executor riêng:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class StandaloneWorker {
    private static final ExecutorService executor =
            Executors.newFixedThreadPool(4);

    public static void main(String[] args) {
        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                System.out.println("Stopping background workers...");
                executor.shutdown();
                try {
                    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                        executor.shutdownNow();
                    }
                } catch (InterruptedException ex) {
                    executor.shutdownNow();
                    Thread.currentThread().interrupt();
                }
            }, "worker-shutdown")
        );

        // Khởi động công việc của chương trình độc lập tại đây.
    }
}
```

Hook yêu cầu executor ngừng nhận task mới, chờ tối đa 10 giây cho task đang chạy rồi yêu cầu dừng mạnh hơn. Thời gian này chỉ là ví dụ; cần chọn theo công việc thực tế. `shutdownNow()` gửi interrupt tới các task đang chạy, nhưng không thể bảo đảm task sẽ dừng nếu code bỏ qua interrupt hoặc đang mắc trong một lời gọi không thể ngắt.

### 2.3. Những giới hạn quan trọng của shutdown hook

Shutdown hook chạy ở thời điểm JVM đang kết thúc, nên phải được viết cẩn thận:

- Không dựa vào thứ tự giữa nhiều hook. Các hook có thể chạy đồng thời.
- Tránh deadlock và tránh chờ vô hạn một thread hoặc lock khác.
- Không phụ thuộc mù quáng vào service có thể đã bắt đầu shutdown, ví dụ executor hoặc logging subsystem của thư viện khác.
- Không mở giao diện hoặc yêu cầu người dùng tương tác.
- Giữ công việc cleanup ngắn, có timeout và có log trạng thái.
- Bắt và xử lý exception phù hợp; exception trong một hook không bảo đảm JVM dừng các hook còn lại.

JVM không thể bảo đảm hook chạy nếu tiến trình bị kết thúc cưỡng bức, JVM crash hoặc native process bị terminate trực tiếp. `Runtime.halt()` cũng kết thúc JVM mà không chạy hook. Vì vậy, hook là cơ chế cleanup cho shutdown có kiểm soát, không phải cơ chế bảo đảm dữ liệu luôn được lưu trong mọi tình huống.

## 3. Shutdown hook của Catalina trong Tomcat

### 3.1. Tomcat có hook riêng

Tomcat có lớp `org.apache.catalina.startup.Catalina` để khởi động và dừng Catalina. API của lớp này có `CatalinaShutdownHook`, một shutdown hook thực hiện clean shutdown nếu cần. Điều này giúp Tomcat dọn dẹp Server khi JVM bắt đầu shutdown từ một sự kiện bên ngoài.

Trong luồng startup thông thường, Tomcat đọc `server.xml`, tạo và khởi động Server. Main thread chờ trong `await()` để nhận tín hiệu shutdown. Khi nhận đúng lệnh qua shutdown port, Server dừng và được destroy; sau đó JVM kết thúc.

Hai đường đi thường gặp:

1. **Shutdown command:** `Server.await()` nhận command hợp lệ, trả khỏi trạng thái chờ; Catalina thực hiện stop/destroy Server rồi JVM thoát.
2. **JVM shutdown:** JVM bắt đầu shutdown sequence do tín hiệu hoặc lệnh exit; Catalina shutdown hook gọi quá trình dừng Catalina nếu Server vẫn cần được dừng.

Không nên nhầm Catalina shutdown hook với một hook mà mỗi WAR tự đăng ký. Catalina quản lý vòng đời toàn Tomcat instance; ứng dụng web có lifecycle callback riêng.

### 3.2. Các thành phần được dừng

Khi Server dừng, Tomcat điều phối việc dừng các Service và các thành phần con. Ở mức vận hành, cần quan tâm:

- **Connector:** ngừng phục vụ kết nối mới và giải phóng endpoint/protocol handler.
- **Engine/Host/Context:** dừng các container và ứng dụng thuộc instance.
- **Servlet/filter/listener:** chạy lifecycle callback theo Servlet specification và cấu hình ứng dụng.
- **Session manager:** dừng quản lý session và thực hiện các hành vi lưu/cleanup được cấu hình.
- **JNDI/DataSource:** giải phóng resource do container quản lý theo lifecycle của Context/Server.
- **Executor và utility thread:** dừng các thread do Tomcat quản lý; ứng dụng vẫn phải dọn thread do chính nó tạo.

Đừng giả định Tomcat có thể đóng mọi thread do ứng dụng hoặc thư viện bên thứ ba tạo. Nếu ứng dụng tự tạo scheduler, thread pool, consumer hoặc socket, ứng dụng phải tự quản lý vòng đời của chúng.

## 4. Tín hiệu hệ điều hành và cách JVM phản ứng

### 4.1. Các tín hiệu thường gặp trên Linux/Unix

| Signal | Ý nghĩa vận hành | Tác động thường thấy với JVM HotSpot |
|---|---|---|
| `SIGTERM` | Yêu cầu tiến trình kết thúc có kiểm soát | Bắt đầu JVM shutdown sequence và chạy shutdown hook nếu JVM đang xử lý signal bình thường |
| `SIGINT` | Interrupt, thường đến từ `Ctrl+C` trong terminal | Có thể bắt đầu JVM shutdown sequence và chạy hook |
| `SIGHUP` | Hangup; thường gắn với terminal/session hoặc quản lý tiến trình | JDK có thể dùng signal này để kích hoạt shutdown hook; không nên mặc định dùng nó như lệnh reload Tomcat |
| `SIGQUIT` (`kill -3`) | Yêu cầu dump thông tin thread | HotSpot thường ghi thread dump ra standard error; không phải lệnh shutdown thông thường |
| `SIGKILL` (`kill -9`) | Kết thúc tiến trình ngay lập tức | JVM không thể xử lý signal; shutdown hook không chạy |
| `SIGSTOP` | Tạm dừng tiến trình | Tiến trình bị dừng lập lịch; không chạy cleanup và không thoát |

Các signal JVM xử lý có thể phụ thuộc hệ điều hành, phiên bản JDK và tùy chọn runtime. Đặc biệt, tùy chọn `-Xrs` giảm việc JVM sử dụng signal của hệ điều hành; khi bật, shutdown hook có thể không chạy khi nhận `SIGTERM`, `SIGINT`, `SIGHUP` hoặc `SIGQUIT` theo mapping thông thường của JDK. Chỉ dùng `-Xrs` khi đã hiểu tác động tới vận hành và có cơ chế dừng khác được kiểm thử.

### 4.2. `SIGTERM` và `SIGKILL` khác nhau thế nào?

`SIGTERM` là yêu cầu kết thúc. JVM có cơ hội bắt đầu shutdown sequence, chạy Catalina hook và cleanup của ứng dụng. `SIGKILL` là lệnh kết thúc cưỡng bức ở cấp kernel; tiến trình không thể bắt hoặc bỏ qua nó.

Ví dụ:

```bash
# Gửi yêu cầu dừng tới đúng PID Tomcat
kill -TERM "$TOMCAT_PID"

# Chỉ dùng khi tiến trình bị treo và đã hết thời gian xử lý
kill -KILL "$TOMCAT_PID"
```

Không dùng `kill -9` ngay từ đầu. Nó có thể làm mất log buffer chưa flush, task đang xử lý, trạng thái session chưa lưu hoặc giao dịch ứng dụng chưa hoàn tất. Nếu tiến trình bị `SIGKILL`, database vẫn có thể rollback transaction chưa commit, nhưng file, message hoặc hệ thống ngoài đã thay đổi có thể cần quy trình phục hồi riêng.

### 4.3. Thread dump không phải shutdown

Trên HotSpot, `SIGQUIT` thường được dùng để ghi thread dump. Ví dụ:

```bash
kill -QUIT "$TOMCAT_PID"
```

Lệnh này yêu cầu JVM xuất thông tin thread để chẩn đoán; nó không phải cách dừng Tomcat. Khi shutdown bị treo, thread dump có thể giúp phát hiện thread đang chờ JDBC, deadlock, executor không kết thúc hoặc task giữ lock.

Trên các JDK hỗ trợ attach, có thể dùng:

```bash
jcmd "$TOMCAT_PID" Thread.print
```

Trên Windows, `Ctrl+Break` trong console Java thường có tác dụng yêu cầu thread dump. Có thể dùng `jcmd <pid> Thread.print` nếu công cụ JDK và quyền attach cho phép.

### 4.4. Tín hiệu trên Windows

Windows không dùng POSIX signal theo cùng cách Linux. Với Tomcat chạy trong console, sự kiện `Ctrl+C` có thể yêu cầu JVM shutdown. Khi Tomcat chạy dưới dạng Windows service, Service Control Manager gửi yêu cầu stop tới service wrapper; wrapper chịu trách nhiệm điều phối việc dừng JVM/Tomcat.

`taskkill /F` sử dụng cơ chế terminate process cưỡng bức. Không nên dùng lệnh này như thao tác stop thông thường vì JVM có thể không chạy shutdown hook. Ưu tiên dừng qua Services, `sc stop` hoặc công cụ service tương ứng.

## 5. Shutdown port trong `server.xml`

### 5.1. Cách shutdown port hoạt động

Trong cấu hình Server, Tomcat có thể mở một TCP socket để chờ shutdown command. Khi nhận dòng lệnh trùng với giá trị `shutdown` được cấu hình, Server kết thúc việc chờ trong `await()` và khởi động quá trình dừng.

Ví dụ cấu hình thường thấy:

```xml
<Server
    port="8005"
    address="127.0.0.1"
    shutdown="CHANGE_THIS_TO_A_LONG_RANDOM_COMMAND">

    <!-- Service và các thành phần Tomcat nằm bên trong -->

</Server>
```

Các thuộc tính:

- `port`: cổng TCP nhận shutdown command; cấu hình mặc định thường thấy trong distribution là `8005`.
- `address`: địa chỉ bind cho socket shutdown. Nếu bỏ qua, tài liệu Tomcat quy định mặc định là `localhost`.
- `shutdown`: chuỗi command phải nhận đúng để yêu cầu dừng Server.
- `portOffset`: có thể cộng offset vào port khi chạy nhiều instance theo cấu hình phù hợp.

Đây không phải HTTP endpoint và không phải cổng quản trị web. Script stop của Tomcat mở kết nối tới socket này và gửi shutdown command.

### 5.2. Bảo vệ shutdown port

Người có thể gửi đúng shutdown command có thể yêu cầu dừng toàn bộ Tomcat instance. Vì vậy:

- Bind socket vào loopback nếu script/service chạy trên cùng máy.
- Không expose shutdown port ra Internet hoặc mạng người dùng.
- Dùng shutdown command đủ mạnh, khó đoán; không giữ chuỗi mặc định trong môi trường production.
- Giới hạn quyền đọc `server.xml` và backup cấu hình vì file này chứa command.
- Dùng firewall và network policy để chặn truy cập không cần thiết.
- Không log shutdown command.

Tomcat Security Considerations khuyến nghị đặt password mạnh nếu shutdown port chưa bị vô hiệu hóa. Shutdown command không thay thế xác thực quản trị của ứng dụng; đây là cơ chế điều khiển cấp tiến trình.

### 5.3. Vô hiệu hóa shutdown port

Có thể đặt:

```xml
<Server port="-1" shutdown="SHUTDOWN">
    <!-- ... -->
</Server>
```

`port="-1"` vô hiệu hóa shutdown port. Tài liệu Tomcat nêu cách này phù hợp khi Tomcat được khởi chạy bằng Apache Commons Daemon, ví dụ Windows service hoặc `jsvc` trên Unix. Tuy nhiên, khi dùng các shell script tiêu chuẩn `shutdown.sh`/`shutdown.bat` hoặc `catalina.sh`/`catalina.bat`, script không thể sử dụng đường shutdown command thông thường để dừng Tomcat gracefully.

Nếu chọn tắt shutdown port, cần xác định rõ service manager sẽ dừng JVM bằng cách nào. Ví dụ, systemd có thể gửi `SIGTERM` tới tiến trình Java chính để JVM chạy Catalina shutdown hook, nếu runtime không vô hiệu hóa xử lý signal. Phải kiểm thử đường dừng đó trong đúng phiên bản JDK và Tomcat.

## 6. Dừng Tomcat bằng script

### 6.1. Khởi động và dừng bằng script trên Linux

Các script thường nằm trong `$CATALINA_HOME/bin`:

```bash
# Chạy Tomcat ở background theo cơ chế startup script
"$CATALINA_HOME/bin/startup.sh"

# Yêu cầu Tomcat dừng qua shutdown port
"$CATALINA_HOME/bin/shutdown.sh"

# Cách gọi tương đương qua catalina.sh
"$CATALINA_HOME/bin/catalina.sh" stop
```

`startup.sh` và `shutdown.sh` là script tiện ích gọi `catalina.sh`. Lệnh stop chuẩn khởi chạy một tiến trình Bootstrap riêng để gửi shutdown command tới Server đang chạy. Nó không chỉ đơn giản gửi `kill` tới mọi tiến trình Java trên máy.

### 6.2. Đặt `CATALINA_PID` để theo dõi tiến trình

Trên Unix, có thể đặt `CATALINA_PID` để script ghi PID của tiến trình Tomcat và dùng PID đó để theo dõi quá trình dừng. Ví dụ trong `setenv.sh`:

```bash
CATALINA_PID="$CATALINA_BASE/temp/tomcat.pid"
export CATALINA_PID
```

Đảm bảo tài khoản chạy Tomcat có quyền tạo, ghi và xóa file PID. Thư mục chứa PID phải tồn tại và không được đặt ở nơi người dùng không tin cậy có thể sửa nội dung.

Có thể chỉ định thời gian chờ:

```bash
# Chờ tối đa 30 giây cho tiến trình kết thúc
"$CATALINA_HOME/bin/catalina.sh" stop 30
```

Theo hướng dẫn của script, tùy chọn chờ theo thời gian và `-force` yêu cầu `CATALINA_PID` được thiết lập. Giá trị chờ mặc định thường là 5 giây nếu không chỉ định số giây.

### 6.3. Hiểu rõ `-force`

Có thể gọi:

```bash
"$CATALINA_HOME/bin/catalina.sh" stop 30 -force
```

Script sẽ yêu cầu Tomcat dừng và chờ theo thời gian đã đặt. Nếu tiến trình vẫn còn, tùy chọn `-force` có thể dùng `SIGKILL` (`kill -9`) để kết thúc PID được ghi trong `CATALINA_PID`. Đây là dừng cưỡng bức; shutdown hook và cleanup của ứng dụng không được bảo đảm chạy.

Chỉ dùng `-force` sau khi:

1. Xác nhận PID file trỏ tới đúng tiến trình Tomcat.
2. Kiểm tra log để tìm nguyên nhân dừng bị treo.
3. Nếu có thể, thu thập thread dump và thông tin cần thiết cho điều tra.
4. Đã hết thời gian graceful shutdown theo chính sách vận hành.

Không đặt `CATALINA_PID` trỏ tới file dùng chung hoặc PID file của instance khác. Nếu PID file cũ còn tồn tại, xác minh process và command line trước khi xóa; không xóa mù quáng vì PID có thể đã được hệ điều hành cấp cho tiến trình khác.

### 6.4. Dừng bằng script trên Windows

Trong Command Prompt:

```bat
%CATALINA_HOME%\bin\startup.bat
%CATALINA_HOME%\bin\shutdown.bat
```

`shutdown.bat` gửi shutdown command tới Server qua shutdown port theo cấu hình `server.xml`. Nếu Tomcat được cài dưới dạng Windows service, nên dùng Service Control Manager hoặc công cụ quản trị service đã cài đặt:

```bat
sc stop Tomcat11
```

`Tomcat11` chỉ là tên service minh họa; dùng đúng tên đã đăng ký trên máy. Chờ service chuyển sang trạng thái `STOPPED` và kiểm tra log trước khi xác nhận bảo trì hoàn tất.

Không dùng `taskkill /F /IM java.exe` vì lệnh đó có thể kết thúc nhiều ứng dụng Java khác trên cùng máy và không chạy cleanup bình thường. Nếu cần kết thúc cưỡng bức, xác định đúng PID và tuân thủ quy trình incident/operations.

## 7. Dừng Tomcat bằng service manager và container runtime

### 7.1. systemd trên Linux

Với systemd, một cách triển khai dễ theo dõi là chạy Tomcat ở foreground bằng `catalina.sh run`, để systemd quản lý trực tiếp tiến trình Java chính.

Ví dụ unit tối giản:

```ini
[Unit]
Description=Apache Tomcat
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat
ExecStart=/opt/tomcat/bin/catalina.sh run
KillSignal=SIGTERM
TimeoutStopSec=90s
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Đây là ví dụ cần điều chỉnh theo thư mục, quyền, JDK và chính sách triển khai thực tế. Khi `systemctl stop tomcat` được gọi, systemd gửi `SIGTERM` theo cấu hình `KillSignal`. JVM có thể chạy shutdown hook của Catalina để dừng Tomcat. Nếu tiến trình không kết thúc trong `TimeoutStopSec`, systemd có thể gửi `SIGKILL` theo chính sách kill của unit.

Các lệnh vận hành thường dùng:

```bash
sudo systemctl stop tomcat
sudo systemctl status tomcat
sudo journalctl -u tomcat --since "10 minutes ago"
```

Không cấu hình timeout quá ngắn so với request đang chạy và cleanup của ứng dụng. Cũng không đặt timeout vô hạn vì sẽ khiến hệ thống triển khai/bảo trì bị treo khi ứng dụng không thể dừng.

### 7.2. Docker

Trong container, nên chạy Tomcat ở foreground để tiến trình Java nhận tín hiệu từ runtime. Ví dụ Dockerfile:

```dockerfile
ENTRYPOINT ["/opt/tomcat/bin/catalina.sh", "run"]
```

Dạng exec-form giúp tránh một shell trung gian giữ vai trò PID 1 mà không chuyển tiếp tín hiệu đúng cách. Nếu dùng wrapper script riêng, kết thúc wrapper bằng `exec` để thay thế shell bằng tiến trình Tomcat.

Khi gọi `docker stop`, Docker gửi tín hiệu dừng (mặc định là `SIGTERM`, trừ khi được cấu hình khác) và chờ trong khoảng grace period; nếu tiến trình chưa thoát, runtime gửi `SIGKILL`. Có thể cấu hình thời gian chờ phù hợp với ứng dụng. Không dựa vào việc container bị xóa để thực hiện cleanup.

### 7.3. Kubernetes

Khi Pod bị terminate, Kubernetes thực hiện quy trình kết thúc container có thời hạn:

1. Nếu có `preStop` hook, kubelet thực hiện hook đó.
2. Container runtime gửi tín hiệu dừng tới tiến trình chính trong container, thường là `SIGTERM`.
3. Ứng dụng có thời gian kết thúc trong `terminationGracePeriodSeconds`.
4. Khi hết thời gian, tiến trình chưa thoát có thể bị `SIGKILL`.

Thời gian chạy `preStop` cũng nằm trong thời gian grace period của Pod. Vì vậy, cần tính tổng thời gian drain, preStop và Tomcat cleanup khi đặt `terminationGracePeriodSeconds`. Nếu có nhiều replica, readiness probe và cơ chế load balancer/service routing phải ngừng đưa traffic tới Pod sắp dừng.

Không dùng `preStop` để ngủ một khoảng thời gian tùy ý thay cho readiness/drain có chủ đích. Cần bảo đảm traffic thực sự được chuyển đi và request đang chạy có đủ thời gian hoàn thành.

## 8. Cleanup của ứng dụng web khi Context dừng

### 8.1. Dùng Servlet lifecycle callback

Một WAR chạy trong Tomcat không sở hữu JVM. Vì vậy, shutdown hook cấp JVM không phải lifecycle callback phù hợp cho mỗi ứng dụng web. Khi Context bị stop hoặc redeploy, JVM vẫn tiếp tục chạy và shutdown hook của JVM không được gọi.

Để cleanup tài nguyên của ứng dụng, dùng `ServletContextListener.contextDestroyed()` hoặc cơ chế lifecycle tương ứng của framework. Ví dụ với Jakarta Servlet API:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public class ApplicationLifecycle implements ServletContextListener {
    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(2);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (executor == null) {
            return;
        }

        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Ví dụ cho thấy vị trí đặt cleanup; executor phải được khởi tạo và lưu đúng cách trong ứng dụng thật. Nếu framework đã quản lý lifecycle của executor, hãy dùng cơ chế shutdown của framework để tránh dừng cùng một resource hai lần.

### 8.2. Những tài nguyên ứng dụng phải tự dọn

Trong `contextDestroyed()` hoặc lifecycle callback của framework, xem xét:

- `ExecutorService`, `ScheduledExecutorService` và thread do ứng dụng tạo.
- Scheduler, timer, background worker và message consumer.
- JDBC pool hoặc client pool do ứng dụng tự tạo thay vì container quản lý.
- Watcher, file handle, socket, HTTP client và subscription tới hệ thống ngoài.
- Listener đăng ký vào JVM-wide hoặc thư viện dùng chung.
- ThreadLocal, static cache và reference giữ classloader của ứng dụng.
- Buffer hoặc dữ liệu cần flush có giới hạn thời gian.

Mỗi tác vụ cleanup cần có timeout và xử lý interrupt. Không chờ một scheduler vô hạn nếu task bị treo ở database hoặc dịch vụ ngoài. Log kết quả cleanup nhưng không ghi token, password hay dữ liệu nhạy cảm.

### 8.3. Vì sao đăng ký shutdown hook trong WAR dễ gây rò rỉ?

Khi một class của WAR đăng ký thread làm JVM shutdown hook, thread đó có thể giữ reference tới classloader của ứng dụng. Nếu Context bị redeploy nhưng hook không được gỡ bỏ, classloader cũ có thể tiếp tục tồn tại trong JVM. Khi redeploy nhiều lần, điều này có thể gây classloader leak và tăng bộ nhớ.

Ngoài ra, hook chỉ chạy khi JVM kết thúc, nên nó không giúp cleanup khi chỉ stop/reload Context. Nếu hook còn được đăng ký và cố gắng truy cập Spring context, logging hoặc executor đã bị dừng, quá trình shutdown có thể gặp lỗi hoặc deadlock.

Đối với ứng dụng web:

- Ưu tiên `ServletContextListener`, lifecycle bean hoặc callback của framework.
- Chỉ đăng ký JVM shutdown hook khi thực sự quản lý một tiến trình Java độc lập.
- Nếu thư viện buộc phải đăng ký hook, phải có cơ chế gỡ đăng ký trong lifecycle stop và kiểm tra tình huống JVM đã bắt đầu shutdown.
- Không tạo thread không daemon vô hạn và không dựa vào JVM shutdown để đóng tài nguyên quan trọng.

## 9. Drain traffic và xử lý request đang chạy

### 9.1. Shutdown port không thay thế load balancer drain

Shutdown command yêu cầu Tomcat dừng Server. Nó không tự cập nhật trạng thái backend trong load balancer, service registry hoặc DNS. Nếu instance vẫn được nhận traffic trong lúc shutdown, client có thể gặp lỗi kết nối hoặc request bị ngắt.

Với hệ thống có nhiều instance, nên:

1. Đánh dấu instance không nhận traffic mới hoặc đưa vào chế độ drain ở load balancer.
2. Chờ health/readiness và connection state phản ánh instance không còn nhận request mới.
3. Theo dõi request đang xử lý, async request, WebSocket và tác vụ nền.
4. Gửi shutdown command hoặc tín hiệu dừng.
5. Xác nhận tiến trình đã thoát và các replica còn lại đáp ứng tải.

Với hệ thống chỉ có một instance, cần thông báo cửa sổ bảo trì và chuẩn bị phương án xử lý request của người dùng.

### 9.2. Request dài và asynchronous processing

Một request có thể chạy lâu hơn thời gian dừng mặc định, ví dụ export báo cáo, upload/download lớn, xử lý batch hoặc request sử dụng Servlet asynchronous API. Cần phân biệt:

- Request đồng bộ đang chạy trong request thread.
- Async context còn hoạt động sau khi servlet thread ban đầu trả về.
- WebSocket connection còn mở.
- Background task không gắn trực tiếp với request.

Đặt timeout shutdown theo thời gian tối đa đã cam kết cho các công việc này. Với task không thể hoàn thành trong thời gian drain, cần có cơ chế checkpoint, retry hoặc đưa công việc vào queue để instance khác tiếp tục.

### 9.3. Session và dữ liệu chưa lưu

Kết thúc Tomcat có thể làm mất session chỉ lưu trong bộ nhớ của instance. Nếu ứng dụng yêu cầu session tồn tại qua restart hoặc chuyển instance, cần cấu hình persistence/replication hoặc lưu trạng thái vào kho dùng chung phù hợp.

Không nên coi việc Tomcat dừng graceful là bảo đảm mọi dữ liệu nghiệp vụ đã được commit. Ứng dụng phải quản lý transaction, idempotency, retry và flush dữ liệu theo quy tắc nghiệp vụ.

## 10. Chẩn đoán khi Tomcat không dừng

### 10.1. Kiểm tra shutdown command

Nếu `shutdown.sh` không dừng được Tomcat, kiểm tra:

- `Server.port` có phải `-1` không?
- Script có đang dùng đúng `CATALINA_HOME` và `CATALINA_BASE` của instance không?
- `address` có cho phép kết nối từ máy đang chạy script không?
- Port shutdown có bị chiếm hoặc bị firewall chặn không?
- `shutdown` command trong `server.xml` có khớp cấu hình Tomcat đang chạy không?
- PID file có trỏ đúng tiến trình và tài khoản chạy script có quyền không?

Không mở shutdown port ra mạng rộng chỉ để sửa lỗi kết nối script. Hãy kiểm tra cấu hình bind và chạy lệnh stop trên đúng host/instance.

### 10.2. Kiểm tra tiến trình và log

Trên Linux:

```bash
systemctl status tomcat
ps -ef | grep '[o]rg.apache.catalina.startup.Bootstrap'
tail -n 200 "$CATALINA_BASE/logs/catalina.out"
```

Nếu dùng PID file:

```bash
cat "$CATALINA_PID"
ps -p "$(cat "$CATALINA_PID")" -o pid=,stat=,args=
```

Xác nhận command line thuộc đúng Tomcat instance. Tránh dùng `pkill java` hoặc `killall java` vì có thể kết thúc ứng dụng Java khác trên cùng máy.

### 10.3. Thu thập thread dump khi shutdown bị treo

Nếu Tomcat vẫn còn sống sau yêu cầu stop:

```bash
kill -QUIT "$TOMCAT_PID"
```

Hoặc:

```bash
jcmd "$TOMCAT_PID" Thread.print
```

Đọc thread dump để tìm:

- Thread đang chờ lock hoặc deadlock.
- Executor không kết thúc vì task không phản hồi interrupt.
- Thread đang chờ kết nối database hoặc HTTP client.
- Background scheduler còn hoạt động.
- Thread của ứng dụng giữ classloader sau redeploy.
- Hook hoặc callback cleanup chờ một service đã bị dừng.

Thread dump cần được thu thập trước khi dùng force kill nếu tình huống cho phép. Nó giúp phân biệt shutdown chậm do công việc hợp lệ với shutdown bị treo do lỗi.

### 10.4. Các nguyên nhân thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `shutdown.sh` báo không kết nối được | Sai port/address, shutdown port bị disable hoặc sai instance | Đối chiếu `server.xml`, `CATALINA_BASE` và port đang listen |
| Script gửi lệnh nhưng tiến trình vẫn chạy | Cleanup kéo dài hoặc thread không dừng | Kiểm tra Catalina log, thread dump và timeout |
| Service manager gửi TERM rồi hết timeout | JVM hook không hoàn tất hoặc bị vô hiệu hóa | Kiểm tra `-Xrs`, hook, lifecycle listener và service timeout |
| Tomcat dừng Context nhưng JVM không thoát | Non-daemon thread hoặc tài nguyên ngoài Tomcat còn sống | Kiểm tra thread do ứng dụng/thư viện tạo và executor |
| Redeploy nhiều lần làm tăng heap | Shutdown hook hoặc thread giữ classloader cũ | Kiểm tra thread, ThreadLocal, static reference và listener |
| Stop làm request đang chạy lỗi | Không drain traffic hoặc grace period quá ngắn | Kiểm tra load balancer, request duration và termination timeout |
| Dùng `-force` xong dữ liệu chưa flush | JVM bị SIGKILL trước cleanup | Xem log trước force kill, phục hồi transaction và đối soát dữ liệu |

## 11. Quy trình thực hành dừng Tomcat an toàn

Giả sử một cụm có hai Tomcat instance phía sau load balancer. Cần dừng instance A để cập nhật cấu hình.

**Bước 1 — Xác minh instance.** Ghi nhận PID, phiên bản Tomcat, `CATALINA_BASE`, Connector và trạng thái health check. Xác định cơ chế quản lý là script, systemd, Windows service hay container runtime.

**Bước 2 — Drain traffic.** Đưa instance A ra khỏi pool hoặc bật chế độ drain. Xác nhận instance B vẫn đủ khả năng phục vụ tải và A không nhận request mới.

**Bước 3 — Chờ công việc đang chạy.** Theo dõi request đang xử lý, async request, WebSocket, queue consumer và batch job. Chờ trong giới hạn đã đặt; các task dài cần checkpoint/retry theo thiết kế ứng dụng.

**Bước 4 — Yêu cầu dừng graceful.** Với script-managed Tomcat, dùng `shutdown.sh` hoặc `catalina.sh stop 30`. Với systemd, dùng `systemctl stop tomcat-a`. Với container, dùng runtime orchestration để gửi tín hiệu dừng.

**Bước 5 — Quan sát cleanup.** Theo dõi Catalina log, log ứng dụng và service manager. Xác nhận listener cleanup đã chạy, DataSource/executor được đóng và tiến trình Java thoát.

**Bước 6 — Xử lý timeout.** Nếu quá thời gian, thu thập thread dump, xác định nguyên nhân và chỉ dùng force kill theo quy trình vận hành khi đã quyết định chấp nhận tác động.

**Bước 7 — Khởi động và xác minh.** Khởi động instance A, kiểm tra startup log, Context, JNDI, health check và metric. Chỉ đưa A trở lại load balancer sau khi sẵn sàng.

**Bước 8 — Lặp lại với instance tiếp theo.** Không dừng đồng thời mọi replica nếu hệ thống cần duy trì khả năng phục vụ.

## 12. Những điểm cần nhớ

- Graceful shutdown là dừng có kiểm soát, có thời gian chờ hữu hạn và có xác nhận tiến trình đã thoát.
- Java shutdown hook chạy khi JVM bắt đầu shutdown sequence; các hook chạy đồng thời, không có thứ tự bảo đảm và phải hoàn tất nhanh.
- Tomcat có Catalina shutdown hook để dừng Server nếu JVM shutdown từ bên ngoài; `Server.await()` nhận shutdown command qua shutdown port.
- `shutdown.sh`/`shutdown.bat` dùng shutdown port; `port="-1"` vô hiệu hóa socket và không tương thích với đường stop graceful thông thường của shell scripts.
- `SIGTERM` thường cho JVM cơ hội chạy shutdown hook; `SIGKILL`/`taskkill /F` kết thúc cưỡng bức và bỏ qua cleanup.
- `SIGQUIT` (`kill -3`) thường tạo thread dump trên HotSpot; nó không phải lệnh shutdown.
- Ứng dụng web nên dùng `ServletContextListener.contextDestroyed()` hoặc lifecycle callback của framework để cleanup khi Context stop/redeploy.
- Không đăng ký JVM shutdown hook tùy tiện trong WAR vì hook có thể giữ classloader cũ và không chạy khi chỉ redeploy Context.
- Shutdown port phải bind nội bộ, dùng command mạnh và không được expose ra mạng không tin cậy.
- Drain traffic tại load balancer, đặt grace period phù hợp, theo dõi log/thread dump và chỉ force kill khi cần thiết.

## Tài liệu tham chiếu chính thức

- [Apache Tomcat 11 Architecture — Startup and Shutdown](https://tomcat.apache.org/tomcat-11.0-doc/architecture/startup.html)
- [Apache Tomcat 11 Configuration Reference — Server Component](https://tomcat.apache.org/tomcat-11.0-doc/config/server.html)
- [Apache Tomcat 11 API — Catalina](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/startup/Catalina.html)
- [Apache Tomcat 11 API — Server](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/Server.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Java SE 17 API — Runtime and Shutdown Hooks](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html)
- [Oracle JDK 17 — Handle Signals and Exceptions](https://docs.oracle.com/en/java/javase/17/troubleshoot/handle-signals-and-exceptions.html)
