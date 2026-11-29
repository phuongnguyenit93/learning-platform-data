# Tự khởi động lại có kiểm soát và tránh che giấu lỗi lặp

## 1. Tình huống: Tomcat “tự hồi phục” nhưng người dùng vẫn lỗi

Một dịch vụ Java chạy trên Apache Tomcat đôi khi kết thúc bất ngờ. Người vận hành đặt `Restart=always` trong systemd hoặc bật restart policy của container để tự đưa tiến trình hoạt động trở lại. Vài phút sau, dashboard thấy process “đang chạy” và monitoring chỉ phát hiện lỗi thoáng qua. Tuy nhiên, dịch vụ có thể đã **crash và khởi động lại hàng chục lần**, khiến các yêu cầu đang xử lý bị ngắt, mất session nội bộ, database connections được tạo lại liên tục và sự cố gốc chưa bao giờ được sửa.

Một ví dụ khác: ứng dụng khởi động thất bại vì thiếu secret TLS hoặc cấu hình database sai. Mỗi lần process chết, container runtime lại tự khởi động; log đầu tiên ghi nguyên nhân bị thay bằng log mới, startup thăm dò database liên tục và sự cố trở thành **crash loop**. Restart ở đây không phục hồi được nguyên nhân — nó chỉ lặp hành động thất bại.

**Tự khởi động lại có kiểm soát (controlled restart)** nghĩa là khôi phục nhanh sau lỗi **có khả năng tạm thời**, nhưng có giới hạn tần suất, có kiểm tra trạng thái sẵn sàng, có lịch sử lỗi, có điều kiện dừng/cảnh báo và có quy trình xử lý nguyên nhân gốc. **Restart không phải health check, không phải rollback và không phải thay thế incident investigation.**

