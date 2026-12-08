# Running Spring Boot on ECS with systemd

> **Chapter:** Java Deployment and Optimization
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
> **Context:** Operating Java applications on Alibaba Cloud, combining ECS, RAM, VPC, RDS, OSS, ALB, and observability systems; prioritizing security, scalability, resilience, and cost optimization.

An online learning platform writes `course-api` in Spring Boot, reading course information from RDS and materials from OSS. The development team needs to run the JAR on Alibaba Cloud ECS without using Docker/ACK. Running `java -jar course-api.jar &` inside an SSH session is suitable only for demos: when SSH disconnects or the ECS instance reboots, the process can go unmonitored; when the JVM crashes, there is no bounded restart policy; logs lack context; and the application may run as root.

**systemd** runs Spring Boot as a Linux service: setting an unprivileged account, configuring paths, managing lifecycle, auto-starting after reboot, routing stdout/stderr to the journal, enforcing resource limits, and sandboxing. However, systemd **does not replace** application health checks, ALB routing, IAM/RAM, auto scaling, or rollbacks across multiple VMs.

This lesson uses one consistent example: the `course-api.service` unit running `/opt/course-api/current.jar` under user `courseapi`, config in `/etc/course-api`, and an internal HTTP endpoint on `:8080`. All shell commands in this lesson **are instructions to run on an authorized ECS Linux lab**, not already-executed actions. Versions, paths, and RAM/CPU values are illustrative and must be verified on the actual system.

**References verified as of 2026-11-29.** In particular, **Alibaba Cloud Linux 3 ships systemd 239** per official documentation, so the sample unit prefers `Type=simple` rather than relying on `Type=exec` or `LoadCredential=` from newer systemd versions.

## 1. Learning Outcomes

After this lesson, learners can:

1. Describe the request path from client → ALB → ECS security group → systemd → JVM → Spring Boot → RDS/OSS.
2. Choose an ECS image and Java runtime compatible with the Spring Boot version.
3. Package an executable JAR and verify checksum/version before deployment.
4. Organize `/opt`, `/etc`, and `/var/lib` directories and separate app code from configuration and secrets.
5. Create a non-login Linux service account and set least-privilege file ownership.
6. Write a syntactically valid `.service` unit, verifying `ExecStart`, `Type`, restart policy, and boot enablement.
7. Explain why `systemctl active` does not prove Spring Boot is Ready.
8. Enable Actuator health/probes and configure ALB health checks on the proper network path.
9. Design graceful shutdown when systemd sends SIGTERM to avoid dropping in-flight requests.
10. Use journald, SLS, and CloudMonitor to observe startup/crash/restart/latency.
11. Control `Xmx`, native memory, cgroup limits, file descriptors, CPU, and disk.
12. Use RAM instance roles instead of AccessKeys, and manage RDS secrets and OSS permissions.
13. Apply `NoNewPrivileges`, `ProtectSystem`, `ProtectHome`, and `PrivateTmp` with testing.
14. Deploy new releases via immutable release JARs and atomic symlink swaps.
15. Distinguish multi-ECS rolling updates behind ALB from single-ECS restarts that cause downtime.
16. Practice verify/reboot/crash/rollback/SG/health checks with a cleanup plan and budget.
17. Build a troubleshooting checklist along with a production readiness test matrix.

## 2. Architecture on Alibaba Cloud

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

| Layer | Responsible For | Does Not Guarantee |
|---|---|---|
| ECS VM | OS/CPU/RAM/disk/NIC/VPC | That the JVM is always healthy |
| systemd | Process supervision, restart, signals, cgroups, boot | Successful HTTP responses |
| Spring Boot | Routes, database/OSS integration, health, graceful shutdown | That ALB has shifted traffic |
| ALB | TLS, target selection/health, routing | Tenant authorization inside the API |
| Security group | Restricting sources for port 8080/SSH | Business authentication |
| RAM instance role | Temporary STS for OSS/cloud API SDKs | Linux user root/non-root separation |
| SLS/CloudMonitor | Logs, alarms, metrics | Automatic resolution of every incident |

When the backend consists of a single ECS instance, `systemctl restart` has a window where it cannot serve requests; near-zero-downtime requires **at least two healthy ECS instances** behind ALB with a rolling rollout. If the app already runs on ACK or serverless, another orchestrator manages containers/functions; do not force systemd inside container images as on VMs.

## 3. ECS Linux Prerequisites and Permissions

### 3.1. Preparing the VM

- One **authorized lab ECS** or production instance within a change window, in the approved Region/VPC/vSwitch and OS image.
- Security group allows SSH `22` only from trusted sources, or uses **Cloud Assistant Session Manager** to avoid inbound SSH.
- Backend port `8080` accepts traffic only from the ALB source SG / approved IP ranges; never open `0.0.0.0/0`.
- Internal connectivity to RDS, appropriate OSS endpoints, DNS, and outbound TLS are permitted.
- Disk accommodates JVM, JAR releases, journal/state, and monitoring. Use CloudMonitor, alerts, and billing tags.
- Operator deploy permissions (audited Cloud Assistant/OS sudo) are **separated** from the instance RAM role used by Java to access cloud APIs.
- Data backups, rollback JAR, owner, maintenance window, and budget are in place before touching production.

Alibaba Cloud notes in its Security Groups guide (09/2026) that management ports should only be opened to trusted IPs and internal ports should be restricted by source. <https://www.alibabacloud.com/help/en/ecs/user-guide/start-using-security-groups>

### 3.2. Identifying OS and systemd

```bash
cat /etc/os-release
uname -m
systemctl --version
rpm -q systemd
free -h
df -h
```

