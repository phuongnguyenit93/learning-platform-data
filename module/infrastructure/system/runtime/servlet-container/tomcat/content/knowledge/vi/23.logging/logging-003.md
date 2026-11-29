# Console output, catalina.out và khác biệt theo cách chạy

Một lỗi startup Tomcat có thể xuất hiện trong `catalina.out` khi khởi động bằng `startup.sh`, trong `journalctl` khi chạy bằng systemd, trong `docker logs` khi chạy container, hoặc trong một file `*-stderr.YYYY-MM-DD.log` khi Tomcat được cài dưới dạng Windows Service. Trong khi đó, cùng lỗi ấy có thể **đồng thời** được JULI ghi vào `catalina.YYYY-MM-DD.log`. Nếu không phân biệt luồng đầu ra của tiến trình với cơ chế logging, người vận hành dễ tìm nhầm file, tưởng log bị mất, lưu hai bản giống nhau hoặc thiết lập rotation sai khiến ổ đĩa đầy.

Đối với Apache Tomcat, **console output không đồng nghĩa với `catalina.out`**, và **`catalina.out` không đồng nghĩa với file log `catalina.YYYY-MM-DD.log`**. Console output là nội dung đi qua stdout/stderr của tiến trình JVM. `catalina.out` chỉ là một **đích nhận** hai stream đó trong một chế độ chạy trên Unix. Các JULI Handler, ứng dụng web, AccessLogValve và runtime JVM có những đường xuất log riêng, có thể cùng đổ về một stream hoặc nhiều file.

Bài học thuộc chương **Nhật ký** trong module Apache Tomcat (servlet container cho ứng dụng Java), giải thích nguồn phát log, các đường đi và hành vi theo `catalina.sh run`/`start`, systemd, Docker/Kubernetes, Windows Service và IDE. Cuối bài có cấu hình mẫu, cách tránh log trùng, quản lý `catalina.out` khi file lớn, bảng xử lý sự cố và quy trình kiểm thử log trên môi trường thử nghiệm. Các chi tiết mặc định tham chiếu Tomcat 11; với distro package hoặc launcher tùy chỉnh, phải kiểm tra cấu hình **đang thực sự chạy** thay vì suy luận từ tên file.

## 1. Mô hình nền tảng: nguồn log, handler và nơi thu nhận

Một message được tạo ở tầng nào và được gửi qua cơ chế nào? Có bốn nguồn thường bị gộp lại:

1. `System.out.println(...)` và `System.err.println(...)`: ghi trực tiếp vào stdout/stderr của JVM.
2. **JULI / java.util.logging**: Tomcat internal logging và `ServletContext.log(...)`, qua logger và các Handler có thể gửi đến console và/hoặc file.
3. **Framework logging của WAR**: chẳng hạn SLF4J + Logback/Log4j2, có appender riêng tùy ứng dụng.
4. **HTTP access log**: thường do `AccessLogValve` ghi riêng vào file dựa theo request/response, không phải mặc định chuyển qua JULI ConsoleHandler.

~~~mermaid
flowchart TD
    A["Tomcat internal JULI logger"] --> B["JULI ConsoleHandler"]
    A --> C["JULI AsyncFileHandler"]
    D["System.out / System.err"] --> E["JVM stdout / stderr"]
    B --> E
    C --> F["catalina.YYYY-MM-DD.log và các file JULI"]
    G["Ứng dụng SLF4J / Logback / Log4j2"] --> H["Appenders theo cấu hình WAR"]
    H --> E
    H --> I["File hoặc collector riêng"]
    J["AccessLogValve"] --> K["localhost_access_log.YYYY-MM-DD.txt"]
    E --> L{"Cách khởi chạy JVM"}
    L -->|"catalina.sh start"| M["catalina.out hoặc CATALINA_OUT"]
    L -->|"catalina.sh run / systemd"| N["Terminal hoặc journald"]
    L -->|"container foreground"| O["Docker / Kubernetes log collector"]
    L -->|"Windows service"| P["Procrun StdOutput / StdError"]
~~~

Sơ đồ minh họa **những tuyến có thể xảy ra**, không phải mọi instance cùng bật tất cả handler và appender. Chẳng hạn, nếu WAR chỉ log ra file Logback thì message có thể không đi qua stdout; nếu `ConsoleHandler` bị tắt thì JULI không gửi một bản tới stderr.

### Tách hai câu hỏi

- **Ai phát thông báo?** Tomcat core, Servlet, ứng dụng, JVM, reverse proxy?
- **Đường đi nào đưa thông báo đến nơi bạn đang đọc?** JULI file handler, ConsoleHandler → stderr → startup redirect, systemd journal, container stdout hoặc Windows Procrun?

Khi biết cả hai, việc “tìm log ở đâu” trở thành câu hỏi có thể kiểm tra, thay vì chỉ thử `tail -f catalina.out`.

## 2. stdout, stderr và console output là gì?

Hệ điều hành gán các stream tiêu chuẩn cho tiến trình:

| Stream | File descriptor trên Unix | Nội dung thường gặp |
|---|---|---|
| stdin | `0` | Dữ liệu đầu vào của tiến trình |
| stdout | `1` | `System.out`, output bình thường, một số framework appender |
| stderr | `2` | `System.err`, `ConsoleHandler` mặc định của JUL, uncaught exception |

Trong Java:

~~~java
System.out.println("APP_DIAGNOSTIC: stdout");
System.err.println("APP_DIAGNOSTIC: stderr");
~~~

Hai câu lệnh không cần JULI, Logback hay `logging.properties`. Nơi xuất hiện phụ thuộc stdout/stderr của **process JVM** được thiết lập bởi launcher, supervisor hoặc container runtime.

Tính chất quan trọng:

- Khi stdout và stderr được thu gom chung, thứ tự các dòng không phải lúc nào cũng phản ánh chính xác thứ tự gọi giữa hai stream.
- Console output có thể không có timestamp/logger name; collector có thể tự gắn timestamp ở bên ngoài.
- Nếu tiến trình được chạy bằng `nohup`, systemd hoặc Docker, “console” không nhất thiết là một terminal đang hiển thị trên màn hình.
- Nếu stream bị redirect tới file, nội dung đi tới file; nếu redirect tới journal/pipe, nội dung được thu bởi hệ thống tương ứng.
- Redirect ở shell là **điều khiển I/O process**, không phải cấu hình logger. Sửa JULI logger level không thể ngăn lệnh `System.out.println` trực tiếp.

### ConsoleHandler là một lớp khác

`java.util.logging.ConsoleHandler` thường gửi record định dạng từ logger ra **System.err**. Với cấu hình mặc định Tomcat, JULI vừa có ConsoleHandler vừa có nhiều AsyncFileHandler, nên một log record của Tomcat có thể được ghi:

~~~text
JULI Logger ──> ConsoleHandler ──> stderr ──> (catalina.out / journal / docker logs)
           └─> AsyncFileHandler ──> catalina.YYYY-MM-DD.log
~~~

Vì thế, cùng một câu thông báo trong hai file không nhất thiết là ứng dụng đã thực thi hai lần. Trước khi kết luận “logging bị duplicate”, hãy so timestamp, logger, thread và handler routing.

## 3. Phân biệt chính xác các loại file log

Với Tomcat tarball được cấu hình theo kiểu phổ biến:

~~~text
$CATALINA_BASE/
├── conf/
│   └── logging.properties
└── logs/
    ├── catalina.out
    ├── catalina.2026-11-28.log
    ├── localhost.2026-11-28.log
    ├── manager.2026-11-28.log
    ├── host-manager.2026-11-28.log
    └── localhost_access_log.2026-11-28.txt
