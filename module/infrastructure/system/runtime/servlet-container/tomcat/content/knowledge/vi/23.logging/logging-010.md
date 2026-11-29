# Chọn mức log chẩn đoán và kiểm soát chi phí ghi log

Apache Tomcat là nền tảng chạy ứng dụng web Java, quản lý Connector, request thread, Servlet, session, classloader, deployment, JNDI và nhiều thành phần nền. Khi xảy ra lỗi production, log thường là nguồn bằng chứng đầu tiên. Nhưng **log càng nhiều không đồng nghĩa chẩn đoán càng tốt**: bật chi tiết trên toàn bộ Tomcat có thể làm tăng CPU, I/O, áp lực đĩa, lưu lượng chuyển log, hóa đơn lưu trữ và nguy cơ lộ credential. Nếu log được ghi đồng bộ hoặc hệ thống thu thập bị nghẽn, chính hoạt động điều tra còn có thể làm độ trễ ứng dụng tăng.

Bài học thuộc chương **Nhật ký** trong module học kiến trúc và vận hành Apache Tomcat. Trọng tâm là lựa chọn mức log theo câu hỏi chẩn đoán, hiểu JULI và khác biệt giữa log ứng dụng với access log, khoanh vùng logger/handler, kiểm soát vòng đời cấu hình, định lượng chi phí lưu trữ và truyền tải, bảo vệ dữ liệu nhạy cảm, xây quy trình bật log tạm thời và chứng minh hiệu quả qua bài lab trên Tomcat 10.1.

> **Nguyên tắc:** Dùng mức log thấp nhất vẫn trả lời được câu hỏi vận hành. Duy trì ERROR/WARN và sự kiện audit quan trọng, chỉ bật DEBUG/TRACE cho **đúng package, đúng node, đúng thời gian**, có giới hạn dung lượng, người chịu trách nhiệm tắt và kiểm tra tác động đến hiệu năng.

## 1. Ba nguồn log không nên trộn lẫn

Một node Tomcat có thể sinh nhiều loại log với ý nghĩa khác nhau.

| Nhóm | Thành phần sinh | Nội dung thường gặp | Đường cấu hình |
|---|---|---|---|
| **Tomcat internal/container log** | Catalina, Coyote, session manager, deployment, JNDI | Startup, Connector, classloader, lỗi container, stack trace | JULI, `$CATALINA_BASE/conf/logging.properties` |
| **HTTP access log** | `AccessLogValve` hoặc JSON/Extended Access Log Valve | Request, status, thời gian xử lý, bytes, client IP | `server.xml` hoặc Context/Host/Engine Valve |
| **Application log** | Servlet, framework như SLF4J/Logback/Log4j2, thư viện | Lỗi nghiệp vụ, dependency call, retry, trace ID | Cấu hình logger của từng ứng dụng |
| **Console/stdout/stderr** | JVM, Tomcat, thư viện, System.out/err | Thông báo console và một phần log được mirror | Startup script, systemd/container runtime |
| **Edge/proxy log** | Nginx, Apache httpd, ingress, WAF | Public request và upstream status, TLS, routing | Reverse proxy/ingress config |
| **Audit/security event** | Ứng dụng, IAM, WAF, database, control plane | Login failure, đổi quyền, truy cập quản trị | Chính sách audit riêng, hạn chế sampling |

Không xem một dòng HTTP 500 trong access log là tương đương stack trace của lỗi application: access log cho biết **request nào và hậu quả HTTP**, application/container log giải thích **vì sao**.

### 1.1. Luồng thông tin chẩn đoán

~~~mermaid
flowchart TD
    R["HTTP request"] --> P["Reverse proxy / Load balancer"]
    P --> T["Tomcat Connector + Servlet"]
    P --> E["Edge access log"]
    T --> A["Tomcat AccessLogValve"]
    T --> C["JULI internal log"]
    T --> W["Application logger"]
    A --> Q["File / stdout / collector"]
    C --> Q
    W --> Q
    E --> Z["Central log pipeline"]
    Q --> Z
    Z --> I["Index / search / archive / alert"]
~~~

Một dòng log có thể đi tới cả file lẫn console, rồi bị collector thu thập hai lần. Trước khi tăng mức chi tiết, hãy kiểm kê **nguồn phát sinh, đầu ra, đường chuyển và nơi tính phí**.

## 2. Chọn mức log theo ý nghĩa vận hành

Tomcat internal logging mặc định dựa trên JULI và `java.util.logging`, không dùng trực tiếp các tên mức `DEBUG`/`TRACE` như một số framework ứng dụng.

| JULI/JUL | Ý nghĩa điển hình | Cấp ứng dụng gần tương ứng | Dùng khi |
|---|---|---|---|
| `SEVERE` | Lỗi nghiêm trọng | ERROR | Lỗi không xử lý được, startup failure, dependency lỗi nặng |
| `WARNING` | Rủi ro hoặc lỗi có thể phục hồi | WARN | Pool gần cạn, retry bất thường, config không tối ưu |
| `INFO` | Mốc vận hành quan trọng | INFO | Startup/stop, deploy, thay đổi cấu hình, trạng thái tổng quát |
| `CONFIG` | Chi tiết cấu hình khởi tạo | Không có mapping 1:1 | Điều tra config/effective settings |
| `FINE` | Chẩn đoán chi tiết | DEBUG gần đúng | Khoanh vùng một subsystem |
| `FINER` | Chi tiết sâu hơn | DEBUG/TRACE tùy logger | Điều tra luồng xử lý cụ thể |
| `FINEST` | Mức chi tiết rất cao | TRACE gần đúng | Lab/canary thời gian ngắn |
| `ALL` | Cho phép mọi mức | Tương đương không lọc theo level | Handler chuyên dụng khi có giới hạn khác |
| `OFF` | Tắt log của logger/handler đó | OFF | Chỉ với nguồn được chứng minh không cần |

Đây là **quy ước gần đúng**, không có mapping chuẩn 1:1 từ mọi API. Log4j2/Logback có thể dùng `TRACE, DEBUG, INFO, WARN, ERROR`; đừng viết `org.apache.catalina.level=DEBUG` trong JULI rồi kỳ vọng Tomcat hiểu.

### 2.1. Mức baseline khuyến nghị

- **SEVERE/ERROR:** giữ cho lỗi không xử lý được và sự cố quan trọng.
- **WARNING/WARN:** giữ tín hiệu đáng chú ý nhưng tránh một warning lặp hàng triệu lần.
- **INFO:** giữ sự kiện vòng đời, deployment, thay đổi, trạng thái hiếm và metadata an toàn.
- **CONFIG/FINE trở xuống:** tắt ở baseline hoặc chỉ bật chọn lọc cho thành phần đang có incident.
- **Audit/security:** có chính sách riêng dựa trên yêu cầu điều tra và tuân thủ; không tùy tiện giảm như debug thông thường.

Đừng mặc định toàn bộ production phải ở `WARNING` để tiết kiệm: nếu mất các mốc INFO cần thiết, đội vận hành có thể không biết khi nào Context được redeploy hoặc pool được khởi tạo lại.

### 2.2. Mức log không nói lên chất lượng

Một dòng INFO chứa full request body và password **tệ hơn** một dòng FINE chỉ chứa correlation ID và loại lỗi. Chất lượng log cần được đánh giá theo:

1. Có trả lời câu hỏi chẩn đoán không?
2. Có thông tin để correlate với request/deployment không?
3. Có tiết lộ credential hoặc dữ liệu cá nhân không?
4. Có được ghi đúng mức, đúng tần suất không?
5. Có thể tìm kiếm/phân tích với chi phí hợp lý không?
6. Có chính sách lưu và xóa rõ ràng không?

## 3. Kiến trúc JULI của Tomcat

JULI là cơ chế logging container-aware dựa trên `java.util.logging`, có khả năng cấu hình riêng theo classloader của web application. Nó giúp tránh một số va chạm và leak khi nhiều WAR sử dụng logging riêng.

Thông thường:

~~~text
$CATALINA_BASE/
    conf/
        logging.properties      # JULI container/global
    logs/
        catalina.YYYY-MM-DD.log
        localhost.YYYY-MM-DD.log
        manager.YYYY-MM-DD.log
        localhost_access_log.YYYY-MM-DD.txt
        ...
