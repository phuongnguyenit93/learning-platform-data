# Running Tomcat via Scripts, OS Services, and Containers

**Apache Tomcat** can be operated as a manually launched Java process, an **operating system service** that starts automatically with the machine, or a **container** managed by Docker/Kubernetes. Although all three use Catalina, Coyote Connector, Servlet, and WAR, the three ways of running differ significantly in **who owns the process**, **how stop commands are received**, **where configurations and logs are stored**, **system permissions**, and **service readiness conditions**.

Beginners often run `startup.sh` successfully on a laptop and then copy that exact command into `systemd ExecStart` or Docker `CMD`. The consequences can be that the service reports having exited even though Tomcat is still alive, the container stops immediately after starting, SIGTERM cannot be forwarded, or the process receives a stop command without an appropriate shutdown mechanism. This lesson explains how to choose a run model, provides practical configurations for Linux, Windows, Docker, and Kubernetes, and establishes verification, security, and troubleshooting procedures.

The scope is **standalone Tomcat run under different operational forms**, not embedding `org.apache.catalina.startup.Tomcat` into a Java application that manages its own lifecycle. Examples use Tomcat 11 and Java 21 for illustration; Tomcat 11 requires Java 17 or higher. Paths, service names, and image tags are examples that must be replaced with actual values from your environment.

## 1. Choose a Deployment Model Before Configuring

### 1.1. Three Common Models

| Model | Who monitors the process? | Typical startup command | Strengths | Notes |
|---|---|---|---|---|
| Manual script | Operator/shell or custom script | `catalina.sh run` / `startup.sh` | Easy to learn, inspect configs, debug | Does not automatically guarantee restart, boot startup, or lifecycle |
| OS service | systemd (Linux), Windows Service Control Manager + Procrun | systemd `ExecStart` or `service.bat install` | Autostart, restart policy, journal/events, permission management | Must configure foreground mode, account, and stop semantics correctly |
| Container | Docker/Compose, Kubernetes/kubelet | Image `CMD ["catalina.sh","run"]` | Immutable deployment, isolation, orchestration | Requires understanding PID 1, cgroup, probes, volumes, signals, and rollout |

No single model is automatically "faster" for every workload. The decision depends on the organization's environment, level of automation, number of instances, configuration separation, security policy, scaling needs, and existing operational tools.

### 1.2. One JVM, Multiple Lifecycle Layers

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

The operational goal is to maintain **a single process supervisor**, avoiding having two tools manage start/stop in conflicting ways.

### 1.3. Things to Agree Upon

Before deploying, answer these questions:

1. Which Tomcat and JDK versions? Does the WAR use the right generation of Jakarta API?
2. Where are configurations placed? Who owns `CATALINA_BASE`?
3. Which address does the HTTP port bind to? Is there a reverse proxy/TLS termination?
4. Does the start command keep the process in the foreground or fork to the background?
5. Is stopping done via shutdown command, service control, or Unix signal?
6. Who keeps and rotates logs? Is there centralized logging?
7. Which user/group runs Tomcat? Are privileged ports needed?
8. Are health/readiness checks and a shutdown deadline in place?
9. When the process dies abnormally, who restarts it and applies backoff?
10. Will replacing the WAR/config and rolling back cause disruption?

**Being able to serve a URL** is not enough to prove a production operational configuration is correct.

## 2. Core Directories and Environment Variables

### 2.1. CATALINA_HOME and CATALINA_BASE

`CATALINA_HOME` is the **Tomcat binary distribution** installation directory: startup scripts, runtime libraries, and distribution files.

`CATALINA_BASE` is the configuration and data directory for **a single Tomcat instance**. If not set separately, it typically defaults to `CATALINA_HOME`. Separating the two directories keeps the binary nearly immutable and allows multiple instances to share one distribution with separate configs/logs/apps.

~~~text
/opt/tomcat/apache-tomcat-11/    <- CATALINA_HOME
    bin/
    lib/
    conf/                        <- default templates/configs

/srv/tomcat/orders/              <- CATALINA_BASE
    bin/setenv.sh                 <- per-instance override (if used)
    conf/server.xml
    conf/web.xml
    conf/logging.properties
    logs/
    webapps/
    work/
    temp/
~~~

The directories above are an illustrative layout, not mandatory paths. Tomcat requires the necessary config files in `CATALINA_BASE/conf`; **do not assume every missing config will fall back to HOME/conf**. At minimum, appropriate `server.xml` and `web.xml` must be present.

### 2.2. Roles of Directories in BASE

| Directory | Role | Notes |
|---|---|---|
| `conf` | `server.xml`, `web.xml`, `context.xml`, JULI config | Manage via version control/deployment; protect against arbitrary writes |
| `webapps` | WARs and exploded webapps if this deployment mode is enabled | Do not randomly copy production WARs while serving traffic |
| `logs` | JULI and access logs; may include stdout/stderr if redirected | Retention, rotation, free disk, access permissions |
| `work` | JSP compilation and per-Context cache/work | May need to be writable; do not treat as durable data |
| `temp` | Temporary files of JVM/Tomcat | May contain sensitive data; needs cleanup/quota |
| `bin` | `setenv.sh/bat` and some instance overrides | Scripts are only used when running via Tomcat scripts |

### 2.3. JAVA_HOME/JRE_HOME

These variables are used by **startup scripts** to locate the Java runtime. With a modern JDK, you can set:

~~~bash
export JAVA_HOME=/opt/jdk-21
export CATALINA_HOME=/opt/tomcat/apache-tomcat-11
export CATALINA_BASE=/srv/tomcat/orders
~~~

Tomcat 11 requires a Java 17 or higher compatible JDK/JRE. When both `JRE_HOME` and `JAVA_HOME` are set, Tomcat scripts have rules that prefer `JRE_HOME`; therefore, do not leave old variables pointing to an incompatible Java.

If running as a Windows Service/Procrun, the JVM is usually selected by the **service wrapper configuration**, not `setenv.bat`.

### 2.4. JAVA_OPTS and CATALINA_OPTS

| Variable | When to use? | Recommendation |
|---|---|---|
| `CATALINA_OPTS` | When running the Tomcat JVM with `start/run/debug` via scripts | Heap, GC logging, Tomcat-specific JVM options |
| `JAVA_OPTS` | Options shared across Java commands in scripts, including stop/version | Only set flags truly needed for all commands |
| `CATALINA_PID` | PID file for `catalina.sh start` on Unix | Assists in detecting duplicate startup and stop fallback; not readiness |
| `CATALINA_TMPDIR` | JVM temporary directory when running Tomcat | Protect permissions and disk usage |
| `JPDA_*` | Remote debugging when using JPDA mode | Do not expose the debug port to the Internet |

According to Tomcat's `RUNNING.txt`, **do not put heap options in `JAVA_OPTS`** because a separate stop command does not need to initialize a JVM with a large heap; use `CATALINA_OPTS`. Variable names/semantics may vary by launch mechanism; always check effective process flags.

### 2.5. setenv.sh and setenv.bat

A `$CATALINA_BASE/bin/setenv.sh` file:

~~~sh
#!/bin/sh
export JAVA_HOME=/opt/jdk-21
export CATALINA_OPTS="-Xms512m -Xmx1536m -Dfile.encoding=UTF-8"
~~~

On Windows when running via batch:

~~~bat
@echo off
set "JAVA_HOME=C:\Java\jdk-21"
set "CATALINA_OPTS=-Xms512m -Xmx1536m"
~~~

Tomcat scripts prioritize `setenv` in `CATALINA_BASE/bin` then `CATALINA_HOME/bin`. `CATALINA_HOME` and `CATALINA_BASE` **must not be defined inside setenv to select that setenv file itself**, because the scripts need to know BASE/HOME before reading it.

If a service manager, custom launcher, or OCI image does not invoke Tomcat startup scripts, do not assume `setenv.sh`/`setenv.bat` will take effect. Verify `jcmd <PID> VM.command_line` and `VM.flags` in permitted environments.

## 3. Running Manually with Linux/macOS Scripts

### 3.1. Checking Version and Configuration

In a valid binary distribution:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" version
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

`version` displays version information. `configtest` helps detect certain Tomcat configuration errors **before actually running**, but it is **not** a check that the Connector can bind the port or that all WARs, databases, and dependencies are ready.

To check the Java version:

~~~bash
"$JAVA_HOME/bin/java" -version
~~~

Do not test configurations with the default Java in `PATH` if it differs from the Java the actual service uses.

### 3.2. catalina.sh run

~~~bash
"$CATALINA_HOME/bin/catalina.sh" run
~~~

