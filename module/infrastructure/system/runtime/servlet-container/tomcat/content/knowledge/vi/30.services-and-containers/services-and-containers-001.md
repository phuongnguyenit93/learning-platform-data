# Chạy Tomcat bằng script, dịch vụ hệ điều hành và container

**Apache Tomcat** có thể được vận hành như một tiến trình Java khởi chạy thủ công, một **dịch vụ hệ điều hành** tự động khởi động cùng máy, hoặc một **container** do Docker/Kubernetes quản lý. Dù cùng sử dụng Catalina, Coyote Connector, Servlet và WAR, ba cách chạy có khác biệt quan trọng về **ai sở hữu tiến trình**, **cách nhận lệnh dừng**, **chỗ lưu cấu hình và log**, **quyền hệ thống** và **điều kiện sẵn sàng phục vụ**.

Người mới học thường chạy `startup.sh` thành công trên laptop rồi chuyển y nguyên lệnh đó vào `systemd ExecStart` hoặc Docker `CMD`. Hậu quả có thể là service báo đã thoát dù Tomcat còn sống, container dừng ngay sau khi start, không chuyển được SIGTERM, hoặc process nhận lệnh stop nhưng không có cơ chế shutdown phù hợp. Bài học này giải thích cách lựa chọn mô hình chạy, đưa ra cấu hình thực hành cho Linux, Windows, Docker và Kubernetes, đồng thời thiết lập quy trình kiểm tra, bảo mật và xử lý sự cố.

Phạm vi là **Tomcat standalone được chạy theo các hình thức vận hành khác nhau**, không phải cách nhúng `org.apache.catalina.startup.Tomcat` vào một ứng dụng Java tự quản lý lifecycle. Ví dụ dùng Tomcat 11 và Java 21 để minh họa; Tomcat 11 yêu cầu Java 17 trở lên. Các đường dẫn, tên dịch vụ và image tag là ví dụ cần thay bằng giá trị thực tế của môi trường.

## 1. Chọn mô hình triển khai trước khi cấu hình

### 1.1. Ba mô hình phổ biến

| Mô hình | Ai theo dõi tiến trình? | Lệnh khởi động điển hình | Điểm mạnh | Lưu ý |
|---|---|---|---|---|
| Script thủ công | Người vận hành/shell hoặc script tự viết | `catalina.sh run` / `startup.sh` | Dễ học, kiểm tra cấu hình, debug | Không tự bảo đảm restart, boot startup hay lifecycle |
| Dịch vụ OS | systemd (Linux), Windows Service Control Manager + Procrun | systemd `ExecStart` hoặc `service.bat install` | Autostart, restart policy, journal/events, quản lý quyền | Phải cấu hình foreground, account và stop semantics đúng |
| Container | Docker/Compose, Kubernetes/kubelet | Image `CMD ["catalina.sh","run"]` | Immutable deployment, isolation, orchestration | Cần hiểu PID 1, cgroup, probes, volumes, signals và rollout |

Không có mô hình nào tự động “nhanh hơn” cho mọi workload. Quyết định phụ thuộc môi trường tổ chức, mức độ tự động hóa, số lượng instance, phân tách cấu hình, security policy, nhu cầu scale và công cụ vận hành hiện có.

### 1.2. Một JVM, nhiều tầng lifecycle

~~~mermaid
flowchart TD
    U[Operator / CI-CD / Scheduler] --> O{Run mode}
    O -->|Script| S[Shell script / Windows batch]
    O -->|Service| M[systemd or Windows SCM + Procrun]
    O -->|Container| K[Docker runtime / Kubernetes]
    S --> J[Tomcat JVM: Catalina + Connector + Webapps]
    M --> J
    K --> J
    J --> H[HTTP requests / Servlet lifecycle]
    J --> L[Access logs, JULI, JMX, JVM metrics]
    O --> T[Stop request / SIGTERM / Service stop]
    T --> J
~~~

Mục tiêu vận hành là giữ **một người sở hữu tiến trình (process supervisor)**, tránh để hai công cụ cùng quản lý start/stop theo cách mâu thuẫn.

### 1.3. Những điều phải thống nhất

Trước khi triển khai, trả lời các câu hỏi:

1. Tomcat và JDK phiên bản nào? WAR có dùng Jakarta API đúng thế hệ không?
2. Cấu hình đặt ở đâu? Ai sở hữu `CATALINA_BASE`?
3. Port HTTP bind ở địa chỉ nào? Có reverse proxy/TLS termination không?
4. Lệnh start giữ process ở foreground hay tự fork sang background?
5. Dừng bằng shutdown command, service control hay Unix signal?
6. Ai giữ logs và xoay chúng? Có log tập trung không?
7. User/group nào chạy Tomcat? Có cần privileged port không?
8. Có health/readiness checks và shutdown deadline không?
9. Khi process chết bất thường, ai restart và áp dụng backoff?
10. Cách thay WAR/config và rollback có gây gián đoạn không?

**Chạy được một URL** chưa đủ chứng minh cấu hình vận hành production đúng.

## 2. Các thư mục và biến môi trường cốt lõi

### 2.1. CATALINA_HOME và CATALINA_BASE

`CATALINA_HOME` là thư mục cài đặt **Tomcat binary distribution**: startup scripts, thư viện runtime và các file phân phối.

`CATALINA_BASE` là thư mục cấu hình và dữ liệu của **một Tomcat instance**. Nếu không đặt riêng, nó thường mặc định trùng `CATALINA_HOME`. Tách hai thư mục giúp giữ binary gần như immutable và cho phép nhiều instance dùng chung một bản distribution với config/log/app riêng.

~~~text
/opt/tomcat/apache-tomcat-11/    <- CATALINA_HOME
    bin/
    lib/
    conf/                        <- template/config mặc định

/srv/tomcat/orders/              <- CATALINA_BASE
    bin/setenv.sh                 <- override theo instance (nếu dùng)
    conf/server.xml
    conf/web.xml
    conf/logging.properties
    logs/
    webapps/
    work/
    temp/
~~~

Thư mục ở trên là layout minh họa, không phải đường dẫn bắt buộc. Tomcat cần các config files cần thiết trong `CATALINA_BASE/conf`; **không giả định mọi config thiếu sẽ fallback sang HOME/conf**. Ví dụ tối thiểu phải có `server.xml` và `web.xml` phù hợp.

### 2.2. Vai trò các directory trong BASE

| Thư mục | Vai trò | Lưu ý |
|---|---|---|
| `conf` | `server.xml`, `web.xml`, `context.xml`, JULI config | Quản lý bằng version control/deployment, bảo vệ khỏi ghi tùy ý |
| `webapps` | WAR và exploded webapps nếu deployment mode này được bật | Không copy ngẫu nhiên WAR production trong lúc có traffic |
| `logs` | JULI và access logs; có thể có stdout/stderr nếu redirected | Retention, rotation, free disk, quyền truy cập |
| `work` | JSP compilation và cache/work theo Context | Có thể cần writable; không coi là dữ liệu bền vững |
| `temp` | Temporary files của JVM/Tomcat | Có thể chứa dữ liệu nhạy cảm, cần cleanup/quota |
| `bin` | `setenv.sh/bat` và một số overrides của instance | Script chỉ dùng khi chạy theo Tomcat scripts |

### 2.3. JAVA_HOME/JRE_HOME

Các biến này được **startup scripts** dùng để tìm Java runtime. Với JDK hiện đại có thể đặt:

~~~bash
export JAVA_HOME=/opt/jdk-21
export CATALINA_HOME=/opt/tomcat/apache-tomcat-11
export CATALINA_BASE=/srv/tomcat/orders
~~~

Tomcat 11 yêu cầu JDK/JRE tương thích Java 17 trở lên. Khi có cả `JRE_HOME` và `JAVA_HOME`, Tomcat scripts có quy tắc chọn `JRE_HOME`; vì vậy không để biến cũ trỏ sang Java không tương thích.

Nếu chạy bằng Windows Service/Procrun, JVM thường do **cấu hình service wrapper** chọn, không phải `setenv.bat`.

### 2.4. JAVA_OPTS và CATALINA_OPTS

| Biến | Khi nào dùng? | Gợi ý |
|---|---|---|
| `CATALINA_OPTS` | Khi chạy JVM Tomcat với `start/run/debug` qua scripts | Heap, GC logging, Tomcat-specific JVM options |
| `JAVA_OPTS` | Những option dùng chung cho các lệnh Java của scripts, kể cả stop/version | Chỉ đặt flags thực sự cần cho mọi lệnh |
| `CATALINA_PID` | PID file cho `catalina.sh start` trên Unix | Hỗ trợ phát hiện duplicate startup và stop fallback; không phải readiness |
| `CATALINA_TMPDIR` | Thư mục tạm của JVM khi chạy Tomcat | Bảo vệ quyền và disk usage |
| `JPDA_*` | Remote debugging khi dùng chế độ JPDA | Không expose debug port ra Internet |

Theo `RUNNING.txt` của Tomcat, **đừng đặt heap options trong `JAVA_OPTS`** vì lệnh stop riêng không cần khởi tạo JVM với heap lớn; dùng `CATALINA_OPTS`. Tên/semantics các biến có thể thay đổi theo launch mechanism; phải đọc effective process flags.

### 2.5. setenv.sh và setenv.bat

Một file `$CATALINA_BASE/bin/setenv.sh`:

~~~sh
#!/bin/sh
export JAVA_HOME=/opt/jdk-21
export CATALINA_OPTS="-Xms512m -Xmx1536m -Dfile.encoding=UTF-8"
~~~

Trên Windows khi chạy bằng batch:

~~~bat
@echo off
set "JAVA_HOME=C:\Java\jdk-21"
set "CATALINA_OPTS=-Xms512m -Xmx1536m"
~~~

Tomcat scripts ưu tiên `setenv` ở `CATALINA_BASE/bin` rồi `CATALINA_HOME/bin`. Hai biến `CATALINA_HOME` và `CATALINA_BASE` **không được xác định trong setenv để chọn chính file setenv**, vì scripts cần biết BASE/HOME trước khi đọc nó.

Nếu service manager, custom launcher hoặc OCI image không gọi Tomcat startup scripts, không giả định `setenv.sh`/`setenv.bat` sẽ có tác dụng. Xác minh `jcmd <PID> VM.command_line` và `VM.flags` trong môi trường được phép.

## 3. Chạy thủ công với Linux/macOS scripts

### 3.1. Kiểm tra phiên bản và cấu hình

Trong bản binary distribution hợp lệ:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" version
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

