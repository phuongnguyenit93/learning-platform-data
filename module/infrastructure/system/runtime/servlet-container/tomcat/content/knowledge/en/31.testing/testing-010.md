# Testing Deploy, Redeploy, Shutdown, and Rollback

Deploying a WAR file onto Apache Tomcat is only **one step in a release**. To make a release genuinely safe, you must prove the application boots cleanly, serves requests, transitions across versions without corrupting data or user sessions, shuts down cleanly while traffic is in flight, and **can roll back** if the new version introduces defects. A `"Deployment has finished"` log line or a single HTTP 200 response falls far short of those guarantees.

Inside Tomcat's servlet container model, deploy, redeploy, reload, restart, shutdown, and rollback are operations with **different blast radii**. In particular, `/manager/text/stop` only halts a single Context, `/manager/text/undeploy` can **delete the WAR and application directory from the Host `appBase`**, `reload` does not automatically pick up packed WAR changes in every mode, and replacing a WAR inside `appBase` while `autoDeploy=true` can trigger unintended redeploys. Testing must target the exact deployment mechanism used in practice rather than generalizing from another mode.

This lesson belongs to the **Testing** chapter of the **Apache Tomcat** architecture and operations module, focusing on testing the lifecycle of the servlet container, WARs, Contexts, Connectors, classloaders, sessions, JNDI/TLS, logging, load balancers, and production rollbacks. Examples target **Tomcat 11.0.x / Jakarta Servlet 6.1 / Java 17+**, noting differences for Tomcat 10.1 or 9 where relevant. Command examples are strictly for **authorized lab/staging environments**; never run version swaps, undeploys, stops, or kills on production systems from lesson examples.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **deploy, redeploy, reload, stop, start, undeploy, restart, graceful shutdown**, and **rollback** in Tomcat terms.
- Build a **test plan** covering functionality, sessions, data, networking, security, performance, and availability before and after release.
- Verify WAR artifact immutability via cryptographic digests and release identity rather than filenames.
- Build a minimal lab WAR exposing health/version checks, bounded slow requests, and a session demo.
- Verify `deployOnStartup`, `autoDeploy`, `unpackWARs`, Context descriptors, and URL routing.
- Use the Tomcat Manager text API safely, especially `/list`, `/reload`, `/stop`, `/start`, `/deploy`, and `/undeploy`.
- Assess **classloader reloads**, listener cleanup, session serialization, file handles, JDBC pools, and thread leaks.
- Test parallel deployment of `orders##001.war` and `orders##002.war`, session-based routing, and retiring old versions.
- Design graceful shutdown under `systemd`/Kubernetes and detect dropped requests during draining.
- Execute **verified application rollbacks** separately from database schema and external state rollbacks.
- Write quantitative **pass/fail, gate, abort, and rollback** criteria instead of vague descriptions.
- Diagnose 404/500/502/503 errors, session loss, OOM/classloader leaks, partial WAR copies, and stalled rollouts.

## 1. What Targets Need Testing?

~~~text
                   Release artifact: WAR v002
                             |
                             v
                 Tomcat Host / deployment
                       |           |
                Context /orders    Context /orders##version
                       |
             +---------+----------+
             |                    |
       Webapp ClassLoader    Servlet/Filter/Listener
             |                    |
             +----------+---------+
                        |
                  DB / JNDI / Cache
                        |
              HTTP Connector / Session
                        |
                 Load balancer / User
~~~

A thorough release test checks **from the outside** (whether clients still reach the right URLs) and **from the inside** (whether the WAR, Context, classloader, threads, connections, sessions, and logs are healthy).

| Layer to Check | Sample Questions | Evidence |
|---|---|---|
| Artifact | Does the WAR match commit, signature/hash, and target API? | SHA-256, manifest/build metadata, dependency report |
| Deployment | Is the new Context actually `Running`? | Manager list/JMX, Catalina logs, health checks |
| Routing | Are the public URL and context path accurate? | `curl` through proxy and backend, access logs |
| Application | Do smoke APIs, auth, and validation work? | HTTP status codes, assertions, synthetic transactions |
| Dependencies | Are JDBC/JNDI, TLS/secrets, and schema compatible? | Readiness, DB metrics, controlled integration tests |
| State | Are sessions/carts preserved or intentionally reset? | Cookie jars, session versions, `activeSessions` |
| Availability | Does the transition cause 5xx spikes or downtime? | RPS/goodput, p95/p99, proxy 502/503/504 |
| Lifecycle | Do `ServletContextListener`/`destroy` close resources? | Logs, JVM threads, JDBC connections, file handles |
| Rollback | Does the old version serve again and read the DB schema? | Version endpoint, regression tests, DB compatibility |

**The target under test is a multi-layer system.** A Tomcat Context in `STARTED` state does not prove Ingress routes properly or data remains compatible.

## 2. Lifecycle Terminology: Never Use Terms Interchangeably

| Operation | Affected Target | Expected Outcome | Risk |
|---|---|---|---|
| **Deploy** | New Context/WAR | Context created, started, reachable at URL | Broken metadata, missing deps, failed migrations |
| **Start Context** | Deployed but stopped Context | Webapp starts serving again | Init/listeners may fail |
| **Stop Context** | Single Context | Webapp stops serving, remains deployed | Interrupts requests and HTTP sessions |
| **Reload Context** | Same Context, classes/resources | App stops and reloads classes/config where supported | Classloader/listener/session and resource leaks |
| **Redeploy** | App Context/installation | New Context replaces old per deploy mechanism | Session loss, downtime, stale WAR extraction |
| **Undeploy** | Context + artifact in Host `appBase` | Removes Context, **may delete artifact** | Deletes active serving WAR if misused |
| **Restart Tomcat** | JVM/Catalina Server, all Contexts | JVM + Connectors + all Contexts restart | Impacts every application in the JVM |
| **Shutdown Tomcat** | JVM/container runtime | Stops accepting traffic, closes resources per lifecycle | In-flight requests, session persistence, PID signals |
| **Rollback** | Release/service/DB contract | Restores prior verified release | Old code may fail on new schema/state |

Tomcat 11 documentation notes that `reload` picks up updated classes/resources in an **unpacked webapp**. When deploying directly from a non-unpacked WAR, Manager `reload` to pick up new code may **not be supported**; use a supported redeploy path instead. Similarly, `/manager/text/stop?path=/orders` **does not** behave like `/undeploy?path=/orders`.

### 2.1. Deployment vs. Runtime Restart

A Servlet bug in `/orders` can be fixed by redeploying **its Context** without restarting a JVM also hosting `/catalog` or `/billing`. Conversely, changing `server.xml` Connectors, TLS, or JVM flags requires a Server/JVM-level restart; `/manager/text/reload` will never apply Connector changes.

### 2.2. Record Operational Assumptions Explicitly

Every test case must state:

1. Does Tomcat run standalone or embedded in the application?
2. Is the WAR deployed via `appBase`/`autoDeploy`, Context descriptor, Manager API, or platform orchestrator?
3. Is the WAR unpacked or packed, and what is `unpackWARs`?
4. Do multiple Contexts share the JVM, JNDI/pools, Realm, or TLS config?
5. Are there load balancers, sticky sessions, replication, or shared session stores?
6. Is there Kubernetes, `systemd`, Windows Service, or custom deployment tooling?

Without these assumptions, "redeploy succeeded" can describe two completely different behaviors.

## 3. Define Pass/Fail Criteria and Rollout Gates Before Acting

Never judge success by "saw no errors." Before deploying, establish **measurable thresholds** (lab illustrations below; use real SLOs in production):

| Gate | Illustrative PASS Criterion | FAIL / ABORT Condition |
|---|---|---|
| Artifact | SHA-256 matches approved release | Hash mismatch or missing |
| Deploy | Manager returns `OK` **and** Context health goes Ready | `FAIL`, Context fails start, startup timeout |
| Smoke | 100% critical checks pass with expected status/body | Any mandatory assertion fails |
| Readiness | Main app endpoint returns 204/200 without redirect | 404/401/302, timeouts, sustained 5xx |
| Routing | LB routes to expected backend/version per test | Unexpected version mix |
| Stability | 5xx and latency stay within SLO/canary bounds | Errors/latency regress past baseline |
| Session | Continuity matches policy (preserved or controlled re-login) | Session lost contrary to contract |
| Shutdown | Admits no new traffic post-drain; in-flight work finishes by deadline | Requests dropped abruptly |
| Cleanup | JDBC/threads/file handles stay flat across cycles | Clear leaks or uncollected old classloaders |
| Rollback | Old version serves traffic and business invariants hold | Old version breaks on schema/session/features |

**PASS means evidence-backed verification**, not "Manager API returned HTTP 200." Tomcat Manager text API can return HTTP 200 with a body starting with `FAIL`; parse the response text and verify app health/version afterward rather than trusting `curl`'s exit code.

### 3.1. A Release Crosses Multiple State Stages

~~~text
Deploy command accepted
       |
       v
WAR unpacked / Context created
       |
       v
Servlet listeners/filters initialized
       |
       v
Application readiness successful
       |
       v
Load balancer routes new requests
       |
       v
Canary/soak confirms behavior
       |
       v
Release marked successful
~~~

Never jump from step one to the end. An artifact can deploy cleanly while returning 404 due to a wrong Context path, or pass startup health while failing live JNDI/DB requests.

## 4. Test Environment: Isolate Blast Radius and Keep a Way Back

Practice this lesson on a **dedicated Tomcat lab/staging environment** with separate admin privileges, loopback or private networking, synthetic data, and a **known-good baseline artifact**. Never run undeploy or kill exercises on production Tomcats hosting sibling WARs.

~~~text
              +--------------------+
Test client ->| LB / Proxy (lab)   |
              +----------+---------+
                         |
              +----------+----------+
              |                     |
        Tomcat A :8080         Tomcat B :8080
         WAR v001               WAR v002
              |                     |
              +---------+-----------+
                        |
                  Mock / test DB
~~~

**Distinguish two lab setups:**

- **Single-Tomcat lab:** Ideal for learning Manager deploy/reload/stop/undeploy, Contexts/classloaders, sessions, and single-JVM logs.
- **Two-node lab:** Required for measuring availability, LB draining, rolling deploys, rollbacks, client sessions, and in-flight requests.

If you run a single Tomcat and stop/redeploy its Context, downtime occurs: never call that a "zero-downtime rolling deployment." Zero-downtime requires **redundant capacity plus explicit routing and draining**.

### 4.1. Non-Production Environments Still Require Security Hygiene

- Synthetic data only; zero customer sessions or tokens.
- Verified WAR hashes, source revisions, and dependency scans; never deploy untrusted artifacts.
- Manager bound to loopback/private networks with least-privilege roles; never Internet-exposed.
- Credentials stored in secret managers or private files—never URLs, shell history, or CI logs.
- Firewalls locking down AJP, Manager, shutdown ports, and JMX.
- Resource, traffic, and fault-injection caps so shared databases never saturate.
- Test database backups/snapshots alongside the awareness that code rollbacks do not auto-revert DB data.

