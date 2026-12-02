# Thiết lập systemd unit và biến môi trường

Một Tomcat có thể chạy bình thường khi kỹ sư gõ lệnh trong terminal nhưng không khởi động được sau reboot, bị chạy nhầm phiên bản Java, ghi log vào thư mục không có quyền, không dừng được bằng systemctl hoặc liên tục restart khi ứng dụng WAR khởi tạo lỗi. Những sự cố đó thường xuất phát từ **hợp đồng giữa systemd, tiến trình JVM, script Catalina và cấu hình môi trường**, chứ không nhất thiết từ Servlet.

Trên Linux dùng systemd, mục tiêu là để systemd quản lý **một tiến trình Tomcat chính**, chạy dưới tài khoản ít quyền, có đường dẫn và biến môi trường minh bạch, khởi động/dừng/restart có giới hạn, phát log quan sát được và có quy trình kiểm chứng sau khi triển khai. Bài này thiết kế một system service thực tế cho Apache Tomcat 10.1; các đường dẫn chỉ là ví dụ và phải được điều chỉnh theo bản phân phối Linux, JDK, topology, phương án lưu log và hệ thống quản lý cấu hình.

Bài thuộc chương **Dịch vụ và container** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, trong lộ trình học kiến trúc và vận hành Tomcat như servlet container Java từ Connector, vòng đời Servlet, classloader, WAR, HttpSession và JNDI tới TLS, logging, monitoring, hiệu năng và xử lý sự cố production. Trọng tâm ở đây là **thiết lập systemd unit và biến môi trường**; các phần container chỉ giúp phân biệt quản lý process bằng systemd với quản lý process bởi Docker/Kubernetes, không thay thế chủ đề chính.

## 1. Kết quả học tập

Sau bài học, người đọc có thể:

- Giải thích quan hệ giữa systemd service, process JVM, Tomcat Catalina và HTTP readiness.
- Chọn cách khởi động phù hợp: catalina.sh run dưới Type=simple/exec, thay vì phối Type=forking với startup.sh một cách thiếu kiểm soát.
- Phân biệt CATALINA_HOME, CATALINA_BASE, JAVA_HOME, JRE_HOME, JAVA_OPTS, CATALINA_OPTS, CATALINA_TMPDIR, CATALINA_PID và các cấu hình môi trường của ứng dụng.
- Viết một file tomcat-inventory.service và EnvironmentFile với đường dẫn, quyền đọc/ghi, giới hạn tài nguyên, restart policy và log phù hợp.
- Sử dụng systemctl daemon-reload, enable, start, status, show, cat, restart, stop; dùng journalctl và công cụ JVM/OS để xác minh.
- Nhận biết startup failure, wrong Java runtime, missing configuration, incorrect permissions, port conflict, failed WAR Context và restart loop.
- Bảo vệ service account, credentials và dữ liệu; thực hiện thay đổi production có canary/rollback, không để JVM bị quản lý trùng bởi hai service managers.

## 2. Kiến trúc từ systemd tới Servlet

~~~mermaid
flowchart TB
    PID1[systemd PID 1] --> U[tomcat-inventory.service]
    U --> E[Environment và EnvironmentFile]
    U --> SH[catalina.sh run]
    SH --> J[JVM main process]
    J --> BO[org.apache.catalina.startup.Bootstrap]
    BO --> T[Tomcat Server / Service / Engine]
    T --> C[HTTP Connector]
    T --> W[Host / Context / Servlet / WAR]
    J --> LOG[journald và JULI logs]
    U --> CG[systemd cgroup, restart, resource limits]
~~~

Trong cấu hình khuyến nghị của bài, catalina.sh run sử dụng **exec** để thay shell bằng JVM, nhờ đó systemd có thể giám sát PID chính thay vì chỉ theo dõi shell launcher. Đây là điểm khác biệt quan trọng với startup.sh hoặc catalina.sh start vốn thường tạo tiến trình chạy nền.

### 2.1. Bốn trạng thái không nên đánh đồng

| Kiểm tra | Được chứng minh | Chưa được chứng minh |
|---|---|---|
| systemctl is-enabled | Unit được bật theo chính sách khởi động | JVM đang chạy, ứng dụng khỏe |
| systemctl is-active | Unit đang ở trạng thái active theo systemd | WAR khởi tạo thành công |
| HTTP port nhận kết nối | Connector đã bind và có listener | Mọi Context/Servlet đều phục vụ đúng |
| GET /inventory/health/ready đạt | Endpoint kiểm tra readiness theo contract | Cluster failover, TLS ở proxy hay mọi giao dịch đều đúng |

Ví dụ ServletContextListener khởi tạo thất bại có thể làm ứng dụng /inventory không hoạt động trong khi Tomcat process vẫn active và HTTP Connector vẫn nhận request cho Context khác. Do đó cần **readiness của ứng dụng**, không chỉ health của process.

### 2.2. Phạm vi áp dụng

systemd thường quản lý một JVM Tomcat chạy trực tiếp trên Linux host hoặc VM. Trong container chạy dưới Docker/Kubernetes, container runtime/orchestrator thường trực tiếp quản lý process PID 1; thêm systemd bên trong container không phải mặc định cần thiết và có thể gây xung đột restart/shutdown. Nếu ứng dụng dùng Tomcat nhúng trong Spring Boot executable JAR, ExecStart có thể gọi java -jar trực tiếp, còn các biến CATALINA_* và catalina.sh chỉ thích hợp với Tomcat distribution/scripts.

## 3. Chuẩn bị môi trường và nguyên tắc phân quyền

Giả sử có Linux VM dùng systemd, JDK đã được cài hợp lệ, một Tomcat distribution đã được xác thực checksum/signature theo quy trình của tổ chức và một WAR inventory:

~~~text
/opt/tomcat/apache-tomcat-10.1.x/  # Tomcat binaries thực tế
/opt/tomcat/current               # Symlink đến release đang dùng
/srv/tomcat/inventory/            # CATALINA_BASE cho một instance
/etc/tomcat/inventory.env         # EnvironmentFile; root quản lý
/etc/systemd/system/tomcat-inventory.service
~~~

Tên current và vị trí thư mục là **quy ước ví dụ**, không do Tomcat hoặc systemd bắt buộc. Trong triển khai thật, versioned path và symlink phải được quản lý bởi deployment tool, không để tài khoản Tomcat có quyền thay mục tiêu symlink.

### 3.1. Service account riêng

Ví dụ trên một số bản Linux:

~~~bash
sudo useradd --system \
  --home-dir /srv/tomcat/inventory \
  --shell /usr/sbin/nologin \
  tomcat
~~~

Đây chỉ là ví dụ khi tài khoản chưa tồn tại; tùy distro có thể dùng adduser, đường nologin khác và user/group policy của tổ chức. **Không chạy lại lệnh tạo user trên một host đã có service account** mà chưa kiểm tra hiện trạng. Mục tiêu:

- Tomcat chạy với User=tomcat, Group=tomcat, không phải root.
- Account không có interactive login hoặc sudo.
- Tomcat binaries, unit file, config gốc do root/deploy system quản lý.
- Tài khoản tomcat chỉ ghi được các thư mục cần thiết cho runtime.
- WARs và credentials có owner/permissions rõ, không mở quyền 777.

### 3.2. Phân loại thư mục

| Thư mục | Mục đích | Quyền gợi ý |
|---|---|---|
| CATALINA_HOME/bin, lib | Script và libraries versioned | tomcat có quyền đọc/execute; không được sửa |
| CATALINA_BASE/conf | server.xml, web.xml, catalina.properties | root quản lý; tomcat đọc |
| CATALINA_BASE/webapps | WAR/exploded app | Deployment pipeline quản lý, tomcat chỉ ghi nếu thật sự cần auto-deploy |
| CATALINA_BASE/logs | JULI và application log files | tomcat ghi, có retention |
| CATALINA_BASE/work | Compiled JSP, work files | tomcat ghi |
| CATALINA_BASE/temp | Tomcat temporary files/multipart | tomcat ghi, có disk quota |
| /etc/tomcat/inventory.env | Runtime settings | root quản lý; hạn chế người đọc |

Đây là nguyên tắc **phân quyền tối thiểu**; các mode cụ thể tùy chính sách owner/group/ACL, filesystem mount và tính năng autoDeploy/unpackWARs.

### 3.3. Tách CATALINA_HOME và CATALINA_BASE

CATALINA_HOME là thư mục binary distribution (bin, lib). CATALINA_BASE là cấu hình và dữ liệu runtime của **một instance**. Khi không đặt BASE, mặc định BASE=HOME. Tách chúng tạo lợi ích:

- Cùng một Tomcat binary có thể phục vụ nhiều instance cấu hình độc lập.
- Dễ upgrade/rollback binary version mà không xóa log/config/ứng dụng.
- Giới hạn quyền write trên binary để giảm rủi ro sửa mã runtime.
- Phân tách server.xml, port, JVM heap, logs và webapps giữa các instance.

Tomcat 10.1 có yêu cầu các file conf cần thiết trong BASE, đặc biệt conf/server.xml và conf/web.xml. Không chỉ tạo BASE rỗng rồi trỏ tới nó; cần copy/kiểm soát cấu hình hợp lệ và chuẩn bị thư mục runtime.

Ví dụ về **bố cục**:

~~~text
/srv/tomcat/inventory/
  conf/
    server.xml
    web.xml
    context.xml
    catalina.properties
    logging.properties
  bin/
    setenv.sh          # Chỉ khi tổ chức dùng cơ chế này
  webapps/
    inventory.war
  logs/
  temp/
  work/
~~~

Không tự giả định Tomcat sẽ lấy mọi cấu hình thiếu ở BASE từ HOME: theo tài liệu Tomcat, các config files thiết yếu không được fallback đơn giản như shared libraries. Phải validate đầy đủ trước lần khởi động đầu tiên.

## 4. Các biến môi trường Tomcat cần biết

| Biến | Vai trò | Chỗ khai báo thích hợp |
|---|---|---|
| CATALINA_HOME | Root của Tomcat binary distribution | systemd Environment/EnvironmentFile |
| CATALINA_BASE | Config/logs/webapps/work cho instance | systemd Environment/EnvironmentFile |
| JAVA_HOME | Đường dẫn JDK dùng khi khởi chạy | EnvironmentFile hoặc setenv.sh |
| JRE_HOME | Java runtime; nếu cùng có thể được ưu tiên hơn JAVA_HOME trong script Tomcat | Chỉ khi có lý do rõ |
| CATALINA_OPTS | JVM flags cho việc chạy server, ví dụ -Xmx, GC logs | EnvironmentFile hoặc setenv.sh |
| JAVA_OPTS | JVM flags áp dụng cho cả start/stop/other commands | Chỉ các flags dùng chung cần thiết |
| CATALINA_TMPDIR | Temp directory của Catalina/JVM | Environment hoặc setenv.sh |
| CATALINA_PID | PID file cho chế độ fork/start theo script | Không cần cho Type=exec/run trong bài |
| CATALINA_OUT | File stdout/stderr cho chế độ background theo script | Tránh nhầm với journald trong run mode |
| UMASK | File creation mask trong catalina.sh | Có thể kết hợp UMask của systemd theo policy |

Tomcat RUNNING.txt nhấn mạnh **Tomcat application không tự đọc tất cả các biến trên**; script khởi động dùng chúng để chuẩn bị Java command. Nếu tự gọi java -cp ... Bootstrap hoặc java -jar Spring Boot, cơ chế xử lý CATALINA_OPTS của catalina.sh **không tự xảy ra**.

### 4.1. JAVA_HOME và JRE_HOME

Với Tomcat 10.1, Java 11+ được hỗ trợ, nhưng doanh nghiệp thường chuẩn hóa JDK 17 hoặc 21 cho hệ thống của mình. Ví dụ:

~~~text
JAVA_HOME=/usr/lib/jvm/java-17-openjdk
~~~

Đường dẫn **phải xác minh trên host thực**, không giả định mọi distro dùng đúng thư mục này. Khi JAVA_HOME và JRE_HOME đều đặt, startup script Tomcat có thể ưu tiên JRE_HOME; vì vậy một unit ghi JAVA_HOME=JDK17 nhưng thực tế chạy JRE_HOME=Java11 là lỗi cấu hình cần tìm.

Xác minh cả binary mà service process thật đang dùng, không chỉ kết quả java -version trong shell của người vận hành:

~~~bash
systemctl show tomcat-inventory.service -p MainPID -p Environment
sudo -u tomcat /usr/lib/jvm/java-17-openjdk/bin/java -version
~~~

Lệnh thứ hai là ví dụ kiểm tra executable path; không chứng minh process đã chạy bằng binary đó. Khi service hoạt động, xem /proc/<PID>/exe hoặc thông tin JVM process theo quyền được phép.

### 4.2. CATALINA_OPTS khác JAVA_OPTS

Ví dụ flags thuộc CATALINA_OPTS:

~~~text
-Xms512m -Xmx1024m -XX:+ExitOnOutOfMemoryError
~~~

JAVA_OPTS được Tomcat startup scripts sử dụng cả cho các tác vụ phụ, bao gồm stop/version trong nhiều trường hợp. Vì vậy **không đặt memory limits trong JAVA_OPTS**: Java helper process để dừng Tomcat không cần heap lớn. Một số JVM options cần áp ở mọi invocation có thể đặt JAVA_OPTS theo tài liệu version đang chạy.

### 4.3. Thứ tự nguồn cấu hình

Khi dùng catalina.sh run, môi trường process được systemd tạo từ Environment/EnvironmentFile và các nguồn khác; script sau đó tìm và source setenv.sh từ BASE/bin (ưu tiên) hoặc HOME/bin. Một biến được gán lại trong setenv.sh có thể override giá trị truyền từ systemd, vì đó là shell script chạy **sau khi process bắt đầu**.