`run` keeps Tomcat **in the foreground**. On Unix, current scripts use `exec` to replace the shell with the corresponding JVM in the `run` branch. Thus signals and exit codes are attached to the Java process and are easier for a supervisor to track.

Suitable for:

- Development and viewing logs directly on the console.
- systemd with `Type=simple` or `Type=exec` depending on the environment.
- Primary Docker/OCI container with a foreground Java process.
- Debugging when startup/port binding fails.

There is no need to keep a shell wrapper that does not forward signals unless there is a specific reason.

### 3.3. catalina.sh start and startup.sh

~~~bash
"$CATALINA_HOME/bin/startup.sh"
# or
"$CATALINA_HOME/bin/catalina.sh" start
~~~

`start` runs Tomcat in **background/forked mode** per the script's mechanism. The calling script may return **before Tomcat is ready to serve HTTP**. Therefore, an exit code of 0 from `startup.sh` does not prove that Contexts/WARs have started successfully.

Do not use `startup.sh` directly in Docker `CMD` and leave the container runtime monitoring a short-lived shell: when the main process finishes, the container may stop even though the JVM was forked to the background.

### 3.4. catalina.sh stop and shutdown.sh

~~~bash
"$CATALINA_HOME/bin/shutdown.sh"
# or
"$CATALINA_HOME/bin/catalina.sh" stop
~~~

The stop script normally interacts with Catalina's stop mechanism and process/PID options according to the current configuration. If the shutdown TCP port is disabled (`Server port=-1`), stopping via the shutdown socket may not succeed; modern Unix scripts have a **signal-sending fallback** if a valid `CATALINA_PID` exists.

Therefore, do not assume `shutdown.sh` always works when there is no shutdown listener or PID. In a foreground systemd/container model, **supervisor SIGTERM** and JVM shutdown hooks are more common stop methods.

### 3.5. CATALINA_PID

Example:

~~~sh
export CATALINA_PID=/run/tomcat/orders.pid
"$CATALINA_HOME/bin/catalina.sh" start
~~~

Only use when the PID file directory exists and **the service account has write permission**. The PID file assists process tracking and stop fallback when using forked `start`; it **does not replace** real process management or readiness checks.

A stale PID file may remain after a crash; do not blindly delete it without verifying whether the PID belongs to a running Tomcat instance. When a supervisor already manages the main PID directly via `run`, an extra PID file is usually unnecessary.

### 3.6. Comparing Commands

| Command | Forks automatically? | Where is it commonly used? | What to measure after running |
|---|---|---|---|
| `catalina.sh version` | Does not run server | Preflight | Tomcat/JDK version |
| `catalina.sh configtest` | Does not run server long-term | CI/preflight | Syntax/config warnings |
| `catalina.sh run` | No, foreground | systemd/container/console | Process, logs, HTTP readiness |
| `startup.sh` / `catalina.sh start` | Yes, background | Manual shell/traditional | PID, port bind, Servlet readiness |
| `shutdown.sh` / `catalina.sh stop` | Sends stop request | Forked mode/traditional | Process actually exits, no sockets left |

### 3.7. When Running Multiple Instances

~~~text
CATALINA_HOME=/opt/tomcat/apache-tomcat-11

Instance A: CATALINA_BASE=/srv/tomcat/orders
  HTTP 8081, shutdown disabled, logs/orders

Instance B: CATALINA_BASE=/srv/tomcat/catalog
  HTTP 8082, shutdown disabled, logs/catalog
~~~

Each instance needs its own ports/instance configuration and must not write to the same `work`, `temp`, `logs`, or `PID file`. Do not arbitrarily share mutable webapps between two Tomcat processes.

## 4. Verify Proper Startup Instead of Trusting Exit Codes

### 4.1. Verification Layers

After starting:

1. Is the JVM process actually alive?
2. Are Tomcat version/JDK flags as expected?
3. Has the Connector bound the right address/port?
4. Has the Context/WAR deployed successfully?
5. Is the HTTP endpoint actually responding?
6. Are key dependencies like DB/cache/broker ready?
7. Are there errors in logs or thread/resource saturation?

The following command is useful in a lab with the port already configured:

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:8080/shop/health
~~~

`/shop/health` only works **if that WAR and endpoint exist**. Do not assume `GET /` must return 200; especially in the Docker Official Tomcat Image, example webapps may not be deployed by default.

### 4.2. Distinguishing Liveness and Readiness

- **Liveness**: is the process/Servlet container still responding or has it been stuck for a long time?
- **Readiness**: can the instance safely receive new business requests yet?
- **Startup**: have initial initialization steps completed?

An open HTTP port does not prove the JDBC pool has connected successfully. In a `Type=simple` service manager, the `active` state can appear before the WAR is ready. Production needs **application-level readiness** and a procedure to detect deployment failures.

### 4.3. Monitoring Process and HTTP Port

~~~bash
ps -eo pid,user,cmd | grep '[o]rg.apache.catalina.startup.Bootstrap'
ss -ltnp
~~~

These are Linux observation commands; depending on permissions, you may not see all PIDs/socket owners. Use `jcmd <PID> VM.command_line` or `VM.flags` if JDK tools are available and attach is permitted, though JVM arguments may contain secrets so protect the output.

### 4.4. Configtest Differs from Smoke Test

`configtest` can detect certain XML/config errors without opening real sockets or connecting to dependencies like production. An adequate check should include **syntax + actual startup + HTTP smoke/readiness + logs/errors**. Do not use configtest as the sole gate for rollout.

## 5. Stopping Tomcat Safely Without Opening Unnecessary Shutdown Ports

### 5.1. Server Shutdown Port Differs from HTTP Connector Port

In `server.xml`:

~~~xml
<Server port="-1">
    <Service name="Catalina">
        <Connector port="8080" protocol="HTTP/1.1" />
        <!-- Engine / Host / Context ... -->
    </Service>
</Server>
~~~

This is an **illustrative snippet**, not a complete `server.xml` you can copy as-is. `Server port=-1` disables the **shutdown TCP listener**, while `Connector port=8080` still serves HTTP.

Do not confuse the two ports and do not expose the shutdown listener publicly to the Internet. If using the traditional shutdown TCP port, it is not an administrative API with strong authentication/TLS; trust boundaries must be strictly evaluated.

### 5.2. Stopping via Signal in Services/Containers

When Tomcat runs in the foreground via `catalina.sh run`, a process supervisor can send SIGTERM to the JVM (Unix). Catalina/JVM shutdown hooks perform appropriate teardown if the JVM has an opportunity for an orderly shutdown.

Do not rely on shutdown hooks during SIGKILL, kernel OOM kill, or hardware failure. Therefore, critical tasks need transactions, idempotency, and recovery/replay rather than relying on a shutdown hook to write final business results.

### 5.3. Graceful Shutdown Is a Multi-Step Process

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

Stopping Tomcat does not automatically resolve every Servlet async task, WebSocket message, external transaction, and app-created executor. Application cleanup must be designed in `ServletContextListener` or framework lifecycle hooks, keeping required dependencies alive until work drains.

### 5.4. What Must Be Logged When Stopping?

- Reason for stop: deploy, admin action, SIGTERM, failed health, resource pressure.
- Timestamp when readiness flipped to false.
- Number of in-flight requests/WebSocket sessions.
- Drain duration and number of requests timed out/cancelled.
- Stop/cleanup outcomes of Context, DB pool, broker, threads.
- Process exit status/restart events.

Do not use `kill -9` as a routine stop method; it is a last resort when the deadline has expired and consequences are understood.

## 6. Linux Services: systemd and Why to Choose Foreground

### 6.1. Have systemd Manage the Real JVM

In systemd, `Type=simple` expects the process run by `ExecStart` to **stay running** until the service stops. Therefore, use:

~~~text
ExecStart=/opt/tomcat/current/bin/catalina.sh run
~~~

Do not use `ExecStart=.../startup.sh` with `Type=simple` because the script forks the JVM and exits quickly. systemd may think the main service process has ended and mishandle service state/restarts/signals.

`Type=forking` can be used when a legacy daemon model and PID file are intentionally needed, but it is more complex, prone to PID mismatch, and harder to measure state; prefer foreground if architecture permits.

### 6.2. Example systemd Unit

Example file `/etc/systemd/system/tomcat-orders.service`:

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

# Additional hardening must be tested with writable dirs.
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
~~~

This is a **sample unit**. Paths, Java binary, and permissions must be adapted to the actual installation. If Tomcat writes temp files to `CATALINA_BASE/temp`, `PrivateTmp=true` changes `/tmp` for the service but does not grant permissions into BASE. With hardening like `ProtectSystem=strict` or `ReadWritePaths`, you must configure `logs/temp/work` properly, otherwise startup may fail.