~~~

**Không phải máy nào cũng có đủ các file trên.** `host-manager` chỉ có log khi handler/ứng dụng liên quan được sử dụng; tên, hậu tố, thời gian rotation và nơi lưu phụ thuộc cấu hình.

| Tên thường thấy | Ai tạo? | Nội dung chính | Có bắt buộc tồn tại? |
|---|---|---|---|
| `catalina.out` | Script Unix ở nhánh `start` hoặc redirect tùy chỉnh | stdout và stderr của JVM | Không |
| `catalina.YYYY-MM-DD.log` | JULI file handler | Tomcat logger records theo cấu hình | Không, nếu đổi/tắt handler |
| `localhost.YYYY-MM-DD.log` | JULI handler cho Host/Context | Container và ứng dụng liên quan | Phụ thuộc routing |
| `manager.YYYY-MM-DD.log` | JULI handler riêng | Log từ Manager Context | Phụ thuộc cấu hình |
| `host-manager.YYYY-MM-DD.log` | JULI handler riêng | Log từ Host Manager | Phụ thuộc cấu hình |
| `localhost_access_log.YYYY-MM-DD.txt` | `AccessLogValve` | HTTP method/path/status/latency... | Chỉ nếu Valve bật |
| `gc.log` hoặc file tùy chọn | JVM GC logging (`-Xlog`) | GC/heap thông tin chuyên biệt | Chỉ nếu JVM flags bật |
| `hs_err_pidNNN.log` | JVM fatal error handler | Native crash và diagnostics | Chỉ khi xảy ra lỗi tương ứng |
| File Logback/Log4j2 | Appender của WAR | Ứng dụng nghiệp vụ | Hoàn toàn do app quyết định |

Tên `catalina` trong hai filename đầu **không** chứng minh hai file được tạo bởi cùng cơ chế. Một bên là redirect toàn stream của process; bên kia là JULI handler có formatter, level và rotation riêng.

### CATALINA_BASE khác CATALINA_HOME

`CATALINA_HOME` thường chứa binary và thư viện, còn `CATALINA_BASE` chứa `conf`, `logs`, `webapps`, `temp` và `work` cho instance. Nếu nhiều instance dùng chung một bản binary:

~~~text
/opt/tomcat-11/                   # CATALINA_HOME
/srv/tomcat/instance-a/logs/      # CATALINA_BASE của node A
/srv/tomcat/instance-b/logs/      # CATALINA_BASE của node B
~~~

Chỉ tìm `$CATALINA_HOME/logs/catalina.out` khi `HOME` và `BASE` thực sự trùng nhau sẽ dễ kiểm tra nhầm hoặc bỏ sót. Với systemd package, thư mục log có thể ở `/var/log/tomcat*`; với Docker có thể chủ yếu nằm trong logging backend, không hiện trong `BASE/logs`.

## 4. Unix: catalina.sh start và startup.sh

Khi dùng bộ script chuẩn của Tomcat trên Unix-like OS:

~~~bash
export CATALINA_HOME=/opt/tomcat-11
export CATALINA_BASE=/srv/tomcat/instance-a

"$CATALINA_HOME/bin/startup.sh"
# startup.sh chuyển tới chế độ start của catalina.sh.
~~~

Ở nhánh `catalina.sh start` thông thường, script chạy JVM **ở background** và redirect stdout/stderr:

~~~bash
# Mô phỏng cơ chế redirect, KHÔNG phải toàn bộ script khởi động Tomcat:
java ... org.apache.catalina.startup.Bootstrap start \
    >> "$CATALINA_OUT" 2>&1 &
~~~

Trong đó:

- `>>` là **append** vào file, không xóa nội dung cũ khi Tomcat restart.
- `2>&1` chuyển stderr tới cùng destination với stdout.
- `&` đưa JVM vào background; shell script trả về sau khi khởi chạy.
- Mặc định `CATALINA_OUT=$CATALINA_BASE/logs/catalina.out` nếu không override.

Vậy một thông báo từ `System.err`, `System.out` hoặc JULI ConsoleHandler sẽ thường vào `catalina.out`. Tuy nhiên, JULI file handlers vẫn có thể ghi **một bản khác** vào `catalina.YYYY-MM-DD.log`.

### Điều quan trọng về tên file

`catalina.out` được script mở/redirect bằng shell, không phải một JULI file handler. Vì vậy:

- Nó **không tự rotate hằng ngày** chỉ vì có ngày trong filename của các log JULI khác.
- Thiết lập `1catalina.org.apache.juli.AsyncFileHandler.maxDays` không tự xóa `catalina.out`.
- Đổi logger level có thể giảm log của ConsoleHandler, nhưng không kiểm soát mọi `System.out/err` từ code.
- Khi một process còn giữ file descriptor mở, xóa tên file hoặc rename không nhất thiết thay destination mà JVM đang ghi tới.

### Cấu hình CATALINA_OUT bằng setenv.sh

Thay vì sửa script `catalina.sh` do Tomcat phát hành, có thể đặt biến môi trường trong `$CATALINA_BASE/bin/setenv.sh` (hoặc `$CATALINA_HOME/bin/setenv.sh` nếu không có bản riêng theo BASE):

~~~bash
#!/bin/sh
# Cấu hình cho một instance thử nghiệm: phải tồn tại directory và quyền ghi.
CATALINA_OUT="$CATALINA_BASE/logs/tomcat-console.out"
export CATALINA_OUT
~~~

Nếu dùng `catalina.sh start`, nội dung stdout/stderr sẽ được redirect tới file mới. Điều này **không** làm JULI AsyncFileHandler đổi `prefix` hoặc `directory`; cần cấu hình JULI riêng nếu muốn đổi cả file logger.

**Không đặt CATALINA_OUT sang `/dev/null` như cách chữa lỗi ổ đĩa đầy** nếu chưa có nơi thu stdout/stderr thay thế. Uncaught exceptions, thread dumps hoặc lỗi native/bootstrap có thể là dấu vết duy nhất trên stream, không nhất thiết có bản JULI.

### CATALINA_OUT_CMD: một lựa chọn cho rotation khi dùng start

Một số bản startup script Tomcat (bao gồm cách triển khai hiện đại của `catalina.sh`) hỗ trợ `CATALINA_OUT_CMD`. Khi được cấu hình, script sử dụng `CATALINA_OUT` như một **named pipe** và cho một command tiêu thụ stdout/stderr, ví dụ `rotatelogs`:

~~~bash
# Chỉ tham khảo; cần kiểm tra đúng phiên bản script và đường dẫn rotatelogs.
CATALINA_OUT_CMD="/usr/bin/rotatelogs -f $CATALINA_BASE/logs/console.%Y-%m-%d.log 86400"
export CATALINA_OUT_CMD
~~~

Không thể xem ví dụ này là cấu hình copy-paste chung: script cần hỗ trợ biến, `rotatelogs` phải được cài, và `CATALINA_OUT` phải là named pipe đúng quy ước. Cần kiểm thử restart, rotation, tiêu thụ pipe và xử lý lỗi command; nếu consumer của pipe chết, stdout/stderr writer có thể bị ảnh hưởng. Trong production dùng systemd/container, đưa stdout/stderr tới supervisor/collector thường đơn giản hơn.

## 5. Unix: catalina.sh run — foreground và console thật

Khi gọi:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" run
~~~

nhánh `run` chạy JVM **ở foreground** và kế thừa stdout/stderr từ shell hoặc process supervisor; nó không thực hiện cơ chế `start` redirect hai stream tới `CATALINA_OUT`.

