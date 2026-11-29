# JULI và hệ thống log nội bộ của Tomcat

Apache Tomcat có nhiều luồng nhật ký khác nhau: thông báo khởi động và dừng server, lỗi Catalina/Connector/Servlet/JSP, log do ứng dụng Java ghi, thông tin request HTTP và dữ liệu in ra console. Trong môi trường production, các dòng này có thể xuất hiện tại `catalina.YYYY-MM-DD.log`, `localhost.YYYY-MM-DD.log`, `catalina.out`, stdout/stderr của container, access log hoặc hệ thống quan sát tập trung. Chúng không phải tất cả đều do một bộ ghi log duy nhất tạo ra.

**JULI** là cơ chế logging mặc định của phần nội bộ Tomcat, xây dựng trên `java.util.logging` (JUL) và mở rộng để quản lý logger/handler theo classloader của từng ứng dụng web. Hiểu JULI giúp người vận hành biết **điều gì được ghi ở đâu, tại sao bật FINE nhưng không thấy log, vì sao xuất hiện log trùng, vì sao hai WAR cần cấu hình logging khác nhau và khi nào log có thể bị bỏ khi hàng đợi bất đồng bộ đầy**.

Bài học thuộc chương *Nhật ký* của module Tomcat trong hạ tầng vận hành Java, tập trung vào kiến trúc JULI, `ClassLoaderLogManager`, `logging.properties`, các handler và logger nội bộ. Log truy cập HTTP, Log4j/SLF4J, journald/Kubernetes và log tập trung cũng được giải thích để xác định **ranh giới** của JULI, không đánh đồng các hệ thống. Ví dụ dùng Apache Tomcat 11.0.x với Jakarta Servlet; khi áp dụng trên Tomcat 9/10, bản vá và môi trường chạy khác, phải đối chiếu cấu hình thực tế.

## 1. Phân loại các nguồn log của một Tomcat instance

### 1.1. Năm luồng thông tin thường gặp

| Luồng | Ví dụ nội dung | Thành phần chủ yếu | Chỗ có thể thấy |
|---|---|---|---|
| **Tomcat internal log** | Lifecycle, Connector, deployment, session, JNDI, lỗi Catalina | JULI/JUL với logger `org.apache.*` | `catalina.*.log`, console |
| **ServletContext log** | `context.log("...")`, lỗi web application | Logging nội bộ của Tomcat theo Context category | Thường `localhost.*.log` hoặc handler đã cấu hình |
| **Application log** | `Logger.info()`, SLF4J, Logback, Log4j 2 | Framework/handler ứng dụng chọn | File riêng, console, collector hoặc JULI nếu dùng JUL |
| **Access log** | Remote IP, method, URI, HTTP status, duration | `AccessLogValve`/`JsonAccessLogValve` | `localhost_access_log.*.txt` hoặc đường dẫn riêng |
| **Console/process output** | `System.out`, `System.err`, uncaught exception, thread dump | Java process, startup script/service supervisor | `catalina.out`, journal, Docker/K8s logs, Windows service log |

Một request bị lỗi có thể tạo **nhiều sự kiện ở nhiều luồng**: access log ghi `500`, ứng dụng ghi stack trace, Catalina ghi lỗi khi dispatch và stdout nhận một thông điệp khác. Cần phân biệt bản sao của **cùng một LogRecord** với các log riêng biệt từ các thành phần cùng quan sát một sự cố.

### 1.2. Những tên file phổ biến không phải định luật

Với bộ cấu hình JULI mẫu của Tomcat:

```text
$CATALINA_BASE/
├── conf/
│   └── logging.properties
└── logs/
    ├── catalina.2026-11-28.log
    ├── localhost.2026-11-28.log
    ├── manager.2026-11-28.log
    ├── host-manager.2026-11-28.log
    ├── localhost_access_log.2026-11-28.txt
    └── catalina.out               # Phụ thuộc cách chạy Unix
```

Đây là **ví dụ cấu trúc**, không bảo đảm từng file tồn tại trên mọi máy. Nếu ứng dụng Manager/Host Manager không có hoặc handler của nó đã bị bỏ, file tương ứng có thể không có. Nếu chạy dưới systemd/container, console có thể được bắt vào journal/log driver thay vì `catalina.out`. Với Windows service, file output của service wrapper có tên khác.

### 1.3. Ba câu hỏi trước khi tìm log

1. **Ai tạo sự kiện?** Tomcat core, ServletContext, thư viện, ứng dụng, access valve hay JVM?
2. **Ai quyết định có ghi?** Logger level, Handler level, Filter, application framework, hoặc chính sách ghi access log?
3. **Dòng log đi đâu?** Console, FileHandler, AsyncFileHandler, ứng dụng riêng, log driver hoặc collector?

Nếu không trả lời ba câu này, thao tác sửa `conf/logging.properties` dễ không có tác dụng hoặc vô tình tạo log trùng.

## 2. JULI là gì và vì sao Tomcat không chỉ dùng JUL mặc định?

### 2.1. Hai tầng trong tên JULI

Tài liệu Tomcat mô tả logging nội bộ sử dụng một **bản Apache Commons Logging được đổi package**, gắn cứng với `java.util.logging`. Bên cạnh đó, Tomcat cung cấp những lớp mở rộng của JUL, đặc biệt:

- `org.apache.juli.ClassLoaderLogManager`.
- `org.apache.juli.FileHandler`.
- `org.apache.juli.AsyncFileHandler`.
- `org.apache.juli.OneLineFormatter`.

Vì vậy:

- **JUL** là API/framework logging tiêu chuẩn của JDK (`java.util.logging`).
- **JULI** là các thành phần logging Tomcat cung cấp để bổ sung khả năng phù hợp với Servlet container.
- **Apache Commons Logging API** mà ứng dụng tự đóng gói không đồng nghĩa logging nội bộ Tomcat dùng đúng bản Commons Logging trong WAR.

Tomcat cố ý tách logging nội bộ khỏi framework Commons Logging mà một WAR có thể dùng, nhằm hạn chế xung đột classloader và version.

### 2.2. Giới hạn của LogManager JUL thuần trong môi trường multi-WAR

Một JVM Tomcat có thể chạy:

```text
Tomcat JVM
├── Catalina / shared classes
├── WebappClassLoader: /orders
├── WebappClassLoader: /billing
└── WebappClassLoader: /portal
```

Các ứng dụng có thể có logger cùng tên, ví dụ `com.example.Service`. Với LogManager của JDK theo kiểu cấu hình JVM-wide, việc tách cấu hình và lifecycle của các logger cho từng WAR khó kiểm soát: tất cả ở chung một tiến trình, nhưng mỗi WAR có thể redeploy độc lập.

JULI bổ sung khả năng quản lý cấu hình riêng cho **classloader** của mỗi web application. Tomcat cũng thông báo cho JULI khi unload một ứng dụng để giải phóng những reference logger/handler liên quan, giúp giảm khả năng giữ lại classloader cũ sau redeploy.

### 2.3. Kiến trúc tổng quát

```mermaid
flowchart TB
    TC[Tomcat Catalina / Coyote / Jasper] --> API[Tomcat internal logging API]
    API --> JUL[java.util.logging API]
    WA[Webapp A dùng JUL] --> JUL
    WB[Webapp B dùng JUL] --> JUL
    JUL --> M[org.apache.juli.ClassLoaderLogManager]
    M --> G[Global conf/logging.properties]
    M --> PA[WAR A: WEB-INF/classes/logging.properties]
    M --> PB[WAR B: WEB-INF/classes/logging.properties]
    G --> H1[ConsoleHandler]
    G --> H2[AsyncFileHandler catalina / localhost]
    PA --> H3[Handler riêng ứng dụng A]
    PB --> H4[Handler riêng ứng dụng B]
```

Đây là sơ đồ khái niệm: logging framework ứng dụng như Logback có thể không đi qua JULI; không phải mọi log Java đều qua `ClassLoaderLogManager`.

### 2.4. Nơi chứa thư viện JULI

Trong cấu trúc cài đặt thông thường, `tomcat-juli.jar` nằm ở `$CATALINA_HOME/bin`. Tomcat hỗ trợ dùng bản trong `$CATALINA_BASE/bin` nếu có, theo Class Loader How-To.

Không sao chép tùy ý `tomcat-juli.jar` vào `WEB-INF/lib` để “bật JULI” cho từng WAR. JULI là thành phần của bootstrap/logging subsystem, cần được khởi tạo ở cấp JVM và liên kết với vòng đời Catalina.

## 3. JULI được bật như thế nào khi Tomcat khởi động?

### 3.1. Các system properties quan trọng

Tomcat startup scripts thiết lập một cấu hình tương đương:

```text
-Djava.util.logging.manager=org.apache.juli.ClassLoaderLogManager
-Djava.util.logging.config.file=$CATALINA_BASE/conf/logging.properties
```

Đường dẫn trong dòng thứ hai là cách biểu diễn minh họa trên Unix; trên Windows sử dụng đường dẫn phù hợp. Các script xử lý cả trường hợp file config không đọc được và các override môi trường.

Ý nghĩa:

- `java.util.logging.manager`: chọn LogManager được JVM khởi tạo.
- `java.util.logging.config.file`: trỏ đến file cấu hình JUL toàn cục.
- `ClassLoaderLogManager`: quản lý logger/handler theo classloader, thay cho LogManager JVM mặc định.

Hai property cần có **trước khi LogManager được khởi tạo**. Đổi chúng sau khi JVM chạy thường không thay được implementation đã nạp.