### 6.3. ExecStop Is Not Strictly Required

With `Type=simple` and `catalina.sh run`, systemd can send SIGTERM to the main JVM on stop; JVM/Catalina shutdown handling performs teardown. **It is not mandatory to add `ExecStop=.../shutdown.sh`**, especially when the shutdown port is disabled and no PID file is managed.

If an organization mandates `ExecStop`, check how the script issues the shutdown signal, process lifecycle, and deadline; an ExecStop that returns before the JVM finishes can race with systemd termination. Do not copy `ExecStop` from old tutorials without testing.

### 6.4. Installing and Controlling the Unit

Commands for an environment with administrative privileges granted:

~~~bash
sudo systemctl daemon-reload
sudo systemctl enable --now tomcat-orders.service
systemctl status tomcat-orders.service
journalctl -u tomcat-orders.service -n 100 --no-pager

sudo systemctl restart tomcat-orders.service
sudo systemctl stop tomcat-orders.service
~~~

These commands **operate on a real service**; in this lesson they are examples only—do not run them on production without a change/rollback plan and authorized personnel.

### 6.5. systemctl active Does Not Mean WAR Ready

`Type=simple` considers starting the process an early success; it does not wait for all Servlets/Contexts/backends to initialize. `systemctl is-active` is useful but does not replace application readiness.

Add an HTTP check against a real endpoint and monitor startup logs as well as exit/restart loops:

~~~bash
systemctl show tomcat-orders.service \
  -p MainPID -p ExecMainStatus -p SubState
~~~

### 6.6. Restart Policy and Loop Limits

`Restart=on-failure` is useful when the JVM crashes or exits with an error, but should not turn a permanent config error into a tight restart loop causing overload. Configure `RestartSec`, start-rate limits, and alerts for repeated failures.

A service intentionally stopped via `systemctl stop` is normally not restarted by `Restart=on-failure` like a crash; verify the policy on your running systemd version.

### 6.7. TimeoutStopSec, Signals, and Cleanup

`TimeoutStopSec` is the systemd deadline for stopping the service as configured; if exceeded, the service manager may apply SIGKILL per policy. Tomcat/app shutdown must be measured and finish before this mark, leaving margin for GC, DB I/O, and rolling connections.

Choose a dependency-aware shutdown order: do not close the DB pool in a parallel shutdown hook before Tomcat Servlet requests finish.

## 7. Windows Services: Service Control Manager and Procrun

### 7.1. Batch Scripts and Windows Services Differ

On Windows, Tomcat includes:

- `startup.bat` / `catalina.bat start`: runs via batch/console.
- `shutdown.bat` / `catalina.bat stop`: requests stop via script mechanism.
- `service.bat`: assists in installing/uninstalling a Windows Service.
- `tomcat11.exe`: service executable based on Apache Commons Daemon/Procrun.
- `tomcat11w.exe`: GUI for configuring/monitoring the service.

**A Windows Service does not execute `setenv.bat` the way batch scripts run Tomcat.** Many Java variables/options are managed in Service/Procrun settings or the service's Windows Registry entries. Therefore, a new `CATALINA_OPTS` in `setenv.bat` may not affect a running Windows Service.

### 7.2. Installing and Controlling the Service

In a Command Prompt **Run as administrator**, inside the `bin` directory of the appropriate Windows distribution:

~~~bat
service.bat install
rem Default name e.g. Tomcat11

sc query Tomcat11
net start Tomcat11
net stop Tomcat11
~~~

The install command can specify a custom service name:

~~~bat
service.bat install OrdersTomcat
sc query OrdersTomcat
~~~

Actual permissions, binary names, and install paths may differ depending on the Tomcat distribution/installer. Do not install/uninstall someone else's Windows service just to practice.

### 7.3. Configuring via Procrun GUI

Use `tomcat11w.exe` (or the executable renamed to the service name) to adjust:

- JVM/JDK path and Java options.
- Initial/maximum heap (Procrun `JvmMs`/`JvmMx` are in MiB when configured in the appropriate mode).
- Service account and file access permissions.
- Startup mode (manual/automatic).
- Logging/output locations and startup behavior.

CLI examples for the service executable:

~~~bat
tomcat11w.exe //ES//Tomcat11
tomcat11.exe //PS//Tomcat11
~~~

`//ES` opens the GUI to edit service configuration; `//PS` prints the command to recreate the service in a supported format, useful for inspecting state. Do not post output publicly if it contains paths/credentials or service secrets.

### 7.4. Stop/Restart and Permissions

Windows Service Control Manager sends service control operations to the wrapper. Procrun executes stop according to the configured JVM/Java service mode. It is **not synonymous** with Unix SIGTERM or `catalina.bat stop`.

Choose a **least-privilege** service account, grant read access to binaries/conf, and write access to `logs/work/temp` and app upload locations if needed. For network resources/UNC paths, check account credentials and permissions; do not assume LocalSystem has the same access as an interactive user.

### 7.5. When Batch Works but the Service Fails

Check:

1. Which JVM/JDK does the service executable use?
2. Does the service startup account have permission to read the keystore, config, and WAR?
3. Does `CATALINA_BASE`/working directory differ from the terminal?
4. Are Java options edited in `setenv.bat` actually read by the wrapper?
5. What do Procrun stdout/stderr logs and Windows Event Viewer report?
6. Are ports 8080/8443 occupied by another process?
7. Are network shares/DBs the service depends on available at Windows boot time?

Do not blame all errors on Tomcat when the difference is the service account or runtime environment.
## 8. Docker: Packaging Tomcat and WAR into an Image

### 8.1. Images Differ from Containers

An **Image** is a versioned artifact containing filesystem layers, Tomcat/JDK, and the application. A **Container** is an instance created from an image with runtime settings: network, volumes, environment variables, CPU/memory limits, and processes.

A Tomcat image should have deterministic content for consistent deployment:

~~~text
Image:
  JDK/JRE + Tomcat + WAR + selected configuration
  startup command: catalina.sh run

Container runtime:
  port mapping, env/secrets, cgroup limits,
  writable dirs, volumes, health, signals
~~~

Do not edit WAR files directly inside a running container and treat that as a reproducible deployment. When updating the application, build a new image, record the version/digest, and create a new container.

### 8.2. Docker Official Tomcat Image

The Docker Official Image `tomcat` is maintained under the Docker Official Images system. It uses a default command like:

~~~dockerfile
CMD ["catalina.sh", "run"]
~~~

And typically sets:

~~~text
CATALINA_HOME=/usr/local/tomcat
CATALINA_BASE=/usr/local/tomcat
HTTP Connector port=8080 (per default config)
~~~

The official image documentation notes that **upstream example webapps are not enabled by default**; the `webapps.dist` directory may hold sample apps while the active `webapps` directory may be empty.

Therefore, `GET /` returning 404 on a freshly pulled image **does not mean Tomcat failed to start**. Do not copy `webapps.dist` into production just to "fix the 404" because you might accidentally deploy Manager, examples, or unnecessary default webapps.

### 8.3. Dockerfile for Deploying a WAR

An illustrative Dockerfile:

~~~dockerfile
FROM tomcat:11.0-jdk21-temurin

# The WAR must be built and tested beforehand in CI.
COPY target/shop.war /usr/local/tomcat/webapps/shop.war

EXPOSE 8080

CMD ["catalina.sh", "run"]
~~~

With `shop.war`, the default context path is usually `/shop`. If you want the app at the root context, name it `ROOT.war` in `webapps`; do not include `/shop` in the URL when using ROOT.

An example image tag like `11.0-jdk21-temurin` may point to new patch versions in the same stream. For production, **pin images by digest or immutable tag per policy** and proactively apply security patches rather than relying on a shifting `latest` tag.

### 8.4. Repeating the Base Image CMD Is Optional

Because the official image already has a command running Tomcat in the foreground, repeating `CMD` in the Dockerfile is mainly for learner visibility. Do not change it to:

~~~dockerfile
CMD ["startup.sh"]
~~~

`startup.sh` runs in the background and exits; when container PID 1 finishes, the runtime may consider the container stopped.

### 8.5. EXPOSE Port vs. Port Publishing

`EXPOSE 8080` is only metadata about the application port in the image; it **does not automatically publish the port on the host**.

Running a built image in a lab:

~~~bash
docker run --rm --name tomcat-shop \
  --publish 127.0.0.1:8080:8080 \
  registry.example.test/demo/tomcat-shop:1.0.0
~~~

