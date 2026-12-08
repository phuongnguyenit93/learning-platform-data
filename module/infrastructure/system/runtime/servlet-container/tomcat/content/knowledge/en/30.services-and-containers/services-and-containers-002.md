# Configuring systemd Units and Environment Variables

A Tomcat instance may run normally when an engineer types commands in a terminal, yet fail to start after a reboot, run the wrong Java version, write logs into an unprivileged directory, fail to stop via systemctl, or restart endlessly when the WAR application fails initialization. Those incidents usually stem from **the contract between systemd, the JVM process, Catalina scripts, and environment configuration**, rather than necessarily from the Servlet itself.

On Linux with systemd, the goal is to have systemd manage **a single main Tomcat process**, running under a least-privilege account, with transparent paths and environment variables, bounded start/stop/restart behavior, observable logs, and a post-deployment verification procedure. This lesson designs a realistic system service for Apache Tomcat 10.1; the paths are examples and must be adjusted to match your Linux distribution, JDK, topology, log storage strategy, and configuration management system.

This lesson belongs to the **Services and Containers** chapter of module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, along the learning path for Tomcat architecture and operations as a Java servlet container—from Connectors, Servlet lifecycle, classloaders, WARs, HttpSession, and JNDI to TLS, logging, monitoring, performance, and production troubleshooting. The focus here is **configuring systemd units and environment variables**; container sections serve only to contrast systemd process management with Docker/Kubernetes process management, not to replace the main topic.

## 1. Learning Outcomes

After this lesson, the reader will be able to:

- Explain the relationship between a systemd service, the JVM process, Tomcat Catalina, and HTTP readiness.
- Choose the right startup method: `catalina.sh run` under `Type=simple`/`exec`, rather than combining `Type=forking` with `startup.sh` carelessly.
- Distinguish `CATALINA_HOME`, `CATALINA_BASE`, `JAVA_HOME`, `JRE_HOME`, `JAVA_OPTS`, `CATALINA_OPTS`, `CATALINA_TMPDIR`, `CATALINA_PID`, and application environment configurations.
- Write a `tomcat-inventory.service` file and `EnvironmentFile` with appropriate paths, read/write permissions, resource limits, restart policy, and logging.
- Use `systemctl daemon-reload`, `enable`, `start`, `status`, `show`, `cat`, `restart`, `stop`; use `journalctl` and JVM/OS tools for verification.
- Recognize startup failures, wrong Java runtimes, missing configurations, incorrect permissions, port conflicts, failed WAR Contexts, and restart loops.
- Protect service accounts, credentials, and data; execute production changes with canary/rollback without letting two service managers manage the same JVM.

## 2. Architecture from systemd to Servlet

~~~mermaid
flowchart TB
    PID1[systemd PID 1] --> U[tomcat-inventory.service]
    U --> E[Environment and EnvironmentFile]
    U --> SH[catalina.sh run]
    SH --> J[JVM main process]
    J --> BO[org.apache.catalina.startup.Bootstrap]
    BO --> T[Tomcat Server / Service / Engine]
    T --> C[HTTP Connector]
    T --> W[Host / Context / Servlet / WAR]
    J --> LOG[journald and JULI logs]
    U --> CG[systemd cgroup, restart, resource limits]
~~~

In this lesson's recommended configuration, `catalina.sh run` uses **exec** to replace the shell with the JVM, allowing systemd to monitor the main PID instead of merely tracking a shell launcher. This is an important difference from `startup.sh` or `catalina.sh start`, which typically spawn a background process.

### 2.1. Four States Not to Conflate

| Check | Proven | Not proven |
|---|---|---|
| `systemctl is-enabled` | Unit is enabled per startup policy | JVM is running, app is healthy |
| `systemctl is-active` | Unit is active according to systemd | WAR initialized successfully |
| HTTP port accepts connections | Connector bound and listening | Every Context/Servlet serves properly |
| `GET /inventory/health/ready` succeeds | Readiness endpoint passes per contract | Cluster failover, proxy TLS, or all transactions work |

For example, a failing `ServletContextListener` initialization can break the `/inventory` application while the Tomcat process remains active and the HTTP Connector still accepts requests for other Contexts. Hence **application readiness** is required, not just process health.

### 2.2. Scope of Applicability

systemd typically manages a Tomcat JVM running directly on a Linux host or VM. In containers running under Docker/Kubernetes, the container runtime/orchestrator usually manages the PID 1 process directly; adding systemd inside a container is not needed by default and can cause restart/shutdown conflicts. If an application uses embedded Tomcat inside a Spring Boot executable JAR, `ExecStart` can invoke `java -jar` directly, whereas `CATALINA_*` variables and `catalina.sh` apply specifically to Tomcat distributions/scripts.

## 3. Preparing the Environment and Permission Principles

Assume a Linux VM using systemd, a validly installed JDK, a Tomcat distribution verified by checksum/signature per organizational process, and an inventory WAR:

~~~text
/opt/tomcat/apache-tomcat-10.1.x/  # Actual Tomcat binaries
/opt/tomcat/current               # Symlink to active release
/srv/tomcat/inventory/            # CATALINA_BASE for one instance
/etc/tomcat/inventory.env         # EnvironmentFile; root-managed
/etc/systemd/system/tomcat-inventory.service
~~~

The name `current` and directory paths are **example conventions**, not mandated by Tomcat or systemd. In real deployments, versioned paths and symlinks must be managed by deployment tools without granting the Tomcat account permission to change the symlink target.

### 3.1. Dedicated Service Account

Example on some Linux distributions:

~~~bash
sudo useradd --system \
  --home-dir /srv/tomcat/inventory \
  --shell /usr/sbin/nologin \
  tomcat
~~~

This is only an example when the account does not yet exist; depending on distro, `adduser`, a different `nologin` path, and organizational user/group policies may apply. **Do not rerun user creation commands on a host that already has a service account** without checking current state. Goals:

- Tomcat runs with `User=tomcat`, `Group=tomcat`, not root.
- Account has no interactive login or sudo access.
- Tomcat binaries, unit files, and base configs are managed by root/deploy system.
- The `tomcat` account only writes to directories required at runtime.
- WARs and credentials have clear owners/permissions; never open 777 permissions.

### 3.2. Directory Classification

| Directory | Purpose | Recommended permissions |
|---|---|---|
| `CATALINA_HOME/bin`, `lib` | Versioned scripts and libraries | `tomcat` can read/execute; cannot modify |
| `CATALINA_BASE/conf` | `server.xml`, `web.xml`, `catalina.properties` | root-managed; `tomcat` reads |
| `CATALINA_BASE/webapps` | WAR/exploded app | Managed by deployment pipeline; `tomcat` writes only if auto-deploy truly needed |
| `CATALINA_BASE/logs` | JULI and application log files | `tomcat` writes, with retention |
| `CATALINA_BASE/work` | Compiled JSP, work files | `tomcat` writes |
| `CATALINA_BASE/temp` | Tomcat temporary files/multipart | `tomcat` writes, with disk quota |
| `/etc/tomcat/inventory.env` | Runtime settings | root-managed; restrict readers |

This follows the **principle of least privilege**; exact modes depend on owner/group/ACL policies, filesystem mounts, and `autoDeploy`/`unpackWARs` settings.

### 3.3. Separating CATALINA_HOME and CATALINA_BASE

`CATALINA_HOME` is the binary distribution directory (`bin`, `lib`). `CATALINA_BASE` holds the configuration and runtime data of **a single instance**. When BASE is unset, it defaults to BASE=HOME. Separating them provides benefits:

- One Tomcat binary can serve multiple independently configured instances.
- Easy binary version upgrade/rollback without deleting logs/configs/apps.
- Restricting write permissions on binaries reduces runtime code tampering risk.
- Isolating `server.xml`, ports, JVM heap, logs, and webapps between instances.

Tomcat 10.1 requires essential conf files in BASE, especially `conf/server.xml` and `conf/web.xml`. Do not just create an empty BASE and point to it; copy/manage valid configs and prepare runtime directories.

Example **layout**:

~~~text
/srv/tomcat/inventory/
  conf/
    server.xml
    web.xml
    context.xml
    catalina.properties
    logging.properties
  bin/
    setenv.sh          # Only if the organization uses this mechanism
  webapps/
    inventory.war
  logs/
  temp/
  work/
~~~

Do not assume Tomcat will pull every missing configuration from HOME: per Tomcat docs, essential config files do not fall back as simply as shared libraries. Fully validate before the first startup.

## 4. Tomcat Environment Variables to Know

| Variable | Role | Appropriate declaration place |
|---|---|---|
| `CATALINA_HOME` | Root of Tomcat binary distribution | systemd `Environment`/`EnvironmentFile` |
| `CATALINA_BASE` | Config/logs/webapps/work for the instance | systemd `Environment`/`EnvironmentFile` |
| `JAVA_HOME` | JDK path used on launch | `EnvironmentFile` or `setenv.sh` |
| `JRE_HOME` | Java runtime; if both exist, may take precedence over `JAVA_HOME` in Tomcat scripts | Only with clear reason |
| `CATALINA_OPTS` | JVM flags for running the server, e.g. `-Xmx`, GC logs | `EnvironmentFile` or `setenv.sh` |
| `JAVA_OPTS` | JVM flags applied to start/stop/other commands | Only shared flags truly needed |
| `CATALINA_TMPDIR` | Catalina/JVM temp directory | `Environment` or `setenv.sh` |
| `CATALINA_PID` | PID file for script fork/start mode | Not needed for `Type=exec`/`run` in this lesson |
| `CATALINA_OUT` | stdout/stderr file for script background mode | Avoid confusing with journald in `run` mode |
| `UMASK` | File creation mask in `catalina.sh` | Can be combined with systemd `UMask` per policy |

Tomcat `RUNNING.txt` emphasizes that **the Tomcat application itself does not read all of the above variables**; startup scripts use them to prepare the Java command. If invoking `java -cp ... Bootstrap` or `java -jar` Spring Boot directly, `catalina.sh`'s handling of `CATALINA_OPTS` **does not happen automatically**.

### 4.1. JAVA_HOME and JRE_HOME

With Tomcat 10.1, Java 11+ is supported, though enterprises typically standardize on JDK 17 or 21. Example:

~~~text
JAVA_HOME=/usr/lib/jvm/java-17-openjdk
~~~

Paths **must be verified on the real host**; do not assume every distro uses this exact directory. When both `JAVA_HOME` and `JRE_HOME` are set, Tomcat startup scripts can prioritize `JRE_HOME`; thus a unit specifying `JAVA_HOME=JDK17` while actually running `JRE_HOME=Java11` is a configuration bug to watch for.

Verify the binary the actual service process uses, not just `java -version` in an operator's shell:

~~~bash
systemctl show tomcat-inventory.service -p MainPID -p Environment
sudo -u tomcat /usr/lib/jvm/java-17-openjdk/bin/java -version
~~~

The second command is an example executable path check; it does not prove the service process is already running that binary. When the service is active, inspect `/proc/<PID>/exe` or JVM process info as permissions allow.

### 4.2. CATALINA_OPTS vs. JAVA_OPTS

Example flags belonging in `CATALINA_OPTS`:

~~~text
-Xms512m -Xmx1024m -XX:+ExitOnOutOfMemoryError
~~~

`JAVA_OPTS` is used by Tomcat startup scripts for auxiliary tasks as well, including stop/version in many cases. Therefore, **do not put memory limits in `JAVA_OPTS`**: the helper Java process to stop Tomcat does not need a large heap. Some JVM options required on every invocation can go into `JAVA_OPTS` per the running version's documentation.

### 4.3. Configuration Source Precedence