~~~

Tên file thực tế tùy cấu hình và nền tảng. `catalina.out` có thể tồn tại khi khởi chạy bằng shell script trên Unix, trong khi systemd/container thường giữ stdout/stderr ở journal/log driver.

### 3.1. Hai cấp cấu hình JULI

- **Server/container:** `$CATALINA_BASE/conf/logging.properties`.
- **Webapp dùng JUL:** `WEB-INF/classes/logging.properties` của chính WAR nếu cấu hình/classloader tương ứng hỗ trợ.

Một ứng dụng dùng SLF4J/Logback không tự nhận mức log từ `conf/logging.properties`, trừ khi có bridge/adapter được cấu hình rõ. Đừng thay JULI ở cấp container rồi kết luận logging của mọi framework đã đổi.

### 3.2. Các thành phần logger và handler

~~~mermaid
flowchart LR
    S["Source: Catalina component"] --> L["Logger + effective level"]
    L --> H1["Handler A: file + threshold"]
    L --> H2["Handler B: console + threshold"]
    H1 --> D["catalina.*.log"]
    H2 --> O["stdout / catalina.out"]
    D --> C["Collector"]
    O --> C
~~~

- **Logger level** quyết định record có được tạo/cho qua bởi logger theo hierarchy hay không.
- **Handler level** quyết định handler cụ thể có ghi record đó không.
- **Filter** và `useParentHandlers` ảnh hưởng propagation.
- Cùng một event có thể được ghi nhiều lần nếu có nhiều handler hoặc parent propagation không mong đợi.

Muốn thấy `FINE`, mức hiệu lực của logger và handler nhận record đều phải cho phép `FINE`.

## 4. Logger level và handler level: vì sao bật FINE vẫn không thấy?

Giả sử:

~~~properties
org.apache.catalina.session.level = FINE
java.util.logging.ConsoleHandler.level = INFO
~~~

Session logger có thể tạo record `FINE`, nhưng ConsoleHandler ở `INFO` sẽ loại record này. Đây là lỗi cấu hình rất thường gặp.

Ngược lại:

~~~properties
org.apache.catalina.session.level = INFO
java.util.logging.ConsoleHandler.level = ALL
~~~

Handler cho phép mọi mức nhưng logger không phát `FINE` vì effective logger level vẫn `INFO`.

### 4.1. Quy trình xác nhận

1. Xác định package/class logger thực sự phát sự kiện.
2. Kiểm tra logger level hiện tại và logger cha trong hierarchy.
3. Kiểm tra handler nào gắn với logger/cha.
4. Kiểm tra level của từng handler và Filter.
5. Kiểm tra `useParentHandlers` để tránh mất hoặc nhân đôi record.
6. Kiểm tra đúng node, đúng Context, đúng file và collector path.
7. Tạo một sự kiện thử nghiệm an toàn để xác nhận record thực sự đi tới sink.

Không bật `.level=FINEST` toàn JVM chỉ để tìm một logger nhỏ.

## 5. Mẫu cấu hình JULI cho chẩn đoán có phạm vi

Ví dụ về **ý tưởng thêm một handler riêng** cho chẩn đoán session trên Tomcat 10.1. Trước khi sửa, sao lưu nội dung hiện tại và **thêm** handler mới vào danh sách `handlers` có sẵn; không thay nguyên cả file bằng snippet.

~~~properties
# Thêm 5diag... vào danh sách handlers đang tồn tại của file.
# Ví dụ tên handler JULI hợp lệ có prefix bắt đầu bằng chữ số.
handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
           2localhost.org.apache.juli.AsyncFileHandler, \
           5diag.org.apache.juli.AsyncFileHandler, \
           java.util.logging.ConsoleHandler

# Giữ root handlers theo policy hiện có, tránh double logging.
.handlers = 1catalina.org.apache.juli.AsyncFileHandler, \
            java.util.logging.ConsoleHandler

5diag.org.apache.juli.AsyncFileHandler.level = FINE
5diag.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
5diag.org.apache.juli.AsyncFileHandler.prefix = session-diagnostic.
5diag.org.apache.juli.AsyncFileHandler.suffix = .log
5diag.org.apache.juli.AsyncFileHandler.encoding = UTF-8
5diag.org.apache.juli.AsyncFileHandler.maxDays = 2
5diag.org.apache.juli.AsyncFileHandler.rotatable = true

# Chỉ logger/session package cần kiểm tra.
org.apache.catalina.session.level = FINE
org.apache.catalina.session.handlers = 5diag.org.apache.juli.AsyncFileHandler
org.apache.catalina.session.useParentHandlers = false
~~~

**Ý nghĩa:**

- `5diag...` là instance của `AsyncFileHandler`; JULI cho phép tạo nhiều handler cùng class qua tiền tố có chữ số.
- `org.apache.catalina.session.level=FINE` giới hạn phạm vi session package.
- `handlers` và `.handlers` có vai trò khác nhau: danh sách instantiate handler so với handler của root logger; giữ cấu hình còn lại khi merge.
- `useParentHandlers=false` ngăn logger có handler riêng đồng thời phát tiếp tới parent, giúp tránh trùng khi chủ đích là sink độc lập.
- `maxDays=2` chỉ giới hạn bản rotated local của handler này, không thay retention trong kho log tập trung.
- Đoạn mẫu không bảo đảm log có đủ thông tin để phân tích incident nếu logger thực tế nằm ở package khác.

### 5.1. Thay đổi cấu hình JULI khi đang chạy

Không mặc định việc sửa `conf/logging.properties` sẽ được Tomcat đọc lại ngay. Cách khởi động, JULI LogManager và cơ chế quản lý logging quyết định có hỗ trợ thay mức động hay không.

Quy trình an toàn:

1. Test cấu hình trên staging hoặc một canary node.
2. Chọn phương án **restart/rolling restart** nếu không có cơ chế thay mức động được hỗ trợ/kiểm chứng.
3. Bật tạm thời theo kế hoạch có start/end time và rollback.
4. Xác minh handler đang ghi đúng file.
5. Tắt mức chi tiết và kiểm tra record mới không còn xuất hiện.
6. Đừng để trạng thái FINEST còn lại trên tất cả node sau incident.

### 5.2. JULI và framework ứng dụng khác nhau

Nếu lỗi nằm ở `com.example.orders` đang dùng Logback:

~~~text
Tomcat JULI: org.apache.catalina.session.level = FINE
Ứng dụng Logback: logger com.example.orders level=DEBUG
~~~

Phải thay mức ở đúng logging framework/appender. Đừng thêm `com.example.orders.level=FINE` vào global JULI rồi kỳ vọng app Logback đổi level nếu ứng dụng không dùng JULI làm backend.

## 6. AsyncFileHandler, FileHandler và rủi ro hàng đợi

Tomcat cung cấp `org.apache.juli.FileHandler` và `org.apache.juli.AsyncFileHandler`.

| Handler | Đặc điểm | Lưu ý |
|---|---|---|
| JULI `FileHandler` | Ghi file với tùy chọn buffering/rotation | Flush/IO có thể ảnh hưởng thread gọi log |
| JULI `AsyncFileHandler` | Đẩy record qua hàng đợi để thread khác ghi | Queue hữu hạn; khi overload có thể drop/flush theo policy |
| `ConsoleHandler` | Ghi stream console | Có thể bị runtime/journal/collector ghi lại |
| Framework async appender | Do Logback/Log4j2 quản lý | Queue/backpressure/flush khác JULI |
| AccessLogValve | Logic ghi access log độc lập với JULI | Không đổi bằng cách chỉnh JULI log level |

### 6.1. Các giới hạn của AsyncFileHandler

JULI `AsyncFileHandler` có system properties quan trọng:

- `org.apache.juli.AsyncMaxRecordCount`: số record tối đa trong queue (giá trị mặc định được tài liệu API Tomcat 10.1 ghi là 10.000).
- `org.apache.juli.AsyncOverflowDropType`: cách xử lý khi queue đầy, ví dụ drop record hiện tại, drop record cũ hoặc áp dụng chiến lược flush theo implementation.