### 3.2. Các đường chạy khác nhau

| Cách chạy | Điều cần nhớ |
|---|---|
| `catalina.sh run` hoặc script Tomcat tiêu chuẩn | Script thường chuẩn bị JULI và `logging.properties` |
| `startup.sh`/`catalina.sh start` | Thường đi qua logic script tương tự; console có thể redirect |
| Windows `catalina.bat` | Có cơ chế thiết lập JULI tương ứng |
| Windows service wrapper | Cần kiểm tra JVM options và output của service |
| systemd unit tự viết gọi trực tiếp `java` | Không tự có các options do `catalina.sh` bổ sung nếu không khai |
| IDE/integration test nhúng Tomcat | Cần xem launcher/embedded config, không giả định giống Tomcat standalone |
| Docker/Kubernetes image tùy chỉnh | Kiểm tra entrypoint thực tế, config mount và stdout/stderr |

Nếu tự khởi chạy Tomcat bằng lệnh Java không đi qua script tiêu chuẩn, có thể quên `ClassLoaderLogManager` hoặc file cấu hình. Khi đó việc đặt `WEB-INF/classes/logging.properties` có thể không hoạt động đúng như khi chạy Tomcat độc lập.

### 3.3. Xác định nơi cấu hình thực tế

Những bước kiểm tra an toàn:

1. Xác định `CATALINA_HOME` và `CATALINA_BASE` của đúng process.
2. Xác định launcher/service unit/entrypoint đã khởi chạy process.
3. Xem JVM options liên quan `java.util.logging.manager` và `java.util.logging.config.file`.
4. Kiểm tra quyền đọc `conf/logging.properties`.
5. Xác minh thực tế bằng một logger thử nghiệm trong staging.

Có thể dùng `jcmd` với JVM mà bạn được phép chẩn đoán:

```bash
jcmd <PID> VM.command_line
```

Phần `<PID>` là placeholder, không phải cú pháp chạy trực tiếp. Chú ý command line/JVM properties có thể chứa password hoặc secret; chỉ truy cập/log chúng trong kênh quản trị được bảo vệ, tránh sao chép nguyên kết quả vào ticket.

### 3.4. Khi file logging.properties không hiện hữu

Nếu file cấu hình toàn cục không được chỉ định hoặc không đọc được, Tomcat/JUL có thể dùng cấu hình fallback dựa trên JRE. Khi đó console handler có thể thay thế những file handler mong muốn.

**Không kết luận mất log chỉ vì thư mục `logs` rỗng**. Có thể log đang đi stdout/stderr do supervisor bắt, hoặc JVM đang dùng một file config khác. Xác minh source và destination trước khi sửa.

## 4. LogRecord, Logger, Handler, Formatter và Filter

### 4.1. Luồng xử lý một bản ghi

Một ứng dụng gọi:

```java
Logger logger = Logger.getLogger("com.example.orders.CheckoutService");
logger.info("payment validated");
```

Trong JUL/JULI, đơn giản hóa thành:

```mermaid
flowchart LR
    A[Ứng dụng / Tomcat tạo sự kiện] --> L[Logger + level]
    L -->|Cho phép| R[LogRecord]
    L -->|Từ chối| X[Không phát bản ghi]
    R --> H[Handler]
    H --> F{Handler level và Filter}
    F -->|Đạt| M[Formatter]
    M --> O[Console hoặc file]
    F -->|Không đạt| X
```

Một logger có thể có nhiều handler; LogRecord có thể đi tới handler của logger cha nếu `useParentHandlers` cho phép. Do đó log trùng thường là vấn đề **handler routing** chứ không phải ứng dụng gọi `logger.info()` hai lần.

### 4.2. Vai trò từng thành phần

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| `Logger` | Danh mục phát log, có tên và mức lọc | `org.apache.catalina.session` |
| `Level` | Mức độ nghiêm trọng/chi tiết | `SEVERE`, `INFO`, `FINE` |
| `LogRecord` | Đối tượng mang message, level, throwable, timestamp... | Một sự kiện exception |
| `Handler` | Ghi hoặc chuyển bản ghi ra một đích | `ConsoleHandler`, `AsyncFileHandler` |
| `Formatter` | Chuyển record thành dòng text | `OneLineFormatter` |
| `Filter` | Điều kiện bổ sung để chấp nhận/từ chối record | Custom `java.util.logging.Filter` |
| `LogManager` | Quản lý cây logger và cấu hình | `ClassLoaderLogManager` |
| `ClassLoader` | Phân chia scope giữa Tomcat và WAR | Catalina vs `WebappClassLoader` |

### 4.3. Thứ tự mức log JUL

Từ mức độ nghiêm trọng lớn hơn đến mức chi tiết hơn:

```text
OFF    Không ghi
SEVERE Lỗi nghiêm trọng
WARNING Cảnh báo
INFO   Thông tin vận hành
CONFIG Thông tin cấu hình
FINE   Chẩn đoán
FINER  Chi tiết hơn
FINEST Chi tiết nhất
ALL    Cho phép mọi mức
```

`OFF` và `ALL` là giá trị đặc biệt. Thứ tự này thuộc Java JUL, không nhất thiết trùng tên level của SLF4J/Logback (`ERROR/WARN/INFO/DEBUG/TRACE`). Khi có bridge, cần hiểu ánh xạ giữa hệ thống.

### 4.4. Logger level và Handler level đều cần qua

Nếu logger `org.apache.catalina.session` bật `FINE` nhưng handler chỉ chấp nhận `INFO` trở lên, LogRecord `FINE` sẽ không xuất hiện.

```properties
# Logger cho phép FINE.
org.apache.catalina.session.level = FINE

# Handler này vẫn loại FINE.
1catalina.org.apache.juli.AsyncFileHandler.level = INFO
```

Muốn ghi FINE ở đích đó, phải điều chỉnh handler threshold phù hợp:

```properties
org.apache.catalina.session.level = FINE
1catalina.org.apache.juli.AsyncFileHandler.level = FINE
```

Nếu logger chỉ kết nối tới ConsoleHandler thay vì 1catalina handler, cần thay **đúng handler thực tế**; đừng sửa một handler không được logger sử dụng.

### 4.5. Kế thừa level và parent handlers

JUL có cây logger theo tên phân cấp. Logger con có thể kế thừa effective level từ cha khi chưa được set trực tiếp; LogRecord có thể được chuyển tới handler của cha.

JULI mở rộng cấu hình:

```properties
com.example.orders.level = INFO
com.example.orders.handlers = 4orders.org.apache.juli.AsyncFileHandler
com.example.orders.useParentHandlers = false
```

Việc đặt `useParentHandlers=false` có thể tránh phát cùng record vào cả handler riêng và handler root. Nhưng nếu handler riêng bị sai, bạn có thể vô tình làm **mất toàn bộ log** của logger đó. Cần kiểm thử khi thay propagation.

## 5. File cấu hình toàn cục `conf/logging.properties`

### 5.1. Vì sao phải sửa đúng `CATALINA_BASE`?

Tomcat hỗ trợ tách:

- `CATALINA_HOME`: bộ cài Tomcat dùng chung.
- `CATALINA_BASE`: cấu hình và dữ liệu cho một instance.

Khi nhiều instance dùng chung binary, mỗi `CATALINA_BASE/conf/logging.properties` có thể khác nhau. Sửa file ở `CATALINA_HOME/conf` **không nhất thiết** thay đổi process đang chạy nếu BASE đã trỏ nơi khác.

### 5.2. Ví dụ cấu hình global có thể đọc và kiểm thử

Đoạn sau dùng tên handler có tiền tố số theo cú pháp JULI. Đây là **cấu hình mẫu cho môi trường staging**, không được copy ghi đè nguyên file production nếu đang có logger/handler khác.

```properties
# Danh sách handler được cấu hình trong LogManager này.
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2localhost.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

# Handler root: log Tomcat core không có routing riêng.
.handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
            java.util.logging.ConsoleHandler

# Handler ghi Catalina.
1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

# Handler riêng cho messages thuộc Host/Context.
2localhost.org.apache.juli.AsyncFileHandler.level = ALL
2localhost.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
2localhost.org.apache.juli.AsyncFileHandler.prefix = localhost.
2localhost.org.apache.juli.AsyncFileHandler.maxDays = 30
2localhost.org.apache.juli.AsyncFileHandler.encoding = UTF-8

# Console khi vận hành cần collector đọc stdout/stderr.
java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8

# Logger của Tomcat theo Host.
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = \
    2localhost.org.apache.juli.AsyncFileHandler

# Chỉ bật debug rất hẹp khi cần.
org.apache.catalina.session.level = INFO
```

Thông số 30 ngày là **chính sách ví dụ**, không phải mặc định Tomcat. Với môi trường chỉ thu qua stdout, có thể quyết định bỏ file handler để tránh hai bản sao; với môi trường cần audit file, có thể bỏ ConsoleHandler khỏi root.

### 5.3. Tại sao `handlers` và `.handlers` là hai dòng khác nhau?

JULI có phân biệt:

- `handlers`: khai báo các handler được khởi tạo trong cấu hình.
- `.handlers`: khai báo những handler gắn với **root logger**.

Ví dụ có handler `2localhost` trong danh sách `handlers` nhưng không đặt ở root: nó chỉ nhận log khi logger phù hợp được gắn tới `2localhost` bằng cấu hình `.handlers` riêng.

Nếu bỏ dấu chấm trước `.handlers` hoặc nhầm tên prefix, logger có thể đi sai đích hoặc không còn đích nào. Vì vậy phải phân biệt **có handler trong cấu hình** với **có logger route tới handler đó**.

