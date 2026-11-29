# catalina, localhost và log của ứng dụng

Khi một ứng dụng Java chạy trên Apache Tomcat gặp lỗi, câu hỏi đầu tiên của người vận hành thường là: **nên mở catalina log, localhost log hay log riêng của ứng dụng?** Cùng một sự cố khởi động WAR có thể tạo thông điệp ở nhiều nơi; ngược lại, một lỗi nghiệp vụ trong Servlet có thể không xuất hiện trong file catalina nào. Nếu không hiểu cơ chế ghi và định tuyến log, rất dễ bỏ sót stack trace quan trọng, nhầm lỗi container với lỗi ứng dụng hoặc kết luận nhầm rằng Tomcat không ghi log.

Bài học thuộc chương **Nhật ký** trong module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Mục tiêu là hiểu vai trò của các luồng log thường gặp, mối quan hệ với **JULI**, **java.util.logging**, **Console/stdout/stderr**, framework logging của ứng dụng và access log; sau đó xây dựng quy trình điều tra, định dạng, thu thập, bảo mật và lưu giữ log phù hợp cho môi trường production.

Điểm cốt lõi: **catalina.YYYY-MM-DD.log**, **localhost.YYYY-MM-DD.log**, **catalina.out**, **application.log** và **localhost_access_log.YYYY-MM-DD.txt** không phải năm tên gọi của cùng một luồng sự kiện. Chúng có chủ sở hữu, cách sinh, nội dung và cơ chế rotation khác nhau. Tên file thực tế còn tùy phiên bản Tomcat, cấu hình, cách khởi động và hệ thống thu thập log.

## 1. Bản đồ các loại log trong Tomcat

| Nguồn hoặc tên thường gặp | Bên phát sinh | Nội dung tiêu biểu | Lưu ở đâu? |
|---|---|---|---|
| **catalina.YYYY-MM-DD.log** | Logger và handler JULI của Tomcat | Lifecycle chung, Connector, service, Engine và các sự kiện container | Thường dưới CATALINA_BASE/logs nếu có file handler tương ứng |
| **localhost.YYYY-MM-DD.log** | Logger của Catalina Host/Context | Sự kiện liên quan web application/Context trên virtual Host localhost; lỗi khởi tạo webapp, một số ServletContext log | Thường dưới CATALINA_BASE/logs nếu được cấu hình |
| **catalina.out** | Shell/startup wrapper chuyển stdout/stderr vào file | System.out, System.err, thông điệp ConsoleHandler, stack trace gửi ra process streams | Thường có khi chạy qua catalina.sh start trên Unix/Linux; không phải file JULI mặc định |
| **Log ứng dụng** | Code Java và logging framework trong WAR | Lỗi nghiệp vụ, các bước xử lý request, event bảo mật, audit, trace | Console, file riêng hoặc logging pipeline do ứng dụng cấu hình |
| **Access log** | AccessLogValve hoặc proxy HTTP | Một bản ghi theo request: method, URL, status, duration, bytes... | File theo cấu hình AccessLogValve; độc lập với JULI |
| **Manager/host-manager log** | Logger của các ứng dụng quản trị Tomcat | Sự kiện quản trị/deploy theo các logger được cấu hình | Các file/handler riêng, nếu ứng dụng và handler được bật |
| **Journal/container logs** | systemd, Docker, Kubernetes, supervisor | Dữ liệu stdout/stderr mà runtime thu thập | journalctl, docker logs, kubectl logs hoặc central log store |

Ví dụ một cấu trúc file có thể thấy trên instance truyền thống:

~~~text
CATALINA_BASE/
  conf/
    logging.properties
    server.xml
  logs/
    catalina.2026-11-28.log
    localhost.2026-11-28.log
    manager.2026-11-28.log
    host-manager.2026-11-28.log
    localhost_access_log.2026-11-28.txt
    catalina.out
  webapps/
    orders.war
~~~

Đây là **ví dụ**, không phải danh sách file bắt buộc. Một instance chạy trong container có thể không tạo catalina.out; một ứng dụng có thể ghi JSON vào stdout; một Host khác tên localhost có thể dùng logger/file được định tuyến riêng; một instance đã tắt AccessLogValve có thể không có file access log.

### Cần nhớ ba câu hỏi

1. **Ai phát sự kiện?** Tomcat core, Context, Servlet ứng dụng, framework logging, access logger hay proxy?
2. **Sự kiện đi qua logger/handler/appender nào?** JULI, ConsoleHandler, AsyncFileHandler, Logback FileAppender, v.v.
3. **Ai giữ dữ liệu cuối cùng?** File local, systemd journal, container stdout, sidecar hay hệ thống log tập trung?

Không trả lời câu hỏi thứ ba bằng cách đoán từ tên file. Phải kiểm tra cấu hình **đang chạy** của đúng instance.

## 2. CATALINA_HOME và CATALINA_BASE: xác định đúng nơi đọc log

Tomcat phân biệt:

- **CATALINA_HOME**: nơi chứa bản cài và các thư viện/runtime dùng chung.
- **CATALINA_BASE**: nơi chứa cấu hình, webapps, work/temp/logs của một instance cụ thể.

Nếu một máy có nhiều instance dùng chung CATALINA_HOME, mỗi instance thường có **CATALINA_BASE riêng**, và do đó có thể có file logging.properties, thư mục logs và port riêng. Đọc nhầm logs của instance khác sẽ làm việc điều tra sai từ đầu.

Ví dụ:

~~~text
/opt/tomcat/                 # CATALINA_HOME
/srv/tomcat-orders/          # CATALINA_BASE cho ứng dụng orders
/srv/tomcat-admin/           # CATALINA_BASE cho ứng dụng admin
~~~

Khi điều tra, xác minh PID, service name, CATALINA_BASE, Host/Context, bản WAR và thời điểm bắt đầu process. Cấu hình file ở CATALINA_BASE chỉ là **dự định**; nếu startup wrapper, systemd hoặc JVM flags ghi đè đường dẫn logging, cần kiểm tra đường cấu hình có hiệu lực.

### Một số lệnh quan sát trên Linux

~~~bash
# Chạy bằng quyền đọc phù hợp; xác định đúng PID trước.
ps -efww | grep '[o]rg.apache.catalina.startup.Bootstrap'

# Tham khảo system properties nếu được cấp quyền dùng jcmd.
jcmd <pid> VM.system_properties

# Theo dõi log của một instance truyền thống.
tail -n 100 /srv/tomcat-orders/logs/catalina.2026-11-28.log
~~~

Trong lệnh jcmd, thay <pid> bằng PID thật. Output system properties hoặc process command line có thể chứa dữ liệu nhạy cảm nếu môi trường đã truyền secret qua JVM arguments: **không dán nguyên output vào ticket/chat**. Khi điều tra chỉ ghi lại những thông tin không nhạy cảm như catalina.base, đường dẫn config và version.

## 3. JULI: cơ chế logging của chính Tomcat

Tomcat sử dụng **JULI (Java Util Logging Implementation)** dựa trên API java.util.logging nhưng cung cấp cơ chế LogManager và handlers phù hợp môi trường nhiều classloader/web application. Một số class thường gặp:

- **org.apache.juli.ClassLoaderLogManager**: LogManager có khả năng làm việc với classloader và cấu hình logging phù hợp Tomcat.
- **org.apache.juli.AsyncFileHandler**: handler ghi file có cơ chế xử lý bất đồng bộ; dùng cho các file như catalina.* hoặc localhost.* khi được cấu hình.
- **org.apache.juli.FileHandler**: handler ghi file đồng bộ.
- **org.apache.juli.OneLineFormatter**: định dạng một sự kiện gần như trên một dòng chính, có thể kèm stack trace khi có exception.
- **java.util.logging.ConsoleHandler**: gửi log được định tuyến đến console stream, thường stderr.