Mô hình:

~~~text
systemd Environment= + EnvironmentFile=
  -> fork/exec catalina.sh
     -> source CATALINA_BASE/bin/setenv.sh nếu có
        hoặc CATALINA_HOME/bin/setenv.sh
     -> setclasspath.sh, JAVA_OPTS/CATALINA_OPTS
     -> exec JVM org.apache.catalina.startup.Bootstrap start
~~~

Không đặt CATALINA_HOME hoặc CATALINA_BASE lần đầu trong setenv.sh: Tomcat cần hai giá trị này để xác định **đường dẫn tới setenv.sh**. Với cấu hình production, chọn **một nơi làm nguồn chính của JVM options** và ghi rõ precedence để tránh đè lẫn nhau.

## 5. Hiểu systemd unit thay vì coi nó là shell script

Một file .service gồm ba nhóm chính:

| Section | Chịu trách nhiệm |
|---|---|
| [Unit] | Mô tả và dependency ordering giữa các units |
| [Service] | User, environment, ExecStart, restart, shutdown, permissions, resource limits |
| [Install] | Unit được gắn vào target nào khi enable |

Nội dung file unit **không được hệ thống tự chạy như một script Bash**. Cách systemd parse các chỉ thị Environment, EnvironmentFile, ExecStart và các specifiers khác với cú pháp shell.

### 5.1. After và Wants khác nhau

~~~ini
[Unit]
Description=Apache Tomcat - Inventory
Wants=network-online.target
After=network-online.target
~~~

Wants= yêu cầu kéo một unit/target vào transaction khi khởi động nhưng không đồng nghĩa service bị fail nếu dependency fail. After= chỉ xác định **thứ tự** nếu cả hai unit cùng được khởi động; tự nó không yêu cầu unit kia start. Kết hợp hai chỉ thị khi ứng dụng thực sự cần chờ mạng được đánh dấu online tại boot.

Lưu ý network-online.target **không** bảo đảm DNS, PostgreSQL, identity provider hoặc endpoint API từ xa đã sẵn sàng. Readiness và retry của ứng dụng vẫn phải được thiết kế; không thêm After=postgresql.service nếu database nằm ở host khác hoặc service name đó không tồn tại.

### 5.2. Type=simple, Type=exec và Type=forking

| Type | systemd nhận diện startup như thế nào? | Tình huống |
|---|---|---|
| simple | Sau khi fork process; có thể báo started trước khi executable được exec | Tương thích rộng, thích hợp foreground Tomcat |
| exec | Sau khi exec thành công chương trình trong ExecStart | Nên chọn khi bản systemd hỗ trợ; phát hiện nhanh executable/User không hợp lệ |
| forking | Sau khi parent process thoát, cần nhận diện daemon child | Chỉ dùng khi launcher thật sự fork, có PIDFile hoặc cơ chế tracking tin cậy |
| notify | Service gửi READY=1 bằng sd_notify protocol | Không tự có khi dùng catalina.sh run bình thường |

**Type=exec cũng không xác nhận WAR/Connector sẵn sàng**. Nó mới xác nhận tiến trình ExecStart đã được thực thi. Với ExecStart gọi shell script, systemd thấy script được khởi chạy, trong khi lỗi Java runtime hoặc Context có thể xảy ra sau đó.

Ở một số hệ thống cũ không hỗ trợ Type=exec, Type=simple là lựa chọn tương thích cho foreground process. Kiểm tra systemd --version trên host và tài liệu distro thay vì chọn Type=notify mà ứng dụng không phát READY=1.

### 5.3. ExecStart phải chạy tiến trình chính foreground

Nên dùng:

~~~ini
ExecStart=/opt/tomcat/current/bin/catalina.sh run
~~~

Tomcat catalina.sh run thông thường thực hiện exec vào Java command. systemd theo dõi JVM như main process; lúc JVM exit, trạng thái service phản ánh kết quả. **Không** ghép Type=simple hoặc Type=exec với startup.sh rồi nghĩ systemd sẽ tự nhận diện Java child như một foreground process.

Không khuyến nghị:

~~~ini
# Dễ sai khi kết hợp với Type=simple vì launcher chạy nền rồi thoát.
ExecStart=/opt/tomcat/current/bin/startup.sh
~~~

Nếu tổ chức bắt buộc dùng catalina.sh start (forking), cần cấu hình Type=forking, CATALINA_PID/PIDFile, quyền PID directory, shutdown behavior và cleanup PID stale theo cách được kiểm chứng. Không tạo PID file chỉ vì nghe nói systemd luôn cần PIDFile: với Type=exec/run, systemd đã theo dõi main PID.

## 6. Environment= và EnvironmentFile= trong systemd

### 6.1. Environment= đặt biến trực tiếp

~~~ini
[Service]
Environment="CATALINA_HOME=/opt/tomcat/current"
Environment="CATALINA_BASE=/srv/tomcat/inventory"
Environment="JAVA_HOME=/usr/lib/jvm/java-17-openjdk"
~~~

Dấu nháy kép ở đây bao quanh **toàn bộ phép gán** theo cú pháp unit. systemd không gọi /bin/sh để mở rộng biến:

~~~ini
# Sai nếu kỳ vọng expansion kiểu shell.
Environment="CATALINA_BASE=$CATALINA_HOME/instance"
~~~

Giá trị biến trên có thể chứa chuỗi $CATALINA_HOME theo nghĩa literal, không được tự thay bằng giá trị CATALINA_HOME đã khai báo. Dùng đường dẫn tuyệt đối, hoặc thiết kế cơ chế template/specifier theo systemd khi thực sự cần.

### 6.2. EnvironmentFile= đọc các phép gán từ một file

~~~ini
[Service]
EnvironmentFile=/etc/tomcat/inventory.env
~~~

Ví dụ nội dung file /etc/tomcat/inventory.env:

~~~text
JAVA_HOME=/usr/lib/jvm/java-17-openjdk
CATALINA_TMPDIR=/srv/tomcat/inventory/temp
CATALINA_OPTS="-Xms512m -Xmx1024m -XX:+ExitOnOutOfMemoryError"
APP_ENV=production
~~~

systemd đọc file theo quy tắc EnvironmentFile riêng, **không source như Bash**. Nó hỗ trợ một số quy tắc quoting/escaping tương tự shell, nhưng không chạy lệnh export, command substitution, pipes, functions hoặc $(...) trong file đó. Nội dung phải là các dòng gán NAME=VALUE hợp lệ và comment theo syntax của phiên bản systemd.

Không viết:

~~~bash
# Đây là shell script; không dùng làm EnvironmentFile.
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk
export CATALINA_OPTS="$CATALINA_OPTS -Xmx1024m"
DB_PASS=$(cat /run/secrets/db-password)
~~~

Với biến có spaces, quote cả giá trị trong EnvironmentFile như ví dụ CATALINA_OPTS; systemd sẽ đặt giá trị đã parse vào môi trường của process. catalina.sh sẽ xử lý CATALINA_OPTS theo cách riêng của Tomcat; đặc biệt các giá trị -D phức tạp có embedded quotes, dấu $ hoặc ký tự shell nên được kiểm thử bằng JVM command line thực tế.

### 6.3. Precedence và file bắt buộc

Nếu cùng một biến được đặt bằng Environment= và EnvironmentFile=, giá trị trong file có thể ghi đè giá trị Environment= theo thứ tự và quy tắc systemd. Các chỉ thị EnvironmentFile= được áp theo thứ tự khai báo. Sau đó setenv.sh (nếu được script Catalina source) có thể thay đổi môi trường một lần nữa.

~~~text
Environment= / manager defaults
        ↓
EnvironmentFile= (giá trị từ file)
        ↓
Tomcat setenv.sh (nếu tồn tại, là shell script)
        ↓
JVM process arguments and environment
~~~

Không dùng cùng một biến ở ba nơi mà không mô tả owner và precedence. Với bài này, chọn **unit quản lý HOME/BASE**, EnvironmentFile quản lý JAVA_HOME/CATALINA_OPTS, và không dùng setenv.sh trừ khi ứng dụng thật cần.

Thêm dấu trừ vào đầu đường dẫn:

~~~ini
EnvironmentFile=-/etc/tomcat/inventory.env
~~~

có nghĩa bỏ qua lỗi thiếu file theo semantics systemd. Điều này phù hợp với file **thực sự optional**. Với các giá trị bắt buộc như JAVA_HOME hoặc tham số bảo mật, nên **không dùng dấu trừ** để service fail sớm khi file vắng mặt.

### 6.4. Khác biệt với shell expansion trong ExecStart

ExecStart không phải command shell. Một số cú pháp thay thế biến môi trường được systemd hỗ trợ ở **arguments** của ExecStart theo quy tắc riêng; điều đó không biến nó thành Bash và không có redirection hay glob tự nhiên.

~~~ini
# Không được hiểu như lệnh Bash.
ExecStart=/opt/tomcat/current/bin/catalina.sh run > /var/log/tomcat.log 2>&1
~~~

Redirection ở đây không có semantics shell như mong đợi. Muốn quản lý stdout/stderr, sử dụng StandardOutput=/StandardError= của systemd hoặc cấu hình logging của Tomcat/JULI. Muốn chạy shell thực sự thì phải gọi /bin/sh -c rõ, nhưng cách đó làm quoting, signal handling và security phức tạp hơn; tránh khi không cần.

### 6.5. Environment không phải kho bí mật

Biến môi trường và unit settings có thể lộ qua các giao diện kiểm tra cấu hình/systemd D-Bus, thông tin process, diagnostic dumps hoặc log. **Không xem Environment= hay EnvironmentFile= là secret store bảo mật theo mặc định.**

Đối với DB password, token signing key, TLS private key:

- Sử dụng secret manager hoặc cơ chế cung cấp secret file/credential được OS cho phép.
- Các systemd versions hỗ trợ LoadCredential=/SetCredentialEncrypted= có thể cung cấp file dưới CREDENTIALS_DIRECTORY với quyền phù hợp, nhưng ứng dụng phải biết đọc file.
- Nếu dùng file cấu hình chứa secret, bảo vệ owner/mode, mount và rotation; không đặt vào world-readable unit.
- Tránh in systemctl show Environment, ps args hoặc JVM command line ra báo cáo công khai.
- Tuyệt đối không commit secrets vào Git, tài liệu học hoặc artifact log.

Một EnvironmentFile root-only được PID1 đọc có thể giảm quyền truy cập trực tiếp file, nhưng **giá trị sau khi truyền vẫn trở thành môi trường của JVM**; nó không tương đương secret store đã mã hóa và có kiểm soát truy cập.

## 7. File unit systemd hoàn chỉnh cho Tomcat

Ví dụ tại /etc/systemd/system/tomcat-inventory.service:

~~~ini
[Unit]
Description=Apache Tomcat 10.1 - Inventory
Documentation=https://tomcat.apache.org/tomcat-10.1-doc/
Wants=network-online.target
After=network-online.target

[Service]
Type=exec
User=tomcat
Group=tomcat
UMask=0027
WorkingDirectory=/srv/tomcat/inventory

Environment="CATALINA_HOME=/opt/tomcat/current"
Environment="CATALINA_BASE=/srv/tomcat/inventory"
EnvironmentFile=/etc/tomcat/inventory.env

ExecStart=/opt/tomcat/current/bin/catalina.sh run

Restart=on-failure
RestartSec=10s
TimeoutStopSec=60s
KillSignal=SIGTERM
LimitNOFILE=65535
NoNewPrivileges=yes

StandardOutput=journal
StandardError=journal
SyslogIdentifier=tomcat-inventory

[Install]
WantedBy=multi-user.target
~~~

**Đây là cấu hình tham khảo, không phải file đã được cài vào host.** Kiểm tra đường dẫn hiện hữu và executable bit của catalina.sh, khả năng đọc file env, config BASE, JDK path, Linux permissions và tính hỗ trợ của systemd version. Trước khi mở production, bổ sung hardening/network policy, secret handling, JMX/logs, monitoring, rolling shutdown và resource budgeting theo hạ tầng thật.

### 7.1. Vì sao chưa đặt ExecStop?

Với Type=exec + catalina.sh run, systemd đã biết main PID; khi stop, systemd gửi SIGTERM theo chính sách KillSignal/KillMode. JVM thông thường xử lý shutdown hooks, Tomcat có Catalina shutdown behavior khi cấu hình phù hợp. Dùng SIGTERM là con đường thường dùng để stop foreground JVM, sau đó systemd đợi tối đa TimeoutStopSec trước khi escalation.

Thêm ExecStop=catalina.sh stop **không tự tốt hơn**:

- Script stop có thể dùng Tomcat shutdown port hoặc PID logic khác với service đang chạy.
- Nếu shutdown port disabled, cách dừng qua script có thể thất bại.
- Nếu lệnh stop gửi tín hiệu rồi exit ngay, systemd có thể tiếp tục kill processes theo semantics của service, không chờ graceful completion như mong muốn.

Nếu cần ExecStop custom để drain, phải thiết kế nó thực sự đợi graceful shutdown (và đặt timeout đủ), hoặc dùng một bước bên ngoài LB để ngừng cấp traffic trước khi systemctl stop. Không trộn nhiều shutdown controllers mà không hiểu trình tự.

### 7.2. Restart=on-failure không giống always

Restart=on-failure thường restart khi main process exit bất thường hoặc bị signal/failure phù hợp. Khi operator gọi systemctl stop, systemd không tự restart theo cùng cách; điều này cho phép bảo trì.

Một số khác biệt:

| Chính sách | Ý nghĩa |
|---|---|
| no | Không tự restart |
| on-failure | Restart khi failure result theo quy tắc systemd |
| on-abnormal | Restart với một tập nguyên nhân bất thường (signal, timeout, watchdog...) |
| always | Có thể restart cả khi process exit thành công ngoài manual stop |

