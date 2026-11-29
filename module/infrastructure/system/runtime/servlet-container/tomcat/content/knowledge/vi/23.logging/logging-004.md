# logging.properties, logger, handler và mức log

Một Apache Tomcat đang phục vụ ứng dụng Java có thể đồng thời ghi nhật ký vòng đời container, sự kiện của từng web application, thông báo lỗi Servlet, cảnh báo kết nối, HTTP access log và những dòng do framework như Spring hoặc Hibernate phát sinh. Nếu không phân biệt nơi tạo và đường đi của từng log, người vận hành dễ gặp ba tình huống: tăng mức DEBUG nhưng không thấy log; bật log chi tiết làm đầy đĩa hoặc lộ dữ liệu nhạy cảm; và tìm lỗi trong sai tập tin.

Tomcat dùng cơ chế logging có tên **JULI** (Java Util Logging Implementation). JULI dựa trên API **java.util.logging (JUL)** nhưng bổ sung LogManager hiểu ranh giới classloader của Tomcat. Trong mô hình này, **Logger** nhận sự kiện, **Level** quyết định sự kiện nào được chấp nhận, **Handler** gửi sự kiện đến console hoặc file, **Formatter** biến bản ghi thành văn bản, còn **logging.properties** mô tả cách nối các thành phần đó.

Bài học thuộc chương **Nhật ký** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, nằm trong lộ trình học kiến trúc và vận hành Tomcat như Servlet container cho ứng dụng web Java, từ Connector, vòng đời Servlet, classloader, triển khai WAR, session và JNDI tới TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Sau bài này, người học có thể đọc cấu hình JULI, điều chỉnh mức log có mục tiêu, phân biệt container/access/application logs, kiểm chứng hiệu lực và triển khai lưu giữ/bảo mật nhật ký.

## 1. Bản đồ các dòng log trong một Tomcat instance

Trước khi sửa logging.properties, cần biết **ai phát ra sự kiện** và **ai nhận sự kiện**.

~~~mermaid
flowchart TD
    A[Tomcat lifecycle / Connector / Context] --> B[JUL Logger]
    C[Application dùng java.util.logging] --> B
    B --> D[Tomcat JULI Logger hierarchy]
    D --> E[AsyncFileHandler / FileHandler]
    D --> F[ConsoleHandler]
    E --> G[File trong CATALINA_BASE/logs]
    F --> H[stdout / stderr của tiến trình]
    I[AccessLogValve] --> J[HTTP access log riêng]
    K[Ứng dụng dùng SLF4J + Logback] --> L[Appender của framework]
    L --> M[Console, file hoặc collector]
~~~

Sơ đồ mô tả các đường phổ biến, không khẳng định mọi ứng dụng dùng cùng backend. Một ứng dụng có thể dùng JUL, Log4j 2, Logback hoặc bridge; dependency thực tế quyết định log được đưa đi đâu.

### 1.1. Các nhóm log cần phân biệt

| Nhóm | Nguồn phát | Nơi thường thấy | Cách điều khiển |
|---|---|---|---|
| Catalina/container log | Core Tomcat, Service, Connector, lifecycle | catalina.*.log, console | JULI, logging.properties |
| Localhost/context log | Host/Context, ServletContext.log, deploy | localhost.*.log | JULI logger và handler |
| Manager/Host Manager log | Ứng dụng quản trị Tomcat | manager.*, host-manager.* | JULI và logger ứng dụng |
| Console/stdout/stderr | JVM, System.out, System.err, ConsoleHandler | Console capture, container logs, có thể catalina.out | Cách chạy process, log handler, ứng dụng |
| HTTP access log | AccessLogValve hoặc reverse proxy | localhost_access_log.*, proxy access log | Valve/proxy config, không chỉ JULI |
| Application framework log | Spring, Hibernate, thư viện ứng dụng | Logback/Log4j/JUL destination | Backend logging thực tế của ứng dụng |
| JVM/GC/security log | JVM hoặc agent | Theo JVM flags/service manager | JVM flags hoặc agent, không phải JULI logger |

Ví dụ một request HTTP trả 500 có thể tạo ba tín hiệu: AccessLogValve ghi method/URL/status/thời gian; Tomcat/ServletContext logger ghi exception; framework ghi stack trace và correlation ID qua Logback. Nếu chỉ thấy status=500 trong access log mà không thấy exception trong localhost.log, chưa thể kết luận ứng dụng không có lỗi: exception có thể nằm trong framework appender hoặc stdout.

### 1.2. Một bản ghi log đi qua các bước nào?

~~~text
Code gọi logger.log(Level.FINE, message)
    |
    v
Logger có cho phép mức FINE không?
    |
    +-- Không --> Không đưa bản ghi tới handlers
    |
    +-- Có --> Tạo LogRecord
                  |
                  v
             Handler gắn với logger
                  |
                  +-- Handler.level có nhận FINE không?
                  |        |
                  |        +-- Không --> Bỏ tại handler
                  |
                  +-- Có --> Formatter
                              |
                              v
                         Console / File
                  |
                  v
           Có propagate tới parent handlers không?
~~~

Đây là lược đồ khái niệm. JUL còn có Filter và resource bundles. Điều cốt lõi: **mức logger và mức handler là hai cổng lọc riêng**. Đặt logger xuống FINE nhưng handler ở INFO vẫn không làm FINE xuất hiện ở handler đó.

## 2. JUL và JULI: phần chuẩn và phần riêng của Tomcat

### 2.1. Java Util Logging

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;

public final class InventoryService {
    private static final Logger LOG =
            Logger.getLogger(InventoryService.class.getName());

    public void processOrder(long orderId) {
        LOG.log(Level.INFO, "Processing order {0}", orderId);
        LOG.log(Level.FINE, "Detailed order diagnostics for {0}", orderId);
    }
}
~~~

Tên logger thường dựa trên package/class. Mức log và destination đến từ hệ thống logging, không từ tên file Java. Logger, Level, LogRecord, Handler, Formatter và LogManager là Java SE APIs, không chuyển sang namespace jakarta.* khi dùng Tomcat 10 hay 11.

### 2.2. Vì sao Tomcat có JULI?

JUL tiêu chuẩn quản lý LogManager ở mức JVM. Trong Tomcat có nhiều webapps với classloader tách biệt, JULI bổ sung:

- **org.apache.juli.ClassLoaderLogManager**: quản lý cấu hình/loggers theo classloader.
- **org.apache.juli.AsyncFileHandler**: handler ghi file bất đồng bộ.
- **org.apache.juli.OneLineFormatter**: formatter thường dùng cho log Tomcat.
- Khả năng dùng logging.properties riêng trong WEB-INF/classes cho webapp dùng JUL/JULI.

JULI **không** phải tên khác của Logback, SLF4J hoặc Log4j 2. Những API/backend này có thể cùng tồn tại trong JVM mà không tự chia sẻ cấu hình.

### 2.3. LogManager được khởi tạo khi nào?

Trong bản phân phối Tomcat chuẩn chạy qua startup scripts, các JVM system properties thường có mục đích tương đương:

~~~text
-Djava.util.logging.manager=org.apache.juli.ClassLoaderLogManager
-Djava.util.logging.config.file=/srv/tomcat/inventory/conf/logging.properties
~~~

Đường dẫn tuyệt đối ở đây chỉ là ví dụ; khi vận hành, file thường nằm tại CATALINA_BASE/conf/logging.properties. Systemd, Windows Service và container entrypoint có thể truyền property theo cách khác. LogManager thường được khởi tạo rất sớm; thay implementation giữa lúc JVM hoạt động không chỉ là sửa một dòng properties và thường cần restart instance.

### 2.4. CATALINA_HOME và CATALINA_BASE

- **CATALINA_HOME**: bản phân phối Tomcat/binary.
- **CATALINA_BASE**: cấu hình, logs, webapps, work, temp của từng instance.

Một layout phổ biến:

~~~text
$CATALINA_BASE/conf/logging.properties
$CATALINA_BASE/logs/catalina.YYYY-MM-DD.log
$CATALINA_BASE/logs/localhost.YYYY-MM-DD.log
~~~

Không suy đường dẫn hiện hành chỉ từ thư mục cài đặt, nhất là khi nhiều instances dùng chung CATALINA_HOME. Kiểm tra JVM options, service manager và environment thực tế của đúng process.

## 3. Cấu trúc logging.properties

logging.properties tuân cú pháp Java Properties. Một ví dụ JULI tối giản:

~~~properties
# Những handler instances được LogManager khởi tạo.
handlers = 1catalina.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

# Những handler gắn với root logger.
.handlers = 1catalina.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

# Handler ghi file Catalina.
1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat/inventory/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
1catalina.org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter

# Console.
java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter

# Logger category.
org.apache.catalina.level = INFO
~~~

Đây là **mẫu học cấu trúc**, không phải bản sao hoàn chỉnh của cấu hình mặc định. Trong cấu hình thực, Tomcat có thể định nghĩa các handler riêng cho localhost, Manager và Host Manager, cùng chính sách rotation/retention.

### 3.1. Phân biệt handlers và .handlers

| Property | Chức năng |
|---|---|
| handlers = ... | Danh sách handler được LogManager xử lý/khởi tạo |
| .handlers = ... | Gắn handler cho root logger |
| com.example.level = FINE | Ngưỡng của logger com.example |
| com.example.handlers = ... | Gắn handler trực tiếp với logger cụ thể |
| com.example.useParentHandlers = false | Chặn truyền bản ghi lên handlers của logger cha |

Nếu handler chỉ được khởi tạo nhưng không gắn vào logger nào, nó có thể không nhận sự kiện mong muốn. Nếu gắn cùng destination vào logger con và vẫn truyền lên root, log có thể **bị ghi trùng**.

### 3.2. Prefix 1catalina, 2localhost có nghĩa gì?

JULI hỗ trợ prefix tên instance trước class handler để tạo nhiều instances từ cùng một class:

~~~text
1catalina.org.apache.juli.AsyncFileHandler
2localhost.org.apache.juli.AsyncFileHandler
3manager.org.apache.juli.AsyncFileHandler
4host-manager.org.apache.juli.AsyncFileHandler
~~~

Đây là namespace phân biệt các instances, **không** phải tên class Java thật. Implementation là org.apache.juli.AsyncFileHandler.

### 3.3. Lưu ý cú pháp Java Properties