When using `catalina.sh run`, the process environment is constructed by systemd from `Environment`/`EnvironmentFile` and other sources; the script then locates and sources `setenv.sh` from `BASE/bin` (preferred) or `HOME/bin`. A variable reassigned in `setenv.sh` can override values passed from systemd, since it is a shell script executed **after the process starts**.

Model:

~~~text
systemd Environment= + EnvironmentFile=
  -> fork/exec catalina.sh
     -> source CATALINA_BASE/bin/setenv.sh if present
        or CATALINA_HOME/bin/setenv.sh
     -> setclasspath.sh, JAVA_OPTS/CATALINA_OPTS
     -> exec JVM org.apache.catalina.startup.Bootstrap start
~~~

Do not set `CATALINA_HOME` or `CATALINA_BASE` for the first time inside `setenv.sh`: Tomcat needs those two values to locate **the path to `setenv.sh`**. For production configurations, choose **one place as the primary source of JVM options** and document precedence to avoid overwriting each other.

## 5. Understanding systemd Units Instead of Treating Them as Shell Scripts

A `.service` file has three main sections:

| Section | Responsibility |
|---|---|
| `[Unit]` | Description and dependency ordering between units |
| `[Service]` | User, environment, ExecStart, restart, shutdown, permissions, resource limits |
| `[Install]` | Which target the unit attaches to when enabled |

Unit file contents **are not automatically executed by the system as a Bash script**. How systemd parses `Environment`, `EnvironmentFile`, `ExecStart`, and specifiers differs from shell syntax.

### 5.1. After and Wants Differ

~~~ini
[Unit]
Description=Apache Tomcat - Inventory
Wants=network-online.target
After=network-online.target
~~~

`Wants=` pulls a unit/target into the startup transaction, but does not mean the service fails if the dependency fails. `After=` only defines **ordering** if both units are started; by itself it does not request the other unit to start. Combine both directives when the app genuinely needs to wait for networking to be marked online at boot.

Note that `network-online.target` **does not** guarantee DNS, PostgreSQL, an identity provider, or remote API endpoints are ready. Application readiness and retries must still be designed; do not add `After=postgresql.service` if the database is on another host or that service name does not exist.

### 5.2. Type=simple, Type=exec, and Type=forking

| Type | How systemd detects startup? | Situation |
|---|---|---|
| `simple` | Immediately after forking the process; may report started before the executable is exec'd | Broadly compatible, suitable for foreground Tomcat |
| `exec` | After successfully executing the program in `ExecStart` | Prefer when systemd version supports it; quickly catches invalid executable/User |
| `forking` | After parent process exits, needs to identify daemon child | Only use when launcher truly forks, with `PIDFile` or reliable tracking |
| `notify` | Service sends `READY=1` via `sd_notify` protocol | Not available automatically with standard `catalina.sh run` |

**`Type=exec` also does not confirm the WAR/Connector is ready.** It only confirms the `ExecStart` process was executed. When `ExecStart` calls a shell script, systemd sees the script launched, while Java runtime or Context errors can occur afterward.

On some older systems lacking `Type=exec`, `Type=simple` is a compatible choice for foreground processes. Check `systemd --version` on the host and distro docs instead of picking `Type=notify` when the app does not emit `READY=1`.

### 5.3. ExecStart Must Run the Main Process in the Foreground

Recommended:

~~~ini
ExecStart=/opt/tomcat/current/bin/catalina.sh run
~~~

Tomcat `catalina.sh run` normally performs an `exec` into the Java command. systemd monitors the JVM as the main process; when the JVM exits, service status reflects the outcome. **Do not** pair `Type=simple` or `Type=exec` with `startup.sh` assuming systemd will automatically adopt the Java child as a foreground process.

Not recommended:

~~~ini
# Error-prone with Type=simple because the launcher backgrounds and exits.
ExecStart=/opt/tomcat/current/bin/startup.sh
~~~

If an organization mandates `catalina.sh start` (forking), you must configure `Type=forking`, `CATALINA_PID`/`PIDFile`, PID directory permissions, shutdown behavior, and verified stale PID cleanup. Do not create a PID file just because you heard systemd always needs `PIDFile`: with `Type=exec`/`run`, systemd already tracks the main PID.

## 6. Environment= and EnvironmentFile= in systemd

### 6.1. Environment= Sets Variables Directly

~~~ini
[Service]
Environment="CATALINA_HOME=/opt/tomcat/current"
Environment="CATALINA_BASE=/srv/tomcat/inventory"
Environment="JAVA_HOME=/usr/lib/jvm/java-17-openjdk"
~~~

Double quotes here surround **the entire assignment** per unit syntax. systemd does not invoke `/bin/sh` to expand variables:

~~~ini
# Wrong if expecting shell-style expansion.
Environment="CATALINA_BASE=$CATALINA_HOME/instance"
~~~

The variable value above may contain the literal string `$CATALINA_HOME`, not expanded to the previously declared `CATALINA_HOME`. Use absolute paths, or design systemd templates/specifiers when truly needed.

### 6.2. EnvironmentFile= Reads Assignments from a File

~~~ini
[Service]
EnvironmentFile=/etc/tomcat/inventory.env
~~~

Example `/etc/tomcat/inventory.env` contents:

~~~text
JAVA_HOME=/usr/lib/jvm/java-17-openjdk
CATALINA_TMPDIR=/srv/tomcat/inventory/temp
CATALINA_OPTS="-Xms512m -Xmx1024m -XX:+ExitOnOutOfMemoryError"
APP_ENV=production
~~~

systemd reads the file using its own `EnvironmentFile` rules, **not sourcing it like Bash**. It supports some quoting/escaping rules similar to shell, but does not execute `export`, command substitution, pipes, functions, or `$(...)`. Contents must be valid `NAME=VALUE` assignments and comments per the systemd version's syntax.

Do not write:

~~~bash
# This is a shell script; do not use as an EnvironmentFile.
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk
export CATALINA_OPTS="$CATALINA_OPTS -Xmx1024m"
DB_PASS=$(cat /run/secrets/db-password)
~~~

For variables with spaces, quote the value in `EnvironmentFile` as in the `CATALINA_OPTS` example; systemd places the parsed value into the process environment. `catalina.sh` handles `CATALINA_OPTS` in Tomcat's own way; in particular, complex `-D` values containing embedded quotes, `$`, or shell characters should be tested via the actual JVM command line.

### 6.3. Precedence and Mandatory Files

If the same variable is set by `Environment=` and `EnvironmentFile=`, the file value can override `Environment=` according to systemd's order and rules. Multiple `EnvironmentFile=` directives apply in declaration order. Afterward, `setenv.sh` (if sourced by Catalina scripts) can modify the environment once more.

~~~text
Environment= / manager defaults
        ↓
EnvironmentFile= (values from file)
        ↓
Tomcat setenv.sh (if present; is a shell script)
        ↓
JVM process arguments and environment
~~~

Do not set the same variable in three places without documenting ownership and precedence. For this lesson, have **the unit manage HOME/BASE**, `EnvironmentFile` manage `JAVA_HOME`/`CATALINA_OPTS`, and avoid `setenv.sh` unless the app genuinely needs it.

Prefixing the path with a minus sign:

~~~ini
EnvironmentFile=-/etc/tomcat/inventory.env
~~~

means ignoring a missing file per systemd semantics. This is suitable for **truly optional** files. For mandatory values such as `JAVA_HOME` or security parameters, **omit the minus sign** so the service fails early when the file is absent.

### 6.4. Difference from Shell Expansion in ExecStart

`ExecStart` is not a command shell. Certain environment variable substitutions are supported by systemd in `ExecStart` **arguments** under specific rules; that does not turn it into Bash and there is no native redirection or globbing.

~~~ini
# Not interpreted as a Bash command.
ExecStart=/opt/tomcat/current/bin/catalina.sh run > /var/log/tomcat.log 2>&1
~~~

Redirection here does not have expected shell semantics. To manage stdout/stderr, use systemd's `StandardOutput=`/`StandardError=` or configure Tomcat/JULI logging. To run an actual shell, invoke `/bin/sh -c` explicitly, though that complicates quoting, signal handling, and security; avoid unless needed.

### 6.5. Environment Is Not a Secret Vault

Environment variables and unit settings can be exposed via configuration inspection/systemd D-Bus interfaces, process info, diagnostic dumps, or logs. **Do not treat `Environment=` or `EnvironmentFile=` as a secure secret store by default.**

For DB passwords, token signing keys, and TLS private keys:

- Use a secret manager or OS-authorized secret file/credential mechanism.
- systemd versions supporting `LoadCredential=`/`SetCredentialEncrypted=` can provide files under `CREDENTIALS_DIRECTORY` with proper permissions, though the app must know how to read files.
- If using a config file holding secrets, protect owner/mode, mounts, and rotation; do not place secrets in world-readable units.
- Avoid printing `systemctl show Environment`, `ps` args, or JVM command lines in public reports.
- Never commit secrets to Git, learning docs, or log artifacts.

A root-only `EnvironmentFile` read by PID 1 reduces direct file access, but **once passed, the values still enter the JVM's environment**; it is not equivalent to an encrypted, access-controlled secret store.

## 7. Complete systemd Unit File for Tomcat

Example at `/etc/systemd/system/tomcat-inventory.service`:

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

**This is a reference configuration, not a pre-installed host file.** Verify existing paths and executable bit of `catalina.sh`, readability of the env file, BASE config, JDK path, Linux permissions, and systemd version support. Before opening to production, add hardening/network policy, secret handling, JMX/logs, monitoring, rolling shutdown, and resource budgeting tailored to real infrastructure.

### 7.1. Why Not Set ExecStop Yet?

With `Type=exec` + `catalina.sh run`, systemd already knows the main PID; on stop, systemd sends SIGTERM per `KillSignal`/`KillMode` policy. The JVM normally processes shutdown hooks, and Tomcat executes Catalina shutdown behavior when properly configured. Sending SIGTERM is the standard path to stop a foreground JVM, after which systemd waits up to `TimeoutStopSec` before escalating.

Adding `ExecStop=catalina.sh stop` **is not automatically better**:

- The stop script may use the Tomcat shutdown port or PID logic that differs from the running service.
- If the shutdown port is disabled, script-based stopping can fail.
- If the stop command sends a signal and exits immediately, systemd may proceed to kill processes per service semantics without waiting for graceful completion as intended.

If a custom `ExecStop` is needed to drain, design it to genuinely wait for graceful shutdown (with sufficient timeout), or use an external LB step to stop traffic before `systemctl stop`. Do not mix multiple shutdown controllers without understanding their sequence.

### 7.2. Restart=on-failure Is Not the Same as always

`Restart=on-failure` typically restarts when the main process exits abnormally or receives a qualifying signal/failure. When an operator runs `systemctl stop`, systemd does not automatically restart in the same way, allowing maintenance.

Differences:

| Policy | Meaning |
|---|---|
| `no` | Do not auto-restart |
| `on-failure` | Restart on failure result per systemd rules |
| `on-abnormal` | Restart on a set of abnormal causes (signal, timeout, watchdog...) |
| `always` | Can restart even on clean exit outside manual stop |

In production, `on-failure` is usually a sensible starting point, but still requires `StartLimitIntervalSec`/`StartLimitBurst`, backoff, and an on-call policy. A restart loop can strain databases, port bindings, disk logs, and session continuity.

### 7.3. LimitNOFILE and NoNewPrivileges

`LimitNOFILE` raises the resource limit on file descriptors a process may open, useful for high HTTP socket/log file counts. Do not pick a number out of habit: verify hard/soft limits, workload, `maxConnections`, and OS capacity.

`NoNewPrivileges=yes` restricts the process from gaining additional privileges via `execve`, serving as basic hardening; it does not replace network isolation or file permissions. Stricter hardening directives must be tested against Connectors, JNI/native libraries, JMX, WARs, and filesystem requirements.

