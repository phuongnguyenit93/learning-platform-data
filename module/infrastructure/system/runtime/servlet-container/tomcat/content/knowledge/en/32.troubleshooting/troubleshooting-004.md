# Running Process but Application Not Deployed Successfully on Apache Tomcat

## 1. Scenario and Learning Objectives

In the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, learners explore the architecture and operation of Apache Tomcat as a servlet container for Java web applications: connectors, servlet lifecycle, classloaders, WAR deployment, sessions, and JNDI; as well as practicing TLS, logging, monitoring, performance, and production troubleshooting. This lesson, part of the **Troubleshooting** chapter, focuses on the scenario where **the Tomcat process is still running, yet a web application fails to deploy successfully**.

For example, after releasing `orders.war`, the on-call operations team observes:

- The Tomcat service reports `active (running)`.
- Port 8080 is still in `LISTEN` state, and the root page `/` returns HTTP 200.
- The path `/orders/api/health` returns 404 or 503; through the reverse proxy it occasionally returns 502.
- The previous deployment command reported no file copy errors, so it was assumed that the WAR was running.

**Tomcat being alive, the WAR context being initialized, and the application being ready to receive traffic are distinct states.** You must diagnose each state separately, then verify by sending a request to an actual application endpoint.

After this lesson, you will be able to identify the failing layer; trace the cause from Tomcat, application, and proxy logs; distinguish artifact/Java/Servlet API/JNDI errors from context path, servlet mapping, dependency, or load balancer issues; and build a verifiable, rollback-capable remediation workflow.

## 2. Five Layers to Prove

~~~mermaid
flowchart TD
    A["JVM/Tomcat process is alive"] --> B["Connector listens and accepts HTTP"]
    B --> C["WAR is picked up and context START succeeds"]
    C --> D["Routes, configuration, and dependencies are ready"]
    D --> E["Proxy / LB / TLS routes request to the right app"]
~~~

| Layer | Observable signal | What is **not** yet proven |
| --- | --- | --- |
| JVM is alive | PID present; service/container is running | HTTP port is open; WAR has deployed. |
| Connector is active | Socket is in LISTEN; direct response from port | Context `/orders` exists. |
| Webapp is started | Context is `running`, no startup errors, handles requests | Database, cache, and business APIs are ready. |
| Application is ready | Health/readiness and business checks succeed | Public URL routes to the correct node. |
| User traffic reaches the right app | Public URL works with expected host, scheme, and path | Every node/version in the cluster is healthy. |

The Tomcat homepage or another WAR returning HTTP 200 does not prove that `orders.war` has deployed. Even the line `Deployment of web application archive ... has finished` only announces that deployment processing has ended; right above it, there may be a `Context startup failed` error.

For example, in standalone Tomcat, a single JVM can serve multiple webapps. One failing context does not necessarily stop all of Tomcat. Running **embedded Tomcat inside an executable JAR** differs from deploying a WAR to an external Tomcat: before diagnosing, you must confirm which operating model is in use.

## 3. Gathering Evidence Before Making Fixes

Before restarting or modifying anything in `webapps`, record the minimum information:

1. The failing endpoint including **scheme, host, port, context path, route**, and HTTP method; what is the expected status?
2. Which specific artifact was released (WAR name, checksum/release ID), to which node/container, and at what time?
3. Standalone or embedded Tomcat? What versions of JVM, Tomcat, Servlet API, and Java runtime are in use?
4. Is only one node failing or the entire cluster? How does a request via the proxy compare to a direct request to Tomcat?
5. Which log contains the first stack trace or `Caused by:` corresponding to the release timestamp?

Do not delete the unpacked WAR directory, wipe `work/`, or restart repeatedly just because you see 404. Those actions alter state and can destroy evidence. Record the timeline **WAR file placed on host → Tomcat detects → context starts → first request → observed error**, and align timestamps according to each component's timezone.

### 3.1. Correct Process and Correct Port

Example on Linux when Tomcat is managed by systemd:

~~~bash
systemctl status tomcat --no-pager
journalctl -u tomcat -b -n 200 --no-pager

# Example port 8080; identify which PID holds the socket.
ss -ltnp | grep ':8080'

# One way to identify standalone Tomcat.
ps -eo pid,args | grep '[o]rg.apache.catalina.startup.Bootstrap'
~~~

