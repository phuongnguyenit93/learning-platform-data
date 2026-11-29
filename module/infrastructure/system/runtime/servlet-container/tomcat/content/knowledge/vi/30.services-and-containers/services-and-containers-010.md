# Thư mục tạm, hệ tệp chỉ đọc và dữ liệu cần ghi

Một ứng dụng Java chạy trên **Apache Tomcat** có thể khởi động bình thường khi lập trình viên dùng máy cá nhân, nhưng thất bại ngay khi đưa vào container có hệ tệp gốc chỉ đọc: Servlet upload báo lỗi tạo file tạm, JSP không biên dịch được, AccessLogValve không ghi log hoặc Tomcat không bung được WAR. Ngược lại, nếu giải quyết bằng cách cho process quyền ghi khắp image hoặc lưu upload của khách hàng ngay trong thư mục webapps, hệ thống sẽ mất đi lợi ích của immutable deployment, thậm chí có nguy cơ lộ dữ liệu và mất file khi Pod bị thay thế.

Bài thuộc chương **Dịch vụ và container** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**: học kiến trúc và vận hành Tomcat như servlet container cho ứng dụng web Java, từ Connector, Servlet, classloader, WAR và session/JNDI đến cấu hình, logging, giám sát và xử lý sự cố production. Chủ đề trực tiếp ở đây là **thiết kế vị trí ghi dữ liệu cho Tomcat trên hệ tệp chỉ đọc**, phân biệt tài nguyên tạm với dữ liệu bền vững, quản lý quyền/giới hạn dung lượng và kiểm chứng trong Docker, Kubernetes hoặc service trên VM.

Các đường dẫn, UID, giá trị quota và manifest đều là ví dụ, không phải cấu hình sẵn dùng cho mọi Tomcat/JDK/image. Tomcat chạy standalone từ script, Tomcat nhúng của Spring Boot và Tomcat trong image tùy biến có thể có đường mặc định khác nhau. **Phải xác minh đường dẫn thực của chính process** trước khi mở quyền hoặc tạo volume.

## 1. Phân loại dữ liệu trước khi tạo thư mục

Quyết định đầu tiên không phải là “mount /tmp ở đâu?” mà là **dữ liệu này thuộc nhóm nào và phải còn tồn tại bao lâu?**

| Nhóm | Ví dụ ở Tomcat hoặc ứng dụng | Cần ghi lúc chạy? | Sau restart/redeploy? |
|---|---|---|---|
| Image/code bất biến | JAR, WAR, WEB-INF/lib, static CSS/JS, cấu hình đã build | Thường **không** | Lấy lại từ image/artifact |
| Dữ liệu work có thể tái tạo | JSP generated classes, cache/tệp trung gian | Có thể có | Có thể tạo lại khi cần |
| Tệp tạm theo request | Multipart spool, file upload đang xử lý, export tạm | Có | Thường xóa; job chưa xong phải phục hồi đúng cách |
| Logs/runtime diagnostics | Access logs file, stack traces, temporary dumps | Tùy logging/diagnostic policy | Nên gửi ra collector hoặc lưu theo retention riêng |
| Dữ liệu nghiệp vụ bền vững | Hồ sơ khách hàng, bản ghi tải lên, đơn hàng, file đã xác nhận | Có | **Phải còn**, không dựa vào container ephemeral layer |
| Secrets/certificates | Keystore, credentials, service account tokens | Thường chỉ đọc | Lấy từ secret manager/volume chuyên dụng |
| Runtime sockets/locks | Unix domain sockets, PID file, lock file nếu app cần | Có thể | Thường không được giữ như persistent user data |
| Session/state ứng dụng | HttpSession, queue checkpoint, trạng thái job | Phụ thuộc kiến trúc | Cần quyết định externalize/replicate khi thay replica |

Một bản PDF **đã được người dùng gửi thành công và phải tải lại tuần sau** là dữ liệu bền vững; file .part dùng để nhận nửa đầu PDF trong một request đang chạy là dữ liệu tạm. Chúng có thể bắt đầu từ cùng một upload nhưng phải đi qua **quy trình xác nhận và chuyển quyền sở hữu dữ liệu** trước khi coi là thành công.

### Ba nguyên tắc bất biến

1. **Image và application binaries là read-only**: bản triển khai nào chạy thì phục vụ nội dung của bản đó.
2. **Chỉ các thư mục thật sự cần ghi mới writable**, có owner, quota, cleanup và retention rõ ràng.
3. **Không dùng temp/work directory làm nơi lưu dữ liệu cần bền vững**, trừ khi có thiết kế và bảo đảm lưu trữ riêng đã được kiểm chứng.

Một lựa chọn cache nhiều dữ liệu vào /tmp có thể phù hợp khi file có thể tái tạo; với dữ liệu đã cam kết cho người dùng, cache tạm **không phải nguồn sự thật**.

## 2. Read-only root filesystem là gì?

Container image thường gồm các layers được xem như nội dung bất biến; container runtime có thể đặt một writable layer trên image để process thay đổi file trong lúc chạy. Khi bật chính sách như **Kubernetes securityContext.readOnlyRootFilesystem: true**, process không được ghi vào phần root filesystem của container theo cơ chế runtime đó. Dù vậy, **một writable volume mount bên trong container vẫn có thể cho phép ghi tại chính mount point**.

~~~mermaid
flowchart TD
    I["Container image: JDK, Tomcat, WAR, config"] --> RO["Read-only root filesystem"]
    RO --> R1["/usr/local/tomcat/conf"]
    RO --> R2["/usr/local/tomcat/webapps"]
    RO --> R3["/app/orders.jar"]
    V["Writable mounts có kiểm soát"] --> T["/tmp hoặc /run/tomcat/tmp: tệp ngắn hạn"]
    V --> W["/run/tomcat/work: JSP/cache tạm"]
    D["Persistent storage / remote storage"] --> P["/data/orders hoặc object storage"]
    S["Read-only Secret volume"] --> C["/run/secrets: credentials/certs"]
~~~

**Read-only root không đồng nghĩa toàn bộ namespace filesystem đều chỉ đọc.** Quyền ghi còn phụ thuộc mount, UID/GID, mode/ACL, SELinux/AppArmor và policy của runtime. Một mount writable có thể bị từ chối vì user không có quyền; ngược lại, cho phép mount nhiều thư mục writable không đồng nghĩa nên mở cả root.

### Vì sao nên bật root chỉ đọc?

- Giảm khả năng ứng dụng hoặc kẻ tấn công sửa binary/config ngay trong container đang chạy.
- Làm lỗi ghi sai chỗ bộc lộ sớm thay vì âm thầm tạo file trong writable image layer.
- Buộc thiết kế rõ ràng những nguồn dữ liệu cần được giữ khi Pod bị thay.
- Tăng tính lặp lại của triển khai và thu hẹp phạm vi dữ liệu phải backup/monitor.

**Không coi đây là sandbox hoàn chỉnh.** Một process bị chiếm quyền vẫn có thể sửa bất kỳ writable mount nào mà account của nó được phép; cần least privilege, không chạy root nếu không cần, bảo vệ secrets, mạng và quyền API.

## 3. Các đường dẫn của Tomcat phải phân biệt

Tomcat truyền thống có **CATALINA_HOME** (nơi cài đặt binary) và **CATALINA_BASE** (không gian của một instance). Với embedded Tomcat hoặc Spring Boot, framework có thể tự chọn base directory, không nhất thiết dựng đủ cấu trúc standalone. Các tên thư mục work, temp, logs là quy ước thường gặp nhưng **đường dẫn cuối cùng phụ thuộc cấu hình đang chạy**.

| Đường dẫn/thuộc tính | Mục đích | Gợi ý với hệ tệp chỉ đọc |
|---|---|---|
| CATALINA_HOME | Binary Tomcat, libraries/scripts | Giữ read-only |
| CATALINA_BASE/conf | Cấu hình instance | Đóng gói hoặc mount read-only |
| CATALINA_BASE/webapps | WAR/exploded apps | Đóng gói read-only nếu không cần dynamic deploy |
| CATALINA_BASE/work | Work files, JSP scratch/compiled output | Writable riêng nếu workload cần |
| CATALINA_BASE/temp hoặc CATALINA_TMPDIR | Tệp tạm theo launcher/config | Chỉ định writable location đúng process |
| CATALINA_BASE/logs | Log file nếu JULI/AccessLogValve ghi file | Mount/log policy riêng hoặc ghi stdout/stderr |
| Context docBase | Nguồn file của web application | Read-only nếu artifact immutable |
| Context workDir | Work của một webapp Context | Writable, riêng theo context/instance |
| java.io.tmpdir | Temp directory mặc định của JVM/Java APIs | Cần chỉ định đường writable từ startup |
| ServletContext.TEMPDIR | Temp directory của webapp theo Servlet API | Kiểm chứng giá trị được container cung cấp |
| Thư mục multipart riêng | Upload tạm chờ xử lý | Writable, có size quota và cleanup |
| Data directory của app | Upload đã xác nhận, checkpoint, file bền vững | PVC/remote object storage/database phù hợp |

Ví dụ một instance chạy WAR đã đóng gói:

~~~text
/opt/tomcat/                 # image; read-only
  bin/
  lib/
  conf/
  webapps/
    orders/
      WEB-INF/
      assets/

/run/tomcat/                 # writable ephemeral mount
  work/
  temp/
  multipart/

/data/orders/                # persistent volume hoặc external storage
  committed-uploads/
~~~

Không có đảm bảo Tomcat tự biến mọi đường ví dụ trong bảng thành cấu trúc trên. Nếu CATALINA_BASE là /opt/tomcat còn work/temp trong image không writable, bạn phải **chuyển cấu hình đường writable** hoặc mount đúng các đường Tomcat thực sự cần. Đổi tên một directory mà không đổi cấu hình sẽ không giải quyết lỗi.

## 4. java.io.tmpdir khác Tomcat workDir và Servlet tempdir

Các thành phần có thể tạo file tạm qua nhiều API:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

// Dùng JVM temp directory mặc định.
Path a = Files.createTempFile("work-", ".tmp");

// Dùng thư mục tạm do ứng dụng chỉ định.
Path explicit = Path.of("/run/tomcat/multipart");
Path b = Files.createTempFile(explicit, "upload-", ".part");
~~~

Lệnh thứ nhất phụ thuộc **temp directory mặc định của JVM** (thường liên quan java.io.tmpdir). Lệnh thứ hai ghi vào vị trí explicit nếu tồn tại và account có quyền ghi; nó không phụ thuộc việc Tomcat có dùng workDir khác hay không.

### Chọn java.io.tmpdir khi khởi động JVM

~~~sh
java -Djava.io.tmpdir=/run/tomcat/temp -jar /app/orders.jar
~~~