Đây là **system property**, không phải mọi option đều có thể ghi dưới tên handler trong `logging.properties`. Không tùy tiện thay overflow policy khi chưa hiểu tác động tới latency, mất log và audit.

**Async không đồng nghĩa bền vững:** khi JVM bị kill, disk đầy hoặc queue overflow, record có thể không được ghi/thu thập. Không dùng JULI async debug log làm nguồn duy nhất cho sự kiện audit bắt buộc.

### 6.2. FileHandler buffering và độ trễ

`FileHandler` có `bufferSize`:

- Giá trị âm: handler flush khi ghi, tăng tính sẵn sàng của log nhưng có thể tăng chi phí I/O.
- Giá trị 0: dùng kiểu buffering mặc định của implementation.
- Giá trị dương: thêm bộ đệm có kích thước chỉ định.

Kiểm tra đúng phiên bản Tomcat vì chi tiết implementation và tài liệu API có thể thay đổi. Tăng buffer không tự làm truy vấn hay serialization rẻ hơn; nó chỉ ảnh hưởng một phần chi phí ghi.

### 6.3. Khi nào nên dùng handler riêng?

Dùng sink riêng khi cần:

- Thu log chi tiết một subsystem mà không trộn vào catalina log chung.
- Xóa dữ liệu debug sau thời hạn ngắn.
- Dễ đo kích thước và throughput của chiến dịch điều tra.
- Tránh console mirror làm collector ingest lại cùng bản ghi.
- Định tuyến đến pipeline hạn chế quyền hơn nếu có nguy cơ dữ liệu nhạy cảm.

Nếu sink riêng không có disk quota hoặc cơ chế cleanup, nó vẫn có thể lấp đầy filesystem.

## 7. AccessLogValve: không chịu sự điều khiển của JULI log level

Access log ghi sự kiện HTTP bằng một `Valve` với logic ghi file độc lập. Việc đặt JULI `INFO` hay `WARNING` không làm số dòng access log tự giảm.

### 7.1. Mẫu access log phục vụ vận hành

Fragment `server.xml` đặt trong `Host` thích hợp:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       rotatable="true"
       maxDays="14"
       buffered="true"
       encoding="UTF-8"
       pattern='%a %t "%m %U %H" %s %b %D' />
~~~

Đây là ví dụ minh họa; phải đặt đúng cấp `Engine`, `Host` hoặc `Context` và có chiến lược file naming nếu nhiều Valve.

Trường trong pattern:

| Token | Thông tin | Lưu ý |
|---|---|---|
| `%a` | Remote IP address | Cần xử lý proxy trust để IP đúng |
| `%t` | Thời điểm theo Common Log Format | Có timezone/định dạng riêng |
| `%m` | HTTP method | Giá trị ngắn, hữu ích |
| `%U` | URI path, không bao gồm query string | Path vẫn có thể chứa token/ID |
| `%H` | Protocol | Dễ phân biệt request format |
| `%s` | HTTP status | Dùng cho 4xx/5xx trends |
| `%b` | Bytes response, không tính header, dấu '-' nếu zero | Không phải network billing chính xác |
| `%D` | Thời gian xử lý request **microseconds** | Quy đổi khi phân tích latency |
| `%T` | Thời gian xử lý **seconds** | Đơn vị khác `%D` |
| `%F` | Thời gian đến lúc commit response **milliseconds** | Không đồng nghĩa toàn bộ thời gian request |

Pattern trên bỏ `%r` và `%q` để giảm nguy cơ lưu query chứa token. **Nó không loại bỏ dữ liệu nhạy cảm đã nằm trong URI path**, nên thiết kế URL vẫn phải tránh đưa secret vào path. Với URL có ID cá nhân hoặc resource nhạy cảm, cần policy redaction/route template ở lớp phù hợp.

### 7.2. Tránh pattern combined khi không cần

`pattern="combined"` thường gồm request line và các header `Referer`, `User-Agent`. `Referer` có thể chứa đường dẫn/query nhạy cảm; `%r` chứa request target, có thể gồm query string.

Không mặc định log cả:

~~~text
%r
%q
%{Authorization}i
%{Cookie}i
%{Set-Cookie}o
%S
~~~

Những token/header trên có thể lộ password reset token, bearer token, session ID hoặc dữ liệu cá nhân. `%S` là session ID trong AccessLogValve, không phải status code. Không đưa nó vào baseline logging.

### 7.3. Scope và request bị reject trước Context

AccessLogValve có thể đặt ở Engine, Host hoặc Context. Một số request bị Connector/Mapper xử lý trước khi vào Context (chẳng hạn URI không hợp lệ hoặc redirect tự động); nơi log record được tạo phụ thuộc Tomcat xác định được Context/Host hay không.

Vì vậy, một Context-specific access log không nhất thiết bao quát mọi request bị từ chối từ ngoài. Để điều tra malformed URI, cần xem thêm Host/Engine/edge logs.

## 8. Sampling và conditionIf/conditionUnless của AccessLogValve

Tomcat AccessLogValve hỗ trợ:

- `conditionIf`: chỉ ghi nếu request attribute chỉ định **khác null**.
- `conditionUnless`: ghi trừ khi request attribute chỉ định **khác null**.
- `enabled`: bật/tắt toàn bộ Valve.

Đây là cách thiết kế có chủ đích để phân biệt loại request, nhưng không tự động biết “1% ngẫu nhiên”, latency cao hoặc lỗi nghiệp vụ nếu application không đặt attribute.

### 8.1. Ví dụ bỏ log health probe ở node

Fragment:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       pattern='%a %t "%m %U %H" %s %b %D'
       conditionUnless="skipAccessLog"
       maxDays="14" />
~~~

Filter ở đúng ứng dụng đặt attribute cho health path:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletRequest;

import java.io.IOException;

public final class AccessLogPolicyFilter implements Filter {
    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        HttpServletRequest http = (HttpServletRequest) request;
        String path = http.getRequestURI();
        String health = http.getContextPath() + "/health/ready";

        if (path.equals(health)) {
            request.setAttribute("skipAccessLog", Boolean.TRUE);
        }

        chain.doFilter(request, response);
    }
}
~~~

Filter cần mapping đúng (`/health/ready`) và chỉ phù hợp với yêu cầu thực tế. Nếu health endpoint bị lỗi, đoạn code trên **vẫn bỏ log request đó**. Thiết kế nâng cao có thể chỉ bỏ những health request thành công sau khi chain trả về, nhưng cần xét async request/exception. Giữ metric và alert cho health failure dù access log được giảm.

### 8.2. Không sampling nhầm dữ liệu thiết yếu

Nên ưu tiên giữ 100% đối với:

- Login failure, thay đổi quyền, sự kiện quản trị.
- HTTP 5xx và các tình huống đã được đánh giá cần forensic.
- Audit bắt buộc theo chính sách.
- Các request quan trọng cho payment/transaction tracing nếu yêu cầu.
- Signal phục vụ SLO/error budget (metrics nên vẫn đầy đủ).

Có thể sampling có kiểm soát đối với:

- HTTP 2xx lặp lại ở endpoint traffic lớn.
- Request debug mức FINE/TRACE.
- Health checks thường xuyên khi đã có metrics tương đương.
- Log chi tiết body/payload chỉ trong lab sau khi đã sanitize.

**Không nhầm sampling với rate limiting:** sampling giảm log, không giảm traffic hệ thống.

## 9. Chọn logger chẩn đoán theo sự cố

Không bật debug “mọi thứ” vì một lỗi đơn lẻ. Chọn đúng namespace:

| Triệu chứng | Hướng tìm nguồn log | Dữ liệu cần thêm |
|---|---|---|
| Context không start | Catalina deployment, `org.apache.catalina.startup`, app initializer | Startup error, dependency, classpath |
| Connector 400/502 | Coyote, Connector, proxy logs | Request target, protocol, upstream status |
| Session biến mất | Session manager, cookie policy, affinity | Session count, cookie Path, route; không log ID thật |
| Classloader leak sau redeploy | Lifecycle, WebappClassLoader, application threads | Deploy timeline, thread dump, heap metrics |
| JNDI lookup lỗi | Naming, Context resources, JDBC pool | Resource name, root cause |
| Pool exhausted | JDBC pool/DB, application transaction | Active/idle/waiters, borrow timeout |
| Auth/Realm fail | Realm/authenticator, app security | Error category và principal pseudonym |
| Request chậm | Access log `%D`, traces, DB timings | p95/p99, route, dependency latency |
| WAR rollback không hiệu lực | Deployment/Host manager logs | Context version, SHA, node |
| WebSocket handshake fail | Connector, WebSocket, ingress | Status, upgrade headers (đã sanitize) |