`version` hiển thị thông tin phiên bản. `configtest` giúp phát hiện một số lỗi cấu hình Tomcat **trước khi chạy thực tế**, nhưng **không phải** phép kiểm tra rằng Connector mở được port hay mọi WAR, database và dependency đều sẵn sàng.

Muốn kiểm tra version Java:

~~~bash
"$JAVA_HOME/bin/java" -version
~~~

Đừng chạy cấu hình với Java mặc định trong `PATH` nếu nó khác Java mà service thực dùng.

### 3.2. catalina.sh run

~~~bash
"$CATALINA_HOME/bin/catalina.sh" run
~~~

`run` giữ Tomcat **ở foreground**. Ở Unix, script hiện hành dùng `exec` để thay shell bằng JVM tương ứng trong nhánh `run`. Vì vậy signal và mã thoát gắn với tiến trình Java dễ được supervisor theo dõi hơn.

Phù hợp:

- Phát triển và xem log trực tiếp trên console.
- systemd với `Type=simple` hoặc `Type=exec` theo môi trường.
- Docker/OCI container chính với process Java foreground.
- Debug khi startup/port binding lỗi.

Không cần giữ một shell wrapper không chuyển signals nếu không có lý do.

### 3.3. catalina.sh start và startup.sh

~~~bash
"$CATALINA_HOME/bin/startup.sh"
# hoặc
"$CATALINA_HOME/bin/catalina.sh" start
~~~

`start` chạy Tomcat ở **background/forked mode** theo cơ chế của script. Script gọi có thể trả về **trước khi Tomcat sẵn sàng phục vụ HTTP**. Vì vậy exit code 0 của `startup.sh` không chứng minh Context/WAR đã start thành công.

Không dùng trực tiếp `startup.sh` trong Docker `CMD` rồi để container runtime giám sát shell ngắn ngủi: khi process chính kết thúc, container có thể dừng dù JVM được fork sang background.

### 3.4. catalina.sh stop và shutdown.sh

~~~bash
"$CATALINA_HOME/bin/shutdown.sh"
# hoặc
"$CATALINA_HOME/bin/catalina.sh" stop
~~~

Stop script thường tương tác với cơ chế Catalina stop và các tùy chọn process/PID theo cấu hình hiện tại. Nếu shutdown TCP port đã bị tắt (`Server port=-1`), lệnh stop qua shutdown socket có thể không thành công; phiên bản Unix script hiện đại có **fallback gửi signal** nếu có `CATALINA_PID` hợp lệ.

Vì vậy đừng khẳng định `shutdown.sh` luôn hoạt động khi không có shutdown listener hoặc PID. Trong mô hình systemd/container foreground, **supervisor SIGTERM** và JVM shutdown hook là phương thức stop phổ biến hơn.

### 3.5. CATALINA_PID

Ví dụ:

~~~sh
export CATALINA_PID=/run/tomcat/orders.pid
"$CATALINA_HOME/bin/catalina.sh" start
~~~

Chỉ dùng khi directory PID file tồn tại và **service account có quyền ghi**. PID file hỗ trợ theo dõi process và stop fallback khi dùng forked `start`; nó **không thay thế** quản lý process thực hoặc kiểm tra readiness.

PID file cũ có thể còn sau crash; không xóa bừa khi chưa xác minh PID có thuộc Tomcat instance đang chạy không. Khi supervisor đã quản lý main PID trực tiếp qua `run`, thường không cần thêm PID file.

### 3.6. So sánh các lệnh

| Lệnh | Có tự fork? | Thường dùng ở đâu? | Điều cần đo sau lệnh |
|---|---|---|---|
| `catalina.sh version` | Không chạy server | Preflight | Tomcat/JDK version |
| `catalina.sh configtest` | Không chạy server lâu dài | CI/preflight | Cú pháp/config warnings |
| `catalina.sh run` | Không, foreground | systemd/container/console | Process, logs, HTTP readiness |
| `startup.sh` / `catalina.sh start` | Có, background | Shell thủ công/truyền thống | PID, port bind, Servlet readiness |
| `shutdown.sh` / `catalina.sh stop` | Gửi yêu cầu dừng | Forked mode/truyền thống | Process thật sự exit, no sockets left |

### 3.7. Khi phải chạy nhiều instances

~~~text
CATALINA_HOME=/opt/tomcat/apache-tomcat-11

Instance A: CATALINA_BASE=/srv/tomcat/orders
  HTTP 8081, shutdown disabled, logs/orders

Instance B: CATALINA_BASE=/srv/tomcat/catalog
  HTTP 8082, shutdown disabled, logs/catalog
~~~

Mỗi instance cần port/instance configuration riêng và không được cùng ghi một `work`, `temp`, `logs` hoặc `PID file`. Không chia sẻ mutable webapps một cách tùy tiện giữa hai Tomcat processes.

## 4. Xác minh start đúng thay vì tin exit code

### 4.1. Các lớp xác minh

Sau khi khởi động:

1. Process JVM thực sự còn sống?
2. Tomcat version/JDK flags đúng mong muốn?
3. Connector đã bind địa chỉ/port đúng?
4. Context/WAR đã deploy thành công?
5. HTTP endpoint thực sự phản hồi?
6. Dependency chính như DB/cache/broker có sẵn sàng?
7. Có lỗi ở logs hoặc thread/resource saturation không?

Lệnh sau hữu ích trong lab với port đã được cấu hình:

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:8080/shop/health
~~~

`/shop/health` chỉ hoạt động **nếu WAR và endpoint đó tồn tại**. Không mặc định `GET /` phải trả 200; đặc biệt trong Docker Official Tomcat Image, các example webapps có thể không được triển khai mặc định.

### 4.2. Phân biệt liveness và readiness

- **Liveness**: process/Servlet container còn phản hồi hay đã bị kẹt lâu?
- **Readiness**: instance có thể nhận request nghiệp vụ mới một cách an toàn chưa?
- **Startup**: các bước khởi tạo ban đầu đã hoàn tất chưa?

Một HTTP port mở không chứng minh JDBC pool đã kết nối thành công. Trong service manager `Type=simple`, trạng thái `active` có thể xuất hiện trước khi WAR sẵn sàng. Production cần **application-level readiness** và một thủ tục phát hiện lỗi deploy.

### 4.3. Theo dõi process và HTTP port

~~~bash
ps -eo pid,user,cmd | grep '[o]rg.apache.catalina.startup.Bootstrap'
ss -ltnp
~~~

Đây là lệnh quan sát Linux, tùy quyền có thể không thấy đủ PID/socket owner. Dùng `jcmd <PID> VM.command_line` hoặc `VM.flags` nếu có JDK tools và attach được phép, nhưng thông tin JVM arguments có thể chứa bí mật, cần bảo vệ output.

### 4.4. Configtest khác smoke test

`configtest` có thể phát hiện lỗi XML/config nhất định mà không mở socket thật hoặc kết nối dependency như production. Một kiểm tra đủ nên gồm **cú pháp + startup thực + HTTP smoke/readiness + log/errors**. Không dùng configtest làm điều kiện duy nhất để rollout.

## 5. Dừng Tomcat an toàn và không mở cổng shutdown không cần thiết

### 5.1. Server shutdown port khác HTTP Connector port

Trong `server.xml`:

~~~xml
<Server port="-1">
    <Service name="Catalina">
        <Connector port="8080" protocol="HTTP/1.1" />
        <!-- Engine / Host / Context ... -->
    </Service>
</Server>
~~~

Đây là **trích đoạn sơ đồ**, không phải `server.xml` hoàn chỉnh có thể copy nguyên. `Server port=-1` tắt **shutdown TCP listener**, còn `Connector port=8080` vẫn phục vụ HTTP.

Không nhầm hai port và không public shutdown listener ra Internet. Nếu dùng shutdown TCP port truyền thống, nó không phải một API quản trị có authentication/TLS đủ mạnh; ranh giới trust phải được đánh giá nghiêm ngặt.

### 5.2. Dừng bằng signal trong service/container

Khi Tomcat chạy foreground qua `catalina.sh run`, một process supervisor có thể gửi SIGTERM đến JVM (Unix). Cơ chế Catalina/JVM shutdown hook thực hiện teardown phù hợp nếu JVM có cơ hội orderly shutdown.

Không trông chờ shutdown hook khi SIGKILL, kernel OOM kill hoặc hardware failure. Do đó các công việc quan trọng cần transaction, idempotency và recovery/replay, không dựa vào shutdown hook để ghi kết quả nghiệp vụ cuối cùng.

### 5.3. Graceful shutdown là quá trình nhiều bước

~~~mermaid
flowchart TD
    A[Stop request: SIGTERM/SCM/rollout] --> B[Mark NOT READY]
    B --> C[Stop new ingress and job creation]
    C --> D[Drain active HTTP/business work to deadline]
    D --> E{Finished in time?}
    E -->|Yes| F[Stop Tomcat and dependent resources]
    E -->|No| G[Cancel/timeout remaining requests safely]
    G --> F
    F --> H[Close JVM/process]
~~~

Tomcat stop không tự giải quyết mọi Servlet async task, WebSocket message, external transaction và app-created executor. Cần thiết kế cleanup của ứng dụng ở `ServletContextListener` hoặc framework lifecycle và giữ dependency cần thiết sống đến khi work drain.

### 5.4. Điều gì phải ghi khi stop?

- Lý do stop: deploy, admin action, SIGTERM, failed health, resource pressure.
- Thời điểm chuyển readiness false.
- Số in-flight requests/WebSocket sessions.
- Thời gian drain và số requests bị timeout/hủy.
- Kết quả stop/cleanup của Context, DB pool, broker, threads.
- Tiến trình exit status/restart events.

Không dùng `kill -9` như cách dừng thường nhật; đó là biện pháp cuối cùng khi hết deadline và đã hiểu hậu quả.

## 6. Dịch vụ Linux: systemd và lý do chọn foreground

### 6.1. Đặt systemd quản lý JVM thật

Trong systemd, `Type=simple` kỳ vọng process chạy từ `ExecStart` **tiếp tục tồn tại** cho đến khi service dừng. Vì vậy nên dùng:

~~~text
ExecStart=/opt/tomcat/current/bin/catalina.sh run
~~~

Không dùng `ExecStart=.../startup.sh` với `Type=simple` vì script fork JVM rồi thoát nhanh. systemd có thể tưởng main service process đã kết thúc, xử lý service state/restart/signal sai.

Có thể dùng `Type=forking` khi chủ đích cần legacy daemon model và PID file, nhưng nó phức tạp hơn, dễ sai PID và khó đo trạng thái; ưu tiên foreground nếu kiến trúc cho phép.