Điểm quan trọng: **JULI không phải tên một file log**. Nó là một phần của cơ chế chọn logger, level, handler, formatter và đích ghi.

~~~mermaid
flowchart TD
    T["Tomcat core / Catalina Context"] --> J["JUL / JULI logger"]
    A["Ứng dụng dùng java.util.logging"] --> J
    J --> R["Logger level + handlers + useParentHandlers"]
    R --> F1["AsyncFileHandler: catalina.*"]
    R --> F2["AsyncFileHandler: localhost.*"]
    R --> F3["ConsoleHandler: stderr"]
    F3 --> X["catalina.out hoặc journal/container logs"]
    B["Ứng dụng dùng SLF4J/Logback/Log4j2"] --> L["Appenders riêng của framework"]
    L --> X
    L --> F4["application.log hoặc central log store"]
    H["AccessLogValve"] --> F5["Access log riêng"]
~~~

Sơ đồ lược giản: một logger có thể dùng nhiều handlers và **cùng một event có thể xuất hiện ở cả file và console**, tùy cấu hình level, parent handler và cách startup thu stdout/stderr. Đồng thời appender framework có thể bridge JUL theo cách riêng; phải kiểm tra thực tế trước khi kết luận luồng nào nhận event.

### Cấp độ log của JUL

| JUL level | Ý nghĩa thực hành | Gần tương ứng với framework thường gặp |
|---|---|---|
| SEVERE | Lỗi nghiêm trọng, xử lý thất bại | ERROR |
| WARNING | Dấu hiệu bất thường, nguy cơ lỗi | WARN |
| INFO | Lifecycle, sự kiện vận hành quan trọng | INFO |
| CONFIG | Thông tin cấu hình | Không có đối ứng chính xác trong mọi framework |
| FINE | Chi tiết chẩn đoán | DEBUG gần đúng |
| FINER / FINEST | Chi tiết hơn, có thể rất lớn | TRACE gần đúng |

Đây là mapping **để hiểu**, không phải phép đổi cơ học giữa JUL và SLF4J/Logback. Một sự kiện chỉ được ghi khi qua các kiểm tra level của logger/handler và cơ chế routing tương ứng. Nâng level một handler lên FINEST không bảo đảm logger gốc phát FINEST, và ngược lại.

## 4. File catalina: nhật ký cấp container

Trong cấu hình JULI phổ biến, logger/handler mang tên catalina ghi các sự kiện phục vụ **Tomcat container**, ví dụ:

- Khởi động/dừng Catalina service, Engine, Connector.
- Thông tin version, môi trường hoặc thành phần runtime khi startup.
- Các cảnh báo cấu hình Connector/SSL/TLS, deploy, lifecycle.
- Vấn đề khởi tạo thành phần container, Manager, Realm, JNDI resources.
- Exception được một logger của Tomcat ghi và được route về handler catalina.

Ví dụ một phần log minh họa:

~~~text
28-Nov-2026 10:00:01.015 INFO [main] org.apache.catalina.startup.Catalina.start Server startup in [1234] milliseconds
28-Nov-2026 10:02:19.200 WARNING [main] org.apache.catalina.startup.HostConfig.deployWAR Deployment raised a warning
~~~

Các dòng trên là dữ liệu mô phỏng, **không phải** output đo được của một server thật. Tên logger và formatter có thể khác theo phiên bản, ngôn ngữ hoặc cấu hình.

Một quy tắc thực hành: khi Tomcat **không khởi động**, Connector không mở cổng, TLS cấu hình sai hoặc deploy WAR thất bại, hãy kiểm tra catalina, console/startup log và localhost theo thứ tự phù hợp. Không kỳ vọng mọi stack trace khởi động đều nằm duy nhất trong catalina.

### Tên file không đồng nghĩa phạm vi tuyệt đối

Handler catalina thường được gắn với root logger của JULI, nên một số event của ứng dụng dùng JUL có thể chảy vào catalina nếu không có cấu hình handler riêng hoặc propagation được giữ. Ngược lại, một event Tomcat liên quan Context có thể được gửi sang localhost handler. **Phải đọc logger name và handler routing**, không chỉ tên file.

## 5. File localhost: nhật ký liên quan Host và Context

Với Host mặc định thường có tên **localhost**, Tomcat có thể cấu hình một logger JULI theo nhánh Catalina Host/Context để ghi vào **localhost.YYYY-MM-DD.log**. Trong file này thường tìm được những thông tin gắn với vòng đời hoặc xử lý của **web application**:

- Context khởi động hoặc dừng, lỗi khi khởi tạo listener, filter và servlet.
- Thông điệp được ghi qua một số API logging của ServletContext.
- Exception được container bắt và ghi theo logger của Host/Context.
- Lỗi liên quan deploy/khởi tạo một ứng dụng mà logger tương ứng được route đến handler localhost.

Ví dụ nội dung giả định:

~~~text
28-Nov-2026 10:04:01.200 SEVERE [main] org.apache.catalina.core.StandardContext.startInternal One or more listeners failed to start
28-Nov-2026 10:04:01.230 SEVERE [main] org.apache.catalina.core.StandardContext.startInternal Context [/orders] startup failed due to previous errors
~~~

Nếu ứng dụng **orders.war** deploy thành Context /orders và báo lỗi khởi tạo bean, không nên chỉ tìm trong catalina.*. Hãy tìm cả localhost.*, console log và log framework của WAR. Một exception nguyên nhân gốc có thể nằm trong ứng dụng hoặc xuất hiện trước thông điệp cuối của StandardContext.

### Vì sao tên localhost gây nhầm?

localhost trong tên file mặc định thường gắn với **virtual Host của Catalina**, không khẳng định request đến từ máy localhost hoặc chỉ có địa chỉ 127.0.0.1 mới được ghi log.

Tomcat có thể có nhiều virtual Hosts:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost" appBase="webapps" />
    <Host name="app.example.com" appBase="webapps-app" />
</Engine>
~~~

Nếu Host không phải localhost, tên logger/handler và file tương ứng **có thể khác** hoặc sự kiện có thể chảy về handler root, tùy cấu hình logging.properties. Không tự tạo một file localhost khác cho từng Host chỉ bằng cách thay tên Host trong server.xml: phải thiết kế logger routing.

### ServletContext.log khác logger nghiệp vụ

ServletContext cung cấp phương thức log để ứng dụng ghi thông điệp qua cơ chế logging của container:

~~~java
import jakarta.servlet.ServletContext;

public void recordContextEvent(ServletContext context) {
    context.log("Orders application startup check completed");
}
~~~

Đường log thực tế phụ thuộc Context logger, JULI handler và cấu hình ứng dụng. **ServletContext.log không tương đương việc gọi SLF4J logger** hoặc ghi System.out.println. Nó hữu ích để hiểu các thông điệp container-context, nhưng không phải lý do bắt toàn bộ log nghiệp vụ đi qua ServletContext.

Với Tomcat 9, các import Servlet API dùng namespace javax.servlet; Tomcat 10.1/11 dùng jakarta.servlet.

## 6. catalina.out: stdout và stderr, không phải một JULI logger

**catalina.out** thường xuất hiện khi Tomcat được khởi động trên Unix/Linux thông qua script **catalina.sh start** theo kiểu truyền thống. Script có thể chuyển stdout và stderr của JVM tới file, ví dụ dưới CATALINA_BASE/logs. Tên file và cách redirect có thể được điều chỉnh qua startup environment/wrapper.

File này có thể chứa:

- Dữ liệu in bởi System.out.println hoặc System.err.println.
- ConsoleHandler của JULI, khi handler ấy gửi ra stderr.
- ConsoleAppender của Logback/Log4j2 được ứng dụng cấu hình.
- Một số exception chưa được xử lý hoặc thông điệp bootstrap/JVM in ra process streams.
- Thông điệp của thư viện bên thứ ba ghi trực tiếp ra console.

**Không phải mọi event trong catalina.YYYY-MM-DD.log đều phải có trong catalina.out**, và không phải mọi dòng catalina.out đều được lưu trong file JULI. Điều này phụ thuộc việc các logger có đồng thời ConsoleHandler, file handler, level và propagation hay không.

### Khi nào catalina.out không tồn tại?

| Môi trường chạy | Đích stdout/stderr thường gặp | Chú ý |
|---|---|---|
| catalina.sh start trên Unix/Linux theo cấu hình truyền thống | catalina.out hoặc đường dẫn chỉ định | Script/wrapper có thể thay đích redirect |
| catalina.sh run ở foreground | stdout/stderr của terminal hoặc service supervisor | Không nhất thiết có catalina.out |
| systemd service | systemd journal hoặc file do unit/launcher cấu hình | Dùng journalctl cho đúng unit |
| Docker/Kubernetes | container stdout/stderr, log driver/collector | Dùng docker logs hoặc kubectl logs cho đúng container |
| Windows Service | Log theo service wrapper, JULI files, console capture tùy cấu hình | Không mặc định có catalina.out kiểu Unix |

Vì vậy, **không tìm thấy catalina.out không tự chứng minh Tomcat đã mất khả năng logging**. Hãy xác định cách JVM đang được khởi động và runtime đã gắn process streams vào đâu.

### catalina.out và vấn đề rotation

Các file catalina.* có thể được JULI FileHandler chia theo ngày và có chính sách retention. **catalina.out là file capture stdout/stderr của script**, nên không mặc nhiên được JULI quay vòng hoặc xóa sau một số ngày.

Nếu không có logrotate/chính sách của supervisor, catalina.out có thể tăng không giới hạn và làm đầy ổ đĩa. Nhưng thao tác xóa hoặc đổi tên file đang được process mở có thể không giải phóng dung lượng ngay; hành vi phụ thuộc file descriptor và cơ chế redirect. Cần dùng runbook rotation phù hợp với kiểu process/service và quan sát open file handles trước khi can thiệp production.

## 7. Log ứng dụng: có thể dùng JUL, SLF4J, Logback hoặc Log4j2

Tomcat quản lý lifecycle của WAR nhưng **không bắt buộc mọi ứng dụng phải ghi log bằng JULI**. Ứng dụng Spring, Jakarta EE hoặc Servlet thuần có thể chọn thư viện logging theo framework.

Một số trường hợp điển hình:

| Code ứng dụng dùng | API phát event | Cấu hình quyết định đích |
|---|---|---|
| java.util.logging | Logger.log(Level,...) | JUL/JULI LogManager, logging.properties và handlers |
| ServletContext.log | ServletContext | Container logger/Host/Context routing |
| SLF4J + Logback | LoggerFactory / Logger | logback.xml hoặc cấu hình framework ứng dụng |
| SLF4J + Log4j2 | SLF4J facade | log4j2.xml/properties và appenders |
| Log4j2 API trực tiếp | LogManager.getLogger | Log4j2 configuration |
| System.out/System.err | Process output streams | Wrapper, supervisor, ConsoleHandler không bắt buộc tham gia |

**Ứng dụng dùng Logback không tự chuyển log vào localhost.log** chỉ vì chạy trên Host localhost. Và Tomcat JULI không tự đọc file logback.xml rồi dùng appender ấy cho mọi logger của container.

### Ví dụ java.util.logging trong Servlet

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;

public final class OrderService {
    private static final Logger LOGGER =
            Logger.getLogger(OrderService.class.getName());

    public void submitOrder(String requestId) {
        try {
            // Gọi nghiệp vụ thực tế ở đây.
            LOGGER.log(Level.INFO, "Order accepted, requestId={0}", requestId);
        } catch (RuntimeException ex) {
            LOGGER.log(Level.SEVERE, "Order processing failed", ex);
            throw ex;
        }
    }
}
~~~

Nếu ứng dụng không cấu hình riêng JUL handler, event có thể kế thừa cấu hình JULI của container. Tuy nhiên một file **WEB-INF/classes/logging.properties** hoặc một bridge logging có thể thay đổi định tuyến. Để xác minh, hãy kiểm tra **logger name** và cấu hình classloader/framework của đúng WAR.

### Ví dụ SLF4J với Logback

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class PaymentHandler {
    private static final Logger LOG =
            LoggerFactory.getLogger(PaymentHandler.class);

    public void handle(String requestId) {
        LOG.info("Payment request received, requestId={}", requestId);
    }
}
~~~

Nếu Logback được ứng dụng cấu hình ConsoleAppender, event có thể đi tới stdout rồi vào journal/container logs/catalina.out. Nếu có FileAppender, ứng dụng có thể ghi file riêng. **Tomcat không quyết định đích chỉ dựa trên tên class**.

Ví dụ logback.xml ưu tiên console để một log collector tập trung thu thập:

~~~xml
<configuration>
    <appender name="STDOUT"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [%thread] %logger{40} - %msg%n</pattern>
        </encoder>
    </appender>
    <root level="INFO">
        <appender-ref ref="STDOUT"/>
    </root>
</configuration>
~~~

Đây là ví dụ cấu hình **log của ứng dụng Logback**, không phải file JULI logging.properties và không thể dùng nguyên XML này để cấu hình Tomcat core. Ở production nên bổ sung correlation ID, log format chuẩn hóa, masking, sampling và phân loại sự kiện bảo mật theo chính sách.

## 8. Cấu hình logging.properties để hiểu JULI routing

Trong một Tomcat instance truyền thống, cấu hình JULI thường nằm ở **CATALINA_BASE/conf/logging.properties**. Khi khởi động bằng các script mặc định, Tomcat có thể thiết lập JVM để sử dụng org.apache.juli.ClassLoaderLogManager và đường dẫn logging.properties tương ứng. Với systemd/custom bootstrap/container image, phải kiểm tra các JVM options và cấu hình thực sự được sử dụng.

Một bản cấu hình **rút gọn để học**:

~~~properties
# Những handler mà LogManager có thể khởi tạo.
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2localhost.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

# Root logger ghi file catalina và console.
.handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
            java.util.logging.ConsoleHandler

1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat-orders/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.suffix = .log
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

2localhost.org.apache.juli.AsyncFileHandler.level = INFO
2localhost.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat-orders/logs
2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.
2localhost.org.apache.juli.AsyncFileHandler.suffix = .log
2localhost.org.apache.juli.AsyncFileHandler.encoding = UTF-8

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter

# Logger tương ứng Host localhost.
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = 2localhost.org.apache.juli.AsyncFileHandler
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].useParentHandlers = false
~~~

Đây **không phải bản thay thế hoàn chỉnh** cho logging.properties của Tomcat. Bản thực có thể còn logger, handler của Manager/host-manager, retention, formatter và các cấu hình theo nhánh Tomcat. Không thay nguyên file bằng đoạn minh họa: phải so sánh với cấu hình của instance đang chạy, lưu dự phòng và có kế hoạch rollback.

### Ý nghĩa các nhóm property

| Property/nhóm | Vai trò |
|---|---|
| handlers | Danh sách handler để LogManager quản lý/khởi tạo |
| .handlers | Handler gắn với root logger |
| 1catalina....level | Mức tối thiểu handler ghi ra file catalina |
| 1catalina....directory | Thư mục lưu file; process cần quyền ghi |
| 1catalina....prefix và suffix | Hình dạng tên file |
| 2localhost.... | Cấu hình handler log của Host |
| org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers | Gắn Host logger với localhost handler |
| useParentHandlers | Có cho event chảy tiếp lên các logger cha hay không |
| java.util.logging.ConsoleHandler | Handler ghi ra process console stream |