The unit name `tomcat` is just an example; many systems use different unit names or containers. A port in `LISTEN` held by **another** process does not prove the intended Tomcat is running. Use the PID and runtime configuration of the exact instance.

On Windows PowerShell:

~~~powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess

Get-CimInstance Win32_Process |
    Where-Object { $_.Name -match "java" } |
    Select-Object ProcessId, CommandLine
~~~

If running in Docker/Kubernetes, identify the port inside the container, the mapping to the host, which pod/node receives the request, and the stdout/stderr log source; `localhost` on the host may differ from `localhost` inside the container.

### 3.2. Testing HTTP Directly Against the Context

Suppose the application is expected to expose `GET /orders/api/health`:

~~~bash
curl -sS --connect-timeout 3 --max-time 10 \
  -D - -o /dev/null \
  http://127.0.0.1:8080/orders/api/health

# Check the HTTP status code without long HTML obscuring it.
curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null -w 'HTTP=%{http_code}\n' \
  http://127.0.0.1:8080/orders/api/health
~~~

During diagnostics, use the exact HTTP method. `curl -I` sends a HEAD request, which may receive 405 on an API that only supports GET. Do not follow redirects automatically at first, because a 302 to a login page that then returns 200 HTML can mask authentication or routing errors.

If Tomcat uses virtual hosts, test with the corresponding `Host` header:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  http://127.0.0.1:8080/orders/api/health
~~~

When testing HTTPS against a specific IP address, you can use `curl --resolve` to preserve the hostname/SNI and verify TLS. Do not disable certificate verification just to make requests pass in production.

| Result | Reasonable next investigation step |
| --- | --- |
| Connection refused, curl code `000` | Connector not bound, wrong interface/port, process, or network. |
| HTTP 404 | Context missing/failed **or** wrong URL, Host, or route/mapping. |
| HTTP 401/403 | Application may be running, but blocked by authentication/authorization. |
| HTTP 302 | Check `Location`: redirect to login page, host change, or trailing slash. |
| HTTP 500 | Request reached a server component, but processing threw an error; read the request's stack trace. |
| HTTP 502/503 | Distinguish proxy unable to reach upstream from readiness failure or the app returning 503 itself. |
| Request timeout | Could be thread pool, dependency, DNS/network, deadlock, or slow initialization. |

A 404 from the proxy and a 404 from Tomcat are not the same; the `Server` header is not always reliable because it can be altered or hidden. Only by comparing a direct call to the connector with a request through the reverse proxy—together with access logs and a request ID—can you pinpoint the failing layer.

## 4. Context Path and Deployment Location Pitfalls

### 4.1. WAR Filename Affects the Path

With automatic deployment from a Host's `appBase` under standard conventions:

| Artifact name | Typical context URL |
| --- | --- |
| `ROOT.war` | `/` |
| `orders.war` | `/orders` |
| `orders-service.war` | `/orders-service` |
| `orders##blue.war` | `/orders` — context version `blue` for parallel deployment |

A context descriptor can point `docBase` to a WAR outside `appBase`, so the WAR filename is not always the sole determinant of the context path. With parallel deployment, the suffix after `##` does not appear in the user-facing path.

For example, the pipeline drops `orders-v2.war` into `appBase`, Tomcat deploys it successfully under `/orders-v2`, while the proxy still forwards `/orders/api/health` to backend `/orders/api/health`. Users see 404 even though the new application is running normally at a different path.

Do not conclude deployment failed just because requesting `/orders/` returns 404 if the application only maps `/api/health` or `/api/v1/orders`. You must know the actual routes the application commits to serving.

### 4.2. The Right CATALINA_BASE for the Right Instance

- `CATALINA_HOME` is typically the directory containing the Tomcat binaries/distribution.
- `CATALINA_BASE` represents a specific running instance, typically containing `conf/`, `logs/`, `webapps/`, `work/`, and `temp/`. The two variables may point to the same directory on a single-instance setup.

When multiple instances share `CATALINA_HOME`, copying a WAR into the distribution's `webapps` directory rather than the `appBase` of the instance receiving traffic will not deploy the application to the intended instance.