Hành vi:

~~~text
catalina.sh run
    └── JVM (foreground)
         ├── stdout ──> terminal / systemd / container runtime
         └── stderr ──> terminal / systemd / container runtime
~~~

Nếu chạy trong terminal, người vận hành thấy console output trực tiếp. Nếu shell tự chuyển hướng:

~~~bash
# Chỉ minh họa cơ chế redirect; không dùng như quy trình service chuẩn.
"$CATALINA_HOME/bin/catalina.sh" run > /tmp/tomcat-stdout.log 2>&1
~~~

thì stdout/stderr vào file do chính shell chọn, **không phải `CATALINA_OUT` chỉ vì tên biến đó đã được khai báo**. JULI file handler vẫn có thể ghi vào `BASE/logs`.

### Bảng đối chiếu run và start

| Tiêu chí | `catalina.sh run` | `catalina.sh start` / `startup.sh` |
|---|---|---|
 JVM | Chạy foreground | Chạy background |
| stdout/stderr | Kế thừa từ parent process | Script redirect tới `CATALINA_OUT` (hoặc cơ chế pipe) |
| `catalina.out` mặc định | Không cần tạo/mở | Thường được tạo hoặc append |
| systemd/container phù hợp | Thường phù hợp | Thường không phù hợp nếu supervisor kỳ vọng main process |
| ConsoleHandler JULI | Theo stdout/stderr inherited | Theo redirect tới `CATALINA_OUT` |
| JULI file handlers | Vẫn có thể hoạt động | Vẫn có thể hoạt động |
| Đóng terminal | Tác động tùy cách quản lý process | JVM background, nhưng vẫn cần service manager |

Không kết luận một file `catalina.out` đang tồn tại nghĩa rằng instance hiện tại **đang** ghi vào đó. File có thể còn lại từ cách chạy trước, từ một node/instance khác hoặc đã bị rotate/rename.

## 6. JULI: logging.properties quyết định logger đi về đâu

Logging nội bộ Tomcat dùng JULI, một triển khai `java.util.logging` có ý thức về webapp classloader. Startup scripts bình thường đặt:

~~~text
-Djava.util.logging.manager=org.apache.juli.ClassLoaderLogManager
-Djava.util.logging.config.file=<CATALINA_BASE>/conf/logging.properties
~~~

Các system properties này làm Tomcat chọn `logging.properties` theo instance. Nếu dùng IDE, custom Java launcher hoặc jsvc, phải kiểm tra launcher có đặt properties thích hợp hay không; đừng mặc định JULI file handlers giống tarball startup script.

Trong Tomcat 11:

- `java.util.logging.ConsoleHandler` ghi log record tới stderr.
- `org.apache.juli.AsyncFileHandler` ghi log record ra file bất đồng bộ.
- Handler có formatter, level, encoding, directory, prefix và retention.
- JULI có thể cấu hình `WEB-INF/classes/logging.properties` riêng cho từng webapp theo classloader.
- Appender của Logback/Log4j2 trong WAR không tự chịu mọi cài đặt của JULI.

### Cấu hình minh họa dùng đồng thời console và file

Đoạn trích `$CATALINA_BASE/conf/logging.properties`:

~~~properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
            java.util.logging.ConsoleHandler

1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 90
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8
~~~

Đây là **cấu hình mẫu rút gọn**, không thay thế toàn bộ file mặc định có các handler cho localhost/manager/host-manager. Khi áp dụng thực tế, giữ những logger/handler cần thiết và kiểm tra routing của từng Context.

Nếu cùng một record được cả hai handler nhận, nó sẽ:

1. Vào file JULI có prefix `catalina.` theo `AsyncFileHandler`.
2. Vào stderr theo `ConsoleHandler`.
3. Từ stderr, tùy launcher, vào `catalina.out`, systemd journal hoặc container logs.

### Handler level và logger level là hai bộ lọc

Để debug một nhóm class, phải đặt mức phù hợp ở **logger** và **handler**:

~~~properties
org.apache.catalina.session.level = FINE
java.util.logging.ConsoleHandler.level = FINE
~~~

Nếu logger phát `FINE` nhưng handler chỉ nhận `INFO`, message vẫn không đi ra ConsoleHandler. Không đổi global `.level=ALL` trên production chỉ vì một lỗi nhỏ: log rất lớn, làm tăng I/O và có thể đưa dữ liệu nhạy cảm vào log.

Tomcat JULI dùng các mức JUL: `SEVERE`, `WARNING`, `INFO`, `CONFIG`, `FINE`, `FINER`, `FINEST`, `ALL`. Đừng nhầm tên mức `DEBUG` của SLF4J với tên property level mà JULI chấp nhận.

## 7. Tại sao xuất hiện hai bản giống hệt nhau?

Theo tài liệu Logging chính thức của Tomcat, cấu hình mặc định thường ghi **cùng log record** vào `AsyncFileHandler` và `ConsoleHandler`. Ví dụ:

~~~text
# catalina.2026-11-28.log (JULI file handler):
28-Nov-2026 10:00:01.234 INFO [main] org.apache.catalina.startup.Catalina.start Server startup ...

# catalina.out (ConsoleHandler -> stderr -> script redirect):
28-Nov-2026 10:00:01.234 INFO [main] org.apache.catalina.startup.Catalina.start Server startup ...
~~~

Đây là ví dụ định dạng, không phải log thu được từ một instance thật. Hai dòng trùng nhau không nhất thiết là sự kiện xử lý hai lần. Có thể là **hai destination** của một logger.

### Tùy mục tiêu, chọn một tuyến chính

**Mô hình tập trung stdout/stderr:** dùng `ConsoleHandler`, thu bằng systemd/container, và cân nhắc không dùng file handler không cần thiết sau khi đánh giá nhu cầu logging riêng của Tomcat. Mục tiêu là giảm bản sao file và tận dụng log platform.

**Mô hình log file trên máy:** dùng JULI file handlers cho log container; nếu muốn tránh các bản trùng ở `catalina.out`, có thể bỏ `ConsoleHandler` khỏi cấu hình JULI. Nhưng `System.out/err` trực tiếp và lỗi JVM vẫn có thể tới console redirect, không biến mất chỉ vì bỏ handler.

**Mô hình hai tuyến:** nếu chủ đích cần file cục bộ và collector theo console, có thể giữ cả hai nhưng phải ghi rõ retention, capacity, privacy và cảnh báo khi trùng. Không mặc định “càng nhiều copy càng an toàn”.

Không xóa hết `ConsoleHandler` trước khi xác minh những lỗi cần quan sát qua supervisor; và không xóa file handlers nếu audit/forensics đang phụ thuộc chúng mà chưa có thay thế phù hợp.

## 8. System.out, System.err và ServletContext.log khác nhau

Ví dụ trong Servlet:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.logging.Logger;

@WebServlet("/log-lab")
public class LogLabServlet extends HttpServlet {
    private static final Logger LOG =
            Logger.getLogger(LogLabServlet.class.getName());

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        System.out.println("LOG_LAB stdout");
        System.err.println("LOG_LAB stderr");
        getServletContext().log("LOG_LAB ServletContext");
        LOG.info("LOG_LAB java.util.logging");
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("ok");
    }
}
~~~

Nếu chạy thử trên Tomcat 11:

| Câu lệnh | Đường đi thường gặp |
|---|---|
| `System.out.println` | JVM stdout → nơi supervisor/launcher redirect |
| `System.err.println` | JVM stderr → nơi supervisor/launcher redirect |
| `ServletContext.log(...)` | Tomcat internal JULI logger theo tên ContainerBase/Context |
| `Logger.info(...)` | JUL/JULI logger → handler theo cấu hình và classloader |

