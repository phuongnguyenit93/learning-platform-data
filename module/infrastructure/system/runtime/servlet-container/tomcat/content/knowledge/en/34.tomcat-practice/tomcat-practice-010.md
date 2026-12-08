# Configuring Sessions and Testing Across Multiple Instances

In a Java web application, users typically send multiple HTTP requests while expecting the system to recognize they are continuing the same session. Apache Tomcat achieves this with **HttpSession**: the browser holds a session identifier in a cookie, while session data is managed server-side. When an application runs across multiple Tomcat instances, request routing and session data persistence become part of the deployment design.

This lab shows how to set up two independent Tomcat instances, deploy the same session-probe application, configure timeouts and cookies, and test three common session strategies: sticky sessions, cross-node replication, and an external shared session store managed by the application. You will verify which node handles each request, whether sessions survive node switches, and what happens when a node stops abruptly.

## 1. Understanding the HTTP Session Lifecycle

HTTP is stateless between requests. Each request is independent; the server does not inherently know whether two consecutive requests come from the same user. An application can create an **HttpSession** to store state across requests, such as a shopping cart, wizard step, or authenticated session metadata.

When the application calls `request.getSession(true)` or `request.getSession()`, the container looks up the session matching the session identifier sent by the client. If no valid session exists, Tomcat creates a new one. Under default cookie settings, the browser receives a `JSESSIONID` cookie and sends it back on subsequent requests matching the cookie's scope.

The cookie holds only the session identifier, not the entire `HttpSession` object. Session data lives in memory or in a storage mechanism managed by the container or application. Consequently, routing a request to another instance can lose state unless that instance holds a replicated copy or reads from the same session store.

Key operations in the session lifecycle:

- **Create:** `request.getSession(true)` creates a session when the request has no valid session.
- **Read and update:** `getAttribute`, `setAttribute`, and `removeAttribute` access session attributes.
- **Expiration:** the session is purged after the configured inactivity period unless application or container policies dictate otherwise.
- **Logout:** the application typically calls `session.invalidate()` to terminate the active session.
- **ID rotation:** after successful authentication, the application can call `request.changeSessionId()` to mitigate session fixation risks.

Session timeout is measured by idle time without requests accessing the session, not absolute time since login. If an absolute login lifetime cap is required, the application must store the expiration timestamp itself and enforce it during authentication checks.

## 2. Choosing How to Share Sessions Across Multiple Instances

Three deployment approaches are common. They address different requirements and carry distinct operational characteristics.

| Deployment Approach | How It Works | When One Node Stops |
|---|---|---|
| Sticky sessions | Load balancer pins a session's requests to the same node, typically via a route suffix in the session cookie | Session may be lost if the holding node fails without an external copy |
| Tomcat session replication | Tomcat nodes in a cluster broadcast session state changes to each other | Surviving nodes can continue the replicated session, depending on timing and sync config |
| Shared session store | Application persists sessions in a shared service such as Redis via Spring Session | Another node reads the same state as long as the store remains healthy |

Sticky sessions minimize cross-node state transfer and are straightforward to deploy. However, they preserve continuity only while requests return to the same node. Sticky sessions alone provide no session recovery when a node is lost.

Tomcat includes built-in clustering and session replication. With **DeltaManager**, session deltas are replicated to all cluster members, making it simple to practice in small groups. **BackupManager** keeps a designated backup node per session and can lower replication traffic in larger clusters. Both require cluster configuration, a distributable application, and serializable session attributes.

With a shared session store, the application or framework handles storing and loading state. This decouples session lifetime from Tomcat instance lifecycles, though it introduces a critical shared datastore requiring monitoring, security, backups, and capacity planning.

Do not view these three mechanisms as strictly mutually exclusive. A system can combine sticky routing to cut cross-node fetches with replication or a shared store for failover. Clearly distinguish which mechanism guarantees session durability and which merely guides routing.

## 3. Preparing the Lab Topology

We will run two Tomcat instances on the same host for easy observation. Both share the same Tomcat release and identical WAR, yet keep separate `CATALINA_BASE`, HTTP ports, shutdown ports, log directories, and replication receiver ports.

