# Parallel Deployment and Requests Across Different Versions

When deploying a new version of a Java web application on Apache Tomcat, immediately replacing the old WAR can drop user sessions or interrupt in-progress workflows. **Parallel deployment** is Tomcat's mechanism allowing multiple versions of the same application to coexist within **one Host, at the same context path**, while HTTP requests are routed to the appropriate version based on session information.

A common misconception is that deploying a new version immediately sends all requests to the new version. Users with a valid session on the old version can continue being served by the old version; new users or requests without a matching session go to the latest version. Consequently, for a period of time, two users visiting the same URL may execute two different versions of application code. This lesson explains how Tomcat names versions, selects a Context per request, preserves sessions, verifies results, and retires old versions without unintended user disruption.

## 1. Where does parallel deployment sit in Tomcat's architecture?

### 1.1. Context path and Context version are two separate concepts

In Catalina's architecture, Tomcat selects a Host by hostname, selects a Context by the request's context path, and then selects a Servlet by mappings inside the application. When using parallel deployment, a Host can contain multiple Contexts sharing the **same context path** but having **different context names due to the version suffix**.

For example, two WARs:

```text
$CATALINA_BASE/webapps/
├── orders##001.war
└── orders##002.war
```

represent two Contexts with the same public URL:

```text
https://shop.example.test/orders/checkout
```

Inside Tomcat, you can picture it as:

| Property | Old version | New version |
|---|---|---|
| WAR file | `orders##001.war` | `orders##002.war` |
| Context path | `/orders` | `/orders` |
| Context version | `001` | `002` |
| Context name | `/orders##001` | `/orders##002` |
| Servlets/filters/listeners | Instantiated separately | Instantiated separately |
| Session manager | Belongs to Context `001` | Belongs to Context `002` |
| Client URL path | `/orders/...` | `/orders/...` |

Clients **do not visit** `/orders##002/checkout` to select the new build. The `##002` portion is an internal Context identifier used by Tomcat to distinguish versions. The application URL remains `/orders/checkout`.

### 1.2. Same JVM, yet multiple active applications

Two coexisting Contexts have:

- Separate Servlet and Filter instances, `ServletContext`, listeners, and lifecycles.
- Separate web application classloaders according to Tomcat's class loading mechanism.
- Separate session managers and session sets belonging to each version.
- Potentially different Context/JNDI resource configurations per version.

However, they also **share** the Tomcat process, Java runtime, Connectors, server resources, and may concurrently access the same database, cache, queue, file storage, or `GlobalNamingResources`.

Parallel deployment within one Tomcat instance is not blue-green with two isolated JVMs. If the JVM crashes, both versions go down together. If both versions share an incompatible database schema, failures can still happen even though their classloaders are isolated.

### 1.3. What mechanism decides which version handles a request?

Tomcat routes in two main steps:

1. Select the **context path** matching the request URI, e.g., `/orders`.
2. Within the group of Contexts sharing that path, select the **context version** based on session presence and version ordering.

This is a per-request decision made by Tomcat. A single TCP keep-alive connection can carry multiple requests; each request is assigned a Context based on that specific request's session info. Keeping a TCP connection open does not pin a client to one application version.

## 2. Naming WARs so Tomcat recognizes multiple versions

### 2.1. The `##` convention

Tomcat derives the Context name, context path, and context version from the WAR filename, directory name, or Context descriptor when the Host auto-deploys applications.

| File/descriptor | Context path | Context version |
|---|---|---|
| `orders.war` | `/orders` | Empty string |
| `orders##001.war` | `/orders` | `001` |
| `orders##002.war` | `/orders` | `002` |
| `shop#api##002.war` | `/shop/api` | `002` |
| `ROOT##002.war` | Root context `/` | `002` |
| `orders##002.xml` | `/orders` | `002` |

A single `#` represents `/` in a nested context path. Double `##` separates the context path from the version identifier. `ROOT` is the special name for the application at the root context.

For example, to run two builds of `/shop/api`, filenames must follow:

```text
shop#api##001.war
shop#api##002.war
```

Do not name files arbitrarily like `orders-2.0.war` expecting Tomcat to treat `2.0` as a version of `/orders`. Under filename rules, that name creates context path `/orders-2.0`.

### 2.2. Tomcat compares versions as strings

Tomcat does not parse Semantic Versioning or integers when ordering Context versions. It uses `String` comparison. Therefore:

```text
orders##11.war
orders##2.war
```

can rank `2` **newer** than `11` lexicographically. If using purely numeric versions, zero-pad them to equal length:

```text
orders##0002.war
orders##0011.war
```

For date-based versions, use sortable strings like `20261128-001` and `20261205-001`. Every release must follow one consistent convention.

A version without a suffix is treated as an empty string, meaning it typically orders before any suffixed version. Thus, when transitioning from `orders.war` to `orders##001.war`, check both mapping rules and session history of the unversioned build.