- # hoặc ! ở đầu dòng đánh dấu comment.
- Dấu = hoặc : phân tách key và value; whitespace có quy tắc riêng.
- Backslash là ký tự escape, đặc biệt với đường dẫn Windows.
- Level JUL thường viết hoa như INFO và FINE.
- Property handler phải mang đúng prefix instance được khai báo.
- JULI có thể thay thế system properties trong đường dẫn cấu hình; không suy shell hay Spring placeholders hoạt động giống nhau trong mọi file.

Ví dụ với Windows, cần kiểm tra cách dấu backslash được giải mã. Dùng slash được JVM hỗ trợ hoặc escape đúng theo Java Properties, tránh biến chuỗi đường dẫn thành tab/newline ngoài ý muốn.

## 4. Logger: tên, phân cấp và kế thừa

Logger có tên phân cấp theo dấu chấm:

~~~text
"" (root logger)
└── com
    └── example
        └── inventory
            ├── InventoryService
            └── OrderController
~~~

Khi logger không đặt level riêng, JUL có thể kế thừa effective level từ parent. Không có dòng cấu hình com.example.level không có nghĩa logger đó ở OFF: nó có thể inherit INFO từ logger tổ tiên.

### 4.1. Logger name không phải handler name

Trong Java:

~~~java
private static final Logger LOG =
        Logger.getLogger("com.example.inventory.orders");
~~~

Trong logging.properties:

~~~properties
com.example.inventory.level = INFO
com.example.inventory.orders.level = FINE
~~~

Logger orders nhận FINE trong khi các logger khác trong com.example.inventory vẫn theo INFO. Đây là cách điều tra một subsystem mà không tăng toàn bộ Tomcat lên FINEST.

### 4.2. Effective level và handler propagation khác nhau

1. **Inherited effective level:** logger không đặt level dùng level từ ancestor.
2. **Propagation tới parent handlers:** LogRecord đã được chấp nhận ở logger con được đưa đến handler của parent nếu useParentHandlers cho phép.

Khi record truyền lên parent handlers, JUL không lọc lại bằng tất cả levels của parent loggers như khi logger gốc quyết định tạo record; **mức của handler** vẫn quyết định khả năng xuất bản ghi tại destination. Vì vậy logger con FINE và root logger INFO vẫn có thể đưa FINE ra root handler nếu root handler nhận FINE.

### 4.3. useParentHandlers=false để tránh ghi trùng

~~~properties
org.example.inventory.level = FINE
org.example.inventory.handlers = 5inventory.org.apache.juli.AsyncFileHandler
org.example.inventory.useParentHandlers = false
~~~

Trong ví dụ, 5inventory handler còn phải được khai báo và định nghĩa đầy đủ. Nếu bỏ useParentHandlers=false, sự kiện vừa đến inventory handler vừa có thể đến root handler. Điều đó đôi khi là chủ đích khi vừa ghi console vừa ghi file, nhưng phải được kiểm chứng để tránh đếm lỗi hai lần.

### 4.4. Các logger category phổ biến của Tomcat

~~~text
org.apache.catalina
org.apache.catalina.core
org.apache.catalina.startup
org.apache.coyote
org.apache.tomcat.util
org.apache.jasper
~~~

Muốn chẩn đoán một tính năng, nên xác định category phát log trong phiên bản đang chạy. Không tăng FINEST cho toàn bộ org.apache.* nếu không có cửa sổ chẩn đoán, ước lượng volume và kế hoạch hoàn nguyên.

### 4.5. Logger theo Engine, Host và Context

Trong cấu hình Tomcat mặc định, những logger liên quan ContainerBase có thể có tên ghép từ Engine/Host/Context, chẳng hạn:

~~~properties
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = 2localhost.org.apache.juli.AsyncFileHandler
~~~

Tên trong dấu ngoặc vuông phụ thuộc Engine/Host thực tế. Đối với ứng dụng deploy ở /inventory, đường logger của Context có thể liên quan đến đoạn tên có [/inventory]. Không copy localhost từ ví dụ nếu Host đã đổi tên; hãy đối chiếu log category xuất hiện và cấu hình đang có hiệu lực.

## 5. Các mức log chuẩn của JUL

JUL định nghĩa các mức theo thứ tự ưu tiên từ cao xuống thấp:

| Mức | Giá trị JUL chuẩn | Mục đích thường gặp |
|---|---:|---|
| OFF | Giá trị đặc biệt | Tắt logger/handler |
| SEVERE | 1000 | Lỗi nghiêm trọng cần chú ý |
| WARNING | 900 | Dấu hiệu bất thường hoặc suy giảm |
| INFO | 800 | Các sự kiện vận hành có giá trị ở điều kiện bình thường |
| CONFIG | 700 | Thông tin cấu hình |
| FINE | 500 | Chẩn đoán chi tiết tương đương debug |
| FINER | 400 | Chi tiết hơn, gần trace |
| FINEST | 300 | Cực chi tiết, tăng volume nhanh |
| ALL | Giá trị đặc biệt | Chấp nhận mọi mức JUL |

Nếu logger có effective level INFO, record INFO/WARNING/SEVERE được chấp nhận, FINE/FINER/FINEST thường bị lọc. Nếu hạ xuống FINE, những mức từ FINE trở lên được chấp nhận. OFF và ALL là các ngưỡng đặc biệt, không phải mức vận hành thông thường cần đưa vào mọi ứng dụng.

### 5.1. Hai ngưỡng phải cùng cho phép

| Logger effective level | Handler level | LogRecord phát ở FINE? | Lý do |
|---|---|---|---|
| INFO | INFO | Không | Logger lọc trước |
| FINE | INFO | Không | Handler lọc sau |
| INFO | FINE | Không | Logger không tạo/publish record FINE |
| FINE | FINE | Có, nếu không có Filter khác | Qua cả hai ngưỡng |
| FINER | FINE | Có đối với FINE, không nhất thiết với FINER | Handler vẫn lọc dưới FINE |
| OFF | ALL | Không | Logger đã tắt |

Đây là bảng kiểm tra logic trước khi chẩn đoán “đã bật FINE nhưng không có log”. Bên cạnh hai levels còn có Filter, routing, logger name, backend khác và thực tế code có phát sự kiện tại mức đó hay không.

### 5.2. JUL khác DEBUG/TRACE trong framework

Các framework như SLF4J, Logback hoặc Log4j 2 thường dùng TRACE, DEBUG, INFO, WARN, ERROR. JUL dùng FINE/FINER/FINEST, INFO, WARNING, SEVERE.

| Ý nghĩa gần đúng | JUL | Framework phổ biến |
|---|---|---|
| Lỗi | SEVERE | ERROR |
| Cảnh báo | WARNING | WARN |
| Thông tin | INFO | INFO |
| Chẩn đoán | FINE | DEBUG |
| Cực chi tiết | FINER/FINEST | TRACE |

Đây là **quy chiếu ý nghĩa**, không phải cam kết ánh xạ mọi bridge. Nếu đặt org.springframework.level = FINE trong Tomcat logging.properties nhưng Spring đang dùng Logback, cấu hình này có thể không thay đổi log của Spring. Cần xác định backend đang xử lý sự kiện.

### 5.3. Mức nào phù hợp production?

Một chính sách thực tế:

- INFO cho lifecycle và thông tin vận hành có chủ đích.
- WARNING/SEVERE cho bất thường và failure.
- FINE/FINER khi cần điều tra một category cụ thể, bật có thời hạn.
- FINEST chỉ cho incident được kiểm soát chi phí và volume.

Đây không phải quy tắc cứng. Một hệ thống throughput cao có thể cần giảm INFO lặp lại và dùng metrics/tracing; một hệ thống audit có yêu cầu ghi sự kiện độc lập. Điều quan trọng là có **chính sách, đo được volume và hoàn nguyên được**.

## 6. Handler: nơi xuất bản ghi

Logger tạo LogRecord nhưng không quyết định mặc định rằng nó phải nằm trong file nào. Đích đến do handler quyết định. Một logger có thể có nhiều handlers để gửi cùng một sự kiện tới nhiều destinations.

### 6.1. ConsoleHandler

~~~properties
java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8
~~~

ConsoleHandler của JUL thường ghi qua System.err, và cách service manager, Docker/Kubernetes hoặc startup scripts thu stdout/stderr sẽ quyết định nơi lưu. Không suy rằng ConsoleHandler luôn tạo file catalina.out trực tiếp.

Với container image thu logs từ stdout/stderr, console logging có thể là lựa chọn chính. Khi đó không nhất thiết vừa ghi nhiều file JULI trong container vừa để collector tự ghi thêm một bản, vì điều này tăng dung lượng, gây trùng record và phức tạp hóa retention.

### 6.2. AsyncFileHandler của Tomcat

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat/inventory/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
1catalina.org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter
~~~

AsyncFileHandler ghi file qua cơ chế bất đồng bộ do Tomcat cung cấp, giảm việc caller trực tiếp thực hiện toàn bộ thao tác ghi file đồng bộ. Nhưng bất đồng bộ không có nghĩa chi phí bằng 0 hay không bao giờ mất log: queue, filesystem, JVM shutdown bất thường và lỗi I/O vẫn ảnh hưởng kết quả.

Tomcat AsyncFileHandler mở rộng cơ chế FileHandler của JULI, hỗ trợ tên file xoay theo ngày và một số tham số retention. Thuộc tính maxDays đặt số ngày lưu giữ theo implementation và version được dùng; không biến nó thành policy backup/audit retention toàn tổ chức. Cần đối chiếu sự tương tác với logrotate hoặc collector bên ngoài để tránh bị xoá/rotate hai lần ngoài dự kiến.

### 6.3. FileHandler đồng bộ và các handler khác

Tomcat cũng có org.apache.juli.FileHandler. Java SE cung cấp java.util.logging.FileHandler với mô hình cấu hình khác, ví dụ pattern/limit/count. Hai lớp không dùng hoàn toàn cùng bộ property: đừng copy các thuộc tính limit/count của Java SE FileHandler vào JULI AsyncFileHandler rồi giả định chúng có hiệu lực.

Nếu chọn một custom handler để gửi logs qua network, cần xem:

- Handler có đồng bộ/blocking request thread khi collector chậm không?
- Có queue/backpressure và chính sách drop/retry rõ ràng không?
- Có thể tạo vòng lặp logging khi handler tự ghi exception về hệ thống logging không?
- Có đóng/flush đúng lúc Context hoặc JVM dừng không?
- Tài khoản và network permission có phù hợp không?

Không viết dữ liệu bí mật vào handler custom hoặc truyền log qua kết nối không mã hoá trên mạng không tin cậy.

### 6.4. Formatter: hình thức một log record

OneLineFormatter thường chứa timestamp, level, logger/source và message; exception có thể có stack trace theo format riêng. Tên “one line” không bảo đảm cả một Java Throwable stack trace chỉ chiếm một dòng trong mọi trường hợp.

Một event có thể trông như:

~~~text
28-Nov-2026 10:20:00.123 WARNING [http-nio-8080-exec-4]
  com.example.inventory.InventoryService.load Slow database response
~~~

Đây là **bản minh họa**, không phải chuỗi format cam kết của mọi phiên bản. Khi dùng log aggregator parse record, kiểm tra dữ liệu thực tế, timezone, encoding, các dòng stack trace và multiline handling. Nếu cần JSON, hãy dùng formatter/appender/collector được thiết kế rõ ràng, không coi OneLineFormatter là JSON formatter.

### 6.5. Handler level không phải quyền truy cập file

Một handler được cấu hình ALL nhưng tài khoản chạy Tomcat không ghi được directory sẽ vẫn không tạo log file bình thường. Ngoài level/filter, phải kiểm tra directory tồn tại, filesystem ACL, dung lượng còn trống, chính sách antivirus/SELinux/AppArmor và đường dẫn mount/container.

### 6.6. Tách Catalina và localhost theo handler

Ví dụ minh họa một tệp cấu hình có hai đích file:

~~~properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, 2localhost.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat/inventory/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.

2localhost.org.apache.juli.AsyncFileHandler.level = INFO
2localhost.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat/inventory/logs
2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = 2localhost.org.apache.juli.AsyncFileHandler
~~~

Không tự thêm .useParentHandlers=false vào mọi logger nếu vẫn muốn log lên console/root; cũng không quên nó khi một bản ghi xuất hiện trùng và việc tách riêng log là yêu cầu. Với thực tế, bắt đầu từ logging.properties do chính phiên bản Tomcat cung cấp và sửa có mục tiêu, giữ lại các handlers/levels đang cần.

## 7. Đọc và sửa cấu hình JULI ở cấp Tomcat instance

Với standalone Tomcat, bước đầu tiên là xác định **tệp có hiệu lực**. Thông thường là:

~~~text
$CATALINA_BASE/conf/logging.properties
~~~

Tuy nhiên Windows Service, systemd unit hoặc container entrypoint có thể dùng java.util.logging.config.file trỏ tới một file khác. Không sửa CATALINA_HOME/conf/logging.properties nếu JVM thực sự đang đọc một bản trong CATALINA_BASE riêng.

### 7.1. Quy trình chỉnh sửa có kiểm soát

1. Ghi Tomcat version, JDK, process ID và cấu hình LogManager đang được khởi tạo.
2. Xác định category tạo ra thông tin cần chẩn đoán.
3. Xác định effective logger level và những handler nhận sự kiện category đó.
4. Kiểm tra handler level, formatter, directory, filter và useParentHandlers.
5. Chỉ thay đổi category/handler cần thiết; không thay default hàng loạt.
6. Chọn cơ chế áp dụng và kiểm tra configuration đã được nạp.
7. Gây ra một sự kiện kiểm thử có kiểm soát hoặc quan sát sự kiện thật.
8. Ghi log volume/chi phí, tắt FINE/FINER sau cửa sổ điều tra.

### 7.2. Ví dụ chẩn đoán JSP/TLD scan

Nếu deployment chậm do nghi vấn quét JAR/TLD, có thể thử:

~~~properties
org.apache.jasper.servlet.TldScanner.level = FINE
org.apache.tomcat.util.scan.StandardJarScanner.level = FINE
~~~

Chọn category theo log và tài liệu của Tomcat đang chạy. Mức FINE có thể giúp phân tích các JAR được scan và đường xử lý, nhưng không phải mọi phiên bản đều phát cùng số lượng message từ hai category đó.

Đồng thời phải bảo đảm handler nhận FINE nếu muốn thấy log:

~~~properties
2localhost.org.apache.juli.AsyncFileHandler.level = FINE
~~~

Nếu thông điệp từ category scanner thực sự đi tới handler khác, sửa localhost handler sẽ không đủ. Cần xác minh routing thực tế; một cách tạm thời là dùng console/root handler ở FINE có kiểm soát để xác định category và đích, sau đó thu hẹp.

### 7.3. Ví dụ chẩn đoán classloader

~~~properties
org.apache.catalina.loader.WebappClassLoaderBase.level = FINE
~~~

Điều này có thể giúp làm rõ một số thông tin nạp class hoặc lifecycle theo phiên bản. Nhưng các exception ClassNotFoundException/NoClassDefFoundError có thể đến từ nhiều nguồn, và cấu hình logger chỉ có ích nếu code Tomcat thực sự phát sự kiện ở category/level đó.

Không bật FINEST cho toàn bộ org.apache.catalina.loader trong thời gian dài vì có thể ghi quá nhiều tên class và đường dẫn artifact. Đó là dữ liệu vận hành có thể mang thông tin nhạy cảm.

### 7.4. Những cấu hình thường bị ghi nhầm

| Hành động | Hiểu nhầm | Hành vi cần xác minh |
|---|---|---|
| Đặt toàn bộ org.apache.level=FINEST | Mọi framework tự DEBUG | Chỉ JUL/JULI categories phù hợp |
| Đặt logger.level=FINE | FINE sẽ vào mọi file | Handler có thể vẫn ở INFO |
| Chỉ đặt handler.level=FINE | Mọi bản ghi FINE sẽ xuất hiện | Logger có thể vẫn chặn ở INFO |
| Thêm một handler file mới | Nó tự nhận tất cả log | Phải được khởi tạo/gắn đúng logger |
| Thêm cùng handler vào logger con và root | Không ảnh hưởng | Có thể ghi trùng |
| Đổi file properties lúc runtime | Áp dụng ngay | Có thể cần reload/restart phù hợp |
| Dùng Logback level DEBUG | Catalina JULI đổi theo | Hai backend riêng, không tự đồng bộ |

## 8. logging.properties riêng cho từng web application

JULI hỗ trợ cấu hình log cho các webapps độc lập qua một file trong:

~~~text
inventory.war
└── WEB-INF/
    └── classes/
        └── logging.properties
~~~

File này được ClassLoaderLogManager của Tomcat dùng trong bối cảnh classloader webapp theo mô hình JULI. Nó phù hợp với ứng dụng viết log bằng java.util.logging hoặc thư viện dùng JUL. Không giả định mọi framework sẽ đọc file đó.

### 8.1. Ví dụ cho ứng dụng Inventory

~~~properties
handlers = 1inventory.org.apache.juli.AsyncFileHandler
.handlers = 1inventory.org.apache.juli.AsyncFileHandler

1inventory.org.apache.juli.AsyncFileHandler.level = INFO
1inventory.org.apache.juli.AsyncFileHandler.directory = /srv/tomcat/inventory/logs
1inventory.org.apache.juli.AsyncFileHandler.prefix = inventory.
1inventory.org.apache.juli.AsyncFileHandler.encoding = UTF-8
1inventory.org.apache.juli.AsyncFileHandler.formatter = org.apache.juli.OneLineFormatter

com.example.inventory.level = INFO
~~~

Trong thực tế, đường dẫn file phải phù hợp CATALINA_BASE và quyền của service account. Không buộc một WAR phát hành chung cho dev/staging/production hardcode đường dẫn production; nên dùng cấu hình và quy trình phù hợp môi trường. Nếu chỉ cần console, thay bằng ConsoleHandler hoặc dùng backend framework mà ứng dụng đã chuẩn hóa.

### 8.2. Phạm vi per-webapp và classloader

Ví dụ cùng một JVM có:

~~~text
Tomcat instance:
  CATALINA_BASE/conf/logging.properties
    -> JULI logs của container

WAR /inventory:
  WEB-INF/classes/logging.properties
    -> JUL logs của /inventory theo ClassLoaderLogManager

WAR /portal:
  WEB-INF/classes/logging.properties
    -> JUL logs của /portal theo ClassLoaderLogManager
~~~

Điều này giúp một ứng dụng tăng FINE mà không tự động tăng FINE cho ứng dụng khác. Tuy nhiên nếu mã thư viện chạy trong Common classloader hoặc framework dùng backend chung, phạm vi log thực tế có thể khác dự kiến; phải quan sát logger source và classloader.

### 8.3. Khi redeploy ứng dụng

Thay file WEB-INF/classes/logging.properties trong WAR thường có hiệu lực khi Context được tạo hoặc reload/redeploy theo lifecycle. Không chỉnh trực tiếp exploded directory đang do Tomcat quản lý rồi kỳ vọng đây là quy trình triển khai an toàn. Hãy rebuild/redeploy artifact hoặc dùng cơ chế cấu hình ngoài WAR đã thiết kế.

Một handler/file hoặc thread logging còn giữ classloader của WAR cũ có thể gây memory leak sau redeploy. Nếu ứng dụng tự tạo handlers hoặc background log writers, phải close/stop theo lifecycle. Những handler container-managed nên để Tomcat/JULI quản lý.

### 8.4. Nếu không có per-webapp JULI config

Khi ứng dụng không cung cấp WEB-INF/classes/logging.properties, nó có thể dùng cấu hình JULI kế thừa theo cơ chế Tomcat. Đừng suy mặc định là “không có log ứng dụng”. Mặt khác, nếu ứng dụng dùng Logback hoặc Log4j2, việc không có JULI config trong WAR cũng hoàn toàn bình thường vì chúng có file cấu hình riêng.

## 9. Application logging: JUL, SLF4J, Logback và Log4j 2

Một webapp chạy trên Tomcat có thể dùng bất kỳ framework logging hợp lý. Cần xác định **API mà code gọi** và **backend thực tế đưa sự kiện ra file/console**.

### 9.1. Sơ đồ logging trong ứng dụng

