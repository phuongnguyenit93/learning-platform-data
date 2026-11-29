# Xoay vòng, lưu giữ và thu gom log

Apache Tomcat xử lý nhiều luồng công việc đồng thời: nhận request HTTP, triển khai WAR, khởi động Servlet, mở kết nối JDBC, xử lý TLS và quản lý session. Khi có sự cố production, **log** thường là nguồn dữ liệu đầu tiên cho biết request nào thất bại, ứng dụng khởi động đến đâu, Connector gặp lỗi gì và hoạt động quản trị nào vừa xảy ra. Tuy nhiên, chỉ bật ghi log là chưa đủ. Nếu ghi liên tục vào một file, đĩa có thể đầy; nếu xóa file quá sớm, dữ liệu điều tra biến mất; nếu thu gom sai cách, log có thể bị mất, lặp, sai thứ tự hoặc rò rỉ thông tin nhạy cảm.

Vì thế, quản trị log trên Tomcat gồm ba trách nhiệm liên kết nhưng khác nhau:

- **Xoay vòng (rotation/rolling):** chuyển sang file hoặc stream mới theo thời gian, kích thước hoặc sự kiện; không để một file tăng mãi.
- **Lưu giữ (retention):** xác định dữ liệu tồn tại bao lâu, ở đâu, ai có quyền truy cập và khi nào phải xóa theo chính sách.
- **Thu gom (collection/shipping):** chuyển log từ Tomcat hoặc node chạy ứng dụng về hệ thống tìm kiếm, giám sát, kiểm toán hay lưu trữ tập trung.

Bài học tập trung vào các nguồn log thực tế của Apache Tomcat: **JULI container logs, AccessLogValve, application logs, stdout/stderr và `catalina.out`**, cùng các cách vận hành bằng systemd/journald, logrotate, Docker/Kubernetes và collector như Fluent Bit hoặc OpenTelemetry Collector. Nội dung minh họa cho Tomcat hiện đại (đặc biệt Tomcat 10.1), nhưng thuộc tính, mặc định và cách phân phối log cần được đối chiếu với đúng phiên bản Tomcat, JDK, logging framework và nền tảng triển khai.

## 1. Mục tiêu sau bài học

Người học cần giải thích và thực hiện được:

1. Nhận diện đúng các nguồn log trên Tomcat và thành phần sở hữu mỗi nguồn.
2. Phân biệt xoay vòng theo ngày, kích thước, file handle và chính sách giữ lại.
3. Cấu hình JULI `AsyncFileHandler` và AccessLogValve có giới hạn lưu giữ phù hợp.
4. Hiểu tại sao `catalina.out` không nên được đối xử như file JULI tự xoay vòng.
5. Biết khi nào dùng logrotate, journald, container stdout và log collector.
6. Xây dựng đường đi log từ node đến hệ thống lưu trữ tập trung với bộ đệm, retry và cảnh báo.
7. Ước lượng dung lượng log, quota, chi phí và thời hạn giữ theo yêu cầu nghiệp vụ.
8. Tránh log mất, log trùng, lộ bí mật hoặc sự cố đầy disk do logging.
9. Kiểm tra đầu cuối từ lúc phát sinh một request đến lúc tìm được log ở nơi tập trung.

## 2. Trước khi xoay vòng: Tomcat đang có những loại log nào?

| Nguồn log | Ai tạo? | Nội dung thường gặp | Kênh ghi thông dụng |
|---|---|---|---|
| **Tomcat JULI** | Container và một số component dùng `java.util.logging` | Startup, deploy, Connector, lifecycle, lỗi nội bộ | File handler hoặc console handler |
| **AccessLogValve** | Valve trong pipeline Tomcat | Một bản ghi cho mỗi HTTP request được ghi nhận | File access log theo mẫu |
| **Application logger** | WAR/Servlet/framework | Sự kiện nghiệp vụ, exception, metric dạng log | Logback, Log4j 2, JUL, console hoặc file |
| **stdout/stderr của JVM** | `System.out`, `System.err` hoặc console handler | Stack trace, output không đi qua file logger | Terminal, journald, container runtime hoặc `catalina.out` |
| **Reverse proxy / ingress** | Nginx, Apache httpd, LB | HTTP tại edge, upstream latency/status | Proxy log riêng |
| **Database / hệ điều hành** | DB server, kernel, systemd | Connection failures, OOM, service restart | Hệ thống log riêng |

Không nên gọi tất cả những nguồn này là “`catalina.log`”. Mỗi nguồn có cơ chế ghi, thời điểm mở file, quyền filesystem và retention riêng. Ví dụ **AccessLogValve ghi HTTP request**, còn JULI ghi thông tin vận hành container; log ứng dụng có thể dùng framework độc lập hoàn toàn.

Một lần request lỗi `500` có thể tạo **một dòng access log** và **nhiều dòng exception log**; hệ thống phân tích cần liên kết chúng bằng request/correlation ID, không dựa vào việc hai dòng nằm gần nhau trong thời gian.

## 3. Sơ đồ đường đi của log trên Tomcat

```mermaid
flowchart LR
    CLIENT["HTTP client"]
    PROXY["Reverse proxy"]
    TOMCAT["Tomcat JVM"]
    JULI["JULI / container events"]
    ACCESS["AccessLogValve"]
    APP["Application logger"]
    STDOUT["stdout / stderr"]
    FILES["Local files / journal"]
    AGENT["Collector / forwarder"]
    QUEUE["Buffer / queue / retry"]
    STORE["Central log storage"]
    SEARCH["Search / alert / dashboard"]
    CLIENT --> PROXY --> TOMCAT
    TOMCAT --> JULI --> FILES
    TOMCAT --> ACCESS --> FILES
    TOMCAT --> APP --> FILES
    TOMCAT --> STDOUT --> FILES
    FILES --> AGENT --> QUEUE --> STORE --> SEARCH
```

Đây là sơ đồ logic. Trong một container, application/JULI có thể ghi trực tiếp ra stdout; container runtime thu thập stream và lưu thành log file ở node, rồi DaemonSet collector đọc từ đó. Trong môi trường systemd, `journalctl` đọc journal thay vì một file `catalina.out`.

Các câu hỏi cần trả lời trước khi thiết kế:

- Một sự kiện phát sinh ở **đâu** và ai chịu trách nhiệm xoay vòng?
- Nếu node mất đĩa hoặc bị thay thế, log đã rời node hay chưa?
- Có thể truy vết một request qua proxy, Tomcat và service khác không?
- Logging pipeline chịu được bao nhiêu log/giây, bao nhiêu giờ mất kết nối và mức độ mất log tối đa được chấp nhận?

## 4. Rotation không giống retention và collection

| Cơ chế | Giải quyết bài toán | Không tự giải quyết |
|---|---|---|
| Rotation | Giới hạn file đang ghi bằng cách đổi sang file/stream mới | Không bảo đảm file cũ được xóa |
| Retention | Xóa/lưu trữ dữ liệu theo thời hạn, dung lượng và policy | Không bảo đảm log được truyền khỏi node |
| Collection | Gom log về một nơi để tìm kiếm/kiểm toán | Không tự hạn chế dung lượng file gốc |
| Compression | Giảm bytes lưu trữ của log cũ | Không tự thiết lập quyền, tuổi đời hay backup |
| Archiving | Chuyển log sang storage dài hạn phù hợp | Không bảo đảm có thể search tức thời |
| Redaction | Bỏ/che dữ liệu nhạy cảm | Không thay thế ACL, encryption hoặc retention |

