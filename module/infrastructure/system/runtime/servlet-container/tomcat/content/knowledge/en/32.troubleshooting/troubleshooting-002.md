# Tomcat Fails to Start Due to Java, Configuration, or Access Permissions

Apache Tomcat can fail to start after upgrading the JDK, editing `server.xml`, deploying a new WAR, or switching an instance to a service account lacking file access. External symptoms look nearly identical: `systemctl start tomcat` fails, a Pod enters a restart loop, the reverse proxy returns HTTP 502/503, or port 8080 is not listening. However, **the root cause may lie in the JVM, launcher script, Catalina configuration, Connector, TLS keystore, filesystem permissions, OS security policy, or a single web application**. Fixing it properly requires identifying which stage Tomcat reached before changing anything.

This lesson belongs to the **Troubleshooting** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module: learning Tomcat architecture and operations as a servlet container for Java web applications, covering connectors, classloaders, WARs, JNDI, TLS, logging, monitoring, and production troubleshooting. Examples primarily target **Tomcat 11 / Java 17 and later on Linux**, while calling out differences for Tomcat 9, 10.1, Windows Service, Docker, and Kubernetes. Every restart, permission change, configuration edit, or version change in this lesson must be tested in staging or a maintenance window under your environment's change control process.

**Safety principle:** never resolve startup failures by running `chmod -R 777`, running Tomcat as `root`, disabling TLS verification, wiping all of `work/temp/logs`, or exposing AJP/JMX/Manager to the Internet. First capture **evidence and current state**, keep a known-good configuration and artifact backup, and fix one verified root cause at a time.

## 1. Defining “Tomcat Fails to Start” Accurately

The same phrase can describe six distinct states:

| State | Symptom | What may actually be broken |
|---|---|---|
| **S0 — Launcher fails to run** | `Permission denied`, `No such file`, Java command not found | Script, shell, paths, `JAVA_HOME`, OS policy |
| **S1 — JVM launches but exits early** | `Unrecognized VM option`, version mismatch, bootstrap failure | JDK/JRE, JVM flags, classpath, native libraries |
| **S2 — Catalina fails to load config** | XML parse error, `LifecycleException`, missing class/resource | `server.xml`, `context.xml`, `catalina.properties`, component config |
| **S3 — Container starts partially** | One Connector fails to bind, HTTPS/AJP fails, one Service/Host unready | Port, address, TLS keystore, permissions, AJP |
| **S4 — Tomcat is alive but WAR fails** | Port 8080 open, `GET /` returns 200/404 while `/shop` returns 404/500 | Context deployment, Servlet/Jakarta API, JNDI, Spring bootstrap |
| **S5 — Tomcat/app ready but proxy reports down** | Direct backend `curl` works, public LB returns 502/503 | Health check, routing, firewall, hostname, TLS/proxy headers |

Do not lump S4 or S5 into “Tomcat is not running.” If a Connector still serves other WARs, diagnose that Context/app separately. If systemd reports `active (running)`, that only means the process exists; the application may not be ready. Conversely, a failed `curl localhost:8080` does not prove the JVM is down: the Connector may bind a different address, serve HTTPS only, or mount a context path other than `/`.

### Decision Tree

~~~mermaid
flowchart TD
    A["User reports Tomcat failed to start"] --> B{"Is the JVM/Tomcat PID still running?"}
    B -- "No" --> C["Check launcher, Java, stderr, service exit code"]
    B -- "Yes" --> D{"Is the expected Connector LISTENING?"}
    C --> E{"Did the JVM pass bootstrap?"}
    E -- "No" --> F["JAVA_HOME, version, JVM flags, script permissions"]
    E -- "Yes, then exited" --> G["Catalina logs, XML, TLS/AJP, bind, filesystem"]
    D -- "No" --> H["Port/address/bind/TLS/AJP/connector lifecycle"]
    D -- "Yes" --> I{"Does backend HTTP/HTTPS return right response?"}
    I -- "No" --> J["Context/WAR/Servlet, Host routing, security, JNDI"]
    I -- "Yes" --> K["LB readiness, Host/SNI, proxy, network"]
    G --> L["Fix one cause, configtest, staging, rollout"]
    F --> L
    H --> L
    J --> L
    K --> L
~~~

## 2. First 10-Minute Triage Workflow: Preserve Evidence

When an outage hits, prioritize observation over immediate edits:

1. **Confirm scope:** a single Tomcat instance, the entire pool, one Context, or behind a reverse proxy? Record the UTC timestamp and recent release/config changes.
2. **Check process and exit code:** does systemd/container/Kubernetes report `failed`, `OOMKilled`, exit 1, exit 137, or still running?
3. **Locate the right log sources:** JVM `stdout/stderr`, JULI `catalina.*.log`, systemd journal, Docker/Kubernetes runtime logs, service wrapper, or Windows Event Viewer.
4. **Find the first startup-related exception:** `Caused by`, `SEVERE`, `ERROR`, `LifecycleException`, `BindException`—not just the final “Server startup failed” line.
5. **Cross-check Java/Tomcat/OS/container image and latest configuration.**
6. **Inspect port/health state separately:** is the PID alive? Which ports are in `LISTEN`? Which Context failed?
7. **Record permissions, mounts, and disk state:** process user, owner/mode, read-only FS, quotas, SELinux/AppArmor.
8. **Check rollback safety:** which WAR/config is known good, and were DB schemas or session formats altered?
9. **Change only one variable:** e.g. a wrong `JAVA_HOME`, one bad XML attribute, or an unreadable keystore file.
10. **Verify thoroughly post-fix:** startup logs, `LISTEN` ports, readiness, test requests, TLS, and logs/metrics; document root cause and impact.

Avoid restarting repeatedly before saving logs from the first failure. Automatic restart loops can push the original logs out of retention, hide the initial exception, or spike DB load. With `CrashLoopBackOff`, inspect both `kubectl logs --previous` and `kubectl describe pod` while data remains available.

## 3. Finding the Right Log Source Without Missing Early Failures

| Environment | Read first | Notes |
|---|---|---|
| Tomcat foreground (Linux) | Terminal/stderr of `catalina.sh run` | Errors before JULI initialization may appear only on stderr |
| Tomcat via `startup.sh` | `$CATALINA_BASE/logs/catalina.out` **if launcher redirects it** | Not identical to `catalina.YYYY-MM-DD.log` |
| JULI container logs | `$CATALINA_BASE/logs/catalina.*.log`, `localhost.*.log` | Files may not be created at all if permissions fail |
| systemd | `journalctl -u <service>`, `systemctl status` | Unit/service name varies by installation |
| Docker | `docker logs --timestamps <container>` | Shows only streams captured by the logging driver |
| Kubernetes | `kubectl logs`, `--previous`, `kubectl describe pod` | Target the right container in the Pod; old logs may rotate |
| Windows Service | Windows Event Viewer, Procrun/Commons Daemon logs, configured stdout/stderr | Service Java path can differ from interactive shells |
| Reverse proxy | NGINX/HAProxy/cloud LB logs and backend health | 502/503 at the proxy is not always a Catalina error |

### Read-Only Linux Command Set

~~~bash
# Example unit tomcat-shop: adjust for your system.
sudo systemctl status tomcat-shop --no-pager --full
sudo journalctl -u tomcat-shop --since "20 minutes ago" --no-pager

# Identify running Java/Tomcat process and JVM flags (watch for secrets in args).
ps -eo pid,ppid,user,stat,etime,args | grep '[o]rg.apache.catalina.startup.Bootstrap'

# Listening ports and owning processes where permitted.
sudo ss -lntp

# Read-only: tail the log if the file exists and user can read it.
tail -n 150 "$CATALINA_BASE/logs/catalina.out"
~~~

These are **diagnostic commands**, not scripts to run blindly on production. `ps ... args` and logs can expose passwords or JMX options if secrets were passed on the command line, so never paste raw output into public tickets. If `catalina.out` does not exist, the **launcher may use foreground/journald output** rather than a logging failure.

### Docker/Kubernetes

~~~bash
# Docker: read-only status and log inspection.
docker ps -a --filter name=tomcat-shop
docker logs --timestamps --tail 200 tomcat-shop
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' tomcat-shop

# Kubernetes (example namespace/pod/container).
kubectl -n shop-staging describe pod shop-tomcat-abc123
kubectl -n shop-staging logs shop-tomcat-abc123 -c tomcat --timestamps --tail=200
kubectl -n shop-staging logs shop-tomcat-abc123 -c tomcat --previous --tail=200
~~~

If the Pod never created the container due to image pull or volume mount errors, `kubectl logs` will be empty—read `describe pod` and Events instead. If the container started and exited before ConsoleHandler/JULI initialized, `stderr`/runtime logs are the primary source.

## 4. Java and Tomcat: Check Versions First

**Tomcat 11 requires Java 17 or newer.** Common release lines:

| Tomcat | Minimum Java (by branch) | Servlet namespace |
|---|---|---|
| 9.x | Java 8 | `javax.servlet.*` |
| 10.1.x | Java 11 | `jakarta.servlet.*` |
| 11.0.x | Java 17 | `jakarta.servlet.*` |

Running Tomcat 11 on Java 11 triggers `UnsupportedClassVersionError` or other launcher failures. Downgrading Java to “match an old library” is not a fix for Tomcat 11. Choose a **supported Tomcat/JDK pairing**, and verify the application WAR and its dependencies too.

### Verify Using Tomcat's Actual Launch Environment

~~~bash
echo "JAVA_HOME=$JAVA_HOME"
echo "JRE_HOME=$JRE_HOME"
command -v java
java -version
"$CATALINA_HOME/bin/version.sh"
~~~

These commands reflect **your current shell**. systemd, Docker, Windows Service, or `sudo -u tomcat` may have a different `JAVA_HOME`, `JRE_HOME`, or `PATH`. `version.sh` runs under your current environment and does not prove the production unit uses that same JVM. When failures occur only under the service, inspect service environment variables safely (without printing secrets), `EnvironmentFile` settings, image digests, and runtime startup logs.

### Distinguishing `JAVA_HOME`, `JRE_HOME`, and `PATH`

- `JAVA_HOME` should point to the **root directory of an appropriate JDK**, such as `/opt/jdks/jdk-21`—not to `/bin/java`.
- `JRE_HOME` may be used by Tomcat launchers when set; inspect startup scripts and which variable takes precedence.
- Interactive shell `PATH` may point to Java 21 while the Tomcat service still runs Java 11.
- `JAVA_OPTS`, `CATALINA_OPTS`, `JAVA_TOOL_OPTIONS`, and `JDK_JAVA_OPTIONS` can inject JVM flags implicitly; verify their sources and scopes before editing.
- Avoid mixing multiple JDK/JRE libraries or native libraries into `CLASSPATH` or `LD_LIBRARY_PATH` as a temporary patch.

### Class File Versions

The message:

~~~text
java.lang.UnsupportedClassVersionError: ...
  has been compiled by a more recent version of the Java Runtime
~~~

means a class was compiled for a newer Java version than the running JVM. Common class-file major versions:

| Class-file major | Corresponding Java |
|---|---|
| 52 | Java 8 |
| 55 | Java 11 |
| 61 | Java 17 |
| 65 | Java 21 |

If Tomcat 11 runs Java 17 while a WAR dependency was compiled for Java 21, **the container may start while the Context fails to deploy**. Do not blame every `UnsupportedClassVersionError` on Tomcat/JVM startup failure; inspect which class and stack trace failed to load.

## 5. Invalid JVM Options or Resource Limits Exceeded

A JDK upgrade can cause legacy flags to disappear, rename, or require `--add-opens` due to the Java Platform Module System. For example:

~~~text
Unrecognized VM option 'UseConcMarkSweepGC'
Error: Could not create the Java Virtual Machine.
Error: A fatal exception has occurred. Program will exit.
~~~

`-XX:+UseConcMarkSweepGC` was removed in modern JDKs and cannot be used with Tomcat 11/Java 17. **Do not** work around it by adding `-XX:+IgnoreUnrecognizedVMOptions` and operating blindly without understanding which flags are ignored.

### JVM Flag Triage

1. Locate the first `Unrecognized VM option` or `Could not create the Java Virtual Machine` line.
2. Identify where flags originate: `JAVA_OPTS`, `CATALINA_OPTS`, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, systemd unit, or container entrypoint.
3. Compare against the **exact JDK version** used when the service starts.
4. Remove or replace the invalid flag in the configuration source of truth; avoid hot-patching a host and forgetting the pipeline.
5. Test startup in staging with the matching JDK and resource limits.
6. Document GC, heap, TLS, and module-opens settings after changes; benchmark if performance-sensitive.

### Startup-Phase Memory Issues

| Symptom | Hypothesis | Check |
|---|---|---|
| `Could not reserve enough space for object heap` | `-Xmx` exceeds available memory/address space | cgroup/OS limits, 32/64-bit JDK, `-Xms` |
| Exit 137 / `OOMKilled` | Container terminated by cgroup OOM killer | `kubectl describe`, `docker inspect`, RSS vs. limits |
| `OutOfMemoryError: Metaspace` | Classloading/Metaspace exceeded cap | JFR/class histogram, `MaxMetaspaceSize`, WAR dependencies |
| `unable to create native thread` | PID/ulimit, thread stacks, native memory | cgroup `pids.max`, `ulimit -u`, JVM threads |
| `Error opening log file` from `-Xlog` | Invalid GC log directory or permissions | `java.io.tmpdir`, GC log path owner/mount |

`-Xmx` is not total container memory: Metaspace, Code Cache, direct buffers, thread stacks, and native allocations sit outside the heap. Never set heap equal to the cgroup limit and act surprised when the container hits `OOMKilled` during bootstrap.

## 6. `CATALINA_HOME` and `CATALINA_BASE`: Do Not Misconfigure Paths

Tomcat supports multiple instances sharing binaries:

~~~text
CATALINA_HOME=/opt/tomcat-11
  bin/           scripts and bootstrap jars
  lib/           default container libraries

CATALINA_BASE=/srv/tomcat/shop-node-a
  conf/          server.xml, web.xml, logging.properties
  logs/          JULI/access/catalina.out if used
  temp/          default java.io.tmpdir per launcher
  work/          compiled JSPs, generated runtime files
  webapps/       WARs if using deployOnStartup/autoDeploy
  bin/setenv.sh  instance-specific JVM/env options if present
~~~

Some directories under `CATALINA_BASE` may be created by Tomcat at startup; if the user lacks permission to create them, startup can fail or features break. `CATALINA_BASE` should not blindly point to `CATALINA_HOME` when multiple services share a host, because two JVMs can collide on logs, temp, work, or deployment artifacts.

### Typical Errors

- `FileNotFoundException: .../conf/server.xml`: wrong `CATALINA_BASE`, unmounted config, or missing file.
- `AccessDeniedException: .../logs/...`: Tomcat cannot write logs.
- `ClassNotFoundException: org.apache.catalina.startup.Bootstrap`: wrong `CATALINA_HOME/bin` bootstrap JARs or broken launcher classpath.
- `java.io.tmpdir` points to a missing or unwritable path, breaking uploads, JSPs, or native resources.
- Shared `work`/`temp` across two instances causes races, incompatible generated classes, or file locks/permission issues.

Do not “fix” this by making all of `CATALINA_HOME` writable by the JVM user. Keep binaries and config protected from modification by the application process, while granting appropriate ownership/permissions only to runtime-writable directories like `logs`, `temp`, and `work`.

## 7. Diagnosing `server.xml` and Container Config Before Restarting

In standalone Tomcat, `$CATALINA_BASE/conf/server.xml` defines `Server`, `Service`, `Connector`, `Engine`, `Host`, `Realm`, and lifecycle listeners. An unclosed tag, misspelled attribute, or nonexistent `className` can prevent Tomcat from loading config or starting a component.

### Basic Config Check

~~~bash
# Run from staging or maintenance window with real HOME/BASE and Java.
"$CATALINA_HOME/bin/catalina.sh" configtest
echo "configtest exit code: $?"
~~~

`configtest` performs a **basic syntax/configuration check on `server.xml`** and returns an exit code; it **does not boot the full application**, nor does it guarantee JNDI/DB, Catalina Connectors can bind, or WARs deploy. If `configtest` passes while actual startup fails, read startup logs to uncover runtime errors.

### Error Categories

| Log / exception | Hint |
|---|---|
| `SAXParseException`, `Premature end of file` | Malformed XML, encoding/BOM, unclosed tags, unescaped special characters |
| `Property not found`, unresolved `${...}` | Missing placeholder/env var or property substitution |
| `ClassNotFoundException`, `NoClassDefFoundError` | Wrong `className` or missing JAR on container classloader |
| `NoSuchMethodException`, `IntrospectionException` | XML attribute removed or incompatible with version/component |
| `LifecycleException` | Component failed to start; trace **nested causes** rather than guessing from the wrapper |
| `IllegalArgumentException` | Attribute value out of range or wrong format; check the specific attribute name |

### Never Paste Whole `server.xml` Files Copied from the Internet

Use a **known-good running configuration** as your baseline; diff recent changes in `server.xml`, `context.xml`, per-context descriptors, `catalina.properties`, and `logging.properties`. Major Tomcat releases change defaults and APIs; during major upgrades, start from the new release's default template and port intentional customizations forward instead of copying an old config file wholesale and hoping every attribute stays valid.

~~~xml
<!-- Illustrative fragment: not a complete server.xml. -->
<Service name="Catalina">
    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               connectionTimeout="20000" />
    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
~~~