Tên category có thể khác giữa phiên bản Tomcat và implementation cụ thể. Hãy dựa vào logger name xuất hiện trong log hoặc tài liệu class/package trước khi cấu hình.

### 9.1. Câu hỏi chẩn đoán phải cụ thể

Thay vì “bật FINEST vì login lỗi”, viết mục tiêu:

> Trong 15 phút, xác định request login trên canary node gặp lỗi ở security constraint, Realm hay JDBC pool; thu category, exception type và correlation ID, không ghi password hoặc full header.

Một mục tiêu cụ thể quyết định level, logger, node và cách phân tích tốt hơn nhiều so với một thay đổi global không có giới hạn.

## 10. Quy trình tăng mức log tạm thời

Mọi thay đổi logging production nên có ticket/runbook với:

| Trường | Ví dụ |
|---|---|
| Incident | `INC-2048` |
| Câu hỏi | “Vì sao session không được tìm thấy sau failover?” |
| Logger/Context | `org.apache.catalina.session` trên canary |
| Level | `FINE` |
| Handler | Dedicated session-diagnostic file |
| Bắt đầu | 14:00 UTC |
| Kết thúc dự kiến | 14:15 UTC |
| Volume budget | Tối đa 2 GiB local cho chiến dịch |
| Chủ sở hữu | On-call SRE |
| Phê duyệt | Incident commander/team policy |
| Điều kiện dừng sớm | Disk free, ingest EPS hoặc p99 vượt ngưỡng |
| Rollback | Restore baseline logging config + restart/change mechanism |

### 10.1. Quy trình vận hành

1. Xác định lỗi cần điều tra và loại log thiếu.
2. Kiểm tra metric, tracing và log hiện có trước khi tăng chi tiết.
3. Ước lượng khối lượng tăng thêm và rủi ro PII.
4. Chọn một node/Context/package hẹp nhất.
5. Tạo config change được review, backup config và kiểm tra syntax.
6. Bật log qua cơ chế được hỗ trợ; nếu cần restart thì canary/rolling.
7. Xác minh bằng một request test an toàn có request ID.
8. Quan sát bytes/s, error rate, CPU, disk, queue, p95/p99.
9. Kết thúc theo deadline hoặc dừng sớm khi vượt budget.
10. Khôi phục baseline và xác nhận giảm volume.
11. Tổng hợp evidence đã redact và đóng quyền truy cập log tạm.
12. Đưa root cause vào metric/test/runbook để lần sau không cần FINEST.

Không có “tạm thời” nếu không có owner, deadline và bước xác minh đã tắt.

## 11. Định lượng sản lượng log từ traffic

Sản lượng raw log hàng ngày có thể ước tính bằng:

\[
V_{\mathrm{day}} = R_{\mathrm{sec}} \times B_{\mathrm{event}} \times 86\,400
\]

Trong đó:

- `R_sec`: số record được ghi mỗi giây.
- `B_event`: số byte trung bình một record, **sau format**.
- `V_day`: bytes log thô mỗi ngày.

Ví dụ ứng dụng có **1.000 request/giây**, mỗi request tạo một access log dài trung bình **400 byte**:

~~~text
1.000 request/s x 400 byte/request = 400.000 byte/s
400.000 x 86.400 s/ngày         = 34.560.000.000 byte/ngày
                                  ~34,56 GB/ngày (đơn vị thập phân)

30 ngày: ~1,04 TB raw access log (chưa tính replication)
~~~

Đây là dữ liệu **giả định để luyện cách tính**, không phải số đo hoặc báo giá của một nền tảng logging.

### 11.1. Nếu bật thêm debug mỗi request

Giả sử tăng thêm **3 dòng** debug, trung bình **700 byte/dòng**:

~~~text
1.000 request/s x 3 dòng x 700 byte = 2.100.000 byte/s
2.100.000 x 86.400 = 181.440.000.000 byte/ngày
                     ~181,44 GB/ngày DEBUG mới

Tổng access + debug ~216 GB/ngày
~~~

Chỉ riêng ba dòng debug ngắn có thể tăng raw volume lên hơn sáu lần baseline. Stack trace, SQL và object serialization có thể dài hơn rất nhiều.

### 11.2. Quy đổi sang số lượng replica

Với 4 node, phải biết con số 1.000 RPS là **tổng cluster** hay **mỗi node**:

- 1.000 RPS tổng được chia cho 4 node: không nhân thêm 4 vào tổng access log đơn giản.
- 1.000 RPS **mỗi node**, 4 node: tổng 4.000 RPS; volume xấp xỉ gấp 4.
- Edge log và Tomcat log cùng request: một request được ghi nhiều tầng; có thể phát sinh nhiều bản copy ở pipeline.
- Có retry nội bộ hoặc health probe: số record thực tế lớn hơn số request người dùng.

Không cộng volume bằng cách nhân số replica một cách mù quáng.

## 12. Chi phí log không chỉ là dung lượng file

Các khoản chi phí có thể phát sinh:

~~~mermaid
flowchart LR
    E["App/container ghi sự kiện"] --> D["Disk / stdout storage"]
    D --> C["Collector read + buffer"]
    C --> N["Network egress / transfer"]
    N --> I["Ingest + parsing/indexing"]
    I --> R["Hot retention/search"]
    R --> A["Cold archive/backup"]
    R --> Q["Query / alert compute"]
~~~

| Thành phần | Cần đo | Rủi ro |
|---|---|---|
| CPU formatting | Time/log, stack trace capture | CPU tăng và p99 chậm |
| JVM allocation | Temporary strings/JSON | GC pressure |
| Disk write | Bytes/s, fsync/flush, inode | Đầy đĩa, I/O contention |
| Async queue | Depth, overflow/loss | Mất log khi overload |
| Collector | Input EPS, CPU/RAM, backpressure | Trễ thu thập, drop |
| Network | Bytes truyền giữa node/collector/cloud | Egress/transfer bill |
| Index/storage | GB ingested, retention, replica | Phí ingest/search/hot tier |
| Query | Scan bytes, aggregation, cardinality | Truy vấn chậm và phí compute |
| Governance | Redaction, audit, legal hold, delete | Chi phí vận hành và rủi ro tuân thủ |

Một số nền tảng tính phí theo raw bytes ingest, một số theo indexed bytes, số sự kiện hoặc tier; compression và replica có thể khác. Không suy chi phí từ kích thước file local khi chưa đọc bảng giá/quy ước đo của nền tảng đích.

### 12.1. Sổ sách theo đơn vị thực

Một bảng vận hành hữu ích:

| Metric | Đơn vị | Nguồn đo |
|---|---|---|
| Tomcat access log bytes | MB/s, GB/day | Filesystem hoặc collector counters |
| JULI/application log bytes | MB/s, GB/day | File size/stdout metrics |
| Log events | EPS | Collector |
| Ingest accepted/dropped | EPS hoặc bytes | Log pipeline |
| Retention hot/cold | Số ngày | Storage policy |
| CPU overhead khi debug | % CPU | Node metrics |
| p95/p99 trước/sau | ms | Metrics tracing |
| Disk free/time to full | GiB và giờ | Host/container FS |
| Cost per service/env | Cost/day | Billing labels/tags |

Cần đo theo **môi trường và service**, không chỉ tổng cluster. Nếu không có thuộc tính owner/service, khó xác định ai đang tạo lượng log lớn nhất.

## 13. Cost guardrail: tính thời gian trước khi đầy đĩa

Ví dụ một node còn trống **20 GiB** và logging đang tăng **8 MiB/s**:

~~~text
20 GiB = 20 x 1024 MiB = 20.480 MiB
20.480 / 8 = 2.560 giây ~42,7 phút
~~~

Tốc độ có thể tăng thêm lúc incident và disk còn phục vụ cả ứng dụng, nên ngưỡng dừng phải có margin; không đợi còn 0 byte.