## 5. Build Identifiable, Versioned WAR Artifacts

A release should be an **immutable artifact**, built and verified once and promoted across environments—never patch classes inside a live deployed directory and pretend it is the same build.

~~~text
source commit  : abcdef1234 (example)
release label  : 001
artifact file  : orders.war
SHA-256        : computed from orders.war bytes
target runtime : Java 17+, Tomcat 11 / Jakarta Servlet 6.1
~~~

Next release:

~~~text
source commit  : 9876543210 (example)
release label  : 002
artifact file  : orders.war from new build, new digest
promotion name : orders##002.war (when testing Tomcat parallel deployment)
~~~

The filename `orders.war` **proves nothing** about what runs inside. Track build digests, metadata, and a non-sensitive application version/commit endpoint.

### 5.1. Hash, Manifest, and Chain of Custody

~~~bash
# Run on lab artifact; paths created by learner.
sha256sum target/orders.war
unzip -l target/orders.war | head -n 30
~~~

On Windows PowerShell, use `Get-FileHash -Algorithm SHA256`. Compare the **approved** artifact checksum against what lands in staging and production. For exploded deployments, preserve manifest/archive digests and confirm no stray classes or JARs were injected post-deploy.

### 5.2. Runtime Compatibility

| Tomcat | Servlet API | Package |
|---|---|---|
| 9.0.x | Servlet 4.0 | `javax.servlet.*` |
| 10.1.x | Servlet 6.0 | `jakarta.servlet.*` |
| 11.0.x | Servlet 6.1 | `jakarta.servlet.*` |

Sample code below uses `jakarta.servlet.*`. Legacy Java EE WARs using `javax.servlet` will not run unmodified on Tomcat 11 without migration. Tomcat 11 requires Java 17+; bytecode targeting newer JDKs triggers `UnsupportedClassVersionError` even after WAR upload "succeeds."

## 6. Minimal Lab WAR with Health, Version, and Slow-Request Endpoints

A small **observable** application tests deploy/redeploy/shutdown far better than a static JSP. Create a standalone project:

~~~text
orders-release-lab/
  pom.xml
  src/main/java/com/example/orders/ReleaseProbeServlet.java
  src/main/webapp/WEB-INF/web.xml
  target/orders.war
~~~

### 6.1. Maven POM for Tomcat 11

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
            https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>orders-release-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>war</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.1.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>
    <build>
        <finalName>orders</finalName>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.4.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`jakarta.servlet-api` uses `provided` scope because Tomcat 11 supplies the Servlet runtime. Never bundle Tomcat internals or mismatched Servlet APIs inside `WEB-INF/lib`. Real apps with JSPs, WebSockets, JDBC, and frameworks require richer dependency/lifecycle management.

### 6.2. `web.xml` with `releaseLabel`

`src/main/webapp/WEB-INF/web.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
             https://jakarta.ee/xml/ns/jakartaee/web-app_6_1.xsd"
         version="6.1">
    <display-name>orders-release-lab</display-name>
    <context-param>
        <param-name>releaseLabel</param-name>
        <param-value>001</param-value>
    </context-param>
</web-app>
~~~

When building release `002` in **your lab project**, update `releaseLabel` to `002`, rebuild, and save **two distinct WAR files** with their SHA-256 digests. Never edit a signed/approved WAR by unpacking and repacking it; in real CI, inject reproducible build metadata and sign per policy.

### 6.3. Servlet Exposing Version, Session, and In-Flight Delay

`src/main/java/com/example/orders/ReleaseProbeServlet.java`:

~~~java
package com.example.orders;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet(
    urlPatterns = {
        "/health/live", "/health/ready", "/api/version",
        "/api/delay", "/api/session"
    },
    loadOnStartup = 1
)
public final class ReleaseProbeServlet extends HttpServlet {
    private volatile boolean ready;

    @Override
    public void init() throws ServletException {
        super.init();
        // Mark ready only after init completes; real apps must tie
        // this state to all mandatory startup resources.
        ready = true;
    }

    @Override
    public void destroy() {
        ready = false;
        super.destroy();
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        String path = request.getServletPath();
        response.setHeader("Cache-Control", "no-store");

        if ("/health/live".equals(path)) {
            response.setStatus(HttpServletResponse.SC_NO_CONTENT);
            return;
        }
        if ("/health/ready".equals(path)) {
            response.setStatus(ready
                    ? HttpServletResponse.SC_NO_CONTENT
                    : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }

        String label = getServletContext().getInitParameter("releaseLabel");
        if (label == null) {
            label = "unknown";
        }
        response.setContentType("text/plain;charset=UTF-8");
        if ("/api/version".equals(path)) {
            Object webappVersion = getServletContext()
                    .getAttribute("org.apache.catalina.webappVersion");
            response.getWriter().println(
                    "release=" + label + "; webappVersion=" + webappVersion);
            return;
        }
        if ("/api/session".equals(path)) {
            // LAB ONLY: creates a session for parallel deployment tests.
            // Never use this endpoint for real authentication or transactions.
            HttpSession session = request.getSession(true);
            Integer previous = (Integer) session.getAttribute("lab.counter");
            int count = previous == null ? 1 : previous + 1;
            session.setAttribute("lab.counter", count);
            response.getWriter().println(
                    "release=" + label + "; counter=" + count);
            return;
        }
        if ("/api/delay".equals(path)) {
            long duration;
            try {
                duration = Long.parseLong(
                        request.getParameter("ms") == null
                                ? "1000" : request.getParameter("ms"));
            } catch (NumberFormatException ex) {
                response.sendError(HttpServletResponse.SC_BAD_REQUEST);
                return;
            }
            // Bound duration to prevent turning the probe into an infinite hang.
            if (duration < 0 || duration > 3000) {
                response.sendError(HttpServletResponse.SC_BAD_REQUEST);
                return;
            }
            try {
                Thread.sleep(duration);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                return;
            }
            response.getWriter().println(
                    "release=" + label + "; finishedDelayMs=" + duration);
            return;
        }
        response.sendError(HttpServletResponse.SC_NOT_FOUND);
    }
}
~~~

**Important limitations of this example:**

- `/health/live` only shows the Servlet responds—it **does not prove** databases or features are healthy.
- `/health/ready` flips true after `init()`, fine for a **minimal lab**; production must check initializers, secrets, DB schemas, and draining state.
- `/api/session` intentionally creates sessions **for testing only**; its counter update is not atomic across concurrent requests on two nodes.
- `/api/delay` caps sleep at 3 seconds to simulate in-flight work; never expose unbounded sleep endpoints to the Internet.
- Standard Tomcat WAR deployment scans `@WebServlet` when metadata scanning is enabled. Under minimal programmatic `Tomcat.addContext()`, register Servlets in code rather than expecting annotation scanning.
- There is no remote endpoint to toggle readiness here; test draining via your LB/orchestrator or an authenticated **test-only control**, never a public `/drain` URL.

### 6.4. Building Two Versions in the Lab Project

~~~bash
# Build release 001 with releaseLabel=001 in web.xml.
mvn -q clean package
cp target/orders.war ./orders-001.war
sha256sum ./orders-001.war

# After updating releaseLabel to 002 via controlled source change:
mvn -q clean package
cp target/orders.war ./orders-002.war
sha256sum ./orders-002.war
~~~

`orders-001.war` and `orders-002.war` are **artifact archive names**, not Tomcat parallel-deployment filenames. When promoting into `appBase`, rename to `orders##001.war` and `orders##002.war`. Never drop both `orders-001.war` and `orders-002.war` into `webapps` expecting Tomcat to map both to `/orders`—Tomcat treats them as two separate context paths.

### 6.5. Servlet Smoke Test

~~~bash
# Assumes lab Tomcat already deployed orders.war at /orders.
curl --silent --show-error --include \
    http://127.0.0.1:8080/orders/health/live
curl --silent --show-error --include \
    http://127.0.0.1:8080/orders/health/ready
curl --silent --show-error \
    http://127.0.0.1:8080/orders/api/version
curl --silent --show-error \
    'http://127.0.0.1:8080/orders/api/delay?ms=500'
~~~

Lab expectations: both health routes return `204`; `/api/version` prints release and `webappVersion`; `/api/delay` waits ~500 ms and returns text. Without a `##version` suffix, `webappVersion` may be blank. Measure duration via `curl -w '%{time_total}\n'` alongside server logs, remembering client timing is **end-to-end** including network overhead.

## 7. Pre-Deploy: Testing Build and Packaging

Deployment pipelines should reject broken WARs as early as possible before Tomcat ever faces live traffic.

### 7.1. Package Checks

| Item | Criterion | Failure Mode Caught |
|---|---|---|
| JDK bytecode target | Compatible with Tomcat Java runtime | `UnsupportedClassVersionError` |
| Namespace | `jakarta.servlet` for Tomcat 10.1/11 | `NoClassDefFoundError: javax.servlet` |
| WAR layout | Valid `WEB-INF/classes`, `WEB-INF/lib`, metadata | Servlets/Filters not scanned |
| Dependencies | No duplicate Servlet APIs conflicting with Tomcat | `LinkageError`, `NoSuchMethodError` |
| `web.xml` | Valid XML/schema for Servlet version | Context startup failure |
| Context descriptor | No unauthorized JNDI or privilege escalations | Security and deploy conflicts |
| Secrets | No embedded keys, passwords, PII, or `tomcat-users.xml` | Credential exposure |
| Build identity | Traceable commit, version, and hash | Inability to distinguish releases behind LB |
| Tests | Unit, integration, contract, and security smoke pass | Regressions reaching deploy |

Tomcat 11 removes the legacy Java Security Manager. When strong isolation is required, use **separate instances, containers, or VMs** with OS/network permissions—never treat co-located WARs in one JVM as a security sandbox for untrusted code.

### 7.2. Early Checks in Lab/CI

~~~bash
# Run only in your lab project or authorized CI.
mvn -q clean verify
unzip -l target/orders.war | grep -E \
  'WEB-INF/(web.xml|classes|lib)' || true
sha256sum target/orders.war
~~~

The `grep` command is a quick sanity glance—it **never replaces** schema checks, compilation/testing, or security scans. An absent `WEB-INF/lib` when a minimal Servlet WAR uses only `provided` dependencies is not automatically an error. Inspect outputs and understand why the archive looks as it does.

## 8. Tomcat `Host`: `deployOnStartup`, `autoDeploy`, `unpackWARs`

Tomcat's `Host` controls discovery of WARs and Context descriptors. Example `Host` fragment (never add a duplicate `Host` just to paste this):

~~~xml
<Host name="localhost" appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true">
    <!-- Existing Valves and Host settings remain intact. -->
</Host>
~~~

### 8.1. Meaning of Each Attribute