### 5.4. Tiền tố số của JULI

JULI hỗ trợ nhiều instance của cùng một lớp handler bằng tên dạng:

```text
1catalina.org.apache.juli.AsyncFileHandler
2localhost.org.apache.juli.AsyncFileHandler
3manager.org.apache.juli.AsyncFileHandler
```

Tiền tố phải **bắt đầu bằng chữ số và kết thúc bởi dấu chấm**. Đây là extension của JULI, không phải cú pháp mọi LogManager JUL tiêu chuẩn đều hỗ trợ.

Ví dụ `1catalina.` và `2localhost.` không phải package/class mới: chúng chỉ giúp JULI phân biệt hai handler cùng loại để cấu hình `directory`/`prefix`/`maxDays` khác nhau.

### 5.5. Property substitution

JULI hỗ trợ thay system properties trong giá trị config:

```properties
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
```

Trong classloader web application hỗ trợ `WebappProperties` còn có:

```text
${classloader.webappName}
${classloader.hostName}
${classloader.serviceName}
```

Những giá trị này hữu ích khi muốn tên file log thay đổi theo WAR/Host/Service. **Đừng nhầm cú pháp substitution của JULI với mở rộng mọi environment variable trong shell**; biến môi trường chỉ được đưa vào qua cơ chế phù hợp và không thể mặc định dùng trực tiếp trong mọi vị trí.

### 5.6. Mẫu mặc định Catalina, localhost, manager

Tài liệu Tomcat đưa ví dụ các logger:

```properties
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].handlers = \
    2localhost.org.apache.juli.AsyncFileHandler

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/manager].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/manager].handlers = \
    3manager.org.apache.juli.AsyncFileHandler
```

Các phần `[Catalina]`, `[localhost]` và `[/manager]` phản ánh **Engine name, Host name, Context path**. Nếu Host thực tế là `api.example.test`, copy tên logger mặc định `localhost` rồi kỳ vọng mọi message tự đi tới đó là sai. Cần xác định logging category từ cấu hình container đang chạy.

## 6. Handler của JULI và cách chọn đích

### 6.1. `ConsoleHandler`

JUL standard `java.util.logging.ConsoleHandler` ghi lên `System.err`. Theo Tomcat logging how-to, formatter thường được cấu hình:

```properties
java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8
```

Console không tự tạo file. Nếu startup script redirect stdout/stderr thành `catalina.out`, log console cũng có thể nằm trong file đó. Với Docker/Kubernetes, log driver có thể thu chúng qua standard streams.

### 6.2. `org.apache.juli.FileHandler`

JULI `FileHandler` ghi append vào file theo mẫu:

```text
{directory}/{prefix}{date}{suffix}
```

Các thuộc tính:

| Thuộc tính | Chức năng |
|---|---|
| `directory` | Thư mục log; nên dùng đường dẫn xác định/absolute |
| `prefix` | Phần đầu tên file, ví dụ `catalina.` |
| `suffix` | Phần cuối, thường `.log` |
| `rotatable` | Có tự đổi file theo ngày khi ghi qua mốc ngày không |
| `maxDays` | Số ngày giữ file JULI handler, phụ thuộc cấu hình |
| `bufferSize` | Buffering/flush policy |
| `encoding` | Character encoding, ưu tiên `UTF-8` |
| `level` | Mức thấp nhất handler chấp nhận |
| `formatter` | Cách chuyển record sang text |

Đối với `FileHandler`, giá trị `rotatable=true` cho phép đổi file theo ngày vào lần ghi đầu tiên sau nửa đêm; không phải cơ chế rotate theo dung lượng. Tên file có date string dạng `yyyy-MM-dd` theo implementation được tài liệu hóa.

### 6.3. `org.apache.juli.AsyncFileHandler`

`AsyncFileHandler` kế thừa `FileHandler` nhưng đưa `LogRecord` vào hàng đợi để worker thread ghi ra file bất đồng bộ.

Ưu điểm:

- Thread đang xử lý request không nhất thiết phải đợi một lần ghi disk cho mọi log.
- Có thể giảm độ trễ ghi log thông thường.
- Có thể chịu được burst trong giới hạn queue và khả năng ghi disk.

Nhược điểm:

- Hàng đợi có giới hạn và **có chính sách bỏ record khi đầy**.
- Khi disk lỗi/đầy/không ghi được, log có thể trễ hoặc mất theo chính sách.
- Shutdown đột ngột có thể khiến record chưa kịp flush.
- Ghi log quá dày vẫn ảnh hưởng CPU, bộ nhớ và I/O tổng thể.

**Async không có nghĩa durability tuyệt đối.** Với audit log buộc phải lưu bền vững, cần cơ chế lưu audit/transaction phù hợp thay vì chỉ dựa vào JULI async file.

### 6.4. Khi nào dùng handler nào?

| Nhu cầu | Lựa chọn | Đánh đổi |
|---|---|---|
| Log nội bộ vào file theo ngày | `AsyncFileHandler` | Có queue và overflow policy |
| Cần ghi đồng bộ/flush cụ thể | `FileHandler` với buffer policy | Tăng chi phí I/O trên đường xử lý |
| Container stdout-only | `ConsoleHandler` hoặc logging adapter phù hợp | Phụ thuộc log driver/collector |
| Log ứng dụng theo chuẩn JSON riêng | Framework/handler ứng dụng | Không tự do JULI tạo JSON cho mọi record |
| Access log HTTP nhiều request | `AccessLogValve`/`JsonAccessLogValve` | Cơ chế khác JULI |
| Audit tài chính/bảo mật cần giữ chắc | Durable audit store/event pipeline | Cần consistency, schema, kiểm toán riêng |

### 6.5. `OneLineFormatter`

`org.apache.juli.OneLineFormatter` giúp đưa record và thông tin liên quan vào định dạng phù hợp với một sự kiện log dễ đọc, hạn chế việc một dòng dài tràn cấu trúc text log. Tuy nhiên throwable/stack trace vẫn có thể có nhiều dòng; không coi formatter một dòng là cam kết mọi exception chỉ chiếm đúng một dòng vật lý.

Nếu yêu cầu JSON structured logging, cần chọn một formatter/collector phù hợp và kiểm thử escaping, timestamp, exception fields; không tự suy diễn rằng `OneLineFormatter` là JSON formatter.

## 7. Mức log: bật đủ để chẩn đoán, không gây ngập

### 7.1. Các lớp logging cùng tác động

Để một dòng `FINE` xuất hiện:

- Logger phát record phải có effective level không chặn FINE.
- Logger/ancestor routing phải dẫn đến ít nhất một Handler.
- Handler đó phải có level/Filter cho phép FINE.
- Formatter không được lỗi.
- Đích phải ghi được và record không bị AsyncFileHandler bỏ khi queue đầy.

Một thay đổi duy nhất như `java.util.logging.ConsoleHandler.level=FINEST` không giúp nếu chính logger vẫn đặt `INFO`.

### 7.2. Ví dụ bật log session trong staging

Trong `conf/logging.properties`:

```properties
# Chỉ phạm vi debug có liên quan tới session.
org.apache.catalina.session.level = FINE

# Handler thực sự nhận record cần mở threshold phù hợp.
1catalina.org.apache.juli.AsyncFileHandler.level = FINE
```

Nếu muốn kiểm tra Connector handshake, logger thuộc category khác; cần tìm đúng class/package đang phát log trước khi đổi. Không bật `org.apache.level=ALL` cho toàn Tomcat production chỉ vì muốn tìm một lỗi.

### 7.3. Khoanh vùng và thời gian

Quy trình chẩn đoán:

1. Xác định một node/Context và triệu chứng.
2. Chọn logger category cụ thể.
3. Chọn mức `FINE`/`FINER`/`FINEST` theo độ chi tiết cần.
4. Nới handler threshold phù hợp; cân nhắc một file riêng.
5. Ghi lại thời điểm, version và người thực hiện.
6. Theo dõi log rate, disk, queue và latency.
7. Kết thúc kiểm tra, khôi phục cấu hình cũ.
8. Kiểm tra log không vô tình chứa password, token hay payload.

Với hệ thống chạy nhiều node, tăng debug trên tất cả node cùng lúc có thể tạo log storm. Nên chẩn đoán có phạm vi và thời hạn.

### 7.4. JULI không tự phân biệt mức DEBUG của framework khác

Ví dụ ứng dụng dùng SLF4J + Logback, gọi `logger.debug()`. Nếu backend của SLF4J không bridge sang JUL, đổi `org.apache.catalina.*.level=FINE` không tác động tới message đó.

Để biết backend thực tế, xem dependency và cấu hình của **chính WAR** qua quy trình build/release được phép; không đoán chỉ từ log file.

## 8. Cấu hình JULI riêng cho một WAR

### 8.1. Vị trí

Nếu muốn dùng JULI trực tiếp trong web application:

```text
orders.war
├── WEB-INF/
│   ├── classes/
│   │   ├── logging.properties
│   │   └── com/example/orders/OrderServlet.class
│   ├── lib/
│   └── web.xml
└── index.html
```

JULI có thể đọc `WEB-INF/classes/logging.properties` của webapp qua classloader khi sử dụng Tomcat `ClassLoaderLogManager`. Đây là tính năng per-webapp của JULI; nó **không** buộc mọi framework logging trong WAR phải dùng file đó.

### 8.2. Ví dụ file của ứng dụng