Trên production, on-failure thường là điểm khởi đầu hợp lý nhưng vẫn cần StartLimitIntervalSec/StartLimitBurst, backoff và on-call policy. Restart loop có thể tạo áp lực lên database, port binding, disk logs và session continuity.

### 7.3. LimitNOFILE và NoNewPrivileges

LimitNOFILE nâng resource limit số file descriptors mà process có thể mở, hữu ích khi nhiều HTTP sockets/log files. Không chọn một giá trị chỉ theo thói quen: phải đối chiếu hard/soft limits, workload, maxConnections và OS capacity.

NoNewPrivileges=yes hạn chế khả năng process thu thêm quyền qua execve, là một bước hardening cơ bản; nhưng nó không thay network isolation và file permissions. Các hardening directives phức tạp hơn phải được thử với Connector, JNI/native libraries, JMX, WARs và filesystem requirements.

### 7.4. Log qua journald và JULI

Với catalina.sh run, stdout/stderr có thể được systemd dẫn tới journal bằng StandardOutput=journal. Tomcat JULI/java.util.logging còn có handlers riêng ghi vào files ở CATALINA_BASE/logs tùy logging.properties. Chúng là **hai nguồn/log streams khác nhau**, không đảm bảo journal tự chứa mọi access logs hoặc application logs.

Không dùng CATALINA_OUT như cách kiểm soát journald nếu chạy foreground run; CATALINA_OUT chủ yếu liên quan cách scripts redirect stdout/stderr trong mode start/fork. Nếu có file-based JULI logs, cần log rotation/retention cùng quyền ghi, và tránh ghi duplicate toàn bộ logs cả vào file lẫn journal mà không có nhu cầu.

### 7.5. Type=simple khi systemd cũ

Nếu host không hỗ trợ Type=exec, dùng Type=simple với cùng ExecStart foreground có thể phù hợp. Khác biệt chính ở thời điểm systemd coi service đã được start; cả hai đều **không** thay readiness probe của ứng dụng.

## 8. Triển khai cấu trúc thư mục và quyền truy cập

Các lệnh bên dưới là **runbook mẫu** trên Linux host được cấp quyền. Không chạy nguyên cụm lệnh trên production khi chưa xác nhận instance name, JDK location, owner, mount và quy trình deploy. Đặc biệt, không ghi đè conf/server.xml có cấu hình production.

### 8.1. Tạo thư mục dành riêng cho instance

Giả sử user và group tomcat đã được tạo:

~~~bash
sudo install -d -o root   -g root   -m 0755 /etc/tomcat
sudo install -d -o root   -g tomcat -m 0750 /srv/tomcat/inventory
sudo install -d -o root   -g tomcat -m 0750 /srv/tomcat/inventory/conf
sudo install -d -o root   -g tomcat -m 0750 /srv/tomcat/inventory/bin
sudo install -d -o root   -g tomcat -m 0750 /srv/tomcat/inventory/webapps
sudo install -d -o tomcat -g tomcat -m 0750 /srv/tomcat/inventory/logs
sudo install -d -o tomcat -g tomcat -m 0750 /srv/tomcat/inventory/temp
sudo install -d -o tomcat -g tomcat -m 0750 /srv/tomcat/inventory/work
~~~

Với user tomcat chỉ được phép đọc binary/config/War và ghi log/temp/work, ví dụ này hướng tới giảm quyền sửa file được deploy. Nhưng Tomcat có thể **cần ghi vào webapps khi unpackWARs hoặc autoDeploy được bật**: nếu dùng filesystem webapps read-only, deployment pipeline nên giải nén WAR trước, hoặc cấp một vùng writable có kiểm soát, hoặc đặt cấu hình Host phù hợp. Không bật chính sách read-only rồi ngạc nhiên khi Context khởi động lỗi do không giải nén được WAR.

### 8.2. Copy cấu hình ban đầu

Tomcat khuyến nghị BASE chứa những cấu hình cần thiết trong conf. Ví dụ tạo base mới trên **staging**:

~~~bash
sudo cp -a /opt/tomcat/current/conf/. /srv/tomcat/inventory/conf/
sudo chown -R root:tomcat /srv/tomcat/inventory/conf
sudo find /srv/tomcat/inventory/conf -type d -exec chmod 0750 {} +
sudo find /srv/tomcat/inventory/conf -type f -exec chmod 0640 {} +
~~~

Đây là ví dụ đối với một BASE **mới**: không chạy cp -a đè conf hiện có nếu đã có chỉnh sửa, private key hoặc Resource definitions khác. Kiểm tra từng file: một số file/secret cần mode chặt hơn và group phù hợp; Apache Tomcat script còn cần quyền đọc các file cấu hình liên quan. Không dùng chown -R cho toàn bộ /opt/tomcat/current vì binary nên là root-owned.

### 8.3. Xác minh quyền trước khi bật systemd

~~~bash
namei -l /opt/tomcat/current/bin/catalina.sh
namei -l /srv/tomcat/inventory/conf/server.xml
sudo -u tomcat test -x /opt/tomcat/current/bin/catalina.sh
sudo -u tomcat test -r /srv/tomcat/inventory/conf/server.xml
sudo -u tomcat test -w /srv/tomcat/inventory/logs
sudo -u tomcat test -w /srv/tomcat/inventory/temp
sudo -u tomcat test -w /srv/tomcat/inventory/work
~~~

Các lệnh test -x/-r/-w trả exit code; khi dùng trong script tự động, cần kiểm tra kết quả từng lệnh thay vì chỉ nhìn stdout trống. SELinux/AppArmor, mount flags hoặc systemd namespace restrictions vẫn có thể từ chối truy cập dù POSIX file mode nhìn có vẻ đúng.

### 8.4. Phân phối WAR

Ví dụ đưa một WAR đã qua pipeline kiểm tra vào BASE/webapps bằng một bước deploy riêng. Tài khoản chạy Tomcat **không nên có quyền đổi artifact và tự thay binary**. Nếu app cần uploads/session files, đặt dữ liệu nghiệp vụ ngoài WEB-INF/webapps theo chính sách lưu trữ rõ, tránh dữ liệu bị xóa khi redeploy.

Trong production, cân nhắc Host autoDeploy/deployOnStartup/unpackWARs và quyền write tương ứng; chọn **một** mô hình deploy đã kiểm thử, không bật đồng thời nhiều cơ chế thay WAR khi server đang chạy rồi gây race hoặc half-deployed state.

## 9. Cài unit, EnvironmentFile và kích hoạt dịch vụ

### 9.1. Ghi unit vào đường dẫn do systemd quản lý

Lưu nội dung mục 7 tại:

~~~text
/etc/systemd/system/tomcat-inventory.service
~~~

File unit nên thuộc root:root và thường readable bởi người dùng khác vì nó không chứa secrets. EnvironmentFile /etc/tomcat/inventory.env được quản lý riêng, quyền root-only hoặc theo chính sách đọc hạn chế. Không thêm password trong dòng Environment= của file unit.

Một cách đặt quyền ví dụ:

~~~bash
sudo chown root:root /etc/systemd/system/tomcat-inventory.service
sudo chmod 0644 /etc/systemd/system/tomcat-inventory.service
sudo chown root:root /etc/tomcat/inventory.env
sudo chmod 0600 /etc/tomcat/inventory.env
~~~

Vì PID1/systemd manager đọc EnvironmentFile rồi tạo environment cho service process, file root-only vẫn có thể dùng với User=tomcat trên một system service thông thường. Tuy nhiên sau khi spawn, giá trị env vẫn có thể hiển thị trong process context; không biến file thành nơi lưu secret lý tưởng.

### 9.2. Kiểm tra cấu trúc unit

~~~bash
sudo systemd-analyze verify /etc/systemd/system/tomcat-inventory.service
sudo systemctl daemon-reload
sudo systemctl cat tomcat-inventory.service
~~~

systemd-analyze verify giúp phát hiện nhiều lỗi cú pháp, dependency hoặc tham số không được hỗ trợ. Nó **không chạy ứng dụng**, không kiểm tra mọi filesystem permission, không bảo đảm JAVA_HOME là JDK thật và không chứng minh WAR init thành công.

systemctl daemon-reload yêu cầu systemd nạp lại unit files và dependency graph. Nếu chỉ thay nội dung EnvironmentFile, thường cần restart service để process mới nhận môi trường; daemon-reload không cần thiết chỉ vì value trong env file thay đổi mà unit directive không đổi. **daemon-reload khác restart**.

### 9.3. Enable và start

~~~bash
sudo systemctl enable --now tomcat-inventory.service
sudo systemctl status tomcat-inventory.service --no-pager
sudo systemctl is-enabled tomcat-inventory.service
sudo systemctl is-active tomcat-inventory.service
~~~

enable --now tạo boot dependency theo [Install] và khởi động ngay. Nếu muốn kiểm soát hai thao tác riêng:

~~~bash
sudo systemctl enable tomcat-inventory.service
sudo systemctl start tomcat-inventory.service
~~~

systemctl enable không đồng nghĩa service đang chạy. systemctl start có thể trả exit 0 sau khi executable được start nhưng ứng dụng vẫn đang init WAR; phải dùng readiness probe thực.

### 9.4. Chứng minh Connector và ứng dụng hoạt động

Giả sử server.xml dùng HTTP Connector bind loopback 8080 và ứng dụng cung cấp endpoint readiness riêng:

~~~bash
sudo systemctl show tomcat-inventory.service -p MainPID -p SubState -p Result
ss -ltnp | grep ':8080'
curl --fail --silent --show-error \
  --max-time 5 \
  http://127.0.0.1:8080/inventory/health/ready
~~~

Endpoint ở đây là **ví dụ API do ứng dụng tự implement**, không phải endpoint Tomcat tự có. Nếu Tomcat Connector được cấu hình port khác hoặc chỉ HTTPS, thay URI tương ứng và kiểm tra certificate. Nếu cần quyền xem PID trong ss, sử dụng công cụ và permissions phù hợp.

Readiness nên phản ánh các dependency thiết yếu và app startup state; nó không nên thực hiện truy vấn database nặng mỗi lần được probe. Số HTTP status 200 có thể vẫn không chứng minh business workflow hoàn chỉnh nếu endpoint kiểm tra quá hời hợt.

### 9.5. Kiểm tra sau reboot

Để xác nhận enable có hiệu lực:

1. Kiểm tra unit đã enabled, các mount cần thiết sẵn sàng, service account/permissions đúng.
2. Thực hiện reboot chỉ trong **maintenance window trên môi trường được cấp phép**, không reboot production tùy tiện.
3. Khi host trở lại, xác nhận systemctl is-active và MainPID/uptime đã thay đổi.
4. Kiểm tra health endpoint, logs, database connectivity và traffic flow.
5. Kiểm tra không có duplicate Tomcat process hoặc port conflict do init script cũ.

Nếu dùng VM autoscaling, cân nhắc kiểm tra systemd và readiness như một phần bootstrap smoke test. Một unit có thể enabled nhưng không start nếu filesystem mount, env file hoặc network boot ordering thay đổi.

## 10. Thao tác thường dùng với systemctl

| Lệnh | Mục đích | Lưu ý |
|---|---|---|
| systemctl status tomcat-inventory | State, MainPID, recent logs | Một phần log bị cắt; dùng journalctl để xem |
| systemctl start tomcat-inventory | Khởi động service | Có thể chưa app-ready |
| systemctl stop tomcat-inventory | Dừng theo policy | Có thể làm mất availability nếu chỉ có một node |
| systemctl restart tomcat-inventory | Stop rồi start | Tạo downtime hoặc session impact nếu không draining |
| systemctl reload tomcat-inventory | Gọi ExecReload nếu có | **Không mặc định** hỗ trợ reload Tomcat JVM config |
| systemctl daemon-reload | Đọc lại unit definitions | Không tự restart JVM |
| systemctl enable tomcat-inventory | Bật ở boot target | Không tự start nếu thiếu --now |
| systemctl disable tomcat-inventory | Tắt autostart | Không tự stop nếu thiếu --now |
| systemctl cat tomcat-inventory | Xem unit và drop-ins có hiệu lực | Không có nghĩa xem mọi env values an toàn |
| systemctl show tomcat-inventory | Thuộc tính đã parse | Có thể chứa env/config nhạy cảm |
| systemctl reset-failed tomcat-inventory | Xóa trạng thái failed/rate limit khi phù hợp | Không chữa root cause |

Trong những lệnh ngắn có tên service bỏ hậu tố .service, systemctl thường tự suy ra đơn vị phù hợp; với tài liệu/runbook chính thức, ghi đầy đủ tomcat-inventory.service giúp tránh nhập nhằng.

### 10.1. Cập nhật JVM flags an toàn

Ví dụ thay -Xmx512m thành -Xmx1024m trong /etc/tomcat/inventory.env:

1. Lưu bản cấu hình cũ bằng quy trình quản lý thay đổi.
2. Kiểm tra memory budget (heap + native + direct + thread stacks + Metaspace) so với host/cgroup limit.
3. Cập nhật file env, giữ permissions và validate cú pháp.
4. Drain node khỏi LB nếu cần.
5. Restart đúng service unit; chỉ daemon-reload nếu unit file hoặc drop-in thay đổi.
6. Xác minh JVM flags thực, MainPID mới, readiness, GC/memory và error rate.
7. Rollback nếu p95/p99, OOMKilled hoặc request failures xấu đi.

**Không kỳ vọng JVM đang chạy tự nhận -Xmx mới** chỉ vì bạn sửa EnvironmentFile. Những options truyền lúc khởi động JVM chỉ có hiệu lực trên process mới.

### 10.2. systemctl reload không tự nạp server.xml/JVM flags