The image address is a placeholder only. Port mapping `127.0.0.1:8080:8080` restricts access to the Docker host loopback in typical configurations. If access from an ingress/proxy is desired, use a proper network architecture instead of exposing 8080 on all interfaces.

### 8.6. Container Network Bind Address

Inside the container, the Connector must bind to an address **appropriate for the container network interface**. If the Connector is configured to listen only on `127.0.0.1:8080` **inside the container**, Docker port publishing or a Kubernetes Service may fail to connect to the Pod IP.

Default configurations usually listen on the appropriate interface, but check `server.xml` and `ss -ltn` when encountering `Connection refused`. Use firewall/ingress policies to restrict access rather than breaking topology by binding loopback.

## 9. PID 1 Process and Signals in Containers

### 9.1. Why Does PID 1 Matter?

The container runtime monitors the main process. On stop, it sends a stop signal to the container main process and waits for a grace period before force killing.

If PID 1 is a shell wrapper that does not forward SIGTERM, the Tomcat JVM may not receive the shutdown signal as intended.

~~~text
Recommended:
Container PID 1: java (catalina.sh run exec)
       |
       +--> Catalina / webapps

Error-prone:
Container PID 1: /bin/sh wrapper
       |
       +--> java Tomcat (child)
       |
   SIGTERM -> shell does not forward reliably
~~~

### 9.2. Shell Form vs. Exec Form

Example of a proper wrapper:

~~~sh
#!/bin/sh
set -e

# Check config/run brief prep if needed.
exec /usr/local/tomcat/bin/catalina.sh run
~~~

Using `exec` replaces the shell process with the next command. In Tomcat's Unix script, the `run` branch also uses `exec` into the Java process, allowing the JVM to receive signals directly in standard setups.

Error-prone example:

~~~sh
#!/bin/sh
/usr/local/tomcat/bin/catalina.sh start
echo "started"
exit 0
~~~

The shell exits while the JVM may run in the background; the container runtime may stop the container immediately when the main process exits.

### 9.3. Docker Stop and Grace Period

~~~bash
docker stop --time 45 tomcat-shop
~~~

This example asks Docker to wait up to 45 seconds before forcing termination per runtime policy. Tomcat/the app must have a proper graceful shutdown path.

**This is not a command to run blindly in production**; learners should only execute it in authorized labs.

### 9.4. Do Not Depend Absolutely on Shutdown Hooks

When the JVM receives SIGTERM, shutdown hooks normally get a chance to run, but they are not guaranteed on SIGKILL, OOMKilled, certain crashes, or timeouts exceeding the grace period.

For critical application tasks, use timeouts, idempotent writes, durable queues, and crash recovery. Do not treat graceful shutdown as the sole mechanism for event delivery.

### 9.5. PID Files in Containers

`CATALINA_PID` is usually **unnecessary** when the Tomcat JVM runs in the foreground and the container runtime directly monitors the main process. A PID file is mainly useful with the legacy forked script model.

If adding an init process like `tini` to reap child processes and forward signals, verify the command chain and signal/exit code policies. Do not install a supervisor inside a container merely because you are using `startup.sh`.

## 10. Container Filesystem, Logs, Environment, and Secrets

### 10.1. Immutable Image vs. Writable Data

Tomcat may need to write to:

- `logs`: JULI/access logs.
- `work`: JSP compiled classes and work files.
- `temp`: temporary files.
- `webapps`: WAR unpacking if auto-deploy/unpackWARs is enabled.
- App-defined upload/cache paths.

A container running with `readOnlyRootFilesystem: true` **is not naturally compatible** if these directories still need to write to the image filesystem. You must configure writable volumes/temp mounts and appropriate permissions, or change the deployment model to reduce write paths.

### 10.2. Example Mounts to Avoid Writing Directly to the Image

One approach for environments with persistent storage policies:

~~~text
Immutable:
  /usr/local/tomcat/bin
  /usr/local/tomcat/lib
  /usr/local/tomcat/conf      (mounted or baked-in immutable)

Writable:
  /usr/local/tomcat/logs
  /usr/local/tomcat/work
  /usr/local/tomcat/temp
  application-specific uploads
~~~

Do not mount an empty directory over all of `/usr/local/tomcat` because it will **shadow the Tomcat binaries**. Mounting over `conf` alone can also cause `server.xml` or `web.xml` to go missing; supply the complete config set, not just one arbitrary file.

### 10.3. JULI, Access Logs, and Stdout Differ

There are at least three log layers:

| Log | Source | Typical collection method in containers |
|---|---|---|
| Stdout/stderr | Java process and ConsoleHandler | `docker logs` / `kubectl logs` |
| Tomcat JULI files | `conf/logging.properties` handlers | File collector or redirected to stdout per policy |
| AccessLogValve | HTTP request metadata, latency/status | File path in BASE/logs or exporter/collector |
| Application log | Logback/Log4j/SLF4J or JUL | Per framework config; avoid duplicate logs |

`docker logs` **does not automatically read every file** in `CATALINA_BASE/logs`. A process can be running while access log files sit inside the container uncollected.

Production should standardize schema, rotation, retention, and a centralized collection path; avoid both writing heavily to disk and echoing multiple times causing duplicate log lines.

### 10.4. Environment Variables Are Not a Secret Store

JVM options can be passed via env:

~~~bash
docker run --rm \
  -e CATALINA_OPTS="-Xms512m -Xmx1024m" \
  --memory 2g \
  registry.example.test/demo/tomcat-shop:1.0.0
~~~

This is a memory parameter example containing no secrets. **Do not put database passwords, JWT signing keys, or private keys** directly into Dockerfile `ENV` or image layers. Environment variables can also be exposed via process inspection, crash diagnostics, or container metadata.

Use secret management, tightly permissioned mounts, and have the app read from files/secret providers per organizational policy.

### 10.5. JVM Heap and Cgroup Memory Limit

A `--memory 2g` container does not mean you should set `-Xmx2g`. The JVM also uses Metaspace, thread stacks, Code Cache, direct buffers, GC metadata, and page cache/tmpfs.

An example `-Xmx1024m` in a 2 GiB limit is only a starting candidate; you must measure current/peak memory, RSS, GC latency, 5xx, and headroom under steady/burst/soak load.

`-XX:MaxRAMPercentage` can be used when HotSpot understands container limits, but verify effective `MaxHeapSize` and native memory budget; do not blindly trust default percentages.

### 10.6. Non-Root User and Image Hardening

A base image may start with higher privileges than desired depending on how it was built. In production, you should:

- Choose trusted images that are scanned and patched regularly.
- Run as a service account/non-root whenever possible.
- Grant minimal write permissions for `logs/temp/work` and app storage.
- Omit unnecessary debuggers/package managers from runtime images.
- Drop Linux capabilities and enable seccomp/AppArmor/SELinux per platform.
- Never mount the Docker socket into a Tomcat application container.
- Never place private keystores in public images.

Switching to non-root requires checking ownership of the WAR, unpack directories, logs/temp, and bind port (use 8080 or a proxy in front of 80/443 to avoid privileged binding).

## 11. Docker Compose and Multiple Components

### 11.1. Compose Example

A minimal lab configuration (assuming the image already contains the WAR):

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

Compose schema/engine support for `mem_limit` should be checked against your runtime environment. Do not treat this sample YAML as a production deployment with full security, secrets, healthchecks, logging, or database.

### 11.2. Observation Commands

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 tomcat
docker compose stop
~~~

When practicing in an authorized lab, always verify HTTP readiness after `up -d`. Container status `running` only proves the main process is alive, not that the WAR/DB is ready.

### 11.3. Do Not Use depends_on as a Readiness Guarantee

Compose `depends_on` controls certain startup ordering/conditions depending on syntax support, but a DB container starting does not mean the DB accepts connections or schema/migrations are finished. Use healthchecks with appropriate conditions, bounded retry/backoff, and proper application readiness.

### 11.4. When to Keep a Persistent Volume?

A Tomcat image contains the WAR/config so containers can be replaced without keeping old filesystems. Only mount persistent storage for data that truly needs to persist: application uploads, durable event stores, or mandatory log policies.

**Do not use the `work` directory as durable storage.** Caches/JSP compilation can be regenerated when a new deployment starts.

## 12. Kubernetes: From Image to Deployment/Service

### 12.1. Layer Concepts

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

Each Tomcat Pod has its own JVM, Connector, and Context. A Kubernetes `Service` distributes access to eligible endpoints; it does not merge two JVMs into a shared heap/session store. For HTTP sessions, use sticky routing or a properly designed session store/replication.

### 12.2. Deployment with Probes and Limits

Example application `shop.war` providing three distinct endpoints:

- `/shop/health/startup`: reports completion of initial startup.
- `/shop/health/live`: reports that the runtime is alive.
- `/shop/health/ready`: reports capability to handle business traffic.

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

This is an **instructional template**: image and endpoints are assumed, and config/secrets, NetworkPolicy, securityContext, storage, and rollout strategy are not yet configured. If the actual endpoints do not exist, probes will fail, keeping Pods unready or causing restarts. Do not use `/manager/html` as a health check.

### 12.3. Internal Service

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

This Service provides in-cluster access on port 80 and forwards to Pod port 8080. It does not provision TLS certificates or a public endpoint; Ingress/Gateway/TLS configuration is the responsibility of other infrastructure layers.

### 12.4. When Can Pods Receive Traffic?

- A running container process **does not mean** readiness is true.
- Startup probe (if present) delays liveness/readiness probes until startup succeeds.
- Readiness 2xx/3xx is evaluated as success by kubelet per HTTP probe semantics; business endpoints should actively return 503 when not ready.
- When readiness is false, the Pod is normally removed from ready Service endpoints, though propagation and existing connections still need consideration.

Do not tie liveness to a slow dependency check: if a temporary database slowdown causes liveness to fail, Kubernetes may restart Tomcat Pods en masse and amplify the outage.

## 13. Kubernetes: SIGTERM, preStop, and Rolling Rollouts

### 13.1. Time-Bounded Pod Termination

When a Pod is deleted/rolled out, Kubernetes starts the termination grace countdown; it may invoke `preStop` if configured and then send a termination signal to the main process. The default grace period is typically 30 seconds if not overridden, but production must set it based on real drain time.

**preStop consumes the same grace period budget**; if preStop waits 40 seconds while grace is only 30 seconds, the JVM may not receive SIGTERM/complete cleanup before being killed.

### 13.2. Ideal Sequence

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

The timing of readiness/routing updates versus preStop/signal is not a strictly synchronous sequence across all clusters. Right while a Pod is Terminating, some requests may still arrive due to endpoint propagation or connection reuse.

### 13.3. Do Not Use preStop Sleep as the Sole Solution

A preStop `sleep` can delay sending SIGTERM to wait for ingress updates, but it is only part of the policy. Measure actual traffic drain and startup/readiness behavior rather than guessing a long sleep.

If using preStop to call an HTTP control API, that API must be authenticated, bound internally only, and not an attack vector. Do not create a public `/shutdown` endpoint for Kubernetes to call conveniently.

### 13.4. Application Cleanup Matters More Than the Stop Command

A Servlet may be writing to DB, a background executor may have tasks, and WebSockets/SSE may hold long-lived connections. Stopping Tomcat does not guarantee application-level message ACKs or durable checkpoints.

Shutdown design includes:

1. Switching readiness to false/quiescing.
2. Stopping acceptance of new work or failing fast.
3. Draining requests/tasks with a deadline.
4. Closing long-lived connections per policy.
5. Stopping Servlet Context/Connector and app-owned resources.
6. Exiting the process before the grace period expires.

### 13.5. Rolling Updates and Health

Ensure `replicas`, `maxSurge`, `maxUnavailable`, readiness probes, and PodDisruptionBudget (if needed) fit system capacity. A fast rolling update with slow app startup can concentrate traffic onto too few Ready Pods, increasing latency/503s.

Do not treat `kubectl rollout status` as proof that all business transactions are healthy without canary metrics and post-deploy smoke checks.
### 13.6. Read-Only Observation Commands

~~~bash
kubectl get deployment shop-tomcat
kubectl get pods -l app=shop-tomcat
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c tomcat --tail=100
kubectl get endpointslice -l kubernetes.io/service-name=shop-tomcat
~~~

`<pod-name>` must be replaced with an actual Pod. These commands require permissions in the namespace/context; if resources are not in the default namespace, add `-n <namespace>`.

### 13.7. Commands That Modify Deployment

In an authorized lab, for example:

~~~bash
kubectl rollout restart deployment/shop-tomcat
kubectl rollout status deployment/shop-tomcat
kubectl rollout undo deployment/shop-tomcat
~~~

**Do not run rollout/restart/undo commands in production outside the change process.** Rollback only makes sense if prior ReplicaSets/revisions are retained and the app/schema are compatible; database migrations sometimes cannot be rolled back by swapping images.

## 14. Reverse Proxy, TLS, and Request Info After Switching Models

### 14.1. Do Not Confuse Public Port and Tomcat Connector Port

A common architecture:

~~~text
Client HTTPS :443
       |
       v
Reverse proxy / Ingress Gateway (TLS termination)
       |
       v
HTTP :8080 -> Tomcat Connector -> Servlet / WAR
~~~

Tomcat may bind only port 8080 inside the host/container while clients use HTTPS on 443. Docker `-p` or a Kubernetes Service port is network mapping; it **does not enable TLS** inside Tomcat.

If you want Tomcat to terminate TLS itself, configure an HTTPS Connector with the appropriate certificate/private key/SSLHostConfig and manage certificate lifecycles. Changing a Service port to 443 alone does not provide HTTPS.

### 14.2. RemoteIpValve and Forwarded Headers

When a proxy sits in front of Tomcat, `request.getRemoteAddr()` and access log `%a` may see the proxy's address rather than the client's. `RemoteIpValve` can process `X-Forwarded-For` and `X-Forwarded-Proto` when proxies are properly trusted.

Example **illustrating structure only**:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       internalProxies="10.10.0.10/32"
       requestAttributesEnabled="true" />
~~~

Replace the CIDR with your actual proxy; do not allow arbitrary client addresses to be treated as trusted proxies. The edge ingress must strip/overwrite untrusted forwarded headers, and the backend Connector must be protected from direct access outside policy.

### 14.3. AccessLogValve Needs Proper Attribute Selection

If using `RemoteIpValve`, `AccessLogValve.requestAttributesEnabled` is not enabled by default on many Tomcat versions; enable it when you want access logs to use the values set by RemoteIpValve:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       requestAttributesEnabled="true"
       pattern="%a %{peer}a %m %U %s %{ms}T" />
~~~

`%a` is the remote client address in log context and `%{peer}a` can show the TCP peer. Do not use raw `X-Forwarded-For` to make authentication or tenant routing decisions.

### 14.4. Hostname, Scheme, and Redirects

A broken redirect from `https://api.example.test` to `http://tomcat:8080` usually indicates proxy metadata or Tomcat Connector config is mismatched. Check the `Host` header, HTTPS scheme, `proxyName`/`proxyPort` if used, RemoteIpValve, and how the app constructs absolute URLs.

Do not set `scheme=https`/`secure=true` unconditionally if a Connector still serves untrusted direct HTTP requests: that can cause the app to misinfer security properties.

### 14.5. Sessions and Sticky Routing

When moving from a single Tomcat service on a VM to multiple Pods/containers, in-memory sessions are not automatically shared. If a client's subsequent request is routed to a different Pod, the session is not there.

Options:

- Sticky sessions at the ingress/load balancer.
- Tomcat session replication (when truly needed and overhead is understood).
- External session store or stateless token-based app architecture.
- Keeping a single instance if load and availability constraints allow.

Do not treat a rolling deployment pass as proof that sessions won't be lost; test with login/cart/session workloads.

## 15. Security Across Operational Models

### 15.1. Least-Privilege Accounts

| Model | What to check |
|---|---|
| Script | Who runs the shell? Is Tomcat accidentally run as root/Administrator? |
| systemd | `User=`, `Group=`, capabilities, writable paths, service sandbox |
| Windows Service | Service account, file permissions, network share rights, registry |
| Docker | Container user, dropped capabilities, seccomp, rootfs permissions |
| Kubernetes | `runAsNonRoot`, `allowPrivilegeEscalation`, volumes, RBAC, NetworkPolicy |

Running Tomcat directly as root/Administrator to bind ports 80/443 is not a safe default; typically use a reverse proxy or governed capability mechanisms if needed.

### 15.2. Clear File Permissions

The Tomcat runtime account needs to:

- Read binaries and `conf`.
- Read WARs/JARs and authorized keystores.
- Write to `logs`, `work`, `temp`, and genuinely needed application storage.
- Have no permission to modify Tomcat binaries/JARs after service start if possible.
- Not read secrets belonging to other services.

When using immutable config/secret mounts, read permissions and file modes must match the process UID/GID. Do not fix issues with `chmod -R 777` across the entire Tomcat directory.

### 15.3. Avoid Deploying Manager and Unnecessary Example Apps

Administrative or example apps should not be published publicly. In the Docker Official Image, example webapps being disabled by default is an attack-surface reduction layer.