Hoặc đặt Java option bằng cấu hình launcher/service phù hợp để nó có hiệu lực **trước khi JVM và các thư viện khởi tạo**. Không dựa vào việc gọi System.setProperty("java.io.tmpdir", ...) giữa lúc ứng dụng đang chạy để bảo đảm mọi Java library sẽ lập tức dùng đường mới; một số runtime/API cache giá trị mặc định từ sớm.

Ví dụ không tự tạo thư mục /run/tomcat/temp. Phải provision/mount đúng directory và permission trước startup. Khi chạy Tomcat bằng catalina.sh, launcher có thể tự gán java.io.tmpdir qua CATALINA_TMPDIR hoặc cấu hình riêng; kiểm tra **JVM options thực** thay vì đặt ba giá trị và đoán thứ tự ưu tiên.

### Temporary directory của web application

Servlet API cung cấp thuộc tính **ServletContext.TEMPDIR** của Context. Ví dụ component có quyền truy cập ServletContext:

~~~java
import jakarta.servlet.ServletContext;
import java.io.File;
import java.nio.file.Path;

File temporaryDirectory = (File)
    servletContext.getAttribute(ServletContext.TEMPDIR);

if (temporaryDirectory == null) {
    throw new IllegalStateException("No servlet temporary directory");
}

Path tempPath = temporaryDirectory.toPath();
~~~

Trong Tomcat 9, namespace Servlet API có thể là javax.servlet thay vì jakarta.servlet. Đường nhận được phải được xác minh có tồn tại, writable, nằm trong nơi được phép và có chính sách dọn dẹp phù hợp. **Đừng mặc định ServletContext.TEMPDIR bằng java.io.tmpdir**, cũng đừng coi nó là nơi lưu file nghiệp vụ sau response.

### Work directory và JSP

Khi dùng JSP, Jasper có thể biên dịch JSP thành Java/classes trong vùng **scratch/work directory**. Nếu vùng này không writable, JSP có thể lỗi ở request đầu tiên hoặc lúc recompilation, dù REST API và static CSS vẫn chạy tốt. Có thể precompile JSP trong build khi phù hợp, nhưng cần kiểm thử cả packaging và runtime work behavior.

Không gộp JSP compilation output, upload tạm và file người dùng thành một thư mục không giới hạn. Mỗi loại có vòng đời và rủi ro khác nhau; cách ly giúp biết đối tượng nào đang chiếm disk/inodes.

## 5. Một đường writable cần có những thuộc tính gì?

Chỉ làm mkdir -p /tmp chưa đủ. Một thư mục runtime writable production cần:

1. **Owner/permission:** đúng user/group của process, không world-writable nếu không cần.
2. **Namespace:** path đúng trong filesystem mà JVM thực sự nhìn thấy, không nhầm đường host.
3. **Quota/capacity:** giới hạn bytes, số file, inodes, memory hoặc ephemeral storage tùy volume.
4. **Lifecycle:** ai tạo, ai dọn, dọn vào lúc nào, có cần giữ sau restart không?
5. **Isolation:** mỗi instance/tenant/job không ghi trùng tên hoặc cùng file tạm.
6. **Security:** path không nhận trực tiếp từ user; tránh symlink, traversal và rò rỉ thông tin.
7. **Monitoring:** disk available, inode available, bytes written, file count và cleanup failures.
8. **Failure handling:** ứng dụng xử lý disk full, permission denied, cancellation và SIGKILL ra sao?

Với Linux, chmod 777 để “fix permissions” thường là hướng sai: nó cho tất cả local users/processes ghi vào directory, có thể tạo symlink hoặc thao tác nguy hiểm nếu process khác cùng namespace. Ưu tiên mount owner/group hoặc ACL tối thiểu; các thư mục chia sẻ hiếm khi cần group/world write và phải được đánh giá riêng.

### Tách riêng theo instance

Không để hai JVM Tomcat dùng chung writable workDir chỉ vì chúng chạy cùng version WAR. Resource caches, JSP-generated files, temp upload và cleanup của một process có thể gây xung đột với process khác. Nếu nhiều Pods dùng shared PVC, chỉ mount cùng dữ liệu **thật sự được thiết kế concurrent/durable**, không chia sẻ một work directory tạm tùy ý.

## 6. Tại sao không ghi trực tiếp vào WAR, webapps hoặc classpath?

Một WAR trong image hoặc JAR nằm trên classpath là **artifact triển khai**, không phải vùng lưu dữ liệu của runtime. Nếu lưu file upload vào thư mục chứa static assets rồi trả URL, bạn phải đối mặt với:

- File không tồn tại sau khi Pod thay image hoặc node bị thay.
- Dữ liệu không đồng bộ giữa replicas.
- Khả năng Servlet/DefaultServlet phục vụ file nhạy cảm trực tiếp.
- Rủi ro overwriting code/config hoặc cache assets sai phiên bản.
- Lỗi permission khi bật read-only root filesystem.
- Rollback image vô tình đổi hoặc làm mất dữ liệu runtime.

Ví dụ một endpoint lưu vào đường getServletContext().getRealPath("/uploads") là thiết kế dễ vỡ. getRealPath có thể trả null khi chạy từ WAR chưa bung, và path nằm trong docBase có thể thay đổi theo deploy. Hãy dùng **private storage** độc lập với webroot, đặt quyền theo đối tượng và chỉ cấp link/stream qua authorization phù hợp.

## 7. Lỗi thực tế nào xảy ra khi directory bị read-only?

Đọc stack trace nguyên nhân gốc và phân biệt **loại thất bại**, không chỉ tìm chuỗi “Permission denied”.

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
|---|---|---|
| Read-only file system / EROFS | Root layer hoặc mount không cho ghi | Mount flags, path thực, readOnlyRootFilesystem |
| Permission denied / AccessDeniedException | UID/GID, ACL hoặc policy hệ thống không phù hợp | id của process, stat, SELinux/AppArmor |
| No space left on device / ENOSPC | Hết dung lượng hoặc inode | df -h, df -i, volume usage |
| Disk quota exceeded / EDQUOT | Quota cho user/group/project/volume bị chạm | Quota metrics/events |
| No such file or directory | Chưa tạo parent directory, path sai, volume mount khác | ls/stat path trong container |
| JSP compile failure | Jasper scratch/work không ghi được | Context workDir, log Jasper, mount |
| Multipart request 500/413 | File spool không ghi được, upload size limit hoặc proxy limit | Multipart configuration, temp dir, error chain |
| Log rotation thất bại | Logs directory read-only hoặc file handle/permission issue | JULI/AccessLogValve config, log collector |
| WAR không deploy hoặc không bung | Host appBase/working directory cần ghi nhưng read-only | Host configuration, unpackWARs, startup logs |
| Pod bị OOMKilled khi dùng /tmp | Temp mount dùng memory-backed emptyDir, tiêu tốn memory budget | cgroup memory events, emptyDir medium |

**HTTP 500 không đủ để kết luận filesystem lỗi**: lỗi database, Servlet exception hoặc timeout cũng có thể có status này. Luôn đọc root cause từ đúng instance, cùng request ID và timestamp.

### Giới hạn khác nhau có thể cùng gây một triệu chứng

Một file upload 100 MiB có thể bị từ chối bởi ingress (HTTP 413), Spring multipart max request size, Servlet multipart config, filesystem quota hoặc ứng dụng business policy. Đổi java.io.tmpdir không giải quyết giới hạn của proxy; tăng proxy body limit không giải quyết disk full. Cần xác định **lớp từ chối đầu tiên**.

## 8. Standalone Tomcat, embedded Tomcat và Spring Boot khác nhau ở đâu?

| Kiểu chạy | Nguồn cấu hình thường gặp | Đường ghi cần xem |
|---|---|---|
| Tomcat standalone từ catalina.sh | CATALINA_BASE/HOME, CATALINA_TMPDIR, server.xml, Context | work, temp, logs, appBase nếu deploy/unpack |
| Embedded Tomcat tự cấu hình Java | Tomcat.setBaseDir, Context.setWorkDir, Servlet mappings | base directory được chọn, Context work/temp, application uploads |
| Spring Boot embedded Tomcat | Spring Boot properties/customizers, JVM options, application code | server.tomcat.basedir nếu hỗ trợ, java.io.tmpdir, multipart.location |
| WAR trên external Tomcat | Standalone settings + webapp Context | ServletContext.TEMPDIR, JSP/work, multipart spool |
| Pod có read-only root | Container securityContext, image, mounts | Mọi path ghi mà ứng dụng và native libraries thực sự dùng |

Trong Spring Boot, property **server.tomcat.basedir** và **spring.servlet.multipart.location** thường được dùng ở những phiên bản hỗ trợ tương ứng. Đừng suy ra rằng đặt server.tomcat.basedir sẽ tự chuyển cả JVM temp, logs của mọi framework, file cache của thư viện và dữ liệu uploads. Mỗi component có cấu hình riêng; phải đo đường ghi thực tế.

Không cần nâng toàn bộ CATALINA_BASE thành một volume writable chỉ vì chỉ một thư mục temp cần ghi. Nhưng nếu Tomcat standalone đang muốn tạo work/log/deploy vào CATALINA_BASE, hãy điều chỉnh từng path hoặc cách đóng gói để **không cần ghi vào phần read-only**.

## 9. Đóng gói WAR/JAR trước khi chạy để giảm nhu cầu ghi

Một image tốt chứa **binary và resource đã được chuẩn bị tại thời điểm build**. Container chỉ ghi vào những đường runtime đã chỉ định, thay vì tự tải dependency hay unpack tùy ý lúc startup.

Hai chiến lược thường gặp:

**A. Tomcat standalone với exploded webapp đã có trong image**

~~~text
/opt/tomcat/
  conf/server.xml
  lib/
  webapps/orders/
    WEB-INF/classes/
    WEB-INF/lib/
    assets/
~~~

Nếu appBase/webapps read-only và ứng dụng không cần auto-deploy, tránh để Tomcat phải giải nén một WAR ngay tại vị trí này lúc startup. Kiểm tra Host attributes như autoDeploy, deployOnStartup và unpackWARs theo phiên bản/cách triển khai. **Không tự tắt tất cả deployment features khi chưa biết app phụ thuộc cách nạp WAR nào**. Ngay cả với exploded resources, JSP hoặc Context vẫn có thể cần writable work/temp.

**B. Spring Boot executable JAR**

~~~text
/app/orders-api.jar      # immutable application artifact
/run/tomcat/             # writable runtime base
/tmp/                    # writable JVM temp, nếu dùng
/data/orders/            # private durable data storage, nếu cần
~~~

Spring Boot quản lý embedded Tomcat qua application configuration; không cần copy app.jar vào CATALINA_BASE/webapps. Một số framework/agent native libraries có thể bung tệp hoặc ghi cache vào temp directory; cần test với **artifact cuối** thay vì chỉ chạy từ IDE.

### Build-time so với runtime