~~~text
InventoryService
  |
  +-- java.util.logging.Logger
  |      |
  |      +--> JULI (nếu Tomcat ClassLoaderLogManager xử lý)
  |
  +-- org.slf4j.Logger
         |
         +--> SLF4J provider / binding
                  |
                  +--> Logback appender
                  +--> Log4j 2 backend
                  +--> JUL adapter (tuỳ cấu hình)
~~~

Một ứng dụng cần tránh nạp nhiều providers không tương thích cho cùng một logging API. Bridge JUL-to-SLF4J, SLF4J-to-JUL hoặc Log4j adapters có thể cần để thống nhất output, nhưng nếu cấu hình vòng lặp bridge A→B→A, có thể gây lặp events hoặc lỗi runtime.

### 9.2. Ví dụ code dùng SLF4J

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OrderService {
    private static final Logger LOG =
            LoggerFactory.getLogger(OrderService.class);

    public void placeOrder(long orderId) {
        LOG.info("Placing order {}", orderId);
        LOG.debug("Processing state for order {}", orderId);
    }
}
~~~

Nếu provider là Logback, mức DEBUG và nơi xuất sẽ đến từ logback.xml/logback-spring.xml hoặc cơ chế framework tương ứng, **không mặc nhiên từ Tomcat logging.properties**.

### 9.3. Ví dụ Logback config tách với JULI

~~~xml
<configuration>
    <appender
        name="STDOUT"
        class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{ISO8601} %-5level [%thread] %logger - %msg%n</pattern>
            <charset>UTF-8</charset>
        </encoder>
    </appender>

    <logger name="com.example.inventory" level="INFO" />

    <root level="WARN">
        <appender-ref ref="STDOUT" />
    </root>
</configuration>
~~~

Đây chỉ là một ví dụ Logback, không phải cú pháp JULI. Nếu ứng dụng dùng Logback, file config và dependency phải nằm ở nơi framework tìm thấy. Đừng thay file logging.properties của Tomcat rồi kết luận Logback đã đổi cấu hình.

### 9.4. Khi nào nên thống nhất một backend?

Nếu hệ thống thu log tập trung, có thể chọn:

- Container JULI ghi log vòng đời Tomcat ra console.
- Ứng dụng SLF4J/Logback ghi structured logs ra console.
- Collector của node/pod thu stdout/stderr và gắn metadata.

Không nhất thiết phải buộc Tomcat core JULI gửi qua SLF4J của một WAR. Core Tomcat và webapp có classloader khác nhau; coupling không đúng có thể gây classpath conflict, mất log khi undeploy hoặc logging loop.

### 9.5. Cách xác định backend khi log “biến mất”

Hãy trả lời:

1. Code dùng JUL, SLF4J, Log4j 2 API hay System.out?
2. WAR chứa provider/backend nào, và có warning provider conflict không?
3. Logback/Log4j config hiệu lực ở đâu?
4. Có bridge nào đổi đường đi của JUL records không?
5. Appender/handler có ghi console hay file?
6. Container process có thu stdout/stderr không?
7. Có filter/sampling ở agent/collector khiến bản ghi không tới dashboard không?

Việc xác định được backend thường tiết kiệm nhiều thời gian hơn tăng vô điều kiện JULI level của toàn Tomcat.

## 10. ServletContext.log và log của Host/Context

Servlet API có phương thức ServletContext.log(String), cũng như overload nhận exception. Đây là cách một thành phần web application yêu cầu Servlet container ghi log theo cơ chế của nó.

~~~java
import jakarta.servlet.ServletContext;

public final class StartupReporter {
    public static void report(ServletContext context) {
        context.log("Inventory application initialized");
    }
}
~~~

Trong Tomcat, sự kiện này thường được đưa qua logger của Context/Host trong JULI, có thể xuất hiện trong localhost.*.log hoặc destination đã cấu hình. Nó không nhất thiết vào cùng file mà OrderService dùng qua SLF4J.

### 10.1. Đường logger của Context

Ví dụ category trong một Tomcat Engine tên Catalina, Host localhost, Context /inventory:

~~~text
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/inventory]
~~~

Đây là dạng tên logger theo container hierarchy, không phải path file. Với root Context, tên phần Context có thể khác; không tự suy logger name chỉ từ HTTP URL. Cần xác minh log category trong runtime đang dùng.

### 10.2. Không ghi thông tin nhạy cảm qua ServletContext.log

Nếu một ServletContextListener gặp SQLException:

~~~java
try {
    // Khởi tạo resource ứng dụng.
} catch (RuntimeException error) {
    servletContext.log("Inventory startup failed", error);
    throw error;
}
~~~

Ghi lại exception có thể hữu ích, nhưng error message của JDBC/driver có thể chứa URL hoặc tham số nhạy cảm. Cần xem cả thông tin được đưa vào exception và chính sách hạn chế quyền truy cập file log. Không ghi password, bearer token hoặc raw request headers vào log để debug.

### 10.3. Liveness không chứng minh Context đã startup

Tomcat process có thể tiếp tục chạy và Connector vẫn nhận kết nối trong khi một Context khởi tạo lỗi. Khi ServletContext.log hoặc Catalina ghi startup failure, hãy tìm exception gốc trong đúng localhost/catalina/application logs, rồi kiểm tra readiness của endpoint ứng dụng. Không kết luận chỉ từ “Server startup in ... ms”.

## 11. AccessLogValve không được điều khiển bằng logging.properties

HTTP access log là nhật ký request/response ở mức container, thường ghi method, URL, response status, bytes, remote address và duration. Trong Tomcat, AccessLogValve là một Valve trong request-processing pipeline, **không phải một JULI Logger đơn thuần**.

### 11.1. Ví dụ AccessLogValve

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="localhost_access_log"
        suffix=".txt"
        pattern="%h %l %u %t &quot;%m %U %H&quot; %s %b %D" />
</Host>
~~~

Ví dụ nằm bên trong Host trong server.xml hoặc cơ chế cấu hình được Tomcat hỗ trợ. Một số môi trường đặt AccessLogValve ở Context hoặc Engine. Phải xác nhận cấu hình đang hiệu lực, không tạo hai Valves cùng ghi một request nếu chỉ cần một access log.

### 11.2. Các pattern hay dùng

| Pattern | Thông tin |
|---|---|
| %h | Remote host/address theo ngữ nghĩa Valve và cấu hình proxy |
| %a | Remote IP address |
| %m | HTTP method |
| %U | Requested URI path, không bao gồm query string |
| %q | Query string (có nguy cơ chứa dữ liệu nhạy cảm) |
| %s | HTTP status code |
| %b | Bytes response không tính headers theo format |
| %D | Thời gian xử lý request tính bằng millisecond trong Tomcat AccessLogValve |
| %t | Timestamp của request theo pattern formatter |
| %{X-Request-ID}i | Giá trị request header X-Request-ID nếu có |

Không nhầm %D của Tomcat với %D trong format của công cụ khác; tên placeholder giống nhau không đảm bảo cùng đơn vị.

### 11.3. Ví dụ thêm request ID

~~~xml
<Valve
    className="org.apache.catalina.valves.AccessLogValve"
    directory="logs"
    prefix="inventory_access"
    suffix=".log"
    pattern="%t %a &quot;%m %U&quot; %s %D %{X-Request-ID}i" />
~~~

Nếu request đi qua proxy, chỉ tin request ID do một tầng ingress đáng tin cậy tạo hoặc chuẩn hóa. Header từ client trực tiếp có thể bị giả mạo, chèn dữ liệu log không mong muốn hoặc chứa chuỗi quá dài. Không đưa toàn bộ query string, Authorization header hoặc cookie vào access log nếu không có nhu cầu chính đáng và xử lý dữ liệu riêng tư.

### 11.4. Tác động của TLS termination và RemoteIpValve

Khi Nginx/LB đứng trước Tomcat, remote address mà Tomcat nhận có thể là IP proxy. Nếu hệ thống cần log client IP thực, phải thiết kế tin cậy forwarded headers qua RemoteIpValve hoặc cơ chế phù hợp. Không chỉ đổi pattern sang đọc X-Forwarded-For rồi coi mọi IP trong header là xác thực.

### 11.5. File access log và JULI có rotation riêng

AccessLogValve có các thuộc tính như rotatable, fileDateFormat và retention tương ứng. Thay maxDays của AsyncFileHandler không tự kiểm soát vòng đời các file do AccessLogValve tạo. Khi lên kế hoạch disk capacity và log retention, phải tính **tất cả producer**: JULI, AccessLogValve, framework file appenders, stdout capture, GC và proxy logs.

## 12. Console, catalina.out, Windows Service và container logging

Một sai lầm thường gặp là coi catalina.out là tên file JULI mặc định. Trong một số cách chạy Tomcat bằng script trên Unix, **catalina.out là file được shell redirect stdout/stderr**, còn các file catalina.YYYY-MM-DD.log do JULI FileHandler/AsyncFileHandler tạo.

### 12.1. Bốn đường ghi phổ biến

| Cách vận hành | stdout/stderr có thể đi tới | File JULI có thể đi tới |
|---|---|---|
| catalina.sh start trên Unix | catalina.out theo script và env | CATALINA_BASE/logs |
| catalina.sh run foreground | Terminal hoặc service supervisor | CATALINA_BASE/logs nếu có FileHandler |
| Windows Service (procrun) | Service logging/stdout/stderr theo wrapper settings | CATALINA_BASE/logs nếu có FileHandler |
| Docker/Kubernetes | Container runtime log stream | Volume/filesystem nếu JULI FileHandler còn bật |

Đây là các mẫu thông thường; path và hành vi cuối phụ thuộc service wrapper, startup script và cấu hình của image. Đừng áp dụng hướng dẫn rotate catalina.out cho Kubernetes stdout một cách máy móc.

### 12.2. catalina.out không phải lúc nào cũng tự xoay

Nếu shell append stdout/stderr vào catalina.out, file có thể tăng liên tục. Thay AsyncFileHandler.maxDays không tự rotate nó. Có thể dùng cơ chế rotation ở OS/service manager, chuyển toàn bộ console ra journald hoặc collector, hoặc thay đổi launch mode để không duy trì file này; phải kiểm tra chính xác ai đang giữ file descriptor.

Không xóa một file log lớn đang được process mở rồi giả định dung lượng đã được trả ngay. Trên Unix, process có thể tiếp tục ghi vào inode đã bị unlink đến khi đóng file descriptor. Sử dụng rotation/reopen hoặc restart theo cơ chế được hỗ trợ và theo dõi filesystem.

