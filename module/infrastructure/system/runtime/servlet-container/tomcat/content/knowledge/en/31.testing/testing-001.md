# Testing Configuration and Container Startup

## 1. Lesson Objectives and Scope

An Apache Tomcat instance can start a JVM without opening its HTTP port; a Connector can listen on TCP yet fail TLS handshakes; the ROOT page can return 200 while the business WAR fails to deploy; and an application can deploy successfully yet fail to look up a JNDI `DataSource` on its first request. Therefore, **testing configuration and container startup** cannot stop at seeing a single "Server startup" log line.

In the **Testing** chapter of the Apache Tomcat operations module, this lesson designs an evidence chain from static configuration checks to serving real requests. The scope spans Connectors, Catalina lifecycle, Host/Context and WAR deployment, classloaders, sessions/JNDI, TLS, logging, monitoring, baseline performance, and common production pitfalls.

After this lesson, readers will be able to:

- Distinguish XML syntax checks, Catalina `configtest`, startup smoke tests, readiness tests, and end-to-end tests.
- Verify `CATALINA_HOME`, `CATALINA_BASE`, `JAVA_HOME`/`JRE_HOME`, service user, and JVM process before testing.
- Use `catalina.sh configtest` or `catalina.bat configtest` in a controlled way and understand what they **do not** guarantee.
- Verify the effective configuration of `Server`, `Service`, `Connector`, `Engine`, `Host`, `Context`, `Executor`, `Realm`, `Valve`, and `Listener`.
- Verify port bindings, HTTP/HTTPS health, TLS certificates/SNI/ALPN, AJP trust boundaries, and reverse proxy headers.
- Detect mismatched Java/Servlet/Jakarta versions, classloader conflicts, WAR deployment errors, servlet/filter registrations, and JNDI issues.
- Design negative tests that intentionally inject faults in staging without disrupting production.
- Write smoke scripts with bounded timeouts, status/body assertions, and cleanup; know when to use dedicated test frameworks.
- Read startup logs accurately and distinguish container errors from single-webapp errors.
- Test startup under `systemd`, Windows Services, Docker/Kubernetes, and multi-instance Tomcat environments.
- Define acceptance gates for CI/CD, canaries, rollbacks, and incident runbooks.

Examples use **Tomcat 10.1, Java 17/21, Jakarta Servlet 6.0**, HTTP port 8080, and HTTPS port 8443; these are illustrative values rather than mandatory defaults. Never run start/stop service commands from this lesson on production without operational authorization.

## 2. What Does "Successful Startup" Mean?

A valid startup has multiple layers:

~~~mermaid
flowchart TD
    A["Valid artifact, JDK, config, and permissions"]
    B["Config syntax + Catalina configtest"]
    C["JVM/process running and Catalina Server started"]
    D["Connector bound to right IP/port, no TLS errors"]
    E["Engine/Host/Context and WAR deployed successfully"]
    F["App readiness: DB, JNDI, migrations, dependencies"]
    G["Real requests via LB/TLS/auth return expected results"]
    H["Stable observability + verified rollback"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

Each layer can pass even while a later layer fails. For example:

| Evidence | What It Proves | What It Does Not Prove |
|---|---|---|
| `server.xml` is valid XML | XML document is well-formed | Tomcat understands attributes, classes, and resources |
| `catalina configtest` succeeds | Catalina parses/loads config within test scope | Connector can actually bind; WAR is usable; LB routes cleanly |
| `java` process exists | JVM is alive | Ports, Contexts, or apps are ready |
| TCP connect to 8080 succeeds | Something listens on that address | Listener is Tomcat, or HTTP/TLS/Servlets work |
| HTTP 200 from `/` | One endpoint returns 200 | Business app `/orders` is ready |
| `/orders/health` returns 200 | App health contract returns 200 | All user journeys, DB, and auth work |
| Transaction test completes | One specific workflow succeeds | System handles peak load or failover |

**Evaluation principle:** Every test must state its *scope*, *pass/fail criteria*, *evidence*, *cleanup*, and *blast radius*. Never treat a low-layer signal as proof of whole-system health.

### 2.1. Liveness, Readiness, and Startup Probes Differ

- **Startup probe:** Has the application finished its initial boot sequence? Lets orchestrators wait during slow startup instead of prematurely killing and restarting a healthy booting app.
- **Liveness:** Is the process still functioning per contract? It should not fail merely because a remote database is temporarily down if its purpose is detecting unrecoverable process hangs.
- **Readiness:** Is the instance ready to **admit traffic**? It may depend on Servlet Context initialization, migrations, service dependencies, or local warm-up per system design.

Plain Tomcat does not provide a built-in business readiness endpoint for arbitrary WARs. You can implement an app-specific endpoint; if using Spring Boot Actuator, design readiness groups and secure them appropriately. Never equate "server port open" with readiness.

### 2.2. Startup Testing Differs from Load Testing

A smoke test of a few HTTP requests proves minimal functionality only. It does not prove `maxThreads`, connection pools, heap sizing, GC, or p99 latency hold up under production traffic. Performance, load, and failover testing belong to a separate layer after startup is verified.

### 2.3. What Makes a Test Repeatable?

A trustworthy test record captures:

~~~text
Tomcat version/build
JDK vendor/version and actual service JVM
OS/container image
CATALINA_BASE and versioned configuration
WAR name/version/checksum
Test start/end timestamps
HTTP endpoint/status/expected assertions
Bounded log excerpt containing no secrets
PASS/FAIL with root cause and executing person/automation
~~~

Never store passwords, session cookies, private keys, or full process environments inside test artifacts just for debugging convenience.

## 3. Configuration Sources to Test

Tomcat spans multiple configuration scopes. Editing the right file in the wrong path still causes outages.

| Location / Source | Role | Corresponding Test |
|---|---|---|
| `CATALINA_HOME` | Tomcat installation binaries and `bin`/`lib` | Distribution version and checksum/integrity |
| `CATALINA_BASE` | Runtime/config of a specific instance | Paths, permissions, `conf`/`logs`/`temp`/`work`/`webapps` |
| `conf/server.xml` | `Server`/`Service`/`Connector`/`Engine`/`Host`/`Realm`/`Cluster` | XML, `configtest`, bound ports, routing |
| `conf/context.xml` | Default webapp `Context` settings | Sessions, resources, default behavior |
| `conf/Catalina/localhost/*.xml` | Per-context descriptor (default Host) | Context path, JNDI, `docBase`, deployment |
| `conf/web.xml` | Webapp defaults | MIME types, `DefaultServlet`, filters, sessions |
| `WEB-INF/web.xml` | WAR deployment descriptor | Servlet/filter/listener mappings, security |
| `META-INF/context.xml` | Packaged Context depending on Host deploy policy | Actually permitted Resource/Context config |
| `conf/catalina.properties` | Common/shared/server loaders, package access | Classloading, property substitution |
| `conf/logging.properties` | JULI logging | Startup/error logs and rotation |
| `bin/setenv.sh`/`.bat` | JVM opts/env when launched via scripts | Java options, heap, agents, system properties |
| `systemd` / Windows service manager | Env, args, user, restart policy | Permissions, effective options, process lifecycle |
| Reverse proxy / LB | TLS termination, Host/path forwarding, health | End-to-end headers, routing, cookies, timeouts |
| Keystore / truststore / secrets | TLS/SSL, client auth, credentials | Certificate chain, expiry, permissions |
| JNDI Resources / external DB | Datasource, transactions, messaging | Naming lookup and connection borrow |
| WAR artifact | Classes, libraries, Servlet 6 metadata | Deploy, context init, HTTP smoke |

Multiple `CATALINA_BASE` instances can share one `CATALINA_HOME`. Always identify **which instance is under test** before reading results or deploying a WAR.

### 3.1. `CATALINA_HOME` vs. `CATALINA_BASE`

~~~text
CATALINA_HOME=/opt/tomcat-10.1
CATALINA_BASE=/srv/tomcat/orders-node-a

CATALINA_HOME/bin/catalina.sh
CATALINA_BASE/conf/server.xml
CATALINA_BASE/logs/
CATALINA_BASE/webapps/
~~~

This layout is illustrative. In single-instance installs, home and base share a directory; in multi-instance setups, they differ. Running `configtest` against the wrong `CATALINA_BASE` can PASS on files unrelated to the intended instance.

### 3.2. JVM-Wide vs. Webapp-Scoped Configuration

Process-level `-D...` JVM options and environment variables can affect **every** webapp running inside the JVM. By contrast, `WEB-INF/web.xml`, `application.properties`, and Context descriptors normally scope per application/Context per framework rules.

When hosting multiple WARs in one JVM, never set a global profile or credential system property assuming only one WAR reads it. Evaluate namespaces and isolation per Context.

### 3.3. Configuration Source of Truth

Production systems should store versioned configuration paired with secret injection and access-controlled infrastructure. Tests must run against **the exact configuration to be deployed**, not a stripped-down `server.xml` on a laptop.

If CI validates one config while orchestration swaps env vars, mounts another Context descriptor, or picks a different JDK at deploy time, CI results do not guarantee production parity. Always check for configuration drift.

## 4. Configuration and Startup Testing Ladder

~~~mermaid
flowchart TD
    A["Static review/lint/XML parse"]
    B["catalina configtest"]
    C["Isolated sandbox JVM startup"]
    D["TCP + HTTP/HTTPS/AJP policy test"]
    E["WAR/context/JNDI smoke"]
    F["End-to-end via proxy and auth"]
    G["Failure injection + restart/redeploy"]
    H["Canary + production rollout"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

| Layer | Speed / Impact | What It Observes | Risk of Blind Spots |
|---|---|---|---|
| Static lint | Fast, Tomcat not running | XML structure, policy rules, file references | Runtime classpath, ports, DB |
| `configtest` | Faster than full startup; loads components | Catalina config parse/init within test scope | Real binds, WAR runtime behavior |
| Sandbox startup | Opens real JVM/ports in isolation | Connectors, keystores, Context deployment | Proxies and production network |
| Functional smoke | HTTP/HTTPS/JNDI interactions | Endpoints, status, cookies, DB path | Peak load, concurrency, failover |
| Security / negative | Controlled staging | Fail-closed behavior, unsafe bindings | Unseen traffic patterns |
| Production canary | Bounded real impact | Real config, traffic, proxy | Blast radius without guardrails |

Unit tests on Java utilities cannot replace Tomcat startup tests. Conversely, you do not need live production traffic just to catch a missing XML closing tag.

## 5. Preflight: Verify Binary, Java Runtime, and Permissions

Before running diagnostics, identify the target process and service manager.

### 5.1. Checking Tomcat and Java via Scripts

Linux/macOS with Tomcat scripts:

~~~sh
export CATALINA_HOME=/opt/tomcat-10.1
export CATALINA_BASE=/srv/tomcat/test-instance
"$CATALINA_HOME/bin/version.sh"
java -version
~~~

Windows PowerShell, with separate example paths:

~~~powershell
$env:CATALINA_HOME = 'C:\tomcat\apache-tomcat-10.1'
$env:CATALINA_BASE = 'C:\tomcat\instances\test'
& "$env:CATALINA_HOME\bin\version.bat"
java -version
~~~

Terminal `java -version` may differ from the JVM running Tomcat under `systemd` or Windows Service. For a running service, verify its effective command line, process/service config, or Tomcat/JVM version via a protected admin channel.

### 5.2. Directories Requiring Proper Permissions

Typical layout:

~~~text
CATALINA_BASE/conf      read config, protect secrets
CATALINA_BASE/logs      write logs
CATALINA_BASE/temp      write temporary files
CATALINA_BASE/work      write compiled JSPs/session work
CATALINA_BASE/webapps   read/deploy WARs per Host policy
~~~

Tomcat should not run as `root` or an admin account in production by default. Test **using the real service account identity** (permissions to read keystores, write `logs`/`work`/`temp`, bind ports) in an equivalent sandbox; passing `configtest` as `root` masks permission errors for the service user.

### 5.3. Consistent JVM Options

Illustrative startup options:

~~~sh
CATALINA_OPTS="$CATALINA_OPTS -Xms512m -Xmx1024m"
CATALINA_OPTS="$CATALINA_OPTS -Dfile.encoding=UTF-8"
export CATALINA_OPTS
~~~

Heap sizes above are staging illustrations. Under Windows Service, `systemd`, Docker, or Kubernetes, `setenv.sh` may **not be sourced** if the launcher bypasses `catalina.sh`. Inspect actual JVM arguments, startup environment, and user permissions rather than assuming `setenv.sh` took effect merely because it exists.

### 5.4. Check Ports Before Startup

Never assume 8080 is free. Inspect listeners on Linux:

~~~sh
ss -lnt
~~~

or PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen
~~~

Match both port *and bind address* (`127.0.0.1`, `0.0.0.0`, IPv6) plus the owning process. Never kill a process listening on a port simply because it collides with Tomcat config; it may be another production service.

## 6. Static Testing for XML and Policy-Driven Configuration

### 6.1. Well-Formed XML Is Step One

`server.xml`, `context.xml`, and `web.xml` can suffer syntax errors like unclosed tags or duplicate attributes. Run a safe XML parser in CI:

~~~sh
xmllint --noout "$CATALINA_BASE/conf/server.xml"
~~~

This requires `xmllint` in a trusted environment; it is not bundled with Windows or Tomcat. For untrusted XML inputs, disable external entity resolution and network access in your XML parser policy to prevent XXE.

**Limitation:** Well-formed XML does not guarantee Tomcat accepts `className` or attribute values. A typoed Valve class, nonexistent Executor name, mismatched certificate alias, or unexpected default still passes XML syntax checks.

### 6.2. Syntax Error Example

~~~xml
<!-- Invalid: Connector tag is not closed properly -->
<Connector port="8080"
           protocol="HTTP/1.1"
<Engine name="Catalina" defaultHost="localhost">
~~~

An XML parser catches this immediately, and `configtest` cannot load the file.

### 6.3. Example of Valid XML with Wrong Operational Intent

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           maxThreads="200" />
~~~

This XML is valid, yet if Tomcat uses a shared `Executor`, `maxThreads` on the `Connector` may have no effect. A syntax-only test does not know whether operations expects an internal pool or a shared `Executor`.

Another example: `Host` sets `autoDeploy="false"`; a WAR copied into `appBase` after startup has no manual deployment trigger. The XML is completely valid, yet the Context never appears.

### 6.4. Property Substitution and Secrets

Tomcat config may use property substitution via Catalina properties or system properties depending on mechanism and version—for ports, paths, or certificate files. A CI parser reading raw XML does not see what values the live process injects.

To test completely, verify the **resolved configuration** at runtime or start a sandbox with equivalent env/secret injection without printing secrets into logs. Never embed real passwords in XML examples committed as production config.

### 6.5. Static Security Checks

Automated config policy checks can verify:

- `TRACE` and directory listings are disabled unless explicitly intended.
- AJP is not public, requires a `secret`, and accepts traffic only from trusted proxies.
- Tomcat shutdown port is not public; `port="-1"` may be used per policy.
- Tomcat Manager and Host Manager are never exposed on the Internet.
- HTTP/HTTPS Connector bind addresses match network architecture.
- Realms and Valves do not permit authn/authz bypasses.
- `Host` `deployOnStartup`/`autoDeploy` match the release workflow.
- TLS protocols, certificates, keystore aliases, and secret sources comply with policy.
- File permissions are strict; keystores and private keys are never world-readable.

Never hardcode every Tomcat default into static rules without checking your exact Tomcat 10.1 patch and organizational security requirements.

## 7. `catalina configtest`: What It Checks and What It Misses

Tomcat provides a **`configtest`** command in Catalina's startup CLI. It is a pre-release configuration check especially useful for catching malformed XML and certain component load/init errors.

### 7.1. Linux/macOS

~~~sh
export CATALINA_HOME=/opt/tomcat-10.1
export CATALINA_BASE=/srv/tomcat/test-instance
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

If it fails, capture exit code and error output; if it PASSES, still run startup and HTTP smoke tests. Never assume `configtest` launches an isolated production Tomcat suitable for load testing.

### 7.2. Windows

~~~powershell
$env:CATALINA_HOME = 'C:\tomcat\apache-tomcat-10.1'
$env:CATALINA_BASE = 'C:\tomcat\instances\test'
& "$env:CATALINA_HOME\bin\catalina.bat" configtest
$code = $LASTEXITCODE
Write-Output "Tomcat configtest exit code: $code"
if ($code -ne 0) { throw "configtest failed" }
~~~

PowerShell should not infer success from an `INFO` log line; check `$LASTEXITCODE` and inspect diagnostics. Across launchers/versions, also check STDERR/logs because some config mistakes emit warnings without returning a non-zero exit code.

### 7.3. How Far Does `configtest` Go?

Per Catalina's startup API, `configtest` exercises the configuration load/parse path. It can instantiate server/container objects and emit logs/warnings as classes load, so **do not** treat it as a completely side-effect-free XML linter.

However, `configtest` **does not replace full `start()` and live request handling**. It does not prove:

1. HTTP, HTTPS, or AJP ports actually bind in the live environment.
2. Reverse proxies or load balancers can reach Tomcat.
3. WARs deploy and `ServletContextListener`s initialize cleanly.
4. Filter and Servlet mappings register and serve requests properly.
5. JNDI `DataSource`s actually borrow database connections.
6. Client TLS hostname, certificate chain, and SNI handshakes succeed.
7. The JVM has enough memory/threads and stays healthy post-startup.
8. Application readiness is satisfied.

A solid test gate requires **`configtest` PASS + sandbox startup PASS + health/contract tests PASS**, not `configtest` PASS alone.

### 7.4. Inspect Warnings, Not Only Exit Codes

Cases where XML syntax is valid yet semantics fail:

- A Tomcat component attribute is misspelled, ignored, and silently falls back to default.
- A custom `Valve` or `Realm` class is absent from the effective classpath.
- A `Connector` references a nonexistent `Executor` name.
- A Context descriptor sits under the wrong `Host`.
- A TLS keystore alias misses the intended certificate.
- Host/Context WAR naming collisions.

Depending on the error and init timing, warnings/errors appear in logs or only fail at startup. Pipelines should scan output for known-dangerous log messages alongside live smoke tests. Do not naively fail builds on every occurrence of `WARNING` without justification; maintain a documented allowlist/denylist.

### 7.5. Modify Only in Staging Before Testing

Never edit production `server.xml`, run `configtest`, and assume restarting anytime is safe. `configtest` must run on the fully assembled deployment config with secure secret injection inside a sandbox/test `CATALINA_BASE`.

Avoid running `configtest` concurrently with a startup test if both share `logs`/`work`/`temp` or files inside an unisolated `CATALINA_BASE`.

### 7.6. Negative Test Example

In a **copy of staging config**, intentionally break an XML tag so it is not well-formed, then run `configtest`:

~~~text
Expected:
  EXIT != 0 or logs show parsing/startup failure flagged FAIL by the test harness
  Zero production configs modified
  Config copy restored after the test
~~~

Negative tests require independent oracles and teardown cleanup. Never break `server.xml` on a live node serving traffic just to "see if `configtest` catches it."

## 8. Tomcat Startup Lifecycle and Checkpoints

A simplified model of startup:

~~~mermaid
flowchart TD
    A["Scripts/service manager launch JVM"]
    B["Bootstrap + Catalina classloader setup"]
    C["Parse server.xml: Digester builds Server/Service/Connector..."]
    D["Catalina.load(): initialize server components"]
    E["Server.start(): Engine/Host/Connector lifecycle"]
    F["Host deploys webapps: Contexts and WAR init"]
    G["Servlet initializer/listener/filter setup"]
    H["Connector serves real HTTP requests"]
    I["Readiness and traffic through LB"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
~~~

Exact ordering of connector binds, context deployments, and log messages varies by lifecycle component, Tomcat version, Host config, and concurrency; this diagram illustrates **logical verification steps**, not a strictly sequential event trace.

### 8.1. Test the Real Launcher

At least four launch paths exist:

- Shell scripts: `catalina.sh run/start`, `startup.sh`.
- `systemd`/init wrappers invoking `catalina.sh` or `java` directly.
- Windows Service wrapper / Procrun.
- Container entrypoints / Kubernetes workloads.

Each differs in env vars, working directory, stdout/stderr handling, restart policies, and shutdown behavior. Test using the same launch mechanism production uses so service-manager quirks are caught early.

### 8.2. JVM Process Exists Does Not Mean Ready

A command like:

~~~sh
pgrep -f org.apache.catalina.startup.Bootstrap
~~~

finds a PID containing `Bootstrap` on its command line, yet may fail for service wrappers or embedded Tomcat; treat it purely as a clue. Even a live process never proves the HTTP Connector is listening.

### 8.3. Connector Bound While WAR Fails

Tomcat allows one Context to fail startup while the server, Connector, and sibling Contexts keep serving HTTP. The overall startup log may even print "Server startup in ... milliseconds" while `/orders` failed and clients see `404` or `503`.

CI should verify **the expected Context inventory** and every individual app rather than hitting only `ROOT` or Tomcat's default page.

### 8.4. WAR Deployed Does Not Mean Application Ready

For example, a `ServletContextListener` may launch background migrations, cache warm-ups, or lazy DB pool initialization; completing WAR deployment does not guarantee those side effects are done.

For apps with external dependencies, readiness contracts should check essential resources within system tolerances without causing every liveness probe to hammer the database simultaneously during an outage.

### 8.5. Failures in One Layer Manifest in Another

| Actual Root Cause | User-Visible Symptom | Test Step That Catches It |
|---|---|---|
| Missing Java runtime API or class file version | `503`/`404` after deploy | Service startup logs / classloading |
| Port 8080 already occupied | Connection refused / proxy `502` | Bind check + Catalina logs |
| TLS cert hostname mismatch | Browser certificate warning | TLS handshake / hostname verification |
| Filter init failure | Context unavailable | WAR startup / Filter logs |
| Missing JNDI Resource | HTTP `500` on DB-backed endpoint | JNDI smoke / borrow test |
| Reverse proxy rewrites path wrongly | HTTP `404` despite working internally | End-to-end test via proxy |
| LB ignores readiness | Traffic hits unready node | LB readiness / config test |

## 9. Controlled Startup of a Test Instance

### 9.1. Using `catalina.sh run` in the Foreground

In an isolated sandbox:

~~~sh
export CATALINA_HOME=/opt/tomcat-10.1
export CATALINA_BASE=/srv/tomcat/test-instance
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Foreground mode streams startup output directly and stops cleanly with the session. Never target production `CATALINA_BASE` or live user ports. In non-interactive CI, use a service/container harness managing process ownership, timeouts, and cleanup.

### 9.2. `startup.sh` Returning Does Not Mean Startup Finished

`startup.sh` forks background startup and returns immediately to the shell. Its exit code merely confirms the launch was requested, not that Connectors are listening or WARs are ready.

Follow launch with independent checks:

~~~text
Process stays alive past startup grace window
Expected bind address/port has an active listener
HTTP/HTTPS request connects and returns expected status
Context/WAR startup logs show no fatal errors
Readiness contract passes
~~~

### 9.3. Isolate Each Test `CATALINA_BASE`

To avoid collisions, give each test instance its own `conf`/`logs`/`temp`/`work`/`webapps`, distinct ports, and zero writes to shared production files. Never reuse a production `CATALINA_BASE` while temporarily editing ports in its `server.xml`.

### 9.4. Bound Every Startup Pass with a Timeout

Depending on WAR size and migrations, startup may take 5 seconds or several minutes. Pipelines need a startup deadline derived from baselines and percentiles, combining logs with readiness polling. Exceeding the deadline must fail or trigger triage—never wait forever.

Too short a deadline makes tests flaky; too long masks hangs. Track startup duration across WAR releases to catch regressions.

### 9.5. Stop and Cleanup Are Part of the Test

After smoke tests complete:

- Send shutdown/drain via the container's normal mechanism.
- Verify ports are released and the process exits cleanly.
- Check stdout/logs for unclosed resources.
- Remove test artifacts and temp files per policy.
- Never kill unrelated Tomcat instances just because their process name is `java`.

In CI containers, orchestrators handle cleanup; on VMs, track the exact PID owned by the test harness or manage via `systemd`/service manager.

## 10. Verifying Port Bindings, Networking, and Connectors

Tomcat may run without listening on the expected IP address or port. Test live network endpoints, not `server.xml` alone.

### 10.1. Checking Local Listeners

Linux:

~~~sh
ss -lnt
curl --connect-timeout 2 --max-time 5 -i http://127.0.0.1:8080/
~~~

Windows:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 8080
curl.exe --connect-timeout 2 --max-time 5 -i http://127.0.0.1:8080/
~~~

HTTP `404` on `ROOT` does not mean startup failed if no `ROOT` webapp is deployed. Test the real application path, e.g. `/orders/health`, instead of `/`.

### 10.2. Binding `127.0.0.1` vs. `0.0.0.0`

A Connector configured as:

~~~xml
<Connector address="127.0.0.1" port="8080" protocol="HTTP/1.1" />
~~~

passes loopback health checks while refusing requests from a reverse proxy on another host. That is **correct** when the proxy shares the host; if the proxy sits on another host, select the listening address and firewall policy to match your architecture.

Binding `0.0.0.0` listens on every available IPv4 interface; verify network exposure rather than assuming "all interfaces" is safe.

### 10.3. Testing Multiple Connectors

A `Server` may expose HTTP 8080, HTTPS 8443, and AJP 8009 (if used). Test each Connector's protocol, bind address, and secret policy individually. One healthy Connector never proves sibling Connectors started cleanly.

### 10.4. `maxThreads`, `maxConnections`, `acceptCount`

Distinguish these parameters:

- `maxThreads` caps request-processing threads in the Connector's internal pool.
- `maxConnections` governs concurrent connections accepted/handled by the Connector per implementation.
- `acceptCount` relates to OS-constrained accept backlog when the connector hits connection capacity.
- When a Connector references a shared `Executor`, `maxThreads` on the Connector may be ignored; inspect the effective `Executor`.

Startup smoke tests cannot verify high-load throughput or queuing. Use staging load tests, JMX metrics (`currentThreadsBusy`, `requestCount`, `errors`), and proxy timings after verifying startup.

### 10.5. HTTP Status Codes Are Contract-Specific

Contract assertions:

| Endpoint | Expected Result | Explanation |
|---|---|---|
| `/orders/health/live` | HTTP 200 when app is alive | Does not require all external dependencies |
| `/orders/health/ready` | HTTP 200 when ready for traffic | `503` when unready per contract |
| `/orders/nonexistent` | 404 | Confirms Context routing works |
| Unauthorized `/manager/html` | 401/403 or unrouted | Admin console not accidentally public |
| `/orders/WEB-INF/web.xml` | Must never return file contents | Enforces Servlet security boundary |

Choose your application's actual URLs and health mechanism; Tomcat does not provide `/orders/health/live` or `/ready` out of the box.

### 10.6. Readiness with `Host` Headers and Virtual Hosts

If an `Engine` defines multiple named `Host`s, requests to an IP or `localhost` without the matching `Host` header land on `defaultHost` instead of your target webapp.

Testing an internal virtual host:

~~~sh
curl --resolve orders.example.internal:8080:127.0.0.1 \
     -i http://orders.example.internal:8080/orders/health/ready
~~~

This tests `Host`-based routing against the same TCP endpoint without replacing final DNS/proxy tests. Never rely on untrusted client `Host` headers for authorization decisions.

## 11. Testing TLS/HTTPS: Beyond "Port Is Open"

For HTTPS, TCP connectivity is just step one. Clients also require TLS negotiation, a valid certificate chain, hostname matching, keystore/key integrity, protocols/ciphers, SNI, and possibly client certificates (mTLS).

### 11.1. Sample Tomcat 10.1 TLS Configuration

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/https.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_MANAGED_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

This illustrates structure, not hardcoding production passwords. Tomcat's JSSE and OpenSSL implementations vary in TLS attributes by config style and keystore format; consult Tomcat 10.1 docs for your exact release and inject passwords via a managed secret provider.

### 11.2. Inspecting the Keystore Before Startup

~~~sh
keytool -list -v -storetype PKCS12 \
        -keystore /srv/tomcat/test-instance/conf/https.p12
~~~

`keytool` can prompt interactively instead of putting passwords on the CLI. In CI, inject secrets cleanly and restrict logs; never echo passwords. Check aliases, private key entries, validity dates, and chains matching SNI hostnames.

### 11.3. Testing Handshake, SNI, and Hostname from Clients

In staging:

~~~sh
openssl s_client -connect 127.0.0.1:8443 \
        -servername orders.example.internal \
        -verify_hostname orders.example.internal
~~~

`s_client` reveals the served certificate and TLS negotiation details. However, handshake completion **does not automatically verify** full chain/hostname policy across all OpenSSL versions/flags; check verify return codes, pass trust anchors explicitly, and verify with a real HTTPS client.

Example with an approved internal CA:

~~~sh
curl --cacert /secure/ca/staging-ca.pem \
     --resolve orders.example.internal:8443:127.0.0.1 \
     -i https://orders.example.internal:8443/orders/health/ready
~~~

Never treat `curl -k`/`--insecure` as a PASSing TLS test: it disables verification and hides expired, wrong-host, or untrusted certificates.

### 11.4. Scenarios to Test

| Scenario | Expected Outcome |
|---|---|
| Valid hostname, trusted chain, unexpired cert | HTTPS succeeds |
| Wrong certificate hostname | Verifying client rejects |
| Expired certificate | Client rejects per trust policy |
| Missing or unreadable keystore file | Connector init/start fails with clear diagnostics |
| Wrong keystore password | Cert/key init fails loudly without silent fallback |
| Wrong alias or missing private key | Cannot serve intended cert; startup/handshake error |
| SNI hostnames A and B | Each hostname receives its configured certificate |
| HTTP/2 intentionally enabled | Client negotiates ALPN `h2` if server/proxy supports |
| Deprecated TLS protocols disabled | Handshake rejected |

Run negative TLS tests in staging or against simulated clients—never alter or break production keystores.

### 11.5. TLS Termination at a Reverse Proxy

When browsers speak HTTPS to a load balancer that dials Tomcat over HTTP 8080, test two distinct zones:

~~~mermaid
flowchart LR
    B["Client HTTPS"]
    P["LB/Ingress TLS certificate"]
    T["Tomcat HTTP 8080"]
    A["WAR"]
    B -->|"TLS + hostname verification"| P
    P -->|"Controlled internal HTTP"| T
    T --> A
~~~

Test both the proxy's certificate and the forwarded headers, `Secure` cookies, and redirect URLs observed by the app. Never force Tomcat to serve HTTPS on 8443 merely because the external edge listens on 443.

### 11.6. Do Not Overlook mTLS

If Tomcat or the proxy requires client certificates:

- Positive: Authorized, trusted client certificates are accepted.
- Negative: Missing, expired, or untrusted certs are rejected.
- Prove identity/authorization mapping works; a valid certificate alone does not grant admin access.
- Never export private keys into logs or tickets while debugging.

## 12. Testing AJP and Reverse Proxy Boundaries

AJP is a proxy-to-Tomcat protocol used in certain deployments, not HTTP. Never run HTTP `curl` directly against an AJP port and conclude AJP is broken.

### 12.1. What to Check

1. The AJP Connector is enabled **only when needed** and bound to an appropriate address.
2. `secretRequired` and `secret` are configured per Tomcat 10.1 requirements, unless a verified alternative architecture is documented.
3. Only trusted proxies have TCP access to the AJP port; never expose it to the Internet.
4. The proxy sends the matching `secret` and allowlisted request attributes.
5. Host/context mapping, client IP, and trusted headers propagate cleanly.
6. Proxy failures or secret mismatches reject requests instead of bypassing security.

### 12.2. Conceptual AJP Configuration Example

~~~xml
<Connector port="8009"
           protocol="AJP/1.3"
           address="127.0.0.1"
           secretRequired="true"
           secret="REPLACE_WITH_SECURE_SHARED_SECRET" />
~~~

This works only when proxy and Tomcat share a host or network namespace. If the proxy sits on another host, `127.0.0.1` is unreachable from it. Never swap to `0.0.0.0` just to make connections work without firewalls/ACLs and trust boundaries.

### 12.3. Testing Through the Real Proxy Path

Send HTTP requests to the proxy endpoint and verify status, `Host`, context path, `Secure` cookies, and remote-user policy. Inspect Tomcat AJP Connector logs and metrics. Seeing port 8009 `LISTEN` never proves the secret or auth policy is enforced.

### 12.4. Negative Security Tests

In a sandbox, configure the proxy with a wrong secret or an unlisted source; requests must be rejected per policy. Never probe external AJP servers you do not manage, and never print shared secrets in examples or CI stdout.

## 13. Testing `Host`, `Context`, and WAR Deployment

Tomcat nests `Server → Service → Engine → Host → Context`. A WAR can load into an unexpected `Host`, receive a different Context path, or be overridden by a descriptor.

### 13.1. Filename-to-Context Mapping

| Sample Artifact | Context Path Created by Auto-Deploy |
|---|---|
| `ROOT.war` | `/` (root context) |
| `orders.war` | `/orders` |
| `orders#api.war` | `/orders/api` |
| `orders##v2.war` | `/orders` with version `v2` in parallel deployment |

Version paths and naming conventions follow Tomcat deployment rules; when using external Context descriptors, mappings may be governed by the descriptor rather than the WAR filename alone.

### 13.2. Testing Context Paths via Real Endpoints

Assuming `orders.war` exposes `GET /health`:

~~~sh
curl --fail-with-body --max-time 5 \
     http://127.0.0.1:8080/orders/health
~~~

`--fail-with-body` requires a fairly recent `curl`; on older CI toolchains use `-f` with suitable assertions. Getting 404 on `/health` while getting 200 on `/orders/health` often means you simply omitted the Context prefix.

### 13.3. `Engine` `defaultHost` and Virtual-Host Requests

If `Engine` sets `defaultHost="localhost"` while `orders.example.internal` defines its own `Host` and WAR, requests to `127.0.0.1` may miss that `Host`. Use `curl --resolve` as in Section 10 to test `Host` routing, then verify proxy forwarding.

### 13.4. Context Descriptor Conflicts

Tomcat may load Context config from:

~~~text
conf/Catalina/localhost/orders.xml
webapps/orders.war
WEB-INF/web.xml
META-INF/context.xml inside the WAR (if permitted by Host policy)
~~~

Notice **precedence and roles differ**: `web.xml` describes the Servlet application, whereas Context descriptors define container resources and Context settings. Never declare conflicting definitions for the same Context path across multiple locations expecting Tomcat to guess your intent.

### 13.5. Default `webapps` Are Not a Test for `orders`

A Tomcat distribution may ship `ROOT`, `docs`, `examples`, `manager`, or `host-manager`. Receiving 200 from Tomcat's default page—or 404 when `ROOT` is absent—proves nothing about `orders.war`. Test the target Context and inspect app startup logs.

### 13.6. Checking Classloaders and Library Scopes

On Tomcat 10.1, WARs use Jakarta Servlet APIs. Legacy WARs built against Tomcat 9's `javax.servlet.*` will fail. Verify:

- Target JDK bytecode version.
- `WEB-INF/classes` and `WEB-INF/lib` contain required application libraries.
- No incompatible Servlet container implementation JARs slipped into `WEB-INF/lib`.
- JNDI JDBC drivers sit in the classloader managed by the factory.
- `ServletContainerInitializer`s, filters, and annotations were scanned cleanly.

A `ClassNotFoundException` may surface after the WAR file deploys yet before any servlet serves requests. Inspect root causes rather than stopping at HTTP 404.

### 13.7. Auto-Deploy Is Not Guaranteed

If `Host` sets `autoDeploy="false"` and `deployOnStartup="false"`, copying a WAR into `appBase` does not automatically create a Context. Production may use Manager text APIs, external Context descriptors, orchestrators, or controlled restarts.

Test the **actual chosen deployment method** and executor permissions. Never enable `autoDeploy` solely to make a smoke test pass when production policy forbids it.

### 13.8. Multiple WARs in One JVM Affect Each Other

One WAR with a broken `ServletContextListener` may fail while sibling Contexts keep serving. Conversely, one WAR allocating excessive memory or threads on startup can starve the entire JVM.

Maintain an expected Context inventory and per-app acceptance gates. When hosting multiple WARs in one JVM, inspect logs per Context name rather than blaming app B for app A's `ERROR`, or ignoring app A's failure because app B returned 200.

## 14. Servlet, Filter, Listener, and Session Smoke Tests

Once the WAR deploys, test at the Servlet specification layer:

### 14.1. Accurate Servlet Mappings

An endpoint can return 404 due to:

- Wrong Context path or `Host`.
- Mismatched Servlet URL pattern.
- Disabled annotation scanning.
- Unregistered Spring `DispatcherServlet`.
- Security filter redirecting or denying.
- Missing package scan for controllers.

Compare startup logs against live request behavior. Never tweak Connector ports to "fix" a bad URL pattern.

### 14.2. Filter Chains and Authentication

Test:

~~~text
GET /orders/public/health       -> allowed per policy
GET /orders/account            -> 401/redirect when unauthenticated
GET /orders/admin              -> 403 for insufficient role
POST /orders/checkout          -> CSRF validation per design
~~~

These statuses are illustrative; OAuth2 apps may redirect instead of returning 401. The goal is verifying policy enforcement and confirming Filters are not double-registered when packaging as a WAR.

### 14.3. Session Creation and Invalidation

Test post-login session ID rotation, `Secure`/`HttpOnly`/`SameSite` cookie flags, `maxInactiveInterval`/expiry, logout invalidation, and node-restart behavior. Across multiple Tomcat nodes, local sessions do not replicate automatically; test stickiness, clustering, or external session stores per chosen architecture.

### 14.4. Async Servlets

Endpoints using `AsyncContext.startAsync` may return responses after the initial request thread returns to the pool. Test timeouts, error dispatches, client disconnects, response completion, and cleanup. Never treat thread-return as request completion.

### 14.5. WAR Startup Hooks

`ServletContextListener`s, framework bootstrapping, migrations, and schedulers execute during Context startup, slowing or failing boot. Test startup duration, retry policies, and redeploy idempotency. An `@Scheduled` job across two nodes runs twice even if each Context starts only once.

### 14.6. Static and `WEB-INF` Security

Test:

~~~text
/orders/static/app.css                 -> 200 if resource exists and is public
/orders/WEB-INF/web.xml                -> must never return file contents
/orders/WEB-INF/classes/...            -> never public
/orders/META-INF/...                   -> never public per Servlet rules
~~~

Never build test servers by temporarily copying private files out of `WEB-INF` into a static directory intending to "move them back later"; they easily get committed or deployed by mistake.

## 15. JNDI `DataSource` and External Dependencies

Tomcat can start both Connector and Context cleanly while the application only touches its JNDI `DataSource` on the first live request.

### 15.1. Context `Resource`

Example:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders"
              username="svc_orders"
              password="REPLACE_WITH_MANAGED_SECRET"
              maxTotal="20"
              maxWaitMillis="3000" />
</Context>
~~~

This illustrates a Tomcat `DataSource` config. Never embed real secrets in repositories, command output, or public docs. If using a different pool factory, match its attributes.

### 15.2. Three Distinct Verification Levels

| Level | Test | What It Proves |
|---|---|---|
| JNDI binding exists | Lookup `java:comp/env/jdbc/OrdersDB` | Resource name and factory registered |
| Borrow Connection | `dataSource.getConnection()` | Pool can reach the DB right now |
| Business SQL | `SELECT 1` or app-safe transactional query | Query semantics and DB permissions |

Never run mutating queries on production just to test connectivity. Likewise, `SELECT 1` proves basic connectivity only, not migrations, schema compatibility, or business permissions.

### 15.3. Global `ResourceLink`

When resources live in `GlobalNamingResources`, each consuming webapp needs a matching `ResourceLink`:

~~~xml
<Context>
    <ResourceLink name="jdbc/OrdersDB"
                  global="jdbc/GlobalOrdersDB"
                  type="javax.sql.DataSource" />
</Context>
~~~

`NameNotFoundException` points to a wrong local binding or Context descriptor; `SQLException` during `getConnection()` points to pool, driver, auth, network, or DB issues. Each requires a different diagnostic path.

### 15.4. Does a Down Database Fail Startup?

Not always. A `DataSource` may initialize lazily and fail only upon borrowing a connection. Conversely, framework migrations may fail startup fast when a DB is required. Define readiness policy per app rather than assuming one behavior fits all WARs.

### 15.5. Dependencies to Scope-Test

- Redis or session stores if auth requires external state.
- Message brokers or JNDI JMS resources if used.
- DNS and TLS for remote HTTP services.
- Filesystem, mount, or bucket permissions for uploads.
- Certificate and private key secret mounts.
- Config servers or service discovery.

Never make every 1-second liveness probe ping the entire distributed stack: that creates cascading failures and worsens dependency outages.

## 16. Logs Are Startup Evidence, Not Just Post-Mortem Tools

Tomcat uses JULI logging, routing to files, stdout, `systemd` journal, or container log aggregators depending on the launcher. Webapps may use SLF4J, Logback, or Log4j2 separately.

### 16.1. Common Log Sources

~~~text
CATALINA_BASE/logs/catalina.YYYY-MM-DD.log
CATALINA_BASE/logs/localhost.YYYY-MM-DD.log
CATALINA_BASE/logs/localhost_access_log.YYYY-MM-DD.txt
stdout/stderr: catalina.out, journald, or container logs per setup
application-specific log destination
~~~

Exact filenames and patterns depend on `conf/logging.properties` and `AccessLogValve`; never assume every Tomcat setup produces `catalina.out` or `localhost_access_log`. Check your service manager logging config to locate actual outputs.

### 16.2. Startup Log Entries to Inspect

- Java/Tomcat versions, `CATALINA_BASE`, and startup environment.
- `Catalina.load` and Server/Service initialization.
- `ProtocolHandler` init/start for each Connector.
- `HostConfig` deploying Contexts and WARs.
- `ServletContextListener` / framework `ApplicationContext` startup.
- JSP scanning, classloading, or listener/filter registration errors.
- Keystore/`SSLContext` init, AJP secret/Connector config.
- JNDI Resource factory and `DataSource` initialization timing.

Never equate "no `ERROR` in stdout" with success if JULI logs errors to another file or logging configuration failed.

### 16.3. Classifying Startup Log Errors

| Marker | What to Investigate |
|---|---|
| `SEVERE` / `Error starting child` | A Context, Host, or Service may have failed startup |
| `LifecycleException` | A lifecycle component failed init or start |
| `BindException` | Port/address already bound or permission denied |
| `ClassNotFoundException` / `NoClassDefFoundError` | Missing library, classloader, JDK, or namespace conflict |
| `UnsupportedClassVersionError` | WAR/JAR compiled for newer Java than runtime |
| `NamingException` / `NameNotFoundException` | JNDI Resource name, link, or factory mismatch |
| `SSLHandshakeException` / `UnrecoverableKeyException` | TLS keystore/truststore, alias, or permissions |
| `IllegalArgumentException` during config parse | Invalid attribute/value or broken property substitution |
| JDBC `SQLException` | DB auth, network, pool, or query issue (not necessarily JNDI name) |

One error line does not automatically mean every WAR failed; identify the affected component, Context, or Connector and check whether requests succeed.

### 16.4. Never Parse Logs with One Brittle Regex

Tomcat log formats and wording shift across versions and locales. CI may scan for known fatal exceptions alongside effective config, yet should treat **passing HTTP probes** and **Context inventory** as primary oracles rather than grepping for an exact `"Server startup in ..."` string.

### 16.5. Verify `AccessLogValve` Actually Writes

If architecture requires access logs, send a test request and verify a record appears with method, path, status, and duration in the approved format. Never log `Authorization`, `Cookie`, tokens, or PII in access logs. If log shippers fail to collect records, the app may run while operational readiness fails.

### 16.6. Startup Log Privacy

Startup exceptions can expose JDBC URLs, JNDI names, stack traces, and filesystem paths; test frameworks should retain sanitized excerpts under access/retention controls. Never print full JVM flags when secrets appear on command lines.

## 17. Testing with `systemd` on Linux

In Linux production, Tomcat usually runs under a dedicated service account and `systemd` unit. Testing from a developer shell misses `systemd`'s distinct environment, working directory, permissions, and resource limits.

### 17.1. Checking Service Health and Logs

Example for `tomcat-orders.service`:

~~~sh
systemctl status tomcat-orders.service
systemctl is-active tomcat-orders.service
journalctl -u tomcat-orders.service --since "15 minutes ago" --no-pager
~~~

Unit names, privileges, and `journald` permissions vary by host. Never run `systemctl restart` on production for ad-hoc testing without a change window and authorization.

### 17.2. Unit Settings to Verify

| Unit Setting | Impact When Misconfigured |
|---|---|
| `User`/`Group` | Cannot read certs/conf or write `work`/`logs` |
| `Environment`/`EnvironmentFile` | Wrong JVM opts, `CATALINA_BASE`, secrets, or paths |
| `ExecStart` | Points to wrong `CATALINA_HOME` or missing script |
| `WorkingDirectory` | Relative config paths resolve wrongly |
| `Type` | `systemd` misinterprets readiness and process lifecycle |
| `Restart`/`RestartSec` | Crash loops or fast restarts masking failures |
| `TimeoutStartSec`/`TimeoutStopSec` | Kills initializing/deploying apps or aborts cleanup |
| `LimitNOFILE`/`TasksMax`/`MemoryMax` | Resource exhaustion under load |
| `ProtectSystem`/`ReadWritePaths` | Blocks writes to `temp`/`work`/`logs` if sandbox is too tight |

Never guess `Type=forking` vs. `simple` without checking whether the launcher runs foreground or forks. If a wrapper forks without tracking the PID accurately, `systemd` can misreport `active` or fail to stop child processes.

### 17.3. Restart Policy Is Not Readiness

`systemd` reports `active` whenever the Java process exists. If the Connector binds while the WAR fails, the unit stays `active`. Enforce app-level readiness probes and LB admission policies outside `systemd` state.

### 17.4. Startup Timeouts

If a WAR spends minutes migrating or warming caches, `TimeoutStartSec` may expire early, or `simple` units may report started prematurely. Test realistic startup durations, pick matching timeouts, and move non-critical work off the startup path where feasible.

### 17.5. `systemd` Cleanup

Verify stop hooks, Executor shutdowns, and DB pool closures; after `systemctl stop` in a sandbox, confirm ports release and zero orphan workers linger. Never declare clean shutdown solely because `systemctl` exited 0; inspect logs and processes.

## 18. Windows Services and `catalina.bat` Differ

On Windows, Tomcat often runs via a service wrapper (Procrun) that bypasses `catalina.bat` startup logic.

### 18.1. Checking Service Configuration

~~~powershell
Get-Service -Name 'TomcatOrders'
sc.exe qc TomcatOrders
~~~

Service names are illustrative. On Windows, `sc.exe` is the OS binary; in PowerShell avoid bare `sc`, which aliases `Set-Content`.

### 18.2. Checking Windows Service JVM Options

Do not assume `CATALINA_OPTS` in `setenv.bat` applies to the Windows Service wrapper. Inspect the service/Procrun JVM settings or live process command-line options with authorized tools. A Windows Service defines its own `Jvm`, `JvmOptions`, startup/shutdown classes, and `WorkingPath`.

### 18.3. Testing File and Keystore Permissions

Services running as `LocalService`, `NetworkService`, or a domain service account hold different privileges from an administrator's terminal. A key in the Windows Certificate Store or PKCS12/JKS file readable in your shell may fail under the service account. Test startup under the real service identity to verify private-key ACLs.

### 18.4. Windows Paths with Spaces and Escaping

Example paths:

~~~text
C:\Program Files\Apache Software Foundation\Tomcat 10.1
C:\tomcat\instances\orders
~~~

Quote paths properly in service configs and scripts. Backslashes or spaces in paths are never a reason to move secrets into a public directory to avoid permission errors.

### 18.5. Testing Shutdown and Restart

Use the service manager only in an authorized sandbox:

~~~powershell
Stop-Service -Name 'TomcatOrders'
Start-Service -Name 'TomcatOrders'
~~~

These commands illustrate testing, never to run blindly on live traffic nodes. Post-restart, verify the new PID/JVM, ports, HTTPS, WAR readiness, and logs.

## 19. Docker/Kubernetes: Startup Tests in Orchestrated Environments

A container image can pack the right WAR and Tomcat version yet fail under cluster security contexts, volume mounts, env vars, and resource limits.

### 19.1. Do Not Stop at `docker build`

~~~text
Image build success
    != Container starts
    != Tomcat Connector ready
    != WAR healthy
    != Kubernetes Service endpoint healthy
~~~

Building verifies only image assembly; run and deployment tests are still required.

### 19.2. File Paths and Non-Root Users

Images commonly lay out:

~~~text
/usr/local/tomcat/
  conf/
  webapps/
  logs/
  temp/
  work/
~~~

This is common across official Tomcat images, though not universal. Under `runAsNonRoot`, check ownership and write permissions on `logs`/`temp`/`work`/`webapps` per Host deploy policy.

Never test an image as `root` and deploy it to production as non-root without testing the matching `securityContext` user.

### 19.3. Kubernetes Probes

Conceptual example:

~~~yaml
startupProbe:
  httpGet:
    path: /orders/health/startup
    port: 8080
  periodSeconds: 5
  failureThreshold: 30
readinessProbe:
  httpGet:
    path: /orders/health/ready
    port: 8080
  periodSeconds: 5
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /orders/health/live
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
~~~

These URLs **do not exist by default** in Tomcat; apps must implement or configure matching health endpoints. Time thresholds are illustrative and must be tuned from real startup distributions and SLOs.

### 19.4. Never Blindly Set Readiness Equal to Liveness

If the database goes down, readiness should turn false so traffic stops hitting unready Pods. If liveness also fails on external DB outages, Kubernetes enters a restart loop across every Tomcat Pod, wiping logs and in-flight work without fixing the DB.

Liveness signals unrecoverable process wedging; readiness signals ability to serve; startup probes guard initial warm-up.

### 19.5. Graceful Shutdown

On Pod termination, readiness/draining, `SIGTERM`, and `terminationGracePeriodSeconds` must give in-flight requests time to finish safely and let Servlet listeners and pools clean up. Too short a grace period triggers `SIGKILL` before WAR shutdown completes, losing in-memory sessions and request state.

### 19.6. Version and Artifact Identity

Pin Tomcat image digests and JDK versions, and confirm the deployed WAR checksum. When floating tags auto-update upstream, CI `configtest` may run against a different image than production. Emit build metadata into deployment logs/metrics to audit consistency.

### 19.7. Container Observability

Cluster logging often captures stdout/stderr while Tomcat JULI writes unshipped local files. In tests, send a request and confirm startup, access, and error logs reach the log collector without enabling secret-leaking debug logs.

## 20. Testing Resource Limits and Post-Startup Stability

A Tomcat process can boot cleanly under zero load and collapse as traffic arrives. Follow smoke tests with a staging capacity baseline.

### 20.1. Core Resource Constraints

| Resource | Common Imbalance | Observation |
|---|---|---|
| Heap | `OutOfMemoryError: Java heap space`, GC pressure | JMX / JFR / GC logs |
| Native memory | Direct buffers, metaspace, thread stacks | RSS / native memory / JVM diagnostics |
| Request workers | `currentThreadsBusy` near cap | Tomcat ThreadPool / Executor metrics |
| TCP connections | `maxConnections` / backlog saturation | Connector / OS / proxy metrics |
| JDBC pool | `Active == max`, rising waiters | Pool / JNDI metrics |
| HTTP client pool | Acquire waits, socket timeouts | HTTP client metrics / traces |
| File descriptors | `Too many open files` | OS limits / FD count |
| Disk | `logs`/`work`/`temp` full | Disk usage, fs permissions / quotas |
| CPU / GC | Startup warm-up or hot paths | CPU profiling / JFR / GC logs |
| Threads / PIDs | `unable to create native thread` | Thread count, cgroup PID limits |

### 20.2. Warm-Up Differs from Steady State

JIT compilation, classloading, JSP compilation, Spring bean init, DB pool warm-up, and lazy caches make early requests slow. Measure startup readiness and warm-up separately so first-request latency is never reported as steady-state production p99.

### 20.3. Never Reflexively Grow Thread Pools

If 200 worker threads block waiting on a 20-connection JDBC pool, bumping `maxThreads` to 400 will not speed up the database. Use thread dumps, JDBC pool metrics, and traces to locate the bottleneck. Startup/load tests must record error rates and saturation alongside throughput.

### 20.4. Check for Leaks Across Restarts and Redeploys

Run a bounded loop:

~~~text
Start Tomcat -> deploy WAR -> smoke
Undeploy/redeploy WAR -> smoke
Repeat several times -> compare thread count/metaspace/heap
Stop Tomcat -> verify process/ports/resources released
~~~

Do not demand identical thread/heap numbers on every iteration (JIT/GC/caches fluctuate); look for monotonic growth and Tomcat leak warnings. Thread leaks often surface only after repeated redeploys.

### 20.5. Never Turn Performance Tests into Production Stress Tests

Test resource limits in a sandbox or tightly capped canary with bounded request rates and fixtures. Never trigger intentional OOMs, resource exhaustion, or port saturation on live customer nodes without an approved change/chaos plan.

## 21. Automating Preflight and Startup Smoke in CI

A solid harness is repeatable, fails unambiguously, enforces timeouts, and never touches unowned instances. The scripts below are **educational examples for a sandbox `CATALINA_BASE`**—never copy and run blindly on production.

### 21.1. Safe Test Harness Design

~~~text
Inputs:
  CATALINA_HOME, sandbox CATALINA_BASE, expected WAR Context
  expected HTTP URL, startup deadline

Actions:
  Verify paths and executable
  Catalina configtest -> assert success
  Start Tomcat test process
  Poll HTTP readiness with bounded retries
  Save sanitized logs and exit status
  Stop only the process launched by the harness

Outputs:
  PASS/FAIL + duration, version, reason
  Controlled logs
~~~

Never write scripts that `kill` every process named `java` or `rm -rf /tmp/tomcat*`. Harnesses must track the exact process/container ID they own inside isolated workspaces.

### 21.2. Bash Preflight with `configtest`

~~~sh
#!/usr/bin/env bash
set -euo pipefail

if [ -z "$CATALINA_HOME" ] || [ -z "$CATALINA_BASE" ]; then
    echo "CATALINA_HOME/CATALINA_BASE must not be empty" >&2
    exit 1
fi

test -x "$CATALINA_HOME/bin/catalina.sh"
test -f "$CATALINA_BASE/conf/server.xml"
test -d "$CATALINA_BASE/webapps"

echo "Running Tomcat configtest for test instance"
"$CATALINA_HOME/bin/catalina.sh" configtest
echo "CONFIGTEST_PASS"
~~~

This script performs **preflight only**; it does not verify ports, WARs, or readiness. With `set -u`, unset variables fail; `-z` catches declared-but-empty variables. Real harnesses must also verify resolved paths sit inside the staging workspace under the proper service user. Never run this pointing at production.

### 21.3. Bounded Readiness Polling Example

Assumes the sandbox Tomcat was **already launched** by a service/container supervisor, and the URL is an app-defined readiness endpoint:

~~~sh
#!/usr/bin/env bash
set -euo pipefail

url="http://127.0.0.1:18080/orders/health/ready"
attempt=0
limit=30
ready=0

while [ "$attempt" -lt "$limit" ]; do
    attempt=$((attempt + 1))
    if curl --silent --show-error --fail \
            --connect-timeout 1 --max-time 3 \
            --output /dev/null "$url"; then
        ready=1
        break
    fi
    sleep 2
done

if [ "$ready" -ne 1 ]; then
    echo "READINESS_FAIL after $attempt attempts" >&2
    exit 1
fi

echo "READINESS_PASS"
~~~

Here `--fail` treats HTTP 4xx/5xx as errors, suitable when readiness returns 2xx only once ready. If the contract demands exact `200` and a specific JSON payload, assert status, body, and schema explicitly rather than relying on `curl`'s exit code alone.

Never pass `Authorization: Bearer` tokens on command lines or in CI logs just to probe health. Keep health endpoints on restricted management networks without leaking sensitive data.

### 21.4. Watch the Total Deadline

30 attempts × (up to 3s curl timeout + 2s sleep) can stretch across several minutes. Enforce a **total wall-clock deadline** on the CI harness rather than per-request timeouts alone so a stuck process cannot hang indefinitely.

### 21.5. PowerShell `configtest` + Probe Example

~~~powershell
$ErrorActionPreference = 'Stop'
$homePath = $env:CATALINA_HOME
$basePath = $env:CATALINA_BASE

if ([string]::IsNullOrWhiteSpace($homePath) -or
    [string]::IsNullOrWhiteSpace($basePath)) {
    throw 'Missing CATALINA_HOME or CATALINA_BASE'
}

$scriptPath = Join-Path $homePath 'bin\catalina.bat'
if (-not (Test-Path -LiteralPath $scriptPath)) {
    throw 'Tomcat launcher not found'
}

& $scriptPath configtest
if ($LASTEXITCODE -ne 0) {
    throw 'CONFIGTEST_FAIL'
}

$url = 'http://127.0.0.1:18080/orders/health/ready'
$healthy = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $response = Invoke-WebRequest -Uri $url -TimeoutSec 3 -UseBasicParsing
        if ([int]$response.StatusCode -eq 200) {
            $healthy = $true
            break
        }
    } catch {
        # Not ready yet: retry within bounded attempts.
    }
    Start-Sleep -Seconds 2
}

if (-not $healthy) {
    throw 'READINESS_FAIL'
}

Write-Output 'READINESS_PASS'
~~~

Intended for PowerShell 5.1+ on Windows CI staging. `Invoke-WebRequest` behavior differs across PowerShell versions; verify on your actual runner. This script **does not start or stop** Tomcat; an external supervisor manages the sandbox lifecycle. Never probe production without authorization.

### 21.6. Separate `configtest` from Deployment Tests

Pipelines can organize stages as:

~~~mermaid
flowchart LR
    A["Config static review"]
    B["Catalina configtest"]
    C["Build WAR + verify archive"]
    D["Start isolated Tomcat"]
    E["HTTP + HTTPS/JNDI security smoke"]
    F["Stop & cleanup"]
    G["Canary deployment"]
    A --> B --> C --> D --> E --> F --> G
~~~

In multi-webapp organizations, WAR artifacts and Tomcat config may come from separate pipelines. Ensure integration tests **combine the exact target versions**: WAR version X deployed onto the exact Tomcat config revision Y and JDK Z headed to production.

### 21.7. Use Staging Databases and Minimal Fixtures

JNDI/DB smoke tests must never mutate production data or leave hundreds of orphaned records behind. Use dedicated test namespaces, rolled-back transactions, or clean read-only validation queries. Never run destructive migrations inside a shared CI smoke step.

## 22. Failure Injection: Verify Fail-Safe Behavior Beyond the Happy Path

Negative tests prove Tomcat and the application **reject** unsafe configs and emit actionable diagnostics. Run them only in team-owned staging/sandboxes.

### 22.1. Experiment Matrix

| Intentional Fault on Staging Copy | Expected Evidence | What Never to Do |
|---|---|---|
| `server.xml` missing closing tag | XML/`configtest` FAIL | Edit production `server.xml` |
| Connector port clashes with existing process | Startup/bind FAIL with clear log | Kill unknown host processes |
| Wrong JDK major class version | WAR `ClassVersion` ERROR | Install arbitrary JDK on production |
| Missing required keystore file | TLS Connector fails or handshake unavailable | Copy private keys into public `webapps` |
| Wrong certificate hostname | HTTPS client verification FAIL | Pass `curl -k` and mark PASS |
| AJP missing `required` secret | Connector startup rejected per policy | Disable `secretRequired` to hide error |
| Context descriptor wrong Resource name | JNDI lookup FAIL | Grant broad DB permissions recklessly |
| DB outage at readiness | Ready false; liveness obeys contract | Restart all Tomcat nodes endlessly |
| Missing WAR class / wrong Servlet version | Context deployment FAIL | Drop random JARs into Tomcat `lib` |
| Directory listing enabled contrary to policy | Security test FAIL | Expose system directories |
| Unwritable access log path | Logging/permission test FAIL | Run Tomcat as `root` |
| TLS reverse proxy missing forwarded proto | Redirect/cookie test FAIL | Trust headers from arbitrary clients |
| WAR lacks expected deployment mapping | Expected HTTP route FAIL | Blame CPU or memory |
| Executor/DB pool capped low | Saturation/trace test in staging only | Stress production |
| App leaks threads on redeploy | Resource trend/warning FAIL | Restart continuously to mask leaks |

### 22.2. Failed Startup Can Still Exit 0 at the Launcher

In some setups, a shell script or service manager returns success for "launched process" even when the WAR fails seconds later. The test oracle must check **the pair**: process lifecycle AND HTTP/Context readiness, never just start-command exit code 0.

### 22.3. One Context Failing Does Not Mean Every Connector Failed

If a WAR fails init while the HTTP Connector keeps listening, mark the **app test FAIL** without falsely claiming the Tomcat process died. Separate alerting and rollback scopes:

~~~text
Server process availability
Connector availability
Webapp Context availability
Business readiness
~~~

### 22.4. Check Startup Timeouts

A WAR legitimately taking 90 seconds to boot will fail a 30-second readiness deadline because of a bad threshold. Measure real baseline startup distributions, pick realistic deadlines, and read logs to distinguish slow-but-progressing boots from deadlocked hangs.

### 22.5. Negative Auth and Management Tests

In staging, unauthenticated requests to protected endpoints must be rejected per policy. Verify Tomcat Manager/Host Manager are unreachable outside management networks, AJP is not public, server banners are constrained per policy, and default `examples`/`docs` comply with policy.

Never brute-force passwords or send exploit payloads to unowned systems; verify declared protections within approved boundaries.

### 22.6. Test Idempotency Across Restarts

Restarting an app can re-run migrations, schedulers, or job registrations. Test repeated restarts and verify side effects (schema migrations, message subscriptions, scheduled jobs) do not duplicate unexpectedly. Clean Servlet lifecycle callbacks alone do not guarantee business idempotency.

## 23. Five Real-World Incident Scenarios to Analyze

### 23.1. Case A: `configtest` PASSES, Tomcat Fails to Listen on 8080

**Context:** CI `configtest` passes, yet staging Tomcat startup throws `BindException`.

**Evidence:** Another process already holds the Connector's IP/port. `configtest` parsed the config without binding live sockets.

**Resolution:**

1. Identify the port-owning process using authorized OS tools.
2. Check Connector address/port against environment topology.
3. Assign a dedicated staging port or update deployment config with approval.
4. Restart the sandbox and verify HTTP.
5. Add live port-bind verification after `configtest`.

Never kill an existing process without confirming ownership.

### 23.2. Case B: Tomcat Returns 200 on `ROOT`, `/orders` WAR Returns 404

**Context:** Monitoring hits `/` and sees HTTP 200, while users calling `/orders/api/orders` get 404.

**Possibilities:**

- `orders.war` was not deployed per `Host` `autoDeploy` policy.
- Context name differs (`orders##v2`, external Context descriptor).
- WAR deployed, yet `ServletContext` startup failed.
- Servlet/Controller mapping mismatch.
- Request hit the wrong virtual `Host` or proxy rewrote the path.

**Resolution:** Check Context inventory, `HostConfig` logs, Context path, and root-cause exceptions. Point readiness probes at the real app rather than `ROOT`.

### 23.3. Case C: HTTPS Port Open, Browser Shows Certificate Error

**Context:** Port 8443 is `LISTEN` and `curl -k` returns 200, yet browsers refuse the connection.

**Likely causes:** Expired cert, hostname mismatch, missing intermediate chain, or untrusted CA. `curl -k` succeeding proves nothing about TLS trust.

**Resolution:** Inspect with `keytool` and `openssl s_client` using SNI, test `curl --cacert` with hostname verification, fix chain and cert selection, and retest through the real host/proxy.

### 23.4. Case D: WAR Deploys, First Request Fails on DB

**Context:** Catalina startup logs look clean and naive readiness returns 200, yet `/orders/checkout` throws 500 with `SQLException`.

**Likely causes:** `DataSource` initializes lazily; JNDI lookup or pool borrow runs only on the first business call, or schema migrations/DB permissions are wrong.

**Resolution:** Split checks into JNDI lookup, `Connection` borrow, and safe read-only query. Update readiness to cover essential dependencies without triggering query storms.

### 23.5. Case E: Windows Service Cannot Read Keystore While `catalina.bat` Works

**Context:** Admin runs `catalina.bat run` in a terminal and HTTPS works, yet the Windows Service throws `UnrecoverableKeyException` or file permission errors.

**Possibilities:** Different service account vs. interactive user; different `JvmOptions`/JDK; Windows Certificate Store private-key ACLs not granted to the service user; different working directory.

**Resolution:** Check the effective service account, Java runtime/JVM options, certificate alias/key ACLs, and resolved file path; retest via the service wrapper in staging.

Never move a private key into a world-readable folder as a "quick fix."

## 24. Quick Troubleshooting: Symptom → Layer to Check

| Symptom | Suspect | First Evidence / Test |
|---|---|---|
| `configtest` XML parse FAIL | Malformed `server.xml`/`context.xml` | XML parser line/column error |
| `configtest` PASS, service fails start | Port, permissions, JVM opts, or init error | Catalina lifecycle logs + bind check |
| `systemd` active, no HTTP | JVM alive, Connector failed bind | `ss`/`curl`/JMX/Connector logs |
| Windows Service fails, CLI works | Different service account/`JvmOptions`/cwd | Service wrapper config, cert ACLs |
| HTTP connection refused | No listener on IP/port | OS port/process owner |
| HTTP connect timeout | Firewall, proxy, routing, or backlog | Network ACL, proxy logs, Connector metrics |
| HTTP 404 on `ROOT` | No `ROOT` app (often normal) | Test the real Context path |
| HTTP 404 on expected WAR | Undeployed Context, wrong Host/path/mapping | `HostConfig` logs, Context inventory |
| HTTP 503 on app | Context unavailable, readiness fail, dep outage | App/Catalina logs and readiness contract |
| HTTP 500 on first request | Bean, listener, JNDI, or DB failure | Root cause stack trace, `DataSource` test |
| `NoClassDefFoundError` | Missing WAR library or classloader mismatch | `WEB-INF/lib`, JDK/Servlet version |
| `UnsupportedClassVersionError` | Compiled for newer Java than Tomcat JVM | Live Java runtime, class major version |
| Servlet/Filter `ClassCastException` | `javax.servlet`/`jakarta.servlet` mismatch | Dependency tree, Tomcat major version |
| TLS handshake fails | Keystore, key, truststore, or ciphers | `SSLHostConfig` logs, `keytool`/`openssl` |
| Browser cert warning | Hostname, chain, expiry, or untrusted CA | `curl --cacert`, SNI verification |
| `curl -k` PASS, verify FAIL | Test disabled TLS verification | Drop `-k`, check CA/hostname |
| AJP disabled or refused | `secretRequired`, bind address, proxy config | AJP logs + trusted proxy smoke |
| Redirect loop via proxy | Scheme/Host/`X-Forwarded-*` processing | `RemoteIpValve`, proxy trust, cookie flags |
| Login works on node 1, fails node 2 | Local session, stickiness, or replication | Cross-node session test |
| JNDI `NameNotFoundException` | Wrong `Resource`/`ResourceLink` or Context scope | JNDI lookup |
| JNDI PASS, DB FAIL | Driver, pool, auth, network, or schema | `getConnection` + read-only query |
| Fails only on first request | Lazy init or missing runtime resource | App-specific readiness + logs |
| Missing access logs | `AccessLogValve`/logging config/permissions | Send probe and inspect log sink |
| Logs absent from monitoring | Wrong JULI stdout/file shipping config | Collector/agent verification |
| OOM on WAR deploy | Heap, metaspace, native memory, GC limits | JVM logs, JFR, cgroup limits |
| `Unable to create native thread` | OS PIDs/cgroup/native memory exhaustion | Thread count / OS limits |
| Port right, HTTPS wrong vhost | SNI / `Host` mapping mismatch | `curl --resolve` + certificate |
| Duplicate scheduled jobs on restart | Multiple nodes/contexts or double listener start | Context inventory, job logs |
| RAM climbs over repeated redeploys | Classloader, thread, or pool leak | Tomcat leak warnings, JFR/heap |
| Kubernetes liveness restart loop | Probe depends on DB or startup deadline too short | Pod events and probe stats |
| Health 200 yet p99 spikes | Endpoint ignores queue/downstream saturation | Load metrics, thread dumps/traces |

### 24.1. Investigation Order

1. Right node, process, version, port, and Context?
2. Errors before or during `Catalina.load` / `Server.start`?
3. Connector bound with right protocol and TLS?
4. WAR deployed and `ServletContext` initialized?
5. Readiness, DB/JNDI, and security chains functioning?
6. Reverse proxy and load balancer routing to right instance/Host?
7. Post-startup resource saturation or regression?

Following this order avoids changing `connectionTimeout` to fix a `ClassNotFoundException` or raising heap to fix a TLS hostname mismatch.

### 24.2. Never Fix by Weakening Security Defaults

Dangerous workarounds to forbid:

- Setting AJP `secretRequired="false"` and binding all interfaces.
- Using `curl --insecure` while marking the TLS gate PASS.
- Enabling directory listings or exposing `webapps`/`WEB-INF`.
- Running Tomcat as `root` because keystore permissions failed.
- Leaving Manager open with weak passwords for test deploys.
- Trusting `X-Forwarded-For` from arbitrary clients instead of trusted proxies.

When tests fail, fix the root cause and permissions—never disable security boundaries for a green build.

## 25. CI/CD Quality Gates (Release Gates)

Before rolling out a new Tomcat config or WAR, enforce acceptance gates:

~~~mermaid
flowchart TB
    A["PR: static review + config lint"]
    B["Configtest: load/parse"]
    C["Package: WAR/JDK/libs/version"]
    D["Integration: sandbox startup"]
    E["Functional: HTTP/TLS/JNDI/security"]
    F["Failure tests: startup/DB/TLS/port (staging)"]
    G["Canary: limited traffic"]
    H{"SLOs and alerts met?"}
    I["Staged broad rollout"]
    R["Rollback / fix root cause"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Yes| I
    H -->|No| R
~~~

### 25.1. Clear PASS Criteria

| Gate | PASS When | Fail When |
|---|---|---|
| Static review | XML parses; security policy baseline passes | Invalid XML, hardcoded secrets, unsafe exposure |
| `configtest` | Runs on right `BASE`; diagnostics free of blocking errors | Invalid Catalina config or class load failure |
| Startup | Process stays up, expected ports bind within deadline | Bind failure, process exit, timeout |
| Context deploy | Every expected Context is serving | WAR fails, wrong Host/Context |
| HTTP readiness | App returns expected status/body | Uncontracted 404/500/503 |
| HTTPS | Cert chain, hostname, expiry verified | TLS verification fail, wrong SNI |
| Security | Unauthorized routes denied, `WEB-INF` private | Auth bypass, admin exposure |
| JNDI / DB | Lookup, borrow, read-only query pass per requirement | Missing resource, pool/auth failure |
| Cleanup | Shutdown frees ports, processes, threads | Orphan JVM, severe leak warnings |
| Canary | p99, 5xx, resources, readiness within bounds | Regression, elevated errors, rollback trigger |

Not every trivial change needs every heavy functional suite if cost is prohibitive, yet **`configtest` + startup/Context/HTTP smoke** is the minimum baseline for startup-affecting changes. TLS, AJP, and security-sensitive changes require extra negative/security tests.

### 25.2. Version Matrix

Across environments:

~~~text
Tomcat 10.1.x (verified patch)
JDK 17 or 21 (actual runtime)
WAR built for Jakarta Servlet 6.0
Compatible Servlet filters, listeners, JSP/EL/JSTL libraries
Matching JDBC driver/JNDI pool versions and TLS provider
~~~

"Same major Tomcat 10" is insufficient: Tomcat 10.0 uses Servlet 5.0 while Tomcat 10.1 uses Servlet 6.0 with API changes; Tomcat 9 uses `javax.servlet.*`, and Tomcat 11 uses Servlet 6.1. Verify the support matrix of your actual WAR and frameworks.

### 25.3. Artifact Provenance and Drift Control

Record a manifest:

~~~text
config_revision: <Git commit or hash>
tomcat_distribution: <version + checksum>
jdk_runtime: <vendor/build>
war_artifact: <name + checksum>
proxy_config_revision: <version>
test_results: <CI run ID / timestamp>
~~~

Angle-bracketed strings are placeholders **in this lesson**, not literal deploy values. When CI renders configs via templates and secret injection, audit the final rendered artifact rather than just the unrendered template.

### 25.4. Canary Means Rollback Must Be Ready

Before canarying, confirm:

- How old artifacts and configs are restored.
- Which node is canarying and at what traffic share.
- Where session/state lives and how in-flight requests drain.
- Whether database migrations are backward-compatible.
- Whether health/rollback triggers are automated or audited manually.

Rolling back a WAR does not roll back database schemas or shared session state. Never assume copying back an old `.war` suffices when changes touch external persistent state.

## 26. Post-Deploy Tomcat Startup Incident Runbook

### Step 1. Freeze Changes and Scope the Impact

Record deployment timestamp, affected nodes, config revision, WAR checksum, JDK version, and rollout progress. Do not blindly restart all nodes if failure is isolated to a single canary.

### Step 2. Identify Client Signals

Distinguish 502/503/404/500, TLS handshake errors, and connection refused; each points to a different layer. Check proxy/LB logs and full request paths/Hosts rather than abbreviated URLs.

### Step 3. Inspect Process and Service Manager

Check `systemd`/Windows Service/Kubernetes status, runtime JVM, `CATALINA_BASE`/working directory, and exit reasons. If a service is crash-looping, preserve logs from the very first failed startup before rotation overwrites them.

### Step 4. Read Catalina and Webapp Startup Logs

Look for `LifecycleException`, `BindException`, `ClassNotFoundException`, `NamingException`, and keystore errors. Follow the cause chain to the root cause and pinpoint which component, Context, or Connector failed.

### Step 5. Verify Effective Runtime Configuration

Compare the failing node's `server.xml`, Context descriptors, JVM options, env/secret injections, and container mounts against the tested release. Compare sources, identities, and permissions without printing secrets.

### Step 6. Verify Ports and Protocols

Is the TCP listener bound to the expected IP/port? For HTTPS, check cert/hostname/SNI; for AJP, check proxy secret/trust. If the proxy routes to a mismatched `Host`, Tomcat can be totally healthy while clients see 404.

### Step 7. Verify Expected Contexts

Check whether the WAR deployed and whether `ServletContextListener`, Filter, or SCI exceptions occurred. Tomcat can be active while `/orders` never initialized.

### Step 8. Check Readiness and Dependencies

Did JNDI lookup, DB pool, Redis, or messaging readiness fail? If an external dependency is down, follow the app's fail-safe policy rather than weakening auth/security to mask errors.

### Step 9. Take the Safest Mitigation

- If a canary fails, pull traffic off the canary and roll back artifact/config per runbook.
- On port conflict, fix port allocation with proper ownership; never kill unknown processes.
- On keystore permission errors, fix ACLs/secret deployment; never drop TLS verification.
- On WAR classloader mismatch, fix dependencies/Servlet baseline and rebuild.
- On external dependency outages, fix the store/broker/DB and isolation; restarting Tomcat rarely helps.

### Step 10. Recover Gradually

In sandbox/canary, rerun `configtest`, startup, target Context readiness, and TLS/HTTP smoke. Then roll out in controlled batches while monitoring 5xx, p99, threads, and memory, ready to roll back on regression.

### Step 11. Verify Shutdown / Redeploy Cleanliness

Confirm old processes and ports closed cleanly and no duplicate WARs or stale listeners remain loaded. If `Host` parallel deployment intentionally runs multiple versions, check version routing and sessions.

### Step 12. Document Root Cause and Add a Regression Test

Write down the concrete root cause—e.g. "`systemd` service user lacked read permission on private key" or "WAR compiled for Java 21 ran on Tomcat JVM 17"—instead of "Tomcat wouldn't start." Add the matching check/preflight to CI.

## 27. Tomcat Production Release Checklist

1. Inventory of expected `Server`/`Service`/`Connectors`/`Contexts`/ports matches topology.
2. Instance `CATALINA_HOME` and `CATALINA_BASE` verified.
3. Tomcat distribution version and checksum approved.
4. Live service JVM vendor/version matches WAR/framework/Servlet baseline.
5. `server.xml`/`context.xml`/`web.xml` are well-formed and policy-reviewed.
6. `catalina configtest` ran against exact `BASE`/user with exit code/diagnostics saved.
7. `configtest` is never treated as a substitute for live startup tests.
8. Versioned configuration source of truth matches production rendering without drift.
9. Service account can read config/keystores and write `logs`/`temp`/`work`.
10. Tomcat never runs as `root`/admin unless explicitly justified and tightly controlled.
11. Connectors bind expected addresses/ports without process conflicts.
12. `maxThreads`/`Executor`/`maxConnections`/`acceptCount` understood and measured.
13. Unneeded Connectors disabled; AJP non-public with `secret` and trust boundary.
14. Shutdown port secured or disabled per policy.
15. TLS keystore private key, alias, expiry, hostname, chain, and SNI tested.
16. HTTPS clients verify certificates; `curl -k` never counted as PASS.
17. Reverse proxy forwarded headers, `Host`, and path rewrites tested from trusted peers.
18. Every expected WAR has an independent startup/Context test.
19. Context path and virtual `Host` verified using proper URLs and `Host` headers.
20. `WEB-INF` and `META-INF` internals blocked from public access.
21. WAR Jakarta Servlet API, JDK bytecode, and classloader dependencies compatible.
22. Servlet/Filter/Listener/SCI startup verified without duplicate registrations.
23. Authn/authz, CSRF, and session routes tested positively and negatively.
24. JNDI `Resource`/`ResourceLink` lookups tested inside the exact Context.
25. Where DB is required, safe connection borrow and read-only query tested per policy.
26. Startup and readiness do not cause cascading failures on external DB checks.
27. Liveness, startup, and readiness probes define separate contracts and deadlines.
28. `systemd`/Windows Service/container env, `JvmOptions`, and user match staging tests.
29. Startup, error, and access logs reach approved sinks without exposing secrets.
30. Test harnesses enforce timeouts, bounded retries, and cleanup.
31. Negative tests cover config syntax, port conflicts, TLS/JNDI, and permissions in staging.
32. Graceful shutdown, redeploy, and absence of obvious classloader/thread leaks verified.
33. Baselines recorded for startup duration, heap/GC, busy workers, and resource limits.
34. Appropriate performance smoke/load tests ran in staging without stressing live production.
35. Canary/rollback plan documented and 5xx/p99 SLOs actively monitored.
36. CI artifacts preserve versions, checksums, and timestamps without session cookies or keys.
37. Every layer passes independently rather than trusting HTTP 200 on `ROOT`.
38. Failures follow a triage runbook without disabling security to force green checks.

## 28. Guided Hands-On Exercises

### Exercise 1. From XML Parse to `configtest`

1. Provision a Tomcat 10.1 staging instance with its own `CATALINA_BASE`.
2. Identify exact Tomcat version, JDK, and loaded configuration files.
3. Run an XML parser and `catalina configtest` on the valid config.
4. Break XML syntax on a staging copy to verify negative test failure.
5. Restore valid config and document differences between XML parsing and Catalina load.

**Criteria:** Harness captures exit code and logs cleanly without touching production.

### Exercise 2. Startup and Context Path

1. Deploy a Jakarta Servlet test WAR exposing `/health/ready`.
2. Start staging Tomcat on port 18080 via the service/container harness.
3. Send TCP/HTTP requests to the real Context path and `Host`.
4. Hit `ROOT` `/` to observe it returning 404 or a different default page.
5. Verify readiness tests the actual app rather than `ROOT`.

**Criteria:** Status/body assertions pass; processes and ports cleaned up afterward.

### Exercise 3. TLS Verification

1. Create a staging CA and test cert/keystore using lab procedures, never production keys.
2. Configure an HTTPS Connector on a dedicated staging port.
3. Run `curl --cacert` and `--resolve` to verify hostname and chain.
4. Test wrong hostname and expired/untrusted certs in the sandbox.
5. Confirm clients reject all unsafe certificates.

**Criteria:** Never pass `--insecure` to mark PASS.

### Exercise 4. JNDI and Lazy Connections

1. Define `Resource jdbc/TestDB` in the test Context.
2. Add an internal endpoint looking up the `DataSource`.
3. Verify lookup succeeds.
4. Test `getConnection` against a test DB with a read-only query.
5. In the sandbox, intentionally misname the resource, capture root cause, and restore.

**Criteria:** Distinguish `NameNotFoundException` from `SQLException` with accurate readiness behavior.

### Exercise 5. Service Manager and Permissions

1. Run sandbox Tomcat under a restricted service account.
2. Test reading `conf`/certs and writing `logs`/`temp`/`work`.
3. Simulate missing permissions on a non-secret test file.
4. Compare interactive CLI user results against service user results.
5. Restore ACLs and confirm startup succeeds.

**Criteria:** Never elevate Tomcat to `root`/admin to bypass permission errors.

### Exercise 6. Failure Injection + Canary Gate

1. Use a staging canary node receiving bounded test traffic.
2. Intentionally configure a wrong port or wrong JNDI name on a copy.
3. Verify readiness fails and the canary receives zero traffic.
4. Roll back config/artifact to the saved version.
5. Rerun `configtest` + startup + HTTP/TLS/DB smoke.

**Criteria:** Errors are accurately classified and rollback leaves external data intact.

## 29. Conclusion

Testing Apache Tomcat configuration and startup is a **verification chain**, never a single command. Well-formed XML and `catalina configtest` catch config mistakes early, yet only real startup tests Connector binds, TLS/JVM permissions, and container lifecycles. Only live requests against the right `Host` and `Context` prove Servlets, Filters, JNDI, and application readiness work.

Three core principles:

1. **Right runtime:** Verify the exact `CATALINA_BASE`, service user, JDK, Tomcat, artifact, and network topology.
2. **Right scope:** Process alive, port open, Context deployed, and app ready are four distinct states; never treat HTTP 200 on `ROOT` as health for every WAR.
3. **Right risk controls:** Run negative tests in staging, enforce strict TLS verification, protect credentials/keystores, bound retries/timeouts, and verify cleanup and rollback before production rollout.

In systems combining multiple nodes, shared Executors, reverse proxies, sessions, JNDI, and TLS, test both **the isolated container** and **the end-to-end path**—pairing logs, metrics, traces, and fault injection to ensure predictable behavior whenever startup fails or a dependency is unavailable.

## 30. References

- Apache Tomcat 10.1 — Introduction, `CATALINA_BASE`, and Configuration: https://tomcat.apache.org/tomcat-10.1-doc/introduction.html
- Apache Tomcat 10.1 — Architecture Startup: https://tomcat.apache.org/tomcat-10.1-doc/architecture/startup.html
- Apache Tomcat 10.1 — Catalina Startup API and `configtest`: https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/startup/Catalina.html
- Apache Tomcat 10.1 — RUNNING.txt: https://tomcat.apache.org/tomcat-10.1-doc/RUNNING.txt
- Apache Tomcat 10.1 — Configuration Index: https://tomcat.apache.org/tomcat-10.1-doc/config/
- Apache Tomcat 10.1 — HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — AJP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/ajp.html
- Apache Tomcat 10.1 — SSL/TLS Configuration How-To: https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html
- Apache Tomcat 10.1 — Host Container: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 — Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — Manager Component: https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html
- Apache Tomcat 10.1 — JNDI Resources How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html
- Apache Tomcat 10.1 — JDBC DataSource Examples: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Apache Tomcat 10.1 — Class Loader How-To: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Apache Tomcat 10.1 — Logging: https://tomcat.apache.org/tomcat-10.1-doc/logging.html
- Apache Tomcat 10.1 — Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 — Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Kubernetes — Configure Liveness, Readiness and Startup Probes: https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/
