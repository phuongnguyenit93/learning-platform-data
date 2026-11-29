# Tomcat không khởi động do Java, cấu hình hoặc quyền truy cập

Apache Tomcat có thể không khởi động sau khi nâng JDK, chỉnh sửa `server.xml`, triển khai WAR mới hoặc chuyển một instance sang tài khoản dịch vụ không có quyền truy cập file. Các biểu hiện bên ngoài rất giống nhau: `systemctl start tomcat` báo thất bại, Pod liên tục restart, reverse proxy trả HTTP 502/503 hoặc cổng 8080 không lắng nghe. Tuy nhiên **nguyên nhân có thể nằm ở JVM, script launcher, cấu hình Catalina, Connector, keystore TLS, quyền filesystem, chính sách hệ điều hành hoặc chỉ một web application**. Xử lý đúng đòi hỏi xác định Tomcat đã chạy tới giai đoạn nào trước khi sửa.

Bài thuộc chương **Chẩn đoán sự cố** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**: học kiến trúc/vận hành Tomcat làm servlet container cho ứng dụng web Java, từ connector, classloader, WAR, JNDI tới TLS, logging, giám sát và xử lý sự cố production. Các ví dụ chủ yếu áp dụng **Tomcat 11 / Java 17 trở lên trên Linux**; đồng thời chỉ ra điểm cần đổi với Tomcat 9, 10.1, Windows Service, Docker và Kubernetes. Tất cả lệnh khởi động lại, điều chỉnh quyền, sửa cấu hình hoặc thay phiên bản trong bài phải được thử trên staging/maintenance window và thông qua quy trình thay đổi của môi trường thực.

**Nguyên tắc an toàn:** không giải quyết lỗi khởi động bằng `chmod -R 777`, chạy Tomcat dưới `root`, tắt TLS verification, xóa toàn bộ `work/temp/logs` hoặc nới AJP/JMX/Manager ra Internet. Trước tiên phải ghi nhận **bằng chứng và trạng thái**, giữ một bản cấu hình/artifact tốt đã biết và sửa ít nhất một nguyên nhân xác định được.

## 1. Định nghĩa đúng “Tomcat không khởi động”

Cùng một câu mô tả có thể ứng với năm trạng thái khác nhau:

| Trạng thái | Triệu chứng | Điều đang có thể hỏng |
|---|---|---|
| **S0 — Launcher không chạy được** | `Permission denied`, `No such file`, Java command không tồn tại | Script, shell, đường dẫn, JAVA_HOME, OS policy |
| **S1 — JVM khởi chạy nhưng thoát sớm** | `Unrecognized VM option`, version mismatch, lỗi bootstrap | JDK/JRE, JVM flags, classpath, native library |
| **S2 — Catalina đọc cấu hình thất bại** | XML parse, LifecycleException, missing class/resource | `server.xml`, `context.xml`, `catalina.properties`, cấu hình component |
| **S3 — Container khởi chạy một phần** | Một Connector không bind, HTTPS/AJP fail, một Service/Host chưa sẵn sàng | Port, address, TLS keystore, permissions, AJP |
| **S4 — Tomcat sống nhưng WAR thất bại** | Port 8080 mở, `GET /` trả 200/404 nhưng `/shop` trả 404/500 | Context deployment, Servlet/Jakarta API, JNDI, Spring bootstrap |
| **S5 — Tomcat/app ready nhưng proxy báo down** | Direct backend `curl` được, public LB 502/503 | Health check, routing, firewall, hostname, TLS/proxy headers |

Không gom S4/S5 thành “Tomcat không chạy”. Nếu Connector vẫn phục vụ WAR khác, cần chẩn đoán Context/app riêng. Nếu systemd báo `active (running)`, điều đó chỉ nói process còn tồn tại; ứng dụng có thể chưa ready. Ngược lại, một lần `curl localhost:8080` thất bại không chứng minh JVM không chạy: Connector có thể bind địa chỉ khác, chỉ có HTTPS, hoặc context path không phải `/`.

### Cây quyết định

~~~mermaid
flowchart TD
    A["Người dùng báo Tomcat không lên"] --> B{"JVM/Tomcat PID còn chạy?"}
    B -- "Không" --> C["Kiểm tra launcher, Java, stderr, service exit code"]
    B -- "Có" --> D{"Connector mong đợi đang LISTEN?"}
    C --> E{"JVM đã qua bootstrap?"}
    E -- "Chưa" --> F["JAVA_HOME, version, JVM flags, script permissions"]
    E -- "Có nhưng thoát" --> G["Catalina logs, XML, TLS/AJP, bind, filesystem"]
    D -- "Không" --> H["Port/address/bind/TLS/AJP/connector lifecycle"]
    D -- "Có" --> I{"Backend HTTP/HTTPS trả đúng response?"}
    I -- "Không" --> J["Context/WAR/Servlet, Host routing, security, JNDI"]
    I -- "Có" --> K["LB readiness, Host/SNI, proxy, network"]
    G --> L["Sửa một nguyên nhân, configtest, staging, rollout"]
    F --> L
    H --> L
    J --> L
    K --> L
~~~

## 2. Quy trình triage 10 phút đầu: bảo toàn chứng cứ

Khi hệ thống lỗi, ưu tiên quan sát thay vì sửa ngay:

1. **Xác nhận phạm vi:** một Tomcat instance, toàn bộ pool, một Context hay sau reverse proxy? Chụp thời gian UTC và release/config vừa đổi.
2. **Kiểm tra process và exit code:** systemd/container/Kubernetes báo `failed`, `OOMKilled`, exit 1, exit 137 hay vẫn chạy?
3. **Lấy nguồn log đúng:** JVM console `stdout/stderr`, JULI `catalina.*.log`, systemd journal, Docker/Kubernetes runtime logs, service wrapper hoặc Event Viewer.
4. **Tìm exception đầu tiên liên quan startup:** `Caused by`, `SEVERE`, `ERROR`, `LifecycleException`, `BindException`; không chỉ dòng cuối “Server startup failed”.
5. **Đối chiếu Java/Tomcat/OS/container image và cấu hình mới nhất.**
6. **Đọc trạng thái cổng/health riêng:** PID còn sống? port nào LISTEN? Context nào fail?
7. **Ghi trạng thái quyền, mount và disk:** user của process, owner/mode, read-only FS, quota, SELinux/AppArmor.
8. **Kiểm tra rollback safety:** bản WAR/config nào được biết là tốt, có thay DB schema hoặc session format không?
9. **Chỉ sửa một biến:** ví dụ JAVA_HOME sai, một XML attribute sai, file keystore không đọc được.
10. **Xác nhận đầy đủ sau sửa:** startup logs, LISTEN port, readiness, request test, TLS và logs/metrics; ghi nguyên nhân và ảnh hưởng.

Đừng restart liên tục trước khi lưu log của lần lỗi đầu. Tự động restart loop có thể đẩy log cũ ra khỏi retention, che exception gốc hoặc tăng tải DB. Với `CrashLoopBackOff`, cần xem cả `kubectl logs --previous` lẫn `kubectl describe pod` nếu dữ liệu còn.

## 3. Tìm đúng nguồn log, không bỏ sót lỗi rất sớm

| Môi trường | Nguồn đọc trước | Lưu ý |
|---|---|---|
| Tomcat foreground (Linux) | Terminal/stderr của `catalina.sh run` | Lỗi trước khi JULI init chỉ có thể xuất trên stderr |
| Tomcat bằng `startup.sh` | `$CATALINA_BASE/logs/catalina.out` **nếu launcher đã redirect** | Không đồng nhất với `catalina.YYYY-MM-DD.log` |
| JULI container | `$CATALINA_BASE/logs/catalina.*.log`, `localhost.*.log` | File có thể không tạo được nếu permission lỗi |
| systemd | `journalctl -u <service>`, `systemctl status` | Tên unit/service khác tùy cài đặt |
| Docker | `docker logs --timestamps <container>` | Chỉ thấy streams mà logging driver nhận |
| Kubernetes | `kubectl logs`, `--previous`, `kubectl describe pod` | Cần đúng container trong Pod; log cũ có thể đã rotate |
| Windows Service | Windows Event Viewer, Procrun/Commons Daemon logs, stdout/stderr theo service config | Java path của service có thể khác shell tương tác |
| Reverse proxy | NGINX/HAProxy/cloud LB logs và backend health | 502/503 ở proxy không luôn là lỗi Catalina |

### Một bộ lệnh Linux đọc-only

~~~bash
# Ví dụ unit tên tomcat-shop: thay theo hệ thống.
sudo systemctl status tomcat-shop --no-pager --full
sudo journalctl -u tomcat-shop --since "20 minutes ago" --no-pager

# Xác định process Java/Tomcat đang chạy và JVM flags (chú ý secrets trong args).
ps -eo pid,ppid,user,stat,etime,args | grep '[o]rg.apache.catalina.startup.Bootstrap'

# Các cổng đang LISTEN và process sở hữu khi có quyền.
sudo ss -lntp

# Read-only: lấy cuối log nếu file có thật và user được phép đọc.
tail -n 150 "$CATALINA_BASE/logs/catalina.out"
~~~

Đây là **lệnh chẩn đoán**, không phải script tự chạy trên production. `ps ... args` và logs có thể lộ mật khẩu/JMX options nếu trước đó truyền secret trên command line, nên không paste nguyên output lên ticket công khai. Nếu `catalina.out` không tồn tại, đó có thể là **launcher sử dụng foreground/journald**, không nhất thiết là lỗi logging.

### Docker/Kubernetes

~~~bash
# Docker: read-only quan sát trạng thái và logs.
docker ps -a --filter name=tomcat-shop
docker logs --timestamps --tail 200 tomcat-shop
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' tomcat-shop

# Kubernetes (namespace/pod/container là ví dụ).
kubectl -n shop-staging describe pod shop-tomcat-abc123
kubectl -n shop-staging logs shop-tomcat-abc123 -c tomcat --timestamps --tail=200
kubectl -n shop-staging logs shop-tomcat-abc123 -c tomcat --previous --tail=200
~~~

Nếu Pod chưa bao giờ tạo được container vì image pull hoặc volume mount lỗi, `kubectl logs` có thể không có gì — phải đọc `describe pod` và Events. Nếu container đã chạy rồi thoát trước khi ConsoleHandler/JULI hoạt động, `stderr`/runtime logs thường là nguồn đầu tiên.

## 4. Java và Tomcat: kiểm tra version trước

**Tomcat 11 yêu cầu Java 17 hoặc mới hơn.** Các nhánh thông dụng:

| Tomcat | Java tối thiểu (theo nhánh) | Servlet namespace |
|---|---|---|
| 9.x | Java 8 | `javax.servlet.*` |
| 10.1.x | Java 11 | `jakarta.servlet.*` |
| 11.0.x | Java 17 | `jakarta.servlet.*` |

Chạy Tomcat 11 trên Java 11 có thể gây `UnsupportedClassVersionError` hoặc lỗi launcher khác. Hạ Java để “khớp một thư viện cũ” không phải cách sửa cho Tomcat 11. Cần chọn **cặp Tomcat/JDK được hỗ trợ**, đồng thời kiểm tra application WAR và các dependencies.

### Xác minh bằng chính môi trường khởi chạy Tomcat

~~~bash
echo "JAVA_HOME=$JAVA_HOME"
echo "JRE_HOME=$JRE_HOME"
command -v java
java -version
"$CATALINA_HOME/bin/version.sh"
~~~

Những lệnh này phản ánh **shell hiện tại**. systemd, Docker, Windows Service hoặc `sudo -u tomcat` có thể có `JAVA_HOME`/`JRE_HOME`/`PATH` khác. `version.sh` chạy dưới environment hiện tại, không chứng minh unit production đang dùng cùng JVM. Khi lỗi chỉ xảy ra trong service, xem biến môi trường của service một cách có kiểm soát (tránh in secrets), cấu hình `EnvironmentFile`, image digest và runtime startup logs.

### Phân biệt JAVA_HOME, JRE_HOME và PATH

