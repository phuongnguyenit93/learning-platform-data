# Application Fails to Start While Tomcat Process Remains Alive

An Apache Tomcat process can start successfully while a web application inside it fails to deploy. In that state, the JVM keeps running and the Service and HTTP Connector may continue listening, even though the application's Context is failed or unready. This is an easily misunderstood situation: checks show the process is alive or port 8080 is still open, yet users receive 404, 503, initialization errors, or cannot reach business functionality.

To handle this properly, distinguish the health of the Tomcat process from the health of each web application. Tomcat is a servlet container managing connectors, servlet lifecycles, classloaders, WAR deployment, sessions, and JNDI; errors can therefore occur at multiple layers. This article explains how to identify the failing layer, read logs to find the root cause, remediate safely, and prevent application startup failures from slipping past production health checks.

## 1. Understanding the Symptom: Alive Process Does Not Mean Ready Application

Tomcat has multiple lifecycle layers. At a simplified level, an instance consists of:

~~~text
JVM process
└── Server
    └── Service
        ├── Connector (HTTP/HTTPS)
        └── Engine
            └── Host
                ├── Context /application-a
                │   └── Servlet, Filter, Listener
                └── Context /application-b
                    └── Servlet, Filter, Listener
~~~

These components do not share the same failure scope:

| Layer | Example Failure | Typical Blast Radius |
|---|---|---|
| JVM/process | JVM crash, severe native memory shortage, process killed | Entire Tomcat instance |
| Server/Service | Invalid Server config or instance-level component cannot initialize | Can prevent instance from starting |
| Connector | Port in use, misconfigured TLS connector, protocol handler fails to start | Affected connector; other connectors may continue running |
| Engine/Host | Invalid container or virtual host configuration | A routing tree or multiple applications in that scope |
| Context/web application | Corrupt WAR, listener fails init, Spring context fails, missing JNDI | Usually a single application |
| Servlet/endpoint | Lazy servlet init fails or request handling throws exception | A servlet or group of endpoints |

Tomcat can log an error deploying a Context yet still finish starting Server. Hence messages like Server startup in ... milliseconds do not prove all applications are ready. Conversely, one failed Context does not necessarily bring down other applications in the same Engine.

Some errors occur during application startup, such as ServletContextListener.contextInitialized, ServletContainerInitializer, filters, or load-on-startup servlets. Other servlets initialize lazily on the first request, so errors only appear after the process is running and a user hits the endpoint.

## 2. Four Distinct States to Verify

When told "Tomcat is still running but the app is not up," verify four separate questions:

1. **Is the process alive?** Does the JVM still exist without crashing or continuously restarting under a supervisor?
2. **Is the Connector accepting connections?** Is the port in LISTEN state, and do TCP/TLS handshakes succeed?
3. **Is the Context deployed and ready?** Did Tomcat initialize the web application successfully and map the expected context path?
4. **Does application functionality work?** Do endpoints respond, and are databases and downstream dependencies ready?

| Observation | What Can Be Concluded | What Cannot Yet Be Concluded |
|---|---|---|
| Java PID exists | JVM process has not exited | Connector or application is working |
| Port 8080 is in LISTEN state | Some process is listening on that port | WAR deployed successfully |
| Tomcat returns an HTTP response | An HTTP processing path reaches some component | Target application or business dependencies are ready |
| Default Tomcat page returns 200 | Root endpoint is responding | Context /inventory is working |
| One health endpoint returns 200 | That endpoint responds per current health logic | All endpoints and dependencies are healthy if health check is too shallow |

A failed Context can manifest as 404 because the application is unmapped or no longer served; some configurations/proxies return 502 or 503; errors in a running servlet can return 500. Never infer root cause from a single status code. Cross-check request URLs, access logs, deploy logs, and application logs.

## 3. Startup Sequence and Potential Failure Points

When Tomcat starts, process-level and container-level components are created before web applications finish deploying. The general flow can be pictured as:

~~~mermaid
flowchart TD
    A[JVM process starts] --> B[Read Server configuration]
    B --> C[Initialize Service and Engine]
    C --> D[Start Connector]
    D --> E[Host discovers applications]
    E --> F[Read Context descriptor and WAR]
    F --> G[Create WebApplicationClassLoader]
    G --> H[Read web.xml, annotations, and initializers]
    H --> I[Initialize listeners, filters, and eager servlets]
    I --> J{Context start succeeds?}
    J -->|Yes| K[Context ready to serve requests]
    J -->|No| L[Context deploy/start fails]
    D --> M[Tomcat process may keep running]
    L --> M
    K --> N[Application handles requests]