```properties
# WEB-INF/classes/logging.properties

handlers = org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler
.handlers = org.apache.juli.AsyncFileHandler

org.apache.juli.AsyncFileHandler.level = INFO
org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
org.apache.juli.AsyncFileHandler.prefix = ${classloader.webappName}.
org.apache.juli.AsyncFileHandler.encoding = UTF-8
org.apache.juli.AsyncFileHandler.maxDays = 14

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter

com.example.orders.level = INFO
```

Giải thích:

- `handlers` khai báo handler có thể dùng trong scope webapp.
- `.handlers` chọn handler của root trong scope đó.
- `classloader.webappName` giúp phân biệt output theo tên webapp.
- Level `INFO` tránh log debug mặc định.
- `maxDays=14` là policy **ví dụ**, không phải yêu cầu Tomcat.
- ConsoleHandler có khai báo nhưng root không gắn tới nó; nếu muốn gửi console, cần thêm vào `.handlers` hoặc logger cụ thể.

Nếu ứng dụng đã dùng một framework khác, không thêm file logging.properties chỉ vì nghĩ đây là quy ước chung. Cấu hình JULI chỉ phù hợp khi ứng dụng hoặc thư viện thực sự dùng JUL/JULI.

### 8.3. Per-webapp classloader và redeploy

Khi redeploy WAR:

- Classloader cũ được Tomcat unload khi không còn reference.
- JULI hỗ trợ loại bỏ cấu hình logger/handler theo lifecycle ứng dụng.
- File handler do JULI quản lý trong scope app có thể được đóng/cleanup phù hợp.
- Nếu thread của ứng dụng tự tạo và không dừng, nó vẫn có thể giữ reference classloader/logging framework và gây leak.

Không kỳ vọng JULI tự giải quyết mọi classloader leak từ thread, ThreadLocal, static cache, driver hoặc thư viện logging khác. Ứng dụng vẫn phải cleanup executor/handler riêng.

### 8.4. Tên logger trùng giữa các WAR

Hai WAR có thể cùng:

```java
Logger.getLogger("com.example.shared.Service");
```

Trong môi trường Tomcat dùng `ClassLoaderLogManager`, cấu hình và lifecycle JUL được quản lý theo classloader. Tuy vậy, nếu thư viện/framework lưu logger ở shared/common classloader hoặc có static global state, hành vi có thể khác.

Không đặt application-specific logging backend vào common classpath mà chưa hiểu ảnh hưởng giữa nhiều ứng dụng. Cần kiểm thử nhiều WAR/redeploy khi thiết kế logging dùng chung.

### 8.5. Phân tách bảo mật file log ứng dụng

Nếu mỗi WAR được phép tạo file riêng dưới `$CATALINA_BASE/logs`, Tomcat runtime account phải có quyền ghi. Trên cùng JVM/process, ứng dụng có thể có khả năng đọc những file mà runtime account được phép đọc; **đường file log riêng không phải cơ chế sandbox dữ liệu giữa các WAR**.

Với những ứng dụng có mức tin cậy khác nhau hoặc tenant cần cô lập mạnh, xem xét tách process/container/VM và log sink/ACL riêng.

## 9. `ServletContext.log()` và logger Catalina theo Context

### 9.1. Servlet logging API

Jakarta Servlet cung cấp:

```java
import jakarta.servlet.ServletContext;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

public class ExampleServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        ServletContext context = getServletContext();

        context.log("Order request reached servlet");
        try {
            simulateWork();
        } catch (IllegalStateException ex) {
            context.log("Order processing failed", ex);
            response.sendError(500);
            return;
        }

        response.getWriter().write("OK");
    }

    private void simulateWork() {
        // Chỉ là ví dụ minh họa.
    }
}
```

Khi gọi `ServletContext.log(String)`, Tomcat gửi message vào logging nội bộ. Trong Tomcat 11, overload có Throwable được ghi ở mức `SEVERE`; overload chỉ có string ở mức `INFO`.

**Đừng gọi `context.log()` cho mỗi request ở production nếu ứng dụng có traffic lớn**, trừ khi đó là chính sách có chủ đích. AccessLogValve phù hợp hơn với thông tin request thường xuyên.

### 9.2. Logger category của ServletContext

Theo Tomcat Logging How-To, category có dạng:

```text
org.apache.catalina.core.ContainerBase.[${engine}].[${host}].[${context}]
```

Ví dụ Engine `Catalina`, Host `localhost`, Context `/orders`:

```text
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/orders]
```

Nếu cần route các record của Context vào file riêng, cấu hình tại **logging cấp container**; Tomcat lưu ý logging bằng `ServletContext.log()` **không được override bởi webapp logging.properties** theo cách ứng dụng muốn.

### 9.3. Ví dụ route một Context tới handler riêng

Trong `$CATALINA_BASE/conf/logging.properties`:

```properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2orders.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler

1catalina.org.apache.juli.AsyncFileHandler.level = ALL
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

2orders.org.apache.juli.AsyncFileHandler.level = ALL
2orders.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
2orders.org.apache.juli.AsyncFileHandler.prefix = orders-context.
2orders.org.apache.juli.AsyncFileHandler.encoding = UTF-8

org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/orders].level = INFO
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/orders].handlers = \
    2orders.org.apache.juli.AsyncFileHandler
org.apache.catalina.core.ContainerBase.[Catalina].[localhost].[/orders].useParentHandlers = false
```

Đây là **cấu hình mẫu rút gọn**: nếu ghi đè danh sách `handlers` của file global thực tế, phải giữ lại những handler đang cần cho Catalina, localhost, Manager, Host Manager và các logger khác. Không copy-paste đoạn này thay nguyên file production.

### 9.4. Khi thông điệp từ một WAR lại xuất hiện trong localhost

Nếu ứng dụng gọi `ServletContext.log()`, record thường nằm trong logger container theo Context và có thể route về `localhost.*.log`. Điều đó không chứng minh logger của WAR bị lỗi.

Để chẩn đoán, xem **API phát log**:

- `context.log()` → logger container theo Context.
- `java.util.logging.Logger` trong WAR → JULI classloader scope nếu JULI đã bật.
- `org.slf4j.Logger` → backend framework của WAR.
- `System.out.println()` → process stdout.

## 10. `catalina.out` khác `catalina.*.log` như thế nào?

### 10.1. `catalina.out` thường là redirect của console

Trên Unix, khi chạy Tomcat bằng startup script theo cách ghi console vào file, stdout/stderr được redirect tới `catalina.out` hoặc đường dẫn do `CATALINA_OUT` quy định.

Nó có thể chứa:

- Record JULI gửi tới ConsoleHandler.
- `System.out.println()` / `System.err.println()`.
- Thread dump nếu JVM in ra console.
- Uncaught exception ngoài logging framework.
- Output của thư viện hoặc native component.

**File này không phải chính `AsyncFileHandler` của JULI tạo ra.** Vì thế file có thể tăng lớn dù JULI đã rotate `catalina.YYYY-MM-DD.log`.

### 10.2. Log trùng do ConsoleHandler và AsyncFileHandler

Cấu hình mặc định Tomcat có thể route cùng record vào:

```text
JULI LogRecord
   |
   +--> AsyncFileHandler --> catalina.2026-11-28.log
   |
   +--> ConsoleHandler ---> System.err
                              |
                              +--> catalina.out (nếu script redirect)
```

Khi thu cả file JULI và `catalina.out` vào cùng collector, có thể thấy **hai bản ghi trông giống nhau**. Nếu metrics đếm theo số dòng lỗi, trùng log có thể dẫn tới cảnh báo giả.

### 10.3. Quyết định một chiến lược production

| Môi trường | Chiến lược thường phù hợp |
|---|---|
| Tomcat trên VM, collector tail file | Giữ JULI file handler; cân nhắc bỏ root ConsoleHandler |
| systemd/journald thu stdout | Có thể ưu tiên console; kiểm tra cấu hình JULI và không nhân đôi file |
| Docker/Kubernetes | Thường ưu tiên stdout/stderr và log driver/agent, tránh file ephemeral không được thu |
| Hệ thống yêu cầu lưu file audit dài hạn | Thiết kế sink bền vững riêng, không dựa duy nhất vào `catalina.out` |
| Windows service | Xác định stdout/stderr redirection theo service wrapper, không suy diễn từ Unix |

Không xóa `catalina.out` đang mở mà không hiểu process vẫn giữ file descriptor. Trên Unix, xóa file mà tiến trình vẫn ghi có thể không trả dung lượng disk ngay cho tới khi descriptor được đóng.

### 10.4. `swallowOutput` chỉ là giải pháp hỗ trợ legacy

Context có thuộc tính:

```xml
<Context swallowOutput="true" />
```

Tomcat có thể chặn một số cuộc gọi trực tiếp `System.out/System.err` **trong giai đoạn xử lý request** và đưa chúng vào logging theo ServletContext. Nhưng tài liệu chính thức cảnh báo:

- Không bảo đảm chặn output ở thread riêng/asynchronous work.
- Không chặn logging framework đã giữ direct reference tới output stream.
- Không thay thế việc sửa ứng dụng dùng logger chuẩn.
- Có thể làm việc tìm nguồn output trở nên khó hơn.

**Không bật `swallowOutput` như giải pháp phổ quát cho mọi output.**

## 11. Access logging: liên quan nhưng không nằm trong JULI

### 11.1. Vì sao AccessLogValve tách riêng?