### 6.2. systemd unit ví dụ

File ví dụ `/etc/systemd/system/tomcat-orders.service`:

~~~ini
[Unit]
Description=Apache Tomcat 11 - orders service
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
WorkingDirectory=/srv/tomcat/orders
Environment=JAVA_HOME=/opt/jdk-21
Environment=CATALINA_HOME=/opt/tomcat/current
Environment=CATALINA_BASE=/srv/tomcat/orders
ExecStart=/opt/tomcat/current/bin/catalina.sh run

Restart=on-failure
RestartSec=5s
TimeoutStopSec=45s
KillSignal=SIGTERM

# Hardening bổ sung cần test với các writable dirs.
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
~~~

Đây là **đơn vị mẫu**. Các đường dẫn/binary Java/permissions cần thay theo installation thực tế. Nếu Tomcat ghi temp vào `CATALINA_BASE/temp`, `PrivateTmp=true` thay đổi `/tmp` của service nhưng không tự cấp quyền vào BASE. Với hardening `ProtectSystem=strict` hoặc `ReadWritePaths` phải cấu hình đủ `logs/temp/work`, nếu không startup có thể lỗi.

### 6.3. Không nhất thiết đặt ExecStop

Với `Type=simple` và `catalina.sh run`, systemd có thể gửi SIGTERM đến main JVM khi stop; JVM/Catalina shutdown handling thực hiện teardown. **Không bắt buộc thêm `ExecStop=.../shutdown.sh`**, nhất là khi shutdown port bị vô hiệu và PID file không được quản lý.

Nếu doanh nghiệp buộc dùng `ExecStop`, cần kiểm tra cách script phát shutdown signal, process lifecycle và deadline; một ExecStop trả về trước khi JVM hoàn tất có thể tạo race với systemd termination. Không copy `ExecStop` từ các bài hướng dẫn cũ mà không test.

### 6.4. Cài unit và điều khiển

Các lệnh dành cho môi trường đã được cấp quyền quản trị:

~~~bash
sudo systemctl daemon-reload
sudo systemctl enable --now tomcat-orders.service
systemctl status tomcat-orders.service
journalctl -u tomcat-orders.service -n 100 --no-pager

sudo systemctl restart tomcat-orders.service
sudo systemctl stop tomcat-orders.service
~~~

Những lệnh này **thao tác service thực**; trong bài học chỉ là ví dụ, không chạy trên production khi chưa có kế hoạch change/rollback và người được phép thực hiện.

### 6.5. systemctl active không có nghĩa WAR ready

`Type=simple` xem process start là thành công sớm; không đợi tất cả Servlet/Context/backend khởi tạo xong. `systemctl is-active` có ích nhưng không thay application readiness.

Dùng thêm một HTTP check ở endpoint thực và theo dõi startup logs, cùng exit/restart loop:

~~~bash
systemctl show tomcat-orders.service \
  -p MainPID -p ExecMainStatus -p SubState
~~~

### 6.6. Restart policy và giới hạn vòng lặp

`Restart=on-failure` có ích khi JVM crash hoặc exit lỗi, nhưng không nên biến lỗi cấu hình cố định thành vòng restart dày gây quá tải. Thiết lập `RestartSec`, start-rate limits và alert cho repeated failures.

Một service bị stop chủ động bằng `systemctl stop` thông thường không bị `Restart=on-failure` kéo lên như trường hợp crash; kiểm tra policy trên phiên bản systemd đang chạy.

### 6.7. TimeoutStopSec, signal và cleanup

`TimeoutStopSec` là thời hạn systemd cho service stop theo cấu hình; nếu hết, service manager có thể áp dụng SIGKILL theo policy. Shutdown của Tomcat/app phải đo và hoàn thành trước mốc này, có margin cho GC, DB I/O, rolling connections.

Chọn thứ tự tắt có dependency awareness: không đóng DB pool trong một shutdown hook chạy song song trước khi Tomcat Servlet requests hoàn tất.

## 7. Dịch vụ Windows: Service Control Manager và Procrun

### 7.1. Batch script và Windows Service khác nhau

Trên Windows, Tomcat có:

- `startup.bat` / `catalina.bat start`: chạy bằng batch/console.
- `shutdown.bat` / `catalina.bat stop`: yêu cầu stop theo cơ chế script.
- `service.bat`: hỗ trợ cài/gỡ Windows Service.
- `tomcat11.exe`: service executable dựa trên Apache Commons Daemon/Procrun.
- `tomcat11w.exe`: GUI cấu hình/giám sát service.

**Windows Service không thực thi `setenv.bat` theo cách batch scripts chạy Tomcat.** Nhiều biến/tùy chọn Java được quản lý trong Service/Procrun settings hoặc Windows Registry của service. Vì vậy một `CATALINA_OPTS` mới trong setenv.bat có thể không ảnh hưởng Windows Service đang chạy.

### 7.2. Cài và điều khiển dịch vụ

Trong Command Prompt **Run as administrator**, tại thư mục `bin` của bản Windows distribution phù hợp:

~~~bat
service.bat install
rem Tên mặc định ví dụ Tomcat11

sc query Tomcat11
net start Tomcat11
net stop Tomcat11
~~~

Lệnh cài có thể đặt service name tùy chọn:

~~~bat
service.bat install OrdersTomcat
sc query OrdersTomcat
~~~

Các quyền, tên binary và đường dẫn cài thực tế có thể khác theo Tomcat distribution/installer. Không cài/gỡ Windows service của người khác chỉ để làm bài thực hành.

### 7.3. Cấu hình bằng Procrun GUI

Dùng `tomcat11w.exe` (hoặc executable được rename theo service name) để chỉnh:

- JVM/JDK path và Java options.
- Initial/maximum heap (Procrun `JvmMs`/`JvmMx` tính theo MiB khi cấu hình ở chế độ phù hợp).
- Service account và quyền truy cập files.
- Startup mode (manual/automatic).
- Logging/output locations và startup behavior.

Ví dụ CLI cho service executable:

~~~bat
tomcat11w.exe //ES//Tomcat11
tomcat11.exe //PS//Tomcat11
~~~

`//ES` mở GUI edit service configuration; `//PS` in lệnh cấu hình tái tạo service ở dạng được hỗ trợ, giúp kiểm tra trạng thái. Không đăng public output nếu chứa paths/credentials hay service secrets.

### 7.4. Stop/restart và quyền

Windows Service Control Manager gửi service control operations tới wrapper. Procrun thực hiện stop theo chế độ JVM/Java service đã cấu hình. Nó **không đồng nghĩa** Unix SIGTERM hay lệnh `catalina.bat stop`.

Chọn service account **ít đặc quyền**, cấp quyền đọc binary/conf, quyền ghi cho `logs/work/temp` và nơi app upload nếu cần. Với network resources/UNC paths, kiểm tra account credentials và permissions, đừng mặc định LocalSystem có đúng access như user interactive.

### 7.5. Khi chạy được bằng bat nhưng service không chạy

Kiểm tra:

1. Service executable dùng JVM/JDK nào?
2. Service startup account có quyền đọc keystore, config và WAR?
3. `CATALINA_BASE`/working directory khác terminal hay không?
4. Java options chỉnh trong setenv.bat có thực sự được wrapper đọc không?
5. Procrun stdout/stderr logs và Windows Event Viewer báo gì?
6. 8080/8443 đang bị process khác chiếm không?
7. Service phụ thuộc network share/DB có sẵn lúc Windows boot chưa?

Không quy kết toàn bộ lỗi cho Tomcat khi khác biệt là service account hoặc runtime environment.
## 8. Docker: đóng gói Tomcat và WAR thành image

### 8.1. Image khác container

**Image** là artifact có version, chứa filesystem layers, Tomcat/JDK và ứng dụng. **Container** là instance được tạo từ image với runtime settings: network, volumes, environment variables, CPU/memory limits và process.

Một Tomcat image nên có nội dung xác định để triển khai đồng nhất:

~~~text
Image:
  JDK/JRE + Tomcat + WAR + selected configuration
  startup command: catalina.sh run

Container runtime:
  port mapping, env/secrets, cgroup limits,
  writable dirs, volumes, health, signals
~~~

Không nên sửa file WAR trực tiếp bên trong container đang chạy rồi coi đó là một deploy có thể tái lập. Khi cần thay ứng dụng, build image mới, ghi version/digest và tạo container mới.

### 8.2. Docker Official Tomcat Image

Docker Official Image `tomcat` được duy trì theo hệ thống Docker Official Images. Nó sử dụng command mặc định dạng:

~~~dockerfile
CMD ["catalina.sh", "run"]
~~~

Và thường đặt:

~~~text
CATALINA_HOME=/usr/local/tomcat
CATALINA_BASE=/usr/local/tomcat
HTTP Connector port=8080 (theo default config)
~~~

Tài liệu official image lưu ý các **upstream example webapps không được bật sẵn**; thư mục `webapps.dist` có thể giữ các ứng dụng mẫu, còn `webapps` đang dùng có thể rỗng.

Do đó `GET /` trả 404 trên image vừa tải **không đồng nghĩa Tomcat chưa start**. Đừng copy `webapps.dist` vào production chỉ để “sửa lỗi 404” vì có thể vô tình triển khai Manager, examples hoặc default webapps không cần thiết.

### 8.3. Dockerfile triển khai WAR

Một Dockerfile minh họa:

~~~dockerfile
FROM tomcat:11.0-jdk21-temurin

# WAR phải được build và kiểm thử trước ở CI.
COPY target/shop.war /usr/local/tomcat/webapps/shop.war

EXPOSE 8080

CMD ["catalina.sh", "run"]
~~~

Với `shop.war`, context path mặc định thường là `/shop`. Nếu muốn ứng dụng ở root context, đặt tên `ROOT.war` trong `webapps`; không thêm `/shop` vào URL khi dùng ROOT.

Ví dụ image tag `11.0-jdk21-temurin` có thể trỏ tới bản patch mới trong cùng dòng. Với production, **pin image bằng digest hoặc tag immutable theo policy** và chủ động cập nhật bản vá bảo mật, tránh phụ thuộc `latest` tự thay đổi.

### 8.4. Không bắt buộc khai báo CMD trùng base image

Vì official image đã có command chạy Tomcat foreground, dòng `CMD` trùng trong Dockerfile chủ yếu để người học dễ nhìn. Đừng đổi thành:

~~~dockerfile
CMD ["startup.sh"]
~~~

`startup.sh` chạy nền rồi script thoát; khi container PID 1 kết thúc, runtime có thể coi container đã dừng.

### 8.5. Port EXPOSE và port publish