In this fragment, `Service` must sit inside a valid `Server` and all required deployment parts must exist. In XML, watch out for escaping `&amp;`, quotes, duplicate attributes, and paths with special characters. Also check whether newly added `Valve`, `Realm`, or `Listener` elements cause initialization failures on Host/Engine.

## 8. Connector Fails to Bind: Ports, Addresses, and Network Namespaces

One of the most frequent startup errors is:

~~~text
java.net.BindException: Address already in use
    at ...
Caused by: ... Failed to initialize connector [Connector["http-nio-8080"]]
~~~

This usually means the requested address/port already has a listening process or the socket/resource cannot be bound. **Do not assume the occupant is definitely an old Tomcat process**; it may be another service or a separate Tomcat instance sharing `port="8080"`.

### Investigation Order

~~~bash
# Inspect port 8080 (never blindly kill the listening process).
sudo ss -lntp '( sport = :8080 )'

# If ss is unavailable, use lsof:
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN

# Checks only the socket; does not prove application readiness.
curl -i --connect-timeout 2 --max-time 5 http://127.0.0.1:8080/
~~~

If `ss` shows no entry, there may still be a **nonexistent bind address**, IPv4/IPv6 mismatch, permission/SELinux denial, or a Connector that failed and closed its socket before inspection. Read the **root error cause** in logs rather than relying solely on current socket state.

### Other Cases Beyond `Address already in use`

| Symptom | Proper interpretation |
|---|---|
| `Cannot assign requested address` | Connector `address` does not exist on any interface in the network namespace |
| `Permission denied` binding port 80/443 | User lacks privilege for low port, or OS/SELinux/capability policy blocks it |
| Port 8080 in LISTEN, app unreachable | Bound to `127.0.0.1` only, firewall, Docker port mapping, or wrong Host/Context |
| Port 8443 not in LISTEN | TLS connector config/certificate failed, not necessarily port collision |
| systemd reports active, LB health down | Connector failed partially or Context/probe is not ready |

### Do Not Run as Root Just to Bind Port 443

When public HTTPS 443 is needed, the standard architecture places TLS termination on a reverse proxy/LB at 443 while Tomcat serves HTTP/HTTPS on an unprivileged backend port per policy (such as 8080/8443) behind firewall/network ACLs. If binding a low port is genuinely required in a special environment, use controlled capabilities or socket activation; never grant root to the entire Tomcat JVM to bypass a simple bind error.

### Tomcat Can Keep Running Even If One Connector Fails

In Tomcat 11, the Connector attribute `throwOnFailure` and system property `org.apache.catalina.startup.EXIT_ON_INIT_FAILURE` govern whether lifecycle failures throw and halt startup or merely log. Thus, a successful startup message **does not prove every Connector started**; verify every required port/protocol, health checks, and logs. Do not enable fail-fast exit in production without evaluating failure modes and restart policies, though fail-fast is often worth considering if infrastructure expects it.

## 9. TLS Connector Startup Failures: Keystores, Truststores, and Certificates

For HTTPS, Tomcat must read the certificate/private key and initialize an SSL context. Common failures include:

~~~text
java.io.FileNotFoundException: /etc/tomcat/tls/server.p12
java.nio.file.AccessDeniedException: /etc/tomcat/tls/server.p12
java.security.UnrecoverableKeyException: ...
java.io.IOException: keystore password was incorrect
javax.net.ssl.SSLException: ...
org.apache.catalina.LifecycleException: Protocol handler initialization failed
~~~

Logs may show only a generic Connector failure; read nested `Caused by` entries to separate **missing file**, **read permission**, **wrong keystore format/password/alias**, **mismatched key and certificate**, **missing provider**, or **TLS protocol/cipher incompatibility**.

### TLS Verification Matrix

| What to verify | Safe evidence / check |
|---|---|
| File exists in the right **container/host namespace** | `ls -l`, `stat` on the target node/container |
| JVM service user can read it | `namei -l`, ACLs, groups, SELinux labels; never `chmod 777` |
| PKCS12/JKS/PEM format matches connector config | Verify `certificateKeystoreType`/`certificateKeystoreFile` or PEM paths |
| Private key matches certificate | Use appropriate `keytool`/`openssl` commands in a secure environment |
| Secret is injected properly | Check injection mechanism, length/encoding without printing values |
| Alias holds a key entry | Verify via `keytool -list`, alias, entry type, permissions |
| Certificate is valid and unexpired | Check dates/SAN and clock skew |
| Backend TLS handshake succeeds | `openssl s_client`/`curl` with CA verification, SNI, and right port |

~~~bash
# Inspect metadata; keytool can prompt interactively for the password.
keytool -list \
  -storetype PKCS12 \
  -keystore /etc/tomcat/tls/server.p12

# Once the Connector is listening, test with the right trust chain:
openssl s_client -connect 127.0.0.1:8443 \
  -servername app.example.test -brief
~~~

Never pass keystore passwords on the command line where they land in shell history, CI logs, or `ps` output; use your platform's protected secret injection mechanism. This `openssl s_client` command mainly prints handshake details; for automated trust pass/fail checks, supply the right CA file/truststore, verify hostname, chain, and return code—**never bypass certificate verification to work around a startup issue**.

### Container Path Mismatch Example

`server.xml` references `/etc/tomcat/tls/server.p12`, yet the secret is mounted at `/mnt/secrets/server.p12`. The file may exist on the host while the container process sees a different path. Fix the **mount or config path** in deployment source-of-truth, and align container UID permissions and certificate rotation. Never bake private keys directly into container images just to make the file “exist.”

## 10. AJP Connector Failures Due to `secretRequired`, Port, and Network

If an application sits behind Apache httpd/`mod_jk` or an AJP proxy, note that Tomcat 11 defaults to `secretRequired="true"`. The AJP Connector **will not start** if `secretRequired=true` without a non-empty `secret`:

~~~text
The AJP Connector is configured with secretRequired="true"
but the secret attribute is either null or "".
This combination is not valid.
~~~

This is a security control, not something to “quick-fix” with:

~~~xml
<!-- DO NOT disable this protection on untrusted networks. -->
<Connector protocol="AJP/1.3"
           port="8009"
           secretRequired="false" />
~~~

### Proper Remediation

1. Confirm whether the application **actually needs AJP**. If using HTTP/HTTPS reverse proxies only, remove the unused AJP Connector.
2. If AJP is needed, configure a non-empty `secret` on both the Tomcat Connector and proxy workers using secure secret management; never leak secrets in logs or public config repos.
3. Bind AJP strictly to trusted internal interfaces/networks, blocking direct Internet access.
4. Verify port 8009 has no conflicts, the bind IP exists, and network ACLs match.
5. Confirm Tomcat and proxy AJP versions and `allowedRequestAttributesPattern` settings.
6. Test backend routing through the proxy and inspect AJP logs rather than inferring from HTTP 8080.

**Note:** `secretRequired` governs **requiring a configured secret at Connector startup**. Once a non-empty secret is configured, workers must still present the matching secret; do not assume `secretRequired=false` lets clients bypass an existing configured secret.

## 11. Web Application Fails to Deploy: Separating Context Failure from Catalina Failure

Service config can be valid and Tomcat listening on 8080 while `/shop` fails during deployment:

~~~text
SEVERE [main] org.apache.catalina.core.StandardContext.startInternal
One or more listeners failed to start.
Context [/shop] startup failed due to previous errors
~~~

These lines **do not prove the Tomcat process died**. They indicate that one Context failed to deploy; if other Contexts still run cleanly, scope remediation to the failing app rather than restarting every backend unnecessarily.

### Context Diagnostic Tree

~~~mermaid
flowchart TD
    A["Tomcat process alive, /shop fails"] --> B{"First stack trace available?"}
    B -- "No" --> C["Read Catalina + localhost logs + app stdout"]
    B -- "Yes" --> D{"Error category?"}
    D -- "Class/namespace" --> E["javax vs jakarta, WAR libs, Java class version"]
    D -- "Listener/Filter" --> F["Servlet init, Spring context, DI/config"]
    D -- "JNDI/DB" --> G["Resource name, credentials, driver, network"]
    D -- "JSP/Jasper" --> H["work/temp, writable disk, Java compiler"]
    D -- "WAR/resource" --> I["Artifact hash, exploded directory, permissions"]
    C --> D
    E --> J["Fix the right artifact/config and redeploy"]
    F --> J
    G --> J
    H --> J
    I --> J
~~~

### Jakarta / Servlet API Mismatch

Tomcat 9 uses `javax.servlet.*`, whereas Tomcat 10.1/11 uses `jakarta.servlet.*`. A Spring Boot 2.x / Servlet 4 / `javax.*` WAR deployed directly onto Tomcat 11 **is not automatically compatible**. You may encounter:

~~~text
java.lang.NoClassDefFoundError: javax/servlet/ServletContextListener
java.lang.ClassNotFoundException: javax.servlet.Filter
java.lang.IllegalArgumentException: Unable to create instance of ...
~~~