| Attribute | When `true` | When `false` |
|---|---|---|
| `deployOnStartup` | Tomcat scans and deploys apps at `Host` startup | Does not auto-deploy new artifacts just on startup |
| `autoDeploy` | `Host` polls for changes **while running** and deploys/reloads/redeploys | File changes at runtime do not trigger deployment |
| `unpackWARs` | Tomcat unpacks WARs into exploded directories | Runs straight from archive; alters I/O and reload support |
| `undeployOldVersions` | May remove old versions lacking active sessions in parallel deploy when `autoDeploy` is on | Leaves old versions intact |

In Tomcat 11, `autoDeploy` and `deployOnStartup` typically default to `true`, and `undeployOldVersions` to `false`. Always inspect the **effective `Host` config** on your live target rather than relying on defaults if operations hardened the setup.

### 8.2. Avoiding Unintended Redeploys When Copying WARs

With `autoDeploy="true"`, writing a large WAR directly into `appBase` while Tomcat scans can expose a **partially written file** or trigger premature redeploys. A safer pattern:

1. Upload the artifact into a **staging directory outside `appBase`** and verify SHA-256.
2. Promote the **complete artifact** via atomic rename on the same filesystem where supported, or deploy via a staging-aware API/pipeline.
3. Watch deployer logs, Context state, and health until PASS.
4. Never edit exploded `WEB-INF/classes`, `lib`, or `web.xml` directly at runtime.

Atomic rename only makes **the filename entry** atomic on supporting local filesystems; it never makes JVM/Context readiness atomic. Across different mounts or network filesystems, `mv` degrades into copy + delete and is **not atomic**. Check filesystem semantics instead of assuming "rename equals zero downtime."

### 8.3. Context Descriptors and Double Deployment

If you place a Context descriptor at `$CATALINA_BASE/conf/[engine]/[host]/orders.xml` while also keeping a WAR in `appBase`, follow Tomcat's naming/`docBase` rules strictly. Pointing `docBase` into `appBase` improperly causes Tomcat to deploy the app **twice**. When using custom descriptors, audit `deployXML`, `copyXML`, `autoDeploy`, and the single source of truth so two mechanisms never fight over the same path.

## 9. Testing Initial Deployment

Test case `DPL-001` — **fresh deploy** in a single-node lab:

| Property | Value |
|---|---|
| Preconditions | No `/orders` Context exists; v001 artifact hash recorded |
| Action | Deploy v001 via the single chosen mechanism |
| Expected Context | `Running`/`STARTED`; no duplicate Context |
| Expected HTTP | `/orders/health/ready` 204; `/orders/api/version` reports v001 |
| Side effects | JDBC/JNDI/init succeed; no admin endpoints exposed |
| Failure | WAR startup fails, 404, wrong release label, class errors, unexpected sessions |

### 9.1. Manual `appBase` Deployment in Lab

When `Host` sets `autoDeploy="true"`, promote a complete WAR to:

~~~text
$CATALINA_BASE/webapps/orders.war
~~~

With `deployOnStartup="true"`, you can also stage the WAR **before starting** Tomcat. Verify startup logs, Context inventory, version endpoint, and HTTP smoke—never just `ls webapps`. Never run `cp`/`rm` manually inside production `appBase` if a pipeline owns it.

### 9.2. Common Fresh-Deploy Symptoms

- Context `/orders` exists yet `/orders/api/version` returns 404: annotations not scanned, wrong path, or wrong WAR artifact.
- HTTP 500: Servlet init, Filter, listener, or JNDI error, or traffic hit before ready.
- Tomcat does not listen: Connector bound wrong IP/port or process failed start.
- `NoClassDefFoundError`: `javax`/`jakarta` mismatch or dependency classloader issue.
- App reports Ready before DB migrations finish: readiness defined too early or migration race.

### 9.3. Deploy Gate Never Relies on Manager Output Alone

~~~text
Manager / deployer says OK
          AND
Context state = running
          AND
Version endpoint = expected build
          AND
Readiness = success
          AND
Critical smoke + data checks = PASS
          AND
SLO metrics are stable
     --> Promote release
~~~

If any condition fails, keep the backend out of traffic, archive evidence, and initiate rollback/remediation rather than blindly retrying deployment.

## 10. Tomcat Manager Text API: Authorized Testing and Side Effects

Tomcat Manager is a **high-privilege admin webapp**, not a public health endpoint. When enabled for labs, restrict `manager-script` to automation-only accounts protected by network ACLs/IPs, storing credentials in a secret manager or owner-only file. **Never** combine `manager-gui` and `manager-script` on one account unnecessarily; GUI and script endpoints use different CSRF/security models.

Manager text API endpoints take the form:

~~~text
http://127.0.0.1:8080/manager/text/{command}?{parameters}
~~~

**The commands below are for reading and practicing in a lab Tomcat only.** Before running mutating commands, confirm target server, Host, Context, WAR, and ownership. In real environments, require TLS or an approved private/SSH tunnel; never expose Manager to the public Internet.

### 10.1. Running a Read-Only Command

~~~bash
# Netrc holds LAB manager-script credentials, readable by owner only;
# never commit to repos/CI output or leak in process command-line args.
export MANAGER_NETRC=/secure/lab-manager.netrc

curl --silent --show-error \
  --netrc-file "$MANAGER_NETRC" \
  'http://127.0.0.1:8080/manager/text/list'
~~~

Illustrative response:

~~~text
OK - Listed applications for virtual host localhost
/:running:0:ROOT
/orders:running:0:orders
~~~

Manager text success lines start with `OK`; failures start with `FAIL`. Deploy scripts **must parse** the first line and **subsequently verify health/version**, since HTTP 200 or `curl` exit code 0 alone does not guarantee success. Never log `serverinfo` or `jmxproxy` responses if they expose sensitive system details.

### 10.2. Commands to Distinguish Carefully

| Command | Meaning | Warning |
|---|---|---|
| `/list` | Lists running/stopped Contexts and sessions | Admin metadata; keep private |
| `/reload?path=/orders` | Stops and reloads classes/resources of an existing Context | Does not pick up packed WAR updates in all modes |
| `/stop?path=/orders` | Stops Context; remains deployed | Users may hit 404 for that Context |
| `/start?path=/orders` | Starts a stopped Context | Does not deploy new code/versions |
| `/deploy?...` | Deploys WAR, directory, or version | Can collide with or replace existing Context |
| `/undeploy?path=/orders` | Removes Context and may delete `appBase` artifacts | Never confuse with `stop` |

### 10.3. Manager PUT Deploy Example — **Lab Only**

~~~bash
# Do not run if Context /orders is owned by another worker/service.
# Account and endpoint exist only in your isolated Tomcat lab.
curl --silent --show-error \
  --netrc-file "$MANAGER_NETRC" \
  --upload-file ./orders-001.war \
  'http://127.0.0.1:8080/manager/text/deploy?path=/orders'
~~~

Success looks like `OK - Deployed application at context path /orders`. If the Context path already exists, Manager may return `FAIL`. Do not blindly slap on `update=true` as a fix-all: Manager docs explain that updating the same path **undeploys the old version first**, which can drop in-memory sessions on stateful apps. Choose an approved deployment strategy before replacing artifacts.

### 10.4. Testing Context `START`/`STOP` — Not a Full JVM Shutdown

~~~bash
# State-changing commands, strictly on a lab server for owned Contexts.
curl --silent --show-error --netrc-file "$MANAGER_NETRC" \
  'http://127.0.0.1:8080/manager/text/stop?path=/orders'

curl --silent --show-error --netrc-file "$MANAGER_NETRC" \
  'http://127.0.0.1:8080/manager/text/start?path=/orders'
~~~

Expected behavior: after `stop`, `/orders` becomes unavailable while sibling Contexts in the same Tomcat stay up. After `start`, `/orders` must pass init, readiness, and smoke again. Run these tests only after draining lab traffic so active requests are not abruptly dropped.

### 10.5. `UNDEPLOY` Can Delete Files — A Destructive Operation

~~~text
Manager /stop:
    stops the Context; does NOT delete the WAR from Host appBase

Manager /undeploy:
    stops and removes the Context;
    MAY delete the WAR, exploded directory, and Context XML in appBase/configBase
~~~

Tomcat Manager documentation warns that `/undeploy` deletes web application artifacts inside the Host's `appBase`. Therefore **never put `undeploy` in simple health-check or shutdown runbooks**. Any rollback or version-retire procedure must list exactly which artifacts may be deleted and how they are backed up.

## 11. Testing `reload`: Classloaders, Listeners, and Sessions

`reload` stops and reinitializes a web application Context to load updated classes/resources, without **restarting the full Tomcat Server**. Shared components such as Connectors, Engine, and Host stay alive.

### 11.1. Test Case `RLD-001`

| Before | Action | After / Expected |
|---|---|---|
| Context Running, v001, lab sessions active | Manager `reload` on supported exploded app | Context returns Running, health 204 |
| Listeners/Servlets initialized | `reload` | `contextDestroyed`/`destroy`/init run cleanly without duplicates |
| App owns scheduled executor | `reload` | Old executor stopped, zero growing orphan threads |
| JDBC pool / JNDI | `reload` | Old connections closed cleanly, new pool usable |
| Lab session counter | `reload` | May survive or clear depending on Manager/config; **measure, never guess** |
| Access / error logs | `reload` | No recurring classloader-leak warnings |

In Tomcat 11 Manager, when deploying straight **from a non-unpacked WAR archive**, `reload` to pick up new classes or `web.xml` is unsupported; docs direct redeploying the WAR instead. Never treat `reloadable="true"` as safe "hot reload" in production: Tomcat documents significant class-file polling overhead and advises against it in production.

### 11.2. Testing Session Persistence Across Reloads

`StandardManager` stores sessions on the heap and **supports serializing them across restart/reload when `pathname` is configured** and objects qualify. In Tomcat 11, `pathname` may default to null (persistence disabled); never assume sessions survive automatically like older Tomcat 9 defaults. When enabled:

~~~xml
<!-- Lab Context fragment; do not create a duplicate Context. -->
<Manager pathname="SESSIONS.ser" />
~~~

Session attributes must be `Serializable`, classes must remain deserialization-compatible, and the session file path must exist with write permissions. Normal shutdown/reload persistence **does not preserve sessions** across `SIGKILL`, OOM, or Pod recreation on ephemeral storage.

### 11.3. Watching for Classloader Leaks

After 5–10 **lab reload** cycles:

- Compare live thread counts, post-GC metaspace/heap, active JDBC connections, and open temp files.
- Check Tomcat logs for warnings about threads, `ThreadLocal`s, JDBC drivers, timers, or references pinning the old webapp classloader.
- Verify old classloaders get garbage-collected within reasonable time; a single sample bump is not proof of a leak.
- Using JFR or heap dumps (in authorized environments only), trace GC roots before concluding root cause.

`Servlet.destroy()`, `ServletContextListener.contextDestroyed()`, and framework disposal hooks must shut down executors, connection pools, HTTP clients, custom MBeans, and app-spawned threads. Tomcat includes leak-prevention mitigations, yet cannot replace proper application lifecycle cleanup.

## 12. Testing Redeploy: Replacing an App and Verifying the New State