### 13.1. Guardrail thực tế

- Cảnh báo disk free và dự báo time-to-full.
- Hạn mức dung lượng log local theo phân vùng/volume.
- Retention ngắn cho diagnostic handler.
- Stop condition theo bytes/s, queue overflow hoặc latency.
- Phân tách log volume khỏi filesystem chứa WAR/config nếu kiến trúc cho phép.
- Có route tạm ngừng verbose logging trước khi hệ thống mất khả năng ghi.
- Khi collector lỗi, chiến lược buffer/drop có kiểm soát được ghi rõ.
- Không dùng debug log làm cơ chế audit duy nhất cần bảo đảm giao hàng.

## 14. Rotation và retention của JULI

JULI `FileHandler`/`AsyncFileHandler` hỗ trợ:

| Thuộc tính | Công dụng |
|---|---|
| `directory` | Thư mục chứa file |
| `prefix` và `suffix` | Tên file |
| `rotatable` | Bật/tắt luân chuyển theo ngày |
| `maxDays` | Giới hạn số ngày giữ log đã rotation |
| `encoding` | Character set |
| `formatter` | Cách format record |
| `bufferSize` | Chính sách buffering |
| `level` | Threshold của handler |

Tomcat default `conf/logging.properties` thường cấu hình retention khoảng **90 ngày** cho các handler file mẫu; trong API `FileHandler` bản thân mặc định `maxDays` là `-1` nếu không được đặt. Do đó cần xem **file cấu hình thực tế**, không suy mặc định của file mẫu bằng mặc định của class.

Ví dụ:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.suffix = .log
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 14
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
~~~

Đây là fragment; không thay nguyên file production. `maxDays<=0` trong các handler này có thể có nghĩa giữ log vô thời hạn. Hãy đặt retention theo policy, không mặc định coi 0 là “tắt log”.

### 14.1. Rotation theo ngày không giới hạn kích thước nội ngày

Một file được rotate khi sang ngày mới vẫn có thể tăng hàng chục GB trong một ngày cao điểm. `maxDays` không phải `maxSize`. Cần disk quota, monitor và phương án rotate theo size nếu yêu cầu, với công cụ/tầng phù hợp.

### 14.2. Tránh hai cơ chế rotation xung đột

Nếu Tomcat đã rotate log theo ngày còn `logrotate` cũng rename/copytruncate cùng file, có thể gây:

- Ghi tiếp vào file đã rename.
- Mất một số dòng trong khoảng copy/truncate.
- Trùng file hoặc collision tên.
- Retention không hiệu lực do tên file khác pattern.
- Collector tail sai inode hoặc nhân đôi dữ liệu.

Quyết định rõ **một owner cho rotation của mỗi file**, kiểm thử collector sau rotate, đặc biệt qua midnight.

## 15. AccessLogValve rotation khác JULI handler

AccessLogValve có thuộc tính riêng như `rotatable`, `fileDateFormat`, `maxDays`, `buffered`, `checkExists`, `renameOnRotate`.

Ví dụ:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       fileDateFormat=".yyyy-MM-dd"
       rotatable="true"
       maxDays="7"
       buffered="true"
       pattern='%a %t "%m %U %H" %s %b %D' />
~~~

Các điểm cần lưu ý:

- `maxDays` mặc định của AccessLogValve là `-1` nếu không cấu hình, tức không tự xóa log cũ.
- `rotatable=true` quyết định việc luân chuyển file theo mốc thời gian.
- `buffered=true` có thể giảm overhead ghi.
- Nếu đặt nhiều AccessLogValve trên Engine/Host/Context, phải dùng **file khác tên** để tránh collision/ghi đồng thời không mong muốn.
- Chính sách giữ log local khác với retention ở SIEM/log platform.

### 15.1. Tách access log tại edge và Tomcat

Nếu edge proxy đã có HTTP access log, có thể quyết định Tomcat access log ghi bộ trường tối thiểu cho backend latency/Context. Nhưng không xóa toàn bộ backend visibility trước khi chắc chắn edge log có thể liên kết với request tại Tomcat.

Cần có request/correlation ID và chiến lược deduplication hoặc source labels để tránh một request bị đếm thành nhiều sự kiện độc lập trong dashboard.

## 16. catalina.out, stdout và duplicate ingestion

Khi Tomcat chạy qua startup script trên Unix, console output thường được redirect tới `catalina.out`. JULI default có thể vừa ghi `catalina.*.log` vừa phát ra console. Nếu collector quét cả hai, một record có thể được tính phí hai lần.

Với systemd hoặc container:

- stdout/stderr có thể được journal hoặc container runtime thu thập.
- `catalina.out` có thể không tồn tại, hoặc chỉ tồn tại nếu cách chạy tạo nó.
- Logging driver có rotation/size policy khác JULI.
- Collector không nên đồng thời tail file và stream khi chúng chứa cùng một nguồn log.

### 16.1. Cần kiểm kê trước khi sửa mức log

~~~text
Source JULI
  |--- File handler --> catalina.2026-11-28.log --> file collector
  |--- ConsoleHandler --> stdout / catalina.out --> stream collector
                                                   |
                                                   v
                                              Central logging
~~~

Nếu cả hai đường đều được ingest, giảm một bản copy có thể tiết kiệm nhiều hơn việc giảm vài dòng debug. Nhưng không xóa đường log duy nhất trước khi xác minh khả năng quan sát và yêu cầu incident recovery.

### 16.2. Hạn chế System.out và swallowOutput

`System.out.println` trên hot path:

- Khó chọn mức log theo component.
- Không có structured fields hoặc chuẩn trace ID.
- Không có chính sách sampling riêng.
- Dễ tạo log duplicate hoặc leak dữ liệu nhạy cảm.

Tomcat có thuộc tính `swallowOutput` để chuyển một số stdout/stderr gọi trong request processing vào hệ thống logging, nhưng có hạn chế về thread và framework đã giữ stream reference. Đừng dùng `swallowOutput` làm giải pháp chính thay cho logging API được cấu hình đúng.

## 17. Structured logging và request correlation

Log hữu ích nên cho phép lọc theo:

- Timestamp có timezone rõ (thường UTC).
- Service, environment, node/instance, deployment version.
- Level, component/logger name.
- Event name ổn định, error category, exception class.
- Request ID hoặc trace ID được tạo từ nguồn được tin cậy.
- Route template, HTTP method/status, duration.
- Retry attempt hoặc dependency name nếu cần.
- Không chứa password, token hoặc full payload.

### 17.1. Ví dụ JSON event (không có dữ liệu nhạy cảm)

~~~json
{
  "timestamp": "2026-11-28T14:10:12Z",
  "service": "orders-api",
  "environment": "staging",
  "version": "2.4.0",
  "level": "WARN",
  "event": "jdbc_pool_borrow_slow",
  "logger": "com.example.orders.db",
  "request_id": "req-7f3a",
  "route": "GET /orders/{id}",
  "dependency": "orders-db",
  "wait_ms": 875,
  "threshold_ms": 500
}
~~~

Không đưa `customer_id`, email hoặc full URL làm metric label có cardinality vô hạn. Với yêu cầu điều tra account, dùng pseudonymous identifier/audit store có quyền kiểm soát.

### 17.2. Correlation ID không tự được Tomcat tạo theo business contract

Tomcat access log hỗ trợ pattern ghi request attribute; ứng dụng/framework có thể tạo request ID, nhưng cần đảm bảo:

1. Edge/proxy kiểm soát hoặc xác minh inbound request ID.
2. Nếu không đáng tin, server sinh ID mới (ví dụ UUID ngẫu nhiên).
3. Truyền ID vào logging context và response header có policy.
4. Cleanup MDC/ThreadLocal sau request, kể cả exception.
5. Với async processing, propagate context theo thư viện hỗ trợ.
6. Không log bearer/session token thay cho request ID.

### 17.3. Sử dụng ServletContext.log

Tomcat nhận `jakarta.servlet.ServletContext.log` và route vào logger container. API này không cung cấp nhiều lựa chọn mức log cho application như một framework logging hiện đại. Với nghiệp vụ phức tạp, ưu tiên logger của ứng dụng để có level, structured fields và correlation tốt hơn.