Tomcat có `org.apache.catalina.valves.AccessLogValve` để ghi một bản ghi cho HTTP request theo format web server. Tài liệu Valve Component ghi rõ AccessLogValve sử dụng logic I/O riêng vì cần xử lý throughput cao với overhead thấp, **không dùng JULI/Commons Logging cho từng request record**.

Ví dụ cấu hình Host:

```xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="localhost_access_log"
           suffix=".txt"
           pattern="%a %l %u %t &quot;%r&quot; %s %b" />
</Host>
```

Đây là một đoạn Host, không phải toàn bộ `server.xml`. Giá trị `pattern` là cú pháp riêng của AccessLogValve, không phải `OneLineFormatter`.

### 11.2. Đừng dùng `logging.properties` để bật/tắt access log

Ví dụ không có tác dụng như bạn mong đợi:

```properties
# Không dùng logger level này để điều khiển từng dòng AccessLogValve.
org.apache.catalina.valves.AccessLogValve.level = FINE
```

Nếu cần thay path, pattern, rotation, request attributes hoặc tắt access logs, hãy kiểm tra cấu hình `Valve` trong `server.xml`/Context. JULI logger chỉ liên quan những thông báo nội bộ **của chính Valve**, không thay việc Valve phát access record.

### 11.3. IP của client phía sau proxy

Khi có `RemoteIpValve`, Servlet có thể thấy địa chỉ client suy ra từ header đáng tin. Tuy nhiên AccessLogValve có tùy chọn:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       requestAttributesEnabled="true"
       pattern="%a %t &quot;%r&quot; %s %b" />
```

Để access log lấy địa chỉ đã xử lý, cần cân nhắc cả `RemoteIpValve.requestAttributesEnabled` và `AccessLogValve.requestAttributesEnabled`. Không tự log raw `X-Forwarded-For` rồi coi phần tử đầu tiên là IP thật nếu proxy không sanitize.

### 11.4. Khi nào log gì?

| Nhu cầu | Cơ chế |
|---|---|
| Một HTTP request trả 404 trong bao lâu | AccessLogValve |
| Lý do Servlet Context không deploy | JULI Catalina/Host log |
| Lỗi JDBC pool khi lấy connection | JULI hoặc framework logger tương ứng |
| Stack trace nghiệp vụ cần correlation | Framework ứng dụng hoặc ServletContext.log có kiểm soát |
| Request bị proxy/CDN chặn trước Tomcat | Log phía proxy/CDN |
| Tomcat JVM bị OOM/kill | JVM stderr, GC/error logs, system/journal và monitoring |

## 12. AsyncFileHandler và rủi ro mất log khi quá tải

### 12.1. Cơ chế hàng đợi bất đồng bộ

```mermaid
flowchart LR
    L1[Logger A] --> Q[AsyncFileHandler shared queue]
    L2[Logger B] --> Q
    L3[Logger C] --> Q
    Q --> W[Writer thread]
    W --> D[(Disk log files)]
    Q -->|Đầy| P{Overflow policy}
    P -->|Drop| X[Record có thể bị mất]
    P -->|Block| B[Thread phát log bị chờ]
```

Tài liệu Tomcat 11 cho biết `AsyncFileHandler` có giới hạn queue **toàn cục** qua system property, không phải 10.000 record cho mỗi Handler.

### 12.2. Hai system properties cần nhớ

| JVM system property | Default Tomcat 11 | Ý nghĩa |
|---|---:|---|
| `org.apache.juli.AsyncMaxRecordCount` | `10000` | Tối đa số `LogRecord` trong queue toàn cục |
| `org.apache.juli.AsyncOverflowDropType` | `1` | Cách xử lý record mới khi queue đầy |

Giá trị `AsyncOverflowDropType`:

| Value | Hành vi khi queue đầy | Đánh đổi |
|---:|---|---|
| `1` | Bỏ record mới nhất **đang nằm trong queue** | Có thể mất log |
| `2` | Bỏ record cũ nhất **đang nằm trong queue** | Có thể mất lịch sử sớm |
| `3` | Chặn thread phát log cho tới khi queue có chỗ | Giảm mất record do queue đầy nhưng tăng độ trễ/blocking |
| `4` | Bỏ record hiện tại vừa phát | Có thể mất log mới |

Mặc định Tomcat 11 là `1`. Đây là các chính sách xử lý queue overload, **không phải cam kết lưu trữ bền vững khi process crash/disk hỏng**.

### 12.3. Vì sao không chọn `3` trong mọi trường hợp?

Nếu disk chậm hoặc writer thread không ghi kịp:

- Với `1`, `2` hoặc `4`: request có thể tiếp tục nhưng log bị bỏ theo chính sách.
- Với `3`: thread gọi logger có thể bị chặn, gây backlog request, cạn thread pool hoặc kéo dài latency.
- Với mọi lựa chọn: nếu disk đầy, lỗi I/O hoặc process chết, logging vẫn có thể gặp sự cố khác.

Vì vậy policy phải chọn theo loại log và SLO. Không đổi sang blocking mode chỉ để “chắc chắn không mất log” mà chưa load test tác động lên throughput.

### 12.4. Cấu hình JVM ở startup

Nếu chính sách cần thay queue limit/overflow, thêm JVM options **trước lúc Tomcat khởi động**, ví dụ qua `setenv.sh` hoặc cấu hình service được quản lý:

```bash
# Ví dụ staging; giá trị cần benchmark và được phê duyệt.
CATALINA_OPTS="$CATALINA_OPTS \
-Dorg.apache.juli.AsyncMaxRecordCount=20000 \
-Dorg.apache.juli.AsyncOverflowDropType=4"
```

Chú ý các hệ thống launch Tomcat khác nhau có cách cấp JVM options khác nhau. Không viết lệnh này vào file cấu hình JULI rồi kỳ vọng property JVM startup tự có hiệu lực.

### 12.5. Cách quan sát mất log

Các tín hiệu:

- Event count tại nguồn cao nhưng collector nhận ít hơn.
- Timestamp log xuất hiện khoảng trống khi CPU/disk bị nghẽn.
- Log đứt quãng cùng lúc I/O wait/GC tăng.
- Disk đầy, file handler lỗi quyền hoặc queue overload.
- Logging mất log chỉ trên một node.
- Hệ thống audit không có sự kiện mà business DB đã commit.

Không suy ra “không có lỗi” chỉ từ việc không tìm thấy SEVERE trong file. Khi đường logging gặp sự cố, **sự im lặng có thể là dấu hiệu của lỗi logging**.

### 12.6. Nếu audit bắt buộc không được mất?

Những sự kiện có giá trị pháp lý/tài chính có thể cần:

- Ghi transaction/audit vào database hoặc durable event log.
- Outbox pattern để liên kết thay đổi nghiệp vụ và sự kiện.
- Retention, kiểm tra toàn vẹn, chống sửa/xóa và truy cập theo role.
- Retry, backpressure, alert và quy trình xử lý thất bại.
- Có thể vẫn ghi thêm JULI message để chẩn đoán.

Không thiết kế một audit trail bắt buộc chỉ dựa vào `AsyncFileHandler` và assumption rằng queue luôn rỗng.

## 13. Rotation, retention, disk và log collection

### 13.1. Rotation của FileHandler theo ngày

`org.apache.juli.FileHandler` có thuộc tính `rotatable` (default true) và tên file có ngày khi rotate. Nó thường chuyển sang file theo ngày ở lần ghi đầu sau midnight.

```properties
1catalina.org.apache.juli.AsyncFileHandler.rotatable = true
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.suffix = .log
```

Đây là rotation **theo thời gian/ngày**, không tự bảo đảm một file sẽ không vượt quá 1 GB nếu traffic/log volume cao trong một ngày.

### 13.2. Retention có hai lớp cần phân biệt

Một số hướng dẫn Tomcat nêu retention mặc định file log là **90 ngày**. Trên thực tế, mẫu `conf/logging.properties` của Tomcat 11 đặt `maxDays=90` cho các handler JULI. Javadoc của chính `FileHandler` cũng ghi thuộc tính class default `maxDays=-1`, nghĩa là giữ không giới hạn nếu handler **không được cấu hình**.

Kết luận: **không suy luận từ mặc định theo tài liệu chung**. Hãy đọc cấu hình hiệu lực của handler đang chạy và thiết lập retention bằng chính sách rõ ràng:

```properties
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 30
```

Lưu ý:

- `maxDays<=0` nghĩa là giữ không giới hạn trong behavior được tài liệu hóa.
- `maxDays` không tự điều khiển `catalina.out`.
- `maxDays` của JULI không đồng nghĩa retention của AccessLogValve.
- File đã được collector tải lên nơi khác vẫn cần retention tại log platform.
- Xóa file và retention cần phù hợp yêu cầu kiểm toán/pháp lý.

### 13.3. `catalina.out` có thể tăng mãi

Vì `catalina.out` thường là output redirection, không phải JULI FileHandler, rotation của `catalina.YYYY-MM-DD.log` không làm `catalina.out` tự rotate.

Trên VM, cần một chiến lược riêng như:

- Chuyển stdout/stderr sang journald/syslog có retention.
- Cấu hình startup/service để không cần output file dài hạn.
- Dùng rotation do supervisor/log management hỗ trợ, bảo đảm xử lý file descriptor đúng.
- Giám sát disk free và inode.

Không mặc định dùng `copytruncate` mà không cân nhắc khả năng mất/trùng log trong khoảng copy/truncate.

### 13.4. File output trong container

Nếu Tomcat chạy trong container:

- File dưới container writable layer có thể biến mất khi Pod bị thay.
- Ghi cả ConsoleHandler và AsyncFileHandler làm tăng I/O và dung lượng.
- Volume log riêng cần chiến lược collector/retention/ACL.
- Nhiều Pod không nên ghi cùng một file trên shared volume mà không có cơ chế đồng bộ.
- Nên xác định chuẩn thu thập log cho platform (stdout/stderr, sidecar, node agent hoặc centralized logging).

Không chuyển toàn bộ framework logging sang stdout mà chưa xác nhận collector và alerting hoạt động.

### 13.5. Quyền filesystem

Service account Tomcat phải có quyền ghi vào thư mục handler và không nên có quyền sửa toàn bộ binary/config.

Ví dụ mô hình trên Linux:

```bash
sudo install -d -o tomcat -g tomcat -m 0750 /var/log/tomcat-orders
```

Nếu dùng đường dẫn `directory=/var/log/tomcat-orders`, phải bảo đảm service account đã tồn tại, có quyền ghi và cơ chế rotation cũng có quyền phù hợp. Không dùng `chmod 777` để xử lý lỗi log write.

File log có thể chứa IP, email, request metadata hoặc exception mang PII; áp dụng ACL, encryption at rest nếu yêu cầu, retention và audit access.

## 14. Application logging frameworks và JULI

### 14.1. Không ép mọi WAR dùng cùng framework

Tomcat cho phép ứng dụng dùng:

- `java.util.logging`.
- `SLF4J` làm API với backend như Logback.
- `Log4j 2`.
- Framework do thư viện cung cấp.
- `ServletContext.log()`.

JULI phục vụ nội bộ Tomcat và có thể quản lý JUL trong webapp, nhưng **không tự cấu hình các backend khác**. Một file `logback.xml` của WAR không tự làm thay đổi logging Catalina.

### 14.2. SLF4J bridge là gì?

Bridge có thể chuyển record từ một API sang backend khác, ví dụ JUL → SLF4J hoặc Commons Logging → SLF4J. Tuy nhiên:

- Cần xác định dependency/backend thực tế.
- Hai bridge ngược chiều có thể tạo loop hoặc log duplication.
- Việc đưa framework ứng dụng vào common classloader có thể tạo xung đột giữa WAR.
- Tomcat internal logging được thiết kế độc lập khỏi bản Commons Logging của WAR.
- Chuyển toàn bộ internal JULI sang một framework khác là thay đổi bootstrap/runtime có rủi ro, không phải chỉ thêm một JAR vào WAR.

Nếu tổ chức muốn dùng Log4j cho logging nội bộ, tham khảo phần “Using Log4j” của Tomcat Logging How-To và hướng dẫn chính thức của Log4j cho phiên bản mục tiêu; tránh copy hướng dẫn legacy chưa được bảo trì.

### 14.3. Tại sao một WAR có hai logback.xml khác không ảnh hưởng WAR bên cạnh?

Theo classloader isolation, mỗi web application có thể mang backend logging riêng. Nhưng các thư viện chung trong Tomcat lib/common classloader có thể khiến logger được dùng chung hoặc khởi tạo sớm.

Cần kiểm thử:

1. Deploy hai WAR có logging config khác nhau.
2. Gửi log từ mỗi WAR.
3. Kiểm tra sink và level độc lập.
4. Redeploy một WAR.
5. Xác nhận không còn thread/handler/classloader cũ.
6. Kiểm tra WAR còn lại không đổi behavior.

### 14.4. Namespace Jakarta Servlet

Tomcat 11 dùng `jakarta.servlet.ServletContext`. Ví dụ cũ Tomcat 9 có `javax.servlet.ServletContext`; thay đổi namespace **không làm đổi** API chuẩn của `java.util.logging`, vốn thuộc Java SE.

## 15. Gỡ lỗi không thấy log, log sai file hoặc log trùng

### 15.1. Sơ đồ tìm nguyên nhân

```mermaid
flowchart TD
    A[Không thấy log mong đợi] --> B{API nào phát log?}
    B -->|JUL / Tomcat| C[Kiểm tra ClassLoaderLogManager và logging.properties]
    B -->|SLF4J / Logback| D[Kiểm tra backend + config của WAR]
    B -->|ServletContext.log| E[Kiểm tra ContainerBase logger]
    B -->|Access log| F[Kiểm tra AccessLogValve]
    B -->|System.out / err| G[Kiểm tra stdout/stderr, catalina.out, supervisor]
    C --> H{Logger và Handler level cho phép?}
    H -->|Không| I[Điều chỉnh phạm vi phù hợp]
    H -->|Có| J{Handler ghi được đích?}
    J -->|Không| K[Kiểm tra path, ACL, disk, queue]
    J -->|Có| L[Kiểm tra routing / collector / retention]