The fix is to **migrate/build the application for Jakarta** and a compatible Spring Boot/framework/container version—never work around it by copying `javax.servlet-api.jar` into `CATALINA_HOME/lib` or `WEB-INF/lib` to trick the classloader. Duplicate or conflicting Servlet APIs inside a WAR trigger even worse classloading failures.

### Application Java Version

A WAR with dependencies compiled for Java 21 deployed on Tomcat 11 running Java 17 can throw `UnsupportedClassVersionError` during deployment even though Catalina itself started cleanly. Read the offending class name in the exception; upgrade the runtime JDK to a supported version or rebuild the application targeting the runtime version.

### `NoClassDefFoundError` Is Not Always a “Missing JAR”

A class may exist on the classpath yet fail during static initialization, lack a transitive dependency, or hit a binary version mismatch. `NoClassDefFoundError: Could not initialize class` and `ClassNotFoundException` are not synonymous. Read the nested cause and inspect `provided` vs. runtime packaging inside the WAR.

### Spring Application Context Failure

For Spring Boot WARs, stack traces may show `BeanCreationException`, `UnsatisfiedDependencyException`, `Failed to configure a DataSource`, or configuration binding errors. These are **application bootstrap** errors; Tomcat Connectors may continue serving other Contexts. Never remove `@Configuration` or disable authentication just to force context startup; fix the environment, profile, secrets, DB, or schema properly.

## 12. JNDI / DataSource / Realm Startup Failures

A Context or Realm may reference an undeclared resource or a datasource unable to connect:

~~~text
javax.naming.NameNotFoundException: Name [jdbc/ShopDB] is not bound
java.sql.SQLException: Access denied for user ...
java.sql.SQLNonTransientConnectionException: Connection refused
java.lang.ClassNotFoundException: org.postgresql.Driver
~~~

On Tomcat 11, `javax.naming.*` remains the **Java SE JNDI API** and has not been renamed to `jakarta.naming.*`; do not blindly rename every `javax` in JNDI errors to `jakarta`.

### Classify Before Fixing

| Error | Check |
|---|---|
| `NameNotFoundException` | Resource name, `java:comp/env` prefix, Context placement, `resource-ref` |
| Missing JDBC driver | Driver JAR placed where Tomcat factory/classloader expects, compatible version |
| Authentication denied | Secret source, username/role, DB-side grants; never log passwords |
| Connection timeout/refused | DNS/service IP/port, firewall, TLS, DB availability |
| Pool exhaustion | Max connections, concurrent startups, DB `max_connections`, leaks/long transactions |
| Schema migration failure | Flyway/Liquibase/app initializers and DB permissions/transactions/locks |

Not every JNDI/DB failure halts all of Catalina: a webapp resource may fail only that Context, whereas a Host/Engine-level Realm can impact an entire group of applications. **Failure blast radius depends on which component requires the resource at bootstrap.**

### JNDI Resource Example (Fragment Only)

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

This is not copy-paste production config: it omits credential injection, TLS, validation queries, pool timeouts/limits, and the actual driver JAR. `javax.sql.DataSource` remains a Java SE API, valid on Tomcat 11. If a project uses the DBCP factory instead of Tomcat JDBC Pool, pool attributes and libraries differ. Never swap `factory` blindly to silence a startup exception without understanding dependencies and classloaders.

## 13. JSP/Jasper and Unwritable Temporary Directories

Tomcat may start and serve static files, yet JSP compilation fails when Jasper cannot write generated servlet sources/classes into `$CATALINA_BASE/work` or the directory configured by `scratchdir`. Examples:

~~~text
java.nio.file.AccessDeniedException: .../work/Catalina/localhost/shop/...
org.apache.jasper.JasperException: Unable to compile class for JSP
java.io.IOException: No space left on device
~~~

JSP compilation errors often appear **on the first request to a JSP page** rather than failing Tomcat startup globally. However, if the app or framework eagerly compiles JSPs or initializes views at boot, failures appear immediately.

### Investigation Steps

1. Identify which request failed and confirm it is genuinely JSP/Jasper rather than a servlet/app exception.
2. Verify `work`/`temp` paths, `java.io.tmpdir`, writable mounts/volumes, and Tomcat user permissions.
3. Check free disk space, inodes/quotas, container read-only root filesystems, and SELinux/AppArmor denials.
4. Check classpath, taglibs, Java/JSP versions, and app compile dependencies.
5. If stale generated JSP classes remain from an earlier release, clean **only those generated artifacts** per runbook once the app is drained/stopped; never delete live working directories or edit WAR files directly.
6. Run JSP/taglib integration tests after fixing, not just `curl /`.

Never `chmod 777` `work` as a quick fix. Permissions must be minimal for the service user so no unrelated process can inject class files that Tomcat will load.

## 14. Linux Permissions: Owner, Group, ACLs, and Parent Directory Traversal

A `Permission denied` error alone does not tell you whether to run `chown` or `chmod`. On Linux, opening a file requires **traverse/search (`x`) permission on every parent directory**, plus `r`/`w` on the target file/directory as needed. ACLs, mount options, SELinux/AppArmor, and read-only filesystems can deny access even when Unix mode bits look permissive.

### Typical Filesystem Layout

~~~text
/opt/tomcat-11/                  binaries and libraries
/srv/tomcat/shop-node-a/
    conf/server.xml              container config: readable, not JVM-writable
    logs/                        writable if using file log handlers
    temp/                        JVM temp/uploads
    work/                        Jasper-generated files
    webapps/shop.war             readable, and unpackable per Host policy
/etc/tomcat/tls/server.p12       TLS private key: readable, restricted
~~~

### Verification Commands Under the Service User

~~~bash
# Check service user identity.
id tomcat

# Inspect owner/mode/ACLs/traversal across the entire path.
namei -l /srv/tomcat/shop-node-a/conf/server.xml
stat -c '%A %U:%G %n' /srv/tomcat/shop-node-a/conf/server.xml
getfacl /srv/tomcat/shop-node-a/conf/server.xml

# Test read access without printing sensitive contents.
sudo -u tomcat test -r /srv/tomcat/shop-node-a/conf/server.xml
echo "tomcat can read server.xml: $?"

# Test directory write access without creating or deleting files.
sudo -u tomcat test -w /srv/tomcat/shop-node-a/logs
echo "tomcat can write logs directory: $?"
~~~

Passing `test -r`/`test -w` is necessary but not sufficient: SELinux policies, read-only mounts, quotas, or symlinks can still block real operations. Running `sudo -u tomcat` in an interactive shell also does not replicate systemd sandboxing or container security contexts.

### Least-Privilege Guidelines

| Path | Typical requirement | Avoid |
|---|---|---|
| `CATALINA_HOME/bin/lib` | Process user can read and execute allowed scripts; binaries managed by admin | Letting Tomcat overwrite container JARs |
| `CATALINA_BASE/conf` | Readable config; admin/CI writes via change control | Letting apps or arbitrary users edit `server.xml` |
| `CATALINA_BASE/logs` | Process user can write if JULI/access logs are file-based | Mode 777 or sharing one log directory across multiple instances |
| `CATALINA_BASE/temp/work` | Process user can write; isolated directory per instance | Public temp directories or unisolated sharing |
| WAR / `webapps` | Process user can read; write only if deploy/unpack policy requires it | Letting runtime processes upload/overwrite WARs in production |
| TLS private keys | Readable only by the designated service user/group | `chmod 644` on private keys or baking keys into public images |

A sound production baseline keeps binaries and config owned by root/CI with read-only access for `tomcat`, while runtime directories are owned by the service user. **No single `chown -R` command fits every installation**: immutable WAR deployments may keep `webapps` read-only, whereas `autoDeploy`/`unpackWARs` setups require planning where unpacking occurs.

## 15. SELinux, AppArmor, Read-Only Mounts, and Quotas

Even when `ls -l` shows valid Unix permissions, mandatory controls can block access:

| Component | Symptom | Controlled inspection |
|---|---|---|
| SELinux | AVC denial, `Permission denied` despite valid Unix mode | `getenforce`, `ausearch`/audit logs, `ls -Z` |
| AppArmor | Access/execution/network denied in kernel audit | `aa-status`, `journalctl -k` or audit logs |
| Read-only filesystem | `Read-only file system` writing temp/work/log | `findmnt`, container filesystem mounts |
| Disk full | `No space left on device` | `df -h`, volume quotas |
| Inode exhaustion | `No space left on device` despite free space | `df -i`, file counts/retention |
| File descriptor limit | `Too many open files`, socket/file errors | Service limits, `/proc/<pid>/limits` |
| PID/thread cgroup limit | JVM cannot create threads | `pids.max`, systemd `TasksMax`, limits |
| K8s Secret volume | Keystore readable on host yet missing/wrong mode in Pod | `kubectl describe pod`, mounts, `securityContext` |

