# Chạy Spring Boot trên ECS với systemd

> **Chương:** Triển khai và tối ưu ứng dụng Java
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
> **Ngữ cảnh:** Vận hành ứng dụng Java trên Alibaba Cloud, kết hợp ECS, RAM, VPC, RDS, OSS, ALB và hệ thống quan sát; ưu tiên an toàn, mở rộng, khả năng phục hồi và tối ưu chi phí.

Một nền tảng học trực tuyến viết `course-api` bằng Spring Boot, đọc thông tin khóa học từ RDS và tài liệu từ OSS. Đội phát triển cần chạy JAR trên Alibaba Cloud ECS mà không sử dụng Docker/ACK. Chạy `java -jar course-api.jar &` trong cửa sổ SSH chỉ đáp ứng demo: khi SSH ngắt hoặc ECS reboot, tiến trình có thể không được giám sát; khi JVM crash, không có chính sách restart giới hạn; logs thiếu ngữ cảnh; và ứng dụng có thể chạy bằng root.

**systemd** giúp chạy Spring Boot như Linux service: đặt tài khoản không đặc quyền, cấu hình đường dẫn, quản lý vòng đời, tự khởi động sau reboot, đưa stdout/stderr vào journal, áp giới hạn tài nguyên và sandbox. Nhưng systemd **không thay thế** health check của ứng dụng, ALB routing, IAM/RAM, auto scaling hay rollback qua nhiều VM.

Bài này dùng một ví dụ nhất quán: service `course-api.service` chạy `/opt/course-api/current.jar` dưới user `courseapi`, config trong `/etc/course-api` và endpoint HTTP nội bộ `:8080`. Tất cả shell commands trong bài **là hướng dẫn chạy trên ECS Linux lab được phép**, không phải thao tác đã thực hiện. Các phiên bản, đường dẫn và giá trị RAM/CPU là minh họa, phải kiểm lại trên hệ thật.

**Tài liệu đối chiếu đến 29/11/2026.** Đặc biệt, **Alibaba Cloud Linux 3 có systemd 239** theo hướng dẫn chính thức, nên unit mẫu ưu tiên `Type=simple` thay vì dựa vào `Type=exec` hoặc `LoadCredential=` của các bản systemd mới hơn.

## 1. Kết quả học tập

Sau bài, người học có thể:

1. Mô tả đường đi từ client → ALB → ECS security group → systemd → JVM → Spring Boot → RDS/OSS.
2. Chọn image ECS và Java runtime phù hợp phiên bản Spring Boot.
3. Đóng gói JAR executable, kiểm checksum/version trước deploy.
4. Tổ chức thư mục `/opt`, `/etc`, `/var/lib` và tách app code khỏi cấu hình, secrets.
5. Tạo Linux service account không quyền đăng nhập và đặt file ownership tối thiểu.
6. Viết unit `.service` đúng cú pháp, kiểm `ExecStart`, `Type`, restart, boot enable.
7. Giải thích tại sao `systemctl active` không chứng minh Spring Boot đã Ready.
8. Bật Actuator health/probes và dùng ALB health check đúng network path.
9. Thiết kế graceful shutdown khi systemd gửi SIGTERM, tránh cắt ngang request.
10. Dùng journald, SLS và CloudMonitor để quan sát start/crash/restart/latency.
11. Kiểm soát `Xmx`, native memory, cgroup limit, file descriptors, CPU và disk.
12. Dùng RAM instance role thay AccessKey, quản trị RDS secrets và quyền OSS.
13. Áp `NoNewPrivileges`, `ProtectSystem`, `ProtectHome`, `PrivateTmp` có kiểm thử.
14. Deploy bản mới bằng release JAR bất biến và symlink đổi nguyên tử.
15. Phân biệt rolling update multi-ECS qua ALB với restart một ECS gây downtime.
16. Thực hành verify/reboot/crash/rollback/SG/health, có kế hoạch cleanup và ngân sách.
17. Xây troubleshooting checklist cùng ma trận kiểm thử production readiness.

## 2. Kiến trúc trên Alibaba Cloud

```mermaid
flowchart TB
    C["Browser / Mobile"] --> DNS["DNS + HTTPS"]
    DNS --> ALB["Application Load Balancer\nTLS + target health"]
    ALB -->|"VPC private backend :8080"| SD
    subgraph VM["Alibaba Cloud ECS / Linux"]
      SD["systemd course-api.service"] --> JVM["Java /opt/course-api/current.jar"]
      JVM --> APP["Spring Boot :8080 / Actuator"]
      APP --> JOURNAL["journald / Logtail"]
    end
    APP --> RDS[("ApsaraDB RDS")]
    APP --> OSS[("Private OSS")]
    JOURNAL --> SLS["SLS / CloudMonitor"]
    ROLE["ECS RAM instance role"] -.-> APP
```

| Lớp | Chịu trách nhiệm | Không bảo đảm |
|---|---|---|
| ECS VM | OS/CPU/RAM/disk/NIC/VPC | JVM luôn khỏe |
| systemd | Process supervision, restart, signals, cgroup, boot | HTTP response thành công |
| Spring Boot | Route, database/OSS integration, health, graceful shutdown | ALB đã chuyển traffic |
| ALB | TLS, target selection/health, route | Kiểm quyền theo tenant trong API |
| Security group | Giới hạn nguồn port 8080/SSH | Business authentication |
| RAM instance role | Temporary STS cho SDK OSS/cloud API | Linux user có/không có root |
| SLS/CloudMonitor | Logs, alarms, metrics | Không tự giải quyết mọi sự cố |

Khi backend chỉ gồm một ECS, `systemctl restart` có thời gian không phục vụ request; muốn gần zero-downtime phải có **ít nhất hai ECS** healthy sau ALB và rolling rollout. Nếu app đã ở ACK hoặc serverless, công cụ điều phối khác thường quản lý container/function; không cố áp systemd trong container image như trên VM.

## 3. Điều kiện ECS Linux và quyền

### 3.1. Chuẩn bị VM

- Một ECS **lab được cấp phép** hoặc production trong change window, đúng Region/VPC/vSwitch và OS image đã được phê duyệt.
- Security group chỉ cho phép SSH `22` từ trusted source, hoặc dùng **Cloud Assistant Session Manager** để không cần inbound SSH.
- Port backend `8080` chỉ nhận từ ALB source SG / dải IP mạng được phê duyệt; không mở `0.0.0.0/0`.
- Kết nối nội bộ đến RDS, OSS endpoint phù hợp, DNS và outbound TLS được cho phép.
- Disk đáp ứng JVM, JAR releases, journal/state, monitoring. Dùng CloudMonitor/alert/billing tags.
- Quyền operator deploy (Cloud Assistant/OS sudo có audit) **tách** với instance RAM role dùng khi Java truy cập cloud APIs.
- Có backup data, rollback JAR, owner, maintenance window và ngân sách trước khi chạm production.

Alibaba Cloud ghi trong hướng dẫn Security Groups (09/2026) rằng cổng quản trị chỉ nên mở cho IP đáng tin và port nội bộ nên bị giới hạn theo nguồn. <https://www.alibabacloud.com/help/en/ecs/user-guide/start-using-security-groups>

### 3.2. Xác định hệ điều hành và systemd

```bash
cat /etc/os-release
uname -m
systemctl --version
rpm -q systemd
free -h
df -h
```