`EXPOSE 8080` chỉ là metadata về cổng ứng dụng trong image; nó **không tự xuất bản cổng trên host**.

Chạy một image đã build trong lab:

~~~bash
docker run --rm --name tomcat-shop \
  --publish 127.0.0.1:8080:8080 \
  registry.example.test/demo/tomcat-shop:1.0.0
~~~

Image address chỉ là placeholder. Port mapping `127.0.0.1:8080:8080` giới hạn truy cập trên loopback của Docker host trong cấu hình thông thường. Nếu muốn truy cập từ ingress/proxy, cần kiến trúc network cụ thể thay vì tự public 8080 ra mọi interface.

### 8.6. Container network bind address

Bên trong container, Connector cần bind địa chỉ **phù hợp container network interface**. Nếu cấu hình Connector chỉ listen `127.0.0.1:8080` **bên trong container**, Docker port publishing hoặc Kubernetes Service có thể không kết nối được tới Pod IP.

Cấu hình mặc định thường lắng nghe trên interface thích hợp, nhưng phải kiểm tra `server.xml` và `ss -ltn` khi gặp `Connection refused`. Dùng firewall/ingress policy để giới hạn truy cập, không giải quyết tất cả bằng cách bind loopback sai topology.

## 9. Process PID 1 và tín hiệu trong container

### 9.1. Vì sao PID 1 quan trọng?

Container runtime theo dõi tiến trình chính. Khi stop, nó gửi tín hiệu dừng tới container main process và đợi một thời hạn trước khi cưỡng bức kill.

Nếu PID 1 là một shell wrapper không chuyển SIGTERM, JVM Tomcat có thể không nhận được tín hiệu shutdown theo mong muốn.

~~~text
Nên dùng:
Container PID 1: java (catalina.sh run exec)
       |
       +--> Catalina / webapps

Dễ sai:
Container PID 1: /bin/sh wrapper
       |
       +--> java Tomcat (child)
       |
   SIGTERM -> shell does not forward reliably
~~~

### 9.2. Shell form và exec form

Ví dụ một wrapper đúng:

~~~sh
#!/bin/sh
set -e

# Kiểm tra config/chạy chuẩn bị ngắn nếu cần.
exec /usr/local/tomcat/bin/catalina.sh run
~~~

Dùng `exec` thay process shell bằng command tiếp theo. Trong bản Unix script của Tomcat, nhánh `run` cũng dùng `exec` vào Java process, giúp JVM nhận signal trực tiếp trong mô hình thông thường.

Ví dụ dễ sai:

~~~sh
#!/bin/sh
/usr/local/tomcat/bin/catalina.sh start
echo "started"
exit 0
~~~

Shell kết thúc trong khi JVM có thể chạy nền; container runtime có thể dừng container ngay khi process chính thoát.

### 9.3. Docker stop và grace period

~~~bash
docker stop --time 45 tomcat-shop
~~~

Ví dụ này yêu cầu Docker chờ tối đa 45 giây trước khi cưỡng bức kết thúc theo policy runtime. Tomcat/app phải có graceful shutdown path phù hợp.

**Đây không phải lệnh cần chạy trong bài viết của worker**; người học chỉ thực hiện trong lab được phép.

### 9.4. Không phụ thuộc tuyệt đối vào shutdown hook

Khi JVM nhận SIGTERM, shutdown hooks thông thường có cơ hội chạy, nhưng không được bảo đảm với SIGKILL, OOMKilled, một số crash hoặc timeout vượt grace period.

Với application tasks quan trọng, cần timeout, idempotent writes, durable queues và phục hồi sau crash. Không coi graceful shutdown là giải pháp duy nhất cho event delivery.

### 9.5. PID file trong container

Thường **không cần `CATALINA_PID`** khi Tomcat JVM chạy foreground và container runtime trực tiếp theo dõi main process. PID file chủ yếu hữu ích với legacy forked script model.

Nếu dùng thêm một init process như `tini` để reap child processes và forward signals, phải kiểm tra command chain và chính sách signal/exit code. Không tự cài supervisor trong container chỉ vì có script `startup.sh`.

## 10. Container filesystem, logs, environment và secrets

### 10.1. Image immutable và dữ liệu cần ghi

Tomcat có thể cần ghi:

- `logs`: JULI/access logs.
- `work`: JSP compiled classes và work files.
- `temp`: file tạm.
- `webapps`: WAR unpacking nếu bật auto-deploy/unpackWARs.
- Đường dẫn upload/cache do app tự định nghĩa.

Một container chạy với `readOnlyRootFilesystem: true` **không tự nhiên tương thích** nếu những thư mục trên vẫn cần ghi vào image filesystem. Cần cấu hình writable volumes/temp mounts và quyền tương ứng, hoặc thay deployment model để giảm write path.

### 10.2. Ví dụ mount tránh ghi trực tiếp vào image

Một cách nghĩ cho môi trường có persistent storage policy:

~~~text
Immutable:
  /usr/local/tomcat/bin
  /usr/local/tomcat/lib
  /usr/local/tomcat/conf      (được mount hoặc bake-in immutable)

Writable:
  /usr/local/tomcat/logs
  /usr/local/tomcat/work
  /usr/local/tomcat/temp
  application-specific uploads
~~~

Đừng mount một empty directory lên toàn bộ `/usr/local/tomcat` vì nó sẽ **che nội dung Tomcat binary**. Mount đè riêng `conf` cũng có thể làm thiếu `server.xml` hoặc `web.xml`; cần cung cấp bộ config đầy đủ, không chỉ một file tùy ý.

### 10.3. JULI, access log và stdout khác nhau

Có ít nhất ba lớp log:

| Log | Nguồn | Cách thường thu trong container |
|---|---|---|
| Stdout/stderr | Java process và ConsoleHandler | `docker logs` / `kubectl logs` |
| Tomcat JULI file | `conf/logging.properties` handlers | File collector hoặc chuyển sang stdout theo policy |
| AccessLogValve | HTTP request metadata, latency/status | File path trong BASE/logs hoặc exporter/collector |
| Application log | Logback/Log4j/SLF4J hoặc JUL | Theo framework config, tránh duplicate logs |

`docker logs` **không tự đọc mọi file** trong `CATALINA_BASE/logs`. Một process có thể đang hoạt động nhưng access log file nằm trong container và không được collector thu thập.

Production nên thống nhất schema, rotation, retention và một đường thu tập trung; tránh vừa ghi lớn ra disk vừa echo lại nhiều lần tạo duplicate log lines.

### 10.4. Environment variables không phải secret store

Có thể truyền JVM options bằng env:

~~~bash
docker run --rm \
  -e CATALINA_OPTS="-Xms512m -Xmx1024m" \
  --memory 2g \
  registry.example.test/demo/tomcat-shop:1.0.0
~~~

Đây là ví dụ thông số memory, không chứa bí mật. **Không nhét database passwords, JWT signing keys hoặc private keys** thẳng vào Dockerfile `ENV` hay image layers. Environment cũng có thể bị lộ qua process inspection, crash diagnostics hoặc container metadata.

Dùng secret management, mounts với permissions chặt và ứng dụng đọc từ file/secret provider theo chính sách tổ chức.

### 10.5. JVM heap và cgroup memory limit

Một container `--memory 2g` không có nghĩa nên đặt `-Xmx2g`. JVM còn dùng Metaspace, thread stacks, Code Cache, direct buffers, GC metadata, page cache/tmpfs.

Ví dụ `-Xmx1024m` trong limit 2 GiB chỉ là candidate để thử; phải đo memory current/peak, RSS, GC latency, 5xx và headroom trong steady/burst/soak load.

`-XX:MaxRAMPercentage` có thể dùng khi HotSpot hiểu giới hạn container, nhưng phải xác minh effective `MaxHeapSize` và native memory budget; không tin tỷ lệ phần trăm theo mặc định.

### 10.6. Non-root user và image hardening

Bản image khởi đầu có thể chạy với quyền cao hơn mong muốn tùy cách build. Trong production nên:

- Chọn image có nguồn tin cậy, được scan và vá định kỳ.
- Chạy service account/non-root khi có thể.
- Cấp quyền write tối thiểu cho `logs/temp/work` và app storage.
- Không cài debugger/package manager không cần thiết trong runtime image.
- Giảm Linux capabilities, bật seccomp/AppArmor/SELinux theo platform.
- Không mount Docker socket vào Tomcat application container.
- Không đặt private keystore trong image public.

Chuyển sang non-root cần kiểm tra ownership của WAR, unpack directories, logs/temp và bind port (dùng 8080 hoặc proxy trước 80/443 để tránh privileged binding).

## 11. Docker Compose và nhiều thành phần

### 11.1. Compose example

Một cấu hình tối giản cho lab (image giả định đã chứa WAR):

~~~yaml
services:
  tomcat:
    image: registry.example.test/demo/tomcat-shop:1.0.0
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      CATALINA_OPTS: "-Xms512m -Xmx1024m"
    restart: unless-stopped
    mem_limit: 2g
~~~

Compose schema/engine support của `mem_limit` cần đối chiếu môi trường chạy. Không coi YAML mẫu này là production deployment có đầy đủ security, secrets, healthcheck, logging hay database.

### 11.2. Một số lệnh quan sát

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 tomcat
docker compose stop
~~~

Khi người học chạy trên lab được phép, luôn kiểm tra HTTP readiness sau `up -d`. Trạng thái container `running` chỉ chứng minh main process còn sống, không chứng minh WAR/DB đã sẵn sàng.

### 11.3. Không dùng depends_on làm readiness bảo đảm

Compose `depends_on` kiểm soát thứ tự/điều kiện nhất định tùy cú pháp hỗ trợ, nhưng việc DB container bắt đầu chạy không có nghĩa DB đã nhận kết nối, schema/migrations đã xong. Dùng healthchecks với điều kiện phù hợp, retry/backoff có giới hạn và ứng dụng readiness đúng.

### 11.4. Khi nào giữ persistent volume?

Tomcat image chứa WAR/config nên có thể thay thế container mà không cần giữ filesystem cũ. Chỉ mount persistent storage cho dữ liệu thực sự cần tồn tại: application uploads, durable event store hoặc chính sách log bắt buộc.

**Không dùng directory `work` làm dữ liệu lâu dài.** Cache/JSP compilation có thể tái tạo khi deployment mới start.

## 12. Kubernetes: từ image đến Deployment/Service

### 12.1. Khái niệm các lớp