### 2.3. App version and Tomcat version are two separate things

`orders##002.war` is the **application's version**. It does not tell you whether Tomcat is running branch `10.1`, `11.0`, or a specific patch. Two WAR versions running concurrently in one Tomcat must both be compatible with the Java runtime and Servlet API provided by that server.

For example, Tomcat 11 uses Jakarta Servlet 6.1 and the `jakarta.servlet` namespace. You cannot drop a WAR built for Tomcat 9's `javax.servlet` next to a Jakarta WAR and expect both to work simply because the filename uses `##`.

## 3. Three rules for selecting a version per request

Apache Tomcat's Context Container documentation specifies three cases:

1. **Request carries no session information:** select the latest version.
2. **Request carries session information and Tomcat finds that session in a version's session manager:** select the version owning the session.
3. **Request carries session information, but no session manager finds a matching session:** select the latest version.

This defines the exact behavior of parallel deployment. Tomcat does not pick randomly, nor does it split traffic 50/50 between two versions by default.

### 3.1. Decision table with two builds `001` and `002`

Assume `002` is the latest version and both are running:

| Request | Session state in Tomcat | Selected Context |
|---|---|---|
| New browser sending no `JSESSIONID` | No session provided | `002` |
| API client not using sessions | No session provided | `002` |
| Browser sends ID of active session in `001` | Session matches in `001` manager | `001` |
| Browser sends ID of active session in `002` | Session matches in `002` manager | `002` |
| Browser sends old ID expired or invalidated in all versions | No matching session found | `002` |
| Browser sends an invalid/nonexistent session ID | No matching session found | `002` |

Note: selecting the latest Context when a session does not match **does not mean Tomcat automatically creates a new session**. Session creation usually occurs only when code/frameworks request it, such as `request.getSession(true)`.

### 3.2. Routing decision tree

```mermaid
flowchart TD
    A[HTTP request to /orders/...] --> B[Tomcat finds Context group for path /orders]
    B --> C{Request has session info?}
    C -->|No| D[Select Context with latest version]
    C -->|Yes| E[Check Session Manager of each version]
    E --> F{Matching session found?}
    F -->|Yes| G[Select Context owning session]
    F -->|No| D
    D --> H[Dispatch Filter / Servlet]
    G --> H
```

This tree applies within the scope of the Host and Tomcat instance receiving the request. It does not decide which **node** a load balancer sends requests to in a multi-JVM cluster.

### 3.3. Why can requests to the same URL run different code?

Suppose user A logged in when only `001` existed. A's cookie references a session managed by `001`. After `002` is deployed, Tomcat still finds A's session in `001` and routes A to the old code. Meanwhile, user B opens a fresh browser with no session; B enters `002`.

At the same URL `/orders/checkout`:

- A may see the checkout UI and logic of `001`.
- B may see the checkout UI and logic of `002`.
- Static assets, JavaScript, HTML, API contracts, and session state between the two builds may differ.

This is the **intended behavior** of parallel deployment. You must proactively manage API, data, and UX compatibility during the transition period.

## 4. A deployment timeline with old and new users

Assume a store app runs on standalone Tomcat with Context `/orders`.

| Time | Event | Result |
|---|---|---|
| T0 | Only `orders##001.war` deployed | All valid requests enter `001` |
| T1 | A logs in, receives session `S-A` from `001` | Session `S-A` belongs to `001` |
| T2 | Also deploy `orders##002.war` | Both `001` and `002` run together |
| T3 | A calls `GET /orders/cart` with `S-A` | Request enters `001` |
| T4 | B visits for the first time, no session cookie | Request enters `002` |
| T5 | B logs in, receives session `S-B` from `002` | Subsequent requests from B enter `002` |
| T6 | Session `S-A` expires in `001` | A's next request no longer matches old session |
| T7 | A sends old cookie and calls `/orders` again | Tomcat picks `002`; app may require logging in again |

Sequence diagram:

```mermaid
sequenceDiagram
    participant A as Browser A (session 001)
    participant B as Browser B (new)
    participant T as Tomcat Host
    participant V1 as Context /orders##001
    participant V2 as Context /orders##002

    Note over T: Both versions are deployed
    A->>T: GET /orders/cart, cookie S-A
    T->>V1: Found S-A in manager 001
    V1-->>A: Response from 001
    B->>T: GET /orders/cart, no cookie
    T->>V2: No session, pick latest
    V2-->>B: Response from 002
    B->>T: POST /orders/login
    T->>V2: Create session S-B
    V2-->>B: Set-Cookie JSESSIONID=S-B
    A->>T: GET /orders/cart, S-A expired
    T->>V2: S-A not found, pick latest
    V2-->>A: Response from 002
```

This diagram displays version info solely for explanation. In normal HTTP responses, there is no need to expose versions or session IDs to clients. During testing, a restricted diagnostic endpoint can be used to verify which Context processed a request.

### 4.1. Does an in-flight request switch versions mid-execution?