According to [Alibaba Cloud Linux 2 vs 3](https://www.alibabacloud.com/help/en/alinux/getting-started/differences-between-alibaba-cloud-linux-2-and-alibaba-cloud-linux-3), Alibaba Cloud Linux 3 uses **systemd 239**; Alibaba Cloud Linux 2 uses **systemd 219**. Online systemd manuals may describe version 260+, including directives unavailable on the ECS image. Always run `systemd-analyze verify` on the target instance itself.

### 3.3. Distinguishing VM Readiness from Application Readiness

ECS reporting `Running` does not mean Java has started; `systemctl is-active` does not mean the database is accessible; a `LISTEN` TCP socket does not mean the API can process course enrollments. At minimum, verify **ECS Running → systemd active → HTTP readiness UP → synthetic business check**.

## 4. Installing Java / Dragonwell

### 4.1. Spring Boot Compatibility

Spring Boot 3.x requires Java 17 or newer; Java 17 or 21 is a common choice after checking dependency compatibility. Alibaba Cloud supports Alibaba Dragonwell JDK 8/11/17/21. On **Alibaba Cloud Linux 3**, official 07/2026 documentation instructs:

```bash
sudo yum install -y java-17-alibaba-dragonwell-devel
java -version
command -v java
readlink -f "$(command -v java)"
```

`yum` is supported on ALinux3 and `dnf` is the native package manager. Package names may differ on Ubuntu/RHEL/Alibaba Linux 2; use the official repository for your OS/architecture. <https://www.alibabacloud.com/help/en/ecs/user-guide/deploy-alibaba-dragonwell-jdk>

### 4.2. Runtime Path and Java Version

systemd **does not load** `~/.bashrc`, `~/.bash_profile`, or interactive shell `java` aliases. In the unit file, use `ExecStart=/usr/bin/java ...` (or the absolute JDK binary path verified with `readlink -f`). If built with Java 21 while the VM only has Java 17 and the target release does not match, `UnsupportedClassVersionError` can occur.

Do not set JVM `-Xmx` equal to total ECS RAM by default. Java also uses metaspace, native buffers, threads, direct memory, JIT, and socket buffers; the OS needs page cache and headroom. See the capacity section for details.

## 5. Packaging an Executable Spring Boot JAR

### 5.1. Maven Build Baseline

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

`repackage` creates an executable archive containing dependencies and the launcher. If Spring Boot parent/plugin management already configures it, avoid carelessly duplicating the plugin. Always pin and test the exact Spring Boot, JDK, and build plugin versions.

### 5.2. CI Build and Artifact Integrity

```bash
# Run in CI/build workspace, NOT on production ECS:
./mvnw -B clean verify
sha256sum target/course-api-1.2.3.jar
unzip -p target/course-api-1.2.3.jar META-INF/MANIFEST.MF
```

Record **SHA-256, semantic version, git commit, and image/OS/runtime compatibility**. An executable JAR does not equate to "tests passed": unit/integration/security tests must run independently; dependency CVE scanning and artifact provenance belong in CI. With Gradle, use the Boot plugin's `bootJar` equivalently; Maven does not need to be installed on ECS to run a built artifact.

### 5.3. Post-Build Verification

- The manifest specifies the launcher and start class appropriate for the Boot release; launcher package names can change between major versions.
- Lab startup with mock RDS/OSS produces the expected profile and port.
- No database passwords or AccessKeys are embedded in `application-prod.yml` packaged inside the JAR.
- Downloaded signatures/checksums must be verified before placing artifacts in the release path.
- Pure Java JARs are generally portable between x86_64 and aarch64, but JNI/native dependencies must be tested per architecture.

## 6. Directories and Service User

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

Binaries and symlinks are **root-owned**; user `courseapi` has read-only access. Configuration lives outside the JAR, state/runtime writes go to `/var/lib`, and logs go to journald by default. Do not let the service user write to `/opt/course-api/releases` or modify the unit file: if the API is compromised, an attacker cannot swap the binary to persist across systemd restarts.

### 6.2. Creating the Linux Service User

```bash
# Run once on the lab ECS; check first if the image already has the user/group.
getent passwd courseapi || true
getent group courseapi || true
sudo groupadd --system courseapi
sudo useradd --system --gid courseapi \
  --home-dir /var/lib/course-api --shell /sbin/nologin courseapi
id courseapi
```

`groupadd`/`useradd` are not idempotent; if the user/group already exists, skip creation and verify ownership. A `/sbin/nologin` account reduces interactive login risk, but does not replace filesystem permissions or RAM access controls.

### 6.3. Directory and Release Permissions

```bash
sudo install -d -o root -g courseapi -m 0750 /opt/course-api
sudo install -d -o root -g courseapi -m 0750 /opt/course-api/releases
sudo install -d -o root -g courseapi -m 0750 /etc/course-api
namei -l /opt/course-api/releases
```

A JAR with `root:courseapi 0640` is app-readable but not writable. Directory mode `0750` allows group traversal without file creation/deletion. `/var/lib/course-api` will be created by systemd via `StateDirectory=course-api`; if pre-existing data exists, check ownership during migration.

**Avoid** placing the JAR under `/root` or `/home/admin` while running with `User=courseapi` and `ProtectHome=true`; this triggers permission errors even if `sudo java -jar` succeeds manually.

## 7. Externalized Config, Profiles, and Secrets

### 7.1. Non-Secret Environment File

```ini
# /etc/course-api/runtime.env
SPRING_PROFILES_ACTIVE=prod
SERVER_PORT=8080
APP_REGION=cn-hangzhou
```

This is a systemd `EnvironmentFile=`, **not** a shell script. Do not write `export KEY=value` or rely on shell substitutions. The file must be UTF-8 encoded and root-controlled. Environment variables **are unsuitable for storing secrets**, because systemd/D-Bus/process inspection/coredumps can expose them. <https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html>

### 7.2. External Spring Boot Config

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

When ALB calls private IP:port 8080 directly, the app must bind to the appropriate network interface (e.g., `0.0.0.0`); the SG still allows only the ALB source. If Nginx acts as a reverse proxy on the **same VM**, the app can bind only `127.0.0.1` and let Nginx handle public TLS. Never expose Spring Actuator `env`/`heapdump`/`configprops` to the Internet.

### 7.3. Handling Secrets Properly

- ECS Java SDKs accessing OSS/cloud APIs should use an **ECS instance RAM role** and temporary STS rather than static AccessKeys in the JAR or unit file.
- For RDS user/password, use **Secrets Manager/KMS** via workload identity with rotation where integrated; if unavailable, use a root-controlled `0640` config/credential file with strict ACLs, backups, and rotation.
- Alibaba Linux 3's systemd 239 may not support `LoadCredential=` from newer manuals, so the sample unit **omits** that directive.
- Never print secrets via `systemctl show -p Environment`, `journalctl`, HTTP debugging `/actuator/env`, or Cloud Assistant command stdout.

Sources: [ECS instance RAM roles](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance), [systemd.exec secrets guidance](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

## 8. ALinux3-Compatible `course-api.service` Unit File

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

**Explanation of critical points:**

- `Type=simple` runs the JVM in the foreground, matching the systemd 239 baseline. `Type=exec` from newer systemd manuals should not be assumed supported here.
- `Restart=on-failure` restarts on abnormal process exit; `StartLimitIntervalSec`/`Burst` prevents infinite crash loops. An intentional exit 0 does not auto-restart.
- `Wants`/`After=network-online.target` only orders networking; it **does not guarantee RDS/OSS are ready**.
- `TimeoutStopSec=45s` is longer than Spring's 30s graceful shutdown phase, leaving budget; afterward systemd can SIGKILL the process.
- `ProtectSystem=strict` restricts filesystem writes while `StateDirectory=course-api` provides writable `/var/lib/course-api`; if the app needs to write elsewhere, validate `ReadWritePaths=` safely.
- `User=courseapi` ensures Java code does not run as root. Never combine with `sudo java` in `ExecStart`.
- `LimitNOFILE` raises the fd limit; it does not mean 65,535 connections can be served if heap/CPU/network are insufficient.
- `Xms256m`/`Xmx512m` are demo numbers. Physical memory, Java off-heap, and cgroup limits must be benchmarked with headroom.

Sources: [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html), [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

### 8.1. Unit Patterns to Avoid

- `ExecStart=/bin/bash -c 'nohup java ... &'`: systemd tracks the shell or the wrong child process.
- `PIDFile=...` when Java does not daemonize: PID files are unnecessary for foreground processes.
- `ExecStart=java -jar ~/app.jar > app.log 2>&1`: `ExecStart` is not a shell and does not handle redirection or home expansion like Bash.
- `Restart=always` without rate limits: creates a restart storm when config/credentials are wrong.
- `User=root` or `chmod 777` to "fix permission denied": expands the attack surface.
- `Type=notify` if Spring Boot does not actually send `sd_notify READY=1`: systemd waits for notification until startup times out.
- `ExecStartPre=` running non-idempotent DB migrations or waiting indefinitely on RDS: causes side effects on every restart.

**Note:** with `Type=simple`, systemd can report `active` as soon as the process forks, *before* HTTP binds its port. Health must be checked outside the unit.

## 9. Creating, Enabling, and Verifying the Unit File

### 9.1. Installing Reviewed Files in the Right Places

Assume the pipeline or Cloud Assistant staged three files into `/tmp` on the **correct lab ECS**. Names below are examples and do not pre-exist:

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

**Prerequisites:** Java is installed, the Linux user/group exists, the release JAR is valid, and `current.jar` points to a readable file. `daemon-reload` tells systemd to re-read **unit definitions**; it does not automatically restart a running Java process. `enable` sets the boot autostart symlink; `--now` also starts it immediately.

Do not run `systemctl enable course-api` and assume the service is running. Do not run `systemctl restart` expecting zero impact for a Spring Boot YAML change: restart works, but incurs downtime on a single instance.

### 9.2. Four Distinct Checks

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

| Check | Question Answered | What It Misses |
|---|---|---|
| `is-enabled` | Will the service auto-start after reboot? | Whether the process is currently running |
| `is-active` | Is systemd managing an active process? | Whether Spring Boot is Ready |
| `ss` | Is TCP port 8080 listening? | Whether database/API logic works |
| `curl readiness` | Is Spring Boot readiness UP? | Whether all use cases and ALB SG work |
| Synthetic API | Does a business flow work? | Coverage of all tenants and downstream dependencies |

Do not use `ActiveState=active` as the sole ALB health signal. A system with `/actuator/health/readiness` UP can still fail `POST /enrollments` if the RDS transaction pool is exhausted.

### 9.3. Lifecycle Operations

```bash
sudo systemctl start course-api
sudo systemctl stop course-api
sudo systemctl restart course-api
sudo systemctl disable course-api
sudo systemctl enable course-api
sudo systemctl reset-failed course-api

sudo journalctl -u course-api -f
```

`stop` is an intentional stop, so `Restart=on-failure` will not immediately restart it. `disable` does not stop a running process; to do both, stop and disable. `reset-failed` only clears failed/rate-limit state **after fixing the root cause**; it does not solve Java Exceptions.

### 9.4. systemd Start Limits

With `StartLimitIntervalSec=300` and `StartLimitBurst=5`, a service failing startup repeatedly will be throttled within that window. `RestartSec=10s` is the delay between permitted restarts, not a promise that systemd will retry every 10 seconds forever once the start limit is hit.

Recognize this via `systemctl status` and journal messages like `Start request repeated too quickly` or `Result: start-limit-hit`; after fixing config/Java path/permissions, wait out the window or run `reset-failed` per runbook.

## 10. Readiness and Liveness with Spring Boot Actuator

### 10.1. Dependency and YAML

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

`application-prod.yml` already sets `management.endpoint.health.probes.enabled=true`. On supported Spring Boot versions, verify:

```bash
curl -i http://127.0.0.1:8080/actuator/health
curl -i http://127.0.0.1:8080/actuator/health/liveness
curl -i http://127.0.0.1:8080/actuator/health/readiness
```

The goal is HTTP success when ready and HTTP failure when not ready. With custom health statuses or HTTP mappings, check actual responses. Per Spring Boot docs, `liveness` should avoid heavy external dependencies like RDS: if the database has an outage, restarting all VMs/app replicas worsens the situation. `readiness` may include external dependencies per contract and degradation policy.

### 10.2. Boot Lifecycle and ALB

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

ALB routes traffic only when target health is configured appropriately; systemd does not integrate with ALB automatically. During startup, ALB must keep traffic on other healthy ECS instances. With a single ECS instance, plan a maintenance page or bounded downtime window.

### 10.3. Management Endpoints on a Separate Port

If `management.server.port=9090` differs from `server.port=8080`, management health can report UP even if the main business port cannot accept connections. If the ALB health checker needs to probe the main port, configure `management.endpoint.health.probes.add-additional-paths=true` (when supported) to expose `/readyz` on the main server, or serve readiness directly on the business port.

**Security:** Never expose Actuator `env`, `heapdump`, `loggers`, `threaddump`, or `beans` publicly. For health responses, use `show-details: never` or properly auth-scoped details; monitoring does not need database passwords or usernames.

Source: [Spring Boot Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

## 11. Stopping Spring Boot Cleanly: SIGTERM and Graceful Shutdown

### 11.1. Milestones to Measure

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

**Important:** the actual ordering between **ALB deregistration** and systemd SIGTERM is not coordinated automatically. To reduce errors, **drain the target at ALB first**, wait for in-flight requests and deregistration delay per policy, and then restart the service. With a single VM and no standby target, downtime is unavoidable.

### 11.2. Configuring Graceful Shutdown

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

Newer Spring Boot versions enable graceful shutdown by default for Tomcat/Jetty/Reactor Netty; keeping the setting explicit documents intent. systemd's `TimeoutStopSec=45s` is the process stop deadline; it should be **longer than** the time Spring Boot needs to finish in-flight requests and cleanup. If the system timeout expires, systemd may send SIGKILL, leaving transactions incomplete or resetting responses.

Source: [Spring Boot graceful shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html).

### 11.3. Why Avoid `kill -9`?

- `SIGTERM` lets the JVM close the `ApplicationContext`, connection pools, and flush logs/outbox cleanly via lifecycle hooks.
- `SIGKILL` (`kill -9`) gives Java no chance to run cleanup; reserve it as a last resort when hung, with incident tracking.
- `systemctl stop` delivers signals per unit and manages process groups/cgroups; it is far more reliable than guessing a PID with `ps|grep`.
- If Java code leaves non-daemon threads running, inspect shutdown hooks, `ExecutorService`, and timeouts.
- Do not casually set `SuccessExitStatus=143` to mask Java exit codes; systemd already handles SIGTERM cleanly when initiated properly, whereas an application-returned exit code 143 warrants investigation.

### 11.4. Transactions and Message Consumers

Graceful shutdown alone is insufficient if `POST /enrollments` commits to RDS but the HTTP response is lost and the client retries, creating a duplicate record. Use idempotency keys, unique constraints, transactional outbox, and consistent timeouts. If the app runs message consumers, on stop it must stop polling **new messages**, ack only after commit, wait for bounded in-flight work, and allow idempotent redelivery.

## 12. journald, Logs, and SLS

### 12.1. stdout/stderr to the Journal

With `StandardOutput=journal` and `StandardError=journal` in the unit file, console app output is captured by `systemd-journald`. In Spring Boot, use a Logback/SLF4J console appender with timestamps, log levels, `traceId`, and JSON formatting if observability tooling supports it.

```bash
sudo journalctl -u course-api.service -b --no-pager
sudo journalctl -u course-api.service -n 200 --no-pager
sudo journalctl -u course-api.service --since "30 minutes ago"
sudo journalctl -u course-api.service -f
sudo journalctl -u course-api.service -p warning --since today
```

`-b` limits output to the current boot. journald may store logs in volatile memory unless persistent journaling is configured; **do not assume** logs survive reboots or are exempt from disk-pressure pruning. Configure journald retention/size caps per OS policy rather than letting logs grow unbounded on the ECS system disk.

### 12.2. Why Avoid `nohup.out`?

- Logs are easily lost when processes start from a different working directory or have wrong file permissions.
- Lacks journal unit metadata, boot ID, PID, and systemd status correlation.
- Grows unboundedly without logrotate.
- May capture secrets when DEBUG HTTP/SQL/config logging is enabled.
- Hard to ship centrally to SLS when scaling across multiple ECS instances.

If business needs require dedicated log files, use `LogsDirectory=course-api` alongside logrotate or Logback rolling policies with strict permissions. Never log full request bodies containing PII or student records.

### 12.3. Syncing to Alibaba Cloud SLS

On ECS, you can install **Logtail** or an approved agent to collect app/journald logs and forward them to **Simple Log Service (SLS)**; verify the exact journald collection method supported by your agent and OS version. CloudMonitor collects ECS CPU/memory/disk/network metrics and supports alerting. In SLS:
- Include fields `service, release, instanceId, traceId, requestId, route, status, duration`.
- **Never** index AccessKeys, passwords, session tokens, or raw student IDs unless authorized.
- Set retention per compliance; bound ingestion volume and indexing costs.
- Tagging `release` versions helps isolate errors before vs. after deployment.
- Beyond `systemd` logs, trace business requests to measure p95 and 5xx rates.

Sources: [Alibaba Cloud Cloud Assistant and Cloud O&M](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-10), [Simple Log Service documentation](https://www.alibabacloud.com/help/en/sls/).

## 13. systemd Hardening and File Permissions

### 13.1. Why Must the Unit Run Non-Root?

An RCE vulnerability in a Spring API running as user `courseapi` is far more contained than running as root. When the JAR and unit file are root-owned, an attacker cannot easily tamper with the binary for persistence. Still, user `courseapi` can read configs and access the network or RAM role per app privileges; design IAM and egress controls separately.

### 13.2. Sample Hardening Directives

| Directive | Effect | Deployment Risk |
|---|---|---|
| `User/Group=courseapi` | Drops root privileges | App lacks file permissions if layout is wrong |
| `NoNewPrivileges=true` | Prevents privilege escalation via exec | Setuid helpers may fail |
| `PrivateTmp=true` | Isolated `/tmp` namespace | App does not share `/tmp` with other processes |
| `ProtectSystem=strict` | Mounts filesystem read-only for the service | App writes outside state dirs fail with EROFS |
| `ProtectHome=true` | Hides `/home` and `/root` | JARs placed under home directories become unreadable |
| `StateDirectory=course-api` | Creates writable `/var/lib/course-api` | App must store writable state at the right path |
| `UMask=0027` | Restricts group/other permissions on new files | Shared files read by other processes may lack permissions |
| `LimitNOFILE=65535` | Raises soft/hard fd limits | Kernel/RAM resources remain finite |

Do not enable `PrivateDevices`, `ProtectKernelTunables`, `RestrictAddressFamilies`, or `SystemCallFilter` en masse without testing SSL, DNS, IPv6, JFR/profilers, native libraries, and Java sockets. Hardening must be verified on the real OS version with regression tests.

### 13.3. Debugging Permission Errors After Hardening

```bash
namei -l /opt/course-api/current.jar
sudo -u courseapi test -r /opt/course-api/current.jar
sudo -u courseapi test -r /etc/course-api/application-prod.yml
sudo systemctl status course-api -l --no-pager
sudo journalctl -u course-api -b -p err --no-pager
```

If `ProtectSystem=strict` causes `Read-only file system` when the app writes to `/opt` or `/etc`, move data to `/var/lib/course-api` or grant write access **only to the exact required path** via `ReadWritePaths=`, rather than stripping all protections. If embedded Tomcat creates temporary files, `PrivateTmp` still allows writing to the service's private `/tmp`.

### 13.4. Linux Permissions, IAM, and SGs Are Three Separate Layers

- Linux users govern file/process privileges **on the VM**.
- RAM roles govern Alibaba Cloud APIs (OSS, ECS, KMS), not `chmod` on the JAR.
- SGs/VPC govern allowed network sources/ports, not SQL authentication/RBAC.
- Spring Security must still enforce user/tenant/object privileges.
- Linux runtime environments should never store long-lived root AccessKeys; use an [ECS instance RAM role](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance).

## 14. Heap, CPU, Memory, and JVM Tuning on ECS

### 14.1. Heap Does Not Equal Total Resident Memory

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

For example, on a 2 GiB RAM ECS instance, `-Xmx512m` is just a starting point to measure. Setting `-Xmx=1.8g` on a 2 GiB machine is risky due to native memory and OS overhead. On JDK 17, `-XX:MaxRAMPercentage` can be used with container/cgroup detection, but **do not set a fixed `Xmx` while expecting percentage flags to size the heap**; choose one clear policy and test it.

### 14.2. CPU, Threads, File Descriptors

```bash
free -h
ps -eo pid,user,%cpu,%mem,rss,comm --sort=-rss | head
sudo systemctl show course-api -p MainPID -p MemoryCurrent -p TasksCurrent
cat /proc/sys/fs/file-max
sudo ss -s
```

Too low an `-Xmx` causes GC churn and higher p99; too high risks OOMKilling the VM/service. Spring/Tomcat thread pools, HikariCP connections, HTTP client pools, and RDS max connections must align. A high `LimitNOFILE` yields no throughput if the RDS pool has only 10 connections and queries are slow.

### 14.3. systemd Resource Controls (OS-Dependent)

After benchmarking, you may consider directives like `MemoryMax=`, `CPUQuota=`, or `TasksMax=` on the actual systemd/cgroup setup. **Never copy a limit from a blog post into production** without checking systemd 239, cgroups v1/v2, JVM awareness, the Linux OOM killer, and task load. Too low a memory cap can kill the JVM while `Restart=on-failure` drives a crash loop.

### 14.4. JVM OOM and Automatic Restart

`-XX:+ExitOnOutOfMemoryError` tells the JVM to exit on a Java heap OOM so systemd can restart it. **It does not cure a memory leak**: frequent restarts drop in-flight requests and cause p99 spikes. Capture heap dumps/JFR **in a controlled environment** with sufficient disk space, permissions, and no sensitive data exposure; the root cause must be fixed.

### 14.5. Define SLOs Before Tuning GC

Track CPU, RSS memory, GC pauses, allocation rate, live JVM threads, HikariCP pending counts, p95/p99, and HTTP 5xx. JDK 17 typically defaults to G1 GC; do not switch to ZGC/Shenandoah or add dozens of GC flags just because they exist. Change one variable at a time, load test with realistic request mixes, and record before-and-after configs and metrics.

## 15. Networking: ECS Security Groups, ALB, and Localhost

### 15.1. Models

| Model | App Bind | Who Connects | Security Group Policy |
|---|---|---|---|
| ALB → ECS direct target | `0.0.0.0:8080` or private NIC | ALB backend/source | Allow only ALB into 8080 |
| Nginx on same ECS → Spring Boot | `127.0.0.1:8080` | Local Nginx proxy | No inbound 8080 needed |
| Other ECS in VPC → app | Private NIC port | SG/VPC service caller | Allow only authorized source SGs |
| Internet → Spring direct 8080 | Public bind | Any user | **Not recommended** |

Even when an SG blocks public port 8080, the application still needs authentication, RBAC, and tenant checks. ALB target health uses configured port/path/timing; it has no awareness of `systemd`. For WebSocket or long-polling services, align ALB idle timeout and drain budgets.

### 15.2. ALB Health Checks and Target Registration

- Health checks should target a suitable HTTP endpoint, e.g., `/actuator/health/readiness` or `/readyz`, returning 200 when Ready.
- Match the backend port to the service port; verify `server.address`, `SERVER_PORT`, and SG sources.
- When a target is marked unhealthy, ALB should stop sending new traffic per routing policy; verify actual ALB target group behavior rather than guessing.
- Never register a non-routable private IP or misconfigured SG and then "fix" it by opening port 8080 to the Internet.
- If using TLS from ALB to backend, configure HTTPS/certificates/health checks accordingly; TLS termination at ALB does not automatically encrypt the ALB→ECS hop.

### 15.3. ALB Draining Before Restart

In multi-instance deployments, remove/drain the target ECS instance before `systemctl restart`, wait for active requests and ALB deregistration delay to drain, then restart, wait for readiness success, and re-enable the target. In single-instance deployments, no backup target exists, so downtime still occurs. `systemd Restart=on-failure` is not high availability.

## 16. Secrets Manager/KMS and ECS RAM Instance Roles

### 16.1. Role of Cloud IAM

An application using the OSS SDK should attach a RAM instance role with `oss:GetObject` on the needed bucket/prefix rather than embedding `AccessKeyId`/`AccessKeySecret` in `runtime.env`. IAM roles authorize cloud APIs, not Linux users; the Linux user `courseapi` still needs filesystem permissions for the JAR/configs and network access.

Alibaba Cloud recommends attaching **one RAM role per ECS instance** and obtaining temporary STS credentials with metadata access hardening. If Java and other tasks on the same VM need different privileges, a VM-level role acts as a shared boundary: consider separating workloads/instances instead of stuffing all permissions into one role. <https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance>

### 16.2. RDS Password Rotation

- Never store plaintext DB passwords in Git, JARs, or world-readable unit files.
- If using a secret file, set owner `root`, group `courseapi`, mode `0640`, and guard backups and logs.
- When using Alibaba Cloud Secrets Manager, have the Java app fetch secrets via its role at startup/refresh; design cache TTLs, retries when KMS is unavailable, and rotation that does not drop all active connections.
- Never log JDBC URLs containing passwords; print only masked values when debugging config.
- Separate RDS users for read/write/schema migrations; `course-api` runtime should not hold `DROP DATABASE` privileges unnecessarily.

### 16.3. Metadata Endpoint and SSRF

SSRF vulnerabilities in an app can expose instance metadata/role credentials if protections are weak. Apply recommended ECS metadata access hardening, restrict arbitrary outbound URLs and private network egress, and never let browsers proxy requests to the metadata IP. Never use a permanent Alibaba Cloud root AccessKey to "simplify" labs or production.

## 17. Versioned Release JARs and Atomic Symlinks

### 17.1. Why Not Overwrite `current.jar` In Place?

If a pipeline overwrites the JAR file currently read by a running JVM, an interrupted transfer can corrupt the JAR while simultaneously erasing the previous version needed for rollback. A safer layout is:

```text
/opt/course-api/releases/course-api-1.2.2.jar  # immutable previous
/opt/course-api/releases/course-api-1.2.3.jar  # immutable new
/opt/course-api/current.jar -> releases/course-api-1.2.3.jar
```

The symlink can be swapped atomically by **creating a temporary symlink and renaming it on the same filesystem**, then restarting the process. A running Linux JVM reading the old JAR does not reload code merely because the symlink changed; a restart is required.

### 17.2. Staging, Checksum, and Ownership

```bash
# Assumes CI delivered the JAR via artifact repo/internal OSS to:
# /tmp/course-api-1.2.3.jar ; never pull JARs from arbitrary public sources.
sha256sum /tmp/course-api-1.2.3.jar
# Compare against the signed/approved checksum in the release manifest.
sudo install -o root -g courseapi -m 0640 \
  /tmp/course-api-1.2.3.jar \
  /opt/course-api/releases/course-api-1.2.3.jar
ls -l /opt/course-api/releases/
```

Checksum validation requires matching the value from CI/trusted manifest; **merely running `sha256sum` to print a hash does not prove an artifact is trustworthy**. Never execute a JAR without checksum/signature/SBOM validation.

### 17.3. Swapping the Symlink Without a Missing-File Window

```bash
# On the same /opt/course-api filesystem, use a distinct temp name to avoid conflicts.
sudo ln -s /opt/course-api/releases/course-api-1.2.3.jar \
  /opt/course-api/current.jar.next
sudo mv -Tf /opt/course-api/current.jar.next \
  /opt/course-api/current.jar

readlink -f /opt/course-api/current.jar
sudo systemctl restart course-api.service
```

`mv -T` in GNU coreutils atomically renames over the target symlink on the same filesystem. If `current.jar.next` remains from an aborted deploy, inspect and clean up **that exact** staging link before retrying; never use wildcards. Do not assume `ln -sfn` (unlink-then-create) is atomic across all systems.

### 17.4. Post-Restart Health Gate

```bash
sudo systemctl is-active --quiet course-api.service
curl --fail --silent --show-error \
  http://127.0.0.1:8080/actuator/health/readiness
sudo journalctl -u course-api -b --since "5 minutes ago" --no-pager
```

This is only a **single check**; production requires polling with deadlines/backoff, synthetic business health checks, ALB target registration verification, and latency/error-budget monitoring. On failure, roll back before re-enabling traffic.

## 18. Rollback and Release Retention

### 18.1. Reverting to an Older Release

Assuming release `1.2.2` is verified safe and still intact:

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

**Rolling back a JAR does not automatically roll back database schemas or OSS data.** If the new release ran a non-backward-compatible RDS migration, the older JAR may fail immediately. Design database changes using **expand–migrate–contract**, test compatibility across at least N-1 releases, and maintain separate backups and migration rollback plans. Never restore a production database casually just to get an app to start.

### 18.2. Rollbacks Must Pass the Same Security Checks

- Do not revert to an older JAR with critical CVEs if it has been revoked.
- Never relax secrets or permissions just to "let the old version run."
- Keep a release log with checksums, deployer identity, timestamps, tickets, and signed approvals.
- After rollback, monitor HTTP error rate, p95 latency, DB pool, OSS access, and ALB target health.
- If the service runs message consumers, verify event schemas and consumer offsets when reverting versions.

### 18.3. How Many Releases to Retain?

Retain several recent releases per retention policy and disk capacity; never delete the active release or versions within the rollback window. On small system disks, release JARs, heap dumps, and journald logs can fill storage; monitor `df` and `du`, and clean up by explicit manifest rather than `rm -rf /opt/course-api/releases/*`.

## 19. Deploying with Alibaba Cloud Cloud Assistant

### 19.1. Why Use Cloud Assistant?

Alibaba Cloud **Cloud Assistant** executes shell commands and manages ECS instances without requiring inbound SSH; it integrates with RAM permissions, instance scopes, resource groups/tags, and execution logs. The agent is typically preinstalled on modern public ECS images, though agent status should always be verified before use.

Sources: [Cloud Assistant overview, 09/2026](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-10), [Run Cloud Assistant commands, 2026](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-immediate-execution-feature).

### 19.2. Do Not Use Send File for Large JARs

Per Alibaba Cloud documentation (**2026-08-11**), the **Upload a file** feature via Cloud Assistant supports files up to **24 KB**; this suits small unit files, YAML configs, or scripts, **not** Spring Boot fat JARs that are often tens of megabytes. Deliver JARs via a private OSS bucket or signed artifact repository using the pipeline/instance RAM role or an approved file distribution method; use Cloud Assistant only to trigger **checksum verification, release installation, and restart commands**.

Source: [Upload a file to ECS — 24 KB limit](https://www.alibabacloud.com/help/en/ecs/user-guide/upload-files-to-ecs-instances).

### 19.3. Workflow with Cloud Assistant

1. CI builds the JAR and release manifest, running tests and security scans.
2. Publish the artifact to a **private OSS bucket** or signed repository.
3. Record `releaseId`, checksum, Region, ECS target tags, and approver.
4. Cloud Assistant runs under an O&M RAM role scoped to `ecs:RunCommand` and approved target instances.
5. On the VM, fetch the artifact using workload identity/authorized pipeline and verify SHA-256.
6. Install the immutable release under `/opt/course-api/releases` and update the symlink.
7. For multi-node ALB setups, drain the target before restarting.
8. Run `systemctl restart`, poll readiness with a deadline, and roll back on failure.
9. Mark the ALB target healthy and monitor p95/5xx/restarts.
10. Record the deployment report/command invocation status and clean up staging files per retention policy.

**Security:** Cloud Assistant commands can run with high privileges (root by default in some modes), so restrict IAM policies, target tags, command content, execution user, and auditing. Cloud Assistant does not automatically make arbitrary shell scripts safe. When SSH is unnecessary, Session Manager can eliminate inbound TCP 22 exposure.

Sources: [Run commands as non-root via RAM](https://www.alibabacloud.com/help/en/ecs/user-guide/run-cloud-assistant-commands-as-a-regular-user), [Session Manager on ECS](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-an-instance-by-using-session-manager-1).

### 19.4. Do Not Mistake `RunCommand` Accepted for Deployment Completed

`RunCommand` is an **asynchronous ECS OpenAPI**. When automating via Java SDK/CLI, poll `DescribeInvocations`/`DescribeInvocationResults` to confirm command completion and exit codes, **then** check `systemctl` + readiness + ALB target health. A `RunCommand` HTTP 200 response does not prove Java is running properly. <https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runcommand>

## 20. Auto-Start After Reboot and Recovery Policy

### 20.1. `systemctl enable` Configures Boot Startup

```bash
sudo systemctl enable course-api.service
sudo systemctl is-enabled course-api.service
sudo systemctl list-unit-files | grep 'course-api'
```

With `WantedBy=multi-user.target`, the service is pulled into normal multi-user boot. This does not make the daemon run independently while the VM is stopped. If the ECS instance is `Stopped`, systemd cannot start the application; once the ECS instance starts and the OS boots, the service starts.

Alibaba Cloud also documents using systemd to auto-start services when ECS resumes from **Economical Mode**. <https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-scheduled-startup-or-shutdown-feature-to-reduce-costs>

### 20.2. Controlled Reboot Verification

On a sandbox instance and only within a maintenance window:

```bash
sudo systemctl is-enabled course-api
sudo reboot
```

After the VM boots back up, connect via **Session Manager / secured SSH** and check:

```bash
systemctl is-active course-api
sudo systemctl status course-api --no-pager
sudo journalctl -u course-api -b -n 100 --no-pager
curl --fail --silent --show-error \
  http://127.0.0.1:8080/actuator/health/readiness
```

**Never reboot a standalone production ECS instance serving live traffic**, as all in-flight requests are dropped and downtime occurs. With multiple instances, drain from ALB before rebooting and re-enable once Ready.

### 20.3. Common Auto-Start Failure Causes

- Java binary path changed after an OS patch/update.
- JAR symlink points to a deleted release.
- `EnvironmentFile` missing or not UTF-8 encoded.
- Secret configs not mounted/fetched before startup.
- DB/DNS/metadata service not yet ready when JVM starts.
- Full disk or altered permissions after snapshot restore.
- `Restart=on-failure` hit the start limit.
- JVM crash due to insufficient RAM or invalid JVM flags.

**Never use a fixed `sleep 60` as a standard fix** for startup ordering dependencies; use bounded retries/backoff in the app, probes, and alerts rather than arbitrary shell sleeps.

## 21. Rolling Deployment Across Multiple ECS Instances with ALB

### 21.1. Single ECS vs. Multi-ECS

| Design | During Deploy / Restart | Availability |
|---|---|---|
| 1 ECS + systemd | Downtime from Java stop until Ready | Suitable for POCs or apps tolerating downtime |
| 2+ ECS behind ALB | Drain and update one instance at a time | Can sustain traffic if enough healthy targets remain |
| ECS Auto Scaling + ALB | Replaces instances via image/user data/template | Must validate warm-up, health, capacity, and billing |
| Blue-green two target groups | Shifts traffic per deployment gate | Requires double capacity during cutover |
| ACK/SAE | Managed deployment workflows | Different products, still need readiness and retries |

systemd has no built-in orchestrator to roll an entire Auto Scaling group. For multi-ECS deployments, pipelines, Cloud Assistant, OOS, or Auto Scaling must enforce **ordering**, minimum healthy count, and health gates.

### 21.2. Rolling Update Timeline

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

### 21.3. What to Measure During Rollout

- Remaining `healthy targets` count at every point in time.
- CPU/RAM/RDS connection capacity when only N-1 instances remain.
- ALB deregistration delay and active connections.
- Time-to-ready of each release, JVM warm-up, GC, and DB pools.
- API p95/p99, 5xx rate, connection resets, and retry multipliers.
- Code/schema backward compatibility while v1 and v2 serve simultaneously.
- Rollback duration per target/Region/AZ.

**Never update all nodes in parallel** when continuous availability is required. If a new target fails health checks, halt the rollout and roll back that target; do not push a bad release to the remaining healthy nodes.

## 22. Service Observability, Alerting, and SLOs

### 22.1. Metrics to Monitor

| Metric (Suggested Name) | Source | Meaning |
|---|---|---|
| `systemd_unit_active` | systemd/agent script | Process health |
| `systemd_restarts_total` | systemd/journal scrape | Crash loops |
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
| `disk_available_bytes` | CloudMonitor | Disk exhaustion risk |
| `deploy_duration_seconds` | Pipeline | Deployment lead time |
| `deploy_rollback_total` | Pipeline/SLS | Change failure rate |

Metric names above **are recommendations**, not a claim that every metric exists in CloudMonitor without installing agents or exporters. An effective dashboard correlates `releaseId`, ECS instance ID, ALB target group, JVM p95, SG changes, and RDS/OSS errors.

### 22.2. Illustrative SLOs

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

These numbers are **classroom assumptions**, not Alibaba Cloud SLAs. If warm-up or DB migrations push startup past 60 seconds, do not fake early readiness to "hit the KPI": fix readiness, capacity, and SLOs based on evidence.

### 22.3. Minimum Alerts

- Unit `failed` or `start-limit-hit`.
- ALB healthy targets below minimum threshold.
- Readiness DOWN or excessive p95 time-to-ready.
- Abnormal CPU/RSS memory/GC pause spikes, or OOM kills.
- Spikes in `5xx`, latency, RDS pool pending, or OSS SDK errors.
- Disk usage > threshold before journald/JAR releases fill storage.
- Secret/STS refresh errors, or SG rule modifications outside change windows.
- High deployment rollback rates or release ID mismatches across instances.

### 22.4. Structured Logs and PII

Log lines should include timestamp, log level, service/release, `traceId`, `requestId`, route template, and status/latency, while **excluding** JWTs, AccessKeys, passwords, student request bodies, or raw signed OSS URLs. In SLS, limit retention and indexed fields per compliance, and avoid per-user-ID Prometheus labels (high cardinality).

## 23. Cost and ECS Operations vs. Managed Runtimes

### 23.1. TCO Model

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

No fixed USD prices are given because costs vary by Region, CPU/RAM/disk, Pay-as-you-go/Subscription/Savings Plans, and network/ALB traffic. Consult [Alibaba Cloud Pricing](https://www.alibabacloud.com/pricing) and actual Cost Management/Billing.

### 23.2. Cost Optimization Means More Than Lowering Xmx

Cutting `Xmx` too aggressively causes GC spikes, raising p95 and CPU usage; upsizing VMs to mask an uninvestigated memory leak wastes money. Measure CPU, RSS, heap, metaspace, and IOPS before right-sizing. For cyclical traffic:
- Multi-AZ HA adds cost but reduces outage risk.
- Scheduled ECS start/stop for **lab/dev** saves compute via Economical Mode; disks, EIPs, and snapshots still incur charges.
- Never stop 24/7 production ECS instances solely to cut bills without an alternative serving model.
- Verbose DEBUG logging across millions of requests can generate significant SLS costs.

### 23.3. systemd Does Not Replace Scaling

`Restart=on-failure` revives a crashed process; it does not add replicas when QPS surges or RDS pools fill up. If an ECS instance sits at 90% CPU continuously, scale up/out with ALB/Auto Scaling and database capacity; restarting only causes recurring downtime.

## 24. Lab A — Building the Service from Scratch on a Sandbox ECS

**Goal:** an ECS Linux instance running a Spring Boot JAR managed by systemd, auto-starting on boot, with no root process.

### 24.1. Prerequisites

- An **owned lab ECS** with an authorized VPC/SG; never touch production VMs.
- Alibaba Cloud Linux 3, suitable Java 17/21, sufficient RAM/disk; Cloud Assistant or SSH from trusted IPs.
- Built/tested JAR artifact, release version, trusted checksum; no real student data.
- Mock or sandbox DB/OSS configuration with an appropriate RAM instance role.
- Log retention/cleanup budget; avoid creating EIPs/public IPs unless required.

### 24.2. Lab Steps

1. Check `cat /etc/os-release`, `systemctl --version`, and RAM/disk.
2. Install Dragonwell/OpenJDK from the official repository; run `java -version`.
3. Create the `courseapi` Linux group/user, and `/opt` and `/etc` directories with `0750`.
4. Create `runtime.env` (non-secrets only) and `application-prod.yml` with Actuator/readiness.
5. Install the checksum-verified JAR into `releases/course-api-1.2.3.jar` (`root:courseapi 0640`).
6. Create symlink `current.jar` pointing to the release JAR using temp link + rename.
7. Install `course-api.service`, run `systemd-analyze verify` and `daemon-reload`.
8. Run `systemctl enable --now course-api`.
9. Verify with `systemctl status`, `journalctl`, `ss`, and `curl` readiness.
10. Verify Java runs as `User=courseapi`, not root; confirm the unit file and app JAR are root-owned.
11. Call a mock business endpoint; record release, HTTP status, and latency.
12. Stop the sandbox VM after saving evidence if no longer needed, and verify billing.

### 24.3. Pass Criteria

- systemd unit is enabled and active with the right JVM MainPID.
- Readiness returns 200 when ready and the business request succeeds.
- Public inbound port 8080 is unnecessary.
- User `courseapi` cannot modify the JAR file; journal contains logs without secrets.
- `StartLimitBurst`/`RestartSec` are properly understood without disabling protections just to "make it run."

## 25. Lab B — Restart, Reboot, and Graceful Shutdown

**Goal:** verify the three lifecycles: **`systemctl restart`**, **ECS reboot**, and **graceful HTTP draining**.

### 25.1. Restart

1. Record current PID, release ID, status, and readiness.
2. Send a mock slow GET request (under 30 seconds) to the lab environment.
3. Run `sudo systemctl restart course-api` from an authorized management session.
4. Observe SIGTERM, Spring shutdown logs, and in-flight GET completion or connection reset.
5. Verify the PID changed and readiness returned to UP.
6. Record downtime, HTTP 5xx, request duration, and StartLimit status.

### 25.2. Reboot

1. Confirm `systemctl is-enabled` returns `enabled`.
2. On a disposable lab ECS, execute `sudo reboot`.
3. Verify Cloud Assistant / Session Manager reconnects.
4. Check `journalctl -u course-api -b` and Actuator readiness.
5. Confirm the app uses the right profile, secrets, and Java path without relying on an interactive user shell.
6. Record boot-to-ready latency and stop the lab if finished to control costs.

### 25.3. Discussion

- Why does SIGTERM differ from SIGKILL?
- Why does systemd `active` appear before readiness?
- Why can a single ECS instance never achieve zero-downtime restarts?
- If RDS is unavailable during reboot, should you use retry/backoff/health checks or keep rebooting the VM?
- On timeout, user POST retries risk double submission; why is idempotency required?

## 26. Lab C — Unit Hardening and Negative Tests

**Goal:** prove the service needs no root privileges and hardening does not strip required access.

1. Inspect `id courseapi` and `stat`/`namei -l` on the JAR, configs, and unit.
2. Verify user `courseapi` can read the JAR/configs but **cannot modify or delete** releases.
3. Enable `ProtectSystem=strict`, `ProtectHome=true`, `NoNewPrivileges=true`, and `PrivateTmp=true`.
4. Attempt to write a file from the lab app into `/opt/course-api` → must be blocked.
5. Attempt to write into `/var/lib/course-api` → must succeed if the app genuinely requires it.
6. Attempt to read `/root/private` → must be blocked (use dummy files, not real sensitive data).
7. Verify RDS/OSS SDKs still work via RAM role and network controls.
8. Verify no AccessKeys or passwords exist in unit files, environment files, journal, or SLS.
9. Verify `/actuator/env` and `/actuator/heapdump` are not publicly exposed.
10. Test removing `runtime.env` in the lab, observing startup failure and following the runbook.
11. Restore the baseline config after testing; never disable sandbox protections to mask permission errors.

**Never run intrusive negative tests against shared/third-party accounts or VMs or generate malicious workloads.** Use dummy files within lab account boundaries and record evidence.

## 27. Lab D — Release Upgrade, Rollback, and Database Compatibility

### 27.1. From v1.2.2 to v1.2.3

1. Prepare two lab JARs targeting the same Java version and a compatible mock DB schema.
2. Verify the checksum/signature of the new release before installing.
3. Install the JAR into `/opt/course-api/releases` without deleting the old version.
4. Record the original symlink rollback target.
5. Update the symlink via temp link + `mv -Tf`, then restart the service.
6. Wait for readiness with a deadline; record release ID from `/actuator/info` if configured.
7. Send synthetic GET and idempotent POST requests against lab data.
8. If v1.2.3 fails startup, repoint the symlink to v1.2.2 and restart.
9. Verify business health and ALB registration post-rollback.
10. Practice a backward-compatible schema migration and analyze why rolling back a JAR does not revert the DB.

### 27.2. Canary at Multi-ECS Scale

- Drain one ECS target from ALB, deploy/verify/re-enable it.
- Monitor p95/5xx and proceed to the second target only after the first remains healthy over a stability window.
- If the canary release fails, roll back that target and **halt** rollout; do not propagate faults to healthy nodes.
- When using Auto Scaling, update the launch template/image for the new release; otherwise newly scaled instances will launch the old version.

### 27.3. Success Criteria

- No corrupted release JARs or missing symlinks.
- Reproducible rollback without relying on memory of "commands tried earlier."
- N-1 compatible DB schema with intact API and message contracts.
- Audited checksums, tags, deployers, change tickets, and health gates.

## 28. Lab E — Multi-ECS ALB and Failure Testing

**Goal:** understand that systemd supervises only single-host processes, whereas ALB distributes traffic and preserves availability during single-host restarts.

1. Provision or use **two authorized lab ECS instances** with identical service versions and configurations.
2. Create an ALB server group/target group on private port 8080, with SG allowing only ALB into the backend.
3. Configure HTTP health checks on the proper route/probes; confirm both targets are healthy.
4. Send synthetic HTTP GETs through ALB; record `servedBy`/instanceId via a **lab-only** response header.
5. Drain/remove ECS-A from the target group.
6. Restart the service on ECS-A while ECS-B carries traffic within capacity.
7. Once ECS-A is Ready and target-healthy, re-enable A and repeat for B.
8. Simulate readiness DOWN on A and confirm ALB routes away from the unhealthy target per health policy.
9. Verify p95, HTTP 5xx, active connections, and SG source restrictions.
10. Clean up **owned** ALB/ECS/EIP/security groups if the lab incurs charges and is no longer needed.

Do not provision two real ECS/ALB instances if budget is unavailable: diagram the topology, model server groups, and draft the test plan instead.

## 29. Troubleshooting: systemd, JVM, Network, ALB, and RDS

### 29.1. Common Failure Table

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `systemctl: command not found` | OS lacks systemd / minimal container | `cat /etc/os-release`, check PID 1 |
| Unit reports `Loaded: not-found` | Wrong path or daemon not reloaded | `/etc/systemd/system`, `daemon-reload` |
| `Unit has a bad unit file setting` | Unsupported directive for version / wrong section | `systemd-analyze verify`, systemd version |
| `Unknown lvalue Type/LoadCredential` | Using newer systemd directives on 239 | Use compatible baseline unit |
| `status=203/EXEC` | Wrong Java path / missing permission / `noexec` | `command -v java`, `stat`, `mount` |
| `status=217/USER` | Missing or wrong `User=` | `getent passwd courseapi` |
| `status=200/CHDIR` | `WorkingDirectory` missing or non-traversable | `namei -l` on path |
| `Failed to load EnvironmentFile` | `runtime.env` missing / permissions / bad format | `stat`, UTF-8, systemd syntax |
| `Unable to access jarfile` | Broken `current.jar` or permission denied | `readlink -f`, `namei -l`, checksum |
| `UnsupportedClassVersionError` | Build Java newer than runtime Java | `java -version`, build release target |
| `no main manifest attribute` | Non-executable / un-repackaged JAR | Maven Spring Boot plugin / manifest |
| Process exits soon after start | Config/DB/port exception or bad JVM flags | `journalctl -u` stack trace |
| `Address already in use` | Another process holds port 8080 | `ss -ltnp`, stop duplicate carefully |
| systemd active but curl returns 503 | Readiness DOWN / downstream failure | Actuator groups + logs |
| systemd active but curl connection refused | JVM not bound yet / bound wrong NIC/port | `ss`, `server.address/port`, startup logs |
| Local curl 200, ALB health unhealthy | Wrong SG source / health path / port / cert | ALB target health + SG |
| ALB times out while localhost is fast | SG/VPC/ALB listener/target group issue | Trace ALB→private IP path |
| `Start request repeated too quickly` | Restart storm / start limit hit | Fix root cause, then `reset-failed` |
| Service stops on SSH logout | Launched manually in background instead of systemd | Foreground `ExecStart` in unit |
| `Restart=on-failure` skips restart after `systemctl stop` | Intentional administrative stop | Expected behavior |
| Service does not start after reboot | Only ran `start`, forgot `enable` | `is-enabled`, boot journal |
| DB outage restarts all ECS instances | App crashes/restarts on dependency outage | Bounded retries, degrade/readiness policy |
| `Read-only file system` | `ProtectSystem=strict` blocks writes | `StateDirectory` / `ReadWritePaths` |
| `Permission denied` reading JAR | Wrong file group/path/`ProtectHome` | `namei -l`, `User=` |
| Logs missing after reboot | Volatile journal / short retention | journald config / SLS forwarding |
| Journal fills system disk | Debug logs / unbounded retention | Limit/rotate/forward to SLS |
| HTTP p99 spikes after deploy | JVM warm-up/GC/pools/DB query plan | Compare versions, JFR, metrics |
| JVM `OutOfMemoryError` | Heap leak / concurrency / pool sizing | Heap/RSS/native sizing, restart caps |
| Process killed via SIGKILL on stop | `TimeoutStopSec` too short / hung shutdown | Spring lifecycle hooks, grace budget |
| Java REST API gets 403 from OSS | RAM role / bucket policy / STS issue | Effective role/bucket prefix, logs |
| Browser sees raw Actuator details | Improper endpoint exposure / SG | Restrict health/management endpoints |
| Deploy script reports success yet old JAR runs | Symlink unchanged or JVM not restarted | `readlink -f` + release info |
| v1 rollback fails JDBC schema | Incompatible database migration | Expand-contract migration planning |
| Cloud Assistant fails sending large JAR | Send File 24 KB limit | Private OSS/artifact delivery |
| Cloud Assistant `RunCommand` accepted yet app fails | Async command unfinished or failed | `DescribeInvocationResults` + health |
| Simultaneous multi-ECS deploy causes outage | No rolling/drain sequencing | Staged multi-target rollout |
| ECS instance is `Stopped` | systemd cannot run on stopped VM | ECS lifecycle/instance status |
| Billing increases after lab | Uncleaned ECS/EIP/disk/SLS/ALB | Asset inventory / cost tags |
| Logs expose AccessKey/password | Debug/interceptor leaked secrets | Rotate secrets, restrict SLS, incident |

### 29.2. 14-Step Runbook

1. Identify ECS instance ID, Region, `releaseId`, timestamp, and symptoms.
2. Verify ECS `Running`, CPU/memory/disk, CloudMonitor, and VPC/SG.
3. Check `systemd --version`, `systemctl status`, MainPID, and exit status.
4. Read `journalctl -u course-api -b` and service restart count.
5. Check `readlink -f current.jar`, checksum, and active release version.
6. Check `/usr/bin/java -version` and class-file runtime compatibility.
7. Verify `User`/`Group`/`WorkingDirectory`/`EnvironmentFile` and filesystem permissions.
8. Check `ss -ltnp` and local `curl` readiness.
9. If local health is UP while external fails, inspect ALB health, SG, VPC, routing, and TLS.
10. If Java startup fails, inspect config/RDS/OSS/STS exceptions; do not disable hardening permanently.
11. If in a restart storm, fix the root cause before resetting the start limit.
12. If caused by a new deploy, roll back to a checksum-verified JAR when safe and schema-compatible.
13. Monitor business errors, p95 latency, and ALB healthy targets post-fix.
14. Document incident, remediation, owner, cost impact, and regression tests.

Never use `kill -9`, `chmod -R 777`, public port 8080 exposure, or root AccessKeys in YAML as permanent fixes.

## 30. 60-Case Safety Test Matrix

| Test | Scenario | Expected Result |
|---|---|---|
| T1 | ECS Linux with systemd 239 | Use unit compatible with `Type=simple` |
| T2 | Attempting `Type=exec` on systemd 239 | `verify` catches version incompatibility |
| T3 | Unit edited without `daemon-reload` | New config is not loaded yet |
| T4 | Unit at proper path, root-owned 0644 | systemd verify PASS |
| T5 | `User=courseapi` does not exist | systemd fails; does not fall back to root |
| T6 | JAR inside `/root`, `ProtectHome=true` | Fails permissions; move to `/opt` |
| T7 | JAR `0640 root:courseapi` | User `courseapi` can read, cannot modify |
| T8 | Unit file user-writable | Fails hardening review |
| T9 | `WorkingDirectory` missing | Start fails with CHDIR error |
| T10 | Wrong Java path | `203/EXEC` or equivalent |
| T11 | Java class version > runtime | `UnsupportedClassVersionError` |
| T12 | JAR not repackaged as executable | Startup fails on manifest/launcher |
| T13 | `current.jar` symlink deleted | Start fails; does not silently run another copy |
| T14 | `runtime.env` missing | Unit fails; does not silently run wrong profile |
| T15 | `runtime.env` holds plaintext password | Fails security review |
| T16 | `systemctl enable` without `start` | `is-enabled` enabled; `is-active` inactive |
| T17 | `systemctl enable --now` | Active and boot-enabled (when app healthy) |
| T18 | systemd active before HTTP binds | Readiness fails; traffic not opened yet |
| T19 | TCP 8080 listening while health DOWN | Not considered business-ready |
| T20 | Health readiness UP | Marks ALB target healthy per config |
| T21 | Liveness probe depends on RDS | Fails resilience design |
| T22 | Actuator `env`/`heapdump` public | Fails security |
| T23 | App binds `127.0.0.1`, ALB calls private IP directly | ALB cannot connect; fix bind/path |
| T24 | App binds `0.0.0.0`, SG omits ALB | ALB unreachable; scope SG fix |
| T25 | SG port 8080 open `0.0.0.0/0` | Fails security policy |
| T26 | SSH port 22 open worldwide | Fails security policy |
| T27 | Cloud Assistant Session Manager replaces SSH | No inbound SSH needed when properly configured |
| T28 | Linux user `courseapi` granted root privileges | Fails least privilege |
| T29 | RAM instance role used for OSS `GetObject` | No static AccessKey needed |
| T30 | ECS role has `all:*` permissions | Fails least privilege |
| T31 | `ProtectSystem=strict` blocks writes to `/opt` | Expected denial |
| T32 | `StateDirectory=course-api` writable | App writes to `/var/lib/course-api` |
| T33 | `PrivateTmp=true` | App tmp namespace isolated |
| T34 | Java app reads `/root/private` | Denied |
| T35 | journald captures process logs | `journalctl -u` returns logs |
| T36 | Non-persistent journal across reboot | Do not claim log persistence unless configured |
| T37 | Logs contain RDS password/AccessKey | Fail; rotate & sanitize |
| T38 | `Xmx` set near total ECS RAM | Fails capacity plan |
| T39 | Java memory leak OOM restarts | systemd restart cap triggers, alert/root cause |
| T40 | 10 restarts in 1 minute | `StartLimitBurst` stops storm |
| T41 | Intentional `systemctl stop` | No auto-restart by `on-failure` |
| T42 | `systemctl restart` | JVM PID changes, health gate re-runs |
| T43 | SIGTERM with in-flight request | Graceful bounded completion |
| T44 | `TimeoutStopSec` < Spring grace | Fails drain configuration |
| T45 | Forced SIGKILL | Risk of dropped requests; last resort only |
| T46 | Single ECS restart | Downtime expected; never advertise zero-downtime |
| T47 | Two ECS behind ALB, drain one | Remaining target holds capacity |
| T48 | All targets restart simultaneously | Fails rolling deploy plan |
| T49 | New JAR checksum mismatch | Reject artifact before deploy |
| T50 | New release root-owned immutable | App cannot modify binary |
| T51 | Symlink swap via same-filesystem `mv` | Target updates atomically |
| T52 | Symlink updated without restart | Running JVM stays on old version |
| T53 | New release health fails | Roll back to previous JAR |
| T54 | New DB schema not backward-compatible | JAR rollback fails; needs migration plan |
| T55 | External Spring config override | Effective `prod` profile applied |
| T56 | Cloud Assistant Send File >24 KB | Use private OSS/artifact delivery |
| T57 | Cloud Assistant `RunCommand` accepted | Query async result + health |
| T58 | Lab ECS reboot | Enabled service auto-starts, readiness returns |
| T59 | ECS stopped/standby | systemd cannot serve while VM stopped |
| T60 | Lab ECS cleaned up while disk/EIP/SLS still bill | Inventory/billing reconciliation |

Restart/reboot, quota, network, and ALB tests must run only on authorized systems; in production, use change windows/canaries and rollbacks. Never run chaos tests against a shared Cloud Assistant fleet or customer VMs.

## 31. Case Study: Course API on Multi-AZ ECS

**Hypothetical scenario:** an LMS serving 500,000 learners uses RDS MySQL for learning progress, OSS for materials, and Spring Boot `course-api`. Initially it runs on one ECS instance; during enrollment season, peak QPS jumps 5x and maintenance is needed without taking down the entire API.

### 31.1. Three Options

| Option | Architecture | Pros | Risks |
|---|---|---|---|
| A | Single ECS + systemd + SG | Simple, baseline cost | Single point of failure, downtime on every restart |
| B | Two or three ECS + ALB + systemd | Health routing, rolling updates, multi-AZ HA | Added ALB/replica cost; must keep configs/releases consistent |
| C | ACK/SAE-managed deployment | Automated rolling/scaling/containers | Toolchain/runtime and operational transition |

The team chooses **Option B during scaling** if they want to keep managing ECS/JARs while maintaining two healthy backend targets. Multi-AZ placement, ALB target groups, and N-1 capacity are mandatory—not simply doubling machines.

### 31.2. Proposed Deployment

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

Keep session state in Redis/Tair/RDS or use stateless auth rather than storing sessions in ECS-A memory and expecting requests routed to B to preserve them. If RDS is overloaded, adding ECS instances increases DB connections and can slow the backend further. ALB routing cannot cure inefficient SQL queries.

### 31.3. Exercise Deliverables

1. Diagram ALB/ECS/SG/RDS/OSS/RAM and private/public request paths.
2. Specify the OS/systemd/JDK compatibility matrix for the chosen ECS image.
3. Build a non-root, restart-limited, graceful `course-api.service` unit.
4. Structure immutable JAR releases, external configs, and secret storage.
5. Prove `active` differs from `readiness` using a mock failure.
6. Set startup/restart SLOs and ALB target health thresholds.
7. Design networking with port 8080 restricted to ALB SG and SSH restricted to trusted IPs/Session Manager.
8. Design RAM instance role + OSS prefix permissions and RDS credential rotation.
9. Build a rolling deployment and rollback plan with N-1 capacity.
10. Size JVM heap/native memory headroom and threads/DB pools against QPS.
11. Design journald→SLS logging and alerts for OOM/5xx/restarts/healthy targets.
12. Account for Cloud Assistant async command results and file size limits.
13. Estimate ECS/ALB/RDS/OSS/disk/SLS TCO by Region.
14. Write a test plan covering at least 20 negative cases from T1–T60.
15. Document artifacts, owners, security reviews, change windows, and data backup/restore policies.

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

## 32. Self-Check Questions

1. **What does systemd manage?** Process start/stop, restarts, signals, dependencies, logs, and cgroups—not business readiness.
2. **Why not run `nohup java -jar &` in production?** Hard to monitor/autostart/roll back; poor process supervision.
3. **Which systemd version does Alibaba Cloud Linux 3 use per docs?** systemd 239.
4. **Why use `Type=simple` in the sample?** Compatible with systemd 239 and runs in the foreground.
5. **Does `systemctl start` succeeding mean Spring is Ready?** No.
6. **Difference between `enable` and `start`?** Configures boot autostart vs. runs immediately.
7. **What must follow editing a unit file?** `daemon-reload`, then controlled apply/restart.
8. **Who should own the JAR?** Root-owned, readable by the app group, non-writable by the app user.
9. **Is `User=courseapi` equivalent to a RAM role?** No; one is a Linux user, the other is cloud IAM.
10. **Why separate `/opt`, `/etc`, and `/var/lib`?** Separates immutable binaries, configs, and writable state.
11. **Should `EnvironmentFile` store RDS passwords?** Not recommended because environment variables are not a secret store.
12. **Why not use `Type=notify` by default?** Spring Boot does not send `sd_notify` without explicit integration.
13. **Does `Restart=on-failure` restart after an intentional `stop`?** No.
14. **What is `StartLimitBurst` for?** Preventing crash loops.
15. **Can systemd `active` occur before readiness?** Yes.
16. **Spring Boot readiness endpoint?** `/actuator/health/readiness` when probes are enabled.
17. **Should liveness fail when RDS is down?** Usually no, to avoid cascading restarts.
18. **Can ALB health rely directly on systemd `ActiveState`?** No; it needs HTTP/target health checks.
19. **Can the Spring app bind `127.0.0.1` when ALB calls private IP directly?** No.
20. **Who should SG port 8080 allow?** Trusted internal ALB/source SGs.
21. **Can Cloud Assistant replace opening inbound SSH?** Yes, given proper agent, RAM, and endpoint setup.
22. **What is Cloud Assistant Send File's limit per 2026 docs?** 24 KB.
23. **Does `RunCommand` returning HTTP success guarantee app deployment finished?** No; query invocation results and health.
24. **How does SIGTERM differ from SIGKILL?** Opportunity for graceful cleanup vs. immediate termination.
25. **How do `TimeoutStopSec` and Spring grace relate?** systemd's upper bound must exceed the app graceful phase.
26. **What does `ProtectSystem=strict` block?** Filesystem writes outside allowed paths.
27. **What does `StateDirectory` give the service?** A writable `/var/lib/...` directory.
28. **Does `Xmx` equal total ECS memory?** No; native and OS overhead exist.
29. **Do Java OOM and Restart fix leaks?** No.
30. **Does swapping a JAR symlink update a running JVM?** No; a restart is required.
31. **Why use a temp symlink + rename?** Minimizes the window where the link is missing or half-written.
32. **Does rolling back a JAR revert RDS migrations?** No.
33. **What is needed for zero-disruption deploys on ECS?** Multi-instance/ALB/drain/readiness/rolling updates.
34. **Can a single ECS guarantee zero-downtime restarts?** No.
35. **Are stdout logs alone enough for production?** You also need proper retention, redaction, SLS/alerts, and tracing.
36. **Why not expose `/actuator/env` publicly?** It can leak secrets and configs.
37. **Does an ECS RAM instance role avoid AccessKeys?** Yes, when SDKs support role-based STS.
38. **Should you cut `Xmx` blindly to save money?** No; measure GC, RSS, and latency.
39. **Does scheduled ECS Economical Mode make disks/EIPs free?** No; retained storage and network resources still bill.
40. **What to verify after rollback?** MainPID/release, readiness, ALB health, business p95/5xx, and DB compatibility.

## 33. Official References (Verified 2026-11-29)

Use the links below to verify **OS versions, systemd directives, Java runtimes, Cloud Assistant/SG/RAM, and Spring Boot lifecycle**. In operations, check your specific Region, image release, and systemd package, as they may differ from upstream manuals.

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

**Conclusion:** For Spring Boot on Alibaba Cloud ECS, systemd provides a **reliable process supervision foundation**, but production outcomes depend on release organization, user/file permissions, externalized configs, shutdown handling, Actuator readiness, ALB target health, RAM/SGs, and monitoring. Run Java in the **foreground under an unprivileged user**, use a **unit compatible with the OS's systemd**, publish immutable JARs with checksums and rollbacks, monitor **real readiness rather than just systemd active**, and run multiple healthy ECS targets when downtime must be avoided. A successful `systemctl start` is only the starting line—not proof that the application is operating safely for users.