```

### 15.2. Các triệu chứng phổ biến

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| `FINE` không xuất hiện | Logger hoặc handler còn `INFO` | Xem cả hai threshold |
| Không có `catalina.*.log` | Sai config path, handler không init, không có quyền ghi | JVM options, BASE, handler directory |
| Có `catalina.out` nhưng không có JULI file | Console được redirect, FileHandler chưa hoạt động | `logging.properties` và startup logs |
| Log trùng trong file và container stdout | Root gắn cả ConsoleHandler và AsyncFileHandler | `handlers`/`.handlers`, collector |
| Chỉ thấy IP proxy trong access log | AccessLogValve chưa dùng RemoteIpValve request attributes | Cấu hình các Valve, không phải logger JULI |
| `ServletContext.log()` nằm trong `localhost.*.log` | ContainerBase Context logger được route theo Host | Category và handler mapping |
| Một WAR không ghi dù WAR khác ghi | Per-webapp config, framework, classloader | `WEB-INF/classes/logging.properties` / backend |
| Log ứng dụng vẫn đi console | Framework riêng không dùng JULI config | Logback/Log4j/SLF4J sink |
| File log stop tăng sau một thời gian | Disk full, handler bị lỗi, log rotate/collector | Disk, permissions, rotation, restart event |
| Log mất trong burst | AsyncFileHandler queue overflow | Async policy, log rate, disk write |
| Tomcat service viết file ở vị trí lạ | `CATALINA_BASE`/current working directory khác dự kiến | Process effective paths |
| Dòng log sau redeploy bị lặp | Handler/classloader/bridge leak hoặc duplicate routing | JVM thread/handler lifecycle |
| Log không có dấu tiếng Việt | Encoding system default sai | `encoding=UTF-8` và collector |
| JULI không hoạt động trong IDE/custom launcher | Thiếu `java.util.logging.manager` startup option | Cách khởi động Java |
| Log không đổi sau khi sửa config | Chưa nạp lại cấu hình, sai file/instance | Controlled restart/redeploy và xác minh |

### 15.3. Lỗi do sai tên handler prefix

Sai:

```properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler
2catalina.org.apache.juli.AsyncFileHandler.level = ALL
```

Ở đây tên khai báo là `1catalina` nhưng thuộc tính level lại gắn cho `2catalina`. JULI có thể không áp chính sách level mà operator dự tính. Khi điều tra, copy chính xác **toàn bộ** tên handler từ `handlers` tới mọi thuộc tính.

### 15.4. Sai path do nhầm BASE/HOME

Nếu có hai instance:

```text
/opt/tomcat                  CATALINA_HOME
/srv/tomcat-a                CATALINA_BASE của instance A
/srv/tomcat-b                CATALINA_BASE của instance B
```

Sửa `/srv/tomcat-a/conf/logging.properties` không thể kỳ vọng thay đổi instance B. Mỗi process có JVM options, BASE, service account và filesystem riêng.

### 15.5. Kiểm tra disk và quyền

Trong staging hoặc trên production với quyền vận hành:

```bash
# Kiểm tra disk trống và inode.
df -h /var/log
df -i /var/log

# Xem thuộc tính thư mục do tổ chức chỉ định.
ls -ld /var/log/tomcat-orders

# Xem một số file gần nhất, không in toàn bộ nội dung nhạy cảm.
ls -lt /var/log/tomcat-orders | head
```

Không chia sẻ log có secret qua kênh không được phép. Khi cần grep lỗi, ưu tiên câu truy vấn hạn chế và masking các field nhạy cảm.

## 16. Thử nghiệm: từ JUL log trong Servlet đến file JULI

### 16.1. Mục tiêu lab

Tạo một WAR minh họa để:

- Phát `INFO` và `FINE` bằng JUL.
- Phát một thông điệp bằng `ServletContext.log()`.
- Quan sát các destination khác nhau.
- Cấu hình handler/level cho từng nguồn.
- Thử đọc log khi redeploy ứng dụng.
- So sánh với access log HTTP.

Chỉ thực hiện trong môi trường lab/staging. Không tạo endpoint log dữ liệu người dùng vào production.

### 16.2. Servlet ví dụ

```java
package com.example.logging;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.logging.Logger;

@WebServlet("/_lab/logging")
public final class LoggingServlet extends HttpServlet {
    private static final Logger LOG =
            Logger.getLogger(LoggingServlet.class.getName());

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        LOG.info("lab-info-marker");
        LOG.fine("lab-fine-marker");
        getServletContext().log("lab-servlet-context-marker");

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("logging emitted");
    }
}
```

Dòng marker không chứa dữ liệu người dùng. Endpoint phải nằm trong WAR dành cho lab và được giới hạn truy cập; gỡ nó khỏi release production.

### 16.3. Mẫu `WEB-INF/classes/logging.properties`

```properties
handlers = org.apache.juli.AsyncFileHandler
.handlers = org.apache.juli.AsyncFileHandler