~~~mermaid
flowchart TD
    I[Immutable Tomcat + WAR Image] --> D[Deployment]
    D --> R[ReplicaSet]
    R --> P1[Pod Tomcat instance A]
    R --> P2[Pod Tomcat instance B]
    S[Service] --> P1
    S --> P2
    G[Ingress / Gateway / LB] --> S
    P1 --> V[ConfigMaps/Secrets/Volumes]
    P2 --> V
~~~

Mỗi Tomcat Pod có JVM, Connector và Context riêng. `Service` của Kubernetes phân phối truy cập tới các endpoints đủ điều kiện; nó không biến hai JVM thành một shared heap/session store. Với HTTP sessions cần sticky routing hoặc session store/replication có thiết kế rõ.

### 12.2. Deployment có probes và limits

Ví dụ ứng dụng `shop.war` cung cấp ba endpoint riêng:

- `/shop/health/startup`: báo hoàn tất khởi tạo ban đầu.
- `/shop/health/live`: báo runtime còn sống.
- `/shop/health/ready`: báo khả năng xử lý traffic nghiệp vụ.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-tomcat
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-tomcat
  template:
    metadata:
      labels:
        app: shop-tomcat
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: tomcat
          image: registry.example.test/demo/tomcat-shop:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: CATALINA_OPTS
              value: "-Xms512m -Xmx1024m"
          resources:
            requests:
              cpu: "250m"
              memory: "768Mi"
            limits:
              cpu: "1"
              memory: "2Gi"
          startupProbe:
            httpGet:
              path: /shop/health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /shop/health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /shop/health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
~~~

Đây là **mẫu hướng dẫn**: image và endpoints giả định, chưa cấu hình config/secrets, NetworkPolicy, securityContext, storage hay rollout strategy. Nếu endpoints thực không tồn tại, probes có thể fail, khiến Pod không Ready hoặc bị restart. Không dùng `/manager/html` để làm health check.

### 12.3. Service nội bộ

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: shop-tomcat
spec:
  selector:
    app: shop-tomcat
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Service này cho truy cập trong cluster qua port 80 và chuyển tới port 8080 của Pod. Nó không tự cấp TLS certificate hay public endpoint; Ingress/Gateway/TLS configuration là trách nhiệm của hạ tầng khác.

### 12.4. Khi nào Pods có thể nhận traffic?

- Container process chạy **không đồng nghĩa** readiness true.
- Startup probe (nếu có) trì hoãn hoạt động của liveness/readiness probes cho đến khi startup thành công.
- Readiness 2xx/3xx được kubelet đánh giá là thành công theo probe semantics HTTP; endpoint nghiệp vụ nên chủ động trả 503 khi chưa sẵn sàng.
- Khi readiness false, Pod thường bị loại khỏi Service endpoints ready, nhưng propagation và existing connections vẫn cần xem xét.

Không gộp liveness với một slow dependency check: nếu database tạm chậm làm liveness fail, Kubernetes có thể restart hàng loạt Tomcat Pods và khiến sự cố lan rộng.

## 13. Kubernetes: SIGTERM, preStop và rolling rollout

### 13.1. Pod termination có thời hạn

Khi Pod bị xóa/rollout, Kubernetes bắt đầu termination grace countdown; có thể gọi `preStop` nếu được cấu hình rồi gửi termination signal tới main process. Mặc định grace period thường 30 giây nếu không override, nhưng production phải đặt dựa trên drain time thật.

**preStop tiêu tốn cùng quỹ thời gian grace period**; nếu preStop chờ 40 giây trong khi grace chỉ 30 giây, JVM có thể chưa kịp nhận SIGTERM/cleanup đầy đủ trước khi bị kill.

### 13.2. Trình tự lý tưởng

~~~text
Pod marked Terminating
     |
     +--> control plane / EndpointSlice routing update
     |
     +--> optional preStop hook
     |
     +--> TERM delivered to PID 1
            |
            v
       JVM shutdown hook
            |
            v
       quiesce + drain (bounded)
            |
            v
       Catalina/app resources close
            |
            v
       Process exit before grace expires
~~~

Thời điểm readiness/routing cập nhật và thời điểm preStop/signal không phải một chuỗi đồng bộ tuyệt đối trên mọi cluster. Ngay khi Pod đang Terminating, một vài requests có thể vẫn đến do endpoint propagation hoặc connection reuse.

### 13.3. Không dùng sleep preStop như giải pháp duy nhất

Một preStop `sleep` có thể trì hoãn việc gửi SIGTERM để đợi ingress cập nhật, nhưng chỉ là một phần của chính sách. Phải đo đúng traffic drain và startup/readiness behavior, không đặt sleep dài theo cảm tính.

Nếu dùng preStop để gọi một HTTP control API, API đó cần xác thực, chỉ bind nội bộ và không là điểm tấn công. Đừng tạo endpoint `/shutdown` public để Kubernetes gọi cho tiện.

### 13.4. Application cleanup quan trọng hơn lệnh stop

Một Servlet có thể đang ghi DB, background executor còn task, WebSocket/SSE còn connection sống lâu. Tomcat stop không bảo đảm application-level message ACK hoặc durable checkpoint.

Thiết kế shutdown gồm:

1. Chuyển readiness false/quiescing.
2. Ngừng nhận công việc mới hoặc fail fast.
3. Drain request/task có deadline.
4. Đóng long-lived connections theo policy.
5. Dừng Servlet Context/Connector và app-owned resources.
6. Thoát process trước khi grace period hết.

### 13.5. Rolling update và health

Đảm bảo `replicas`, `maxSurge`, `maxUnavailable`, readiness probes và PodDisruptionBudget nếu cần phù hợp năng lực hệ thống. Một rolling update nhanh nhưng app startup chậm có thể khiến traffic tập trung vào ít Pods đang Ready, gây tăng latency/503.

Không gọi `kubectl rollout status` là bằng chứng toàn bộ business transaction đã ổn nếu không có canary metrics và post-deploy smoke check.
### 13.6. Lệnh quan sát không thay đổi cấu hình

~~~bash
kubectl get deployment shop-tomcat
kubectl get pods -l app=shop-tomcat
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c tomcat --tail=100
kubectl get endpointslice -l kubernetes.io/service-name=shop-tomcat
~~~

`<pod-name>` phải thay bằng Pod thật. Các lệnh trên dành cho namespace/context có quyền; nếu resource không ở namespace mặc định, thêm `-n <namespace>`.

### 13.7. Lệnh thay đổi deployment

Trong lab đã được phép, ví dụ:

~~~bash
kubectl rollout restart deployment/shop-tomcat
kubectl rollout status deployment/shop-tomcat
kubectl rollout undo deployment/shop-tomcat
~~~

**Không chạy lệnh rollout/restart/undo trên production ngoài change process.** Rollback chỉ có ý nghĩa nếu ReplicaSet/revision trước còn được lưu và ứng dụng/schema tương thích; database migration đôi khi không rollback bằng cách thay image.

## 14. Reverse proxy, TLS và thông tin request sau khi chuyển mô hình

### 14.1. Không nhầm public port và Tomcat Connector port

Một kiến trúc phổ biến:

~~~text
Client HTTPS :443
       |
       v
Reverse proxy / Ingress Gateway (TLS termination)
       |
       v
HTTP :8080 -> Tomcat Connector -> Servlet / WAR
~~~

Tomcat có thể chỉ bind port 8080 trong host/container, trong khi client dùng HTTPS ở 443. Port ở Docker `-p` hoặc Kubernetes Service là network mapping, **không tự bật TLS** trong Tomcat.

Nếu muốn Tomcat tự terminate TLS, cần Connector HTTPS với certificate/private key/SSLHostConfig phù hợp và quản lý vòng đời certificate. Không chỉ đổi Service port 443 là có HTTPS.

### 14.2. RemoteIpValve và forwarded headers

Khi proxy đứng trước Tomcat, `request.getRemoteAddr()` và access log `%a` có thể nhìn thấy địa chỉ proxy, không phải client. `RemoteIpValve` có thể xử lý `X-Forwarded-For` và `X-Forwarded-Proto` khi các proxy được tin cậy đúng.

Ví dụ **chỉ minh họa cấu trúc**:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       internalProxies="10.10.0.10/32"
       requestAttributesEnabled="true" />
~~~

Phải thay CIDR bằng đúng proxy của bạn; không cho phép mọi địa chỉ client được xem là trusted proxy. Ingress đầu tiên cần xóa/ghi đè forwarded headers không tin cậy, backend Connector phải được bảo vệ khỏi truy cập trực tiếp ngoài policy.

### 14.3. AccessLogValve cần lựa chọn đúng attribute

Nếu dùng `RemoteIpValve`, `AccessLogValve.requestAttributesEnabled` mặc định không bật trên nhiều bản Tomcat; cần bật khi muốn access log sử dụng các values đã được RemoteIpValve đặt:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       requestAttributesEnabled="true"
       pattern="%a %{peer}a %m %U %s %{ms}T" />
~~~

`%a` là remote client address theo ngữ cảnh log và `%{peer}a` có thể giúp thấy TCP peer. Không dùng raw `X-Forwarded-For` để quyết định authentication hoặc tenant routing.

### 14.4. Hostname, scheme và redirect

Một redirect sai từ `https://api.example.test` về `http://tomcat:8080` thường cho thấy proxy metadata hoặc Tomcat Connector config chưa đúng. Kiểm tra `Host` header, HTTPS scheme, `proxyName`/`proxyPort` khi sử dụng, RemoteIpValve và ứng dụng tạo absolute URL.

Đừng đặt `scheme=https`/`secure=true` vô điều kiện nếu một Connector còn phục vụ request không tin cậy trực tiếp bằng HTTP: điều đó có thể khiến ứng dụng suy sai thuộc tính bảo mật.

### 14.5. Session và sticky routing

Khi chuyển từ một Tomcat service trên VM sang nhiều Pods/containers, memory sessions không tự được chia sẻ. Nếu client request sau được phân phối tới Pod khác, session không còn ở đó.

Các lựa chọn:

- Sticky session ở ingress/load balancer.
- Session replication của Tomcat (khi thật sự cần và hiểu chi phí).
- External session store hoặc stateless token-based app architecture.
- Giữ một instance nếu phù hợp tải và availability constraints.

Không dùng rolling deployment như bằng chứng session sẽ không mất; cần test theo workload có login/cart/session.

## 15. Bảo mật các mô hình vận hành

### 15.1. Account ít đặc quyền

| Mô hình | Cần kiểm tra |
|---|---|
| Script | Ai chạy shell? Có vô tình chạy Tomcat bằng root/Administrator không? |
| systemd | `User=`, `Group=`, capabilities, writable paths, service sandbox |
| Windows Service | Service account, file permissions, network share rights, registry |
| Docker | Container user, dropped capabilities, seccomp, rootfs permissions |
| Kubernetes | `runAsNonRoot`, `allowPrivilegeEscalation`, volumes, RBAC, NetworkPolicy |