| Công việc | Nên thực hiện ở đâu? | Ngoại lệ |
|---|---|---|
| Download JAR dependencies | Build image/CI | Không nên download mỗi lần Pod start |
| Biên dịch Java/classes | Build/CI | JSP dynamic compilation có thể cần work runtime |
| Xử lý CSS/JS/minify | Build/CI | Dynamic user content khác static assets |
| Ký/xác minh artifact | CI và deployment pipeline | Kiểm tra chữ ký có thể diễn ra ở startup |
| Xác thực cấu hình/mount permissions | Startup/readiness | Không được bỏ qua |
| Tạo file tạm cho request | Runtime directory | Phải có quota và cleanup |
| Lưu dữ liệu khách hàng | Durable storage/database | Không lưu trong image layer |

Khi thay đổi image, đừng coi tệp runtime từng được ghi vào writable layer của container cũ là một phần artifact mới. Khả năng tồn tại sau restart **tùy loại volume và cách container được tạo lại**.

## 10. Ví dụ Docker: root chỉ đọc với thư mục runtime riêng

Giả sử image đã chứa một Spring Boot executable JAR ở /app/orders.jar. Có thể chạy một container thử nghiệm với root read-only và các mounts cho runtime data:

~~~bash
docker run --rm \
  --read-only \
  --user 10001:10001 \
  --tmpfs /tmp:rw,nosuid,nodev,size=128m,mode=1777 \
  --mount type=tmpfs,destination=/run/tomcat,tmpfs-size=268435456 \
  -e JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=/tmp" \
  -e SERVER_TOMCAT_BASEDIR="/run/tomcat" \
  -e SPRING_SERVLET_MULTIPART_LOCATION="/run/tomcat" \
  -p 127.0.0.1:8080:8080 \
  registry.example.com/orders:demo
~~~

**Chỉ là mô hình thí nghiệm**, không phải cấu hình production hoàn chỉnh. Tùy Docker version/OS, cách cấp ownership/mode cho tmpfs mounts và cách xử lý non-root user có thể khác; phải xác minh bằng UID thực trong container. Mount mode=1777 cho /tmp là lựa chọn tương thích với nhiều thư viện nhưng không đồng nghĩa mọi file trong /tmp đều public: temp file vẫn cần mode an toàn, không dùng predictable name.

Trong thực tế, các tùy chọn Docker --tmpfs/--mount có cú pháp và khả năng tương thích cần xác nhận theo version. Nếu quyền ghi tại /run/tomcat không hợp lệ cho UID 10001, cần cấu hình mount ownership/permissions trong môi trường được phép; **không bỏ --read-only hoặc chuyển sang root như giải pháp mặc định**.

Docker chạy standalone có các kiểu mount:

| Mount | Tính chất | Dùng cho |
|---|---|---|
| tmpfs | Memory-backed, không tồn tại như durable volume sau khi container dừng | Temp nhỏ, socket/lock, cache tạm |
| Named/local volume | Dữ liệu được quản lý bên ngoài container writable layer | Storage có nhu cầu giữ lại, có backup/ownership |
| Bind mount | Gắn thư mục host vào container | Khi có quản trị ACL, lifecycle và host coupling rõ |
| Read-only secret/config mount | Nội dung cho ứng dụng đọc | Keystore/config, không dùng làm thư mục temp |

Docker volume không tự đồng nghĩa **durable across hosts**: một local named volume trên host A có thể không có trên host B. Khi lên Kubernetes hoặc nhiều nodes, cần storage class/replication hoặc object storage phù hợp.

## 11. Kubernetes: readOnlyRootFilesystem và emptyDir

Ví dụ Deployment tập trung vào các đường phải ghi của **Spring Boot embedded Tomcat**. Giả định image có process trên port 8080, hỗ trợ chạy UID 10001 và ghi log ra stdout/stderr.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.com/orders-api:1.2.3
          ports:
            - containerPort: 8080
          securityContext:
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-Djava.io.tmpdir=/tmp"
            - name: SERVER_TOMCAT_BASEDIR
              value: "/run/tomcat"
            - name: SPRING_SERVLET_MULTIPART_LOCATION
              value: "/run/tomcat/multipart"
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
              ephemeral-storage: "256Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
              ephemeral-storage: "1Gi"
          volumeMounts:
            - name: jvm-temp
              mountPath: /tmp
            - name: tomcat-runtime
              mountPath: /run/tomcat
            - name: multipart-temp
              mountPath: /run/tomcat/multipart
      volumes:
        - name: jvm-temp
          emptyDir:
            sizeLimit: 128Mi
        - name: tomcat-runtime
          emptyDir:
            sizeLimit: 256Mi
        - name: multipart-temp
          emptyDir:
            sizeLimit: 256Mi
~~~

Manifest minh họa **chưa đầy đủ**: thiếu Service/Ingress, readiness/liveness probes, network policies, app authentication, environment secrets, deployment strategy, tracing và durable data storage. Các giá trị CPU/memory/storage hoàn toàn là ví dụ; workload thực phải sizing dựa trên tải cao điểm.

### Cần kiểm tra năm điều trước khi deploy

1. **Image startup:** lệnh khởi động và Java property được đọc đúng từ environment. Không giả định mọi framework/custom launcher hỗ trợ env properties như ví dụ.
2. **Runtime paths:** /run/tomcat và /run/tomcat/multipart có writable owner/mode phù hợp. Với một số container runtimes, mount semantics/nested mounts cần được thử trên chính cluster.
3. **Java temp:** /tmp tồn tại và writable; JVM sử dụng nó từ startup.
4. **Tomcat/work:** framework thực sự đặt Context workDir trong vùng writable, không còn ghi vào path mặc định khác.
5. **Application dependencies:** image không có thư viện/native agent cố ghi cache dưới /home, /var/cache hoặc thư mục khác read-only.

fsGroup thường được dùng để hỗ trợ quyền group trên các volume types được hỗ trợ, nhưng **không bảo đảm sửa mọi owner/mode trên mọi mount driver hoặc image directory**. Cần xác minh quyền thật, không chạy một init container chmod -R toàn filesystem hoặc cấp quyền root không kiểm soát.

### Vì sao ba emptyDir khác nhau?

Phân tách /tmp, Tomcat work/runtime và multipart staging giúp quan sát dung lượng, giới hạn sự can nhiễu và xác định nơi tăng bytes/inodes. Chúng có thể dùng chung node ephemeral storage, nên các sizeLimit riêng **không thay thế** yêu cầu theo dõi tổng ephemeral-storage của Pod và node.

Nếu muốn gắn persistent volume vào /data/orders, thêm PVC/volume mount riêng và bảo vệ bằng ACL/quyền ứng dụng. Không chuyển multipart-temp thành một PVC **chỉ để tránh mất tệp tạm**, nếu bản chất file phải được xóa sau request; thứ cần giữ là dữ liệu đã được application commit thành công.

## 12. emptyDir dạng disk khác emptyDir dạng Memory

Kubernetes emptyDir thường có vòng đời gắn với **Pod**. Nó có thể tồn tại qua việc restart một container trong cùng Pod, nhưng dữ liệu **mất khi Pod bị xóa/thay bằng Pod mới**. Điều này làm nó phù hợp với work/cache/temp, không phù hợp để bảo đảm lưu hồ sơ lâu dài.

| Tiêu chí | emptyDir mặc định | emptyDir medium: Memory | PVC/remote storage |
|---|---|---|---|
| Nơi chứa | Thường dùng local ephemeral storage của node | tmpfs, memory-backed | Volume/network/object store theo hệ thống |
| Vòng đời khi Pod xóa | Mất | Mất | Có thể giữ theo reclaim policy/storage design |
| Giới hạn chính | Node disk, ephemeral-storage, sizeLimit nếu áp dụng | Memory cgroup và sizeLimit nếu áp dụng | Capacity/quota/IOPS/retention riêng |
| Workload phù hợp | JSP work, upload spool, cache có thể tái tạo | Tệp nhỏ, cần I/O nhanh, chấp nhận áp lực RAM | Hồ sơ đã commit, checkpoint cần phục hồi |
| Rủi ro | Hết node disk/inodes, eviction | Memory pressure/OOMKilled, swap semantics theo node | Latency, lỗi mạng, quyền và concurrency |

Ví dụ dùng memory-backed emptyDir:

~~~yaml
volumes:
  - name: small-temp
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

Đặt medium: Memory cho một upload spool 1 GiB trên Pod memory limit 512 MiB là lựa chọn dễ gây OOM; **tmpfs không biến byte ghi vào file thành bộ nhớ miễn phí**. Tùy kernel/cgroup, memory-backed pages được charge vào memory accounting và tranh ngân sách với heap/native memory của Tomcat. Với upload lớn, disk-backed staging thường hợp lý hơn, miễn có quota và housekeeping.

### sizeLimit không thay toàn bộ capacity management

sizeLimit giới hạn không gian của emptyDir theo cơ chế Kubernetes/kubelet, nhưng không nên xem nó là một **giới hạn duy nhất hoàn hảo**, vì khác biệt filesystem/runtime, cách thực thi quota và điều kiện node. Pod cũng tiêu thụ ephemeral storage qua writable image layer (nếu có), logs và các emptyDir disk-backed. Phải theo dõi cả **Pod/node aggregate** và xử lý eviction.

### Khi nào nên dùng PVC?

Chọn durable storage nếu dữ liệu phải tồn tại qua **Pod recreation, rescheduling hoặc node failure**. Tuy nhiên PVC không tự đồng nghĩa đã có backup/replication, không tự phù hợp multi-writer và không thay chính sách transaction. Cần kiểm tra StorageClass, access mode, reclaim policy, consistency, snapshots, backup, encryption, ownership và thông lượng.

Ví dụ một PVC ReadWriteOnce có thể hỗ trợ một cách truy cập nhất định theo chính sách storage; không mặc định nhiều replica ở hai nodes sẽ cùng ghi an toàn. Với uploads phục vụ nhiều replicas, object storage hoặc service dữ liệu chuyên dụng thường đơn giản hơn việc chia sẻ filesystem nếu workload cho phép.

## 13. Cấu hình Spring Boot và Tomcat multipart tách biệt

Với **Spring Boot dùng embedded Tomcat**, một cấu hình gợi ý khi đã provision ba đường writable:

~~~yaml
server:
  tomcat:
    basedir: /run/tomcat

spring:
  servlet:
    multipart:
      enabled: true
      location: /run/tomcat/multipart
      file-size-threshold: 1MB
      max-file-size: 20MB
      max-request-size: 25MB
~~~

Đây là các property Spring Boot quen thuộc trong những phiên bản hỗ trợ; cần xác nhận đúng nhánh và auto-configuration multipart đang dùng. **Đường location cần tồn tại và có quyền ghi tại thời điểm request được xử lý**. Thư mục dành riêng cho multipart trong ví dụ đã là một volume mount ở Kubernetes; trong môi trường khác phải tạo và cấp quyền phù hợp.