Trong Tomcat, `ServletContext.log(String)` được ghi ở mức `INFO`, còn overload kèm `Throwable` ở mức `SEVERE`. Logger category của nó có dạng `org.apache.catalina.core.ContainerBase.[engine].[host].[context]`, vì vậy không nhất thiết rơi vào file `catalina.*.log`.

### swallowOutput không phải giải pháp chuẩn

`Context` có attribute `swallowOutput="true"` để bắt một số lời gọi trực tiếp tới `System.out/err` **trong chu kỳ xử lý request** và đưa vào logging của ServletContext:

~~~xml
<Context swallowOutput="true" />
~~~

Tomcat nhấn mạnh đây là một biện pháp tương thích hạn chế cho ứng dụng cũ. Nó:

- Không bảo đảm bắt được output từ thread ứng dụng tự tạo.
- Không bắt được mọi framework appender đã giữ reference tới stream trước khi đổi.
- Không dùng để thay logging framework có structured fields, level và rotation.
- Không tự sửa chiến lược console của systemd/container.

Đối với ứng dụng mới, dùng một logging API như SLF4J/JUL với cấu hình appender/handler rõ ràng. Không rải `System.out.println` trong business logic rồi cố khắc phục mọi thứ bằng `swallowOutput`.

## 9. Ứng dụng web có logging riêng: đừng nhầm với JULI

Một WAR chạy trên Tomcat có thể dùng Logback, Log4j2 hoặc `java.util.logging`. Ví dụ Spring Boot WAR thường dùng SLF4J với một backend logging được tích hợp theo bộ dependency của ứng dụng. Những appender này có thể:

- Gửi log ra stdout/stderr.
- Ghi file riêng, ví dụ `/var/log/shop/application.json`.
- Gửi qua socket/OTLP/logging agent theo cấu hình.
- Dùng nhiều output cùng lúc.

Các hệ thống này không tự nhận cấu hình `1catalina.org.apache.juli.AsyncFileHandler`. Ngược lại, sửa file Logback của WAR không tự thay các log Catalina/JULI trước khi ứng dụng load xong.

### Sơ đồ lớp log trong một ứng dụng Spring WAR

~~~text
Tomcat startup:
    Catalina / JULI -> ConsoleHandler / JULI file

ServletContext.log():
    ContainerBase logger -> JULI handlers

Spring Controller / Service:
    SLF4J -> Logback ConsoleAppender / FileAppender

HTTP access requests:
    AccessLogValve -> access file (nếu cấu hình)
~~~

Một request có lỗi có thể tạo:

- WARN/ERROR trong app logger.
- Stack trace tại stderr nếu ứng dụng tự `printStackTrace`.
- Dòng access log status 500.
- JULI log nếu container ghi exception/context error.

Do đó có thể có nhiều event liên quan cùng một request nhưng không nhất thiết là duplicate. Nên dùng correlation/request ID để kết nối log từ các nguồn, thay vì gộp chúng thành một logger hoặc bỏ một nguồn bất kỳ.

## 10. Access log không phải console log

Access logging là một đường khác, thường cấu hình bằng `AccessLogValve` trong `server.xml` hoặc Context:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       pattern="%h %l %u %t &quot;%r&quot; %s %b"
       rotatable="true" />
~~~

Đây là ví dụ phổ biến của Common Log Format. `AccessLogValve` ghi method/path/status/bytes khi request hoàn tất; nó không được điều khiển như JULI record thông thường và có chính sách định dạng/rotation riêng.

Nếu muốn có access logs trong `docker logs` hay journald, phải thiết kế **một đường thu riêng** (ví dụ collector đọc file access log, hoặc custom Valve/pipeline tương thích). Không giả định `catalina.sh run` tự in tất cả access requests lên stdout.

Lưu ý bảo mật: `%r` chứa request line, có thể ghi query string; với URL quản trị hoặc endpoint dùng token trong query, nên xem xét format tránh lộ dữ liệu. Cần thiết kế redaction, retention, quyền đọc và policy theo dữ liệu thực tế, không chỉ copy pattern mặc định.

## 11. Chạy Tomcat bằng systemd: stdout/stderr đi vào journald

Khi Tomcat chạy dưới systemd trên Linux, một cách triển khai phổ biến là dùng `catalina.sh run` để JVM là foreground process mà systemd theo dõi trực tiếp:

~~~ini
# Fragment minh họa cấu hình unit cho môi trường thử nghiệm.
# Không thay thế unit hiện có khi chưa kiểm tra user, directory, quyền và stop policy.
[Unit]
Description=Apache Tomcat 11
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=CATALINA_HOME=/opt/tomcat-11
Environment=CATALINA_BASE=/srv/tomcat/instance-a
WorkingDirectory=/srv/tomcat/instance-a
ExecStart=/opt/tomcat-11/bin/catalina.sh run
StandardOutput=journal
StandardError=journal
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
~~~

**Đây là ví dụ học tập, không phải unit production hoàn chỉnh.** Cần cấu hình Java home, stop/restart lifecycle, limit tài nguyên, umask, sandbox, writable directories, quyền service account và cách quản lý phiên bản theo hệ thống đang vận hành. Trong môi trường có unit package do distribution cung cấp, nên kiểm tra và tạo drop-in phù hợp thay vì ghi đè không kiểm soát.

Với ví dụ trên:

~~~text
catalina.sh run -> JVM stdout/stderr
                       |
                       v
                 systemd / journald
                       |
                       v
               journalctl -u tomcat

JULI AsyncFileHandler -> $CATALINA_BASE/logs/catalina.YYYY-MM-DD.log
~~~

Không có lý do mặc định để JVM tạo `catalina.out` trong nhánh `run`; nếu file tồn tại có thể là dấu tích từ lần chạy `start` trước hoặc do unit/launcher tùy chỉnh.

### Xem log bằng journalctl

~~~bash
# Kiểm tra unit đúng tên và startup command.
sudo systemctl cat tomcat
sudo systemctl status tomcat

# Những event gần nhất của unit.
sudo journalctl -u tomcat -n 200 --no-pager

# Theo dõi trực tiếp.
sudo journalctl -u tomcat -f

# Chọn khoảng thời gian: cú pháp date/time phụ thuộc timezone host.
sudo journalctl -u tomcat --since "2026-11-28 10:00:00" --no-pager
~~~

`systemctl status` thường chỉ hiển thị một số dòng gần đây; không dùng nó thay cho truy vấn toàn bộ journal. `journalctl -u` đọc log unit theo khả năng lưu trữ và quyền đang có; dữ liệu có thể không còn nếu journald retention nhỏ, journal volatile hoặc node được khởi tạo lại.

### Tránh kết hợp run/start trong cùng một unit

Một unit `Type=simple` thường kỳ vọng process được start là process dài hạn. Nếu thay `ExecStart` thành `startup.sh`, script có thể trả về nhanh sau khi tách JVM background, làm systemd hiểu sai main PID và quản lý restart/stop không đúng.

Có thể xây một service kiểu forking với PID file được kiểm soát, nhưng cần cấu hình `Type=forking`, `PIDFile` và stop logic đúng. Không nên đổi sang background chỉ để “có catalina.out” nếu systemd journald đang làm tốt việc thu console.

### JULI file log vẫn tồn tại