| Component | Node 1 | Node 2 |
|---|---|---|
| CATALINA_HOME | /opt/apache-tomcat | /opt/apache-tomcat |
| CATALINA_BASE | /srv/tomcat-node1 | /srv/tomcat-node2 |
| HTTP connector | 18081 | 18082 |
| Shutdown port | 18005 | 18006 |
| Replication receiver | 4100 | 4200 |
| JVM node ID | node1 | node2 |
| Context path | /session-lab | /session-lab |

In this example, both instances bind to `127.0.0.1`. Across separate hosts, replace loopback addresses with each node's private interface address and open only required ports between cluster peers. Never expose replication or shutdown ports to the Internet.

Request flow diagram:

~~~mermaid
flowchart LR
    B[Browser or curl] --> LB[Load balancer]
    LB -->|route node1| N1[Tomcat node1 :18081]
    LB -->|route node2| N2[Tomcat node2 :18082]
    N1 <-->|session replication| N2
    N1 --> A[(session-lab application)]
    N2 --> A
~~~

The diagram illustrates a replication cluster. When practicing pure sticky sessions, omit the replication link between nodes. When using an external session store, replace the replication link with connections from both nodes to the shared store managed by the app.

Before starting, prepare a JDK supported by your target Tomcat version, a verified Tomcat archive, write permissions to instance directories, and an HTTP tool such as `curl`. If running a load balancer on the same machine, allocate an additional port such as `18080`.

## 4. Creating Two Independent CATALINA_BASE Directories

Assume Tomcat is unpacked at `/opt/apache-tomcat`. Create directory layouts for both instances:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat

for node in node1 node2; do
  base="/srv/tomcat-$node"
  install -d "$base"/{bin,conf,logs,temp,webapps,work}
  cp -a "$CATALINA_HOME/conf/." "$base/conf/"
done
~~~

Each `CATALINA_BASE` keeps its own config and runtime state. Never share `conf`, `logs`, `temp`, `work`, or `webapps` between nodes. The same `CATALINA_HOME` can serve multiple instances of the same version, provided each instance launches with its own `CATALINA_BASE`.

Set distinct JVM options and node IDs in each instance's `bin/setenv.sh`:

~~~bash
# /srv/tomcat-node1/bin/setenv.sh
export CATALINA_OPTS="$CATALINA_OPTS -Dnode.id=node1 -Xms512m -Xmx512m"
~~~

~~~bash
# /srv/tomcat-node2/bin/setenv.sh
export CATALINA_OPTS="$CATALINA_OPTS -Dnode.id=node2 -Xms512m -Xmx512m"
~~~

Ensure script files have execute permissions if required by your OS launch method. In production, base heap sizing on host/container memory budgets and co-located instance counts rather than copying sample values.

On Windows, create `setenv.bat` inside `CATALINA_BASE\bin` with `set CATALINA_OPTS=%CATALINA_OPTS% -Dnode.id=node1` or `node2` accordingly. Paths and startup scripts must match OS syntax.

## 5. Configuring Connectors and Engine per Node

Open `conf/server.xml` in each `CATALINA_BASE`. Change the shutdown and HTTP ports so the two instances do not collide. Top portion example for node 1:

~~~xml
<Server port="18005" shutdown="SHUTDOWN">
  <Service name="Catalina">
    <Connector port="18081"
               protocol="HTTP/1.1"
               connectionTimeout="20000"
               redirectPort="18443" />

    <Engine name="Catalina" defaultHost="localhost" jvmRoute="node1">
      <Host name="localhost" appBase="webapps"
            unpackWARs="true" autoDeploy="true">
      </Host>
    </Engine>
  </Service>
</Server>
~~~

Node 2 uses matching values with `port="18006"`, HTTP connector `port="18082"`, and `jvmRoute="node2"`. Retain default components provided by the distribution's `server.xml`; the snippet highlights only fields that must differ between nodes.