### Vai trò của từng thuộc tính

| Thuộc tính | Ý nghĩa | Không tự kiểm soát |
|---|---|---|
| server.tomcat.basedir | Base directory của embedded Tomcat do Spring Boot quản lý | Mọi filesystem path do thư viện khác chọn |
| spring.servlet.multipart.location | Đường staging cho multipart file items | Storage đích sau khi ứng dụng commit |
| spring.servlet.multipart.file-size-threshold | Ngưỡng bộ nhớ/disk của multipart processing theo resolver | Dung lượng bộ nhớ tổng cả Pod |
| spring.servlet.multipart.max-file-size | Giới hạn kích thước một uploaded file | Proxy upload size hoặc dung lượng /tmp |
| spring.servlet.multipart.max-request-size | Giới hạn tổng multipart request | Filesystem quota hoặc business-level upload quota |

Nếu file-size-threshold quá cao với nhiều uploads đồng thời, application có thể giữ quá nhiều dữ liệu trong RAM/heap và làm tăng GC/memory pressure. Nếu thấp, filesystem nhận nhiều tệp tạm, tăng write I/O/FD và nguy cơ disk full. **Chọn ngưỡng từ phân phối kích thước file và peak concurrency**, không vì một request thử thành công.

### Cấu hình ở Servlet trực tiếp

Với một Servlet sử dụng Jakarta Servlet multipart processing, có thể cấu hình:

~~~java
import jakarta.servlet.MultipartConfigElement;

// Ví dụ: location, maxFileSize, maxRequestSize và fileSizeThreshold.
MultipartConfigElement config = new MultipartConfigElement(
    "/run/tomcat/multipart",
    20L * 1024 * 1024,
    25L * 1024 * 1024,
    1024 * 1024
);

registration.setMultipartConfig(config);
~~~

Đây là đoạn minh họa ở nơi đã có ServletRegistration.Dynamic registration; không phải Java class hoàn chỉnh. Nếu dùng @MultipartConfig, cấu hình qua annotation phải được container xử lý ở lifecycle phù hợp. Với framework có multipart resolver, **đừng cấu hình chồng chéo hai đường mà không biết resolver nào đang được áp dụng**.

### Phân biệt multipart và request body streaming

Một endpoint nhận application/octet-stream qua InputStream trực tiếp hoặc framework khác có thể không dùng Spring multipart location. Một library export PDF, TIFF hoặc nén ZIP có thể tự dùng JVM temp directory. Vì vậy không thể kết luận rằng **mọi file tạm đều nằm ở spring.servlet.multipart.location**. Cần truy nguồn qua code và metrics.

## 14. Dung lượng temp tính theo concurrency, không chỉ maxFileSize

Giả sử một application cho upload tối đa 20 MiB mỗi file và có thể xử lý 40 uploads đồng thời. Riêng phần staging **có thể** cần xấp xỉ:

~~~text
40 uploads × 20 MiB = 800 MiB
~~~

Chưa tính các request có nhiều parts, file export, JSP/work, TLS/network buffers, logging hoặc temp file bị giữ sau lỗi. Ngoài max-file-size, max-request-size và concurrency phải phù hợp **thực tế lưu lượng và khả năng storage**.

Một mô hình budgeting:

~~~text
T_peak_temp ~= N_in_flight_upload × bytes_spooled_per_upload
             + N_export_jobs × bytes_per_export_temp
             + JSP/work/cache footprint
             + cleanup-delay headroom
             + safety margin
~~~

Đây là công thức ước lượng theo thời điểm, không cộng số bytes của tất cả request trong một ngày thành dung lượng phải giữ đồng thời. Hãy đo peak, percentiles, tốc độ dọn file và thời gian giữ temporary data.

### Tại sao request size limit chưa đủ?

- Client có thể gửi nhiều requests hợp lệ cùng lúc.
- Một multipart request có nhiều parts; cần tổng limit.
- Tệp tạm có thể tồn tại thêm trong lúc xử lý hậu kỳ hoặc chờ cleanup.
- Một job export có thể tạo file lớn hơn payload tải xuống sau compression.
- Nếu client disconnect/timeout, cleanup có thể không chạy đúng ở ứng dụng tùy biến.

Giới hạn storage và request cần đi cùng **bounded concurrency**, timeout, quota theo tenant và lựa chọn spool strategy. Không tăng mọi giới hạn khi gặp HTTP 413 mà chưa phân tích loại upload hợp lệ và nhu cầu nghiệp vụ.

## 15. Lưu upload an toàn: từ staging đến dữ liệu bền vững

Một luồng xử lý file upload nên có ranh giới rõ giữa **file tạm** và **file đã cam kết**:

~~~mermaid
flowchart TD
    R["Multipart request đến Tomcat"] --> L["Giới hạn proxy/Servlet và quota"]
    L --> S["Temporary spool: volume ngắn hạn"]
    S --> V["Xác thực quyền, kiểm tra size/type/nội dung"]
    V --> W["Ghi vào private durable staging"]
    W --> C["Tạo record/commit theo giao thức ứng dụng"]
    C --> F["Publish/rename final object và metadata"]
    S --> E["Lỗi/cancel -> cleanup + retry semantics"]
    W --> E
~~~

Với dữ liệu bền vững, một phương án là stream từ MultipartFile sang **private staging trên chính durable filesystem** rồi rename atomically trong cùng filesystem nếu nó hỗ trợ. Không dùng một lệnh move giữa emptyDir và PVC rồi giả định atomic: **cross-filesystem move thường không atomic**.

Ví dụ code Spring MVC dành cho **demo file nhỏ**, với directory /data/orders/.staging và /data/orders/objects đã được provision trước, cùng nằm trên một filesystem:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;
import org.springframework.web.multipart.MultipartFile;

public final class PrivateUploadStore {
    private static final long MAX_BYTES = 20L * 1024 * 1024;
    private final Path staging = Path.of("/data/orders/.staging");
    private final Path objects = Path.of("/data/orders/objects");