Once a request has been dispatched into a Servlet of `001`, deploying `002` does not swap out the code running for that request. The request continues in its initially selected version, as long as that Context remains active.

If an operator stops/undeploys `001` while requests are running, Tomcat and the application may have to terminate requests per lifecycle; do not rely on parallel deployment to guarantee every long-running request completes. Draining, timeouts, and cleanup must still be engineered.

### 4.2. Where can session IDs come from?

Servlet containers typically receive session tracking info via cookies, defaulting usually to `JSESSIONID`; if URL rewriting is enabled and used, the session ID can appear in the path as `;jsessionid=...`.

For modern web systems, prefer cookies with appropriate security settings. Avoid putting session IDs in public URLs, logs, or shared links due to leakage and session fixation risks. Tomcat routes based on the session info it receives, not automatically by username or JWT.

### 4.3. How do stateless applications differ?

An endpoint authenticating purely via bearer tokens without using Tomcat HTTP sessions does not automatically stick requests to the old version. Such stateless requests normally route to the latest version once `002` is deployed.

Therefore, parallel deployment **is not a percentage-based canary traffic-splitting mechanism**. If you want 5% of users on the new version and 95% on the old version, design routing at the load balancer/API gateway or a dedicated routing layer, while managing sessions appropriately.

## 5. Session manager and session lifecycle across versions

### 5.1. Which Context version owns a session?

Each Context has its own session manager. When a session is created in `001`, that session is managed within `001`. When created in `002`, it belongs to `002`.

Parallel deployment does not automatically copy all `HttpSession` objects from `001` to `002`. It keeps requests with old sessions on the exact version that understands that session data.

This is particularly useful when classes stored in the session change between releases, such as `CartV1` and `CartV2` having different structures. Tomcat avoids switching an existing user to the new version prematurely, though you must still evaluate compatibility when sessions expire or users start new sessions.

### 5.2. Lost, expired, or invalidated sessions

A session can become invalid when:

- Session timeout expires per Context configuration.
- The application calls `session.invalidate()`, such as on logout.
- The old Context is stopped/undeployed and sessions are no longer managed.
- The Tomcat instance restarts without restoring sessions via a configured mechanism.
- The load balancer sends the request to a node that does not hold that session.
- The cookie is deleted, its path/domain changes, or the client omits the cookie.

When Tomcat cannot find the session across any version on the Host, it selects the latest version. If the application relies on sessions for authentication, the user may have to log in again. This is not a routing bug if the old session expired as designed.

### 5.3. Long session timeouts can keep old versions alive longer

A user with an 8-hour session can keep hitting `001` many hours after `002` was deployed. If sessions are configured to never expire or are refreshed frequently, the old version may not disappear on the desired schedule.

Before rollout, know:

- The session timeout of each Context.
- The proportion of active sessions on the old version.
- How many sessions have prolonged activity.
- Whether logout/invalidation or version-transition notices exist.
- Whether you can wait out sessions or need an operational deadline to retire the old version.

Do not set session timeouts overly short just to force users onto the new version if doing so loses in-progress work. Balance user experience, security, and the cost of keeping multiple versions running.

### 5.4. Session replication, persistence, and shared stores

Within a single Tomcat instance, Tomcat inspects session managers across the versions that instance knows about. In a multi-JVM cluster, sessions may live in node-local memory, be replicated, or reside in a shared store depending on architecture.

Understand the practical boundaries:

- **Local in-memory sessions:** each node only knows sessions living on that node.
- **Sticky routing:** the load balancer tries to route a client's requests to the same node, yet sessions can still be lost if a node fails.
- **Replicated/distributed sessions:** requires compatible setup and incurs serialization, network, and consistency costs.
- **Shared session store:** external frameworks or session managers may manage state independently; check how they store and look up sessions per version.

Do not assume two Context versions share state merely because they share Redis or a cluster. If they use the same session key namespace with different data/serialization formats, old and new versions can misread or overwrite state. Key namespacing and data compatibility must be tested.

## 6. Inspecting Context version in Servlet code

Tomcat provides the `ServletContext` attribute `org.apache.catalina.webappVersion` to retrieve the version identifier of the web application handling the request.

Example diagnostic Servlet for Tomcat 10+/Jakarta Servlet:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.io.PrintWriter;

