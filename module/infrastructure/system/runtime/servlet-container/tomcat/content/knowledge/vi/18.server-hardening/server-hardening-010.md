# Bảo vệ tệp tạm, log và dữ liệu nhạy cảm

Apache Tomcat là servlet container phục vụ ứng dụng web Java. Ngoài Connector, vòng đời Servlet và WAR, một instance còn phải đọc và tạo nhiều file: file tạm khi upload, JSP đã biên dịch, session serialized, log truy cập, log ứng dụng và cấu hình chứa credential. Nếu quyền filesystem quá rộng hoặc ứng dụng ghi dữ liệu nhạy cảm sai chỗ, những file này có thể trở thành nguồn rò rỉ hoặc điểm duy trì tấn công sau khi một ứng dụng bị xâm nhập.

**Bảo vệ file không chỉ là đặt chmod cho một thư mục.** Cần biết dữ liệu nào tồn tại, ai được đọc/ghi, thời gian lưu, nơi backup và đường dẫn nào có thể bị truy cập qua HTTP. Trong Tomcat 11, một thiết kế tốt thường để tiến trình Tomcat **đọc code/config nhưng không tự sửa**, và chỉ cấp quyền ghi cho `logs`, `temp`, `work` và vùng lưu trữ nghiệp vụ thật sự cần thiết.

Bài này tập trung vào bảo vệ tệp tạm, log và secret trong vận hành Tomcat: `CATALINA_HOME`/`CATALINA_BASE`, phân quyền Linux/Windows, systemd/container sandbox, multipart upload, JULI/AccessLogValve, secret ở JNDI/TLS, session/heap dumps, retention, kiểm thử và xử lý sự cố production.

## 1. Mô hình đe dọa

### 1.1. Những rủi ro điển hình

| Rủi ro | Ví dụ | Tác động |
|---|---|---|
| Quyền đọc quá rộng | User OS khác đọc `server.xml`, logs hoặc keystore | Lộ database password/token/PII |
| Quyền ghi quá rộng | Tomcat bị RCE và sửa `webapps` hoặc `conf` | Cấy mã độc, duy trì truy cập |
| Upload path traversal | Filename do client gửi là `../../conf/server.xml` | Ghi đè file ngoài vùng cho phép |
| Tệp tạm còn sót | Upload bị ngắt hoặc process bị kill | Rò dữ liệu, cạn disk |
| Log chứa secret | Ghi query string, Cookie, Authorization header | Lộ session ID, API token |
| Log tăng không giới hạn | Debug/stack trace liên tục, không retention | Disk full, lỗi upload/ghi log/JSP |
| File dump bị lấy cắp | Heap dump chứa token, session object | Lộ dữ liệu tồn tại trong RAM |
| Backup thiếu kiểm soát | Copy nguyên `CATALINA_BASE` sang bucket public | Nhân bản dữ liệu nhạy cảm |
| Symlink và file race | Directory tạm cho nhiều account ghi | Thoát ra ngoài storage root |
| Dữ liệu serialized bị sửa | File session persistence bị ghi trái phép | Rủi ro mất trạng thái/deserialization |

### 1.2. Phòng thủ nhiều lớp

Một kiến trúc đủ mạnh cần kết hợp:

1. **Service account riêng** cho Tomcat, không chạy root hoặc Administrator.
2. **Least privilege:** tách quyền của runtime khỏi quyền deploy và quản trị.
3. **Không public** file tạm, log, backup, certificate/key hoặc diagnostic.
4. **Input validation:** kiểm soát filename, MIME/content, size, số lượng và path.
5. **Logging an toàn:** chỉ ghi field được phép, redaction trước khi ghi.
6. **Quản lý vòng đời:** retention, cleanup, rotation, backup và revoke.
7. **Giám sát:** free disk, inode, old temp files, log growth và file permissions.
8. **Kiểm thử:** chạy với đúng identity của service account, không chỉ kiểm tra bằng user admin.

Không có một thuộc tính Connector/Context nào thay thế toàn bộ các lớp trên.

## 2. Bản đồ file và thư mục Tomcat

### 2.1. Phân biệt CATALINA_HOME và CATALINA_BASE

- `CATALINA_HOME` trỏ tới bộ cài Tomcat, ví dụ `bin` và `lib` của container.
- `CATALINA_BASE` trỏ tới dữ liệu và cấu hình của một instance: `conf`, `logs`, `temp`, `work` và `webapps`.
- Khi không tách instance riêng, `CATALINA_BASE` thường bằng `CATALINA_HOME`.

Ví dụ trên Linux:

~~~text
/opt/tomcat/                       <- CATALINA_HOME
    bin/
    lib/

/srv/tomcat/base/                  <- CATALINA_BASE
    conf/
    lib/
    webapps/
    logs/
    temp/
    work/
~~~

Tách hai thư mục giúp nâng Tomcat mà không sửa trực tiếp cấu hình instance, đồng thời phân quyền riêng cho từng vùng.

### 2.2. Bảng kiểm soát truy cập

| Vị trí | Nội dung và mức nhạy cảm | Quyền ghi thường cần |
|---|---|---|
| `HOME/bin`, `HOME/lib` | Script/JAR container, quyền cao | Administrator/deployment pipeline |
| `BASE/conf` | `server.xml`, Context, Realm, secret refs | Administrator/config pipeline |
| `BASE/lib` | JAR chung, JDBC driver | Administrator |
| `BASE/webapps` | WAR, exploded application | Deployment pipeline; không nhất thiết runtime |
| `BASE/logs` | JULI, access log, stdout tùy cách chạy | Tomcat/logging agent |
| `BASE/temp` | JVM temp files, multipart upload trong một số trường hợp | Tomcat |
| `BASE/work` | JSP generated code, per-app workDir, file session | Tomcat |
| Vùng upload được duyệt ngoài webroot | Attachment, export, tài liệu | Chỉ service được ủy quyền |
| Directory chứa heap/core dumps | Dữ liệu RAM và diagnostic | Admin/incident response |
| Backup/archive | Bản sao cấu hình, log, dữ liệu | Backup service có quyền hạn chế |

### 2.3. Hai loại thư mục tạm không giống nhau