`jvmRoute` is the route suffix appended to session IDs when Tomcat issues session cookies. A load balancer uses this route to send subsequent requests back to the same node. It neither enables replication nor copies session state.

In a cluster using sticky routing, `JvmRouteBinderValve` updates the route in the session ID when requests fail over to a surviving node. This Valve helps subsequent requests stick to the new node; it still requires session replication or a shared store to preserve session data.

If enabling HTTPS directly on each node, configure TLS connectors with appropriate keystores, certificates, protocols, and ciphers. In labs, TLS may terminate at a reverse proxy, yet you must still test the cookie `Secure` flag along the real access path. Never set `secure=true` and test solely over plain HTTP, as browsers refuse to send `Secure` cookies over HTTP.

## 6. Creating a Small Application to Observe Sessions

We need an endpoint demonstrating three facts: which node served the request, what value is stored in the session, and whether the session is new. The example uses `jakarta.servlet`. On Tomcat 9, use `javax.servlet` and the matching Servlet API version; never mix both namespaces in one artifact.

~~~java
package lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

@WebServlet("/session")
public class SessionProbeServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);
        Integer count = (Integer) session.getAttribute("count");
        if (count == null) {
            count = 0;
        }
        count++;
        session.setAttribute("count", count);

        String node = System.getProperty("node.id", "unknown");
        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.setHeader("X-Tomcat-Node", node);
        response.getWriter().printf(
                "node=%s%ncount=%d%nnewSession=%s%n",
                node, count, session.isNew());
    }
}
~~~

`count` is an `Integer`, a serializable type, which is mandatory when testing replication. This endpoint never outputs the raw session ID in the body or logs. In real applications, avoid storing sensitive data or large objects inside sessions.

Mark the Servlet API as `provided` when building the WAR so the container supplies the API at runtime. Deploy the identical WAR into both nodes under `/session-lab`. Check startup logs to confirm annotation scanning located the servlet with no class-loading errors.

To test logout, add a dedicated POST endpoint. In real applications, protect this endpoint with CSRF defenses and appropriate authorization rules:

~~~java
package lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

@WebServlet("/logout")
public class LogoutServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
~~~

## 7. Configuring Session Timeout and Cookies in the Application

In `WEB-INF/web.xml`, declare the session timeout in minutes and desired cookie attributes. The snippet below belongs inside `<web-app>`; schemas and versions must match your Tomcat branch's Servlet API:

~~~xml
<session-config>
  <session-timeout>20</session-timeout>
  <cookie-config>
    <http-only>true</http-only>
    <secure>true</secure>
  </cookie-config>
</session-config>
~~~

`HttpOnly` blocks JavaScript access via standard browser APIs. `Secure` instructs browsers to send the cookie solely over HTTPS. When testing over plain HTTP on loopback, omit `<secure>` in a lab HTTP profile or enable HTTPS to observe proper behavior. In production behind a TLS-terminating proxy, ensure external access uses HTTPS and configure the container/app so `Secure` cookies are emitted cleanly.

To configure `SameSite` via Tomcat's `CookieProcessor`, place it in the app's `META-INF/context.xml` or Context descriptor depending on configuration conventions:

~~~xml
<Context>
  <CookieProcessor sameSiteCookies="lax" />
</Context>
~~~

Choose a `SameSite` value suited to your login and integration flows. `Lax` works for most standard web apps; specialized cross-site flows may require `None` alongside `Secure`. Always test identity-provider redirects if using OAuth or SSO.

Timeout can also be configured per session via `session.setMaxInactiveInterval(seconds)`, specified in seconds. Avoid mismatching timeout values across nodes if consistent session behavior is expected.

## 8. Enabling Tomcat Session Replication

To test replication, mark the application as distributable via `<distributable/>` in `WEB-INF/web.xml`:

~~~xml
<distributable />
~~~

This element declares that the application's sessions obey Servlet specification distribution rules. Session attributes must be serializable; avoid storing `HttpServletRequest`, `HttpServletResponse`, JDBC connections, threads, streams, non-serializable framework objects, or node-local resource handles.