If an organization needs Manager, configure authentication/roles, network allowlists, TLS, and proper auditing; do not broadly enable `manager-gui`/`manager-script` just for easier WAR deployment.

### 15.4. Secrets and TLS Keys

Do not put passwords, JWT secrets, database URIs with credentials, or private keys into Dockerfile `ENV`/`ARG`, image layers, startup logs, or version control.

Use a secret manager or secret file mounts with proper permissions; on Windows, use service accounts and secure storage; on systemd, review credentials mechanisms and environment exposure. Do not expose JVM process arguments containing secrets on public dashboards.

### 15.5. Debug/JMX Ports

Debug ports such as JDWP or remote JMX allow deep JVM intervention. Never bind `JPDA_ADDRESS=0.0.0.0:8000` or enable unsecured remote JMX in production.

If debugging a production incident is required, use temporary authenticated access/SSH tunnels, firewalls, recording, and change authorization; prefer less intrusive JFR/metrics/logging first.

### 15.6. Preventing Configuration and Image Drift

A one-line difference in `server.xml` or a JAR in `lib` can affect classloaders, TLS, Connectors, and Servlet behavior. To reduce drift:

- Pin Tomcat/JDK image/distro versions and WAR builds.
- Record SHA256 artifact/image digests.
- Store configurations under source control/release artifacts.
- Do not hand-edit running containers and leave them undocumented.
- Maintain SBOMs, vulnerability scanning, and patching schedules.
- Ensure rollbacks can restore configs, not just WARs.

## 16. Configuration, Deployment, and Upgrades by Model

### 16.1. Traditional Scripts/Services

A safe upgrade procedure:

1. Review Tomcat/JDK release notes, compatibility, and CVEs.
2. Build/test the WAR and run integration tests in an equivalent environment.
3. Back up **configs, secret references, and app data** in a controlled manner.
4. Stop the instance via the service manager/stop procedure.
5. Replace the binary distribution in `CATALINA_HOME` or switch a versioned symlink.
6. Keep `CATALINA_BASE` on reviewed/migrated configuration versions.
7. Run `configtest`, start the instance, and run health/readiness + smoke tests.
8. Observe logs, error rates, p95/p99, and sessions.
9. Roll back compatible binaries/configs/WARs if errors occur.

Do not overwrite a live `CATALINA_HOME` without controlling processes and rollback. If multiple Tomcat instances share HOME, upgrading HOME affects all of them on restart.

### 16.2. Container Immutable Images

For containers:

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

Do not use `docker exec` to patch a WAR and declare a release successful: that change does not exist in the image revision and will be lost on container recreation.

### 16.3. Bake-In vs. Mounted Configuration?

| Strategy | Pros | Risks |
|---|---|---|
| Bake `server.xml`/WAR into image | Identical reproducible artifact, immutable | Requires new build/release when config changes |
| Mount ConfigMap/config file | Separates environment config | Config–image mismatch, directory shadowing |
| Environment variables | Easy to set non-secret runtime options | Does not automatically map to Tomcat XML settings; leaks secrets easily |
| External secret mount/provider | Manages secret lifecycle | Permissions, rotation, and integration complexity |

Tomcat does not automatically read an env var like `TOMCAT_PORT=8081` and change the Connector port unless a template/process performs that substitution. Do not assume every environment variable set on a Pod is handled by the application.

### 16.4. Restart Required vs. Reloadable Configuration?

Many `server.xml`, Connector, SSL, and JVM flag settings are read at startup or only support changes via specific runtime mechanisms. Editing a ConfigMap/file on disk **does not guarantee the JVM applies it immediately**.

In production, the safe approach is usually a controlled deploy/restart followed by verifying effective config, rather than expecting Tomcat to pick up every file update automatically. Context/WAR reloads differ from Server restarts and carry risks of classloader leaks, session loss, and request interruption.

### 16.5. Decouple Database Migrations from Image Rollback

If a new release alters the schema incompatibly, rolling back the Tomcat image to an older version does not automatically roll back the DB. Design expand-contract migrations or dual-compatibility mechanisms during rollout.

## 17. Observability Across All Models

### 17.1. Metrics to Collect

| Layer | Metrics |
|---|---|
| HTTP | RPS, p50/p95/p99 latency, 4xx/5xx, request/response size |
| Tomcat Connector | Connection count, busy threads, accept errors, timeouts |
| Servlet/app | Route-specific latency, active sessions, async tasks, exceptions |
| JVM | Heap, GC pauses, thread count, classloading, CPU |
| OS/cgroup | RSS, memory pressure/OOM, CPU throttling, open files |
| Service manager | Restarts, start failures, exit code, stop duration |
| Proxy/LB | Backend health, 502/504, upstream time, TLS |
| Container orchestration | Ready replicas, rollout state, probe failures, Pod events |

Metrics can be gathered from AccessLogValve, JMX, OpenTelemetry/Micrometer, systemd Journal, Windows Event Viewer, Docker logs, Kubernetes events, and cloud monitoring.

### 17.2. Enable Access Logs with Correct Semantics

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       pattern="%t &quot;%m %U %H&quot; %s %{ms}T" />
~~~

`%s` is HTTP status, `%U` is path, `%{ms}T` is processing duration in milliseconds; `%D` if used is microseconds. Do not mix units in dashboards.

Do not log `Authorization`/`Cookie` or `%q` query strings if there is a risk of tokens/PII. A log collector covering both systemd and containers should standardize schema and retention.

### 17.3. systemd journald and Tomcat File Logs

`journalctl -u tomcat-orders.service` normally captures stdout/stderr of the foreground JVM, while JULI/AccessLogValve files in `CATALINA_BASE/logs` still require a separate collection mechanism to appear in a log platform.

Similarly, `docker logs`/`kubectl logs` do not automatically display every file in `logs`. During an incident, check **both console and file outputs** rather than concluding there are no errors just because container logs are empty.

### 17.4. Restart Counts and Different States

- systemd `active`: process is considered running by the supervisor.
- Windows Service `RUNNING`: service wrapper reports running state.
- Docker `running`: main process still exists.
- Kubernetes Pod `Running`: lifecycle phase, not all readiness probes passing.
- Kubernetes Pod `Ready`: readiness condition per configured checks.
- Application business healthy: must be verified via real application signals.

Do not conflate these labels and do not trigger alerts from a single source alone.

### 17.5. Attach Instance Identity

A multi-replica system needs labels for:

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

Do not use raw URL paths containing user IDs or request IDs as high-cardinality metric labels. Request IDs are useful for searching logs/traces of individual requests, but unsuitable for grouping time-series metrics per value.

## 18. Practical Comparison by Use Case

### 18.1. Scenario A: Lab for Learning Servlet/JSP

Choose foreground script:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Advantages: see startup exceptions directly, easy Ctrl+C, no service manager setup required. Use test WARs and dedicated ports; do not log into Manager with production accounts.

### 18.2. Scenario B: Single Tomcat on a Linux VM

Choose systemd `Type=simple`, `catalina.sh run`, a least-privilege service user, a separate `CATALINA_BASE`, journal + file collector, health checks, and config backups.

If the organization already has systemd tooling, containers are not strictly needed just for auto-restart. What matters is testing signals/permissions/shutdown.

### 18.3. Scenario C: Enterprise Windows Server

Choose Windows Service/Procrun with a service account, startup mode, Java options/heap via the wrapper, Event Viewer/Procrun logs, and SCM stop/restart procedures. Do not copy console `setenv.bat` settings assuming the service uses them.

### 18.4. Scenario D: Multiple Microservices on Kubernetes

Choose OCI images with immutable WARs, foreground JVM, resource requests/limits, independent probes, SIGTERM drain, NetworkPolicy, rolling strategy, centralized logs/metrics, and an appropriate session design.

Kubernetes does not guarantee HA on its own if there is only one replica, a bad liveness probe, or the app lacks graceful shutdown.

### 18.5. Compact Decision Matrix

| Need | Script | OS Service | Container/K8s |
|---|---|---|---|
| Learning/Debugging on laptop | Best fit | Usually too heavy | Useful for reproducible environments |
| Auto-start after reboot | Needs external mechanism | Yes | Yes with Docker restart policy/K8s |
| Auto-restart after crash | Not by default | Yes, via policy | Yes, via policy |
| Multi-replica/rolling | Manual scripting | External orchestration | Supported by orchestrator |
| UID/permission management | OS account | Service account | Container UID, cgroups, policies |
| Configuration management | Files/environment | BASE/registry/environment | Image + ConfigMap/Secrets |
| Observability | Manual/tooling | Journal/Event Viewer | Container/Pod/cluster telemetry |
| Platform complexity | Low | Medium | Higher, requires cluster operations |