~~~

The diagram depicts only the major steps. Exact sequencing and parallelism depend on version, Host configuration, auto-deploy settings, and application type.

Common failure points:

- Reading WAR or Context descriptor: invalid XML, missing files, wrong permissions.
- Creating classloader and loading libraries: missing JARs, wrong versions, class conflicts, or javax/jakarta namespace mismatch.
- Scanning annotations and initializing frameworks: initializer, listener, or Spring application context fails.
- Creating resources: JNDI Resource, DataSource, JDBC driver, or secrets inaccessible.
- Initializing servlets/filters: init() throws an exception or incompatible class.
- Handling first request: lazy-init servlet or dependency only invoked on traffic triggers an error.

## 4. Reading Logs in the Right Place at the Right Time

Logs are the primary evidence for separating deploy failures from request failures. Use the exact CATALINA_BASE of the running instance; in multi-instance setups, each BASE may have its own logs directory.

### 4.1. Log Sources to Cross-Check

| Source | Contents Typically Found |
|---|---|
| Console/stdout/stderr | Messages when running in foreground, stack traces, or output bypassing file handlers |
| logs/catalina.<date>.log | Server, Service, Connector, and container-level events per logging config |
| logs/localhost.<date>.log | Many deploy, Context start/stop messages, and web app errors for Host localhost |
| Application logs | Spring, frameworks, business initialization, database connectivity, and business errors |
| Access log | URL, status, duration, and request details via AccessLogValve |
| Reverse proxy/load balancer logs | Upstream requests, connect times, timeouts, and proxy-returned statuses |

Exact filenames depend on conf/logging.properties, JULI handlers, Host, and access log settings. Under catalina.sh run or catalina.bat run, watch the console; catalina.out is usually tied to background stdout/stderr redirection on Unix and is not the sole place logs live.

### 4.2. Find the First Error, Not Just the Last Line

A long stack trace can wrap multiple nested exceptions. Find the first message related to the deploying Context, then trace Caused by lines down to the root cause.

Common messages:

- Error deploying web application archive [...]: HostConfig could not deploy the indicated WAR.
- Error starting child: a child Container, typically a Context, failed to start.
- One or more listeners failed to start: one or more web application listeners failed initialization.
- Context [...] startup failed due to previous errors: Context could not complete startup because earlier errors occurred.
- ClassNotFoundException or NoClassDefFoundError: missing class or dependency not loaded properly.
- UnsupportedClassVersionError: bytecode compiled with a newer Java version than the running JVM supports.
- NoSuchMethodError, NoSuchFieldError, or LinkageError: usually library version conflicts or binary incompatibility.
- NamingException or java:comp/env lookup failure: JNDI resource undeclared or not found.

Not every SEVERE message means all of Tomcat is dead. Read the Context name, Host, component, and timestamp on each line. An error in /inventory may be unrelated to /portal.

### 4.3. Correlating Across a Single Request or Deployment

Record the error timestamp, context path, hostname, request ID if present, and Tomcat PID. Then correlate:

1. Container logs at deploy time.
2. Application logs during listener/framework initialization.
3. Access logs for the failing request.
4. Proxy/load balancer logs if traffic traverses that layer.

If failure appears before any access log entry, the issue may lie in deployment or the network path. If the access log records the request and app logs show an exception, the error reached the application. If the proxy returns 502/504 without Tomcat logging the request, check proxy-to-Tomcat connectivity and timeouts.

## 5. Verify Process and Connector Before Investigating the WAR

Do not rush to restart. First confirm the exact instance and port under inspection.

### 5.1. Linux

~~~bash
# Find Tomcat process and command line.
ps -ef | grep '[o]rg.apache.catalina.startup.Bootstrap'

# Inspect listening ports.
ss -ltnp | grep ':8080'

# Call endpoint with exact context path.
curl -sv -o /dev/null -w '%{http_code}\n' \
  http://127.0.0.1:8080/inventory/health
~~~

Replace 8080 and /inventory/health with the actual port, context path, and endpoint. If curl cannot connect, inspect the Connector, bind address, firewall, and proxy first. If it connects but the endpoint fails, proceed to inspect Context and application.

### 5.2. Windows PowerShell

~~~powershell
# Find Java processes and command lines.
Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" |
    Select-Object ProcessId, CommandLine