In `server.xml`, place a `<Cluster>` element inside `<Engine>` on both nodes. Example basic cluster using multicast membership:

~~~xml
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster"
         channelSendOptions="8">
  <Manager className="org.apache.catalina.ha.session.DeltaManager"
           expireSessionsOnShutdown="false"
           notifyListenersOnReplication="true" />
  <Channel className="org.apache.catalina.tribes.group.GroupChannel">
    <Membership className="org.apache.catalina.tribes.membership.McastService"
                address="228.0.0.4"
                port="45564"
                frequency="500"
                dropTime="3000" />
    <Receiver className="org.apache.catalina.tribes.transport.nio.NioReceiver"
              address="127.0.0.1"
              port="4100"
              autoBind="0"
              selectorTimeout="5000"
              maxThreads="6" />
    <Sender className="org.apache.catalina.tribes.transport.ReplicationTransmitter">
      <Transport className="org.apache.catalina.tribes.transport.nio.PooledParallelSender" />
    </Sender>
    <Interceptor className="org.apache.catalina.tribes.group.interceptors.TcpFailureDetector" />
    <Interceptor className="org.apache.catalina.tribes.group.interceptors.MessageDispatchInterceptor" />
  </Channel>
  <Valve className="org.apache.catalina.ha.tcp.ReplicationValve" />
  <Valve className="org.apache.catalina.ha.session.JvmRouteBinderValve" />
  <ClusterListener className="org.apache.catalina.ha.session.ClusterSessionListener" />
</Cluster>
~~~

On node 2, change the receiver port to `4200`. Membership settings must match across nodes in the same cluster; receiver ports must differ when sharing a host. Multicast discovery works only when the OS, virtual network, and firewalls allow multicast. On clouds or networks disabling multicast, configure static membership per Tomcat's Tribes documentation for your version. Never deploy this multicast example without verifying network multicast support.

Nodes must share cluster membership settings, deploy the same app, and align session configs. Ensure bidirectional TCP connectivity on replication receiver ports between nodes. Across multiple hosts, change receiver `address` to each node's private interface IP rather than `127.0.0.1`. Never bind the receiver to a public interface without firewall and network policies.

`DeltaManager` replicates session deltas to every cluster member. This is straightforward for small clusters, though traffic scales with cluster size. For larger clusters or single-backup topologies, evaluate `BackupManager` and suitable topologies. Never mix different manager implementations across nodes in the same test.

## 9. Configuring Sticky Sessions on the Load Balancer

To test sticky sessions, you can use Apache HTTP Server with proxy balancer modules enabled. Illustrative configuration:

Enable the required Apache HTTP Server modules, typically `mod_proxy`, `mod_proxy_http`, `mod_proxy_balancer`, and `mod_lbmethod_byrequests`. Exact module activation commands depend on distribution and OS.

~~~apache
Listen 18080

<VirtualHost *:18080>
    ProxyPreserveHost On

    <Proxy "balancer://tomcatcluster">
        BalancerMember "http://127.0.0.1:18081" route=node1
        BalancerMember "http://127.0.0.1:18082" route=node2
    </Proxy>

    ProxyPass        "/session-lab" "balancer://tomcatcluster/session-lab" stickysession=JSESSIONID|jsessionid
    ProxyPassReverse "/session-lab" "balancer://tomcatcluster/session-lab"
</VirtualHost>
~~~

Check syntax and module names against your Apache HTTP Server version. Both backends must serve the same context path. Tomcat node 1 sets `jvmRoute="node1"`, and node 2 sets `jvmRoute="node2"`; `route` in `BalancerMember` must match these values.

When a client arrives without a cookie, the load balancer selects a backend using its balancing algorithm. Once Tomcat issues a cookie containing the route, the load balancer steers follow-up requests back to that node. Inspect `Set-Cookie` and the cookie jar to verify the route; never publish raw session IDs in reports or shared logs.

Sticky sessions keep consecutive requests on the node holding the session, yet they do not preserve sessions when that node fails. To test session-preserving failover, enable replication or a shared session store.