### 7.4. Logging via journald and JULI

With `catalina.sh run`, stdout/stderr can be routed by systemd to the journal via `StandardOutput=journal`. Tomcat JULI/`java.util.logging` also has its own handlers writing to files in `CATALINA_BASE/logs` depending on `logging.properties`. These are **two distinct log sources/streams**; the journal does not automatically contain all access logs or application logs.

Do not try to use `CATALINA_OUT` to control journald when running in foreground `run` mode; `CATALINA_OUT` primarily relates to how scripts redirect stdout/stderr in `start`/fork mode. If file-based JULI logs are used, configure log rotation/retention and write permissions, and avoid needlessly duplicating all logs to both files and journal.

### 7.5. Type=simple on Older systemd

If the host does not support `Type=exec`, using `Type=simple` with the same foreground `ExecStart` can work. The main difference is when systemd considers the service started; neither replaces an application readiness probe.

## 8. Deploying Directory Structure and Access Permissions

The commands below are a **sample runbook** on an authorized Linux host. Do not run the full command block on production without verifying instance name, JDK location, owner, mounts, and deploy process. In particular, do not overwrite a `conf/server.xml` that holds production configs.

### 8.1. Creating Instance-Specific Directories

Assuming user and group `tomcat` already exist:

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

By letting `tomcat` only read binaries/configs/WARs and write to logs/temp/work, this example reduces modification rights on deployed files. However, Tomcat may **need to write to `webapps` when `unpackWARs` or `autoDeploy` is enabled**: if using a read-only `webapps` filesystem, the deployment pipeline should unpack the WAR beforehand, grant a controlled writable area, or configure the Host accordingly. Do not enforce read-only policy and then be surprised when Context startup fails because it cannot unpack the WAR.

### 8.2. Copying Initial Configuration

Tomcat recommends BASE contain required configs in `conf`. Example creating a new BASE on **staging**:

~~~bash
sudo cp -a /opt/tomcat/current/conf/. /srv/tomcat/inventory/conf/
sudo chown -R root:tomcat /srv/tomcat/inventory/conf
sudo find /srv/tomcat/inventory/conf -type d -exec chmod 0750 {} +
sudo find /srv/tomcat/inventory/conf -type f -exec chmod 0640 {} +
~~~

This example is for a **new** BASE: do not run `cp -a` over an existing `conf` that has edits, private keys, or Resource definitions. Inspect each file: some files/secrets need tighter modes and groups; Apache Tomcat scripts also need read access to relevant config files. Do not run `chown -R` on all of `/opt/tomcat/current`, as binaries should remain root-owned.

### 8.3. Verifying Permissions Before Enabling systemd

~~~bash
namei -l /opt/tomcat/current/bin/catalina.sh
namei -l /srv/tomcat/inventory/conf/server.xml
sudo -u tomcat test -x /opt/tomcat/current/bin/catalina.sh
sudo -u tomcat test -r /srv/tomcat/inventory/conf/server.xml
sudo -u tomcat test -w /srv/tomcat/inventory/logs
sudo -u tomcat test -w /srv/tomcat/inventory/temp
sudo -u tomcat test -w /srv/tomcat/inventory/work
~~~

`test -x`/`-r`/`-w` commands return exit codes; when automating, check each exit code instead of looking at empty stdout. SELinux/AppArmor, mount flags, or systemd namespace restrictions can still deny access even when POSIX file modes look right.

### 8.4. Distributing the WAR

For example, place a pipeline-tested WAR into `BASE/webapps` via a separate deploy step. The Tomcat runtime account **should not have permission to swap artifacts or alter binaries itself**. If the app needs uploads/session files, place business data outside `WEB-INF`/`webapps` under a clear storage policy so data is not deleted during redeploys.

In production, review Host `autoDeploy`/`deployOnStartup`/`unpackWARs` and corresponding write rights; pick **one** tested deployment model rather than enabling multiple hot-WAR replacement mechanisms simultaneously and risking races or half-deployed states.

## 9. Installing the Unit, EnvironmentFile, and Activating the Service

### 9.1. Writing the Unit to a systemd-Managed Path

Save the section 7 content at:

~~~text
/etc/systemd/system/tomcat-inventory.service
~~~

The unit file should be owned by `root:root` and is typically readable by others since it contains no secrets. `EnvironmentFile` `/etc/tomcat/inventory.env` is managed separately with root-only or restricted read permissions. Do not put passwords in `Environment=` lines inside the unit file.

Example permission setup:

~~~bash
sudo chown root:root /etc/systemd/system/tomcat-inventory.service
sudo chmod 0644 /etc/systemd/system/tomcat-inventory.service
sudo chown root:root /etc/tomcat/inventory.env
sudo chmod 0600 /etc/tomcat/inventory.env
~~~

Because PID 1/the systemd manager reads `EnvironmentFile` and constructs the environment for the service process, a root-only file still works with `User=tomcat` on a standard system service. However, once spawned, env values may still be visible in the process context; do not treat the file as an ideal secret store.

### 9.2. Checking Unit Structure

~~~bash
sudo systemd-analyze verify /etc/systemd/system/tomcat-inventory.service
sudo systemctl daemon-reload
sudo systemctl cat tomcat-inventory.service
~~~

`systemd-analyze verify` catches many syntax, dependency, or unsupported parameter errors. It **does not run the application**, check all filesystem permissions, verify `JAVA_HOME` is a real JDK, or prove the WAR initializes cleanly.

`systemctl daemon-reload` instructs systemd to reload unit files and the dependency graph. If you only change `EnvironmentFile` contents, you normally need to restart the service for the new process to pick up the environment; `daemon-reload` is unnecessary when only env file values change without changing unit directives. **`daemon-reload` is not `restart`.**

### 9.3. Enabling and Starting

~~~bash
sudo systemctl enable --now tomcat-inventory.service
sudo systemctl status tomcat-inventory.service --no-pager
sudo systemctl is-enabled tomcat-inventory.service
sudo systemctl is-active tomcat-inventory.service
~~~

`enable --now` creates the boot dependency per `[Install]` and starts immediately. To control the two operations separately:

~~~bash
sudo systemctl enable tomcat-inventory.service
sudo systemctl start tomcat-inventory.service
~~~

`systemctl enable` does not mean the service is running. `systemctl start` can return exit 0 once the executable starts while the app is still initializing the WAR; use a real readiness probe.

### 9.4. Proving the Connector and Application Work

Assuming `server.xml` binds the HTTP Connector to loopback 8080 and the application provides a dedicated readiness endpoint:

~~~bash
sudo systemctl show tomcat-inventory.service -p MainPID -p SubState -p Result
ss -ltnp | grep ':8080'
curl --fail --silent --show-error \
  --max-time 5 \
  http://127.0.0.1:8080/inventory/health/ready
~~~

The endpoint here is an **example API implemented by the app**, not a built-in Tomcat endpoint. If the Tomcat Connector uses another port or HTTPS only, adjust the URI and inspect certificates. If elevated permissions are needed to see PIDs in `ss`, use appropriate tools and permissions.

Readiness should reflect essential dependencies and app startup state; it should not run heavy database queries on every probe. An HTTP 200 status can still fail to prove full business workflows if the check is superficial.

### 9.5. Post-Reboot Verification

To confirm `enable` takes effect:

1. Verify the unit is enabled, required mounts are ready, and service account/permissions are correct.
2. Perform a reboot only during a **maintenance window in an authorized environment**; never reboot production casually.
3. When the host returns, verify `systemctl is-active` and that `MainPID`/uptime changed.
4. Check the health endpoint, logs, database connectivity, and traffic flow.
5. Verify there are no duplicate Tomcat processes or port conflicts from legacy init scripts.

With VM autoscaling, consider checking systemd and readiness as part of a bootstrap smoke test. A unit can be enabled yet fail to start if filesystem mounts, env files, or network boot ordering change.

## 10. Common systemctl Operations

| Command | Purpose | Notes |
|---|---|---|
| `systemctl status tomcat-inventory` | State, MainPID, recent logs | Logs may be truncated; use `journalctl` to inspect |
| `systemctl start tomcat-inventory` | Start the service | May not be app-ready yet |
| `systemctl stop tomcat-inventory` | Stop per policy | Causes downtime if single-node |
| `systemctl restart tomcat-inventory` | Stop then start | Causes downtime or session impact without draining |
| `systemctl reload tomcat-inventory` | Invokes `ExecReload` if defined | **Does not by default** reload Tomcat JVM configs |
| `systemctl daemon-reload` | Re-read unit definitions | Does not restart the JVM |
| `systemctl enable tomcat-inventory` | Enable on boot target | Does not start without `--now` |
| `systemctl disable tomcat-inventory` | Disable autostart | Does not stop without `--now` |
| `systemctl cat tomcat-inventory` | View effective unit and drop-ins | Does not mean viewing all env values is safe |
| `systemctl show tomcat-inventory` | Parsed properties | May contain sensitive env/config |
| `systemctl reset-failed tomcat-inventory` | Clear failed/rate-limit state when appropriate | Does not fix root cause |

In short commands omitting the `.service` suffix, `systemctl` normally infers the matching unit; in formal docs/runbooks, writing `tomcat-inventory.service` in full avoids ambiguity.

### 10.1. Updating JVM Flags Safely

Example changing `-Xmx512m` to `-Xmx1024m` in `/etc/tomcat/inventory.env`:

1. Save the previous configuration via change management.
2. Check the memory budget (heap + native + direct + thread stacks + Metaspace) against host/cgroup limits.
3. Update the env file, preserve permissions, and validate syntax.
4. Drain the node from the LB if needed.
5. Restart the exact service unit; only run `daemon-reload` if the unit file or drop-in changed.
6. Verify effective JVM flags, new `MainPID`, readiness, GC/memory, and error rate.
7. Roll back if p95/p99, OOMKilled, or request failures degrade.

**Do not expect a running JVM to pick up a new `-Xmx`** just because you edited `EnvironmentFile`. Startup options take effect only on a new process.

### 10.2. systemctl reload Does Not Reload server.xml/JVM Flags

If the unit does not declare `ExecReload`, `systemctl reload` is usually unsupported for operator intent. Tomcat has mechanisms to reload a webapp Context or administer via Manager, but that **is not a full JVM restart**, nor does it safely reload environment variables, JVM heap, or Connector XML.

When modifying `server.xml`, JVM flags, `JAVA_HOME`, `catalina.properties`, or service hardening, use a designed deployment/rolling restart procedure. Do not build an `ExecReload=kill -HUP` without verifying the app/JVM treats SIGHUP as a valid reload.

### 10.3. Custom Overrides via Drop-Ins

systemd supports drop-ins in the corresponding unit directory and `systemctl edit`:

~~~bash
sudo systemctl edit tomcat-inventory.service
~~~

Example of a valid override:

~~~ini
[Service]
RestartSec=20s
~~~

After writing a drop-in, run `daemon-reload`, and restart when modifying properties that only affect a new process. Use `systemctl cat` to view both the base unit and drop-ins. Do not edit package-managed units under `/usr/lib/systemd/system` or `/lib/systemd/system` when `/etc/systemd/system` drop-ins can be used, because package upgrades can overwrite them.

List-type directives such as `ExecStart` must be reset with an empty assignment before specifying a new value:

~~~ini
[Service]
ExecStart=
ExecStart=/opt/tomcat/current/bin/catalina.sh run
~~~

Only do this when genuinely changing `ExecStart`; for simple services, maintaining one clear configuration source is easier to audit than competing drop-ins.

## 11. Logs: journald, JULI, and Access Logs

### 11.1. Inspecting systemd Unit Logs

~~~bash
sudo journalctl -u tomcat-inventory.service -n 100 --no-pager
sudo journalctl -u tomcat-inventory.service -f
sudo journalctl -u tomcat-inventory.service --since "2026-11-28 09:00:00"
~~~