~~~bash
# Read-only Linux diagnostics; makes no policy changes.
getenforce
sudo ausearch -m AVC -ts recent
ls -Z /srv/tomcat/shop-node-a/conf/server.xml

findmnt /srv/tomcat/shop-node-a
df -h /srv/tomcat/shop-node-a
df -i /srv/tomcat/shop-node-a

# Inspect kernel logs if permitted and supported.
sudo journalctl -k --since "30 minutes ago"
~~~

**Never disable SELinux/AppArmor system-wide to “confirm a bug” in production.** Isolate policy issues in staging via profiling/denial logs and fix specific file contexts, type enforcement rules, or AppArmor profiles while keeping enforcement active. When binding ports other than 8080, SELinux can also enforce network port labeling constraints, not just file ownership.

### Read-Only Root Filesystem in Containers

When hardening containers with `readOnlyRootFilesystem: true`, Tomcat/JVM still need scratch space for temp and work files. Mount **only the writable paths actually needed**:

~~~yaml
# Pod spec fragment: illustrative, not a complete manifest.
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

This is an example only: the image must configure `CATALINA_BASE`, `java.io.tmpdir`, and `work` to match, every other writable path Tomcat needs must be provisioned, and UID/GID alignment must be verified. Note that `emptyDir` data **vanishes when the Pod is replaced**; persistent files, sessions, or uploads require dedicated durable storage. Never make the entire root filesystem writable just to satisfy one scratch directory.

## 16. systemd Reports Failed: Separating `ExecStart` from Java/Servlet

A systemd unit can fail **before** the JVM ever runs. Common statuses:

| systemd status | Hint |
|---|---|
| `status=203/EXEC` | Bad `ExecStart` path, file not executable, or bad interpreter |
| `status=200/CHDIR` | `WorkingDirectory` inaccessible |
| `status=217/USER` | Configured `User` invalid or unavailable |
| `status=1/FAILURE` | Script/JVM exited 1; check stdout/stderr nested cause |
| `start-limit-hit` | Restart loop hit `StartLimit`; root error lies in earlier attempts |
| `timeout` | Process failed to satisfy readiness/`Type` or stop/start deadline |

These statuses are systemd hints, not substitutes for reading `journalctl` and your systemd version's manual. Using `Type=forking` with `catalina.sh run` causes systemd to wait for a fork that never happens; conversely, `Type=simple` with `ExecStart=startup.sh` forks the JVM into the background so systemd loses PID tracking.

### Minimal Unit Example to Understand Lifecycle

~~~ini
# /etc/systemd/system/tomcat-shop.service (staging illustration)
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

This is not a complete production unit: production requires explicit Java paths, env/secret management, writable path hardening, restart budgets, and graceful stop handling. Running Tomcat in the foreground fits `Type=simple` better than daemonizing wrappers. With `jsvc`/Commons Daemon, the service model differs and requires a matching unit template.

### Inspecting a Unit Without Exposing Secrets

~~~bash
sudo systemctl status tomcat-shop --no-pager --full
sudo journalctl -u tomcat-shop -b --no-pager --since "30 minutes ago"
sudo systemctl show tomcat-shop -p User -p Group \
  -p ExecStart -p WorkingDirectory -p MainPID -p Result
~~~

Avoid printing full `Environment` or `EnvironmentFiles` in tickets if they contain secrets. An admin's login shell may default to Java 21 while the systemd unit still loads JDK 11 from an outdated `EnvironmentFile`; always check the actual running service process and JVM.

### CRLF / Shebang and Executable Bits

`catalina.sh` or custom entrypoints can fail with `/bin/sh^M: bad interpreter` if saved with Windows CRLF line endings, or `Permission denied` if missing executable bits. Check file modes and line endings in your build/repo; fix the source artifact and rebuild with checksums. Never apply sweeping permission changes across `bin`/`conf` just to fix one script.

## 17. Windows Service: Different Java Runtime and Account Permissions

Tomcat installed as a Windows Service often runs via Commons Daemon/Procrun. A Windows service stores its own JVM path in service config/registry, runs under `LocalService` or a domain account, and has a different working directory and ACLs than an admin's PowerShell session.

Therefore:

- `java -version` in cmd/PowerShell does not prove which Java binary Procrun loads.
- A logged-in user's `JAVA_HOME` may **not** exist in the service account's environment.
- Keystores, `logs`, `work`, `temp`, and WAR paths require NTFS ACLs for the actual service identity.
- Mapped network drives normally do not exist inside a Windows service session; use UNC paths with an authorized identity if policy permits.
- Early service errors may appear in Windows Event Viewer or Commons Daemon logs before JULI initializes.
- JVM DLL bitness and JDK version must match the service wrapper; `Unable to load JVM DLL` is not a Servlet exception.

Read-only commands:

~~~powershell
# Run in an authorized PowerShell session on the target Windows host.
Get-Service -Name "Tomcat*" | Format-Table Name,Status,StartType
Get-CimInstance Win32_Service |
    Where-Object { $_.Name -like "*Tomcat*" } |
    Select-Object Name,State,StartName,PathName
Get-NetTCPConnection -State Listen -LocalPort 8080 -ErrorAction SilentlyContinue
~~~

`PathName` can contain sensitive arguments; never paste it into unrestricted tickets. When changing the service Java path, use Windows Service/Procrun management tools under change control rather than editing a user environment variable.

## 18. Docker: Entrypoint, Image, and Exit Codes

A Tomcat container should run the JVM/container process in the foreground:

~~~dockerfile
FROM tomcat:11.0-jre21-temurin
COPY shop.war /usr/local/tomcat/webapps/shop.war
EXPOSE 8080
CMD ["catalina.sh", "run"]
~~~

This is an **example Dockerfile**, not production-ready: image tags mutate, so pin approved digests; also configure a non-root identity, file permissions, read-only/writable mounts, secrets, and resource limits. If the base image already defines an `ENTRYPOINT`, check how `CMD` combines with it instead of assuming `CMD` runs verbatim.

### Common Container Pitfalls

| Symptom | Check |
|---|---|
| Container exits immediately with exit 0 | Entrypoint runs `startup.sh` and the shell exits |
| Container exits 1 | Fatal JVM/launcher/`server.xml` exception in `docker logs` |
| Exit 137, `OOMKilled` | cgroup memory limit, memory peak/GC/native memory |
| `Permission denied` on logs/work | Image UID, ownership, mounted volume permissions |
| Missing WAR/keystore file | Dockerfile `COPY` path, mount path, image digest, secrets |
| Port published yet app unreachable | Docker `-p`/container bind address, wrong context path, startup error |
| Missing logs | `catalina.out` redirected to file while logging driver captures console only |

~~~bash
docker ps -a --filter name=tomcat-shop
docker logs --timestamps --tail 200 tomcat-shop
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' tomcat-shop
docker inspect --format '{{.Config.Image}}' tomcat-shop
~~~

`docker inspect` reports metadata; to confirm exact image contents, check immutable image digests and build manifests. Never exec into a broken container to hand-edit files as a permanent fix: rebuild the artifact/image so restarts remain reproducible.

## 19. Kubernetes: `CrashLoopBackOff` Is Not Always a Java Error

Kubernetes passes through multiple stages before Tomcat runs:

~~~mermaid
flowchart LR
    I["Image pull"] --> M["Mount Secrets/ConfigMaps/Volumes"]
    M --> C["Container created"]
    C --> S["JVM starts"]
    S --> T["Tomcat starts"]
    T --> W["WAR/context init"]
    W --> R["Readiness true"]
    R --> L["Service/Ingress sends traffic"]
~~~

| Pod status / Reason | Where to investigate |
|---|---|
| `ImagePullBackOff` | Registry credentials, network, or tag; JVM **has not started** |
| `CreateContainerConfigError` | Malformed Secret/ConfigMap key/env/mount; JVM has not started |
| `ContainerCreating` stuck | PVC attach/mount, CSI, init containers, resource scheduling |
| `CrashLoopBackOff` | JVM/launcher exit, config error, OOM, liveness-triggered restarts |
| `OOMKilled` | cgroup memory limit, RSS, heap/native sizing |
| `Running` yet not ready | Context startup, readiness route, dependency health |
| `Pod terminating` slow | Long in-flight requests, WebSockets, `preStop`/termination grace |

### Diagnostic Command Set

~~~bash
kubectl -n shop-staging get pod -o wide
kubectl -n shop-staging describe pod shop-tomcat-abc123
kubectl -n shop-staging logs shop-tomcat-abc123 -c tomcat --tail=250
kubectl -n shop-staging logs shop-tomcat-abc123 -c tomcat --previous --tail=250
kubectl -n shop-staging get events --sort-by=.lastTimestamp
~~~

Pod, container, and namespace names are illustrative. `--previous` retrieves logs from the previous container instance **if still retained**, which is not guaranteed across repeated restarts or log rotation. When a Pod fails to create the container due to mount or image issues, `describe` and Events matter more than `logs`.