Nếu unit không khai báo ExecReload, systemctl reload thường không hỗ trợ theo ý người vận hành. Tomcat còn có một số cơ chế reload cho webapp Context hoặc quản trị qua Manager, nhưng đó **không phải full JVM restart**, cũng không có nghĩa các biến môi trường, JVM heap hoặc Connector XML đều được nạp lại an toàn.

Khi chỉnh server.xml, JVM flags, JAVA_HOME, catalina.properties hoặc service hardening, dùng deployment procedure/rolling restart được thiết kế. Không xây một ExecReload=kill -HUP mà chưa xác minh ứng dụng/JVM hiểu SIGHUP là reload hợp lệ.

### 10.3. Override riêng bằng drop-in

systemd hỗ trợ drop-ins ở thư mục đơn vị tương ứng, và systemctl edit:

~~~bash
sudo systemctl edit tomcat-inventory.service
~~~

Ví dụ một override hợp lệ:

~~~ini
[Service]
RestartSec=20s
~~~

Sau khi ghi drop-in, cần daemon-reload và restart khi thay đổi thuộc tính chỉ có hiệu lực với process mới. Dùng systemctl cat để thấy cả base unit và drop-ins. Không sửa unit do package manager quản lý tại /usr/lib/systemd/system hoặc /lib/systemd/system nếu có thể dùng /etc/systemd/system drop-in, vì nâng package có thể ghi đè.

Một số directives dạng danh sách, ví dụ ExecStart, cần reset bằng một assignment rỗng trước khi đặt giá trị mới:

~~~ini
[Service]
ExecStart=
ExecStart=/opt/tomcat/current/bin/catalina.sh run
~~~

Chỉ làm khi thật sự thay ExecStart; với service đơn giản, duy trì một nguồn cấu hình rõ ràng sẽ dễ audit hơn nhiều drop-ins cạnh tranh.

## 11. Logs: journald, JULI và access logs

### 11.1. Quan sát logs của systemd unit

~~~bash
sudo journalctl -u tomcat-inventory.service -n 100 --no-pager
sudo journalctl -u tomcat-inventory.service -f
sudo journalctl -u tomcat-inventory.service --since "2026-11-28 09:00:00"
~~~

Ví dụ timestamp ở trên chỉ minh họa syntax filter; khi điều tra, dùng đúng incident time và timezone. journalctl -f là một lệnh **theo dõi tương tác liên tục**; thoát khi đã đủ bằng chứng, không để nó chạy trong CI job không có timeout.

### 11.2. Tomcat JULI và logs dưới BASE

Các handler trong CATALINA_BASE/conf/logging.properties có thể viết file logs trong BASE/logs, ví dụ catalina.YYYY-MM-DD.log, localhost.YYYY-MM-DD.log hoặc app-specific logs, tùy config. AccessLogValve có log riêng nếu bật. Chúng không được đảm bảo tự xuất hiện đầy đủ trong journal khi Tomcat dùng JULI file handlers.

Điểm kiểm tra:

- Có ghi stdout/stderr vào journal hay một cơ chế thu log khác?
- JULI logs có nằm tại BASE/logs đúng instance không?
- Access logs đã bật theo request/response policy và không ghi credentials/PII?
- Disk quota, rotation, retention và quyền đọc log theo đúng nhu cầu?
- Thời gian log có timezone/clock consistent với proxy/database/traces?

Không thêm hai FileHandlers và Stdout handlers rồi đếm cùng một event hai lần mà không chủ ý; monitoring pipeline có thể ingest duplicate và làm sai log-based metrics.

### 11.3. Java GC logs

Ví dụ trên JDK hỗ trợ Unified Logging:

~~~text
-Xlog:gc*,safepoint:file=/srv/tomcat/inventory/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Đặt flag trong CATALINA_OPTS theo đúng cú pháp/quoting đã kiểm tra, bảo đảm JVM user có quyền ghi và đã có quota/rotation. Không mặc định JDK 8 cũ hỗ trợ cú pháp này. Đối với production, phân tích GC alongside heap, CPU, direct memory và container limits thay vì chỉ đọc một log line.

### 11.4. Không log bí mật hoặc môi trường đầy đủ

Tránh dump env và JVM system properties nguyên văn vào journal: JDBC URL có thể chứa password, API keys hoặc token. Khi cần điều tra, chỉ xuất các **tên config và thông số an toàn**, ví dụ JDK version, CATALINA_BASE và heap max; không in Authorization, Cookie hoặc key material.

## 12. Stop, SIGTERM và graceful shutdown

### 12.1. Từ systemctl stop tới JVM shutdown

Với Type=exec hoặc simple và ExecStart=catalina.sh run:

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant L as Load balancer
    participant S as systemd
    participant J as JVM/Tomcat
    O->>L: Đưa node khỏi route mới / bắt đầu drain
    L-->>O: Đã giảm traffic theo chính sách
    O->>S: systemctl stop tomcat-inventory
    S->>J: SIGTERM
    J->>J: JVM shutdown hooks / Catalina stop
    J->>J: Stop Connectors, Contexts, resources
    J-->>S: Main process exits
    S-->>O: Unit inactive
~~~

Đây là luồng mục tiêu. Trình tự lifecycle cụ thể phụ thuộc Tomcat/JDK version và cấu hình, nhất là request bất đồng bộ, background tasks, JDBC pool, native libraries. Một SIGTERM bình thường cho JVM cơ hội thực thi shutdown hooks; **SIGKILL thì không**. Sau TimeoutStopSec, systemd có thể ép kết thúc còn lại theo policy.

### 12.2. Shutdown timeout phải có ngân sách

Giả sử:

- LB draining cần tối đa 15 giây.
- Một request nghiệp vụ đã bắt đầu có deadline 20 giây.
- Các resources cần 5–10 giây để đóng.
- systemd TimeoutStopSec đặt 60 giây.

Đây là số minh họa; quyết định thực tế cần dựa trên p99 request duration, async work, application shutdown hooks và SLO của deployment. Nếu service luôn kẹt trong shutdown, tăng TimeoutStopSec vô hạn chỉ kéo dài outage; phải tìm executor, connection hoặc thread không đóng.

### 12.3. systemd stop không tự thực hiện LB draining

systemd quản lý process cục bộ; nó không tự biết Nginx/HAProxy/cloud LB nào đang route request vào Tomcat. Để rolling maintenance:

1. Đặt node không ready hoặc rút khỏi upstream theo cơ chế đã được phê duyệt.
2. Chờ backend active connections/in-flight requests giảm theo policy.
3. Gọi systemctl stop cho **một node**.
4. Kiểm tra process đã exit, không còn port listener và app-owned threads.
5. Deploy/upgrade rồi start, kiểm tra readiness trước khi thêm lại traffic.

Nếu service chỉ có một node, stop gây downtime. Cần maintenance window, failover capacity hoặc phương án rolling topology phù hợp; systemctl không tự tạo HA.

### 12.4. Khi nào dùng KillMode khác mặc định?

systemd mặc định quản lý toàn bộ cgroup của unit; trong một service Tomcat bình thường không nên spawn thêm JVM nền không thuộc quyền kiểm soát. Thay KillMode=process có thể để lại child/helper processes, port và leaked resources sau stop. Chỉ thay theo yêu cầu cụ thể, có bằng chứng ownership và test shutdown.

Không dùng KillSignal=SIGKILL làm lựa chọn bình thường vì ngăn JVM cleanup. Dùng systemctl kill hoặc force-stop chỉ theo incident runbook khi graceful shutdown đã thất bại và đã đánh giá side effects.

### 12.5. Shutdown port của Tomcat

server.xml có cấu hình Server shutdown port; một số triển khai đặt port=-1 để vô hiệu đường shutdown socket. Điều này không ngăn systemd gửi SIGTERM tới JVM foreground. Nếu chọn ExecStop=catalina.sh stop, phải hiểu cách command đó sử dụng shutdown port/PID file và hành vi khi port bị disabled.

Đừng mở shutdown port ra mạng công khai. Nó là một giao diện quản trị nhạy cảm; an toàn hơn là không phụ thuộc vào một socket shutdown không được bảo vệ cho điều phối service.

## 13. Restart loops, giới hạn tốc độ và failure recovery

### 13.1. Lỗi liên tiếp sẽ thế nào?

Một unit dùng Restart=on-failure sẽ cố chạy lại khi Java process exit bất thường theo policy. Nếu JDK path sai, WAR lỗi init khiến process thoát, hoặc Connector port bị chiếm, việc restart có thể lặp lại.

Ví dụ:

~~~text
10:00:00 systemd starts Tomcat
10:00:01 JVM fails to bind HTTP 8080
10:00:01 Process exits non-zero
10:00:11 Restart attempt 1
10:00:12 Same failure
10:00:22 Restart attempt 2
... startup burst limit may be reached
~~~

**Restart không sửa root cause.** Nó có thể làm đầy log/disk, spam metrics và tạo áp lực lên DB, JNDI, caches, classloading hoặc session recovery nếu app chạy một phần trước khi fail.

### 13.2. Start limit

Các phiên bản systemd hỗ trợ rate limiting của việc start:

~~~ini
[Unit]
StartLimitIntervalSec=120
StartLimitBurst=5

[Service]
Restart=on-failure
RestartSec=10s
~~~

Đây là ngưỡng ví dụ để giới hạn số lần start trong một khoảng thời gian, không phải SLO chung. Đặt quá thấp có thể ngăn phục hồi khi một dependency mạng thoáng qua, quá cao có thể tạo restart storm. Cấu hình thích hợp phụ thuộc failure frequency và alerting.

Khi gặp result=start-limit-hit, đừng chỉ chạy systemctl reset-failed rồi khởi động lại liên tục; trước tiên tìm lỗi gốc và sửa cấu hình. reset-failed là thao tác xóa trạng thái thất bại/rate counter theo semantics systemd, không giải quyết JDK/WAR/port lỗi.

### 13.3. Khi nào không restart tự động?

- Application đang thực hiện migration/schema change không an toàn để lặp lại.
- Một lỗi dữ liệu/config cố định sẽ luôn tái phát, cần dừng và alert.
- Dịch vụ có side effects không idempotent khi startup, phải sửa ứng dụng.
- Host memory cạn kiệt, nhiều JVMs cùng auto-restart làm tình hình tệ hơn.

Trong các hệ thống này, giảm auto-restart hoặc dùng cảnh báo/supervisor policy khác có thể phù hợp; quyết định thuộc reliability design, không phải đặt always mặc định.

### 13.4. JVM OutOfMemoryError và systemd restart

Java OutOfMemoryError đôi khi xảy ra trên request thread mà JVM không exit. Khi đó systemd vẫn thấy MainPID sống và không restart chỉ vì một dòng OOME xuất hiện trong log. Nếu policy đòi JVM exit sau OOME, một số JDK HotSpot có flag -XX:+ExitOnOutOfMemoryError hoặc -XX:+CrashOnOutOfMemoryError; chúng có tác động lên availability và crash artifact, phải thử trên staging.

Ngược lại, Linux OOM killer/cgroup có thể SIGKILL JVM không cho shutdown hooks hoàn thành. systemd thấy process chết bất thường và có thể restart theo policy, nhưng cần capacity/heap/native budget để tránh một vòng OOMKilled→restart vô hạn.

## 14. Resource controls: file descriptors, memory và tasks

### 14.1. systemd cgroup budget khác JVM flags

| Giới hạn | Điều khiển | Lưu ý |
|---|---|---|
| -Xmx | Java heap max | Không bao gồm toàn bộ native/JVM RSS |
| -XX:MaxDirectMemorySize | Một số đường cấp phát direct ByteBuffer | Không áp mọi JNI/native allocations |
| MemoryMax= | Cgroup memory limit ở systemd | Chạm limit có thể OOMKill process |
| TasksMax= | Giới hạn tasks/threads của unit cgroup | ThreadPool, platform threads, GC/JIT threads tính vào |
| LimitNOFILE= | Per-process fd limit | Sockets, logs, files và libraries cùng dùng |
| CPUQuota= / CPUWeight= | Cgroup CPU controls | Có thể tăng p99 nếu throttle cao |
| TimeoutStartSec= / TimeoutStopSec= | Startup/stop timeouts | Không thay ứng dụng readiness/SLO |

Nếu MemoryMax=1G nhưng -Xmx=1G, JVM còn cần Metaspace, direct buffers, native stacks, code cache và GC runtime. Process có thể bị OOMKilled trước khi heap đầy. Không dùng cùng một con số cho cgroup memory và heap max nếu chưa đo native headroom.

### 14.2. Ví dụ resource budget

~~~ini
[Service]
MemoryMax=2G
TasksMax=1024
LimitNOFILE=65535
~~~

Các ngưỡng chỉ minh họa và có thể không phù hợp với workload thật. Tomcat có request Executor, async threads, JDBC pool, metrics agents, GC/JIT threads, network buffers và session objects; cần đặt ngân sách dựa trên monitoring và thử tải.

Không coi systemd MemoryMax là cấu hình tự động resize JVM heap; nếu dùng JVM ergonomics theo container/cgroup, phải xác minh version Java nhận diện giới hạn đúng.

### 14.3. Kết quả khi TasksMax quá thấp

Nếu Tomcat maxThreads=400 nhưng TasksMax chỉ cho 256 tasks tính chung cả JVM/OS threads, một số requests hoặc background workers có thể lỗi unable to create native thread hoặc không tạo đủ pool threads. Tăng maxThreads lúc này không giúp.

Kiểm tra:

~~~bash
systemctl show tomcat-inventory.service -p TasksCurrent -p TasksMax
systemctl show tomcat-inventory.service -p MemoryCurrent -p MemoryMax
systemctl show tomcat-inventory.service -p LimitNOFILE
~~~

Một số properties/outputs có thể khác theo version hoặc quyền truy cập. Khi cần, đối chiếu cgroup files và process limits trên host đúng.