The example timestamp illustrates filter syntax; during investigations, use the real incident time and timezone. `journalctl -f` is a **continuous interactive follow** command; exit once you have enough evidence and do not leave it running in a CI job without a timeout.

### 11.2. Tomcat JULI and Logs Under BASE

Handlers in `CATALINA_BASE/conf/logging.properties` can write log files in `BASE/logs`, such as `catalina.YYYY-MM-DD.log`, `localhost.YYYY-MM-DD.log`, or app-specific logs, depending on config. `AccessLogValve` has its own log if enabled. They are not guaranteed to appear completely in the journal when Tomcat uses JULI file handlers.

Checkpoints:

- Are stdout/stderr sent to the journal or another log collector?
- Are JULI logs located under the right instance's `BASE/logs`?
- Are access logs enabled per request/response policy and free of credentials/PII?
- Are disk quota, rotation, retention, and log read permissions properly configured?
- Are log timestamps consistent in timezone/clock with proxies/databases/traces?

Do not configure both FileHandlers and Stdout handlers and count the same event twice unintentionally; monitoring pipelines may ingest duplicates and skew log-based metrics.

### 11.3. Java GC Logs

Example on a JDK supporting Unified Logging:

~~~text
-Xlog:gc*,safepoint:file=/srv/tomcat/inventory/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Place the flag in `CATALINA_OPTS` with verified syntax/quoting, ensuring the JVM user has write permissions and quota/rotation are configured. Do not assume legacy JDK 8 supports this syntax. For production, analyze GC alongside heap, CPU, direct memory, and container limits rather than reading a single log line.

### 11.4. Do Not Log Secrets or Full Environments

Avoid dumping raw env and JVM system properties into the journal: JDBC URLs may contain passwords, API keys, or tokens. During investigation, output only **safe config names and metrics** such as JDK version, `CATALINA_BASE`, and max heap; never print Authorization, Cookie, or key material.

## 12. Stop, SIGTERM, and Graceful Shutdown

### 12.1. From systemctl stop to JVM Shutdown

With `Type=exec` or `simple` and `ExecStart=catalina.sh run`:

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant L as Load balancer
    participant S as systemd
    participant J as JVM/Tomcat
    O->>L: Remove node from new routes / begin drain
    L-->>O: Traffic reduced per policy
    O->>S: systemctl stop tomcat-inventory
    S->>J: SIGTERM
    J->>J: JVM shutdown hooks / Catalina stop
    J->>J: Stop Connectors, Contexts, resources
    J-->>S: Main process exits
    S-->>O: Unit inactive
~~~

This is the target flow. Exact lifecycle ordering depends on Tomcat/JDK version and configuration, especially for async requests, background tasks, JDBC pools, and native libraries. A normal SIGTERM gives the JVM a chance to run shutdown hooks; **SIGKILL does not**. After `TimeoutStopSec`, systemd may force-terminate remaining processes per policy.

### 12.2. Shutdown Timeouts Must Have a Budget

Suppose:

- LB draining takes up to 15 seconds.
- Already-started business requests have a 20-second deadline.
- Resources need 5–10 seconds to close.
- systemd `TimeoutStopSec` is set to 60 seconds.

These are illustrative numbers; real decisions must be based on p99 request duration, async work, application shutdown hooks, and deployment SLOs. If the service consistently hangs during shutdown, raising `TimeoutStopSec` indefinitely only prolongs the outage; locate the unclosed executor, connection, or thread.

### 12.3. systemctl stop Does Not Perform LB Draining Automatically

systemd manages local processes; it does not automatically know which Nginx/HAProxy/cloud LB routes requests to Tomcat. For rolling maintenance:

1. Mark the node not ready or withdraw it from upstream via an approved mechanism.
2. Wait for backend active connections/in-flight requests to drop per policy.
3. Run `systemctl stop` on **one node**.
4. Verify the process exited and no port listeners or app-owned threads remain.
5. Deploy/upgrade, then start and verify readiness before re-adding traffic.

If a service has only one node, stopping causes downtime. Plan a maintenance window, failover capacity, or an appropriate rolling topology; `systemctl` does not create HA by itself.

### 12.4. When to Use Non-Default KillMode?

systemd by default manages the unit's entire cgroup; a normal Tomcat service should not spawn unmanaged background JVMs. Changing to `KillMode=process` can leave orphaned child/helper processes, open ports, and leaked resources after stop. Only change it for specific requirements with clear ownership and shutdown tests.

Never use `KillSignal=SIGKILL` as a normal choice because it prevents JVM cleanup. Use `systemctl kill` or force-stop only per an incident runbook after graceful shutdown has failed and side effects are evaluated.

### 12.5. Tomcat Shutdown Port

`server.xml` configures the Server shutdown port; some deployments set `port=-1` to disable the shutdown socket path. This does not prevent systemd from sending SIGTERM to the foreground JVM. If choosing `ExecStop=catalina.sh stop`, understand how that command uses the shutdown port/PID file and behaves when the port is disabled.

Do not expose the shutdown port to public networks. It is a sensitive management interface; it is safer not to rely on an unprotected shutdown socket for service control.

## 13. Restart Loops, Rate Limiting, and Failure Recovery

### 13.1. What Happens on Consecutive Failures?

A unit using `Restart=on-failure` retries when the Java process exits abnormally per policy. If the JDK path is wrong, a WAR init error causes exit, or the Connector port is occupied, restarts can repeat.

Example:

~~~text
10:00:00 systemd starts Tomcat
10:00:01 JVM fails to bind HTTP 8080
10:00:01 Process exits non-zero
10:00:11 Restart attempt 1
10:00:12 Same failure
10:00:22 Restart attempt 2
... startup burst limit may be reached
~~~

**Restarting does not fix the root cause.** It can fill logs/disks, spam metrics, and strain the DB, JNDI, caches, classloading, or session recovery if the app partially starts before failing.

### 13.2. Start Limits

systemd versions support rate limiting of starts:

~~~ini
[Unit]
StartLimitIntervalSec=120
StartLimitBurst=5

[Service]
Restart=on-failure
RestartSec=10s
~~~

These are example thresholds to cap start attempts in a time window, not a universal SLO. Setting them too low can block recovery during transient network dependency glitches; setting them too high can cause a restart storm. Appropriate values depend on failure frequency and alerting.

When hitting `result=start-limit-hit`, do not simply run `systemctl reset-failed` and restart repeatedly; find the root error first and fix the config. `reset-failed` clears failure state/rate counters per systemd semantics; it does not fix broken JDKs/WARs/ports.

### 13.3. When Not to Auto-Restart?

- The application runs schema migrations/changes unsafe to repeat.
- A persistent data/config error will always recur, requiring stop and alert.
- The service has non-idempotent startup side effects that must be fixed in the app.
- Host memory is exhausted and multiple auto-restarting JVMs worsen the situation.

In such systems, reducing auto-restarts or using a different alert/supervisor policy may be appropriate; this is a reliability design decision, not blindly setting `always`.

### 13.4. JVM OutOfMemoryError and systemd Restarts

A Java `OutOfMemoryError` can occur on a request thread without the JVM exiting. systemd still sees `MainPID` alive and will not restart simply because an OOME line appeared in a log. If policy requires the JVM to exit on OOME, HotSpot JDKs offer `-XX:+ExitOnOutOfMemoryError` or `-XX:+CrashOnOutOfMemoryError`; these affect availability and crash artifacts and must be tested on staging.

Conversely, the Linux OOM killer/cgroup can SIGKILL the JVM without letting shutdown hooks finish. systemd sees the abnormal process death and may restart per policy, so capacity/heap/native budgets are needed to avoid an endless `OOMKilled -> restart` loop.

## 14. Resource Controls: File Descriptors, Memory, and Tasks

### 14.1. systemd cgroup Budget vs. JVM Flags

| Limit | Controls | Notes |
|---|---|---|
| `-Xmx` | Java max heap | Excludes total native/JVM RSS |
| `-XX:MaxDirectMemorySize` | Certain direct ByteBuffer allocations | Does not cap all JNI/native allocations |
| `MemoryMax=` | systemd cgroup memory limit | Hitting limit may OOMKill process |
| `TasksMax=` | Unit cgroup tasks/threads limit | ThreadPool, platform threads, GC/JIT threads count against it |
| `LimitNOFILE=` | Per-process FD limit | Shared by sockets, logs, files, and libraries |
| `CPUQuota=` / `CPUWeight=` | Cgroup CPU controls | High throttling can raise p99 |
| `TimeoutStartSec=` / `TimeoutStopSec=` | Startup/stop timeouts | Does not replace app readiness/SLO |

If `MemoryMax=1G` while `-Xmx=1G`, the JVM still needs Metaspace, direct buffers, native stacks, code cache, and GC runtime. The process can be OOMKilled before the heap fills. Do not set the same value for cgroup memory and max heap without measuring native headroom.

### 14.2. Example Resource Budget

~~~ini
[Service]
MemoryMax=2G
TasksMax=1024
LimitNOFILE=65535
~~~

These thresholds are illustrative and may not fit real workloads. Tomcat has a request Executor, async threads, JDBC pool, metrics agents, GC/JIT threads, network buffers, and session objects; budget based on monitoring and load testing.

Do not treat systemd `MemoryMax` as an automatic JVM heap resizer; if using container/cgroup JVM ergonomics, verify the Java version detects the limit accurately.

### 14.3. What Happens When TasksMax Is Too Low

If Tomcat `maxThreads=400` while `TasksMax` only allows 256 tasks across all JVM/OS threads, requests or background workers may fail with `unable to create native thread` or fail to grow the thread pool. Increasing `maxThreads` will not help here.

Inspect:

~~~bash
systemctl show tomcat-inventory.service -p TasksCurrent -p TasksMax
systemctl show tomcat-inventory.service -p MemoryCurrent -p MemoryMax
systemctl show tomcat-inventory.service -p LimitNOFILE
~~~

Some properties/outputs vary by version or access rights. When needed, cross-check cgroup files and process limits on the actual host.

### 14.4. CPU Limits and Tail Latency

If `CPUQuota` is too low, GC threads, request processing, and TLS handshakes can be throttled, increasing p95/p99. Relative `CPUWeight` matters only under resource contention in the hierarchy; do not substitute it for deterministic throughput capacity.

After changing unit resource directives, restart/verify behavior per semantics; do not just see `systemctl status` "active" and conclude the service is unthrottled.

## 15. systemd Hardening: Incrementally and With Testing

Tomcat receives HTTP requests and may deploy multiple WARs. Applying least privilege is important, but incorrect sandbox directives can break JSP compilation, uploads, certificate loading, or JDBC native libraries.

### 15.1. Commonly Considered Directives

| Directive | Benefit | Compatibility risk |
|---|---|---|
| `User=tomcat` / `Group=tomcat` | Avoid running as root | File permissions, low ports |
| `UMask=0027` | Restrict permissions on new files | App may expect shared file access |
| `NoNewPrivileges=yes` | Prevent privilege escalation via exec | Privileged helpers won't run |
| `PrivateTmp=yes` | Isolate `/tmp` and `/var/tmp` | Apps sharing temp with other processes may break |
| `ProtectSystem=strict` | Make many filesystem paths read-only | Tomcat may need to write work/logs/temp/webapps depending on config |
| `ProtectHome=yes` | Restrict reading home directories | Blocked if BASE/JDK/app data sits in `/home` |
| `ReadWritePaths=...` | Open needed writable regions when `ProtectSystem` is on | Must list all needed directories |
| `RestrictAddressFamilies=...` | Reduce allowed socket families | DNS/Unix sockets/JMX/native need matching families |
| `CapabilityBoundingSet=...` | Limit Linux capabilities | Low-port binding, native tools |
| `SystemCallFilter=...` | Restrict syscalls | JVM/GC/JIT/native libs may need blocked syscalls |