### Liveness Probes Causing False Restarts

A container may still be performing a legitimate slow startup when a liveness probe fires too early and kills the JVM repeatedly. For Spring Boot WARs, ensure the probe path includes the Context (such as `/shop/actuator/health/liveness`) rather than `/actuator/health/liveness` at ROOT; for plain Tomcat, the app must provide its own probe route.

Use `startupProbe` to cover slow cold starts, `readinessProbe` to pull unready Pods out of Service endpoints, and `livenessProbe` strictly for unrecoverable process hangs. If a probe returns 404 due to a wrong path, never patch it by returning HTTP 200 unconditionally without checking the actual Context.

### Fixing Volume Permissions Without Making the Container Root

`runAsUser`, `runAsGroup`, `fsGroup`, and Secret/ConfigMap `defaultMode` control file permissions inside Pods. A keystore Secret mounted with mode `0400` owned by a different UID causes `AccessDeniedException`. Align `securityContext` and mount permissions with your platform; never enable `privileged: true` or `runAsUser: 0` for production Tomcat containers.

## 20. Symptom → Cause → Priority Evidence Matrix

Focus on the **first relevant exception** and process/Connector state rather than just the final wrapper line.

| Symptom / log | Primary hypothesis | Evidence to gather |
|---|---|---|
| `java: command not found` | Java missing from launcher environment | Service Java path, `JAVA_HOME`/`JRE_HOME`, executable exists |
| `No such file or directory` running script | Bad HOME/BASE/path, CRLF/shebang, or missing interpreter | `file`, `stat`, `namei -l`, script mode |
| `UnsupportedClassVersionError` | Runtime Java older than compiled bytecode | Service `java -version`, class major version, dependencies |
| `Unrecognized VM option` | Flag invalid on the active JDK | Earliest JVM stderr, `JAVA_OPTS`/`CATALINA_OPTS` |
| `Could not reserve enough space for object heap` | Heap exceeds available memory/address space | `-Xmx`/`-Xms`, cgroup, RAM, architecture |
| `SAXParseException` | Malformed XML | `catalina.sh configtest`, line/column |
| `ClassNotFoundException` in Server/Listener | Missing custom component JAR or wrong `className` | `CATALINA_BASE/lib`/`CATALINA_HOME/lib`, classloader |
| `BindException: Address already in use` | Port already occupied | `ss -lntp` in the exact host/network namespace |
| `Cannot assign requested address` | Connector bind IP absent on node | `ip addr`, DNS/bind config/container interface |
| `Permission denied` binding 443 | Privileged port or security policy denial | Service user, SELinux policy, port/capabilities |
| `UnrecoverableKeyException` | Wrong keystore key/password/alias | Keystore metadata, secret injection, TLS config |
| AJP `secretRequired` validation | Invalid AJP Connector secret policy | AJP config, proxy worker secret, network boundaries |
| `NameNotFoundException` JNDI | Missing resource name/binding | Context/`GlobalNamingResources`/`resource-ref` |
| JDBC driver `ClassNotFoundException` | Driver missing or in wrong classloader | Driver JAR path, factory, version |
| `NoClassDefFoundError: javax/servlet/...` | Legacy Java EE WAR on Jakarta Tomcat | Build/framework version, API namespace |
| `BeanCreationException` | Spring config/profile/bean error | Root cause, application logs, env secrets |
| `JasperException` | JSP/TLD/compiler/`work` permissions | Jasper logs, `work`, JSP source, libraries |
| `AccessDeniedException` | Permissions/ACL/SELinux/read-only FS | Service UID, `namei`, mounts, AVC logs |
| `No space left on device` | Disk, inode, or quota exhausted | `df -h`, `df -i`, quotas, temp/log rotation |
| `Too many open files` | FD limit, open sockets, or leak | Service `LimitNOFILE`, open fds, socket metrics |
| `OOMKilled` / exit 137 | Container/node cgroup OOM | Pod Events, limits/RSS, restart history |
| systemd `203/EXEC` | Launcher failed to execute | `ExecStart`, executable mode/shebang |
| `CrashLoopBackOff` + liveness failed | Bad probe path or insufficient startup budget | Probe path/startup budget, previous logs |
| Tomcat LISTEN, public LB 503 | Proxy/backend health/Host/Context issue | Direct backend test, LB logs, routing/firewall |
| Tomcat process active, `/shop` 404 | Context failed to deploy or wrong URL | WAR deployment logs, Context path, Host mapping |

**This matrix guides your next measurement**—it is not a rigid one-log-equals-one-cause formula. For instance, `Permission denied` can come from Unix modes, SELinux, AppArmor, keystore ACLs, read-only mounts, or service sandboxing; always inspect the exact path and OS audit logs.

## 21. Reading Startup Stack Traces Down to Root Cause

Tomcat nests multiple lifecycle components and wraps exceptions across layers:

~~~text
SEVERE ... org.apache.catalina.startup.Catalina.start
org.apache.catalina.LifecycleException:
    Failed to start component [StandardServer[-1]]
  Caused by: org.apache.catalina.LifecycleException:
    Failed to start component [Connector["https-jsse-nio-8443"]]
  Caused by: java.io.FileNotFoundException:
    /etc/tomcat/tls/server.p12 (Permission denied)
~~~

This is a **simulated training stack trace**. Stopping at `LifecycleException` and tweaking Java or Connector threads misses the actual cause: **the process cannot read the keystore**.

### Reading Method

1. Find the timestamp of a **specific failed startup**—never mix logs from separate restarts.
2. Identify the component named in the wrapper: `Server`, `Service`, `Connector`, `Host`, `Context`, `Valve`, `Realm`, or an application class.
3. Follow `Caused by` down to the deepest informative cause while reading the chain above it for scope.
4. Note the exact **file, port, class, or property** named in the exception.
5. Verify permissions, paths, env vars, and formats on the **exact target instance**.
6. Only then apply the smallest fix; re-check logs in case another error was masked behind the first one.

### When the First Stack Trace Has Scrolled Away

`journalctl -n 50` may show only the final shutdown/restart loop. Widen the time window, read `--previous` in containers while available, and pull from centralized logging. Never switch global logging to `TRACE` while a service is crash-looping: it can fill the disk and wipe evidence even faster.

### When Logs Appear Completely Empty

A JVM failing on a bad command-line option or loader error can exit **before JULI initializes**, leaving no `catalina.*.log`. Inspect:

- systemd stdout/stderr, Docker/K8s runtime logs, or Windows service wrapper logs.
- Messages around `ExecStart`, `JAVA_HOME`, the JDK executable, or native libraries.
- Launcher redirection for `catalina.out`.
- Filesystem read/write status for logs and temp; JULI may have failed to open log files.
- Platform image/volume mount events prior to JVM startup.

Never use a missing `catalina.out` as proof that no Java process ever ran—foreground `catalina.sh run` often writes exclusively to stderr or journald.

## 22. Mapping Environment Variables and Configuration Precedence

A classic mistake is editing the right property name in the **wrong effective configuration layer**:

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

### Values to Record During Investigation

| Value | Why it matters | Data sensitivity |
|---|---|---|
| `JAVA_HOME`, `JRE_HOME`, Java version | Actual runtime when process launches | Internal paths |
| `CATALINA_HOME`, `CATALINA_BASE` | Source of binaries and configuration | Paths/instance metadata |
| Java major, Tomcat version, WAR checksum | Compatibility and rollback baseline | Build metadata, no secrets |
| `server.xml` Connector/Host/Context | Ports, TLS, namespaces | May contain passwords if misconfigured |
| JVM flags `-Xms/-Xmx/-Xlog` | Memory/GC bootstrap | Could expose `-Dpassword=...` |
| systemd unit / Windows service identity | User/ACL/working directory | Could reference credentials |
| Docker image digest / K8s env/mounts | Exact running artifact and config | Secret ConfigMaps/volumes |
| Node IP / network namespace | Bind and firewall troubleshooting | Network topology |

Best practice is to store **redacted, hashed config snapshots** tied to the release ID. Never paste full `env`, `docker inspect`, `/proc/<pid>/environ`, or `ps args` into public tickets: they may expose keys and tokens. When verifying whether a secret was injected, use **non-reversible existence, length, or checksum checks** per security policy instead of printing raw secrets.

### Embedded Tomcat vs. Standalone Tomcat

If the app is a Spring Boot executable JAR embedding Tomcat, the launcher is typically `java -jar app.jar`. Connectors and Contexts are configured via `application.yml`, Spring Boot properties, or Java customizers—**there may be no `$CATALINA_BASE/conf/server.xml` for `configtest`**. Troubleshooting embedded apps requires checking Spring Boot startup logs, active profiles, actuator readiness, Java/runtime, and web server factories. Do not try to apply standalone `server.xml` recipes to a Boot JAR that does not use one.

## 23. Preserving Sessions and Data During Recovery