@WebServlet("/diag/version")
public class VersionProbeServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        // Only use this query flag in test environments.
        boolean createSession =
                "true".equals(request.getParameter("createSession"));

        HttpSession session = createSession
                ? request.getSession(true)
                : request.getSession(false);

        String version = (String) getServletContext()
                .getAttribute("org.apache.catalina.webappVersion");

        response.setContentType("text/plain; charset=UTF-8");

        try (PrintWriter writer = response.getWriter()) {
            writer.println("contextPath=" + request.getContextPath());
            writer.println("version=" + version);
            writer.println("hasSession=" + (session != null));
            writer.println("requestedSessionIdValid="
                    + request.isRequestedSessionIdValid());
        }
    }
}
```

The endpoint may return:

```text
contextPath=/orders
version=001
hasSession=true
requestedSessionIdValid=true
```

or:

```text
contextPath=/orders
version=002
hasSession=false
requestedSessionIdValid=false
```

**Note:** This Servlet is only for testing in staging or protected environments. Do not let an endpoint create sessions arbitrarily, leak detailed metadata, or generate unnecessary load in production. Do not return raw session IDs, auth cookies, or personal data in responses. For Tomcat 9, change imports from `jakarta.servlet.*` to `javax.servlet.*` for the matching Servlet API.

### 6.1. Why not read the version from the URL?

The exact same URL `/orders/diag/version` can return different versions depending on the session. Inferring the version from the request URI fails because the version suffix does not appear in public URLs.

Read the Context version from the Tomcat-provided attribute and attach the version to internal logs, traces, or metrics. Also record the artifact digest/build ID separately, because `001` may only be a routing identifier for a release.

### 6.2. Do not create sessions solely for health checks

Health/readiness endpoints should normally not call `getSession(true)`. If a health check creates sessions, every probe creates an unnecessary session and skews active session counts per version.

For read-only probes, use `getSession(false)` or avoid accessing the session altogether. To test session routing, use a dedicated test endpoint with its own cookie jar.

## 7. Host configuration and deploying two WARs

### 7.1. Host configuration example

A Host can enable auto-deployment as follows:

```xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="true"
      autoDeploy="true"
      deployOnStartup="true"
      undeployOldVersions="false">
    <!-- Other Valves and Host configuration -->
</Host>
```

Meaning:

| Attribute | Meaning |
|---|---|
| `appBase` | Directory where Tomcat searches for WARs or unpacked applications |
| `deployOnStartup` | Automatically deploys applications when the Host starts |
| `autoDeploy` | Checks for new/modified applications while Tomcat is running |
| `unpackWARs` | Allows unpacking WARs |
| `undeployOldVersions` | Allows auto-removing unused old versions under conditions defined in documentation |

This example illustrates configuration, not a recommendation for every production environment. Weigh artifact management and release schedules when using `autoDeploy`.

### 7.2. Preparing versioned artifacts

A deployment pipeline might produce:

```text
release/
├── orders-2.8.4.war       # Build artifact for release N
└── orders-2.8.5.war       # Build artifact for release N+1

Tomcat appBase/
├── orders##001.war        # Contents matching 2.8.4
└── orders##002.war        # Contents matching 2.8.5
```

In this example, `001`/`002` are versions used for Tomcat routing; `2.8.4`/`2.8.5` are application release versions. The pipeline must store the mapping between the two names for rollback and auditing.

Do not rebuild the WAR or alter libraries after renaming. The workflow should verify checksums of the original bytes and the bytes delivered to the deployment machine.

### 7.3. Do not copy partial WARs into Tomcat-watched directories

When `autoDeploy=true`, copying a half-uploaded WAR under its final filename into `appBase` can cause Tomcat to inspect an incomplete artifact. Instead:

1. Upload the artifact into a staging directory **outside** `appBase`.
2. Verify size, checksum, and signature if applicable.
3. Prepare the versioned WAR filename per convention.
4. Move the completed file into `appBase` using a controlled deployment operation; if using atomic rename, it must be on the same filesystem and tested.
5. Monitor deployment logs, Context startup, health checks, and served version counts.

Do not update the contents of `orders##001.war` to turn it into a new release. That replaces the artifact in place, which can trigger redeploying the old version and disrupt the very sessions kept on `001`. Create a new version identifier instead.

### 7.4. Deployment via Tomcat Manager

Tomcat Manager has a Text API to list applications and operate by path/version:

```text
/manager/text/list
/manager/text/deploy?path=/orders&version=002
/manager/text/undeploy?path=/orders&version=001
```

In parallel deployment, Manager commands need the **`path` and `version` pair** when targeting a specific Context. When `path` is omitted, rules deriving path/version from the artifact name may apply per Manager documentation.

Example read-only status check via a secured Manager:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager-netrc \
  "http://127.0.0.1:8080/manager/text/list"
```

Output might resemble:

```text
OK - Listed applications for virtual host localhost
/orders:running:4:orders##001
/orders:running:2:orders##002
```

The number in the session column is active sessions at the moment of the check. The last column shows the deployed Context name. The Manager account needs an appropriate role such as `manager-script` and must be restricted to management networks. The example assumes `.netrc` is configured for that host with secure file permissions; never put passwords on command lines or in documentation.

**Caution:** Manager `/undeploy` can delete WARs, application directories, and Context XMLs in Tomcat-managed locations. Do not invoke this on the old version before verifying sessions, long-running requests, and rollback policies.

## 8. Automatically and manually removing old versions

### 8.1. What does `undeployOldVersions` do?

Tomcat Host has the `undeployOldVersions` attribute to check and remove unused old versions under parallel deployment rules.

According to Tomcat 11 documentation:

- By default, `undeployOldVersions=false`.
- This mechanism only applies when `autoDeploy=true`.
- Removal of old versions occurs during automatic deployment cycles; it is not guaranteed to happen the instant a new version is deployed.
- Old versions with active sessions can be retained.

For example, when intending to use automatic version cleanup, understand the operational requirements:

```xml
<Host name="localhost"
      appBase="webapps"
      autoDeploy="true"
      deployOnStartup="true"
      undeployOldVersions="true" />
