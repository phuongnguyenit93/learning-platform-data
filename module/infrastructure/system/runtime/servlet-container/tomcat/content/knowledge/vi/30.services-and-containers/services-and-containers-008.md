# Ghi log ra console và thu gom tập trung

Khi Apache Tomcat chạy như một service trên Linux hoặc trong Docker/Kubernetes, một câu hỏi tưởng đơn giản lại ảnh hưởng trực tiếp đến khả năng vận hành: **log sẽ đi đâu khi JVM lỗi, khi Pod bị thay, khi WAR redeploy hoặc khi hệ thống có hàng chục Tomcat instances?** Nếu chỉ đọc file trên một server, on-call dễ bỏ lỡ lỗi ở node đã chết. Nếu chỉ chạy `docker logs`, có thể bỏ lỡ access log vì Tomcat `AccessLogValve` mặc định ghi file. Nếu vừa ghi file vừa xuất console mà collector thu cả hai đường, dashboard sẽ nhân đôi lỗi và lưu lượng.

Chương **Dịch vụ và container** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT** tập trung vào cách vận hành Tomcat dưới systemd, Docker, Kubernetes và môi trường production. Bài này giải thích đúng các nguồn log của Tomcat (JULI, console `stdout/stderr`, access logs, application framework), đường đi từ tiến trình đến bộ thu gom tập trung, cấu hình mẫu có giới hạn, structured logs, correlation ID, bảo mật dữ liệu, rotation/retention, giám sát pipeline và thực hành xử lý sự cố.

**Nguyên tắc cốt lõi:** để vận hành container, ứng dụng thường nên ghi các log cần thu gom ra `stdout`/`stderr` để container runtime quản lý; sau đó một collector ngoài ứng dụng chuyển log sang backend lưu trữ, truy vấn và cảnh báo. Nhưng điều đó **không tự biến mọi loại log của Tomcat thành console logs**. Phải thiết kế riêng cho access logs, GC logs và những thư viện vẫn ghi file, tránh mất, trùng hoặc rò rỉ dữ liệu.

Các ví dụ hướng tới Tomcat 11, Java 17+ và Linux containers; ý tưởng áp dụng cho các phiên bản khác sau khi kiểm tra tài liệu và mô hình launcher của phiên bản đang dùng. Mọi IP, service name, đường dẫn và endpoint log backend trong ví dụ là giả định, không phải cấu hình production dùng ngay.

## 1. Phân loại log trước khi quyết định đích thu gom

Tomcat thường tạo nhiều dòng dữ liệu quan sát khác nhau:

| Dòng log | Nguồn thông thường | Nội dung chính | Có tự xuất console? |
|---|---|---|---|
| **Tomcat internal/JULI** | Catalina, Coyote, Jasper, container components | Startup, deploy, classloader, TLS, lỗi servlet container | Có thể qua `ConsoleHandler`; cũng có thể qua `AsyncFileHandler` |
| **Application logs** | SLF4J/Logback, Log4j2, java.util.logging | Business events, exceptions, dependencies | Tùy appenders của WAR/JAR |
| **Console output** | `System.out`/`System.err`, uncaught exceptions, JVM stderr | Thông báo trực tiếp, fatal errors, thread dump phát ra stream | Có nếu launcher/runtime giữ stream và capture |
| **HTTP access logs** | `AccessLogValve`/`JsonAccessLogValve`, reverse proxy | Method, path, status, bytes, request duration/client | **Thường ghi file riêng**, không đi qua JULI |
| **JVM GC logs** | JVM Unified Logging `-Xlog` | GC pause, heap before/after, cause | Tùy `-Xlog` chọn stdout, stderr hoặc file |
| **Reverse proxy/LB logs** | NGINX, HAProxy, cloud LB | Routing, upstream status/latency, TLS | Theo dịch vụ proxy, không phải log Tomcat |
| **Audit/security logs** | Ứng dụng, identity provider, gateway | Login, quyền, quyết định truy cập, thay đổi nhạy cảm | Phải có chính sách bảo vệ và chống sửa riêng |
| **Metrics/traces** | JMX, Micrometer, OpenTelemetry/JFR | Time series và span dữ liệu | **Không phải log**; không thay thế log sự kiện |

Ví dụ: một HTTP 500 do Servlet có thể tạo **ba sự kiện khác loại**: access log ghi request 500, application log ghi exception, Tomcat JULI ghi lifecycle/container error. Chúng không nhất thiết là “trùng log”; mỗi cái trả lời câu hỏi khác nhau. Ngược lại, **cùng một JULI event** được xuất đồng thời ra `ConsoleHandler` và `AsyncFileHandler` rồi được collector nhận từ cả console lẫn file sẽ là duplicate event thật.

### Quyết định theo mục đích

- Muốn biết **request nào thất bại, mức độ lan rộng, latency** → access log/proxy log và HTTP metrics.
- Muốn biết **stack trace/lỗi nghiệp vụ** → application logs và Tomcat internal logs.
- Muốn biết **JVM có memory pressure** → GC logs, JFR và metrics.
- Muốn biết **ai thay đổi cấu hình/quyền truy cập** → audit events có tính toàn vẹn.
- Muốn tìm **một request qua nhiều service** → correlation/trace IDs trong logs + distributed tracing.

Đừng cố nhét toàn bộ số liệu vào một format log duy nhất nếu sự kiện có ownership và chính sách bảo mật khác nhau.

## 2. Kiến trúc logging tập trung cho Tomcat

~~~mermaid
flowchart TD
    R["HTTP request"] --> T["Tomcat Connector / Servlet / WAR"]
    T --> J["JULI + Java logging"]
    T --> A["AccessLogValve / JSON AccessLogValve"]
    T --> P["Application logger: Logback / Log4j2"]
    J --> C["ConsoleHandler → stderr"]
    P --> C2["Console appender → stdout/stderr"]
    A --> F["Access log file nếu Valve ghi file"]
    C --> CR["Container runtime / journald"]
    C2 --> CR
    CR --> K["Kubelet CRI logs / docker logging driver"]
    K --> AG["DaemonSet/host agent"]
    F --> FA["File collector hoặc thay strategy access log"]
    FA --> AG
    AG --> Q["Enrich + parse + redact + buffer + retry"]
    Q --> B["Backend tập trung: Loki / OpenSearch / Splunk / Cloud Logs"]
    B --> D["Search + retention + dashboards + alerts"]
    T -.-> O["Metrics + traces với pipeline riêng"]
~~~

**Đường đi thực tế tùy môi trường**: trên VM, `systemd-journald` có thể lưu stream; trong Docker, logging driver nhận `stdout/stderr`; trên Kubernetes, container runtime ghi CRI logs và kubelet hỗ trợ `kubectl logs`. Một agent trên node hoặc một collector dịch vụ thường chuyển dữ liệu sang nơi lưu dài hạn.

### Tại sao cần backend ngoài node?

Container có thể bị restart, Pod có thể bị evict, node có thể mất disk. Kubernetes cho phép đọc logs hiện có qua `kubectl logs` nhưng **không cung cấp backend lưu log dài hạn tập trung**. Nếu chỉ dựa vào log trên node, không thể chắc chắn tìm lại sự kiện của container đã bị xóa hoặc node đã hỏng.

### Thu gom cần độc lập với sức khỏe ứng dụng

Một request đang xử lý không nên block vô thời hạn chỉ vì log backend chậm. Pipeline nên:

1. Nhận log từ nguồn đã xác định (console hoặc file).
2. Gắn metadata service/environment/instance/pod/namespace/release.
3. Parse/normalize theo version schema.
4. Bảo vệ dữ liệu nhạy cảm.
5. Buffer và retry khi đường truyền tới backend ngắt.
6. Có metrics về backlog/dropped records/parse errors.
7. Ghi xuống kho có retention, kiểm soát truy cập và khả năng tìm kiếm.

Lưu ý: buffer có giới hạn và một pipeline ghi `stdout` không tự bảo đảm **zero log loss**. Khi container/node chết hoặc disk đầy trước khi agent gửi xong, có thể mất sự kiện theo giới hạn retention/transport.

## 3. STDOUT, STDERR và `catalina.out` không giống nhau

Ở Linux/Unix, một tiến trình thường có hai luồng output:

- **File descriptor 1 — `stdout`:** thông tin thông thường.
- **File descriptor 2 — `stderr`:** thông tin lỗi hoặc các logger mặc định xuất tới đó.

`java.util.logging.ConsoleHandler` theo implementation JDK thường ghi tới **`System.err`**, không phải `System.out`. Đây là điều quan trọng khi filter theo stream hoặc dựng alert “mọi thứ ở stderr đều là lỗi”: JULI INFO events có thể nằm ở stderr dù severity chỉ là `INFO`.

### Khi dùng `startup.sh`/`catalina.sh start`

Trong kiểu launcher Unix truyền thống, Tomcat startup scripts có thể chuyển `stdout/stderr` của JVM sang file `$CATALINA_OUT`, thông thường `$CATALINA_BASE/logs/catalina.out`. Đây là **đầu ra console được redirect**, khác với các file JULI chuyên dụng như `catalina.YYYY-MM-DD.log` hay access logs.

~~~text
Tomcat launched by startup.sh
  └── JVM stdout/stderr ──redirect──> logs/catalina.out
      JULI AsyncFileHandler ─────────> logs/catalina.YYYY-MM-DD.log
      AccessLogValve ────────────────> logs/localhost_access_log.YYYY-MM-DD.txt
~~~

Nếu collector thu `catalina.out` và `catalina.*.log` trong khi JULI có cả `ConsoleHandler` và file handler, có thể nhận trùng thông điệp. `catalina.out` cũng thường tăng liên tục theo redirect nên cần rotation có kiểm soát nếu dùng trên VM.

### Khi dùng `catalina.sh run`

~~~bash
# Chạy foreground trong môi trường lab.
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Với `run`, launcher chạy Tomcat ở foreground, thường không tự chuyển toàn bộ JVM console sang `catalina.out` như lệnh `start`. Output `stdout/stderr` đi tới terminal, journald hoặc container runtime **nếu** stdout/stderr được kết nối với nguồn đó. Nó không tự chuyển file logs của JULI/AccessLogValve/GC vào console.

**Đừng dùng `startup.sh` trong container rồi mặc định `docker logs` sẽ thấy hết log.** Nếu launcher tách JVM thành background process và redirect vào `catalina.out`, container runtime có thể chỉ thấy vài dòng bootstrap hoặc dừng ngay khi PID 1 thoát.

### Windows Service có thể khác

Tomcat chạy như Windows Service thông qua Commons Daemon/Procrun có cơ chế cấu hình stdout/stderr và service log riêng. Không suy tên `catalina.out` hoặc behavior `catalina.sh run` từ Linux rồi áp cho Windows. Cần cấu hình `--StdOutput`, `--StdError`, Event Log hoặc log collector theo launcher/Windows service version.

## 4. JULI và các handlers trong Tomcat

Tomcat dùng JULI, một triển khai logging dựa trên `java.util.logging` có hỗ trợ per-webapp classloader. Cấu hình global thường ở:

~~~text
$CATALINA_BASE/conf/logging.properties
~~~

Tomcat có thể dùng `java.util.logging.config.file` để chọn file; launcher chuẩn thiết lập liên quan tới `org.apache.juli.ClassLoaderLogManager`. File trong `WEB-INF/classes/logging.properties` của một WAR có thể có logging scope riêng nhưng không sửa được mọi category của container từ bên trong WAR.

| Handler | Nơi ghi | Đặc điểm |
|---|---|---|
| `java.util.logging.ConsoleHandler` | `System.err` | Phù hợp foreground/container capture |
| `org.apache.juli.FileHandler` | File, rotate theo chính sách Tomcat | Phù hợp VM/file collector |
| `org.apache.juli.AsyncFileHandler` | File qua queue bất đồng bộ | Có giới hạn buffer/queue và lỗi I/O cần giám sát |
| Application Logback/Log4j2 ConsoleAppender | `System.out/err` theo appender | Không đồng nhất JULI nếu chưa cấu hình bridge |
| `AccessLogValve` | File do Valve quản lý | Không đi qua handlers của JULI |

### Cấu hình JULI thiên về console cho container

Một cấu hình **minh họa** trong file đúng phạm vi `conf/logging.properties`:

~~~properties
# Container-style JULI: chỉ xuất logs thuộc phạm vi JULI ra console.
handlers = java.util.logging.ConsoleHandler
.handlers = java.util.logging.ConsoleHandler

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = java.util.logging.SimpleFormatter

.level = INFO
org.apache.catalina.level = INFO
org.apache.coyote.level = INFO
org.apache.jasper.level = INFO
~~~

Điều này chủ động **thay** tập root handlers đang được cấu hình, không chỉ thêm vào những handlers file cũ. Khi chạy trên staging, xác minh startup/deploy/Servlet logging vẫn được thu; các category có handler riêng, `useParentHandlers` hoặc webapp logging.properties có thể cần điều chỉnh.

**Đừng chép đè toàn bộ `logging.properties` production chỉ từ fragment.** Giữ các logger, formatters, level overrides và webapp-specific requirements mà hệ thống đang dùng. Nếu muốn vừa file vừa console để phục vụ hai mục đích, ghi rõ collector nào thu source nào để không nhập trùng.

### Tăng debug phải chỉnh cả logger lẫn handler

~~~properties
# CHỈ bật tạm thời ở staging hoặc incident có kiểm soát.
org.apache.catalina.session.level = FINE
java.util.logging.ConsoleHandler.level = FINE
~~~

Nếu logger có mức `FINE` nhưng handler chỉ cho phép `INFO`, các events debug có thể không ra console. Ngược lại, bật root logger mức `ALL` cho cả Tomcat có thể tạo lượng log rất lớn, làm đầy disk hoặc tăng CPU/IO. Đặt scope hẹp và có thời hạn tắt.

### AsyncFileHandler không phải “không bao giờ mất log”

Asynchronous handler giảm blocking trên request path bằng cách dùng queue/buffer, nhưng queue có dung lượng và chính sách xử lý khi quá tải. JVM crash, process kill, disk/permission error hoặc full queue có thể ảnh hưởng bản ghi cuối. Với audit events cần tính toàn vẹn mạnh, không dùng log bất đồng bộ mặc định như nguồn sự thật duy nhất.

## 5. Application logs của WAR và Tomcat internal logs là hai hệ độc lập

Một Spring Boot WAR có thể dùng SLF4J/Logback; một WAR khác dùng Log4j2; Tomcat bản thân dùng JULI. Các logging frameworks có thể ghi cùng console nhưng không cùng configuration hoặc classloader:

~~~text
Tomcat global JULI
  -> conf/logging.properties
  -> ConsoleHandler / AsyncFileHandler

WAR /shop:
  SLF4J + Logback
  -> logback-spring.xml hoặc application properties
  -> ConsoleAppender (stdout)

WAR /legacy:
  java.util.logging hoặc Log4j2
  -> cấu hình riêng theo app / classloader
~~~

### Tránh bridge vòng lặp và nhân đôi

Nếu sử dụng `jul-to-slf4j`, `slf4j-jdk14` hoặc một bridge logging khác, cần hiểu chiều chuyển và phiên bản. Đăng ký các bridge ngược chiều có thể tạo vòng lặp, nhân đôi sự kiện hoặc lỗi classloader. Đặc biệt, **không cài bridge toàn cục để ép Tomcat JULI đi qua logger của một WAR** rồi giả định mọi webapp redeploy vẫn an toàn.

Tomcat internal categories có thể dùng `ServletContext.log(...)`; lời gọi của Servlet API không nhất thiết đi qua logger của ứng dụng theo cách bạn mong muốn. Kiểm tra luồng thực trên staging bằng một sự kiện riêng biệt cho mỗi loại, thay vì đoán từ library name.

### `swallowOutput` không phải giải pháp chính

Tomcat có `Context.swallowOutput` để chuyển một số `System.out/err` calls khi xử lý request thành log qua container. Nó chỉ có phạm vi hạn chế: không bảo đảm bắt được stdout từ mọi background thread hay logging framework đã giữ stream reference. Dùng structured logging và explicit appenders tốt hơn là dựa vào `swallowOutput=true` để “thu hết console”.

## 6. Spring Boot embedded Tomcat: application logs ra console

Ứng dụng Spring Boot executable JAR thông thường có logging auto-configuration và console appender phù hợp container. Nếu cần cấu hình Logback, có thể dùng mẫu *plain text có cấu trúc ở cấp key/value*:

~~~xml
<!-- logback-spring.xml: ví dụ, không phải JSON encoder. -->
<configuration>
    <appender name="STDOUT" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.out</target>
        <encoder>
            <pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX,UTC} level=%level service=shop trace_id=%X{traceId:-} span_id=%X{spanId:-} logger=%logger{36} msg=%msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="STDOUT" />
    </root>
</configuration>
~~~

Trường `traceId`/`spanId` chỉ có giá trị nếu ứng dụng đã cấu hình tracing/MDC phù hợp (ví dụ Micrometer Tracing); nếu không sẽ rỗng. Mẫu này **không phải JSON chuẩn**, vì `%msg` có thể chứa khoảng trắng, xuống dòng hoặc dấu `=`. Muốn logs có cấu trúc JSON, hãy dùng JSON encoder/layout phù hợp với framework và schema, kiểm thử escaping và dependency.

### Đừng làm mất lỗi do appender level quá cao

Root level `INFO` cho phép `WARN`/`ERROR`. Nếu đổi root level thành `ERROR` để giảm volume, các business audit/operational INFO có thể biến mất. Chọn levels theo event taxonomy và retention, không đơn giản “production thì chỉ giữ ERROR”.

### Spring Boot WAR trên standalone Tomcat

`logback-spring.xml` của WAR điều khiển app logger, nhưng **không tự thay** `$CATALINA_BASE/conf/logging.properties` của Tomcat host. Nếu Tomcat host vẫn chạy `startup.sh`, app logs ra System.out có thể bị redirect vào `catalina.out` thay vì console của container. Đó là lý do phải kiểm tra cả **launcher** và **logging appenders** trước khi nói ứng dụng đã “ghi log ra stdout”.

## 7. AccessLogValve là đường log riêng, thường vẫn ghi file

Tomcat `AccessLogValve` ghi thông tin HTTP request qua một cơ chế riêng, không dùng JULI handlers. Tài liệu Tomcat 11 mô tả tên file được ghép từ `directory`, `prefix`, timestamp và `suffix`; nếu `rotatable=false` thì bỏ timestamp khỏi file name.

~~~xml
<!-- server.xml: fragment tại Host/Engine/Context phù hợp. -->
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       rotatable="true"
       pattern="%a %t &quot;%m %U %H&quot; %s %b %D" />
~~~

Các token trong pattern là thông tin theo quy tắc Tomcat AccessLogValve:

- `%a`: remote IP Tomcat nhìn thấy (có thể đã qua RemoteIpValve).
- `%t`: timestamp.
- `%m`: HTTP method.
- `%U`: request URI path; giảm nguy cơ ghi query string chứa token.
- `%H`: request protocol.
- `%s`: response status.
- `%b`: số bytes response theo semantics của valve.
- `%D`: thời gian xử lý request, **đơn vị microseconds (µs) ở Tomcat 10+/11**. **Tomcat 9 từng dùng milliseconds (ms)** cho `%D`; không áp chung một parser/unit cho hai nhánh.

Trong Tomcat 11, nếu muốn thể hiện milliseconds ngay ở pattern, có thể dùng `%{ms}T`; tài liệu cũng có `%T` cho seconds và `%{us}T` cho microseconds. Khi collector cần đổi từ `%D` sang milliseconds, chia số đo cho **1.000**, không xem raw value là ms. Với JSON Valve, keys của extended pattern tokens có thể khác regular text; xác nhận output trước khi viết parser.

### Access log JSON

Tomcat 11 có `org.apache.catalina.valves.JsonAccessLogValve` để viết các access log events dạng JSON theo RFC 8259:

~~~xml
<Valve className="org.apache.catalina.valves.JsonAccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".json"
       rotatable="true"
       pattern="%a %t %m %U %s %b %D" />
~~~

**Lưu ý:** JSON Valve **vẫn dùng cơ chế file handling của AccessLogValve**. Việc chọn `JsonAccessLogValve` làm thay đổi **định dạng** chứ không tự đổi destination thành `stdout`. JSON keys theo pattern tokens của valve, không phải schema tùy ý giống Logback encoder.

### Hai phương án thu gom access logs

1. **Giữ file và thêm collector:** Tomcat ghi access logs vào directory/volume được xác định; agent tail files có position tracking, rotation handling, permissions và metadata. Đây là lựa chọn tương thích với Valve truyền thống, nhưng phải quản lý rotation và storage.
2. **Chuyển access logging tới một thành phần xuất console:** dùng reverse proxy access logs được quản lý riêng hoặc một implementation/integration đã kiểm thử có thể gửi trực tiếp ra `stdout`. Nếu chọn cách trỏ file path của Valve tới pseudo-file như `/dev/stdout` trên Linux, phải kiểm thử với đúng Tomcat/OS/permissions/rotation behavior; không mặc định portable trên Windows/container và không được để process tự rotate pseudo-file.

**Không** vừa nhận Tomcat access log từ file, vừa từ console mirror, rồi tính chúng như hai request độc lập. Nếu proxy cũng có access log, phân biệt event ở edge và backend bằng `source`/`layer` và correlate bằng request ID thay vì đếm cộng.

## 8. Chạy Tomcat dưới systemd và thu logs bằng journald

Trên Linux VM/bare metal, systemd có thể quản lý JVM process, restart policy và stream `stdout/stderr` qua journal. Mẫu unit file minh họa:

~~~ini
# /etc/systemd/system/tomcat-shop.service
# Cần điều chỉnh user, paths, file permissions, environment cho máy thật.
[Unit]
Description=Tomcat servlet container for shop
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
WorkingDirectory=/srv/tomcat/instance-shop
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat/instance-shop
ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure
RestartSec=5s
TimeoutStopSec=90
StandardOutput=journal
StandardError=journal
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
~~~