### 14.4. CPU limits và tail latency

Nếu CPUQuota quá thấp, GC threads, request processing và TLS handshake có thể bị throttle, gây p95/p99 tăng. CPUWeight tương đối chỉ có nghĩa khi tranh tài nguyên trong hierarchy; không dùng nó thay cho yêu cầu xác định throughput.

Sau khi đổi unit resource directives, restart/verify behavior theo semantics; đừng chỉ xem systemctl status “active” rồi kết luận service không bị throttling.

## 15. Hardening systemd: tăng dần và kiểm thử

Tomcat nhận HTTP requests và có thể triển khai nhiều WAR. Đặt quyền tối thiểu quan trọng, nhưng thêm sandbox directives sai có thể làm JSP compilation, upload, certificate loading hoặc JDBC native libraries hỏng.

### 15.1. Những lựa chọn thường cân nhắc

| Directive | Lợi ích | Rủi ro tương thích |
|---|---|---|
| User=tomcat / Group=tomcat | Không chạy root | File permissions, low ports |
| UMask=0027 | Giảm quyền files mới | Application có thể kỳ vọng chia sẻ file |
| NoNewPrivileges=yes | Ngăn tăng quyền qua exec | Helper có đặc quyền không chạy |
| PrivateTmp=yes | Cô lập /tmp và /var/tmp | App chia sẻ temp với process khác có thể hỏng |
| ProtectSystem=strict | Đặt nhiều filesystem paths read-only | Tomcat cần viết work/logs/temp/webapps tùy config |
| ProtectHome=yes | Hạn chế đọc home directories | Nếu BASE/JDK/app data nằm trong /home sẽ bị chặn |
| ReadWritePaths=... | Mở các vùng writable cần thiết khi ProtectSystem bật | Phải liệt kê đủ directories |
| RestrictAddressFamilies=... | Giảm các socket families khả dụng | DNS/Unix sockets/JMX/native cần family tương ứng |
| CapabilityBoundingSet=... | Giới hạn Linux capabilities | Binding cổng thấp, native tools |
| SystemCallFilter=... | Hạn chế syscalls | JVM/GC/JIT/native libraries có thể cần syscalls bị chặn |

Không bật tất cả trong một lần deploy. Bắt đầu từ service user/permissions, sau đó thêm từng directive trên staging, chạy test startup, HTTP, TLS, JSP, JNDI, uploads, thread dumps và graceful stop.

### 15.2. Ví dụ hardening mở rộng có điều kiện

~~~ini
[Service]
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ReadWritePaths=/srv/tomcat/inventory/logs
ReadWritePaths=/srv/tomcat/inventory/work
ReadWritePaths=/srv/tomcat/inventory/temp
~~~

Điều này chỉ phù hợp **nếu** WAR/webapps không cần ghi lúc runtime và các đường dẫn thực đã được tạo. Nếu Tomcat tự giải nén WAR, dùng autoDeploy, hoặc app ghi uploads tại path khác, cần thiết kế lại writable paths/Host config thay vì vô hiệu quyền bảo vệ tùy tiện.

Một số paths có thể được systemd tự tạo qua StateDirectory, CacheDirectory, LogsDirectory, RuntimeDirectory khi phù hợp version/distro; nếu dùng, phải hiểu đường dẫn mặc định, owner và sự tương tác với CATALINA_BASE. Chúng không tự đặt CATALINA_HOME/BASE theo suy đoán.

### 15.3. Không chạy Tomcat bằng root chỉ để bind 443

Đối với ứng dụng có TLS termination ở reverse proxy, Tomcat có thể bind loopback/non-privileged port như 8080/8443 và để Nginx/HAProxy phục vụ 443. Nếu Tomcat cần trực tiếp bind cổng thấp, phải đánh giá socket activation hoặc capability cụ thể theo policy, tránh chạy cả JVM bằng root.

Không thêm AmbientCapabilities=CAP_NET_BIND_SERVICE nếu không có nhu cầu thực hoặc chưa kiểm thử; quyền mở cổng thấp còn phụ thuộc kernel sysctl và container/network topology.

### 15.4. SELinux/AppArmor và ownership

Ngay cả khi chmod/chown đúng, policy MAC có thể chặn file hoặc socket; trong audit logs có thể thấy AVC denials. Không tắt SELinux/AppArmor toàn host để “sửa nhanh” mà chưa xác định context/label, policy và path cần cho Tomcat. Dùng quy trình security team được cấp quyền để điều chỉnh policy.

### 15.5. Bảo vệ RMI/JMX/Manager endpoints

systemd service riêng không tự ngăn Tomcat Manager, JMX/RMI hoặc shutdown port bị expose. Kiểm tra Connector bind addresses, firewall/security group, TLS/auth/RBAC và health endpoint accessibility. Không truyền JMX remote port/password qua world-readable unit hoặc bật unauthenticated JMX chỉ để lấy metrics.

## 16. Biến môi trường của ứng dụng và JVM system properties

### 16.1. Ba loại cấu hình nên phân biệt

| Loại | Ví dụ | Ai thường đọc |
|---|---|---|
| Tomcat script environment | CATALINA_HOME, CATALINA_BASE, CATALINA_OPTS | catalina.sh và startup scripts |
| JVM system properties | -Dapp.env=production, -Duser.timezone=UTC | Java runtime và application qua System.getProperty |
| Application environment | APP_ENV=production, INVENTORY_FEATURE_X=false | Application/framework qua System.getenv hoặc config binding |

Đây là ba lớp liên quan nhưng không đồng nhất. Biến APP_ENV xuất hiện trong environment của process không tự trở thành System.getProperty("app.env"). Tương tự, -Dapp.env=production chỉ được ứng dụng nhìn thấy theo Java system property, không biến thành environment variable APP_ENV.

### 16.2. Ví dụ Java đọc hai nguồn

~~~java
String env = System.getenv("APP_ENV");
String property = System.getProperty("app.env");
System.out.printf("APP_ENV=%s; app.env=%s%n", env, property);
~~~

Đây là ví dụ trên dữ liệu **không nhạy cảm**. Không dùng cách in tương tự cho DB passwords, API keys hoặc tokens; stdout/stderr có thể được ghi vào journal và gửi tới central logging.

### 16.3. JVM flags có thể chứa nhiều giá trị

Ví dụ:

~~~text
CATALINA_OPTS="-Xms512m -Xmx1024m -Dapp.env=production -Duser.timezone=UTC"
~~~

Tomcat script xử lý CATALINA_OPTS thành Java command line. Nếu một property cần **giá trị chứa spaces, dấu nháy hoặc ký tự shell đặc biệt**, shell evaluation trong catalina.sh có thể gây tách argument ngoài mong muốn. Không chỉ viết file env theo cú pháp systemd hợp lệ rồi tin JVM nhận đúng arguments; hãy xác minh command line thực tế và giá trị property an toàn.

Khi cấu hình JVM arguments phức tạp, có thể cần wrapper được quản lý cẩn thận, JVM argument file hoặc phương án config được framework hỗ trợ. Tránh sử dụng user-controlled string trong CATALINA_OPTS vì có thể biến thành shell injection risk thông qua startup script.

### 16.4. setenv.sh khác EnvironmentFile

Ví dụ Tomcat BASE/bin/setenv.sh:

~~~sh
JAVA_HOME=/usr/lib/jvm/java-17-openjdk
CATALINA_OPTS="-Xms512m -Xmx1024m -Dapp.env=production"
export JAVA_HOME CATALINA_OPTS
~~~

Đây là **shell script được catalina.sh source**, nên có thể dùng shell variable expansion, conditionals hoặc tham số được tính toán. Nhưng nếu tổ chức đã đặt cùng flags trong EnvironmentFile, một setenv.sh còn sót lại có thể âm thầm ghi đè. Nên chọn một chiến lược:

- **Mô hình A:** systemd EnvironmentFile là nguồn chính, không để setenv.sh tùy tiện.
- **Mô hình B:** systemd quản lý HOME/BASE, setenv.sh quản lý Java flags, file này được kiểm soát/versioned.
- **Mô hình C:** orchestration/secret management inject một phần biến, ứng dụng đọc config riêng; precedence phải tài liệu hóa.

Không dùng trực tiếp setenv.sh làm EnvironmentFile= nếu file chứa cú pháp shell như export, if, source hoặc phép nội suy. Hai parser khác nhau.

### 16.5. Cấu hình JNDI và database

Nếu Tomcat có Resource trong CATALINA_BASE/conf/context.xml hoặc Context descriptor, cần kiểm soát JDBC driver trong BASE/lib/HOME/lib đúng classloader, JNDI resource name và credentials. Không mặc định biến DB_URL trong EnvironmentFile sẽ tự được Tomcat JNDI DataSource đọc: điều đó phụ thuộc cấu hình factory hoặc framework ứng dụng.

Một service có thể start thành công dù JNDI lookup thất bại tại Servlet initialization hoặc request đầu tiên. Readiness test nên kiểm tra dependency theo hợp đồng ứng dụng, không chỉ ping HTTP Connector.

## 17. Nhiều Tomcat instances trên một host

Một Tomcat HOME có thể dùng nhiều BASE instances. Đây là trường hợp rất phù hợp với systemd template units nếu số instance và cách naming có quy tắc.

### 17.1. Bố cục đa instance

~~~text
/opt/tomcat/current/
/srv/tomcat/inventory/
  conf/server.xml     # Connector 8081, shutdown policy riêng
  webapps/
  logs/
  temp/
  work/
/srv/tomcat/orders/
  conf/server.xml     # Connector 8082
  webapps/
  logs/
  temp/
  work/
/etc/tomcat/inventory.env
/etc/tomcat/orders.env
~~~

Các instances cần không trùng Connector ports, JMX ports, JVM debug ports, PID files, logging paths hoặc mutable temp/work directories. Nếu cùng dùng user tomcat, mức cách ly giữa hai ứng dụng yếu hơn so với dùng service account riêng cho mỗi instance.

### 17.2. systemd template unit minh họa

Tại /etc/systemd/system/tomcat@.service:

~~~ini
[Unit]
Description=Apache Tomcat instance %i
After=network.target

[Service]
Type=exec
User=tomcat
Group=tomcat
UMask=0027
Environment="CATALINA_HOME=/opt/tomcat/current"
Environment="CATALINA_BASE=/srv/tomcat/%i"
EnvironmentFile=/etc/tomcat/%i.env
WorkingDirectory=/srv/tomcat/%i
ExecStart=/opt/tomcat/current/bin/catalina.sh run
Restart=on-failure
RestartSec=10s
TimeoutStopSec=60s
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
~~~

%i là systemd instance specifier, **không phải cú pháp của Bash**. Chỉ dùng các instance names được hệ thống quản trị cho phép; nếu tên chứa các ký tự cần escaping, kiểm tra quy tắc systemd-escape và khác biệt giữa %i/%I. Cần tạo user, directory, env files và conf của từng instance trước khi start.

Ví dụ:

~~~bash
sudo systemctl daemon-reload
sudo systemctl enable --now tomcat@inventory.service
sudo systemctl enable --now tomcat@orders.service
~~~

Hai service cùng dùng Tomcat binaries nhưng có BASE và biến môi trường khác nhau. Họ vẫn chia sẻ host CPU/RAM/network; cần đặt memory quotas, fd limits và port allocations có chủ đích.

### 17.3. Service account riêng cho nhiều tenants

Nếu inventory và orders thuộc hai trust domains hoặc vận hành bởi những nhóm khác nhau, nên xem xét tài khoản riêng và filesystem ACL riêng, không dùng chung User=tomcat theo mẫu. Template có thể dùng User=tomcat-%i **nếu** các accounts thật được provision tương ứng và deployment policy bảo đảm, nhưng đây là quyết định bảo mật cần review.

Tránh dùng cùng thư mục work/temp/logs cho hai instances; stale session serialization/JSP compiled classes có thể gây lỗi khó chẩn đoán sau upgrade.

### 17.4. TOMCAT_HOME symlink và nâng version

Khi chuyển /opt/tomcat/current từ release cũ sang release mới, đang chạy JVM **không tự thay đổi bytecode/JAR đã nạp**. Muốn áp dụng version mới, phải restart theo quy trình kiểm chứng. Cần test tương thích server.xml, web.xml, CATALINA_BASE/lib, Java version và WARs trước khi đổi symlink.

Đừng thay symlink đồng thời trên tất cả nodes rồi restart toàn bộ cùng lúc nếu yêu cầu HA. Kiểm tra từng node/instance theo canary, có rollback path tới version cũ và lưu cấu hình đầy đủ.

## 18. Phối hợp service với database, proxy và filesystem mounts

### 18.1. Dựa vào unit ordering đúng mức

After=network-online.target không chờ DB remote ready. Nếu ứng dụng yêu cầu shared storage mount cho uploads/temp, systemd có thể dùng RequiresMountsFor= hoặc dependency được suy từ WorkingDirectory/ReadWritePaths theo docs/version; phải kiểm tra mount cụ thể. Không dùng After=postgresql.service khi PostgreSQL là managed cloud DB.

Một app Java nên:

- Có connection timeout và retry/backoff hợp lý cho dependencies chưa sẵn sàng.
- Không retry vô hạn giữ startup thread rồi hệ thống tưởng app đã ready.
- Có readiness phản ánh dependencies thiết yếu, liveness không quá phụ thuộc DB để tránh restart storm.
- Không cho startup migration phá database khi nhiều nodes cùng khởi động mà thiếu lock/coordination.

### 18.2. Reverse proxy và forwarded headers

Nếu Nginx/HAProxy phục vụ TLS 443 còn Tomcat dùng 127.0.0.1:8080, systemd unit không tự cấu hình proxy routing hoặc RemoteIpValve. Hãy kiểm tra:

- Tomcat Connector address/port thực.
- Nginx upstream health, retries và graceful draining.
- X-Forwarded-Proto/Forwarded được chấp nhận **chỉ từ proxy tin cậy**.
- Redirect Location, Host/Scheme và session cookie Secure flags.
- Access logs giữa proxy và Tomcat có correlation ID phù hợp.

Tomcat có thể trả 200 ở localhost nhưng người dùng vẫn gặp 502/504 do proxy upstream sai cổng hoặc app chưa ready.

### 18.3. DNS và transient dependency failures

Đặt After=network-online.target không bảo đảm external DNS trả lời hay một API bên ngoài hoạt động sau reboot. Ứng dụng cần phân biệt “dependency temporarily unavailable” với “invalid configuration” và chọn behavior phù hợp: retry có giới hạn, fail startup hoặc degrade capability.

systemd Restart=on-failure chỉ là cơ chế cuối, không phải thay cho circuit breakers, connection retries hay application readiness.

## 19. systemd trên host khác với Tomcat trong container

### 19.1. Khi chạy Docker/Kubernetes

~~~mermaid
flowchart LR
    A[Linux host với systemd] --> B[Docker/containerd/kubelet services]
    B --> C[Container runtime]
    C --> D[Tomcat/JVM PID 1 trong container]
    D --> E[Servlet/Connector]
~~~

Trong container điển hình, **container runtime** quản lý lifecycle của Tomcat process. Không cần chạy systemd trong chính container chỉ để giữ JVM sống. Dockerfile ENTRYPOINT/command và Kubernetes probes/rolling updates thay thế nhiều tác vụ của unit ở cấp ứng dụng.

### 19.2. Bảng đối chiếu

| Cần quản lý | systemd host/VM | Container/Kubernetes |
|---|---|---|
| Main process | ExecStart + Type=exec/simple | ENTRYPOINT/CMD |
| Variables | Environment, EnvironmentFile, credentials | env, ConfigMap, Secret, mounted files |
| Restart | Restart= và StartLimit | Docker restart policy / Kubernetes controllers |
| Memory/CPU | MemoryMax/CPUQuota/cgroup | limits/requests và container cgroup |
| Health/readiness | Health script/external LB/monitor | readiness/liveness/startup probes |
| Logs | journald + file handlers | stdout/stderr pipeline + logging backend |
| User | User=tomcat | USER/runAsUser, securityContext |
| Rolling replacement | LB draining + systemctl automation | Deployment rollout strategy |

Một pod với Tomcat là PID 1 vẫn cần nhận SIGTERM và có thời gian dừng trước SIGKILL theo terminationGracePeriodSeconds. Nếu entrypoint là shell script không dùng exec hoặc không forward signals, graceful shutdown có thể bị lỗi tương tự service unit dùng startup.sh sai cách.

### 19.3. Tránh hai process supervisors

Không để systemd trên host restart Tomcat process bên trong container theo một đường, trong khi kubelet cũng đang restart container theo đường khác. Xác định **ai là chủ quản lifecycle**. Trên VM, thường là systemd; trên Kubernetes, là pod/container controller, còn host systemd chỉ quản lý kubelet/container runtime.

### 19.4. JVM memory headroom trong container

Ngay cả khi không dùng systemd unit trong container, bài học về heap vs native memory vẫn áp dụng. Nếu container memory limit=2 GiB, đặt -Xmx=2 GiB có thể gây OOMKilled do Metaspace, buffers, thread stacks và JIT. Cấu hình Java flags phải được truyền qua entrypoint/config phù hợp thay vì giả định CATALINA_OPTS luôn được sử dụng.

## 20. Thực hành trên staging: cấu hình và kiểm chứng một Tomcat service

**Giới hạn bài thực hành:** Chỉ thực hiện trên VM/staging được cấp phép và dùng WAR dữ liệu giả. Không chạy lệnh stop/reboot/restart vào một node production đang phục vụ traffic khi chưa có maintenance window, draining và kế hoạch rollback. Không tạo system user hoặc thay conf của một instance không thuộc quyền sở hữu.

### 20.1. Lab A — xác minh Java và cấu trúc Tomcat

Chuẩn bị các giá trị của môi trường staging:

~~~text
CATALINA_HOME=/opt/tomcat/current
CATALINA_BASE=/srv/tomcat/inventory
JAVA_HOME=/usr/lib/jvm/java-17-openjdk
SERVICE=tomcat-inventory.service
CONNECTOR_HTTP=127.0.0.1:8080
~~~

Đây là giá trị minh họa, có thể khác hoàn toàn trên host thực. Trước khi cài:

1. Kiểm tra Java executable tại JAVA_HOME/bin/java tồn tại và chạy.
2. Kiểm tra HOME chứa bin/catalina.sh, bin/bootstrap.jar, lib.
3. Kiểm tra BASE/conf có server.xml/web.xml và thư mục logs/temp/work.
4. Kiểm tra executable bit, owner/group, read/write permissions theo service account.
5. Kiểm tra Connector port 8080 chưa được service khác sử dụng.

**PASS:** user tomcat đọc được binaries/config và ghi được runtime paths, không có port conflict. Không cần start service để giả định preflight đã pass.

### 20.2. Lab B — EnvironmentFile không dùng Bash

Tạo /etc/tomcat/inventory.env bằng phương án quản lý file được cấp phép:

~~~text
JAVA_HOME=/usr/lib/jvm/java-17-openjdk
CATALINA_TMPDIR=/srv/tomcat/inventory/temp
CATALINA_OPTS="-Xms512m -Xmx1024m -Dapp.env=staging"
APP_ENV=staging
~~~

Ghi unit Type=exec/ExecStart=catalina.sh run như mục 7. Đừng dùng export hoặc $(...) trong file này. Đặt quyền file root-only, validate bằng systemd-analyze verify và systemctl cat. Không thêm database password giả vào EnvironmentFile chỉ để làm test dễ chạy; nếu ứng dụng cần credentials hãy dùng secret file/test secret store đúng policy.

### 20.3. Lab C — start và kiểm tra thực tế

~~~bash
sudo systemd-analyze verify /etc/systemd/system/tomcat-inventory.service
sudo systemctl daemon-reload
sudo systemctl start tomcat-inventory.service
sudo systemctl status tomcat-inventory.service --no-pager
sudo journalctl -u tomcat-inventory.service -n 60 --no-pager
~~~

Sau đó kiểm tra readiness endpoint **được ứng dụng cung cấp**. Nếu không có /inventory/health/ready, thay bằng HTTP endpoint có contract kiểm tra startup/Context thật. Không tự bịa một endpoint trong Tomcat distribution.

**PASS:** MainPID là JVM được khởi chạy, port bind đúng, Context/WAR healthy, request HTTP thật chạy thành công và log có source đúng.

### 20.4. Lab D — restart nhận flags mới

1. Ghi lại JVM heap max và JAVA_HOME hiện tại của process.
2. Sửa CATALINA_OPTS trong EnvironmentFile staging.
3. Restart service theo quy trình có kiểm soát.
4. Xem MainPID mới và flags trong JVM mới.
5. So sánh status, readiness và GC behavior.

Nếu chỉ sửa env file rồi chạy daemon-reload mà không restart, JVM đang chạy sẽ không đổi heap settings. Bài test cần cố ý quan sát điều này để hiểu **process environment được chụp lúc exec**, không phải liên kết sống với file config.

### 20.5. Lab E — dừng service an toàn

Trên staging:

~~~bash
sudo systemctl stop tomcat-inventory.service
sudo systemctl is-active tomcat-inventory.service
sudo journalctl -u tomcat-inventory.service -n 50 --no-pager
~~~

Kiểm tra process chính đã thoát, HTTP Connector không còn accept connection, app executor/JDBC resources đóng phù hợp. Nếu stop timeout, dùng thread dump/logs và phân tích lifecycle trước khi tăng TimeoutStopSec.

**PASS:** service inactive, không còn listener cũ/child JVM trôi nổi, có thể start lại mà không đụng port/PID stale.

### 20.6. Lab F — intentional failure trong môi trường cô lập

Chọn một lỗi **không làm ảnh hưởng host khác**, ví dụ trên staging đổi JAVA_HOME trỏ tới một thư mục JDK không tồn tại:

1. Backup EnvFile hiện hành.
2. Dùng môi trường test có rollback tự động, cập nhật path sai.
3. Restart unit một lần và kiểm tra failure cause qua journal.
4. Hoàn nguyên EnvFile và restart.
5. Xác minh service trở lại healthy, không mắc start-limit-hit.

Không tạo lỗi bằng cách xóa JDK/binaries đang dùng chung, chiếm cổng production hoặc cố OOMKill host. Mục tiêu là chứng minh systemd báo startup failure và runbook có thể khôi phục, không phải gây outage lớn.

### 20.7. Lab G — reboots và autostart

Chỉ trong maintenance window của staging VM:

1. Xác minh unit enabled.
2. Xác minh Network/mount dependencies cần thiết.
3. Reboot staging host bằng quy trình được phép.
4. Đợi host trở lại, kiểm tra is-active, logs, PID/uptime.
5. Gửi HTTP readiness request, kiểm tra database integration.

Nếu phụ thuộc managed DB, có thể cố tình startup khi database chưa ready trong một test isolation để quan sát retry/backoff/readiness, nhưng không ngắt DB dùng chung của đội khác.

## 21. Troubleshooting từ systemd tới Tomcat

### 21.1. Cây chẩn đoán

~~~mermaid
flowchart TD
    A[Tomcat không phục vụ request] --> B{systemctl is-active?}
    B -->|Không| C[systemctl status và journalctl]
    C --> D{Exec/User/env lỗi?}
    D -->|Có| E[Fix path, permission, EnvironmentFile]
    D -->|Không| F[Kiểm tra JVM exit, port, OOM, startup logs]
    B -->|Có| G{HTTP Connector bind/nhận request?}
    G -->|Không| H[server.xml, port, TLS, firewall, Connector logs]
    G -->|Có| I{Ứng dụng Context ready?}
    I -->|Không| J[WAR, ServletListener, JNDI, DB, classloader]
    I -->|Có| K[Proxy/LB, auth, dependency, endpoint errors]
~~~

Chọn nhánh có bằng chứng cụ thể. Một lỗi HTTP 502 tại Nginx có thể do upstream sai cổng hoặc không có healthy backend, không phải vì unit mất hiệu lực. Một unit active có thể vẫn trả 404 cho mọi request của /inventory vì Context fail.

### 21.2. systemd status và journal codes

Một số dạng lỗi hay gặp:

| Hiện tượng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| Failed at step EXEC | ExecStart path/permission/binary/shell interpreter lỗi | namei, file permissions, shebang, journal |
| Failed at step USER | User= không tồn tại hoặc account issue | getent passwd, user/group policy |
| Failed at step CHDIR | WorkingDirectory không tồn tại/không cho truy cập | ls/namei/mounts, service account |
| EnvironmentFile missing | File bắt buộc không tồn tại hoặc sai quyền/parse | unit property, file path, journal |
| Port 8080 in use | Duplicate Tomcat/another service | ss, process list, Connector config |
| Process exits 1 | JVM/Bootstrap/Context fatal error | startup stack trace, Catalina logs |
| Start request repeated too quickly | Start limit bị vượt do restart loop | Result, RestartSec, underlying exception |
| Stop timeout | App shutdown hooks/threads chưa xong | thread dump, task ownership, TimeoutStopSec |
| Unit active nhưng endpoint 404 | Context không deploy hoặc mapping sai | Context state, webapps, deployment logs |
| Unit active nhưng 502 qua proxy | LB/upstream mismatch hoặc app unavailable | proxy logs, local curl, readiness |
| OOMKilled/restarts | Cgroup/system memory, heap/native headroom | journal/kernel metrics, MemoryMax, JVM flags |

Các mã systemd cụ thể như 203/EXEC hoặc 217/USER có thể hữu ích nhưng phải đối chiếu status/journal thực; không kết luận chỉ từ một con số vì nguyên nhân phụ vẫn cần được kiểm tra.

### 21.3. Quy trình điều tra theo lớp

1. **Unit parse:** systemd-analyze verify, systemctl cat, systemctl show ExecStart/User/EnvironmentFiles.
2. **OS access:** user/group, file modes, parent directory traversal, SELinux/AppArmor denials.
3. **Launch:** JDK binary, CATALINA_HOME/BASE và setenv.sh precedence.
4. **JVM:** heap/native/threads, OOM/fatal exits, flags thực, Java version.
5. **Tomcat:** server.xml, Connector, JULI logs, Context deployment, classloader/JNDI.
6. **Application:** Servlet/Filter/Listener init, WAR version, database/auth dependencies.
7. **Traffic:** local readiness, reverse proxy target, forwarded headers, TLS/cookies.

Không bỏ qua lớp 1–3 rồi sửa application code nếu JVM thực chất chưa khởi động.

### 21.4. Đọc runtime process thay vì tin shell của operator

Một kỹ sư có thể gõ java -version thấy JDK 21, nhưng systemd service dùng JRE_HOME từ setenv.sh nên thực tế khởi động JDK 17. Cần đo:

~~~bash
systemctl show tomcat-inventory.service -p MainPID -p ExecStart
# Thay PID_THUC_TE bằng MainPID thu từ systemctl.
readlink -f /proc/PID_THUC_TE/exe
ps -o pid,ppid,rss,etime,args -p PID_THUC_TE
~~~

Lệnh ps args có thể lộ JVM flags/paths/secret values; chỉ dùng trong terminal hoặc output được bảo vệ. Không dùng ps output nguyên văn cho báo cáo public. Một số container/procfs hidepid policies giới hạn truy cập và cần kỹ thuật phù hợp.

### 21.5. Lỗi service start rồi exit ngay

Nguyên nhân có thể:

- Dùng catalina.sh start dưới Type=simple; script parent thoát ngay, JVM child không được tracking như kỳ vọng.
- Chọn JAVA_HOME sai, thiếu JDK hoặc executable permission.
- CATALINA_BASE/conf/server.xml thiếu hoặc invalid.
- Connector bind error, port conflict.
- Native library/Java classloader lỗi khi bootstrap.
- JVM options unsupported sau khi nâng JDK, ví dụ GC logging option cũ.

Sửa cơ chế foreground/lifecycle hoặc root cause tương ứng; đừng thêm sleep 30 để “giữ service sống”.

### 21.6. Lỗi Permission denied tại work/logs/temp

Đọc đúng path trong exception, kiểm tra service User/Group, quyền traverse của từng parent directory và nếu có ProtectSystem/ReadWritePaths. Với SELinux/AppArmor, kiểm tra MAC audit logs. Không chmod -R 777 để test; điều đó tạo bề mặt rủi ro và che lỗi ownership thật.

Nếu Tomcat cố unpack WAR vào webapps dưới read-only policy, cần chọn giải pháp deploy/exploded app được quản lý hoặc giới hạn quyền ghi có chủ đích, không tắt mọi hardening toàn unit.

### 21.7. NoClassDefFoundError sau khi upgrade Tomcat

Một bản Tomcat 10.1 dùng jakarta.servlet.*, nhưng WAR cũ vẫn phụ thuộc javax.servlet.*. systemd start thành công, Connector active nhưng Context fail. Kiểm tra WAR namespace, dependency tree, classloader và framework compatibility; không tăng RestartSec để chữa class mismatch.

### 21.8. Log không xuất hiện trong journal

Có thể Tomcat JULI file handler ghi vào BASE/logs thay vì stdout. Hoặc application logback/slf4j có appender riêng. Đọc logging.properties/application logging config rồi xác định pipeline; StandardOutput=journal không bắt buộc redirect mọi Java logging implementation.

### 21.9. File EnvironmentFile cập nhật nhưng flags không đổi

Các nguyên nhân có thể:

- Không restart sau khi đổi env file.
- Đã sửa file không được unit trỏ tới.
- setenv.sh ghi đè giá trị.
- Có drop-in EnvironmentFile khác xuất hiện sau.
- JAVA_HOME/JRE_HOME precedence khác dự kiến.
- JVM flags đã bị cấu hình trùng/override.
- Service process vẫn là PID cũ vì thao tác reload chứ không restart.

Kiểm tra systemctl cat/show và JVM VM.command_line/flags theo quyền, không suy từ EnvFile nội dung.

## 22. Quy trình thay đổi production và rollback

### 22.1. Pre-change checklist

- Ghi artifact SHA/digest của Tomcat binary và WAR.
- Ghi systemd version, Java version, current service unit và drop-ins.
- Snapshot các files: /etc/tomcat/inventory.env, BASE/conf, unit.
- Ghi MainPID, heap/GC/RSS, HTTP p95/p99, 5xx, active sessions.
- Xác nhận node khác đủ capacity nếu rút một Tomcat khỏi LB.
- Chọn rollout từng node và cửa sổ theo lưu lượng thật.
- Kiểm tra service account/quyền với cấu hình sẽ áp dụng.
- Chuẩn bị chính xác rollback path cho unit/env/Tomcat binary/WAR.

### 22.2. Rollout một node

~~~text
Backup config + artifact
  -> Validate unit/paths/options
  -> Drain node khỏi LB
  -> Stop service đúng unit
  -> Apply versioned config/WAR changes
  -> daemon-reload nếu unit/drop-in đổi
  -> Start service
  -> Verify process and app readiness
  -> Observe p95/p99, errors, memory and logs
  -> Rejoin LB
  -> Repeat on next node
~~~

Tùy hệ thống, việc stop trước khi deploy có thể không cần khi dùng immutable replacement; ở đây chỉ mô tả service-managed VM rollout. Đừng dùng cùng một thư mục writable cho nhiều workers deploy đồng thời nếu không có locking/atomic replacement.

### 22.3. Rollback

Nếu một thay đổi dẫn tới lỗi:

1. Không tiếp tục rollout những node còn tốt.
2. Rút node lỗi khỏi LB, lưu logs và thông tin phiên bản.
3. Khôi phục unit/drop-in/env/BASE config và Tomcat/WAR artifact đúng bản trước.
4. daemon-reload nếu unit đã thay đổi, start process mới.
5. Kiểm tra readiness, classloading/session compatibility, database migration implications.
6. Thêm node lại khi SLO ổn định.

**Rollback WAR không luôn rollback schema database.** Nếu migration không tương thích, cần kế hoạch riêng. Session Java serialization giữa WAR versions cũng có thể không backward compatible; khi rollback phải test các sessions đã được version mới tạo.

### 22.4. Không dùng systemctl restart cả cụm một lần

Với nhiều nodes, restart đồng thời làm mất availability và có thể tạo login/session loss, connection storm tới DB hoặc thundering herd khi caches warm lại. Phải phối hợp LB, warmup, stateful session policy và capacity budget; một service unit chạy tốt riêng lẻ không chứng minh rollout cả cụm an toàn.

## 23. Case studies: cùng một lỗi Tomcat nhưng khác nguyên nhân vận hành

Các ví dụ dưới đây là **tình huống giả định để học phương pháp điều tra**, không phải báo cáo incident từ một hệ thống thật. Điều quan trọng là nối triệu chứng tới bằng chứng ở tầng systemd, JVM, Tomcat và ứng dụng.

### 23.1. Case A — systemctl status hiển thị inactive sau startup.sh

Đội vận hành tạo unit:

~~~ini
[Service]
Type=simple
ExecStart=/opt/tomcat/current/bin/startup.sh
Restart=always
~~~

startup.sh chạy JVM ở background rồi thoát. systemd theo dõi quá trình ExecStart không còn sống như mong đợi, service có thể bị đánh dấu inactive/restart liên tục hoặc child process bị dọn theo cgroup policy.

**Khắc phục:** dùng catalina.sh run với Type=exec (hoặc simple trên systemd cũ), tránh PID file khi không cần. Kiểm chứng MainPID là Java, có SIGTERM shutdown và port được giải phóng sau stop. Không thêm RemainAfterExit=yes để che việc mất process ownership.

### 23.2. Case B — JAVA_HOME trỏ đúng nhưng Tomcat chạy JDK khác

EnvironmentFile có JAVA_HOME=/opt/jdk-17, nhưng BASE/bin/setenv.sh chứa JRE_HOME=/opt/jdk-11. Khi startup, catalina.sh ưu tiên JRE_HOME và JVM thực tế chạy Java 11; một WAR dùng Java 17 bytecode gặp UnsupportedClassVersionError.

**Bằng chứng:** /proc/MainPID/exe và JVM version khác với lệnh java -version của operator; journal/stack trace có class major version error.

**Khắc phục:** thống nhất JDK nguồn, loại bỏ JRE_HOME không mong muốn, kiểm tra precedence và restart. Không chạy toàn server bằng root để chữa lỗi Java version.

### 23.3. Case C — EnvFile chứa export và không nạp đúng flags

Người vận hành đưa vào EnvironmentFile:

~~~sh
export CATALINA_OPTS="-Xmx1024m -Dapp.env=staging"
~~~

Đây là cú pháp shell, không phải phép gán EnvironmentFile chuẩn. Service có thể fail parse hoặc không nhận biến như dự kiến. Sau đó Tomcat chạy heap mặc định và gặp memory pressure.

**Khắc phục:** đổi thành CATALINA_OPTS="...", giữ file owner/permissions hợp lý, restart và kiểm tra JVM flags thực. Không chỉ xem file text rồi suy JVM đã nhận -Xmx.

### 23.4. Case D — Permission denied khi biên dịch JSP

Tomcat service chạy bằng tomcat user, config và WAR readable, nhưng BASE/work thuộc root và không writable. HTTP static endpoint trả 200, còn JSP request đầu tiên gây error liên quan file compilation/work dir.

**Bằng chứng:** journal/JULI báo Permission denied tại BASE/work; systemctl active; CPU bình thường.

**Khắc phục:** cấp quyền ghi tối thiểu vào đúng work directory; kiểm tra ProtectSystem/ReadWritePaths/SELinux; không chmod 777 toàn bộ Tomcat tree. Giữ quyền write trên binary/config gốc ở mức cần thiết.

### 23.5. Case E — Unit active, WAR fail init vì không có JNDI

JVM khởi động, HTTP Connector nhận request, systemctl báo active. ServletContextListener khởi tạo DataSource thất bại vì CATALINA_BASE/conf/context.xml khác bản được chạy thủ công.

**Bằng chứng:** curl /inventory/health/ready trả 404/503; context startup log có NamingException; MainPID vẫn sống.

**Khắc phục:** kiểm tra BASE thực, JNDI resource name, JDBC driver classloader và app config; thêm readiness check theo Context. Không restart loop liên tục khi cấu hình Resource vẫn sai.

### 23.6. Case F — Restart storm do trùng HTTP port

Một admin đã chạy Tomcat thủ công trên 8080 rồi systemd unit cũng cố bind 8080. catalina.sh run fail, Restart=on-failure kích hoạt lại mỗi vài giây, tạo log spam.

**Bằng chứng:** ss thấy PID lạ đang listen, Connector logs có BindException, service result failure/start-limit-hit.

**Khắc phục:** xác định owner chính của Tomcat process, dừng process thừa theo quyền và runbook, không kill bừa mọi Java PID. Sau khi giải quyết port conflict, start đúng unit và kiểm tra không còn cơ chế startup tự động thứ hai.

### 23.7. Case G — Tăng -Xmx rồi JVM bị OOMKilled sớm hơn

VM có MemoryMax=2G cho unit, -Xmx nâng từ 1G lên 1900m. Dưới tải cao JVM cần Metaspace, direct buffers, thread stacks, GC/JIT native memory nên vượt cgroup limit; process bị SIGKILL và systemd restart.

**Bằng chứng:** JVM heap used chưa chạm 1900m, nhưng cgroup memory current/peak sát 2G, kernel/cgroup OOM events xuất hiện. Không có Java OOME dump là điều có thể xảy ra.

**Khắc phục:** lập tổng native/heap budget, giảm -Xmx hoặc nâng memory quota sau capacity review, kiểm soát concurrency/buffers. Không chỉ bật ExitOnOutOfMemoryError vì kernel OOMKill có thể xảy ra trước Java exception.

### 23.8. Case H — App log mất khỏi journal sau khi bật JULI FileHandler

Operator thấy journalctl chỉ có một vài dòng Catalina bootstrap, còn lỗi request xuất hiện trong BASE/logs/localhost.*.log vì JULI đang ghi file riêng.

**Khắc phục:** kiểm tra logging.properties và app logging appenders; xác định pipeline chuẩn, retention và central collector. Không suy không có exception chỉ vì journal không chứa log của Context.

### 23.9. Case I — Proxy trả 502 dù Tomcat vẫn active

systemd unit chạy, Tomcat đang listen 127.0.0.1:8081, nhưng Nginx upstream tiếp tục gửi 127.0.0.1:8080. 502 tăng; systemctl status vẫn xanh.

**Bằng chứng:** ss cho port 8081, curl local tới 8081 thành công, proxy error log có connect refused tới 8080.

**Khắc phục:** đồng bộ Connector/server.xml và LB upstream, dùng deploy change theo cùng transaction/rollout plan; đừng thay JVM heap hoặc chmod files. Nếu proxy nằm host khác, 127.0.0.1 ở proxy **không** trỏ đến Tomcat host.

### 23.10. Case J — ProtectSystem=strict chặn WAR unpack

Security hardening được bật với ProtectSystem=strict, chỉ ReadWritePaths=logs/work/temp, nhưng Host unpackWARs=true vẫn cần ghi trong webapps. WAR không được triển khai dù service start.

**Khắc phục:** chuẩn bị artifact exploded read-only hoặc cấp vùng writable cụ thể theo ownership policy và pipeline. Không xóa mọi hardening nếu chỉ một path cần giải quyết. Test cùng kiểu deploy production, không chỉ một Servlet đã được đăng ký bằng code.

### 23.11. Case K — Restart service khiến active sessions mất

Một Tomcat node lưu HttpSession chỉ trong local JVM và không có replication/persistence. Admin restart node để áp environment mới, người dùng phải login lại hoặc mất giỏ hàng.

**Khắc phục:** hiểu stateful session strategy trước khi restart; nếu có nhiều nodes, drain và chuyển traffic, nhưng sticky session một mình không bảo đảm failover. Có thể cần Tomcat session replication, external session store hoặc business state trong DB tùy RPO/RTO.

### 23.12. Case L — systemctl reload được dùng thay restart khi đổi GC

Đội vận hành sửa CATALINA_OPTS, chạy systemctl daemon-reload hoặc reload, thấy không lỗi và cho rằng JVM dùng GC flags mới. MainPID không đổi, JVM vẫn giữ startup options cũ.

**Khắc phục:** restart có kiểm soát, kiểm tra MainPID, JVM flags và metrics sau restart. daemon-reload chỉ nạp definitions; không chạy lại catalina.sh hoặc JVM.

## 24. Những hiểu nhầm cần tránh

**“systemctl active nghĩa là ứng dụng phục vụ khỏe.”** Không. Cần readiness endpoint đúng Context và dependency checks.

**“Type=forking tốt hơn Type=simple cho mọi server.”** Không. Foreground catalina.sh run thường phù hợp với simple/exec; forking cần launcher/PID tracking tương ứng.

**“startup.sh và catalina.sh run là hai cách giống nhau dưới systemd.”** Không. Startup.sh fork/background; run giữ tiến trình foreground qua exec.

**“Type=exec đợi WAR startup hoàn tất.”** Không. Nó xác minh executable được gọi, không đợi ServletContextListener và endpoint ready.