**Redeploy** normally creates a fresh Context and webapp classloader. It triggers when replacing a WAR, editing a Context descriptor, invoking Manager update, or running pipeline deploys depending on configuration. Compared to reload, the greater risk is **dropping old session state and resources**, plus downtime if only one node exists.

### 12.1. Test Case `RDP-001` — v001 → v002

1. Record baseline: Context state, SHA-256 of v001, `/api/version`, lab session counter, p95 latency, and active requests.
2. Pick **one** deployment mechanism: Manager update, `autoDeploy` file swap, or orchestrator rollout—**never mix two simultaneously**.
3. Behind an LB, drain the node from new requests first after verifying sibling capacity.
4. Promote verified v002 bytes and await Tomcat/Context transition.
5. Inspect Manager `/list` or JMX, Tomcat logs, and status/version—never just WAR file timestamps.
6. Run health, API smoke, authn/authz tests, and business data assertions.
7. Test **old** and **new** session cookies to verify preservation or invalidation per contract.
8. Measure 5xx, downtime, retries, startup time, and CPU/GC/DB connection spikes.
9. Re-admit traffic gradually as a canary and compare against baseline.
10. On gate failure, trigger the explicit rollback path rather than blindly retrying redeploys.

### 12.2. Version Evidence

~~~text
Before:
  GET /orders/api/version --> release=001
  artifact hash          --> sha256:...001

After redeploy:
  GET /orders/api/version --> release=002
  artifact hash          --> sha256:...002
~~~

Illustrative output only. Tomcat's parallel-deployment `webappVersion` and the WAR's internal `releaseLabel` are **independent**; pipelines should align them, yet they do not enforce each other automatically. Never take one node's `/api/version` as proof the entire fleet upgraded.

### 12.3. Session Risks After Redeploy

| Design | What to Check |
|---|---|
| `HttpSession` in local heap only | Redeploys can drop user logins and carts |
| `StandardManager` persistence enabled | Serialization/class compatibility, shutdown/redeploy rules |
| Cluster `DeltaManager`/`BackupManager` | Timely replication and cross-node class compatibility |
| External session store | Session schema, TTL, concurrent updates, invalidation |
| Stateless API + database | Idempotency/retries, business state, DB migrations |

**Sticky sessions never turn an arbitrary redeploy into "zero session loss."** Stickiness routes back to the same node, yet that node's redeployed Context may have wiped its heap state.

## 13. Parallel Deployment: `orders##001.war` and `orders##002.war`

Tomcat supports **parallel deployment**: multiple versions sharing one **context path** with distinct **webapp versions**, e.g.:

~~~text
$CATALINA_BASE/webapps/orders##001.war
$CATALINA_BASE/webapps/orders##002.war

Public context path remains: /orders
Webapp versions: 001 and 002
~~~

Tomcat routing rules:

1. Requests **without a matching session** normally route to the **latest deployed version**.
2. Requests **with a session** recognized by one version's Manager stay pinned to that version.
3. When a session does not match any active version, verify fallback routing experimentally rather than guessing all clients cling to the old release.

Tomcat compares version strings **lexicographically**; zero-pad (`001`, `002`, `011`) so ordering increases properly. Naming `orders##11.war` and `orders##2.war` causes lexicographical comparison to treat `"11"` as older than `"2"`.

### 13.1. Test Prediction Table

| Client / Request | Which Version Holds the Session? | Expected Routing |
|---|---|---|
| New client, no session | None | Latest version `002` |
| Existing client sending valid v001 `JSESSIONID` | `001` | Continues on v001 |
| Client with v002 session | `002` | Continues on v002 |
| Cookie matching no existing session | None | Per fallback routing, usually latest |
| Both versions unhealthy | None | Errors even while Host/Connector stays alive |

### 13.2. Session Affinity Lab with Cookie Jars

**Precondition:** Initially deploy only `orders##001.war` so a client creates a session on v001:

~~~bash
curl --silent --show-error \
  --cookie-jar ./lab-session.txt \
  --cookie ./lab-session.txt \
  http://127.0.0.1:8080/orders/api/session
~~~

After deploying `orders##002.war` alongside it without deleting v001:

~~~bash
# Existing client keeps v001 lab cookie.
curl --silent --show-error \
  --cookie ./lab-session.txt \
  http://127.0.0.1:8080/orders/api/version

# New client has no cookie.
curl --silent --show-error \
  http://127.0.0.1:8080/orders/api/version
~~~

Expectation: the existing client sees `release=001` while the new client sees `release=002`. Cross-check `/manager/text/list` or per-version JMX; never assume old sessions auto-migrate to v002. Protect `lab-session.txt` permissions, never commit it, and delete it after the lab.

### 13.3. Parallel Deployment Is Not Full-System Blue-Green

Parallel deployment happens **inside a single Tomcat Host** and does not:

- Provision spare capacity on another node.
- Make database migrations backward-compatible.
- Keep WebSocket or long-polling sockets open when an old Context retires.
- Replicate sessions across nodes or between separate webapp classloaders.
- Cut all clients over to v002 simultaneously.
- Prevent regressions in downstream services, queues, or event schemas.

For critical releases, pair with LB/canaries, metrics, and schema compatibility rather than equating `##002` filenames with zero downtime.

### 13.4. Retiring the Old Version After Draining

Retire v001 only under an explicit policy: wait for old sessions to expire, migrate/notify users actively, or store state outside the JVM. `Host.undeployOldVersions` auto-deletes inactive older versions when `autoDeploy` is on; Tomcat 11 defaults it to `false`. Unless you intend to lose old rollback artifacts or session policies are ready, **never** enable auto-undeploy just to keep `webapps` tidy.

## 14. Testing Concurrent Requests and Session Consistency

An easily missed test: **the same browser sends two concurrent requests** while v001 redeploys or v002 rolls in. Requirements:

- Old session IDs must never attach to the wrong principal.
- Concurrent requests must handle invalidated session objects gracefully.
- Cart/draft order state must not suffer lost updates under concurrent writes.
- CSRF tokens and login/logout state stay valid across failover/redeploy.
- Session attribute serialization is tested across both old and new code.
- WebSockets/SSE define explicit close codes and reconnect policies rather than expecting magic recovery.

In the lab Servlet, `/api/session` increments without distributed locking and must never serve as a real shopping-cart pattern. Critical mutations require DB transactions, optimistic locking, or idempotency keys per contract.

### 14.1. Tests Cannot Rely Solely on Unauthenticated `GET`s

A new release can return HTTP 200 on `/api/version` while still:

- Failing to deserialize v001 sessions due to class/`serialVersionUID` changes.
- Breaking auth Filters post-login.
- Returning 403 due to changed `Realm`/JNDI policies.
- Duplicating DB writes on retried POSTs.
- Emitting wrong `Secure`/`SameSite`/`Path` cookie flags behind a reverse proxy.

Authenticated smoke and synthetic business flows are mandatory before ramping traffic to a new version.

## 15. Testing Shutdown: Stopping a Context vs. Stopping the JVM

A web app has multiple shutdown paths:

~~~text
Stop one Context (/orders)
     -> Servlet/Filter/Listener lifecycle -> /orders unavailable
     -> Tomcat JVM + other Contexts may continue

Stop Tomcat Server/JVM
     -> stop accepting new traffic + shutdown components
     -> all Contexts, Connectors and shared resources affected

Kill/OOM/host failure
     -> may not run cleanup hooks
     -> in-flight requests/state may be lost
~~~

**Gracefully stopping a Context** does not automatically drain every open HTTP socket cleanly, and **graceful JVM shutdown** does not automatically preserve in-memory sessions or uncommitted transactions. Test both client behavior and resource cleanup.

### 15.1. Shutdown Milestones to Log

| Milestone | Event | Indicator |
|---|---|---|
| `T0` | Node starts draining; readiness false | LB / `EndpointSlice` drops endpoint from active traffic |
| `T1` | Zero new sessions/requests per routing policy | Request rate drops near 0 (excluding persistent sockets) |
| `T2` | Bounded wait for in-flight requests/streams | Active requests drop to expected level |
| `T3` | Send `TERM` or supported stop mechanism | Tomcat lifecycle / OS events |
| `T4` | `Servlet.destroy`, listeners, and pools clean up | Logs/JMX, DB connections closed |
| `T5` | Process exits, sockets close, port free | PID status / port listener check |

`T0→T5` depends on LB propagation, keep-alive, long polling/WebSockets, transaction timeouts, and grace windows. Never stall shutdown indefinitely waiting for stuck requests; enforce deadlines, idempotency, and client retries.

### 15.2. How Tomcat Stops Depends on the Launcher

| Environment | Mechanism to Test | Warning |
|---|---|---|
| Standalone with `catalina.sh` | `catalina.sh stop` via configured shutdown mechanism | Requires shutdown port configured for scripts |
| Java process under `systemd` | `systemctl stop`/`TERM` per unit and Tomcat lifecycle | PID1, `ExecStop`, timeouts, and signal handling |
| Embedded Tomcat / Spring Boot | Application shutdown hook / Context close | Framework/Servlet resource lifecycle |
| Docker / container | Runtime sends `TERM` to PID1 | Shell wrappers that fail to forward `TERM` cause `SIGKILL` |
| Kubernetes | Pod termination + `EndpointSlice` + `preStop` + `TERM` | Grace period starts ticking at termination |
| Tomcat Manager `/stop` | Stops one webapp Context only | Never stops the JVM or Connector |

Tomcat 11 `Server` documentation notes that `port="-1"` **disables the shutdown port**, which also prevents standard `shutdown.sh`/`catalina.sh stop` scripts from shutting Tomcat down via the socket command. Never disable the shutdown port while expecting `shutdown.sh` to work; use a verified `systemd`, Apache Commons Daemon, or container runtime lifecycle instead. Never expose the shutdown listener publicly.

## 16. Shutdown Testing with In-Flight Requests

Test case `SDN-001` — **stopping one backend after draining** in a two-node lab:

1. Balance traffic across healthy nodes A and B with sufficient spare capacity.
2. Send `/orders/api/delay?ms=2500` to A **identifiably** via logs or test routing.
3. Drain A at the LB: stop new traffic to A without stopping Tomcat yet.
4. Watch in-flight work finish within policy via `currentThreadsBusy` and access logs.
5. Trigger graceful stop on **lab instance A**.
6. Verify the in-flight request finishes or times out **per contract**; record client status, body, latency, and retry behavior.
7. Send new requests through the LB and confirm B serves the right version cleanly.
8. Verify A closed JDBC connections and executors with zero lingering sockets or threads.
9. Restart A and verify readiness/version before re-entering the LB pool.

### 16.1. Measuring a Controlled Long Request

~~~bash
# Lab A only; endpoint caps delay at 3000 ms.
curl --silent --show-error --include \
     --max-time 5 \
     'http://127.0.0.1:8080/orders/api/delay?ms=2500'
~~~