Bài này thuộc chương **Dịch vụ và container** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`: học kiến trúc, vận hành Apache Tomcat như Servlet container cho web Java — từ Connector, vòng đời Servlet, classloader, WAR và session/JNDI tới TLS, logging, giám sát, hiệu năng và production troubleshooting. Trọng tâm là quản trị vòng đời Tomcat khi chạy qua **systemd, Docker/Compose, Kubernetes và các process supervisors**, kể cả Tomcat độc lập lẫn Spring Boot nhúng Tomcat.

## 2. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **process exit**, **health failure**, **readiness failure**, **deployment rollback**, **node failure** và **pod/container replacement**.
2. Chọn chính sách restart theo loại sự cố: thoáng qua, có khả năng phục hồi, không thể sửa bằng restart hoặc do cấu hình sai.
3. Áp dụng giới hạn số lần thử, khoảng nghỉ/backoff và retry budget để ngăn crash loop vô hạn.
4. Cấu hình systemd `Restart`, `RestartSec`, `StartLimitIntervalSec` và `StartLimitBurst` một cách có lý giải.
5. Phân biệt Docker restart policies, Compose, process PID 1 và vòng đời container.
6. Phân biệt Kubernetes `restartPolicy`, CrashLoopBackOff, startup/liveness/readiness probes và rollout của Deployment.
7. Thiết kế shutdown/graceful termination phù hợp Tomcat Connector, HTTP requests, JVM, Servlet/Context và background jobs.
8. Giữ bằng chứng: exit reason/code, `OOMKilled`, logs của lần chạy trước, JVM GC/JFR/heap diagnostics, Pod events.
9. Chẩn đoán restart loops do `OutOfMemoryError`, port binding, bad configuration, probe sai, dependency outage và thiếu tài nguyên.
10. Thiết kế cảnh báo và runbook nêu rõ **khi nào tiếp tục tự restart, khi nào ngừng thử, khi nào rollback và khi nào gọi người trực**.

## 3. Thuật ngữ: không gom mọi lỗi vào từ “chết”

| Hiện tượng | Ý nghĩa | Restart có sửa được không? |
|---|---|---|
| **Process exit code khác 0** | JVM hoặc launcher báo lỗi rồi kết thúc | Có thể, nếu lỗi tạm thời; không nếu config sai cố định |
| **Uncaught fatal signal / OS kill** | JVM chết do signal hoặc kernel/container kill | Tùy nguồn: OOM có thể lặp lại |
| **Java OutOfMemoryError** | JVM báo không cấp phát được một loại tài nguyên | Thường chỉ giảm tác hại tạm; cần tìm leak/sizing |
| **Hung/unresponsive process** | Process còn sống nhưng không đáp ứng đủ | Restart đôi khi cần, nhưng phải có liveness signal đáng tin |
| **Readiness=false** | Instance tạm thời không nên nhận traffic | **Không cần restart** theo mặc định |
| **Liveness=false** | Instance được xem là không thể tự tiến triển bình thường | Orchestrator có thể restart sau ngưỡng |
| **Startup chưa hoàn tất** | JVM/JIT/classloading/app bootstrap đang chạy | Cho startup budget; tránh liveness giết quá sớm |
| **Crash loop** | Process khởi động, chết và bị thử lại liên tục | Cần backoff, điều tra, có thể rollback |
| **Container restart** | Chạy lại container process trong Pod/container lifecycle | Không nhất thiết tạo Pod mới |
| **Deployment rollout** | Thay replica/phiên bản theo controller | Không tương đương một container restart |

**Nhiều trường hợp service vẫn trả HTTP 200 dù đang hỏng chức năng quan trọng.** Ví dụ `/health` chỉ kiểm tra JVM còn chạy, trong khi DB queries đang thất bại. Ngược lại, database tạm mất 10 giây không có nghĩa Tomcat JVM cần bị restart. Health model phải phân biệt **sống**, **sẵn sàng** và **đáp ứng SLO nghiệp vụ**.

### 3.1. Standalone và embedded Tomcat: khác entrypoint

- **Standalone Tomcat:** thường chạy từ `catalina.sh run`, service wrapper hoặc image Tomcat; WAR deploy vào Context. Một JVM có thể chứa nhiều web applications.
- **Embedded Tomcat:** Spring Boot hoặc Java main tạo Tomcat bên trong tiến trình, ví dụ `java -jar orders.jar`. Restart thường là thay cả application process.
- Cả hai đều cần Java PID được supervisor theo dõi đúng và có khả năng nhận shutdown signal. Khác nhau ở startup scripts, config, workdir và cơ chế đóng Contexts.

Không sửa `server.xml` của bản Tomcat độc lập rồi mong JVM nhúng trong executable JAR tự đổi cấu hình restart. Restart policy nằm ở **systemd/container/orchestrator**, JVM shutdown behavior nằm trong **process/framework**, còn deployment rollback nằm ở **release platform**.

## 4. Tại sao tự restart có giới hạn lại tốt hơn restart vô hạn?

Hình dung một service có lỗi không thể sửa bằng restart:

~~~mermaid
flowchart LR
    D[Process starts] --> E[Same invalid config]
    E --> X[Process exits]
    X --> R[Supervisor restarts immediately]
    R --> D
~~~

Nếu không kiểm soát, chuỗi này có thể:

- Tiêu CPU/IO liên tục do JVM bootstrap, classloading, GC và dependency probing.
- Gây hàng loạt kết nối đến DB/Redis/secret manager, tạo tải phụ lên hệ thống đang lỗi.
- Tăng tần suất mất in-flight requests, làm proxy trả 502/503/504.
- Khi một JVM chứa nhiều WARs, restart để xử lý lỗi của **một** ứng dụng có thể ảnh hưởng những ứng dụng còn lại.
- Che mất nguyên nhân gốc vì log xoay nhanh, chỉ số uptime reset và dashboard nhìn từng instance mới.
- Làm incident kéo dài do mọi người nhầm “running” với “healthy”.

Chính sách tốt phải có **phạm vi lỗi, số lần thử, khoảng nghỉ, bằng chứng, điều kiện dừng và escalation**.

### 4.1. Phân biệt ba nhóm lỗi

| Nhóm | Ví dụ | Hành động mặc định hợp lý |
|---|---|---|
| **Lỗi tạm thời có thể hồi phục** | Một process crash ngẫu nhiên; mất resource trong thời gian ngắn rồi tự phục hồi | Retry/restart có backoff và giám sát |
| **Lỗi cấu hình/hạ tầng không thể sửa bằng restart** | Keystore missing, port conflict kéo dài, image sai Java version, secret key không tồn tại | Dừng thử sau budget; sửa config hoặc rollback |
| **Lỗi có thể đang diễn tiến xấu** | Memory leak/OOM, disk full, thread leak, GC thrashing | Phục hồi có điều kiện để giảm downtime, nhưng cảnh báo và điều tra ngay |

Không thể phân loại chính xác mọi lỗi chỉ từ **exit code**. Phải kết hợp stderr/stdout, JVM error/GC logs, OS/container events, thời điểm deployment và metrics.

### 4.2. Ba câu hỏi trước khi bật auto-restart

1. **Lỗi nào** thực sự khiến supervisor restart — exit, watchdog, failed health probe hay operator rolling restart?
2. **Sau bao nhiêu lần thất bại**, hệ thống ngừng thử hoặc chuyển sang khoảng nghỉ dài và cảnh báo?
3. **Ai còn giữ bằng chứng** để giải thích vì sao process chết lần đầu — kể cả khi instance đã bị thay?

Một hệ thống không có câu trả lời cho câu (3) có thể hoạt động được trong lab nhưng chưa sẵn sàng vận hành sự cố production.

## 5. Một mô hình điều khiển chuẩn: restart, observe, escalate

~~~mermaid
flowchart TD
    F[Failure or process exit] --> CLASS{Failure class known?}
    CLASS -->|Planned stop/deploy| STOP[Do not blindly restart]
    CLASS -->|Transient or unknown| CAP{Within restart budget?}
    CLASS -->|Repeatable bad config| FIX[Block rollout and fix or rollback]
    CAP -->|Yes| LOG[Persist reason, exit code, logs and event]
    LOG --> BACK[Wait with bounded backoff]
    BACK --> START[Start new attempt]
    START --> READY{Ready and stable?}
    READY -->|Yes| MON[Serve traffic and monitor recurrence]
    READY -->|No| F
    CAP -->|No| HOLD[Stop retry storm / surface unavailable state]
    HOLD --> PAGE[Escalate to on-call]
    FIX --> PAGE
~~~

Sơ đồ là **chính sách vận hành khái niệm**, không phải state machine được systemd/Docker/Kubernetes triển khai y hệt. Một số orchestrators tiếp tục retry mãi với backoff thay vì tự động dừng; khi đó người vận hành cần **alerts, rollout controls, rollback hoặc can thiệp**.

### 5.1. Restart budget

Ví dụ chính sách của một standalone service:

~~~text
Restart on unexpected failure
Wait 10 seconds between attempts
At most 5 start attempts within 5 minutes
On repeated failure: mark service failed and alert
Investigate first crash; do not auto-clear the counter blindly
~~~

Đây là **policy ví dụ**, không phải khuyến nghị cứng cho mọi dịch vụ. Với systemd, các cơ chế StartLimit và RestartSec giúp thực hiện giới hạn; Kubernetes thường dùng backoff tự động và cần alert/canary rollback logic bổ sung.

### 5.2. Backoff cố định, tăng dần và jitter

- **Fixed delay:** dễ hiểu, ví dụ chờ 10 giây sau mỗi failure, nhưng nhiều replicas có thể cùng thử lại một lúc.
- **Exponential backoff:** tăng dần thời gian chờ (ví dụ 5 → 10 → 20 → 40 giây) đến một trần.
- **Jitter:** biến đổi nhẹ thời gian retry để nhiều nodes không đồng loạt kết nối downstream khi nó vừa phục hồi.
- **Retry budget:** giới hạn số lần hoặc chi phí thử trong một cửa sổ thời gian.

Không phải mọi restart manager hỗ trợ đầy đủ exponential backoff/jitter ở cùng phiên bản. **systemd phổ biến dùng `RestartSec` cố định** cùng `StartLimit*`; Kubernetes kubelet dùng một cơ chế backoff với giá trị/version/feature-gates tùy phiên bản. Tránh ghi một giả định về thời gian backoff của Kubernetes như thể đó là service-level SLA bất biến.

### 5.3. Khi nào “stable”?

Một process tồn tại 1 giây và mở được port chưa đủ chứng minh đã hồi phục. Theo dõi:

- Startup hoàn tất, critical configuration/credentials hợp lệ.
- Readiness đạt, các routes chính phản hồi trong giới hạn.
- Error rate và p95/p99 phục hồi ở tải đại diện.
- Thời gian sống tối thiểu không xuất hiện cùng failure signature.
- Memory/CPU/DB connection pool không tiếp tục tăng bất thường.

Sự kiện “restart succeeded” và “service recovered” phải được ghi nhận riêng.

## 6. Một lỗi có thể kích hoạt nhiều vòng lặp

~~~mermaid
flowchart LR
    DB[(Database outage)] --> Q[Readiness fails]
    Q --> LB[Traffic shifts elsewhere]
    DB --> PROBE[Overstrict liveness check fails]
    PROBE --> K[Kubelet restarts Tomcat]
    K --> BOOT[Repeated JVM startup]
    BOOT --> DB
    K --> LOST[In-flight requests and local sessions lost]
~~~

**Nút thắt trong sơ đồ là liveness check sai ý nghĩa**: database outage làm app chưa sẵn sàng cho một số chức năng, nhưng restart JVM không sửa database. Khi nhiều replicas cùng restart, startup storms và connection churn có thể làm sự cố nghiêm trọng hơn.

Hướng đúng thường là: liveness đo **process có còn khả năng phục vụ sau khi dependency hồi phục hay không**, readiness phản ánh **có nên nhận traffic ngay lúc này hay không**. Với các hệ thống có degraded mode, readiness còn phụ thuộc vào mục tiêu của endpoint và service-level policy; không bắt buộc mọi dependency ping đều nằm trong readiness.

## 7. systemd: quản lý Tomcat như một service foreground

Trên máy Linux không dùng container orchestrator, **systemd** có thể giữ JVM process chạy, thực hiện restart trên failure, giới hạn số lần start và lưu nhật ký vào journal. Thiết kế cần phân biệt:

- **Startup:** systemd thực thi command nào, process nào được theo dõi là MainPID?
- **Shutdown:** SIGTERM được chuyển tới Java process thực hay bị shell wrapper chặn?
- **Restart:** kết thúc nào được xem là failure và nghỉ bao lâu?
- **Rate limit:** sau bao nhiêu lần start lỗi thì systemd ngừng retry?
- **Readiness:** systemd biết process đang sống không đồng nghĩa HTTP app đã sẵn sàng.

### 7.1. Ví dụ unit cho Spring Boot embedded Tomcat

~~~ini
# /etc/systemd/system/orders.service — ví dụ lab, không tự triển khai
[Unit]
Description=Orders API (embedded Apache Tomcat)
Wants=network-online.target
After=network-online.target
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders
EnvironmentFile=-/etc/orders/orders.env
ExecStart=/usr/bin/java -Xms512m -Xmx1536m -jar /opt/orders/orders.jar
Restart=on-failure
RestartSec=10s
TimeoutStartSec=90s
TimeoutStopSec=50s
KillSignal=SIGTERM
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
~~~

Đây là **unit tham khảo**, không có nghĩa mọi máy đều có `/usr/bin/java`, user `orders`, artifact, secrets và cgroup/memory limits phù hợp. Không dán thẳng vào production mà không đánh giá tài nguyên, quyền, startup dependencies và app shutdown. Với `Type=simple`, systemd xem process được khởi chạy là service process; không chờ ứng dụng trả HTTP 200 trước khi coi start hoàn tất.

### 7.2. Tại sao dùng Restart=on-failure?

`Restart=on-failure` thường restart khi process kết thúc không thành công (exit code không được coi là success, signal bất thường, timeout/watchdog failures trong các trường hợp systemd hỗ trợ), nhưng **không tự restart khi operator chủ động stop service** theo cách thông thường.

So sánh:

| Giá trị | Ý nghĩa thực tế phổ biến | Điểm cần lưu ý |
|---|---|---|
| `no` | Không tự restart | Failure để lại service failed/stopped |
| `on-failure` | Retry khi termination/failure được coi là không thành công | Thường phù hợp services dài hạn |
| `always` | Retry cả clean exit trong các trường hợp không bị chặn bởi stop semantics | Dễ lặp process cố ý kết thúc bình thường |
| `on-abnormal` | Theo các nguyên nhân abnormal như signal/timeout | Không nhất thiết retry exit-code khác 0 |
| `on-watchdog` | Theo watchdog failure nếu thực sự cấu hình | Cần integration `sd_notify` hoặc tương đương |

Chi tiết ma trận exit causes/success conditions thay đổi theo systemd version. Một số clean termination signals được systemd xem là success cho services không thuộc `Type=oneshot`; tránh khẳng định mọi SIGTERM tương đương exit code 143 trong mọi kiểu chạy.

### 7.3. Giới hạn số lần start

Ở ví dụ trên:

~~~ini
StartLimitIntervalSec=300
StartLimitBurst=5
Restart=on-failure
RestartSec=10s
~~~

Ý tưởng là sau quá nhiều lần start trong cửa sổ 300 giây, systemd ngừng tự thử và báo tình trạng **start-limit-hit** hoặc trạng thái failed phù hợp. **StartLimit cũng có thể áp vào starts thủ công**, không chỉ attempts do `Restart` tạo. Thời điểm và việc đếm còn phụ thuộc phiên bản và trạng thái unit; xem `systemd.unit`/`systemd.service` tương ứng.

Đừng đổi `StartLimitIntervalSec=0` chỉ để “cứ lỗi thì chạy lại”: điều đó có thể vô hiệu giới hạn và làm startup storm. Sau khi đã sửa lỗi, `systemctl reset-failed` có thể xóa trạng thái failed/counter tương ứng; nhưng nếu dùng trước khi điều tra, bạn sẽ xóa một dấu hiệu quan trọng của restart loop.

### 7.4. systemd không có readiness của Tomcat theo mặc định

Với `Type=simple`, systemd biết JVM đã chạy, **không biết** application đã deploy WAR, migrate schema, tạo TLS connector, warming cache hoặc đáp ứng readiness hay chưa.

Nếu cần `Type=notify`/watchdog readiness thì **ứng dụng hoặc wrapper phải thực sự gửi `READY=1`/watchdog notifications** qua giao thức systemd. Chỉ thay `Type=simple` thành `Type=notify` mà không có cơ chế thông báo sẽ dẫn tới startup timeout hoặc health failure giả.

Khi triển khai sau load balancer, để reverse proxy/service discovery quyết định nhận traffic dựa trên readiness kiểm soát được; đừng dùng `systemctl is-active` làm tín hiệu duy nhất rằng API có thể phục vụ.

## 8. systemd: áp dụng và quan sát mà không làm mất bằng chứng

Trong môi trường Linux staging được phép:

~~~bash
# Sau khi sửa unit file theo quy trình approved:
sudo systemctl daemon-reload
sudo systemctl enable --now orders.service

# Xem trạng thái service và nguyên nhân thất bại
systemctl status orders.service
systemctl show orders.service -p MainPID -p NRestarts -p ExecMainStatus

# Tìm lịch sử ngay trước và trong khoảng sự cố
journalctl -u orders.service --since "2026-11-28 20:00:00" --no-pager
~~~

Lệnh `NRestarts` hoặc thuộc tính khác có thể không hiện hữu ở các systemd versions; nếu unavailable, dùng journal, systemd unit state và monitoring counters. Không coi số restart hiện tại là lịch sử bền vững xuyên mọi boot/recreate.

### 8.1. Khi báo “start request repeated too quickly”

1. **Đừng lập tức reset-failed rồi chạy lại hàng chục lần.**
2. Đọc journal ở thời điểm failure đầu tiên, không chỉ dòng thông báo start-limit.
3. Kiểm tra Java path, working directory, file permission, keystore, database config, port collision.
4. Kiểm tra `ExecStart` có chạy foreground và JVM process có được systemd theo dõi không.
5. Sửa lỗi hoặc rollback version, rồi mới `reset-failed`/start theo quy trình.
6. Đặt alert về start-limit-hit và repeated restarts.

Một unit bị rate-limited là **tín hiệu hệ thống cố tình ngừng retry** để tránh lặp; không coi đó là “bug của systemd”.

### 8.2. PID tracking và shell wrapper

Không nên dùng:

~~~ini
ExecStart=/bin/sh -c 'java -jar /opt/orders/orders.jar &'
~~~

Shell có thể thoát còn Java chạy background, làm MainPID/trạng thái và signal handling không như ý. Nếu buộc dùng shell wrapper:

~~~bash
#!/bin/sh
exec /usr/bin/java -jar /opt/orders/orders.jar
~~~

`exec` giúp shell được thay thế bởi JVM để supervisor theo dõi process thật. Nên ưu tiên `ExecStart=/usr/bin/java ...` trực tiếp khi có thể. Không dùng `nohup`, `&` hoặc `disown` trong unit `Type=simple` để “daemonize” một service vốn đã có supervisor.

### 8.3. Tomcat standalone: dùng foreground

Một ví dụ khái niệm:

~~~ini
[Service]
Type=simple
User=tomcat
WorkingDirectory=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat/orders
ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure
RestartSec=15s
TimeoutStopSec=60s
~~~

Khi chạy `catalina.sh run`, Tomcat thường chạy foreground theo bootstrap tương ứng; vẫn phải **xác minh MainPID thực, java process, signals và shutdown hooks** theo script/version/image đang dùng. Đừng dùng `catalina.sh start` với `Type=simple` rồi để JVM daemonize ngoài kiểm soát. Nếu dùng `Type=forking`/PIDFile, phải thiết kế đúng và test signal/stop/cgroup behavior.

### 8.4. Không có auto-restart policy nào chữa được ứng dụng “treo”

Nếu Tomcat JVM còn sống nhưng Servlet workers deadlock hoặc Connector không nhận request, `Restart=on-failure` **không được kích hoạt** trừ khi process exit hoặc supervisor có watchdog/failure signal phù hợp. Không tự bật `WatchdogSec` nếu ứng dụng chưa có heartbeat độc lập; hãy đo HTTP liveness hợp lý và xác định ứng dụng thực sự không thể tự hồi phục trước khi restart.

## 9. systemd graceful shutdown và giới hạn thời gian

Đối với ứng dụng Spring Boot embedded Tomcat, một số Spring Boot versions hỗ trợ:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Khi được cấu hình/áp dụng đúng, graceful shutdown cố gắng không nhận thêm requests và cho in-flight requests hoàn tất trong budget. Nhưng **không có bảo đảm mọi connection, WebSocket, background job hoặc DB transaction hoàn tất thành công**. Cần phối hợp với upstream load balancer/draining và service termination deadline.

Với unit:

~~~ini
TimeoutStopSec=50s
KillSignal=SIGTERM
~~~

systemd gửi signal khi stop và có thể cưỡng bức kết thúc nếu hết timeout theo cấu hình. Chọn `TimeoutStopSec` lớn hơn tổng budget thực sự cần (kèm margin), nhưng không để vô hạn khiến deployment kẹt không thể rollback.

### 9.1. Lifecycle hooks Java/Tomcat

- JVM nhận shutdown signal và thực thi shutdown hooks theo hành vi runtime.
- Spring Boot gọi stop lifecycle và đóng application context.
- Embedded Tomcat ngừng/đóng Connector/Context theo integration framework.
- Servlet listeners, Spring bean destruction, DataSource pool và owned executors cần cleanup.

Thứ tự chi tiết không nên suy chỉ từ sơ đồ; kiểm thử trên version thực với request dài có giới hạn, shutdown signal, active sessions và TLS clients.

### 9.2. Không dùng kill -9 làm cách dừng chuẩn

`SIGKILL` chấm dứt process không chạy Java shutdown hooks; request/transaction có thể dở dang, log buffers chưa flush và session local bị mất. Chỉ dùng trong tình huống cưỡng bức khẩn cấp theo runbook và sau khoảng grace hợp lý. **Không nhầm SIGTERM kế hoạch với crash cần auto-restart.**

## 10. systemd service dependency không phải health dependency

`After=network-online.target` đặt một thứ tự startup, **không bảo đảm** database, DNS hay một API phía ngoài đang khỏe. `Requires=postgresql.service` cũng chỉ tạo quan hệ unit trên cùng manager; nó không làm một managed DB cloud “ready”.

Thay vì để Java process exit liên tục khi DB tạm không kết nối:

- Ứng dụng có thể cấu hình connection retry có timeout/backoff **trong phạm vi khởi tạo được phép**.
- Startup có deadline thực tế; không chờ vô hạn khiến supervisor không biết trạng thái.
- Nếu nghiệp vụ có degraded mode, app có thể lắng nghe nhưng trả readiness false cho routes cần DB.
- Nếu DB là hard prerequisite và startup thất bại, supervisor restart có rate limit, logs/alerts rõ và không retry bão.

**Không tạo vòng lặp kép**: service restart sau 10 giây nhưng JDBC library retry không giới hạn trong 15 phút, proxy gửi request trong lúc app chưa sẵn sàng và external script lại kill JVM sau 30 giây. Phải thiết kế budget của mỗi layer.

## 11. Docker Engine: restart policy chỉ là một phần của vận hành

Docker có chính sách restart cho container process. Các lựa chọn thường gặp:

| Chính sách | Khi nào được restart? | Giới hạn |
|---|---|---|
| `no` | Không tự restart | Lỗi để container stopped |
| `on-failure` | Container kết thúc với exit code không thành công | Có thể đặt số retry tối đa |
| `always` | Thường restart khi container dừng, với hành vi riêng khi operator stop/daemon khởi động | Không bảo đảm readiness hoặc hết lỗi |
| `unless-stopped` | Tương tự always nhưng tôn trọng trạng thái đã được stop qua một số lifecycle | Không giới hạn nguyên nhân gốc |

Hành vi chính xác của manual stop/daemon restart, cơ chế reset retry counters và điều kiện policy bắt đầu hoạt động phụ thuộc **Docker Engine/runtime version**. Không viết một runbook giả định restart count sẽ tồn tại mãi sau mọi lần container recreation.

### 11.1. Ví dụ restart có giới hạn

~~~bash
# Chỉ dùng trên Docker lab; ports bind loopback, giới hạn tài nguyên
docker run --name orders-lab \
  --restart=on-failure:3 \
  --memory=2g \
  --cpus=2 \
  --publish 127.0.0.1:8080:8080 \
  example/orders:1.4.2
~~~

Đây là **lệnh minh họa** cho một image lab đã có sẵn. Nó giới hạn số lần retry trong policy Docker Engine theo semantics của runtime; không cung cấp một alert/on-call tự động. Nếu app lỗi vì `application.yml` sai, cả ba lần chạy có thể lỗi giống hệt.

### 11.2. Dockerfile: dùng exec-form ENTRYPOINT

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY orders.jar /app/orders.jar
EXPOSE 8080
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/orders.jar"]
~~~

Mẫu đơn giản giả định application JAR, user và các đường dẫn read/write hoạt động trên image tương ứng. Khi JVM là process chính, Docker gửi signal tới process đó khi stop. **Không khởi động Java qua shell background hoặc `nohup`** vì có thể khiến SIGTERM không đến JVM hoặc Docker theo dõi sai process.

Nếu cần script wrapper:

~~~sh
#!/bin/sh
set -eu
exec java -jar /app/orders.jar
~~~

`exec` thay shell bằng Java process. Nếu container chứa nhiều processes, cần thiết kế init/reaping/signal forwarding (ví dụ init process được kiểm chứng), không coi PID 1 của một shell script tùy ý là tương đương JVM.

### 11.3. Docker run exit code không phải toàn bộ diagnosis

Một restart policy dựa trên exit code không biết:

- JVM có bị deadlock nhưng vẫn còn sống không?
- HTTP readiness có đạt không?
- Tomcat có trả 500 cho mọi request không?
- Redis/JDBC pool đang chậm đến mức nào?
- Proxy có đang route traffic vào container chưa sẵn sàng không?

Để xử lý các tình huống ấy cần health signals, ứng dụng phát metrics và/hoặc một orchestrator/monitoring có thể thực hiện action phù hợp. Đừng giả định restart policy tự phát hiện API lỗi.

## 12. Docker HEALTHCHECK không tự restart unhealthy container

Trong Dockerfile có thể định nghĩa:

~~~dockerfile
HEALTHCHECK --interval=15s --timeout=3s --start-period=60s \
  --retries=3 CMD /app/check-health
~~~

Ví dụ yêu cầu image có executable `/app/check-health`, do ứng dụng/image tự cung cấp; **Docker JRE image tối giản có thể không có curl hoặc wget**. Không copy `curl -f ...` vào HEALTHCHECK mà không xác minh executable tồn tại. Nếu health command trả status không thành công đủ lần, Docker thường đánh dấu **unhealthy**.

**Quan trọng:** Docker Engine thông thường **không tự restart container chỉ vì `HEALTHCHECK` chuyển sang unhealthy**. Chính sách `--restart=on-failure` phản ứng với **process exit**, không phải một label health status. Một orchestrator hoặc automation được thiết kế riêng có thể đưa ra hành động khác, nhưng không coi đó là hành vi mặc định của Docker Engine.

### 12.1. Health endpoint nên kiểm tra gì?

| Health signal | Phạm vi gợi ý | Hậu quả nếu failure |
|---|---|---|
| Startup completion | App đã bootstrap, server routes/probes sẵn sàng | Chưa đưa vào nhận traffic |
| Liveness | JVM/app vẫn có khả năng thực thi và tự hồi phục | Có thể cần restart **sau ngưỡng** |
| Readiness | Instance có thể phục vụ traffic được route tới nó | Tạm ngừng route traffic |
| Business SLA | Độ trễ/lỗi ở các routes quan trọng | Alert, điều tra, scale/rollback |

Một HEALTHCHECK duy nhất không tự tạo đủ bốn ý nghĩa. Nếu Docker deployment không có readiness routing, health status chỉ hữu ích khi một thành phần khác thực sự sử dụng nó.

### 12.2. Kiểm tra Docker restart history

Trong lab, có thể thu:

~~~bash
docker ps --all --no-trunc
docker inspect orders-lab
docker logs --timestamps orders-lab
docker events --since "2026-11-28T20:00:00+07:00"
~~~

Kiểm tra `.State.ExitCode`, `.State.OOMKilled`, `.RestartCount` và `.State.Health` khi có, nhưng **không đặt niềm tin tuyệt đối** vào chỉ một giá trị: container recreation tạo object mới, event retention có giới hạn và log driver có thể rotate. Dùng centralized logs/metrics nếu cần lịch sử xuyên nhiều lần triển khai.

## 13. Docker Compose và giới hạn của restart

Một Compose service minh họa:

~~~yaml
services:
  orders:
    image: example/orders:1.4.2
    restart: "on-failure:3"
    ports:
      - "127.0.0.1:8080:8080"
    mem_limit: 2g
    cpus: 2.0
    stop_grace_period: 60s
    environment:
      SERVER_PORT: "8080"
~~~

Cấu hình này áp cho Compose implementation/version tương thích, không có nghĩa Swarm `deploy.restart_policy` hoặc Kubernetes `restartPolicy` sẽ có cùng semantics. Hệ thống có thể có restart policy của service manager bên ngoài Compose; tránh **hai supervisors độc lập cùng cố phục hồi** bằng cách delete/recreate container.

### 13.1. depends_on không phải tự chữa database outage

Compose `depends_on` có thể giúp điều phối thứ tự khởi tạo; một số Compose versions hỗ trợ chờ `service_healthy` của dependency. Nhưng:

- Database có thể trở nên không khỏe **sau** khi ứng dụng bắt đầu.
- Startup order không bảo đảm transaction/migration hoặc schema đã sẵn sàng.
- `depends_on` không thay connection retry/backoff và runtime health monitoring.
- Restart policy của app không tự sửa database lỗi.

Tránh đặt một script chờ DB mãi không timeout, làm container không thoát cũng không ready, trong khi operator thấy nó chỉ đang “starting”.

### 13.2. Khi nào restart policy dừng?

`on-failure:3` có một budget retry ở Docker/Compose context phù hợp; `unless-stopped` thường không có budget tương đương. Với production cần SLO và canary/rollback, **container restart policy không thay thế** orchestrator, dashboard, alert và người trực.

### 13.3. Healthcheck và permission

Health command thường chạy trong container namespace và cần thiết kế độc lập, nhẹ, không làm I/O/database expensive trên mỗi lần probe. Đừng expose management endpoint ra Internet chỉ vì Docker cần truy cập: local command hoặc internal-only port/path là lựa chọn phù hợp khi được triển khai an toàn.

## 14. Cùng một failure ở nhiều lớp restart manager

Một cấu trúc có thể gồm:

~~~text
host systemd
  -> Docker daemon
      -> orders container
          -> JVM and embedded Tomcat
~~~

Nếu systemd có một service unit custom gọi `docker run` và cũng tự restart unit, trong khi Docker container có `--restart=always`, hai tầng có thể **tranh nhau tạo/xóa/restart** container. Kết quả là log khó đọc, không biết tầng nào thực sự đã chủ động phục hồi và dễ tạo vòng lặp.

Hướng tiếp cận:

1. Xác định **một chủ sở hữu orchestration** cho lifecycle của application container.
2. Để Docker restart policy quản lý container khi dùng Docker Engine trực tiếp; dùng systemd chủ yếu quản lý Docker daemon/services thích hợp, tránh wrapper tùy tiện trùng lặp.
3. Với Kubernetes, để kubelet/controllers quản lý Pod/container lifecycle; không thêm external script ở host để `docker restart` hoặc `kubectl delete pod` theo cron.
4. Đặt alerts dựa trên restart reasons, stability và end-user metrics ở lớp quan sát chung.

**Một cơ chế backup hiếm khi được thiết kế có thể hữu ích**, nhưng chỉ khi làm rõ ownership, idempotency và tránh conflicts. Không thêm watchdog “cứ không thấy HTTP 200 là kill” lên trên một liveness probe đã làm điều tương tự.

## 15. Tại sao auto-restart không thay thế rollback

Nếu image `orders:1.4.3` luôn crash vì keystore path sai, restart container 100 lần chỉ khởi động **cùng một image và cấu hình sai**. Rollback nghĩa là triển khai lại **version/config đã hoạt động**, có xem xét compatibility database schema, secrets, session serialization và traffic routing.

| Hành động | Thực sự thay đổi điều gì? |
|---|---|
| Restart process | Process state (heap, threads, caches) được tạo mới; image/config có thể giữ nguyên |
| Recreate container từ cùng image | Container object/filesystem layer/ports được tạo lại; image/config về cơ bản có thể giữ nguyên |
| Replace Pod theo Deployment | Pod identity/IP có thể đổi, template/image có thể vẫn giống |
| Roll back deployment | Thay artifact/config về revision trước nếu được lưu và được hỗ trợ |
| Fix root cause | Loại bỏ lỗi code/config/dependency/infra gây thất bại |

Nếu lỗi nằm trong database migration không tương thích, rollback app có thể không tự khôi phục schema. Nếu session store đã serialize dữ liệu mới, bản app cũ có thể không đọc được. Vì vậy **restart, rollback và recovery** là các quyết định tách biệt.

## 16. Kubernetes: Deployment, Pod và container restarts

Trong Kubernetes, **kubelet** quan sát và quản lý containers trên node theo `restartPolicy` của Pod; **Deployment/ReplicaSet** giữ số Pod replicas theo desired state và thực hiện rollouts. Không nhầm việc **restart container bên trong một Pod** với việc controller **tạo Pod mới**.

### 16.1. RestartPolicy theo workload type

| Workload | Policy thường được dùng | Ý nghĩa |
|---|---|---|
| Deployment/ReplicaSet (long-running Tomcat) | `Always` | Pod template cho controllers tương ứng dùng Always; kubelet có thể restart container |
| DaemonSet/StatefulSet | `Always` | Workloads dài hạn với controller semantics riêng |
| Job/CronJob | `OnFailure` hoặc `Never` tùy job | Job retry/backoffLimit/completions là cơ chế khác |
| Pod riêng lẻ | `Always`, `OnFailure` hoặc `Never` theo mục đích | Không có controller đảm bảo replica mới nếu Pod mất |

**Không đặt `restartPolicy: OnFailure` trong một Deployment rồi kỳ vọng Kubernetes nhận.** Deployment Pod templates yêu cầu Always theo quy tắc workload. Cũng đừng dùng `backoffLimit` của Job như thể đó là số lần restart tối đa trong Deployment.

### 16.2. CrashLoopBackOff là gì?

`CrashLoopBackOff` thường là **lý do ở trạng thái waiting** của một container sau khi nó nhiều lần start rồi thất bại; kubelet chờ theo backoff trước khi thử tiếp. Đây **không phải Pod phase** có tên CrashLoopBackOff và cũng không nhất thiết có nghĩa đã đạt một retry limit rồi ngừng hẳn.

Tốc độ và trần backoff chịu ảnh hưởng phiên bản kubelet, cấu hình/feature gates và chính sách cluster. Tránh hardcode “luôn chờ đúng 10, 20, 40, ... 300 giây”; các bản Kubernetes mới có tùy chọn thay đổi cơ chế backoff. Điều quan trọng là **restart count, last terminated reason, event timestamps và nguyên nhân đầu tiên**.

### 16.3. Readiness và Deployment controllers

Một Pod chưa Ready thường không được dùng làm endpoint phục vụ traffic thông thường qua Service có readiness gating, nhưng controller không tự suy “chưa ready thì phải restart Java”. Một Deployment có rollout hỏng có thể hết `progressDeadlineSeconds` và báo điều kiện `Progressing=False` với lý do thích hợp — **Deployment controller không tự rollback mọi lỗi**. Quy trình CI/CD/operator cần xử lý trạng thái rollout thất bại.

## 17. Kubernetes probes: startup, liveness và readiness

Đây là ba tín hiệu có **ý nghĩa khác nhau**, không phải ba endpoint trùng nội dung:

| Probe | Hỏi điều gì? | Hậu quả khi thất bại đủ ngưỡng |
|---|---|---|
| **startupProbe** | Ứng dụng đã khởi động đủ để bắt đầu health supervision chưa? | Kubelet có thể restart container |
| **livenessProbe** | Container/app có còn có khả năng vận hành/tự tiến triển không? | Kubelet có thể restart container |
| **readinessProbe** | Có nên đưa instance vào routing traffic lúc này không? | Pod chuyển không Ready; **không tự restart container** |

Nếu có `startupProbe`, Kubernetes trì hoãn liveness/readiness probes cho tới khi startup probe thành công theo cơ chế tương ứng. Điều này tránh tình trạng Tomcat phải compile JSP, scan classpath, load WAR hoặc thực hiện startup tasks trong 90 giây nhưng bị liveness kill sau 15 giây.

### 17.1. Ví dụ Spring Boot Actuator health probes

Một ứng dụng Spring Boot Servlet dùng Actuator có thể cấu hình:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

Trong nhiều Spring Boot versions, probe endpoints thường ở `/actuator/health/liveness` và `/actuator/health/readiness` khi được bật. Nếu có `server.servlet.context-path`, `management.server.port` hoặc custom Actuator base-path, **URL phải được kiểm tra trên đúng listener thực**.

Nếu management port khác application port, management server có thể vẫn trả OK khi main Connector/app routes đã gặp sự cố; cân nhắc hỗ trợ **additional probe paths trên main port** (khi version có tính năng phù hợp), và test bảo mật/exposure.

### 17.2. Ví dụ Deployment tối thiểu

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 2
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders
          image: registry.example.test/orders:1.4.2
          ports:
            - containerPort: 8080
              name: http
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
~~~

**Lưu ý quan trọng về manifest:**

- Chỉ là ví dụ staging với app Context ở `/`, Actuator dependency và probes **đã xác minh hoạt động**; không copy nếu app có `/orders` prefix.
- `containerPort: 8080` là metadata/mapping của container, **không tự đổi `server.port`** trong JVM.
- Startup budget gần đúng từ `failureThreshold × periodSeconds`, nhưng timing thực còn phụ thuộc start, timeout và kubelet scheduling; đừng coi là deadline tuyệt đối từng mili giây.
- Liveness không nên gọi database trên mỗi probe và restart JVM vì DB outage ngắn.
- `limits.memory=2Gi` không phải JVM `-Xmx=2Gi`: cần non-heap/native/threads headroom.
- `replicas:2` và `maxUnavailable:0` không đảm bảo availability nếu cả hai replicas cùng phụ thuộc một DB lỗi hoặc cùng dùng config/image sai.
- Đây chưa bao gồm Service, Ingress, SecurityContext, network policy, TLS/secrets, autoscaling hay session store; không phải production manifest hoàn chỉnh.

### 17.3. Khi nào readiness cần kiểm tra database?

Nếu **mọi route** đều không thể hoạt động khi DB mất, readiness có thể phản ánh điều đó. Nhưng nếu readiness fail trên **toàn bộ replicas** khiến Service không còn endpoints, outage vẫn xảy ra — chỉ được thể hiện rõ ở routing layer. Nếu app có chức năng read-only/degraded mode có ích, readiness nên tương ứng với contract của traffic mà load balancer sẽ gửi.

Không tự thêm mọi Redis/DB/broker/network dependency vào liveness; một dependency outage không biến JVM thành deadlock. Tránh liveness probe thực hiện query nặng vì chính probes có thể làm tải tăng khi service xấu.

### 17.4. HTTP success của probe không phải business SLO

`HTTP 200 /actuator/health/liveness` nói liveness endpoint hoạt động, **không đo p99 của `/orders/checkout`**. Luôn có monitoring request rate, error rate, tail latency, CPU/GC, thread saturation và JDBC pool. Một process có liveness true nhưng mọi checkout trả 500 vẫn là incident.

## 18. Thiết kế probe để tránh restart loop giả

Một lỗi phổ biến: Tomcat cần khoảng 90 giây warm-up nhưng liveness probe bắt đầu ngay và fail 3 lần trong 20 giây. JVM bị kill trước khi kịp ready, khiến restart mãi mãi.

### 18.1. Dùng startupProbe thay vì chỉ tăng initialDelay

`startupProbe` cho một budget startup có thể quan sát; khi thành công, liveness mới bắt đầu bảo vệ runtime. Không đặt liveness khắt khe quá sớm rồi cố giải quyết bằng cách tăng `initialDelaySeconds` vô hạn — như thế một process deadlock sớm có thể không được phát hiện trong thời gian dài.

### 18.2. Chọn timeout/failureThreshold theo dữ liệu

Ví dụ probe liveness:

~~~yaml
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  timeoutSeconds: 2
  periodSeconds: 10
  failureThreshold: 3
~~~

Với 2 giây timeout và 3 failures, probe cần thất bại nhiều lần trước khi restart, nhưng **không thể dùng phép cộng máy móc** để bảo đảm restart đúng 30 giây. Kubelet scheduling, timeout, thresholds và grace period đều ảnh hưởng. Đo thực tế trong staging khi load cao, JVM GC pause hoặc CPU throttling.

### 18.3. Probe không được gây thêm nghẽn

Đừng dùng endpoint cần:

- Query SQL lớn hay giữ lock DB.
- Gọi nhiều dịch vụ bên ngoài theo chuỗi.
- Tạo `HttpSession` mới mỗi lần.
- Cấp phát object lớn hoặc làm full cache warm-up.
- Ghi access log quá chi tiết với tokens hoặc secrets.

Nếu probe tự tạo session hoặc connection pool wait, nó có thể **gây hại trong chính tình huống tải cao** mà nó định phát hiện.

### 18.4. Phân biệt liveness và readiness trong code

Ví dụ một `readiness` indicator có thể đánh dấu app chưa sẵn sàng khi đang chuẩn bị shutdown/rollout, nhưng `liveness` vẫn true trong giai đoạn drain. Nếu ứng dụng biết mình không thể tự hồi phục mà không restart (ví dụ deadlock đã xác nhận), liveness có thể chuyển false hoặc process tự thoát **theo một quy trình có bằng chứng**. Đừng dùng “DB Ping failed” làm liveness policy nếu không chứng minh restart phục hồi được.

## 19. Kubernetes CrashLoopBackOff: tìm lỗi gốc trước lần restart mới

Giả sử operator thấy:

~~~text
NAME                    READY   STATUS             RESTARTS
orders-7d8c4b5f9-x1   0/1     CrashLoopBackOff   12
~~~

Đây chỉ là ví dụ display của `kubectl get pods`, không cung cấp root cause. Cần xem **container đã bị kết thúc như thế nào** và **log của lần chạy trước**, không chỉ dòng STATUS.

### 19.1. Chuỗi lệnh điều tra

Trong namespace/staging có quyền, thay placeholders bằng tên thật:

~~~bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod -n <namespace> <pod-name>

# Log container hiện tại (nếu đang chạy)
kubectl logs -n <namespace> <pod-name> -c orders --timestamps

# Log instance trước của cùng container trong Pod (nếu còn)
kubectl logs -n <namespace> <pod-name> -c orders --previous --timestamps

# Sự kiện trong namespace
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
~~~

Đừng copy nguyên văn kết quả `kubectl describe` hoặc logs có secret/token, database URL, session cookies vào kênh công khai. Thu logs vào hệ thống lưu trữ có retention/access policy phù hợp.

### 19.2. Những trường phải tìm

Trong `containerStatuses`:

- `restartCount`: số lần restart của container theo trạng thái Pod hiện tại.
- `state.waiting.reason`: lý do chờ, ví dụ CrashLoopBackOff.
- `lastState.terminated.reason`: lý do kết thúc của lần trước khi có.
- `lastState.terminated.exitCode`: code lúc container kết thúc.
- `lastState.terminated.startedAt/finishedAt`: timeline restart.

Events có thể cung cấp `BackOff`, `Killing`, probe failures, `FailedMount`, image pull errors hoặc scheduling problems. **ImagePullBackOff/ErrImagePull khác CrashLoopBackOff**: image chưa chạy được vì pull/auth/network không phải Java application khởi động rồi chết.

### 19.3. “--previous” cũng có giới hạn

`kubectl logs --previous` thường lấy log của instance trước của **cùng container trong cùng Pod**, nếu log còn được kubelet/runtime giữ. Nếu Pod đã bị Deployment thay bằng Pod có tên/UID mới, logs của Pod cũ có thể không còn truy cập được theo tên hiện tại. Log rotation, node eviction/reboot, retention và runtime cũng giới hạn khả năng khôi phục.

Vì thế production cần centralized logs **ngoài container lifecycle**, thu stdout/stderr với timestamp, instance/Pod UID, image digest, release version và correlation ID (không chứa session ID).

### 19.4. Lưu trạng thái thay vì chỉ đếm restarts

Ví dụ ghi một incident record:

~~~text
Incident window: 2026-11-28 20:00–20:15 +07
Workload: deployment/orders, namespace staging
Pod UID: (read from Pod metadata)
Container: orders
Image digest: (read from actual workload)
Last terminated reason: OOMKilled
Exit code: 137
Restarts observed: 12
Evidence: container memory usage crossed limit before kill
Hypothesis: native/heap memory pressure; investigate allocation and limits
~~~

Đây là **format ví dụ**, không khẳng định có incident thật. Với production, kiểm chứng từng trường từ nguồn liên quan thay vì suy image version/UID từ một screenshot.

## 20. Kubernetes termination: graceful không chỉ là SIGTERM

Trong Pod bị delete/rollout:

~~~mermaid
sequenceDiagram
    participant K as Kubernetes control plane
    participant P as Pod / kubelet
    participant L as Service routing / ingress
    participant J as JVM / Tomcat
    K->>P: Pod deletion begins, grace window starts
    P->>L: Endpoint becomes terminating / not ready
    Note over L,P: Endpoint propagation is not instantaneous
    P->>J: preStop hook (if configured)
    P->>J: SIGTERM (after hook or according to runtime lifecycle)
    J->>J: Stop accepting new work / close contexts
    J->>J: Finish bounded in-flight requests
    J-->>P: Process exits
    Note over P,J: If deadline expires, force termination may occur
~~~

Đây là trình tự minh họa: implementation của endpoint conditions, preStop, runtime signal delivery và sidecars thay đổi theo Kubernetes version/configuration. **Không mặc định Service/Ingress ngừng route ngay lập tức** khi Pod bắt đầu terminating.

### 20.1. terminationGracePeriodSeconds là budget chung

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
~~~

Thời gian grace thường bắt đầu khi termination process bắt đầu, bao gồm cả **preStop hook** nếu có, không phải “60 giây chờ thêm sau preStop”. Nếu preStop mất 45 giây và graceful JVM cần 30 giây, budget có thể không đủ. Kubelet có thể force-kill sau deadline theo policy.

### 20.2. preStop không phải một sleep thần kỳ

Một số hệ thống dùng:

~~~yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 5"]
~~~

Đây chỉ là **ví dụ minh họa cơ chế**, có nhiều giới hạn: image có thể không có `/bin/sh`/`sleep`, preStop ăn vào grace budget, sleep cố định không xác minh ingress đã drain, và nếu mọi replicas cùng dùng sleep giống nhau có thể kéo dài rollout. Ưu tiên **readiness/draining có kiểm chứng** và chỉ dùng delay khi đã có bằng chứng propagation cần thêm khoảng đệm.

### 20.3. JVM SIGTERM và Tomcat shutdown

Với embedded Spring Boot có graceful shutdown hỗ trợ:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Kết hợp grace của Pod đủ dài, timeouts của proxy/DB và số connections/request in-flight. Với Tomcat standalone qua `catalina.sh run`, kiểm chứng JVM nhận signal và webapp Context listeners/executors được dừng; không giả định mọi script wrapper chuyển signal đúng.

Nếu Spring Boot chưa ready lúc SIGTERM, app có thể vẫn đang mở DB migration hoặc startup tasks. Cần test startup interruption, graceful stop khi request đang chạy và các background jobs không gây duplicate writes.

### 20.4. Readiness=false khi drain

Trước khi JVM đóng Connector, application/orchestrator có thể thể hiện trạng thái không Ready để Service dừng chọn instance. Tuy nhiên, network/LB endpoint updates không đến ngay và existing connections vẫn có thể còn. Sử dụng **timeouts + draining + graceful termination** đồng bộ; không chỉ đổi readiness rồi kill process ngay.

### 20.5. Termination không giống unexpected crash

Trong rollout bình thường, việc Pod bị terminate và container exit không nhất thiết là sự cố. Hệ thống alert phải phân biệt:

- User-triggered rollout, node drain, scale down.
- Liveness-triggered restart, OOMKilled.
- Pod eviction hoặc node failure.
- Unexpected JVM exit do config/application lỗi.

Nếu mọi rollout đều tạo “critical crash” alerts, người trực sẽ mất lòng tin vào hệ thống cảnh báo.

## 21. Deployment rollout, readiness và rollback

Với Deployment, `RollingUpdate`, `maxSurge`, `maxUnavailable` và readiness ảnh hưởng cách replicas được thay trong release. Ví dụ hai replicas, `maxSurge: 1`, `maxUnavailable: 0` cho phép thêm một Pod mới và cố giữ replicas khả dụng theo controller semantics, nhưng không bảo đảm zero downtime khi node/DB/shared dependency đang lỗi.

### 21.1. Release mới lỗi thì restart policy làm gì?

Giả sử version `1.4.3` có config sai và luôn exit code 1:

~~~text
Existing Pods: orders:1.4.2 -> Ready
New Pod:       orders:1.4.3 -> CrashLoopBackOff
~~~

Kubelet retry **cùng image 1.4.3**. Deployment có thể chờ readiness, rồi báo rollout không progress. **Nó không tự chọn version 1.4.2 để rollback chỉ vì container crash**. CI/CD/operator phải phát hiện failure và quyết định rollback hoặc sửa config.

### 21.2. Theo dõi rollout an toàn

~~~bash
kubectl rollout status deployment/orders -n <namespace>
kubectl rollout history deployment/orders -n <namespace>
kubectl describe deployment orders -n <namespace>
~~~

Trong một incident thật, có thể sử dụng `kubectl rollout undo` theo playbook được phê duyệt, **sau khi xác nhận revision, data/schema compatibility và blast radius**. Không tự rollback một migration không tương thích mà chưa kiểm tra database/session store.

### 21.3. progressDeadlineSeconds không tự sửa sự cố

`progressDeadlineSeconds` giúp báo rollout chưa tiến triển trong budget theo Deployment controller, không phải “sau 600 giây hệ thống tự rollback một cách an toàn”. Thiết kế CI/CD cần quan sát command/status, phát alert, đóng băng rollout và thực hiện decision có người hoặc policy được kiểm chứng.

### 21.4. PodDisruptionBudget và node availability

`PodDisruptionBudget` có thể giúp giới hạn **voluntary disruptions** như một số node drain operations. Nó không bảo vệ khỏi mọi node crash, OOM, liveness kill hoặc ứng dụng tự exit, và không thay proper readiness/graceful shutdown.

Nếu toàn bộ replicas đều fail readiness do DB outage, PDB không “chữa” DB. Nếu `maxUnavailable: 0` nhưng cluster không đủ resources để schedule Pod mới, rollout có thể bị kẹt; phải giám sát scheduler events/resources.

## 22. Kubernetes restarts không phải hệ thống đo lường toàn diện

Một metric kiểu:

~~~text
kube_pod_container_status_restarts_total{namespace="prod",container="orders"}
~~~

có thể hữu ích nếu cluster có kube-state-metrics/Prometheus phù hợp. Nhưng tên, labels và xuất hiện của metric tùy exporter phiên bản; **không assume time-series counter tồn tại mãi** khi Pod bị xóa/tạo mới.

Giám sát tối thiểu:

| Tín hiệu | Ý nghĩa | Nguồn có thể dùng |
|---|---|---|
| Restarts theo container và window | Detect burst/crash loop | kube-state-metrics hoặc platform |
| Last termination reason/code | Phân biệt OOMKilled, Error, Completed, signal | Pod status/events |
| Ready replicas vs desired | Khả năng phục vụ hiện tại | Deployment/Service/Pod conditions |
| Probe failures | Liveness/readiness/startup có sai hoặc app thật lỗi? | Kubelet events/probe metrics |
| Rollout progress | Release đang tiến triển hay stalled | Deployment conditions/CI |
| Request errors/p95/p99 | Tác động người dùng | Ingress + application metrics |
| JVM heap/GC/native memory | OOM và memory pressure | Micrometer/JMX/OS/cgroup |
| Crash fingerprint | Cùng exception/config line lặp? | Centralized logs/traces |
| Stability after restart | Có phục hồi bền không? | Uptime, error window, readiness duration |

### 22.1. Không dùng tổng restart count thay availability SLO

Một service có 0 restarts nhưng error rate 100% **không khỏe**. Một service có 1 planned rolling restart và user error rate 0% **có thể đang bình thường**. Alert nên kết hợp crash frequency/reason và **end-user impact**.

### 22.2. Đừng chỉ nhìn hiện tại

Nếu Pod bị controller recreate, `restartCount` của Pod mới có thể là 0. Một dashboard chỉ hiển thị current Pod counters sẽ bỏ lỡ sự cố của Pod cũ. Dùng time-window history, deployment revision, image digest và centralized event/log storage.

### 22.3. Phát hiện vòng lặp dù service đang Ready thoáng qua

Một process có thể đạt Ready trong 10 giây rồi crash 30 giây một lần. Dashboard chụp snapshot đôi lúc vẫn thấy green. Alert nên xem số lần restart trong khoảng, mean time between failures, uptime distribution và tỉ lệ requests bị lỗi trong khoảng chuyển trạng thái.

## 23. Tomcat standalone: một WAR lỗi không luôn làm JVM exit

Tomcat độc lập có thể phục vụ **nhiều WARs trong một JVM**. Nếu ứng dụng `orders.war` khởi tạo ServletContextListener lỗi và Context không start, Tomcat Server/Connector vẫn có thể đang chạy và các Contexts khác vẫn phục vụ bình thường.

~~~text
One Tomcat JVM
  Connector :8080      -> accepting TCP requests
  Context /catalog     -> running
  Context /orders      -> failed to start
  Context /reports     -> running
~~~

Một supervisor dựa vào **process exit** sẽ không làm gì nếu JVM vẫn chạy; một liveness probe kiểm tra `/` hoặc TCP port có thể trả success, trong khi `/orders` hoàn toàn không hoạt động.

### 23.1. Khả năng quan sát ở cấp web application

- Theo dõi startup logs/`LifecycleException` và trạng thái Context.
- Kiểm tra HTTP route/readiness của **đúng app**.
- Nếu có JMX/Manager phù hợp, dùng metrics/Context states theo chính sách bảo mật.
- Phân biệt 404 do Context chưa deploy với 404 do route không tồn tại.
- Kiểm tra lỗi JDBC/JNDI/ClassLoader/Servlet API ở đúng WAR.

**Đừng vội restart cả JVM chỉ để chữa một Context không deploy được.** Nếu nguyên nhân là WAR/config sai, restart lại sẽ không làm Context thành công, còn gây mất traffic cho các WARs khác. Sửa artifact/Context resource hoặc rollback deployment trước.

### 23.2. WAR redeploy lặp khác process crash loop

Một automation có thể liên tục undeploy/deploy một WAR khi health route lỗi, dù Tomcat process chưa từng exit. Vòng lặp này có thể làm:

- Classloader, metaspace và ThreadLocal/resource leaks tích lũy.
- Background tasks bị khởi động lại/chồng lặp.
- JSP/annotation scanning tăng CPU và startup time.
- Connections/sessions bị gián đoạn.

Đây cũng là **restart/redeploy loop cần kiểm soát**, dù `NRestarts` của systemd hoặc Kubernetes container restart count bằng 0. Cần log một deployment attempt ID và giới hạn số lần tự động redeploy.

### 23.3. Embedded Tomcat: application startup failure

Trong Spring Boot embedded Tomcat, một lỗi Spring ApplicationContext, bind port, Bean initialization, JNDI resource hoặc TLS keystore có thể khiến **cả JVM thoát** trước khi ready. Điều đó khác với một WAR riêng thất bại trong multi-WAR standalone; phải chọn policy theo **blast radius**.

## 24. Những lỗi gốc khiến Tomcat chết hoặc không ready

| Dấu hiệu log/event | Nguyên nhân khả dĩ | Restart có ích không? |
|---|---|---|
| `BindException: Address already in use` | Cổng đã bị process khác bind | Không cho tới khi sửa conflict |
| `FileNotFoundException` ở keystore | Thiếu volume/secret/path hoặc permission | Không nếu manifest sai cố định |
| `UnrecoverableKeyException` / SSL setup failure | Password/key/certificate config sai | Không; cần secret/cert fix |
| `ClassNotFoundException` / `NoClassDefFoundError` | Build, classloader, incompatible dependencies | Thường không; rebuild/rollback |
| `NoSuchMethodError` | Xung đột phiên bản JAR/Servlet API | Không; đồng bộ dependencies |
| `CannotGetJdbcConnectionException` lúc startup | DB chưa sẵn sàng, secret sai, exhausted connections | Có thể transient, cần phân loại |
| `OutOfMemoryError: Java heap space` | Leak, oversized live set, heap quá thấp | Restart chỉ tạm; phải sửa leak/sizing |
| `OutOfMemoryError: Metaspace` | Classloader leak/metadata pressure | Có thể che leak sau redeploy |
| `unable to create native thread` | Native memory/thread limits | Restart không sửa concurrency explosion |
| Container `OOMKilled` | Vượt cgroup/OS memory limit | Thường tái phát nếu tải/config không đổi |
| `Killed`/exit 137 | Có thể do SIGKILL hoặc OOM | Cần xác minh reason/event |
| Exit 143 | Thường tương ứng kết thúc bởi SIGTERM theo convention | Có thể là stop/rollout bình thường |
| Probe failure `connection refused` | App chưa bind, port/path sai, process đã exit | Phân biệt startup vs runtime |
| Probe failure `HTTP 503` | App tự báo unavailable/readiness=false | Readiness khác liveness |
| No deployment progress | Replica mới không Ready, scheduling/capacity | Rollback/sửa config, không chỉ restart |

### 24.1. Exit code 137, 143 có ý nghĩa gì?

Trên nhiều shell/container runtimes, người ta gặp quy ước `128 + signal number`: 137 thường liên quan `SIGKILL (9)`, 143 thường liên quan `SIGTERM (15)`. Nhưng **một exit code không chứng minh nguyên nhân cuối cùng**. Đối với 137, phải xác minh container/Pod `OOMKilled`, kernel OOM events hoặc operator kill. Với 143, xem deployment/stop events, termination grace và application logs.

### 24.2. Error liên quan file/secret phải được sửa ở nguồn

Lỗi thiếu `/run/secrets/server.p12` không biến mất vì container được restart; cần kiểm tra Secret/volume binding, certificate validity, filesystem permissions, config properties và image version. Khi sửa source config, rollout lại theo readiness/canary; đừng tăng restart frequency.

### 24.3. Lỗi DB connection phải phân biệt timing

Nếu DB chỉ mất 5 giây trong lúc application bootstrap, startup retry có bounded backoff có thể hợp lý. Nếu credentials bị rotate sai khiến mọi kết nối trả authentication error, vô hạn restart sẽ chỉ gửi lại mật khẩu sai. Đọc SQLState/driver error và DB server metrics; bảo vệ secrets trong logs.

## 25. Java OutOfMemoryError và OOMKilled: hai đường chẩn đoán

### 25.1. Java heap OOM

JVM có thể ném:

~~~text
java.lang.OutOfMemoryError: Java heap space
~~~

Một số Java OOME không làm process exit ngay; ứng dụng có thể tiếp tục trong trạng thái suy giảm hoặc thất bại liên tiếp. Với service không thể phục hồi sau OOM, có thể cân nhắc option JVM (khi JDK hỗ trợ):

~~~text
-XX:+ExitOnOutOfMemoryError
~~~

Tùy JDK/GC, option này có thể yêu cầu JVM kết thúc khi Java OOME xảy ra, giúp supervisor thấy failure và khởi tạo lại process mới. Nhưng **không sửa memory leak**, và restart vô hạn sẽ xóa bằng chứng sau mỗi lần crash nếu không có logging/diagnostics an toàn.

### 25.2. Heap dumps: chỉ khi có quy trình bảo mật

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/diagnostics
~~~

Điều kiện:

- Có đủ disk capacity, file permissions, retention/access control, encryption khi phù hợp.
- Biết heap dump chứa session data, secrets, request payloads, credentials.
- Không để heap dump/GC log nằm trong webroot hoặc volume public.
- Không tạo hàng loạt dump không giới hạn trong crash loop gây disk-full mới.

Nếu OS/cgroup kill JVM đột ngột do memory limit, **JVM có thể không kịp tạo heap dump**; phải giữ container/OOM events và metrics trước khi kill.

### 25.3. Container OOMKilled khác Java OOME

Tomcat process dùng heap **và** metaspace, direct buffers, code cache, thread stacks, JNI/native memory. Với container memory limit 2 GiB nhưng `-Xmx=1.9g`, native headroom có thể không đủ. Kubelet/Docker có thể báo OOMKilled trước khi Java heap đạt giới hạn.

Kiểm tra:

- Process RSS/container memory usage trước kill.
- Java heap used/committed/max và GC pauses.
- Thread count/stack memory, direct buffers, metaspace.
- JVM flags, cgroup quota/limit và container restart events.
- Native Memory Tracking (nếu đã bật) hoặc OS profiling được phép.

Không tăng `-Xmx` khi lý do là container OOMKilled vì **native memory**; việc đó có thể làm chết nhanh hơn. Kế hoạch sizing phải giữ margin cho toàn process.

### 25.4. CPU throttling có thể tạo “health failure” giả

Một Tomcat bị CPU cgroup throttling nặng hoặc GC pauses dài có thể không trả liveness HTTP trong `timeoutSeconds=1`, rồi kubelet restart; warm-up mới lại tăng CPU và vòng lặp tiếp tục. Cần đo CPU quota, throttling, GC, Tomcat busy threads và probe timeout trước khi kết luận JVM deadlock.

Tuning phải dựa trên CPU/memory budget và SLO, không đơn thuần tăng `failureThreshold` vô hạn để che quá tải.

## 26. Shutdown đúng để tránh phải restart tiếp

Restart an toàn bắt đầu từ **cách dừng lần chạy trước**. Nếu JVM bị cưỡng bức dừng khi còn giao dịch dở dang, lần chạy mới có thể phải phục hồi dữ liệu hoặc gặp lock/corruption do cơ chế nghiệp vụ.

### 26.1. Những tài nguyên cần dừng có thứ tự

| Thành phần | Việc cần làm | Rủi ro nếu bỏ qua |
|---|---|---|
| HTTP Connector | Dừng nhận requests mới/drain nếu hỗ trợ | Client 502/503/connection reset |
| In-flight requests | Cho hoàn tất trong budget | Side effects không xác định |
| ServletContextListener | Cleanup owned resources | Thread/ClassLoader leak khi redeploy |
| ScheduledExecutorService | Shutdown, await, interrupt có kiểm soát | Task chạy trùng sau restart |
| JDBC DataSource pool | Đóng connections khi owner lifecycle stop | DB connection churn/leak |
| HTTP client pools | Release connections và resources | Native/socket leaks |
| Message consumers | Stop nhận message mới, xử lý ack/nack phù hợp | Duplicate/lost processing |
| Session store | Flush/cancel theo consistency contract | Logout/giỏ hàng mất state |
| Logging/tracing | Flush bounded, hạn chế làm treo stop | Mất bằng chứng sự cố |

### 26.2. Ví dụ listener cleanup

~~~java
package com.example.orders.lifecycle;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public final class BackgroundWorkLifecycle
        implements ServletContextListener {
    private ScheduledExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newSingleThreadScheduledExecutor();
        // Register periodic tasks only if the application owns them.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (executor == null) {
            return;
        }
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException exception) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Ví dụ áp cho Jakarta Servlet version phù hợp và chỉ là mẫu lifecycle. **Không shutdown các shared Tomcat executors hoặc JNDI DataSource do container sở hữu**. Trong Spring Boot, nếu resource được quản lý là một Bean, có thể dùng `@PreDestroy`, `DisposableBean` hoặc lifecycle API của framework, tránh double-close.

### 26.3. Không bảo đảm exactly-once bằng restart policy

Nếu một request đã ghi đơn hàng vào DB nhưng response bị mất khi JVM restart, client có thể retry và tạo đơn hàng thứ hai. Cần **idempotency keys, transaction boundaries, deduplication** hoặc quy trình reconciliation. Restart không cung cấp exactly-once delivery cho HTTP, queue messages hoặc scheduled jobs.

### 26.4. Các background jobs trong nhiều replicas

Khi Deployment chạy ba replicas, mỗi Tomcat có thể khởi chạy một scheduler riêng. Nếu task đáng lẽ chỉ có một worker chạy, cần leader election, external scheduler hoặc distributed lock có lease/fencing đúng; không nghĩ rằng restart policy đảm bảo “chỉ một cron task”.

## 27. Giữ bằng chứng của lần crash đầu tiên

**Lỗi đầu tiên thường có giá trị chẩn đoán lớn hơn lỗi thứ 30.** Khi process restart liên tục, nhiều sự kiện thứ cấp xuất hiện: pool timeout do upstream bị dồn tải, socket reset, duplicate startup migration, disk đầy vì logs/dumps. Cần lưu bằng chứng đủ sớm để không nhầm hậu quả thành nguyên nhân.

### 27.1. Các trường sự kiện tối thiểu

| Dữ liệu | Mục đích | Lưu ý |
|---|---|---|
| Service/deployment name | Xác định workload | Không dùng username thay service |
| Host/node, Pod UID, container ID | Gắn restart vào instance thực | Identity thay khi recreate |
| Image digest / JAR build version | Biết code/config nào đang chạy | Tag có thể mutable |
| Process start/end timestamps | Tính uptime, diễn tiến | Đồng bộ timezone/clock |
| Exit status, signal, reason | Phân biệt failure types | Không suy duy nhất từ 137/143 |
| Restart source | systemd/Docker/kubelet/operator | Tìm ai đã quyết định restart |
| First error/exception signature | Tìm nguyên nhân lặp | Không ghi credentials/messages nhạy cảm |
| Resource metrics trước exit | CPU, RSS, heap, OOM, disk | Cần exporter ngoài process |
| Probe failures | Timeout/status và path probe | Tách liveness/readiness |
| Release/deploy event | Phân biệt regression/rollout | Không phải mọi tương quan là nhân quả |
| User impact | Error rate, p99, số requests fail | Quan trọng hơn chỉ “up” hay “down” |

### 27.2. Logs bên ngoài vòng đời process

Ưu tiên truyền stdout/stderr tới journald hoặc container log collector được quản lý. Trong Kubernetes, giữ logs/events tập trung với labels/metadata đủ để tìm **Pod cũ sau rollout**. Nếu log retention chỉ có một container instance, `kubectl logs --previous` sẽ không đảm bảo chẩn đoán sau nhiều vòng restart/recreation.

Các logs phải có timestamp và mức độ:

~~~text
2026-11-28T13:01:00Z INFO  service=orders version=1.4.3 starting
2026-11-28T13:01:02Z ERROR service=orders failure=TLS_KEYSTORE_MISSING
2026-11-28T13:01:03Z WARN  service=orders terminating, startup unsuccessful
~~~

Đây là format minh họa. Không ghi keystore password, secret value, raw DB URL có credential hay session cookies. Nếu log format hiện tại chưa structured, vẫn cần đảm bảo **giữ lần exception đầu tiên** và phần cause chain.

### 27.3. JVM fatal error và GC logs

Trên HotSpot/JDK tương thích, có thể cân nhắc:

~~~text
-XX:ErrorFile=/secure/diagnostics/hs_err_pid%p.log
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

`-Xlog` là cú pháp JDK 9+; JDK 8 dùng cơ chế GC logging khác. `hs_err_pid` thường phục vụ JVM native fatal errors, **không phải mọi Java exception**; `ErrorFile` cũng không bảo đảm được ghi trước OS SIGKILL. Dùng writable volume/retention có hạn, quyền file chặt và tránh làm disk đầy trong crash loop.

### 27.4. JFR/heap dump và tính nhạy cảm

Java Flight Recorder có thể giúp phân tích CPU/allocation/GC/thread behavior trước crash nếu recording đã được bật và còn dữ liệu; heap dump có thể giúp tìm retained objects trong Java OOME. **Không mặc định chạy full heap dump cho mỗi restart**: quá nhiều dump có thể làm cạn disk, tăng downtime và chứa PII/secrets.

Nếu cần JFR:

~~~bash
jcmd <PID> JFR.check
jcmd <PID> JFR.start name=incident settings=default duration=120s \
  filename=/secure/diagnostics/orders-incident.jfr
~~~

Chỉ dùng khi process còn chạy, có quyền attach và thu trong cửa sổ được phép. `settings=default`/`profile`, event availability và overhead phụ thuộc JDK; container bị OOMKilled có thể không kịp flush recording. Không xuất artifacts này ra hệ thống không được cấp quyền.

### 27.5. Không xóa dấu vết khi phục hồi

Các thao tác như `docker rm`, `kubectl delete pod`, `systemctl reset-failed`, xóa persistent volumes hoặc xoay log thủ công có thể làm mất metadata hiện tại. Khi SLO nguy cấp phải phục hồi trước, nhưng **trước thay đổi** nếu an toàn nên lưu tối thiểu image digest, Pod UID, last terminated state, events, logs và metrics snapshot trong hệ thống được bảo vệ.

## 28. Restart counters, cảnh báo và điều kiện dừng

Một hệ thống cần biết **không chỉ lần crash**, mà cả số lần, tốc độ lặp, cùng fingerprint và **dịch vụ có phục hồi bền vững không**.

### 28.1. Ví dụ policy quan sát

| Tín hiệu | Cách phản ứng gợi ý |
|---|---|
| 1 restart bất thường nhưng phục hồi ổn | Ghi event, theo dõi các lần sau |
| 3 restarts trong 10 phút | Alert warning, điều tra lỗi đầu tiên |
| 5 restarts trong 5 phút + 0 Ready replicas | Critical page, freeze rollout/rollback decision |
| Start-limit-hit ở systemd | Service failed, cần can thiệp sau diagnosis |
| CrashLoopBackOff kéo dài | Kubelet đang backoff; alert và điều tra |
| OOMKilled lặp nhiều lần | Ưu tiên memory incident, tài nguyên/heap/live-set |
| Probe-kill lặp, CPU throttling cao | Kiểm tra health budget và CPU capacity |
| Readiness fail do DB outage, JVM sống | Điều tra dependency; không kill mọi JVM |
| Restart tăng nhưng p99/5xx vẫn xấu | Không đánh dấu recovered |

Các con số là **ví dụ thiết kế rule**, cần điều chỉnh theo RTO/RPO/SLO, replica count, workload startup time, business criticality và mức độ chấp nhận failover. Không đợi đúng 5 restarts nếu một lần OOMKilled đã làm mất dữ liệu quan trọng.

### 28.2. Một alert Prometheus minh họa

Nếu kube-state-metrics cung cấp metric phù hợp:

~~~promql
increase(kube_pod_container_status_restarts_total{
  namespace="prod", container="orders"
}[10m]) >= 3
~~~

Expression minh họa cho **từng series Pod/container**, không phải alert rule hoàn chỉnh. Khi Pod được recreate, time series mới có thể reset/mất history; production alert cần aggregate, labels ổn định, replica routing và bổ sung Ready replicas/Deployment conditions. Không dùng query này một mình để tuyên bố toàn bộ service down.

### 28.3. Lập fingerprint tránh lặp thông báo vô hạn

Ví dụ lỗi:

~~~text
IllegalStateException: TLS keystore missing
IllegalStateException: TLS keystore missing
IllegalStateException: TLS keystore missing
~~~

Một monitoring pipeline có thể nhóm theo sanitized error type + stable cause code + release version, đếm lần xuất hiện và giữ **first seen / last seen / count**. Không fingerprint bằng full exception message chứa DB secrets, user inputs hay dynamic timestamps.

Không “deduplicate = bỏ mọi alert sau lần đầu”: trạng thái kéo dài cần escalation khi vượt budget hoặc availability SLO. Dedup giúp người trực nhận **một incident cập nhật tiến triển**, không bị spam hàng nghìn notification.

### 28.4. Alert phải phân biệt planned và unplanned

Planned rollout/scale-down có timeline và release marker. OOMKilled, liveness-triggered kills và process exits không dự kiến có severity cao hơn. Alerting có thể giảm nhiễu khi có maintenance window thật nhưng không tắt alert user-impact khi deploy gây 5xx/latency.

### 28.5. Khi không có cơ chế “stop retries” trên Kubernetes Deployment

Không cố gắn semantics của systemd `StartLimitBurst` vào kubelet. Kubernetes thường tiếp tục cố khởi động container theo backoff trong desired-state workload. Để ngăn incident kéo dài, cần **rollout gate, alert, rollback/manual intervention, giảm traffic hoặc tạm thay version/config** theo quyền. Có thể giữ Pod crashloop để chẩn đoán trong staging, nhưng không coi backoff là phương án phục hồi cuối cùng.

## 29. Chọn hành động theo nguyên nhân thay vì theo số lần restart

~~~mermaid
flowchart TD
    START[Repeated restarts or unavailable Tomcat] --> WHY{Reason and first failure}
    WHY -->|Bad config or missing secret| CONF[Fix source configuration / rollback release]
    WHY -->|OOMKilled / OOME| MEM[Investigate memory, heap, RSS and leaks]
    WHY -->|Probe failure| PROBE[Separate readiness from liveness, verify endpoint]
    WHY -->|Temporary dependency outage| DEP[Bounded retry, readiness, dependency recovery]
    WHY -->|Port bind or permission| PORT[Resolve listener/file rights]
    WHY -->|Clean operator stop| PLAN[Expected lifecycle: no incident retry]
    WHY -->|Unknown fatal signal| DIAG[Preserve evidence, JVM/OS diagnostics]
    CONF --> VERIFY[Staging/canary and readiness verification]
    MEM --> VERIFY
    PROBE --> VERIFY
    DEP --> VERIFY
    PORT --> VERIFY
    DIAG --> VERIFY
    VERIFY --> SLO{Errors and latency recovered?}
    SLO -->|Yes| MON[Monitor recurrence]
    SLO -->|No| ESC[Escalate, rollback/further diagnosis]
~~~

Sơ đồ thể hiện **quy trình ra quyết định**, không phải một automation tự chạy lệnh trong cluster. Với lỗi unknown, phải cân bằng thời gian lấy evidence với việc giảm impact người dùng; không trì hoãn phục hồi chỉ vì chưa có heap dump.

### 29.1. Một số quyết định tưởng hợp lý nhưng sai

| Quan sát | Quyết định vội | Hướng tốt hơn |
|---|---|---|
| CrashLoopBackOff sau deploy | Tăng `failureThreshold` liveness | Đọc previous log, kiểm tra image/config |
| DB mất 30 giây | Kill mọi Java process | Readiness/degraded mode và chờ dependency theo policy |
| OOMKilled | Tăng JVM `-Xmx` lên sát limit | Đo RSS/native/heap, giảm leak và đặt margin |
| 502 sau rollout | Restart thêm replicas | Kiểm tra readiness, wrong Context path, ingress route |
| Một WAR lỗi trong multi-WAR | Restart cả standalone Tomcat | Kiểm tra riêng Context/rollback WAR |
| Container không nhận SIGTERM | Tăng terminationGracePeriodSeconds vô hạn | Sửa PID 1/exec/signal handling |
| Một app treo nhưng PID vẫn sống | Bật Restart=always | Cần liveness detector/watchdog đáng tin |
| 1 lần restart rồi recovered | Bỏ qua hoàn toàn | Lưu history và monitor recurrence |

## 30. Tài nguyên hạ tầng và vòng lặp gián tiếp

### 30.1. Crash loop có thể tạo connection storm

Mỗi lần Tomcat start lại, JNDI DataSource/HikariCP, Redis client, HTTP pools và caches có thể tạo connections hoặc load metadata. Nhiều replicas cùng restart sau dependency outage tạo đợt burst traffic tới service vừa phục hồi, khiến nó quá tải lần nữa.

Giảm nguy cơ bằng:

- Đặt pool max phù hợp **tổng số replicas**, kể cả rollout surge.
- Bounded retries/connection timeouts trong app, không mở vô hạn.
- Warm-up có kiểm soát/slow-start traffic nếu proxy hỗ trợ.
- Jitter/backoff ở nơi orchestrator/library hỗ trợ.
- Rate limit load test và tránh tất cả replicas retry cùng thời điểm.

### 30.2. Autoscaling không sửa mọi crash loop

Horizontal Pod Autoscaler có thể scale theo CPU/metrics, nhưng nếu mọi Pods dùng cùng keystore sai hoặc cùng image không tương thích, thêm replicas chỉ nhân số crash loops. Nếu OOM do request-specific memory leak và workload tăng, scale có thể giảm áp lực mỗi Pod tạm thời nhưng không sửa lỗi.

### 30.3. Disk pressure do diagnostics

GC logs/JFR/heap dumps và access logs cần retention/rotation. Nếu mỗi OOM tạo heap dump 1–2 GiB trong một volume 5 GiB, ba lần crash có thể làm disk đầy, khiến lần startup tiếp theo thất bại vì `No space left on device`. Vì vậy **diagnostics cũng phải có budget** và không để dump path nằm trên filesystem quan trọng cho DB/app.

### 30.4. Session state và restart frequency

Local Tomcat `HttpSession` không tự chia sẻ giữa replicas; process restart có thể mất sessions nếu không được persist đúng cách. Sticky routing có thể làm user bị logout khi node restart. Nếu nghiệp vụ cần giữ session qua node replacement, dùng external session store (ví dụ Spring Session/Redis) hoặc stateless design được thiết kế đúng, đồng thời đánh giá session serialization/TTL/security.

## 31. Sáu ca tình huống vận hành để luyện phân tích

### 31.1. Case A — Thiếu TLS keystore sau release

Giả định:

~~~text
Deployment: orders:1.4.3
Startup log: FileNotFoundException: /run/secrets/server.p12
Exit code: 1
Kubernetes: CrashLoopBackOff; 7 restarts
Previous version: orders:1.4.2 Ready
~~~

**Phân tích:** nguyên nhân có thể nằm ở Secret mount/path, permission hoặc property reference mới. Kubelet retry lại cùng image/config nên sẽ tiếp tục thất bại.

**Quy trình hợp lý:** giữ log lần đầu và deployment diff, xác minh Secret path/ownership, freeze rollout, sửa manifest hoặc rollback version an toàn. Không tăng probe failureThreshold hay Java heap để che lỗi. Sau sửa, test TLS handshake và readiness đúng port.

### 31.2. Case B — DB outage ngắn làm liveness restart liên tục

Giả định:

~~~text
Database unavailable for 40 seconds
Tomcat process remains alive
GET /health/db returns HTTP 503
Liveness probe uses /health/db
Kubelet restarts containers before database recovers
~~~

**Phân tích:** liveness probe gắn cứng vào DB khiến outage upstream thành JVM failure. Trong thời gian restart, caches/pools/warm-up lặp và có thể tạo connection storm.

**Quy trình hợp lý:** định nghĩa liveness đủ nhẹ và độc lập khỏi DB outage khi app còn khả năng tự hồi phục; readiness phản ánh service traffic policy, app retry DB có giới hạn. Sau sửa, mô phỏng mock dependency failure ở staging: readiness false, liveness vẫn true, container restartCount không tăng.

### 31.3. Case C — JVM OOMKilled sau vài phút load

Giả định:

~~~text
Container limit: 1024 MiB
JVM max heap:    950 MiB
Process RSS:     rises toward limit
Pod reason:      OOMKilled
Java heap log:   no Java heap space OOME
~~~

**Phân tích:** non-heap/native overhead có thể đẩy process vượt cgroup limit dù Java heap chưa OOME. Restart giúp chạy lại một thời gian rồi lỗi tái phát.

**Quy trình hợp lý:** kiểm tra RSS, JVM native/metaspace/direct buffers, live threads và heap sizing, giảm memory pressure hoặc điều chỉnh resources có margin. Giữ GC logs và OOM event. Không tiếp tục tăng `-Xmx` lên gần 1024 MiB.

### 31.4. Case D — StartupProbe thiếu budget

Giả định:

~~~text
Tomcat + WAR startup: 100 seconds
Configured startup window: about 30 seconds
Application becomes Ready after 100 seconds if not killed
Kubelet restarts container after startupProbe fails
~~~

**Phân tích:** probe budget thấp hơn startup latency thực tế. Process có thể hoàn toàn đúng nhưng không bao giờ được cho đủ thời gian hoàn tất. Khi mỗi lần restart bị kill trong 30 giây, deployment trông như crash loop.

**Quy trình hợp lý:** đo startup duration/percentile, GC/JIT, classloading, DB migrations; điều chỉnh startupProbe budget và tối ưu startup có bằng chứng. Không bỏ liveness vĩnh viễn hoặc delay 30 phút mà không có lý do.

### 31.5. Case E — systemd stop/start thất thường do wrapper

Giả định:

~~~text
Unit Type=simple
ExecStart=/bin/sh -c 'java -jar orders.jar &'
Systemd MainPID exits quickly
JVM still owns port 8080
Next restart fails: Address already in use
~~~

**Phân tích:** supervisor đang theo dõi shell/launcher sai, JVM có thể trở thành orphan process và cản lần start tiếp theo.

**Quy trình hợp lý:** chạy Java foreground trực tiếp hoặc qua `exec` wrapper, kiểm tra MainPID và SIGTERM, sửa unit trong staging và xác nhận `systemctl stop` đóng listener/cleanup. Không giải quyết bằng cách đổi mỗi lần sang port khác hoặc thêm `kill -9` vào unit.

### 31.6. Case F — Multi-WAR Tomcat có một Context lỗi

Giả định:

~~~text
Tomcat standalone JVM: healthy
Catalog Context: Ready
Orders Context: FAILED
Reports Context: Ready
Systemd NRestarts: 0
Orders HTTP routes: 404 / unavailable
~~~

**Phân tích:** JVM không exit; auto-restart policy không được kích hoạt. Lỗi là Context deployment, không phải process lifecycle.

**Quy trình hợp lý:** xem logs của `orders.war`, JNDI/ClassLoader/WebListener/Servlet API mismatch và context lifecycle. Rollback WAR hoặc sửa Context config. Tránh restart toàn JVM làm gián đoạn Catalog/Reports nếu không cần.

## 32. Bài thực hành staging có giới hạn

Tất cả bài thực hành sau phải chạy trên **lab/staging cô lập, có quyền và stop conditions**, không dùng traffic sản xuất hay secrets thật. Mục tiêu là học **quan sát** và **ra quyết định**, không cố làm cạn CPU/RAM của cluster dùng chung.

### Bài 1 — systemd restart limit

Tạo một unit lab riêng với service nhỏ dự định exit code 1 theo cấu hình thử nghiệm, đặt `Restart=on-failure`, `RestartSec` và `StartLimit*` có budget thấp. Theo dõi journal và trạng thái sau khi vượt ngưỡng.

Trả lời:

1. Bao nhiêu attempts được cho phép theo version systemd đang dùng?
2. Dòng log **đầu tiên** cho biết lỗi gì?
3. Sau khi hit limit, service tự chạy lại mãi hay nằm trạng thái failed?
4. `systemctl reset-failed` làm thay đổi điều gì, và vì sao không được xem là fix?

Không dùng service Tomcat production cho phép thử này.

### Bài 2 — Docker HEALTHCHECK so với process exit

Trên image lab, tạo một HTTP health endpoint có thể tạm trả 503 trong khi JVM process vẫn sống. Quan sát Docker `.State.Health.Status` và `.RestartCount` khi chỉ bật HEALTHCHECK + `--restart=on-failure:3`.

**Kết luận mong đợi:** Docker Engine có thể đánh dấu unhealthy mà **không** restart chỉ vì health status, nếu process chưa exit. Sau đó thử một lỗi khiến main process exit code 1 và so events.

### Bài 3 — Kubernetes readiness vs liveness

Với Spring Boot Actuator lab, mô phỏng readiness false mà liveness true, không cần tắt DB thật. Theo dõi:

~~~bash
kubectl get pods -n <namespace> -w
kubectl describe pod -n <namespace> <pod-name>
kubectl get endpointslices -n <namespace>
~~~

Lệnh trên là gợi ý quan sát; danh sách EndpointSlices cần lọc theo Service/labels trong cluster thực và có thể cần RBAC quyền đọc. Kiểm tra readiness mất nhưng restartCount không tăng. Đừng làm readiness fail ở toàn bộ replicas production để thử.

### Bài 4 — StartupProbe và warm-up

Trong lab, tạo application startup delay bounded hoặc bootstrap data nhỏ; đặt startup budget thấp hơn thời gian thực, quan sát failure. Sau đó đặt startup budget tương xứng và test ứng dụng đạt Ready. Không dùng sleep unbounded, không tạo startup job ghi DB không idempotent.

### Bài 5 — Graceful shutdown

Tạo endpoint trả response sau một delay nhỏ, có deadline; gửi request, sau đó thử rolling termination với `terminationGracePeriodSeconds` và Spring Boot graceful shutdown phù hợp. Quan sát status của request, readiness transition, proxy connect resets, shutdown duration và còn background jobs hay không.

Không dùng endpoint gây transaction write không thể rollback. Đặt giới hạn concurrency, tránh test phá SLO của hệ thống chung.

### Bài 6 — Logs của instance trước

Trong một Pod lab, tạo một lỗi startup có thể tái hiện như thiếu **file giả, không phải secret thật**. Sau khi container restart, thử `kubectl logs --previous`, `describe` và centralized logs. Sau đó recreate Pod (theo quy trình lab), quan sát vì sao logs bằng Pod name cũ không còn tiện tra cứu.

### Bài 7 — Canary rollback

Tạo deployment staging có hai revisions: bản A Ready và bản B chứa invalid config chỉ trên canary. Quan sát rollout status/progress condition, số Ready replicas và Pod restart reasons. Xác minh **Kubernetes không tự rollback chỉ vì Pod CrashLoopBackOff**, rồi thực hiện rollback bằng quy trình CI/CD được phép.

### Bài 8 — Phân biệt OOM symptom

Không chạy stress/OOM test trên cluster dùng chung. Dùng **log/metrics giả lập** hoặc workload giới hạn trên một máy lab:

~~~text
Scenario 1: Java heap OOME, JVM error message present
Scenario 2: Container OOMKilled, no Java heap OOME
Scenario 3: Native thread creation failure
~~~

Với từng case, đề xuất nguồn bằng chứng, cơ chế restart và điều không nên chỉnh ngay.

### Bài 9 — Session continuity

Trong staging, tạo session giả trên Tomcat instance A, thay/restart instance rồi thử truy cập qua B. Phân biệt local session + stickiness và shared session repository. Kiểm tra request in-flight trên graceful shutdown và session loss acceptance.

### Bài 10 — Failure fingerprint và alert

Tạo bộ events giả với nhiều lần `TLS_KEYSTORE_MISSING`, một lần `OOMKilled` và một planned rolling restart. Nhóm theo cause code, version và time window; chọn ngưỡng warning/critical. Đảm bảo không page vì planned restart vô hại nhưng vẫn page nếu planned deployment gây error rate cao.

### Bài 11 — Systemd vs Docker vs Kubernetes

Với cùng exit code 1:

| Môi trường | Cơ chế thử lại | Làm sao thấy budget/exceeded? |
|---|---|---|
| systemd | `Restart=on-failure`, `RestartSec`, `StartLimit*` | `systemctl status` + journal |
| Docker Engine | `--restart=on-failure:N` | `docker inspect` + logs/events |
| Kubernetes Deployment | Pod `Always` + kubelet backoff | Pod status/describe/events/logs, rollout conditions |

Giải thích vì sao không có một file cấu hình restart dùng nguyên vẹn cho cả ba, và cách dùng **một service SLO + alert policy** thống nhất ở tầng observability.

## 33. Runbook production: Tomcat restart liên tục

Runbook này dùng để **giảm tác động người dùng trong khi bảo toàn nguyên nhân**. Các hành động có tính thay đổi như rollback, scale, delete Pod, đổi Secret hoặc chỉnh systemd unit phải theo quyền và quy trình ứng cứu của tổ chức.

### 33.1. Bước 1 — xác định phạm vi sự cố

Ghi:

- Service/app name, URL/route, production environment.
- Kiểu triển khai: external Tomcat/systemd, Docker/Compose hay Kubernetes.
- Số replicas Ready/desired, port/Context path, ingress và dependencies.
- Thời gian bắt đầu, lần deployment/config/secret rotation gần nhất.
- RPS, error rate, p95/p99, timeout và customer impact.
- Một instance bị ảnh hưởng hay mọi nodes cùng lúc.

**Không bắt đầu bằng “restart hết cluster”.** Nếu một WAR lỗi trên Tomcat shared JVM, phạm vi lỗi có thể hẹp hơn toàn container; nếu DB mất cho mọi apps, restart cluster có thể tạo thêm quá tải.

### 33.2. Bước 2 — phân biệt process crash, probe failure và readiness

| Quan sát | Bước phân loại |
|---|---|
| JVM process exit | Đọc first error, exit code, fatal signal, OOM logs |
| Container restarted | Xác định kubelet/Engine reason và last terminated state |
| Pod CrashLoopBackOff | Thu previous logs, events, image digest, config |
| Pod Running nhưng NotReady | Readiness policy, dependency readiness, ingress endpoints |
| Liveness fail | Probe timeout/path, JVM CPU/throttling, deadlock/GC |
| Tomcat port open nhưng WAR route fail | Webapp Context/deploy/JNDI/classloader logs |
| Rollout stalled | New revision health, scheduling, resource constraints |

Để phân biệt liveness do GC/CPU với app deadlock, có thể cần JFR/thread dumps trong một cửa sổ được phép, nhưng không ép Full GC hoặc heap dump hàng loạt khi service đang cạn memory.

### 33.3. Bước 3 — giữ bằng chứng gốc

Thu tối thiểu:

~~~text
First failure timestamp, error fingerprint, release version
Exit code, signal, OOMKilled field (if available)
Restart attempt count / backoff state / StartLimit state
Previous-run logs and relevant Pod/systemd/Docker events
JVM heap/GC and container memory/CPU prior to termination
Proxy error rate and request latency
Any simultaneous dependency outage/deploy/secret change
~~~

Lưu trong incident storage bảo mật. Nếu service mất người dùng nghiêm trọng, không trì hoãn rollback an toàn chỉ để thu mọi diagnostic artifact; **giữ bằng chứng thiết yếu trước nếu có thể**, còn full heap dump có thể thực hiện sau trên bản staging được cô lập.

### 33.4. Bước 4 — giảm tác hại ngay

Tùy root-cause hypothesis và khả năng còn healthy replicas:

- **Một node lỗi:** drain/loại khỏi routing, giữ nodes tốt, điều tra instance.
- **New release lỗi:** freeze rollout và rollback có xét schema/state compatibility.
- **DB/downstream outage:** không làm mọi JVM restart; giảm load/retry storm và dùng readiness/degraded mode phù hợp.
- **OOM tăng dần:** giảm traffic nặng, giới hạn concurrency, scale có điều kiện và giữ memory evidence.
- **Cấu hình TLS/Secret sai:** sửa đúng nguồn/permissions, không tăng restart frequency.
- **Probe timeout sai:** điều chỉnh sau khi đo startup/GC/throttling, không tắt health checks vô thời hạn.

Nếu hệ thống đã hết restart budget và systemd giữ service failed, **đó là giới hạn an toàn**. Sau khi xác nhận sửa lỗi, mới khởi động lại có kiểm soát.

### 33.5. Bước 5 — phục hồi có canary

1. Deploy fix/version rollback trên một instance có routing kiểm soát.
2. Xác minh startup xong, process ổn định, liveness và readiness đạt.
3. Kiểm tra HTTP routes chính, TLS, session behavior và database access.
4. Theo dõi 5xx, p99, CPU/GC, memory và restart count qua một cửa sổ phù hợp.
5. Chỉ mở rộng rollout khi canary ổn và không tạo dependency overload.
6. Nếu lặp lại cùng fingerprint, dừng rollout và escalations.

Đừng tuyên bố solved chỉ vì `kubectl get pods` thấy `Running` trong một lần chụp. Cần chứng minh **service recovered** dưới traffic thật hoặc bài kiểm tra representative.

### 33.6. Bước 6 — ghi postmortem

Ví dụ:

~~~text
Incident: orders startup loop
Trigger: new image references absent keystore mount
First failure: FileNotFoundException at 13:00:02Z
Amplifier: Pod restart backoff; readiness never became true
Customer impact: route unavailable / 503
Mitigation: stop rollout and restore prior compatible release
Permanent fix: config validation and secret-mount preflight in CI/staging
Detection improvements: deployment progress alert, previous logs retention
Regression test: start canary with invalid secret path and assert rollout fails
~~~

Tách **trigger**, **root cause**, **amplifiers**, **impact**, **mitigation** và **preventive actions**. Không viết “Kubernetes bị lỗi vì restart mãi” khi log chỉ ra startup config sai; restart policy đang làm đúng nhiệm vụ nhưng thiếu guardrail/release gate.

## 34. Những ngộ nhận nguy hiểm

**“Restart=always nghĩa là high availability.”** Không. Nếu 100% starts fail, service vẫn down; cần readiness, replicas, rollback và root-cause fix.

**“Một container đang Running tức là Tomcat sẵn sàng.”** Không. JVM có thể còn startup, Context lỗi hoặc business route trả 500.

**“Liveness=false vì database down nên phải restart JVM.”** Thường sai nếu JVM còn có thể tự hồi phục khi database trở lại; readiness và liveness có vai trò khác nhau.

**“Readiness=false làm Kubernetes restart container.”** Sai. Readiness điều khiển việc nhận traffic, không trực tiếp restart.

**“CrashLoopBackOff nghĩa là Kubernetes đã bỏ cuộc hoàn toàn.”** Không. Kubelet thường đang chờ backoff trước lần thử tiếp theo.

**“CrashLoopBackOff là Pod phase.”** Sai. Đó thường là một reason ở trạng thái waiting của container và hiển thị trong cột STATUS.

**“Kubernetes Deployment tự rollback khi rollout hết deadline.”** Không mặc định; Deployment báo điều kiện không progress, cần CI/CD/operator quyết định.

**“Một Pod mới có restartCount=0 chứng minh không có crash trước đó.”** Sai. Pod recreation có thể làm identity/counter mới, cần lịch sử ngoài Pod.

**“Docker HEALTHCHECK unhealthy tự kích hoạt --restart=on-failure.”** Không trong Docker Engine bình thường; restart policy phản ứng process termination.

**“Compose depends_on service_healthy bảo đảm DB luôn khỏe.”** Không. Nó chỉ hỗ trợ startup dependencies theo version/behavior, không phải runtime SLA.

**“systemctl reset-failed sửa lỗi app.”** Không. Nó xóa một số trạng thái/counters, không thay code/config.

**“StartLimitIntervalSec=0 sẽ làm service bền hơn.”** Có thể vô hiệu rate limiting và tạo startup storm.

**“Có SIGTERM thì mọi HTTP request chắc chắn hoàn tất.”** Không. Cần graceful shutdown, drain traffic và grace budget phù hợp.

**“preStop sleep 30 giây nghĩa là JVM có thêm 30 giây.”** Không. preStop có thể tiêu hết budget terminationGracePeriodSeconds.

**“SIGKILL giống SIGTERM chỉ nhanh hơn.”** Không. SIGKILL không cho Java shutdown hooks chạy.

**“Exit 137 chắc chắn là Java heap OOME.”** Sai. Nó thường liên quan SIGKILL, có thể do container OOMKilled hoặc hành động khác; cần kiểm chứng.

**“Chỉ cần nâng Xmx để khỏi OOMKilled.”** Không. Container memory còn gồm metaspace/direct buffers/thread stacks và native.

**“Cứ JVM chết thì heap dump sẽ được tạo.”** Không bảo đảm với OS OOMKill/SIGKILL, disk full hoặc lỗi native không qua cơ chế đó.

**“Cần restart khi Tomcat phục vụ một WAR lỗi.”** Không luôn. Multi-WAR Tomcat có thể còn khỏe ở các Context khác; restart toàn JVM tăng blast radius.

**“Chạy catalina.sh start trong systemd Type=simple là đủ.”** Không nên nếu script daemonize và systemd theo dõi sai PID; ưu tiên foreground + signal behavior được test.

**“Container có java -jar chạy background vẫn nhận SIGTERM đúng.”** Không chắc; dùng exec-form ENTRYPOINT hoặc wrapper `exec`.

**“Restart sẽ rollback database transaction và HTTP side effects đúng một lần.”** Không. Cần transaction/idempotency/reconciliation.

**“Giảm alert bằng cách bỏ qua tất cả restarts.”** Sai. Cần nhóm fingerprint và theo dõi recurrence/escalation, không tắt bằng chứng.

**“Tăng số replicas chữa được image sai.”** Sai. Nó nhân crash loops nếu mọi replicas dùng cùng bad artifact/config.

**“Một health endpoint kiểm mọi dependency là tốt nhất.”** Không. Liveness dependency-heavy có thể làm outage lan rộng; readiness và business health cần contract khác.

**“Restart policy của Docker, systemd và Kubernetes là tương đương.”** Không. Ngưỡng, backoff, state, health và rollout semantics khác nhau.

## 35. Checklist thiết kế và triển khai

### 35.1. Lifecycle ownership

- [ ] Có một lớp chịu trách nhiệm chính về application process/container restart.
- [ ] Biết process/Pod/container sẽ restart khi exit, liveness failure hay theo scheduler nào.
- [ ] Không có script/watchdog bổ sung cùng kill/restart không kiểm soát.
- [ ] Không dùng `catalina.sh start` kiểu detached trong một supervisor cần foreground JVM.
- [ ] Docker/container entrypoint chạy JVM foreground với signal forwarding đúng.
- [ ] Kế hoạch PID 1, SIGTERM/SIGKILL và grace timeout được thử ở staging.
- [ ] Planned stop/rolling deploy được phân biệt unexpected process crash.

### 35.2. Restart budgets và probes

- [ ] Dùng retry/backoff/rate limit phù hợp runtime và service SLO.
- [ ] systemd `StartLimit*` được cấu hình và không bị vô hiệu tùy tiện.
- [ ] Docker `on-failure:N`/`always` được chọn có lý do; Docker HEALTHCHECK không bị nhầm là auto-restart.
- [ ] Deployment dùng Pod `restartPolicy=Always` theo controller semantics, không dùng Job `backoffLimit`.
- [ ] Kubernetes startupProbe đủ ngân sách cho cold start/WAR scanning/migrations.
- [ ] Liveness kiểm tra khả năng JVM tự tiếp tục, không restart toàn cluster vì DB tạm lỗi.
- [ ] Readiness phản ánh có thể nhận traffic, không làm truy vấn nặng.
- [ ] Probe path/port/Context path/management port được kiểm tra trực tiếp.
- [ ] Có guardrails khi tất cả replicas cùng không Ready.
- [ ] Alerts phát hiện repeated restarts dù Pods chỉ Ready thoáng qua.

### 35.3. Tomcat và JVM

- [ ] Biết một JVM có một hay nhiều WARs/Contexts và phạm vi ảnh hưởng của restart.
- [ ] Có cảnh báo Context failed dù Tomcat process vẫn chạy.
- [ ] Đo CPU/GC, JVM heap/RSS/native memory và container limits.
- [ ] Có cách phân biệt Java OOME và container OOMKilled bằng logs/events.
- [ ] Không đặt `-Xmx` sát memory limit mà bỏ qua native headroom.
- [ ] Owned executors, DataSource, background jobs, ThreadLocals được cleanup đúng lifecycle.
- [ ] HTTP in-flight requests và client retries có timeout/idempotency rules rõ.
- [ ] Session local/persistent/shared store và failover expectations được tài liệu hóa.
- [ ] Không lưu secrets/session IDs trong metrics labels/logs.

### 35.4. Logs, alert và release

- [ ] Thu logs và JVM/OS events ngoài vòng đời container/Pod.
- [ ] Có thể tìm **first error** và `--previous` logs khi còn, không chỉ log mới nhất.
- [ ] Có Pod UID/container ID, release version và image digest trong incident context.
- [ ] GC logs/JFR/heap dumps có storage budget, security, encryption/retention phù hợp.
- [ ] Alert phân biệt planned rollout với crash/OOM/probe kill, nhưng vẫn theo dõi user impact.
- [ ] Lỗi lặp được nhóm fingerprint với first seen/last seen/count và escalation.
- [ ] Có threshold Ready replicas, p95/p99/5xx, uptime/restarts, rollout progress.
- [ ] Canary/rollback được diễn tập khi image/config không start được.
- [ ] Có phân định ai được reset-failed/delete Pod/rollout undo/scale deployment.
- [ ] Không có auto-restart vô hạn làm mất khả năng truy xuất nguyên nhân gốc.

## 36. Tóm tắt: phục hồi không đồng nghĩa với hết lỗi

**Tự khởi động lại có kiểm soát** là một lớp phòng vệ vận hành: nếu Java/Tomcat process bất ngờ thoát, supervisor có thể thử lại sau một khoảng nghỉ; nhưng phải có **restart budget/backoff, readiness gating, bằng chứng của lần lỗi đầu, cảnh báo khi lặp và đường rollback**. Nếu lỗi không thể sửa bằng restart — bad config, thiếu secret, image không tương thích, DB outage hoặc memory leak — retry không giới hạn chỉ lặp lại thất bại.

Với **systemd**, quản lý foreground JVM và `Restart=on-failure` kèm `StartLimit*`; với **Docker**, phân biệt restart policy dựa trên exit và HEALTHCHECK đánh dấu unhealthy; với **Kubernetes**, phân biệt kubelet container restart/CrashLoopBackOff, startup/liveness/readiness, Deployment rollout và Pod replacement. Các cơ chế này **không hoán đổi được**.

Với Tomcat, cần đặc biệt chú ý **graceful HTTP drain, ServletContext/resource cleanup, session state và multi-WAR blast radius**. Một Context lỗi trong standalone Tomcat không nhất thiết khiến JVM exit, còn OOMKilled có thể diễn ra ngoài khả năng ghi heap dump của JVM. Chỉ đánh dấu sự cố hồi phục khi **SLO của người dùng, readiness, error rate và tài nguyên ổn định**, không chỉ khi thấy process “Running”.

## Tài liệu tham khảo

- [systemd.service manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): `Restart`, `RestartSec`, service failure/watchdog/stop behavior.
- [systemd.unit manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html): `StartLimitIntervalSec`, `StartLimitBurst` và unit lifecycle.
- [systemd.exec manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): process execution, environment và security context.
- [Docker — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): `no`, `on-failure`, `always` và `unless-stopped`.
- [Dockerfile HEALTHCHECK reference](https://docs.docker.com/reference/dockerfile/#healthcheck): health command, status và timing options.
- [Docker Compose — Services reference](https://docs.docker.com/reference/compose-file/services/): restart policy, healthcheck, lifecycle và stop grace.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): container restarts, Pod phases, CrashLoopBackOff và termination.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): probe behavior và cấu hình.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): RollingUpdate, rollout progress và revision history.
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruptions và PodDisruptionBudget.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): node/container log retention và logging architecture.
- [Apache Tomcat — RUNNING.txt và Config Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/): startup/shutdown, Connector, Context và lifecycle configuration.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): shutdown của embedded servlet containers.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): Kubernetes probes, health/readiness và exposure.
- [Oracle Java — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): JVM diagnostics và Java Flight Recorder.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): latency, traffic, errors, saturation và incident detection.

**Lưu ý môi trường:** ví dụ systemd, Docker Engine/Compose, Kubernetes, Spring Boot, Tomcat và JDK trong bài dùng cú pháp phổ biến để đào tạo; tên keys, default, cgroup behavior, backoff timings và probe/termination semantics có thể khác theo **phiên bản**. Kiểm tra tài liệu, quyền, network policy, resource quotas và cách vận hành **trên runtime thực tế** trước khi áp dụng. Bài này chỉ là nội dung Knowledge ở bước viết; vòng Content QA/refactor chuyên môn độc lập thuộc giai đoạn sau.