Do not turn everything on in a single deployment. Start with the service user/permissions, then add directives one by one on staging, testing startup, HTTP, TLS, JSP, JNDI, uploads, thread dumps, and graceful stop.

### 15.2. Conditional Extended Hardening Example

~~~ini
[Service]
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ReadWritePaths=/srv/tomcat/inventory/logs
ReadWritePaths=/srv/tomcat/inventory/work
ReadWritePaths=/srv/tomcat/inventory/temp
~~~

This only fits **if** the WAR/`webapps` do not require runtime writes and actual directories already exist. If Tomcat unpacks WARs itself, uses `autoDeploy`, or the app writes uploads elsewhere, redesign writable paths/Host config rather than stripping protections arbitrarily.

Some paths can be auto-created by systemd via `StateDirectory`, `CacheDirectory`, `LogsDirectory`, `RuntimeDirectory` when supported by version/distro; if used, understand their default paths, ownership, and interaction with `CATALINA_BASE`. They do not automatically set `CATALINA_HOME`/`BASE`.

### 15.3. Do Not Run Tomcat as Root Just to Bind 443

For apps terminating TLS at a reverse proxy, Tomcat can bind a loopback/non-privileged port like 8080/8443 while Nginx/HAProxy serves 443. If Tomcat must bind a low port directly, evaluate socket activation or targeted capabilities per policy rather than running the entire JVM as root.

Do not add `AmbientCapabilities=CAP_NET_BIND_SERVICE` without genuine need or testing; binding low ports also depends on kernel sysctls and container/network topology.

### 15.4. SELinux/AppArmor and Ownership

Even with correct `chmod`/`chown`, MAC policies can block files or sockets; audit logs may show AVC denials. Do not disable SELinux/AppArmor host-wide as a "quick fix" without identifying required contexts/labels, policies, and paths for Tomcat. Follow an authorized security team process to adjust policy.

### 15.5. Securing RMI/JMX/Manager Endpoints

A dedicated systemd service does not stop Tomcat Manager, JMX/RMI, or the shutdown port from being exposed. Verify Connector bind addresses, firewalls/security groups, TLS/auth/RBAC, and health endpoint accessibility. Do not pass JMX remote ports/passwords in world-readable units or enable unauthenticated JMX just to collect metrics.

## 16. Application Environment Variables and JVM System Properties

### 16.1. Three Configuration Types to Distinguish

| Type | Examples | Typically read by |
|---|---|---|
| Tomcat script environment | `CATALINA_HOME`, `CATALINA_BASE`, `CATALINA_OPTS` | `catalina.sh` and startup scripts |
| JVM system properties | `-Dapp.env=production`, `-Duser.timezone=UTC` | Java runtime and app via `System.getProperty` |
| Application environment | `APP_ENV=production`, `INVENTORY_FEATURE_X=false` | App/framework via `System.getenv` or config binding |

These three layers are related but distinct. Having `APP_ENV` in the process environment does not turn it into `System.getProperty("app.env")`. Likewise, `-Dapp.env=production` is visible to the app only as a Java system property, not as an `APP_ENV` environment variable.

### 16.2. Java Example Reading Both Sources

~~~java
String env = System.getenv("APP_ENV");
String property = System.getProperty("app.env");
System.out.printf("APP_ENV=%s; app.env=%s%n", env, property);
~~~

This example uses **non-sensitive** data. Do not print DB passwords, API keys, or tokens this way; stdout/stderr may be recorded in the journal and shipped to central logging.

### 16.3. JVM Flags Can Contain Multiple Values

Example:

~~~text
CATALINA_OPTS="-Xms512m -Xmx1024m -Dapp.env=production -Duser.timezone=UTC"
~~~

The Tomcat script parses `CATALINA_OPTS` into the Java command line. If a property needs a **value containing spaces, quotes, or special shell characters**, shell evaluation inside `catalina.sh` can split arguments unexpectedly. Do not merely write a valid systemd env file and assume the JVM receives the right arguments; verify the actual command line and safe property values.

For complex JVM arguments, you may need a carefully managed wrapper, JVM argument files, or framework-supported config methods. Avoid putting user-controlled strings into `CATALINA_OPTS`, as that can become a shell injection risk through startup scripts.

### 16.4. setenv.sh Differs from EnvironmentFile

Example Tomcat `BASE/bin/setenv.sh`:

~~~sh
JAVA_HOME=/usr/lib/jvm/java-17-openjdk
CATALINA_OPTS="-Xms512m -Xmx1024m -Dapp.env=production"
export JAVA_HOME CATALINA_OPTS
~~~

This is a **shell script sourced by `catalina.sh`**, so it can use shell variable expansion, conditionals, or computed parameters. However, if the organization already places those flags in `EnvironmentFile`, a leftover `setenv.sh` can silently override them. Pick one strategy:

- **Model A:** systemd `EnvironmentFile` is the primary source; no arbitrary `setenv.sh`.
- **Model B:** systemd manages HOME/BASE, `setenv.sh` manages Java flags and is version-controlled.
- **Model C:** orchestration/secret management injects some variables, and the app reads dedicated configs; precedence must be documented.

Do not point `EnvironmentFile=` directly at `setenv.sh` if it contains shell syntax like `export`, `if`, `source`, or interpolation. The two parsers are different.

### 16.5. JNDI and Database Configuration

If Tomcat defines a `Resource` in `CATALINA_BASE/conf/context.xml` or a Context descriptor, verify the JDBC driver is in `BASE/lib`/`HOME/lib` under the proper classloader, along with the JNDI resource name and credentials. Do not assume a `DB_URL` variable in `EnvironmentFile` is automatically read by a Tomcat JNDI DataSource: that depends on the factory or app framework.

A service can start successfully even though JNDI lookup fails at Servlet initialization or the first request. Readiness tests should check dependencies per app contract rather than merely pinging the HTTP Connector.

## 17. Multiple Tomcat Instances on One Host

One Tomcat HOME can serve multiple BASE instances. This is a great fit for systemd template units when instance counts and naming follow a consistent convention.

### 17.1. Multi-Instance Layout

~~~text
/opt/tomcat/current/
/srv/tomcat/inventory/
  conf/server.xml     # Connector 8081, separate shutdown policy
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

Instances must not collide on Connector ports, JMX ports, JVM debug ports, PID files, logging paths, or mutable `temp`/`work` directories. Sharing the `tomcat` user gives weaker isolation between two apps than using dedicated service accounts per instance.

### 17.2. Illustrative systemd Template Unit

At `/etc/systemd/system/tomcat@.service`:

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

`%i` is a systemd instance specifier, **not Bash syntax**. Only use instance names permitted by management rules; if names contain characters requiring escaping, check `systemd-escape` rules and the difference between `%i`/`%I`. Create users, directories, env files, and confs for each instance before starting.

Example:

~~~bash
sudo systemctl daemon-reload
sudo systemctl enable --now tomcat@inventory.service
sudo systemctl enable --now tomcat@orders.service
~~~

Both services share Tomcat binaries while keeping separate BASEs and environment variables. They still share host CPU/RAM/network; configure memory quotas, FD limits, and port allocations deliberately.

### 17.3. Dedicated Service Accounts for Multiple Tenants

If `inventory` and `orders` belong to separate trust domains or teams, consider separate accounts and filesystem ACLs rather than sharing `User=tomcat` as in the template. A template can use `User=tomcat-%i` **if** the actual accounts are provisioned and deployment policy guarantees them, though this is a security decision requiring review.

Avoid sharing `work`/`temp`/`logs` directories across two instances; stale serialized sessions/JSP compiled classes can cause hard-to-diagnose errors after upgrades.

### 17.4. TOMCAT_HOME Symlink and Version Upgrades

When switching `/opt/tomcat/current` from an old release to a new release, a running JVM **does not swap already-loaded bytecode/JARs**. To apply the new version, perform a verified restart. Test `server.xml`, `web.xml`, `CATALINA_BASE/lib`, Java version, and WAR compatibility before switching the symlink.

Do not swap symlinks across all nodes simultaneously and restart everything at once if HA is required. Canary per node/instance, keep a rollback path to the old version, and back up full configurations.

## 18. Coordinating the Service with Databases, Proxies, and Filesystem Mounts

### 18.1. Relying Appropriately on Unit Ordering

`After=network-online.target` does not wait for a remote DB to be ready. If the app needs shared storage mounts for uploads/temp, systemd can use `RequiresMountsFor=` or implicit dependencies from `WorkingDirectory`/`ReadWritePaths` per docs/version; verify the specific mount. Never use `After=postgresql.service` when PostgreSQL is a managed cloud DB.

A Java app should:

- Have reasonable connection timeouts and retry/backoff for unready dependencies.
- Not retry indefinitely while holding a startup thread or letting the system think it is ready.
- Expose readiness reflecting essential dependencies, while keeping liveness decoupled from DB to avoid restart storms.
- Avoid having startup migrations corrupt the database when multiple nodes boot concurrently without locking/coordination.

### 18.2. Reverse Proxy and Forwarded Headers

If Nginx/HAProxy serves TLS 443 while Tomcat uses `127.0.0.1:8080`, the systemd unit does not configure proxy routing or `RemoteIpValve`. Check:

- Actual Tomcat Connector address/port.
- Nginx upstream health checks, retries, and graceful draining.
- `X-Forwarded-Proto`/`Forwarded` accepted **only from trusted proxies**.
- Redirect `Location`, Host/Scheme, and session cookie `Secure` flags.
- Access logs between proxy and Tomcat share an appropriate correlation ID.

Tomcat may return 200 on localhost while users still see 502/504 due to wrong proxy upstream ports or unready apps.

### 18.3. DNS and Transient Dependency Failures

Setting `After=network-online.target` does not guarantee external DNS responds or an external API works after reboot. Applications must distinguish "dependency temporarily unavailable" from "invalid configuration" and choose appropriate behavior: bounded retry, fail startup, or degraded capability.

systemd `Restart=on-failure` is a last resort, not a replacement for circuit breakers, connection retries, or application readiness.

## 19. Host systemd vs. Tomcat in Containers

### 19.1. When Running Docker/Kubernetes

~~~mermaid
flowchart LR
    A[Linux host with systemd] --> B[Docker/containerd/kubelet services]
    B --> C[Container runtime]
    C --> D[Tomcat/JVM PID 1 in container]
    D --> E[Servlet/Connector]
~~~

In a typical container, the **container runtime** manages the Tomcat process lifecycle. There is no need to run systemd inside the container just to keep the JVM alive. Dockerfile `ENTRYPOINT`/command and Kubernetes probes/rolling updates replace many unit duties at the application level.

### 19.2. Comparison Table

| Aspect to manage | Host/VM systemd | Container/Kubernetes |
|---|---|---|
| Main process | `ExecStart` + `Type=exec`/`simple` | `ENTRYPOINT`/`CMD` |
| Variables | `Environment`, `EnvironmentFile`, credentials | `env`, ConfigMap, Secret, mounted files |
| Restart | `Restart=` and `StartLimit` | Docker restart policy / Kubernetes controllers |
| Memory/CPU | `MemoryMax`/`CPUQuota`/cgroup | `limits`/`requests` and container cgroup |
| Health/readiness | Health script/external LB/monitor | `readiness`/`liveness`/`startup` probes |
| Logs | journald + file handlers | stdout/stderr pipeline + logging backend |
| User | `User=tomcat` | `USER`/`runAsUser`, `securityContext` |
| Rolling replacement | LB draining + systemctl automation | Deployment rollout strategy |