### 12.3. Console và file có thể là bản sao của cùng event

Nếu root logger có cả ConsoleHandler và AsyncFileHandler, cùng một JUL record sẽ được đưa đến cả hai. Khi stdout cũng được capture vào catalina.out, người vận hành có thể thấy record ở catalina.out và catalina.YYYY-MM-DD.log. Đây là **hai đích xuất của cùng một sự kiện**, không chứng minh application thực thi nghiệp vụ hai lần.

Muốn giảm duplicate, phải quyết định kiến trúc log:

- File-based logging được quản lý và rotate theo instance.
- Console-first logging để runtime/collector thu một lần.
- Hybrid có chủ đích cho một số nguồn đặc biệt.

Đừng xóa handler theo cảm tính nếu một hệ thống audit hoặc collector vẫn phụ thuộc vào file đó.

### 12.4. Container và tính bất biến

Với Docker/Kubernetes:

- Ưu tiên log stdout/stderr nếu platform đã có collector đáng tin cậy.
- Nếu vẫn dùng file, phải mount vị trí ghi phù hợp và áp retention/size quota.
- Không đưa log files vào image layer để giữ lại sau restart; dữ liệu runtime phải nằm đúng nơi do platform quản lý.
- Kiểm tra service account không-root có quyền ghi đúng output path.
- Gắn pod/container/namespace/deployment metadata ở collector, tránh hardcode tên pod trong code ứng dụng.

Tomcat process không cần biết chi tiết mọi hệ thống quan sát bên ngoài. Quan trọng là nguồn log được phát ổn định, collector không mất bản ghi trong điều kiện bình thường và có quy trình ứng phó khi collector chậm.

## 13. Rotation, retention, encoding và độ bền log

Một cấu hình ghi file tốt phải trả lời bốn câu hỏi: file mới được tạo khi nào, file cũ được xóa lúc nào, định dạng/encoding là gì, và chuyện gì xảy ra khi filesystem không ghi được?

### 13.1. Rotation theo ngày

JULI FileHandler/AsyncFileHandler có thể tạo file theo ngày dựa trên prefix/suffix và chính sách rotatable:

~~~text
logs/catalina.2026-11-27.log
logs/catalina.2026-11-28.log
logs/localhost.2026-11-28.log
~~~

Ví dụ trên là dạng tên thường gặp, không phải yêu cầu đúng từng ký tự ngày tháng cho mọi handler hoặc phiên bản. Nếu một handler được cấu hình prefix và suffix khác, tên file cũng khác.

### 13.2. maxDays và retention end-to-end

Ví dụ:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
~~~

Thuộc tính này thuộc JULI handler tương ứng. Nó không tự đặt retention cho:

- AccessLogValve.
- catalina.out do shell redirect.
- File do Logback/Log4j2 tạo.
- GC log do JVM tạo.
- Logs đã được đẩy lên Elasticsearch, OpenSearch, Loki, Splunk hoặc cloud logging.

Nếu chính sách yêu cầu 90 ngày audit logs nhưng handler chỉ lưu 30 ngày local, cần tính cả retention tại collector và tính toàn vẹn của bản ghi; không suy log ở collector chắc chắn đã đến đầy đủ nếu chưa kiểm tra pipeline.

### 13.3. Encoding và timezone

Nên dùng UTF-8 nhất quán để tiếng Việt, stack trace và ký tự quốc tế không bị sai. Với JULI:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
~~~

Timestamp có thể được trình bày theo timezone của JVM/host hoặc formatter cụ thể. Nếu nhiều node ở nhiều vùng giờ, nên chuẩn hóa timestamp về UTC tại nguồn hoặc trong collector, đồng thời bảo toàn timezone offset và log event time.

Không dùng timestamp text không có timezone như khóa duy nhất khi đối chiếu nhiều node. Dùng request ID/trace ID và nanosecond/millisecond timestamps nếu có, nhưng vẫn phải tính clock skew và các độ trễ truyền log.

### 13.4. Async log không bảo đảm persist trước khi request kết thúc

Ghi log bất đồng bộ có thể có một khoảng chờ giữa việc ứng dụng tạo event và lúc byte được ghi vào file. Nếu JVM chết đột ngột, disk hỏng hoặc queue bão hòa, một số bản ghi mới nhất có thể chưa kịp được persist.

Đối với audit sự kiện quan trọng như giao dịch tài chính hoặc quản lý quyền, không coi một dòng INFO gửi tới async log handler là chứng cứ nghiệp vụ duy nhất. Các event cần tính toàn vẹn cao có thể cần lưu bằng transaction/outbox, audit service hoặc cơ chế durable riêng.

### 13.5. Quản lý dung lượng

Một ước lượng sơ bộ:

~~~text
Log bytes/day ≈ events/second × average_bytes/event × 86400

Ví dụ minh họa:
  100 events/s × 500 bytes/event × 86400
  = 4,320,000,000 bytes/day (~4.32 GB decimal/day)
~~~

Đây chỉ tính log payload và không gồm JSON metadata, stack traces dài, file/collector overhead, retries, replication và compression. Khi bật FINE/FINER, events/second có thể tăng gấp nhiều lần; phải đo trước khi bật lâu.

### 13.6. Thất bại của logging cần được theo dõi

Một hệ thống có thể mất log vì:

- Disk đầy hoặc inode cạn.
- Sai quyền directory.
- File bị giữ bởi antivirus/Windows ACL.
- Volume hoặc remote filesystem treo.
- Collector không lấy được log.
- Log formatting quá tốn CPU hoặc gây exception.
- Async queue đầy hoặc JVM dừng không graceful.

Cần alert trên disk usage, log ingestion lag, error counts của collector và sự im lặng bất thường của một nguồn lẽ ra luôn có events. Nhưng đừng dùng “không có log ERROR” làm bằng chứng hệ thống khỏe; readiness, metrics và tracing vẫn cần thiết.

## 14. Structured logging, correlation ID và quan sát end-to-end

Khi một request đi qua Nginx, Tomcat, Servlet, JDBC và service phụ thuộc, chỉ ghi một dòng “NullPointerException” không đủ để liên kết các tầng.

### 14.1. Một bộ trường tối thiểu

Một bản ghi ứng dụng nên có các trường phù hợp:

| Trường | Mục đích |
|---|---|
| timestamp và timezone | Xếp thứ tự sự kiện giữa các node |
| severity | Phân nhóm theo INFO/WARNING/ERROR tương ứng |
| service, environment, version | Biết ứng dụng, môi trường và artifact |
| instance/pod/node | Phân biệt nguồn |
| logger/category | Nguồn phát log |
| requestId/traceId/spanId | Kết nối request và distributed trace |
| operation/route | Biết thao tác nghiệp vụ, tránh đưa PII từ raw URL |
| exception type | Nhóm lỗi và chuỗi nguyên nhân |
| durationMs hoặc status | Phân tích độ trễ và kết quả |

Không phải mọi bản ghi đều cần đủ tất cả trường. Startup logs chưa có request ID; background tasks nên dùng job ID. Đặt metadata ở collector cũng được, miễn chúng nhất quán và đáng tin cậy.

### 14.2. Correlation ID qua proxy

Một proxy có thể tạo hoặc chuẩn hóa request ID và chuyển vào header:

~~~nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header Host $host;
    proxy_pass http://inventory_tomcat;
}
~~~

Ứng dụng nhận header, validate độ dài/format, đưa request ID vào MDC/tracing context và ghi vào structured logs. Không dùng request ID làm dữ liệu authorization; client có thể cố giả mạo nếu proxy không chuẩn hóa header.

Với JUL thuần, không có MDC giống Logback mặc định. Có thể dùng LogRecord parameters hoặc ứng dụng/formatter riêng để gắn correlation context, nhưng phải cẩn thận với thread reuse và asynchronous execution. Một ThreadLocal chứa request ID cần được xóa ở cuối request; khi chuyển sang async executor, context không mặc nhiên được truyền qua.

### 14.3. Structured JSON và JULI

Tomcat OneLineFormatter không phải JSON formatter. Nếu hệ thống cần JSON:

- Ứng dụng có thể dùng Logback/Log4j2 JSON encoder.
- Một custom JUL Formatter có thể tạo JSON nếu được triển khai và bảo trì đúng.
- Collector có thể parse và enrich log text, nhưng multiline stack trace và thay đổi format cần xử lý.

Không biến thông điệp INFO bằng phép nối JSON thủ công ở nhiều Servlet thành một schema ổn định. Nếu chọn JSON logs, chuẩn hóa escaping, null values, timestamp, field naming và handling exception.

### 14.4. Access logs và application logs có thể dùng cùng request ID

Ví dụ access log:

~~~text
2026-11-28T10:20:00Z GET /api/items 200 durationMs=31 requestId=a1b2c3
~~~

Ví dụ ứng dụng:

~~~text
2026-11-28T10:20:00Z INFO InventoryService itemsLoaded requestId=a1b2c3 count=10
~~~

Cả hai là mẫu minh họa, không phải format mặc định. Khi hai bản ghi có cùng ID và timestamps hợp lý, người vận hành có thể thấy HTTP outcome tương ứng với logic ứng dụng. Tuy vậy, việc user có thể lặp lại request ID hoặc collector ingest trễ đòi hỏi thêm timestamp, instance ID và trace semantics phù hợp.

### 14.5. Metrics và tracing không thay log

| Công cụ | Câu hỏi phù hợp |
|---|---|
| Metrics | Có bao nhiêu lỗi, tốc độ tăng ra sao, p95/p99 latency thế nào? |
| Traces | Request đi qua hop nào và thời gian bị giữ ở đâu? |
| Logs | Exception/context cụ thể của một sự kiện là gì? |
| Access logs | HTTP method/path/status/time của request nào? |
| Audit trail | Ai thực hiện hành động đặc quyền, bằng cơ chế nào và kết quả gì? |

Không dùng FINEST logging toàn hệ thống để thay cho metrics của thread pool, DB connections hoặc Connector; làm vậy vừa tốn tài nguyên vừa khó truy vấn.

## 15. Bảo mật và quyền riêng tư trong logging

Log là dữ liệu có thể bị thu thập, sao chép, tìm kiếm và giữ lại lâu dài. Vì vậy, logging cần được xem là một đường xuất dữ liệu có rủi ro bảo mật riêng.