```

Do not enable this option just to reduce the number of WARs in the directory. Verify how Tomcat determines when a version is no longer in use and how your application handles sessions.

### 8.2. When should a version be removed manually?

Consider removing `001` when:

1. `002` is stable and serving new requests.
2. Active sessions on `001` have dropped to 0, or operations has decided how to handle remaining sessions.
3. No long-running requests, WebSockets, async requests, or background tasks remain to finish in `001`.
4. Data, database schemas, message contracts, and session storage are unaffected by removal.
5. The old artifact remains stored in the repository and a rollback plan exists if needed.
6. Metrics and logs confirm no business flows still depend on `001`.

Do not rely solely on session count reaching 0. A stateless application may still be processing a long-running request; another may use WebSockets or background workers without `HttpSession`.

### 8.3. Stop, undeploy, and deleting files are not the same

- **Stop Context:** stops the application instance while preserving the deployment so it can be started again.
- **Undeploy Context:** removes the application from Tomcat and may delete Tomcat-managed artifacts.
- **Directly deleting the WAR:** may cause `autoDeploy` to remove/redeploy depending on configuration, but lacks the clarity and control of Manager/release automation workflows.

For safe operations, specify the exact `path + version` before acting. Never run an unversioned `undeploy` command in a system running multiple Contexts at the same path without knowing the exact target.

## 9. Parallel deployment with multiple Tomcat nodes

### 9.1. Tomcat routes versions within each instance

Suppose a load balancer sends requests to three Tomcat instances:

```text
                  Load balancer
                /       |       \
           Tomcat A  Tomcat B  Tomcat C
           001,002   001,002   001,002
```

Each Tomcat instance has its own Contexts and session managers. Session-aware version routing applies after the request arrives at that instance. The load balancer must first decide **which node** receives the request.

If A holds local session `S-A` for version `001` but a request is routed to B where B lacks that session, B will fail to find the session and pick the latest version `002`. That behaves completely differently from Tomcat finding the session on A.

### 9.2. Sticky sessions and distributed sessions

Common options:

| Model | Benefits | Limitations |
|---|---|---|
| Sticky sessions at load balancer | Easy to keep users on the node holding local sessions | Node failure loses sessions; uneven load distribution |
| Session replication/cluster manager | Can restore sessions on another node if configured right | Serialization, network, consistency, and version compatibility |
| Shared session store | Multiple nodes can access state via a common store | Must manage key namespaces, schemas, timeouts, and cross-version isolation |
| Stateless authentication | Does not rely on Tomcat `HttpSession` for auth | Sessionless requests normally hit latest; does not stick to old version automatically |

Do not configure sticky sessions on the load balancer and assume all version routing problems are solved. A node can receive the same session cookie yet have no session in the corresponding Context's manager if the session was invalidated or not yet replicated.

### 9.3. Node-level rolling deploy and Context-level parallel deploy

The two techniques can be combined:

- **Rolling deployment:** sequentially update Tomcat nodes after draining traffic.
- **Parallel deployment:** on each node, multiple Context versions coexist and Tomcat routes by session.

During a rolling phase, node A may already have `002` while node B still only has `001`. Sessionless requests hitting A enter `002`, while those hitting B enter `001`. Therefore, control the rollout schedule and load balancer routing; parallel deployment does not ensure the entire cluster serves one version for all new requests.

### 9.4. Do not use parallel deployment instead of percentage-based canary

If the application uses sessions, traffic on the old version depends on session lifetimes. When sessions are long and users stay active, the old version can retain most traffic longer than expected. Conversely, with stateless APIs, virtually all requests may move to the new version as soon as a node deploys it.

Canary requires deliberate percentage or cohort splitting. Use traffic controls at the gateway/load balancer and test cookies/sessions for canarying rather than expecting `##` to provide percentage routing.

## 10. Running versions must be compatible with shared resources

### 10.1. Database schemas and migrations

Versions `001` and `002` may query the database concurrently. If `002` changes the schema in a breaking way, `001` can start failing as soon as the migration runs, even though it was kept alive for old sessions.

Use the **expand-and-contract** pattern:

1. Expand the schema first: add new columns/tables without removing old structures.
2. Release new code able to read/write compatibly with the old schema.
3. Migrate data or dual-write as needed.
4. Verify no old Context still depends on the old structures.
5. Contract/remove old structures only in a subsequent release.