Do not turn this table into an absolute ranking: a well-operated systemd deployment can be more suitable than an uncontrolled Kubernetes setup, and vice versa.

## 19. Release and Rollback Procedures Under the Same Principles

### 19.1. Standardize Release Inputs

Every release should attach:

- WAR artifact hash/build.
- Tomcat and JDK versions.
- Config revision and JVM flags.
- TLS/proxy config and trusted forwarded headers.
- Deployment timestamp, operator/change ID.
- Smoke/readiness test results.
- Rollback plan and DB compatibility.

### 19.2. Release Steps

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

### 19.3. Rollback Signals

- Readiness fails or rollout deadline expires.
- HTTP 5xx/502/504 rises above guardrails.
- p95/p99 latency or throughput regression.
- CrashLoopBackOff, repeated systemd restarts, or Windows service start failures.
- Increasing GC/native memory or cgroup OOM pressure.
- Broken session/login behavior or database compatibility errors.
- Security/TLS/proxy routing regression.

Do not roll back solely by swapping binaries when schema/data changed incompatibly; include a data plan.

### 19.4. Avoid Two Entities Restarting Simultaneously

An instance managed by systemd must not simultaneously have a cron job running `startup.sh` and spawning another JVM. In containers, do not run a separate daemon to "keep Tomcat alive" if Kubernetes/Docker already monitors PID 1. Use one primary process supervisor reinforced by clear health/alerts and rollout controllers.
## 20. Troubleshooting by Symptom

| Symptom | Common cause | How to verify |
|---|---|---|
| `startup.sh` returns 0 but no HTTP | JVM forked then died, WAR init failed | Process, logs, HTTP readiness |
| `catalina.sh run` works but systemd fails | Different user/env/working directory | `journalctl`, unit, file permissions |
| systemd service inactive right after start | Using `startup.sh` with `Type=simple` | Switch to foreground `catalina.sh run` |
| systemd restart loop | Persistent config error or JVM crash | Logs, exit code, restart policy |
| Stopped but Java still alive | Wrapper swallowed signal or child still running | MainPID, cgroup, shutdown hook |
| Stop hangs until SIGKILL | Background threads, DB calls, streaming | Thread dumps, drain/timeout |
| JVM runs wrong JDK | Different JAVA_HOME/JRE_HOME or wrapper config | Effective Java version/VM flags |
| Changed `CATALINA_OPTS` but didn't apply | Windows Service/custom launcher | Procrun/entrypoint and VM.command_line |
| Windows batch works, service fails | Account/JDK path/file permissions | Procrun logs and Event Viewer |
| `setenv.bat` doesn't affect service | Service uses Procrun, not batch | Edit Java options via service config |
| `shutdown.sh` doesn't stop | Shutdown port -1, missing signal/PID path | Stop strategy and process owner |
| Stale PID file blocks start | Forked JVM crashed or stale file | Verify PID before cleanup |
| `Address already in use` | Two instances on the same port | Socket owner/Connector configs |
| One instance writes to another's logs | Duplicate CATALINA_BASE | BASE/work/logs/PID paths |
| Docker `/` returns 404 | Official image has no ROOT webapp | WAR, context path, `webapps` |
| Container stops immediately | Using `startup.sh` as PID 1 | Switch to `catalina.sh run` |
| Docker logs empty despite HTTP traffic | Access log/JULI writing to files | BASE/logs and collector |
| Published port cannot connect | Connector bound to loopback in container | Bind Pod/container interface |
| Non-root run fails | Temp/work/logs/unpack permissions | UID/GID, volume ownership |
| Pod `Running` but not Ready | Probe path/app dependencies | `describe`, logs, probe events |
| Pod restarts during slow startup | Liveness probe fires too early | Startup probe/initial thresholds |
| `OOMKilled` | Heap+native exceeds cgroup limit | memory events, GC, cgroup usage |
| Probe 404 | Wrong context path/ROOT.war | Actual route and probe definition |
| K8s Service has no ready endpoints | Wrong selector or pods not ready | Service, labels, EndpointSlice |
| TLS redirect loop | Incorrect forwarded protocol/host | Ingress, RemoteIpValve, redirects |
| Logs show only proxy IP | Missing proxy trust/log attrs | RemoteIpValve + AccessLogValve |
| Sessions lost on rollout | In-memory sessions not shared | Sticky session/external store |
| ConfigMap changed but app unchanged | Server/Connector config needs restart | Effective runtime config, rollout |
| Rollout healthy but 5xx increases | Readiness doesn't reflect business health | HTTP route metrics, canary traces |
| Container image updated but Pod still old | Mutable image tag/cache/digest | ImageID, digest, revision |
| Log/volume full | JULI/access log/work/temp growth | Storage, retention, collector |
| Manager or JDWP accidentally public | Overly broad routing/port bind | Network policy/firewall/roles |

### 20.1. Startup Failure Diagnostic Flowchart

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

Do not assume every `404` is a startup failure: a Tomcat without a ROOT Context can legitimately return 404 while the Connector is functioning normally.

### 20.2. When Stopping Uncleanly

An unclean stop can reset HTTP requests, leave transactions in an uncertain state, force WebSocket clients to reconnect, lose background job in-memory state, and require service recovery after restart. Use **idempotency, deadlines, durable state, and retry/replay policies** alongside shutdown lifecycle hooks.

## 21. Lab Exercise A — Scripts on Unix

### 21.1. Objective

On a lab machine with Tomcat 11/compatible JDK, run Tomcat once in the foreground and once in the background, observe the differences, and stop properly. Use a test WAR with endpoint `GET /shop/health`.

### 21.2. Steps

~~~bash
export JAVA_HOME=/opt/jdk-21
export CATALINA_HOME=/opt/tomcat/apache-tomcat-11
export CATALINA_BASE=/srv/tomcat/lab

"$CATALINA_HOME/bin/catalina.sh" version
"$CATALINA_HOME/bin/catalina.sh" configtest
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Assume the directories are already created, `CATALINA_BASE/conf` is complete, and the user has write permissions. In another terminal:

~~~bash
curl -i http://127.0.0.1:8080/shop/health
~~~

Then stop foreground mode with Ctrl+C, and inspect Catalina/JULI logs and sockets.

Try `catalina.sh start` in a separate session, verify the script returns control **before readiness**, and use a stop strategy matching the lab's `Server port` and `CATALINA_PID`.

**Pass criteria:** understand why `run` fits supervisors/containers, `start` uses a forked model, and know how to verify the process + HTTP endpoint rather than just the exit code.

## 22. Lab Exercise B — OS Services

### 22.1. Linux systemd

1. Create a least-privilege service account.
2. Prepare separate `CATALINA_HOME` and `CATALINA_BASE`.
3. Use the sample `Type=simple`/`catalina.sh run` unit.
4. Grant write permissions only to logs/work/temp and needed app storage.
5. Run `systemctl daemon-reload` and start in an authorized lab.
6. Read `systemctl status` and `journalctl`.
7. Check HTTP readiness, not just `active`.
8. Send `systemctl stop`, recording duration and cleanup results.
9. Verify the port is no longer listening and no orphan processes remain.
10. Test an intentional config error in the lab, fix it, and confirm the restart policy does not cause an infinite crash loop.

### 22.2. Windows Service

1. Install a valid Tomcat/JDK in a lab machine.
2. Use an administrative Command Prompt to run `service.bat install`.
3. Open `tomcat11w.exe //ES//Tomcat11`.
4. Check Java path, heap flags, and service account.
5. Start/stop via Windows Service Manager or `net start/stop`.
6. Check Procrun logs and Event Viewer when service startup fails.
7. Try editing `setenv.bat` and verify the service does not automatically pick up that option.
8. Update config via Procrun GUI/CLI properly, restart, and read effective flags.
9. Verify keystore/WAR permissions under the service account.
10. Remove the demo service when no longer needed after ensuring no other service is affected.

**Pass criteria:** distinguish scripts from Windows SCM/Procrun, and understand how Java options and permissions are applied.

## 23. Lab Exercise C — Docker and Kubernetes

### 23.1. Docker

1. Build the test WAR, then build the Tomcat + WAR image per the Dockerfile.
2. Verify base image tag and dependency versions.
3. Set `CMD ["catalina.sh","run"]` or use the matching default CMD.
4. Run the container with loopback port mapping.
5. Use `docker ps`/`docker logs` and HTTP smoke checks.
6. Use `docker inspect` to examine image, runtime settings, and exit state.
7. Stop with `docker stop --time 45 ...` in the lab.
8. Compare with a broken container running `startup.sh` to understand PID 1.
9. Create a new container from the same image and verify the result.
10. Check logs/work/temp and write permissions when running non-root.