## 18. Hiệu năng: đắt nhất thường là tạo thông điệp, không chỉ ghi file

Ví dụ code Java tạo thông điệp nặng dù `FINE` đang tắt:

~~~java
private static final java.util.logging.Logger LOG =
    java.util.logging.Logger.getLogger("com.example.orders");

public void loadOrders(java.util.List<Order> orders) {
    // KHÔNG NÊN: toString/serialize có thể chạy trước khi lọc level.
    LOG.fine("orders=" + orders);

    // TỐT HƠN: kiểm tra level trước khi xây dữ liệu tốn kém.
    if (LOG.isLoggable(java.util.logging.Level.FINE)) {
        LOG.fine("orders_count=" + orders.size());
    }
}
~~~

Đoạn ví dụ giả định class `Order` có trong ứng dụng. Trong production, không in toàn bộ object chứa dữ liệu cá nhân, kể cả đã kiểm tra level.

### 18.1. Lazy logging và parameterized logging

Một số API hỗ trợ Supplier/parameterized message:

~~~java
LOG.log(java.util.logging.Level.FINE,
        () -> "orders_count=" + orders.size());
~~~

Khi dùng Logback/SLF4J hoặc Log4j2, cú pháp khác. Cần tránh xây JSON, stringify object, lấy stack trace hoặc truy vấn DB phụ chỉ để ghi log debug khi level tắt.

### 18.2. Stack trace là dữ liệu có kích thước lớn

Một exception lặp lại 10.000 lần/phút có thể tạo rất nhiều byte và CPU do stack trace formatting.

Chiến lược:

- Log lỗi ở ranh giới phù hợp, tránh mỗi layer log cùng stack trace một lần rồi rethrow.
- Tách **error category/count metric** khỏi stack trace detail.
- Deduplicate/rate-limit những thông điệp lặp lại, nhưng giữ exemplar đủ để điều tra.
- Không loại bỏ mọi stack trace của lỗi chưa biết.
- Với lỗi security nhạy cảm, không chép payload/credential vào exception message.

## 19. Bảo vệ credential và dữ liệu nhạy cảm

Log có thể trở thành một kho dữ liệu bí mật ngoài ý muốn:

| Dữ liệu | Vì sao nguy hiểm |
|---|---|
| `Authorization: Bearer ...` | Token có thể cấp quyền truy cập |
| `Cookie: JSESSIONID=...` | Session hijacking |
| Reset-password link | Token một lần có thể bị sử dụng |
| Password form body | Lộ plaintext credential |
| JDBC URL có password | Truy cập database |
| OAuth client secret | Chiếm credential ứng dụng |
| Full query string | Có thể chứa access token, email, PII |
| HTTP request/response body | PII, thanh toán, tài liệu nội bộ |
| Heap/thread dump | Có thể chứa nhiều secret đang trong RAM |
| Full exception có user input | Rò dữ liệu qua stack/error message |

### 19.1. Access log cần chú ý nhất ở pattern

Không thêm `%{Authorization}i`, `%{Cookie}i`, `%{Set-Cookie}o` hoặc `%S` để “debug login” trên production. Nếu cần xác minh cơ chế cookie, log **presence/flags/length** dưới dạng đã sanitize, không log giá trị thật.

### 19.2. RequestDumperFilter không nên bật diện rộng

Tomcat có `RequestDumperFilter` dành cho chẩn đoán request/response. Nó có thể ghi tham số request và có side effect liên quan decoding/character encoding. Dùng nó trên production có thể rò password, token hoặc thông tin cá nhân; cũng có thể làm hệ thống nặng.

Nếu cần dùng trong lab, tạo dữ liệu giả, giới hạn endpoint/mạng, điều tra có mục tiêu, loại bỏ Filter khi xong. Với production, ưu tiên instrumentation đã được thiết kế để **redact trước khi ghi**.

### 19.3. Redaction cần thực hiện trước sink

Không coi việc xóa secret tại dashboard là đủ nếu raw token đã nằm trong file/collector/archive. Hãy thiết kế allowlist fields và sanitize ở nguồn; thêm kiểm tra tại collector như lớp phòng vệ phụ.

## 20. Cardinality và chi phí indexing

Dùng full URL, user ID hoặc exception message làm label/tag có thể tạo hàng triệu giá trị khác nhau:

~~~text
route="/orders/10001"
route="/orders/10002"
route="/orders/10003"
...
~~~

Tốt hơn cho metrics và phần lớn dashboard:

~~~text
route="GET /orders/{id}"
status_class="5xx"
error_category="DB_TIMEOUT"
~~~

Chi tiết request cụ thể vẫn có thể giữ trong log/tracing có policy phù hợp và quyền truy cập giới hạn. Đừng biến mọi giá trị từ client thành indexed field.

### 20.1. Khi nào nên giữ raw chi tiết?

- Điều tra incident có phạm vi, thời gian và quyền rõ.
- Audit bắt buộc, đã xác định mục đích pháp lý.
- Sự kiện lỗi hiếm cần stack trace hoặc request metadata an toàn.

Tránh giữ raw query/payload lâu chỉ vì “có thể một ngày cần”. Retention nên được biện minh theo yêu cầu vận hành, bảo mật và chính sách tổ chức.

## 21. Sự khác biệt giữa logging, metrics và tracing

Mỗi loại telemetry giải quyết câu hỏi khác nhau:

| Công cụ | Tối ưu cho | Không nên làm |
|---|---|---|
| **Logs** | Chi tiết sự kiện, exception, lifecycle và forensic | Ghi mọi object/request ở mức TRACE 24/7 |
| **Metrics** | Tỷ lệ lỗi, p95/p99, throughput, saturation | Dùng full URL/user ID làm label |
| **Traces** | Chuỗi các bước qua service/dependency | Bắt mọi span + payload nếu không có cost budget |
| **Profiles** | CPU allocation/lock và code hotspots | Dựa vào stack trace log thay profiler |
| **Audit trail** | Ai làm gì, khi nào, đối tượng nào | Sampling/loại bỏ như debug log thông thường |

Ví dụ: thay vì DEBUG mọi request để tìm vấn đề JDBC, hãy xem trước pool active/idle/waiters và p99. Chỉ khi metrics khoanh vùng được symptom, bật FINE cho logger pool hoặc thêm span có target.

### 21.1. SLO và alert không nên dựa duy nhất vào log

Nếu collector drop log trong incident, cảnh báo chỉ dựa trên số dòng ERROR có thể im lặng sai. Kết hợp error rate metrics, saturation, readiness, resource usage và telemetry pipeline health.

## 22. Thiết kế sampling có trách nhiệm

Có nhiều cách giảm volume:

1. **Level filtering:** chặn record trước khi format.
2. **Logger/package scope:** chỉ nhận sự kiện từ subsystem mục tiêu.
3. **Conditional access log:** bỏ request không đáng chú ý qua request attribute.
4. **Head sampling:** chọn một tỷ lệ trước khi biết kết quả.
5. **Tail/error-aware sampling:** giữ thêm request lỗi/chậm dựa trên outcome.
6. **Deduplication/rate limiting:** giảm log lặp nhưng giữ signal.
7. **Field minimization:** bỏ query/header/body không thiết yếu.
8. **Retention tiering:** hot ngắn, archive nén khi có yêu cầu.

### 22.1. Bảo toàn lỗi và tail events

Nếu sampling ngẫu nhiên 1% access log, các sự cố hiếm có thể biến mất. Nên có thiết kế **giữ 100% lỗi quan trọng** và sự kiện bảo mật phù hợp, giảm phần lớn success traffic, đồng thời giữ metrics toàn bộ.

### 22.2. Phải đo độ lệch do sampling

Sau khi giảm log, không còn được tính “tổng số request” bằng đếm trực tiếp raw access log nếu đã sample. Sử dụng counter metrics hoặc cộng weight có kiểm soát. Không áp dụng tỷ lệ sample uniform nếu policy giữ 100% lỗi và chỉ sample 2xx.

## 23. Điều tra access log theo độ trễ

Với pattern:

~~~xml
pattern='%a %t "%m %U %H" %s %b %D'
~~~

`%D` trả **microseconds**. Ví dụ:

~~~text
198.51.100.10 [28/Nov/2026:15:20:00 +0000] "GET /orders HTTP/1.1" 200 873 183742
~~~

Giá trị cuối `183742` µs xấp xỉ `183,742 ms`. Không đọc nó thành 183.742 giây.

### 23.1. Không đánh đồng server processing time với end-user latency

Thời gian `%D` tại Tomcat không tự bao gồm toàn bộ DNS, TLS client, CDN queue, network, browser rendering hoặc front-end work. Với sendfile/async response, một số giá trị thời gian/bytes có semantics riêng.

Để tìm p99 người dùng, kết hợp edge/ingress telemetry, backend access log, traces và real-user metrics khi có.

### 23.2. Dùng route template và status grouping

Khi phân tích, nhóm theo:

- HTTP method + route pattern.
- Status/status class.
- Node/Context version.
- Thời gian theo phút.
- Dependency error category.

Không nhóm theo mỗi `/orders/{id}` thành hàng triệu URL riêng trong dashboard. Phải tránh việc log query string bằng cách chủ động thiết kế pattern.

## 24. Vận hành log dưới systemd và Kubernetes

### 24.1. systemd

Nếu Tomcat chạy như service, stdout/stderr có thể vào `journald`. Khi đó:

- Xác định Service unit thực sự dùng `StandardOutput`/`StandardError` như thế nào.
- Xác định retention/journal disk quota và forwarder.
- Không coi `$CATALINA_BASE/logs` là nguồn duy nhất.
- Tránh thu thập đồng thời journal và file chứa cùng record.

Không thay startup script trong lúc incident mà chưa hiểu đường log hiện tại; dễ khiến mất evidence.

### 24.2. Kubernetes

Một mô hình phổ biến là ứng dụng ghi stdout/stderr, container runtime/log collector thu thập. Với Tomcat, cần quyết định JULI sẽ ghi console, file, hay cả hai theo policy.

Các rủi ro:

- Container log driver có giới hạn size/rotation riêng.
- File JULI ghi vào container filesystem có thể mất khi Pod bị thay nếu không ship đi.
- Sidecar/DaemonSet có thể double collect nếu quét cả file và stdout.
- Khi rolling deployment, số Pod đồng thời tăng nên total EPS/bytes cũng tăng.
- Disk pressure trên node/container có thể gây eviction.
- Diagnostic log trong Pod đã chết có thể biến mất nếu chưa được ship hoặc không có retention.

Các kiểm soát cần có: node disk metrics, collector health, throughput/lag, buffer policy, log labels và retention hợp lý.

### 24.3. Node/cluster labels

Gắn thêm metadata `environment`, `service`, `namespace`, `pod`, `node`, `release_version` bằng collector/platform khi phù hợp; không để ứng dụng tự log lại mọi metadata trong từng dòng nếu pipeline đã có sẵn và gây phình volume.

## 25. Chẩn đoán khi log “biến mất” hoặc “bị nhân đôi”

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| Đặt FINE mà không thấy record | Handler còn ở INFO | Logger + handler threshold và propagation |
| Chỉ thấy ở catalina.out | ConsoleHandler/stdout route khác file | Startup method và JULI root handlers |
| Cùng một lỗi xuất hiện 2–3 lần | Parent handlers hoặc file+console double ingest | `useParentHandlers`, collector source |
| Access log quá nhiều dù JULI WARN | AccessLogValve độc lập JULI | Valve pattern, condition, traffic |
| Không thấy request 400 bất thường trong Context log | Request bị reject trước Context | Host/Engine/edge access log |
| Không thấy IP browser | Tomcat thấy reverse proxy peer | RemoteIpValve trust + AccessLogValve attributes |
| Logrotate xong collector đọc lại file | Inode/offset state hoặc copytruncate | Collector tail policy và rotate owner |
| Debug làm p99 tăng | Formatting/stack trace/file I/O/queue pressure | CPU, allocation, disk, async depth |
| Disk đầy nhưng maxDays=14 | Một file trong ngày quá lớn hoặc nguồn khác | Per-source bytes/s và rotation config |
| Collector không ingest dù file tăng | Agent lag, parse error, backpressure | Agent health/EPS/dropped metrics |
| SIEM bill tăng mạnh sau deploy | New per-request INFO, JSON lớn, duplicate shipping | Event size × EPS × source |
| Logout/login nghi bị rò | Access log pattern có %r, %q, cookie | Redaction, revoke, retention cleanup |

### 25.1. Đừng quên request attributes khi nằm sau proxy

Khi dùng `RemoteIpValve`, AccessLogValve có `requestAttributesEnabled` để đọc giá trị request attributes được Valve cung cấp. Thứ tự Valve/trust configuration và phiên bản Tomcat quyết định IP/port được báo cáo.

Nếu log vẫn ghi IP proxy, đừng sửa bằng cách ghi thẳng `X-Forwarded-For` chưa xác thực vào access log. Cần xác định trusted proxies và header chuẩn hóa trước.

## 26. Runbook sự cố: vừa đủ log để điều tra

Tình huống giả định: sau khi deploy bản mới, latency p99 của endpoint `GET /orders/{id}` tăng, tỷ lệ 500 không đổi.

### Giai đoạn A — Quan sát baseline

1. Xác định release ID, thời điểm deploy và node bị ảnh hưởng.
2. So sánh metric RPS, p95/p99, CPU, GC, JDBC pool waiters.
3. Đọc access log hiện có theo route/status/thời gian (không full query).
4. Kiểm tra lỗi ở dependency, database và proxy.
5. Xác định khoảng thời gian incident, correlation ID mẫu.

### Giai đoạn B — Tăng chi tiết có giới hạn

1. Chỉ bật FINE cho logging component nghi vấn trên một canary/node.
2. Ghi vào sink có maxDays ngắn, không trộn console để double ingest.
3. Giới hạn 15 phút và budget local bytes/s.
4. Dùng request test cùng workload nhưng không chứa PII/secret.
5. Theo dõi p99/CPU/disk; dừng nếu overhead quá ngưỡng.
6. So sánh evidence và tìm nguyên nhân.

### Giai đoạn C — Tắt và cải thiện hệ thống

1. Khôi phục mức INFO/WARNING baseline.
2. Xác minh bytes/s giảm và không còn FINE.
3. Cất evidence đã redact theo retention phù hợp.
4. Tạo metric/trace/bài test để phát hiện lần sau với ít log hơn.
5. Viết post-incident note: giả thuyết nào đúng, chi phí và lợi ích của verbose logging.

### 26.1. Khi log pipeline đang lỗi

Nếu collector đang quá tải, **đừng tăng logging toàn cluster** để chẩn đoán nó. Dùng metrics của collector, disk, network và sample nhỏ cục bộ đã bảo vệ. Khôi phục luồng ingestion trước khi tạo thêm record.

## 27. Bài lab: đo chi phí của ba mức log

Lab dùng Tomcat 10.1 + Java 17/21, một webapp thử nghiệm và một endpoint có request ID. Không dùng dữ liệu khách hàng hoặc secret thật.

### Bước 1. Lập baseline

Ghi:

~~~text
Tomcat version / Java version:
Node / Context / app version:
JULI config / handler destinations:
AccessLogValve pattern:
Có ghi cả file và stdout không:
RPS thử nghiệm:
CPU p95 / p99 latency:
File bytes trước đo:
Collector accepted/dropped bytes:
~~~

### Bước 2. Cấu hình access log tối thiểu

Trong lab, dùng pattern:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       maxDays="7"
       pattern='%a %t "%m %U %H" %s %b %D' />
~~~

Tránh `%r`, `%q` và các header nhạy cảm. Xác minh file có request path/status/duration và không có query token.

### Bước 3. Chạy ba cấu hình với cùng workload

| Lần chạy | Cấu hình | Kỳ vọng |
|---|---|---|
| A | Baseline JULI INFO, access log tối thiểu | Volume thấp hơn, đủ mốc chính |
| B | FINE cho một package + dedicated handler | Volume tăng có kiểm soát, chi tiết hữu ích |
| C | FINEST trên nhiều package **chỉ trong lab** | Volume/cpu có thể tăng mạnh, đánh giá giá trị chẩn đoán |