Chạy Tomcat trực tiếp bằng root/Administrator để bind cổng 80/443 không phải lựa chọn mặc định an toàn; thường dùng reverse proxy hoặc cơ chế capabilities được quản trị nếu cần.

### 15.2. File permission rõ ràng

Tomcat runtime account cần:

- Đọc binary và `conf`.
- Đọc WAR/JAR và keystores được cấp phép.
- Ghi vào `logs`, `work`, `temp` và application storage thực sự cần.
- Không có quyền sửa binary/JAR của Tomcat sau khi service start nếu có thể.
- Không đọc secrets của service khác.

Nếu dùng immutable config/secret mounts, quyền đọc và file mode phải phù hợp UID/GID của process. Đừng sửa bằng cách `chmod -R 777` toàn bộ Tomcat directory.

### 15.3. Tránh deploy Manager và example apps không cần thiết

Các ứng dụng quản trị hoặc ví dụ không nên được xuất bản công khai. Với Docker Official Image, ví dụ webapps không bật mặc định là một lớp giảm attack surface.

Nếu tổ chức cần Manager, cấu hình authentication/roles, network allowlist, TLS và audit đúng; không dùng `manager-gui`/`manager-script` một cách rộng rãi chỉ vì deploy WAR dễ hơn.

### 15.4. Secrets và TLS keys

Đừng đưa password, JWT secret, database URI có credential hoặc private key vào Dockerfile `ENV`/`ARG`, image layers, log startup hoặc version control.

Dùng secret manager hoặc secret file mounts có permissions phù hợp; đối với Windows, dùng service account và storage bảo mật; đối với systemd, xem cơ chế credentials và environment exposure. Không xuất JVM process arguments có secrets ra dashboard public.

### 15.5. Debug/JMX ports

Các port debug như JDWP hoặc JMX remote có quyền can thiệp sâu JVM. Không bind `JPDA_ADDRESS=0.0.0.0:8000` hay bật remote JMX không bảo mật trên production.

Nếu cần debug production incident, dùng cơ chế truy cập tạm có xác thực/SSH tunnel, firewall, recording và change authorization; tốt hơn ưu tiên JFR/metrics/logging ít xâm nhập trước.

### 15.6. Chống drift cấu hình và image

Khác biệt một dòng `server.xml` hoặc một JAR trong `lib` có thể ảnh hưởng classloader, TLS, Connectors và Servlet behavior. Để giảm drift:

- Pin Tomcat/JDK image/distro version và build WAR.
- Ghi SHA256 artifact/image digest.
- Lưu cấu hình dưới source control/release artifacts.
- Không chỉnh tay container đang chạy rồi bỏ quên.
- Có SBOM, vulnerability scanning và lịch vá.
- Bảo đảm rollback có thể khôi phục config, không chỉ WAR.

## 16. Cấu hình, deployment và upgrade theo mô hình

### 16.1. Script/service truyền thống

Một quy trình upgrade an toàn:

1. Kiểm tra Tomcat/JDK release notes, compatibility và CVEs.
2. Build/test WAR, chạy integration tests trong môi trường tương đương.
3. Sao lưu **config, secrets references và app data** có kiểm soát.
4. Dừng instance theo service manager/stop procedure.
5. Thay binary distribution ở `CATALINA_HOME` hoặc chuyển symlink versioned.
6. Giữ `CATALINA_BASE` theo phiên bản config đã review/migrate.
7. Chạy `configtest`, start instance, health/readiness + smoke.
8. Quan sát logs, error rates, p95/p99, sessions.
9. Rollback binary/config/WAR theo phương án tương thích nếu lỗi.

Không ghi đè toàn bộ `CATALINA_HOME` đang chạy khi chưa kiểm soát process và rollback. Nếu nhiều Tomcat instances dùng chung HOME, nâng HOME có thể ảnh hưởng tất cả khi restart.

### 16.2. Container immutable image

Với container:

~~~text
source + build pipeline
    -> build WAR
    -> package Tomcat + WAR image
    -> scan/test & sign according to policy
    -> push registry with digest
    -> deploy new image
    -> readiness + canary metrics
    -> rollout / rollback
~~~

Không dùng `docker exec` để sửa WAR rồi tuyên bố release thành công: thay đổi đó không tồn tại trong image revision và có thể mất khi container recreate.

### 16.3. Cấu hình bake-in hay mount?

| Chiến lược | Ưu điểm | Rủi ro |
|---|---|---|
| Bake `server.xml`/WAR vào image | Cùng artifact có thể tái lập, immutable | Cần build/release mới khi config đổi |
| Mount ConfigMap/config file | Tách config môi trường | Mismatch config–image, mount đè thư mục |
| Environment variables | Dễ đặt non-secret runtime options | Không tự biến thành Tomcat XML settings, dễ lộ secrets |
| External secret mount/provider | Quản lý secret lifecycle | Permissions, rotation và integration complexity |

Tomcat không tự đọc một env `TOMCAT_PORT=8081` rồi đổi Connector port nếu không có template/process cấu hình thực hiện điều đó. Đừng giả định mọi environment variable đặt trên Pod đều được ứng dụng xử lý.

### 16.4. Cấu hình cần restart hay có thể reload?

Nhiều cấu hình `server.xml`, Connector, SSL và JVM flags được đọc lúc startup hoặc chỉ hỗ trợ thay qua cơ chế runtime cụ thể. Việc sửa ConfigMap/file trên disk **không bảo đảm JVM áp dụng ngay**.

Với production, cách an toàn thường là deploy/restart có kiểm soát rồi xác minh effective config, thay vì trông chờ Tomcat tự nhận mọi file update. Một số Context/WAR reload có thể khác với restart Server, nhưng có rủi ro classloader leak, session loss và request interruption.

### 16.5. Tách database migration khỏi image rollback

Nếu release mới đã thay đổi schema theo hướng không tương thích, việc rollback image Tomcat về bản cũ không tự rollback DB. Nên thiết kế expand-contract migrations hoặc cơ chế tương thích đôi trong thời gian rollout.

## 17. Observability cho mọi mô hình

### 17.1. Những chỉ số cần thu

| Lớp | Chỉ số |
|---|---|
| HTTP | RPS, latency p50/p95/p99, 4xx/5xx, request/response size |
| Tomcat Connector | Connection count, busy threads, accept errors, timeouts |
| Servlet/app | Route-specific latency, active sessions, async tasks, exceptions |
| JVM | Heap, GC pauses, thread count, classloading, CPU |
| OS/cgroup | RSS, memory pressure/OOM, CPU throttling, open files |
| Service manager | Restarts, start failures, exit code, stop duration |
| Proxy/LB | Backend health, 502/504, upstream time, TLS |
| Container orchestration | Ready replicas, rollout state, probe failures, Pod events |

Chỉ số có thể lấy từ AccessLogValve, JMX, OpenTelemetry/Micrometer, systemd Journal, Windows Event Viewer, Docker logs, Kubernetes events và cloud monitoring.

### 17.2. Bật access log đúng ngữ nghĩa

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       pattern="%t &quot;%m %U %H&quot; %s %{ms}T" />
~~~

`%s` là HTTP status, `%U` là path, `%{ms}T` là processing duration milliseconds; `%D` nếu dùng là microseconds. Đừng trộn đơn vị trong dashboard.

Không log `Authorization`/`Cookie` hoặc `%q` query string nếu có nguy cơ token/PII. Một log collector cho cả systemd/container cần thống nhất schema và retention.

### 17.3. Systemd journald và Tomcat file logs

`journalctl -u tomcat-orders.service` thường có stdout/stderr của JVM foreground, nhưng file JULI/AccessLogValve trong `CATALINA_BASE/logs` vẫn cần cơ chế thu riêng nếu muốn thấy ở log platform.

Tương tự `docker logs`/`kubectl logs` không tự hiển thị mọi file trong `logs`. Khi incident, kiểm tra **cả console và file outputs**, không kết luận không có lỗi chỉ vì container logs trống.

### 17.4. Restart counts và trạng thái khác nhau

- systemd `active`: process được supervisor coi đang hoạt động.
- Windows Service `RUNNING`: service wrapper báo trạng thái chạy.
- Docker `running`: main process vẫn tồn tại.
- Kubernetes Pod `Running`: lifecycle phase, không phải tất cả readiness probes đều đạt.
- Kubernetes Pod `Ready`: điều kiện readiness theo kiểm tra đã cấu hình.
- Application business healthy: phải xác minh bằng tín hiệu ứng dụng thực.

Không đồng nhất các nhãn này và không phát alert chỉ từ một nguồn duy nhất.

### 17.5. Gắn instance identity

Một hệ nhiều replicas cần labels cho:

~~~text
service.name
deployment.environment
application.version
tomcat.version
java.version
instance/pod/host identifier
route template
HTTP status
~~~

Đừng dùng raw URL path chứa user ID hay request ID làm metric label có cardinality rất cao. Request ID hữu ích để tìm log/trace của từng request, nhưng không phù hợp để nhóm time-series metrics theo từng giá trị.

## 18. So sánh thực tế theo use case

### 18.1. Kịch bản A: lab học Servlet/JSP

Chọn script foreground:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Ưu điểm: thấy startup exceptions trực tiếp, dễ Ctrl+C, không cần cấu hình service manager. Dùng test WAR và port riêng, không đăng nhập Manager bằng tài khoản production.

### 18.2. Kịch bản B: một Tomcat trên VM Linux

Chọn systemd `Type=simple`, `catalina.sh run`, service user ít quyền, `CATALINA_BASE` riêng, journal + file collector, health checks và backup config.

Nếu tổ chức đã có tooling systemd, không nhất thiết cần container chỉ để nhận auto-restart. Điều quan trọng là test signal/permissions/shutdown.

### 18.3. Kịch bản C: Windows Server doanh nghiệp

Chọn Windows Service/Procrun có service account, startup mode, Java options/heap theo wrapper, Event Viewer/Procrun logs và quy trình stop/restart theo SCM. Không copy cấu hình `setenv.bat` của chạy console rồi giả định service dùng.

### 18.4. Kịch bản D: nhiều microservices trên Kubernetes

Chọn OCI image có WAR immutable, JVM foreground, resource requests/limits, probes độc lập, SIGTERM drain, NetworkPolicy, rolling strategy, centralized logs/metrics và session design phù hợp.