**“systemd unit là script Bash nên có thể dùng export, $VAR và > redirection tùy ý.”** Không. Environment/ExecStart có parser riêng; dùng shell chỉ khi được gọi rõ.

**“EnvironmentFile sẽ chạy $(cat secret).”** Không. Nó đọc assignments, không thực thi shell commands.

**“EnvironmentFile= với dấu - là an toàn cho mọi config.”** Không. Dấu - bỏ qua file vắng mặt; config bắt buộc nên fail rõ.

**“JAVA_HOME trong shell operator quyết định JDK của systemd service.”** Không. Service có environment riêng, setenv.sh và JRE_HOME precedence có thể thay đổi.

**“JAVA_OPTS là nơi mặc định để đặt heap.”** Không theo Tomcat RUNNING.txt; memory limits cho server nên nằm ở CATALINA_OPTS.

**“setenv.sh và EnvironmentFile tương đương.”** Không. Một cái được source bởi shell, một cái được systemd parse.

**“Sửa env file là process đang chạy tự cập nhật.”** Không. Cần restart để JVM nhận startup flags mới.

**“systemctl daemon-reload sẽ restart Tomcat.”** Không. daemon-reload nạp unit definitions, không restart process.

**“systemctl reload tương đương nạp lại server.xml và JVM flags.”** Không. Phụ thuộc ExecReload và app semantics; thường cần restart.

**“Có systemd thì luôn phải tạo CATALINA_PID.”** Không. PIDFile có ý nghĩa cho forking model, không cần cho foreground run.

**“ExecStop=catalina.sh stop luôn an toàn.”** Không nếu shutdown port disabled, launcher dùng PID khác hoặc không chờ graceful completion.

**“SIGKILL giúp Tomcat đóng nhanh và sạch.”** Không. Nó bỏ qua shutdown hooks và resource cleanup.

**“Restart=always tự sửa cấu hình sai.”** Không. Nó có thể tạo restart storm hoặc start-limit-hit.

**“MemoryMax=1G và -Xmx=1G là một cấu hình hợp lý mặc định.”** Không. JVM cần thêm native memory ngoài Java heap.

**“Tăng LimitNOFILE bảo đảm server chịu được mọi connection.”** Không. CPU, memory, maxThreads/maxConnections, accept backlog và backend resources vẫn có giới hạn.

**“Tăng maxThreads sẽ luôn tăng throughput.”** Không. Có thể tăng thread stacks, DB wait và heap pressure.

**“ProtectSystem=strict không ảnh hưởng Tomcat.”** Có thể chặn writes vào work/temp/logs/webapps hoặc ứng dụng.

**“Đưa tất cả files trong CATALINA_HOME và BASE thành tomcat-owned tiện hơn.”** Điều đó giảm an toàn, cho process khả năng sửa binaries/config.

**“Port 8080 open chứng minh /inventory healthy.”** Không. Connector có thể hoạt động trong khi WAR Context fail.

**“Network-online.target bảo đảm DB/cloud API đã sẵn sàng.”** Không. Nó không thay readiness/retry của dependencies.

**“journald tự thu mọi JULI/access logs.”** Không; logging handlers/Valves có thể ghi file riêng.

**“EnvironmentFile chmod 0600 đồng nghĩa secrets không lộ qua process.”** Không. Env values có thể đi vào process environment và diagnostic surfaces.

**“Không cần hardening vì Tomcat nằm sau Nginx.”** Không. Service user, filesystem, management ports và secret access vẫn là yêu cầu độc lập.

**“Một Tomcat với systemd là HA.”** Không. systemd giám sát một process; cần nhiều nodes, LB, session/business state strategy cho HA.

**“Tomcat trong Kubernetes phải chạy thêm systemd.”** Không. Orchestrator quản lý container lifecycle; chạy hai supervisors tăng phức tạp.

**“Unit file có thể copy nguyên từ một host sang host khác.”** Cần đối chiếu systemd/JDK versions, filesystem, SELinux/AppArmor, ports, Java flags và application topology.

## 25. Checklist triển khai và vận hành production

### 25.1. Service ownership và filesystem

- [ ] Xác định rõ service name, Tomcat/JDK versions, host/VM và team owner.
- [ ] Tài khoản chạy Tomcat không phải root, có group/quyền đúng.
- [ ] Không dùng tài khoản có interactive login/sudo để chạy Servlet container.
- [ ] CATALINA_HOME và CATALINA_BASE trỏ tới đường dẫn tuyệt đối đúng.
- [ ] Binaries/HOME root/deploy-owned; Tomcat chỉ có quyền đọc/execute.
- [ ] BASE/conf và webapps được quản lý qua deployment pipeline có review.
- [ ] Logs, temp, work và đường upload có quyền ghi tối thiểu đúng.
- [ ] BASE/conf/server.xml, web.xml và các file cần thiết được provision đầy đủ.
- [ ] Quyền parent directories, SELinux/AppArmor labels và mount options đã kiểm tra.
- [ ] Không có file mode 777 hoặc credentials trong file world-readable.

### 25.2. Unit file và launcher

- [ ] Type=exec hoặc simple phù hợp với systemd version; không dùng Type=forking sai.
- [ ] ExecStart chạy catalina.sh run (foreground), không chạy startup.sh theo sai type.
- [ ] systemd xác định MainPID là Java process, không bỏ lại child JVM ngoài quản lý.
- [ ] Không thêm PIDFile/CATALINA_PID khi không cần cho foreground process.
- [ ] WorkingDirectory, User, Group và UMask được kiểm chứng.
- [ ] After/Wants/Requires chỉ dùng theo dependency semantics chính xác.
- [ ] Có Restart/RestartSec/StartLimit và alert cho restart loops.
- [ ] TimeoutStopSec và SIGTERM đủ để graceful shutdown, có phương án xử lý stop timeout.
- [ ] StandardOutput/Error, JULI logging và access logs có pipeline/retention rõ.
- [ ] Unit đã qua systemd-analyze verify và systemctl cat.
- [ ] Drop-ins không ghi đè ExecStart/EnvironmentFile ngoài chủ đích.

### 25.3. Biến môi trường và JVM

- [ ] Đã xác nhận JAVA_HOME/JRE_HOME thực và JVM binary của MainPID.
- [ ] CATALINA_OPTS chứa JVM server flags cần thiết; JAVA_OPTS không chứa heap size bất hợp lý.
- [ ] EnvironmentFile dùng NAME=VALUE, không dùng export/$()/Bash.
- [ ] Config files bắt buộc không dùng EnvironmentFile=- để che việc thiếu file.
- [ ] Có quy tắc precedence giữa unit Environment, EnvironmentFile và setenv.sh.
- [ ] CATALINA_HOME/BASE không chỉ được đặt trong setenv.sh.
- [ ] Startup JVM flags được kiểm tra bằng command line/JVM diagnostics, không chỉ từ file.
- [ ] Heap/native/direct/thread memory headroom đủ dưới host/cgroup limit.
- [ ] CATALINA_TMPDIR, GC logs, heap dumps có thư mục/permissions/quota hợp lý.
- [ ] Không đưa secrets vào environment/unit hoặc command line khi có cách đọc credential file an toàn hơn.
- [ ] Có quy trình restart/canary khi đổi JVM flags thay vì chỉ daemon-reload.

### 25.4. Application và network readiness

- [ ] Connector address/port/TLS config đúng, không trùng với process khác.
- [ ] systemctl active được xác minh cùng readiness endpoint của chính ứng dụng.
- [ ] ServletContextListener, JNDI, WAR deployment và classloading không có startup errors.
- [ ] Proxy/LB upstream match Connector port, Host/Scheme và forwarded header policy.
- [ ] Management/JMX/shutdown interfaces không expose công khai.
- [ ] App có bounded connection/DB retries, không để dependency transient tạo restart storm.
- [ ] Readiness không gây query nặng và liveness không phụ thuộc quá mức DB.
- [ ] Khi rolling restart có LB draining, capacity dự phòng và session state strategy.
- [ ] Deployment version/rollback có xem xét session schema và DB migrations.

### 25.5. Bảo mật và monitoring

- [ ] File unit/root config chỉ nhóm quản trị có thể sửa.
- [ ] Service account không có quyền sửa Tomcat binaries hoặc private key ngoài nhu cầu.
- [ ] PrivateTmp/ProtectSystem/ReadWritePaths được kiểm thử với JSP, uploads và WAR unpack.
- [ ] Firewall/security groups giới hạn HTTP/JMX/cluster/management ports.
- [ ] Logs có rotation/retention, không ghi API token/JSESSIONID/password.
- [ ] Có systemd restart/failure rate, MainPID/uptime và journald alerts.
- [ ] Có JVM heap/GC/RSS/cgroup, Tomcat threads/requests/sessions và app SLI alerts.
- [ ] Có owner/runbook cho outage, OOMKilled, StartLimit, Context deploy failure.
- [ ] Có evidence backup/rollback cho env, unit, Tomcat version và WAR.
- [ ] Kiểm thử startup/stop/reboot trên staging trước khi áp dụng nhiều nodes.

### 25.6. Quy trình kiểm chứng nhanh sau thay đổi

~~~text
1. systemd-analyze verify       -> Unit syntax và dependencies
2. systemctl daemon-reload      -> Chỉ khi unit/drop-in thay đổi
3. systemctl start/restart      -> JVM process mới nhận options
4. systemctl show MainPID       -> Process đúng đang được theo dõi
5. journalctl + JULI logs       -> Không có fatal startup errors
6. ss / curl readiness         -> Connector và Context thật hoạt động
7. JVM flags / heap / GC        -> Đúng runtime config
8. LB + SLI                    -> Traffic thật phục hồi, p95/5xx ổn
9. Rollback prepared           -> Có đường khôi phục nếu regression
~~~

Checklist này dùng để tổ chức việc kiểm tra; **không có nghĩa mọi production system có thể start/restart mà không có change approval**. Chỉ người có quyền và đúng maintenance process mới được thao tác.

## 26. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 — RUNNING.txt](https://tomcat.apache.org/tomcat-10.1-doc/RUNNING.txt): Java minimum, CATALINA_HOME/BASE, JAVA_HOME/JRE_HOME, CATALINA_OPTS/JAVA_OPTS, setenv.sh và cách chạy Catalina.
- [Apache Tomcat 10.1 — Introduction](https://tomcat.apache.org/tomcat-10.1-doc/introduction.html): cấu trúc thư mục, phân biệt HOME và BASE và yêu cầu cấu hình instance.
- [Apache Tomcat 10.1 — Configuration Reference](https://tomcat.apache.org/tomcat-10.1-doc/config/index.html): Server, Service, Engine, Host, Context và deployment configuration.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): Connector ports, connections, threads, timeouts, limits và TLS.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): docBase, Context lifecycle, resources, antiResourceLocking và deployment.
- [Apache Tomcat 10.1 — Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): appBase, autoDeploy, deployOnStartup và unpackWARs.
- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI handlers, logging.properties, stdout/stderr và file logs.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): hệ thống quyền, quản trị và hardening container.
- [Apache Tomcat 10.1 — JNDI Resources](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): Tomcat naming resources và connection pool integration.
- [systemd.service manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): Type, ExecStart, restart/stop policies, timeouts, failure semantics.
- [systemd.exec manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): Environment, EnvironmentFile, WorkingDirectory, User/Group, file descriptors và sandboxing.
- [systemd.unit manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html): unit sections, dependencies, drop-ins, specifiers và [Install] semantics.
- [systemd.kill manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html): KillSignal, KillMode, FinalKillSignal và shutdown behavior.
- [systemd.resource-control manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html): MemoryMax, CPUQuota/CPUWeight và TasksMax.
- [systemd.systemctl manual](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): start/stop/restart/enable/show/cat/reset-failed/daemon-reload.
- [systemd.journalctl manual](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): truy vấn logs theo unit, time window và realtime follow.
- [systemd-analyze manual](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html): verify unit files và phân tích startup.
- [systemd.exec — Credentials](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#Credentials): các cách nạp credential files thay vì đặt secret trực tiếp trong environment.
- [Java 17 — java command manual](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): JVM startup flags, heap sizing và runtime options.
- [OpenJDK — jcmd diagnostic command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): kiểm tra JVM command line, flags, GC và các chẩn đoán có kiểm soát.

Tài liệu freedesktop ở nhánh latest có thể mô tả directive mới hơn systemd của distro đang dùng; không copy một option chỉ được hỗ trợ trong version mới sang Linux lâu năm rồi suy rằng hệ thống có cùng semantics. Ví dụ dùng Tomcat 10.1 và Java 17 minh họa; triển khai Tomcat 9/11 hoặc JDK khác cần kiểm tra namespace, JVM flags, startup scripts và các quyền/trình quản lý dịch vụ tương ứng.

**Kết luận:** systemd vận hành Tomcat đáng tin cậy khi **sở hữu đúng main JVM process**, tạo môi trường khởi động nhất quán, áp quyền hạn phù hợp và có quy trình dừng/restart quan sát được. Trên host Linux, cách tham khảo là Type=exec (hoặc simple) với catalina.sh run, CATALINA_HOME cho binaries, CATALINA_BASE cho một instance, EnvironmentFile làm nguồn cấu hình có kiểm soát, CATALINA_OPTS cho JVM server flags, logging qua journald/JULI và restart policy có giới hạn. Khi triển khai, phải đo cả process state lẫn readiness thật của WAR/Servlet, bảo vệ secrets, tránh restart storm, tính heap/native budget, dùng LB draining cho các node đang phục vụ và luôn chuẩn bị rollback. systemd giúp quản lý **vòng đời của JVM**; nó không tự thay thế application health checks, database resilience, TLS/proxy configuration hay chiến lược HA của nhiều Tomcat nodes.