Ví dụ policy:

```text
Tomcat node:
  JULI / access logs: rotate hàng ngày
  Local retention: 7 ngày (hoặc quota tương đương)

Log collector:
  đọc từ node và gửi tới central log store

Central log store:
  searchable hot data: 14 ngày
  archival storage: 90 ngày theo policy
  deletion/hold: theo phân loại dữ liệu và yêu cầu pháp lý
```

Các mốc 7/14/90 ngày ở trên là **ví dụ thiết kế**, không phải mặc định hoặc chuẩn áp dụng cho mọi tổ chức. Chính sách thật phụ thuộc nhu cầu điều tra sự cố, bảo mật, riêng tư, chi phí và quy định được áp dụng.

## 5. JULI là hệ logging của Tomcat như thế nào?

Tomcat sử dụng **JULI**, một triển khai/mở rộng logging dựa trên `java.util.logging` (JUL), để phục vụ logging container và hỗ trợ tách cấu hình theo web application ở những tình huống tương ứng.

File cấu hình thường là:

```text
CATALINA_BASE/conf/logging.properties
```

Nó có thể định nghĩa handler cho container:

```text
1catalina.org.apache.juli.AsyncFileHandler
2localhost.org.apache.juli.AsyncFileHandler
3manager.org.apache.juli.AsyncFileHandler
4host-manager.org.apache.juli.AsyncFileHandler
java.util.logging.ConsoleHandler
```

Tên và số handler là ví dụ thường thấy, **không phải bảo đảm bản cài đặt nào cũng kích hoạt đủ các handler**. Khi package OS, Docker image hoặc tổ chức thay `logging.properties`, nơi log được ghi có thể khác.

JULI log không đồng nghĩa access log và cũng không bắt buộc bao phủ log của ứng dụng dùng Logback hoặc Log4j 2. Một WAR có thể vận hành logger riêng với chính sách rotation hoàn toàn độc lập.

## 6. Cấu hình JULI AsyncFileHandler: xoay vòng và lưu giữ

Ví dụ **đoạn cấu hình** trong `CATALINA_BASE/conf/logging.properties`:

```properties
handlers = 1catalina.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

.handlers = 1catalina.org.apache.juli.AsyncFileHandler, java.util.logging.ConsoleHandler

1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.suffix = .log
1catalina.org.apache.juli.AsyncFileHandler.rotatable = true
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 14
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8

java.util.logging.ConsoleHandler.level = INFO
java.util.logging.ConsoleHandler.formatter = org.apache.juli.OneLineFormatter
java.util.logging.ConsoleHandler.encoding = UTF-8
```

Mục đích:

- `directory` là nơi JULI mở file log.
- `prefix` và `suffix` tham gia tạo tên file.
- `rotatable=true` cho phép cơ chế chuyển file theo ngày do JULI handler quản lý.
- `maxDays` giới hạn tuổi lưu giữ theo cơ chế handler và phiên bản Tomcat có hỗ trợ.
- `encoding=UTF-8` giảm lỗi ký tự tiếng Việt trong log.
- `ConsoleHandler` có thể đồng thời xuất thông tin ra console; tùy cách khởi động, output này lại đi vào journal/container logs.

**Không thay toàn bộ `logging.properties` bằng đoạn ví dụ** nếu bản cài đang có các logger/handler cho localhost, Manager hay Host Manager. Hãy sửa đúng handler được vận hành, xác minh syntax trên phiên bản cụ thể và tránh vô tình làm mất kênh ghi log khác.

`maxDays` là cơ chế cleanup của handler, không phải một SLA bảo đảm xóa từng byte đúng thời điểm hết hạn. Ngoài thời hạn, vẫn cần kiểm tra quota dung lượng và chính sách xóa/archiving từ nền tảng.

## 7. Tên file JULI và thời điểm chuyển ngày

Một handler có prefix `catalina.`, suffix `.log` và rotation theo ngày có thể tạo tên như:

```text
catalina.2026-11-26.log
catalina.2026-11-27.log
catalina.2026-11-28.log
```

Điểm cần nhớ:

1. Tên ngày phụ thuộc cách handler tạo tên, múi giờ và bản Tomcat/JVM.
2. Việc đổi file xảy ra theo cơ chế ghi/rotation của handler, không nhất thiết như một scheduler chính xác đến mili giây.
3. Nếu không có log event mới trong một khoảng, file có thể không đổi đúng vào thời điểm người vận hành chờ.
4. Đổi múi giờ, DST hoặc clock gây ảnh hưởng đến cách đặt tên/đọc log.
5. Nếu có nhiều Tomcat instance chung thư mục và cùng prefix, các tiến trình có thể ghi đè/lẫn nhau hoặc gây tranh chấp file.

Nên dành **thư mục hoặc prefix riêng cho mỗi Tomcat instance/node**, đồng bộ thời gian bằng NTP và chuẩn hóa timestamp cho nơi tập trung, thường theo UTC hoặc có offset tường minh.

## 8. AccessLogValve ghi những gì?

`org.apache.catalina.valves.AccessLogValve` ghi thông tin HTTP request/response sau khi chúng đi qua pipeline phù hợp. Ví dụ:

```xml
<Valve
    className="org.apache.catalina.valves.AccessLogValve"
    directory="logs"
    prefix="localhost_access_log"
    suffix=".txt"
    pattern="%h %l %u %t &quot;%r&quot; %s %b" />
```

Ý nghĩa vài token pattern thường gặp:

| Token | Dữ liệu |
|---|---|
| `%h` | Remote host/address theo cơ chế access log |
| `%t` | Thời điểm của request theo định dạng log |
| `%r` | Request line |
| `%s` | HTTP response status |
| `%b` | Số bytes response, theo semantics pattern |
| `%D` | Thời gian xử lý request theo mili giây |
| `%T` | Thời gian xử lý request theo giây |
| `%{X-Request-ID}i` | Header request được chỉ định, nếu thực sự có |
| `%{User-Agent}i` | User-Agent từ client, cần coi là dữ liệu không đáng tin |

Một access log ghi `500` không nhất thiết chứa stack trace giải thích lỗi; cần liên kết với application/JULI exception logs.

**Không mặc định ghi `Cookie`, `Authorization`, query string nhạy cảm, request body hoặc token**. Một request line có thể chứa query parameters nên ngay cả pattern `%r` cũng cần được đánh giá theo thiết kế URL của ứng dụng.

## 9. Xoay vòng AccessLogValve bằng thuộc tính riêng

Ví dụ cấu hình AccessLogValve theo ngày với retention cục bộ:

```xml
<Valve
    className="org.apache.catalina.valves.AccessLogValve"
    directory="logs"
    prefix="app_access."
    suffix=".log"
    fileDateFormat="yyyy-MM-dd"
    rotatable="true"
    maxDays="14"
    buffered="true"
    pattern="%h %t &quot;%r&quot; %s %b %D" />
```