Kubernetes không tự đảm bảo HA nếu chỉ có một replica, liveness probe sai hoặc app không có graceful shutdown.

### 18.5. Bảng quyết định rút gọn

| Nhu cầu | Script | Service OS | Container/K8s |
|---|---|---|---|
| Học/Debug trên laptop | Phù hợp nhất | Thường quá nặng | Hữu ích khi muốn tái lập môi trường |
| Tự start sau reboot | Cần cơ chế ngoài | Có | Có nếu Docker restart policy/K8s |
| Tự restart sau crash | Không mặc định | Có policy | Có policy |
| Nhiều replicas/rolling | Tự viết | Tự điều phối | Orchestrator hỗ trợ |
| Quản lý UID/quyền | OS account | Service account | Container UID, cgroups, policies |
| Quản lý cấu hình | Files/environment | BASE/registry/environment | Image + ConfigMap/Secrets |
| Quan sát | Manual/tooling | Journal/Event Viewer | Container/Pod/cluster telemetry |
| Độ phức tạp nền tảng | Thấp | Trung bình | Cao hơn, cần vận hành cluster |

Không biến bảng này thành xếp hạng tuyệt đối: một triển khai systemd được vận hành tốt có thể phù hợp hơn Kubernetes cấu hình thiếu kiểm soát, và ngược lại.

## 19. Quy trình release và rollback theo cùng nguyên tắc

### 19.1. Chuẩn hóa version đầu vào

Mỗi lần phát hành cần gắn:

- Artifact WAR hash/build.
- Tomcat và JDK version.
- Config revision và JVM flags.
- Cấu hình TLS/proxy và trusted forwarded headers.
- Deployment timestamp, operator/change ID.
- Kết quả smoke/readiness tests.
- Kế hoạch rollback và DB compatibility.

### 19.2. Các bước release

~~~mermaid
flowchart TD
    A[Build WAR + unit tests] --> B[Package runtime / image]
    B --> C[Static config validation + security checks]
    C --> D[Integration smoke + load baseline]
    D --> E[Deploy one controlled instance/canary]
    E --> F{Readiness, errors, p95/p99 OK?}
    F -->|Yes| G[Progressively roll out]
    F -->|No| H[Stop rollout / rollback compatible artifacts]
    G --> I[Post-deploy monitoring]
    H --> I
~~~

### 19.3. Các tín hiệu rollback

- Readiness không đạt hoặc rollout deadline hết.
- HTTP 5xx/502/504 tăng vượt guardrail.
- p95/p99 latency hoặc throughput regression.
- CrashLoopBackOff, repeated systemd restart, Windows service start failures.
- GC/native memory hoặc cgroup OOM pressure tăng.
- Session/login behavior sai hoặc database compatibility lỗi.
- Security/TLS/proxy routing regression.

Đừng rollback chỉ bằng cách thay binary khi schema/data đã thay không tương thích; cần kế hoạch dữ liệu đi kèm.

### 19.4. Tránh hai chủ thể cùng restart

Một instance được quản lý bởi systemd không nên đồng thời có một cron job tự `startup.sh` tạo JVM khác. Trong container, không chạy một daemon khác để “giữ Tomcat sống” nếu Kubernetes/Docker đã theo dõi PID1. Sử dụng một process supervisor chính, tăng cường bằng health/alert và rollout controller rõ ràng.
## 20. Troubleshooting theo dấu hiệu

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh |
|---|---|---|
| `startup.sh` trả 0 nhưng không có HTTP | JVM fork rồi chết, WAR init lỗi | Process, logs, HTTP readiness |
| `catalina.sh run` ổn nhưng systemd fail | User/env/working directory khác | `journalctl`, unit, quyền files |
| systemd service inactive ngay sau start | Dùng `startup.sh` với `Type=simple` | Dùng `catalina.sh run` foreground |
| systemd restart loop | Lỗi config cố định hoặc JVM crash | Logs, exit code, restart policy |
| Stop mà Java vẫn sống | Wrapper giữ signal/child còn chạy | MainPID, cgroup, shutdown hook |
| Stop treo đến SIGKILL | Background threads, DB call, streaming | Thread dumps, drain/timeout |
| JVM chạy sai JDK | JAVA_HOME/JRE_HOME hoặc wrapper config khác | Effective Java version/VM flags |
| Đổi `CATALINA_OPTS` nhưng không áp dụng | Windows Service/custom launcher | Procrun/entrypoint và VM.command_line |
| Windows batch chạy, service fail | Account/JDK path/file permissions | Procrun logs và Event Viewer |
| `setenv.bat` không ảnh hưởng service | Service dùng Procrun, không dùng batch | Chỉnh Java options qua service config |
| `shutdown.sh` không dừng | Shutdown port -1, thiếu signal/PID path | Stop strategy và process owner |
| PID file cũ chặn start | Forked JVM crash hoặc stale file | Xác minh PID trước khi dọn |
| `Address already in use` | Hai instances cùng port | Socket owner/Connector configs |
| Một instance ghi nhầm logs của instance khác | CATALINA_BASE trùng | BASE/work/logs/PID paths |
| Docker `/` trả 404 | Official image không có ROOT webapp | WAR, context path, `webapps` |
| Container dừng tức thì | Dùng `startup.sh` làm PID1 | Chuyển `catalina.sh run` |
| Docker logs trống dù HTTP có traffic | Access log/JULI ghi file | BASE/logs và collector |
| Published port nhưng không connect | Connector bind loopback trong container | Bind Pod/container interface |
| Chạy non-root bị lỗi | Temp/work/logs/unpack permissions | UID/GID, volume ownership |
| Pod `Running` nhưng not Ready | Probe path/app dependencies | `describe`, logs, probe events |
| Pod restart khi startup lâu | Liveness probe quá sớm | Startup probe/initial thresholds |
| `OOMKilled` | Heap+native vượt cgroup limit | memory events, GC, cgroup usage |
| Probe 404 | Sai context path/ROOT.war | Route thực và probe definition |
| K8s Service không có ready endpoints | Selector sai hoặc pods not ready | Service, labels, EndpointSlice |
| TLS redirect loop | Forwarded protocol/host không đúng | Ingress, RemoteIpValve, redirect |
| Log IP toàn proxy | Thiếu proxy trust/log attrs | RemoteIpValve + AccessLogValve |
| Session mất khi rollout | In-memory sessions không chia sẻ | Sticky session/external store |
| ConfigMap thay nhưng app không đổi | Server/Connector config cần restart | Effective runtime config, rollout |
| Rollout healthy nhưng 5xx tăng | Readiness không phản ánh nghiệp vụ | HTTP route metrics, canary traces |
| Container image thay nhưng Pod vẫn cũ | Image tag mutable/cache/digest | ImageID, digest, revision |
| Log/volume đầy | JULI/access log/work/temp tăng | Storage, retention, collector |
| Manager hoặc JDWP vô tình public | Routing/port bind quá rộng | Network policy/firewall/roles |

### 20.1. Sơ đồ chẩn đoán lỗi start

~~~mermaid
flowchart TD
    A[Tomcat did not serve HTTP] --> B{Main process alive?}
    B -->|No| C[Check launcher, JVM, config and logs]
    B -->|Yes| D{Connector port listening?}
    D -->|No| E[Check bind address, port conflict and SSL config]
    D -->|Yes| F{Correct context path?}
    F -->|No| G[Check WAR name and deployment]
    F -->|Yes| H{Application ready?}
    H -->|No| I[Check dependencies, filters and initialization]
    H -->|Yes| J[Check proxy, firewall and routing]
~~~

Đừng giả định mọi `404` đều là lỗi startup: một Tomcat không có ROOT Context hoàn toàn có thể trả 404 trong khi Connector hoạt động bình thường.

### 20.2. Khi dừng không sạch

Một stop không sạch có thể khiến HTTP requests bị reset, transaction có trạng thái chưa rõ, WebSocket clients cần reconnect, background job mất in-memory state và service phải recovery sau restart. Cần **idempotency, deadlines, durable state và retry/replay policy** bên cạnh việc gọi shutdown lifecycle.

## 21. Bài thực hành A — Script trên Unix

### 21.1. Mục tiêu

Trên một máy lab có Tomcat 11/JDK tương thích, chạy Tomcat một lần ở foreground, một lần background, quan sát khác biệt và dừng đúng. Dùng WAR test có endpoint `GET /shop/health`.

### 21.2. Thao tác

~~~bash
export JAVA_HOME=/opt/jdk-21
export CATALINA_HOME=/opt/tomcat/apache-tomcat-11
export CATALINA_BASE=/srv/tomcat/lab

"$CATALINA_HOME/bin/catalina.sh" version
"$CATALINA_HOME/bin/catalina.sh" configtest
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Các thư mục giả định đã được tạo, `CATALINA_BASE/conf` đầy đủ và user có quyền ghi. Trong terminal khác:

~~~bash
curl -i http://127.0.0.1:8080/shop/health
~~~

Sau đó dừng foreground bằng Ctrl+C, xem Catalina/JULI logs và socket.

Thử `catalina.sh start` trong một phiên riêng, kiểm tra script trả quyền điều khiển **trước readiness**, dùng stop strategy phù hợp với `Server port` và `CATALINA_PID` của lab.

**Tiêu chí đạt:** hiểu vì sao `run` phù hợp với supervisor/container, `start` dùng forked model, và biết xác minh process + HTTP endpoint chứ không chỉ exit code.

## 22. Bài thực hành B — Dịch vụ hệ điều hành

### 22.1. Linux systemd

1. Tạo service account ít đặc quyền.
2. Chuẩn bị `CATALINA_HOME` và `CATALINA_BASE` riêng.
3. Dùng unit mẫu `Type=simple`/`catalina.sh run`.
4. Chỉ cấp quyền ghi logs/work/temp và app storage cần thiết.
5. Chạy `systemctl daemon-reload` và start trong lab được phép.
6. Đọc `systemctl status` và `journalctl`.
7. Kiểm tra HTTP readiness, không chỉ `active`.
8. Gửi `systemctl stop`, ghi thời gian và kết quả cleanup.
9. Kiểm tra port không còn listen, process không mồ côi.
10. Thử config lỗi trong lab, sửa rồi xác nhận restart policy không tạo crash loop vô hạn.

### 22.2. Windows Service