Chạy ở foreground giúp systemd có lifecycle và stream gần với JVM thay vì một script background tự tạo `catalina.out`. Mẫu **không phải unit production hoàn chỉnh**: cần xử lý `JAVA_HOME`/`JRE_HOME`, file ownership, JVM options, secrets, PID/ExecStop behavior, write permissions cho `logs`/`work`/`temp`, systemd sandbox và shutdown grace period phù hợp. `Type=simple` cũng không tự xác nhận Context đã ready; health/readiness riêng vẫn cần.

### Các lệnh quan sát

~~~bash
# Chỉ đọc nhật ký của service được cấp phép.
sudo journalctl -u tomcat-shop.service --since "20 minutes ago"

sudo journalctl -u tomcat-shop.service -f

sudo journalctl -u tomcat-shop.service --since today -p warning
~~~

`journalctl -p warning` lọc theo **priority journald nhận được**, không chắc trùng level `WARN/ERROR` bên trong một dòng log application/JULI. ConsoleHandler có thể đưa INFO vào stderr, nhưng journal priority của stream có thể không phản ánh semantic level gốc. Muốn lọc chính xác, parse level từ structured record.

### Journald không tự là hệ thống log tập trung

`journalctl` đọc dữ liệu trên VM. Để tìm logs sau khi VM mất hoặc so sánh nhiều Tomcat hosts, cần journal forwarder/agent, `systemd-journal-upload` hoặc collector tương đương đến backend an toàn. Phải thiết kế disk usage, journald rate limits, retention, permissions và trạng thái forwarding.

### Nếu vẫn dùng `catalina.out`

Một hệ thống legacy có thể tiếp tục chạy Tomcat bằng `startup.sh`. Khi đó cần cấu hình file collector cho `catalina.out`, rotation đúng với file descriptor đang mở và kiểm tra không thu trùng các JULI files. **Đừng chỉ chuyển `StandardOutput=journal` rồi nghĩ toàn bộ console sẽ xuất lên journal** nếu JVM thực tế đã bị launcher redirect vào `catalina.out`.

## 9. Docker: container runtime chỉ thấy stdout/stderr của container

Trong Docker, `docker logs` lấy dữ liệu từ logging driver đã cấu hình. Muốn quan sát Tomcat qua container logs, hãy chạy một process chính foreground và cho console handlers xuất lên streams mà runtime giữ.

### Dockerfile minh họa

~~~dockerfile
# Image tag mang tính minh họa; production nên pin digest đã được duyệt.
FROM tomcat:11.0-jre21-temurin

# WAR do CI build/test, không đóng gói password/config secrets trong image.
COPY shop.war /usr/local/tomcat/webapps/shop.war

EXPOSE 8080

# Giữ Tomcat ở foreground, không dùng startup.sh.
CMD ["catalina.sh", "run"]
~~~

Container image tags có thể thay, nên trên production xác minh đúng phiên bản Tomcat/JDK, pin immutable digest, scan dependencies, chạy với least privilege, filesystem permissions và không đặt keys trong image. Mẫu trên không tự cấu hình JULI console-only, HTTPS, health checks hoặc access logs.

### Chạy Docker và đọc log

~~~bash
# Lab chỉ bind 8080 trên localhost; cần build image trước.
docker run --rm --name tomcat-shop-lab \
  -p 127.0.0.1:8080:8080 \
  --log-driver local \
  tomcat-shop:lab

# Từ một terminal khác:
docker logs --timestamps --tail 100 -f tomcat-shop-lab

# Xem logging driver thật của container.
docker inspect --format '{{.HostConfig.LogConfig.Type}}' tomcat-shop-lab
~~~

Không đặt `--log-driver none` rồi kỳ vọng `docker logs` có dữ liệu. Ngược lại, chỉ vì `docker logs` hiển thị startup messages **không chứng minh** file access logs và JULI file logs đã được thu.

### Logging drivers và disk rotation

Docker hỗ trợ `local`, `json-file`, `journald`, `fluentd`, `syslog` và một số drivers khác; behavior của `docker logs` phụ thuộc driver và cấu hình. Docker `json-file` mặc định có thể tăng disk usage nếu không cấu hình rotation. `local` có chính sách lưu/rotate phù hợp hơn cho nhiều trường hợp khi dùng Docker trực tiếp.

Ví dụ nếu chọn `json-file`, giới hạn file tại lúc tạo container:

~~~bash
docker run --rm --name tomcat-shop-rotating \
  -p 127.0.0.1:8081:8080 \
  --log-driver json-file \
  --log-opt max-size=20m \
  --log-opt max-file=5 \
  tomcat-shop:lab
~~~

`max-size` và `max-file` chỉ kiểm soát retention log **của Docker driver**, không thay một centralized backend. Cách xoay vòng, đọc dữ liệu cũ hoặc buffering phụ thuộc driver; đừng tự ý `rm`/truncate Docker runtime log files đang được quản lý rồi coi là giải pháp disk full.

### PID 1 và signal handling

`CMD ["catalina.sh", "run"]` giữ Tomcat ở foreground; với các scripts/JVM flags cụ thể, cần xác minh signal SIGTERM/stop được truyền đúng để shutdown graceful. Nếu dùng script wrapper:

~~~sh
#!/bin/sh
set -eu

# Nếu phải chạy wrapper, exec thay shell bằng Tomcat launcher.
exec /usr/local/tomcat/bin/catalina.sh run
~~~

Nếu wrapper dùng `catalina.sh start; tail -f logs/catalina.out` làm PID 1, Docker có thể chỉ quản lý `tail` còn JVM tách khỏi lifecycle, gây log/signal/exit status không đúng. Dùng foreground `run` và container runtime logging thay vì tail hack khi có thể.

## 10. Kubernetes: đường đi của container log và các giới hạn của `kubectl logs`

Kubernetes khuyến khích ứng dụng ghi logs ra `stdout`/`stderr`. Container runtime lưu các streams theo CRI log format; kubelet cho phép đọc các files đó qua Kubernetes API.

~~~mermaid
flowchart LR
    J["JVM Tomcat stdout/stderr"] --> R["Container runtime"]
    R --> F["Node CRI logs: /var/log/pods/..."]
    F --> K["kubelet / Kubernetes API"]
    K --> U["kubectl logs"]
    F --> D["DaemonSet collector"]
    D --> C["Central log storage"]
~~~

### Lệnh kiểm tra an toàn

~~~bash
# Lấy 100 dòng mới nhất từ container tomcat trong pod staging.
kubectl logs -n shop-staging shop-7c9b4d6fb9-abcde \
  -c tomcat --timestamps --tail=100

# Theo dõi từ thời điểm hiện tại.
kubectl logs -n shop-staging shop-7c9b4d6fb9-abcde \
  -c tomcat -f --since=10m

# Sau khi container đã restart, lấy log của instance trước nếu còn.
kubectl logs -n shop-staging shop-7c9b4d6fb9-abcde \
  -c tomcat --previous --tail=200
~~~

Pod name là ví dụ. `--previous` chỉ hoạt động nếu kubelet còn giữ dữ liệu container trước đó; **không có nghĩa** truy vấn được lịch sử của mọi Pod đã bị xóa trong nhiều ngày.

### Log rotation tại node

Kubelet có các tham số cấu hình như `containerLogMaxSize` và `containerLogMaxFiles` (tài liệu Kubernetes nêu mặc định thường là 10Mi và 5, tùy bản/cấu hình). Kubelet điều phối rotation các container log files do runtime ghi. `kubectl logs` thường chỉ đọc **file log hiện hành mới nhất**, không trả toàn bộ lịch sử sau nhiều vòng rotation.

Điều này tạo hai hệ quả:

1. Khi on-call dùng `kubectl logs --tail=500` và không thấy lỗi cũ, lỗi đó có thể đã rotate.
2. Central collector cần đọc và đẩy logs **trước khi** files bị xóa theo retention trên node. Agent bị chậm, mất quyền đọc hoặc backend down lâu có thể khiến dữ liệu không được lưu ở trung tâm.

### CRI log format và multiline

Một CRI log record có metadata timestamp, stream stdout/stderr và dấu chỉ dòng đầy đủ hay một phần (ví dụ `F`/`P` tùy runtime). Stack traces Java thường có nhiều dòng:

~~~text
2026-11-28T09:03:20Z ERROR Request failed
java.lang.IllegalStateException: cart unavailable
    at com.example.shop.CartService.load(CartService.java:84)
    at com.example.shop.CartController.get(CartController.java:35)
~~~

Collector phải **ghép/nhận diện multiline** đúng để các stacktrace không biến thành hàng trăm sự kiện rời rạc hoặc chỉ giữ dòng đầu. Nếu dùng JSON **mỗi event một dòng** và escape newline trong trường exception, việc parse an toàn hơn; vẫn cần cấu hình collector xử lý CRI partial records và log source pha trộn định dạng.

## 11. Kubernetes DaemonSet, sidecar và application push

Ba kiến trúc thu gom phổ biến:

| Kiến trúc | Đọc từ đâu | Ưu điểm | Hạn chế |
|---|---|---|---|
| **Node-level DaemonSet** | `/var/log/pods`/CRI logs trên từng node | Một agent cho nhiều Pods, tự gắn K8s metadata | Cần quyền đọc host logs, quản lý node taints/permissions |
| **Sidecar log collector** | Shared volume/access file trong một Pod | Hữu ích cho ứng dụng bắt buộc ghi file | Thêm CPU/RAM mỗi Pod, lifecycle/rotation phức tạp |
| **App trực tiếp gửi logs qua network** | Appender HTTP/gRPC/OTLP/Fluentd | Có thể gửi structured events trực tiếp | Network/backend có thể ảnh hưởng app, cần queues/retries/bounds |

**Mặc định thường nên ưu tiên ghi stdout/stderr + node collector** khi workload là container stateless. Nhưng nếu Tomcat access logs vẫn viết file và cần thu tại mức container, có thể dùng sidecar/volume riêng hoặc cấu hình access logging ở LB; đừng hy vọng node collector đọc được một file nằm trong filesystem riêng của container nếu không được mount/copy ra đường dẫn nó có quyền truy cập.

### Collector phải có position tracking

Nếu tail một file luân phiên theo ngày, collector cần nhớ inode/file identity, offsets và rotation behavior. Nếu chỉ lưu byte offset theo filename mà không theo identity, có thể:

- Đọc lặp sau restart agent.
- Bỏ sót phần cuối của file khi rename/rotate.
- Đọc từ đầu một file lớn khi metadata/state bị xóa.
- Mất log khi pod/volume biến mất trước khi flush.

Position database/state nên có durability phù hợp và quyền truy cập tối thiểu. Với high-throughput pods, quan sát buffer backlog, memory/disk buffer limits và số event bị bỏ.

## 12. Collector mẫu bằng OpenTelemetry Collector (contrib)