Lưu ý **fileDateFormat** trong nhiều cấu hình Tomcat thường được viết dạng `.yyyy-MM-dd` (dấu chấm đầu là một phần tên file, thường có trong giá trị mặc định). Ví dụ trên chọn `prefix="app_access."` nên kết quả mong muốn là:

```text
app_access.2026-11-28.log
app_access.2026-11-29.log
```

Nếu prefix không chứa dấu chấm, cần đưa dấu phân cách vào `fileDateFormat` để tên dễ đọc, chẳng hạn `prefix="app_access"` với `fileDateFormat=".yyyy-MM-dd"`.

Các thuộc tính cần hiểu:

- `rotatable=true` bật rotation theo `fileDateFormat` của Valve.
- `maxDays` dùng cho cleanup các file access log theo hành vi hỗ trợ của phiên bản Tomcat; không xóa file bất kỳ ngoài quy tắc mà Valve nhận diện.
- `buffered=true` cho phép tối ưu ghi nhưng sự kiện mới nhất có thể chưa nằm trên đĩa ở thời điểm crash.
- `directory` tương đối thường được giải theo `CATALINA_BASE`.
- `pattern` quyết định dữ liệu log và tác động đến dung lượng, riêng tư và khả năng tìm kiếm.

**Quan trọng:** đây là ví dụ một Valve, không bảo đảm `maxDays` hoặc mọi thuộc tính đều có ở các nhánh Tomcat cũ. Kiểm tra tài liệu AccessLogValve của bản đang chạy và đọc file thực tế sau khi restart.

## 10. renameOnRotate và cơ chế file đang được mở

AccessLogValve có thể hỗ trợ tùy chọn `renameOnRotate` để kiểm soát lúc nào dấu ngày được đưa vào tên file. Ví dụ, nếu dùng cơ chế ghi vào tên cố định rồi đổi tên khi rotate, collector có thể quan sát inode và tên file khác so với cơ chế viết trực tiếp vào file có ngày.

Không chọn `renameOnRotate` chỉ để được tên đẹp. Phải hỏi:

- Collector đang tail theo glob hay theo tên file cố định?
- Khi đổi tên, collector có tiếp tục đọc đến hết dữ liệu file cũ không?
- Liệu collector có theo dấu bằng inode/file identity, filename hoặc cả hai?
- Khi file bị nén/xóa trước lúc collector đọc hết, dữ liệu nào có thể mất?
- Thao tác rename được hỗ trợ trên filesystem/mount đang dùng không?

**Rotation ở nguồn và cơ chế phát hiện file mới của collector phải được thiết kế cùng nhau.** Nếu chỉ kiểm tra Tomcat đã tạo file mới mà không kiểm tra hệ thống central log, bạn chưa xác minh được pipeline.

## 11. Log ứng dụng không tự tuân theo cấu hình JULI

Một WAR có thể sử dụng:

- `java.util.logging` (JUL).
- SLF4J facade với Logback.
- Log4j 2.
- Một framework abstraction hoặc logger tự triển khai.

Nếu ứng dụng dùng Logback và cấu hình file appender, sửa `CATALINA_BASE/conf/logging.properties` **không tự thay đổi** retention của Logback. Tương tự, AccessLogValve không kiểm soát số file appender của ứng dụng.

Một chính sách nhất quán nên quy định:

| Nguồn | Ai sở hữu rotation? | Ai sở hữu retention? |
|---|---|---|
| Tomcat JULI file handler | JULI handler | JULI/policy vận hành |
| AccessLogValve | AccessLogValve | Valve/policy vận hành |
| Logback file appender | Logback rolling policy | Logback retention/size cap |
| Log4j 2 rolling file | Log4j 2 rolling strategy | Log4j 2 delete policy |
| stdout trong systemd | journal | journald |
| stdout trong container | container runtime/node | cluster/runtime policy |

Tránh để **hai công cụ cùng xoay vòng một file** mà không được thiết kế rõ. Đặc biệt, đừng vừa bật date-based JULI rotation vừa dùng logrotate trên chính các file JULI đó theo một lịch riêng nếu chưa hiểu tương tác giữa hai cơ chế.

## 12. Ví dụ Logback: giới hạn cả tuổi và tổng dung lượng

Nếu ứng dụng đã chọn Logback và **thật sự cần ghi file**, có thể dùng rolling policy có kiểm soát:

```xml
<configuration>
    <appender name="APP_FILE"
              class="ch.qos.logback.core.rolling.RollingFileAppender">
        <file>/srv/tomcat-app/logs/orders-app.log</file>

        <rollingPolicy
            class="ch.qos.logback.core.rolling.SizeAndTimeBasedRollingPolicy">
            <fileNamePattern>
                /srv/tomcat-app/logs/orders-app.%d{yyyy-MM-dd}.%i.log.gz
            </fileNamePattern>
            <maxFileSize>100MB</maxFileSize>
            <maxHistory>14</maxHistory>
            <totalSizeCap>5GB</totalSizeCap>
        </rollingPolicy>

        <encoder>
            <pattern>%date{ISO8601} %-5level [%thread] %logger - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="APP_FILE" />
    </root>
</configuration>
```

Ví dụ này minh họa cơ chế **size + time** và giới hạn tổng file archive. Phải kiểm tra version Logback đang dùng, quyền ghi và cú pháp chính xác trước khi triển khai. Không thêm dependency Logback vào WAR chỉ vì JULI đang được dùng ổn định; thay đổi logging stack là quyết định kiến trúc riêng.

Trong container, ghi **stdout/stderr** thường đơn giản hơn việc tự quản lý nhiều file per-WAR. Nếu dùng file appender, đường dẫn phải nằm trong writable volume và collector phải thu gom đúng file.

## 13. catalina.out là gì và vì sao thường phình to?

Trong một số cách khởi động Tomcat trên Linux/Unix bằng script, `catalina.sh start` có thể chuyển stdout/stderr của JVM tới file như:

```text
CATALINA_BASE/logs/catalina.out
```

File này không phải một JULI AsyncFileHandler chỉ vì tên chứa “catalina”. Nó thường là **đích redirection của output process**. Do đó, không nên mặc định file sẽ tự tạo `catalina.out.2026-11-28` mỗi ngày.

Ngược lại:

- Khi chạy `catalina.sh run` foreground dưới systemd, stdout/stderr có thể đi vào journald.
- Trong Docker/Kubernetes, stdout/stderr thường do container runtime ghi log.
- Một distribution hoặc unit service tùy chỉnh có thể chọn đường dẫn khác hoặc vô hiệu file này.

Nếu thấy `catalina.out` tăng hàng chục GB, hãy kiểm tra **cách Tomcat được khởi động** trước khi sửa `logging.properties`. Việc đổi `AsyncFileHandler.maxDays` không tự làm nhỏ file redirection stdout.

## 14. logrotate có thể quản lý file nào?