Đặt `StandardOutput=journal` không tự tắt JULI `AsyncFileHandler`. Nếu Tomcat đang ghi vào `catalina.YYYY-MM-DD.log` và `ConsoleHandler` vẫn bật, cùng record có thể có trong cả journal và file. Chọn một tuyến logging chính hoặc chấp nhận trùng với retention/chi phí được tính trước.

## 12. Docker và Kubernetes: console là hợp đồng của container

Trong mô hình container thông dụng, tiến trình chính phải chạy foreground để container runtime theo dõi. Image Apache Tomcat chính thức thường chạy:

~~~text
CMD ["catalina.sh", "run"]
~~~

Khi đó stdout/stderr được Docker/CRI runtime thu thập. Người vận hành truy cập:

~~~bash
# Docker: thay container name/id thật.
docker logs --tail 200 tomcat-app
docker logs --since 10m -f tomcat-app
~~~

Với Kubernetes:

~~~bash
# Chọn namespace, pod và container thật.
kubectl logs -n production pod/tomcat-app-abc123 -c tomcat --tail=200
kubectl logs -n production pod/tomcat-app-abc123 -c tomcat -f

# Đọc log của container instance trước đó trong cùng pod khi có restart.
kubectl logs -n production pod/tomcat-app-abc123 -c tomcat --previous
~~~

Không có bảo đảm các tên `production`/`tomcat-app-abc123` tồn tại; đây là placeholders. Nếu image hoặc entrypoint đã thay từ `run` sang `start`, log có thể chỉ đi vào file bên trong container và `docker logs` sẽ không hiển thị như kỳ vọng. Hãy kiểm tra entrypoint/CMD thật của deployment.

### Vì sao docker logs không hiển thị catalina.YYYY-MM-DD.log?

Docker/Kubernetes log API thu **stdout/stderr của tiến trình container**. File JULI bên trong `$CATALINA_BASE/logs` là một file khác. Nó chỉ có trong central logging nếu:

- Một sidecar/agent có quyền đọc file và gửi đi.
- Ứng dụng/container dùng cơ chế output chuyển file về stdout phù hợp.
- Pipeline logging được cấu hình để thu cả file-based logs.

Không tự ý thêm `tail -f /path/to/file` vào entrypoint chỉ để chuyển file log ra console: có thể trùng record, làm shutdown phức tạp, mất tín hiệu log rotate hoặc khiến container sống nhờ process tail khi JVM đã chết. Nếu có nhu cầu thu file, hãy thiết kế pipeline có lifecycle/rotation/restart rõ ràng.

### Console-first và bất biến

Một kiến trúc container thường ưu tiên:

1. JULI ConsoleHandler ra stderr.
2. Ứng dụng Logback/Log4j2 ConsoleAppender ra stdout hoặc stderr.
3. Runtime thu hai stream vào logging backend với metadata node/pod/container.
4. Access log có collector riêng hoặc được cấu hình theo platform.
5. Log retention, giới hạn dung lượng và bảo mật thực hiện ở platform.

Tuy vậy, việc **tắt file handlers** hoặc chuyển access log là một quyết định vận hành, không phải điều Tomcat tự thực hiện khi thấy nó đang chạy trong Docker. Nếu vẫn dùng file JULI bên trong writable layer mà không thu gom, log có thể bị mất khi container bị thay.

### Giới hạn của kubectl logs

`kubectl logs` cho biết những dòng còn trong log store của node/container runtime; nó không phải durable archive. Log có thể bị rotate theo kích thước, không còn sau khi pod/node bị thay hoặc khi collector gặp lỗi. Với production, cần log forwarding, retention, access control và kiểm tra collector health.

## 13. Windows: console, batch script và Windows Service khác nhau

Trên Windows, không nên mặc định tìm `catalina.out`. Tomcat được khởi động bằng batch script, Windows service do Apache Commons Daemon Procrun quản lý hoặc IDE, và mỗi chế độ có stream destination khác nhau.

### Chạy trong console bằng batch

Ví dụ trên Command Prompt:

~~~bat
set "CATALINA_HOME=C:\Tomcat\apache-tomcat-11"
set "CATALINA_BASE=C:\Tomcat\instance-a"
"%CATALINA_HOME%\bin\catalina.bat" run
~~~

Console window hiện tại nhận output theo batch launcher và Java process. Nếu dùng `startup.bat`, script khởi chạy qua cơ chế Windows riêng; không suy luận nó tạo `catalina.out` theo logic của Unix `catalina.sh start`.

### Chạy Windows Service (Procrun)

Tomcat 11 trên Windows có service executable (thường `tomcat11.exe`) và GUI `tomcat11w.exe`. Các tham số Procrun đáng chú ý:

| Tham số | Vai trò |
|---|---|
| `--LogPath` | Directory chứa **Procrun service logs** |
| `--LogPrefix` | Prefix service logs, thường mặc định `commons-daemon` |
| `--LogLevel` | Mức log của Procrun (`Error`, `Info`, `Warn`, `Debug`) |
| `--StdOutput` | File nhận stdout nếu cấu hình |
| `--StdError` | File nhận stderr nếu cấu hình |
| `--LogJniMessages` | Phục vụ diagnostic native JNI trong trường hợp thích hợp |

Với `--StdOutput=auto` hoặc `--StdError=auto`, Procrun dùng `--LogPath` để tạo file dạng:

~~~text
Tomcat11-stdout.YYYY-MM-DD.log
Tomcat11-stderr.YYYY-MM-DD.log
~~~

Tên thực tế dựa trên **ServiceName**, không luôn là `Tomcat11`. Nếu `--StdOutput`/`--StdError` không được cấu hình, không thể mặc định file như trên tồn tại. `--LogPath` dùng cho service logs khác với JULI `catalina.YYYY-MM-DD.log` đặt theo cấu hình `logging.properties`.

Ví dụ command để **xem cấu hình đã cài**, không thay đổi service:

~~~powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat11'" |
    Select-Object Name, State, StartName, PathName

# Đường dẫn thực phải được xác định trong service configuration.
Get-ChildItem -LiteralPath 'C:\Tomcat\instance-a\logs' |
    Select-Object Name, Length, LastWriteTime
~~~

Từ GUI `tomcat11w.exe` có thể xem/điều chỉnh logging settings của service. Thay đổi tham số Procrun cần quyền admin và kế hoạch restart/rollback; chỉ điều chỉnh khi xác định chính xác service name, log path, user và tác động trên node.

### Phân biệt ba nơi log trên Windows

~~~text
Procrun service logging  -> commons-daemon.YYYY-MM-DD.log (hoặc LogPrefix khác)
Procrun stdout/stderr    -> ServiceName-stdout/stderr.YYYY-MM-DD.log (nếu bật)
Tomcat JULI file handler -> catalina.YYYY-MM-DD.log, localhost... (theo BASE)
~~~

Ngoài ra, Windows Event Viewer, log của service wrapper hoặc ứng dụng có thể có thông tin bổ sung; chúng không tự động chứa toàn bộ JULI/Servlet output. Khi thiếu log, phải xác định process và handler đích thay vì chỉ mở Event Viewer.

## 14. IDE, jsvc và embedded Tomcat

Không phải mọi Tomcat instance đi qua `bin/catalina.sh`:

- IDE có thể khởi tạo JVM với custom system properties và stream được hiển thị trong IDE console.
- `jsvc` hoặc service wrapper khác có thể định tuyến stdout/stderr tới file, syslog hoặc service logger riêng.
- Spring Boot embedded Tomcat chạy trong JVM ứng dụng; thông thường không có mô hình `CATALINA_BASE/logs/catalina.out` giống standalone tarball.
- Custom Java launcher có thể không đặt `java.util.logging.manager`/`java.util.logging.config.file` tương ứng JULI mặc định.