Tomcat may read a context descriptor such as `CATALINA_BASE/conf/Catalina/localhost/orders.xml` pointing to another `docBase`. Host settings `appBase`, `deployOnStartup`, `autoDeploy`, and `unpackWARs` affect discovery, automatic deployment, and unpacking.

Verification steps:

1. Identify the PID, instance, and `CATALINA_BASE` actually bound to the port under inspection.
2. Find the **deployment path** logged by Tomcat, rather than relying only on where the pipeline copied the artifact.
3. Verify the actual context descriptor, context name, and servlet mappings.
4. Check for duplicate or overlapping WARs, unpacked directories, or descriptors causing unexpected deployments.

When automatic deployment is enabled, manually editing files inside an unpacked WAR directory can be overwritten on the next deploy; fix the source artifact and release through a consistent pipeline.

## 5. Reading Logs Around Deployment Time

Depending on configuration and platform, evidence is typically found in:

| Log source | Role |
| --- | --- |
| `CATALINA_BASE/logs/catalina.YYYY-MM-DD.log` | Container lifecycle, deploy/connector errors. |
| `CATALINA_BASE/logs/localhost.YYYY-MM-DD.log` | Host/context, listener, or servlet errors. |
| `catalina.out` | stdout/stderr when Unix startup scripts redirect here; not guaranteed on Windows, systemd, or containers. |
| `journalctl -u <unit>` | systemd service logs when configured to log to the journal. |
| Container logs | stdout/stderr of the containerized application. |
| Framework/application logs | Bean initialization, JDBC/JNDI, migrations, missing config, request errors. |
| Proxy/access logs | Whether requests reached the right backend/context and status codes at each hop. |

A sample log sequence:

~~~text
INFO   HostConfig.deployWAR Deploying web application archive
       [.../webapps/orders.war]
SEVERE StandardContext.startInternal One or more listeners failed to start
SEVERE StandardContext.startInternal Context [/orders]
       startup failed due to previous errors
INFO   HostConfig.deployWAR Deployment of web application archive
       [.../webapps/orders.war] has finished in [...] ms
~~~

The final “finished” line **does not confirm success**. The real error usually appears in the context logs earlier. Look for the stack trace and the `Caused by:` chain, tracing down to an actionable root cause, for example:

~~~text
Caused by: java.lang.NoClassDefFoundError:
    javax/servlet/ServletContextListener
~~~

If the WAR was compiled for the `javax.servlet.*` namespace while the target Tomcat uses `jakarta.servlet.*` (Tomcat 10 and later), the referenced class may not exist. This is an API compatibility issue, not port 8080 or the reverse proxy.

Inspect logs within a specific time window and on the right instance; for example on Linux:

~~~bash
# Replace /opt/tomcat-instance with the actual CATALINA_BASE.
grep -nE 'SEVERE|Exception|Error|Caused by|failed to start' \
  /opt/tomcat-instance/logs/localhost.*.log

df -h
df -i
~~~

If logs contain passwords, tokens, or session IDs, redact sensitive data before sharing. Do not capture only the last three lines, because `LifecycleException` typically wraps an underlying cause printed earlier or in another log file.

## 6. Six Root-Cause Categories to Check

### 6.1. Corrupt, Wrong-Type, or Incomplete WAR

Tomcat deploys WARs with a valid webapp structure. Application classes and libraries normally reside in `WEB-INF/classes` and `WEB-INF/lib`. You can inspect artifact contents during investigation:

~~~bash
jar tf orders.war

# Expected entries may include:
# META-INF/
# WEB-INF/
# WEB-INF/classes/
# WEB-INF/lib/
# WEB-INF/web.xml
~~~

`WEB-INF/web.xml` may be absent if the application uses annotations or programmatic configuration; its absence is not an error by itself. However, an executable JAR renamed to `.war`, missing listener/controller classes, wrong libraries, or a corrupt archive can prevent the context from starting.

For Spring Boot running on **external Tomcat**, verify WAR packaging and the proper bootstrap mechanism (such as `SpringBootServletInitializer` according to project architecture). Packaging an executable Spring Boot JAR for `java -jar` does not make it suitable for dropping into `webapps`.

When seeing `ZipException` or archive read errors, verify the WAR checksum from the pipeline, file size, and transfer method. If a pipeline copies a file directly into an auto-deploy directory while it is still being written, Tomcat may detect an incomplete artifact; use a deployment workflow that places the artifact into the deploy location only after it is fully written.