**Hai cấp lọc cần kiểm tra:** logger.level và handler.level. Nếu logger chỉ phát INFO trở lên, hạ mức handler xuống FINE vẫn không tạo được những event FINE đã bị logger loại bỏ. Ngược lại, nếu logger cho FINE nhưng handler chỉ ghi INFO, event FINE không tới file.

### useParentHandlers và log bị nhân đôi

Giả sử logger của một Context có handler file riêng nhưng cũng được phép truyền event lên root logger:

~~~text
Context logger
  -> localhost AsyncFileHandler
  -> parent/root
       -> catalina AsyncFileHandler
       -> ConsoleHandler
~~~

Một sự kiện có thể được ghi ở **localhost, catalina và stdout/stderr**. Nếu script capture console vào catalina.out, người vận hành thấy nhiều bản giống nhau. Đây không nhất thiết là ba exception khác nhau.

Nếu đặt useParentHandlers=false, event có thể chỉ vào handler được gắn trực tiếp và không còn lên root. Nhưng đặt sai có thể làm mất log ở kênh collector đang giám sát. Cần xác định pipeline quan sát trước khi thay; ưu tiên đo event trùng theo logger name, timestamp và request ID.

### AsyncFileHandler và hành vi khi quá tải

AsyncFileHandler giúp việc ghi log không phải luôn chờ thao tác I/O file trực tiếp của caller. Nhưng “async” **không đồng nghĩa bảo đảm không bao giờ mất event**:

- Khi máy dừng/crash, buffer hoặc queue chưa flush có thể mất.
- Khi disk đầy hoặc chậm, queue/handler có thể chịu backpressure, mất event hoặc gặp lỗi theo implementation/cấu hình.
- Tăng DEBUG/FINE trên toàn container có thể làm tăng nhiều lần số event và chi phí.
- Cần theo dõi disk, inode, quyền file và hiệu năng log collector.

Đừng coi log local là nơi lưu trữ bền vững duy nhất của dữ liệu audit quan trọng. Những event yêu cầu bảo toàn cao cần thiết kế audit pipeline riêng, có cơ chế retry/retention và chính sách dữ liệu.

## 9. Log riêng theo web application và classloader

Trong môi trường nhiều WAR cùng một Tomcat, có thể muốn ứng dụng /orders, /inventory và /reports có log riêng. JULI hỗ trợ khả năng cấu hình logger theo web application/classloader; một ứng dụng sử dụng JUL có thể dùng **WEB-INF/classes/logging.properties** theo cơ chế Tomcat hỗ trợ.

Ví dụ một cấu hình JULI theo ứng dụng, đặt trong artifact ở vị trí phù hợp:

~~~properties
handlers = 1orders.org.apache.juli.AsyncFileHandler

.handlers = 1orders.org.apache.juli.AsyncFileHandler

1orders.org.apache.juli.AsyncFileHandler.level = INFO
1orders.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat-orders/logs
1orders.org.apache.juli.AsyncFileHandler.prefix = orders.
1orders.org.apache.juli.AsyncFileHandler.suffix = .log
1orders.org.apache.juli.AsyncFileHandler.encoding = UTF-8
~~~

Ví dụ cho thấy **một hướng cấu hình JULI**, không phải khuyến nghị đặt cùng đường dẫn/handler cho tất cả WAR. Những property mà một classloader được phép dùng, cách Tomcat tìm file và event từ logger của container có nhận config của webapp hay không cần kiểm tra theo đúng phiên bản và cấu trúc classloader. Một WAR dùng Logback/Log4j2 sẽ có cơ chế riêng và không tự chuyển sang cấu hình JULI như trên.

### Những rủi ro khi dùng file log riêng

1. WAR có thể không được quyền ghi vào /srv/tomcat-orders/logs do process chạy với least privilege.
2. Hai webapp dùng cùng prefix/directory có thể ghi trùng đích, gây khó phân biệt hoặc tranh chấp.
3. Redeploy có thể tạo classloader mới; nếu thư viện logging giữ thread, FileAppender hoặc reference tới classloader cũ, có thể sinh leak.
4. File log trong chính thư mục exploded WAR hoặc webroot có thể bị xóa khi redeploy hoặc vô tình được truy cập qua HTTP.
5. Một ứng dụng tự cấu hình root logger toàn JVM hoặc bridge logging sai có thể ảnh hưởng các app khác; cần hiểu phạm vi ClassLoaderLogManager và library integration.

Đặt log **ngoài webroot và thư mục work/temp**, dùng đường dẫn rõ ràng, quản lý quyền file, retention và không để lifecycle deploy WAR xóa dữ liệu cần giữ.

## 10. Access log là một hệ thống ghi khác

**AccessLogValve** của Tomcat ghi thông tin về request HTTP, thường theo một mẫu field. Nó có thể ghi status, thời gian xử lý, địa chỉ client, request line và correlation ID. Cơ chế này **khác JULI file handler**, dù log cũng nằm dưới CATALINA_BASE/logs và có thể mang từ localhost trong tên.

Ví dụ cấu hình một AccessLogValve tại Host (trích đoạn trong server.xml):

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="localhost_access_log"
           suffix=".txt"
           pattern="%a %t &quot;%r&quot; %s %b %D %{X-Request-ID}i"/>
</Host>
~~~

Một số field trong ví dụ:

| Pattern | Thông tin |
|---|---|
| %a | Địa chỉ client được Tomcat nhìn thấy, có thể ảnh hưởng bởi proxy/RemoteIpValve |
| %t | Thời gian request |
| %r | Request line, thường gồm method và request target |
| %s | HTTP response status |
| %b | Số byte body response theo cách AccessLogValve tính |
| %D | Thời gian xử lý trong milliseconds của AccessLogValve |
| %{X-Request-ID}i | Giá trị request header X-Request-ID do proxy/app truyền |

**Không coi %r là dữ liệu vô hại:** query string có thể chứa token hoặc thông tin riêng tư. Hãy chuẩn hóa/redact nếu chính sách yêu cầu, và không đặt password hoặc bearer token trong query URL. X-Request-ID do client gửi cũng cần được proxy validate/ghi đè để tránh injection hoặc giá trị tùy ý trong log.

### Phân biệt hai file dễ nhầm

~~~text
localhost.2026-11-28.log             # JULI: sự kiện Host/Context
localhost_access_log.2026-11-28.txt  # AccessLogValve: request/response
~~~

Nếu khách hàng nói GET /orders/status trả 500 lúc 10:04:15, access log giúp xác định **request nào, HTTP status và thời gian xử lý**. Còn localhost/catalina/application log giúp tìm **exception hoặc quyết định của code** gây ra 500. Thường phải liên kết cả hai.

### Access log của reverse proxy

Nếu Tomcat nằm sau Nginx hoặc ingress, log proxy còn có thể chứa status của upstream, upstream response time và route backend. Một 502 do proxy không kết nối được Tomcat sẽ **không nhất thiết có một dòng access log tương ứng trong Tomcat**; xem proxy log trước. Với TLS termination, client IP thực cần được định nghĩa qua trusted proxies; không tự tin mọi X-Forwarded-For đều đúng.

## 11. Log không tự tìm nhau: cách ghép request với lỗi ứng dụng

Một request có thể có ba dòng ở các hệ thống khác nhau:

~~~text
[proxy-access] request_id=req-42 status=500 upstream=10.0.1.12
[tomcat-access] GET /orders/checkout status=500 duration_ms=91 request_id=req-42
[app-log] ERROR requestId=req-42 operation=checkout code=PAYMENT_TIMEOUT
~~~