### Embedded Tomcat không tự tạo catalina.out

Khi chạy Spring Boot executable JAR có embedded Tomcat:

~~~bash
java -jar shop-app.jar
~~~

stdout/stderr và application logging do launcher/systemd/container và cấu hình Spring Boot quyết định. Không có một quy tắc “mọi chương trình dùng Tomcat đều viết vào `catalina.out`”. Nếu ứng dụng chạy bằng service supervisor, đọc chính cấu hình supervisor đó.

### Phải xác định JVM nào đang được chạy

Trước khi sửa log configuration, ghi lại:

- Tomcat standalone hay embedded?
- Shell script, Windows service, systemd, Docker hay IDE khởi động?
- `CATALINA_HOME`/`BASE` hoặc các đường dẫn config có thực sự được dùng không?
- Logging framework và handlers nào có mặt?
- Process stdout/stderr đang trỏ đi đâu?
- Application access log và JVM diagnostic logs có pipeline độc lập không?

Một câu trả lời đúng cho Tomcat tarball trên Linux có thể sai hoàn toàn với Tomcat cài bằng package hoặc container tùy chỉnh.

## 15. Rotation và retention: tại sao catalina.out có thể đầy đĩa

`AsyncFileHandler` của JULI sử dụng file naming theo thời gian và có thuộc tính `maxDays`. Tài liệu Tomcat 11 mô tả default retention của file handlers là **90 ngày** trong cấu hình thông thường; giá trị không dương có thể làm file được giữ vô thời hạn. Nhưng điều đó **không áp dụng cho `catalina.out`** do Unix shell redirect.

### Sự cố thường gặp

~~~text
logs/
  catalina.2026-11-26.log      30 MiB
  catalina.2026-11-27.log      42 MiB
  catalina.2026-11-28.log      38 MiB
  catalina.out                 90 GiB   <-- không tự rotate theo JULI
~~~

Nếu Java application ghi nhiều `System.out.println` hoặc JULI ConsoleHandler phát ra lượng lớn log, `catalina.out` có thể tăng vô hạn trong nhiều lần khởi động và làm đầy filesystem.

### Các chiến lược

| Chiến lược | Khi phù hợp | Điểm cần kiểm soát |
|---|---|---|
| Chạy `catalina.sh run` dưới systemd | Linux host có journald | journal retention, file JULI có còn bật không |
| Foreground trong container | Docker/Kubernetes | node log rotation, collector, không lẫn file-only logs |
| `CATALINA_OUT_CMD` + rotator | Unix `start` script có hỗ trợ | named pipe, command health, quyền và rotation |
| JULI AsyncFileHandler retention | JULI file log | `maxDays`, disk/quota, cấu hình từng handler |
| External logrotate cho catalina.out | Legacy `start` phải dùng file | FD semantics, copytruncate race, test kỹ |
| Bỏ JULI ConsoleHandler | Khi file JULI là tuyến chính | `System.out/err` trực tiếp vẫn tồn tại |

### Rename file đang mở không đổi nơi JVM ghi

Trên Unix, process giữ file descriptor tới inode đã mở. Nếu bạn:

~~~bash
# CHỈ MINH HỌA, không thực hiện tùy tiện trên production.
mv catalina.out catalina.out.old
touch catalina.out
~~~

JVM có thể **tiếp tục ghi vào inode đã bị rename**, chứ không tự chuyển tới file mới. Nếu xóa file đang mở, dung lượng disk có thể chưa được thu hồi cho tới khi file descriptor đóng.

Một số hệ thống dùng `copytruncate` (copy file rồi truncate file gốc) để giữ nguyên FD, nhưng có khoảng race giữa copy và truncate, có thể mất log. Không coi đó là cơ chế audit đảm bảo đầy đủ. Trước khi rotation, phải có kế hoạch backup, retention, lock/collector integration và thử nghiệm restart.

### Theo dõi và kiểm tra file lớn

~~~bash
# Chọn đúng path BASE; các lệnh dưới đây chỉ đọc thông tin.
du -h /srv/tomcat/instance-a/logs/catalina.out
df -h /srv/tomcat/instance-a
df -i /srv/tomcat/instance-a

# Hiện các file log lớn nhất ở một instance mẫu.
du -ah /srv/tomcat/instance-a/logs | sort -h | tail -n 20
~~~

Nếu `df` báo đầy trong khi `du` không thấy lượng file tương ứng, có thể có file đã bị xóa nhưng vẫn đang mở. Xác định bằng công cụ quản trị như `lsof +L1` trên Linux khi được phép, không xóa bừa các file khác để chữa triệu chứng.

**Không khuyến nghị `rm catalina.out`, `truncate -s 0 catalina.out` hoặc restart bất ngờ như bước đầu tiên của incident**: có thể xóa chứng cứ, làm mất log quan trọng hoặc gián đoạn giao dịch. Tùy mức khẩn cấp phải bảo toàn bản sao, xác định nguồn phát log, chọn cách giảm tải, thu hồi dung lượng an toàn và cập nhật runbook.

## 16. Dữ liệu nào có thể chỉ xuất hiện ở stdout/stderr?

Không phải mọi sự kiện đều đi qua logger. Các tình huống cần lưu ý:

- `System.out.println`/`System.err.println` trong thư viện cũ.
- Uncaught exception được JVM/thread group in ra stderr.
- Lệnh `Throwable.printStackTrace()` ghi ra stderr nếu dùng mặc định.
- Một số thread dump được yêu cầu qua tín hiệu hệ điều hành và được JVM ghi ra standard output/error theo runtime.
- Lỗi JVM/native component trong giai đoạn rất sớm trước khi JULI initialized.
- Cảnh báo native library/JDK nếu nó trực tiếp dùng stderr.

Ngược lại, có dữ liệu diagnostic nằm ở **file riêng**:

- JVM fatal error log như `hs_err_pid*.log`, path tùy `-XX:ErrorFile`.
- GC unified logging `-Xlog:gc...:file=...` nếu được cấu hình ra file.
- Java Flight Recorder (`.jfr`) theo đường dẫn do JVM flags/JFR quy định.
- Heap dump `.hprof` nếu bật `HeapDumpOnOutOfMemoryError` với path tương ứng.
- Servlet application logs theo FileAppender riêng.

Một `jcmd <pid> Thread.print` thông thường hiển thị kết quả ở **terminal của người gọi lệnh**, không được giả định nó tự ghi vào `catalina.out`. Trong khi đó, cơ chế gửi signal như `SIGQUIT` trên Unix có thể làm JVM in thread dump về output streams của JVM. Cần xác định công cụ và invocation cụ thể.

### Vì sao không được bỏ stdout/stderr hoàn toàn?

Khi cấu hình file-only JULI, các log bình thường của Tomcat có thể nằm an toàn trong JULI file; nhưng ứng dụng/thư viện/JVM vẫn có thể phát diagnostic trực tiếp. Nếu stdout/stderr bị redirect tới `/dev/null` hoặc bị wrapper bỏ qua, các dấu vết ấy có thể mất.

Một thiết kế file-first tốt vẫn nên giữ kênh bắt stderr/stdout có **retention, quota và cảnh báo** thay vì cố tình loại bỏ không quan sát. Với systemd/container, kênh này có sẵn qua supervisor, nhưng phải kiểm tra log retention thực tế.

## 17. Bảo mật, dữ liệu nhạy cảm và tính toàn vẹn của console logs