A simple restart can bring an instance back up while causing state loss:

- In-heap local `HttpSession` state normally vanishes when the process dies; some managers persist sessions on clean shutdown, yet never guarantee survival on crashes.
- Temporary upload files in `java.io.tmpdir` may be lost or left half-written.
- Compiled JSP classes under `work` can regenerate, provided permissions and versions match.
- Background schedulers or jobs may retry and execute twice if not idempotent.
- Order/payment POSTs may commit to the DB before the client receives a response, then get retried.
- Restarting the entire pool to “fix everything uniformly” can blow through availability budgets and wipe all local sessions.

### Controlled Recovery

1. Drain the failing backend at the LB; confirm remaining nodes can handle traffic and downstream DB capacity.
2. Record current deployment artifact, config snapshot, JVM version, logs, and failure timestamp.
3. If updating JDK or config, produce new artifacts/configs via the pipeline while keeping the known-good baseline.
4. If changing runtime file ownership or permissions, do so under the proper service identity and maintenance window.
5. Verify Java, `configtest`, ports, and permissions in staging or on a node isolated from the LB.
6. Restart **one node**, verify Connectors, Context, authentication/session, readiness, and synthetic requests.
7. Reintroduce to the pool gradually, monitoring 5xx, p99, JVM GC, active sessions, and error logs.
8. Roll out to remaining nodes only after the canary passes.

**Never roll back binaries blindly** if the newer version altered database schemas, serialized session formats, or auth token policies in ways the older build cannot read. Evaluate rollbacks for **data compatibility**, not just process restart.

## 24. Lab 1 — Insufficient Java Runtime Version

Goal: recognize a **JVM runtime error** instead of blaming `server.xml`.

### Setup on a Staging Machine

1. Install Tomcat 11 in an isolated directory and prepare a supported JDK 17+.
2. Run `version.sh` or `catalina.sh version` with JDK 17+ to establish a passing baseline.
3. In **a disposable lab container or shell**, point `JAVA_HOME`/`JRE_HOME` to JDK 11 (if legitimately installed).
4. Run `catalina.sh version` and `configtest` in the lab and capture stderr.
5. Distinguish a Java 17/Tomcat 11 class-file error from a missing `java` binary or launcher path error.
6. Restore JDK 17+ and verify startup.

Safe way to test **without touching production services**:

~~~bash
# Lab command: substitute real JDK paths present in your test environment.
export JAVA_HOME=/opt/jdks/jdk-17
unset JRE_HOME
"$CATALINA_HOME/bin/catalina.sh" version
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

Never install outdated JDKs or edit `JAVA_HOME` on a production service to reproduce errors. Run this strictly in a sandbox/staging environment and compare stderr plus exit codes for each run.

### Pass Criteria

- Identify the exact Java binary invoked by the launcher, not merely `which java`.
- Explain why Tomcat 11 requires Java 17+.
- Fix JDK selection strictly in deployment config without ad-hoc WAR or script hacks.
- Avoid claiming `configtest` PASS means the whole service is healthy.

## 25. Lab 2 — XML Errors and Port Collisions

### Part A: XML Parse Failure

1. Create a **staging copy of instance config** so no live system is affected.
2. Introduce an obvious XML syntax error in the copied `server.xml`, such as a missing attribute quote.
3. Run `catalina.sh configtest` against that copied `CATALINA_BASE`.
4. Capture the `SAXParseException`, line/column number, and exit code.
5. Restore the file and confirm `configtest` passes.

### Part B: `BindException`

1. Pick an **approved lab port**, such as 18080, ensuring no public service uses it.
2. Start a separate test process holding that port inside staging Tomcat's network namespace.
3. Configure the test Tomcat Connector on that same address/port and start it.
4. Inspect `BindException`/Connector lifecycle logs and `ss -lntp`.
5. Stop the **test process** via the lab workflow; never kill arbitrary listening processes.
6. Restart lab Tomcat and verify the socket is in `LISTEN` and passes HTTP checks.

### Pass Criteria

- Distinguish XML `configtest` failures from runtime port conflicts.
- Provide evidence of which process owns the port and network namespace.
- Avoid modifying all Connectors simultaneously.
- Never elevate JVM/root privileges to work around a port collision.

## 26. Lab 3 — `Permission denied` Under the Actual Service User

Goal: prove **config/keystore read permissions and runtime path write permissions** matter more than admin shell permissions.

1. Create an isolated test Tomcat instance under a dedicated `CATALINA_BASE`, separate from production.
2. Run it under a dedicated non-root user with `logs`/`work`/`temp` owned by that user.
3. In the lab, remove read or write permission on a test config file or temp directory for that test user using documented ACL/mode changes.
4. Launch Tomcat as that exact service user and capture `AccessDeniedException`/`Permission denied`.
5. Use `namei -l`, `stat`, `getfacl`, and `test -r/-w` to locate the blocking path element.
6. Restore least-privilege permissions on the exact file/directory in the lab without `chmod 777`.
7. Where SELinux/AppArmor is active, inspect audit denials before considering policy edits.
8. Restart the test app and confirm `logs`/`work`/`temp` work while config and binaries remain non-writable by Tomcat.

**Never reproduce this by locking real production keystores or altering ownership on production volumes.** The goal is to practice pinpointing identity/path/policy and reverting permission changes safely.

## 27. Lab 4 — TLS Keystore or AJP Startup Failure

These two failures frequently follow security configuration edits, yet stem from **two distinct policies**.

### TLS Case

1. Configure an HTTPS Connector **in staging only** using a test PKCS12 keystore.
2. Confirm the test keystore is readable by the Tomcat user and port 8443 listens cleanly.
3. Point the keystore path in the **staging config** to a nonexistent file; never touch production private keys.
4. Capture the root exception and confirm how it differs from a port-bind error.
5. Restore the path and verify metadata/handshake with `keytool -list` and `openssl s_client` using proper CA/SNI.
6. Document private key protection and rotation rules; never pass passwords on the command line.

### AJP Case

1. If the lab uses AJP, intentionally omit the `secret` attribute on the AJP Connector while `secretRequired=true`.
2. Observe the AJP Connector failing to start in Tomcat lifecycle logs.
3. Confirm HTTP Connector 8080 can still answer requests, demonstrating why `GET /` alone misses AJP failures.
4. Restore the secret using the lab's secret manager and align AJP worker config.
5. Verify the AJP port is reachable only within the trusted network, never from the public Internet.

**Never** set `secretRequired=false` on untrusted networks or disable certificate verification just to mark the lab “PASS.”

## 28. When to Roll Back vs. Fix in Place

| Situation | Preferred choice | Rationale |
|---|---|---|
| Wrong JDK selected on one node; WAR unchanged | Fix service/env deployment config and test one node | Keeps artifact intact; fixes verified root cause |
| `server.xml` syntax error after config edit | Roll back to known-good config or apply versioned fix | Can verify via `configtest` prior to start |
| Port collision with another process | Verify owner and coordinate port/resource allocation; never kill blindly | Occupant may be another valid service |
| Keystore file path or ACL wrong | Fix mount/ACL on the exact file while keeping keys protected | Avoids loosening entire filesystem |
| WAR R2 uses `javax.servlet` on Tomcat 11 | Rebuild/migrate WAR or run on compatible stack | Cannot be patched via port config |
| New app Context fails while other servers stay healthy | Isolate app or redeploy with rollback | Avoids restarting entire cluster |
| Database schema changed incompatibly | Avoid blind binary rollback; coordinate DB migration/roll-forward | R1 may fail against R2 schema |
| Pod repeatedly `OOMKilled` | Investigate memory budget, native memory, app regressions | Repeated restarts never remove the root cause |
| Permission failure only in production from SELinux/ACLs | Fix targeted policy after collecting audit evidence | Avoids disabling security globally |
| TLS/private key suspected exposed during triage | Restrict access and rotate keys per incident policy | Protects confidentiality and integrity |

### Stop-the-Line Criteria

Halt further rollout immediately if:

- Multiple nodes fail startup after an image, config, or JDK update.
- Healthy LB backend count drops below N-1 capacity.
- A proposed fix requires running as root, disabling SELinux/AppArmor, or exposing AJP/JMX/Manager.
- The WAR is incompatible with Java, Jakarta, or DB schemas.
- Permission changes or “cleanup” would wipe critical evidence or session state.
- Any sign of secret exposure, unexpected file ownership, or container compromise appears.

In these cases, escalate for change review and execute a controlled rollback or roll-forward. One node booting successfully does not mean an incident is over if security or functionality is degraded.

## 29. Production Runbook: From Detection to Closure

### Phase 1 — Impact Triage and Evidence Collection