Đây là dữ liệu ví dụ. **Request ID** giúp liên kết các bản ghi theo cùng transaction; nếu không có, việc dò bằng timestamp, thread name và URL có thể sai khi có nhiều request đồng thời.

### Một pipeline tương quan tối thiểu

~~~mermaid
flowchart LR
    B["Client"] --> P["Reverse proxy tạo/validate request ID"]
    P --> T["Tomcat AccessLogValve ghi request ID"]
    T --> F["Filter của WAR đặt correlation ID vào logging context"]
    F --> S["Servlet/Service phát application log"]
    S --> O["Central log store + trace"]
    T --> O
    P --> O
~~~

Tại Filter đầu vào, ứng dụng có thể đặt correlation ID vào MDC của SLF4J hoặc một cơ chế tương đương, rồi **xóa nó trong finally** để tránh leak sang request khác khi worker thread được tái sử dụng. Với Servlet async, Executor hoặc messaging callback, cần truyền context một cách chủ động; MDC không mặc nhiên lan sang mọi thread.

Correlation ID **không phải authentication token**. Tránh cho client chọn tùy ý một ID dài hoặc có ký tự điều khiển và không ghi nguyên Authorization/JSESSIONID trong request logs.

## 12. Tomcat dưới systemd, Docker và Kubernetes

Trên production, cách khởi động Tomcat quyết định phần lớn câu trả lời cho câu hỏi **“console log nằm ở đâu?”**:

### Tomcat chạy bằng systemd

Một unit chạy Tomcat foreground có thể để stdout/stderr đi vào systemd journal:

~~~bash
# Theo dõi đúng unit đã được người vận hành xác nhận.
journalctl -u tomcat-orders.service --since "2026-11-28 09:00:00" --no-pager

# Xem các dòng mới, theo dõi liên tục.
journalctl -u tomcat-orders.service -f
~~~

Nếu unit redirect StandardOutput/StandardError sang nơi khác, journal có thể không có toàn bộ log. JULI FileHandler vẫn có thể ghi riêng dưới CATALINA_BASE/logs. Kiểm tra unit và process đang chạy thay vì tự tạo catalina.out.

### Tomcat chạy trong Docker

Khi Tomcat là process foreground (hoặc process được entrypoint giám sát đúng cách), stdout/stderr thường được Docker thu thập:

~~~bash
docker logs --tail 200 tomcat-orders
docker logs --since 30m tomcat-orders
~~~

Những lệnh này chỉ thấy stream mà Docker log driver ghi lại. Nếu ứng dụng dùng FileAppender bên trong filesystem container, file đó **không tự xuất hiện** trong docker logs, và có nguy cơ mất khi container bị thay thế nếu không dùng volume/shipper đúng cách.

### Tomcat chạy trong Kubernetes

~~~bash
# Tên namespace/pod/container minh họa.
kubectl logs -n orders pod/tomcat-orders-0 -c tomcat --tail=200

# Nếu container trước đó đã restart, xem log của instance trước khi runtime còn giữ.
kubectl logs -n orders pod/tomcat-orders-0 -c tomcat --previous
~~~

Log được runtime/collector giữ trong giới hạn retention. Nếu pod đã bị xóa, node rotated logs hoặc collector không lưu lại, lệnh logs có thể không truy cập được dữ liệu cần điều tra. Với hệ thống production, nên đẩy log đến store tập trung có retention độc lập với vòng đời pod.

### Nên ghi file hay stdout?

| Phương án | Ưu điểm | Điểm phải quản lý |
|---|---|---|
| JULI file handlers | Phân loại catalina/localhost rõ, xem trực tiếp trên host | Disk, quyền file, rotation, shipper, crash-loss |
| Appenders của WAR ghi file | Phân tách theo ứng dụng/format | Permission, rolling policy, redeploy, collector |
| Console/stdout/stderr | Hợp container, journal và logging pipeline | Định dạng thống nhất, duplicate, backpressure của runtime |
| Centralized logging | Tìm theo trace/request ID, nhiều node, retention | TLS, access control, masking, throughput và chi phí |

Không có một cách bắt buộc cho mọi môi trường. Thường container-native deployment ưu tiên console có cấu trúc + collector, trong khi instance truyền thống có thể vẫn dùng JULI daily files. Quan trọng là **không đánh mất sự kiện và không ghi trùng không kiểm soát**.

## 13. Level và formatter: tăng chi tiết đúng phạm vi

Một câu hỏi phổ biến là: “Tại sao INFO có mà FINE/DEBUG không thấy?” Có ít nhất bốn nguyên nhân:

1. Logger của package/class không được bật đủ chi tiết.
2. Handler/appender đích lọc sự kiện theo level cao hơn.
3. Event đã đi sang một đích khác do logger/parent handler routing.
4. Ứng dụng dùng logging framework khác JULI, nên sửa logging.properties không ảnh hưởng event mong muốn.

### Ví dụ tăng JULI log cho một nhóm class cụ thể

~~~properties
org.apache.catalina.startup.level = FINE
org.apache.catalina.startup.handlers = 1catalina.org.apache.juli.AsyncFileHandler

1catalina.org.apache.juli.AsyncFileHandler.level = FINE
~~~

Đây chỉ là đoạn cấu hình **khi handler 1catalina đã có**. Nó nhấn mạnh cần xem cả logger và handler. Không nâng toàn bộ root logger lên FINEST trong production nếu không có thời gian kết thúc, giám sát dung lượng và phương án rollback: lượng log có thể tăng rất nhanh.

Với ứng dụng dùng Logback, level của các package ứng dụng do cấu hình Logback quyết định, ví dụ một logger name com.example.orders:

~~~xml
<logger name="com.example.orders" level="DEBUG"/>
~~~

Đặt dòng trên trong logback.xml của ứng dụng, không trong JULI properties. Khi muốn giảm log noise, ưu tiên thay **package cụ thể hoặc endpoint cụ thể**, không xóa cảnh báo bảo mật từ mọi nguồn.

### Thời điểm cấu hình có hiệu lực

Logging configuration có thể được nạp khi JVM/webapp khởi tạo; một số handler hoặc logging framework hỗ trợ reload, số khác không. Thay file logging.properties trên disk **không bảo đảm** process đang chạy đã cập nhật ngay. Phải xác định cơ chế reload đúng phiên bản/triển khai và lựa chọn thao tác thay đổi an toàn, có thể cần restart instance hoặc redeploy ứng dụng.

Không restart Tomcat production chỉ để thử DEBUG nếu chưa cân nhắc ảnh hưởng lên sessions, WebSocket connections và traffic. Nếu có công cụ quản trị runtime log-level, dùng theo chính sách và ghi lại thời gian hết hạn.

### Formatter và multiline stack trace

Một sự kiện có stack trace có thể trải dài nhiều dòng:

~~~text
28-Nov-2026 11:12:15.005 SEVERE [http-nio-8080-exec-10] com.example.OrderService.submit Failed to submit order
java.lang.IllegalStateException: Database pool exhausted
    at com.example.OrderService.submit(OrderService.java:58)
    at com.example.OrderServlet.doPost(OrderServlet.java:41)
Caused by: java.sql.SQLTransientConnectionException: timeout waiting for connection
~~~

Các dòng là ví dụ. Collector cần hỗ trợ **multiline grouping** hoặc ứng dụng phát structured JSON log để một exception không bị tách thành nhiều event không liên quan. Không nên chỉ grep một dòng đầu rồi bỏ qua phần “Caused by”, vì nguyên nhân gốc thường ở các dòng sau.

### Chuẩn hóa timestamp

Khi Tomcat, proxy và ứng dụng có timezone khác nhau, so khớp sự kiện dễ lệch. Nên:

- Đồng bộ NTP/clock giữa nodes.
- Ưu tiên timestamp UTC hoặc định dạng có offset rõ ràng trong logs tập trung.
- Ghi instance/service/version/request ID để biết event thuộc node nào.
- Khi gom log, chuyển về cùng mốc thời gian mà không sửa mất original timestamp.

Tăng chi tiết log không giải quyết được vấn đề nếu clock drift, thread ID bị nhầm hoặc log collector chậm vài phút.

## 14. Log rotation, retention, file permission và độ bền dữ liệu

Một hệ thống log tốt cần trả lời cả ba câu hỏi: **file có tăng mãi không, ai được đọc và điều gì xảy ra khi disk đầy?**

### Đối với JULI files

Tomcat JULI FileHandler/AsyncFileHandler hỗ trợ quy tắc đặt tên, rotation và một số lựa chọn retention như maxDays theo phiên bản. Ví dụ các property minh họa:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.suffix = .log
1catalina.org.apache.juli.AsyncFileHandler.rotatable = true
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30

2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.
2localhost.org.apache.juli.AsyncFileHandler.suffix = .log
2localhost.org.apache.juli.AsyncFileHandler.rotatable = true
2localhost.org.apache.juli.AsyncFileHandler.maxDays = 30
~~~

Đoạn trên thuộc JULI file handlers, **không áp dụng cho catalina.out, Logback FileAppender hoặc AccessLogValve**. Các handler, thuộc tính, giá trị mặc định và thời điểm dọn cũ phải đối chiếu documentation Tomcat đang chạy. Nếu có external logrotate, tránh cấu hình hai công cụ cùng rotate file theo cách xung đột.

### Đối với catalina.out

catalina.out có thể lớn nhanh khi:

- Logger gửi quá nhiều event vào ConsoleHandler.
- WAR dùng System.out.println trong mỗi request.
- Ứng dụng chuyển stack trace ra stderr lặp liên tục.
- Framework có ConsoleAppender và log level DEBUG/TRACE quá rộng.

Đặt rotation phù hợp với service wrapper hoặc runtime. Khi dùng logrotate, cần hiểu appender/file descriptor mở, phương pháp rename/reopen hoặc copytruncate, rủi ro mất vài dòng khi copytruncate và cách thu thập log sau rotate. Không thực hiện truncate/xóa đột ngột để giải phóng disk mà chưa hiểu tác động lên tiến trình và điều tra sự cố.

### Đối với application logs và access logs

Logback/Log4j2 có cơ chế rolling file riêng; AccessLogValve có thuộc tính rotation/đường dẫn riêng. Cần một kế hoạch retention tổng thể để tránh “catalina chỉ giữ 30 ngày nhưng app giữ vô hạn”. Khi chuyển log lên hệ thống trung tâm, quyết định giữ bản local bao lâu và kiểm soát dữ liệu sau khi hết hạn.

### Quyền file và bí mật

- Account chạy Tomcat chỉ có quyền ghi những file/directory cần thiết.
- Người đọc log phải được phân quyền, tách khỏi quyền sửa config/deploy khi có thể.
- Không đặt file log dưới webroot có thể download bằng HTTP.
- Không đưa password, session ID, Authorization header, access token, JDBC secret hoặc thông tin thanh toán vào log.
- Nếu có dữ liệu cá nhân, áp dụng masking, retention và quyền truy cập phù hợp yêu cầu pháp lý/chính sách.
- Đảm bảo hệ thống log tập trung có TLS, access control và audit truy cập.

Ngay cả access log cũng có thể chứa địa chỉ IP, URL có query, user-agent và ID; không giả định chỉ application logs mới có dữ liệu riêng tư.

## 15. Sự kiện không xuất hiện: tìm theo đường đi, không chỉ theo tên file

| Triệu chứng | Giả thuyết nên kiểm tra | Hướng điều tra |
|---|---|---|
| Không có catalina.out | Tomcat chạy foreground/service/container | Xem unit/journal/container stdout thay vì tạo file |
| catalina.out có log, catalina.* rỗng | File handler chưa bật, level/permission/path sai | logging.properties, error output của JULI |
| localhost.* không có file | Không có handler Host, Host khác tên, event không phát ở logger đó | Logger routing, Host name và config |
| Lỗi deploy chỉ thấy ở localhost.* | Exception được Context logger phát | Tìm các dòng trước/sau và stack trace, đối chiếu catalina |
| INFO ứng dụng thấy ở console nhưng không thấy localhost | WAR dùng ConsoleAppender riêng | Cấu hình Logback/Log4j2 và service output |
| Log ứng dụng xuất hiện hai lần | Parent handlers, bridge hoặc appender trùng | Xác định duplicate path theo logger/thread/requestId |
| Không có DEBUG dù logger được đặt FINE | Handler còn INFO hoặc WAR không dùng JULI | Kiểm tra cả logger level và handler/appender |
| Có 500 trong access log nhưng không có stack trace | Application tự trả 500, log ở pipeline khác hoặc exception đã bị swallow | App exception handler, security filter, external logging |
| Có 502 ở Nginx nhưng không có Tomcat access log | Proxy không gọi được backend hoặc request chưa đến Tomcat | Proxy upstream_status, Connectors, network/TLS |
| Log dừng đột ngột giữa giờ | Disk full, permission, process restart, collector outage | OS disk/inodes, journal, JVM exit, handler errors |
| Log hiển thị sai giờ | JVM timezone khác proxy/collector, time synchronization | Timestamp format/offset/NTP |
| Một WAR không có log sau redeploy | Framework config/classloader đổi, file path mất, appender chưa khởi tạo | Startup logs và cấu hình artifact đang chạy |

Không thể phân biệt tất cả nguyên nhân chỉ bằng một dòng grep. Trong môi trường nhiều node, luôn kiểm tra bạn đang đọc **đúng instance đang xử lý request**.

## 16. Quy trình thực hành: ứng dụng trả HTTP 500

Giả sử người dùng báo rằng POST /orders/checkout trả 500 lúc **10:12 UTC**, request ID là req-2026-48, nhưng trình duyệt chỉ hiển thị “Internal Server Error”.

### Bước 1: xác định request đi qua những tầng nào

Từ log của reverse proxy:

~~~text
10:12:00.180Z request_id=req-2026-48 method=POST uri=/orders/checkout
status=500 upstream_status=500 upstream_addr=10.0.1.12:8080
~~~

Proxy ghi nhận upstream trả 500. Đây là bằng chứng nên tìm tiếp trên backend 10.0.1.12, **không** phải chứng minh chính proxy tạo lỗi. Nếu upstream_status trống hoặc proxy trả 502, hướng điều tra sẽ khác.

### Bước 2: xác minh Tomcat access log

~~~text
10.0.1.5 [28/Nov/2026:10:12:00 +0000] "POST /orders/checkout HTTP/1.1" 500 213 86 req-2026-48
~~~

Từ đây biết Tomcat đã quan sát request với 500 và thời gian xử lý khoảng 86 ms theo mẫu log tương ứng. Không suy ra controller đã chạy: lỗi có thể phát sinh trong Filter, Authenticator, Servlet hoặc error handler.

### Bước 3: tra logger theo phạm vi

| Nhóm | Tìm điều gì? |
|---|---|
| catalina.* | Có restart, Connector error, context stop hoặc lỗi chung ngay trước thời điểm này? |
| localhost.* | Có exception từ Context, Filter, Servlet, error page hoặc sự kiện ứng dụng bị container bắt? |
| application.log hoặc central store | Có requestId=req-2026-48, nghiệp vụ checkout, code lỗi hay stack trace? |
| catalina.out/journal/container logs | Có System.err, ConsoleAppender hoặc stack trace chỉ được in ra process streams? |