A Pod with Tomcat as PID 1 still needs to receive SIGTERM and have time to stop before SIGKILL per `terminationGracePeriodSeconds`. If the entrypoint is a shell script not using `exec` or not forwarding signals, graceful shutdown fails just like a service unit misusing `startup.sh`.

### 19.3. Avoid Two Process Supervisors

Do not let host systemd restart a Tomcat process inside a container on one path while kubelet also restarts the container on another. Clarify **who owns the lifecycle**. On a VM, it is usually systemd; on Kubernetes, it is the Pod/container controller, while host systemd only manages kubelet/container runtime.

### 19.4. JVM Memory Headroom in Containers

Even without a systemd unit in a container, the lesson on heap vs. native memory still applies. If a container memory limit is 2 GiB, setting `-Xmx=2 GiB` can cause `OOMKilled` due to Metaspace, buffers, thread stacks, and JIT. Java flags must be passed via the proper entrypoint/config rather than assuming `CATALINA_OPTS` is always used.

## 20. Staging Lab: Configuring and Verifying a Tomcat Service

**Lab restrictions:** Perform only on authorized VMs/staging using dummy WAR data. Do not run stop/reboot/restart on a production node serving traffic without a maintenance window, draining, and a rollback plan. Do not create system users or modify configs of instances you do not own.

### 20.1. Lab A — Verify Java and Tomcat Structure

Prepare values for the staging environment:

~~~text
CATALINA_HOME=/opt/tomcat/current
CATALINA_BASE=/srv/tomcat/inventory
JAVA_HOME=/usr/lib/jvm/java-17-openjdk
SERVICE=tomcat-inventory.service
CONNECTOR_HTTP=127.0.0.1:8080
~~~

These are illustrative values and may differ completely on an actual host. Before installing:

1. Verify the Java executable at `JAVA_HOME/bin/java` exists and runs.
2. Verify HOME contains `bin/catalina.sh`, `bin/bootstrap.jar`, `lib`.
3. Verify `BASE/conf` has `server.xml`/`web.xml` and `logs`/`temp`/`work` directories.
4. Verify executable bits, owner/group, and read/write permissions for the service account.
5. Verify Connector port 8080 is not in use by another service.

**PASS:** user `tomcat` can read binaries/configs and write runtime paths, with no port conflicts. Do not skip starting/testing and assume preflight passed.

### 20.2. Lab B — EnvironmentFile Without Bash

Create `/etc/tomcat/inventory.env` via an authorized file management method:

~~~text
JAVA_HOME=/usr/lib/jvm/java-17-openjdk
CATALINA_TMPDIR=/srv/tomcat/inventory/temp
CATALINA_OPTS="-Xms512m -Xmx1024m -Dapp.env=staging"
APP_ENV=staging
~~~

Write the `Type=exec`/`ExecStart=catalina.sh run` unit as in section 7. Do not use `export` or `$(...)` in this file. Set root-only file permissions, and validate with `systemd-analyze verify` and `systemctl cat`. Do not add fake database passwords to `EnvironmentFile` just to make tests easy; if credentials are needed, use a secret file/test secret store per policy.

### 20.3. Lab C — Start and Real Verification

~~~bash
sudo systemd-analyze verify /etc/systemd/system/tomcat-inventory.service
sudo systemctl daemon-reload
sudo systemctl start tomcat-inventory.service
sudo systemctl status tomcat-inventory.service --no-pager
sudo journalctl -u tomcat-inventory.service -n 60 --no-pager
~~~

Then test the readiness endpoint **provided by the application**. If `/inventory/health/ready` does not exist, replace it with an HTTP endpoint contracted to check real startup/Context state. Do not invent an endpoint in the Tomcat distribution.

**PASS:** `MainPID` is the launched JVM, port binds properly, Context/WAR is healthy, real HTTP requests succeed, and logs have the right sources.

### 20.4. Lab D — Restart to Apply New Flags

1. Record the current JVM max heap and `JAVA_HOME` of the process.
2. Edit `CATALINA_OPTS` in staging `EnvironmentFile`.
3. Restart the service via controlled procedure.
4. Inspect the new `MainPID` and flags inside the new JVM.
5. Compare status, readiness, and GC behavior.

If you only edit the env file and run `daemon-reload` without restarting, the running JVM will not change heap settings. This test intentionally demonstrates that **the process environment is captured at `exec`**, not dynamically linked to the config file.

### 20.5. Lab E — Safe Service Stop

On staging:

~~~bash
sudo systemctl stop tomcat-inventory.service
sudo systemctl is-active tomcat-inventory.service
sudo journalctl -u tomcat-inventory.service -n 50 --no-pager
~~~

Verify the main process exited, the HTTP Connector no longer accepts connections, and app executor/JDBC resources closed properly. If stop times out, use thread dumps/logs and analyze the lifecycle before raising `TimeoutStopSec`.

**PASS:** service is inactive, no stale listeners/orphaned child JVMs remain, and it can start again without port/stale PID collisions.

### 20.6. Lab F — Intentional Failure in an Isolated Environment

Pick a failure **that does not affect other hosts**, e.g., on staging point `JAVA_HOME` to a non-existent JDK directory:

1. Back up the current EnvFile.
2. In an isolated test environment with clean rollback, update the wrong path.
3. Restart the unit once and inspect the failure cause in the journal.
4. Restore EnvFile and restart.
5. Verify the service returns healthy without hitting `start-limit-hit`.

Do not induce failures by deleting shared JDKs/binaries, hijacking production ports, or trying to OOMKill the host. The goal is to prove systemd reports startup failures and the runbook can recover, not to cause a major outage.

### 20.7. Lab G — Reboots and Autostart

Only within a staging VM maintenance window:

1. Verify the unit is enabled.
2. Verify required network/mount dependencies.
3. Reboot the staging host via an authorized procedure.
4. When the host returns, verify `is-active`, logs, PID/uptime.
5. Send an HTTP readiness request and verify database integration.

If relying on a managed DB, you can intentionally start while the DB is unready in an isolated test to observe retry/backoff/readiness, without taking down another team's shared DB.

## 21. Troubleshooting from systemd to Tomcat

### 21.1. Diagnostic Tree

~~~mermaid
flowchart TD
    A[Tomcat not serving requests] --> B{systemctl is-active?}
    B -->|No| C[systemctl status and journalctl]
    C --> D{Exec/User/env error?}
    D -->|Yes| E[Fix path, permission, EnvironmentFile]
    D -->|No| F[Check JVM exit, port, OOM, startup logs]
    B -->|Yes| G{HTTP Connector binding/accepting?}
    G -->|No| H[server.xml, port, TLS, firewall, Connector logs]
    G -->|Yes| I{App Context ready?}
    I -->|No| J[WAR, ServletListener, JNDI, DB, classloader]
    I -->|Yes| K[Proxy/LB, auth, dependency, endpoint errors]
~~~

Choose branches based on concrete evidence. An HTTP 502 at Nginx can stem from an upstream port mismatch or missing healthy backend, not an inactive unit. An active unit can still return 404 for all `/inventory` requests because the Context failed.

### 21.2. systemd Status and Journal Codes

Common failure patterns:

| Symptom | Possible cause | Checks |
|---|---|---|
| `Failed at step EXEC` | Invalid `ExecStart` path/permission/binary/shebang | `namei`, file permissions, shebang, journal |
| `Failed at step USER` | Missing `User=` or account issue | `getent passwd`, user/group policy |
| `Failed at step CHDIR` | `WorkingDirectory` missing/inaccessible | `ls`/`namei`/mounts, service account |
| `EnvironmentFile missing` | Mandatory file missing or invalid permissions/parse | unit property, file path, journal |
| `Port 8080 in use` | Duplicate Tomcat/another service | `ss`, process list, Connector config |
| `Process exits 1` | JVM/Bootstrap/Context fatal error | startup stack trace, Catalina logs |
| `Start request repeated too quickly` | Start limit exceeded due to restart loop | Result, `RestartSec`, underlying exception |
| `Stop timeout` | App shutdown hooks/threads unfinished | thread dump, task ownership, `TimeoutStopSec` |
| Unit active but endpoint 404 | Context undeployed or wrong mapping | Context state, `webapps`, deployment logs |
| Unit active but 502 via proxy | LB/upstream mismatch or app unavailable | proxy logs, local curl, readiness |
| `OOMKilled`/restarts | Cgroup/system memory, heap/native headroom | journal/kernel metrics, `MemoryMax`, JVM flags |

Specific systemd codes like `203/EXEC` or `217/USER` are helpful, but cross-check actual status/journal; do not conclude from a number alone because secondary causes still need inspection.

### 21.3. Layered Investigation Procedure

1. **Unit parse:** `systemd-analyze verify`, `systemctl cat`, `systemctl show ExecStart/User/EnvironmentFiles`.
2. **OS access:** user/group, file modes, parent directory traversal, SELinux/AppArmor denials.
3. **Launch:** JDK binary, `CATALINA_HOME`/`BASE`, and `setenv.sh` precedence.
4. **JVM:** heap/native/threads, OOM/fatal exits, effective flags, Java version.
5. **Tomcat:** `server.xml`, Connector, JULI logs, Context deployment, classloader/JNDI.
6. **Application:** Servlet/Filter/Listener init, WAR version, database/auth dependencies.
7. **Traffic:** local readiness, reverse proxy target, forwarded headers, TLS/cookies.

Do not skip layers 1–3 and edit application code when the JVM never actually started.

### 21.4. Inspect the Runtime Process Instead of Trusting the Operator's Shell

An engineer running `java -version` may see JDK 21, while the systemd service picks up `JRE_HOME` from `setenv.sh` and launches JDK 17. Measure:

~~~bash
systemctl show tomcat-inventory.service -p MainPID -p ExecStart
# Replace ACTUAL_PID with MainPID obtained from systemctl.
readlink -f /proc/ACTUAL_PID/exe
ps -o pid,ppid,rss,etime,args -p ACTUAL_PID
~~~

`ps args` can reveal JVM flags/paths/secrets; use only in terminals or protected outputs. Do not include raw `ps` output in public reports. Some container/`procfs` `hidepid` policies restrict access and require appropriate techniques.

### 21.5. Service Starts Then Exits Immediately

Possible causes:

- Using `catalina.sh start` under `Type=simple`; parent script exits immediately, child JVM not tracked as expected.
- Wrong `JAVA_HOME`, missing JDK, or missing executable permission.
- `CATALINA_BASE/conf/server.xml` missing or invalid.
- Connector bind error, port conflict.
- Native library/Java classloader error during bootstrap.
- Unsupported JVM options after a JDK upgrade, e.g. old GC logging flags.

Fix the foreground/lifecycle mechanism or corresponding root cause; do not add `sleep 30` to "keep the service alive".

### 21.6. Permission Denied on work/logs/temp

Read the exact path in the exception, verify service `User`/`Group`, traverse permissions on every parent directory, and `ProtectSystem`/`ReadWritePaths` if enabled. With SELinux/AppArmor, inspect MAC audit logs. Never `chmod -R 777` to test; that widens risk and masks real ownership errors.

If Tomcat attempts to unpack a WAR into `webapps` under a read-only policy, adopt a managed exploded-app deployment or deliberately scoped write access rather than disabling all unit hardening.

### 21.7. NoClassDefFoundError After Upgrading Tomcat

Tomcat 10.1 uses `jakarta.servlet.*`, whereas an older WAR may still depend on `javax.servlet.*`. systemd starts cleanly and the Connector becomes active, yet the Context fails. Check WAR namespace, dependency tree, classloaders, and framework compatibility; do not raise `RestartSec` to cure class mismatches.

### 21.8. Logs Missing from the Journal