Trên Linux, `logrotate` là công cụ OS để đổi, nén và xóa file log theo quy tắc. Nó thường hữu ích với file **không có cơ chế rotation riêng phù hợp**, ví dụ `catalina.out` khi Tomcat đã được cấu hình chuyển output vào file đó.

Mẫu minh họa cho `catalina.out`:

```text
/srv/tomcat/logs/catalina.out {
    daily
    rotate 7
    missingok
    notifempty
    compress
    delaycompress
    copytruncate
}
```

Ý nghĩa:

- `daily`: đánh giá rotation theo lịch ngày khi logrotate được kích hoạt.
- `rotate 7`: giữ tối đa số bản rotated theo chính sách cấu hình.
- `missingok`: không coi file không tồn tại là lỗi.
- `notifempty`: bỏ qua file rỗng.
- `compress` / `delaycompress`: nén file cũ theo cơ chế và thời điểm của logrotate.
- `copytruncate`: sao chép nội dung sang bản rotated rồi cắt ngắn file gốc để tiến trình đang giữ file handle tiếp tục ghi.

**Rủi ro của copytruncate:** giữa lúc copy và truncate, các dòng mới có thể bị mất hoặc trùng tùy race. Với log audit/billing không được phép mất, đây không phải lựa chọn đáng tin cậy. Một số trường hợp có thể thay bằng cơ chế logger hỗ trợ reopen/signal hoặc thay cách khởi động để đưa stdout vào journald.

Mẫu trên là **snippet policy**, không phải lệnh đề xuất chạy nguyên trên production. Phải kiểm tra quyền thư mục, user/group và các quy tắc của `logrotate` trên distro tương ứng; không áp dụng thêm vào file JULI/AccessLogValve vốn đang xoay vòng theo ngày mà chưa loại bỏ xung đột.

## 15. Vì sao rename file đang được ghi có thể gây mất log?

Trên hệ điều hành Unix, một tiến trình đang ghi file thường giữ **file descriptor** trỏ tới inode. Nếu công cụ ngoài đổi tên file:

```text
catalina.out  ->  catalina.out.1
```

tiến trình có thể **tiếp tục ghi vào inode cũ**, tức file giờ mang tên `catalina.out.1`, thay vì tự chuyển sang file `catalina.out` mới. Nếu compressor/xóa file cũ trong khi process vẫn ghi, bạn có thể mất dữ liệu hoặc cạn dung lượng disk bởi file đã unlink nhưng còn mở.

```mermaid
flowchart TD
    JVM["JVM giữ file descriptor"]
    FILE["catalina.out: inode A"]
    ROTATE["logrotate đổi tên + tạo file mới"]
    OLD["catalina.out.1: inode A"]
    NEW["catalina.out: inode B"]
    JVM --> FILE --> ROTATE
    ROTATE --> OLD
    ROTATE --> NEW
    JVM -. "Vẫn có thể ghi inode A" .-> OLD
```

Giải pháp phụ thuộc kiểu output:

- **JULI/AccessLogValve:** ưu tiên cơ chế reopen/rotate do handler/Valve tự quản lý.
- **File appender Logback/Log4j:** dùng rolling policy của framework.
- **stdout/stderr redirection:** cân nhắc journald/container log runtime hoặc một chính sách copytruncate có chấp nhận rủi ro.
- **Collector:** phải xử lý rename/truncate và trạng thái offset để không bỏ sót dữ liệu.

Không dùng `kill -HUP` cho JVM và giả định Tomcat tự reopen tất cả log files. Phải có cơ chế được logger/process hỗ trợ và test rõ.

## 16. systemd và journald: giảm phụ thuộc catalina.out

Trên Linux chạy Tomcat bằng systemd, một mô hình thường gặp là chạy JVM foreground và để journal nhận stdout/stderr:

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
StandardOutput=journal
StandardError=journal
Restart=on-failure
UMask=0027

[Install]
WantedBy=multi-user.target
```

Xem log của unit:

```bash
journalctl -u tomcat.service --since "1 hour ago"
journalctl -u tomcat.service -f
```

Journal có cơ chế lưu, rotation và giới hạn dung lượng riêng của systemd-journald; những thiết lập như `SystemMaxUse`, `RuntimeMaxUse` hoặc `MaxRetentionSec` phụ thuộc môi trường và chính sách journald.

**Cần phân biệt:** chuyển stdout/stderr sang journal không tự đưa **JULI file handler** hoặc **AccessLogValve file** vào journal. Nếu chúng vẫn ghi ở `CATALINA_BASE/logs`, collector phải thu gom cả hai nguồn, hoặc cấu hình lại logging strategy một cách nhất quán.

Không để cùng một sự kiện vừa có trong console handler và file handler rồi ingest cả hai mà không gắn source; nếu không, dashboard có thể đếm trùng lỗi.

## 17. Docker và Kubernetes: stdout/stderr là đường đi phổ biến

Trong nhiều nền tảng container, process ứng dụng ghi `stdout`/`stderr`, container runtime ghi stream ra log file trên node, rồi platform hoặc DaemonSet agent thu gom.

```mermaid
flowchart LR
    TOMCAT["Tomcat trong container"]
    OUT["stdout / stderr"]
    RUNTIME["Container runtime logs trên node"]
    AGENT["DaemonSet collector"]
    BACKEND["Central log backend"]
    TOMCAT --> OUT --> RUNTIME --> AGENT --> BACKEND
```

Ví dụ xem log Pod:

```bash
kubectl logs deployment/tomcat-orders --since=30m
kubectl logs deployment/tomcat-orders --follow
```

Tùy topology, `kubectl logs` không bảo đảm giữ được log của container/pod đã bị xóa lâu trước đó; retention do runtime, node, cluster và central backend quyết định. Đừng xem `kubectl logs` là kho lưu giữ sự cố dài hạn.

Lưu ý:

- Container runtime thường có log rotation/size limits riêng.
- Một Pod bị thay thế có thể mất dữ liệu file local chưa được ship.
- Nếu JULI/AccessLogValve vẫn ghi file trong image, stdout collector **không tự đọc** các file đó.
- Muốn thu gom file riêng có thể cần volume mount và collector có quyền đọc phù hợp.
- Tránh đồng thời ship stdout chứa bản sao JULI và ship JULI files nếu chưa có deduplication rõ ràng.

## 18. Mô hình chọn nguồn thu gom cho từng môi trường

| Môi trường | Nguồn thường nên thu gom | Giải pháp điển hình |
|---|---|---|
| Tomcat VM truyền thống | JULI files, access logs, app logs, journal/catalina.out | Agent file tail + journald input |
| Tomcat systemd foreground | Journal và các file JULI/AccessLogValve còn bật | Journald collector + file collector |
| Docker host | Container stdout/stderr và file appender cần thiết | Runtime logging driver/agent |
| Kubernetes | Node container logs, các volume log riêng nếu có | DaemonSet collector hoặc platform logging |
| Nhiều Tomcat nodes | Mỗi node có log ID/host identity riêng | Central backend + metadata node/service |
| Compliance/audit | Log được phân loại và bảo vệ toàn vẹn | Central immutable/controlled archive nếu policy yêu cầu |

Không có một phương án phù hợp mọi hệ thống. Hãy chọn **một đường ingest rõ ràng cho mỗi loại sự kiện**. Nếu mục tiêu là correlation giữa proxy và Tomcat, cần thu gom cả log proxy và log ứng dụng, không chỉ file container logs.

## 19. Kiến trúc collector: source, parser, enrich, buffer, output

Một collector như Fluent Bit, Vector hoặc OpenTelemetry Collector thường thực hiện nhiều bước:

```mermaid
flowchart LR
    INPUT["Input<br/>tail / journal / stdout"]
    PARSE["Parse<br/>text / JSON / multiline"]
    ENRICH["Enrich<br/>service, node, env, trace"]
    REDACT["Filter / redact<br/>secrets, PII"]
    BUFFER["Memory/disk buffer<br/>retry / backpressure"]
    OUTPUT["Output<br/>HTTPS/mTLS"]
    STORE["Log storage/search/archive"]
    INPUT --> PARSE --> ENRICH --> REDACT --> BUFFER --> OUTPUT --> STORE