**JVM temp:** `java.io.tmpdir` thường được Tomcat startup script đặt thành `$CATALINA_BASE/temp`. Một số thao tác multipart hoặc library có thể dùng vị trí này.

**Servlet context tempdir:** `jakarta.servlet.context.tempdir` là attribute kiểu `java.io.File` được ServletContext cung cấp. Tomcat thường tạo nó dưới `$CATALINA_BASE/work` nếu không cấu hình `workDir` cho Context/Host.

~~~java
String jvmTemp = System.getProperty("java.io.tmpdir");

File servletTemp = (File) servletContext.getAttribute(
        "jakarta.servlet.context.tempdir");
~~~

Không giả định hai đường dẫn luôn giống nhau. Với **embedded Tomcat**, các startup script không nhất thiết đã cấu hình `java.io.tmpdir`; chương trình nhúng phải kiểm soát đường dẫn thực tế.

### 2.4. Những file dễ bị bỏ sót

- `SESSIONS.ser` nếu Manager bật session persistence.
- File JSP Java/class Jasper sinh dưới `work`.
- File copy WAR khi Context bật `antiResourceLocking`.
- Log của Logback/Log4j ở đường dẫn ngoài `logs`.
- `catalina.out` hoặc stdout được service manager chuyển thành log.
- File `hs_err_pid*.log`, heap dump, JFR hoặc core dump.
- File export CSV/PDF chưa gửi xong.
- File upload bị bỏ dở do client disconnect.

Hãy kiểm tra nơi file **thực sự được tạo**, thay vì chỉ suy ra từ tên thư mục.

## 3. Tách quyền runtime, deploy và quản trị trên Linux

### 3.1. Vì sao Tomcat không nên chạy root?

Nếu một WAR có lỗi thực thi mã, mã độc có thể sử dụng quyền của tiến trình Tomcat. Chạy bằng root sẽ mở rộng tác động tới cấu hình hệ thống, file của user khác và các service.

Tomcat Security Considerations khuyến nghị account chuyên dụng có quyền tối thiểu. Account này không nên được phép SSH/login từ xa nếu không cần.

### 3.2. Mô hình owner/group

Trong triển khai **tắt autoDeploy và dùng pipeline riêng để phát hành**, có thể áp dụng:

- `HOME`, `BASE/conf`, `BASE/lib`, `BASE/webapps`: owner `root`, group `tomcat`, runtime đọc nhưng không được sửa.
- `BASE/logs`, `BASE/temp`, `BASE/work`: owner `tomcat`, không cấp quyền world.
- File secret: chỉ admin và service cần đọc; không cho account chạy WAR tự thay.
- Data directory nghiệp vụ: tách khỏi `webapps`, có owner/ACL theo service cụ thể.

Nếu tổ chức đang dùng Tomcat Manager hoặc Host `autoDeploy` để triển khai động, không được tự ý khóa quyền ghi appBase khi chưa thay đổi quy trình deploy. Hardening phải phù hợp deployment model.

### 3.3. Lệnh mẫu

Chỉ áp dụng sau khi **xác minh đường dẫn, group và service account** trên staging:

~~~bash
sudo install -d -o tomcat -g tomcat -m 0700 \
  /srv/tomcat/base/logs
sudo install -d -o tomcat -g tomcat -m 0700 \
  /srv/tomcat/base/temp
sudo install -d -o tomcat -g tomcat -m 0700 \
  /srv/tomcat/base/work

sudo chown root:tomcat /srv/tomcat/base/conf
sudo chmod 0750 /srv/tomcat/base/conf

sudo chown root:tomcat /srv/tomcat/base/conf/server.xml
sudo chmod 0640 /srv/tomcat/base/conf/server.xml
~~~

Các lệnh chỉ minh họa **một phần** cấu hình permission. Phải rà soát toàn bộ các file trong `conf`, certificate/private key, thư mục cha, symlink và ACL. Đừng dùng `chmod -R 777` hoặc `chown -R tomcat` lên toàn bộ Tomcat: chúng có thể cho kẻ tấn công đã chiếm quyền runtime sửa code/config.

### 3.4. Umask

`umask` giới hạn quyền được cấp cho file mới. Tomcat 11 documentation ghi startup scripts trên Unix thường đặt `umask 0027`; ví dụ hardening của Apache Tomcat Foundation dùng `007` với mô hình owner/group riêng.

Có thể chọn `UMask=0077` trong systemd nếu chỉ service user cần đọc những file mới. Đây không phải giá trị bắt buộc cho mọi tổ chức: log collector có thể cần ACL đọc. **Quan sát file thực tế sau khi được tạo** thay vì chỉ kiểm tra biến umask.

### 3.5. Kiểm tra quyền theo toàn bộ đường dẫn

~~~bash
namei -l /srv/tomcat/base/conf/server.xml
ls -ld /srv/tomcat/base/{conf,lib,webapps,logs,temp,work}
stat /srv/tomcat/base/conf/server.xml
~~~

Các thư mục cha phải cho service account quyền traverse cần thiết. `ls -l` có thể chưa thể hiện đầy đủ ACL hoặc chính sách bind mount; dùng `getfacl` và kiểm tra effective permissions nếu filesystem hỗ trợ.

## 4. Windows, systemd và container

### 4.1. Windows Service và NTFS ACL

Trên Windows, dùng NTFS ACL thay vì chmod. Nguyên tắc:

- Windows Service chạy dưới account ít quyền, không phải Administrator.
- `conf`, `bin`, `lib`, WAR chỉ cho runtime đọc.
- `logs`, `temp`, `work` và data store thật sự cần ghi.
- Không cấp quyền Modify cho `Everyone` hoặc `Users` trên thư mục Tomcat.
- Kiểm tra quyền kế thừa từ thư mục cha, service identity và file upload directory.

Lệnh chỉ xem:

~~~powershell
icacls "C:\Tomcat\base\conf"
icacls "C:\Tomcat\base\temp"
~~~

Không sửa ACL hàng loạt cho hệ thống thật khi chưa kiểm chứng account và quyền kế thừa.

### 4.2. systemd sandbox

Một số tùy chọn bổ sung có thể dùng trong unit hiện có:

~~~ini
[Service]
User=tomcat
Group=tomcat
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/srv/tomcat/base/logs /srv/tomcat/base/temp /srv/tomcat/base/work
~~~