Never run destructive migrations while keeping sessions alive on an old version.

### 10.2. Caches and data structures

Both versions may share Redis, object storage, or shared filesystems. If `002` changes JSON formats or cache keys, `001` may read the new values and fail.

Mitigations:

- Version cache keys, e.g., `orders:cache:v1` and `orders:cache:v2`.
- Perform dual-read/dual-write when transitioning data.
- Do not share session namespaces across versions if serialization differs without designing compatibility.
- Avoid flushing the entire cache suddenly if it can spike database load.

### 10.3. Message consumers, cron jobs, and background tasks

Both Context versions can run their own `ServletContextListener`, schedulers, and consumers. If both `001` and `002` schedule sending emails or aggregating orders, duplicate work can occur.

Clarify:

- Should the task run once cluster-wide or once per Context?
- Are consumer groups, distributed locks, or leader election in place?
- Are message schemas compatible with both versions?
- Are handlers idempotent to prevent duplicate processing?
- During undeploy, do consumers and executors clean up properly?

Do not treat isolated classloaders as proof that business side effects are isolated.

### 10.4. JNDI, pools, and resource limits

Each Context may declare its own `DataSource` or link to shared resources. When running in parallel, total connections across all pools can grow. For example, if each version holds a pool of up to 30 connections, two versions can require 60 total connections to the same database when using separate pools.

Monitor:

- Total connection pools and threads across both versions.
- Heap and metaspace since classes and resources are loaded twice.
- CPU, GC, and background thread counts.
- JMX MBean names, scheduler names, file locks, or ports that two builds could contend over.

JVM-global named components must be namespaced by app/version or safely registered to avoid collisions.

### 10.5. HTTP API contracts and frontend assets

If `001` serves HTML/JavaScript referencing an API or static asset changed in `002`, older users may see errors. While both versions run, ensure:

- API paths and payloads remain compatible during the transition.
- Static assets are versioned with appropriate cache policies.
- Cookie name/path/domain and security flags stay consistent if session-based.
- Old browser tabs are not forced to load new scripts incompatible with old HTML.
- Event/message schemas stay compatible with old consumers.

## 11. Async requests, WebSockets, and sessionless flows

### 11.1. Long-running requests

A synchronous request or Servlet async operation can continue running in Context `001` after `002` has been deployed. Therefore, a session count of 0 does not prove no active requests remain.

When preparing to undeploy an old version, monitor in-flight requests, async tasks, thread pools, and timeouts. Use sensible draining and Context shutdown limits.

### 11.2. WebSockets and SSE

WebSockets are long-lived connections; an endpoint initialized from a Context stays bound to that Context's version/code while the connection remains open, as long as the Context runs. Server-Sent Events or streaming responses can also keep work running longer than typical HTTP requests.

Parallel deployment does not automatically migrate an open WebSocket connection from `001` to `002`. When retiring the old Context, the app should support reconnect notifications, controlled closing, and recovering subscriptions/state on the new version.

### 11.3. No HttpSession does not mean stateless

An API that is stateless from Tomcat's perspective may still have state in a database, queue, client, or external system. Picking the latest version simply because there is no session does not guarantee business compatibility between two builds.

Implement idempotency keys, clear transaction boundaries, and deduplication for write operations, especially on timeout retries or when clients shift from old to new builds.

## 12. Rollback and handling faulty new versions

### 12.1. Rollback challenge in parallel deployment

Suppose `002` is deployed and some users have sessions on `002`. A bug is found and operations wants to revert to `001` code.

Simply redeploying `001` under its old name will not route new requests to `001`, because `002` still has a higher version string. Removing `002` immediately may drop sessions active on `002` and interrupt in-flight requests.

### 12.2. Two common rollback options

**Option A — Controlled stop/undeploy of `002`.**

Drain traffic, assess sessions and requests on `002`, ensure artifact `001` is healthy, then stop/undeploy `002` per procedure. This may force `002` users to log in again or retry transactions, so evaluate the impact.

**Option B — Release good code under a higher version.**

For example, create `orders##003.war` containing verified code matching the stable release. New requests without a matching session enter `003`. However, users still holding valid sessions in `002` continue running faulty `002` code until their sessions expire or `002` is stopped.

Thus Option B only fixes routing for new requests; eliminating the bug for all users still requires handling active sessions on `002`.

### 12.3. Do not roll back databases destructively

Rolling back a WAR does not automatically roll back database migrations or committed transactions. If the schema was expanded compatibly, the old version can keep running. If schemas were dropped or data altered irreversibly, follow a separate migration and data recovery plan.

Before releasing, maintain a release manifest recording build ID, artifact digest, Tomcat context version, config revision, and migration version. On rollback, verify all dependencies, not just HTTP 200 status.

## 13. Monitoring which version actually serves requests

### 13.1. Split metrics by Context version