# Check port in LISTEN state.
Get-NetTCPConnection -LocalPort 8080 -State Listen

# Check application endpoint.
Invoke-WebRequest -Uri 'http://127.0.0.1:8080/inventory/health' -UseBasicParsing
~~~

A single machine can run multiple Java processes or Tomcat instances. Never assume the first process found is the instance serving the port in question. Match the command line, CATALINA_BASE, socket-owning PID, and logs of the exact instance.

### 5.3. Using Tomcat Manager When Secured

If the Manager application is installed and reachable from trusted administrative networks, its application list page can help inspect context paths and deployment states. Manager's text interface also has an endpoint listing applications. Only enable and use this tool on administrative networks with least-privilege accounts; never expose Manager publicly on the Internet for debugging convenience.

Manager is an auxiliary observation source, not a replacement for logs. If Manager is not installed or unreachable, use logs, secured JMX, access logs, and direct HTTP checks.

## 6. Common Reasons an Application Fails to Start

### 6.1. Invalid WAR or Context Descriptor

Symptoms:

- Tomcat logs an error deploying the archive or fails to create the expected Context.
- Application does not appear at the expected context path.
- Logs show XML parse errors, file read errors, or WAR unpacking failures.

Possible causes:

- Malformed WAR build, missing application-required WEB-INF/web.xml, or missing libraries.
- Invalid XML in META-INF/context.xml or external descriptor.
- Descriptor filename does not match context path, wrong Engine/Host directory, or wrong CATALINA_BASE.
- WAR file or docBase directory unreadable by the Tomcat user.
- Full disk, read-only filesystem, or improper permissions on temp/work.

Remediation: inspect the artifact and version-matched descriptor; verify read/write permissions; confirm appBase, docBase, xmlBase, Host name, and context path. If rebuilding, compare WAR checksums and versions against the approved artifact.

### 6.2. Missing Libraries or Classloader Conflicts

Typical symptoms are ClassNotFoundException, NoClassDefFoundError, NoSuchMethodError, ClassCastException, or LinkageError.

Causes:

- Dependency missing from WEB-INF/lib despite being required by the application.
- Library misplaced between CATALINA_BASE/lib and WEB-INF/lib.
- Two versions of the same library loaded from different classloaders.
- Application uses javax.servlet APIs while running on a Tomcat requiring jakarta.servlet, or vice versa.
- Dependency compiled with a newer JDK/API than the runtime.

Remediation:

1. Identify the missing class or incompatible method/signature from the stack trace.
2. Inspect the dependency tree and WAR contents.
3. Check shared JARs in Tomcat lib vs. app-specific JARs in WEB-INF/lib.
4. Cross-check JDK, Tomcat, Servlet API, and framework versions.
5. Remove duplicate JARs or upgrade/downgrade dependencies per the compatibility matrix.

Do not copy a random JAR into CATALINA_BASE/lib to make an error disappear. Modifying shared libraries can impact every application in the same instance.

### 6.3. Listener, Initializer, or Framework Context Initialization Failure

Many frameworks perform critical work inside ServletContextListener, ServletContainerInitializer, or framework-registered listeners. Spring may create its ApplicationContext, scan components, read configuration, and instantiate beans during this phase.

Common failures:

- Bean depends on an unconfigured property.
- Configuration file or specified profile not found.
- Duplicate bean names or unresolvable dependency injection.
- Database migration failure.
- Framework incompatible with Servlet API or JDK.
- Listener connects to an external service whose endpoint is unreachable.

Read the root exception in framework logs, and verify the active profile and property sources actually received by the Tomcat process. Never assume environment variables present in an interactive login shell also exist inside Windows Service, systemd, or containers.

### 6.4. JNDI Resource, DataSource, or Database Unavailable

Applications may rely on a DataSource declared in the Context descriptor, server.xml, or another JNDI configuration. If resource names mismatch, the JDBC driver is missing, secrets are wrong, or the database is unreachable, listeners/frameworks can fail and prevent Context startup.

Checks:

- Is the Resource declared at the right Context/Host/Global scope?
- Are resource-ref in WEB-INF/web.xml and the application's lookup name consistent?
- Is the JDBC driver in the appropriate classloader?
- Are the URL, username, secret, and TLS certificate right for the environment?
- Does the database accept connections from the Tomcat host/container?
- Can the pool establish connections within the configured timeout?