Theo [Alibaba Cloud Linux 2 vs 3](https://www.alibabacloud.com/help/en/alinux/getting-started/differences-between-alibaba-cloud-linux-2-and-alibaba-cloud-linux-3), Alibaba Cloud Linux 3 dùng **systemd 239**; Alibaba Cloud Linux 2 dùng **systemd 219**. Một manual systemd trên Internet có thể mô tả version 260+, gồm directive chưa có trên image ECS. Luôn dùng `systemd-analyze verify` trên chính instance mục tiêu.

### 3.3. Phân biệt readiness VM với readiness ứng dụng

ECS báo `Running` không đồng nghĩa Java đã chạy; `systemctl is-active` không đồng nghĩa database accessible; một TCP socket `LISTEN` không đồng nghĩa API có thể xử lý đăng ký khóa học. Tối thiểu nên có **ECS Running → systemd active → HTTP readiness UP → synthetic business check**.

## 4. Cài Java/Dragonwell

### 4.1. Tương thích Spring Boot

Spring Boot 3.x cần Java 17 trở lên; Java 17 hoặc 21 là lựa chọn phổ biến sau khi kiểm dependency compatibility. Alibaba Cloud hỗ trợ Alibaba Dragonwell JDK 8/11/17/21. Trên **Alibaba Cloud Linux 3**, tài liệu chính thức 07/2026 hướng dẫn:

```bash
sudo yum install -y java-17-alibaba-dragonwell-devel
java -version
command -v java
readlink -f "$(command -v java)"
```

`yum` trên ALinux3 được hỗ trợ và `dnf` là package manager gốc. Lệnh package name có thể khác trên Ubuntu/RHEL/Alibaba Linux 2; dùng repository chính thức theo OS/architecture. <https://www.alibabacloud.com/help/en/ecs/user-guide/deploy-alibaba-dragonwell-jdk>

### 4.2. Runtime path và Java version

systemd **không tự nạp** `~/.bashrc`, `~/.bash_profile` hoặc alias `java` từ phiên shell tương tác. Trong unit dùng `ExecStart=/usr/bin/java ...` (hoặc absolute JDK binary đã xác minh bằng `readlink -f`). Nếu build bằng Java 21 nhưng VM chỉ có Java 17 và target release không phù hợp, có thể xuất hiện `UnsupportedClassVersionError`.

Không mặc định JVM `-Xmx` bằng tổng RAM ECS. Java còn dùng metaspace, native buffers, threads, direct memory, JIT, socket buffers; OS cần page cache và headroom. Chi tiết ở mục capacity.

## 5. Đóng gói executable Spring Boot JAR

### 5.1. Maven build baseline

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-maven-plugin</artifactId>
      <executions>
        <execution>
          <goals><goal>repackage</goal></goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

`repackage` tạo executable archive gồm dependencies và launcher. Với Spring Boot parent/plugin management có thể đã cấu hình, không duplicate plugin bất cẩn. Luôn pin/test đúng Spring Boot, JDK và build plugin versions.

### 5.2. CI build và artifact integrity

```bash
# Chạy ở CI/build workspace, KHÔNG phải trên ECS production:
./mvnw -B clean verify
sha256sum target/course-api-1.2.3.jar
unzip -p target/course-api-1.2.3.jar META-INF/MANIFEST.MF
```

Nên lưu **SHA-256, semantic version, git commit, image/OS/runtime compatibility**. JAR executable không tương đương “các tests đã pass”: unit/integration/security tests phải độc lập; dependencies CVE scan và artifact provenance phải nằm trong CI. Với Gradle, dùng Boot plugin `bootJar` tương ứng, không cần cài Maven lên ECS để chạy artifact đã build.

### 5.3. Kiểm thực tế sau build

- Manifest chỉ ra launcher và start class phù hợp Boot release; package của launcher có thể thay đổi giữa major versions.
- Startup lab với fake RDS/OSS cho ra expected profile và port.
- Không nhúng database password/AccessKey vào `application-prod.yml` packaged trong JAR.
- Signature/checksum tải về phải được xác nhận trước khi đặt vào đường release.
- JAR Java thuần thường portable giữa x86_64 và aarch64, nhưng JNI/native dependencies thì phải test architecture.

## 6. Thư mục và user dịch vụ

### 6.1. Layout

```text
/opt/course-api/
  current.jar -> releases/course-api-1.2.3.jar
  releases/
    course-api-1.2.2.jar
    course-api-1.2.3.jar
/etc/course-api/
  runtime.env
  application-prod.yml
/var/lib/course-api/         # writable application state
/etc/systemd/system/
  course-api.service
```

Binary và symlink **root-owned**; user `courseapi` chỉ đọc. Cấu hình nằm ngoài JAR, state/runtime ghi xuống `/var/lib`, logs mặc định vào journald. Không cho service user ghi `/opt/course-api/releases` hoặc sửa unit file: nếu API bị xâm nhập, kẻ tấn công không thể thay binary để tồn tại sau systemd restart.

### 6.2. Tạo Linux service user

```bash
# Chạy một lần trên ECS lab, kiểm trước nếu image đã có user/group.
getent passwd courseapi || true
getent group courseapi || true
sudo groupadd --system courseapi
sudo useradd --system --gid courseapi \
  --home-dir /var/lib/course-api --shell /sbin/nologin courseapi
id courseapi
```

Lệnh `groupadd/useradd` không idempotent; nếu user/group đã tồn tại, bỏ qua bước tạo và kiểm ownership. Tài khoản `/sbin/nologin` giảm nguy cơ đăng nhập tương tác, nhưng không thay filesystem permissions hoặc RAM access controls.

### 6.3. Quyền thư mục và release

```bash
sudo install -d -o root -g courseapi -m 0750 /opt/course-api
sudo install -d -o root -g courseapi -m 0750 /opt/course-api/releases
sudo install -d -o root -g courseapi -m 0750 /etc/course-api
namei -l /opt/course-api/releases
```

JAR `root:courseapi 0640` là app-readable nhưng không writable. Thư mục `0750` cho phép group traverse, không cho tạo/xóa files. `/var/lib/course-api` sẽ được systemd tạo bằng `StateDirectory=course-api`; nếu có dữ liệu tồn tại từ trước, phải kiểm owner khi migrate.

**Tránh** đặt JAR trong `/root` hoặc `/home/admin` rồi chạy với `User=courseapi` và `ProtectHome=true`; điều này gây lỗi permission dù lệnh `sudo java -jar` chạy được.

## 7. Cấu hình ngoài JAR, profile và secrets

### 7.1. File biến môi trường **không mật**

```ini
# /etc/course-api/runtime.env
SPRING_PROFILES_ACTIVE=prod
SERVER_PORT=8080
APP_REGION=cn-hangzhou
```

Đây là `EnvironmentFile=` theo cú pháp systemd, **không** phải shell script. Không viết `export KEY=value` hay phụ thuộc shell substitutions. File cần UTF-8 và quyền kiểm soát bởi root. Environment variables **không phù hợp làm nơi chứa secrets**, vì systemd/D-Bus/process inspection/coredump có thể lộ. <https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html>

### 7.2. Spring Boot config bên ngoài

```yaml
# /etc/course-api/application-prod.yml
server:
  port: 8080
  address: 0.0.0.0
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never

logging:
  level:
    root: INFO
```

Khi dùng ALB gọi trực tiếp private IP:port 8080, app cần bind network interface phù hợp (ví dụ `0.0.0.0`); SG vẫn chỉ cho phép nguồn ALB. Nếu reverse proxy Nginx **cùng VM**, app có thể chỉ bind `127.0.0.1` và cho Nginx xử lý public TLS. Không mở Spring Actuator `env`/`heapdump`/`configprops` ra Internet.

### 7.3. Secrets đúng cách

- ECS Java SDK truy cập OSS/cloud APIs nên dùng **ECS instance RAM role** và temporary STS, không tạo AccessKey cố định trong JAR/unit.
- Với RDS user/password, dùng **Secrets Manager/KMS** qua workload identity và rotation nếu tích hợp phù hợp; nếu chưa có, file config/credential root-controlled `0640` với ACL/backup/rotation chặt.
- Alibaba Linux3 systemd 239 có thể không hỗ trợ `LoadCredential=` trong manual đời mới, nên mẫu unit **không** dùng directive đó.
- Không in secrets qua `systemctl show -p Environment`, `journalctl`, debugging HTTP `/actuator/env` hoặc Cloud Assistant command stdout.

Nguồn: [ECS instance RAM roles](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance), [systemd.exec secrets guidance](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

## 8. Unit file course-api.service tương thích ALinux3

```ini
# /etc/systemd/system/course-api.service
[Unit]
Description=Course API - Spring Boot on Alibaba Cloud ECS
Wants=network-online.target
After=network-online.target
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
Type=simple
User=courseapi
Group=courseapi
WorkingDirectory=/opt/course-api
EnvironmentFile=/etc/course-api/runtime.env

ExecStart=/usr/bin/java -Xms256m -Xmx512m -XX:+ExitOnOutOfMemoryError -Dfile.encoding=UTF-8 -jar /opt/course-api/current.jar --spring.config.additional-location=file:/etc/course-api/

Restart=on-failure
RestartSec=10s
TimeoutStopSec=45s
KillSignal=SIGTERM

StandardOutput=journal
StandardError=journal
SyslogIdentifier=course-api
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
StateDirectory=course-api
StateDirectoryMode=0750
UMask=0027
LimitNOFILE=65535

[Install]
WantedBy=multi-user.target
```

**Giải thích critical points:**

- `Type=simple` chạy JVM foreground, phù hợp baseline systemd 239. `Type=exec` của manual systemd mới không nên giả định hỗ trợ ở đây.
- `Restart=on-failure` restart khi process exit bất thường; `StartLimitIntervalSec/Burst` ngăn crash loop vô hạn. Exit 0 có chủ đích không tự khởi động lại.
- `Wants/After=network-online.target` chỉ sắp thứ tự network, **không bảo đảm RDS/OSS đã sẵn sàng**.
- `TimeoutStopSec=45s` dài hơn Spring graceful shutdown phase 30s, có budget; sau hạn systemd có thể SIGKILL process.
- `ProtectSystem=strict` hạn chế ghi filesystem, `StateDirectory=course-api` cung cấp `/var/lib/course-api` writable; app có nhu cầu ghi nơi khác phải kiểm `ReadWritePaths=` an toàn.
- `User=courseapi` bảo đảm code Java không chạy root. Không kết hợp `sudo java` trong ExecStart.
- `LimitNOFILE` tăng giới hạn fd; không có nghĩa 65.535 connections sẽ được xử lý nếu heap/CPU/network không đủ.
- `Xms256m/Xmx512m` là số demo. Memory physical/Java off-heap/cgroup phải benchmark và có headroom.

Nguồn: [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html), [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

### 8.1. Những cách viết unit cần tránh

- `ExecStart=/bin/bash -c 'nohup java ... &'`: systemd theo dõi shell hoặc child process sai.
- `PIDFile=...` khi Java không daemonize: không cần PID file cho foreground process.
- `ExecStart=java -jar ~/app.jar > app.log 2>&1`: ExecStart không phải shell, không xử lý redirect/home expansion như Bash.
- `Restart=always` không có rate limit: tạo storm khi config/credentials sai.
- `User=root` hoặc `chmod 777` để “hết permission denied”: tăng attack surface.
- `Type=notify` nếu Spring Boot không thực sự gửi `sd_notify READY=1`: systemd chờ notification, startup timeout.
- `ExecStartPre=` chạy migration DB không idempotent hoặc chờ RDS vô hạn: dễ khiến mỗi restart tạo side effect.

**Lưu ý:** trên `Type=simple`, systemd có thể báo `active` ngay khi process được fork, *trước* khi HTTP bind port. Phải kiểm health ngoài unit.

## 9. Tạo file unit, kích hoạt và xác minh

### 9.1. Đặt file đã được review vào đúng nơi

Giả sử pipeline/Cloud Assistant đã đưa ba file staging vào `/tmp` của **đúng ECS lab**. Các tên dưới đây là ví dụ, không tồn tại sẵn:

```bash
sudo install -o root -g courseapi -m 0640 \
  /tmp/course-api-runtime.env /etc/course-api/runtime.env
sudo install -o root -g courseapi -m 0640 \
  /tmp/course-api-application-prod.yml /etc/course-api/application-prod.yml
sudo install -o root -g root -m 0644 \
  /tmp/course-api.service /etc/systemd/system/course-api.service

sudo systemd-analyze verify /etc/systemd/system/course-api.service
sudo systemctl daemon-reload
sudo systemctl enable --now course-api.service
```

**Điều kiện trước tiên:** Java đã được cài, Linux user/group tồn tại, JAR release đúng và `current.jar` trỏ đến file readable. `daemon-reload` yêu cầu systemd đọc lại **unit definitions**; nó không tự restart tiến trình Java đang chạy. `enable` đặt link tự khởi động sau reboot; `--now` đồng thời start ngay.

Không dùng `systemctl enable course-api` rồi suy service đang chạy. Không dùng `systemctl restart` chỉ để áp thay đổi ở YAML Spring Boot: restart thực hiện được nhưng có downtime cho single instance.

### 9.2. Bốn kiểm tra khác nhau

```bash
sudo systemctl status course-api.service --no-pager
sudo systemctl is-enabled course-api.service
sudo systemctl is-active course-api.service

sudo systemctl show course-api.service \
  -p ActiveState -p SubState -p MainPID -p ExecMainStatus
sudo journalctl -u course-api.service -b -n 100 --no-pager
sudo ss -ltnp | grep ':8080'
curl --fail --silent --show-error \
  http://127.0.0.1:8080/actuator/health/readiness
```

| Kiểm tra | Trả lời câu hỏi | Chưa đủ |
|---|---|---|
| `is-enabled` | Service có auto-start sau reboot? | Không biết process đang chạy |
| `is-active` | systemd đang quản lý một process active? | Không biết Spring Boot đã Ready |
| `ss` | TCP port 8080 có listening? | Không biết database/API logic thành công |
| `curl readiness` | Spring Boot readiness đã UP? | Không chứng minh mọi use case và ALB SG hoạt động |
| Synthetic API | Một luồng nghiệp vụ hoạt động | Không bao phủ mọi tenant và downstream |

Không dùng `ActiveState=active` làm duy nhất signal health của ALB. Một hệ có `/actuator/health/readiness` UP vẫn có thể lỗi riêng `POST /enrollments` khi RDS transaction pool cạn.

### 9.3. Các thao tác vòng đời

```bash
sudo systemctl start course-api
sudo systemctl stop course-api
sudo systemctl restart course-api
sudo systemctl disable course-api
sudo systemctl enable course-api
sudo systemctl reset-failed course-api

sudo journalctl -u course-api -f
```

`stop` là stop có chủ đích và `Restart=on-failure` sẽ không tự kích hoạt start lại ngay. `disable` không dừng process hiện tại; muốn cả hai cần stop và disable. `reset-failed` chỉ xóa trạng thái fail/rate limit **sau khi sửa nguyên nhân**, không giải quyết Exception Java.

### 9.4. systemd start limit

Với `StartLimitIntervalSec=300` và `StartLimitBurst=5`, một service khởi động thất bại liên tục sẽ bị giới hạn các lần start trong khoảng thời gian. `RestartSec=10s` là delay giữa các lần restart được phép, không có nghĩa cứ 10 giây systemd sẽ restart mãi dù đã hit start limit.

Nhận biết bằng `systemctl status`, journal có thông báo `Start request repeated too quickly`, `Result: start-limit-hit`; sau khi sửa config/Java path/permission, chờ qua window hoặc dùng `reset-failed` theo runbook.

## 10. Readiness và liveness với Spring Boot Actuator

### 10.1. Dependency và YAML

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Trong `application-prod.yml` đã có `management.endpoint.health.probes.enabled=true`. Với Spring Boot phiên bản hỗ trợ, kiểm:

```bash
curl -i http://127.0.0.1:8080/actuator/health
curl -i http://127.0.0.1:8080/actuator/health/liveness
curl -i http://127.0.0.1:8080/actuator/health/readiness
```

Mục tiêu là báo HTTP success khi ready và HTTP failure khi not ready. Với custom health statuses/HTTP mapping, phải kiểm response thực. Theo Spring Boot docs, `liveness` không nên phụ thuộc nhiều external systems như RDS: nếu database gặp sự cố, restart toàn bộ VMs/app replicas làm tình trạng xấu hơn. `readiness` có thể bao gồm external dependencies theo hợp đồng và degradation policy.

### 10.2. Boot lifecycle và ALB

```mermaid
sequenceDiagram
    participant SD as systemd
    participant J as JVM / Spring Boot
    participant H as Actuator Health
    participant LB as ALB Health Checker
    SD->>J: ExecStart java -jar
    Note over SD: Type=simple may become active immediately
    J->>J: Initialize context / beans / server
    LB->>H: GET /actuator/health/readiness
    H-->>LB: 503/DOWN while not ready
    J->>J: ApplicationStarted / ApplicationReady
    LB->>H: GET /actuator/health/readiness
    H-->>LB: 200/UP
    LB->>J: Begin forwarding business traffic
```

ALB chỉ gửi traffic nếu target health đã được cấu hình phù hợp; systemd không tự tích hợp với ALB. Trong khoảng startup, ALB chưa healthy phải giữ traffic ở các ECS instance khác. Với một ECS duy nhất, cần kế hoạch maintenance page/limited downtime.

### 10.3. Endpoint management trên port riêng

Nếu dùng `management.server.port=9090` khác `server.port=8080`, health management có thể UP dù main business port không nhận kết nối. Nếu ALB health checker thực sự cần kiểm main port, cấu hình `management.endpoint.health.probes.add-additional-paths=true` (khi release hỗ trợ) để có `/readyz` trên server chính, hoặc cung cấp endpoint readiness trên chính business port.

**Security:** Không expose Actuator `env`, `heapdump`, `loggers`, `threaddump`, `beans` cho public. Với response health, dùng `show-details: never` hoặc auth-scoped detail phù hợp; monitoring không cần biết database password/usernames.

Nguồn: [Spring Boot Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

## 11. Dừng Spring Boot đúng cách: SIGTERM và graceful shutdown

### 11.1. Các mốc cần đo

```mermaid
sequenceDiagram
    participant ALB as ALB
    participant SD as systemd
    participant JVM as Spring Boot
    participant REQ as Inflight HTTP request
    ALB->>ALB: Drain/remove target from new traffic
    SD->>JVM: SIGTERM
    JVM->>JVM: Close ApplicationContext
    JVM->>JVM: Stop accepting new requests (server-specific)
    JVM->>REQ: Allow in-flight completion within grace
    REQ-->>JVM: Response/commit
    JVM-->>SD: Exit cleanly
    Note over SD: TimeoutStopSec 45s is upper wait budget
```

**Quan trọng:** thứ tự thực tế giữa **ALB deregistration** và systemd SIGTERM không tự được điều phối. Để ít lỗi hơn, **drain target tại ALB trước**, đợi các requests đang xử lý/deregistration delay theo policy, sau đó restart service. Với single VM không có target thay thế, downtime là không tránh khỏi.

### 11.2. Cấu hình graceful shutdown

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

Spring Boot versions mới có graceful shutdown bật mặc định cho Tomcat/Jetty/Reactor Netty; vẫn ghi cấu hình rõ để thể hiện ý định. `TimeoutStopSec=45s` của systemd là deadline stop process; nó nên **lớn hơn** thời gian Spring Boot cần để hoàn thành in-flight requests và cleanup. Nếu timeout hệ thống bị chạm, systemd có thể gửi SIGKILL khiến transaction dở dang hoặc response bị reset.

Nguồn: [Spring Boot graceful shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html).

### 11.3. Vì sao không dùng `kill -9`?

- `SIGTERM` cho JVM đóng ApplicationContext, connection pools, flush logs/outbox theo lifecycle.
- `SIGKILL` (`kill -9`) không cho Java chạy cleanup; dùng làm biện pháp cuối khi hung, có incident tracking.
- `systemctl stop` gửi signal theo unit và quản lý process group/cgroup; đáng tin hơn kill theo PID đoán bằng `ps|grep`.
- Nếu Java code có non-daemon threads không dừng, cần kiểm shutdown hooks/ExecutorService và timeout.
- Không dùng `SuccessExitStatus=143` tùy tiện để che mã lỗi Java; systemd vốn coi signal SIGTERM clean, còn exit code 143 do ứng dụng tự trả cần được điều tra.

### 11.4. Transaction và message consumer

Graceful shutdown không đủ nếu request `POST /enrollments` đã commit RDS nhưng HTTP response bị mất, client retry và tạo bản ghi trùng. Cần idempotency key, unique constraint, transaction/outbox, timeout nhất quán. Nếu app chạy message consumers, khi stop cần ngừng nhận **new messages**, ack sau commit, đợi in-flight bounded và cho phép redelivery idempotent.

## 12. journald, logs và SLS

### 12.1. stdout/stderr vào journal

Với `StandardOutput=journal` và `StandardError=journal` trong unit, logs của console app được systemd-journald thu nhận. Trong ứng dụng Spring Boot, dùng Logback/SLF4J console appender có timestamps, log levels, traceId và cấu trúc JSON nếu hạ tầng quan sát hỗ trợ.

```bash
sudo journalctl -u course-api.service -b --no-pager
sudo journalctl -u course-api.service -n 200 --no-pager
sudo journalctl -u course-api.service --since "30 minutes ago"
sudo journalctl -u course-api.service -f
sudo journalctl -u course-api.service -p warning --since today
```

`-b` giới hạn boot hiện tại. Journald có thể lưu volatile nếu persistent journal chưa được cấu hình; **không mặc định** logs tồn tại sau reboot hoặc không bị dọn do giới hạn disk. Cấu hình retention/size trong journald theo OS policies, không giữ logs không giới hạn trên system disk ECS.

### 12.2. Vì sao tránh `nohup.out`?

- Dễ mất logs khi process chạy từ đường làm việc khác hoặc file permissions sai.
- Không có journal unit metadata, boot ID, PID, systemd status correlation.
- Dễ tăng dung lượng không hạn chế nếu không có logrotate.
- Có thể chứa secret khi bật DEBUG HTTP/SQL/config.
- Khó gửi tập trung lên SLS khi scale nhiều ECS.

Nếu nghiệp vụ cần file logs riêng, dùng `LogsDirectory=course-api` và logrotate/Logback rolling policy, phân quyền chặt. Không in toàn bộ request body chứa PII/student records.

### 12.3. Đồng bộ về Alibaba Cloud SLS

Trên ECS có thể cài **Logtail** hoặc agent được duyệt để gom logs app/journald, sau đó gửi tới **Simple Log Service (SLS)**; kiểm phương thức thu journald thực tế của agent và OS version. CloudMonitor thu ECS CPU/memory/disk/network metrics và có thể tạo alerts. Trong SLS:
- Có fields `service, release, instanceId, traceId, requestId, route, status, duration`.
- **Không** index AccessKey/password/session token, ID học viên thô nếu không được phép.
- Retention theo compliance; giới hạn ingest volume và indexing cost.
- Gắn release version giúp phân biệt lỗi trước/sau deployment.
- Từ nhật ký `systemd` vẫn cần trace business requests để đo p95/5xx.

Nguồn: [Alibaba Cloud Cloud Assistant and Cloud O&M](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-10), [Simple Log Service documentation](https://www.alibabacloud.com/help/en/sls/).

## 13. systemd hardening và quyền file

### 13.1. Vì sao unit phải chạy non-root?

Một lỗ hổng RCE trong Spring API chạy với user `courseapi` bị giới hạn hơn nhiều so với chạy root. Nếu JAR và unit file root-owned, attacker không dễ sửa binary để bám trụ. Tuy nhiên, user `courseapi` vẫn có thể đọc config và truy cập network/RAM role theo app privileges; phải thiết kế IAM và egress riêng.

### 13.2. Những directive hardening mẫu

| Directive | Tác dụng | Rủi ro triển khai |
|---|---|---|
| `User/Group=courseapi` | Bỏ quyền root | App thiếu file permissions nếu layout sai |
| `NoNewPrivileges=true` | Không tăng đặc quyền qua exec | Những helper setuid có thể lỗi |
| `PrivateTmp=true` | Namespace tmp riêng | App không chia sẻ `/tmp` với process khác |
| `ProtectSystem=strict` | Mount filesystem read-only trong service | App ghi ngoài state dirs bị EROFS |
| `ProtectHome=true` | Giấu `/home`, `/root` | JAR đặt ở home sẽ không đọc được |
| `StateDirectory=course-api` | Tạo `/var/lib/course-api` writable | Phải lưu data đúng path |
| `UMask=0027` | New files hạn chế group/other | File shared với process khác có thể thiếu quyền |
| `LimitNOFILE=65535` | Raise fd soft/hard | Tài nguyên kernel/RAM vẫn hữu hạn |

Không bật hàng loạt `PrivateDevices, ProtectKernelTunables, RestrictAddressFamilies, SystemCallFilter` mà không thử với SSL, DNS, IPv6, JFR/profiler, native libraries và Java sockets. Hardening phải kiểm trên bản OS thật và regression tests.

### 13.3. Debug lỗi quyền sau hardening

```bash
namei -l /opt/course-api/current.jar
sudo -u courseapi test -r /opt/course-api/current.jar
sudo -u courseapi test -r /etc/course-api/application-prod.yml
sudo systemctl status course-api -l --no-pager
sudo journalctl -u course-api -b -p err --no-pager
```

Nếu `ProtectSystem=strict` gây `Read-only file system` khi app ghi `/opt` hoặc `/etc`, chuyển dữ liệu về `/var/lib/course-api` hoặc cấp quyền ghi **chỉ cho đúng path** bằng `ReadWritePaths=`, không remove toàn bộ protections. Nếu dùng Spring Boot embedded Tomcat tạo temporary files, `PrivateTmp` vẫn cho ghi `/tmp` riêng của service.

### 13.4. Linux permissions, IAM và SG là ba lớp riêng

- Linux user kiểm file/process privileges **trên VM**.
- RAM role kiểm Alibaba Cloud APIs (OSS, ECS, KMS), không phải `chmod` cho JAR.
- SG/VPC kiểm allowed network sources/ports, không thay SQL authentication/RBAC.
- App Spring Security vẫn phải kiểm user/tenant/object privileges.
- Runtime Linux không nên giữ long-lived root AccessKey; dùng [ECS instance RAM role](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance).

## 14. Heap, CPU, memory và tối ưu JVM trên ECS

### 14.1. Heap không bằng toàn bộ resident memory

```text
ECS available memory
  = JVM Java heap (Xmx)
  + metaspace/code cache/native allocations
  + direct buffers/TLS/network libraries
  + thread stacks
  + OS daemons + page cache
  + monitoring/Cloud Assistant agents
  + headroom for transient spikes
```

Ví dụ ECS có 2 GiB RAM, chọn `-Xmx512m` chỉ là điểm bắt đầu cần đo. `-Xmx=1.8g` trên máy 2 GiB thường nguy hiểm do native memory và OS overhead. Với JDK 17, có thể dùng `-XX:MaxRAMPercentage` theo container/cgroup detection, nhưng **không vừa dùng `Xmx` cố định vừa mong percentage điều khiển heap**; cần chọn một chính sách rõ và test.

### 14.2. CPU, threads, file descriptors

```bash
free -h
ps -eo pid,user,%cpu,%mem,rss,comm --sort=-rss | head
sudo systemctl show course-api -p MainPID -p MemoryCurrent -p TasksCurrent
cat /proc/sys/fs/file-max
sudo ss -s
```

`-Xmx` thấp có thể gây GC churn/p99 tăng; quá cao có thể OOMKill VM/service. Spring/Tomcat thread pool, HikariCP connections, HTTP client pool và RDS max connections phải phối hợp. `LimitNOFILE` cao không tạo ra backend throughput nếu RDS pool chỉ 10 connections và queries chậm.

### 14.3. systemd resource control (tùy OS)

Sau benchmark, có thể cân nhắc các directive như `MemoryMax=`, `CPUQuota=` hoặc `TasksMax=` trên systemd/cgroup thực tế. **Không chép một limit từ blog vào production** mà chưa kiểm systemd 239, cgroups v1/v2, JVM awareness, Linux OOM killer và task load. Một memory cap quá thấp có thể kill JVM rồi Restart=on-failure tạo crash loop.

### 14.4. JVM OOM và automatic restart

`-XX:+ExitOnOutOfMemoryError` khiến JVM exit khi Java heap OOM theo cơ chế JVM, để systemd có thể restart. **Không chữa memory leak**: tăng số lần restart vừa mất in-flight requests vừa gây p99 spikes. Cần heap dump/JFR **trong môi trường có kiểm soát**, nơi lưu đủ dung lượng/quyền và không chứa dữ liệu nhạy cảm; root cause phải được sửa.

### 14.5. Quyết định SLO trước khi chỉnh GC

Theo dõi CPU, memory RSS, GC pause, allocation rate, JVM live threads, HikariCP pending, p95/p99, HTTP 5xx. JDK 17 mặc định thường dùng G1 GC; không chuyển sang ZGC/Shenandoah hay đặt hàng chục GC flags chỉ vì có sẵn. Thay một biến mỗi lần, load test với request mix thực tế, lưu config/metrics trước–sau.

## 15. Network: ECS security group, ALB và localhost

### 15.1. Hai mô hình

| Mô hình | App bind | Ai kết nối | Nên mở security group? |
|---|---|---|---|
| ALB → ECS direct target | `0.0.0.0:8080` hoặc private NIC | ALB backend/source | Chỉ cho ALB vào 8080 |
| Nginx cùng ECS → Spring Boot | `127.0.0.1:8080` | Nginx local proxy | Không cần mở 8080 inbound |
| ECS khác trong VPC → app | private NIC port | SG/VPC service caller | Chỉ source SG được phép |
| Internet → Spring direct 8080 | Public bind | Bất kỳ người dùng | **Không khuyến nghị** |

Ngay cả khi SG chặn public port 8080, ứng dụng vẫn cần authentication/RBAC/tenant checks. ALB target health được cấu hình port/path/timing; không tự biết `systemd`. Nếu dịch vụ có WebSocket/long polling, cần ALB idle timeout và drain budget phù hợp.

### 15.2. ALB health check và target registration

- Health check nên dùng một HTTP endpoint phù hợp, ví dụ `/actuator/health/readiness` hoặc `/readyz`, chấp nhận 200 khi Ready.
- Port backend phù hợp service port; kiểm `server.address`, `SERVER_PORT` và SG source.
- Nếu target marked unhealthy, ALB không nên gửi traffic mới theo routing policy; cần kiểm actual ALB target group behavior thay vì đoán.
- Đừng đăng ký một private IP không routable/SG sai rồi sửa bằng cách mở 8080 toàn Internet.
- Nếu dùng TLS từ ALB đến backend, phải cấu hình HTTPS/cert/health tương ứng; TLS terminate tại ALB không tự mã hóa đoạn ALB→ECS.

### 15.3. ALB draining trước restart

Trong multi-instance deployment, remove/drain ECS target cũ trước khi `systemctl restart`, đợi drain hết active requests/ALB policy, sau đó restart, đợi readiness success và thêm target trở lại. Trong single instance deployment, không có target thay thế nên application vẫn có downtime. “systemd Restart=on-failure” không phải high availability.

## 16. Secrets Manager/KMS và ECS RAM instance role

### 16.1. Vai trò Cloud IAM

Một ứng dụng dùng OSS SDK nên gắn RAM instance role với quyền `oss:GetObject` trên bucket/prefix cần thiết, không nhúng `AccessKeyId/AccessKeySecret` trong `runtime.env`. IAM role chỉ cho phép cloud APIs, không tạo user Linux; user Linux `courseapi` vẫn cần permission đọc JAR/config và quyền network.

Alibaba Cloud hướng dẫn gắn **một RAM role cho mỗi ECS instance** và lấy temporary STS credentials với metadata access hardening. Nếu Java và các tác vụ khác cùng VM cần quyền khác nhau, role gắn VM thường là ranh giới chung: cân nhắc tách workloads/instances thay vì đưa tất cả quyền vào một role. <https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance>

### 16.2. RDS password rotation

- Không lưu DB password nguyên văn trong Git/JAR hoặc unit readable tất cả.
- Nếu dùng file secret, owner root, group courseapi và mode `0640`, tránh backup/log không kiểm soát.
- Nếu dùng Alibaba Cloud Secrets Manager, Java app với role fetch secret khi start/refresh; thiết kế cache TTL, retry khi KMS unavailable và rotation không làm mất mọi connections.
- Không log JDBC URL kèm password; nếu cần debug config chỉ in masked values.
- Tách user RDS read/write/schema migration; course-api runtime không nên có `DROP DATABASE` nếu không cần.

### 16.3. Metadata endpoint và SSRF

Tấn công SSRF ở app có thể dẫn đến truy vấn instance metadata/role credentials nếu protections không chặt. Dùng metadata access hardening được khuyến nghị trong ECS, hạn chế arbitrary outbound URLs và private network egress, không cho browser gọi proxy đến metadata IP. Không dùng permanent Alibaba root AccessKey để “đơn giản hóa” lab production.

## 17. Release JAR có version và atomic symlink

### 17.1. Vì sao không ghi đè `current.jar` ngay?

Nếu pipeline ghi JAR mới thẳng vào file đang được JVM sử dụng, deployment có thể để lại JAR corrupt khi transfer ngắt, đồng thời mất bản trước để rollback. Tốt hơn là:

```text
/opt/course-api/releases/course-api-1.2.2.jar  # immutable previous
/opt/course-api/releases/course-api-1.2.3.jar  # immutable new
/opt/course-api/current.jar -> releases/course-api-1.2.3.jar
```

Link có thể đổi nguyên tử bằng **tạo symlink tạm và rename cùng filesystem**, rồi restart process. Linux JVM đang chạy đọc JAR cũ không tự đổi code chỉ vì link thay; restart cần thiết.

### 17.2. Staging, checksum và ownership

```bash
# Giả định CI đã chuyển JAR qua artifact repo/OSS nội bộ thành:
# /tmp/course-api-1.2.3.jar ; không lấy JAR từ nguồn công cộng tùy ý.
sha256sum /tmp/course-api-1.2.3.jar
# Đối chiếu với checksum đã ký/phê duyệt trong release manifest.
sudo install -o root -g courseapi -m 0640 \
  /tmp/course-api-1.2.3.jar \
  /opt/course-api/releases/course-api-1.2.3.jar
ls -l /opt/course-api/releases/
```

Bước validate checksum cần so khớp giá trị từ CI/trusted manifest; **chỉ chạy `sha256sum` để xem mã băm không chứng minh artifact đáng tin**. Không thực thi JAR chưa qua checksum/signature/SBOM validation.

### 17.3. Đổi symlink không có cửa sổ thiếu file

```bash
# Cùng filesystem /opt/course-api, tạm tạo tên riêng tránh conflict.
sudo ln -s /opt/course-api/releases/course-api-1.2.3.jar \
  /opt/course-api/current.jar.next
sudo mv -Tf /opt/course-api/current.jar.next \
  /opt/course-api/current.jar

readlink -f /opt/course-api/current.jar
sudo systemctl restart course-api.service
```

`mv -T` trên GNU coreutils thực hiện rename thay tên link ở cùng filesystem. Nếu `current.jar.next` đã tồn tại từ lần deploy dở, phải kiểm và dọn **chính xác** link staging đó trước khi chạy lại; không xóa wildcard. Không dùng `ln -sfn` rồi coi thao tác xóa-link-tạo-link mặc nhiên nguyên tử trong mọi hệ.

### 17.4. Health gate sau restart

```bash
sudo systemctl is-active --quiet course-api.service
curl --fail --silent --show-error \
  http://127.0.0.1:8080/actuator/health/readiness
sudo journalctl -u course-api -b --since "5 minutes ago" --no-pager
```

Đây chỉ là **một lần kiểm**; production cần poll với deadline/backoff, synthetic business health, ALB target registration/latency and error budget. Nếu failure, rollback trước khi mở lại traffic.

## 18. Rollback và release retention

### 18.1. Quay về bản cũ

Giả sử bản `1.2.2` đã được xác nhận an toàn và còn nguyên:

```bash
sudo ln -s /opt/course-api/releases/course-api-1.2.2.jar \
  /opt/course-api/current.jar.rollback
sudo mv -Tf /opt/course-api/current.jar.rollback \
  /opt/course-api/current.jar
sudo systemctl restart course-api.service
sudo systemctl status course-api --no-pager
curl --fail --silent --show-error \
  http://127.0.0.1:8080/actuator/health/readiness
```

**Rollback JAR không tự rollback database schema hoặc OSS data**. Nếu release mới đã migrate RDS không backward-compatible, bản cũ có thể lỗi ngay. Thiết kế database **expand–migrate–contract**, kiểm compatibility với ít nhất N-1 release, có backup và migration rollback plan riêng. Không restore database production tùy ý chỉ để app startup.

### 18.2. Rollback phải đi qua cùng security checks

- Không dùng bản JAR cũ có CVE nghiêm trọng nếu đã bị revoke.
- Không mở secrets/permissions quá mức để “cho bản cũ chạy”.
- Giữ release history có checksum, deploy actor, timestamp, ticket và signed approval.
- Sau rollback, đo HTTP error rate, p95 latency, DB pool, OSS access, ALB target health.
- Nếu service có message consumers, quay về version cũ phải kiểm event schema/consumer offsets.

### 18.3. Giữ bao nhiêu release?

Giữ vài release gần đây theo retention policy và disk space; không xóa bản đang chạy hoặc bản trong rollback window. Với system disk nhỏ, release jars/heap dumps/journald có thể lấp disk; theo dõi `df` và `du`, cleanup theo manifest rõ thay vì `rm -rf /opt/course-api/releases/*`.

## 19. Dùng Alibaba Cloud Cloud Assistant để triển khai

### 19.1. Vì sao dùng Cloud Assistant?

Alibaba Cloud **Cloud Assistant** chạy Shell commands và quản lý ECS instance mà không nhất thiết mở SSH inbound; tích hợp RAM permissions, instance scope, resource group/tags và logs thực thi. Agent thường được cài sẵn trên các public ECS images hiện đại, nhưng vẫn phải kiểm trạng thái agent trước khi thao tác.

Nguồn: [Cloud Assistant overview, 09/2026](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-10), [Run Cloud Assistant commands, 2026](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-immediate-execution-feature).

### 19.2. Không dùng Send File cho JAR lớn

Theo tài liệu Alibaba Cloud **11/08/2026**, chức năng **Upload a file** qua Cloud Assistant gửi file tối đa **24 KB**; chức năng này phù hợp unit file/YAML/script nhỏ, **không** phù hợp Spring Boot fat JAR thường vài chục MB. Đưa JAR từ private OSS/artifact repo bằng pipeline/instance RAM role hoặc phương tiện phân phối file đã được phê duyệt; Cloud Assistant chỉ kích hoạt **lệnh xác minh checksum, cài release và restart**.

Nguồn: [Upload a file to ECS — 24 KB limit](https://www.alibabacloud.com/help/en/ecs/user-guide/upload-files-to-ecs-instances).

### 19.3. Quy trình với Cloud Assistant

1. CI build JAR và release manifest, chạy tests/security scan.
2. Publish artifact vào **private OSS bucket** hoặc repository signed.
3. Ghi `releaseId`, checksum, Region, ECS target tags, người phê duyệt.
4. Cloud Assistant với RAM role O&M giới hạn `ecs:RunCommand` và target instances được duyệt.
5. Trên VM, tải artifact bằng workload identity/authorized pipeline, verify SHA-256.
6. Cài bản mới immutable dưới `/opt/course-api/releases`, update symlink.
7. Nếu ALB multi-node, đưa target vào drain trước restart.
8. `systemctl restart`, poll readiness có deadline và rollback nếu lỗi.
9. Đánh dấu ALB target healthy, quan sát p95/5xx/restarts.
10. Ghi report/command invocation status, cleanup staging files theo retention policy.

**Bảo mật:** Cloud Assistant commands có thể chạy với quyền cao (mặc định root theo một số hình thức), nên giới hạn IAM, target tags, command content, execution user và audit. Cloud Assistant không tự biến arbitrary shell script thành an toàn. Nếu SSH không cần thiết, Session Manager có thể giảm nhu cầu mở TCP 22 inbound.

Nguồn: [Run commands as non-root via RAM](https://www.alibabacloud.com/help/en/ecs/user-guide/run-cloud-assistant-commands-as-a-regular-user), [Session Manager on ECS](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-an-instance-by-using-session-manager-1).

### 19.4. Đừng coi Cloud Assistant `RunCommand` accepted là deploy xong

`RunCommand` là **asynchronous ECS OpenAPI**. Khi dùng Java SDK/CLI làm automation, phải kiểm `DescribeInvocations`/`DescribeInvocationResults` để biết command hoàn tất và exit code, **sau đó** kiểm `systemctl` + readiness + ALB target health. Một RunCommand trả HTTP 200 không chứng minh Java đang chạy tốt. <https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runcommand>

## 20. Auto-start sau reboot và recovery policy

### 20.1. `systemctl enable` là cấu hình boot

```bash
sudo systemctl enable course-api.service
sudo systemctl is-enabled course-api.service
sudo systemctl list-unit-files | grep 'course-api'
```

Với `WantedBy=multi-user.target`, service được kéo vào normal multi-user boot. Đây không phải hành vi daemon chạy độc lập sau khi VM đã stop. Nếu ECS ở trạng thái `Stopped`, systemd không thể khởi động ứng dụng; khi ECS được start, service mới chạy khi OS boot.

Alibaba Cloud cũng có hướng dẫn dùng systemd để auto-start service khi ECS bắt đầu từ **Economical Mode**. <https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-scheduled-startup-or-shutdown-feature-to-reduce-costs>

### 20.2. Kiểm reboot có kiểm soát

Trên sandbox và chỉ trong maintenance window:

```bash
sudo systemctl is-enabled course-api
sudo reboot
```

Sau khi VM khởi động lại, truy cập qua **Session Manager/SSH đã bảo vệ** và kiểm:

```bash
systemctl is-active course-api
sudo systemctl status course-api --no-pager
sudo journalctl -u course-api -b -n 100 --no-pager
curl --fail --silent --show-error \
  http://127.0.0.1:8080/actuator/health/readiness
```

**Không thực hiện reboot trên ECS đang phục vụ production một mình**, vì mất mọi in-flight requests và có downtime. Với nhiều instances, drain khỏi ALB trước reboot rồi re-enable khi Ready.

### 20.3. Nguyên nhân tự khởi động thất bại

- Java binary ở đường cũ sau OS patch/update.
- JAR symlink trỏ release bị xóa.
- `EnvironmentFile` thiếu hoặc không UTF-8.
- Config secret chưa được mount/fetch kịp sau boot.
- DB/DNS/metadata service chưa ready lúc JVM start.
- Disk full hoặc permission đổi sau restore snapshot.
- `Restart=on-failure` hit start limit.
- JVM crash do insufficient RAM hoặc invalid JVM flag.

**Không dùng fixed `sleep 60` làm giải pháp chuẩn** cho lỗi phụ thuộc start order; dùng bounded retry/backoff trong app, probes và alert, thay vì chờ bằng shell vô hạn.

## 21. Rolling deploy nhiều ECS với ALB

### 21.1. Single ECS và multi-ECS

| Thiết kế | Khi deploy/restart | Sẵn sàng |
|---|---|---|
| 1 ECS + systemd | Downtime từ khi Java stop đến khi Ready | Phù hợp POC/ứng dụng chấp nhận downtime |
| 2+ ECS sau ALB | Drain và cập nhật từng instance | Có thể giữ traffic nếu còn đủ healthy targets |
| ECS Auto Scaling + ALB | Thay instance theo image/user data/template | Cần kiểm warm-up/health/capacity/billing |
| Blue-green hai target groups | Chuyển traffic theo deployment gate | Tốn capacity gấp đôi trong cutover |
| ACK/SAE | Managed deployment workflows | Product khác, vẫn cần readiness/retry |

systemd không có orchestrator để thay toàn bộ một Auto Scaling group. Nếu triển khai nhiều ECS, pipeline/Cloud Assistant/OOS/Auto Scaling phải biết **thứ tự**, số lượng tối thiểu healthy và health gate.

### 21.2. Timeline rolling update

```mermaid
sequenceDiagram
    participant PIPE as Release pipeline
    participant ALB as ALB target group
    participant A as ECS-A / systemd
    participant B as ECS-B / systemd
    PIPE->>ALB: Drain ECS-A target
    ALB->>ALB: Send new requests to ECS-B
    PIPE->>A: Install JAR, update symlink, restart
    A-->>PIPE: systemd active
    PIPE->>A: GET readiness + synthetic API
    A-->>PIPE: Ready / healthy
    PIPE->>ALB: Enable ECS-A target
    ALB->>ALB: Verify health threshold
    PIPE->>ALB: Drain ECS-B
    PIPE->>B: Install and restart
    B-->>PIPE: Ready
    PIPE->>ALB: Enable ECS-B
```

### 21.3. Những điều cần đo khi rollout

- Số `healthy targets` còn lại tại mọi thời điểm.
- Năng lực CPU/RAM/RDS connections khi chỉ còn N-1 instances.
- ALB deregistration delay và connections đang chạy.
- Time-to-ready của mỗi release, JVM warm-up/GC/DB pool.
- p95/p99 API, 5xx, connection reset và retry multiplier.
- Code/schema backward compatibility nếu v1 và v2 phục vụ đồng thời.
- Thời gian rollback từng target/Region/AZ.

**Không cập nhật tất cả nodes song song** nếu HA mục tiêu là phục vụ liên tục. Khi một target mới fail health, dừng rollout và rollback target đó; không tiếp tục đẩy bản xấu lên các nodes còn healthy.

## 22. Quan sát service, cảnh báo và SLO

### 22.1. Metrics cần theo dõi

| Metric (tên gợi ý) | Nguồn | Ý nghĩa |
|---|---|---|
| `systemd_unit_active` | systemd/agent script | Process health |
| `systemd_restarts_total` | systemd/journal scrape | Crash loop |
| `jvm_memory_used_bytes` | Micrometer/OTel | Heap/metaspace |
| `jvm_gc_pause_seconds` | Micrometer | GC impact |
| `process_resident_memory_bytes` | Process metrics | RSS/native memory |
| `process_cpu_usage` | Process/CloudMonitor | CPU throttling |
| `http_server_requests_seconds` | Spring/OTel | Route throughput and latency |
| `http_5xx_total` | App/ALB | Errors |
| `spring_readiness_up` | Synthetic/Actuator check | Application readiness |
| `alb_healthy_targets` | ALB monitoring | Serving capacity |
| `rds_pool_pending` | HikariCP | DB bottleneck |
| `oss_sdk_errors_total` | App metrics | OSS access/network/permissions |
| `disk_available_bytes` | CloudMonitor | Disk full risk |
| `deploy_duration_seconds` | Pipeline | Deployment lead time |
| `deploy_rollback_total` | Pipeline/SLS | Change failure rate |

Tên metrics trên **là khuyến nghị**, không khẳng định mọi metric có sẵn trong CloudMonitor mà không cài agent hoặc exporter. Một bảng hiệu quả phải liên kết `releaseId`, ECS instance ID, ALB target group, JVM p95, SG changes và RDS/OSS errors.

### 22.2. SLO giả định

```text
Course API availability target:              99.9% monthly
ALB healthy backend target count:            >= 2
Readiness after restart p95:                 < 60 seconds
GET /v1/courses p95:                         < 200 ms
POST /v1/enrollments p95:                    < 400 ms
Crash loop / start-limit-hit:                0 unresolved
Deployment 5xx error budget:                 approved per change window
Rollback decision deadline:                 < 5 minutes
```

Các số là **giả định cho lớp học**, không phải Alibaba Cloud SLA. Nếu warm-up hoặc DB migrations khiến startup vượt 60 giây, không ép service báo Ready sớm để “đạt KPI”: phải sửa readiness, capacity và SLO trên bằng chứng.

### 22.3. Alert tối thiểu

- Unit `failed` hoặc `start-limit-hit`.
- ALB healthy targets dưới mức tối thiểu.
- Readiness DOWN hoặc p95 time-to-ready quá cao.
- CPU/RSS memory/GC pause tăng bất thường, OOM kill.
- `5xx`/latency/RDS pool pending/OSS SDK error spikes.
- Disk usage > threshold trước khi journald/JAR releases đầy.
- Secret/STS refresh errors, SG rule thay đổi ngoài change window.
- Deploy rollback rate cao hoặc release ID mismatch giữa instances.

### 22.4. Log cấu trúc và PII

Log line nên có timestamp, log level, service/release, traceId, requestId, route template, status/latency, **không** có JWT/AccessKey/password, request bodies học viên hay raw object OSS signed URLs. Trong SLS hạn chế retention và index fields theo compliance, không dùng label Prometheus theo mỗi user ID (high cardinality).

## 23. Chi phí và vận hành ECS so với managed runtime

### 23.1. TCO model

```text
Monthly Java-on-ECS TCO =
    ECS compute (instance size, billing mode, active hours)
  + ESSD/system disk/data disks and snapshots
  + EIP/ALB/NAT/traffic and cross-AZ transfer
  + OSS/RDS/API access, data and transactions
  + SLS ingest/index/retention, CloudMonitor agents
  + ECS backup/patching/security hardening
  + release pipeline, rollback, on-call and incident response
```

Không đưa ra giá USD cố định vì phụ thuộc Region/CPU/RAM/disk, Pay-as-you-go/Subscription/Savings Plans, network/ALB traffic. Dùng [Alibaba Cloud Pricing](https://www.alibabacloud.com/pricing) và Cost Management/Billing thực.

### 23.2. Tối ưu chi phí không chỉ giảm Xmx

Giảm Xmx quá mạnh có thể tạo GC spikes, làm p95 cao và tăng CPU; tăng VM size chỉ vì một memory leak chưa được điều tra lãng phí. Đo CPU/RSS/heap/metaspace/IOPS trước khi right-size. Với traffic có chu kỳ:
- Multi-AZ HA có phí thêm nhưng giảm outage risk.
- Dùng ECS scheduled start/stop cho **lab/dev** có thể tiết kiệm compute theo Economical Mode; disk/EIP/snapshot vẫn có phí.
- Không tự stop ECS production 24/7 chỉ để giảm bill mà không có mô hình phục vụ khác.
- Logs verbose DEBUG trên hàng triệu requests có thể phát sinh phí SLS đáng kể.

### 23.3. Systemd không thay scaling

`Restart=on-failure` giúp 1 process sống lại, không tự tăng số replicas khi QPS tăng hoặc RDS pool đầy. Nếu một ECS đạt 90% CPU liên tục, cần scale-up/scale-out với ALB/Auto Scaling và database capacity; thêm restart chỉ khiến downtime lặp.

## 24. Lab A — Dựng service từ đầu trên ECS sandbox

**Mục tiêu:** một ECS Linux có Spring Boot JAR được quản lý bằng systemd, tự chạy sau boot và không có root process.

### 24.1. Điều kiện

- Một ECS **lab có owner** và VPC/SG được cấp phép; không thao tác VM production.
- Alibaba Cloud Linux 3, Java 17/21 phù hợp, có đủ RAM/disk; Cloud Assistant hoặc SSH từ trusted IP.
- Artifact JAR đã build/test, release version, trusted checksum; không cần dữ liệu học viên thật.
- Cấu hình DB/OSS mock hoặc sandbox/đúng RAM instance role.
- Log retention/cleanup budget, không tạo EIP/public IP nếu không cần.

### 24.2. Bài thực hành

1. Kiểm `cat /etc/os-release`, `systemctl --version` và RAM/disk.
2. Cài Dragonwell/OpenJDK bằng official repository; `java -version`.
3. Tạo Linux group/user `courseapi`, thư mục /opt và /etc đúng `0750`.
4. Tạo `runtime.env` chỉ chứa nonsecret và `application-prod.yml` Actuator/readiness.
5. Đưa JAR đã checksum vào `releases/course-api-1.2.3.jar`, `root:courseapi 0640`.
6. Tạo symlink `current.jar` tới release JAR bằng temporary link + rename.
7. Cài `course-api.service`, `systemd-analyze verify` và `daemon-reload`.
8. `systemctl enable --now course-api`.
9. `systemctl status`, `journalctl`, `ss` và `curl readiness`.
10. Kiểm Java chạy `User=courseapi`, không root; xác minh unit file/app JAR root-owned.
11. Gọi một endpoint business giả; ghi release/HTTP status/latency.
12. Tắt VM sandbox sau khi lưu evidence nếu không cần tiếp tục, và kiểm billing.

### 24.3. Tiêu chí đạt

- systemd unit enabled + active, JVM MainPID đúng.
- Readiness 200 khi app ready và business request trả kết quả đúng.
- Không cần public inbound port 8080.
- File JAR không bị user courseapi sửa; journal có logs mà không chứa secrets.
- `StartLimitBurst/RestartSec` được hiểu đúng, không tắt protections để “chạy cho được”.

## 25. Lab B — Restart, reboot và graceful shutdown

**Mục tiêu:** kiểm rõ ba vòng đời **systemctl restart**, **ECS reboot** và **graceful HTTP draining**.

### 25.1. Restart

1. Ghi current PID, release ID, status, readiness.
2. Gửi một GET có latency giả (dưới 30 giây) tới môi trường lab.
3. Gọi `sudo systemctl restart course-api` từ session quản trị được phép.
4. Quan sát SIGTERM, Spring shutdown logs, in-flight GET completion/connection reset.
5. Xác minh PID đổi và readiness trở lại UP.
6. Ghi downtime, HTTP 5xx, request duration, StartLimit status.

### 25.2. Reboot

1. Xác minh `systemctl is-enabled=enabled`.
2. Trên ECS lab có thể bị gián đoạn, thực hiện `sudo reboot`.
3. Kiểm Cloud Assistant/Session Manager kết nối lại.
4. `journalctl -u course-api -b` và Actuator readiness.
5. Xác minh app dùng đúng profile/secrets/Java path, không lệ thuộc shell user.
6. Ghi boot-to-ready latency và chi phí runtime nếu lab ngừng sau test.

### 25.3. Thảo luận

- Vì sao SIGTERM khác SIGKILL?
- Vì sao systemd active xuất hiện trước readiness?
- Tại sao một ECS duy nhất không thể zero-downtime restart?
- Nếu RDS unavailable khi reboot, nên dùng retry/backoff/health hay cứ restart VM?
- Khi timeout, user retry POST có thể double-submit; cần idempotency.

## 26. Lab C — Unit hardening và negative tests

**Mục tiêu:** chứng minh service không cần root và hardening không làm app mất quyền cần thiết.

1. Kiểm `id courseapi`, `stat`/`namei -l` của JAR, config và unit.
2. Verify user `courseapi` có quyền đọc JAR/config nhưng **không sửa/xóa** được release.
3. Bật `ProtectSystem=strict`, `ProtectHome=true`, `NoNewPrivileges=true` và `PrivateTmp=true`.
4. Thử ghi file từ app lab vào `/opt/course-api` → phải bị chặn.
5. Thử ghi vào `/var/lib/course-api` → phải được phép nếu app có nhu cầu thật.
6. Thử đọc `/root/private` → phải bị chặn (không dùng dữ liệu nhạy cảm thật).
7. Verify RDS/OSS SDK vẫn hoạt động với RAM role và network controls.
8. Kiểm không có AccessKey/password trong unit, environment file, journal/SLS.
9. Kiểm `/actuator/env` và `/actuator/heapdump` không public.
10. Thử thiếu file `runtime.env` trong lab, quan sát lỗi startup và runbook.
11. Khôi phục config baseline sau test; không bỏ sandbox protections chỉ để che permission errors.

**Không thực hiện các negative tests xâm nhập trên tài khoản/VM của người khác hoặc tạo workload độc hại.** Dùng file giả, quyền hạn của tài khoản lab và ghi evidence.

## 27. Lab D — Nâng cấp release, rollback và database compatibility

### 27.1. Từ v1.2.2 sang v1.2.3

1. Chuẩn bị hai JAR lab cùng Java target và fake DB schema tương thích.
2. Verify checksum/signature của release mới trước khi cài.
3. Cài JAR vào `/opt/course-api/releases`, không xóa bản cũ.
4. Ghi rollback symlink target ban đầu.
5. Update symlink bằng temp link + `mv -Tf`, restart service.
6. Wait readiness với deadline; ghi release ID từ `/actuator/info` nếu configured.
7. Gửi synthetic GET và POST idempotent trên dữ liệu lab.
8. Nếu v1.2.3 lỗi startup, đổi symlink về v1.2.2, restart.
9. Xác minh business health và ALB registration sau rollback.
10. Thử migration schema tương thích ngược, phân tích vì sao rollback JAR không tự revert DB.

### 27.2. Canary ở quy mô nhiều ECS

- Đưa một ECS target ra khỏi ALB, deploy/check/đưa trở lại.
- Đo p95/5xx, chỉ tiến tới target thứ hai khi first target healthy trong khoảng ổn định.
- Với release lỗi trên canary, rollback target đó và **dừng** rollout; không đẩy lỗi sang toàn fleet.
- Khi dùng Auto Scaling, cập nhật image/startup template theo quy trình mới; nếu không, instance mới scale-out có thể chạy release cũ.

### 27.3. Điều kiện thành công

- Không có release JAR corrupt hoặc symlink missing.
- Rollback reproducible, không cần nhớ lệnh “đã làm thử”.
- DB schema compatible N-1 và các hợp đồng API/messages vẫn hoạt động.
- Checksums, tags, deploy actor, change ticket và health gates có audit.

## 28. Lab E — ALB nhiều ECS và kiểm failure

**Mục tiêu:** hiểu systemd chỉ đảm bảo process từng host, ALB mới chia traffic và giúp tiếp tục phục vụ qua một host bị restart.

1. Provision hoặc sử dụng **hai ECS lab** đã được owner cho phép, cùng service version và cấu hình.
2. Tạo ALB server group/target group, port 8080 private, SG chỉ cho ALB vào backend.
3. Health check HTTP đúng route/probes; xác minh cả hai targets healthy.
4. Gửi HTTP synthetic GET qua ALB; lưu `servedBy`/instanceId bằng response header **lab-only**.
5. Drain/remove ECS-A khỏi target group.
6. Restart service trên ECS-A; ECS-B còn capacity để đáp ứng traffic.
7. Khi ECS-A Ready và target healthy, re-enable A rồi thao tác tương tự với B.
8. Giả lập readiness DOWN trên A, xác minh ALB không chọn target lỗi theo health policy.
9. Kiểm p95, HTTP 5xx, active connections và SG source correctness.
10. Dọn ALB/ECS/EIP/security groups **có quyền sở hữu rõ** nếu lab tính phí và không cần giữ.

Không tạo hai ECS/ALB thực nếu chưa có ngân sách: có thể vẽ topology, mô phỏng server groups và soạn test plan.

## 29. Troubleshooting: systemd, JVM, network, ALB và RDS

### 29.1. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `systemctl: command not found` | OS không dùng systemd/container minimal | `cat /etc/os-release`, kiểm PID 1 |
| Unit báo `Loaded: not-found` | File unit sai path/chưa reload | `/etc/systemd/system`, `daemon-reload` |
| `Unit has a bad unit file setting` | Directive version không hỗ trợ/sai section | `systemd-analyze verify`, systemd version |
| `Unknown lvalue Type/LoadCredential` | Dùng directive của systemd mới trên 239 | Dùng baseline unit phù hợp |
| `status=203/EXEC` | Java executable path sai/permission/noexec | `command -v java`, `stat`, `mount` |
| `status=217/USER` | `User=` thiếu/sai | `getent passwd courseapi` |
| `status=200/CHDIR` | `WorkingDirectory` không tồn tại/không được traverse | `namei -l` path |
| `Failed to load EnvironmentFile` | `runtime.env` thiếu/permission/format sai | `stat`, UTF-8, systemd syntax |
| `Unable to access jarfile` | current.jar broken/permission denied | `readlink -f`, `namei -l`, checksum |
| `UnsupportedClassVersionError` | Build Java mới hơn runtime | `java -version`, build release |
| `no main manifest attribute` | JAR chưa executable/repackage | Maven Spring Boot plugin/manifest |
| Process exits soon after start | Config/DB/port exception/Java flags | `journalctl -u` stack trace |
| `Address already in use` | Port 8080 có process khác | `ss -ltnp`, loại process trùng có kiểm |
| systemd active nhưng curl 503 | Readiness DOWN/downstream fail | Actuator/groups + logs |
| systemd active nhưng curl connection refused | JVM chưa bind/bind sai NIC/port | `ss`, `server.address/port`, startup logs |
| Local curl 200, ALB health unhealthy | SG source/health path/port/cert sai | ALB target health + SG |
| ALB timeout nhưng localhost nhanh | SG/VPC/ALB listener/target group | Trace ALB→private IP network path |
| `Start request repeated too quickly` | Restart storm/start limit reached | Fix root cause, `reset-failed` sau đó |
| Service stopped ngay khi SSH logout | Launch thủ công background thay systemd | Foreground ExecStart via unit |
| `Restart=on-failure` không restart after `systemctl stop` | Stop có chủ đích | Expected behavior |
| Service không start sau reboot | Chỉ `start`, chưa `enable` | `is-enabled`, boot journal |
| DB down khiến mọi ECS cùng restart | App crash/restart dependency cascade | Bounded retries, degrade/readiness policy |
| `Read-only file system` | `ProtectSystem=strict` chặn ghi | StateDirectory/ReadWritePaths |
| `Permission denied` từ app vào JAR | Wrong file group/path/ProtectHome | `namei -l`, `User=` |
| Logs không thấy sau reboot | Journal volatile/retention | Journald configuration/SLS forwarding |
| Journal làm đầy system disk | Debug logs/retention không giới hạn | Limit/rotate/send to SLS |
| HTTP p99 tăng sau deploy | JVM warm-up/GC/pool/DB plan | Compare versions, JFR, metrics |
| JVM `OutOfMemoryError` | Heap leak/concurrency/pool | Heap/RSS/native sizing, restart cap |
| Process SIGKILL khi stop | TimeoutStopSec quá ngắn/hung shutdown | Spring lifecycle hooks, grace |
| Java REST API bị 403 OSS | RAM role/bucket policy/STS issue | Effective role/bucket prefix, logs |
| Browser thấy raw Actuator details | Endpoint exposure/SG sai | Restrict health/management |
| Deployment script nói success nhưng JAR cũ | Symlink chưa đổi/JVM chưa restart | `readlink -f` + release info |
| v1 rollback lỗi JDBC schema | Incompatible database migration | Expand-contract migration planning |
| Cloud Assistant gửi JAR lớn thất bại | Send File 24 KB cap | Private OSS/artifact delivery |
| Cloud Assistant RunCommand accepted nhưng app fail | Async command chưa finished | DescribeInvocationResults + health |
| Deploy cùng lúc hai ECS bị outage | Không rolling/drain | Multi-target staged rollout |
| ECS instance ở `Stopped` | systemd không thể chạy | ECS lifecycle/instance status |
| Billing tăng sau lab | ECS/EIP/disk/SLS/ALB chưa cleanup | Asset inventory/cost tags |
| Log có AccessKey/password | Debug/interceptor leaked secrets | Rotate secret, restrict SLS, incident |

### 29.2. Runbook 14 bước

1. Xác định ECS instance ID, Region, releaseId, thời điểm và triệu chứng.
2. Kiểm ECS `Running`, CPU/memory/disk, CloudMonitor và VPC/SG.
3. Xác định `systemd --version`, `systemctl status`, MainPID/exit status.
4. Đọc `journalctl -u course-api -b` và service restart count.
5. Xem `readlink -f current.jar`, checksum/version release đang chạy.
6. Kiểm `/usr/bin/java -version` và class-file runtime compatibility.
7. Kiểm `User/Group/WorkingDirectory/EnvironmentFile` và filesystem permissions.
8. Kiểm `ss -ltnp` và local `curl readiness`.
9. Nếu local health UP nhưng external fail, kiểm ALB health/SG/VPC/routing/TLS.
10. Nếu Java startup fail, xem exception config/RDS/OSS/STS; không tắt hardening vô hạn.
11. Nếu restart storm, sửa lỗi root cause trước khi reset start limit.
12. Nếu deploy mới, rollback checksum-verified JAR khi an toàn và schema compatible.
13. Theo dõi lỗi nghiệp vụ/p95/latency/ALB healthy targets sau fix.
14. Ghi incident, remediation, owner, cost impact và regression tests.

Không dùng `kill -9`, `chmod -R 777`, mở port 8080 public hoặc đưa root AccessKey vào YAML như một cách giải quyết thường trực.

## 30. Ma trận 60 ca kiểm thử an toàn

| Test | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| T1 | ECS Linux có systemd 239 | Dùng unit tương thích `Type=simple` |
| T2 | Cố dùng `Type=exec` trên systemd 239 | Verify phát hiện version incompatibility |
| T3 | Unit chưa `daemon-reload` sau sửa | Cấu hình mới chưa được nạp |
| T4 | Unit đúng path root-owned 0644 | systemd verify PASS |
| T5 | `User=courseapi` không tồn tại | systemd fail, không chạy root fallback |
| T6 | JAR trong `/root`, `ProtectHome=true` | Fail permissions, chuyển /opt |
| T7 | JAR `0640 root:courseapi` | User courseapi đọc được, không sửa được |
| T8 | Unit file user-writable | Fail hardening review |
| T9 | `WorkingDirectory` không tồn tại | Start fail với lỗi CHDIR |
| T10 | Java path sai | 203/EXEC hoặc tương đương |
| T11 | Java class version > runtime | UnsupportedClassVersionError |
| T12 | JAR không repackage executable | Startup fail manifest/launcher |
| T13 | current.jar symlink bị xóa | Start fail, không âm thầm chạy bản khác |
| T14 | runtime.env thiếu | Unit fail, không silently use wrong prod profile |
| T15 | runtime.env có password plaintext | Fail security review |
| T16 | systemctl enable nhưng chưa start | is-enabled enabled; is-active inactive |
| T17 | systemctl enable --now | Active và boot enable (khi app healthy) |
| T18 | systemd active trước HTTP bind | Readiness chưa pass, chưa mở traffic |
| T19 | TCP 8080 listening nhưng health DOWN | Không coi business ready |
| T20 | Health readiness UP | Cho ALB target healthy theo config |
| T21 | Probe liveness phụ thuộc RDS | Fail resilience design |
| T22 | Actuator env/heapdump public | Fail security |
| T23 | app bind 127.0.0.1, ALB direct private target | ALB không kết nối; fix bind/path |
| T24 | app bind 0.0.0.0, SG không cho ALB | ALB unreachable, SG scoped fix |
| T25 | SG port 8080 open `0.0.0.0/0` | Fail security policy |
| T26 | SSH port 22 open worldwide | Fail security policy |
| T27 | Cloud Assistant Session Manager thay SSH | Không cần inbound SSH nếu cấu hình đúng |
| T28 | Linux user courseapi có root permissions | Fail least privilege |
| T29 | RAM instance role dùng OSS GetObject | Không cần static AccessKey |
| T30 | ECS role có quyền all:* | Fail least privilege |
| T31 | ProtectSystem strict chặn ghi /opt | Expected deny |
| T32 | StateDirectory course-api writable | App ghi được /var/lib/course-api |
| T33 | PrivateTmp true | App tmp namespace isolated |
| T34 | Java app đọc /root/private | Denied |
| T35 | journald có process logs | journalctl -u trả logs |
| T36 | journal không persistent qua reboot | Không tuyên bố logs còn nếu chưa cấu hình |
| T37 | logs chứa RDS password/AccessKey | Fail, rotate & sanitize |
| T38 | Xmx gần toàn RAM ECS | Fail capacity plan |
| T39 | Java memory leak OOM restart | Systemd restart cap, alert/root cause |
| T40 | 10 restart trong 1 phút | StartLimitBurst ngăn storm |
| T41 | systemctl stop intentional | Không auto-restart by on-failure |
| T42 | systemctl restart | JVM PID đổi, health gate lại |
| T43 | SIGTERM với request in-flight | Graceful bounded completion |
| T44 | TimeoutStopSec < Spring grace | Fail drain configuration |
| T45 | SIGKILL cưỡng bức | Có nguy cơ mất request, chỉ last resort |
| T46 | Single ECS restart | Downtime expected, không quảng bá zero-downtime |
| T47 | Two ECS ALB, drain one | Other target còn đủ capacity |
| T48 | All targets restart cùng lúc | Fail rolling deploy plan |
| T49 | New JAR checksum mismatch | Reject artifact before deploy |
| T50 | New release root-owned immutable | App cannot modify binary |
| T51 | Symlink switch via same-filesystem mv | Link target đổi nguyên tử |
| T52 | Cập nhật symlink nhưng không restart | Running JVM vẫn bản cũ |
| T53 | New release health fail | Roll back previous JAR |
| T54 | DB schema mới không backward-compatible | Rollback JAR bị lỗi; cần migration plan |
| T55 | Spring config external config override | Correct effective prod profile |
| T56 | Cloud Assistant Send File >24 KB | Dùng private OSS/artifact method |
| T57 | Cloud Assistant RunCommand accepted | Phải query async result + health |
| T58 | ECS reboot lab | Service enabled auto-start, readiness returns |
| T59 | ECS stopped/standby | systemd không thể phục vụ khi VM stopped |
| T60 | Lab cleanup ECS nhưng disk/EIP/SLS vẫn tính phí | Inventory/billing reconciliation |

Các test restart/reboot, quota, network và ALB chỉ chạy trên hệ được ủy quyền; với production dùng change window/canary và rollback. Không chạy chaos lên shared Cloud Assistant fleet hoặc VM khách hàng.

## 31. Case study: Course API trên ECS nhiều Availability Zones

**Tình huống giả định:** một hệ LMS có 500.000 học viên, dùng RDS MySQL cho tiến độ học, OSS cho tài liệu và Java Spring Boot `course-api`. Giai đoạn đầu chạy một ECS; đến mùa đăng ký khóa học, giờ cao điểm QPS tăng 5 lần và cần bảo trì mà không mất toàn bộ API.

### 31.1. Ba phương án

| Phương án | Kiến trúc | Ưu điểm | Rủi ro |
|---|---|---|---|
| A | Một ECS + systemd + SG | Đơn giản, chi phí cơ bản | Single point of failure, downtime mỗi restart |
| B | Hai hoặc ba ECS + ALB + systemd | Health routing, rolling update, HA theo AZ | Thêm phí ALB/replicas, phải giữ configs/release consistent |
| C | ACK/SAE-managed deployment | Auto rolling/scaling/containers | Chuyển đổi toolchain/runtime và vận hành |

Đội dự án chọn **B trong giai đoạn mở rộng** nếu vẫn muốn quản lý ECS/JAR nhưng cần bảo đảm hai backend targets healthy. Cần placement đa AZ, ALB target group và capacity khi mất một VM/AZ; không chỉ nhân đôi máy.

### 31.2. Đề xuất triển khai

```mermaid
flowchart TB
    U["LMS Clients"] --> ALB["ALB HTTPS / healthy targets"]
    ALB --> A["ECS-A AZ-1\nsystemd course-api v1.2.3"]
    ALB --> B["ECS-B AZ-2\nsystemd course-api v1.2.3"]
    A --> RDS[("RDS private endpoint")]
    B --> RDS
    A --> OSS[("OSS private bucket")]
    B --> OSS
    A --> LOG["CloudMonitor / SLS"]
    B --> LOG
    RAM["Instance RAM roles"] -.-> A
    RAM -.-> B
```

Cần giữ state sessions ở Redis/Tair/RDS hoặc dùng stateless auth, không lưu session chỉ trên ECS-A rồi mong request chuyển sang B giữ session. Nếu RDS quá tải, thêm ECS sẽ tăng DB connections và có thể làm backend chậm hơn. ALB route không xử lý SQL query inefficiency.

### 31.3. Các deliverables của bài tập

1. Vẽ sơ đồ ALB/ECS/SG/RDS/OSS/RAM và request path private/public.
2. Nêu OS/systemd/JDK compatibility matrix cho image ECS được chọn.
3. Xây unit `course-api.service` non-root, restart-limited, graceful.
4. Tổ chức immutable JAR releases, external config, secret storage.
5. Chứng minh `active` khác `readiness` bằng một failure mock.
6. Đặt startup/restart SLO và ALB target health threshold.
7. Thiết kế networking 8080 chỉ ALB SG và SSH only trusted/Session Manager.
8. Thiết kế RAM instance role + OSS prefix permission, RDS credentials rotation.
9. Xây rolling deployment và rollback plan, N-1 capacity.
10. Tính JVM heap/native memory headroom, threads/DB pool vs QPS.
11. Thiết kế journald→SLS logging, alert OOM/5xx/restart/healthy targets.
12. Kiểm Cloud Assistant command async result và file size limitations.
13. Tính ECS/ALB/RDS/OSS/disk/SLS TCO theo Region.
14. Viết test plan tối thiểu 20 negative cases từ T1–T60.
15. Ghi sản phẩm, owner, security review, change window và data backup/restore policy.

### 31.4. Architecture Decision Record

```text
Decision ID / review date:
ECS Region/AZ, OS image, architecture and systemd version:
Java JDK runtime and Spring Boot release:
Build provenance and JAR checksum:
Service user, filesystem permissions, systemd unit:
App port, ALB SG/source restrictions:
Config externalization and secret rotation:
Instance RAM role and OSS permissions:
Heap/native memory budget, cgroup and threads:
Actuator readiness/liveness, business health:
SIGTERM/graceful TimeoutStopSec policy:
Log retention, SLS/CloudMonitor alerts:
Release symlink, deploy command and rollback JAR:
Database expand-contract migration strategy:
Fleet size, N-1 capacity, ALB drain/runbook:
Pricing/usage/budget/cleanup:
Tests, SLO, owner and review date:
```

## 32. Câu hỏi tự kiểm tra

1. **systemd quản lý phần nào?** Process start/stop, restart, signals, dependencies, logs và cgroup, không business readiness.
2. **Vì sao không chạy `nohup java -jar &` trên production?** Khó giám sát/khởi động/rollback, sai process supervision.
3. **Alibaba Cloud Linux 3 dùng systemd chính nào theo docs?** systemd 239.
4. **Vì sao dùng `Type=simple` trong mẫu?** Tương thích systemd 239, chạy foreground.
5. **systemctl start thành công có nghĩa Spring Ready?** Không.
6. **Chênh lệch `enable` và `start`?** Cấu hình boot autostart và chạy ngay.
7. **Sau sửa unit file phải làm gì?** `daemon-reload` rồi apply/restart có kiểm soát.
8. **JAR nên thuộc user nào?** Root sở hữu, app group đọc, app user không sửa.
9. **`User=courseapi` tương đương RAM role?** Không, một cái là Linux user, một cái cloud IAM.
10. **Tại sao tách /opt, /etc và /var/lib?** Phân biệt immutable binaries, config và writable state.
11. **`EnvironmentFile` có nên chứa RDS password?** Không khuyến nghị vì env không là secret store.
12. **Vì sao không dùng Type=notify mặc định?** Spring Boot không tự gửi sd_notify khi chưa tích hợp.
13. **`Restart=on-failure` có restart sau stop chủ ý?** Không.
14. **`StartLimitBurst` để làm gì?** Hạn chế crash loop.
15. **systemd active trước readiness có thể xảy ra?** Có.
16. **Spring Boot readiness endpoint?** `/actuator/health/readiness` khi bật probes.
17. **Liveness có nên fail khi RDS down?** Thường không, tránh cascade restart.
18. **ALB health có thể trực tiếp dựa systemd ActiveState?** Không, cần HTTP/target health.
19. **Spring app bind 127.0.0.1 khi ALB gọi private IP trực tiếp có được không?** Không.
20. **SG port 8080 nên cấp cho ai?** ALB/source SG nội bộ tin cậy.
21. **Cloud Assistant có thể thay mở SSH inbound?** Có trong điều kiện agent/RAM/endpoint phù hợp.
22. **Cloud Assistant Send File giới hạn bao nhiêu theo docs 2026?** 24 KB.
23. **RunCommand trả HTTP success đã chắc app deploy xong?** Không, query invocation result/health.
24. **SIGTERM khác SIGKILL thế nào?** Có cơ hội graceful cleanup vs kill tức thì.
25. **`TimeoutStopSec` và Spring grace quan hệ ra sao?** systemd upper bound nên đủ cho app graceful phase.
26. **`ProtectSystem=strict` ngăn gì?** Ghi filesystem ngoài các path cho phép.
27. **`StateDirectory` cấp cho service gì?** Writable directory /var/lib/...
28. **Xmx có bằng tổng memory ECS không?** Không, có native/OS overhead.
29. **Java OOM và Restart có tự sửa leak?** Không.
30. **JAR symlink đổi có tự thay code JVM đang chạy?** Không, phải restart.
31. **Vì sao dùng symlink tạm + rename?** Giảm cửa sổ link bị thiếu/tải JAR dở.
32. **Rollback JAR có hoàn tác RDS migration không?** Không.
33. **Để triển khai không gián đoạn trên ECS cần gì?** Multi-instance/ALB/drain/readiness/rolling.
34. **Một ECS đơn lẻ có thể bảo đảm zero-downtime restart?** Không.
35. **Chỉ có stdout logs có đủ cho production?** Cần retention, redaction, SLS/alerts/tracing phù hợp.
36. **Tại sao không public `/actuator/env`?** Có thể lộ secrets/config.
37. **ECS RAM instance role có giúp tránh AccessKey không?** Có khi SDK hỗ trợ role-based STS.
38. **Tối ưu giá có nên giảm Xmx bừa?** Không, phải đo GC/RSS/latency.
39. **Scheduled ECS Economical Mode có làm disk/EIP miễn phí không?** Không, tài nguyên lưu giữ vẫn có phí.
40. **Cần xác minh gì sau rollback?** MainPID/release, readiness, ALB health, business p95/5xx, DB compatibility.

## 33. Tài liệu tham khảo chính thức (đối chiếu 29/11/2026)

Các đường dẫn dưới đây dùng để rà soát **OS version, systemd directives, Java runtime, Cloud Assistant/SG/RAM và Spring Boot lifecycle**. Khi vận hành, đối chiếu Region/image release/systemd package cụ thể vì có khác biệt so với manual upstream.

1. [Alibaba Cloud Linux 2 vs 3 (06/2026)](https://www.alibabacloud.com/help/en/alinux/getting-started/differences-between-alibaba-cloud-linux-2-and-alibaba-cloud-linux-3): systemd 239 vs 219, dnf/yum.
2. [Alibaba Cloud Linux 3 image release notes (09/2026)](https://www.alibabacloud.com/help/en/alinux/product-overview/release-notes-for-alibaba-cloud-linux): OS image patches/systemd.
3. [ECS Java environment (05/2026)](https://www.alibabacloud.com/help/en/ecs/user-guide/deploy-a-java-environment/): OpenJDK/Dragonwell.
4. [Deploy Alibaba Dragonwell JDK (07/2026)](https://www.alibabacloud.com/help/en/ecs/user-guide/deploy-alibaba-dragonwell-jdk): Java 17/21 install commands.
5. [ECS Security Groups (09/2026)](https://www.alibabacloud.com/help/en/ecs/user-guide/start-using-security-groups): SSH/source IP, backend port 8080 restrictions.
6. [ECS instance RAM roles (10/2026)](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance): STS/workload identity.
7. [ECS security best practices](https://www.alibabacloud.com/help/en/ecs/user-guide/best-security-practices): RAM least privilege, Cloud Assistant.
8. [Cloud Assistant overview (09/2026)](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-10): remote O&M without inbound SSH.
9. [Cloud Assistant execute command (05/2026)](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-immediate-execution-feature): commands/auth/user.
10. [ECS RunCommand OpenAPI (10/2026)](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runcommand): asynchronous command invocation.
11. [Cloud Assistant Send File (08/2026)](https://www.alibabacloud.com/help/en/ecs/user-guide/upload-files-to-ecs-instances): 24 KB limit.
12. [Cloud Assistant regular-user execution (08/2026)](https://www.alibabacloud.com/help/en/ecs/user-guide/run-cloud-assistant-commands-as-a-regular-user): least privilege.
13. [Cloud Assistant Session Manager](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-an-instance-by-using-session-manager-1): restricted interactive management.
14. [ECS scheduled stop/start via systemd (09/2026)](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-scheduled-startup-or-shutdown-feature-to-reduce-costs): autostart and Economical Mode costs.
15. [systemd.service upstream manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): Type, Restart, ExecStart, stop signals.
16. [systemd.exec upstream manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): EnvironmentFile, working dir, security, StateDirectory.
17. [systemd.unit upstream manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html): Unit dependencies/StartLimit/WantedBy.
18. [systemd.resource-control manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html): cgroup/MemoryMax/CPUQuota.
19. [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): JVM shutdown behavior and phase timeout.
20. [Spring Boot Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): readiness/liveness, exposure/security.
21. [Spring Boot Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): server, management and lifecycle settings.
22. [Spring Boot deployment documentation](https://docs.spring.io/spring-boot/how-to/deployment/index.html): production and executable archives.
23. [Alibaba Cloud Simple Log Service](https://www.alibabacloud.com/help/en/sls/): centralized logs/retention.
24. [Alibaba Cloud pricing](https://www.alibabacloud.com/pricing): ECS, ALB, storage/network/SLS costs by Region.

**Kết luận:** Với Spring Boot trên Alibaba Cloud ECS, systemd là nền tảng **quản lý tiến trình tin cậy**, nhưng kết quả production phụ thuộc cách tổ chức release, user/file permissions, cấu hình ngoài JAR, shutdown, Actuator readiness, ALB target health, RAM/SG và monitoring. Hãy chạy Java **foreground dưới user không đặc quyền**, dùng **unit phù hợp systemd của OS**, phát hành JAR bất biến có checksum và rollback, theo dõi **readiness thật thay vì chỉ systemd active**, và có nhiều healthy ECS targets khi yêu cầu tránh downtime. Một thao tác `systemctl start` thành công chỉ là điểm bắt đầu — không phải bằng chứng ứng dụng đã hoạt động an toàn cho người dùng.