## 10. Starting Both Instances and Deploying the WAR

Launch each instance with its matching `CATALINA_HOME` and `CATALINA_BASE` pair. Linux example:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat

CATALINA_BASE=/srv/tomcat-node1 "$CATALINA_HOME/bin/catalina.sh" start
CATALINA_BASE=/srv/tomcat-node2 "$CATALINA_HOME/bin/catalina.sh" start
~~~

These commands assume each instance loads its own `setenv.sh` and configuration. Where process supervision is required, use dedicated service units or launch scripts per node. Never start two instances against the same `CATALINA_BASE`.

Deploy the identical WAR into each node's `webapps` directory or via your standard deployment tool. Confirm both WAR checksums match. Verify both contexts started cleanly in Catalina logs and query each node's health endpoint directly.

Direct verification example:

~~~bash
curl -i http://127.0.0.1:18081/session-lab/session
curl -i http://127.0.0.1:18082/session-lab/session
~~~

Responses must show matching `X-Tomcat-Node` headers. If both return `unknown`, check `-Dnode.id` in JVM options and `setenv.sh`. If one node fails to respond, check startup logs and ports before testing sessions.

## 11. Testing Sessions with a Cookie Jar

Use a cookie jar to simulate a client maintaining a session across requests. Keep a separate cookie jar per simulated client:

~~~bash
curl -i -c client-a.cookies -b client-a.cookies \
  http://127.0.0.1:18081/session-lab/session

curl -i -c client-a.cookies -b client-a.cookies \
  http://127.0.0.1:18081/session-lab/session

curl -i -c client-a.cookies -b client-a.cookies \
  http://127.0.0.1:18081/session-lab/session
~~~

Expected `count` progresses 1, 2, then 3. `Set-Cookie` normally appears only when issuing or updating the cookie. The cookie jar persists cookies across commands automatically without manual copying.

Next, send the same cookie jar to node 2:

~~~bash
curl -i -c client-a.cookies -b client-a.cookies \
  http://127.0.0.1:18082/session-lab/session
~~~

Test logout via POST, then send another request with the same cookie jar:

~~~bash
curl -i -X POST -b client-a.cookies -c client-a.cookies \
  http://127.0.0.1:18081/session-lab/logout

curl -i -b client-a.cookies -c client-a.cookies \
  http://127.0.0.1:18081/session-lab/session
~~~

The request after logout must create a brand new session, resetting the counter to 1. Never implement logout via GET, since prefetchers, crawlers, or embedded links can trigger GET requests unintentionally.

Results differentiate configurations:

- With neither replication nor a shared store, node 2 creates a fresh session and the counter resets.
- With working cluster replication and completed sync, node 2 reads the current count and increments it by one.
- With an external session store, node 2 reads identical state from the store provided both nodes use the same namespace and keys.

When testing replication, let the updating request on node 1 finish before querying node 2. Record timestamps, source node, target node, and observed values. On inconsistency, check cluster membership, Tribes logs, manager config, serialization, and receiver connectivity before blaming the mechanism.

To verify sticky routing via the load balancer, send multiple requests using the same cookie jar to the proxy URL, e.g., `http://127.0.0.1:18080/session-lab/session`. With sticky sessions, `X-Tomcat-Node` remains constant across requests from that cookie jar unless the pinned node becomes unavailable or route affinity breaks.

Create a second cookie jar and run requests in parallel to see the load balancer distribute new sessions. Do not expect strict round-robin alternation on every single new request; the balancing algorithm and backend health state govern actual target selection.

## 12. Testing Failover and Node Lifecycle

Once session creation and updates work, test behavior when the node holding a session stops. First identify which node owns the session via the response header. Stop that instance in the lab, then send the next request with the existing cookie jar through the load balancer.

With pure sticky sessions, the load balancer routes to the surviving node, which lacks the old session. The app prompts re-login or starts a fresh session—expected behavior without replication or a shared store.

With Tomcat replication, the surviving node continues the session if updates replicated before the source node died. Test both graceful shutdown and sudden process kill in an isolated environment to see the difference. Never assume in-flight updates are guaranteed safe across sudden kills or network partitions.