Do not immediately increase timeouts or connection pool sizes before identifying the root cause. If the database is actively refusing connections, increasing retries can overload the dependency and prolong deployment time.

### 6.5. Servlet or Filter Initialization Failure

Servlets configured with load-on-startup may initialize during deployment. If init() throws an exception, the application or affected servlet may become unavailable. Filters can also fail initialization if dependencies are missing.

Servlets without eager initialization may only be created when the first request arrives. Consequently, Context can start successfully while a specific endpoint still fails on its first access.

Inspect init() stack traces, servlet mapping config, filter ordering, injected dependencies, and resources read during initialization.

### 6.6. Environment Misconfiguration or OS Permissions

An application may work on a developer machine yet fail on the server because:

- Environment variables, JVM system properties, or profiles are not passed to the Tomcat process.
- Configuration file paths use relative paths and the working directory differs from expectations.
- The Tomcat service account lacks read permissions on config or write permissions on logs, temp, or work.
- Secrets/certificates exist only on the developer workstation.
- Timezone, locale, or encoding differences cause data errors.
- Filesystem is full, inodes are exhausted, or temp directory is mounted read-only.

Compare effective configuration and permissions for the actual service account. Do not solve this by running Tomcat as root/Administrator or granting write permissions across the entire directory tree.

## 7. Quick Isolation by Symptom

| Symptom | Layer to Check First | Evidence to Look For |
|---|---|---|
| Java PID disappeared | JVM/process/supervisor | Exit code, JVM fatal error log, OOM kill, service manager events |
| PID exists but no LISTEN port | Server/Service/Connector | Bind errors, protocol handler, TLS, or Server configuration |
| Port LISTENing but all Contexts fail | Host/Engine or shared dependency | Deploy logs across multiple apps, classloader/common library, global resource |
| Only one Context unreachable | WAR/Context descriptor | Error deploying, Error starting child, Context startup failed |
| App starts but an endpoint returns 500 | Servlet/Filter/business logic | Access log, application stack trace, lazy init |
| 404 only on one context path | Mapping/deploy/Host | WAR/XML name, context path, Host header, deploy status |
| 502/504 via reverse proxy but localhost works | Proxy/upstream | Upstream host/port, timeouts, health check, and routing |
| Multiple apps hit database errors | JNDI/global DataSource/database | Shared resource, secret, network, and DB health |

If a recent change impacted multiple Contexts simultaneously, check shared components first: JDK, Tomcat libraries, global naming resources, Host config, network policy, and database. If only one WAR broke after a release, start with that WAR's artifact and dependencies.

## 8. Step-by-Step Troubleshooting Workflow

Follow this order to avoid destroying evidence or causing unnecessary disruption.

### Step 1: Capture Scope and Timing

Record:

- Instance name, PID, CATALINA_BASE, Tomcat version, and JDK version.
- Context path, Host header, and failing endpoint.
- Timestamp of the most recent deploy or release.
- HTTP status, request ID, and where the response originated (proxy or Tomcat).
- Whether other applications on the same instance are affected.

### Step 2: Verify Process and Connector

Check PID, LISTEN sockets, and test a direct request to the Connector. If the Connector is not accepting connections, investigate Server/Service/Connector before diving deep into application code.

### Step 3: Verify Whether Context Deployed Successfully

Look for Deploying web application archive, Deployment of web application archive ... has finished, or corresponding deploy error messages. Search for the Context path in logs and check status via management tools if available.

A completed deploy message does not replace endpoint verification. An application can deploy successfully yet fail on a lazy-init servlet or when accessing a dependency on the first request.

### Step 4: Locate the Root Exception

Read Context and application logs from startup. Focus on the first exception, Caused by lines, and mentioned classes, resources, or properties. Note the failing component name to determine whether the error belongs to a listener, filter, servlet, JNDI, or framework.

### Step 5: Verify Dependencies and Effective Configuration

Inspect the actual running WAR, external descriptors, CATALINA_BASE, JNDI resources, environment variables, and JDK. Check the files Tomcat actually reads rather than looking only at configuration files in the source repository.

### Step 6: Choose the Smallest Remediation Action

- Bad artifact: roll back to the previous known-good WAR.
- Bad descriptor/property: fix the specific file and redeploy per procedure.
- Missing dependency: add the properly versioned dependency and build a new artifact.
- External database/service failure: restore dependency or apply appropriate retry/readiness behavior.
- Connector/process failure: remediate at the instance layer and assess impact on all applications.

### Step 7: Verify and Monitor