Tomcat's JULI file handler may be writing to `BASE/logs` instead of stdout, or application Logback/SLF4J may use a separate appender. Read `logging.properties`/application logging config to trace the pipeline; `StandardOutput=journal` does not force-redirect every Java logging implementation.

### 21.9. EnvironmentFile Updated but Flags Unchanged

Possible causes:

- Forgot to restart after editing the env file.
- Edited a file not referenced by the unit.
- `setenv.sh` overwrote the values.
- Another drop-in `EnvironmentFile` appeared later.
- `JAVA_HOME`/`JRE_HOME` precedence differed from expectations.
- Duplicate/overridden JVM flags.
- The service process still has the old PID because `reload` was run instead of `restart`.

Check `systemctl cat`/`show` and JVM `VM.command_line`/`flags` per permissions rather than inferring from EnvFile text.

## 22. Production Change and Rollback Procedure

### 22.1. Pre-Change Checklist

- Record SHA/digest of Tomcat binary and WAR artifacts.
- Record systemd version, Java version, current service unit, and drop-ins.
- Snapshot files: `/etc/tomcat/inventory.env`, `BASE/conf`, unit file.
- Record `MainPID`, heap/GC/RSS, HTTP p95/p99, 5xx, active sessions.
- Confirm remaining nodes have capacity if removing one Tomcat from the LB.
- Schedule node-by-node rollout during an appropriate traffic window.
- Verify service account/permissions against the upcoming configuration.
- Prepare exact rollback paths for unit/env/Tomcat binary/WAR.

### 22.2. Single-Node Rollout

~~~text
Backup config + artifact
  -> Validate unit/paths/options
  -> Drain node from LB
  -> Stop service via proper unit
  -> Apply versioned config/WAR changes
  -> daemon-reload if unit/drop-in changed
  -> Start service
  -> Verify process and app readiness
  -> Observe p95/p99, errors, memory and logs
  -> Rejoin LB
  -> Repeat on next node
~~~

Depending on the system, stopping before deploy may be skipped with immutable replacement; here we describe service-managed VM rollouts. Do not let multiple workers deploy into the same writable directory concurrently without locking/atomic replacement.

### 22.3. Rollback

If a change causes errors:

1. Halt rollout to healthy remaining nodes.
2. Remove the broken node from the LB, preserving logs and version info.
3. Restore the previous unit/drop-in/env/BASE config and Tomcat/WAR artifacts.
4. Run `daemon-reload` if the unit changed, then start the new process.
5. Check readiness, classloading/session compatibility, and database migration implications.
6. Re-add the node once SLOs stabilize.

**Rolling back a WAR does not always roll back the database schema.** If a migration is incompatible, a separate plan is needed. Java session serialization between WAR versions may also not be backward-compatible; during rollback, test sessions created by the new version.

### 22.4. Do Not Restart the Entire Cluster with systemctl at Once

With multiple nodes, simultaneous restarts cause availability loss and can trigger login/session loss, DB connection storms, or thundering herds as caches warm up. Coordinate LB draining, warm-up, stateful session policies, and capacity budgets; a single unit working alone does not prove a fleet-wide restart is safe.

## 23. Case Studies: Same Tomcat Symptom, Different Operational Causes

The examples below are **hypothetical scenarios for practicing investigation methodology**, not incident reports from a real system. The key is linking symptoms to evidence across systemd, JVM, Tomcat, and application layers.

### 23.1. Case A — systemctl status Shows Inactive After startup.sh

An operations team creates a unit:

~~~ini
[Service]
Type=simple
ExecStart=/opt/tomcat/current/bin/startup.sh
Restart=always
~~~

`startup.sh` launches the JVM in the background and exits. systemd sees the `ExecStart` process terminate unexpectedly, marking the service inactive/restarting continuously or cleaning up child processes per cgroup policy.

**Fix:** use `catalina.sh run` with `Type=exec` (or `simple` on older systemd), avoiding unnecessary PID files. Verify `MainPID` is Java, SIGTERM shutdown works, and the port is released on stop. Do not add `RemainAfterExit=yes` to mask lost process ownership.

### 23.2. Case B — JAVA_HOME Points Correctly, Yet Tomcat Runs Another JDK

`EnvironmentFile` has `JAVA_HOME=/opt/jdk-17`, but `BASE/bin/setenv.sh` contains `JRE_HOME=/opt/jdk-11`. On startup, `catalina.sh` prioritizes `JRE_HOME` and the JVM runs Java 11; a WAR compiled for Java 17 bytecode hits `UnsupportedClassVersionError`.

**Evidence:** `/proc/MainPID/exe` and JVM version differ from the operator's `java -version`; journal/stack trace shows a class major version error.

**Fix:** standardize the JDK source, remove the unwanted `JRE_HOME`, verify precedence, and restart. Never run the entire server as root to fix a Java version error.

### 23.3. Case C — EnvFile Contains export and Fails to Load Flags

An operator places the following in `EnvironmentFile`:

~~~sh
export CATALINA_OPTS="-Xmx1024m -Dapp.env=staging"
~~~

This is shell syntax, not a standard `EnvironmentFile` assignment. The service may fail to parse or miss variables as intended. Tomcat then runs with default heap and hits memory pressure.

**Fix:** change to `CATALINA_OPTS="..."`, maintain appropriate file ownership/permissions, restart, and inspect real JVM flags. Do not merely read the text file and assume the JVM received `-Xmx`.

### 23.4. Case D — Permission Denied When Compiling JSP

The Tomcat service runs as user `tomcat`, with readable configs and WAR, but `BASE/work` is owned by `root` and not writable. Static HTTP endpoints return 200, while the first JSP request triggers a file compilation/work dir error.

**Evidence:** journal/JULI reports `Permission denied` on `BASE/work`; `systemctl` is active; CPU is normal.

**Fix:** grant minimal write permission specifically to the `work` directory; check `ProtectSystem`/`ReadWritePaths`/SELinux; never `chmod 777` the whole Tomcat tree. Keep base binaries/configs read-only as required.

### 23.5. Case E — Unit Active, WAR Init Fails Due to Missing JNDI

The JVM starts, the HTTP Connector accepts requests, and `systemctl` reports active. `ServletContextListener` fails initializing the `DataSource` because `CATALINA_BASE/conf/context.xml` differs from the one used when run manually.

**Evidence:** `curl /inventory/health/ready` returns 404/503; context startup log shows `NamingException`; `MainPID` remains alive.

**Fix:** inspect the actual BASE, JNDI resource name, JDBC driver classloader, and app config; add Context-aware readiness checks. Do not keep looping restarts while the Resource config remains broken.

### 23.6. Case F — Restart Storm Caused by Duplicate HTTP Port

An admin ran Tomcat manually on 8080 and the systemd unit also attempts to bind 8080. `catalina.sh run` fails, `Restart=on-failure` retries every few seconds, generating log spam.

**Evidence:** `ss` shows an unfamiliar PID listening, Connector logs contain `BindException`, and service result shows failure/`start-limit-hit`.

**Fix:** identify the legitimate owner of the Tomcat process, stop the stray process per permissions and runbook without killing random Java PIDs. Once the port conflict is cleared, start the right unit and verify no second auto-start mechanism exists.

### 23.7. Case G — Increasing -Xmx Causes Earlier OOMKilled

A VM has `MemoryMax=2G` on the unit, and `-Xmx` is raised from `1G` to `1900m`. Under load, the JVM needs Metaspace, direct buffers, thread stacks, and GC/JIT native memory, exceeding the cgroup limit; the process receives SIGKILL and systemd restarts it.

**Evidence:** JVM heap used never reached `1900m`, yet cgroup `memory.current`/peak approached 2G and kernel/cgroup OOM events occurred. Absence of a Java OOME dump is expected.

**Fix:** build a combined native/heap budget, lower `-Xmx` or increase the memory quota after capacity review, and control concurrency/buffers. Do not rely solely on `ExitOnOutOfMemoryError`, since kernel OOMKill can strike before a Java exception.

### 23.8. Case H — App Logs Missing from Journal After Enabling JULI FileHandler

An operator sees only a few Catalina bootstrap lines in `journalctl`, while request errors appear in `BASE/logs/localhost.*.log` because JULI is writing to files.

**Fix:** check `logging.properties` and app logging appenders; define a standard pipeline, retention, and central collector. Do not assume there are no exceptions merely because the journal lacks Context logs.

### 23.9. Case I — Proxy Returns 502 Despite Tomcat Being Active

The systemd unit runs and Tomcat listens on `127.0.0.1:8081`, but Nginx upstream keeps sending to `127.0.0.1:8080`. 502s climb while `systemctl status` stays green.

**Evidence:** `ss` shows port 8081, local `curl` to 8081 succeeds, and proxy error logs show `connect refused` to 8080.

**Fix:** align Connector/`server.xml` with LB upstream, deploying changes under the same transaction/rollout plan; do not tweak JVM heap or `chmod` files. If the proxy is on a different host, `127.0.0.1` on the proxy **does not** point to the Tomcat host.

### 23.10. Case J — ProtectSystem=strict Blocks WAR Unpacking

Security hardening enables `ProtectSystem=strict` with only `ReadWritePaths=logs/work/temp`, yet Host `unpackWARs=true` still needs to write into `webapps`. The WAR is not deployed even though the service starts.

**Fix:** deploy an exploded read-only artifact or provision a specific writable area per ownership policy and pipeline. Do not strip all hardening when only one path needs attention. Test the exact production deployment style rather than only a code-registered Servlet.

### 23.11. Case K — Service Restart Drops Active Sessions

A Tomcat node stores `HttpSession` only in local JVM memory without replication/persistence. An admin restarts the node to apply a new environment, logging users out or emptying shopping carts.

**Fix:** understand stateful session strategy before restarting; across multiple nodes, drain and shift traffic, keeping in mind sticky sessions alone do not guarantee failover. Tomcat session replication, an external session store, or DB-backed business state may be needed depending on RPO/RTO.

### 23.12. Case L — systemctl reload Used Instead of Restart When Changing GC

An operations team edits `CATALINA_OPTS`, runs `systemctl daemon-reload` or `reload`, sees no errors, and assumes the JVM picked up the new GC flags. `MainPID` did not change, and the JVM keeps its old startup options.

**Fix:** perform a controlled restart, then verify `MainPID`, JVM flags, and metrics afterward. `daemon-reload` only reloads definitions; it does not rerun `catalina.sh` or the JVM.

## 24. Misconceptions to Avoid

**"systemctl active means the app is serving healthily."** No. You need a readiness endpoint for the actual Context plus dependency checks.

**"Type=forking is better than Type=simple for every server."** No. Foreground `catalina.sh run` usually fits `simple`/`exec`; forking requires corresponding launcher/PID tracking.

**"startup.sh and catalina.sh run are equivalent under systemd."** No. `startup.sh` forks/backgrounds; `run` keeps the process in the foreground via `exec`.

**"Type=exec waits for WAR startup to complete."** No. It verifies the executable was invoked, not that `ServletContextListener` and endpoints are ready.

**"A systemd unit is a Bash script so export, $VAR, and > redirection work arbitrarily."** No. `Environment`/`ExecStart` have their own parsers; invoke a shell only when explicitly intended.

**"EnvironmentFile executes $(cat secret)."** No. It reads assignments, not shell commands.

**"EnvironmentFile= with a leading - is safe for all configs."** No. The `-` suppresses missing-file errors; mandatory configs should fail clearly.

**"JAVA_HOME in the operator's shell determines the systemd service's JDK."** No. The service has its own environment, and `setenv.sh` and `JRE_HOME` precedence can alter it.

**"JAVA_OPTS is the default place to set heap."** Not according to Tomcat `RUNNING.txt`; server memory limits belong in `CATALINA_OPTS`.

**"setenv.sh and EnvironmentFile are equivalent."** No. One is sourced by a shell; the other is parsed by systemd.