During parallel execution, aggregate HTTP 5xx or Tomcat-wide latency can mask errors occurring only in `002`. At minimum, break down:

- Request rate by Context version.
- Status codes and error rates by Context version.
- Latency p50/p95/p99 by Context version.
- Active sessions and session creation/expiration by Context version.
- Async requests, WebSocket connections, and background tasks by version if applicable.
- Thread, JDBC pool, and resource usage per Context.
- Proportion of sessionless requests entering the new version.

Never use session count as the sole indicator. It does not reflect stateless requests or WebSockets without HTTP sessions.

### 13.2. Access logs, APM, and correlation IDs

Add the version to logs/traces using Context metadata. For instance, each Servlet can read `org.apache.catalina.webappVersion` to tag MDC or span attributes per request, clearing MDC in `finally`.

Never log raw `JSESSIONID`, access tokens, or cookies. Correlation IDs and non-sensitive version identifiers suffice to trace which code handled a request.

### 13.3. Inspecting via Tomcat Manager

Text Manager `/list` returns Contexts, states, and active session counts. In parallel deployment, you may see two rows with the same context path but different Context names:

```text
/orders:running:37:orders##001
/orders:running:12:orders##002
```

Use these stats alongside application metrics to decide when to retire the old version. Never expose Manager or JMX to public networks. Restrict accounts, networks, and audit administrative actions.

### 13.4. What to verify before declaring a rollout successful

Successful deployment of the new build only proves the Context started. Also verify:

1. New requests without sessions genuinely hit the latest version.
2. Valid old sessions continue hitting the old version.
3. Sessions created after rollout belong to the new version.
4. Expired old sessions are handled cleanly when requests hit the new version.
5. Database and APIs work properly while both versions run concurrently.
6. No scheduler, JNDI, cache, port, or MBean conflicts exist.
7. Sessions, requests, and background tasks on the old version decrease as planned.
8. A mitigation plan exists if the new version fails.

## 14. Practice testing session-aware routing

### 14.1. Prepare the environment

Use staging Tomcat, an `orders` app with the diagnostic endpoint from Section 6, and two WARs built from two different releases:

```text
orders##001.war
orders##002.war
```

Assume the Host allows parallel deployment via `appBase` or deployment automation. Admin accounts must have proper permissions. Never use real users' production sessions.

### 14.2. Create a session on version `001`

When only `001` exists, use a cookie jar to save the session:

```bash
curl -i -c old-user.cookies \
  "http://localhost:8080/orders/diag/version?createSession=true"
```

Expected result:

```text
version=001
hasSession=true
```

Cookie jars may contain session tokens and must be protected as sensitive data. Keep this file in test environments only; never commit it to Git or share it in tickets.

### 14.3. Deploy `002` and test the old client

Also deploy `orders##002.war` and verify both Contexts are running. Then use the old cookie jar:

```bash
curl -i -b old-user.cookies \
  "http://localhost:8080/orders/diag/version"
```

Expected result while the `001` session remains valid:

```text
version=001
hasSession=true
requestedSessionIdValid=true
```

The request routes to the old version even though the new version is present.

### 14.4. Test a new client without a session

Send no cookie jar:

```bash
curl -i "http://localhost:8080/orders/diag/version"
```

Expected result:

```text
version=002
hasSession=false
```

If creating a new session:

```bash
curl -i -c new-user.cookies \
  "http://localhost:8080/orders/diag/version?createSession=true"
```

Result:

```text
version=002
hasSession=true
```

### 14.5. Test an expired old session

Wait for the `001` session to expire per staging policy or use a logout/invalidate function designed for testing. Resend the old cookie jar:

```bash
curl -i -b old-user.cookies \
  "http://localhost:8080/orders/diag/version"
```

Once the session no longer exists in any manager, expect `version=002`. The application may prompt to log in again depending on auth flows.

### 14.6. Advanced test scenarios

Expand the exercise with these cases:

| Scenario | What to observe |
|---|---|
| Valid old session | Routes to old version |
| New session | Routes to latest version |
| Random nonexistent session cookie | Latest version, no session restored |
| JWT-only request | Without `HttpSession`, typically hits latest |
| Async request running when new version deploys | Existing request does not switch to new code |
| Removing old version while sessions remain | Impact on sessions/requests; requires planned handling |
| Two nodes without session replication | One node cannot find a session created on the other |
| Increasing session timeout | Old version may have to stay alive longer |
| Rolling back new version | Check users holding sessions on faulty build |
| Parallel deploy with DB migration | Both code paths must be compatible with the new schema |

During testing, record timestamps, version identifiers, active sessions, response statuses, processing times, and outcomes for each scenario to separate application bugs from routing rules.

## 15. Common misconceptions and issues