    public String save(MultipartFile part) throws IOException {
        // Hai thư mục phải được provision với ACL/quota an toàn.
        if (!Files.isDirectory(staging) || !Files.isDirectory(objects)) {
            throw new IOException("Private upload storage is unavailable");
        }
        Path temp = Files.createTempFile(staging, "incoming-", ".part");
        boolean published = false;
        try {
            try (InputStream in = part.getInputStream();
                 OutputStream out = Files.newOutputStream(
                     temp, StandardOpenOption.WRITE,
                     StandardOpenOption.TRUNCATE_EXISTING)) {
                byte[] buffer = new byte[8192];
                long count = 0;
                int read;
                while ((read = in.read(buffer)) != -1) {
                    count += read;
                    if (count > MAX_BYTES) {
                        throw new IOException("Upload exceeds size limit");
                    }
                    out.write(buffer, 0, read);
                }
            }

            // TODO: scan/verify file type, content and business authorization.
            String objectId = UUID.randomUUID().toString();
            Path destination = objects.resolve(objectId + ".bin");
            Files.move(temp, destination, StandardCopyOption.ATOMIC_MOVE);
            published = true;
            return objectId;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

**Quan trọng:** Đây là ví dụ giảng giải lifecycle, **không phải một upload service production hoàn chỉnh**. Nó chưa có content scanning, xác minh authorization/tenant quota, transaction với metadata database, chống collision trong quy trình nhiều writers, audit, backpressure, checksum, file durability (fsync) hay rollback. Atomic move có thể ném AtomicMoveNotSupportedException tùy filesystem; **không âm thầm fallback sang move không atomic** khi ứng dụng yêu cầu bảo đảm publish nhất quán. Phải xử lý retry/cleanup idempotent và chọn transaction protocol phù hợp.

Không dùng tên file do người dùng đưa lên làm path đích vì có thể chứa các thành phần cha, separator, tên trùng hoặc Unicode normalization phức tạp. Tạo object ID riêng và giữ original filename như **metadata được sanitize**, có quyền riêng. Không để Servlet/DefaultServlet serve trực tiếp directory /data/orders; download phải đi qua authentication/authorization hoặc signed URL được thiết kế an toàn.

## 16. Crash consistency: ghi file xong chưa chắc nghiệp vụ đã commit

Một upload service thường phải phối hợp **filesystem/object store** với **database metadata**. Không có một transaction ACID tự nhiên chung cho Java Files.move và database COMMIT.

Ví dụ chuỗi:

~~~text
1. Ghi staging file
2. Move thành final object
3. INSERT metadata trong DB
4. Trả 201 Created cho client
~~~

Nếu JVM chết ở giữa bước 2 và 3, có thể còn orphan object. Nếu metadata đã commit nhưng upload object thất bại, client có thể thấy record trỏ đến file không tồn tại. Có thể thiết kế trạng thái PENDING → READY, object key idempotent, atomic publication trong cùng storage, transactional outbox hoặc reconciliation job để xử lý các trạng thái dở dang.

**Không** chỉ dựa vào graceful shutdown để xử lý tình trạng này: SIGKILL, OOMKilled, node failure hoặc network partition có thể xảy ra bất cứ lúc nào. Hãy xác định tiêu chí trả HTTP thành công khi cả file và metadata đã đạt trạng thái nghiệp vụ yêu cầu.

Trong Kubernetes, emptyDir không phải nơi hợp lệ cho một file đã trả 201 mà bắt buộc phải còn sau Pod recreation. Với object storage, phải kiểm tra khi upload hoàn tất, checksum, quyền và quy tắc consistency phù hợp provider trước khi công bố đường tải.

## 17. Đóng file và xóa temp đúng trên mọi nhánh

Các temp files phát sinh trong Tomcat có nhiều vòng đời. Một số do Servlet container/multipart resolver quản lý, một số do code ứng dụng tạo. **Không giả định Tomcat sẽ tự xóa mọi file tạm do ứng dụng tùy ý viết ra.**

### Quy tắc đóng stream

~~~java
Path file = Files.createTempFile(
    Path.of("/run/tomcat/temp"), "report-", ".tmp");
try {
    try (OutputStream out = Files.newOutputStream(file)) {
        writeReport(out); // Ứng dụng quản lý dữ liệu và deadline.
    }
    deliverReport(file); // Ví dụ; stream download cần có lifecycle riêng.
} finally {
    Files.deleteIfExists(file);
}
~~~

Ví dụ có hai placeholder writeReport và deliverReport, chỉ minh họa try/finally. Nếu deliverReport thực hiện streaming bất đồng bộ và return ngay, **không thể xóa file trước khi consumer hoàn tất**. Khi đó phải gắn cleanup với completion/error/cancel callback và có dọn file orphan nếu process chết.

### Temp file do Java tạo có đặc điểm gì?

- Files.createTempFile sinh tên không đoán trước theo implementation; vẫn cần thư mục parent có ACL an toàn.
- Không lấy temp filename từ client và không đặt quyền public theo mặc định.
- File vẫn có thể chiếm dung lượng nếu ứng dụng xóa path nhưng file descriptor còn đang mở trên Unix.
- Nếu process bị SIGKILL, finally và shutdown hooks không được bảo đảm chạy.
- Khi ứng dụng bị restart, một lần quét **chỉ những temp files mà nó sở hữu** có thể cần thiết để xóa orphan dựa trên TTL và lease.
- Với temp files có dữ liệu cá nhân, cần mã hóa, quyền truy cập và retention theo chính sách.

Không xây cron xóa mọi file dưới /tmp mà không phân biệt owner/tuổi/đang sử dụng. Một tệp do ứng dụng khác tạo có thể vẫn cần thiết; xóa file trong lúc đang ghi có thể làm hỏng request đang chạy.

### Phát hiện deleted-but-open file

Trên Linux, file đã unlink nhưng process vẫn giữ FD có thể tiếp tục chiếm dung lượng cho đến khi FD đóng. Nếu df -h cho thấy volume đầy nhưng du không thấy lượng file tương ứng, có thể kiểm tra **deleted-but-open descriptors**:

~~~bash
# Chỉ đọc thông tin; có thể cần quyền và lsof được cài.
lsof -nP +L1
~~~

Phải lọc đúng process/mount, tránh chia sẻ tên file hoặc đường private trong ticket công khai. Lỗi này thường cần đóng FD hoặc dừng process có kiểm soát; **xóa thêm tên file không giải phóng một inode còn được process giữ**.

## 18. Logging: stdout/stderr hay file ghi trên volume?

Tomcat standalone có thể dùng JULI logging và AccessLogValve ghi vào thư mục như CATALINA_BASE/logs, trong khi Spring Boot trong container thường ghi log ra console để runtime thu thập. Không có một file catalina.out bắt buộc cho mọi embedded Tomcat.

| Kiểu logging | Lợi ích | Giới hạn cần xử lý |
|---|---|---|
| Console stdout/stderr | Phù hợp container collectors, tránh app tự quản file rotation | Kubelet/container logs vẫn tiêu thụ disk tại node; cần retention/shipper |
| File trong writable mount | Tương thích với file-based collector và chính sách log cụ thể | Disk quota, rotation, permissions, deleted-but-open files |
| Direct remote logging | Không cần local file lâu dài | Network outage, buffering/backpressure, bảo vệ secrets |

**Chuyển sang stdout không làm tất cả log biến mất khỏi node disk.** Container runtime/kubelet vẫn có log files phía host; khi log volume lớn cần rotation, size caps, sampling và central collector theo cách hạ tầng quản lý.

### AccessLogValve khi root filesystem chỉ đọc

Nếu AccessLogValve được cấu hình ghi file vào relative directory như logs, đường cuối có thể nằm dưới CATALINA_BASE tùy cấu hình. Khi path không writable, có thể gặp lỗi startup/rotation hoặc mất access logs. Chọn một vị trí writable riêng hoặc chuyển logging sang pipeline được phép; **đừng mount cả CATALINA_BASE writable chỉ để AccessLogValve ghi một file**.

Log chứa IP, URL, cookies hoặc identifiers có thể là dữ liệu nhạy cảm. Không bật toàn bộ request bodies/headers để chẩn đoán filesystem issue rồi lưu vô hạn trong /tmp hay gửi ra log không kiểm soát.

## 19. Session persistence không phải một temp file bình thường

Tomcat có thể duy trì **HttpSession** trong memory hoặc sử dụng một Session Manager/persistence mechanism khác theo cấu hình. Một số manager có khả năng ghi session state khi dừng, hoặc lưu session data vào một directory. Với một container dùng ephemeral volume, file session như vậy **không được bảo đảm sống qua Pod deletion/recreation**, kể cả khi nó sống qua một lần restart process trong cùng Pod.

Đừng đồng nhất ba điều:

1. **Graceful shutdown:** cho requests hoàn thành và components dừng theo thứ tự.
2. **Session persistence của Tomcat:** ghi/khôi phục HttpSession theo manager và store đã cấu hình.
3. **Khả năng chuyển replica:** user được route sang Pod khác vẫn có session/state hợp lệ.

Nếu ứng dụng yêu cầu user không mất session sau rollout, cân nhắc **external session store** như Redis/Spring Session hoặc chiến lược authentication stateless phù hợp. Session serialization/replication có giới hạn, đặc biệt với objects không serializable, security context và version compatibility. Việc mount CATALINA_BASE/work lên một PVC **không tự biến Tomcat thành clustered session store**.

### Khi work directory mất

Một số thành phần có thể tái tạo work/cache sau restart. Nhưng nếu ứng dụng trước đó lưu dữ liệu session hoặc business state quan trọng vào đó, mất volume sẽ làm lộ lỗi thiết kế. Phân loại lại dữ liệu trước khi cố tăng retention hoặc thêm một PVC dùng chung workDir giữa các Pods.

## 20. Heap dump, Java crash logs và tệp chẩn đoán lớn

Trong sự cố JVM, tài nguyên ngoài heap và filesystem có thể xuất hiện thêm những file **rất lớn**:

- Java heap dump do tùy chọn HeapDumpOnOutOfMemoryError hoặc công cụ chẩn đoán.
- JVM fatal error log như hs_err_pid*.log.
- JFR recording, thread dump export hoặc native profiler output.
- File tạm của agent/APM, native library extraction hoặc cryptographic provider.
- Core dump nếu hệ điều hành và process policies cho phép.

Nếu image read-only và đường dump/log trỏ vào thư mục không writable, bạn có thể mất bằng chứng hoặc gặp lỗi thứ cấp đúng lúc incident. Ngược lại, nếu ghi heap dump 2 GiB vào emptyDir chỉ có 256 MiB, quá trình dump có thể thất bại và làm disk pressure trầm trọng hơn.

### Chọn đường chẩn đoán có chủ đích

Ví dụ HotSpot/JDK có hỗ trợ các options tương ứng:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/diagnostics
-XX:ErrorFile=/diagnostics/hs_err_pid%p.log
~~~

Tạo/mount /diagnostics theo chế độ **chỉ cấp writable khi thật sự cần**, có capacity, retention và access control. Heap dump có thể chứa passwords, tokens, request data, objects của người dùng và thông tin nghiệp vụ; không lưu trong public webroot hay gửi vào hệ thống logs mở rộng mà thiếu kiểm soát.

Khi chạy Kubernetes, cân nhắc cơ chế thu thập diagnostic ra persistent/remote store theo quy trình đã phê duyệt. **Không bật heap dump vô điều kiện trên tất cả replicas** nếu memory/disk budget không chịu được một đợt OOM đồng thời.

### Điều gì xảy ra khi container OOMKilled?

OOMKilled bởi kernel/cgroup thường không cho JVM thời gian tạo Java heap dump hoặc chạy shutdown hooks. Không thấy heap dump **không chứng minh** ứng dụng không có vấn đề bộ nhớ. Cần dựa vào memory.current/max/events, process RSS, heap/GC/direct-buffer metrics đã được lưu trước sự cố.

## 21. Disk capacity, inode và node eviction

Một volume có thể từ chối tạo tệp mới không chỉ vì hết bytes mà còn vì **hết inode**, quota hoặc giới hạn filesystem. Hệ thống lưu hàng triệu file nhỏ có thể hết inode dù df -h báo còn nhiều GiB.

Các lệnh chỉ đọc trong Linux:

~~~bash
# Kiểm tra chính xác filesystem chứa đường temp/work.
df -h /tmp /run/tomcat /data/orders
df -i /tmp /run/tomcat /data/orders

# Xem kích thước khu vực do service quản lý (có thể tốn I/O).
du -sh /run/tomcat

# Xác minh mount option, owner, quyền và inodes.
findmnt -T /run/tomcat
stat /run/tomcat
~~~

**Không chạy du hoặc find đệ quy trên một kho file cực lớn vào giờ cao điểm** nếu chưa đánh giá chi phí I/O. Các lệnh phải được chạy trong đúng container/node namespace, vì /tmp ở host khác /tmp trong Pod.

### Dấu hiệu node ephemeral-storage pressure

- Pod bị evict hoặc node báo DiskPressure.
- Kubelet/container runtime logs tăng bất thường.
- Local emptyDir và writable layers tiêu thụ nhiều bytes.
- Garbage collection của image/container chưa giải phóng được disk như kỳ vọng.
- Multipart spool và export jobs sinh nhiều file hơn tốc độ cleanup.

Một Pod có ephemeral-storage limit chỉ kiểm soát một phạm vi tài nguyên theo Kubernetes accounting. Nếu node chứa nhiều Pods và container logs, **node-level disk pressure vẫn có thể xảy ra**. Khi nguyên nhân là lưu trữ trên PVC/network, cần xem metrics tương ứng, không dùng riêng ephemeral-storage limit để giải thích.

### Không lấy CPU/RAM graph thay disk metrics

Tomcat heap có thể hoàn toàn bình thường trong khi filesystem đầy. Một JVM còn CPU headroom nhưng không thể tạo log file, temp upload hoặc JSP-generated class vẫn có thể trả 500/503. Dashboard production phải có disk bytes, inode availability, temp directory usage, file count và alert khi cleanup chậm.

## 22. Giám sát từ process, volume, Pod đến node

Theo dõi metrics ở đúng cấp:

| Cấp | Chỉ số/nguồn | Mục đích |
|---|---|---|
| Tomcat/Servlet | Upload requests, multipart errors, temp cleanup failures, JSP compilation errors | Đo ảnh hưởng lên chức năng |
| JVM/process | Open FDs, heap/native memory, threads, Java tmpdir | Phát hiện resource retention và memory pressure |
| Directory/mount | Bytes used/available, inodes, inode usage, fs errors | Định vị nơi ghi bị cạn |
| Pod/container | Ephemeral-storage usage/limit, OOMKilled, Evicted, restart count | Xác định giới hạn runtime |
| Node | DiskPressure, available disk/inodes, container log usage | Xem ảnh hưởng từ toàn bộ workloads |
| Durable storage | Object errors/latency, PVC capacity/IOPS, permissions, replication | Bảo vệ dữ liệu đã commit |

Các tên metric khác nhau theo kubelet, cAdvisor, Node Exporter và application instrumentation. Ví dụ có thể thấy các series kiểu node_filesystem_avail_bytes, node_filesystem_files_free hoặc kubelet_volume_stats_available_bytes, nhưng **không phải exporter nào cũng có hoặc cùng semantics trên mọi volume**. Luôn kiểm tra nhãn mountpoint/device/PVC, đơn vị và collection source.

### Ngưỡng cảnh báo không nên chỉ là 90%

Một temp directory có 1 GiB, usage ở 20% nhưng đang tăng **100 MiB mỗi phút** và cleanup thất bại sẽ cạn sớm. Trong khi đó một cache tĩnh sử dụng 85% nhưng ổn định, được giới hạn và có eviction policy có thể không cấp bách.

Nên kết hợp:

1. Tỷ lệ used/limit và absolute bytes/inodes còn lại.
2. Tốc độ tăng sử dụng theo phút/giờ.
3. Dung lượng yêu cầu cho burst tiếp theo và thời gian cleanup.
4. Dấu hiệu HTTP 5xx, upload failure, servlet errors hoặc Pod eviction.
5. Per-node/namespace/instance identity và giới hạn budget thực.

Đặc biệt, memory-backed tmpfs phải được đặt cạnh **container memory usage, OOM events và JVM heap/native memory**. Nó là một phần memory pressure, không phải bộ đệm disk miễn phí.

## 23. Quyền truy cập, symlink và temp-file security

Một filesystem writable trong Pod không phải lúc nào cũng riêng tư tuyệt đối. Nhiều processes trong cùng container hoặc cùng Pod có thể nhìn thấy một số mounts; shared volume cũng có thể được mount vào nhiều containers. Hãy đánh giá trust boundary và identity của tất cả writers/readers.

### Rủi ro phổ biến

- Tên file tạm đoán được dẫn đến ghi đè hoặc đọc chéo dữ liệu.
- Dùng original filename trực tiếp làm đường dẫn; path traversal qua dấu phân cách/đường cha.
- Symlink trong thư mục public trỏ đến secret hoặc directory ngoài root được phép.
- Local attackers/process khác tạo race giữa kiểm tra path và mở file.
- File mode quá rộng làm lộ dữ liệu upload/heap dump.
- Untrusted archives khi giải nén tạo các đường nằm ngoài destination (Zip Slip).
- Mount thư mục private upload làm tài nguyên public cho DefaultServlet.
- Một init container cấp chmod recursive quá rộng hoặc thay ownership của dữ liệu khác.

### Các biện pháp

1. Dùng Files.createTempFile/createTempDirectory hoặc API an toàn tương đương, không tự ghép tên file theo timestamp.
2. Directory chứa file riêng tư phải có ACL tối thiểu; trên POSIX có thể dùng mode 0700/0750 theo nhu cầu.
3. Kiểm soát real path/symlink theo mục tiêu; Path.normalize chỉ xử lý cú pháp, **không tự chống symlink race**.
4. Không nhận destination path trực tiếp từ client; tạo object ID và xác minh quyền mỗi request.
5. Khi giải nén ZIP/TAR, kiểm tra entry canonical path, symlinks, file count, total expanded size và depth để chống traversal/zip bombs.
6. Không ghi secret, token, path nhạy cảm hay upload body vào application logs công khai.
7. Với multi-tenant, thiết kế quota và truy cập theo tenant, không chỉ dựa trên tên thư mục.

**Xóa file thông thường không đồng nghĩa secure erase** trên SSD/COW filesystems, volume snapshots hoặc object storage. Dữ liệu nhạy cảm cần encryption, key management, retention và quy trình xóa phù hợp chứ không chỉ Files.delete.

## 24. Config và secrets: read-only là đúng mục đích

Keystore, certificate và application secrets thường là **read-only inputs**, không phải tài nguyên cần ghi chung với multipart/work. Trong Kubernetes, ConfigMap hoặc Secret volumes có cơ chế cập nhật riêng; một số kiểu mount/subPath có đặc điểm cập nhật khác, và không phải mọi thư viện reload nội dung mới tự động.

Ví dụ bố trí:

~~~text
/app/orders.jar                 read-only application artifact
/etc/orders/application.yml     read-only config, không có secret plain text nếu tránh được
/run/secrets/tls-keystore.p12   read-only secret volume
/run/tomcat                     writable work/temp
/data/orders                    private durable data volume
~~~

Nếu Tomcat TLS Connector đọc keystore từ /run/secrets lúc startup, không cần cấp quyền ghi vào secret file chỉ để khởi động. Khi secret được rotate, cần cơ chế reload/restart được kiểm chứng theo Connector/framework version. **Không copy private keys vào /tmp rồi quên cleanup**; nếu thư viện buộc phải tạo private temp file, dùng quyền hẹp, lifecycle rõ và mã hóa/retention thích hợp.

Những file application.properties chứa credentials không nên nằm trong static webroot của WAR hoặc mount vào URL /assets. Việc cấm ghi vào root không bảo vệ dữ liệu đã vô tình được phục vụ HTTP; **resource mapping và authorization vẫn cần kiểm tra riêng**.

## 25. Chạy Tomcat dưới systemd với đường state/runtime phân biệt

Không chỉ container mới có read-only filesystem. Trên VM/Linux, systemd có các tùy chọn hardening và khả năng tạo thư mục cho service:

- **ProtectSystem=strict**: làm nhiều vị trí filesystem của service trở thành read-only theo cơ chế sandbox của systemd.
- **RuntimeDirectory=...**: chuẩn bị thư mục dưới /run, phù hợp dữ liệu runtime không cần giữ sau service lifecycle theo policy.
- **StateDirectory=...**: chuẩn bị thư mục persistent state dưới /var/lib cho service.
- **CacheDirectory=...** và **LogsDirectory=...**: có thể dùng khi cần quản lý cache/log files riêng.
- **PrivateTmp=true**: cung cấp /tmp và /var/tmp riêng cho service theo semantics của systemd, không biến chúng thành durable storage.

Ví dụ unit file **minh họa** cho Spring Boot embedded Tomcat:

~~~ini
[Unit]
Description=Orders API - embedded Tomcat
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders
ExecStart=/usr/bin/java -jar /opt/orders/orders-api.jar

ProtectSystem=strict
ProtectHome=true
PrivateTmp=true

RuntimeDirectory=orders-tomcat
RuntimeDirectoryMode=0750
StateDirectory=orders
StateDirectoryMode=0750

Environment="JAVA_TOOL_OPTIONS=-Djava.io.tmpdir=/run/orders-tomcat"
Environment="SERVER_TOMCAT_BASEDIR=/run/orders-tomcat"
Environment="SPRING_SERVLET_MULTIPART_LOCATION=/run/orders-tomcat"

TimeoutStopSec=45s
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

systemd có thể tạo và quản lý các thư mục được khai báo với owner/group phù hợp. Tuy nhiên **hành vi chính xác của các hardening options, symlinks, mount permissions và phạm vi service isolation phụ thuộc phiên bản systemd/Linux**. Hãy xem tài liệu và test quyền trong service context, thay vì dựa vào shell chạy dưới user khác.

Với ví dụ này, binary nằm dưới /opt/orders read-only; runtime base/temp được hướng tới /run/orders-tomcat; durable files có thể lưu ở /var/lib/orders nếu ứng dụng được cấu hình tương ứng. **Không nhầm StateDirectory persistent với Servlet multipart temp**. Nếu service dùng Tomcat standalone, bạn còn phải xem các paths mà catalina.sh, JULI và Context workDir thực sự dùng.

### PrivateTmp không phải cách dọn mọi file ứng dụng

PrivateTmp cô lập một vùng temp của service; nó không tự quản vòng đời của file export trong /var/lib, không thực hiện business transaction cleanup, không sửa code giữ open FD và không chứng minh mọi thư viện đã tôn trọng java.io.tmpdir. Lưu ý quyền, namespace và thời điểm systemd dọn temp khi service kết thúc.

## 26. Quy trình kiểm chứng read-only filesystem trước khi mở traffic

Thử nghiệm cần chứng minh cả **đường ghi hợp lệ** lẫn **đường ghi không được phép**, không chỉ khởi động server thành công.

### A. Kiểm tra startup và identity

- Xác định image digest, Tomcat/JDK/Boot version, user ID và group ID.
- Xác định Tomcat base/work/temp, JVM temp, Multipart location và đường logs thật.
- Xác nhận mounted volumes và ownership trong đúng namespace.
- Xác nhận tài nguyên readonly như JAR, WAR, conf và secret volumes không bị writable ngoài ý muốn.
- Xác nhận ServletContext.TEMPDIR và các custom libraries chỉ ra đúng directory.

Lệnh đọc tham khảo trên Linux khi container có shell/tools:

~~~bash
id
pwd
mount
df -h /tmp /run/tomcat
df -i /tmp /run/tomcat
stat /tmp /run/tomcat
~~~

Trong distroless image có thể không có shell, mount hoặc stat; dùng debug tooling được phép, ephemeral debug container hoặc metrics từ runtime. **Đừng thay production image bằng image có shell/privileges rộng hơn chỉ để kiểm tra một lần**.

### B. Kiểm tra đường ghi được cấp phép

Trong **staging**, thử tạo/đóng/xóa một file nhỏ tại /tmp và /run/tomcat, ở đúng user mà Tomcat chạy. Đồng thời thử ghi một file test vào /app hoặc /usr/local/tomcat/webapps để chắc chắn hành vi **bị từ chối** khi chúng được thiết kế read-only.

~~~bash
# Staging only: các thao tác này tạo và xóa file.
tmpfile="$(mktemp /run/tomcat/write-test.XXXXXX)"
printf 'ok\n' > "$tmpfile"
rm -f -- "$tmpfile"

# Staging negative test: ghi vào image path phải thất bại.
# touch /app/should-not-be-writable
~~~

Không bật các command ghi trong production tùy tiện, nhất là khi đường đích có dữ liệu khách hàng. Với negative tests, chọn một đường rõ ràng nằm trong image và một tên độc lập, không dùng tên có thể đã tồn tại.

### C. Kiểm tra chức năng Tomcat

1. GET static asset từ WAR/exploded docBase.
2. Servlet/JSP request đầu tiên sau startup; xác minh Jasper work nếu dùng JSP.
3. Upload multipart nhỏ thành công và file tạm được dọn.
4. Upload vượt size/quota nhận lỗi phù hợp, **không tạo orphan/temp leak**.
5. Request client cancel giữa upload, kiểm tra cleanup.
6. Download file đã commit, restart Pod rồi download lại.
7. Log rotation, startup/shutdown và diagnostic policy.
8. Graceful shutdown và forced SIGKILL test ở môi trường riêng để xem recovery.

### D. Kiểm tra hoạt động sau Pod recreation

Không chỉ restart container trong cùng Pod: điều kiện dữ liệu bền vững phải được thử bằng **Pod replacement hoặc rescheduling**. Một emptyDir có thể sống qua container restart nhưng **không sống qua Pod xóa**; nếu test chỉ dừng rồi chạy lại process trong cùng Pod, bạn chưa kiểm chứng yêu cầu durability.

## 27. Tình huống A: REST hoạt động nhưng JSP trả HTTP 500

**Bối cảnh:** Image Tomcat chứa WAR có JSP. Sau khi bật readOnlyRootFilesystem, API JSON và CSS vẫn trả 200, nhưng lần đầu truy cập /orders/report.jsp nhận 500 và startup/access logs có lỗi liên quan Jasper, file permission hoặc tạo class.

**Giả thuyết:** Jasper cần sinh source/classes trong work/scratch directory nhưng đường này đang ở phần read-only của image.

**Điều tra và xử lý:**

1. Xem root cause của stack trace, không chỉ HTTP 500.
2. Xác định Context workDir/JSP scratch directory thật và quyền account.
3. Kiểm tra mount tương ứng, space/inode và liệu directory tồn tại trước startup.
4. Đặt work directory writable tại vùng runtime riêng hoặc precompile JSP theo pipeline hợp lệ.
5. Không chuyển toàn bộ webapps/WAR sang writable chỉ để biên dịch JSP.
6. Kiểm thử first request sau fresh Pod, sau warm-up, sau restart và trên nhiều replicas.

Đối với ứng dụng không dùng JSP, không cần tạo một vùng work lớn chỉ vì thấy Tomcat có tên directory work trong tài liệu. **Chỉ cấp writable cho nhu cầu đã xác minh**.

## 28. Tình huống B: upload 20 MiB bị lỗi dù /tmp còn trống

**Bối cảnh:** Pod có emptyDir cho /tmp nhưng Spring Boot cấu hình multipart location ở /run/tomcat/multipart. Upload lớn gặp IOException; /tmp còn hơn 1 GiB.

**Giải thích:** Multipart resolver/Servlet đang ghi **không phải /tmp**, mà vào location explicit. Thư mục multipart có thể chưa tồn tại, không writable hoặc đã cạn quota dù /tmp còn chỗ.

**Quy trình:**

1. Đọc multipart property và resolve path của đúng Pod/version.
2. Kiểm tra MountPath, owner/mode, free bytes/inodes tại **/run/tomcat/multipart**.
3. Đối chiếu proxy upload size, Spring max-file-size và max-request-size; tránh giả định tất cả lỗi do disk.
4. Quan sát số requests đồng thời và temp files còn giữ sau lỗi.
5. Nếu storage quota thật thiếu, tính capacity theo concurrency và thời gian cleanup, rồi điều chỉnh có giới hạn.
6. Test cả upload vượt limit, disconnect và retry.

Tăng java.io.tmpdir mà không đổi multipart location **không xử lý sai đường staging**. Tăng max-file-size không giải quyết permission denied.

## 29. Tình huống C: chuyển /tmp sang tmpfs làm Pod OOMKilled

**Bối cảnh:** Để tăng tốc upload, đội vận hành dùng emptyDir medium: Memory cho /tmp. Trước đó Pod có memory limit 1 GiB và hoạt động ổn; sau đổi, khi vài upload lớn chạy đồng thời, Pod bị OOMKilled dù Java heap used vẫn dưới Xmx.

**Giả thuyết:** Data ghi vào tmpfs tăng memory charge của cgroup, tranh RAM với heap/native buffers, dẫn tới kernel OOM kill. Đây **không nhất thiết là Java heap leak**.

**Điều tra:**

1. Đọc memory.current/max/events trước khi Pod chết, Pod reason và tmpfs usage.
2. So với heap used/GC, process RSS, direct buffers và số uploads in-flight.
3. Kiểm tra sizeLimit và memory requests/limits; không coi sizeLimit là RAM riêng được tặng thêm.
4. Chuyển spool lớn sang disk-backed emptyDir có quota, hoặc giảm concurrency/file size khi phù hợp.
5. Nếu dùng tmpfs cho file nhỏ, giới hạn tổng bytes và đo headroom dưới peak load.
6. Kiểm chứng lại với load test có kiểm soát và shutdown/restart.

**Không tăng -Xmx để chữa OOMKilled do tmpfs** khi memory limit không đổi: heap lớn hơn có thể khiến native/tmpfs headroom còn ít hơn.

## 30. Tình huống D: file upload thành công nhưng mất sau rollout

**Bối cảnh:** API POST /documents trả 201, ứng dụng lưu file tại /run/tomcat/uploads. Hôm sau, sau rolling deployment, GET /documents/{id} trả 404.

**Nguyên nhân có thể:** /run/tomcat là emptyDir; file chỉ sống cùng Pod cũ. API đã dùng temp directory làm durable data store và báo commit thành công quá sớm.

**Khắc phục:**

1. Xác định phạm vi file đã mất và không tuyên bố khôi phục được nếu không có backup.
2. Tách location staging khỏi durable destination (object store/PVC/database theo thiết kế).
3. Ghi/verify dữ liệu bền vững trước khi trả success theo business contract.
4. Thiết kế metadata PENDING/READY, idempotency và reconciliation cho crash giữa các bước.
5. Kiểm thử restart và Pod recreation, không chỉ restart JVM.
6. Đặt alert nếu durable object thiếu dù metadata chỉ trạng thái READY.

Việc thay emptyDir bằng một local hostPath **không tự giải quyết multi-node durability**. Nếu Pod chuyển sang node khác, hostPath có thể trỏ nơi trống hoặc dữ liệu khác. Cần storage được quản lý và backup/restore theo yêu cầu thực.

## 31. Tình huống E: hết inode dù còn hàng chục GiB

**Bối cảnh:** Một web application ghi file nhỏ vào /run/tomcat/temp trong mỗi request nhưng không xóa sau khi response hoàn thành. Vài ngày sau, Tomcat không tạo được temp files, nhưng dashboard chỉ có disk used bytes và vẫn báo còn 70% dung lượng.

**Phân tích:** Filesystem có thể hết inodes hoặc đạt quota file count. Một triệu file 1 KiB chưa chắc hết disk bytes nhưng có thể dùng rất nhiều inode. Ngoài ra quá nhiều files làm directory scan/cleanup chậm.

**Quy trình xử lý:**

1. Đọc df -i đúng mount, đồng thời df -h và quota events.
2. Kiểm tra rate file creation, số files và tuổi files bằng phương pháp không làm overload filesystem.
3. Xác định code path tạo files, có finally/onError/cancel cleanup hay không.
4. Dừng producer đang làm temp growth tăng nếu ảnh hưởng người dùng nghiêm trọng.
5. Dọn **chỉ file được xác minh thuộc sở hữu ứng dụng, không còn được sử dụng**; tuân thủ retention.
6. Sửa lifecycle, bounded concurrency và cleanup orphan theo lease/TTL; test sau crash.
7. Đặt alert theo inode free và tốc độ tăng file count, không chỉ bytes.

**Không** chạy lệnh xóa đệ quy toàn /tmp hoặc /run/tomcat không có ownership/age filter ở production; có thể xóa file đang được JVM dùng và làm gián đoạn các request hợp lệ.

## 32. Tình huống F: log rotation và deleted-but-open file

**Bối cảnh:** Một application ghi access logs dưới một writable volume. File log lớn đã bị xóa hoặc rotate bằng cách di chuyển tên, nhưng df vẫn cho thấy volume đầy.

**Giả thuyết:** Process còn giữ FD tới inode cũ; unlink tên file không giải phóng blocks cho tới khi FD cuối được đóng. Các writer/appender có thể cần cơ chế reopen/rotation riêng.

**Điều tra:**

~~~bash
# Trong môi trường được phép, không ghi thêm dữ liệu.
df -h /run/tomcat
lsof -nP +L1
~~~

1. Xác nhận deleted-but-open file thuộc đúng PID Tomcat hoặc process log collector.
2. Kiểm tra chính sách file rotation của JULI, Logback, Log4j2 hoặc AccessLogValve.
3. Không cố đọc/đẩy toàn bộ log nhạy cảm vào ticket; chỉ ghi đường, inode/FD và kích thước cần thiết.
4. Cân nhắc chuyển sang stdout/stderr + central collector hoặc cấu hình log rotation chủ động.
5. Nếu cần restart để giải phóng FD, drain traffic và thu đủ bằng chứng trước.
6. Sau sửa, đo volume used và mở/đóng file descriptors qua nhiều vòng rotation.

Không lấy số bytes trong thư mục bằng du rồi trừ khỏi df để kết luận ngay: filesystem metadata, mount namespace, open deleted files và accounting khác nhau đều có thể giải thích chênh lệch.

## 33. Tình huống G: writable assets directory gây lộ file riêng tư

**Bối cảnh:** Nhóm vận hành mount /data/orders vào /orders/assets vì muốn file upload được tải ngay bằng URL. Folder đó cũng có private invoices, metadata và một đường symlink nội bộ.

**Rủi ro:** Tomcat DefaultServlet có thể phục vụ resource được mount theo HTTP nếu mapping/permissions cho phép. Với WebResourceRoot hoặc reverse proxy alias sai, người dùng có thể đoán URL hoặc truy cập file không thuộc quyền, dù root filesystem của container đã bật readOnlyRootFilesystem.

**Cách ứng cứu:**

1. Ngừng public mapping đối với directory nhạy cảm; đánh giá logs và những file có khả năng đã bị phát lộ.
2. Chuyển dữ liệu riêng tư ra ngoài docBase, public assets mount và static alias.
3. Nếu secret/keys có khả năng lộ, áp dụng quy trình rotate và incident response.
4. Chỉ phục vụ file qua controller đã thực hiện authentication/authorization và kiểm tra owner/tenant, hoặc signed URL có TTL hạn chế.
5. Dùng generated object ID, chống path traversal/symlink và có content type/content disposition phù hợp.
6. Thêm negative tests: user A không đọc được file của user B; path nội bộ và filename lạ bị từ chối.

**Read-only root không thay thế authorization.** Một writable PVC được mount vào /assets vẫn có thể bị phục vụ qua HTTP nếu static resource mapping sai.

## 34. Runbook 15 phút đầu: Tomcat lỗi vì filesystem hoặc storage

Mục tiêu trong incident là **định vị đường ghi đang lỗi, đánh giá tác động và khôi phục có kiểm soát**. Không vội chmod toàn image hoặc thay mọi storage mount.

### Bước 1: ghi nhận dấu hiệu và phạm vi

Ghi timestamp UTC, namespace/Pod hoặc systemd unit, image digest, service/context path, HTTP status, request ID và thời điểm deploy/config change. Xác định:

- Lỗi chỉ ở upload, JSP, file export, logging hay cả startup?
- Chỉ một replica gặp lỗi hay tất cả?
- Có Pod Evicted/OOMKilled, DiskPressure hoặc filesystem read-only policy mới?
- Có request body size hoặc concurrency tăng bất thường?
- Lỗi xảy ra ngay khi start hay chỉ sau nhiều giờ, gợi ý permission vs capacity/leak?

### Bước 2: xác định chính xác đường đã ghi và errno

Tìm nguyên nhân gốc trong application/JVM/container logs: AccessDeniedException, Read-only file system, NoSuchFileException, No space left on device, Disk quota exceeded hoặc lỗi timeout khác. Tìm path thực (cẩn thận khi redaction đường chứa tên user).

Ví dụ:

~~~text
java.nio.file.FileSystemException:
  /run/tomcat/multipart/upload-...:
  No space left on device
~~~

Thông báo trên là **minh họa**, không phải bằng chứng một incident thực. Xác nhận là /run/tomcat/multipart chứ không phải /tmp hoặc CATALINA_BASE/work trước khi sửa volume.

### Bước 3: đối chiếu cấu hình với mount thực

~~~bash
# Các lệnh Linux chỉ đọc, dùng đúng namespace và quyền truy cập.
id
findmnt -T /run/tomcat
findmnt -T /tmp
stat /run/tomcat /tmp
df -h /run/tomcat /tmp
df -i /run/tomcat /tmp
~~~

Với Kubernetes, thêm Pod describe/events, Pod spec volumes/mounts, ephemeral-storage consumption, memory events và node DiskPressure. Với systemd, xem ProtectSystem/RuntimeDirectory/StateDirectory và user của unit. Nếu image distroless không có các lệnh này, dùng approved debug tooling ngoài process/container thay vì thay đổi service đang chạy.

### Bước 4: phân biệt tình trạng theo dữ liệu

| Dấu hiệu | Nhánh xử lý ưu tiên |
|---|---|
| EROFS trên đường image | Cấu hình sai destination; chuyển sang runtime mount cần ghi |
| AccessDeniedException nhưng volume còn trống | UID/GID/ACL, SELinux/AppArmor, mount ownership |
| ENOSPC, bytes gần capacity | Temp files, logs, image/node disk, upload concurrency |
| ENOSPC, inode gần 0 | File nhỏ tăng nhanh, cleanup orphan/inode pressure |
| EDQUOT dù disk còn trống | Per-volume/user/project quota |
| OOMKilled sau khi dùng medium Memory | tmpfs + JVM heap/native cgroup memory |
| File mất sau Pod recreation | Durable storage thiết kế sai; emptyDir không phù hợp |
| df lớn nhưng du nhỏ | Deleted-but-open descriptors, namespace/accounting |
| 404/500 chỉ với JSP | WorkDir/scratchdir hoặc JSP compile permission |

### Bước 5: giảm tác động trong phạm vi được phép

- Nếu upload job gây cạn temp, giới hạn concurrency/admission hoặc tạm dừng route nặng.
- Nếu disk/node bị áp lực, cô lập workload gây tăng và thực hiện cleanup **có xác minh owner/lease**, không xóa bừa.
- Nếu permission sai sau rollout, rollback cấu hình hoặc cấp đúng volume owner/group theo quy trình.
- Nếu tmpfs gây OOM, giảm memory-backed spool hoặc chuyển sang disk-backed có quota.
- Nếu dữ liệu bền vững bị mất, ưu tiên xác định khả năng phục hồi từ backup/object store; không tuyên bố chỉ cần restart là khôi phục.
- Nếu có lộ private file, xử lý theo security incident, kiểm tra scope và credentials.

Thay đổi mount, Pod securityContext hoặc JVM options có thể cần restart/rollout; phải kiểm tra capacity của replicas còn lại và graceful shutdown cho những request đang xử lý.

### Bước 6: kiểm tra phục hồi và ngăn tái diễn

1. Chạy smoke tests upload nhỏ/lớn, JSP, file export và log rotation theo route.
2. Test request bị hủy, timeout và retry có idempotency.
3. Kiểm tra temp file count/bytes trở về mức hợp lý sau traffic giảm.
4. Xác nhận không còn read/write failures, HTTP 5xx hoặc Pod eviction bất thường.
5. Test read-only negative paths để không vì sửa lỗi mà mở quyền image/webroot.
6. Với dữ liệu bền vững, test Pod deletion/recreation và đọc file ở replica khác.
7. Ghi runbook fix, path owner, storage quota, threshold cảnh báo và trách nhiệm cleanup.

## 35. Checklist trước khi triển khai Tomcat với root filesystem chỉ đọc

1. Phân loại **immutable assets**, temp/work, logs/diagnostics, secrets và dữ liệu nghiệp vụ.
2. Giữ JAR/WAR, webapps, conf, classpath và static resources read-only trừ khi cần runtime deployment đã được thiết kế.
3. Xác định CATALINA_HOME, CATALINA_BASE, Host appBase, Context docBase và Context workDir thực.
4. Xác định JVM java.io.tmpdir qua startup options và ứng dụng; không chỉ đọc shell environment.
5. Kiểm tra ServletContext.TEMPDIR và multipart spool location đúng phiên bản/resolver.
6. Chuẩn bị các directory writable trước startup, với owner/group và mode hẹp.
7. Giữ mỗi Tomcat instance một work/temp namespace riêng.
8. Nếu dùng JSP, test compilation trên fresh Pod hoặc precompile theo pipeline đã kiểm chứng.
9. Không dùng DefaultServlet hoặc public webroot làm nơi lưu private uploads.
10. Đặt kích thước multipart một file/tổng request, bounded concurrency và quota theo tenant.
11. Tính temp storage theo **đỉnh requests đồng thời**, file export và thời gian cleanup.
12. Dùng disk-backed emptyDir cho spool lớn khi phù hợp; không mặc định tmpfs tiết kiệm memory.
13. Nếu dùng emptyDir medium: Memory, tính file pages vào memory headroom của cgroup.
14. Theo dõi emptyDir sizeLimit, Pod ephemeral-storage và node DiskPressure, không chỉ một quota.
15. Dùng PVC hoặc remote object storage cho file đã commit; xác minh backup/retention/replication.
16. Không tin rằng hostPath hoặc local Docker volume tự là storage bền vững giữa các nodes.
17. Viết file bằng generated IDs, tránh path traversal, kiểm tra quyền và nội dung.
18. Phân biệt staged/committed; xử lý crash consistency giữa filesystem và database.
19. Có cleanup trong success, error, timeout và cancel; có orphan recovery sau SIGKILL.
20. Không xóa tất cả temp khi process còn hoạt động; xác minh file owner/lease.
21. Theo dõi inode availability, deleted-but-open FDs và file-count growth.
22. Với logging, chọn stdout/central collector hoặc file path writable có rotation/quota.
23. Với heap dumps/JFR/crash logs, chọn path có capacity và quyền dữ liệu nhạy cảm riêng.
24. Cấu hình TLS secrets/keystore read-only, không copy private keys bừa vào temp.
25. Kiểm tra readOnlyRootFilesystem, runAsNonRoot, UID/GID/fsGroup và mount permissions thật.
26. Trong systemd, phân biệt RuntimeDirectory với StateDirectory và hardening options.
27. Không dùng chmod 777, root process hoặc mount toàn filesystem làm workaround.
28. Có alerts cho capacity, inode/quota, temp cleanup failure, upload errors và Pod evictions.
29. Test từ artifact cuối với root read-only, không chỉ IDE hoặc Docker mặc định writable.
30. Test Pod replacement, rollback, resize/scale và failover, không chỉ container restart.
31. Xác nhận app và proxy xử lý đúng 413, 507 hoặc 5xx theo lỗi thực, không che disk failure bằng 200.
32. Có runbook rollback và owner rõ cho từng writable path, volume, quota và cleanup.

## 36. Tài liệu tham khảo và phạm vi phiên bản

- Apache Tomcat 10.1 — Context Configuration (workDir, resources và deployment): https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — Host Configuration (appBase, deployment): https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 — Resources Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat 10.1 — Default Servlet: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat 10.1 — Logging: https://tomcat.apache.org/tomcat-10.1-doc/logging.html
- Jakarta Servlet Specification (multipart và ServletContext): https://jakarta.ee/specifications/servlet/
- Spring Boot Reference Documentation (cấu hình embedded server/multipart theo version): https://docs.spring.io/spring-boot/reference/
- Kubernetes — Volumes, emptyDir: https://kubernetes.io/docs/concepts/storage/volumes/#emptydir
- Kubernetes — Local Ephemeral Storage Resource Management: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Persistent Volumes: https://kubernetes.io/docs/concepts/storage/persistent-volumes/
- Docker — tmpfs mounts: https://docs.docker.com/engine/storage/tmpfs/
- Docker — volumes: https://docs.docker.com/engine/storage/volumes/
- systemd.exec (RuntimeDirectory/StateDirectory/ProtectSystem/PrivateTmp): https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html
- Java NIO Files API: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html

Các nguồn trên là **điểm xuất phát để kiểm chứng**, không khẳng định mọi môi trường đều chạy Tomcat 10.1, Java 21 hoặc một Kubernetes/systemd version nhất định. Phải đối chiếu runtime của từng service: Tomcat standalone và embedded có đường mặc định khác nhau; Spring Boot 2 và 3 có thay đổi Servlet namespace; các container runtimes, storage classes và mount drivers có cách thực thi ownership, size limits và persistence khác nhau.

Trước khi triển khai production, hãy thử trên **image cuối, service account thật, securityContext thật, volumes thật và storage backend thật**, rồi chạy kịch bản startup, upload/cancel, JSP, log rotation, Pod replacement và recovery.

## Kết luận

**Hệ tệp gốc chỉ đọc là một ranh giới vận hành có ích, không phải lý do để Tomcat ngừng ghi mọi dữ liệu.** Ứng dụng vẫn có thể cần **work/scratch cho JSP, temp cho JVM và multipart, logs/diagnostics, runtime sockets và dữ liệu nghiệp vụ bền vững**. Vấn đề là đặt **mỗi loại vào đúng chỗ**, có owner/quota/lifecycle thích hợp và không trộn static assets hoặc secrets với writable public paths.

Với Docker/Kubernetes, giữ JAR/WAR và webroot immutable, cấp **emptyDir hoặc tmpfs có ngân sách** cho tệp tạm ngắn hạn và dùng **PVC/object storage/database** cho dữ liệu đã được cam kết. Với systemd, phân biệt RuntimeDirectory và StateDirectory. Đừng giả định java.io.tmpdir, ServletContext.TEMPDIR, Tomcat workDir và multipart location luôn là cùng một đường; hãy đọc cấu hình thực. File upload chỉ nên được báo thành công khi durable storage và metadata đạt trạng thái nghiệp vụ yêu cầu, kể cả khi Pod bị kill ngay sau đó.

Một triển khai đúng sẽ **khởi động và phục vụ được trên root chỉ đọc**, từ chối ghi sai path, duy trì quyền truy cập tối thiểu, không mất dữ liệu đã commit khi replica thay đổi, không cạn disk/inodes bởi temp leak và có runbook xử lý khi xảy ra EROFS, ENOSPC, EDQUOT hoặc OOMKilled. Mục tiêu cuối cùng là **tính lặp lại của deployment, an toàn dữ liệu và khả năng vận hành production**, không chỉ vượt qua một bài test ghi file.