Running this sequentially does not test shutdown overlap; launch the request in one terminal and trigger drain/stop in another within your authorized lab. A single `200` proves only that **one observed request** survived. Use a concurrency harness with trace IDs to verify zero-drop rates at p99.

### 16.2. Shutdown on a Single-Tomcat Setup

Stopping the sole JVM serving traffic causes downtime. That validates lifecycle cleanup, **never** "zero downtime." Availability claims require redundant backends with verified LB routing and draining.

### 16.3. Sessions and Long-Lived Connections

- In-memory `HttpSession`s disappear on stop unless persisted or replicated.
- HTTP keep-alive sockets do not migrate across nodes; clients must reconnect.
- WebSockets/SSE outlive short drain budgets and need close/reconnect and event-replay policies.
- In-flight orders/transactions belong in durable DB transactions with idempotency, not sessions alone.
- TCP successes after LB removal may reuse old pooled connections, so verify backend logs directly.

## 17. Testing Resource Cleanup: Look Beyond Process Exit

Leaks often surface only after 5–20 deploy/reload cycles rather than the first stop:

| Resource | If Not Cleaned Up | How to Check |
|---|---|---|
| `Thread` / scheduled executor | Pins old classloader, duplicates jobs, leaks CPU | Thread dumps, thread names, shutdown logs |
| JDBC Connection / `DataSource` | Connection leaks, exhausted pools | Pool active/waiters, DB sessions |
| HTTP client pools | Unreleased sockets and file descriptors | Socket counts, resource metrics |
| `ThreadLocal` | Retains old WAR objects across reloads | Tomcat warnings, heap GC roots |
| Servlet listeners | Double callbacks or missing disposal | Event logs, invocation counts |
| MBeans / JMX registrations | `InstanceAlreadyExistsException`, stale metrics | MBean inventory, duplicate names |
| File watchers / timers | File locks, duplicate event handling | Open file handles, thread dumps |
| Temp / uploads | Disk exhaustion or leaked PII | Temp dir size, retention, permissions |
| Session serialization | `NotSerializableException`, incompatible classes | Manager logs, session smoke |

### 17.1. Leak-Detection Strategy

1. Capture a baseline on a warmed-up JVM after GC stabilizes.
2. Repeat deploy/reload cycles in the lab with identical actions and synthetic load.
3. Compare metrics **after each cycle**, not only at startup peak.
4. Watch for classloaders pinned by threads, drivers, `ThreadLocal`s, scheduled tasks, or static maps in common loaders.
5. Capture lab thread dumps and heap snapshots when trends climb; inspect GC roots.
6. Fix application lifecycle hooks and retest—never mask leaks by bumping heap or wiping `work` manually.

When stopping/redeploying a WAR that consumes a shared Server/Host JNDI resource, separate ownership of **Context-local resources** from **shared resources** so one Context never force-closes a global pool still serving sibling apps.

## 18. Kubernetes: Rolling Updates and Graceful Termination

Kubernetes does not deploy WARs into a long-lived Tomcat via Manager. Instead, a **new immutable container image** bundling Tomcat + WAR (or Embedded Tomcat) rolls out via Deployment ReplicaSets.

**Lab** manifest example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-lab
  template:
    metadata:
      labels:
        app: orders-lab
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: tomcat
          image: registry.example.invalid/orders@sha256:REPLACE_WITH_VALID_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /orders/health/live
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          livenessProbe:
            httpGet:
              path: /orders/health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /orders/health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
---
apiVersion: v1
kind: Service
metadata:
  name: orders-lab
spec:
  selector:
    app: orders-lab
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

`REPLACE_WITH_VALID_DIGEST` is a placeholder, **not a pullable image**; replace it with an approved digest and verify exact Context/port inside the image. `maxUnavailable: 0` does not magically yield zero downtime: you need cluster capacity for surge Pods, accurate readiness, and healthy headroom on old Pods.

### 18.1. Probes as Rollout Gates

- `startupProbe` grants boot time for WAR/JVM init while holding off liveness/readiness checks.
- `livenessProbe` detects unrecoverable wedged instances and must not depend on shared databases.
- `readinessProbe` keeps traffic off new Pods until Contexts and routes are ready.
- Pod termination marks the `EndpointSlice` terminating and `ready=false`, though LBs and clients still experience propagation lag and pooled connections.

### 18.2. Shutdown Time Budget

~~~text
EndpointSlice + LB propagation / preStop:   5 seconds (estimated)
In-flight request drain:                 30 seconds (estimated)
JVM/Tomcat cleanup:                      10 seconds (estimated)
Safety margin:                           10 seconds (estimated)
-------------------------------------------------------
Suggested Pod grace period:              55+ seconds
~~~

This illustrates **how to budget**, not a rigid constant. Kubelet starts counting `terminationGracePeriodSeconds` at Pod termination, including `preStop` execution. Exceeding the budget triggers `SIGKILL`, cutting off shutdown hooks. Test real traffic and long requests in staging to size the budget accurately.

### 18.3. Checking `kubectl rollout status` Is Insufficient

~~~bash
# Read-only status checks; substitute real namespace/deployment.
kubectl -n <ns> get deployment orders-lab -o wide
kubectl -n <ns> rollout status deployment/orders-lab
kubectl -n <ns> get pods -l app=orders-lab -o wide
kubectl -n <ns> get endpointslice -l \
  kubernetes.io/service-name=orders-lab
~~~

Replace `<ns>` with your real namespace; pasting `<...>` literally makes the shell treat angle brackets as redirections. `successfully rolled out` confirms **orchestrator state only**, never checkout, auth, latency, or DB schema compatibility. Follow with smoke tests, gates, and ingress metrics.

## 19. Distinguishing Rollback, Failover, and Disaster Recovery

| Concept | Trigger | Goal | What It Does Not Solve |
|---|---|---|---|
| **Rollback** | Regression in new version | Restore a known-good release | Does not auto-revert DB/state/schema |
| **Failover** | Unhealthy node or AZ | Route traffic to healthy backends | Does not fix bugs present in all versions |
| **Retry** | Transient request/network failure | Safely retry an operation | Causes duplicate writes if not idempotent |
| **Disaster recovery** | Cluster, DB, or site loss | Restore service/data from backups/replicas | Separate RTO/RPO beyond swapping images |
| **Hotfix forward** | Rollback unsafe due to state changes | Ship a patch compatible with new data | Requires full build/test/release gates |

A solid rollback plan defines **the rollback target**, approval authority, and irreversible data boundaries. If v002 added new columns or event schemas that crash v001, rolling back to v001 **worsens the outage**. Verify backward compatibility ahead of time or fix forward.

## 20. Single-Tomcat Rollback: Store the Old WAR Outside `appBase`

Test case `RBK-001` — rollback in a **single-node lab**:

1. Store v001 in an immutable archive outside `appBase` with SHA-256, manifest, and matching config.
2. Deploy v001 and pass baseline smoke.
3. Deploy v002 via **one** chosen mechanism (Manager update or controlled redeploy) and observe the failed gate.
4. On v002 failure, drain/stop incoming traffic to the lab node to avoid writes mid-switch.
5. Redeploy **the exact archived v001 artifact**—never rebuild from source where dependencies might shift.
6. Verify checksum, Context state, `/api/version` returning `001`, and DB read/write health.
7. Run auth/session, API/business, and cleanup/timeout smoke tests.
8. If PASS, mark rollback confirmed; otherwise keep the node out of traffic and escalate to incident/fix-forward.

### 20.1. Limitations of Single-Node Rollback

On a single Tomcat, removing v002 and restoring v001 incurs downtime. Using `/manager/text/deploy?update=true` undeploys the old Context before deploying the new one; it is **not** an atomic live-traffic switch. If v002 mutated DB data, redeploying v001 will not revert database changes.

### 20.2. Never Let `undeploy` Delete Your Rollback Artifact

Because Manager `undeploy` deletes WARs and exploded directories in `appBase`, rollback artifacts **must live in an external artifact repository or protected backup directory**. Never plan a rollback by "copying back the file from `appBase`" if undeploy deletes that very file.

## 21. Rollback with Tomcat Parallel Deployment

Suppose `orders##001.war` and `orders##002.war` are both deployed:

1. Keep v001 deployed on the Host throughout the v002 canary.
2. Track active session/client counts per version.
3. If v002 fails, define how to **stop new clients from hitting v002** per routing policy. Tomcat sends sessionless requests to the latest version, so merely "keeping v001 around" **does not** roll back new clients.
4. After deciding and draining active v002 sessions/requests, retire v002 via an approved method—remembering `undeploy` deletes v002's artifact.
5. Once v002 is gone, sessionless clients fall back to `001`; verify live.
6. Sessions created on v002 **do not migrate** to v001 without explicit storage/migration support; enforce re-login or state transition per contract.
7. Run v001 smoke tests against the live DB schema including writes.
8. Never enable `undeployOldVersions` if it could delete a version needed for rollback.

### 21.1. Watch Lexicographical "Latest" Routing

~~~text
orders##001.war    (old release)
orders##002.war    (new release)
  -> Sessionless clients tend toward 002

Retire 002 after a controlled rollback decision:
  -> Sessionless clients tend toward 001
  -> Existing 002 sessions may drop or fail deserialization on 001
~~~

For **exact traffic-percentage canaries**, Tomcat parallel deployment alone is usually insufficient because routing follows session version. Use LB-level traffic splitting or separate backend pools for clean 5%/20%/50% canaries and instant rollbacks.

## 22. Multi-Node Rollback: Blue-Green and Kubernetes `rollout undo`

**Blue-green** separates two backend pools running different versions:

~~~text
            +-- Blue: Tomcat nodes v001 (verified)
Client -> LB|
            +-- Green: Tomcat nodes v002 (new)
~~~

Workflow:

1. Deploy Green offline; pass readiness, integration, and synthetic tests.
2. Shift a canary slice of traffic to Green and compare per-version metrics.
3. If gates pass, ramp traffic gradually; keep Blue warm until the soak/rollback window closes.
4. On failure, shift new traffic back to Blue while draining Green gracefully per policy.
5. Verify Blue reads/writes the DB cleanly post-v002 and check session continuity.
6. Retire the superseded pool only after the safety window passes.

### 22.1. Kubernetes Revision Rollback

With a Deployment retaining ReplicaSet history, rollback uses:

~~~bash
# Mutates rollout — run ONLY on an assigned Kubernetes lab.
# Inspect history and exact revision before rolling back.
kubectl -n <ns> rollout history deployment/orders-lab

# Example rollback to an explicit revision (replace N with actual revision).
kubectl -n <ns> rollout undo deployment/orders-lab --to-revision=N

# Then verify rollout, version, health, and business smoke.
kubectl -n <ns> rollout status deployment/orders-lab
~~~

Never run `rollout undo` on production straight from an example. Kubernetes restores only **the Pod template from an earlier ReplicaSet revision**; it **does not**:

- Revert database schemas or mutated rows.
- Restore lost in-memory `HttpSession`s from terminated Pods.
- Guarantee mutable image tags still point to the old bytes.
- Revert external secrets or config maps changed out-of-band.
- Undo external API calls, queue messages, or file mutations.