Console output thường được thu bởi nhiều tầng (terminal, systemd, Docker, Kubernetes, CI, aggregator). Vì thế một lệnh debug vô tình in ra secret có thể phát tán tới nhiều người có quyền đọc log.

Không ghi:

- HTTP `Authorization` header, bearer/API token hoặc mật khẩu.
- Cookie `JSESSIONID` đầy đủ, CSRF token, session secret.
- JDBC credentials, database connection string chứa password.
- TLS keystore password, private key, secret mount contents.
- Dữ liệu cá nhân/định danh nhạy cảm không cần cho chẩn đoán.
- Request body hoặc URL query không được lọc chỉ để “debug nhanh”.

### Structured logging và correlation

Nên có timestamp UTC, severity, service, environment, node/pod, trace ID hoặc request correlation ID **được tạo/xác thực bởi tầng tin cậy**, thread/logger và thông điệp ngắn gọn. Khi correlation ID đến từ client, phải giới hạn độ dài và ký tự, tránh log injection và cardinality quá lớn.

Ví dụ bản ghi logic:

~~~json
{
  "timestamp": "2026-11-28T10:00:01.234Z",
  "level": "ERROR",
  "service": "shop-web",
  "instance": "tomcat-prod-03",
  "trace_id": "trace-sample-001",
  "event": "db_timeout",
  "duration_ms": 1500
}
~~~

Đây là **định dạng mong muốn do ứng dụng/log pipeline tạo**, không phải output JULI mặc định. Nếu muốn JSON từ app logging, dùng backend/formatter phù hợp; không giả định JULI `OneLineFormatter` phát JSON.

### Quản trị quyền và retention

- Tài khoản Tomcat chỉ có quyền ghi nơi cần thiết; log collector chỉ cần quyền đọc.
- Log files không world-readable và không nằm trong `webapps` có thể phục vụ HTTP.
- Giới hạn disk/inode, retention và tốc độ tăng log.
- Gửi log quan trọng tới hệ thống thu thập tách quyền khỏi JVM để hạn chế sửa/xóa chứng cứ.
- Chú ý terminal escape sequences hoặc chuỗi xuống dòng từ input không tin cậy làm giả log line.
- Có quyền truy cập theo vai trò và kiểm toán người đọc log.

Log nằm trong `catalina.out` do chính UID Tomcat ghi **không có tính chống sửa đổi tuyệt đối** khi JVM đã bị xâm nhập. Nếu cần kiểm toán quản trị đáng tin cậy, bổ sung IdP/proxy/deployment audit ngoài host.

## 18. Chẩn đoán: không thấy log, log trùng hoặc sai file

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm tra |
|---|---|---|
| Không có `catalina.out` nhưng Tomcat chạy tốt | `catalina.sh run`/systemd/container/Windows service | Xem launcher, `journalctl`/`docker logs` |
| `catalina.out` có file nhưng không tăng | File cũ từ lần `start` hoặc stdout đã đổi đích | Xác định PID, command line, FD 1/2 |
| `catalina.out` chỉ có stdout, thiếu JULI | `ConsoleHandler` bị bỏ, log vào file riêng | Đọc `logging.properties` và JULI handlers |
| Một lỗi có trong cả `catalina.out` và `catalina.YYYY-MM-DD.log` | ConsoleHandler và AsyncFileHandler cùng nhận | Kiểm tra `.handlers`, tránh trùng không chủ ý |
| Log JULI không có nhưng console vẫn có | `logging.properties` sai/không nạp, handler level, quyền file | JULI config system properties và startup diagnostics |
| Không thấy application Logback trong JULI | WAR có FileAppender riêng | Xem `logback.xml`/`log4j2.xml` của app theo quy trình |
| `docker logs` có Catalina startup nhưng không thấy access log | AccessLogValve ghi file | Kiểm tra Valve và collector cho access log |
| `journalctl -u tomcat` trống | Unit khác tên, stdout redirect file, JDK chạy qua wrapper, journal retention | `systemctl cat`, `systemctl status`, PID/streams |
| Windows service không có `catalina.out` | Procrun dùng file StdOutput/StdError khác hoặc không bật | `--LogPath`/`--StdOutput`/`--StdError` |
| Log dừng sau khi rotate bằng mv | JVM vẫn giữ FD của inode cũ | Kiểm tra open descriptors; chọn rotation phù hợp |
| `catalina.out` tăng rất nhanh | Chatty `System.out` hoặc ConsoleHandler INFO/DEBUG | Thống kê nguồn, giảm log, áp quota/rotation |
| Không có stack trace sau crash | Fatal error nằm `hs_err`, stderr bị bỏ hoặc OOM kill | JVM flags, journal/container events, OS logs |
| Quyền `Permission denied` khi tạo JULI file | User/group/ACL, quota hoặc systemd sandbox chặn | `stat`, `namei`, `df`, unit ReadWritePaths |
| Log trùng ba lần | JULI ConsoleHandler + JULI file + app framework/collector duplicate | So event id, logger, pipeline và destinations |
| Timestamp khác nhau giữa file và journal | Timezone/formatter/collector time khác | NTP, timezone, formatter và ingestion timestamp |

### Runbook xác định đúng nơi thu stdout/stderr

1. Xác định **Tomcat instance** và launcher; đọc unit/entrypoint/service config chính xác.
2. Xác định `CATALINA_BASE`, `java.util.logging.config.file` và file `logging.properties` thực tế.
3. Kiểm tra ConsoleHandler, AsyncFileHandler và application appender routing.
4. Xem log đúng nơi: `journalctl`, `docker logs`/`kubectl logs`, Procrun logs hoặc `catalina.out`.
5. Phân biệt stdout/stderr, JULI file, app file và access log; không gộp tất cả thành “Tomcat log”.
6. Nếu thiếu record, kiểm tra logger/handler levels, file permission, disk/quota, retention, collector health và JVM stderr.
7. Nếu trùng, chỉ bỏ một tuyến sau khi đã hiểu hệ thống giám sát/forensics dựa vào tuyến nào.
8. Kiểm tra lại sau restart, deploy, rotation và khi node chuyển môi trường.

### Kiểm tra trên Linux (chỉ đọc)

~~~bash
# Xem service và launcher.
sudo systemctl cat tomcat
sudo systemctl status tomcat

# Xác định file trong logs của đúng instance (đường dẫn ví dụ).
ls -lh /srv/tomcat/instance-a/logs/

# Xem log JULI hiện tại và log stdout redirect nếu có.
tail -n 100 /srv/tomcat/instance-a/logs/catalina.*.log
tail -n 100 /srv/tomcat/instance-a/logs/catalina.out

# Kiểm tra disk space/inodes.
df -h /srv/tomcat/instance-a
df -i /srv/tomcat/instance-a
~~~

Lệnh `tail` có thể báo file không tồn tại; đó không phải bằng chứng Tomcat không ghi log. Đừng tạo file rỗng bằng tay chỉ để “sửa lỗi tail”.

Trên Linux, có thể xem stdout/stderr FD của JVM bằng `/proc/<PID>/fd/1` và `/proc/<PID>/fd/2` khi có quyền. Một link tới `socket:[...]` hoặc `pipe:[...]` là bình thường khi journald/container nhận dữ liệu, không phải lỗi logging.

~~~bash
# Thay 12345 bằng PID JVM được xác nhận, chỉ đọc.
readlink /proc/12345/fd/1
readlink /proc/12345/fd/2
~~~

Để xác định PID, dùng service manager và process metadata; không suy PID từ file `catalina.pid` nếu chưa xác minh vì PID file có thể stale.