```

Mỗi bước cần hợp đồng rõ:

1. **Input:** đọc đúng file/stream, không mở rộng wildcard vào secret/config.
2. **Parser:** nhận biết timestamp/level/message, không làm mất dòng stack trace.
3. **Enrichment:** bổ sung service name, instance, host, environment, app version và request ID.
4. **Filtering:** loại/debug sample theo policy, nhưng không vô tình loại audit/security events.
5. **Buffering:** xử lý khi backend chậm hoặc mất kết nối.
6. **Output:** xác thực, mã hóa, retry có giới hạn, đo số bản ghi gửi thành công/lỗi.
7. **Storage:** áp dụng retention, ACL, encryption, indexing và kiểm tra khả năng tìm kiếm.

Agent có thể chạy cùng node, sidecar hoặc agent tập trung; cách lựa chọn phụ thuộc khả năng truy cập source và failure domain. Không ép một agent trung tâm truy cập trực tiếp vào mọi file log trên node production nếu tạo bề mặt bảo mật quá rộng.

## 20. Tailing file: inode, offset và rotate

Một file collector thường phải ghi nhớ nó đã đọc đến **offset** nào trong file nào. Nếu chỉ ghi nhớ tên file, hành vi rotation có thể làm dữ liệu mất hoặc bị đọc lại.

Ví dụ:

```text
10:00  app_access.2026-11-28.log  inode A, offset 500 KB
10:01  thêm 50 KB               inode A, offset 550 KB
00:00  tạo app_access.2026-11-29.log (inode B)
00:01  collector thấy inode B, offset 0
```

Kịch bản xấu:

- Agent offline trong lúc Tomcat rotate và xóa file cũ.
- Agent theo tên file và bắt đầu lại từ offset 0, tạo duplicate.
- Agent giữ file descriptor cũ nhưng file đã bị xóa và bị mất khi tiến trình agent restart.
- Logrotate `copytruncate` làm inode giữ nguyên nhưng kích thước file giảm; collector không nhận ra truncation hoặc đọc sót vùng vừa bị cắt.
- Glob quét cả file đã nén, gây ingest lại nếu cấu hình không lọc.

Thiết kế cần:

- Offset/checkpoint được lưu bền vững ở vị trí collector có quyền ghi.
- Theo dõi file identity/inode hoặc fingerprint theo khả năng agent.
- Quy tắc phát hiện file mới, file bị rename, file bị truncate.
- Giữ file rotated **lâu hơn tối đa thời gian collector có thể chậm** theo SLO, có cân nhắc dung lượng.
- Kiểm thử collector restart đúng lúc rotation và network outage.

Một hệ log ship theo mô hình **at-least-once** có thể tạo bản ghi trùng khi retry. Đừng đòi “exactly once” nếu pipeline/storage không có cơ chế xác nhận và deduplication được thiết kế rõ.

## 21. Multiline stack trace: một exception hay nhiều sự kiện?

Java stack trace thường có nhiều dòng:

```text
2026-11-28T15:02:01+07:00 ERROR OrderService - Query failed
java.sql.SQLException: Connection is closed
    at com.example.orders.OrderDao.find(OrderDao.java:84)
    at com.example.orders.OrderServlet.doGet(OrderServlet.java:51)
Caused by: java.net.SocketException: Connection reset
    at ...
```

Nếu collector coi mỗi newline là một log event riêng, dashboard có thể:

- Đếm một exception thành hàng chục lỗi.
- Mất liên kết giữa dòng đầu và các dòng `Caused by`.
- Gắn timestamp/source sai cho các stack frame.
- Không truy vấn được root cause đầy đủ.

Có hai hướng:

1. **Structured logging:** serialize exception thành trường có định dạng nhất quán, ví dụ JSON `stack_trace`.
2. **Multiline parser:** gom dòng bắt đầu event với những dòng tiếp theo theo rules cụ thể (timestamp/level và pattern stack trace).

Multiline parser phải có **timeout và max bytes/lines** để tránh một log malformed giữ buffer vô hạn. Với nhiều format log cùng một input, cần tách parser theo source trước khi dùng pattern ghép stack trace.

## 22. Structured log và các trường tối thiểu

Một event dạng JSON thường dễ tìm kiếm và phân tích hơn một chuỗi text tùy ý:

```json
{
  "timestamp": "2026-11-28T08:12:34.567Z",
  "severity": "ERROR",
  "service": "orders-web",
  "environment": "production",
  "instance": "tomcat-node-2",
  "request_id": "req-7c8a2f",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "event": "jdbc.query.failed",
  "duration_ms": 1250,
  "error_type": "SQLTransientConnectionException",
  "message": "Could not borrow database connection"
}
```

Các trường là **ví dụ minh họa**, không phải cấu trúc JSON bắt buộc của Tomcat/JULI. JULI log mặc định thường là text, còn ứng dụng dùng logger JSON cần encoder/layout phù hợp.

Quy ước nên có:

- Timestamp ISO 8601 có timezone hoặc UTC nhất quán.
- Severity được chuẩn hóa để filter theo INFO/WARN/ERROR.
- Service/environment/instance/version để biết sự kiện đến từ đâu.
- Request ID/trace ID/span ID khi có hệ tracing.
- Event name ổn định, không dùng message tự do làm nhãn metric cardinality cao.
- Error type và cause được phân loại, không lộ secret.
- Thời gian xử lý/tài nguyên bằng đơn vị thống nhất.

Không dùng bản ghi JSON để gửi cả request/response body chứa dữ liệu cá nhân. Structured logging giúp máy đọc tốt hơn, không tự đảm bảo privacy.

## 23. Correlation ID xuyên reverse proxy và Tomcat

Khi một HTTP request đi qua load balancer, proxy, Tomcat và downstream service, log ở từng nơi có thể bị phân tán. **Correlation ID** giúp nhóm các sự kiện vào cùng một lần xử lý.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Edge Proxy
    participant T as Tomcat / Servlet
    participant DB as Database
    participant L as Central log store
    C->>P: GET /orders/42
    P->>P: Tạo / xác minh request_id
    P->>T: X-Request-ID: req-7c8a2f
    T->>DB: Query theo request
    DB-->>T: SQL error
    T->>L: Log error + request_id
    P->>L: Log status 500 + request_id
    T-->>P: HTTP 500
    P-->>C: HTTP 500
```