Đây **không phải unit hoàn chỉnh**. `ProtectSystem=strict` có thể ngăn ứng dụng ghi PID file, tạo dump, cập nhật appBase khi autoDeploy hoặc ghi dữ liệu ở directory khác. Cần bổ sung write paths theo inventory và thử startup/shutdown/redeploy trước khi áp dụng.

`PrivateTmp=true` tách OS `/tmp`/`/var/tmp`, **không tự đặt lại** `java.io.tmpdir` nếu JVM đã cấu hình một path khác.

### 4.3. Tomcat trong container/Kubernetes

Một mô hình container có thể kết hợp:

- Non-root container user.
- Read-only image filesystem.
- Secret mount có kiểm soát quyền và vòng đời.
- Volume writable riêng cho temp/work và dữ liệu được phép.
- Ephemeral storage limit/quota.
- Log đi qua stdout/stderr hoặc collector, có retention rõ ràng.
- Không mount host filesystem, Docker socket hoặc secret store quá rộng.

Nếu đặt `readOnlyRootFilesystem` mà không mount `temp/work` thì JSP, upload hoặc JVM temporary operation có thể thất bại. Container isolation **không** thay việc kiểm tra dữ liệu upload hoặc redaction log.

## 5. File tạm và file copy của web application

### 5.1. Vì sao temp nhạy cảm?

Một file tạm có thể chứa nguyên bản upload PDF, export CSV, ảnh, báo cáo nội bộ, số giấy tờ, token hoặc dữ liệu đã giải mã. Tên file ngẫu nhiên không làm dữ liệu đó an toàn nếu account khác có quyền đọc.

Với Servlet upload, Tomcat có thể dùng `java.io.tmpdir` hoặc một directory được cấu hình qua multipart. Với API của ứng dụng, library có thể dùng `ServletContext.TEMPDIR` hay directory riêng. Phải kiểm tra vị trí thực tế.

### 5.2. antiResourceLocking

Theo Tomcat Security Considerations, nếu bật `antiResourceLocking`, Tomcat có thể copy web application đã unpack vào `java.io.tmpdir`, thường là `CATALINA_BASE/temp` khi chạy qua scripts.

Điều này có thể đưa bản copy của code và resource vào thư mục tạm. Không bật `antiResourceLocking` chỉ để “tăng bảo mật”; nó giải quyết vấn đề resource locking. Nếu thật sự cần, bảo vệ directory tạm bằng permission thích hợp.

### 5.3. Không dùng thư mục temp chia sẻ tùy tiện

Directory staging do nhiều account không liên quan được phép ghi có thể dẫn đến race, symlink substitution hoặc đọc file của nhau. Dùng directory riêng, owner đúng service, quyền chặt và API tạo file random an toàn.

Không đặt temp file dưới `CATALINA_BASE/webapps` để có URL truy cập trực tiếp. Web root không phải kho lưu trữ file chưa được kiểm tra.

## 6. Upload multipart: giới hạn, đặt tên và cleanup

### 6.1. Cấu hình multipart

Ví dụ Jakarta Servlet trên Tomcat 11:

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/upload")
@MultipartConfig(
    location="/srv/tomcat/base/temp/uploads",
    fileSizeThreshold=0,
    maxFileSize=10L * 1024 * 1024,
    maxRequestSize=12L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // doPost minh họa phía dưới.
}
~~~

| Thuộc tính | Công dụng |
|---|---|
| `location` | Nơi container có thể tạo multipart temp files |
| `fileSizeThreshold` | Ngưỡng byte để part nằm trên disk thay vì RAM |
| `maxFileSize` | Kích thước tối đa của một part |
| `maxRequestSize` | Kích thước tối đa toàn multipart request |

Thư mục minh họa là đường dẫn tuyệt đối Linux, cần được admin tạo trước. Proxy và framework có thể có giới hạn request riêng.

### 6.2. Không tin filename từ client

Client có thể gửi:

~~~http
Content-Disposition: form-data; name="file"; filename="../../conf/server.xml"
~~~

`Part.getSubmittedFileName()` là dữ liệu không tin cậy. Không ghép trực tiếp nó vào đường dẫn lưu file. Dùng tên được server tạo (UUID/object ID); filename gốc chỉ là metadata đã kiểm tra và được escape khi hiển thị.

### 6.3. File tạm do ứng dụng tạo và Part nội bộ

Ví dụ phần xử lý trong `UploadServlet`:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

@Override
protected void doPost(HttpServletRequest request,
                      HttpServletResponse response)
        throws IOException, ServletException {

    Part part = request.getPart("file");
    Path staging = Path.of("/srv/tomcat/base/temp/uploads");

    // Staging phải được provision với ACL chặt từ trước.
    Path tmp = Files.createTempFile(staging, "upload-", ".part");

    try {
        try (InputStream in = part.getInputStream();
             OutputStream out = Files.newOutputStream(
                     tmp, StandardOpenOption.TRUNCATE_EXISTING)) {

            in.transferTo(out);
        }

        validateAndStoreApprovedUpload(tmp);
        response.setStatus(HttpServletResponse.SC_CREATED);

    } finally {
        try {
            Files.deleteIfExists(tmp);
        } finally {
            part.delete();
        }
    }
}
~~~

`validateAndStoreApprovedUpload` là phương thức do ứng dụng triển khai, **không phải API Tomcat**. Nó cần xác thực người gọi, kiểm tra loại nội dung thực tế, extension, malware scanning khi thích hợp và chỉ lưu bản hợp lệ trong storage ngoài web root.

Container có thể giữ một bản multipart tạm, còn ứng dụng tạo một bản khác; cleanup cả `Part` và file tự tạo. Nếu JVM crash, `finally` có thể không chạy: cần orphan-cleaner chọn đúng file do ứng dụng sở hữu, đã đủ cũ, không còn request sử dụng.

### 6.4. Vị trí lưu file sau kiểm tra

Tránh:

~~~text
CATALINA_BASE/webapps/ROOT/uploads/file.jsp
~~~

Thay bằng:

~~~text
/srv/tomcat/base/temp/uploads/       <- chưa kiểm tra
/srv/app-data/attachments/           <- đã được duyệt
/srv/tomcat/base/webapps/            <- code, không upload
~~~