Một ứng dụng có thể catch exception và trả 500 mà không ghi log; trong trường hợp đó cần kiểm tra code error mapping hoặc bổ sung audit/log có kiểm soát, không mặc định Tomcat có thể tự suy nguyên nhân từ HTTP status.

### Bước 4: xác định nguyên nhân và ảnh hưởng

Giả sử application log chứa:

~~~text
ERROR requestId=req-2026-48 component=CheckoutService event=payment_authorization_failed
java.util.concurrent.TimeoutException: Payment provider did not respond in 2 seconds
~~~

Khi đó status 500 được trả bởi application sau lỗi downstream, dù Tomcat vẫn tiếp nhận request bình thường. Hành động tiếp theo là xác minh timeout, retry, circuit breaker và idempotency của tích hợp payment, **không** phải tăng verbosity của JULI Catalina hay restart Tomcat một cách máy móc.

### Bước 5: kiểm chứng sau khắc phục

- Cùng request path dưới test account hợp lệ không còn phát lỗi không mong muốn.
- Những request thiếu quyền vẫn bị từ chối đúng chính sách.
- Request ID hiển thị nhất quán ở proxy, Tomcat access và application logs.
- Số lượng exception/500 giảm theo metrics, không chỉ biến mất do đã tắt logging.
- Không có token, session ID hoặc dữ liệu thanh toán bị ghi trong log trong quá trình điều tra.

## 17. Tình huống 1: startup báo Context failed nhưng catalina không có nguyên nhân gốc

Một lần triển khai WAR mới tạo dòng:

~~~text
SEVERE ... StandardContext.startInternal Context [/orders] startup failed due to previous errors
~~~

Người vận hành chỉ mở catalina.* và thấy dòng lỗi tổng quát. Thực tế phần nguyên nhân có thể đã được ghi ở **localhost.*** hoặc application/framework console trong lúc listener khởi tạo.

### Hướng xử lý

1. Xác định timestamp và Tomcat instance của lần deploy.
2. Đọc khoảng log **trước dòng Context failed**, không chỉ dòng cuối.
3. Kiểm tra localhost.* của Host đang deploy ứng dụng.
4. Kiểm tra console/catalina.out/journal/container logs nếu framework in exception ra stderr.
5. Tìm chain “Caused by”, lớp/bean lỗi và cấu hình JNDI/resource cần thiết.
6. Đối chiếu WAR version và cấu hình đang chạy, không giả định file WAR trên disk là bản đang được phục vụ.

Ví dụ nguyên nhân gốc có thể là cấu hình datasource JNDI thiếu credential hoặc một listener ném exception. Sửa dependency/cấu hình, kiểm thử startup; không xóa Context hoặc tắt exception logging để loại bỏ thông báo.

**Bài học:** catalina thường cho biết **triệu chứng container**, localhost hoặc ứng dụng có thể cung cấp **nguyên nhân gần code**. Nhưng đây là cách điều tra theo xác suất, không phải luật tuyệt đối về đích log.

## 18. Tình huống 2: một exception xuất hiện trong ba file

Sau khi bật DEBUG để điều tra, operator thấy cùng stack trace xuất hiện:

~~~text
localhost.2026-11-28.log
catalina.2026-11-28.log
catalina.out
~~~

Có nhiều khả năng:

1. Context logger được gắn localhost handler **và vẫn propagate lên root logger**.
2. Root logger ghi file catalina và ConsoleHandler.
3. ConsoleHandler gửi stderr và script redirect stderr vào catalina.out.
4. Ứng dụng hoặc logging bridge có thể đã phát lại cùng exception thành các event riêng.

### Cách khoanh vùng

- So sánh timestamp, logger name, thread name, message và request ID để biết là một event lặp hay nhiều event tương tự.
- Đọc handlers và useParentHandlers trong JULI logging.properties.
- Đọc cấu hình bridge giữa JUL/SLF4J/Log4j2 nếu có.
- Nếu ứng dụng dùng Logback, kiểm tra additivity và số lượng appenders gắn vào logger/root.
- Xem process stdout redirect có được ship vào hệ thống trung tâm song song với file tailer hay không.

**Cách sửa đúng** là chọn một pipeline có chủ đích, không đơn giản xóa các file chứa stack trace. Ví dụ, nếu collector đã thu console đầy đủ, có thể cân nhắc giảm việc ship cùng sự kiện từ file handler để tránh duplicate trong central store, nhưng phải bảo đảm không mất các event chỉ có ở file.

### Vì sao duplicate ảnh hưởng vận hành?

Nếu một exception được ghi ba lần, dashboard tính số “SEVERE events” có thể báo 300 sự kiện dù ứng dụng chỉ lỗi 100 request. Điều này làm lệch alert, tăng chi phí lưu trữ và khó tìm nguyên nhân. Khi đo lỗi nghiệp vụ, ưu tiên **metrics theo request/operation và event ID** thay vì đếm raw stack trace.

## 19. Tình huống 3: log mất sau khi chuyển Tomcat sang container

Một nhóm chuyển hệ thống từ VM truyền thống sang Kubernetes. Trên VM, ứng dụng có log tại /srv/tomcat-orders/logs/orders.log. Sau khi chuyển, operator chạy kubectl logs và chỉ thấy log JULI ConsoleHandler; log nghiệp vụ của ứng dụng gần như vắng mặt.

Nguyên nhân khả dĩ: WAR vẫn cấu hình Logback FileAppender ghi vào **đường dẫn trong container filesystem**. Kubelet/CRI ghi nhận stdout/stderr của container, không mặc nhiên tail file tùy ý bên trong.

### Phương án xử lý

1. Kiểm tra appender thực sự đang hoạt động trong WAR mới.
2. Xác định file đã được tạo ở đâu trong container và liệu file có nằm trên volume/được collector theo dõi không.
3. Lựa chọn hướng rõ ràng: chuyển application log sang stdout có cấu trúc hoặc thêm file tailing/sidecar được quản trị.
4. Không đổi JULI logging.properties và kỳ vọng nó tự điều khiển Logback FileAppender.
5. Kiểm tra retention sau pod restart/reschedule, không giữ log duy nhất trên ephemeral filesystem.
6. Test một event INFO và một exception trong staging, xác nhận chúng tới central store kèm service, node, version và request ID.

Nếu chuyển sang console, kiểm tra duplicate với JULI ConsoleHandler và bảo đảm collector xử lý multiline. Không mở rộng permission filesystem container hoặc mount hostPath không cần thiết chỉ vì muốn lưu log file.

## 20. Tình huống 4: catalina.out tăng rất nhanh và đĩa gần đầy

Khi ổ đĩa root gần đầy, kiểm tra thấy catalina.out nhiều gigabyte. Trong khi đó catalina.YYYY-MM-DD.log được JULI rotate hàng ngày, nên người vận hành tin rằng mọi log đã có retention.

Nguyên nhân: **rotation của JULI file handler không tự quản catalina.out**. System.out.println trong vòng lặp xử lý request hoặc ConsoleAppender ở DEBUG có thể làm file này tăng nhanh.

### Hành động ưu tiên

1. Xác nhận đúng process/script đang ghi file và còn bao nhiêu disk/inode.
2. Tìm logger hoặc code path phát nhiều sự kiện, tránh in raw dữ liệu nhạy cảm để “dò”.
3. Giảm verbosity có kiểm soát hoặc sửa spam trong ứng dụng.
4. Áp dụng chính sách rotation riêng phù hợp startup wrapper và khả năng reopen file descriptor.
5. Nếu phải xử lý cấp bách, theo runbook của tổ chức và đánh giá rủi ro mất log; không xóa tùy tiện file đang mở.
6. Cài dashboard/alert cho log disk usage, lưu lượng event, collector lag và số ngày lưu.