Một cách thêm trường vào access log của Tomcat nếu edge thật sự đã tạo/sanitize ID:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       pattern="%h %t &quot;%r&quot; %s %b %{X-Request-ID}i" />
```

**Bảo mật:** `X-Request-ID` là header client có thể gửi. Edge cần tạo mới, kiểm tra định dạng/độ dài hoặc thay thế giá trị từ client theo policy; không dùng raw request ID làm quyền truy cập hoặc làm tên file. Với distributed tracing, dùng `traceparent` theo quy tắc W3C Trace Context và giới hạn trust/validation thích hợp.

Trong ứng dụng dùng MDC/ThreadContext, phải xóa context trong `finally` khi thread được tái sử dụng. Servlet async/executor có thể chạy trên thread khác nên cần truyền correlation context có kiểm soát; không mặc định ThreadLocal tự theo mọi callback.

## 24. Buffer, backpressure và mất kết nối đến nơi thu gom

Collector không thể giả định central backend luôn sẵn sàng. Khi network down hoặc backend bị throttle, log tiếp tục phát sinh trên Tomcat.

Các tình huống:

| Chính sách | Hệ quả |
|---|---|
| Chỉ buffer in-memory | Nhanh nhưng mất dữ liệu khi collector/process chết |
| Buffer trên đĩa với quota | Chống outage ngắn, nhưng có thể đầy disk |
| Không giới hạn buffer | Nguy cơ chiếm hết disk và ảnh hưởng Tomcat |
| Drop events khi quá tải | Giữ ổn định hệ thống nhưng phải biết loại log nào bị mất |
| Block producer khi backend chậm | Bảo toàn dữ liệu hơn ở một số hệ thống, nhưng có thể kéo chậm request |
| Retry không giới hạn ngay lập tức | Có thể tạo retry storm và quá tải backend |

Một thiết kế phù hợp cần:

1. Đặt giới hạn memory/disk buffer.
2. Sử dụng retry với exponential backoff và jitter khi hỗ trợ.
3. Theo dõi số log bị drop, failed, retried và thời gian queue.
4. Đặt cảnh báo khi queue cao, log lag tăng, disk gần đầy.
5. Xác định mức ưu tiên audit/security logs so với debug logs.
6. Có chiến lược sau khi outage vượt thời gian lưu local.
7. Kiểm thử mất kết nối collector trong staging và xác minh hồi phục.

Nếu collector chạy cùng host, buffer disk không được để đầy chung filesystem chứa Tomcat `temp`/`work` hoặc dữ liệu quan trọng mà không có quota. Đầy đĩa log có thể biến sự cố logging thành sự cố phục vụ HTTP/JSP/database.

## 25. Retention nhiều lớp và yêu cầu xóa dữ liệu

Một hệ log production thường có các tầng lưu giữ:

| Tầng | Mục đích | Policy ví dụ |
|---|---|---|
| Node local | Chẩn đoán nhanh và chờ shipping | 3–7 ngày, có giới hạn bytes |
| Search/hot storage | Truy vấn sự cố gần đây, dashboard | 7–30 ngày |
| Archive/cold storage | Điều tra dài hạn hoặc tuân thủ chính sách | 30–365 ngày tùy dữ liệu |
| Legal hold | Tạm giữ dữ liệu thuộc một vụ việc theo phê duyệt | Theo quy trình kiểm toán riêng |
| Backup của log store | Khả năng phục hồi | Có vòng đời và hạn xóa riêng |

Đây là ví dụ cấu trúc, không phải thời hạn pháp lý bắt buộc. Những chính sách cần ghi rõ:

- **Retention by age** và **retention by size**: điều kiện nào được ưu tiên khi hết dung lượng?
- Dữ liệu nào được phép lưu, trường nào phải redacted/hashed?
- Ai được search log chứa PII hoặc business identifiers?
- Có yêu cầu immutable storage/WORM cho audit events không?
- Khi một người dùng yêu cầu xóa dữ liệu, quy trình áp dụng thế nào cho indices, archive và backup?
- Storage encryption, lifecycle expiration và logging access có được kiểm chứng?

Không giả định xóa local `*.log` làm mất log ở backend và archive. Mỗi tầng phải có retention policy riêng, được kiểm chứng và có owner.

## 26. Ước lượng dung lượng: đừng chỉ nhìn số ngày

Để đặt giới hạn log, ước lượng **log volume** từ tốc độ request và kích thước trung bình mỗi event.

Ví dụ một Tomcat node:

```text
HTTP requests trung bình:      200 request/giây
Access log trung bình:         350 bytes/request
Thời gian một ngày:            86.400 giây

Access log/ngày ≈ 200 × 350 × 86.400
                = 6.048.000.000 bytes
                ≈ 6,05 GB (decimal)
```

Nếu giữ 7 ngày không nén tại node:

```text
6,05 GB/ngày × 7 ngày ≈ 42,35 GB/node
```

**Đây mới chỉ là access log**, chưa tính JULI, application logs, error spikes, JSON overhead, index của collector và temporary copies khi rotation/compression.

Trong thực tế:

- Lưu lượng peak có thể cao hơn trung bình nhiều lần.
- Một exception stack trace dài có thể lớn gấp nhiều access log lines.
- Debug logging bật nhầm làm tăng dữ liệu đột biến.
- Compression ratio thay đổi theo định dạng; không giả định cố định.
- Rotation có thể cần thêm dung lượng tạm trước khi nén/xóa file cũ.
- Search backend có overhead index, replicas và metadata.

Cần đặt disk quota, alert thresholds và làm load test với các mức log rate khác nhau. Quyết định giữ 14 ngày có thể không thực hiện được nếu không giới hạn theo dung lượng.

## 27. Timezone, clock và thứ tự sự kiện

Một request có thể xuất hiện với:

- Proxy timestamp UTC.
- JULI timestamp theo timezone JVM.
- Application log theo timezone hệ điều hành.
- Collector ingest timestamp lúc nhận, muộn vài phút so với sự kiện.
- Database timestamp dùng timezone khác.

Nếu không chuẩn hóa, truy vết theo timeline dễ sai.

Quy tắc:

1. Chuẩn hóa **event timestamp** ở nguồn, tốt nhất UTC hoặc kèm offset ISO 8601.
2. Phân biệt `event_time` với `ingest_time`.
3. Đồng bộ clock bằng NTP hoặc cơ chế quản trị thời gian của platform.
4. Khi hiển thị địa phương, chuyển timezone ở UI/query thay vì làm sai giá trị gốc.
5. Giữ hostname/instance để xử lý các event cùng thời điểm từ nhiều node.
6. Không dùng timestamp như ID duy nhất: nhiều event có thể cùng milli/nanosecond.

Clock skew có thể làm log event đến sau nhưng có timestamp sớm hơn. Central logging thường không đảm bảo thứ tự toàn phần giữa các process; correlation ID và sequence/context quan trọng hơn việc chỉ sort timestamp.

## 28. Bảo mật dữ liệu log: redact ngay tại nguồn

Log là **tập dữ liệu nhạy cảm**. Nếu application ghi password hoặc access token ra file local, việc chỉ redact ở collector chưa xóa được bản sao đã lưu trên node.

Dữ liệu cần tránh:

| Dữ liệu | Rủi ro | Cách xử lý |
|---|---|---|
| `Authorization`/Bearer token | Bị lạm dụng để gọi API | Không log giá trị |
| `Cookie: JSESSIONID` | Session hijacking | Không log hoặc redact hoàn toàn |
| Password/API key/keystore secret | Chiếm quyền hoặc truy cập hệ thống | Không đưa vào log |
| PII (email, phone, address...) | Vi phạm quyền riêng tư | Giảm trường, mask/pseudonymize theo policy |
| SQL parameters chứa dữ liệu nhạy cảm | Lộ dữ liệu nghiệp vụ | Log query type/code, không dump parameters |
| Full request/response body | Có thể chứa secret và dữ liệu cá nhân | Chỉ debug có phê duyệt và hạn ngắn |
| Stack trace kèm connection URL credentials | Có thể lộ mật khẩu hoặc topology | Sanitize message/exception context |

Cần xem cả `%r` trong access logs: nếu ứng dụng đưa token vào query string, request line sẽ vô tình làm lộ token. Sửa **thiết kế URL** mới là biện pháp gốc, không chỉ dùng regex che log.

Không trao quyền đọc log cho mọi webapp hoặc người dùng OS. Dùng service account, ACL, encryption at rest và TLS/mTLS khi ship log tới collector/backend.

## 29. Quyền filesystem và chống log tampering

Tài khoản chạy Tomcat cần có quyền ghi một số log theo cấu hình, nhưng **không nên** có quyền đọc hoặc sửa log của dịch vụ khác. Các thư mục cần có owner/group, ACL và quota phù hợp.

Ví dụ sơ đồ quyền:

```text
/srv/tomcat/logs/
  owner: tomcat
  group: log-readers (tùy policy)
  Tomcat: tạo/ghi log
  Collector: đọc hoặc tail qua quyền được cấp
  User khác: không truy cập