- `JAVA_HOME` nên trỏ tới **thư mục gốc của một JDK** phù hợp, ví dụ `/opt/jdks/jdk-21` — không trỏ vào `/bin/java`.
- `JRE_HOME` có thể được launcher Tomcat sử dụng khi được thiết lập; cần kiểm tra scripts và hiệu lực thực tế của biến.
- `PATH` của interactive shell có thể trỏ Java 21 trong khi Tomcat service vẫn dùng Java 11.
- `JAVA_OPTS`, `CATALINA_OPTS`, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` có thể thêm JVM flags ngầm; kiểm tra nguồn và scope trước khi sửa.
- Tránh trộn nhiều JDK/JRE libraries/native libraries vào `CLASSPATH` hoặc `LD_LIBRARY_PATH` để vá lỗi nhất thời.

### Class file version

Thông báo:

~~~text
java.lang.UnsupportedClassVersionError: ...
  has been compiled by a more recent version of the Java Runtime
~~~

cho biết class được biên dịch cho Java mới hơn runtime đang chạy. Một vài class-file major versions thường gặp:

| Class-file major | Java tương ứng |
|---|---|
| 52 | Java 8 |
| 55 | Java 11 |
| 61 | Java 17 |
| 65 | Java 21 |

Nếu Tomcat 11 chạy Java 17 nhưng một dependency của WAR đã biên dịch cho Java 21, **container có thể start nhưng Context không deploy**. Không quy mọi `UnsupportedClassVersionError` thành Tomcat/JVM không start; xem class và stacktrace nào đang được nạp.

## 5. JVM options không còn hợp lệ hoặc vượt giới hạn tài nguyên

Một JDK upgrade có thể khiến flag cũ không còn tồn tại, thay tên hoặc cần `--add-opens` vì Java Platform Module System. Ví dụ:

~~~text
Unrecognized VM option 'UseConcMarkSweepGC'
Error: Could not create the Java Virtual Machine.
Error: A fatal exception has occurred. Program will exit.
~~~

`-XX:+UseConcMarkSweepGC` đã bị loại ở các JDK hiện đại, nên không dùng cho Tomcat 11/Java 17. **Không** chữa bằng cách thêm `-XX:+IgnoreUnrecognizedVMOptions` rồi tiếp tục vận hành mà không hiểu flag nào bị bỏ qua.

### JVM flag triage

1. Tìm dòng `Unrecognized VM option` hoặc `Could not create the Java Virtual Machine` đầu tiên.
2. Xác định biến chứa flags: `JAVA_OPTS`, `CATALINA_OPTS`, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, systemd unit hay container entrypoint.
3. So với JDK version **thật** dùng khi service chạy.
4. Bỏ/thay đúng flag không hợp lệ trong configuration source-of-truth; không sửa tạm process rồi quên pipeline.
5. Test startup trên staging cùng JDK và resource limits.
6. Ghi lại GC, heap, TLS, module opens sau khi thay; benchmark nếu performance-sensitive.

### Memory issues ở giai đoạn startup

| Dấu hiệu | Giả thuyết | Kiểm tra |
|---|---|---|
| `Could not reserve enough space for object heap` | `-Xmx` lớn hơn memory/address space khả dụng | cgroup/OS limits, 32/64-bit JDK, `-Xms` |
| Exit 137/`OOMKilled` | Container bị cgroup OOM killer dừng | `kubectl describe`, `docker inspect`, RSS và limits |
| `OutOfMemoryError: Metaspace` | Class loading/Metaspace vượt giới hạn | JFR/class histo, `MaxMetaspaceSize`, WAR dependencies |
| `unable to create native thread` | PID/ulimit, thread stacks, memory native | pids cgroup, `ulimit -u`, JVM threads |
| `Error opening log file` từ `-Xlog` | Directory/permission cho GC log không hợp lệ | `java.io.tmpdir`, GC log path owner/mount |

`-Xmx` không phải toàn bộ container memory: còn Metaspace, Code Cache, direct buffers, thread stacks và native allocations. Đừng tăng heap cho bằng cgroup limit rồi ngạc nhiên khi container OOMKilled trong bootstrap.

## 6. CATALINA_HOME và CATALINA_BASE: đừng trỏ nhầm

Tomcat hỗ trợ nhiều instances dùng chung binaries:

~~~text
CATALINA_HOME=/opt/tomcat-11
  bin/           scripts và bootstrap jars
  lib/           thư viện container mặc định

CATALINA_BASE=/srv/tomcat/shop-node-a
  conf/          server.xml, web.xml, logging.properties
  logs/          JULI/access/catalina.out nếu dùng
  temp/          java.io.tmpdir mặc định theo launcher
  work/          compiled JSP, generated runtime files
  webapps/       WARs nếu dùng deployOnStartup/autoDeploy
  bin/setenv.sh  instance-specific JVM/env options nếu có
~~~

Một số directories dưới BASE có thể được tạo bởi Tomcat khi startup; nếu user không có quyền tạo, startup có thể lỗi hoặc tính năng liên quan không hoạt động. `CATALINA_BASE` không nên trỏ bừa vào `CATALINA_HOME` khi cùng host có nhiều services, vì hai JVM có thể tranh file log, temp, work hoặc deployment artifacts.

### Một số lỗi điển hình

- `FileNotFoundException: .../conf/server.xml`: BASE sai, config chưa được mount hoặc file không có.
- `AccessDeniedException: .../logs/...`: Tomcat không được ghi logs.
- `ClassNotFoundException: org.apache.catalina.startup.Bootstrap`: HOME/bin/bootstrap jars không đúng hoặc classpath launcher hỏng.
- `java.io.tmpdir` trỏ đường dẫn không tồn tại hoặc không được ghi, gây lỗi upload, JSP hay native resource.
- Shared `work`/`temp` giữa hai instances dẫn tới race, generated classes không tương thích hoặc lock/permission.

Không “khắc phục” bằng cách cấp quyền ghi toàn bộ `CATALINA_HOME` cho user chạy JVM. Binaries/config nên được bảo vệ khỏi sửa đổi bởi process ứng dụng, còn `logs`, `temp`, `work` và những đường dẫn runtime thực sự cần ghi phải có owner/permissions phù hợp.

## 7. Chẩn đoán `server.xml` và cấu hình container trước khi restart

Trong Tomcat độc lập, `$CATALINA_BASE/conf/server.xml` mô tả `Server`, `Service`, `Connector`, `Engine`, `Host`, `Realm` và các thành phần lifecycle. Một tag chưa đóng, thuộc tính viết sai hoặc className không tồn tại có thể khiến Tomcat không nạp config hoặc một thành phần không khởi động được.

### Kiểm tra cấu hình cơ bản

~~~bash
# Chạy từ môi trường staging hoặc maintenance với HOME/BASE và Java thật.
"$CATALINA_HOME/bin/catalina.sh" configtest
echo "configtest exit code: $?"
~~~

`configtest` thực hiện **kiểm tra cú pháp/config cơ bản cho server.xml** và trả exit code; nó **không khởi chạy đầy đủ ứng dụng**, không bảo đảm JNDI/DB/Catalina Connector có thể bind hay WAR deploy được. Nếu `configtest` PASS mà startup thực tế FAIL, vẫn phải đọc startup logs để tìm lỗi runtime.

### Các nhóm lỗi

| Log/exception | Gợi ý |
|---|---|
| `SAXParseException`, `Premature end of file` | XML không well-formed, encoding/BOM, thẻ đóng, ký tự đặc biệt |
| `Property not found`, unresolved `${...}` | Placeholder/env missing hoặc property substitution |
| `ClassNotFoundException`, `NoClassDefFoundError` | Sai `className` hoặc thiếu JAR được nạp bởi container classloader |
| `NoSuchMethodException`, `IntrospectionException` | Thuộc tính XML không còn tồn tại, version/config incompatible |
| `LifecycleException` | Component start fail; phải theo **nested cause**, không đoán từ wrapper |
| `IllegalArgumentException` | Giá trị config sai phạm vi/format; đọc tên attribute cụ thể |

### Không chỉnh cả server.xml theo kiểu “copy từ Internet”

Lấy **bản cấu hình đang chạy tốt** làm baseline; so những thay đổi gần nhất ở `server.xml`, `context.xml`, per-context descriptors, `catalina.properties`, `logging.properties`. Khác phiên bản Tomcat có thay đổi defaults/API; khi nâng major, dùng default template của bản mới và port những tùy chỉnh có lý do, không copy nguyên file cấu hình cũ rồi mong mọi thuộc tính vẫn hợp lệ.

~~~xml
<!-- Fragment minh họa: không phải server.xml đầy đủ. -->
<Service name="Catalina">
    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               connectionTimeout="20000" />
    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
~~~

Ở ví dụ, `Service` phải nằm trong `Server` hợp lệ và những parts của deployment thực tế vẫn phải tồn tại. Trong XML, chú ý escape `&amp;`, dấu quote, thuộc tính trùng, path có ký tự đặc biệt. Cũng cần kiểm tra việc cấu hình thêm `Valve`, `Realm` hoặc `Listener` có gây lỗi khởi tạo cho Host/Engine không.

## 8. Connector không bind được: cổng, địa chỉ và network namespace

Một trong những lỗi startup dễ gặp nhất là:

~~~text
java.net.BindException: Address already in use
    at ...
Caused by: ... Failed to initialize connector [Connector["http-nio-8080"]]
~~~

Điều này thường nghĩa là địa chỉ/port được yêu cầu đã có process khác lắng nghe hoặc socket/resource không thể bind. **Không kết luận rằng process chiếm cổng chắc chắn là Tomcat cũ**; có thể là một service khác hoặc một Tomcat instance dùng chung config `port="8080"`.

### Thứ tự điều tra

~~~bash
# Quan sát cổng 8080 (không tự kill process đang lắng nghe).
sudo ss -lntp '( sport = :8080 )'

# Nếu ss không có, có thể dùng lsof:
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN

# Chỉ kiểm tra socket; không đồng nghĩa application ready.
curl -i --connect-timeout 2 --max-time 5 http://127.0.0.1:8080/
~~~

Nếu `ss` không có entry, vẫn có thể có **bind address không tồn tại**, IPv4/IPv6 mismatch, permission/SELinux, hoặc Connector đã failed rồi đóng socket trước lúc kiểm tra. Đọc **error cause gốc** trong logs thay vì chỉ nhìn trạng thái hiện tại.

### Một số trường hợp khác với `Address already in use`

| Triệu chứng | Cách hiểu đúng |
|---|---|
| `Cannot assign requested address` | `address` trên Connector không tồn tại trong interface/network namespace |
| `Permission denied` khi bind cổng 80/443 | User không có quyền bind privileged port, hoặc policy OS/SELinux/capability cản |
| Port 8080 LISTEN nhưng app unreachable | Bind `127.0.0.1` chỉ cho localhost, firewall, Docker port mapping, wrong Host/Context |
| Cổng 8443 không LISTEN | TLS connector config/certificate có thể fail, không chỉ port collision |
| Systemd báo active nhưng LB health down | Connector bị fail một phần hoặc Context/probe không ready |

### Đừng dùng root để bind 443

Khi cần public HTTPS 443, kiến trúc phổ biến là reverse proxy/LB terminate TLS ở 443, Tomcat chạy HTTP/HTTPS backend ở cổng unprivileged theo chính sách (ví dụ 8080/8443), dùng firewall/network ACL. Nếu thật sự bind low port trong môi trường đặc biệt, xem capabilities hoặc socket activation được kiểm soát; không cấp root toàn bộ Tomcat để tránh một lỗi bind đơn giản.

### Tomcat có thể vẫn chạy dù một Connector lỗi

Ở Tomcat 11, thuộc tính Connector `throwOnFailure` và system property `org.apache.catalina.startup.EXIT_ON_INIT_FAILURE` ảnh hưởng việc lỗi trong lifecycle được ném ra hay chỉ log. Vì vậy một startup message thành công **không chứng minh tất cả Connectors đều hoạt động**; xác nhận từng port/protocol cần phục vụ, health check và logs tương ứng. Không tự bật exit-on-init-failure trong production mà chưa đánh giá failure mode/restart policy, nhưng nên xem xét fail-fast nếu hạ tầng yêu cầu rõ ràng.

## 9. TLS Connector khởi động thất bại: keystore, truststore và chứng chỉ

Khi cấu hình HTTPS, Tomcat cần đọc certificate/private key và tạo SSL context. Những lỗi thường thấy:

~~~text
java.io.FileNotFoundException: /etc/tomcat/tls/server.p12
java.nio.file.AccessDeniedException: /etc/tomcat/tls/server.p12
java.security.UnrecoverableKeyException: ...
java.io.IOException: keystore password was incorrect
javax.net.ssl.SSLException: ...
org.apache.catalina.LifecycleException: Protocol handler initialization failed
~~~

Log có thể chỉ hiện lỗi chung của Connector; cần đọc nested `Caused by` để phân biệt **file missing**, **quyền đọc**, **sai keystore format/password/alias**, **khóa không khớp chứng chỉ**, **provider thiếu**, hay **TLS protocol/cipher incompatibility**.

### Ma trận kiểm tra TLS

| Điều cần kiểm | Bằng chứng/động tác an toàn |
|---|---|
| File tồn tại ở đúng **container/host namespace** | `ls -l`, `stat` trên đúng node/container |
| JVM service user đọc được | `namei -l`, ACL, group, SELinux label; không chmod 777 |
| Format PKCS12/JKS/PEM đúng với connector config | Kiểm tra `certificateKeystoreType`/`certificateKeystoreFile` hoặc PEM paths |
| Private key và certificate khớp | Dùng công cụ keytool/openssl phù hợp trong môi trường bảo mật |
| Secret được truyền đúng | Kiểm tra mechanism injection và độ dài/encoding mà không in giá trị |
| Alias có key entry | Kiểm tra `keytool -list`, alias, entry type, quyền |
| Certificate chưa hết hạn | Kiểm tra dates/SAN và clock skew |
| TLS handshake qua backend | `openssl s_client`/`curl` với CA verification, SNI và đúng port |

~~~bash
# Kiểm tra metadata; keytool có thể prompt password.
keytool -list \
  -storetype PKCS12 \
  -keystore /etc/tomcat/tls/server.p12

# Sau khi Connector đã lắng nghe, kiểm tra với trust chain đúng:
openssl s_client -connect 127.0.0.1:8443 \
  -servername app.example.test -brief
~~~

Không đưa password keystore vào command-line arguments trong shell history, CI logs hoặc `ps` output; dùng cơ chế secret injection bảo vệ theo nền tảng. Lệnh `openssl s_client` ở ví dụ chủ yếu hiển thị handshake details; nếu cần quyết định pass/fail theo trust, dùng CA file/trust store đúng, xác minh hostname, chain và return code — **không bỏ qua certificate verification để chữa lỗi startup**.

### Một ví dụ lỗi path trong container

`server.xml` tham chiếu `/etc/tomcat/tls/server.p12`, nhưng file thật chỉ được mount vào `/mnt/secrets/server.p12`. Ở host file có thể tồn tại; trong container process thấy path khác. Sửa **mount/config path** theo deployment source-of-truth, đồng bộ quyền user container và certificate rotation. Không copy private key trực tiếp vào image chỉ để làm nó “tồn tại”.

## 10. AJP Connector lỗi vì `secretRequired`, port và network

Nếu ứng dụng dùng Apache httpd/mod_jk hoặc một proxy nói AJP, cần hiểu Tomcat 11 mặc định `secretRequired="true"`. AJP Connector sẽ **không start** nếu `secretRequired=true` mà không có `secret` không rỗng. Kết quả có thể xuất hiện như:

~~~text
The AJP Connector is configured with secretRequired="true"
but the secret attribute is either null or "".
This combination is not valid.
~~~

Đây là kiểm soát bảo mật, không nên “sửa nhanh” bằng:

~~~xml
<!-- KHÔNG dùng kiểu tắt bảo vệ này trên mạng không tin cậy. -->
<Connector protocol="AJP/1.3"
           port="8009"
           secretRequired="false" />
~~~

### Cách xử lý đúng

1. Xác nhận ứng dụng **thực sự cần AJP**. Nếu chỉ dùng HTTP/HTTPS reverse proxy, bỏ Connector AJP không cần thiết.
2. Nếu cần AJP, cấu hình `secret` không rỗng trên cả Tomcat worker và phía proxy với cơ chế quản lý secret an toàn; không lộ secret trong log/config repository công khai.
3. Chỉ bind AJP vào interface/mạng được tin cậy, chặn trực tiếp từ Internet.
4. Kiểm tra port 8009 không xung đột, IP bind tồn tại và network ACL đúng.
5. Xác nhận Tomcat/Proxy AJP versions và thuộc tính allowed request attributes.
6. Kiểm thử backend qua proxy và kiểm tra AJP logs, không suy ra từ HTTP 8080.

**Lưu ý:** `secretRequired` điều khiển việc **yêu cầu cấu hình secret khi Connector startup**. Khi đã đặt secret không rỗng, workers cũng phải trình secret đúng; không coi `secretRequired=false` là cho phép client bỏ qua một secret đã cấu hình.

## 11. Web application không deploy: phân biệt Context fail với Catalina fail

Một cấu hình service có thể hoàn toàn đúng, Tomcat LISTEN ở 8080, nhưng WAR `/shop` lỗi khi triển khai:

~~~text
SEVERE [main] org.apache.catalina.core.StandardContext.startInternal
One or more listeners failed to start.
Context [/shop] startup failed due to previous errors
~~~

Những dòng này **không chứng minh Tomcat process đã chết**. Chúng nói một Context không deploy thành công; nếu các Context khác vẫn hoạt động thì xử lý trong phạm vi ứng dụng, không restart mọi backend nếu chưa cần.

### Cây chẩn đoán Context

~~~mermaid
flowchart TD
    A["Tomcat process alive, /shop fails"] --> B{"Có stacktrace đầu tiên?"}
    B -- "Không" --> C["Đọc Catalina + localhost logs + app stdout"]
    B -- "Có" --> D{"Loại lỗi?"}
    D -- "Class/namespace" --> E["javax vs jakarta, WAR libs, Java class version"]
    D -- "Listener/Filter" --> F["Servlet init, Spring context, DI/config"]
    D -- "JNDI/DB" --> G["Resource name, credentials, driver, network"]
    D -- "JSP/Jasper" --> H["work/temp, writable disk, Java compiler"]
    D -- "WAR/resource" --> I["Artifact hash, exploded directory, permissions"]
    C --> D
    E --> J["Sửa đúng artifact/config rồi redeploy"]
    F --> J
    G --> J
    H --> J
    I --> J
~~~

### Jakarta/Servlet API mismatch

Tomcat 9 dùng `javax.servlet.*` còn Tomcat 10.1/11 dùng `jakarta.servlet.*`. Một WAR Spring Boot 2.x/Servlet 4/`javax.*` được deploy trực tiếp lên Tomcat 11 **không tự tương thích**. Có thể gặp:

~~~text
java.lang.NoClassDefFoundError: javax/servlet/ServletContextListener
java.lang.ClassNotFoundException: javax.servlet.Filter
java.lang.IllegalArgumentException: Unable to create instance of ...
~~~

Giải pháp là **migrate/build ứng dụng cho Jakarta** và đúng Spring Boot/framework/container version; không chữa bằng copy `javax.servlet-api.jar` vào `CATALINA_HOME/lib` hoặc `WEB-INF/lib` để đánh lừa classloader. Một servlet API trùng/khác namespace trong WAR có thể tạo classloading conflict nặng hơn.

### Java version của ứng dụng

Một WAR có dependencies được compile cho Java 21 nhưng Tomcat 11 đang dùng Java 17 có thể lỗi `UnsupportedClassVersionError` trong deployment, dù Catalina khởi động bình thường. Đọc tên class trong exception; nâng runtime JDK theo tập version được hỗ trợ hoặc build lại application target version đúng.

### Lỗi `NoClassDefFoundError` không phải luôn “thiếu JAR”

Class có thể tồn tại nhưng thất bại khi initialize static block, thiếu transitive dependency hoặc version binary mismatch. `NoClassDefFoundError: Could not initialize class` và `ClassNotFoundException` không hoàn toàn đồng nghĩa. Đọc nested cause và kiểm tra classpath/packaging `provided` vs runtime dependencies của WAR.

### Spring application context fail

Đối với Spring Boot WAR, stacktrace có thể chứa `BeanCreationException`, `UnsatisfiedDependencyException`, `Failed to configure a DataSource` hoặc configuration binding failure. Đây là lỗi **application bootstrap**; Tomcat Connector có thể vẫn phục vụ các Context khác. Không bỏ `@Configuration` hoặc vô hiệu hóa authentication để làm context khởi động bằng mọi giá; sửa env/profile/secret/DB/schema phù hợp.

## 12. JNDI/DataSource/Realm gây thất bại startup

Một Context/Realm có thể tham chiếu resource chưa được khai báo hoặc datasource không lấy được connection:

~~~text
javax.naming.NameNotFoundException: Name [jdbc/ShopDB] is not bound
java.sql.SQLException: Access denied for user ...
java.sql.SQLNonTransientConnectionException: Connection refused
java.lang.ClassNotFoundException: org.postgresql.Driver
~~~

Với Tomcat 11, `javax.naming.*` vẫn là **Java SE JNDI API** và không bị đổi thành `jakarta.naming.*`; đừng tự thay mọi chữ `javax` thành `jakarta` trong thông báo JNDI.

### Phân loại trước khi sửa

| Lỗi | Kiểm tra |
|---|---|
| `NameNotFoundException` | Resource name, `java:comp/env` prefix, Context placement, `resource-ref` |
| JDBC driver missing | Driver JAR ở vị trí được Tomcat factory/classloader kỳ vọng, version tương thích |
| Authentication denied | Secret source, username/role và DB-side grants; không log password |
| Connection timeout/refused | DNS/service IP/port, firewall, TLS, DB availability |
| Pool exhaustion | Max connections, concurrent start, DB max connections, leak/long transaction |
| Schema migration fail | Flyway/Liquibase/app initializer và DB permissions/transaction/locks |

Không phải mọi JNDI/DB failure đều làm Catalina dừng: một webapp có thể fail Context, một Realm dùng cho toàn Host/Engine có thể ảnh hưởng cả nhóm ứng dụng. **Cấp độ lỗi phụ thuộc thành phần nào cần resource khi bootstrap**.

### Ví dụ JNDI Resource (chỉ fragment)

~~~xml
<Context>
    <Resource name="jdbc/ShopDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/shop"
              maxActive="30" />
</Context>
~~~

Đây không phải config copy dùng ngay: thiếu credential injection, TLS, validation query, pool timeouts/limits và actual driver JAR. `javax.sql.DataSource` vẫn là Java SE API, hợp lệ cả trên Tomcat 11. Nếu project dùng DBCP factory thay Tomcat JDBC Pool factory, thuộc tính pool và thư viện sẽ khác. Đừng tự thay `factory` chỉ để tránh một startup exception khi chưa hiểu dependency và classloader.

## 13. JSP/Jasper và đường dẫn tạm không ghi được

Tomcat có thể khởi động và trả static content, nhưng JSP compile fail khi Jasper không thể ghi generated servlet source/classes vào `$CATALINA_BASE/work` hoặc directory do cấu hình `scratchdir` quyết định. Ví dụ:

~~~text
java.nio.file.AccessDeniedException: .../work/Catalina/localhost/shop/...
org.apache.jasper.JasperException: Unable to compile class for JSP
java.io.IOException: No space left on device
~~~

JSP compile error thường phát sinh **khi request tới trang JSP đầu tiên**, không nhất thiết làm toàn bộ Tomcat fail startup. Nhưng nếu ứng dụng/framework eager-initialize một JSP hoặc build view lúc khởi tạo, có thể thấy lỗi sớm.

### Các bước điều tra

1. Kiểm tra request nào gây lỗi và đây có thực sự là JSP/Jasper, không phải servlet/application exception.
2. Xác định `work`/`temp` path, `java.io.tmpdir`, writable mount/volume và quyền user Tomcat.
3. Kiểm tra disk free, inode/quota, container read-only root filesystem, SELinux/AppArmor denial.
4. Kiểm tra classpath/taglib/Java/JSP version và dependency compile của app.
5. Nếu generated JSP class tồn tại từ release cũ, chỉ cleanup **đúng generated artifacts** theo runbook khi app đã được drain/stop, không xóa toàn bộ working directory đang chạy và không sửa file WAR trực tiếp.
6. Chạy integration test JSP/taglib sau sửa, không chỉ `curl /`.

Không cấp chmod 777 cho `work` để “chữa nhanh”. Phân quyền cần tối thiểu đúng theo service user, bảo đảm không có process khác có thể ghi class files mà Tomcat sẽ nạp.

## 14. Quyền truy cập Linux: owner, group, ACL và quyền trên thư mục cha

Thông báo `Permission denied` không đủ để biết nên chạy `chown` hay `chmod`. Trên Linux, muốn mở một file, user phải có quyền **traverse/search (`x`) trên mọi thư mục cha**, và tùy thao tác cần quyền `r`/`w` lên file/directory đích. ACL, mount options, SELinux/AppArmor và read-only filesystem có thể chặn ngay cả khi mode bits trông hợp lý.

### Đường đi thực tế

~~~text
/opt/tomcat-11/                  binaries và thư viện
/srv/tomcat/shop-node-a/
    conf/server.xml              container config: cần đọc, không nên cho JVM sửa
    logs/                        cần tạo/ghi logs nếu còn dùng file handlers
    temp/                        JVM temp/uploads
    work/                        Jasper-generated files
    webapps/shop.war             cần đọc và có thể giải nén theo Host policy
/etc/tomcat/tls/server.p12       TLS private key: cần đọc, không public
~~~

### Lệnh kiểm tra theo đúng user

~~~bash
# Kiểm tra service user identity.
id tomcat

# Xem owner/mode/ACL/path traversal ở toàn bộ đường dẫn.
namei -l /srv/tomcat/shop-node-a/conf/server.xml
stat -c '%A %U:%G %n' /srv/tomcat/shop-node-a/conf/server.xml
getfacl /srv/tomcat/shop-node-a/conf/server.xml

# Kiểm tra khả năng đọc mà không in nội dung nhạy cảm.
sudo -u tomcat test -r /srv/tomcat/shop-node-a/conf/server.xml
echo "tomcat can read server.xml: $?"

# Kiểm tra quyền ghi directory mà không tạo/xóa file.
sudo -u tomcat test -w /srv/tomcat/shop-node-a/logs
echo "tomcat can write logs directory: $?"
~~~

Kết quả `test -r`/`test -w` là điều kiện cần nhưng chưa đủ: SELinux policy, mount read-only, quota hoặc file path được thay bằng symlink có thể vẫn gây lỗi ở thời điểm thao tác thật. Việc chạy `sudo -u tomcat` trong interactive shell cũng chưa mô phỏng toàn bộ systemd sandbox/container security context.

### Quy tắc cấp quyền tối thiểu

| Đường dẫn | Yêu cầu thường gặp | Tránh |
|---|---|---|
| `CATALINA_HOME/bin/lib` | Process user đọc, chạy script được phép; binaries quản lý bởi admin | Cho Tomcat ghi/sửa JAR container |
| `CATALINA_BASE/conf` | Đọc config, admin/CI ghi theo quy trình | Cho mọi user/ứng dụng sửa `server.xml` |
| `CATALINA_BASE/logs` | Process user ghi nếu JULI/access logs là file | Mode 777 hoặc dùng chung log directory giữa nhiều instances |
| `CATALINA_BASE/temp/work` | Process user ghi, thư mục riêng mỗi instance | Thư mục temp public hoặc share không kiểm soát |
| WAR/webapps | Process user đọc; write chỉ khi deploy/unpack policy thật cần | Cho process tùy ý upload và overwrite WAR trên production |
| TLS private key | Chỉ đúng group/user service được đọc | `chmod 644` private key hoặc copy vào image công khai |

Một baseline production an toàn có thể giữ config/binaries do root/CI sở hữu, service user `tomcat` chỉ đọc, còn directories runtime được service user sở hữu. **Không tồn tại một lệnh `chown -R` đúng cho mọi installation**: với deploy immutable WAR, `webapps` có thể chỉ cần đọc; với autoDeploy/unpackWARs, cần lập kế hoạch riêng cho nơi giải nén.

## 15. SELinux, AppArmor, read-only mounts và quota

Ngay cả khi `ls -l` cho thấy user có quyền, một chính sách bắt buộc có thể chặn:

| Thành phần | Biểu hiện | Cách kiểm tra có kiểm soát |
|---|---|---|
| SELinux | AVC denial, `Permission denied` dù Unix mode hợp lệ | `getenforce`, `ausearch`/audit logs, `ls -Z` |
| AppArmor | Denied access/execution/network trong kernel audit | `aa-status`, `journalctl -k` hoặc audit logs |
| Read-only filesystem | `Read-only file system` khi tạo temp/work/log | `findmnt`, container filesystem mounts |
| Disk full | `No space left on device` | `df -h`, logs/volumes quotas |
| Inode full | `No space left on device` dù còn dung lượng | `df -i`, file count/retention |
| File descriptor limit | `Too many open files`, socket/file errors | service limits, `/proc/<pid>/limits` |
| PID/thread cgroup limit | JVM không tạo được thread | `pids.max`, systemd `TasksMax`, limits |
| K8s Secret volume | Keystore readable ở host nhưng not inside pod hoặc mode sai | `kubectl describe pod`, mounts, `securityContext` |

~~~bash
# Linux read-only diagnostics, không thay policy.
getenforce
sudo ausearch -m AVC -ts recent
ls -Z /srv/tomcat/shop-node-a/conf/server.xml

findmnt /srv/tomcat/shop-node-a
df -h /srv/tomcat/shop-node-a
df -i /srv/tomcat/shop-node-a

# Kiểm tra lệnh thực nếu có permission và platform hỗ trợ.
sudo journalctl -k --since "30 minutes ago"
~~~

**Không tắt SELinux/AppArmor toàn hệ thống để “xác nhận lỗi” trên production.** Có thể cô lập nguyên nhân trên staging bằng policy profiling/denial logs và sửa đúng file contexts, domain/type enforcement hoặc AppArmor profile; sau đó xác nhận protection vẫn bật. Với bind port khác 8080, SELinux có thể còn có network port labeling constraints, không phải chỉ file owner.

### Read-only root filesystem trong container

Đối với container hardening `readOnlyRootFilesystem: true`, Tomcat/JVM vẫn cần thư mục tạm hoặc ứng dụng cần scratch space. Mount **những đường dẫn ghi thật sự cần**:

~~~yaml
# Fragment Pod spec: minh họa, không phải manifest hoàn chỉnh.
spec:
  securityContext:
    runAsNonRoot: true
  containers:
    - name: tomcat
      image: registry.example.test/shop/tomcat:release
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
      volumeMounts:
        - name: tomcat-temp
          mountPath: /srv/tomcat/temp
        - name: tomcat-work
          mountPath: /srv/tomcat/work
  volumes:
    - name: tomcat-temp
      emptyDir: {}
    - name: tomcat-work
      emptyDir: {}
~~~

Chỉ là ví dụ: image phải thực sự cấu hình `CATALINA_BASE` và `java.io.tmpdir`/`work` tương ứng, mọi đường dẫn còn được Tomcat ghi đã được provision, và UID/GID phải được xác nhận. Việc mount `emptyDir` làm data **không tồn tại sau Pod replacement**; nếu dùng persistence/session/file uploads cần giải pháp state riêng. Không cho root filesystem writable toàn bộ chỉ vì thiếu một scratch directory.

## 16. systemd báo failed: phân biệt ExecStart với Java/Servlet

Một unit systemd có thể thất bại **trước khi** JVM được thực thi. Các status thường gặp:

| systemd status | Gợi ý |
|---|---|
| `status=203/EXEC` | Path `ExecStart` sai, file không executable hoặc interpreter không hợp lệ |
| `status=200/CHDIR` | `WorkingDirectory` không truy cập được |
| `status=217/USER` | `User` được chỉ định không hợp lệ/không sử dụng được |
| `status=1/FAILURE` | Script/JVM trả exit 1; phải đọc stdout/stderr nested cause |
| `start-limit-hit` | Restart loop vượt StartLimit; lỗi gốc thường nằm ở các lần trước |
| `timeout` | Process không hoàn tất điều kiện readiness/Type hoặc stop/start deadline |

Status codes là gợi ý theo systemd, không phải bảng thay thế tra cứu `journalctl` và version manual. Với `Type=forking` cùng `catalina.sh run`, service manager có thể chờ mô hình fork không xảy ra; với `Type=simple` nhưng `ExecStart=startup.sh` thì JVM tách process/background làm unit không quản lý PID đúng.

### Mẫu unit tối giản để hiểu lifecycle

~~~ini
# /etc/systemd/system/tomcat-shop.service (minh họa staging)
[Unit]
Description=Tomcat shop instance
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=CATALINA_HOME=/opt/tomcat-11
Environment=CATALINA_BASE=/srv/tomcat/shop-node-a
WorkingDirectory=/srv/tomcat/shop-node-a
ExecStart=/opt/tomcat-11/bin/catalina.sh run
Restart=on-failure
RestartSec=5
TimeoutStopSec=90
StandardOutput=journal
StandardError=journal
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
~~~

Đây không phải unit production hoàn chỉnh: còn Java path, env/secrets management, writable paths, systemd hardening, restart budget, graceful stop. Với Tomcat chạy foreground, `Type=simple` phù hợp hơn kiểu unit giả định daemonize. Với `jsvc`/Commons Daemon, service model khác, cần dùng mẫu đúng launcher.

### Quan sát unit mà không lộ secret

~~~bash
sudo systemctl status tomcat-shop --no-pager --full
sudo journalctl -u tomcat-shop -b --no-pager --since "30 minutes ago"
sudo systemctl show tomcat-shop -p User -p Group \
  -p ExecStart -p WorkingDirectory -p MainPID -p Result
~~~

Không in toàn bộ Environment/EnvironmentFiles trong ticket nếu chúng chứa secret. Shell login của admin có thể có Java 21 trong khi systemd service vẫn dùng JDK 11 do `EnvironmentFile` cũ; phải kiểm tra actual process/JVM trên đúng service.

### CRLF/shebang và executable permission

Script `catalina.sh`/custom entrypoint có thể lỗi `/bin/sh^M: bad interpreter` nếu file dùng Windows CRLF, hoặc `Permission denied` nếu thiếu executable bit. Kiểm tra file mode/encoding theo image/repo build; sửa tại source artifact và rebuild có checksum. Không tự thay toàn bộ quyền trên `bin`/`conf` như một cách “sửa mọi script”.

## 17. Windows Service: Java runtime khác shell và quyền tài khoản

Tomcat cài như Windows Service có thể dùng Commons Daemon/Procrun. Windows service có thể lưu path JVM riêng trong service configuration/registry, chạy dưới `LocalService`/một domain account và có working directory/ACL khác PowerShell của admin.

Vì thế:

- `java -version` trong cmd/PowerShell không chứng minh Java mà Procrun service đang dùng.
- `JAVA_HOME` của logged-in user có thể **không** có trong service account environment.
- Keystore, `logs`, `work`, `temp` và WAR paths cần NTFS ACL cho service identity thật.
- Mapped network drives thường không có trong session của Windows service; dùng UNC path với identity được phép nếu policy cho phép.
- Service error có thể nằm ở Event Viewer/Commons Daemon logs trước khi JULI kịp ghi.
- JVM DLL bitness/JDK version phải khớp service wrapper; `Unable to load JVM DLL` không phải Servlet exception.

Lệnh read-only:

~~~powershell
# Dùng trong PowerShell được cấp quyền trên máy Windows thật.
Get-Service -Name "Tomcat*" | Format-Table Name,Status,StartType
Get-CimInstance Win32_Service |
    Where-Object { $_.Name -like "*Tomcat*" } |
    Select-Object Name,State,StartName,PathName
Get-NetTCPConnection -State Listen -LocalPort 8080 -ErrorAction SilentlyContinue
~~~

Đường dẫn `PathName` có thể chứa arguments nhạy cảm. Không xuất ra hệ thống ticket không kiểm soát. Khi sửa service Java path, dùng công cụ quản lý Windows Service/Procrun và change procedure phù hợp; không chỉ cập nhật một biến môi trường của user.

## 18. Docker: entrypoint, image và exit code

Một container Tomcat nên giữ JVM/container process trong foreground:

~~~dockerfile
FROM tomcat:11.0-jre21-temurin
COPY shop.war /usr/local/tomcat/webapps/shop.war
EXPOSE 8080
CMD ["catalina.sh", "run"]
~~~

Đây là **Dockerfile ví dụ**, không phải sản phẩm production: image tag có thể thay đổi, nên pin digest được kiểm duyệt; cần non-root identity, file permissions, read-only/writable mount design, secrets và resource limits. Nếu image đã có ENTRYPOINT riêng, kiểm tra cách `CMD` được kết hợp, không giả định dòng `CMD` chắc chắn được thực thi đúng như mong muốn.

### Những sai lầm phổ biến

| Triệu chứng | Kiểm tra |
|---|---|
| Container thoát ngay, exit 0 | Entry point chỉ chạy `startup.sh` và shell kết thúc |
| Container exit 1 | JVM/launcher/`server.xml` fatal exception trong `docker logs` |
| Exit 137, OOMKilled | cgroup memory limit, memory peak/GC/native memory |
| `Permission denied` vào logs/work | image UID, ownership, mounted volume mode |
| File WAR/keystore không tồn tại | Dockerfile COPY path, mount path, image digest, secrets |
| Port published nhưng app không truy cập | Docker `-p`/container listen address, wrong context path, startup failure |
| Logs thiếu | `catalina.out` bị redirect vào file, logging driver chỉ thu console |

~~~bash
docker ps -a --filter name=tomcat-shop
docker logs --timestamps --tail 200 tomcat-shop
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' tomcat-shop
docker inspect --format '{{.Config.Image}}' tomcat-shop
~~~

Lệnh `docker inspect` chỉ là nguồn metadata; nếu cần xác minh đúng content, kiểm tra immutable image digest và build manifest. Không mở container đang lỗi để sửa nội dung bằng tay rồi coi đó là fix bền vững: rebuild artifact/image để lặp lại được sau restart.

## 19. Kubernetes: CrashLoopBackOff không chỉ là lỗi Java

Kubernetes có nhiều giai đoạn trước khi Tomcat chạy:

~~~mermaid
flowchart LR
    I["Image pull"] --> M["Mount Secrets/ConfigMaps/Volumes"]
    M --> C["Container created"]
    C --> S["JVM start"]
    S --> T["Tomcat start"]
    T --> W["WAR/context init"]
    W --> R["Readiness true"]
    R --> L["Service/Ingress sends traffic"]
~~~

| Pod status/Reason | Điểm điều tra |
|---|---|
| `ImagePullBackOff` | Image registry credentials/network/tag; JVM **chưa chạy** |
| `CreateContainerConfigError` | Secret/ConfigMap key/env/mount malformed; JVM chưa start |
| `ContainerCreating` kéo dài | PVC attach/mount, CSI, init containers, resources |
| `CrashLoopBackOff` | JVM/launcher exit, config, OOM, liveness restart |
| `OOMKilled` | cgroup memory, RSS, heap/native sizing |
| `Running` nhưng not-ready | Context startup, readiness route, dependency health |
| `Pod terminating` lâu | Long in-flight requests, WebSockets, preStop/termination grace |

### Một nhóm lệnh chẩn đoán

~~~bash
kubectl -n shop-staging get pod -o wide
kubectl -n shop-staging describe pod shop-tomcat-abc123
kubectl -n shop-staging logs shop-tomcat-abc123 -c tomcat --tail=250
kubectl -n shop-staging logs shop-tomcat-abc123 -c tomcat --previous --tail=250
kubectl -n shop-staging get events --sort-by=.lastTimestamp
~~~

Tên Pod/container/namespace là minh họa. `--previous` chỉ xem logs của container instance trước **nếu còn**, không bảo đảm lưu mọi lịch sử sau nhiều lần restart/rotation. Với Pod không tạo được container do mount/image lỗi, `describe`/Events thường quan trọng hơn `logs`.

### Liveness probe gây restart nhầm

Một container có thể đang khởi động chậm hợp lệ nhưng liveness check chạy quá sớm và giết JVM liên tục. Với Spring Boot WAR, cần chắc probe path bao gồm Context (ví dụ `/shop/actuator/health/liveness`), không nhầm `/actuator/health/liveness` ở ROOT; với Tomcat thuần, ứng dụng cần cung cấp probe route của riêng mình.

Sử dụng `startupProbe` cho thời gian cold start dài, `readinessProbe` để ngừng route khi chưa sẵn sàng, `livenessProbe` chỉ cho tình trạng process cần restart. Nếu probe sai path trả 404, đừng chữa bằng cách luôn trả 200 mà không kiểm tra Context thực tế.

### Kiểm tra quyền của volume mà không làm container root

`runAsUser`, `runAsGroup`, `fsGroup` và Secret/ConfigMap `defaultMode` ảnh hưởng quyền file. Lỗi keystore Secret mount mode 0400 nhưng file owner không trùng container UID có thể gây `AccessDeniedException`. Cần thiết kế correct securityContext/permissions theo nền tảng; không tự thêm `privileged: true` hoặc `runAsUser: 0` cho Tomcat production.

## 20. Ma trận triệu chứng → nguyên nhân → bằng chứng ưu tiên

Tập trung vào **exception đầu tiên liên quan** và trạng thái process/Connector, không chỉ dòng wrapper cuối cùng.

| Triệu chứng/log | Giả thuyết ưu tiên | Bằng chứng cần thu |
|---|---|---|
| `java: command not found` | Java không trong environment của launcher | Service Java path, `JAVA_HOME`/`JRE_HOME`, executable tồn tại |
| `No such file or directory` khi chạy script | Sai HOME/BASE/path, CRLF/shebang hoặc thiếu interpreter | `file`, `stat`, `namei -l`, script mode |
| `UnsupportedClassVersionError` | Java runtime cũ hơn class compile | `java -version` của service, class major, dependency |
| `Unrecognized VM option` | Flag không hợp lệ với JDK đang dùng | JVM stderr đầu tiên, `JAVA_OPTS/CATALINA_OPTS` |
| `Could not reserve enough space for object heap` | Heap lớn hơn memory/address space budget | `-Xmx/-Xms`, cgroup, RAM, architecture |
| `SAXParseException` | XML không well-formed | `catalina.sh configtest`, dòng/column |
| `ClassNotFoundException` trong Server/Listener | Custom component JAR thiếu hoặc className sai | `CATALINA_BASE/lib`/`CATALINA_HOME/lib`, classloader |
| `BindException: Address already in use` | Port đang được chiếm | `ss -lntp` trên đúng host/network namespace |
| `Cannot assign requested address` | Connector bind IP không thuộc node | `ip addr`, DNS/bind config/container interface |
| `Permission denied` khi bind 443 | Low-port capability/policy không phù hợp | Service user, SELinux policy, port/capabilities |
| `UnrecoverableKeyException` | Keystore key/password/alias không đúng | Keystore metadata, secret injection, TLS config |
| AJP `secretRequired` validation | AJP Connector có secret policy sai | AJP config, proxy worker secret, network restriction |
| `NameNotFoundException` JNDI | Resource name/binding thiếu | Context/GlobalNamingResources/resource-ref |
| JDBC driver `ClassNotFoundException` | Driver ở classloader sai hoặc thiếu | Driver JAR location, factory, version |
| `NoClassDefFoundError: javax/servlet/...` | WAR Java EE cũ trên Tomcat Jakarta | Build/framework version, API namespace |
| `BeanCreationException` | Spring app config/profile/bean lỗi | Root cause, application logs, env secrets |
| `JasperException` | JSP/TLD/compiler/work permissions | Jasper logs, `work`, JSP source, libraries |
| `AccessDeniedException` | Permission/ACL/SELinux/readonly FS | Service UID, `namei`, mounts, AVC logs |
| `No space left on device` | Disk hoặc inode/quota đầy | `df -h`, `df -i`, quota, temp/log rotation |
| `Too many open files` | File descriptor limit/sockets/leak | Service `LimitNOFILE`, open fds, socket metrics |
| `OOMKilled`/exit 137 | Container/node cgroup OOM | Pod Events, limits/RSS, restart history |
| systemd `203/EXEC` | Launcher không execute được | `ExecStart`, executable mode/shebang |
| `CrashLoopBackOff` + liveness failed | Probe sai hoặc app chưa startup | Probe path/startup budget, previous logs |
| Tomcat LISTEN, public LB 503 | Proxy/backend health/correct Host/Context | Backend direct test, LB logs, routing/firewall |
| Tomcat process active, `/shop` 404 | Context chưa deploy hoặc URL sai | WAR deployment logs, Context path, Host mapping |

**Đây là bảng phân loại để chọn phép đo tiếp theo**, không phải công thức chắc chắn một log = một nguyên nhân. Ví dụ `Permission denied` có thể đến từ Unix mode, SELinux, AppArmor, keystore ACL, mount read-only hoặc service sandbox; phải xem file/path và OS audit.

## 21. Đọc stacktrace startup theo nguyên nhân gốc

Tomcat dùng nhiều lifecycle components và có thể bọc lỗi nhiều tầng:

~~~text
SEVERE ... org.apache.catalina.startup.Catalina.start
org.apache.catalina.LifecycleException:
    Failed to start component [StandardServer[-1]]
  Caused by: org.apache.catalina.LifecycleException:
    Failed to start component [Connector["https-jsse-nio-8443"]]
  Caused by: java.io.FileNotFoundException:
    /etc/tomcat/tls/server.p12 (Permission denied)
~~~

Ví dụ là **stacktrace giả lập để học**. Nếu chỉ tìm `LifecycleException` rồi nâng Java/Connector threads, bạn sẽ bỏ lỡ nguyên nhân thật: **process không đọc được keystore**.

### Phương pháp đọc

1. Tìm timestamp của **lần start thất bại cụ thể** — tránh gộp log từ nhiều lần restart.
2. Xác định component name trong wrapper: `Server`, `Service`, `Connector`, `Host`, `Context`, `Valve`, `Realm` hay application class.
3. Tìm `Caused by` cuối có thông tin hữu ích, nhưng cũng đọc chuỗi trước để biết scope lỗi.
4. Ghi **file/port/class/property** cụ thể xuất hiện trong exception.
5. Đối chiếu quyền/đường dẫn/env/format trên **đúng instance**.
6. Chỉ sau đó mới chọn fix nhỏ nhất; kiểm tra các lỗi kế tiếp không bị che.

### Khi stacktrace đầu tiên bị cuộn mất

Ví dụ `journalctl -n 50` có thể chỉ chứa đoạn shutdown/restart cuối. Cần mở rộng cửa sổ theo thời gian; trên container đọc cả `--previous` nếu còn, và lưu từ centralized logging. Không tùy tiện thay log level thành TRACE toàn hệ thống khi service đang crash loop: có thể đầy disk và làm mất evidence nhanh hơn.

### Khi không có log nào

Một JVM không start do command-line option hoặc loader lỗi có thể thoát **trước JULI init**, nên `catalina.*.log` không tồn tại. Kiểm tra:

- systemd stdout/stderr / Docker/K8s runtime logs / Windows service wrapper.
- Thông báo `ExecStart`, `JAVA_HOME`, JDK executable, native libraries.
- File descriptor redirection `catalina.out` theo launcher.
- Filesystem read/write cho logs và temp; có thể JULI không tạo được file.
- Container image/volume mount failure từ platform events trước khi JVM start.

Không dùng việc thiếu `catalina.out` làm bằng chứng chưa từng có process Java — foreground `catalina.sh run` có thể chỉ ghi vào stderr/journald.

## 22. Lập sơ đồ biến môi trường và thứ tự ưu tiên cấu hình

Một lỗi thường phát sinh vì admin sửa đúng tên property nhưng **sai nơi cấu hình có hiệu lực**:

~~~text
CI/CD pipeline / image build
    │
    ├── Immutable image / WAR artifact
    ├── ConfigMap / Secret / systemd EnvironmentFile
    ├── Entrypoint / catalina.sh / setenv.sh
    ├── Java binary and JVM args
    ├── CATALINA_HOME binaries
    ├── CATALINA_BASE conf + lib + webapps
    └── Runtime network, disks, user, SELinux/AppArmor
             │
             └── Tomcat process, Contexts, Connectors
~~~

### Những giá trị cần ghi khi điều tra

| Giá trị | Vì sao cần | Rủi ro dữ liệu |
|---|---|---|
| `JAVA_HOME`, `JRE_HOME`, Java version | Runtime thật khi process khởi động | Đường dẫn nội bộ |
| `CATALINA_HOME`, `CATALINA_BASE` | Source của binaries và config | Đường dẫn/instance metadata |
| Java major, Tomcat version, WAR checksum | Compatibility và rollback | Bản build, không chứa secret |
| `server.xml` Connector/Host/Context | Ports, TLS, namespaces | Có thể chứa password/secret nếu cấu hình sai |
| JVM flags `-Xms/-Xmx/-Xlog` | Memory/GC bootstrap | Có thể lộ `-Dpassword=...` |
| systemd unit/Windows service identity | User/ACL/working dir | Có thể chứa credential |
| Docker image digest/K8s env/mount | Đúng artifact/config đang chạy | Secret ConfigMap/volume |
| Node IP/network namespace | Bind and firewall diagnosis | Network topology |

Tốt hơn hết lưu **bản config đã redact và hash** cùng release ID. Đừng paste toàn bộ `env`, `docker inspect`, `/proc/<pid>/environ` hoặc `ps args` vào ticket public: chúng có thể chứa keys và tokens. Nếu cần kiểm chứng một secret đã được inject, dùng **existence/length/checksum không thể đảo** theo quy trình bảo mật, không in raw secret.

### Embedded Tomcat khác Tomcat độc lập

Nếu ứng dụng là Spring Boot executable JAR nhúng Tomcat, launcher thường là `java -jar app.jar`. Cấu hình Connectors/Context có thể nằm ở `application.yml`, Spring Boot properties hoặc Java customizers, **không nhất thiết có `$CATALINA_BASE/conf/server.xml` để chạy `configtest`**. Quy trình ứng dụng nhúng cần xem Spring Boot startup logs, active profiles, actuator readiness, Java/runtime và framework/web server factories. Không áp recipe sửa `server.xml` của standalone Tomcat cho một Boot JAR không có file đó.

## 23. Không làm mất phiên và dữ liệu trong quá trình khôi phục

Một thao tác restart đơn giản có thể khiến hệ thống phục vụ lại, nhưng có thể gây mất state:

- `HttpSession` local trong heap thường không tồn tại khi process chết; một số manager có restart persistence riêng nhưng không bảo đảm khi crash.
- File upload tạm trong `java.io.tmpdir` có thể bị mất/ghi dang dở.
- JSP compiled classes dưới `work` có thể được tái tạo nhưng phải đúng quyền và version.
- Background scheduler/job có thể retry; nếu không idempotent có thể chạy hai lần.
- POST order/payment có thể đã commit database trước khi client nhận response và bị retry.
- Tắt cả pool để “sửa đồng đều” có thể vượt availability budget và làm mất mọi session local.

### Recovery có kiểm soát

1. Đặt LB/drain backend lỗi; xác nhận nodes còn lại chịu được traffic và downstream DB capacity.
2. Ghi lại current deployment artifact, config snapshot, JVM version, logs và failure time.
3. Nếu sửa JDK/config, tạo artifact và config mới theo pipeline; giữ bản good đã biết.
4. Nếu cần thay file runtime/ownership, thực hiện với đúng service identity và maintenance scope.
5. Kiểm tra Java/configtest/port/permissions trên staging hoặc node đã cách ly khỏi LB.
6. Khởi động lại **một node**, xác minh Connector, Context, authentication/session, readiness và traffic thử.
7. Đưa vào pool dần, theo dõi 5xx, p99, JVM GC, active sessions và error logs.
8. Chỉ sau khi canary PASS mới áp dụng các node khác.

**Không rollback binary mù** nếu bản mới đã thay database schema, serialized session format hay auth token policy khiến bản cũ không đọc được dữ liệu. Rollback cần được đánh giá theo **data compatibility** chứ không chỉ restart.

## 24. Bài thực hành 1 — Lỗi Java runtime không đủ phiên bản

Mục tiêu: nhận ra lỗi ở **JVM runtime**, không nhầm với `server.xml`.

### Thiết lập trên máy staging

1. Cài Tomcat 11 ở đường dẫn riêng và chuẩn bị một JDK 17+ được hỗ trợ.
2. Chạy `version.sh` hoặc `catalina.sh version` với JDK 17+ để ghi baseline PASS.
3. Trong **một container lab hoặc shell disposable**, trỏ `JAVA_HOME`/`JRE_HOME` tới JDK 11 (nếu đã cài hợp lệ).
4. Thử chạy `catalina.sh version`/`configtest` trong lab và đọc stderr.
5. Phân biệt lỗi class-file Java 17/Tomcat 11 với lỗi missing `java`/launcher path.
6. Khôi phục Java 17+ và xác minh khởi động.

Ví dụ cách chạy mà **không thay service production**:

~~~bash
# Lệnh lab: điền path JDK có thật trong môi trường test.
export JAVA_HOME=/opt/jdks/jdk-17
unset JRE_HOME
"$CATALINA_HOME/bin/catalina.sh" version
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

Không cài JDK cũ hay đổi `JAVA_HOME` của service production để tái hiện lỗi. Chỉ thực hiện trong môi trường sandbox/staging và so sánh stderr + exit code của từng lệnh.

### Tiêu chí PASS

- Xác định đúng Java được launcher sử dụng, không chỉ `which java`.
- Giải thích vì sao Tomcat 11 yêu cầu Java 17+.
- Chỉ sửa đúng JDK selection ở deployment config, không sửa WAR/script tùy tiện.
- Không kết luận `configtest` PASS là toàn bộ service healthy.

## 25. Bài thực hành 2 — Lỗi XML và port collision

### Phần A: XML parse

1. Tạo **bản sao instance config trong staging** để không ảnh hưởng hệ thống thật.
2. Thêm một lỗi cú pháp XML rõ ràng trong bản sao `server.xml`, ví dụ thiếu dấu quote ở attribute.
3. Chạy `catalina.sh configtest` với đúng `CATALINA_BASE` của bản sao.
4. Lưu thông báo lỗi `SAXParseException`, line/column và exit code.
5. Khôi phục file, chạy `configtest` PASS.

### Phần B: BindException

1. Chọn **một port lab được phép**, ví dụ 18080; bảo đảm không public service.
2. Dùng một process test riêng chiếm port trên network namespace của Tomcat staging.
3. Cấu hình Tomcat test Connector bind cùng địa chỉ/port và khởi động.
4. Xem `BindException`/Connector lifecycle logs và `ss -lntp`.
5. Dừng **process test** theo workflow lab, không kill process bất kỳ đang listen.
6. Khởi động lại Tomcat lab, xác minh socket LISTEN và HTTP probe.

### Tiêu chí PASS

- Phân biệt XML configtest failure với runtime port conflict.
- Có bằng chứng process nào sở hữu port và network namespace.
- Không sửa tất cả Connectors cùng lúc.
- Không tăng quyền JVM/root để chữa port collision.

## 26. Bài thực hành 3 — Permission denied ở đúng service user

Mục tiêu là chứng minh **quyền đọc config/keystore và quyền ghi runtime paths** quan trọng hơn quyền của tài khoản admin.

1. Tạo một Tomcat instance test dưới `CATALINA_BASE` riêng, không nằm trong service production.
2. Chạy bằng dedicated non-root user, cấu hình logs/work/temp thuộc user đó.
3. Trong lab, làm file config test hoặc directory temp **không đọc/ghi được bởi user test** bằng ACL/mode đã ghi lại.
4. Chạy từ đúng service user và thu `AccessDeniedException`/`Permission denied`.
5. Dùng `namei -l`/`stat`/`getfacl`/`test -r/-w` để tìm đường dẫn gây lỗi.
6. Khôi phục quyền tối thiểu đúng file/directory trong lab, không `chmod 777`.
7. Với SELinux/AppArmor enabled, kiểm tra audit denials trước khi quyết định thay policy.
8. Khởi động lại app test và xác minh logs/work/temp hoạt động, config/binaries vẫn không ghi được bởi Tomcat process.

**Không tái hiện bằng cách khóa file keystore thật hoặc thay ownership trên volume production**. Mục tiêu là luyện phương pháp xác định identity/path/policy và rollback permission change.

## 27. Bài thực hành 4 — TLS keystore hoặc AJP không khởi động

Hai bài toán này thường xảy ra sau thay cấu hình an toàn, nhưng nguyên nhân là **hai policy khác nhau**.

### Case TLS

1. Dựng một HTTPS Connector **chỉ trong staging** với keystore PKCS12 test.
2. Xác nhận keystore test readable bởi user Tomcat và listener 8443 hoạt động.
3. Thử thay đường dẫn keystore trong **bản cấu hình staging** sang một file không tồn tại; không dùng private key production.
4. Thu exception gốc, xác nhận khác với một lỗi bind port.
5. Khôi phục path, dùng `keytool -list` và `openssl s_client` kiểm tra metadata/handshake với CA/SNI đúng.
6. Ghi chính sách bảo vệ private key và rotation; không chuyển password lên command line.

### Case AJP

1. Nếu lab dùng AJP, cố ý bỏ thuộc tính `secret` ở AJP Connector khi `secretRequired=true`.
2. Quan sát AJP Connector không start và Tomcat lifecycle logs.
3. Xác nhận HTTP Connector 8080 có thể vẫn hoạt động, nên chỉ kiểm tra `GET /` không phát hiện AJP failure.
4. Khôi phục secret bằng cơ chế quản lý secrets của lab và cấu hình AJP worker phù hợp.
5. Xác minh AJP port chỉ accessible trong mạng tin cậy, không public Internet.

**Không** chỉnh `secretRequired=false` trên mạng không tin cậy hoặc disable certificate verification để biến bài thực hành thành “PASS”.

## 28. Khi nào cần rollback và khi nào có thể sửa tại chỗ?

| Tình trạng | Lựa chọn ưu tiên | Lý do |
|---|---|---|
| JDK selection sai trên một node, WAR không đổi | Sửa service/env deployment config rồi test một node | Giữ artifact, thay nguyên nhân đã xác định |
| `server.xml` lỗi cú pháp sau đổi config | Rollback cấu hình đã biết tốt hoặc sửa bằng versioned change | Có thể xác minh bằng `configtest` trước khi start |
| Port collision với process khác | Xác minh owner, điều phối port/resource; không kill ngẫu nhiên | Có thể là service hợp lệ khác |
| Keystore file path/ACL sai | Sửa mount/ACL đúng file, giữ key an toàn | Không cần nới toàn filesystem |
| WAR R2 có `javax.servlet` trên Tomcat 11 | Build/migrate WAR hoặc dùng đúng supported stack | Không thể chữa bằng config port |
| Context app mới fail nhưng server khác healthy | Cách ly ứng dụng/redeploy có rollback | Tránh restart toàn cluster |
| Database schema đã bị contract không tương thích | Không rollback binary mù; phối hợp DB migration/roll-forward | R1 có thể không đọc schema R2 |
| Pod liên tục OOMKilled | Điều tra memory budget, native memory, app regression | Restart lặp lại không làm root cause biến mất |
| Lỗi permission chỉ xuất trên production do SELinux/ACL | Sửa policy cụ thể sau khi lấy audit evidence | Không tắt security globally |
| TLS/private key nghi lộ do chẩn đoán | Cô lập access/rotate keys theo incident policy | Bảo vệ confidentiality/integrity |

### Stop-the-line criteria

Ngừng phát hành thêm nếu:

- Nhiều nodes cùng fail startup sau một image/config/JDK update.
- LB healthy backend count xuống dưới mức chịu tải N-1.
- Một sửa chữa yêu cầu chạy root, tắt SELinux/AppArmor hoặc expose AJP/JMX/Manager.
- WAR không tương thích Java/Jakarta/DB/schema.
- Những thao tác cấp quyền hoặc “cleanup” sẽ xóa evidence/session state quan trọng.
- Có dấu hiệu secret leak, file ownership bất thường hoặc container bị compromise.

Trong trường hợp này, cần escalation/change review và rollback/roll-forward có kiểm soát. Một node start thành công chưa đủ để tuyên bố sự cố đã hết nếu security/functionality bị giảm.

## 29. Runbook production: từ phát hiện tới đóng sự cố

### Giai đoạn 1 — Phân loại tác động và tạo bằng chứng

1. Xác nhận timestamp UTC, service name, node/pod, release hash, user impact và SLO.
2. Kiểm tra có đang đổi JDK/Tomcat/WAR/config, rotate TLS secret, thay SELinux policy hay rollout Kubernetes không.
3. Lấy `systemctl status`/`journalctl` hoặc container/Pod logs, exit reason, `--previous` khi còn.
4. Kiểm tra process/port/Context/health để xác định S0–S5.
5. Tìm first meaningful exception và nested root cause, ghi component/path/port/class.
6. Bảo vệ logs/metrics/snapshots đã redact, không in secrets.

### Giai đoạn 2 — Giảm tác động

7. Nếu một backend lỗi, drain/isolate nó khỏi LB; bảo đảm các backend còn lại đủ capacity.
8. Nếu toàn bộ pool fail do config mới, tạm dừng rollout/restart loop theo runbook để bảo toàn evidence, có thể phục vụ maintenance page ở edge.
9. Kiểm tra external dependencies: DNS, TLS, DB, Redis, filesystem và network policy.
10. Chỉ sửa nguyên nhân ở đúng layer: Java path, JVM flag, XML, Connector, WAR, ACL, mount hoặc SELinux rule.
11. Chuẩn bị rollback artifact/config và xác minh data compatibility.

### Giai đoạn 3 — Xác minh sau sửa

12. Trên node cách ly, chạy basic Java/version/config checks.
13. Start một instance test/canary, xác minh **mọi Connectors cần thiết** đều LISTEN.
14. Kiểm tra Context routes, authentication/CSRF, JSP, JNDI/DataSource và TLS handshake.
15. Kiểm tra readiness/liveness không có false positive; ứng dụng đáp ứng lưu lượng nhỏ trước.
16. Đưa node vào LB dần, theo dõi 5xx, p95/p99, Connector busy, GC và memory.
17. Kiểm tra session/failover và N-1 capacity nếu thay node.
18. Mở rộng rollout khi canary PASS, có thời gian quan sát theo SLO.

### Giai đoạn 4 — Kết thúc

19. Ghi root cause và bằng chứng trước/sau, cấu hình nào thay, commit/hash, người thực hiện.
20. Thêm test tự động cho lỗi vừa gặp: JDK version gate, XML configtest, permissions, TLS keystore, AJP, startup probe hoặc deployment integration test.
21. Cập nhật runbook và secrets/permissions inventory, bảo đảm fix đi vào source-of-truth.
22. Theo dõi chỉ số hậu sự cố để phát hiện tái diễn; không chỉ đóng incident sau một HTTP 200.

## 30. Kiểm thử readiness sau khi Tomcat start

Phân biệt **sức khỏe process** với **khả năng phục vụ**. Khi Tomcat start xong, dùng các phép kiểm theo thứ tự:

~~~mermaid
flowchart LR
    A["JVM process alive"] --> B["Connector LISTEN đúng IP/port"]
    B --> C["HTTP/TLS handshake đúng"]
    C --> D["Context /shop deployed"]
    D --> E["Health/readiness endpoint OK"]
    E --> F["Auth/DB/JSP/smoke tests"]
    F --> G["LB route + monitoring SLO"]
~~~

### Bộ kiểm tra minh họa

~~~bash
# Chạy ở node/test network được cấp phép.
sudo ss -lntp '( sport = :8080 )'
curl -i --connect-timeout 2 --max-time 5 \
  -H 'Host: app.example.test' \
  http://127.0.0.1:8080/shop/internal/ready

# Nếu ứng dụng phục vụ TLS trực tiếp và hostname hợp lệ.
curl -i --connect-timeout 2 --max-time 5 \
  https://app.example.test/shop/internal/ready
~~~

`/shop/internal/ready` là **endpoint ứng dụng giả định**, không phải endpoint có sẵn trong Tomcat chuẩn. Một response `401`/`403` có thể đúng với một protected route nhưng sai cho readiness cần kubelet/LB truy cập. Kiểm tra contract của endpoint thay vì chỉ `curl -f` mọi URL rồi diễn giải mọi 4xx là startup failure.

### Các dấu hiệu vẫn phải kiểm tra

| Kiểm tra | Nếu FAIL |
|---|---|
| Port LISTEN nhưng readiness 404 | Sai Context/Host/probe path hoặc WAR chưa deploy |
| Port LISTEN nhưng readiness 503 | App chưa ready/draining hoặc critical dependency down |
| Direct backend ready, LB 503 | LB check/path/Host/header/firewall/TLS/certificate issue |
| TLS connect thành công nhưng auth redirect loop | Proxy scheme/SNI/Host/secure cookie mismatch |
| /health OK, login fail | Security/Realm/DB/session mismatch, không phải “đã phục hồi hoàn toàn” |
| JSP first-hit 500 | Jasper work/temp/permissions/classpath issue |
| 200 nhưng p99 cực cao | Saturated Executor/DB/GC, cần performance triage |
| Log/JMX thiếu | Logging/monitoring pipeline chưa hoạt động, không thể coi production ready |

Không tắt security filters hoặc sửa HTTP 503 readiness thành 200 cố định để vượt qua kiểm tra. Readiness phải phản ánh contract thật mà LB/Orchestrator sử dụng.

## 31. Checklist xử lý Tomcat không khởi động

- [ ] Xác định rõ S0–S5: launcher, JVM, Catalina config, Connector, Context hay LB/proxy.
- [ ] Ghi timestamp, release/config hash và node/Pod trước khi restart nhiều lần.
- [ ] Đọc đúng stdout/stderr, JULI logs, systemd/Windows Service hoặc container/Pod events.
- [ ] Tìm exception đầu tiên và nested `Caused by`; không chỉ đọc wrapper cuối.
- [ ] Xác nhận Tomcat 11 cần Java 17+, Tomcat 10.1 cần Java 11+, Tomcat 9 cần Java 8+.
- [ ] Đọc JVM version **của service thực tế**, không tin `java -version` của admin shell.
- [ ] Kiểm tra `JAVA_HOME`/`JRE_HOME`/`PATH`, JVM flags và source-of-truth của chúng.
- [ ] Không dùng `IgnoreUnrecognizedVMOptions` để che JVM flag lỗi.
- [ ] Đánh giá heap/native memory/cgroup/OOMKilled, không chỉ tăng `-Xmx`.
- [ ] Xác nhận `CATALINA_HOME` binaries và `CATALINA_BASE` instance config đúng.
- [ ] `server.xml`/Context/config files tồn tại, well-formed và đúng version.
- [ ] Chạy `catalina.sh configtest` đúng BASE, hiểu nó không test bind/DB/WAR đầy đủ.
- [ ] Kiểm tra port/IP ownership qua `ss`/`lsof` trong đúng network namespace.
- [ ] Không kill một process nghe port trước khi xác minh owner/tác động.
- [ ] Kiểm tra cả HTTP, HTTPS, AJP Connectors có thực sự khởi động; không chỉ process active.
- [ ] Không chạy Tomcat bằng root hoặc mở privileged port chỉ để “sửa” bind.
- [ ] TLS keystore/certificate paths, formats, aliases, secrets và ACL được xác minh không lộ private key.
- [ ] Nếu cần AJP, `secretRequired`/worker secret và trusted network được cấu hình đúng.
- [ ] Phân biệt Tomcat global startup fail với một WAR/Context deploy fail.
- [ ] WAR tương thích Jakarta namespace/Servlet API, framework và Java class version.
- [ ] Dependencies `provided`/runtime và JDBC/JNDI resources được kiểm tra đúng classloader.
- [ ] JSP/Jasper `work`/`temp` có writable dirs và đủ disk/inodes.
- [ ] Dùng service user thực để kiểm tra owner/group/ACL/path traversal.
- [ ] Kiểm tra SELinux/AppArmor denials trước khi thay security policy.
- [ ] Không cấp `chmod -R 777` hoặc vô hiệu hóa SELinux/AppArmor toàn hệ thống.
- [ ] systemd `Type`/`ExecStart`/`WorkingDirectory`/`User` phù hợp launcher.
- [ ] Windows Procrun Java path và service account ACL không bị nhầm với user shell.
- [ ] Docker chạy Tomcat foreground, kiểm tra entrypoint/exit code/OOMKilled/image digest.
- [ ] Kubernetes image pull, Secret/ConfigMap mount, probes và securityContext được kiểm tra.
- [ ] Read-only root filesystem có đúng writable mounts, không bật privileged/root vô cớ.
- [ ] Không xóa tùy tiện `work/temp/logs` hoặc persistence files khi cần giữ evidence/session.
- [ ] Nếu failover/rollback, đánh giá HttpSession và database schema compatibility.
- [ ] Canary khởi động đủ Connectors, Context, readiness, authentication, JSP và JNDI.
- [ ] Kiểm tra LB HTTP/HTTPS/Host/SNI và p95/p99 sau khi node vào lại pool.
- [ ] Fix có versioned change, rollback path, diagnostics và người chịu trách nhiệm.
- [ ] Bổ sung preflight/startup tests để ngăn tái diễn trên release sau.

## Kết luận

“Tomcat không khởi động” là **một triệu chứng, không phải một chẩn đoán**. Một launcher không tìm được Java, JVM nhận flag lỗi, Catalina parse sai XML, Connector không bind port, TLS keystore bị chặn quyền, AJP thiếu secret, WAR dùng namespace `javax.servlet` trên Tomcat 11 hay Kubernetes restart do liveness sai có thể đều xuất hiện dưới dạng service failed. Muốn sửa nhanh và an toàn, trước tiên xác định tiến trình đã đi tới giai đoạn nào; tìm **lỗi đầu tiên và nguyên nhân gốc**, ghi nhận đúng Java/config/identity đang được sử dụng, rồi sửa tối thiểu trong môi trường có thể tái lập.

Đối với production, tiêu chuẩn phục hồi phải cao hơn “process còn chạy”: các Connectors cần phục vụ phải LISTEN, Contexts phải deploy thành công, TLS/Host/proxy và authentication/JNDI/JSP hoạt động, readiness phản ánh tình trạng thực, session/failover không vượt RPO/SLO và logs/metrics vẫn cho phép giám sát. Không đổi lấy một startup thành công bằng quyền root, filesystem 777 hay tắt kiểm soát bảo mật. **Một quy trình triage dựa trên chứng cứ, canary, rollback và test tự động** sẽ giảm đáng kể thời gian khắc phục lần sau.

## Tài liệu tham khảo

- [Apache Tomcat 11 — Introduction and CATALINA_HOME/CATALINA_BASE](https://tomcat.apache.org/tomcat-11.0-doc/introduction.html)
- [Apache Tomcat 11 — Tomcat Setup and Windows Service/Unix daemon](https://tomcat.apache.org/tomcat-11.0-doc/setup.html)
- [Apache Tomcat 11 — Application Developer's Guide: Installation / Java 17+](https://tomcat.apache.org/tomcat-11.0-doc/appdev/installation.html)
- [Apache Tomcat 11 — Configuration Reference: Server](https://tomcat.apache.org/tomcat-11.0-doc/config/server.html)
- [Apache Tomcat 11 — Configuration Reference: HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Configuration Reference: AJP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/ajp.html)
- [Apache Tomcat 11 — Configuration Reference: SSL/TLS](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html)
- [Apache Tomcat 11 — Configuration Reference: Context](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Configuration Reference: JNDI Resources](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 11 — Security Considerations, OS and filesystem permissions](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 — Logging in Tomcat/JULI](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Migration Guide](https://tomcat.apache.org/migration-11.0.html)
- [Java SE 17 — java Launcher, JVM Options and Exit Diagnostics](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)
- [Docker Docs — View Container Logs](https://docs.docker.com/engine/logging/)
- [systemd — systemd.service reference](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)