### 6.2. Incompatible Java Runtime, Servlet API, or Classloader

| Symptom | Common cause | Verification step |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Bytecode built with a newer Java version than the runtime | Check the **Java version of the Tomcat PID**, compare against the build target, and align runtime/build compatibility. |
| `ClassNotFoundException`, `NoClassDefFoundError` | Missing JAR/class or Javax/Jakarta namespace mismatch | Inspect the missing class name and classpath in the WAR/container. |
| `NoSuchMethodError`, `IncompatibleClassChangeError` | Two incompatible versions of a dependency loaded | Compare packaged dependencies with common/container JARs. |
| `ClassCastException` with different classloaders | Same class loaded by multiple classloaders or improper shared library placement | Identify which classloader loaded each class. |
| `web.xml` or annotation parse error | Descriptor schema mismatch, Servlet API version, or invalid declaration | Read the parse error and compare with the container version. |

Tomcat 9 uses the `javax.servlet.*` Servlet API generation, whereas Tomcat 10+ uses `jakarta.servlet.*`. Switching containers requires checking the WAR's frameworks and dependencies rather than guessing by copying different Servlet API JARs into `WEB-INF/lib` or `lib`.

`java -version` in an operator's interactive shell only reports the Java binary on PATH at that moment. The Tomcat service may configure a separate `JAVA_HOME`: verify the Java version of the **actual running process**.

### 6.3. Listener, Filter, Servlet, or Spring Context Startup Failure

An exception in `ServletContextListener.contextInitialized()`, filter initialization, a `load-on-startup` servlet, or a framework application context can block webapp initialization.

For example:

~~~text
SEVERE StandardContext.startInternal One or more listeners failed to start
Caused by: org.springframework.beans.factory.BeanCreationException: ...
Caused by: java.sql.SQLNonTransientConnectionException: ...
~~~

Do not stop at `BeanCreationException`; the underlying failure may be an unreachable database, failed migration, missing secret, or misconfigured bean. Test connectivity from the exact pod/node running the application rather than assuming it works because the operator's workstation can reach the database.

Some servlets initialize lazily: the context may report as running, yet the error surfaces on the **first request**. Distinguish context initialization failures from request-time errors using timestamps, servlet names, and stack traces.

### 6.4. JNDI, DataSource, and Environment Configuration

An application may perform:

~~~java
Context env = (Context) new InitialContext().lookup("java:comp/env");
DataSource ds = (DataSource) env.lookup("jdbc/OrdersDb");
~~~

This snippet requires importing `javax.naming.Context`, `javax.naming.InitialContext`, and `javax.sql.DataSource`; these JDK `javax.naming` and `javax.sql` packages are **distinct** from the Servlet API `javax.servlet`, so do not rename them to `jakarta`.

If the context lacks a matching `Resource` or `ResourceLink`, you may see:

~~~text
javax.naming.NameNotFoundException:
  Name [jdbc/OrdersDb] is not bound in this Context
~~~

Distinguish **failing to find the JNDI name** from **lookup succeeding but failing to open a connection**. For the first case, check the resource descriptor and target context; for the second, check the JDBC driver, credentials from the secret store, network, firewall, and database status. Never include real credentials in logs or diagnostic commands.

### 6.5. File Permissions, Disk Space, and Temp Directories

Tomcat needs read access to the WAR and, in many setups, write access to `appBase`, `work/`, `temp/`, or the unpacked directory. Errors such as `AccessDeniedException`, `No space left on device`, `FileNotFoundException`, `ZipException`, or a read-only filesystem can halt deployment.

Verify the service account, filesystem/mount options, disk space, and inodes; adjust paths/permissions only as needed. Do not grant write permission to all users, and do not arbitrarily delete directories currently in use by Tomcat in production. If redeployment is required, prepare a complete artifact and use a controlled release procedure.

### 6.6. Host, Proxy, or Load Balancer Routing Mismatch

A routing-layer error can mimic a deployment failure:

| Symptom | Diagnostic question |
| --- | --- |
| Direct `/orders/api/health` returns 200, public URL returns 404 | Is the proxy stripping or adding a prefix incorrectly? Does the `Host` header hit the right virtual host? |
| Direct returns 200, public returns 502 | Is the proxy pointing to the wrong port/IP/scheme, or did backend health checks mark it down? |
| Direct returns 401, public returns 200 login page | Is the client/proxy following redirects, caching, or rewriting? |
| Requests alternate between 200 and 404 | Is one node undeployed, running a different version, or lacking sticky routing? |
| HTTPS fails while HTTP backend works | Do TLS termination, forwarded headers, scheme redirects, or cookie/host settings match? |

Compare each hop using the same method, path, and headers: **direct node connector → internal load balancer → public domain**. Do not conclude all nodes are healthy from a single request passing through the load balancer.

## 7. Checking Context Status via Manager or JMX

If Tomcat Manager is already enabled and properly access-controlled per policy, you can inspect the context list via its text API:

~~~bash
# Example in an internal environment with the manager-script role.
# curl may prompt interactively for the password when only username is provided.
curl -sS -u operator http://127.0.0.1:8080/manager/text/list
~~~

States like `running` or `stopped` help narrow down the issue, but **`running` alone is not enough to prove readiness**. HTTP 401/403 from Manager may simply indicate missing admin credentials rather than the state of `/orders`.

Do not expose Manager publicly for debugging convenience, and do not record admin passwords in terminal history. Secured JMX can also expose metrics for Context, Host, connectors, and session managers depending on version and configuration; combine this with actual requests to verify serving capability.

## 8. Repeatable Diagnostic Workflow

~~~mermaid
flowchart TD
  A["Record URL / artifact / node / timestamp"] --> B{"Right PID + connector accepting HTTP?"}
  B -- No --> X["Check service, bind, network, and port"]
  B -- Yes --> C{"Right context endpoint works directly?"}
  C -- Yes --> P["Check proxy, Host, path rewrite, TLS, LB"]
  C -- No --> D{"Has the Context started?"}
  D -- No --> E["Read deploy logs and root Caused by"]
  D -- Yes --> F["Check mapping, auth, dependencies, request errors"]
  X --> G["Fix evidence-backed cause"]
  P --> G
  E --> G
  F --> G
  G --> H["Controlled deploy; verify direct / public / every node"]
~~~

**Step 1 — Lock down the target.** Record the WAR name, version/checksum, `CATALINA_BASE`, context path, Host, and expected route. Separate “artifact copy job succeeded” from “Tomcat actually started the context”.

**Step 2 — Separate process, port, and context.** Verify PID/socket, then send a direct request to the application API. A successful ROOT page only proves ROOT.

**Step 3 — Read logs from the current deployment.** Locate deployment entries, `StandardContext.startInternal`, `SEVERE`, `Caused by`, and framework logs. Follow the root error for the right timestamp, avoiding confusion with previous deployment logs.

**Step 4 — Prove the hypothesis before editing.** If logs report missing classes, check Java/API/JARs; if JNDI lookup fails, check resource names; if direct returns 200 and public returns 404, inspect rewrite/context rules. Each change should address one identified cause.

**Step 5 — Release and verify.** Use a verified artifact and a rollback-capable procedure. Check the context, direct endpoint, public endpoint, and each node. Watch logs and metrics over several request cycles to confirm no new 5xx errors appear.

**Step 6 — Document cause and prevention.** Add WAR deployment tests on the target container version to the pipeline, post-deploy endpoint smoke tests, functional readiness probes, deploy failure alerts, and a clear rollback plan.

## 9. Practice Scenario A: Wrong Servlet API

Suppose an existing WAR uses `javax.servlet.*` from the Tomcat 9 generation, but an upgrade moves to Tomcat 10+. After deployment:

~~~text
systemctl status tomcat                         -> active (running)
GET http://127.0.0.1:8080/                     -> 200
GET http://127.0.0.1:8080/orders/api/health     -> 404
~~~

Corresponding log:

~~~text
INFO   HostConfig.deployWAR Deploying .../webapps/orders.war
SEVERE StandardContext.startInternal One or more listeners failed to start
Caused by: java.lang.NoClassDefFoundError: javax/servlet/ServletContextListener
SEVERE StandardContext.startInternal Context [/orders] startup failed
INFO   HostConfig.deployWAR Deployment ... has finished in ... ms
~~~

**Diagnosis:** The JVM and connector are still serving ROOT; the failure occurs during WAR initialization because the servlet API is incompatible with the container. The word “finished” does not contradict “failed”.