Production rollouts/rollbacks must therefore combine **immutable image digests**, versioned configuration, and expand–contract database migrations.

### 22.2. Post-Orchestrator Rollback Gate

~~~text
kubectl rollout undo returned 0
       |
       v
Desired ReplicaSet version = v001?
       |
       v
All required ready replicas available?
       |
       v
Ingress routes v001 and no unexpected v002?
       |
       v
Auth/session/data writes compatible?
       |
       v
Error/latency SLO recovered?
       |
       v
ROLLBACK CONFIRMED
~~~

Until every gate passes, keep status **`ROLLBACK IN PROGRESS / FAILED`**—never close an incident simply because `undo` exited 0.

## 23. Database Migrations: The Hardest Part of Rollbacks

Because v002 and v001 can run concurrently during a rolling window, **schemas and data must stay two-way compatible throughout the rollout window**. Dropping an old column the instant v002 deploys crashes v001 if rollback is needed.

### 23.1. Expand–Migrate–Contract

~~~text
V1 (running) uses customers.full_name
        |
        v
EXPAND: add nullable customers.display_name without dropping full_name
        |
        v
V2: reads both old/new, writes compatibly per policy
        |
        v
MIGRATE: backfill data and verify consistency
        |
        v
ROLLING/CANARY: V1 and V2 can coexist safely during transition
        |
        v
CONTRACT: drop full_name only after V1 is retired and rollback window closes
~~~

This illustrates migration logic, not literal SQL. Different databases impose distinct locking, index, default, and transactional DDL rules; migrations can cause table locks, full scans, or unique conflicts, so test against production-like DBs with realistic synthetic data scales.

### 23.2. Compatibility Test Matrix

| App | Pre-Migration Schema | Post-Expand Schema | Post-Contract Schema |
|---|---|---|---|
| v001 | PASS | **Must PASS** during rollback window | May FAIL; run only after retiring v001 |
| v002 | May PASS if designed | PASS | PASS after migration completes |

Not every pipeline runs v002 on the pre-expand schema; pipelines normally **run expand migrations before deploying v002**. However, as long as v001 stays live or rollback-eligible, the expanded schema must stay v001-compatible.

### 23.3. One-Way Data Mutations Cannot Auto-Revert

Deletes, account merges, new encryption formats, new event schemas, or new enum values unreadable by v001 are **irreversible** via simple SQL down-migrations. Mitigations:

- Gate features writing irreversible new formats behind flags until the rollback window closes.
- Maintain temporary dual-read/dual-write or backward-compatible representations.
- Record compatibility mappings and migration checkpoints.
- Use **fix forward** when rolling back code would break new data.
- Restore backups only after weighing RTO/RPO and lost user transactions.

**Never roll back a production database just to restore v001 code** without an explicit data-recovery runbook and authorization.

## 24. Controlled Fault Injection in Lab/Staging

Testing only the happy path never proves rollback capability. Every fault-injection test must define **lab scope, stop conditions, and blast-radius caps**.

| Fault Scenario | How to Simulate in Lab | Expected Behavior |
|---|---|---|
| Invalid WAR | Test build missing class/SPI or malformed `web.xml` | Deploy FAILS; node receives zero traffic |
| Wrong context path | Deploy `orders.war`, probe `/order` | 404 caught before promotion |
| DB unreachable | Block test DB or use test-only fault toggle | Readiness/transactions fail per policy without restart storm |
| Missing JNDI resource | Omit Resource in lab instance | Caught at startup or smoke |
| Reload class incompatibility | Controlled DTO change in test WAR | Deserialization error logged; rollback gate blocks |
| Partial artifact copy | Simulated in isolated staging filesystem | Deployer refuses unverified artifact |
| Stop with in-flight work | `/api/delay?ms=2500` + drain | Client outcome measured against deadline |
| Old session post-redeploy | v001 cookie jar → v002 | Session loss or retention matches contract |
| Stale proxy route | Retain old backend in lab LB | Detects unexpected version mix and halts rollout |
| Slow startup | Intentionally delay init in lab | Startup budget holds; zero premature liveness kills |
| OOM / resource exhaustion | Safe lab quotas isolated from shared nodes | Distinguishes OOM from probe failure and aborts |
| Incompatible DB schema | Test schema readable only by v002 | Rollback gate blocks restoring v001 to traffic |

### 24.1. Never Inject Faults by Destroying Live Data

- Never run `kill -9` on production to "test graceful shutdown"; `SIGKILL` **skips cleanup** by design.
- Never delete `webapps`/`work`/`temp` on a Tomcat serving live traffic just to "clean up."
- Never fill shared disks or bring down shared DBs to test readiness.
- Never expose Manager publicly or create unauthenticated drain APIs.
- Never leak real secrets inside cookie jars, stdout, CI logs, or reports.
- Cap timeouts and concurrency on slow-request and stress tests.

## 25. Measuring Availability and Performance During Rollouts

Measure before, during, and after deployment using the same metrics:

| Metric | Why It Matters |
|---|---|
| HTTP 2xx/4xx/5xx by version/backend | Separates client errors from release-induced faults |
| Proxy 502/503/504 | Clients can fail before requests ever reach Tomcat |
| p50/p95/p99 latency | Catches cold caches and thread saturation post-deploy |
| In-flight requests / queue wait | Confirms draining completes cleanly |
| Ready replicas / healthy LB backends | Verifies capacity while one node drains |
| Tomcat `currentThreadsBusy` / connections | Shows whether Connector threads are blocked |
| JDBC active / wait / query p99 | Catches redeploy connection storms and DB locks |
| JVM heap / metaspace / GC / RSS | Detects classloader leaks and warm-up memory spikes |
| Active sessions / re-login rate | Measures user impact across Context transitions |
| Release labels / commit IDs | Confirms live traffic split across versions |
| Startup / shutdown duration | Sizes probe budgets, grace periods, and rollout deadlines |

### 25.1. Consistent Time Windows Avoid Skewed Comparisons

~~~text
T-15 min : pre-deploy baseline
T0       : start v002 canary
T+5 min  : smoke and early health
T+15 min : soak under small traffic
T+30 min : decision point to ramp or roll back
T+60 min : long-tail and memory stability observation
~~~

Windows are illustrative; systems with slow boots, diurnal traffic, or critical transactions need tailored soak windows. Compare v001 and v002 under matching load mixes and dependency states rather than cherry-picking low-traffic p99 charts.

### 25.2. A Useful Formula

Observed error rate in a window:

\[
\text{error rate} = \frac{\text{5xx requests}}{\text{total requests}} \times 100\%.
\]

For example, 30 5xx responses out of 10,000 requests is 0.3%. Still, a single percentage is insufficient: weigh **business impact, error types, affected users, retries, duration, and baseline**. Even a tiny error rate on broken payment commits demands rollback.

### 25.3. Never Equate Manager Health with User SLOs

Manager `/list` showing `Running` and `/health/ready` returning `204` can still happen when:

- DB reads succeed while writes lock or fail.
- Reverse proxy Context rewrites are broken.
- OAuth callbacks redirect to an old host or port.
- Static asset caches serve mismatched versions.
- Spring/Security/JNDI configs fail only upon login.
- First requests stall due to lazy initialization.

Always follow port/health checks with controlled **business smoke and synthetic transactions**.

## 26. Recommended Test Case Matrix

| ID | Test Name | Setup | Primary Expectation |
|---|---|---|---|
| `DPL-001` | Fresh deploy | WAR v001, clean Context | Ready, exact version, smoke PASS |
| `DPL-002` | Bad WAR | Broken/truncated test WAR | Rejected before promotion; clear error logs |
| `DPL-003` | Wrong context path | URL missing prefix | 404 detected and gate FAILS |
| `DPL-004` | Missing JNDI | Omit test Resource | Caught at init or smoke |
| `RLD-001` | Reload exploded | Reloadable webapp | Clean stop/init, health PASS, zero leaks |
| `RLD-002` | Reload packed WAR | Unexploded WAR | Unsupported / ignores new code; use redeploy |
| `RDP-001` | v001 → v002 | Verified v002 artifact | Exact version, SLO, and session policy met |
| `RDP-002` | Repeated redeploys | 5–10 lab cycles | Zero rising orphan threads or connections |
| `RDP-003` | Partial copy / `autoDeploy` | Incomplete staged file | Unverified artifact never promoted |
| `SES-001` | Existing `JSESSIONID` | Cookie from v001 | Routed or invalidated per contract |
| `SES-002` | Parallel deployment | v001 + v002 | Old sessions → v001; new clients → v002 |
| `SES-003` | Session schema mismatch | Differing v001/v002 DTOs | Gate fails or migration handles cleanly |
| `SDN-001` | Graceful shutdown | LB A/B, long request | In-flight, drain, and cleanup pass |
| `SDN-002` | `SIGTERM` / Pod delete | Measured grace period | Removed from Service, exits within deadline |
| `SDN-003` | Fatal process exit | Lab JVM crash | Supervisor restarts; hooks not expected |
| `RBK-001` | Single-node rollback | v002 regression | v001 restored with measured downtime |
| `RBK-002` | Parallel rollback | v001/v002 on same Host | Latest routing and session policy respected |
| `RBK-003` | Kubernetes rollback | Archived ReplicaSet/image | v001 Ready; DB and SLO PASS |
| `DB-001` | Expand–contract | v001 + v002 + new schema | Both versions operate safely in window |
| `OPS-001` | Security | Manager, TLS, auth, logs | No public admin consoles or leaked secrets |

### 26.1. Minimum Test Result Record

~~~text
Test ID           : RDP-001
Environment       : staging-lab
Tomcat / JDK      : <actual versions>
Artifact old/new  : <hash001> / <hash002>
Context path      : /orders
Traffic scenario  : 100 req/s, 2 nodes (illustrative)
Start / end UTC   : <timestamps>
Expected          : v002 Ready, smoke PASS, no SLO violation
Observed          : <HTTP stats, logs, readiness, sessions>
PASS / FAIL       : <decision>
Evidence refs     : <CI log, dashboard, trace IDs>
Owner / Reviewer  : <role/team>
Rollback decision : <action/reason>
~~~

Angle-bracketed items are placeholders—never paste them literally into shell commands. Never include raw session IDs, tokens, customer PII, or plaintext credentials in test records.

## 27. Shell Gate Script: Verifying Version and HTTP Status

A minimal **lab** CI check verifying readiness `204` and release label `002`. This snippet illustrates assertion logic; add bounded retries, structured logs, and test auth where required:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

BASE_URL="http://127.0.0.1:8080/orders"
EXPECTED_RELEASE="002"

ready_status="$(curl --silent --show-error \
  --max-time 3 --output /dev/null \
  --write-out '%{http_code}' "$BASE_URL/health/ready")"

if [[ "$ready_status" != "204" ]]; then
  echo "FAIL: readiness HTTP status=$ready_status" >&2
  exit 1
fi