/var/lib/log-collector/checkpoints/
  owner: log-collector
  Collector: đọc/ghi offsets
  Tomcat: không cần quyền
```

Không nên đặt checkpoint của collector trong thư mục Tomcat có thể xóa tùy ý, hoặc để Tomcat account sửa cấu hình/credentials của collector.

Với audit log có yêu cầu chống chỉnh sửa, việc ghi vào file dưới UID của JVM **không đủ** để bảo đảm bất biến. Một attacker kiểm soát process có thể ghi event giả hoặc xóa file mà UID đó có quyền sửa. Cần gửi audit events đến nơi tập trung có ACL độc lập, tamper-evident/immutable storage theo yêu cầu và kiểm toán mọi quyền đọc/xóa.

Trong Kubernetes, collector DaemonSet có thể cần đọc log node, đây là đặc quyền rộng. Hạn chế RBAC, hostPath mounts, network access và secret theo nguyên tắc least privilege.

## 30. Logging khi Tomcat restart, redeploy và crash

Các sự kiện restart ảnh hưởng logging khác nhau:

| Sự kiện | Rủi ro | Cách phòng ngừa |
|---|---|---|
| Restart Tomcat bình thường | Buffered log chưa flush, file handler đóng/mở lại | Shutdown đúng, kiểm tra file tail/collector |
| JVM crash hoặc OOM | Mất log đang trong buffer, stdout chưa kịp ship | Buffer policy, monitoring, crash diagnostics |
| WAR redeploy | App logger/pool/thread cũ chưa dọn | Đóng appender/executor qua lifecycle framework |
| Node bị xóa | Local log và collector offset có thể biến mất | Ship sớm, retention ngoài node |
| Collector restart | Offset bị mất hoặc log trùng | Persistent checkpoint, dedup policy |
| Thay log config | Handler thay đổi tên/path, collector vẫn tail đường cũ | Deploy coordinated và kiểm thử end-to-end |
| Bật debug tạm thời | Dung lượng tăng, PII có thể lộ | Thời hạn rõ, rollback và alert volume |

Log crash/OOM đôi khi ở stdout/stderr hoặc file riêng như JVM fatal error log và heap dump. Heap dump có thể chứa thông tin nhạy cảm và không nên được ingest như text logs; cần lưu ở nơi có quyền nghiêm ngặt và retention riêng.

Nếu appender của WAR dùng thread nền, phải dừng nó khi Context undeploy. Một thread hoặc static reference còn giữ class từ WAR cũ có thể gây **Webapp ClassLoader leak**.

## 31. Troubleshooting: vì sao không thấy log?

| Triệu chứng | Khả năng cần kiểm tra | Hướng điều tra |
|---|---|---|
| Có access log nhưng không thấy exception | Exception nằm ở JULI/app logger hoặc không được ghi | Logging framework, level, handlers |
| Không thấy access log | Valve chưa cấu hình/không được gọi, sai Host/Context | `server.xml`, pipeline và file path |
| `catalina.out` tăng vô hạn | Stdout redirection không tự rotate | Startup script, journald hoặc logrotate |
| JULI không rotate như mong đợi | `rotatable` sai, timestamp/clock hoặc handler khác | `logging.properties` đang nạp |
| `maxDays` không xóa file | File không khớp handler naming, phiên bản/cleanup khác | File ownership, handler config, age |
| logrotate chạy nhưng file vẫn lớn | JVM giữ file descriptor cũ | `lsof`, reopen/copytruncate policy |
| Disk không giảm sau xóa file | Tiến trình còn giữ inode đã bị unlink | `lsof +L1`, release handle |
| Collector không nhận file mới | Glob/permission/inode tracking/offset lỗi | Agent logs, checkpoint và discovery |
| Có log local nhưng không có central | Buffer/retry/network/TLS/output bị lỗi | Collector metrics, backend health |
| Log bị trùng | File bị đọc lại, retry at-least-once, cùng event qua stdout và file | Source IDs, offsets, ingestion policy |
| Stack trace thành hàng chục event | Multiline parser không phù hợp | Parser rules, max lines/timeout |
| Lỗi tiếng Việt hiển thị sai | Encoding không nhất quán | UTF-8 ở handler, collector, backend |
| Sai IP client | AccessLogValve/RemoteIpValve và proxy policy không khớp | Valve order, trusted proxies |
| Sai ngày/giờ | Clock skew, timezone hoặc timestamp parser | NTP, ISO time, collector timezone |
| Service hết disk và không start | Retention/quota hoặc buffer vượt giới hạn | Disk usage, log rate, emergency playbook |
| Chỉ mất log sau restart | Buffered events, ephemeral storage hoặc offset không persist | Shutdown, collector state, pod lifecycle |

Đừng xóa toàn bộ thư mục `logs` khi chưa biết file nào đang được mở, chính sách giữ chứng cứ và collector có đọc hết hay chưa. Khắc phục cần **ưu tiên giữ log cần điều tra** và tránh làm mất dữ liệu audit.

## 32. Điều tra sự cố đầy disk do log: quy trình ứng cứu

Khi node Tomcat sắp hết dung lượng, thứ tự xử lý nên là:

1. **Đánh giá phạm vi:** disk nào đầy, log nào tăng, các ứng dụng/tài nguyên khác bị ảnh hưởng không.
2. **Kiểm tra người ghi:** JULI handler, AccessLogValve, stdout redirection, application appender hoặc collector buffer.
3. **Kiểm tra file handle:** file lớn có còn đang được process ghi không; có file đã xóa nhưng vẫn giữ inode không.
4. **Bảo toàn chứng cứ:** ghi lại timestamp, size, checksum/copy các log quan trọng theo policy trước khi thay đổi.
5. **Giảm log storm có kiểm soát:** nếu debug bật nhầm, đưa logger về mức hợp lý; không vô hiệu security audit.
6. **Dùng cơ chế rotation phù hợp:** tránh rename/truncate ngẫu nhiên trên file đang mở.
7. **Xác minh collector:** đã ship phần log cần thiết chưa, backend có nhận tiếp không.
8. **Áp dụng retention/quota:** xóa đúng lớp dữ liệu được phép và theo thời hạn chính sách.
9. **Theo dõi hồi phục:** free space, error rate, log volume, collector lag, JVM/HTTP health.
10. **Postmortem:** sửa giới hạn dung lượng, cảnh báo, cấu hình logging, pipeline, trách nhiệm quản trị.

Ví dụ các lệnh chỉ để **quan sát** trên Linux:

```bash
df -h /srv/tomcat/logs
du -sh /srv/tomcat/logs
find /srv/tomcat/logs -type f -size +100M -print
lsof +L1
```

`lsof` có thể không có sẵn trên mọi distro; cần quyền phù hợp. Đây không phải chỉ dẫn xóa log hoặc kill process. Khi xử lý production, đừng dùng wildcard `rm -rf` hoặc truncate file không rõ chủ sở hữu.

## 33. Kiểm thử rotation và shipping trên staging

Một bài thực hành kiểm chứng **từ nguồn đến backend**:

### Chuẩn bị

- Tomcat staging với JULI AsyncFileHandler và AccessLogValve đã định cấu hình.
- Một webapp đơn giản có endpoint tạo INFO/WARN/ERROR có kiểm soát, không chứa PII.
- Một collector tail file hoặc journal, output tới log backend thử nghiệm.
- Quyền xem log local, collector metrics, central search và policy retention.
- Không dùng bí mật/credentials production trong dữ liệu test.

### Các bước

1. Ghi nhận `CATALINA_BASE`, cách Tomcat khởi động và nơi từng loại log xuất hiện.
2. Tạo một request hợp lệ có request ID độc nhất; xác nhận access log chứa event tương ứng.
3. Tạo một exception có kiểm soát; xác nhận application/JULI log và multiline parser.
4. Xác minh event đã tới backend cùng service, timestamp, instance và correlation ID.
5. Thử rotation theo cơ chế nguồn trên staging; kiểm tra collector tiếp tục theo file mới.
6. Restart collector trong khi log còn đang được ghi; kiểm tra checkpoint và duplicate.
7. Tạm ngắt output đến backend **chỉ trên staging**; quan sát buffer, retry và phục hồi.
8. Tăng log rate ở mức đã giới hạn; quan sát lag, RAM/disk queue và khả năng drop.
9. Xác minh file hết retention được xóa đúng lớp, log giữ trong central store vẫn tra được theo policy.
10. Thử log chứa tiếng Việt và stack trace nhiều dòng; xác nhận encoding/parsing.
11. Kiểm tra ACL: Tomcat được ghi, collector được đọc, user không được phép bị từ chối.
12. Khôi phục mọi cấu hình/test endpoint và ghi kết quả với log/sample đã che dữ liệu nhạy cảm.

**Kết quả mong đợi:** log sinh ra đúng nguồn, được rotate, tiếp tục được tail, hiển thị ở backend với timestamp/correlation chính xác và không bị mất hàng loạt do rotation/restart trong các tình huống test.

## 34. Checklist vận hành production

- [ ] Đã inventory JULI, AccessLogValve, app logger, stdout/stderr và proxy logs.
- [ ] Biết rõ handler nào ghi file nào và trách nhiệm của từng cơ chế rotate.
- [ ] Không nhầm `catalina.out` với JULI tự xoay vòng.
- [ ] Đã cấu hình `rotatable`/`maxDays` tương thích cho JULI nếu dùng file handler.
- [ ] AccessLogValve có prefix/suffix/date format, retention theo phiên bản phù hợp.
- [ ] Logback/Log4j có rolling policy riêng nếu WAR ghi file.
- [ ] Không để logrotate và logger cùng xoay vòng một file ngoài thiết kế.
- [ ] Nếu dùng `copytruncate`, đã hiểu nguy cơ mất/trùng log.
- [ ] Nếu dùng systemd/container, xác định rõ stdout/stderr được giữ bao lâu.
- [ ] Collector đọc đúng file/journal, có checkpoint bền vững và theo dõi rename/truncate.
- [ ] Có parser cho multiline stack trace và encoding UTF-8.
- [ ] Có service, environment, instance, timestamp và correlation ID phù hợp.
- [ ] Không log access token, password, session cookie hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Xác thực/ủy quyền cho collector và backend, TLS/mTLS khi ship qua mạng.
- [ ] Collector buffer/queue có quota, retry và alert khi backlog lớn.
- [ ] Retention địa phương, hot storage, archive và backup có owner rõ ràng.
- [ ] Có giới hạn dung lượng disk và theo dõi log volume/ingestion lag.
- [ ] Có quy trình xóa/hold dữ liệu tuân thủ chính sách và quyền riêng tư.
- [ ] Theo dõi NTP/timezone, phân biệt event_time với ingest_time.
- [ ] Không giữ raw client-controlled headers không giới hạn trong log.
- [ ] Mỗi Tomcat instance có source identity/prefix/path rõ, tránh trộn file.
- [ ] Đã kiểm thử rotation, collector restart, backend outage và crash trên staging.
- [ ] Có runbook ứng cứu đầy disk, không xóa mù quáng file đang mở.
- [ ] Sau thay đổi logger/collector đã kiểm tra tìm kiếm đầu cuối ở central backend.
- [ ] Đã ghi nhận trade-off giữa giảm dung lượng, độ bền và chi phí log.

**Xoay vòng log giúp kiểm soát file đang ghi; lưu giữ log quyết định dữ liệu còn tồn tại bao lâu; thu gom log đưa dữ liệu từ Tomcat tới nơi có thể truy vấn và kiểm toán.** Đối với Tomcat, phải thiết kế riêng cho JULI, AccessLogValve, framework logger và stdout/stderr, rồi kết nối chúng với collector có checkpoint, buffer, quyền truy cập và retention nhất quán. Một hệ logging vận hành tốt không chỉ “có file log”, mà còn **giữ được dữ liệu cần điều tra, không làm đầy máy chủ, không làm lộ bí mật và chứng minh được sự kiện có thể được tìm thấy sau khi node đã restart hoặc redeploy**.