**"Editing the env file updates the running process automatically."** No. A restart is required for the JVM to receive new startup flags.

**"systemctl daemon-reload restarts Tomcat."** No. `daemon-reload` reloads unit definitions without restarting processes.

**"systemctl reload is equivalent to reloading server.xml and JVM flags."** No. It depends on `ExecReload` and app semantics; a restart is normally required.

**"With systemd, you must always create CATALINA_PID."** No. `PIDFile` applies to the forking model and is unnecessary for foreground `run`.

**"ExecStop=catalina.sh stop is always safe."** Not if the shutdown port is disabled, the launcher uses another PID, or it does not wait for graceful completion.

**"SIGKILL closes Tomcat quickly and cleanly."** No. It skips shutdown hooks and resource cleanup.

**"Restart=always fixes broken configs automatically."** No. It can trigger a restart storm or `start-limit-hit`.

**"MemoryMax=1G and -Xmx=1G is a sensible default configuration."** No. The JVM needs additional native memory beyond Java heap.

**"Increasing LimitNOFILE guarantees the server handles every connection."** No. CPU, memory, `maxThreads`/`maxConnections`, accept backlog, and backend resources still impose limits.

**"Increasing maxThreads always increases throughput."** No. It can raise thread stack usage, DB wait time, and heap pressure.

**"ProtectSystem=strict does not affect Tomcat."** It can block writes to `work`/`temp`/`logs`/`webapps` or the application.

**"Making all files in CATALINA_HOME and BASE tomcat-owned is more convenient."** That reduces security by allowing the process to alter binaries/configs.

**"Port 8080 open proves /inventory is healthy."** No. The Connector can be active while the WAR Context failed.

**"Network-online.target guarantees DB/cloud APIs are ready."** No. It does not replace dependency readiness/retries.

**"journald automatically captures all JULI/access logs."** No; logging handlers/Valves may write separate files.

**"EnvironmentFile chmod 0600 means secrets cannot leak via the process."** No. Env values enter the process environment and diagnostic surfaces.

**"No hardening is needed because Tomcat sits behind Nginx."** No. Service user, filesystem, management ports, and secret access remain independent requirements.

**"One Tomcat with systemd is HA."** No. systemd monitors one process; HA requires multiple nodes, LBs, and session/business state strategies.

**"Tomcat in Kubernetes must also run systemd."** No. The orchestrator manages container lifecycles; running two supervisors adds complexity.

**"A unit file can be copied verbatim from one host to another."** You must verify systemd/JDK versions, filesystems, SELinux/AppArmor, ports, Java flags, and application topology.

## 25. Production Deployment and Operations Checklist

### 25.1. Service Ownership and Filesystem

- [ ] Clearly identify service name, Tomcat/JDK versions, host/VM, and owning team.
- [ ] Tomcat account is non-root with appropriate group/permissions.
- [ ] Do not run the Servlet container under an account with interactive login/sudo.
- [ ] `CATALINA_HOME` and `CATALINA_BASE` point to exact absolute paths.
- [ ] Binaries/HOME are root/deploy-owned; Tomcat only has read/execute access.
- [ ] `BASE/conf` and `webapps` are managed through a reviewed deployment pipeline.
- [ ] Logs, temp, work, and upload paths have minimal required write permissions.
- [ ] `BASE/conf/server.xml`, `web.xml`, and required files are fully provisioned.
- [ ] Parent directory permissions, SELinux/AppArmor labels, and mount options verified.
- [ ] No file mode 777 or credentials in world-readable files.

### 25.2. Unit File and Launcher

- [ ] `Type=exec` or `simple` matches systemd version; no improper `Type=forking`.
- [ ] `ExecStart` runs `catalina.sh run` (foreground), not `startup.sh` under the wrong type.
- [ ] systemd tracks `MainPID` as the Java process without leaving unmanaged child JVMs.
- [ ] Omit `PIDFile`/`CATALINA_PID` when unnecessary for a foreground process.
- [ ] `WorkingDirectory`, `User`, `Group`, and `UMask` verified.
- [ ] `After`/`Wants`/`Requires` used strictly per accurate dependency semantics.
- [ ] `Restart`/`RestartSec`/`StartLimit` configured with alerts for restart loops.
- [ ] `TimeoutStopSec` and SIGTERM are sufficient for graceful shutdown with a timeout plan.
- [ ] `StandardOutput`/`Error`, JULI logging, and access logs have clear pipelines/retention.
- [ ] Unit passed `systemd-analyze verify` and `systemctl cat`.
- [ ] Drop-ins do not unintentionally override `ExecStart`/`EnvironmentFile`.

### 25.3. Environment Variables and JVM

- [ ] Real `JAVA_HOME`/`JRE_HOME` and `MainPID`'s JVM binary verified.
- [ ] `CATALINA_OPTS` holds server JVM flags; `JAVA_OPTS` has no unreasonable heap sizes.
- [ ] `EnvironmentFile` uses `NAME=VALUE`, no `export`/`$()`/Bash syntax.
- [ ] Mandatory config files do not use `EnvironmentFile=-` to hide missing files.
- [ ] Clear precedence rules exist across unit `Environment`, `EnvironmentFile`, and `setenv.sh`.
- [ ] `CATALINA_HOME`/`BASE` are not set solely inside `setenv.sh`.
- [ ] Startup JVM flags checked via command line/JVM diagnostics, not just config files.
- [ ] Heap/native/direct/thread memory headroom fits within host/cgroup limits.
- [ ] `CATALINA_TMPDIR`, GC logs, and heap dumps have reasonable paths/permissions/quotas.
- [ ] Avoid placing secrets in environment/unit/command line when safer credential files are available.
- [ ] Follow a restart/canary procedure when changing JVM flags rather than just `daemon-reload`.

### 25.4. Application and Network Readiness

- [ ] Connector address/port/TLS config is valid and does not collide with another process.
- [ ] `systemctl active` verified alongside the application's own readiness endpoint.
- [ ] `ServletContextListener`, JNDI, WAR deployment, and classloading start without errors.
- [ ] Proxy/LB upstream matches Connector port, Host/Scheme, and forwarded header policy.
- [ ] Management/JMX/shutdown interfaces are not publicly exposed.
- [ ] App has bounded connection/DB retries so transient dependencies don't cause restart storms.
- [ ] Readiness avoids heavy queries and liveness avoids hard DB dependency.
- [ ] Rolling restarts use LB draining, spare capacity, and a session state strategy.
- [ ] Deployment versioning/rollback accounts for session schema and DB migrations.

### 25.5. Security and Monitoring

- [ ] Unit files/root configs are editable only by authorized admin groups.
- [ ] Service account cannot alter Tomcat binaries or private keys beyond necessity.
- [ ] `PrivateTmp`/`ProtectSystem`/`ReadWritePaths` tested with JSPs, uploads, and WAR unpacking.
- [ ] Firewalls/security groups restrict HTTP/JMX/cluster/management ports.
- [ ] Logs have rotation/retention and do not print API tokens/`JSESSIONID`/passwords.
- [ ] Alerts configured for systemd restart/failure rate, `MainPID`/uptime, and journald errors.
- [ ] Alerts configured for JVM heap/GC/RSS/cgroup, Tomcat threads/requests/sessions, and app SLIs.
- [ ] Owner/runbooks exist for outages, OOMKilled, StartLimit, and Context deploy failures.
- [ ] Backup/rollback evidence exists for env, unit, Tomcat version, and WAR.
- [ ] Startup/stop/reboot tested on staging before broad rollout.

### 25.6. Quick Post-Change Verification Flow

~~~text
1. systemd-analyze verify       -> Unit syntax and dependencies
2. systemctl daemon-reload      -> Only when unit/drop-in changed
3. systemctl start/restart      -> New JVM process picks up options
4. systemctl show MainPID       -> Right process is being tracked
5. journalctl + JULI logs       -> No fatal startup errors
6. ss / curl readiness         -> Real Connector and Context work
7. JVM flags / heap / GC        -> Correct runtime config
8. LB + SLI                    -> Real traffic recovers, p95/5xx stable
9. Rollback prepared           -> Recovery path ready on regression
~~~

This checklist organizes verification; **it does not mean any production system can be started/restarted without change approval**. Only authorized personnel following the proper maintenance process may act.

## 26. Official References

- [Apache Tomcat 10.1 — RUNNING.txt](https://tomcat.apache.org/tomcat-10.1-doc/RUNNING.txt): Java minimum, `CATALINA_HOME`/`BASE`, `JAVA_HOME`/`JRE_HOME`, `CATALINA_OPTS`/`JAVA_OPTS`, `setenv.sh`, and running Catalina.
- [Apache Tomcat 10.1 — Introduction](https://tomcat.apache.org/tomcat-10.1-doc/introduction.html): directory layout, HOME vs. BASE distinction, and instance config requirements.
- [Apache Tomcat 10.1 — Configuration Reference](https://tomcat.apache.org/tomcat-10.1-doc/config/index.html): Server, Service, Engine, Host, Context, and deployment configuration.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): Connector ports, connections, threads, timeouts, limits, and TLS.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): docBase, Context lifecycle, resources, antiResourceLocking, and deployment.
- [Apache Tomcat 10.1 — Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): appBase, autoDeploy, deployOnStartup, and unpackWARs.
- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI handlers, `logging.properties`, stdout/stderr, and file logs.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): permissions, management, and container hardening.
- [Apache Tomcat 10.1 — JNDI Resources](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): Tomcat naming resources and connection pool integration.
- [systemd.service manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): Type, ExecStart, restart/stop policies, timeouts, failure semantics.
- [systemd.exec manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): Environment, EnvironmentFile, WorkingDirectory, User/Group, file descriptors, and sandboxing.
- [systemd.unit manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html): unit sections, dependencies, drop-ins, specifiers, and `[Install]` semantics.
- [systemd.kill manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html): KillSignal, KillMode, FinalKillSignal, and shutdown behavior.
- [systemd.resource-control manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html): MemoryMax, CPUQuota/CPUWeight, and TasksMax.
- [systemd.systemctl manual](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): start/stop/restart/enable/show/cat/reset-failed/daemon-reload.
- [systemd.journalctl manual](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): querying logs by unit, time window, and realtime follow.
- [systemd-analyze manual](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html): verifying unit files and analyzing startup.
- [systemd.exec — Credentials](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#Credentials): ways to load credential files instead of placing secrets directly in environment variables.
- [Java 17 — java command manual](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): JVM startup flags, heap sizing, and runtime options.
- [OpenJDK — jcmd diagnostic command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): checking JVM command line, flags, GC, and controlled diagnostics.

Freedesktop docs on the `latest` branch may describe directives newer than your distro's systemd version; do not copy an option supported only in newer releases onto older Linux hosts assuming identical semantics. Examples illustrate Tomcat 10.1 and Java 17; deploying Tomcat 9/11 or other JDKs requires checking corresponding namespaces, JVM flags, startup scripts, and service permissions/managers.

**Conclusion:** systemd operates Tomcat reliably when it **owns the real main JVM process**, builds a consistent startup environment, enforces appropriate permissions, and provides observable stop/restart procedures. On a Linux host, the reference approach is `Type=exec` (or `simple`) with `catalina.sh run`, `CATALINA_HOME` for binaries, `CATALINA_BASE` per instance, `EnvironmentFile` as a controlled configuration source, `CATALINA_OPTS` for server JVM flags, logging via journald/JULI, and bounded restart policies. When deploying, measure both process state and real WAR/Servlet readiness, protect secrets, avoid restart storms, calculate heap/native budgets, use LB draining for active nodes, and always prepare a rollback. systemd manages **the lifecycle of the JVM**; it does not replace application health checks, database resilience, TLS/proxy configuration, or multi-node Tomcat HA strategies.