### 15.1. Những dữ liệu không nên ghi thẳng

- Password, API token, OAuth bearer token, session cookie và private key.
- Authorization headers hoặc raw HTTP request/response bodies chứa bí mật.
- JDBC URL chứa credential hoặc các tham số nhạy cảm.
- Số thẻ thanh toán, thông tin sức khỏe, dữ liệu cá nhân ngoài nhu cầu được phép.
- Email, địa chỉ hoặc định danh cá nhân khi không có mục đích được phê duyệt.
- Mọi biến môi trường/ConfigMap/secret mount in nguyên vẹn khi startup.

Nếu exception chứa thông tin nhạy cảm trong message, việc gọi log(level, message, exception) vẫn có thể làm lộ dữ liệu qua stack trace. Cần thiết kế exception handling/exception sanitization ở đúng lớp, không chỉ mask một số pattern ở collector sau khi đã ghi file local.

### 15.2. Ghi parameter an toàn

Ví dụ tốt hơn việc nối raw user input vào log:

~~~java
if (LOG.isLoggable(Level.INFO)) {
    LOG.log(
            Level.INFO,
            "Inventory import finished; itemCount={0}",
            importedCount);
}
~~~

Ở ví dụ trên, giá trị importedCount không phải dữ liệu cá nhân. Nếu cần log một request identifier, giới hạn định dạng và độ dài. Đừng log raw request body chỉ vì cần biết một import có lỗi.

### 15.3. Log injection

Input từ client có thể chứa newline, ký tự điều khiển hoặc chuỗi giống header log. Nếu ứng dụng ghi raw input vào text logs, attacker có thể tạo những dòng giả mạo. Structured logging với escaping chuẩn và validation giúp giảm rủi ro, nhưng phải bảo vệ cả output từ proxy/access logs.

Không đưa raw query string vào access log chỉ để xem một tham số. Query có thể chứa token hoặc dữ liệu cá nhân do client/ứng dụng gắn sai chỗ. Hãy log route template hoặc mã lỗi nghiệp vụ đã chuẩn hóa.

### 15.4. Phân quyền đọc và lưu giữ

Tách quyền:

- Service account ghi log local đúng directory.
- Operator đọc những log cần cho sự cố trong phạm vi trách nhiệm.
- Security/audit team truy cập audit events theo nhu cầu và pháp lý.
- Người dùng ứng dụng không được đọc log file qua URL/DefaultServlet.
- Collector có quyền đọc tối thiểu, giao tiếp có mã hóa và audit truy cập.

Cần đặt retention theo loại log và chính sách tổ chức, không chỉ theo dung lượng ổ đĩa. Khi xóa bản local, xác nhận collector/backup có chính sách phù hợp. Một exception log có thể chứa thông tin giao dịch cần bảo vệ tương đương với dữ liệu nguồn.

## 16. Troubleshooting: không thấy log, log trùng hoặc log quá lớn

Một sự cố logging thường có nhiều nguyên nhân. Bảng dưới đây giúp phân biệt những lớp cần kiểm tra.

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| Đặt logger FINE nhưng không thấy FINE | Handler vẫn INFO, logger name sai, không có event FINE | Cả logger và handler levels, category thực tế |
| Không thấy log khi startup Tomcat | Sửa sai CATALINA_BASE, config file chưa được nạp hoặc service wrapper thu console khác | JVM system properties, process owner, launch mode |
| Catalina log có, localhost log trống | Logger/handler của Host chưa được gắn hoặc không có event | ContainerBase category, handler routing |
| Application Logback DEBUG không thay đổi | Đang sửa JULI thay vì Logback | App logging backend và config thực tế |
| Thấy cùng sự kiện hai lần | useParentHandlers, ConsoleHandler+FileHandler, collector thu cả console/file | Source logger, destinations, IDs |
| File JULI không được tạo | Sai directory, permission, disk full, handler chưa khởi tạo/gắn | ACL, disk, startup handler errors |
| catalina.out tăng không dừng | stdout/stderr shell redirection, không thuộc AsyncFileHandler retention | Service startup script và log rotation |
| 404/500 có access log nhưng không có exception | Proxy trả status, app logging backend riêng hoặc code xử lý lỗi im lặng | Proxy vs Tomcat status, Logback/Servlet log |
| Không có request nào trong Tomcat | Request bị proxy/WAF chặn trước | Proxy access/error logs, upstream fields |
| Log nhiều sau redeploy | Logger/handler hoặc background thread của app cũ chưa giải phóng | Classloader leaks, thread names, duplicated appenders |
| Rất nhiều FINEST logs | Một package level quá rộng, handler ALL, log debug chưa rollback | Diff logging.properties, runtime logger levels |
| Chỉ một pod không có log | Config drift, disk/volume/collector hoặc service account khác | So sánh config/collector metadata theo pod |
| Log có ký tự tiếng Việt lỗi | Encoding khác nhau giữa handler/file reader/collector | UTF-8 ở nguồn và pipeline |
| Timestamp log lệch | JVM timezone khác nhau, clock skew hoặc collector parse sai | Timezone offset, NTP, formatter |
| Stack trace bị tách thành nhiều events | Collector multiline parsing không tương thích | Appender format và ingestion rules |

### 16.1. Kiểm tra tên logger có đúng không

Một developer có thể ghi:

~~~java
Logger.getLogger("com.example.inventory.order");
~~~

nhưng cấu hình:

~~~properties
com.example.inventory.orders.level = FINE
~~~

Một chữ s khác nhau khiến category mong muốn không được cấu hình. Hãy lấy đúng logger name từ source/config/runtime, đừng suy từ tên controller hoặc URL.

### 16.2. Handler INFO chặn logger FINE

~~~properties
com.example.inventory.level = FINE
java.util.logging.ConsoleHandler.level = INFO
~~~

Ngưỡng ConsoleHandler INFO vẫn lọc FINE. Nếu mục tiêu là quan sát trên console, đổi **cả** handler tương ứng tới FINE trong cửa sổ điều tra:

~~~properties
java.util.logging.ConsoleHandler.level = FINE
~~~

Nhưng chỉ làm trên instance đủ dung lượng/tài nguyên. Nếu root handler có nhiều nguồn, mức FINE ở handler có thể mở cửa cho các nguồn FINE khác đã được bật trước đó.

### 16.3. File có nhưng không có bản ghi

Sự tồn tại của catalina.YYYY-MM-DD.log không chứng minh category cần quan sát đang đi tới handler Catalina. Logger có thể dùng handler riêng, useParentHandlers=false, Filter riêng hoặc backend hoàn toàn khác.

Nên tạo một sự kiện có biết trước logger name, mức INFO và request ID trong staging, rồi đối chiếu:

1. Sự kiện có được code thực thi?
2. Logger có chấp nhận mức đó?
3. Handler nào được gắn?
4. Handler có chấp nhận mức đó?
5. Formatter/file permission có gây lỗi?
6. Collector có ingest và index record?

### 16.4. Lỗi quyền file và filesystem

Khi file handler không mở được đường dẫn, lỗi thường được ghi ra stderr hoặc error manager của logging subsystem. Kiểm tra:

- CATALINA_BASE/logs có tồn tại và service account có quyền ghi?
- Filesystem có hết dung lượng hoặc quota không?
- Đường dẫn có nằm trên volume mount đúng node không?
- Có process khác giữ file khiến Windows không mở được?
- Trong container read-only root filesystem, log path có writable mount không?

Không khắc phục bằng cách cấp quyền ghi toàn bộ CATALINA_BASE hoặc chạy JVM dưới root. Chỉ cấp quyền vào directory log cần thiết và xử lý nguyên nhân cụ thể.

### 16.5. Bản ghi trùng ở nhiều nơi

Một record có thể xuất hiện ở:

~~~text
catalina.2026-11-28.log
catalina.out
central-log-index
~~~

Đây có thể là một record được gửi tới file và console, rồi collector thu console; central index có thể thu thêm file một lần nữa. Không có cơ sở khẳng định code thực thi ba lần.

So sánh timestamp, thread, logger name, request ID, stack trace và đường collector. Nếu nguồn trùng, điều chỉnh chiến lược thu nhận trước khi dùng log counts làm số liệu lỗi nghiệp vụ.

## 17. Quy trình chẩn đoán một lỗi Tomcat bằng nhiều nguồn log

Giả sử sau deploy Inventory, một endpoint trả HTTP 500 trong khi Tomcat vẫn mở cổng. Cách điều tra:

~~~mermaid
flowchart TD
    A[Client nhận HTTP 500] --> B[Kiểm tra proxy/access log]
    B --> C{Request đã tới Tomcat?}
    C -->|Không| D[Proxy/WAF/ingress log và rule]
    C -->|Có| E[Tomcat access log: URL/status/time]
    E --> F[Tomcat Catalina/localhost log]
    F --> G{Có exception không?}
    G -->|Có| H[Đọc exception gốc và thời điểm deploy]
    G -->|Không| I[Application backend Logback/JUL khác]
    H --> J[Correlation với request ID và dependency]
    I --> J
    J --> K[Phân loại root cause và sửa đúng tầng]
~~~

### 17.1. Bước 1: xác định request và version

Ghi:

- Thời điểm lỗi với timezone.
- URL template và HTTP method, không sao chép raw credentials.
- Client status, request ID hoặc trace ID.
- Backend node/pod, Context path và artifact version.
- Tomcat/JDK và proxy version khi có thay đổi gần đây.

### 17.2. Bước 2: đọc access log

Kiểm tra request đã tới đúng Tomcat Host/Context hay bị upstream chặn. Nếu access log có 500 và duration 30.000 ms, kết hợp với proxy timings để xác định timeout hay exception.

Không mặc định HTTP 500 luôn tạo SEVERE log; application có thể chủ động trả status 500 sau khi bắt exception và chỉ log WARNING, hoặc hoàn toàn không log. Đây là thiếu observability cần xử lý ở code/config, không phải lỗi riêng của JULI.

### 17.3. Bước 3: đọc Catalina và localhost logs

Với một Context startup failure, tìm exception đầu tiên trong chuỗi, không chỉ dòng tóm tắt “one or more listeners failed to start”. Nếu hiện tượng chỉ xảy ra trên một node, so sánh Context XML, JDBC driver, certificate, port và resource của node đó.

### 17.4. Bước 4: tìm log ứng dụng