Đây là một **cấu hình minh họa receiver/processor/exporter**, không phải manifest Kubernetes hoàn chỉnh. `filelog` là receiver từ **OpenTelemetry Collector Contrib**; binary Collector lõi không nhất thiết có receiver này. Cần mount host CRI log path, cấp quyền service account/hostPath một cách có kiểm soát, thiết lập TLS/auth và xác nhận parser có trong phiên bản thực.

~~~yaml
receivers:
  filelog:
    include:
      - /var/log/pods/*/*/*.log
    start_at: end
    include_file_path: true
    operators:
      - type: container

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 256
    spike_limit_mib: 64
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlphttp:
    endpoint: https://logs.example.test:4318

service:
  pipelines:
    logs:
      receivers: [filelog]
      processors: [memory_limiter, batch]
      exporters: [otlphttp]
~~~

`logs.example.test` là backend giả định. Cấu hình này không bao gồm mọi thành phần production như `k8sattributes` enrichment, queue persistence, retry/connection settings, OTLP auth, custom CA, namespace access, resource limits, node scheduling và log redaction. `start_at: end` tránh đọc lại lịch sử khi **chưa có saved offset**, nhưng có thể làm mất logs đã ghi trước khi agent khởi tạo; chọn `beginning/end` theo yêu cầu backfill và retention.

### Fluent Bit/Vector là những lựa chọn tương đương về vai trò

Fluent Bit, Vector hoặc managed cloud logging agents cũng có thể đọc CRI logs, parse JSON, gắn Kubernetes metadata rồi xuất tới Loki/OpenSearch/CloudWatch/Splunk/OTLP gateway tùy tích hợp. **Cấu hình cụ thể của plugin/parser/retry/TLS phải theo phiên bản và sink**; không coi tên các công cụ là thay thế 1:1 cho mọi format.

### Chống double collection

Nếu ứng dụng đã gửi OTLP logs trực tiếp và DaemonSet cũng tail chính log JSON đó từ stdout, backend sẽ có hai records cho một event. Chọn một source of truth hoặc gắn `pipeline/source` và deduplicate theo event ID đã kiểm chứng; tốt nhất không tạo hai đường thu cho cùng một event trừ khi có lý do kiểm toán rõ ràng.

## 13. Chuẩn hóa schema log để truy vấn được theo service

Trong môi trường nhiều Tomcat, một dòng như `ERROR Something failed` thiếu thông tin để biết instance/version/request nào bị ảnh hưởng. Một **structured log event** tối thiểu nên có:

~~~json
{
  "timestamp": "2026-11-28T09:10:24.381Z",
  "severity": "ERROR",
  "service": "shop",
  "environment": "production",
  "instance": "shop-7c9b4d6fb9-abcde",
  "release": "2026.11.28-r2",
  "logger": "com.example.shop.CartService",
  "event": "cart_load_failed",
  "trace_id": "0123456789abcdef0123456789abcdef",
  "span_id": "0123456789abcdef",
  "request_id": "req-01HABCDEF",
  "http_route": "/shop/cart/{id}",
  "http_method": "GET",
  "http_status": 500,
  "duration_ms": 178,
  "error_type": "java.lang.IllegalStateException",
  "message": "Cart data temporarily unavailable"
}
~~~

Đây là **schema minh họa do đội ngũ định nghĩa**, không phải JSON mà Tomcat JULI tự phát hành. Với Java exceptions, thêm field `stacktrace` đã escaped/giới hạn nếu thực sự cần, hoặc giữ stacktrace ở field riêng do log encoder chuẩn cung cấp.

### Phân biệt timestamp của ứng dụng và thời điểm collector nhận

Một record có thể có:

- `timestamp`: khi sự kiện phát sinh trong JVM.
- `observed_timestamp`: khi collector/ingest backend nhìn thấy.
- `ingest_time`: thời điểm backend lưu/index.

Khi logging pipeline lag 15 phút, việc query theo ingest time có thể khiến một lỗi cũ “vừa xảy ra”. Đồng bộ đồng hồ NTP/UTC, lưu timestamp chuẩn RFC 3339/ISO 8601 với timezone và theo dõi độ trễ pipeline.

### Đừng để client quyết định fields đáng tin

Raw `X-Request-ID`, `X-Forwarded-For`, JWT claims và user-controlled URL có thể bị giả mạo hoặc chứa ký tự đặc biệt. Edge và application phải validate/normalize trước khi ghi; các field metadata về instance/release nên do orchestrator/collector đáng tin thêm, không lấy từ HTTP headers tùy ý.

## 14. Structured JSON logging trong Java: encoder và escaping

Trong ứng dụng sử dụng Logback, muốn ra JSON **mỗi event một dòng**, có thể dùng JSON encoder hỗ trợ version tương ứng, ví dụ `logstash-logback-encoder` hoặc JSON layout đã được framework hỗ trợ. Cấu hình minh họa (cần khai báo dependency tương thích):

~~~xml
<configuration>
    <appender name="JSON_STDOUT" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.out</target>
        <encoder class="net.logstash.logback.encoder.LogstashEncoder"/>
    </appender>

    <root level="INFO">
        <appender-ref ref="JSON_STDOUT"/>
    </root>
</configuration>
~~~

**Không tự copy config này nếu chưa thêm JSON encoder dependency phù hợp.** Nếu class không tồn tại, app có thể fail logging initialization. Đồng thời phải xem Spring Boot dependency management và cấu hình framework: các version Logback/SLF4J/encoder khác nhau có API incompatibility.

### Yêu cầu cho JSON records

1. Một logical event nên là một JSON object hợp lệ, thường một dòng.
2. Chuỗi message/exception cần được escape để không phá JSON.
3. Timestamps thống nhất timezone (UTC).
4. Level, logger, service, version, trace/span IDs có schema ổn định.
5. Giới hạn độ dài message/stacktrace; tránh log binary hoặc payload lớn.
6. Tránh log PII, headers nhạy cảm, Authorization, cookies, tokens và raw session attributes.
7. Có chính sách redaction ở **source** và collector; redaction chỉ ở backend có thể quá muộn vì raw logs đã truyền qua mạng.
8. JSON encoder cần benchmark allocation/CPU và overload behavior dưới peak traffic.

Một ứng dụng không cần log toàn bộ request/response bodies để debug production. Chọn event có chủ đích, trace sampling và masking theo chính sách.

## 15. Correlation ID, trace ID và access log giữa proxy–Tomcat–service

Khi request đi qua reverse proxy, Tomcat và downstream HTTP/database, muốn điều tra một lỗi cần nối các log events liên quan.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant LB as Load balancer
    participant T as Tomcat / Spring application
    participant D as Downstream API
    participant C as Central log backend

    B->>LB: GET /shop/cart/123
    LB->>T: X-Request-ID đã validate + trace context
    T->>D: HTTP với trace propagation
    LB-->>C: Access event (request_id)
    T-->>C: Application event (trace_id/span_id/request_id)
    D-->>C: Downstream event (trace_id)
    T-->>LB: Response, X-Request-ID
    LB-->>B: Response
~~~

### Request ID khác trace ID

- **Request ID:** định danh một request tại một trust boundary; có thể được LB sinh.
- **Trace ID:** định danh một distributed trace trải qua nhiều spans/services.
- **Span ID:** định danh một đoạn xử lý bên trong trace.
- **Session ID:** định danh phiên đăng nhập và thường là bearer secret; **không dùng làm request correlation ID**.

Nếu dùng OpenTelemetry/Micrometer Tracing, ưu tiên chuẩn `traceparent` để truyền context, với strict validation và security policy. Không giả định thêm `X-Request-ID` sẽ tự tạo distributed spans.

### Servlet Filter tự sinh request ID cho ứng dụng nhỏ

Ví dụ Spring MVC filter (chỉ minh họa, không cần nếu đã có gateway/tracing chuẩn):