Download phải kiểm tra authorization theo user/tenant và trả đúng MIME, `Content-Disposition` cùng `X-Content-Type-Options: nosniff` khi phù hợp.

### 6.5. Hạn mức tổng thể

`maxFileSize` không ngăn hàng nghìn request đồng thời làm đầy ổ. Cần quota/rate limit, concurrency cap, disk/inode monitoring và retention/cleanup. Không xóa toàn bộ `temp` khi Tomcat còn hoạt động.

## 7. Work directory và serialized session

### 7.1. JSP được Jasper biên dịch

`CATALINA_BASE/work` có thể chứa:

~~~text
work/
└── Catalina/
    └── localhost/
        └── shop/
            └── org/apache/jsp/
                ├── index_jsp.java
                └── index_jsp.class
~~~

Đây không phải nội dung web public. Một reverse proxy alias hoặc Context docBase trỏ nhầm vào `work` có thể làm lộ code/resource.

### 7.2. ServletContext tempdir

~~~java
File appTemp = (File) servletContext.getAttribute(
        "jakarta.servlet.context.tempdir");
~~~

Đường dẫn phụ thuộc `workDir` của Context/Host, thường dưới `CATALINA_BASE/work`. Không trả directory listing hoặc absolute path của nó qua endpoint debug công khai.

### 7.3. Session persistence

Khi bật `StandardManager pathname="SESSIONS.ser"`, file serialized có thể nằm trong work directory nếu dùng relative path. Tomcat 11 mô tả mặc định `pathname=null`, tức không mặc định persist session qua restart.

Serialized session **không được mã hóa**. Nó có thể chứa thông tin người dùng, object trong giỏ hàng hoặc dữ liệu riêng. Không cho account không tin cậy sửa file serialized hoặc đọc được backup chứa nó.

### 7.4. Dọn work một cách có kiểm soát

Không xóa JSP-generated files, session file hoặc scratch directory khi request đang chạy. Nếu cần dọn: xác định Context, đánh giá session, dừng/maintenance, giữ evidence nếu cần, chỉ xóa path đã duyệt rồi start và kiểm tra log.

## 8. Những nguồn log trong một Tomcat instance

| Loại | Đơn vị tạo | Dữ liệu thường có |
|---|---|---|
| JULI container logs | Tomcat internal logging | Startup, deploy, Connector failures |
| Access logs | `AccessLogValve` | Request metadata, status, duration |
| Application logs | SLF4J/Logback/Log4j/JUL | Exception, audit/business events |
| stdout/stderr | JVM và libraries | Stack traces, diagnostics |
| Reverse proxy/CDN | Edge/network tier | Public URL, client address |
| JVM dumps | JVM/tooling | Heap, crash, thread data |

### 8.1. JULI không quản lý mọi log

Tomcat nội bộ dùng JULI, thường cấu hình tại `CATALINA_BASE/conf/logging.properties`. JULI có thể ghi `AsyncFileHandler` và `ConsoleHandler` đồng thời. Khi console output bị redirect thành `catalina.out`, một thông điệp có thể bị ghi hai lần.

### 8.2. Access log, catalina.out và application log là riêng biệt

`AccessLogValve` có pattern/rotation riêng. `catalina.out` được tạo bởi startup wrapper hoặc service configuration, không tự chịu `maxDays` của JULI. Systemd/Kubernetes có thể gửi stdout vào journald/container runtime.

Logback/Log4j của WAR cũng có thể ghi ở đường khác ngoài `CATALINA_BASE/logs`. Cần inventory mọi log destination, không chỉ nhìn cấu hình JULI.

## 9. AccessLogValve: tránh ghi token và dữ liệu cá nhân

### 9.1. Full request line có thể làm lộ secret

Ví dụ request:

~~~http
GET /reset-password?token=DEMO_NOT_A_REAL_SECRET HTTP/1.1
~~~

Nếu AccessLogValve ghi `%r` (request line) hoặc `%q` (query string), token có thể đi vào log local, collector, search index và backup. Không chỉ hạn chế quyền log; tốt hơn là **tránh đặt secret trong URL ngay từ thiết kế API**.