After fixing, confirm Context starts successfully, the health endpoint works, dependencies connect, logs stop repeating errors, and the load balancer returns the instance to service. Monitor long enough to catch errors triggered only on initial requests or under load.

~~~mermaid
flowchart TD
    A[Application unreachable] --> B{Tomcat process alive?}
    B -->|No| C[Investigate JVM, OOM, crash, and supervisor]
    B -->|Yes| D{Connector LISTENing?}
    D -->|No| E[Check Server, Service, Connector, port, and TLS]
    D -->|Yes| F{Context deployed successfully?}
    F -->|No| G[Read deploy log and Context startup exception]
    F -->|Yes| H{Health endpoint responding?}
    H -->|No| I[Check servlets, framework, and dependencies]
    H -->|Yes| J[Check proxy, routing, and health check]
    G --> K[Fix config/dependency or roll back]
    I --> K
    C --> L[Restore process per procedure]
    E --> L
    J --> M[Fix proxy/health policy]
    K --> N[Redeploy and verify]
    L --> N
    M --> N
~~~

## 9. Practical Example: Tomcat Running but Spring Application Fails to Start

Suppose a Tomcat instance runs on port 8080. WAR inventory.war is deployed at /inventory. After a release:

- Java PID still exists.
- ss -ltnp shows port 8080 is LISTENing.
- Requesting / returns the default page.
- Requesting /inventory/health returns 404.
- localhost.<date>.log contains Context startup failed.

Application logs contain the abbreviated error chain:

~~~text
Error starting application context
Caused by: org.springframework.beans.factory.BeanCreationException:
  Error creating bean with name 'inventoryRepository'
Caused by: javax.naming.NameNotFoundException:
  Name [jdbc/InventoryDB] is not bound in this Context
~~~

Here the process and Connector are still working. The error occurs during Spring context initialization when looking up the JNDI DataSource. Remediation path:

1. Check the effective descriptor of /inventory: META-INF/context.xml or an external file in the XML base.
2. Check that a Resource named jdbc/InventoryDB exists and is declared in the right Context.
3. Cross-check the lookup name in the application, resource-ref, and Resource name.
4. Check the driver, pool factory, and classloader.
5. Fix the configuration or roll back to the known-good descriptor.
6. Reload/redeploy /inventory according to organizational procedures.
7. Call /inventory/health, confirm database connectivity, and inspect post-deploy logs.

There is no need to restart all of Tomcat if only one Context failed and the deployment mechanism permits fixing/redeploying that application individually. If changes involve shared libraries, Server configuration, or Connectors, assess the broader blast radius before reloading.

## 10. Recovering Applications Without Causing Further Data Loss

When a Context fails to start, avoid performing multiple actions simultaneously—such as deleting the work directory, swapping JARs, editing server.xml, and restarting the entire instance. Such actions erase evidence of the root cause and can introduce new errors.

A safe recovery workflow:

1. Preserve relevant logs, timestamps, artifact versions, and current descriptors.
2. Identify the most recent change correlated with the failure.
3. If a new release caused the error and a previously verified artifact exists, roll back the WAR/config per procedure.
4. If only the Context needs fixing, prefer acting on that specific application; do not restart the whole instance unnecessarily.
5. Before redeploying, evaluate impacts on sessions, in-flight requests, and application background tasks.
6. Re-verify endpoints, databases, caches, message brokers, and related dependencies.
7. Document root cause, fix, and preventive measures so similar issues are caught earlier next time.

Do not delete work, temp, log, or application files while the process is actively using them merely to "clean up." If clearing cache/JSP work directories is necessary, stop or undeploy properly, identify the exact instance/Context directory, and follow operational procedures.

## 11. Designing Health Checks to Detect Failed Contexts

A health check that only confirms a TCP port is open or a process exists is too shallow for web applications. In production, separate at least two check types:

| Check | Goal | Example |
|---|---|---|
| Liveness | Determine whether the process is still alive and able to keep running | JVM is not hung; lightweight liveness endpoint responds |
| Readiness | Determine whether the application can accept business traffic | Context initialized, mandatory config valid, critical dependencies ready |

Readiness should be tied to the specific Context and application endpoint. If /inventory fails startup, the load balancer needs to remove the inventory endpoint from traffic; in architectures running multiple applications in one Tomcat process, decide how individual application failures should reflect in node status.