Giữ RPS và thời lượng đủ tương đương; làm warm-up để tránh nhầm JIT/GC/startup với tác động log level.

### Bước 4. Tạo một Servlet phát log có kiểm soát

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.logging.Level;
import java.util.logging.Logger;

@WebServlet("/lab/log-test")
public final class LogTestServlet extends HttpServlet {
    private static final Logger LOG =
        Logger.getLogger("com.example.lab.logging");

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        LOG.info("lab request received");

        if (LOG.isLoggable(Level.FINE)) {
            LOG.fine("lab processing stage=validation");
        }

        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("ok");
    }
}
~~~

Nếu ứng dụng đang dùng Logback/SLF4J, phải đặt logger level trong cấu hình framework tương ứng; ví dụ trên dùng `java.util.logging` để minh họa.

### Bước 5. Đo throughput và log bytes

Ví dụ các lệnh đo **trong lab**:

~~~bash
# Quan sát tổng dung lượng file.
du -sh "$CATALINA_BASE/logs"

# Quan sát dung lượng từng file (dữ liệu lab, không in nội dung nhạy cảm).
ls -lh "$CATALINA_BASE/logs"

# Chạy request thử vào endpoint lab.
curl --silent --show-error --output /dev/null \
  'http://127.0.0.1:8080/lab/log-test'
~~~

Đối chiếu bytes của mỗi lần chạy. Đừng chỉ dùng `du -sh` nếu thư mục chứa log từ phiên trước; ghi baseline và delta, hoặc dùng log output riêng cho từng case.

### Bước 6. Kiểm tra tác động đến hiệu năng

Thu thập:

- Throughput thực tế và total requests.
- File bytes generated và trung bình bytes/request.
- CPU usage, JVM GC, allocation nếu có.
- p50/p95/p99 response latency.
- Disk write bytes/s và disk free.
- Log collector accepted/dropped EPS.
- Handler/queue overflow nếu có.
- Có bản ghi trùng giữa console và file không.

### Bước 7. Thử conditionUnless

Bật `conditionUnless="skipAccessLog"` cho endpoint health giả và Filter được kiểm soát. Quan sát volume giảm, nhưng xác nhận hệ thống vẫn phát hiện health failure qua metric/alert.

### Bước 8. Kiểm tra retention và cleanup

Xác nhận:

- Handler dùng đúng prefix/dir.
- Rotation không gây conflict với logrotate/collector.
- `maxDays` được hiểu là retention local theo logic implementation, không phải policy SIEM.
- Sau khi tắt FINE, record mới không còn được tạo.
- Không còn file diagnostic chứa dữ liệu nhạy cảm ngoài thời hạn cho phép.

### Bước 9. Bảng báo cáo

| Thí nghiệm | Raw log bytes | Bytes/request | CPU | p99 | Kết luận |
|---|---|---|---|---|---|
| A — INFO | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Baseline |
| B — FINE scope hẹp | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Lợi ích chẩn đoán? |
| C — FINEST lab | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Có xứng chi phí? |
| Access health filtered | Ghi số đo | Ghi số đo | Ghi số đo | Ghi số đo | Metrics thay thế? |

Kết luận phải dựa trên **số đo** chứ không chỉ nhận xét “DEBUG rất nhiều”.

## 28. Checklist production

### Chính sách log level

- [ ] JULI container logging, application logging và access logging được phân biệt.
- [ ] INFO/WARNING/SEVERE baseline đủ cho vận hành và incident detection.
- [ ] FINE/FINER/FINEST chỉ bật theo logger/package/node/time window.
- [ ] Logger level và handler level đều được kiểm tra.
- [ ] Không có `ALL`/`FINEST` trên toàn cluster do quên tắt.
- [ ] Không dùng System.out để thay structured logger trên hot path.
- [ ] Có rollback config và xác nhận effective logging sau thay đổi.

### Chi phí và hiệu năng

- [ ] Có số đo EPS, bytes/event, bytes/day theo service/môi trường.
- [ ] Ước tính peak traffic, rolling replica surge và duplicate shipping.
- [ ] Có ngân sách storage/ingest và cảnh báo bytes/s.
- [ ] Disk free và time-to-full được theo dõi.
- [ ] Async handler/collector có overflow/backpressure policy rõ.
- [ ] Rotation và retention của JULI, AccessLogValve, stdout/container được quản lý độc lập.
- [ ] Không có hai cơ chế rotate cùng file gây lỗi.
- [ ] p95/p99/CPU được đo trước/sau khi tăng logging.

### Bảo mật và dữ liệu

- [ ] Access log không ghi token, password, Authorization, Cookie hoặc session ID.
- [ ] Không ghi full query/body theo mặc định.
- [ ] Có redaction/allowlist tại nguồn và kiểm soát tại collector.
- [ ] Debug log không chứa PII hoặc đối tượng nghiệp vụ nguyên vẹn.
- [ ] Heap dump/stack trace và diagnostic artifact có hạn chế quyền.
- [ ] Sự kiện audit quan trọng có cơ chế giữ riêng, không sample như debug.
- [ ] Retention theo policy, không lưu vô thời hạn vì maxDays không cấu hình.

### Quan sát và troubleshooting

- [ ] Request ID/trace ID được phát sinh và truyền qua các hop tin cậy.
- [ ] Có route template thay cho full URL trong dashboard.
- [ ] Metrics p99/error rate không phụ thuộc 100% vào access log đã sampling.
- [ ] Biết tra edge log khi request bị reject trước Context.
- [ ] Có runbook bật/tắt log diagnostic có deadline.
- [ ] Có lab/benchmark chứng minh lợi ích log so với chi phí.
- [ ] Collector health, ingestion lag và dropped count được cảnh báo.

## 29. Kết quả cần đạt sau bài học

Người học cần có thể:

1. Phân biệt container JULI log, access log và application log trong Tomcat.
2. Đọc `logging.properties`, giải thích logger level, handler level và `useParentHandlers`.
3. Ánh xạ mục tiêu chẩn đoán sang `INFO/CONFIG/FINE/FINER/FINEST` có phạm vi.
4. Thiết lập sink diagnostic riêng và hạn chế retention.
5. Giải thích rủi ro queue overflow của `AsyncFileHandler` và giới hạn của async logging.
6. Dùng `AccessLogValve` với pattern tối thiểu, đúng đơn vị `%D`, không ghi credential.
7. Áp dụng `conditionIf`/`conditionUnless` cho luồng access log phù hợp.
8. Tính raw log bytes/day từ EPS/bytes/event, nhận diện duplicate ingest và chi phí index.
9. Xây quy trình bật log tạm thời có deadline, owner, budget và rollback.
10. Kiểm thử tác động tới throughput/CPU/p99 và kết luận dựa trên bằng chứng.

Điểm cốt lõi: **log là công cụ quan sát có chi phí, không phải kho dữ liệu vô hạn**. Một hệ thống Tomcat vận hành tốt duy trì mức log nền vừa đủ, có telemetry khác để khoanh vùng, chỉ tăng chẩn đoán khi thật sự cần và luôn kiểm soát hiệu năng, chi phí cùng dữ liệu nhạy cảm.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, java.util.logging, classloader configuration, handler, access vs console.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): AccessLogValve, pattern tokens, conditionIf/conditionUnless, buffering và retention.
- [Apache Tomcat 10.1 — JULI FileHandler API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/juli/FileHandler.html): file names, buffering, maxDays và rotation.
- [Apache Tomcat 10.1 — JULI AsyncFileHandler API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/juli/AsyncFileHandler.html): queue và overflow system properties.
- [Apache Tomcat 10.1 — System Properties](https://tomcat.apache.org/tomcat-10.1-doc/config/systemprops.html): JULI AsyncFileHandler options ở JVM level.
- [Apache Tomcat 10.1 — Container-Provided Filters](https://tomcat.apache.org/tomcat-10.1-doc/config/filter.html): RequestDumperFilter và cảnh báo logging parameters.
- [Java SE 17 — java.util.logging](https://docs.oracle.com/en/java/javase/17/docs/api/java.logging/java/util/logging/package-summary.html): Logger, Handler, Level và Formatter.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): event logging, data minimization, masking và kiểm soát truy cập log.
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): structured log và correlation metadata.