org.apache.juli.AsyncFileHandler.level = ALL
org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
org.apache.juli.AsyncFileHandler.prefix = ${classloader.webappName}.
org.apache.juli.AsyncFileHandler.encoding = UTF-8
org.apache.juli.AsyncFileHandler.maxDays = 7

com.example.logging.level = FINE
```

Trong lab, kết quả mong đợi:

- `lab-info-marker` nằm ở file được app JULI handler tạo.
- `lab-fine-marker` cũng nằm đó vì logger và handler cho phép `FINE`.
- `lab-servlet-context-marker` có thể đi theo category ContainerBase ở cấu hình global/Host, **không tự vào app JULI handler**.

Nếu thiếu dòng `com.example.logging.level=FINE`, `LOG.fine()` có thể bị chặn bởi effective level.

### 16.4. Gửi request và quan sát

```bash
curl --fail-with-body \
  "http://localhost:8080/logging-lab/_lab/logging"
```

Sau request, kiểm tra:

1. File JULI do app tạo trong `$CATALINA_BASE/logs`.
2. File `localhost.*.log` hoặc handler ContainerBase của Context.
3. Access log HTTP chứa dòng request GET nếu AccessLogValve bật.
4. Console/catalina.out xem có duplicate hay không.

Đừng đoán tên file cố định khi `classloader.webappName` hoặc context path có thể thay đổi.

### 16.5. Thử lọc level

Đổi trong lab:

```properties
com.example.logging.level = INFO
```

Sau khi cấu hình được nạp lại phù hợp, `lab-fine-marker` không nên xuất hiện trong bản ghi mới, nhưng `lab-info-marker` vẫn có thể xuất hiện. Nếu chỉ sửa file trên disk mà không reload, đừng kết luận rằng JULI filter sai.

### 16.6. Thử lỗi handler có kiểm soát

Trong staging riêng, trỏ handler đến một directory mà service account không được ghi (không sửa quyền production), rồi restart app/instance theo quy trình. Quan sát:

- Cảnh báo khi handler không tạo được file.
- Log có fallback console hay không.
- Ứng dụng vẫn xử lý request ra sao.
- Hệ thống monitoring có phát hiện mất đích log không.
- Kế hoạch khôi phục cấu hình.

Không thử làm đầy disk trên môi trường dùng chung hoặc production.

## 17. Bảo mật, quyền riêng tư và tính toàn vẹn của log

### 17.1. Một dòng log là dữ liệu

Log có thể chứa:

- IP/client identifiers và session metadata.
- Email, username, URL query.
- Access token, API key, cookie nếu ứng dụng log sai.
- SQL parameters, database connection string.
- Dữ liệu nghiệp vụ từ exception.
- HTTP request/response body.
- Stack trace chứa đường dẫn nội bộ.

Vì vậy, logging phải có **data classification, retention, quyền truy cập và redaction**. Không dùng `logger.log(Level.SEVERE, "..." + request.getHeader("Authorization"))` chỉ để dễ debug.

### 17.2. Logging an toàn trong Java

Ví dụ nên log kết quả nghiệp vụ mà không ghi PII:

```java
import java.util.logging.Level;
import java.util.logging.Logger;

private static final Logger LOG = Logger.getLogger("com.example.orders");