Các trường nên tránh hoặc kiểm soát nghiêm ngặt: `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, session ID, OTP/password/reset token, request body và Referer có URL nhạy cảm.

### 9.2. Pattern tối giản

Ví dụ trong `Host` của `server.xml`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       rotatable="true"
       maxDays="14"
       encoding="UTF-8"
       pattern="%a %t &quot;%m %U %H&quot; %s %b %{ms}T" />
~~~

| Ký hiệu | Ý nghĩa |
|---|---|
| `%a` | Remote IP address |
| `%t` | Timestamp |
| `%m` | HTTP method |
| `%U` | URL path, không có query string |
| `%H` | HTTP protocol |
| `%s` | Status code |
| `%b` | Số byte response body, không gồm HTTP headers |
| `%{ms}T` | Thời gian xử lý tính bằng **milliseconds** |

**Chi tiết quan trọng:** Trong Tomcat 11, `%D` là thời gian tính bằng **microseconds**, không phải milliseconds. Ví dụ dùng `%{ms}T` khi cần mili giây.

`%U` không loại bỏ dữ liệu nhạy cảm nằm **trong path**. Nếu endpoint chứa secret ở path segment, cần đổi API hoặc thêm cơ chế log normalization/redaction trước khi ghi.

### 9.3. Các field không nên dùng mặc định

~~~text
%r                    -> full request line
%q                    -> query string
%S                    -> session ID
%{Authorization}i      -> Authorization request header
%{Cookie}i             -> Cookie request header
%{Set-Cookie}o         -> Set-Cookie response header
%{JSESSIONID}c         -> session cookie
~~~

`common` pattern có `%r`; `combined` còn bổ sung Referer và User-Agent. Không mặc định các format này phù hợp với chính sách bảo vệ dữ liệu của mọi ứng dụng.

### 9.4. Reverse proxy và client IP

`%a` có thể ghi IP reverse proxy thay vì IP client tùy topology. Nếu cần client IP, cấu hình `RemoteIpValve` với danh sách proxy đáng tin cậy. Không coi `X-Forwarded-For` do Internet client tự gửi là nguồn xác thực.

IP address có thể được xem là dữ liệu cá nhân; cần retention, quyền xem và masking phù hợp.

## 10. JULI logging.properties, mức log và retention

### 10.1. Cấu hình handler

Trong `CATALINA_BASE/conf/logging.properties`:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 14
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
~~~

Đây chỉ là phần cấu hình một handler đã được khai báo trong `handlers`/`.handlers`, không phải file logging.properties đầy đủ. Mức log còn phụ thuộc logger-specific level.

Theo tài liệu Tomcat 11, JULI file handlers mặc định có retention **90 ngày**; `maxDays ≤ 0` có nghĩa giữ mãi. Giá trị 14 là ví dụ, cần chọn theo chính sách bảo mật và audit.

### 10.2. Hạn chế FINEST và log trùng

`FINE`, `FINER`, `FINEST` có thể hữu ích khi điều tra nhưng tăng disk/CPU và rủi ro in metadata nhạy cảm. Chỉ bật phạm vi hẹp, trong khoảng thời gian rõ ràng rồi tắt.

Nếu đồng thời ghi `AsyncFileHandler` và `ConsoleHandler`, trong một số cách chạy thông điệp có thể xuất hiện thêm ở `catalina.out`. Kiểm tra pipeline để tránh log trùng và retention lệch nhau.

### 10.3. App logger không do JULI quản lý hết

Một WAR dùng Logback/Log4j có thể tạo:

~~~text
/srv/app-data/logs/orders.log
/var/log/orders/application.log
~~~

Cần rà soát file logging config riêng, exception handlers, HTTP client wire logs, database logging và log collector sidecar.

## 11. Redaction: chỉ log trường cần thiết

### 11.1. Ghi sự kiện theo allowlist

Ví dụ `java.util.logging`:

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;

private static final Logger LOGGER =
        Logger.getLogger(OrderServlet.class.getName());

LOGGER.log(Level.INFO,
        "event=order-created requestId={0} result={1}",
        new Object[] { requestId, "SUCCESS" });
~~~

`requestId` phải do ứng dụng tạo hoặc được kiểm soát format và length. Nếu cần user/tenant ID, cân nhắc pseudonymization và retention. Không ghi password, token hay toàn bộ object nhạy cảm.

### 11.2. Những mẫu không an toàn

~~~java
LOGGER.info("Authorization=" +
        request.getHeader("Authorization"));

LOGGER.info("Cookie=" +
        request.getHeader("Cookie"));

LOGGER.info("Full URL=" +
        request.getRequestURL() + "?" + request.getQueryString());
~~~

Ngoài header, một exception có thể chứa connection string hoặc URL với password/query. `LOGGER.log(Level.SEVERE, "Failure", ex)` không tự động che chuỗi nhạy cảm có trong exception message.

### 11.3. Redaction tại nguồn tốt hơn ở collector

Collector có thể mask chuỗi bằng regex nhưng local file, queue hoặc bản sao trước đó có thể đã chứa secret. Regex có thể bỏ sót dữ liệu được encode hoặc format mới.

Ưu tiên **không log secret ngay từ nguồn**, sau đó dùng filter/collector như lớp bổ sung. Test với dữ liệu giả và kiểm tra toàn bộ pipeline, kể cả proxy logs.

### 11.4. Chống log injection

Tên file upload, User-Agent và request fields có thể chứa control characters. Log JSON nên dùng serializer chuẩn để escape và giới hạn độ dài, không ghép chuỗi tùy tiện. AccessLogValve có quy tắc escape theo tài liệu, nhưng không suy ra mọi application logger cũng tự làm như vậy.

## 12. Log rotation, retention và disk capacity

### 12.1. Phân biệt rotation và retention

- Rotation: chuyển file active sang file khác theo thời gian/kích thước.
- Retention: giữ log cũ trong thời gian đã định.
- Archival: chuyển log đã đóng sang kho lưu tập trung.
- Deletion: xóa sau khi đủ thời gian và không còn yêu cầu giữ evidence.

`AccessLogValve` trong Tomcat 11 mặc định `rotatable=true`, nhưng `maxDays=-1` nếu không chỉ định, nghĩa là **không tự xóa log cũ theo tuổi**.

### 12.2. Không có một maxDays cho mọi nguồn

| Log | Cơ chế cần xem |
|---|---|
| AccessLogValve | `rotatable`, `fileDateFormat`, `maxDays` |
| JULI AsyncFileHandler | `maxDays` của handler |
| `catalina.out` | Startup wrapper hoặc OS rotation |
| Application Logback/Log4j | Rolling appender của framework |
| journald/stdout container | Service manager/logging driver |
| Reverse proxy/CDN | Chính sách của edge |

Không cấu hình hai cơ chế rotate xung đột trên cùng một file. `copytruncate` trong logrotate có thể bỏ sót dữ liệu giữa copy và truncate; ưu tiên cơ chế rotate/reopen đã được kiểm thử.

### 12.3. Bảo vệ availability

Một log spam có thể làm hết dung lượng của filesystem dùng chung với `temp`/`work`, dẫn tới lỗi upload/JSP và thất bại khi ghi log.

Theo dõi disk bytes/inodes, log growth, số file tạm, heap dump size và failure counters. Dùng quota/volume riêng khi phù hợp. Không xóa bừa file active đang mở: có thể không giải phóng disk ngay và làm mất evidence.

### 12.4. Privacy và backup

Retention của access, debug, audit và incident log nên khác nhau. Khi đưa vào SaaS/search index, phải kiểm soát region, mã hóa, quyền xem, snapshot/backup và lịch xóa theo policy.

## 13. Secret trong cấu hình, JNDI và TLS

### 13.1. Những nơi có thể chứa credential

- `conf/server.xml`, `context.xml`, Context descriptor.
- `conf/tomcat-users.xml` nếu có tài khoản quản trị.
- `WEB-INF/classes` configuration của framework.
- JNDI datasource, JDBC, message broker credentials.
- Environment variables và JVM system properties.
- TLS keystore, private key và password file.
- CI/CD variables, deployment scripts và backup.

Không commit password/token/private key vào repository hoặc đóng gói bí mật vào WAR public.

### 13.2. Placeholder không phải secret manager

Ví dụ minh họa ý tưởng cấu hình JNDI:

~~~xml
<Context>
    <Resource name="jdbc/AppDB"
              auth="Container"
              type="javax.sql.DataSource"
              username="${db.user}"
              password="${db.password}" />
</Context>
~~~

Snippet này chưa đủ chạy: còn thiếu URL/driver/pool và **cần Tomcat property source/system-property resolver đã cấu hình** để thay placeholder. Không mặc định mọi biến môi trường đều được Tomcat tự đọc và resolve từ XML.

Dùng secret manager hoặc file do hệ thống quản lý với ACL chặt. Tránh truyền password bằng argument `-D...` nếu tool/process listing có thể đọc command line.

### 13.3. Environment variables vẫn có rủi ro

Env có thể tránh commit nhầm nhưng vẫn có thể bị lộ qua process inspection, container metadata, debug dump và log khởi động. Không dump toàn bộ env khi xử lý lỗi.

### 13.4. Keystore và rotation

File TLS keystore/truststore, private key, CA certificates và password source cần owner/ACL tối thiểu, bảo vệ backup và có lịch rotate. Mật khẩu keystore **không thay thế quyền file**.

Khi đổi DB secret, session pool hoặc SSL context có thể chưa tự reload. Cần quy trình overlap, reload/restart, test connection mới, revoke credential cũ và ghi audit không chứa giá trị secret.

## 14. Heap dump, crash dump và session cũng là dữ liệu nhạy cảm

### 14.1. Heap dump có thể giữ bí mật trong RAM

Một heap dump có thể chứa:

- Password/token trong `String`, `char[]` hoặc cache.
- Nội dung `HttpSession`.
- Một phần request body, file upload hay export.
- JDBC connection parameters.
- Business object có dữ liệu cá nhân.

Heap dump không phải một log bình thường. Nó có thể nhạy cảm **hơn** application log vì phản ánh trạng thái bộ nhớ tại thời điểm thu thập.

### 14.2. Nếu bật OOM heap dump, chọn nơi lưu riêng

Ví dụ tham số JVM:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/srv/tomcat/secure-dumps
~~~

Thư mục `secure-dumps` phải tồn tại, có quyền rất chặt và đủ dung lượng. Một dump có thể lớn hàng gigabyte và làm đầy filesystem nếu không có quota.

Các dạng JFR, core dump, `hs_err_pid*.log` và thread diagnostic cũng cần inventory, kiểm soát quyền và retention. Không upload heap dump lên website phân tích công khai hoặc đính kèm ticket không bảo vệ.

### 14.3. Không tạo endpoint debug public

Không tạo servlet trả về:

- Toàn bộ environment variables hoặc system properties.
- List file ở `conf`/`temp`/`work`.
- Session object graph.
- Keystore paths/passwords.
- Thread/heap data hoặc full stack trace nội bộ.

Tomcat Manager/JMX là bề mặt quản trị có quyền mạnh, phải hạn chế truy cập, TLS, role và network ACL. Chỉ dùng diagnostic khi có mục đích, người chịu trách nhiệm và thời hạn lưu evidence.

### 14.4. Session persistence không phải encryption

File `SESSIONS.ser` được tạo khi StandardManager bật `pathname` có thể chứa dữ liệu nhạy cảm. Cần bảo vệ file, backup và quyền write vì khôi phục Java serialization từ file bị sửa không tin cậy có thể nguy hiểm. Không để user có quyền upload thay thế file serialized session.

## 15. Path traversal, symlink và archive extraction

### 15.1. File path từ request là dữ liệu không tin cậy

Ví dụ input nguy hiểm:

~~~text
../../conf/server.xml
..\..\logs\catalina.log
%2e%2e%2f...
~~~

Không nối input như vậy vào storage root rồi gọi `Files.readAllBytes` hay `Files.copy`. Cần:

1. Dùng storage root lấy từ cấu hình tin cậy.
2. Lưu file bằng object ID/tên do server sinh.
3. Sử dụng `Path` và API filesystem thay cho nối chuỗi thủ công.
4. Kiểm tra normalized/canonical path và symlink policy.
5. Áp dụng ACL để process không thể ghi ngoài vùng được phép.
6. Kiểm tra authorization trên mỗi lần download, không chỉ lúc upload.

Việc kiểm tra một lần rồi mở path ở thao tác sau có thể gặp race trên thư mục cho account khác ghi. Hãy hạn chế quyền directory ngay từ hệ điều hành, không chỉ kiểm tra string.

### 15.2. Zip Slip và compression bomb

Khi ứng dụng giải nén ZIP/TAR, archive entry có thể có tên `../conf/...` hoặc absolute path. Phải xác minh từng entry vẫn nằm trong extraction root, từ chối symlink/hardlink ngoài policy, giới hạn số entry, tổng byte **sau giải nén**, depth và thời gian xử lý.

Một file ZIP nhỏ có thể nở thành lượng dữ liệu rất lớn. `maxRequestSize` không đủ để chống disk exhaustion do archive expansion.

### 15.3. Không tùy tiện bật allowLinking

Tomcat Resources có thuộc tính `allowLinking`, mặc định là `false`. Tomcat Security Considerations cảnh báo bật giá trị này trên filesystem không phân biệt hoa/thường (như Windows) có thể vô hiệu các biện pháp bảo vệ và dẫn tới truy cập trực tiếp vùng `WEB-INF`.

Không bật `allowLinking=true` chỉ để “cho phép một shortcut” mà chưa phân tích rủi ro. Nếu cần file ngoài docBase, hãy dùng cơ chế mapping tài nguyên có phạm vi, quyền và kiểm thử riêng.

## 16. Cleanup, retention và ứng phó sự cố

### 16.1. Cleanup file tạm phải tôn trọng lifecycle

Một orphan-cleaner cần biết:

- Directory được phép xử lý.
- File prefix/type thuộc ứng dụng.
- Thời gian không được cập nhật trước khi coi là orphan.
- Có process/request đang mở file không.
- Có symlink hoặc mount bất thường không.
- File có đang được giữ làm incident evidence không.

Không chạy lệnh xóa toàn bộ `$CATALINA_BASE/temp` hoặc `work` khi server đang hoạt động. Không xóa `logs` nếu có yêu cầu audit/forensics.

### 16.2. Delete không bảo đảm secure erase

`Files.delete` hoặc `rm` thường xóa directory entry, không bảo đảm byte không thể khôi phục từ SSD, snapshot hoặc backup. Không hứa rằng `shred` có thể chắc chắn xóa dữ liệu trên mọi cloud volume/SSD.

Với dữ liệu nhạy cảm, cần encryption-at-rest, key management, crypto-erasure khi phù hợp, retention và khả năng xóa dữ liệu khỏi backup theo policy.

### 16.3. Khi phát hiện credential lọt vào log

Một runbook tối thiểu:

1. Xác định loại secret, phạm vi leak và nơi lưu bản sao.
2. Ngăn ứng dụng tiếp tục ghi secret.
3. Giới hạn truy cập log/file đã lộ.
4. Revoke/rotate token, password, session hoặc key liên quan.
5. Giữ evidence theo quy trình điều tra.
6. Kiểm tra log collector, backup, CI/CD, ticket và chat có bản copy.
7. Đánh giá người dùng/hệ thống bị ảnh hưởng và nghĩa vụ báo cáo.
8. Bổ sung test redaction và permission để ngăn lặp lại.

**Chỉ xóa log mà không revoke secret đã lộ là chưa đủ.**

### 16.4. Backup phải phân loại dữ liệu

Không nhất thiết cần backup nguyên `CATALINA_BASE`. Một thiết kế có thể:

- Backup cấu hình và artifact đã phát hành.
- Backup dữ liệu nghiệp vụ lâu dài.
- Giữ audit log theo retention riêng.
- Loại trừ temp/orphan files không có giá trị khôi phục.
- Cân nhắc có nên lưu session persistence hoặc dumps.
- Mã hóa và giới hạn quyền trên backup/snapshot.

Khi restore, không khôi phục lại credential cũ đã revoke rồi đưa chúng vào môi trường production.

## 17. Giám sát và kiểm tra quyền

### 17.1. Metric nên theo dõi

| Metric | Ý nghĩa |
|---|---|
| Free bytes và filesystem usage | Phát hiện sắp hết dung lượng |
| Free inodes | Phát hiện không thể tạo file dù còn bytes |
| File count và byte ở temp/uploads | Phát hiện orphan hoặc upload flood |
| Oldest temp file age | Đánh giá cleanup |
| Log growth per minute | Phát hiện log spam, debug quá mức |
| Write failures/access denied | Phát hiện sai permission hoặc disk error |
| New heap/core dumps | Có thêm artifact nhạy cảm |
| File mode/owner drift | Phát hiện quyền thay đổi trái phép |
| Credential/certificate expiry | Lên kế hoạch rotate trước hạn |

### 17.2. Lệnh kiểm tra Linux chỉ đọc

~~~bash
ls -ld /srv/tomcat/base/{conf,webapps,logs,temp,work}
stat /srv/tomcat/base/conf/server.xml
namei -l /srv/tomcat/base/conf/server.xml

df -h /srv/tomcat/base
df -i /srv/tomcat/base

du -sh /srv/tomcat/base/logs /srv/tomcat/base/temp
find /srv/tomcat/base/temp -maxdepth 1 -type f -printf '%f\n'
~~~

`find` và `du` trên cây lớn có thể tăng I/O; chạy đúng phạm vi và thời điểm. Không biến lệnh này thành `find ... -delete` nếu chưa có dry-run, tiêu chí ownership/TTL và phê duyệt.

### 17.3. Kiểm tra không truy cập được qua HTTP

Xác minh:

- Không có URL tới `conf/server.xml`, log hoặc heap dump.
- Proxy không alias vào `work/temp/logs`.
- Context `docBase` không trỏ tới `CATALINA_BASE` hoặc thư mục cha chứa secret.
- Directory listing không làm lộ dữ liệu nhạy cảm.
- Download endpoint có authorization và không nhận arbitrary file path.
- `allowLinking` không cho vượt vùng tài nguyên.

Không dùng secret thật làm dữ liệu test; chỉ dùng marker giả trong môi trường kiểm soát.

## 18. Bài thực hành: audit một Tomcat instance

### 18.1. Bối cảnh

Hệ thống giả định có:

~~~text
/opt/tomcat/                    <- CATALINA_HOME
/srv/tomcat/base/               <- CATALINA_BASE
/srv/app-data/attachments/      <- approved uploads
~~~

Ứng dụng `/orders` có JSP, nhận PDF upload, viết access log và dùng JNDI DataSource. Mục tiêu: runtime không sửa WAR/config, account khác không đọc được temp/log/credential.

### 18.2. Bước 1: inventory

Với từng directory, ghi:

~~~text
path:
owner/group:
readers:
writers:
sensitive data types:
retention:
backup:
cleanup owner:
alert threshold:
~~~

Không thay permission khi chưa biết app đang cần quyền ghi ở đâu.

### 18.3. Bước 2: kiểm tra quyền runtime

Dùng `namei -l`, `stat`, `icacls` hoặc công cụ ACL tương ứng. Xác minh:

- Tomcat đọc được cấu hình nhưng không thể tự sửa `server.xml`.
- Không ghi được `lib`/`webapps` nếu deploy qua pipeline riêng.
- Có thể tạo file trong `logs`, `temp`, `work`.
- Các tài khoản không liên quan không đọc được upload staging.
- Log collector chỉ được đọc log cần thiết.

### 18.4. Bước 3: thử query token giả

~~~bash
curl -i \
  'http://localhost:8080/orders/health?test_token=FAKE_TOKEN_ONLY'
~~~

Kiểm tra access log: nếu pattern chỉ dùng `%U` mà không ghi `%q`/`%r`, marker query giả không nên xuất hiện **ở trường request path** của AccessLogValve.

Vẫn phải kiểm tra application log, proxy log và collector, vì các lớp khác có thể ghi query. Không đưa credential thật vào URL hoặc shell history.

### 18.5. Bước 4: upload test

Dùng file không nhạy cảm và kiểm tra:

1. File vượt `maxRequestSize` bị từ chối.
2. Filename có `../` không thể đổi path lưu ngoài staging.
3. File chưa duyệt không có URL public.
4. File đã duyệt lưu bằng ID do server sinh.
5. Validation fail sẽ cleanup temp.
6. Client abort/host crash để lại orphan có chính sách xử lý.
7. Endpoint download yêu cầu authorization.

### 18.6. Bước 5: log và backup

Kiểm tra riêng rotation của AccessLogValve, JULI, `catalina.out`/journald và application logger. So sánh retention và disk alert.

Kiểm chứng secret property source đã resolve đúng mà không in secret ra log. Kiểm tra backup không gom vô tội vạ temp/heap dumps và có thể restore phần cấu hình/dữ liệu cần thiết.

## 19. Troubleshooting thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| `AccessDeniedException` khi upload | ACL/owner sai hoặc systemd sandbox chặn | Service account, staging path, ReadWritePaths |
| JSP không compile | Work directory không writable hoặc full disk | `workDir`, filesystem, inode |
| File tạm tồn tại quá lâu | Cleanup lỗi, client abort, process crash | TTL, owner, orphan cleaner |
| Không có JULI log | Handler/path/quyền/log level sai | logging.properties, startup output |
| `catalina.out` tăng vô hạn | Không có OS rotation | Launcher, systemd/journald policy |
| Access log lộ token | Pattern có `%r`/`%q` hoặc URL path chứa secret | Sửa API, pattern, revoke token |
| Log bị ghi hai bản | ConsoleHandler và file handler | Kiểm tra handler pipeline |
| Không đọc được DB secret | Property source/permission sai | Resolve config, ACL, tránh in giá trị |
| Đổi secret nhưng app vẫn dùng credential cũ | Pool/component chưa reload | Reconnect/restart/rotation runbook |
| Session file chứa PII | Đã bật persistence | Giới hạn file/backup permission |
| Heap dump làm đầy ổ | Dump path chung volume không có quota | Directory riêng, quota và retention |
| URL truy cập được file tạm | Proxy alias/docBase sai, file ở web root | Loại mapping và điều tra leak |
| Runtime sửa được WAR | Service có quyền ghi quá rộng | Tách runtime và deployment account |
| Disk vẫn đầy sau khi xóa log | File descriptor còn mở hoặc snapshot | Kiểm tra handle và rotation |
| Windows chạy được với admin nhưng không với service | NTFS ACL cho account dịch vụ chưa đủ | icacls và effective permissions |

## 20. Checklist production

Trước khi vận hành:

1. Tomcat chạy bằng service account riêng, không phải root/Administrator.
2. Đã xác định đúng `CATALINA_HOME` và `CATALINA_BASE`.
3. Runtime không thể sửa `conf`, `lib`, WAR khi không cần.
4. `logs`, `temp`, `work` có owner/ACL chặt, chỉ cấp write cần thiết.
5. Umask/NTFS ACL/container permissions được kiểm tra bằng account thật.
6. Phân biệt `java.io.tmpdir` với `jakarta.servlet.context.tempdir`.
7. Multipart upload có giới hạn, staging riêng, filename do server sinh.
8. Có xử lý file tạm dở dang và orphan cleaner.
9. File upload chưa duyệt không nằm trong webapps hoặc static public path.
10. Path traversal/symlink/Zip Slip đã được kiểm thử.
11. `allowLinking` không bật ngoài nhu cầu được phê duyệt.
12. Access log không ghi query token, Cookie, Authorization hoặc session ID.
13. App log có redaction/structured logging và giới hạn debug.
14. JULI, access, application, stdout và proxy logs có retention riêng.
15. Có cảnh báo disk/inode/log growth/temp age.
16. Không hard-code credential trong source/WAR hoặc commit vào repo.
17. Secret property resolver/file permission/rotation được kiểm chứng.
18. Keystore/private key/DB credentials có ACL và backup thích hợp.
19. Heap dump, core dump và session files được bảo vệ như dữ liệu nhạy cảm.
20. Backup có encryption, retention và restore test.
21. Cleanup không xóa file request đang chạy hoặc evidence cần giữ.
22. Systemd/container sandbox không vô tình chặn thư mục cần ghi.
23. Có runbook xử lý token leak, disk full và secret compromise.
24. Permission drift và thay đổi deployment được kiểm tra định kỳ.

## 21. Tổng kết

Bảo vệ **tệp tạm, log và dữ liệu nhạy cảm** là kiểm soát vòng đời của dữ liệu, không chỉ chọn một permission bit. `temp` và `work` có thể chứa upload, generated JSP hoặc serialized session; `logs` có thể chứa token/PII nếu app hoặc AccessLogValve cấu hình sai; `conf` và các nguồn secret có thể chứa credential đặc quyền.

Thiết kế production nên tách **quyền đọc code/config** khỏi **quyền ghi runtime**, không public file tạm, không log secret từ đầu, có rotation/retention/cleanup/backup rõ ràng và kiểm chứng trên đúng OS/container identity. Khi phát hiện lộ secret, cần vừa chặn leak tiếp diễn, vừa revoke/rotate dữ liệu xác thực đã bị lộ.

Nguyên tắc cuối cùng: **ít quyền nhất, ít dữ liệu nhạy cảm nhất, retention hợp lý, giám sát liên tục và thử nghiệm các đường thất bại thực tế**.

## Tài liệu tham khảo

- [Apache Tomcat 11.0.29 – Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html): filesystem permissions, umask, temp, upload, antiResourceLocking, allowLinking và dữ liệu nhạy cảm.
- [Apache Tomcat 11.0.29 – Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html): JULI, AsyncFileHandler, ConsoleHandler, log retention và logging.properties.
- [Apache Tomcat 11 – The Valve Component](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): AccessLogValve, patterns %U/%r/%q/%{ms}T, rotation và maxDays.
- [Apache Tomcat 11 – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): workDir, ServletContext tempdir và web resources.
- [Apache Tomcat 11 – Manager Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html): StandardManager persistence, pathname và session handling.
- [Apache Tomcat 11 – JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html): JNDI resource và DB configuration.
- [Apache Tomcat 11 – Introduction](https://tomcat.apache.org/tomcat-11.0-doc/introduction.html): CATALINA_HOME/BASE và thư mục logs/temp/work.
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): multipart, ServletContext tempdir và lifecycle.
- [OWASP Cheat Sheet – File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): kiểm soát tên, loại và vị trí lưu file.
- [OWASP Cheat Sheet – Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh ghi sensitive data và log injection.