With a shared session store, the surviving node reads the session from the shared datastore. If the shared store fails, both nodes lose session access; test timeouts, circuit breakers, fail-closed/fail-open policies, and re-authentication behavior.

Additional scenarios to test:

1. Stop a node mid-request; observe client retries and error responses.
2. Restart the node and confirm it rejoins the cluster cleanly.
3. Redeploy the WAR or reload the context; observe whether sessions survive or drop.
4. Let a session sit idle past timeout, then send a request.
5. Call logout, then replay the old cookie jar to verify invalidation.
6. Briefly disrupt replication or session-store connectivity, then recover.
7. Send concurrent requests updating the same attribute to inspect race conditions.

Replication does not replace concurrency design. Two requests for the same session can arrive concurrently; read-modify-write on an attribute is not automatically an atomic transaction. Avoid using sessions for business data requiring strict consistency; keep critical data in databases or transactional services.

## 13. Checking Serialization and Designing Session Attributes

With Tomcat replication, session attributes must be serializable. Primitive wrappers and simple types like `String`, `Integer`, `Long`, `Boolean`, and DTOs implementing `java.io.Serializable` generally work. Audit nested objects inside DTOs as well: the entire object graph must be serializable.

Example DTO:

~~~java
import java.io.Serializable;

public class CartSummary implements Serializable {
    private static final long serialVersionUID = 1L;

    private final int itemCount;
    private final long totalCents;

    public CartSummary(int itemCount, long totalCents) {
        this.itemCount = itemCount;
        this.totalCents = totalCents;
    }

    public int getItemCount() {
        return itemCount;
    }

    public long getTotalCents() {
        return totalCents;
    }
}
~~~

Never store JDBC connections, threads, sockets, streams, request/response objects, file handles, or node-bound resources in sessions. Those objects are meaningless on another node and generally fail serialization. Large or frequently mutated objects generate high replication traffic and latency; store only strictly necessary session state.

Update practices:

- Prefer replacing the attribute with a new object after updating state so the container reliably detects changes.
- Never assume deep in-place mutations inside an object graph are detected across all manager configurations.
- Avoid caching data computable cheaply and safely from the database.
- Use versions or timestamps to detect stale updates; never use replication as a business conflict-resolution engine.
- Bound session payload sizes and monitor active session counts.

If `NotSerializableException` occurs, check the class name in the stack trace to pinpoint the offending attribute. Add serialization unit tests for DTOs alongside two-node integration tests; a standalone unit test does not prove full cluster replication works.

## 14. Session Timeout, Restarts, and Redeployments

`web.xml` timeouts are normally specified in minutes. Setting `session-timeout` to `20` expires sessions after 20 minutes of inactivity. For quick testing, use a small timeout in a lab profile and send a request after waiting out the interval. Never alter production timeouts merely for testing convenience.

Depending on manager and context configuration, Tomcat may persist sessions to disk on shutdown. That persistence differs from cross-node replication. Never confuse session survival across a single-instance restart with session mobility to another instance. Test each mechanism separately and document which manager is configured.

On redeploy or context reload, the web application's classloader is replaced, and existing sessions may be cleared or become incompatible with updated classes. If a session DTO changes structure across WAR versions, deserialization can fail. During rolling deployments, design backward-compatible session payloads or plan for controlled re-authentication.

When two application versions run side by side, avoid renaming classes, removing fields, or breaking session data types without a migration plan. Use versioned DTOs, keep compatible fields during transition windows, or persist business state in a database instead of the session.

## 15. Session Security in Multi-Node Environments

A session ID is a bearer token: anyone holding a valid ID can impersonate that user's session until expiration or revocation. Protect session cookies and replication traffic like sensitive secrets.