Do not include every optional dependency in readiness. For instance, an optional reporting service may fail temporarily without needing to take the entire application out of traffic. Conversely, if a database is mandatory to process requests, readiness should reflect that connectivity or follow an explicitly designed degradation mode.

Configure bounded timeouts and retries. Health checks querying the database frequently at high rates can amplify load while the dependency is degraded. Avoid overly sensitive liveness checks that cause Kubernetes/systemd to repeatedly restart Tomcat simply because an external service is temporarily slow.

When multiple applications share one process, define a clear policy when one Context fails:

- If that application is mandatory for the node, node readiness can transition to fail.
- If applications are independent and can serve separately, use per-application health checks or isolate instances so the load balancer routes independently.
- If a Context failure affects only one tenant, do not let a generic health endpoint mask that tenant's failure.

## 12. Preventing Startup Errors from Reaching Production

### 12.1. Validate Artifacts Before Deployment

- Build WARs from reproducible pipelines.
- Verify dependencies and Servlet/Jakarta namespaces.
- Run startup tests on the target JDK and Tomcat branch.
- Validate Context descriptors, web.xml, resource-refs, and external config files.
- Attach versions or checksums to artifacts for operational verification.

### 12.2. Test Startup Together with Dependencies

A test that merely starts a JVM is insufficient. In staging, deploy the WAR into a production-like Tomcat environment and verify:

- Listener and framework context initialization.
- Eager-init servlets and critical endpoints.
- JNDI DataSource and database connectivity.
- Mandatory caches, message brokers, file stores, or external services.
- Readiness endpoint reports accurate status when dependencies drop and recover.

### 12.3. Controlled Rollouts

- Use rolling/canary deployments where supported by the architecture.
- Admit nodes into the load balancer only after readiness passes.
- Watch deploy logs and error rates immediately after release.
- Keep previous artifacts and configurations ready for rollback.
- Never use a cluster-wide restart to mask a Context error.

### 12.4. Isolate Blast Radius When Necessary

If multiple applications have differing release cadences, resource needs, or reliability requirements, deploying all of them inside one Tomcat process creates a shared blast radius. A failed Context may not stop another Context, yet they still share heap, CPU, thread pools, shared classloaders, global resources, and process lifecycle. Splitting applications into separate Tomcat instances or containers bounds impact and allows independent readiness/rollback control.

## 13. Troubleshooting Checklist

When an application fails to start while Tomcat keeps running, verify:

- [ ] Confirmed exact PID, Tomcat version, JDK, and CATALINA_BASE.
- [ ] Confirmed Connector is LISTENing and tested direct connectivity.
- [ ] Identified exact Host and context path of the failing application.
- [ ] Checked Context deploy logs and application logs from the same time window.
- [ ] Found the first exception and followed Caused by to the root cause.
- [ ] Checked WAR, descriptors, dependencies, classloader, and javax/jakarta namespace.
- [ ] Checked JNDI, DataSource, secrets, database, and external dependencies.
- [ ] Checked file permissions, disk, temp/work, and environment variables for the service account.
- [ ] Determined whether other applications on the same instance are impacted.
- [ ] Chose to fix the right layer or roll back artifact/config instead of restarting arbitrarily.
- [ ] Confirmed Context start, health endpoint, and dependencies after remediation.
- [ ] Readiness/load balancer returns application to traffic only after verification passes.

## 14. Official References

- [Apache Tomcat 10.1 - Application Developer's Guide: Deployment](https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html): how Tomcat deploys web applications.
- [Apache Tomcat 10.1 - Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): appBase, autoDeploy, deployOnStartup, and Host configuration.
- [Apache Tomcat 10.1 - Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context descriptors and web application lifecycle.
- [Apache Tomcat 10.1 - Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, loggers, and log configuration.
- [Apache Tomcat 10.1 - Running Tomcat](https://tomcat.apache.org/tomcat-10.1-doc/RUNNING.txt): scripts, environment variables, and running Tomcat.

Examples and log names in this article reflect common Tomcat deployments; exact filenames, defaults, and messages depend on version and configuration. In production incidents, always consult documentation for the exact Tomcat branch running and the instance's actual logs.

The core takeaway of this scenario is distinguishing the process from the Context. An alive JVM and open Connector prove only that the container still accepts connections at the network layer. To know whether an application is ready, verify deployment, listener/filter/servlet lifecycles, dependencies, and business endpoints. Reading logs for the exact Context, finding the root exception, and fixing at the failing layer speeds recovery, avoids unnecessary restarts, and prevents unready applications from entering production traffic.