Đây không phải lý do tắt logging toàn bộ Tomcat. Cần giữ tối thiểu các sự kiện quan trọng phục vụ incident response và bảo mật.

## 21. Các nguyên tắc thiết kế log ứng dụng khi chạy trên Tomcat

Để log thực sự giúp điều tra, không chỉ cần chọn file mà còn phải thiết kế **nội dung event và khả năng tìm kiếm**:

### Phân biệt sự kiện kỹ thuật với sự kiện nghiệp vụ

| Loại event | Trường nên có | Ví dụ sử dụng |
|---|---|---|
| Startup/lifecycle | instance, app version, Context, dependency, status | Xác định deploy lỗi ở node nào |
| HTTP request summary | request ID, method, route chuẩn hóa, status, duration | Phân tích 4xx/5xx/latency |
| Business operation | operation, outcome, error code, request ID | Theo dõi checkout/import |
| Security audit | principal ref đã mask, policy/decision, outcome | Điều tra 401/403 nhưng không lộ token |
| Downstream call | target service, latency, retry count, timeout class | Tìm bottleneck |
| Background job | job ID, task, attempt, state transition | Liên kết job không nằm trong HTTP request |

Không log toàn bộ request/response body để có “đủ bằng chứng”; việc đó có thể làm lộ PII, mật khẩu, token và tạo tải I/O lớn. Ưu tiên **fields được allowlist** với giá trị đã chuẩn hóa, không ghi input thô không tin cậy vào log nếu có thể gây log injection.

### Chọn mức log hợp lý

- **ERROR/SEVERE:** operation quan trọng thất bại, có hành động xử lý rõ.
- **WARN/WARNING:** bất thường cần chú ý nhưng không nhất thiết thất bại toàn bộ.
- **INFO:** startup, deploy, state transition và audit vận hành có ích.
- **DEBUG/FINE:** chi tiết chẩn đoán giới hạn phạm vi và thời gian.
- **TRACE/FINER/FINEST:** chỉ bật có kiểm soát khi thật sự cần, tránh dữ liệu riêng tư.

Tránh ghi cùng một exception đầy đủ stack trace ở nhiều tầng mà không thêm ngữ cảnh: service có thể ghi thông tin nghiệp vụ và rethrow, còn boundary handler ghi exception cuối cùng. Nếu mỗi lớp đều log ERROR với cùng stack trace, alert dễ bị nhân bội.

### Theo dõi request không nên dựa vào thread name một mình

Thread pool của Tomcat tái sử dụng thread như http-nio-8080-exec-12 cho nhiều request ở các thời điểm khác nhau. Trong luồng Servlet async, CompletableFuture hoặc Executor của ứng dụng, một request có thể xử lý qua nhiều thread. Vì thế:

- Dùng request/correlation ID xuyên suốt tầng proxy → Servlet → service.
- Truyền context thủ công sang async jobs và dọn sạch sau xử lý.
- Có thêm trace/span ID nếu dùng distributed tracing.
- Gắn tenant/user identifier ở dạng được phép và không chứa secret.

Không cho rằng hai dòng có cùng thread name chắc chắn thuộc cùng HTTP request.

## 22. Checklist vận hành để không bỏ sót catalina, localhost và log ứng dụng

1. **Xác định instance:** PID, service, CATALINA_BASE, Host/Context và app version thực tế.
2. **Xác định cách khởi động:** catalina.sh start/run, systemd, Docker, Kubernetes hay Windows Service.
3. **Liệt kê đích log đang dùng:** JULI files, console, application appenders, access log và central pipeline.
4. **Đọc logging.properties có hiệu lực:** handlers, root handlers, Host/Context loggers, logger/handler levels, useParentHandlers.
5. **Phân biệt catalina.* với catalina.out:** một bên thường là JULI FileHandler, một bên là stdout/stderr capture của process.
6. **Xác minh localhost.*:** chỉ định Logger/Host nào ghi; không suy từ tên localhost là loopback.
7. **Kiểm tra logging framework trong WAR:** JUL, SLF4J, Logback, Log4j2, bridge, logback.xml hoặc log4j2.xml.
8. **Phân biệt AccessLogValve:** không coi access log là nơi bắt buộc có exception stack trace.
9. **Liên kết theo request ID và UTC timestamp:** proxy, Tomcat access, application và downstream.
10. **Kiểm tra log cấp Context khi WAR không khởi động:** đọc cả sự kiện trước dòng “Context failed”.
11. **Kiểm tra stdout/stderr ở đúng runtime:** journalctl hoặc container logs nếu không có catalina.out.
12. **Kiểm tra duplicate:** parent handlers, console + file tailer và nhiều application appenders.
13. **Đặt logging level theo phạm vi và thời gian:** tránh FINEST/TRACE toàn hệ thống không có giới hạn.
14. **Bảo đảm file permissions và retention:** không ghi vào webroot, không để log/ổ đĩa tăng vô hạn.
15. **Theo dõi disk/inodes và collector health:** có alert cho log errors, dropped events và pipeline lag.
16. **Bảo vệ dữ liệu nhạy cảm:** mask token, cookie, session ID, password, query parameters và PII.
17. **Kiểm tra hoạt động sau redeploy/restart:** log mới thực sự đi đến đích được thiết kế.
18. **Xác minh trên mọi node:** đúng Host/Context, config và destination ở từng instance.
19. **Có test lỗi có kiểm soát:** một request/operation thử nghiệm với request ID, xác nhận tìm được log tương ứng.
20. **Cập nhật runbook:** ai đọc log, đường dẫn/collector, retention, cách đổi level và rollback.

## 23. Tài liệu tham khảo

- Apache Tomcat 10.1 — Logging in Tomcat: https://tomcat.apache.org/tomcat-10.1-doc/logging.html
- Apache Tomcat 10.1 — Access Log Valve và các Valve khác: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat 10.1 — Host Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 — Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Java SE 21 — java.util.logging package: https://docs.oracle.com/en/java/javase/21/docs/api/java.logging/java/util/logging/package-summary.html
- SLF4J Manual: https://www.slf4j.org/manual.html
- Logback Manual: https://logback.qos.ch/manual/index.html
- Apache Log4j 2 Manual: https://logging.apache.org/log4j/2.x/manual/index.html

Khi vận hành thực tế, ưu tiên tài liệu đúng nhánh và bản vá Tomcat đang chạy (ví dụ Tomcat 9, 10.1 hoặc 11), đồng thời đối chiếu bản logging framework và JDK của ứng dụng. Tên file, thông số handler, formatter, level và logging destination có thể đã được đội triển khai tùy biến; không nên kết luận chỉ từ “cấu hình mặc định của Tomcat” hoặc một bài viết dành cho phiên bản khác.

## Kết luận

Trong Tomcat, **catalina.* thường chứa log mức container do JULI định tuyến**, **localhost.* thường ghi các sự kiện liên quan Host/Context**, còn **log ứng dụng phụ thuộc API và logging framework bên trong WAR**. **catalina.out là stdout/stderr capture khi cách khởi động tạo ra file đó**, không phải một file JULI tự động được rotate theo ngày; **access log** lại thuộc đường ghi HTTP request riêng của AccessLogValve.

Muốn tìm đúng nguyên nhân sự cố, hãy đi từ **request/instance đang chạy** đến **logger, handler/appender và đích lưu thực tế**, rồi liên kết proxy, Tomcat access và application logs bằng timestamp và request ID. Trong production, logging chỉ có giá trị khi **đủ để chẩn đoán, không trùng lặp hoặc mất kiểm soát, được bảo mật và giữ đủ lâu theo nhu cầu vận hành**.