Nếu ứng dụng dùng Logback/SLF4J, tìm trong appender destination. Đọc stack trace kèm request ID, không chỉ tìm từ khóa ERROR toàn hệ thống. Nếu lỗi chỉ xuất hiện ở FINE khi reproduce, bật category tương ứng có thời hạn.

### 17.5. Bước 5: liên kết dependency

Nếu lỗi do DataSource/JNDI:

- NameNotFoundException: ưu tiên kiểm tra naming resource và Context.
- Pool acquisition timeout: xem pool active/waiters và connection leaks.
- JDBC authentication/network error: xem DB credential, TLS và connectivity.

Không tăng FINEST cho toàn container để xử lý lỗi JNDI nếu đã có exception cụ thể chỉ ra ResourceLink hoặc driver bị thiếu.

### 17.6. Bước 6: giữ bằng chứng và rollback chẩn đoán

Ghi lại logger categories đã tăng, thời điểm bật/tắt, log volume, log collection path và bản cấu hình baseline. Khi root cause được xác định, hoàn nguyên mức FINE/FINER và xác minh lượng log trở lại bình thường. Không để một điều tra kết thúc nhưng mức DEBUG vẫn bật cho tới lần deploy sau.

## 18. Bài thực hành: tách log của Inventory và kiểm tra mức FINE

Bài thực hành dành cho **local hoặc staging**. Không yêu cầu xuất secret, mở cổng debug hoặc chạy tải trên production.

### 18.1. Chuẩn bị

Giả định:

- Tomcat 10.1 standalone có CATALINA_BASE rõ ràng.
- WAR Inventory có một Servlet hoặc service dùng java.util.logging.
- Có quyền đọc/sửa cấu hình và restart/redeploy ở staging.
- Log directory có quyền ghi và còn dung lượng.
- Có bản copy cấu hình ban đầu để rollback.

### 18.2. Code tạo sự kiện có thể kiểm chứng

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.logging.Level;
import java.util.logging.Logger;

@WebServlet("/diagnostics/log-test")
public class LogTestServlet extends HttpServlet {
    private static final Logger LOG =
            Logger.getLogger("com.example.inventory.diagnostics");

    @Override
    protected void doGet(
            HttpServletRequest req,
            HttpServletResponse resp) throws IOException {
        LOG.info("Inventory log test INFO marker");
        LOG.fine("Inventory log test FINE marker");
        LOG.log(Level.WARNING, "Inventory log test WARNING marker");
        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().write("ok");
    }
}
~~~

Đây chỉ là servlet chẩn đoán. Hãy bảo vệ route bằng authentication/network policy hoặc chỉ đóng gói trong artifact staging, rồi **loại bỏ trước khi phát hành production**. Không để một endpoint bất kỳ từ Internet có thể tạo log không giới hạn để gây DoS/log injection.

### 18.3. Baseline INFO

Trong logging.properties của ứng dụng hoặc instance tương ứng:

~~~properties
com.example.inventory.diagnostics.level = INFO
~~~

Đảm bảo handler nhận INFO và được gắn đúng logger/ancestor. Gọi endpoint một lần:

~~~bash
curl -i http://127.0.0.1:8080/inventory/diagnostics/log-test
~~~

Kỳ vọng: thấy INFO và WARNING; không thấy FINE nếu level của logger hiện là INFO. Nếu không thấy cả INFO, phải kiểm tra route, backend, handler và destination.

### 18.4. Bật FINE có thời hạn

Trong môi trường đã kiểm soát:

~~~properties
com.example.inventory.diagnostics.level = FINE
1inventory.org.apache.juli.AsyncFileHandler.level = FINE
~~~

Chỉ dùng 1inventory nếu đó chính xác là handler được định nghĩa và gắn với logger. Nếu dùng ConsoleHandler, cấu hình handler ấy ở FINE. Sau reload/redeploy/restart **theo cơ chế thực tế** của cấu hình, gọi endpoint một lần, tìm cả ba marker và xác minh file/container stream.

### 18.5. Thử inheritance và duplication

Chỉnh logger con có file handler riêng và useParentHandlers=false, kiểm tra một marker chỉ ghi ở nơi dự kiến. Sau đó thử bật propagation trong staging để hiểu vì sao một event có thể đi tới cả logger riêng và root handler.

Không đo số lần servlet được gọi bằng cách đếm thô số dòng text trong các log destinations khác nhau, nhất là khi console/file được collector thu trùng.

### 18.6. Test lỗi ghi file có kiểm soát

Không cố làm đầy đĩa hoặc chmod sai production. Trên staging, có thể xác minh cấu hình với một log directory riêng, không tồn tại hoặc không có quyền ghi được tạo trong môi trường thử; quan sát handler error và phục hồi đường dẫn đúng. Mục tiêu là biết nơi tìm lỗi của chính logging subsystem.

### 18.7. Hoàn nguyên và kiểm tra

1. Khôi phục logger về INFO.
2. Khôi phục handler level về baseline.
3. Kiểm tra INFO/WARNING vẫn được ghi.
4. Loại endpoint test khỏi artifact được phát hành hoặc chỉ cho staging.
5. Xóa/retire log chứa dữ liệu thử theo retention policy, không xóa dữ liệu cần audit.
6. Ghi nhận đường đi log và thời điểm thay đổi.

## 19. Case study: chuẩn hóa logging trên cụm Inventory

Giả sử dịch vụ Inventory chạy ba Tomcat nodes sau Nginx. Ứng dụng dùng SLF4J/Logback, còn Tomcat core dùng JULI. Cụm có collector thu stdout/stderr và index trung tâm.

Ban đầu đội vận hành gặp:

- Một node có catalina.out tăng đến hàng chục GB.
- Cùng exception xuất hiện hai lần trong dashboard.
- Khi bật org.apache.catalina.level=FINE, log ứng dụng Spring không tăng.
- Ứng dụng đôi lúc trả 503 nhưng chỉ tìm thấy access log, không có exception trong catalina.log.
- Một node không có localhost.log sau đợt rollout.

### 19.1. Xác định nguồn sự kiện

Mô hình thực tế cần được lập thành bảng:

| Nguồn | Logger/backend | Output dự kiến | Collector |
|---|---|---|---|
| Tomcat Catalina | JULI | ConsoleHandler | Container stdout/stderr |
| ServletContext.log | JULI/Context | Console hoặc localhost handler theo chính sách | Container collector |
| InventoryService | SLF4J + Logback | Logback ConsoleAppender | Container collector |
| Tomcat access log | AccessLogValve | File hoặc cơ chế tập trung đã cấu hình | Agent phụ trách access log |
| Nginx | Nginx logging | Proxy access/error logs | Proxy collector |

Đây là **thiết kế mục tiêu minh họa**, không phải mặc định của mọi Tomcat image. Nếu tổ chức cần giữ file Catalina/localhost cục bộ để tra cứu khi collector mất kết nối, có thể duy trì file + console có chủ đích và cấu hình deduplication/retention tương ứng.

### 19.2. Xử lý catalina.out tăng dung lượng

Đội vận hành xác định catalina.out đến từ shell redirect stdout/stderr của một node chạy startup script cũ, trong khi các node mới thu trực tiếp container logs. Giải pháp phù hợp là thống nhất launch mode và cơ chế rotation hoặc collector, **không** chỉ giảm AsyncFileHandler.maxDays.

Sau thay đổi, kiểm tra:

- File cũ có còn được process giữ descriptor không?
- stderr và startup errors vẫn được thu không?
- Lỗi trước khi JULI khởi tạo có còn nhìn thấy không?
- Disk usage và collector ingestion có ổn định không?

### 19.3. Xử lý duplicate logging

Một record có thể đi qua JULI ConsoleHandler, được shell ghi vào catalina.out, đồng thời JULI FileHandler ghi catalina.YYYY-MM-DD.log; agent thu cả file lẫn stdout. Phương án giảm trùng là chỉ định **một pipeline chính** cho mỗi nguồn và loại bỏ input trùng trong collector.

Nếu vẫn cần hai đích, dùng event ID/correlation ID và ghi rõ nguồn nào được dùng để tính metrics sự cố. Không xóa toàn bộ file log khi chưa đánh giá yêu cầu phục hồi/audit.

### 19.4. Xử lý Spring log không nhận FINE

InventoryService dùng SLF4J + Logback, nên mức DEBUG của nó được điều khiển bởi Logback hoặc cấu hình Spring logging. JULI FINE cho org.apache.catalina không quyết định Logback DEBUG.

Thay đổi tốt hơn:

~~~xml
<logger name="com.example.inventory.repository" level="DEBUG" />
~~~

Đoạn trên nằm trong Logback configuration của ứng dụng, không nằm trong Tomcat logging.properties. Bật theo category cụ thể, có thời hạn, dùng formatter/appender và collector đã kiểm soát.

### 19.5. Xử lý 503 nhưng không có exception trong Catalina

Đội vận hành đối chiếu request ID giữa Nginx, Tomcat AccessLogValve và Inventory Logback. Nếu 503 được application trả chủ động khi JDBC pool chạm giới hạn, app có thể không ghi SEVERE trong Catalina. Sửa observability bằng structured warning có mã lỗi, dependency/pool metrics và trace, không nhất thiết cần bật FINEST của Tomcat.

### 19.6. Xử lý node không có localhost.log

Kiểm tra node còn chạy cùng logging.properties không, handler localhost có được khai báo/gắn không, directory writable không, và có event nào đi tới logger Host/Context không. Nếu deployment chuyển sang console-only theo thiết kế thì file localhost.log không xuất hiện có thể hoàn toàn bình thường; điều cần xác nhận là **event của Context vẫn được thu ở nơi dự kiến**.

## 20. Áp dụng thay đổi logging.properties và rollback

Không có một cách áp dụng cấu hình duy nhất cho mọi kiểu deployment. Với standalone Tomcat, JULI được khởi tạo sớm từ cấu hình logging; trong nhiều quy trình, việc chỉnh logging.properties cho container rồi **rolling restart** là cách dễ tái lập và dễ xác nhận nhất. Với per-webapp config, redeploy/restart Context có thể đủ tùy nơi file được nạp và cách triển khai.

### 20.1. Dynamic logger level không đồng nghĩa reload toàn file

JUL API có thể đổi level của một Logger object tại runtime nếu code/operator có quyền, nhưng:

- Sự thay đổi có thể chỉ tồn tại tới lần restart tiếp theo.
- Handler level có thể vẫn chặn record.
- Runtime logger có thể thuộc classloader/context khác với dự kiến.
- Việc reload toàn bộ LogManager configuration có thể đóng/tạo lại handlers và tác động toàn instance.

Không hướng dẫn gọi LogManager.readConfiguration trực tiếp từ một HTTP endpoint công khai. Nếu cần cơ chế đổi level động, hãy dùng management plane đã được bảo vệ, xác định đúng backend và ghi audit, sau đó đồng bộ lại cấu hình nguồn để tránh drift.

### 20.2. Một quy trình production

1. Ghi baseline JULI config, service startup flags, Logback/Log4j config và output destinations.
2. Chọn category cần đổi và mức tối thiểu đủ quan sát.
3. Kiểm tra handler route, volume dự kiến và disk/collector capacity.
4. Chuẩn bị cấu hình mới dưới version control hoặc configuration management.
5. Kiểm thử trên staging bằng marker log INFO/FINE/WARNING và điều kiện lỗi thực tế.
6. Áp dụng ở một instance canary; restart/redeploy đúng phạm vi được cho phép.
7. Kiểm tra startup errors, application readiness, log xuất hiện đúng nơi, không trùng vô chủ đích.
8. Quan sát log events/sec, file size, CPU, memory, I/O, collector lag và 5xx rate.
9. Rollout dần phần còn lại khi đạt điều kiện.
10. Hoàn nguyên mức chi tiết và config tạm sau incident, lưu lại bằng chứng.

### 20.3. Rollback phải bao gồm service manager

Nếu thay cả logging.properties và launch mode (catalina.sh run, Windows Service, systemd hoặc container entrypoint), rollback không chỉ là khôi phục file properties. Nó còn cần phục hồi JVM options, service wrapper stdout/stderr routing, mounts và collector inputs. Sau rollback, xác nhận log của startup trước khi Context lên cũng được thu, vì loại log này rất quan trọng khi ứng dụng không start.

### 20.4. Không tắt log để “sửa” tình trạng đĩa đầy

Trong incident disk full, giảm DEBUG volume có thể là biện pháp giảm tải ngay lập tức, nhưng cần đồng thời kiểm tra rotation/retention, file descriptors, collector, container writable layer và ứng dụng spam log bất thường. Tắt toàn bộ JULI hoặc chuyển root OFF có thể khiến người vận hành mất chính tín hiệu cần để xử lý sự cố.

## 21. Những nhầm lẫn thường gặp

**“logging.properties là file duy nhất quyết định mọi log trong JVM.”** Sai. Application có thể dùng Logback/Log4j 2, JVM có GC logs, proxy có access log, và stdout/stderr do process supervisor thu.

**“FINE trong JUL là DEBUG keyword tương đương của mọi thư viện.”** Chỉ gần nghĩa; framework backend và bridge quyết định.

**“Tăng logger lên FINE chắc chắn thấy thêm log.”** Handler có thể ở INFO, backend sai, Filter chặn hoặc code không phát FINE.

**“Mọi file catalina.* và localhost.* đều được tạo dù không có sự kiện.”** Handler routing, config và output path quyết định, không thể suy file bắt buộc tồn tại.

**“Đặt level của parent logger INFO sẽ loại toàn bộ FINE từ child.”** Effective level và propagation tới parent handler có semantics khác nhau; parent handler level mới là cổng lọc ở đích.

**“Log xuất hiện hai lần chứng minh request được xử lý hai lần.”** Có thể do ConsoleHandler, FileHandler, parent handlers hoặc collector ingest trùng.

**“maxDays của JULI xoay và xóa catalina.out.”** catalina.out có thể đến từ stdout shell redirection, cần rotation riêng.

**“AccessLogValve cũng đọc mức FINE trong logging.properties.”** Access log request được cấu hình bằng Valve hoặc hệ thống proxy, không phải JULI level.

**“OneLineFormatter tự bảo đảm không có multiline.”** Stack traces hoặc message có newline vẫn cần collector multiline handling.

**“Đưa raw request body vào DEBUG là an toàn vì chỉ operator thấy.”** Logs có nhiều bản sao và retention dài; token, password và dữ liệu cá nhân vẫn phải được hạn chế.

**“Thay file logging.properties đang chạy tự có hiệu lực.”** Không được giả định như vậy; cách reload phụ thuộc LogManager, classloader và launch mode.

**“Tomcat process còn chạy thì mọi Context đã ghi startup success.”** Có thể một Context fail nhưng Tomcat vẫn phục vụ webapp khác; phải đọc đúng Host/Context log và readiness.

**“Không có ERROR log nghĩa là hệ thống không có lỗi.”** Logger/filter/backend/collector có thể đang loại record, hoặc ứng dụng trả lỗi mà không log.

## 22. Checklist vận hành logging cho Tomcat

### 22.1. Kiến trúc và phạm vi

- [ ] Biết chính xác Tomcat/JDK version, CATALINA_BASE và JVM LogManager property.
- [ ] Phân biệt Catalina/localhost/Manager logs, access logs, app logs và stdout/stderr.
- [ ] Biết app dùng JUL, SLF4J/Logback, Log4j 2 hay cầu nối.
- [ ] Có bản đồ logger/handler/appender → file/console/collector.
- [ ] Mỗi webapp cần cấu hình JULI riêng hay backend riêng đã được quyết định rõ.
- [ ] Không có logging bridge vòng lặp hoặc provider conflict.

### 22.2. Logger, handler và level

- [ ] Logger categories đặt đúng tên, đúng phạm vi.
- [ ] Effective logger level và handler level đều đã được xác minh.
- [ ] useParentHandlers/propagation có chủ đích, tránh duplicate.
- [ ] handlers, .handlers và logger-specific handlers được khai báo/gắn đúng.
- [ ] FileHandler/AsyncFileHandler có directory, prefix, formatter, encoding phù hợp.
- [ ] Không còn FINE/FINER/FINEST bất thường sau incident.
- [ ] Có cách tạo marker log để xác minh cấu hình hiệu lực ở staging.

### 22.3. File, console, retention

- [ ] Service account có quyền ghi đúng directory, không cần root.
- [ ] catalina.out, JULI files, access logs và framework logs có rotation riêng phù hợp.
- [ ] Retention local/collector/backup đáp ứng policy, không bị xóa sớm hoặc giữ quá lâu.
- [ ] Disk usage, inode/quota, collector ingestion lag và dropped events được giám sát.
- [ ] UTF-8, timezone/UTC và xử lý multiline exception nhất quán.
- [ ] Container stdout/stderr được thu đúng; không có duplicate inputs không chủ ý.
- [ ] Có cách truy cập startup error ngay cả khi Context không start.

### 22.4. Dữ liệu nhạy cảm và correlation

- [ ] Không log password, Authorization, token, cookies hoặc private key.
- [ ] Query, user input và error messages được kiểm tra log injection/PII.
- [ ] Request ID/trace ID được tạo hoặc chuẩn hóa tại ingress tin cậy.
- [ ] Correlation ID tồn tại giữa access log, app log và tracing khi có request.
- [ ] Quyền truy cập local files và centralized logs được giới hạn/audit.
- [ ] Log retention đáp ứng chính sách pháp lý và riêng tư.

### 22.5. Thay đổi production

- [ ] Đã backup/diff cấu hình gốc và xác định file có hiệu lực.
- [ ] Đã test logger level, handler route và output trên staging.
- [ ] Cách áp dụng thay đổi (restart/redeploy/dynamic level) được ghi rõ.
- [ ] Có canary và chỉ số theo dõi log events/sec, CPU, disk, 4xx/5xx, readiness.
- [ ] Có rollback config, service flags và collector inputs.
- [ ] Không còn endpoint tạo log test hoặc diagnostic logging dư thừa trên production.

## 23. Tài liệu tham khảo

- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, ClassLoaderLogManager, logging.properties, per-webapp configuration, console và application logging.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): AccessLogValve, request log patterns, RemoteIpValve và logging ở request pipeline.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): ranh giới Common/Webapp classloaders và ứng dụng logging.
- [Apache Tomcat 10.1 — Configuration Reference](https://tomcat.apache.org/tomcat-10.1-doc/config/index.html): tài liệu theo từng component và phiên bản.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): quyền quản lý và bảo vệ thông tin nhạy cảm.
- [Java SE — java.util.logging Overview](https://docs.oracle.com/en/java/javase/21/docs/api/java.logging/java/util/logging/package-summary.html): Logger, Level, Handler, Formatter và log records.
- [Java SE — Logger API](https://docs.oracle.com/en/java/javase/21/docs/api/java.logging/java/util/logging/Logger.html): log levels, parent handlers và Logger methods.
- [Java SE — LogManager API](https://docs.oracle.com/en/java/javase/21/docs/api/java.logging/java/util/logging/LogManager.html): cấu hình LogManager và handler initialization.
- [SLF4J Manual](https://www.slf4j.org/manual.html): facade và providers/bindings của ứng dụng.
- [Logback Manual](https://logback.qos.ch/manual/index.html): logger levels, appenders, formatters và cấu hình ứng dụng.
- [Log4j 2 Manual](https://logging.apache.org/log4j/2.x/manual/index.html): API/backend, configuration và appenders.
- [Nginx HTTP Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html): log_format và access_log ở reverse proxy.

Các ví dụ được định hướng cho standalone Apache Tomcat 10.1 và JDK tương thích; nhiều đường dẫn, tên handler, formatter và cách thu console có thể khác theo bản Tomcat/JDK và cách đóng gói. Cần đối chiếu chính tài liệu của phiên bản đang chạy, config file có hiệu lực và backend logging của từng WAR trước khi thay production.

**Kết luận:** logging.properties là trung tâm cấu hình **JULI** trong Tomcat, nhưng không phải là cấu hình duy nhất của mọi log. Để kiểm soát log đúng, cần nối chính xác **Logger → Level → Handler → Formatter → destination**, hiểu kế thừa và useParentHandlers, phân biệt JULI với framework logging và AccessLogValve, rồi quản lý rotation, volume, bảo mật, correlation và vòng đời cấu hình. Một thay đổi logging chỉ đạt khi có thể tái hiện bản ghi ở đúng nơi, đúng mức chi tiết và đúng chi phí, đồng thời có phương án hoàn nguyên an toàn.