1. Record UTC timestamp, service name, node/pod, release hash, user impact, and SLO status.
2. Check for recent JDK/Tomcat/WAR/config changes, TLS secret rotations, SELinux policy updates, or Kubernetes rollouts.
3. Collect `systemctl status`/`journalctl` or container/Pod logs, exit reason, and `--previous` while available.
4. Check process, ports, Context, and health to classify S0–S5.
5. Locate the first meaningful exception and nested root cause, noting component, path, port, and class.
6. Secure redacted logs, metrics, and snapshots without leaking secrets.

### Phase 2 — Mitigation

7. If one backend fails, drain/isolate it from the LB; confirm surviving backends have capacity.
8. If the entire pool fails on a new config, pause rollout/restart loops per runbook to preserve evidence, serving a maintenance page at the edge if appropriate.
9. Check external dependencies: DNS, TLS, DB, Redis, filesystems, and network policies.
10. Fix the exact failing layer only: Java path, JVM flag, XML, Connector, WAR, ACL, mount, or SELinux rule.
11. Prepare rollback artifacts/configs and verify data compatibility.

### Phase 3 — Post-Fix Verification

12. On an isolated node, run basic Java, version, and config checks.
13. Start a test/canary instance and verify **every required Connector** is in `LISTEN`.
14. Verify Context routes, authentication/CSRF, JSPs, JNDI/DataSource, and TLS handshakes.
15. Confirm readiness/liveness probes produce no false positives; send small synthetic traffic first.
16. Bring the node into the LB gradually while monitoring 5xx, p95/p99, Connector busy workers, GC, and memory.
17. Verify sessions, failover, and N-1 capacity if replacing nodes.
18. Expand rollout once the canary passes an SLO observation window.

### Phase 4 — Closure

19. Document root cause, before/after evidence, modified configs, commits/hashes, and operators involved.
20. Add automated gates for the failure mode: JDK version check, XML `configtest`, permissions, TLS keystore, AJP, startup probes, or deployment integration tests.
21. Update runbooks and secrets/permissions inventories, ensuring fixes live in the source of truth.
22. Monitor post-incident metrics for recurrence; never close an incident after a single HTTP 200.

## 30. Readiness Testing After Tomcat Starts

Separate **process health** from **serving readiness**. Once Tomcat boots, run checks in order:

~~~mermaid
flowchart LR
    A["JVM process alive"] --> B["Connector LISTENING on right IP/port"]
    B --> C["HTTP/TLS handshake succeeds"]
    C --> D["Context /shop deployed"]
    D --> E["Health/readiness endpoint OK"]
    E --> F["Auth/DB/JSP/smoke tests"]
    F --> G["LB routing + SLO monitoring"]
~~~

### Illustrative Verification Set

~~~bash
# Run from an authorized node or test network.
sudo ss -lntp '( sport = :8080 )'
curl -i --connect-timeout 2 --max-time 5 \
  -H 'Host: app.example.test' \
  http://127.0.0.1:8080/shop/internal/ready

# If the app serves TLS directly with a valid hostname.
curl -i --connect-timeout 2 --max-time 5 \
  https://app.example.test/shop/internal/ready
~~~

`/shop/internal/ready` is an **assumed application endpoint**, not a built-in standard Tomcat endpoint. A `401`/`403` may be valid for a protected route yet wrong for a readiness endpoint accessed by kubelet or an LB. Verify the endpoint contract rather than running `curl -f` blindly and calling every 4xx a startup failure.

### Signals That Still Need Checking

| Check | If FAIL |
|---|---|
| Port LISTENING, readiness returns 404 | Wrong Context/Host/probe path or WAR failed to deploy |
| Port LISTENING, readiness returns 503 | App still initializing, draining, or critical dependency down |
| Direct backend ready, LB returns 503 | LB check/path/Host/header/firewall/TLS/certificate issue |
| TLS connects, auth enters redirect loop | Proxy scheme/SNI/Host/secure cookie mismatch |
| `/health` OK, login fails | Security/Realm/DB/session mismatch—not “fully recovered” |
| First JSP hit returns 500 | Jasper `work`/`temp`/permissions/classpath issue |
| 200 with extreme p99 | Saturated Executor/DB/GC; requires performance triage |
| Logs or JMX missing | Logging/monitoring pipeline broken—not production-ready |

Never disable security filters or hardcode HTTP 200 on readiness checks just to pass deployment checks. Readiness must reflect the real contract relied upon by the LB and orchestrator.

## 31. Checklist for Resolving Tomcat Startup Failures

- [ ] Clearly classify S0–S5: launcher, JVM, Catalina config, Connector, Context, or LB/proxy.
- [ ] Record timestamps, release/config hashes, and node/Pod before repeated restarts.
- [ ] Read the right stdout/stderr, JULI logs, systemd/Windows Service logs, or container/Pod events.
- [ ] Locate the first exception and nested `Caused by`, not just the final wrapper.
- [ ] Confirm Tomcat 11 needs Java 17+, Tomcat 10.1 needs Java 11+, and Tomcat 9 needs Java 8+.
- [ ] Check the **actual service JVM version**, not the admin shell's `java -version`.
- [ ] Verify `JAVA_HOME`/`JRE_HOME`/`PATH`, JVM flags, and their source of truth.
- [ ] Never use `IgnoreUnrecognizedVMOptions` to hide invalid JVM flags.
- [ ] Evaluate heap, native memory, cgroups, and `OOMKilled` rather than blindly raising `-Xmx`.
- [ ] Confirm `CATALINA_HOME` binaries and `CATALINA_BASE` instance configuration are accurate.
- [ ] Confirm `server.xml`, Context, and config files exist, are well-formed, and match the version.
- [ ] Run `catalina.sh configtest` against the right BASE while remembering it does not fully test binds, DB, or WARs.
- [ ] Check port/IP ownership via `ss`/`lsof` inside the right network namespace.
- [ ] Never kill a listening process before verifying ownership and blast radius.
- [ ] Verify HTTP, HTTPS, and AJP Connectors all started rather than trusting process active state.
- [ ] Never run Tomcat as root or open privileged ports solely to “fix” a bind error.
- [ ] Verify TLS keystore/certificate paths, formats, aliases, secrets, and ACLs without leaking private keys.
- [ ] Where AJP is needed, configure `secretRequired`/worker secrets and trusted network boundaries properly.
- [ ] Distinguish global Tomcat startup failure from a single WAR/Context deployment failure.
- [ ] Confirm WAR compatibility with Jakarta namespace/Servlet API, framework, and Java class version.
- [ ] Verify `provided` vs. runtime dependencies and JDBC/JNDI resources in the right classloader.
- [ ] Ensure JSP/Jasper `work`/`temp` directories are writable with sufficient disk space and inodes.
- [ ] Test owner, group, ACLs, and path traversal using the actual service user.
- [ ] Inspect SELinux/AppArmor denials before altering security policies.
- [ ] Never run `chmod -R 777` or disable SELinux/AppArmor system-wide.
- [ ] Align systemd `Type`/`ExecStart`/`WorkingDirectory`/`User` with the launcher model.
- [ ] Avoid confusing Windows Procrun Java paths and service ACLs with interactive user shells.
- [ ] Run Docker Tomcat in the foreground; check entrypoint, exit codes, `OOMKilled`, and image digests.
- [ ] Check Kubernetes image pull, Secret/ConfigMap mounts, probes, and `securityContext`.
- [ ] Pair read-only root filesystems with explicit writable mounts without enabling privileged/root unnecessarily.
- [ ] Never wipe `work/temp/logs` or persistence files arbitrarily when evidence or sessions must be preserved.
- [ ] Evaluate `HttpSession` and DB schema compatibility before failover or rollback.
- [ ] Verify canary startup covers Connectors, Context, readiness, authentication, JSP, and JNDI.
- [ ] Check LB HTTP/HTTPS/Host/SNI and p95/p99 after returning the node to the pool.
- [ ] Ensure fixes use versioned changes, rollback paths, diagnostics, and clear ownership.
- [ ] Add preflight/startup gates to prevent recurrence in future releases.

## Conclusion

“Tomcat fails to start” is **a symptom, not a diagnosis**. A launcher missing Java, a JVM rejecting an obsolete flag, Catalina failing XML parsing, a Connector failing to bind a port, an unreadable TLS keystore, a missing AJP secret, a `javax.servlet` WAR deployed on Tomcat 11, or Kubernetes killing a container via a premature liveness probe all present as a failed service. To fix quickly and safely, first determine how far startup progressed; locate the **first error and nested root cause**, confirm the exact Java, config, and identity in play, and apply a minimal fix in a reproducible environment.

For production, recovery standards must go beyond “the process is running”: required Connectors must be in `LISTEN`, Contexts must deploy cleanly, TLS/Host/proxy and auth/JNDI/JSP must work, readiness must reflect reality, session/failover must stay within RPO/SLO, and logs/metrics must remain operational. Never trade away security for a green startup using root privileges, `777` permissions, or disabled security checks. **An evidence-driven triage workflow paired with canarying, rollback readiness, and automated tests** dramatically reduces recovery time on future incidents.

## References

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