~~~java
import java.io.IOException;
import java.util.UUID;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class RequestIdFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(HttpServletRequest request,
            HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        String requestId = UUID.randomUUID().toString();
        request.setAttribute("requestId", requestId);
        response.setHeader("X-Request-ID", requestId);
        MDC.put("requestId", requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

Filter này tạo ID **mới tại ứng dụng**, nên không tự khớp ID của LB. Khi cần correlation qua proxy, dùng ID do edge đáng tin sinh/kiểm tra rồi truyền vào app. Cần bổ sung xử lý Servlet async dispatch/context propagation vì ThreadLocal MDC không tự đi theo mọi Executor/virtual thread. Và các request bị Tomcat từ chối **trước Filter** sẽ không có ID từ Filter; proxy access logs vẫn cần thiết.

### Tomcat AccessLogValve có thể đọc request attribute

Theo pattern syntax của Tomcat, có thể gắn request attribute đã đặt bởi Filter:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       pattern="%a %t %m %U %s %D %{requestId}r" />
~~~

`%{requestId}r` lấy request attribute từ Servlet request. Với các request không đi qua Filter, giá trị có thể thiếu; structured JSON valve có cách biểu diễn key riêng. **Không** dùng `%{JSESSIONID}c` hoặc log toàn bộ `Cookie` header để tạo correlation.

## 16. Client IP, reverse proxy và độ tin cậy của access log

Tomcat thường chạy sau NGINX, HAProxy, cloud load balancer hoặc Kubernetes Ingress. Vì thế `request.getRemoteAddr()`/`%a` có thể là IP của proxy, không phải IP người dùng thật. Một số tổ chức dùng `RemoteIpValve` để lấy client address từ `X-Forwarded-For`/**Forwarded** headers theo chuỗi proxies được tin cậy.

### Rủi ro nếu đọc header trực tiếp

HTTP client có thể tự gửi:

~~~http
GET /shop/cart HTTP/1.1
Host: app.example.test
X-Forwarded-For: 127.0.0.1
X-Request-ID: pretend-admin
~~~

Nếu app log, rate-limit hoặc kiểm tra authorization bằng header chưa được edge xác minh, attacker có thể giả IP/request ID, gây nhiễu audit và có thể vượt qua chính sách truy cập. **Log sai IP là lỗi điều tra và đôi khi lỗi bảo mật**, không chỉ lỗi thẩm mỹ.

### Cấu hình minh họa Tomcat 11

~~~xml
<!-- Fragment dưới Engine hoặc Host, không phải server.xml hoàn chỉnh. -->
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       internalProxies="10.20.0.10/32"
       requestAttributesEnabled="true" />

<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       requestAttributesEnabled="true"
       pattern="%a %t %m %U %s %{ms}T %{requestId}r" />
~~~

`10.20.0.10` là IP LB giả định, phải thay bằng **các proxy peer IP được cho phép thực sự**; nếu một bản Tomcat/config version không hỗ trợ cú pháp CIDR ở field này theo dự tính, cần kiểm tra tài liệu và matching behavior cụ thể. LB phải xóa/ghi đè forwarded headers từ client, backend Connector không được expose trực tiếp ra mạng không tin cậy.

`%{ms}T` rõ ràng là **request duration tính bằng milliseconds** ở Tomcat 11; tránh phụ thuộc `%D` vì khác đơn vị với Tomcat 9. Kết hợp `requestAttributesEnabled` ở AccessLogValve và RemoteIpValve theo hướng dẫn Tomcat để ghi địa chỉ đã chuẩn hóa, không ghi client IP từ một custom header bất kỳ.

### Trách nhiệm kiểm soát dữ liệu cá nhân

IP address có thể là dữ liệu cá nhân theo bối cảnh pháp lý/quy định. Cần retention, access control, redaction/anonymization nếu phù hợp; không thêm user email, session token hoặc nguyên Authorization header vào access log chỉ để debug.

## 17. Giữ log schema ổn định khi nâng Tomcat và collector

Log schema cũng là một contract giữa producer và collector. Khi nâng Tomcat 9 → 10.1/11, cách hiểu `%D` thay đổi từ milliseconds sang microseconds; khi nâng Logback encoder, JSON keys/cách serialize Throwable có thể đổi; khi chuyển từ Docker sang Kubernetes, có thêm metadata stream và CRI partial records.

Một checklist schema versioning:

1. Ghi phiên bản `log_schema_version` hoặc ít nhất cấu hình parser theo source/version.
2. Giữ thống nhất `timestamp`, timezone, severity, service/instance, request ID, trace ID.
3. Các field latency có đơn vị rõ như `duration_ms` hoặc `duration_us`, không đặt `duration` mơ hồ.
4. Xác minh JSON escaping và nullable fields.
5. Cho collector giữ raw message nếu parser mới gặp field không nhận ra, có giới hạn dung lượng và bảo vệ PII.
6. Thử batch có log cũ/mới đồng thời trong rolling deployment.
7. Không để parser nhận sai field level khiến mọi `ERROR` thành `INFO` hay biến mất khỏi alert.
8. Dùng migration/dual-parse window trước khi loại schema cũ khỏi query.

### Chuẩn hóa mức độ nghiêm trọng

| JULI/JUL | SLF4J/Logback | Ý nghĩa thường dùng |
|---|---|---|
| `SEVERE` | `ERROR` | Lỗi thực thi cần điều tra |
| `WARNING` | `WARN` | Cảnh báo, nguy cơ lỗi hoặc điều kiện không bình thường |
| `INFO` | `INFO` | Sự kiện vận hành theo lifecycle |
| `FINE`, `FINER`, `FINEST` | `DEBUG`/`TRACE` | Diagnostic có volume lớn |

Đây là mapping thực dụng cho collector, không phải chuẩn bắt buộc một-một. **Đừng quyết định severity chỉ theo stdout/stderr**: `ConsoleHandler` mặc định của JULI ghi cả INFO vào stderr.

### Tại sao cần nhận diện source?

Đặt một field như `log_source = "tomcat_juli" | "application" | "tomcat_access" | "proxy_access" | "jvm_gc"`. Nếu proxy ghi `status=502` nhưng Tomcat không thấy request, đó là sự kiện ở edge; nếu Tomcat `AccessLogValve` ghi 500 và application stacktrace, có thể ghép theo request ID. Nếu hai source có cùng timestamp/status, không có nghĩa chúng là duplicate.

## 18. Rotation và retention: có ít nhất ba tầng

Một hệ thống container thường có **ba lớp giới hạn dung lượng**:

| Lớp | Ai quản lý? | Ví dụ | Mục đích |
|---|---|---|---|
| **Ứng dụng/file** | JULI, AccessLogValve, Logback RollingFileAppender | `catalina.YYYY-MM-DD.log`, `access.*.json` | Giữ file cục bộ, rotate theo size/date và policy |
| **Runtime/node** | Docker logging driver, kubelet CRI logs, journald | `max-size/max-file`, `containerLogMaxSize` | Không để node disk bị đầy do stdout/stderr |
| **Central backend** | Loki/OpenSearch/Cloud logging/retention service | 7/30/90 ngày, lifecycle, archive | Truy vấn nhiều node, tuân thủ bảo mật và lưu giữ |

Nếu chỉ cấu hình backend retention 30 ngày nhưng node giữ log vô hạn, node vẫn có thể disk full. Nếu chỉ cấu hình Docker rotation 20 MB và không có central collector, logs cũ bị xóa rất nhanh khi lưu lượng tăng. Nếu file AccessLogValve nằm ngoài path collector đọc, backend sẽ không có access logs dù console logs đầy đủ.

### Nên chọn retention theo loại sự kiện

| Loại | Yêu cầu thường gặp | Điều phải quyết định |
|---|---|---|
| DEBUG/TRACE tạm | Ngắn, nhiều volume | TTL ngắn, sampling, bật có thời hạn |
| Application INFO/ERROR | Chẩn đoán incident | Giữ đủ postmortem/SLO nhu cầu |
| HTTP access logs | Security, vận hành, thống kê | IP/URL privacy, sampling, legal retention |
| Security audit | Khả năng truy vết đáng tin | Integrity, restricted access, append-only/WORM nếu cần |
| JVM GC logs | Phân tích GC/tuning | Rotate theo size, liên kết timeline deploy |
| Heap dump/thread dump | Diagnostic nhạy cảm, volume lớn | Không đưa chung public logs, encrypted storage, xóa có kiểm soát |

Không có thời gian giữ log đúng chung cho mọi doanh nghiệp. Phải căn cứ legal/compliance, khả năng điều tra và chi phí, với quyền xóa/tìm kiếm rõ ràng. Nếu có yêu cầu legal hold, retention và deletion policy cần quy trình đặc biệt.

### Khi logrotate gặp process giữ file descriptor

Trên VM, một chương trình ghi tiếp vào file đã bị rename vẫn có thể giữ descriptor tới inode cũ. `logrotate` dùng `copytruncate` đôi khi tránh cần reopen nhưng có **khoảng nhỏ có thể mất/nhân đôi dữ liệu** trong lúc copy/truncate, nhất là log tốc độ cao. Nếu JULI/AccessLogValve đã có rotation riêng, nên ưu tiên đúng cơ chế đó; collector phải theo inode/rotation để không bỏ dữ liệu.

**Không tự xóa file đang mở chỉ để “giải phóng disk”**; bytes có thể vẫn chiếm disk cho tới khi fd được đóng, collector có thể mất offset và incident evidence. Xác định owner rotation, retention, file permissions và restart/reopen semantics trước.

## 19. Hiệu năng, backpressure và log volume khi traffic tăng

Không phải cứ thêm nhiều logs là quan sát tốt hơn. Ví dụ một ứng dụng nhận **4.000 RPS**, mỗi request tạo một access event trung bình **600 bytes**, chưa tính application/errors/metadata:

\[
4{,}000\ \text{events/s} \times 600\ \text{bytes/event}
=2.4\ \text{MB/s}
\]

Tương đương **khoảng 207 GB/ngày theo hệ thập phân**, chưa tính indexing, replication, compression, duplicate logs, metadata và retention. Nếu mỗi request còn ghi 5 dòng INFO 1 KB, tổng volume có thể tăng gấp nhiều lần.

### Hệ quả vận hành

- **Blocking appender:** app threads có thể chờ I/O hoặc network khi log backend chậm.
- **Async appender:** giảm chờ trực tiếp nhưng queue đầy có thể drop/block tùy policy.
- **Console flood:** CRI/runtime logs đầy disk, kubelet rotation nhanh, collector lag.
- **Backend ingest limit:** 429/5xx, tăng retry queue, memory pressure ở collector.
- **High-cardinality labels:** đặc biệt session/user/request ID, gây index explosion.
- **Debug storm:** log level FINEST/TRACE có thể tăng CPU/GC/allocation.
- **Security leak:** nhiều logs chứa nhiều cơ hội làm lộ PII/token.

### Nguyên tắc chọn mức log

- **ERROR:** lỗi có ngữ cảnh đủ để truy nguyên; tránh ghi cùng exception ở 3 lớp như 3 lỗi độc lập.
- **WARN:** điều kiện bất thường có thể phục hồi; không cảnh báo mỗi retry thông thường thành sự cố.
- **INFO:** lifecycle, deploy, state transition, business/audit events đã chọn.
- **DEBUG/TRACE:** chỉ bật theo logger/package, thời hạn và môi trường cụ thể; có sampling/bounds.
- **Access log:** giữ trạng thái request và duration, có thể sampling với success traffic nếu SLA/legal cho phép; **không sample tùy tiện audit/security-critical events**.

### Sampling phải phân biệt source

Nếu lấy mẫu 1% access logs, không thể dùng số event còn lại để trực tiếp kết luận chính xác số requests 5xx mà không có weights hoặc metrics độc lập. Nên dùng `http.server.requests`/LB request counters để tính RPS/error rate/p95-p99, còn logs để điều tra từng request; khi sampling, có thể ưu tiên giữ 100% errors và tỷ lệ success theo policy.

### Khi backend log down

Một hệ thống cần định nghĩa tradeoff rõ ràng:

1. Buffer trong RAM với giới hạn sẽ nhanh nhưng mất khi node chết.
2. Persistent disk queue có thể bền hơn nhưng cần disk quota và quyền ghi.
3. Retry với exponential backoff/jitter giảm retry storm.
4. Không nên retry vô hạn theo cách chiếm cả heap/request threads.
5. Metrics/alerts cho `queue_depth`, `retry_count`, `dropped_log_records` và `age_of_oldest_record`.
6. Với sự kiện audit quan trọng có yêu cầu durability, dùng transactional audit store/outbox riêng; stdout logs không thể đóng vai authoritative audit record.

## 20. Bảo mật pipeline: log là dữ liệu vận hành nhạy cảm

Những thứ **không nên xuất nguyên văn** ra central logs:

~~~text
Authorization: Bearer <token>
Cookie: JSESSIONID=<secret>
Set-Cookie: remember-me=<secret>
password=<value>
client_secret=<value>
api_key=<value>
raw payment card data
full session attribute graph
database connection string có credentials
signed URL chứa query token
~~~

### Redaction ở producer và collector

- Tại ứng dụng: không gọi `logger.info("headers={}", allHeaders)` một cách tùy tiện.
- Tại proxy/Tomcat access log: không bật `%{Authorization}i`, `%{Cookie}i`, `%{JSESSIONID}c`, `%q` nếu query có token/PII.
- Với exception: xem có dữ liệu người dùng trong message/stack/local variables hoặc SQL bind params không.
- Tại collector: redaction/attribute filtering trước khi xuất sang backend không tin cậy; kiểm tra mọi nhánh retry/dead-letter.
- Backend: role-based access, audit queries, encryption at rest, TLS/mTLS in transit và retention đúng quy định.
- Trong ticket/chat: không paste nguyên log chứa session tokens hoặc hồ sơ người dùng; dùng ID đã ẩn danh, excerpts đã lọc.

**Redaction tại backend có thể quá muộn.** Raw event đã đi qua node, collector, buffer và network trước khi bị mask. Giảm dữ liệu ngay từ nơi phát sinh là cách đáng tin hơn.

### Tránh log injection

Request URI/headers do client kiểm soát có thể chứa newlines/control characters hoặc chuỗi giả timestamp/level. Dùng structured JSON encoder đúng chuẩn, escaped fields, giới hạn độ dài và không cho client tự đặt các trường log metadata đáng tin. Nếu collector parse regex đơn giản, attacker có thể tạo log “ERROR: ADMIN LOGIN” giả trong message của một request và đánh lừa alert hoặc người điều tra.

### Dữ liệu định danh cần truy cập tối thiểu

Ngay cả IP address, user ID hay tenant ID cũng có thể nhạy cảm. Nếu cần điều tra theo người dùng, sử dụng pseudonymous IDs, access controls, retention riêng và query auditing. Các bí mật như cookie/JWT không phải “chỉ số correlation” — chúng có thể được dùng để chiếm phiên.

## 21. Thiết kế truy vấn và dashboard cho centralized logs

Một backend tập trung hữu ích khi truy vấn được **qua node, release và request**, không chỉ lưu text:

| Câu hỏi vận hành | Trường/nguồn cần có | Phép kiểm tra |
|---|---|---|
| Sau deploy R2, lỗi 500 tăng ở node nào? | release, instance, status, timestamps | So với app error rate metrics |
| Vì sao LB trả 502 nhưng Tomcat không thấy request? | proxy access log, upstream status, request ID | So peer/network/timeout |
| Một request checkout đi qua services nào? | trace_id, span_id, service | Tra traces và app errors |
| Tomcat restart do OOME? | Catalina JULI, JVM stderr, Kubernetes restart reason | Correlate OOMKilled/JVM flags/GC |
| Có missing access logs của một node? | source=tomcat_access, instance, heartbeat/request count | So với LB counters |
| Collector có parse được JSON mới? | parser_error count, schema version, release | Canary test trước rollout |
| Ai đọc logs chứa PII? | Backend access audit, role | Kiểm tra policy và log export |

### Ví dụ LogQL (nếu backend là Grafana Loki)

Giả sử logs JSON đã được gắn **labels ít cardinality** `service`/`namespace`/`release`:

~~~logql
# Các dòng chứa ERROR cho một service (tên labels phải phù hợp backend).
{namespace="shop-prod", service="shop"} |= "ERROR"
~~~

Với JSON records có trường `severity` chuẩn:

~~~logql
{namespace="shop-prod", service="shop"}
| json
| severity="ERROR"
~~~

Đây là những queries minh họa; nếu Loki labels không có `service` hoặc trường JSON là `level` thì phải sửa query. Không đưa `request_id` hay `trace_id` vào Loki **labels** cho mọi request; giữ chúng ở log body/structured metadata để tìm kiếm khi cần, tránh cardinality bùng nổ.

### Đừng dựa hoàn toàn vào log-based alert

Nếu collector outage, số lỗi ghi ở backend có thể bằng 0 trong khi app đang lỗi ồ ạt. Nên có:

- HTTP 5xx/RPS từ metrics có đường thu độc lập khi khả thi.
- LB backend failures và readiness/probe alerts.
- Collector pipeline health, scrape/up and ingest lag alerts.
- Log-based alert cho pattern đặc thù có runbook và sampling phù hợp.

Đừng biến **“không thấy ERROR log”** thành bằng chứng chắc chắn dịch vụ healthy.

## 22. Kiểm thử pipeline bằng một event có định danh

Một pipeline vừa triển khai cần được kiểm chứng **end to end**, không chỉ thấy agent Pod có trạng thái Running.

1. Dùng endpoint staging tạo một INFO event có `event="log_pipeline_test"` và request ID **không chứa PII**.
2. Xem `docker logs`, `kubectl logs` hoặc journal để xác minh app thật sự phát event ra stream dự kiến.
3. Nếu là Tomcat access log, xác minh event xuất trong **file Valve** hoặc console integration riêng.
4. Xem collector input/parsed outputs, metadata, timestamp và stream; dùng tool monitoring của collector, không in raw secrets.
5. Tìm sự kiện trong central backend với cùng request ID/trace ID.
6. Kiểm tra trường `service`, `instance`, `release`, `severity`, `timestamp` và exception formatting.
7. Xác nhận event xuất **một lần**, trừ khi pipeline có cơ chế at-least-once và đang retry; đo duplicate rate thay vì giả định exactly-once.
8. Restart collector có kiểm soát, xác minh offset/queue behavior và số records bị đọc lại.
9. Tạo các log Unicode/quotes/newline và stacktrace để kiểm tra parser.
10. Bật log-level DEBUG **cho một logger trong thời hạn ngắn** rồi tắt; đo volume và tốc độ thu gom.

### Phân biệt at-most-once và at-least-once

Một shipper có thể cố gắng gửi lại batch khi không nhận ACK, làm một event xuất hiện hai lần nếu backend đã nhận nhưng ACK mất. Nếu chỉ định retry không giới hạn trong khi backend unavailable, queue có thể đầy; nếu drop để bảo vệ JVM, một số logs có thể mất. Vì vậy không hứa **exactly-once log delivery** nếu pipeline không có end-to-end event identity và deduplication contract được kiểm thử.

## 23. Sáu tình huống troubleshooting thường gặp

### A. `docker logs` có startup, nhưng không có HTTP access log

~~~text
docker logs tomcat-shop-lab
  28-Nov ... INFO Starting Servlet engine
  28-Nov ... INFO Server startup in 1754 milliseconds

curl /shop/orders -> HTTP 200

docker logs ... | grep '/shop/orders'
  (không có kết quả)
~~~

**Nguyên nhân có thể:** `JULI ConsoleHandler` chỉ phát container lifecycle events, trong khi `AccessLogValve` vẫn viết `logs/localhost_access_log.*.txt` trong filesystem/container volume. Đây không phải bằng chứng HTTP requests không đi qua Tomcat.

Chẩn đoán:

1. Xác minh LB/proxy access logs có ghi request không.
2. Kiểm tra Context/Host/Engine có `AccessLogValve` không và placement đúng không.
3. Kiểm tra `directory`, `prefix`, `suffix`, `rotatable` và quyền ghi.
4. Kiểm tra ứng dụng log request ở framework hay không; đừng nhầm với access log.
5. Chọn thu file Valve bằng collector hoặc cấu hình access logging strategy khác đã thử, không yêu cầu JULI ConsoleHandler làm điều nó không được thiết kế.

**Hành động cần tránh:** bật DEBUG tất cả Catalina packages để cố tạo access log; DEBUG internal không thay thế một HTTP request record theo Valve.

### B. Một exception hiển thị hai hoặc ba lần ở dashboard

~~~text
09:00:00  error: Servlet.service() threw exception
09:00:00  error: Servlet.service() threw exception
09:00:00  error: java.lang.IllegalStateException: cart missing
~~~

Các khả năng:

- JULI có cả `ConsoleHandler` và `AsyncFileHandler`; collector tail cả hai.
- Application có hai appenders cùng nhận event, hoặc logger additivity dẫn tới duplicate.
- Bridge JULI→SLF4J/Log4j bị cấu hình ngược chiều.
- Collector retry batch đã được backend nhận nhưng ACK mất.
- Một lỗi thật được ghi ở **hai tầng khác nhau** (controller và container) — không phải bản ghi giống hệt.

Kiểm tra:

1. So source path/stream, logger name, log message, stacktrace, event IDs.
2. Xác định event nào là **duplicate cùng source**, event nào là error event có ownership khác.
3. Loại một đường thu thừa hoặc sửa appender additivity; không xóa hết application stacktrace để làm đẹp dashboard.
4. Nếu retry duplicates có thể xảy ra, đo duplicated records và thiết kế idempotent ingest/dedup phù hợp.
5. Kiểm tra HTTP metrics/LB counters để biết request errors thực tế, không đếm số stacktrace như số HTTP 500.

### C. Kubernetes Pod OOMKilled, `kubectl logs --previous` không còn lỗi cũ

Một container đã restart nhiều lần hoặc Pod bị evict có thể không còn đủ local log history. `kubectl logs --previous` chỉ lấy dữ liệu của một container instance trước khi restart **nếu còn tồn tại**, còn kubelet rotation có thể đã xóa phần lịch sử.

Chẩn đoán:

- `kubectl describe pod` để xem termination reason, exit code, events.
- Kubelet/CRI logs và node disk pressure theo quyền được cấp.
- Central backend theo `pod_uid`, `container_id`, release và thời điểm sự cố.
- JVM GC/JFR/heap metrics, container RSS/cgroup OOMKilled.
- Collector health và ingest lag tại thời điểm xảy ra lỗi.

**Không** chỉ tăng `containerLogMaxSize` rất lớn để giữ mọi log trên node; phải có central retention và headroom disk. Khi node bị mất, local files có thể không bao giờ khôi phục.

### D. Collector healthy nhưng dashboard không có log của một WAR

Có thể stdout application ghi ra `catalina.out` do dùng `startup.sh`, collector chỉ đọc CRI files, hoặc WAR dùng RollingFileAppender riêng chưa mount. Kiểm tra:

1. Service thực tế chạy bằng `catalina.sh run`, `startup.sh` hay Windows service?
2. App logger ở WAR được cấu hình `ConsoleAppender` hay file appender?
3. Nếu file, collector đã được cấp volume/path và permission?
4. Kubernetes metadata filter có loại namespace/pod labels không?
5. Parser có drop malformed JSON lines không, hay giữ raw?
6. Exporter TLS/auth/429 retry có đang tăng buffer?
7. Có nhầm filter theo `source="tomcat_access"` trong khi WAR chỉ phát `application` logs không?

Không đánh giá pipeline PASS chỉ vì collector Pod chạy; cần **canary event** truy vết từ nguồn tới backend.

### E. Sau nâng Tomcat, latency access log tăng khoảng 1.000 lần

Nếu collector lấy `%D` từ Tomcat 11 rồi gắn nhãn `duration_ms` như khi đọc Tomcat 9, giá trị bị phóng đại **1.000 lần**. Ví dụ request thực sự 12 ms có thể được ghi là `12000` microseconds; parser nhầm thành 12.000 ms.

Hướng sửa:

1. Xác nhận Tomcat version và AccessLogValve `pattern` từ cấu hình hiệu lực.
2. Với Tomcat 11, `%D` là microseconds; dùng `%{ms}T` nếu muốn milliseconds.
3. Tách parsing rules/schema theo source và version; không trộn mơ hồ một cột duration.
4. So duration với ingress request timing, tracing và `http.server.requests`.
5. Đánh dấu lại dữ liệu dashboard/alert bị ảnh hưởng để không hiểu nhầm lịch sử.

Đây là ví dụ điển hình cho việc **log parsing phải có version contract**, không phải regex chạy mãi bất kể source thay đổi.

### F. Mất log khi backend central bị chậm hoặc 429

Triệu chứng:

~~~text
Collector export retries             tăng
Collector queue backlog              tăng
Oldest event age                     tăng
Node disk usage                      tăng
Backend ingest rate                  giảm hoặc 429
App HTTP latency                     có thể bình thường hoặc xấu đi
~~~

Tìm nguyên nhân: backend quota/rate limit, credentials/TLS, network, parser CPU, memory limiter, drop policy, high-volume DEBUG storm. Có thể giảm verbosity tạm thời ở logger không quan trọng; mở rộng collector/backend capacity; bật buffering bền vững và retry có giới hạn nếu được thiết kế. **Đừng làm app threads chờ log backend vô hạn** chỉ để cố bảo toàn mọi DEBUG line.

Nếu có security audit events bắt buộc không mất, cần durable audit path riêng với transaction/idempotency contract, không coi `stdout` + best-effort collector là chứng cứ lưu đầy đủ tuyệt đối.

## 24. Bài thực hành: ba môi trường và cùng một event

Mục tiêu: tạo **một event hợp lệ** từ ứng dụng, kiểm tra nó xuất hiện ở console/runtime và backend tập trung, rồi thử log rotation/failure. Chỉ dùng staging/local lab.

### Chuẩn bị

- Một Tomcat 11 test hoặc executable JAR Spring Boot dùng embedded Tomcat.
- Một WAR `/shop` có endpoint `/internal/log-test` được bảo vệ/private.
- Một `request_id` test ngẫu nhiên, không chứa thông tin người dùng.
- JULI console handler cấu hình có kiểm soát.
- Một access logging strategy rõ: file Valve được agent tail hoặc proxy access log xuất console.
- Docker hoặc Kubernetes staging namespace; không chạy fault injection trên production.
- Một logging backend lab/collector đã kiểm soát quyền.

### Lab A — Standalone Tomcat dưới systemd

1. Đảm bảo Tomcat chạy foreground bằng unit service test.
2. Tạo một log JULI INFO và một lỗi giả từ ứng dụng có request ID.
3. Xem `journalctl -u tomcat-shop.service` và xác minh stdout/stderr đã được capture.
4. Xem các file dưới `$CATALINA_BASE/logs` của đúng instance (nếu còn bật JULI file handler).
5. Đếm mỗi event ở journal/file để xác định có duplicate thu gom không.
6. Nếu collector nhận journal, tìm event ở backend sau khi metadata được gắn.
7. Restart service và kiểm tra restart logs/exit reason có đầy đủ không.

Không đổi `logging.properties` của Tomcat host production chỉ để thực hành.

### Lab B — Docker foreground

1. Build image WAR lab với `CMD ["catalina.sh","run"]`.
2. Chạy `docker logs -f` và tạo ba request: success, validation 400, server error 500.
3. Ghi JULI/application errors từ console; xác nhận access logs xuất ở source nào.
4. Restart container có kiểm soát; quan sát log driver retention, không chỉ process stdout.
5. Thử log driver `local` và `json-file` có rotation; ghi lại dung lượng disk.
6. Nếu app ghi structured JSON, kiểm tra một event một line, quote/unicode/stacktrace escaped.
7. Ghi log collector event ID và xác minh backend có một bản ghi.

### Lab C — Kubernetes và node collector

1. Deploy hai replicas Tomcat trên namespace staging, có labels `app=shop` và `release=r1`.
2. Kiểm tra `kubectl logs -c tomcat --timestamps` ở từng pod.
3. Bật collector DaemonSet trong staging qua manifest được kiểm duyệt; mount CRI log path với quyền tối thiểu.
4. Tạo synthetic events cùng request ID đi qua hai endpoints khác nhau.
5. Tìm logs ở central backend với `namespace`, `pod`, `container`, `release`, `request_id`.
6. Restart một container, dùng `kubectl logs --previous` khi còn, so với backend central.
7. Tạo log Unicode và stacktrace multiline để kiểm tra parser.
8. Dùng một lỗi collector giả định (ngắt exporter tới backend lab) để quan sát queue/retry/lag.
9. Sau phục hồi, xác định events nào được backfill, events nào đã mất do retention; ghi kết quả trung thực.
10. Xác minh không có token/cookie/password trong log test output.

### Mẫu bảng kết quả

| Kiểm tra | Console/runtime | Central backend | Đánh giá |
|---|---|---|---|
| JULI startup INFO | Có | Có | PASS nếu đúng event và metadata |
| Application ERROR | Có | Có | PASS nếu stacktrace/tracing giữ được |
| Access log 500 | Có ở file/proxy đã chọn | Có | PASS nếu không double count |
| Correlation request_id | Có | Có, trùng id | PASS |
| Unicode/JSON escaping | Không lỗi | Parser đọc được | PASS |
| Restart/`--previous` | Có nếu còn local | Central lưu được theo retention | PASS |
| Collector backend down | Event tạm thời ở queue/runtime | Backfill theo budget | PASS hoặc LOSS được đo rõ |
| Sensitive fields | Đã redacted | Không lộ raw secret | PASS |
| One event duplication | Một per nguồn | Không nhân bản ngoài thiết kế | PASS |

Một kiểm thử thành công không đòi hỏi log xuất ở **mọi nguồn**. Nếu JULI được thiết kế chỉ ra stderr, access Valve chỉ ra file và application chỉ ra stdout, đó là ba nguồn hợp lệ miễn collector nhập đúng và có lifecycle/retention.

## 25. Runbook khi log không xuất hiện trong hệ thống tập trung

Khi on-call nói “không thấy log”, xử lý theo đúng thứ tự nguồn → runtime → collector → backend:

1. **Chỉ rõ event đang tìm:** loại log (application, JULI, access, GC), service, instance/pod, UTC time window, release, request ID.
2. **Xác nhận app thực sự tạo event**: tái hiện trên staging hoặc xem một sự kiện đã được xác minh trong production.
3. **Kiểm tra launcher:** foreground `run` hay background `start`, có redirect `catalina.out` không?
4. **Kiểm tra appender/handler:** ConsoleHandler, JULI AsyncFileHandler, Logback, JsonAccessLogValve có đúng destination?
5. **Kiểm tra local runtime:** `journalctl`/`docker logs`/`kubectl logs` hoặc file Valve đã mount.
6. **Kiểm tra CRI/rotation:** event có nằm ngoài latest file `kubectl logs` đọc được không, node có disk pressure không?
7. **Kiểm tra collector input:** source path, RBAC/hostPath permission, parser, position DB, filtering labels.
8. **Kiểm tra collector pipeline:** received, processed, exported, dropped, retry/queue depth, file offsets.
9. **Kiểm tra backend:** TLS/credentials, 429/5xx, index/tenant labels, query time range, retention/ingest lag.
10. **Kiểm tra trùng sự kiện:** console+file dual path, collector two sources, retry semantics, double application appenders.
11. **Bảo vệ evidence:** nếu có dấu hiệu security incident, giới hạn access, retention/hold trước khi rotation xóa dữ liệu.
12. **Sửa một biến và xác minh lại end-to-end** bằng canary event, không đổi đồng thời launcher, parser, sink và schema.

### Quyết định khi đang incident

Nếu log pipeline lỗi nhưng ứng dụng vẫn phục vụ, không restart toàn bộ Tomcat nodes chỉ để “đưa log trở lại” khi chưa rõ nguyên nhân. Một restart có thể làm mất buffer/session, tạo traffic spike và xóa evidence cục bộ. Có thể tạm thu diagnostic qua kênh quản trị bảo vệ, điều chỉnh log volume theo policy, sửa collector/exporter và kiểm tra backlog trước.

Nếu log backend bị compromise hoặc một stream chứa secrets, xử lý như incident dữ liệu: cô lập đường xuất, audit quyền truy cập, rotate credentials bị lộ, đánh giá phạm vi/rủi ro và tuân thủ notification/retention policy của tổ chức.

## 26. Triển khai thay đổi logging theo từng bước

Khi chuyển Tomcat hiện tại từ ghi file sang console/central logging, cần tránh mất nguồn thông tin lúc cutover:

### Giai đoạn 1 — Inventory

- Liệt kê từng source log và destination hiện có; phân biệt server Tomcat với các WAR.
- Xác định process launcher, JVM flags `-Xlog`, systemd/Docker/Kubernetes log configuration.
- Ghi Tomcat/JDK/version, `CATALINA_BASE`, JULI handlers, AccessLogValves và logback/log4j settings hiệu lực.
- Ghi retention/rotation policies và central collector hiện tại để tránh ingest trùng.
- Ước lượng peak events/s, avg bytes/event, tổng disk/network/backend capacity.

### Giai đoạn 2 — Thiết kế

- Chọn một source-of-truth cho **mỗi loại event**, ví dụ JULI → console, app → stdout, access Valve → file tail.
- Chọn schema JSON/structured text và policy về timestamp, severity, correlation.
- Chọn DaemonSet/sidecar/file collector theo filesystem/runtime boundary.
- Cấu hình buffer, retry và quota để không làm app unavailable khi backend chậm.
- Chọn retention và quyền truy cập cho application, access, audit, GC/dump riêng.

### Giai đoạn 3 — Staging

- Chạy canary tests cho startup, access request, Servlet errors, JSP errors, GC logs, OOM scenario nhẹ.
- Xác minh event có mặt ở backend và không duplicate.
- Test parser với stacktrace, Unicode, JSON quotes, partial CRI records.
- Test collector restart, node restart và log rotation.
- Test redaction/authorization/network TLS và exporter failure.
- Đối chiếu HTTP request count với access logs/metrics theo expected sampling.

### Giai đoạn 4 — Canary production

- Chỉ thay một Tomcat node hoặc Pod khi remaining nodes còn N-1 headroom.
- Theo dõi disk usage, collector backlog, dropped logs, request p99 và JVM GC.
- Nếu chuyển từ file sang console, giữ rollback config và định nghĩa thời điểm tắt file handler/collector cũ.
- Dùng release/hash metadata phân biệt records được phát từ config cũ và mới.
- Chỉ mở rộng rollout sau khi ingestion correctness và resource impact được chứng minh.

### Giai đoạn 5 — Hoàn tất

- Gỡ đường thu cũ đã xác nhận không còn cần để tránh double ingestion.
- Xác nhận log files cũ được retention/xóa theo quy định, không xóa dữ liệu đang nằm trong legal hold.
- Đóng băng schema/parser versions, lưu runbook và dashboard/alerts.
- Thiết lập kiểm thử periodic canary event và bảo trì collector/CA/cert rotation.

## 27. JVM GC logs, thread dumps và dữ liệu diagnostic không nên trộn bừa

Java 17+/HotSpot hỗ trợ Unified JVM Logging qua `-Xlog`. Nếu muốn JVM GC events đi theo container console để quan sát ngắn hạn, có thể cấu hình:

~~~text
-Xlog:gc*,safepoint:stdout:time,uptime,level,tags
~~~

Chẳng hạn cấu hình JVM flags qua mechanism của runtime (ví dụ `CATALINA_OPTS` đối với launcher Tomcat phù hợp hoặc `JAVA_TOOL_OPTIONS` trong container nếu đã kiểm thử). Không đưa nguyên một dòng `-Xlog` vào file `logging.properties` vì đó là **JVM option**, không phải JULI handler.

Khi muốn JVM GC logs lưu vào file riêng có giới hạn:

~~~text
-Xlog:gc*:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Mẫu này yêu cầu đường dẫn được tạo với quyền ghi phù hợp và cơ chế collector tail file nếu cần thu tập trung. Nếu trong container dùng root filesystem chỉ đọc hoặc không mount `/var/log/tomcat`, JVM có thể không ghi được GC log và startup có thể lỗi. **Không** thiết lập đồng thời nhiều `-Xlog` rules chồng nhau mà chưa kiểm tra output/rotation.

### GC logs so với metrics

GC logs cho biết nguyên nhân và chi tiết các GC events; Micrometer/JMX `jvm.gc.*` là số liệu tổng hợp. Một collector chung có thể gửi GC log events về backend với `log_source=jvm_gc`, nhưng không nên đếm số dòng GC log làm số GC pauses nếu một event phát nhiều dòng. Khi phân tích pause p99, dùng events/histograms đúng đơn vị và collector/JDK semantics.

### Thread dumps và heap dumps

- `jcmd <pid> Thread.print` có thể tạo nhiều MB stack traces, nhất là khi rất nhiều threads.
- `jcmd <pid> GC.heap_dump <file>` có thể gây pause/disk impact rất lớn và chứa token, session data và thông tin bí mật.
- Không tự động phát heap dumps vào `stdout` hoặc xuất public qua Actuator chỉ để collector “nhìn thấy”.
- Với diagnostic artifacts lớn, dùng object store/secure artifact workflow có TTL/retention, mã hóa, audit access và giới hạn dung lượng.
- Khi đổi JVM/GC options, xác minh startup trước rollout; lệnh mẫu chỉ áp cho JDK hỗ trợ cú pháp đó.

## 28. Theo dõi sức khỏe chính pipeline logging

Một pipeline log không có monitoring cho chính nó sẽ “im lặng” đúng lúc incident. Các metrics quan trọng:

| Thành phần | Metric/câu hỏi cần có | Rủi ro nếu bỏ qua |
|---|---|---|
| Tomcat/app | Log generation rate, appender queue/dropped count | Có thể đã mất logs ở producer |
| Container runtime | Log disk usage, rotation frequency, write errors | Pod/node disk full |
| Kubelet/journald | Log rotation/retention và rate limits | Sự kiện cũ mất trước khi agent đọc |
| Collector input | Records received, parser errors, position lag | Parser drop Unicode/JSON/multiline |
| Collector queue | Queue depth, disk buffer, oldest event age | Backend outage gây chậm hoặc mất dữ liệu |
| Collector exporter | Export success/error/retry/429 counts | Không đưa được log sang central backend |
| Network/TLS | Authentication errors, certificate expiry, connection failures | Pipeline gián đoạn sau rotate credential |
| Backend storage | Ingest rate/latency, indexing lag, query latency, quota | Truy vấn incident không đủ dữ liệu |
| Data quality | Source missing per node, duplicate records, schema mismatch | Dashboard sai dù storage còn hoạt động |
| Security | Unauthorized queries, unexpected data fields | PII/token leak hoặc nội gián truy cập |

### Alert ví dụ theo mục đích

- **Log pipeline unavailable:** một service vẫn có request metrics tăng nhưng log stream biến mất quá thời gian cho phép.
- **Exporter lag cao:** oldest buffered event age vượt SLO ingestion delay.
- **Disk headroom thấp:** CRI/journald/logfile directories có nguy cơ đầy trước vòng rotation.
- **Parse failure tăng sau deploy:** có thể producer đổi format mà parser chưa cập nhật.
- **DEBUG surge:** events/s tăng nhiều lần sau một thay đổi logger level.
- **Duplicate rate tăng:** cùng source/event ID xuất nhiều lần và làm sai thống kê.

Nên dùng cùng một pipeline metrics độc lập tối thiểu để đánh giá collector; không chỉ tạo “collector ERROR log” rồi gửi lỗi đó qua **chính collector đang hỏng** mà mong nhận cảnh báo. Với OpenTelemetry Collector, có thể scrape collector's own telemetry metrics tại endpoint được bảo vệ.

### Tránh self-ingestion loop

Một DaemonSet collector đọc tất cả CRI logs trên node. Nếu exporter debug của collector lại ghi received logs ra stdout của **chính collector Pod**, nó có thể đọc lại chính output đó, rồi export/ghi ra stdout tiếp, khiến volume nhân lên.

Nếu cần debug exporter ở lab, **loại logs của collector khỏi input** hoặc chọn sink không tự ghi vào nguồn được tail. Trong production nên tách collector's own operational logs/metrics khỏi dữ liệu ứng dụng, và theo dõi loop detection/high-volume safeguards.

## 29. Checklist production: Console logging và thu gom tập trung

- [ ] Đã liệt kê JULI, application logging, console, access logs, GC logs, audit và diagnostics theo source thực tế.
- [ ] Biết Tomcat đang chạy foreground `catalina.sh run`, background `startup.sh` hay Windows Service.
- [ ] Nếu chạy container, JVM process/launcher và signal handling đã được kiểm thử qua SIGTERM/restart.
- [ ] Không mặc định `catalina.out` là cùng một file với `catalina.*.log` hoặc access logs.
- [ ] `conf/logging.properties` đã được review; root ConsoleHandler và AsyncFileHandlers không tạo duplicate ngoài ý muốn.
- [ ] Đã biết `java.util.logging.ConsoleHandler` thường ghi stderr, kể cả INFO.
- [ ] WAR Spring Boot/Logback/Log4j2 có appender được xác định; không cài bridge logging vòng lặp.
- [ ] Không dựa vào `swallowOutput=true` để bắt logs từ mọi thread/framework.
- [ ] Tomcat AccessLogValve/JsonAccessLogValve có source/đích collector rõ ràng.
- [ ] Access log pattern không chứa raw Authorization/Cookie/JSESSIONID, không ghi query string nhạy cảm.
- [ ] Đơn vị latency đã xác định: Tomcat 10+/11 `%D` là microseconds; Tomcat 9 legacy là milliseconds.
- [ ] Nếu dùng reverse proxy, forwarded headers chỉ được tin khi từ proxy được phép; RemoteIpValve/access log được kiểm tra.
- [ ] Có một đường thu chính cho mỗi logical log source, không nhân đôi console và file.
- [ ] Docker logging driver/rotation được cấu hình, không để `json-file` tăng disk vô hạn.
- [ ] `kubectl logs` được dùng để debug ngắn hạn, không làm hệ thống retention lâu dài.
- [ ] Kubelet/CRI log rotation và collector lag được theo dõi, có disk headroom.
- [ ] DaemonSet/sidecar/collector có đúng mounts, permissions, parser và saved offsets.
- [ ] Collector có memory/disk buffer giới hạn, retry/backoff và metrics về dropped records.
- [ ] Backend central có TLS, RBAC, tenant isolation, retention/archival và audit access.
- [ ] Mỗi event có UTC timestamp, severity, service, instance, release và source field phù hợp.
- [ ] JSON log encoder escape đúng Unicode/quotes/newlines và stacktrace.
- [ ] Trace IDs/request IDs được propagate/validate; không dùng session ID làm correlation.
- [ ] Có chính sách xử lý CRI partial records và Java stacktrace multiline.
- [ ] Không dùng user ID/email/session ID làm high-cardinality labels.
- [ ] Logs được redact từ source với credentials, cookies, payment data và PII.
- [ ] Có data-schema/version contract cho producer–parser khi nâng Tomcat/framework/JDK.
- [ ] Appender/collector log generation được benchmark dưới peak traffic và khi backend down.
- [ ] Access request count được đối chiếu với HTTP metrics/LB counters theo sampling policy.
- [ ] GC log destination/rotation được chỉ định; diagnostic dumps dùng workflow bảo mật riêng.
- [ ] Collector own logs không tạo self-ingestion loops.
- [ ] Có dashboard/alert cho queue backlog, oldest event age, ingest 429, parse errors, dropped records và disk.
- [ ] Đã test agent restart, Pod restart, node eviction giả, log rotation và exporter outage trên staging.
- [ ] Có runbook nguồn → runtime → collector → backend, không tự restart toàn bộ Tomcat khi mất logs.
- [ ] Đã xác định retention theo từng lớp, không xóa dữ liệu đang thuộc legal hold.
- [ ] Có canary rollout/rollback cho logging config và log format, không thay tất cả nodes cùng lúc.

## Kết luận

Trong môi trường dịch vụ và container, **ghi log ra console** giúp Docker, systemd và Kubernetes quản lý vòng đời dữ liệu `stdout/stderr` của Tomcat. Nhưng Tomcat có nhiều nguồn log khác nhau: JULI có `ConsoleHandler` và file handlers; application logging phụ thuộc SLF4J/Logback/Log4j2; `AccessLogValve` ghi file riêng; GC logging và diagnostic dumps có policy riêng. Bởi vậy, chuyển `CMD` từ `startup.sh` sang `catalina.sh run` là điều kiện quan trọng để log console đi đúng runtime, **không phải thao tác duy nhất đủ thu toàn bộ log**.

Một pipeline tập trung đáng tin cậy cần **source inventory, schema ổn định, correlation IDs, quyền truy cập và redaction, collector có buffer/offset/retry, rotation/retention ở nhiều tầng** và giám sát cho chính pipeline. Phải phân biệt source-level duplicates với nhiều events hợp lệ của cùng request; phân biệt log timestamp với ingestion timestamp; hiểu đơn vị đo theo Tomcat version; không lấy absence of logs làm bằng chứng hệ thống khỏe. Các phép thử từ startup, access log, Java exception, collector outage tới node restart sẽ cho biết liệu dữ liệu thật sự có thể tìm lại sau một incident hay không.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Logging in Tomcat, JULI, console và access logging](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Configuration Reference: AccessLogValve, JsonAccessLogValve, RemoteIpValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Configuration Reference: System Properties and JULI](https://tomcat.apache.org/tomcat-11.0-doc/config/systemprops.html)
- [Apache Tomcat 11 — Setup and First Steps, CATALINA_BASE và startup scripts](https://tomcat.apache.org/tomcat-11.0-doc/setup.html)
- [Apache Tomcat 11 — Tomcat Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 9 — AccessLogValve format: legacy `%D` in milliseconds](https://tomcat.apache.org/tomcat-9.0-doc/config/valve.html)
- [Docker Docs — View container logs](https://docs.docker.com/engine/logging/)
- [Docker Docs — Configure logging drivers and rotation](https://docs.docker.com/engine/logging/configure/)
- [Kubernetes — Logging Architecture, CRI logs, rotation, cluster-level logging](https://kubernetes.io/docs/concepts/cluster-administration/logging/)
- [Kubernetes — kubectl logs reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
- [OpenTelemetry Collector Contrib — Filelog Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/filelogreceiver)
- [OpenTelemetry Helm Charts — Kubernetes logsCollection preset](https://github.com/open-telemetry/opentelemetry-helm-charts/tree/main/charts/opentelemetry-collector)
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
- [Micrometer — Tracing, trace ID và span ID trong logging](https://docs.micrometer.io/tracing/reference/)
- [Logback Manual — Configuration và ConsoleAppender](https://logback.qos.ch/manual/appenders.html)
- [Oracle Java 17 — Unified JVM Logging, java command -Xlog](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