version_body="$(curl --silent --show-error \
  --fail --max-time 3 "$BASE_URL/api/version")"

if [[ "$version_body" != *"release=$EXPECTED_RELEASE"* ]]; then
  echo "FAIL: unexpected release label" >&2
  exit 1
fi

echo "PASS: readiness and release version"
~~~

Key takeaways:

- `--max-time` keeps hung backends from stalling CI forever.
- `--output /dev/null --write-out '%{http_code}'` separates status codes from body output.
- Never let `302`, `401`, or `503` pass just because `curl` exited cleanly.
- Checking version on **one node** does not prove fleet consistency; check every backend or inspect LB canary weights.
- Keep mutating deploy/undeploy/rollback actions inside the protected release orchestrator, not ad-hoc check scripts.
- For JSON APIs, parse with a proper JSON parser rather than naive substring matching.

### 27.1. Never Poll Indefinitely After Deploy

Polling loops require a total deadline and bounded intervals:

~~~text
deploy initiated
    |
    +-- poll readiness/version every 2–5 seconds
    +-- if PASS for required count -> promote
    +-- if deadline exceeded -> abort + diagnose/rollback
    +-- if fatal startup error -> abort immediately without endless polling
~~~

Set deadlines from real p95/p99 startup times alongside kubelet/`Host` logs. If readiness probes hit the DB and return 503 during startup, overly aggressive polling can **slow startup further** or cause connection storms.

## 28. When to Auto-Roll-Back vs. Freeze and Investigate

Define rollout policies **before deploying**:

~~~text
New version deployed
       |
       v
Artifact / startup / readiness gate PASS?
       |
       +-- NO --> keep node out of traffic
       |           |
       |           +--> rollback if old version is data-compatible
       |           +--> fix-forward if rollback is unsafe
       |
       +-- YES --> route canary traffic
                       |
                       v
                 SLO + business gates PASS?
                       |
                       +-- NO --> freeze promotion
                       |           |
                       |           +--> rollback/fix-forward
                       |
                       +-- YES --> increase traffic gradually
                                   |
                                   v
                             soak + finalize release
~~~

### 28.1. Common Trigger Conditions

- Artifact SHA-256 mismatch: **ABORT immediately**; do not deploy.
- Context startup failure/exception: abort and keep backend out of pool.
- Broken auth/session or critical business transactions: roll back or fix forward per compatibility.
- Canary 5xx/p99 breaches error budget vs. baseline: freeze promotion and decide rollback.
- New DB schema incompatible with v001: **never** blindly roll back code; fix forward or run approved migration.
- Rollback itself fails: stop "undo-redo" thrashing, preserve evidence, and escalate.
- Security breach or data corruption: trigger incident response rather than treating rollback as a complete cure.

### 28.2. Rollback Safety Has Multiple Layers

Before rolling back, verify:

1. Does the old artifact still have an immutable hash and deploy cleanly?
2. Are v001 configs, TLS certificates, and secrets still valid or have they rotated?
3. Is DB schema/data written by v002 readable by v001?
4. Is session state compatible, or must sessions invalidate/re-login?
5. Can v001 consume queue messages/events emitted by v002?
6. Must feature flags or control-plane state roll back with code?
7. Do remaining old-version backends have sufficient capacity during rollback?
8. Will rollback drop uncommitted transactions or in-flight requests?

Without clear evidence → mark **`ROLLBACK UNSAFE`** and choose another recovery strategy. Never gamble on production data by "just swapping back to the old WAR to see."

## 29. Security Testing: Keep Release Automation Off the Attack Surface

`deploy`, `undeploy`, `stop`, and `reload` alter executing server code and must be treated as **high-privilege admin actions**, never ordinary app endpoints.

### 29.1. Mandatory Security Checks

- Manager reachable only via loopback, private VPN, or secured management network; never expose `/manager` or `/host-manager` publicly.
- Automation accounts hold only the needed role, e.g., `manager-script`, without unnecessary roles.
- Admin paths use TLS or encrypted tunnels; never send Basic auth over untrusted networks.
- Never embed `http://user:pass@host` in URLs, shell history, CI logs, or WARs.
- Never leave `tomcat-users.xml`, secret keystores, or token-bearing logs inside web-accessible `appBase`.
- When `autoDeploy="true"`, lock down `appBase` permissions so untrusted processes cannot drop WARs there.
- Enforce `deployXML` and `META-INF/context.xml` trust policies, especially across multi-team deployments.
- Audit all deploy actions by user, artifact digest, timestamp, environment, and approvals.
- Never use HTTP PUT on application Servlets to swap WARs unless explicitly hardened as a deploy endpoint.
- Secure WAR backups and logs; heap dumps and session persistence files can leak sensitive state.

### 29.2. Testing the Public Surface

Unauthenticated public clients must not reach Manager endpoints or the shutdown socket. A 401/403 on a private endpoint is insufficient if public ingress leaks metadata or exposes a weak Manager GUI. Network ACLs and authentication must both enforce denial.

### 29.3. Never Confuse Manager Privileges with App Authorization

Holding `manager-script` to deploy/stop a Context **proves nothing** about application-level order authorization. Every release must still test app authn, CSRF, cookies, rate limits, session fixation, and Controller/Servlet RBAC.

## 30. Troubleshooting: Where to Start After a Failed Deploy

| Symptom | First Hypothesis | Evidence to Inspect |
|---|---|---|
| Manager returns `FAIL` with HTTP 200 | Context clash, bad WAR/metadata | `FAIL` line, Catalina errors, `/list` |
| Context Running yet returns 404 | WAR name/context path, Servlet mapping, `Host` | Version endpoint, Context names, access logs |
| Class not found post-deploy | Jakarta/`javax` mismatch, `WEB-INF/lib`, classloader | `NoClassDefFoundError`, WAR contents |
| Reload misses code changes | Packed WAR deploy where reload unsupported | Manager docs, `unpackWARs`, exploded layout |
| Redeploy logs everyone out | Local RAM sessions wiped or serialization failed | Session Manager, `NotSerializableException` |
| v001 sessions still appear after v002 | Parallel deployment session affinity | Cookie jar, `webappVersion`/Manager list |
| New clients keep hitting v002 during rollback | Latest-version routing | Active Host versions, session state |
| Stop Context causes 404 while Tomcat stays up | Only that Context stopped | Manager list, sibling Context smoke |
| Undeploy wiped rollback WAR | Artifact inside `appBase` deleted by Manager | Artifact repo, Host path, Manager logs |
| Shutdown hangs until timeout | Long requests, background threads, DB pools | Thread dump, `currentThreadsBusy`, shutdown logs |
| `SIGTERM` misses JVM | PID1 shell didn't forward signal | Container process tree, lifecycle logs |
| Port refused after restart | Connector bind fail, wrong port, shutdown port mix-up | `ss`/netstat, Catalina logs, `server.xml` |
| K8s rollout stalls | New Pods `NotReady`, image/memory/probe failures | `kubectl describe`, Pod logs/events |
| `rollout undo` passes yet users fail | Incompatible DB schema, lost sessions, stale LB | DB migrations, ingress metrics, version |
| 502/504 right after deploy | Stale proxy upstream, bad readiness, cold start | Proxy errors, endpoints, Tomcat threads |
| Heap/metaspace grows every reload | Leaked old webapp classloader or resources | JFR/heap, lingering threads, Tomcat warnings |
| Duplicate scheduled jobs post-redeploy | Jobs didn't stop on Context destroy | Executor names, scheduler logs |
| Nginx serves stale URLs | Cached routes or wrong context path | Direct vs. public `curl`, proxy rewrites |
| v002 sessions fail on v001 | Incompatible DTO/`serialVersionUID` | Deserialization logs, compatibility tests |
| 5xx drops post-rollback yet data corrupts | Old code misreads data written by v002 | DB invariants, event audits |

### 30.1. Data-Driven Investigation Sequence

1. Record UTC incident timestamp, environment, `Host`, `Context`, Tomcat/JDK versions, and release digest.
2. Identify whether failure began at **deploy command**, Context Ready, or **traffic switch**.
3. Separate proxy faults from Tomcat faults: 502/504 may never reach Tomcat access logs.
4. Read Manager `/list`/JMX and Catalina logs within authorized bounds.
5. Test health/version on **the backend** then **the public URL**, comparing paths, `Host`, and scheme.
6. Verify the actual WAR version, Context descriptor, and `autoDeploy`/reload mechanism match runbooks.
7. Inspect Session Manager, DB/JNDI, class serialization, auth filters, and resources.
8. Measure concurrency, latency, threads, GC/metaspace, and JDBC waits.
9. Evaluate gate policies and rollback safety before acting—never guess.
10. Archive evidence, execute rollback or fix-forward, and re-verify business invariants post-recovery.

### 30.2. Safe Read-Only Status Commands in Lab

~~~bash
# Read-only on lab Tomcat. Requires private netrc file.
curl --silent --show-error \
  --netrc-file "$MANAGER_NETRC" \
  'http://127.0.0.1:8080/manager/text/list'

# Read-only Kubernetes: replace placeholders before running.
kubectl -n <namespace> describe deployment orders-lab
kubectl -n <namespace> get pods -o wide
kubectl -n <namespace> logs <pod-name> -c tomcat --previous
~~~

`--previous` returns empty if a container has not restarted or logs rotated away; its absence does not prove clean startup. Apply `kubectl` commands only in Kubernetes environments.

## 31. Three Comprehensive Practical Labs

### 31.1. Lab A — Deploy, Reload, and Redeploy on Single Tomcat

**Setup:** Isolated loopback Tomcat 11 lab, private text Manager, WAR releases `001` and `002`, zero real data.

1. Verify Tomcat/JDK versions, ports, and `Host` `appBase`/`autoDeploy`.
2. Build v001 from Section 6 and record SHA-256.
3. Deploy v001 at `/orders` via one consistent mechanism and wait for readiness PASS.
4. Call `/health/live`, `/health/ready`, `/api/version`, and `/api/delay?ms=500`.
5. Use a cookie jar on `/api/session` to establish a baseline session.
6. If deployed exploded and supported, test `reload` and measure cleanup/init/session behavior.
7. Deploy v002 under the same Context via **a controlled procedure**, measuring unavailability.
8. Verify version `002`, session continuity/re-login, and absence of classloader errors.
9. Run multiple lab redeploy cycles while watching threads, JDBC, and metaspace.
10. Introduce a controlled startup error in a separate test WAR to verify pipeline blocking.
11. Test rolling back to v001 using the artifact **archived outside `appBase`**, checking readiness and version.
12. Document failure counts, downtime, data side effects, and non-auto-revertible steps.

**PASS:** Learner explains reload vs. redeploy differences with live deploy/rollback numbers and documents whether session loss was expected or a defect **per declared policy**.

### 31.2. Lab B — Parallel Deployment with Sessions

**Setup:** One lab `Host`, two versioned WARs, isolated cookie jars, private `manager-script`/JMX.