## 19. Thực hành đối chiếu ba kiểu chạy

Bài thực hành này dành cho **staging/lab**, không dùng production. Cần một Tomcat thử nghiệm, service/container riêng hoặc hai lần khởi động tuần tự, và một endpoint có khả năng tạo message kiểm soát được.

### Bước A — Khởi động foreground

1. Cấu hình `CATALINA_HOME` và `CATALINA_BASE` cho môi trường lab.
2. Khởi động bằng `catalina.sh run` trong terminal.
3. Gọi `GET /log-lab` từ ví dụ Servlet ở phần 8.
4. Quan sát nội dung `System.out` và `System.err` trong terminal.
5. Kiểm tra JULI logger/`ServletContext.log` trong console và/hoặc `catalina.*.log` tùy handler.
6. Kiểm tra `localhost_access_log` chỉ nếu `AccessLogValve` đã bật.

Kỳ vọng: **không bắt buộc có file `catalina.out` mới** trong kiểu chạy foreground nếu không có redirect riêng.

### Bước B — Khởi động background bằng Unix startup

1. Dừng Tomcat lab đúng cách, bảo đảm không còn JVM chiếm cổng.
2. Chạy `startup.sh`/`catalina.sh start` bằng tài khoản dịch vụ thử nghiệm.
3. Gọi lại endpoint `/log-lab`.
4. Kiểm tra `$CATALINA_BASE/logs/catalina.out` (hoặc `CATALINA_OUT` custom).
5. So sánh một JULI record xuất hiện trong file JULI và trong console redirect nếu ConsoleHandler bật.

Kỳ vọng: stdout/stderr thường **append** vào `catalina.out`; file này không tự rotate theo `AsyncFileHandler.maxDays`.

### Bước C — Chạy dưới systemd hoặc container

1. Dùng một unit staging `catalina.sh run` với stdout/stderr tới journal, **hoặc** image container dùng foreground run.
2. Gọi lại `/log-lab`.
3. Xem `journalctl -u <service>` hoặc `docker logs`/`kubectl logs`.
4. Kiểm tra `$CATALINA_BASE/logs` bên trong process/container để xác định JULI file handler còn bật không.
5. Nếu có collector, so sánh timestamp, logger, stream và request ID để phát hiện duplicate.

Kỳ vọng: không lấy sự hiện diện của `catalina.out` làm điều kiện hệ thống đang hoạt động. Thử cả một message ở stderr và một JULI record, vì chúng có thể đi qua những đường khác nhau.

### Bước D — Thử thay handler có kiểm soát

Trong lab, thử bỏ `ConsoleHandler` khỏi các danh sách handler thích hợp của JULI, sau đó restart Tomcat bằng cơ chế đã chọn.

- JULI record có thể chỉ còn trong file JULI.
- `System.out/err` trực tiếp vẫn đi vào stdout/stderr.
- Access log và app framework file appenders không nhất thiết thay đổi.
- Nếu không còn JULI ở journal, đây là **tác động dự kiến** của việc bỏ ConsoleHandler, không phải Tomcat mất log hoàn toàn.

Khôi phục cấu hình sau test và thử lại. Không chỉnh `logging.properties` của production trực tiếp chỉ để quan sát khác biệt; cần dùng configuration management và rollback.

## 20. Checklist vận hành console output

- [ ] Xác định Tomcat standalone hay embedded, Windows/Linux/IDE/container.
- [ ] Biết chính xác JVM được start bằng `run`, `start`, systemd, Procrun hay launcher khác.
- [ ] Ghi nhận `CATALINA_HOME`/`CATALINA_BASE` và process/service account.
- [ ] Phân biệt `catalina.out` với `catalina.YYYY-MM-DD.log` và access log.
- [ ] Đã xác định stdout/stderr đang tới terminal, file, journal hay container runtime.
- [ ] `CATALINA_OUT` chỉ được dùng khi script/launcher có hỗ trợ và thực sự áp dụng.
- [ ] Không kỳ vọng `catalina.out` khi dùng `catalina.sh run` không có redirect riêng.
- [ ] Có ConsoleHandler/AsyncFileHandler được chọn có chủ đích, tránh trùng bản không cần thiết.
- [ ] Không nhầm mức JULI `FINE` với mức `DEBUG` của SLF4J/Logback.
- [ ] `ServletContext.log`, System.out/err và framework appender có đường xử lý riêng.
- [ ] AccessLogValve được bật, thu gom và bảo vệ theo mục tiêu observability.
- [ ] File handler/collector có UTF-8, rotation/retention phù hợp.
- [ ] `catalina.out` hoặc file console redirect có chính sách rotation, quota và alert riêng.
- [ ] Không xóa hoặc rename file đang mở tùy tiện để xử lý log lớn.
- [ ] systemd unit có stdout/stderr và process lifecycle phù hợp; không mix forking với Type=simple.
- [ ] Container runtime thu stdout/stderr; file JULI vẫn có collector nếu cần.
- [ ] Windows service đã kiểm tra `--LogPath`, `--StdOutput`, `--StdError` và ServiceName.
- [ ] JVM fatal error/GC/JFR/heap dumps có đường lưu và quyền bảo mật riêng.
- [ ] Log không ghi secret/cookie/token; có redaction, retention và quyền đọc tối thiểu.
- [ ] Có correlation ID và biết các trường do proxy/IdP đáng tin tạo.
- [ ] Đã thử startup, request lỗi, restart, file rotation và log collector trên staging.
- [ ] Runbook ghi rõ người trực ca phải mở nơi nào trước khi điều tra incident.

## Kết luận

`catalina.out` không phải cơ chế logging mặc định của Java hay toàn bộ Tomcat; nó chủ yếu là **file nhận stdout/stderr do nhánh Unix `catalina.sh start` redirect**. Khi chuyển sang `catalina.sh run`, systemd, Docker/Kubernetes, Windows Procrun hoặc embedded Tomcat, đích đến của console output thay đổi. Trong khi đó, JULI `ConsoleHandler` và `AsyncFileHandler` vẫn hoạt động theo `logging.properties`, nên một thông báo có thể xuất hiện ở hai nơi khác nhau. `AccessLogValve` và logging framework trong WAR là những tuyến riêng cần quản trị độc lập.

Đối với production, hãy **chọn một kiến trúc thu log rõ ràng**, kiểm tra đúng launcher và streams, bảo vệ những lỗi chỉ xuất hiện ở stdout/stderr, tránh duplicate không cần thiết, giới hạn dung lượng và thực hành rotation/retention có kiểm chứng. Nếu biết rõ message đi từ nguồn nào qua handler nào tới supervisor hoặc file nào, việc chẩn đoán “mất log”, “log trùng” hay “catalina.out đầy đĩa” sẽ nhanh và đáng tin cậy hơn nhiều.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Windows Service How-To](https://tomcat.apache.org/tomcat-11.0-doc/windows-service-howto.html)
- [Apache Tomcat 11 — Introduction (CATALINA_HOME và CATALINA_BASE)](https://tomcat.apache.org/tomcat-11.0-doc/introduction.html)
- [Apache Tomcat 11 — Tomcat Setup](https://tomcat.apache.org/tomcat-11.0-doc/setup.html)
- [Apache Tomcat 11 — AccessLogValve Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Context: swallowOutput](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat source — catalina.sh (check installed release)](https://github.com/apache/tomcat/blob/main/bin/catalina.sh)
- [Linux systemd — systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)
- [Docker Docs — View container logs](https://docs.docker.com/engine/logging/)
- [Kubernetes Docs — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/)