**Fix:** Upgrade the framework/dependencies and build a WAR targeting the Jakarta namespace for the destination Tomcat, or roll back to a verified compatible WAR/Tomcat combination. Avoid blindly copying Servlet API JARs into the container classpath. Verify by deploying to a production-like environment, checking fresh logs, and hitting `/orders/api/health` per its contract.

## 10. Practice Scenario B: Clean Deploy but Proxy Path Mismatch

Suppose the pipeline produces `orders-v2.war` and the context runs at `/orders-v2`:

~~~text
GET http://127.0.0.1:8080/orders-v2/api/health  -> 200
GET http://127.0.0.1:8080/orders/api/health     -> 404
GET https://app.example.test/orders/api/health   -> 404
~~~

**Diagnosis:** Tomcat started the application at `/orders-v2`. The public path `/orders` is not mapped to the right backend path. There is no evidence requiring bean, database, or connector changes.

**Fix:** Standardize the artifact name/context back to `/orders`, or perform a controlled update to the proxy rewrite rules so public URLs forward to the right context. Also check `Location` headers, cookie `Path`, application-generated absolute URLs, and all serving nodes.

## 11. Post-Remediation Verification Matrix

| ID | Check | Pass criteria |
| --- | --- | --- |
| D01 | Verify service/PID/socket | PID, port, and instance match the released system. |
| D02 | Verify artifact | WAR has expected checksum and sits in the right appBase/docBase. |
| D03 | Read fresh deploy logs | Context starts cleanly; no corresponding deploy/initialization errors remain. |
| D04 | Verify context path | Host, context URL, and servlet mappings match the contract. |
| D05 | Call API directly | Response returns expected status and business payload/conditions. |
| D06 | Call API via proxy | Same route works; no rewrite, TLS, or LB errors. |
| D07 | Check dependencies | Readiness reflects required dependencies, not just JVM liveness. |
| D08 | Check auth | 401/403/302 behave per policy; not confused with deploy failure. |
| D09 | Check every node | Every node runs the right version and returns consistent results. |
| D10 | Observe post-release | No spikes in startup errors, 5xx, latency, or unexpected restarts. |

Avoid relying solely on `GET /` or `systemctl status` as a smoke test. Always verify an endpoint **inside the real context** capable of detecting relevant failures. Readiness does not necessarily mean hitting every downstream dependency on every poll; design probes per the application contract to avoid unnecessary load.

## 12. Exercises and Completion Criteria

### Exercise 1 — Choose the Next Verification Step

State one appropriate verification step before making changes:

1. Service is active, but `ss` does not show port 8080 opened by the expected instance.
2. ROOT returns 200, `/orders` returns 404, and logs show `One or more listeners failed to start`.
3. Direct request `/orders/api/health` returns 200, via proxy returns 502.
4. Manager reports context `running`, but business requests return 500 with `NameNotFoundException: jdbc/OrdersDb`.
5. New WAR was copied, yet logs of the instance on port 8080 show no deployment event.

Hints: (1) check connector and process-port binding; (2) read the full root cause in webapp logs; (3) check upstream, LB, and proxy routing; (4) verify the JNDI resource in the right context; (5) check `appBase`, descriptors, and `CATALINA_BASE`.

### Exercise 2 — Write a Runbook for Your WAR

Fill in the table using staging or lab data:

| Field | Details to record |
| --- | --- |
| Service, Java, Tomcat | Instance, PID, Java runtime, and container version |
| Artifact | WAR name, version/checksum, where Tomcat reads the file |
| URL | Host, context, method, guaranteed-existing endpoint |
| Results | Direct HTTP, via proxy, per node |
| Error logs | Timestamp, log source, exception, and root cause |
| Classification | Process/connector, deployment, readiness, or routing failure |
| Fix | Evidence-backed change and rollback plan |
| Verification | Context running, API functioning, metrics stable |

Never store session cookies, passwords, tokens, or secrets in diagnostic reports. Use a safe request ID or correlation ID to link evidence.

**Lesson mastery is achieved** when you can explain why Tomcat stays alive while a WAR fails to start, pinpoint the exact failing layer, apply the smallest verifiable fix, and prove the application is serving again through the intended context, API, and access path.