### 23.2. Kubernetes

1. Push the tested versioned/digest image to the lab registry.
2. Declare a 2-replica Deployment and a Service with matching labels.
3. Configure startup/readiness/liveness probes for real endpoints.
4. Set justified CPU/memory requests/limits.
5. Monitor Pods, EndpointSlice, and HTTP requests through the Service.
6. Create a bounded slow request to test graceful drain.
7. Perform a rollout restart in an authorized environment.
8. Inspect Pod events, SIGTERM logs, request failures, and readiness transitions.
9. Intentionally create a readiness-failing release in staging, observe rollout failure, and roll back.
10. Check session continuity if the application uses HttpSession.

**Pass criteria:** clearly understand `Running` vs. `Ready`, that preStop shares the same grace budget, and why sessions/local filesystems are not automatically shared across replicas.

### 23.3. Results Table to Record

| Attribute | Script | systemd/Windows | Container/K8s |
|---|---|---|---|
| Main PID/process | ... | ... | ... |
| Effective JVM version/options | ... | ... | ... |
| HTTP bind address/port | ... | ... | ... |
| App/context path | ... | ... | ... |
| Readiness URL/status | ... | ... | ... |
| stdout/file log locations | ... | ... | ... |
| Stop signal/control | ... | ... | ... |
| Stop duration | ... | ... | ... |
| Process exit/restart behavior | ... | ... | ... |
| Resources and account | ... | ... | ... |

Do not fabricate numbers. Run the tests in a lab, fill in real observations, and record timings and Tomcat/JDK versions to compare across models.

## 24. Operational Runbook

### 24.1. Before Starting

1. Confirm WAR/image artifact hash, Tomcat/JDK/config revision.
2. Identify process owner/supervisor and service account/UID.
3. Check `CATALINA_HOME`/`CATALINA_BASE`, volume permissions, and free disk.
4. Verify HTTP Connector address/port and reverse proxy/TLS.
5. Verify secret mounts, Java flags, and memory/cgroup budget.
6. Confirm readiness endpoint, dependencies, and shutdown deadline.
7. Have a rollback procedure ready before changing live configuration.

### 24.2. After Starting

1. Verify the real JVM process is alive and main PID is correct.
2. Read startup logs and ensure no Context/Connector failures occurred.
3. Check port bind and HTTP smoke request on the right context.
4. Verify business readiness and dependency status.
5. Inspect JVM heap/GC, threads, access logs, and HTTP errors.
6. Verify forwarded client IP, scheme, and redirect behavior behind the proxy.
7. Tag deployment/version into telemetry.

### 24.3. During Stop or Rollout

1. Receive stop command from the proper supervisor.
2. Flip readiness to false and stop request/job intake.
3. Wait for in-flight requests/background tasks within deadline.
4. Close long-lived connections and app resources per policy.
5. Let Catalina/JVM shutdown handlers finish within grace period.
6. Verify main PID exit, socket release, and cleanup errors.
7. Monitor 502/503/504, session behavior, and the new release.
8. Roll back if metrics/safety guardrails fail.

## 25. Production Checklist

### Process and Configuration

1. Choose the right script/service/container model with **one primary supervisor**.
2. Do not use `startup.sh` as a container foreground command.
3. `Type=simple` uses `catalina.sh run` or an appropriate foreground launcher.
4. Separate or record `CATALINA_HOME`/`CATALINA_BASE`.
5. Maintain clear, reproducible JDK/Tomcat/WAR/config versions.
6. Configure Windows Service Java options through Procrun.
7. Do not treat PID files or service `active` status as readiness.
8. Do not open the Server shutdown TCP port unnecessarily.
9. Stop signals must reach the actual main JVM.
10. Do not allow two crons/supervisors to start the same instance simultaneously.
11. Configure restart policy/backoff and crash loop alerts.
12. Set appropriate termination grace and drain deadlines.

### Resources and Security

13. Run under a least-privilege service account or UID.
14. Only grant write access to necessary dirs; never `chmod 777` all of BASE.
15. Do not expose Manager/examples/debug/JMX ports publicly without protection.
16. Keep secrets outside images/code/logs with proper access controls.
17. Budget heap/native/cgroup memory and set appropriate CPU limits.
18. Enforce log retention/rotation policies for stdout, JULI, and access logs.
19. Restrict ingress/firewalls and validate trusted proxy headers.
20. Maintain image scanning/patching and artifact provenance.
21. Test read-only filesystems with work/temp/log volumes.
22. Plan session persistence/sticky routing when running multiple replicas.

### Deployment Quality and Observability

23. Configure application-specific startup/readiness/liveness checks.
24. Probe URLs match the Context path; do not assume root returns 200.
25. Monitor HTTP p95/p99, 5xx, JVM/GC/threads, and restart metrics.
26. Check access log files if console logs are insufficient.
27. Test SIGTERM, stop timeouts, slow requests, and background tasks.
28. Test rolling deployments across multiple Pods/instances.
29. Plan rollbacks considering both WAR/config and DB compatibility.
30. Maintain incident runbooks for config/port/TLS/memory and clear alert owners.
31. Verify application behavior after JVM/Tomcat upgrades.
32. Maintain the ability to recreate deployments from saved artifacts without relying on manual container edits.

## 26. Summary

**Running Tomcat via scripts, OS services, and containers** represents three ways of attaching the same Apache Tomcat servlet container to **different process management mechanisms**. With shells, `catalina.sh start` runs in the background while `catalina.sh run` keeps the JVM in the foreground. With systemd, foreground matches `Type=simple`; with Windows Service, the JVM is managed by Procrun, and the batch launcher's `setenv.bat` is not where runtime flags for the service are defined.

In Docker/Kubernetes, images must contain versioned WARs/configs, container processes must receive SIGTERM properly, and probes must check the **right application endpoints**, without confusing container `Running` with business readiness. The Docker Official Tomcat Image may omit a default ROOT webapp; HTTP 404 at `/` is therefore not proof of startup failure. Pods also need cgroup headroom, safe writable paths, designed session/volume handling, and time-bounded rolling termination.

Regardless of deployment style, reliable production operation requires **least privilege, a single JVM owner, proper start/stop lifecycles, trustworthy health/readiness, end-to-end observability from HTTP to JVM, secure secrets, versioned configs, and executable rollbacks**. This forms the foundation for consistent Tomcat operations from development environments and enterprise VMs to container clusters.

## References

- [Apache Tomcat 11 — RUNNING.txt](https://tomcat.apache.org/tomcat-11.0-doc/RUNNING.txt): `catalina.sh`/`catalina.bat`, `startup`/`shutdown`, `CATALINA_HOME`, `CATALINA_BASE`, `CATALINA_OPTS`, PID file.
- [Apache Tomcat 11 — Introduction](https://tomcat.apache.org/tomcat-11.0-doc/introduction.html): directory layout, BASE/HOME, and config requirements.
- [Apache Tomcat 11 — Windows Service How-To](https://tomcat.apache.org/tomcat-11.0-doc/windows-service-howto.html): Service Control Manager, Procrun, `service.bat`, `tomcat11w.exe`.
- [Apache Tomcat 11 — Setup](https://tomcat.apache.org/tomcat-11.0-doc/setup.html): Unix service and Apache Commons Daemon/`jsvc`.
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): Connector ports, addresses, timeouts.
- [Apache Tomcat 11 — Server Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/server.html): shutdown TCP listener.
- [Apache Tomcat 11 — Valve Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): AccessLogValve and RemoteIpValve.
- [Apache Tomcat 11 — Security How-To](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html): administration, webapps, permissions, and hardening measures.
- [Docker Official Image — Tomcat](https://hub.docker.com/_/tomcat): foreground command, directory layout, and `webapps.dist`.
- [Docker Library Tomcat README](https://github.com/docker-library/docs/blob/master/tomcat/README.md): default image behavior and WAR deployment.
- [Docker — Dockerfile Reference](https://docs.docker.com/reference/dockerfile/): CMD, ENTRYPOINT, COPY, EXPOSE.
- [Docker — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): signal and stop timeout.
- [systemd.service Manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): Type, Restart, main process, stop.
- [systemd.exec Manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): service user, capabilities, sandbox.
- [Kubernetes — Manage Resources](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): resource requests/limits and cgroups.
- [Kubernetes — Liveness/Readiness/Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): probes.
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/): SIGTERM, preStop, and grace period.
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/): preStop semantics.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout/revision/rollback.