| Misconception or symptom | Explanation | Resolution |
|---|---|---|
| Renaming to `orders-002.war` for parallel deploy | This becomes a different context path | Use `orders##002.war` per convention |
| Assuming URL `/orders##002` selects build 002 | Version suffix belongs to Context name, not public URL | Keep URL `/orders`; inspect Context version attribute |
| Assuming all requests move to new build | Valid sessions stay on their owning version | Check cookies/sessions and per-Context stats |
| Assuming Tomcat splits traffic 50/50 | Routing is session-based, not percentage-based | Use a gateway/LB for canarying |
| `##10` sorted older than `##2` | Tomcat compares versions as strings | Zero-pad numeric versions |
| Client with JWT stays on old build | JWT is not a Tomcat `HttpSession` | Use external routing if stickiness is needed for stateless APIs |
| Old session hits latest on another node | That node may lack the local session | Check sticky routing and replication |
| Auto cleanup does not run | `undeployOldVersions` defaults to `false`, requires `autoDeploy=true` | Check Host config and session counts |
| Old build keeps sessions indefinitely | Long session timeout or constant refreshes | Set an operational retirement policy for old versions |
| Session count is 0 yet traffic remains | Stateless requests or long-running requests without sessions | Check request metrics, async, WebSocket, and tasks |
| Two builds run two cron jobs | Each Context has its own lifecycle | Use leader election, distributed locks, or an external scheduler |
| Code rollback is ineffective | Faulty build still holds valid sessions or higher version suffix | Handle faulty build and its sessions per plan |
| Two builds share session/cache keys | Serialization may be incompatible | Namespace/version data and test |
| Removing old build loses data | Uploads/state placed inside WAR or unpacked directory | Move persistent data outside the artifact |
| Only testing URL returns 200 | Does not reveal which version handled the request | Use version tags, cookie jars, and a test matrix |

## 16. Parallel deployment operational checklist

### Before deployment

- [ ] Old/new WARs have proper version suffixes with correct sort order.
- [ ] Artifacts built once, identified, and checksummed.
- [ ] Both releases compatible with the same Tomcat/JDK/Servlet API.
- [ ] Database schema supports both versions concurrently.
- [ ] Caches, queues, session stores, and background jobs are compatible.
- [ ] Session timeout and old-user drain plan defined.
- [ ] Host `autoDeploy`, `deployOnStartup`, and `undeployOldVersions` clearly understood.
- [ ] Per-Context-version metrics and rollback scenarios ready.

### During deployment

- [ ] New WAR staged completely and verified before deployment.
- [ ] Running old WAR left unmodified.
- [ ] New Context started and health checks passing.
- [ ] New clients without sessions enter latest version.
- [ ] Clients with old sessions continue hitting owning version.
- [ ] No scheduler, pool, port, MBean, or JNDI conflicts occur.
- [ ] Manager and diagnostic endpoints are not publicly exposed.

### After deployment

- [ ] Monitor session count, request rate, errors, and latency per version.
- [ ] Verify async requests, WebSockets, and background tasks on old build.
- [ ] Remove old build only after meeting session/request criteria and user policies.
- [ ] Retain old artifact and metadata for rollback.
- [ ] Record release manifest, version routing, deploy timestamp, and test results.
- [ ] Rehearse session expiration, version removal, and rollback in staging.

## 17. Key takeaways

- Tomcat parallel deployment allows multiple Context versions of the same application to share the **same context path** in a Host.
- Filename `orders##002.war` creates version `002` of `/orders`; client URLs remain `/orders`.
- Version suffixes are compared as **Strings**; zero-pad if using plain numbers.
- **No session:** Tomcat selects the latest version.
- **Session exists in a version:** Tomcat selects the version owning that session.
- **Session ID present but not found:** Tomcat selects the latest version; it does not auto-create a session unless requested by the app.
- Sessions belong to the corresponding Context's manager; Tomcat does not auto-migrate all sessions from old to new builds.
- Version selection happens per Tomcat instance; load balancers, sticky routing, and session replication must be engineered separately for clusters.
- Stateless requests typically enter latest; parallel deployment does not split traffic by percentage by default.
- Coexisting versions share many dependencies and resources: schemas, caches, queues, schedulers, and pools must stay compatible during the overlap.
- `undeployOldVersions` defaults to off and only operates with `autoDeploy`; verify sessions/requests before removing builds.
- Rollbacks must address both the faulty version **and** user sessions created on that version.
- Before concluding a rollout, test routing with cookie jars and verify per-version metrics.

## Official references

Routing rules, Context naming, version ordering, and Host cleanup details were verified against Apache Tomcat 11.0.29 documentation on **2026-11-28**. When deploying on another branch, consult the Configuration Reference for that exact Tomcat version.

- [Apache Tomcat 11 — Context Container: Parallel deployment and Naming](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html#Parallel_deployment)
- [Apache Tomcat 11 — Context Container: Naming](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html#Naming)
- [Apache Tomcat 11 — Host Container: autoDeploy and undeployOldVersions](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Manager App: Common Parameters, List, Deploy, Undeploy](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Tomcat Web Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 — Clustering/Session Replication](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/)