1. Deploy `orders##001.war` and verify version `001`.
2. Call `/api/session` and keep the lab cookie (no sensitive data).
3. Deploy `orders##002.war` alongside it without undeploying v001.
4. Send a **cookieless** request to `/api/version`: record `webappVersion` and release.
5. Send a request **with the v001 cookie**: confirm routing back to v001.
6. Record active session counts per `webappVersion`.
7. Simulate halting the v002 canary for rollback without dropping in-flight requests abruptly.
8. After retiring v002 cleanly, confirm new cookieless clients route to v001.
9. Assess compatibility if v002 wrote new DB schema changes or new session state.
10. Document which sessions/requests cannot "migrate" just by renaming WAR files.

**PASS:** Accurately verifies latest-version and session-affinity routing, explaining why parallel deployment differs from LB blue-green and why rollbacks must account for sessions.

### 31.3. Lab C — Graceful Shutdown and Kubernetes Rollback

**Setup:** Authorized Kubernetes lab, at least two replicas with spare capacity, WAR/Embedded Tomcat images with health endpoints and two immutable digests. Never run on production.

1. Deploy v001; record digest, baseline HTTP status/latency, and Ready replicas.
2. Roll out v002 via `RollingUpdate`, watching `startupProbe`, `readiness`, and `EndpointSlice`.
3. Send bounded traffic alongside `/api/delay?ms=2500`.
4. Trigger scale-down or rollout change **in the lab**, tracking Pod `Terminating`, LB draining, `TERM`, and exit timing.
5. Verify new traffic hits healthy replicas and in-flight requests obey contract.
6. Inject a readiness or mock schema defect in v002 to confirm pipeline rollout blocking.
7. While data remains backward-compatible, run `rollout undo` on the lab Deployment to the verified revision.
8. Run v001 smoke and confirm ingress stops routing to v002.
9. When rollback is unsafe due to schema test breaks, document a fix-forward plan **instead of forcing rollback**.
10. Summarize time-to-recover, startup/shutdown budgets, and quality gates.

**PASS:** Demonstrates both **application rollback** and **external data compatibility**, distinguishing Kubernetes rollout success from end-user success.

### 31.4. Lab Evaluation Rubric

| Criterion | Meets Standard | Below Standard |
|---|---|---|
| Release identity | Uses immutable artifact hashes + version endpoint | Trusts filenames alone |
| Deploy correctness | Verifies Context health/version + business smoke | Stops at Manager `OK` |
| Lifecycle | Distinguishes `stop`/`reload`/`redeploy`/`undeploy` | Confuses commands or runs destructive ops blindly |
| Availability | Measures requests/traffic across LB and draining | Checks open socket only |
| State | Tests sessions, DB schemas, idempotency | Assumes state survives automatically |
| Rollback | Archives v001, checks compatibility, verifies outcome | Treats `undo` exit 0 as complete |
| Security | Private Manager, no secret logs, least privilege | Public admin endpoints or cookie dumps |
| Evidence | Captures timestamps, metrics, logs, and PASS/FAIL | Subjective impressions only |

## 32. Before, During, and After Release Checklists

### 32.1. Before Deployment

- [ ] Approved scope: hostname, cluster, namespace, Context, owner, and maintenance window.
- [ ] Rollback plan evaluates **DB, data, schema, and session compatibility**.
- [ ] Immutable WAR/image with archived SHA-256/digest; never rebuild old releases during rollback.
- [ ] Java, Tomcat, Servlet namespace, and dependency compatibility verified.
- [ ] Build, unit, integration, security, contract, and vulnerability scans PASS.
- [ ] Context path, Host, Connector ports, TLS/forwarded scheme, and LB routes confirmed.
- [ ] Single explicit deploy owner (`appBase` `autoDeploy`, Manager, descriptor, or orchestrator)—**one source of truth**.
- [ ] If using `autoDeploy`, incomplete WARs are never copied directly into scanned folders.
- [ ] If using Manager, `manager-script`/TLS/private ACLs/secret handling verified.
- [ ] JDBC/JNDI resources, DB migrations, feature flags, and secret rotations compatible across both versions.
- [ ] Sufficient `N - 1` capacity, startup/readiness budgets, shutdown grace, and LB drain policies ready.
- [ ] Parallel WAR names follow zero-padded lexicographical ordering.
- [ ] Exact files affected by `undeploy` are understood.
- [ ] Baseline metrics, proxy logs, Tomcat logs, DB state, and test timelines captured.

### 32.2. During Deploy / Redeploy

- [ ] Release automation targets **the exact intended environment/Context**, leaving sibling WARs untouched.
- [ ] Manager responses parsed for `OK`/`FAIL`, not just `curl` exit codes.
- [ ] Context state and version endpoint match artifact digest.
- [ ] Readiness plus critical smoke pass before admitting traffic.
- [ ] Auth, sessions, cookies, CSRF, JNDI, and DB transactions verified with synthetic data.
- [ ] Canary ramps by gate while comparing errors, latency, and DB load against baseline.
- [ ] Old process/Context never retired prematurely while sessions/in-flight requests remain active.
- [ ] Failed readiness/5xx gates freeze promotion, archive evidence, and evaluate rollback.
- [ ] High-privilege Manager/DB endpoints never opened publicly for testing.
- [ ] Destructive `SIGKILL`/undeploy tests never run outside authorized labs.

### 32.3. During Shutdown / Rollback

- [ ] Node drained and removed from active LB or `EndpointSlice` traffic cleanly.
- [ ] Explicit time budgets set for in-flight requests, streaming/WebSockets, `preStop`, and cleanup.
- [ ] Tomcat/Servlet listeners, executors, JDBC pools, and file handles confirmed closed.
- [ ] Context stop, JVM stop, graceful termination, crash, and forced kill clearly distinguished.
- [ ] Session continuity measured rather than assuming sticky routing preserves heap sessions across redeploys.
- [ ] Rollback deploys **the exact archived good artifact**, independent of files `undeploy` may erase.
- [ ] Old version confirmed able to read/write the current DB schema and understand new events/flags.
- [ ] Post-rollback HTTP status, business invariants, and SLOs recover per gates.
- [ ] Success never declared solely because Manager or `kubectl rollout undo` exited 0.
- [ ] Old/new artifacts retired only after active sessions/requests drain or migrate per policy.
- [ ] Retrospective captures root cause, scope, timeline, and preventive tests.

## 33. Misconceptions to Avoid

- **"WAR in `webapps` means the app is running."** False: the Context can fail deploy or startup.
- **"Manager returned HTTP 200 so deploy succeeded."** False: the body can start with `FAIL`.
- **"Reload always loads the new WAR."** False: Tomcat 11 Manager reload has limits on packed WARs.
- **"Reload and redeploy have identical session semantics."** False: lifecycle, Manager, and persistence differ; test them.
- **"`stop` = `undeploy`."** False: `undeploy` can delete WAR and Context files inside `appBase`.
- **"Restarting a Context restarts the JVM."** False: one JVM can host many Contexts.
- **"Sticky sessions stop users from getting logged out on WAR swaps."** False: local heap sessions can still vanish.
- **"`StandardManager` always persists sessions across restarts."** False: depends on `pathname`, serialization, and shutdown mode.
- **"Tomcat parallel deployment automatically canaries 5% of traffic."** False: it routes by latest version or existing session, not arbitrary traffic weights.
- **"Having two WAR versions guarantees zero downtime."** False: LB capacity, DB compatibility, long requests, and state still matter.
- **"Rolling back code reverts the database."** False: schema/data/event changes need separate planning.
- **"`kubectl rollout undo` succeeded so users recovered."** False: it restores the template revision; verify business flows and SLOs.
- **"Green readiness closes the release."** False: verify auth, DB writes, latency, sessions, and proxy routing.
- **"Liveness failing on DB outages should restart all Tomcats."** Dangerous: triggers cascading restart storms.
- **"Check throughput during zero traffic at rollout."** False: verify on sufficient canary traffic against baseline.
- **"No need to store v001 WAR outside `appBase`."** False: Manager `undeploy` can erase your rollback artifact.
- **"Increasing heap fixes every classloader leak."** False: fix lingering references, threads, and resources in the webapp.
- **"Setting shutdown `port=-1` has no effect on `shutdown.sh`."** False for standard shell scripts relying on the shutdown socket.
- **"`SIGKILL` still runs `Servlet.destroy()`."** False: forced kills skip cleanup hooks.
- **"Rollback and DR are identical."** False: DR addresses site/data loss with distinct RTO/RPO.

## 34. Summary

- **Deploy** establishes a web application Context, **reload** refreshes classes/resources in supported modes, **redeploy** replaces a webapp installation, **stop** pauses a Context, and **undeploy** removes it and can delete the WAR in `appBase`.
- Release success does not end at Manager `OK` or a WAR appearing in `webapps`. Verify release identity, health, auth/data flows, availability, sessions, and metrics.
- In Tomcat 11, `Host.autoDeploy`, `deployOnStartup`, `unpackWARs`, Context descriptors, and Manager API interact differently; enforce **one clear deployment owner**.
- Parallel deployment with `orders##001.war` and `orders##002.war` runs multiple versions under one context path: sessionless clients route to latest while valid sessions stay on their version. It is **not** percentage-based LB canarying.
- Reloads and redeploys risk losing sessions, exposing serialization mismatches, or leaking classloaders via threads and pools. Exercise multiple cycles and verify cleanup.
- Graceful shutdown demands draining, `EndpointSlice`/LB propagation, in-flight budgets, `TERM` handling, and resource disposal—never assume one stop command gives zero downtime.
- Rollback is **reverting the release + verifying recovery**. It does not undo database, queue, session, or secret mutations made by the new version.
- Cross-version v001/v002 testing against expand–contract schemas, archived artifacts, feature flags, and rollback windows prevents remediation from making outages worse.
- Strong release policies define PASS/FAIL/ABORT/ROLLBACK upfront, practice controlled lab faults, track per-version SLOs, and archive evidence.
- **End goal:** a Tomcat deployment that can upgrade, stop, and roll back **predictably, observably, and without corrupting user data**.

## References

- [Apache Tomcat 11 — Web Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Manager App How-To (text API)](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Host Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Automatic Deployment: Use Cases](https://tomcat.apache.org/tomcat-11.0-doc/config/automatic-deployment.html)
- [Apache Tomcat 11 — Context Configuration and Parallel Deployment](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Manager Component: Session Persistence](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — Server and Shutdown Port](https://tomcat.apache.org/tomcat-11.0-doc/config/server.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Jakarta Servlet 6.1 — Specification and API](https://jakarta.ee/specifications/servlet/6.1/)
- [Kubernetes — Deployments and Rollbacks](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Update a Deployment Without Downtime](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)

**Remember:** deploy, redeploy, shutdown, and rollback are **four stateful scenario groups to test against live state**, never four mere admin commands. When release identity, Context vs. JVM scope, sessions, data compatibility, and LB draining are all measured and understood, shipping a new WAR becomes predictable, provably reversible within tested limits, and explainable under incident pressure.