1. Cài Tomcat/JDK hợp lệ trong máy lab.
2. Dùng Command Prompt quản trị chạy `service.bat install`.
3. Mở `tomcat11w.exe //ES//Tomcat11`.
4. Kiểm tra Java path, heap flags và service account.
5. Start/stop qua Windows Service Manager hoặc `net start/stop`.
6. Xem Procrun logs và Event Viewer khi service startup fail.
7. Thử sửa `setenv.bat`, xác minh service không tự nhận tùy chọn đó.
8. Cập nhật cấu hình bằng Procrun GUI/CLI đúng cách, restart và đọc effective flags.
9. Kiểm tra keystore/WAR permissions theo service account.
10. Gỡ demo service khi không còn cần và đã bảo đảm không ảnh hưởng service khác.

**Tiêu chí đạt:** phân biệt script với Windows SCM/Procrun, hiểu cách Java options và permissions được áp dụng.

## 23. Bài thực hành C — Docker và Kubernetes

### 23.1. Docker

1. Build WAR test rồi build image Tomcat + WAR theo Dockerfile.
2. Kiểm tra base image tag và dependency versions.
3. Đặt `CMD ["catalina.sh","run"]` hoặc dùng default CMD phù hợp.
4. Chạy container với port mapping loopback.
5. Dùng `docker ps`/`docker logs` và HTTP smoke kiểm tra.
6. Dùng `docker inspect` xem image, runtime settings và exit state.
7. Dừng bằng `docker stop --time 45 ...` trong lab.
8. So với container lỗi chạy `startup.sh` để hiểu PID1.
9. Tạo container mới từ cùng image và xác minh kết quả.
10. Kiểm tra logs/work/temp và quyền ghi khi chạy non-root.

### 23.2. Kubernetes

1. Push image phiên bản/digest đã kiểm thử lên registry lab.
2. Khai báo Deployment 2 replicas và Service có labels khớp.
3. Cấu hình startup/readiness/liveness probes cho endpoint thực.
4. Đặt CPU/memory requests/limits có cơ sở.
5. Theo dõi Pods, EndpointSlice và HTTP requests qua Service.
6. Tạo một request chậm có giới hạn để thử graceful drain.
7. Rollout restart trong môi trường được phép.
8. Xem Pod events, SIGTERM logs, request failures và readiness transitions.
9. Cố ý tạo một release readiness fail trong staging, quan sát rollout failure và rollback.
10. Kiểm tra session continuity nếu ứng dụng có HttpSession.

**Tiêu chí đạt:** hiểu rõ `Running` khác `Ready`, preStop dùng cùng grace budget và tại sao session/local filesystem không tự chia sẻ giữa replicas.

### 23.3. Bảng kết quả cần ghi

| Thuộc tính | Script | systemd/Windows | Container/K8s |
|---|---|---|---|
| Main PID/process | ... | ... | ... |
| Effective JVM version/options | ... | ... | ... |
| HTTP bind address/port | ... | ... | ... |
| Ứng dụng/context path | ... | ... | ... |
| Readiness URL/status | ... | ... | ... |
| stdout/file log locations | ... | ... | ... |
| Stop signal/control | ... | ... | ... |
| Stop duration | ... | ... | ... |
| Process exit/restart behavior | ... | ... | ... |
| Tài nguyên và account | ... | ... | ... |

Không bịa số liệu. Chạy thử trong lab, điền quan sát thật và ghi thời gian, Tomcat/JDK versions để so được giữa các mô hình.

## 24. Runbook vận hành

### 24.1. Trước khi start

1. Xác nhận artifact WAR/image hash, Tomcat/JDK/config revision.
2. Xác định process owner/supervisor và service account/UID.
3. Kiểm tra `CATALINA_HOME`/`CATALINA_BASE`, volume permissions, free disk.
4. Kiểm tra HTTP Connector address/port và reverse proxy/TLS.
5. Xác minh secret mounts, Java flags và memory/cgroup budget.
6. Chốt readiness endpoint, dependencies và shutdown deadline.
7. Có quy trình rollback trước khi thay live configuration.

### 24.2. Sau khi start

1. Kiểm tra JVM process thực còn sống và main PID đúng.
2. Đọc startup logs, kiểm tra không có Context/Connector failure.
3. Kiểm tra port bind và HTTP smoke request đúng context.
4. Kiểm tra readiness nghiệp vụ và dependency status.
5. Xem JVM heap/GC, threads, access logs, HTTP errors.
6. Xác minh forwarded client IP, scheme và redirect behavior sau proxy.
7. Gắn deployment/version vào telemetry.

### 24.3. Khi stop hoặc rollout

1. Nhận lệnh stop từ đúng supervisor.
2. Chuyển readiness false, ngừng request/job intake.
3. Đợi in-flight requests/background tasks trong deadline.
4. Đóng long-lived connections và app resources theo policy.
5. Để Catalina/JVM shutdown handler hoàn tất trong grace period.
6. Xác minh main PID exit, socket release, cleanup errors.
7. Theo dõi 502/503/504, session behavior và new release.
8. Rollback nếu metrics/safety guardrails không đạt.

## 25. Checklist production

### Process và cấu hình

1. Chọn đúng script/service/container và có **một supervisor chính**.
2. Không dùng `startup.sh` làm foreground command của container.
3. `Type=simple` dùng `catalina.sh run` hoặc launcher foreground phù hợp.
4. Tách hoặc ghi nhận `CATALINA_HOME`/`CATALINA_BASE`.
5. Có JDK/Tomcat/WAR/config version rõ và tái lập được.
6. Windows Service cấu hình Java options qua Procrun.
7. Không coi PID file hoặc service `active` là readiness.
8. Không mở Server shutdown TCP port khi không cần.
9. Signal dừng phải tới main JVM thực sự.
10. Không để hai cron/supervisors cùng khởi động một instance.
11. Có restart policy/backoff và cảnh báo crash loop.
12. Có termination grace và drain deadline phù hợp.

### Tài nguyên và bảo mật

13. Chạy dưới service account hoặc UID ít đặc quyền.
14. Chỉ cho writable dirs cần thiết, không `chmod 777` toàn bộ BASE.
15. Không public Manager/examples/debug/JMX ports không bảo mật.
16. Secrets nằm ngoài image/code/log và có access controls.
17. Có heap/native/cgroup memory budget và CPU limits phù hợp.
18. Có policy giữ/log rotation cho stdout, JULI/access logs.
19. Hạn chế ingress/firewall và xác thực trusted proxy headers.
20. Có image scanning/patching và artifact provenance.
21. Read-only filesystem được kiểm thử với work/temp/log volumes.
22. Có kế hoạch session persistence/sticky routing khi nhiều replicas.

### Chất lượng triển khai và quan sát

23. Có startup/readiness/liveness checks theo ứng dụng.
24. Probe URL đúng Context path, không mặc định root phải 200.
25. Có HTTP p95/p99, 5xx, JVM/GC/threads và restart metrics.
26. Có kiểm tra access log file nếu console log không đủ.
27. Có test SIGTERM, stop timeout, slow requests và background tasks.
28. Có test rolling deployment nhiều Pods/instances.
29. Có rollback xét cả WAR/config và DB compatibility.
30. Có runbook sự cố config/port/TLS/memory và alert owner.
31. Có kiểm tra ứng dụng hoạt động đúng sau upgrade JVM/Tomcat.
32. Có cách tái tạo triển khai từ artifact đã lưu, không phụ thuộc sửa tay trong container.

## 26. Tổng kết

**Chạy Tomcat bằng script, dịch vụ hệ điều hành và container** là ba cách gắn cùng một Apache Tomcat servlet container vào **một cơ chế quản lý tiến trình khác nhau**. Với shell, `catalina.sh start` chạy nền còn `catalina.sh run` giữ JVM foreground. Với systemd, foreground phù hợp `Type=simple`; với Windows Service, JVM được Procrun quản lý, và `setenv.bat` của batch launcher không phải nơi định nghĩa runtime flags cho service.

Trong Docker/Kubernetes, image phải chứa WAR/config có version, container process cần nhận SIGTERM đúng, và probes phải kiểm tra **đúng endpoint ứng dụng**, không nhầm container `Running` với business readiness. Docker Official Tomcat Image có thể không chứa ROOT webapp mặc định; HTTP 404 ở `/` vì thế không đủ chứng minh lỗi khởi động. Các Pods còn cần cgroup headroom, safe writable paths, sessions/volumes được thiết kế và rolling termination có deadline.

Dù triển khai kiểu nào, một vận hành production tin cậy cần **quyền tối thiểu, cùng một owner của JVM, lifecycle start/stop đúng, health/readiness đáng tin, quan sát từ HTTP tới JVM, secrets an toàn, cấu hình có version và rollback thực hiện được**. Đây là nền tảng cho vận hành Tomcat nhất quán từ môi trường phát triển, VM doanh nghiệp tới cluster container.

## Tài liệu tham khảo

- [Apache Tomcat 11 — RUNNING.txt](https://tomcat.apache.org/tomcat-11.0-doc/RUNNING.txt): `catalina.sh`/`catalina.bat`, `startup`/`shutdown`, `CATALINA_HOME`, `CATALINA_BASE`, `CATALINA_OPTS`, PID file.
- [Apache Tomcat 11 — Introduction](https://tomcat.apache.org/tomcat-11.0-doc/introduction.html): directory layout, BASE/HOME và config requirements.
- [Apache Tomcat 11 — Windows Service How-To](https://tomcat.apache.org/tomcat-11.0-doc/windows-service-howto.html): Service Control Manager, Procrun, `service.bat`, `tomcat11w.exe`.
- [Apache Tomcat 11 — Setup](https://tomcat.apache.org/tomcat-11.0-doc/setup.html): Unix service và Apache Commons Daemon/`jsvc`.
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): Connector ports, addresses, timeouts.
- [Apache Tomcat 11 — Server Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/server.html): shutdown TCP listener.
- [Apache Tomcat 11 — Valve Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): AccessLogValve và RemoteIpValve.
- [Apache Tomcat 11 — Security How-To](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html): quản trị, webapps, quyền và các biện pháp hardening.
- [Docker Official Image — Tomcat](https://hub.docker.com/_/tomcat): foreground command, directory layout và `webapps.dist`.
- [Docker Library Tomcat README](https://github.com/docker-library/docs/blob/master/tomcat/README.md): default image behavior và triển khai WAR.
- [Docker — Dockerfile Reference](https://docs.docker.com/reference/dockerfile/): CMD, ENTRYPOINT, COPY, EXPOSE.
- [Docker — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): signal và stop timeout.
- [systemd.service Manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): Type, Restart, main process, stop.
- [systemd.exec Manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): service user, capabilities, sandbox.
- [Kubernetes — Manage Resources](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): resource requests/limits và cgroups.
- [Kubernetes — Liveness/Readiness/Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): probes.
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/): SIGTERM, preStop và grace period.
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/): preStop semantics.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout/revision/rollback.