public void process(String operationId) {
    try {
        executeOperation(operationId);
    } catch (Exception ex) {
        // operationId phải được tạo/kiểm soát, không chứa secret.
        LOG.log(Level.SEVERE, "Order operation failed, operationId="
                + safeOpaqueId(operationId), ex);
        throw ex;
    }
}
```

Đây là **minh họa logic**, chưa phải một lớp Java hoàn chỉnh. `safeOpaqueId()` và `executeOperation()` là các hàm ứng dụng phải cung cấp. Trong production nên có cơ chế correlation ID và masking tại boundary. Throwable message bản thân cũng có thể chứa secret do thư viện phát ra; không dump exception vào nơi mà người dùng không đủ quyền có thể đọc.

### 17.3. Chặn log injection

Nếu log trực tiếp một chuỗi do client gửi có CR/LF hoặc ký tự điều khiển, attacker có thể tạo nhiều dòng log giả. Nên:

- Dùng formatter/structured serializer escape control characters.
- Giới hạn độ dài field.
- Không ghép raw header vào log message.
- Đánh dấu field có nguồn untrusted.
- Không xây metric label từ raw user input.
- Không lưu raw request body ở production mặc định.

### 17.4. Phân quyền và lưu trữ

| Vị trí | Rủi ro | Kiểm soát |
|---|---|---|
| `$CATALINA_BASE/logs` | WAR/process cùng user có thể đọc/ghi | ACL, service account, tách trust boundary |
| `catalina.out` | Tăng mãi, có stdout chứa secret | Rotation/supervisor và redaction |
| Container stdout | Collector thu cả stderr của nhiều app | RBAC và retention central |
| Log platform | Query rộng có thể lộ PII | Role-based access, audit và encryption |
| Ticket/attachment | Copy log nhạy cảm ra kênh ngoài | Mask trước khi chia sẻ |

### 17.5. Log nội bộ không thay thế audit trail

Một JULI record có thể bị mất khi AsyncFileHandler queue đầy hoặc process chết; người có quyền ghi file có thể chỉnh sửa file nếu ACL yếu.

Với yêu cầu audit chống sửa đổi cần có giải pháp bền vững, append-only/tamper-evident và chính sách kiểm toán riêng. Không tuyên bố `AsyncFileHandler` đáp ứng mọi quy định lưu trữ chỉ vì nó ghi file.

## 18. Quan sát JULI trong vận hành nhiều node

### 18.1. Metadata để kết nối log

Trong hệ thống nhiều Tomcat instances, log nên có ngữ cảnh:

```text
timestamp=2026-11-28T12:00:00Z
level=SEVERE
service=orders
node=tomcat-b
environment=staging
release=2026.11.28-1
logger=org.apache.catalina.startup.HostConfig
event=deployment-failed
requestId=<opaque-id-if-applicable>
```

Đây là **schema gợi ý**, không phải format JULI mặc định. JULI text formatter mặc định không tự thêm mọi field trên; cần instrumentation hoặc pipeline bổ sung nếu muốn structured fields.

### 18.2. Những chỉ số cần theo dõi

- Số `SEVERE`/`WARNING` của Catalina theo node và release.
- Tần suất logging error, không tạo được file, disk full.
- Disk free, inode, log file growth, bytes/day.
- Độ trễ ingest từ nguồn tới log platform.
- Dropped/filtered records ở collector và queue khi có telemetry.
- Số log trùng do nhiều sink.
- Số dòng chứa credential/PII bị phát hiện bởi DLP scans.
- Số incident không thể tra cứu log trong retention.
- Thời gian từ startup đến ứng dụng ready.
- Access log 4xx/5xx và request rate, được tách khỏi JULI error event.

**Tên metric và khả năng export** phụ thuộc monitoring stack; không giả định Tomcat tự tạo sẵn Prometheus metric cho mọi trạng thái queue JULI.

### 18.3. Log không nên là health check duy nhất

Một JVM có thể vẫn phục vụ request nhưng logging bị mất vì disk I/O lỗi. Ngược lại, không có `SEVERE` không nghĩa là hệ thống khỏe.

Kết hợp:

- Readiness/liveness.
- HTTP response codes và latency.
- JVM memory/GC/CPU.
- Disk và filesystem.
- Broker/database connectivity.
- Access logs + application logs + tracing.
- Synthetic transaction kiểm tra business function.

## 19. Quy trình xử lý sự cố production

### 19.1. Tình huống: không tìm thấy lỗi triển khai WAR

Triệu chứng: `/orders` trả 404 sau khi deploy; file `orders.log` không có lỗi.

Thực hiện:

1. Xác định instance đang nhận request.
2. Xem Catalina/Host startup logs, không chỉ app logger.
3. Tìm category deployment như `org.apache.catalina.startup.HostConfig` hoặc lỗi Context.
4. Kiểm tra `localhost.*.log` và root JULI destination.
5. Kiểm tra lỗi trước khi WAR classloader/logging backend khởi tạo.
6. Xác định nguyên nhân (ClassNotFound, JNDI, Servlet mapping, config).
7. Sửa nguyên nhân, deploy lại và kiểm tra readback log sau khởi động.

Lỗi xảy ra **trước khi ứng dụng sẵn sàng** có thể không bao giờ xuất hiện trong file app logger.

### 19.2. Tình huống: bật FINE mà không thấy chi tiết

1. Xem logger name chính xác phát ra record.
2. Xác định effective logger level.
3. Xác định handler gắn trực tiếp và qua parent.
4. Kiểm tra handler level/filter.
5. Kiểm tra file/console và retention.
6. Kiểm tra có dùng JUL hay framework ứng dụng khác.
7. Thử ở staging bằng một event marker không nhạy cảm.

Không bật debug toàn bộ JVM để bù việc chưa xác định đúng logger.

### 19.3. Tình huống: disk full do log

1. Xác định file nào đang tăng: `catalina.out`, JULI daily log, access log hay app log.
2. Xem tốc độ tăng và nguồn message; không xóa log điều tra khi chưa biết retention.
3. Kiểm tra duplicate console + file.
4. Xem handler `maxDays`, `rotatable` và external log rotation.
5. Thêm alert/limit và log collection.
6. Nếu bug phát message vô hạn, sửa nguồn phát.
7. Khi xử lý file đang mở, cân nhắc file descriptor/rotation semantics để giải phóng disk đúng cách.

### 19.4. Tình huống: thông tin nhạy cảm lộ trong log

1. Giới hạn truy cập vào log bị ảnh hưởng.
2. Xác định token/password/PII nào đã bị ghi.
3. Thu hồi/rotate credential nếu cần.
4. Điều tra ai đã đọc hoặc export log.
5. Sửa logging statement/formatter/filter/collector.
6. Redact hoặc xử lý dữ liệu đã lưu theo chính sách.
7. Thêm regression test ngăn lặp lại.

Không chỉ đặt logger level lên `SEVERE` để che dữ liệu nhạy cảm; các record SEVERE vẫn có thể chứa secret.

### 19.5. Tình huống: log mất khi traffic đột biến

1. So sánh log rate với request rate và business events.
2. Kiểm tra I/O saturation và process stop/crash.
3. Xác định handler là Async hay sync.
4. Kiểm tra `AsyncMaxRecordCount` và `AsyncOverflowDropType`.
5. Đánh giá queue policy có bỏ record hay block thread.
6. Giảm log volume không cần thiết hoặc tăng throughput sink có kiểm chứng.
7. Kiểm tra collector, log driver, quota và retention.
8. Với audit critical, dùng durable event store thay cho async logging thuần túy.

## 20. Những hiểu lầm phổ biến

| Hiểu lầm | Thực tế |
|---|---|
| JULI là framework bắt buộc cho mọi WAR | WAR có thể dùng SLF4J/Logback/Log4j riêng |
| `logging.properties` của WAR sửa được Catalina logger | ServletContext logging theo ContainerBase và Tomcat internal logger do container quản lý |
| `catalina.out` là file JULI tự rotate | Nó thường là redirect stdout/stderr của process |
| Có `catalina.YYYY-MM-DD.log` thì `catalina.out` không thể trùng | ConsoleHandler + FileHandler có thể ghi cùng LogRecord ở hai nơi |
| Bật logger FINE đủ để thấy FINE | Handler phải cho phép và log phải đến đúng đích |
| `handlers` và `.handlers` là một | Một dòng khai báo handler, một dòng gắn handler tới root logger |
| Prefix `1catalina.` là tên Java class | Đó là extension JULI để có nhiều handler cùng class |
| Mọi log trong `localhost_access_log` đều do JULI | AccessLogValve có logic ghi riêng |
| Mọi level trong JUL là DEBUG/TRACE | JUL dùng `FINE/FINER/FINEST` |
| AsyncFileHandler không bao giờ mất log | Queue đầy có drop policy; crash/disk failure vẫn gây mất |
| Queue 10.000 record tính trên từng handler | Tài liệu nói giới hạn queue toàn cục |
| `maxDays=90` áp dụng cho mọi log, kể cả stdout | Handler config và console/AccessLog có retention khác nhau |
| Nếu đổi `logging.properties` là có hiệu lực tức thì | Không nên giả định tự hot reload; kiểm tra cách nạp và dùng restart/redeploy có kiểm soát |
| `swallowOutput=true` bắt được mọi `System.out` | Chỉ hỗ trợ một số call trong request processing, không bảo đảm cho thread/framework khác |
| Xóa file log đang mở luôn trả lại disk ngay | Trên Unix descriptor còn mở có thể giữ dung lượng |
| Logger name đủ để xác định WAR | Classloader/scope và handler routing mới quyết định |
| Log không có lỗi nghĩa là app khỏe | Có thể mất log hoặc error nằm ở nguồn khác |
| Log được ghi bằng async file nghĩa là audit compliance | Audit critical cần durability/integrity riêng |

## 21. Checklist cấu hình JULI cho production

### Kiến trúc và nguồn log

- [ ] Biết Tomcat dùng `ClassLoaderLogManager` hay launcher khác.
- [ ] Biết `CATALINA_HOME`, `CATALINA_BASE` của từng instance.
- [ ] Phân biệt internal JULI, ServletContext, application framework, access log và console.
- [ ] Có sơ đồ log sink, collector, alert và retention.
- [ ] Không gộp message source khác nhau vào cùng một quy tắc cấp quyền mơ hồ.

### Cấu hình

- [ ] `java.util.logging.manager` được cấp trước khi JVM init LogManager.
- [ ] `java.util.logging.config.file` trỏ file đọc được.
- [ ] `handlers`, `.handlers` và logger `.handlers` nhất quán.
- [ ] Prefix số của JULI đúng và được dùng đồng nhất.
- [ ] Logger level và Handler level khớp nhu cầu.
- [ ] `useParentHandlers` không làm mất hoặc nhân đôi log.
- [ ] `directory` dùng path rõ ràng, service account ghi được.
- [ ] `encoding=UTF-8` và formatter đã được kiểm chứng.
- [ ] `maxDays`, `rotatable` là retention/rotation được phê duyệt.
- [ ] Không giữ handler cho ứng dụng Manager/Host Manager đã gỡ nếu không cần.
- [ ] Nếu WAR dùng JULI per-app, có `WEB-INF/classes/logging.properties` hợp lệ.
- [ ] Không đưa framework bridge vào common classpath tùy tiện.

### Vận hành

- [ ] Có quyết định rõ file handler hay console làm log sink chính.
- [ ] `catalina.out` có giải pháp rotation/retention hoặc không được sử dụng.
- [ ] Queue policy của AsyncFileHandler phù hợp SLO, đã thử lúc overload.
- [ ] Không log password, token, cookie hoặc payload nhạy cảm.
- [ ] Có alert disk free, log ingest lag và logging write errors.
- [ ] Có quyền filesystem, log platform RBAC và thời hạn giữ dữ liệu.
- [ ] Log từ các node/release có metadata đủ để điều tra.
- [ ] Có quy trình temporary debug và rollback cấu hình.
- [ ] AccessLogValve được cấu hình riêng với pattern/retention/trust chain.
- [ ] Audit critical có durable sink ngoài JULI asynchronous log.

### Kiểm chứng

- [ ] Một marker JUL INFO xuất hiện đúng sink.
- [ ] Một marker FINE xuất hiện khi cả logger và handler cho phép.
- [ ] `ServletContext.log()` xuất hiện theo ContainerBase category.
- [ ] Access log request HTTP được ghi độc lập.
- [ ] Khi redeploy WAR, không có handler/thread leak hoặc log trùng mới.
- [ ] Khi disk/handler lỗi ở staging, có cảnh báo rõ.
- [ ] Khi traffic spike, biết chính sách queue drop/block thực tế.
- [ ] Khi chạy qua systemd/container/Windows service, đã tìm đúng stdout/stderr.
- [ ] Cấu hình sau rollout được đọc lại và đối chiếu trên từng Tomcat node.

## 22. Những điểm cần nhớ

- **JULI** là hệ thống logging mặc định cho nội bộ Apache Tomcat, xây trên `java.util.logging` và bổ sung tính năng cho Servlet container.
- Thành phần trung tâm `ClassLoaderLogManager` cho phép cấu hình theo classloader, gồm cấu hình global và `WEB-INF/classes/logging.properties` của WAR.
- Startup script Tomcat thường thiết lập `java.util.logging.manager` và `java.util.logging.config.file`; custom launcher có thể không có.
- Logger level **và** Handler level cùng quyết định LogRecord có được ghi hay không.
- `handlers` khai báo handler; `.handlers` gắn handler với root. JULI hỗ trợ prefix số để nhiều handler cùng class có cấu hình khác nhau.
- `FileHandler` ghi file theo ngày và thuộc tính retention; `AsyncFileHandler` dùng queue bất đồng bộ với overflow policy có thể bỏ log.
- Default queue `AsyncMaxRecordCount` là **10.000 toàn cục**; `AsyncOverflowDropType=1` có thể bỏ record khi đầy.
- `ServletContext.log()` đi qua category của ContainerBase, không mặc nhiên theo app JULI logger riêng.
- `AccessLogValve` ghi access log bằng cơ chế riêng, không phụ thuộc các mức INFO/FINE của JULI.
- `catalina.out` thường là stdout/stderr redirect, không tự rotate bằng JULI FileHandler; log có thể bị trùng qua ConsoleHandler.
- WAR có thể dùng Logback/Log4j riêng; cần phân biệt API/backend/bridge với JULI để tránh xung đột.
- Logging production cần retention, ACL, redaction, correlation, collector và quy trình xử lý khi log không đến nơi.
- Không xem async text log là nguồn audit bền vững cho dữ liệu nghiệp vụ bắt buộc.

## Tài liệu tham chiếu chính thức

Nội dung đối chiếu với **Apache Tomcat 11.0.29** (09/11/2026) và tài liệu JDK/Jakarta Servlet, truy cập **28/11/2026**. Các log filename, timeout, policy và script có thể khác theo bản vá, cách chạy và cấu hình thực tế; cần xác minh từng instance.

- [Apache Tomcat 11 — Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Configuration Reference: System Properties / Logging](https://tomcat.apache.org/tomcat-11.0-doc/config/systemprops.html)
- [Apache Tomcat 11 — FileHandler Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/FileHandler.html)
- [Apache Tomcat 11 — AsyncFileHandler Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/AsyncFileHandler.html)
- [Apache Tomcat 11 — ClassLoaderLogManager Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/juli/ClassLoaderLogManager.html)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 — Valve Component / AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Context Configuration: swallowOutput](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [JDK 21 — java.util.logging package](https://docs.oracle.com/en/java/javase/21/docs/api/java.logging/java/util/logging/package-summary.html)
- [Jakarta Servlet 6.1 — ServletContext](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletContext.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