- Transmit session cookies solely over HTTPS in production by setting `Secure`.
- Set `HttpOnly` to prevent script access; choose `SameSite` matched to app workflows.
- Rotate session IDs upon login or privilege changes via `changeSessionId()`.
- Call `invalidate()` on logout and clear client cookies properly.
- Never log raw session IDs, access tokens, or secrets in logs, metric labels, or debug outputs.
- Restrict shutdown and replication ports to private networks.
- Permit only trusted nodes into the cluster; lock down membership, firewalls, and host access.
- Keep session data minimal; never assume replication alone encrypts or protects payloads.
- Align timeouts with application sensitivity and authentication policies.

When TLS terminates at a reverse proxy, secure the proxy-to-Tomcat hop per network policy. Configure forwarded-header trust solely for managed proxies; never let clients forge headers that trick the app into treating HTTP as HTTPS or spoofing source IPs.

## 16. Observing Sessions and Cluster Health

Multi-node testing requires observing both application state and cluster state. Seeing HTTP 200 pages alone hides flapping membership, replication lag, or runaway session growth.

Monitor:

| Metric or Log | What to Look For |
|---|---|
| Active sessions per node | Abnormal growth, failure to drop after timeout, or persistent skew |
| Session creation and expiration rates | Sudden creation spikes signaling dropped cookies or lost sessions |
| Requests per node | Whether sticky routing pins requests to intended nodes |
| Cluster membership | Nodes joining/leaving repeatedly or membership timeouts |
| Replication errors | Serialization failures, send/receive errors, TCP link failures |
| Heap and GC | Large or numerous sessions inflating heap and GC pauses |
| Request latency | Replication or external session store adding latency |
| Session store connections | Pool exhaustion, timeouts, reconnects, or auth errors |

Enable access logs to track status codes, processing duration, and serving nodes. You can include node IDs in log patterns or lab response headers, but never log raw session IDs. For Tomcat clusters, inspect Catalina logs on every node to cross-check membership and replication; restrict verbose logging to active investigations to avoid excessive log volume.

When exposing JMX, lock down access via management networks and authentication. Keep metric labels low-cardinality (such as node, app, and status); never use session IDs as metric labels.

## 17. Suggested Test Matrix

Use this matrix as a baseline and attach actual outcomes alongside links to logs or test reports.

| ID | Precondition | Action | Expected Verification |
|---|---|---|---|
| S01 | Single node | Send first request without cookie | Session created, count=1, `JSESSIONID` returned |
| S02 | Single node | Send follow-up request with cookie | Same session, count increments to 2 |
| S03 | Single node | Use a separate cookie jar | Independent session created |
| S04 | Two nodes, no replication | Create session on node 1, call node 2 with old cookie | Node 2 lacks previous state |
| S05 | Two nodes, replication | Create session on node 1, then call node 2 | Node 2 reads replicated attribute |
| S06 | Sticky sessions | Send multiple requests with same cookie via proxy | Requests stick to the routed node |
| S07 | Sticky sessions, node failure | Stop node holding session | Confirm session loss when no sharing mechanism exists |
| S08 | Replication | Stop source node after request completes | Surviving node continues the received session |
| S09 | Replication | Send request and kill node immediately | Record potential data-loss window |
| S10 | Timeout | Leave session idle past timeout | Old session expires; next request creates new session |
| S11 | Logout | Call logout endpoint and replay old cookie | Session invalidated; old state inaccessible |
| S12 | Redeploy | Redeploy WAR with modified DTO | Record compatibility behavior or migration error |
| S13 | Serialization | Put non-serializable object into session | Test catches error and identifies offending class |
| S14 | Cluster network | Temporarily block replication port | Warnings/errors logged; disconnect behavior recorded |
| S15 | Concurrent requests | Send concurrent requests on same session | No false assumptions of atomic attribute updates |
| S16 | Security | Check cookies over HTTP, logout, and session fixation | Cookies and auth lifecycle meet policy |

For each test, record Tomcat/JDK versions, WAR checksum, node configs, run timestamps, sanitized requests/responses, and relevant logs. Label clearly whether tests ran under sticky sessions, replication, or an external store; never blend results from the three architectures into one conclusion.

## 18. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Every request starts a new session | Cookie not saved/sent, wrong domain/path, `Secure` cookie over HTTP, context path mismatch | Inspect cookie jar, `Set-Cookie` and `Cookie` headers, HTTPS, and path |
| Switching nodes resets count to 1 | Only sticky routing active or cluster not functioning | Check node ID, membership, replication logs, and `<distributable/>` |
| Nodes fail to join cluster | Multicast blocked, receiver bound to wrong interface, firewall closing port | Check membership, receiver port, node IP, and firewall rules |
| Replication logs serialization errors | Non-serializable session attribute | Read `NotSerializableException` and audit full object graph |
| Failover keeps session sometimes and loses it others | Request updating session had not replicated, network partition, or abrupt kill | Repeat cleanly, compare graceful stop vs. kill, and record timestamps |
| Sticky session fails to stay on node | Cookie route mismatches `jvmRoute`, balancer misconfigured, or cookie rewritten | Compare route suffixes, backend routes, and sticky config |
| Sessions disappear after redeploy | Context reload/redeploy replaces classloader or manager discards sessions | Inspect deploy logs, manager config, and WAR changes |
| Heap climbs after enabling replication | Oversized sessions, high session volume, or replication copies | Measure session size, heap, GC, and node count |
| Cluster works on dev machine but fails in cloud | Multicast unsupported or network policy drops traffic | Switch to static membership per docs and verify bidirectional TCP |

Never react immediately by blindly raising timeouts or heap. First determine whether the session was lost at the client, load balancer, container, or store. A new session ID caused by a missing client cookie has an entirely different root cause from an old session ID arriving at a node without the data.

## 19. Comprehensive Lab Walkthrough

Run through these phases sequentially in a dedicated test environment:

1. Create two `CATALINA_BASE` instances with distinct HTTP ports, shutdown ports, and node IDs.
2. Build `SessionProbeServlet`, deploy the same WAR to both nodes, and verify `X-Tomcat-Node` distinguishes them.
3. Run cookie-jar tests against node 1 to confirm session `count` advances across requests.
4. Query node 2 with the same cookie jar before enabling replication and record session behavior.
5. Enable sticky routing on the load balancer and prove the same cookie jar sticks to one node.
6. Enable Tomcat clustering, add `<distributable/>`, and verify two-node membership.
7. Call node 1 then node 2 with the same cookie jar; verify `count` is shared via replication.
8. Stop the node holding the session and verify failover through the proxy.
9. Test timeout expiration, logout, redeploy, and a controlled serialization failure.
10. Summarize findings against the test matrix, noting which mechanism guarantees session continuity and what limits were observed.

Afterward, you can extend the lab by swapping Tomcat replication for Spring Session with Redis. Keep the same test application, change session management per framework config, and verify both nodes share the same Redis namespace, TTL, and security settings. Separately simulate Redis downtime to observe how the application reacts when the session store is unavailable.

## 20. Completion Criteria

The lab is successful when you can:

- Explain how the `JSESSIONID` cookie links requests to server-side session state.
- Set up two Tomcat instances with separate configs, ports, and data directories.
- Deploy the identical WAR and verify requests hit intended nodes.
- Configure timeout, `HttpOnly`, `Secure`, and `SameSite` appropriate to the environment.
- Contrast sticky routing against session replication and shared session stores.
- Use cookie jars to demonstrate session retention, loss, or sharing across node switches.
- Test failover, restarts, timeouts, logout, and redeployments.
- Detect serialization bugs and explain consistency limits under concurrent session updates.
- Collect needed logs and metrics without leaking session IDs.

## References

- Apache Tomcat Clustering/Session Replication How-To: https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html
- Apache Tomcat Cluster Configuration Reference: https://tomcat.apache.org/tomcat-10.1-doc/config/cluster.html
- Apache Tomcat Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Jakarta Servlet Specification: https://jakarta.ee/specifications/servlet/
- Apache HTTP Server mod_proxy_balancer: https://httpd.apache.org/docs/2.4/mod/mod_proxy_balancer.html
- Spring Session Reference: https://docs.spring.io/spring-session/reference/
