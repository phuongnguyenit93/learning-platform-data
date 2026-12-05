# Distributed Sessions, Sticky Sessions, and Container Replication

When a Spring application runs on a single server, the servlet container typically keeps session data (HTTP session) in that process's memory. This approach is simple, but becomes problematic when deploying multiple application replicas: a load balancer can send two consecutive requests from the same user to two different servers. The second server does not have the session created on the first server, so the user may appear logged out or lose their shopping cart state.

Spring Session solves this problem by decoupling session storage from the private memory of each servlet container. Application replicas can read and update the same session through a shared data store such as Redis or JDBC. Sticky sessions and servlet container session replication are different approaches; understanding the differences helps you choose the right architecture when scaling your application.

## 1. Why Do In-Memory Local Sessions Run into Problems?

HTTP does not automatically remember state between requests. Applications typically use HTTP sessions to store information that needs to persist across multiple requests, such as a logged-in user ID, a shopping cart ID, or temporary preferences. The browser sends a cookie containing the session ID in subsequent requests. The server uses that ID to look up the corresponding session data.

In the default configuration of many servlet containers, session data is kept in the memory of the application process itself. For example, two replicas of the same application might have the following state:

| Application Replica | Sessions Currently in Memory |
| --- | --- |
| Instance A | Browser's session S1 |
| Instance B | No session S1 |

Suppose a login request is routed to Instance A. A creates session S1 and returns a cookie containing the session ID to the browser. The next request is routed by the load balancer to Instance B. B receives ID S1 but finds no matching data in its memory. From B's perspective, the session does not exist or has expired.

This is a state placement problem. Increasing the number of application replicas does not automatically make their memory shared.

## 2. Distributed Sessions with Spring Session

A distributed session is a session whose data is stored in a repository that multiple application replicas can access together. Spring Session provides an abstraction so applications continue working with familiar APIs such as `HttpSession`, while session data is stored via a `SessionRepository`.

With Spring Session, `SessionRepositoryFilter` integrates into the Servlet processing chain and supplies an `HttpSession` object managed by Spring Session. When the application reads or modifies session attributes, Spring Session interacts with the configured repository. The repository can store sessions in Redis or a relational database via JDBC.

The cookie sent back to the browser carries only the session identifier. Actual session data is kept in the shared store, not embedded in full inside the cookie. Thus, every instance can receive the same session ID and retrieve the same data:

~~~mermaid
flowchart TD
    B["Browser<br/>Cookie containing session ID"] --> LB["Load balancer"]
    LB --> A["Instance A<br/>Spring Session"]
    LB --> C["Instance B<br/>Spring Session"]
    A --> F["SessionRepositoryFilter"]
    C --> G["SessionRepositoryFilter"]
    F --> R[("Shared session store<br/>Redis or JDBC")]
    G --> R
~~~

Basic processing flow:

1. The browser sends a request with the cookie containing the session ID.
2. The load balancer picks a healthy instance.
3. Spring Session on that instance reads the session ID and asks the repository to load session data from the shared store.
4. The controller or service uses `HttpSession` as normal.
5. When the session is updated, Spring Session persists changes to the repository according to the configured save mode.
6. The response is returned to the browser. The session cookie continues to be used for subsequent requests.

If the next request hits another instance, that instance also reads the same data store and can restore the session. Session continuity therefore no longer depends on routing requests to the exact server that created the session.

### Benefits and Prerequisites

- Instances can scale or be replaced independently while still accessing existing sessions.
- When an instance stops or a new version is deployed, sessions are not lost merely because that instance's local memory is freed.
- The load balancer can distribute requests to any healthy instance without pinning users to a fixed server.
- The session store becomes a critical system component. It must be secured, monitored, backed up, or deployed with high availability depending on operational requirements.

Instances must use the same data store, the same application namespace, and compatible configurations. If two instances connect to two different Redis deployments or use different namespaces, they still will not see the same session.

## 3. What Are Sticky Sessions?

Sticky sessions, also known as session affinity or session-sticky routing, are a load balancer mechanism aimed at sending subsequent requests from a user or session back to the same backend. The load balancer may use a cookie it issues itself, an application cookie, or another affinity rule to identify which backend to select.

For example, when the first request is sent to Instance A, the load balancer records the user-to-A mapping. Subsequent requests are preferentially routed back to A:

~~~mermaid
flowchart TD
    B["Browser"] --> LB["Load balancer<br/>Affinity"]
    LB --> A["Instance A<br/>Keeps session in memory"]
    LB -. "Other requests" .-> C["Instance B"]
    A --> S["Session S1 in A's memory"]
~~~

Sticky sessions can be helpful when an application still keeps local state, or when you want to increase reuse of data already loaded in an instance's memory. However, affinity affects only routing; it does not replicate session data to other instances.

### Limitations of Sticky Sessions

- If the instance holding the session fails, is replaced, or is removed from the cluster, sessions in its memory may be lost. The next request routed to another instance will not find the session.
- One backend may receive disproportionately many requests if many users are pinned to the same server, skewing load distribution.
- Cluster deployments, changes, or scaling require rehandling affinity mappings. Not every infrastructure change preserves old mappings.
- Some IP-based affinity methods can distribute poorly when multiple users share the same proxy or NAT.
- Sticky sessions are not a substitute for shared session management when fault tolerance and horizontal scaling are required.

### Sticky Sessions and Distributed Sessions Can Be Combined

When using Spring Session with Redis or JDBC, sticky sessions are no longer a requirement for finding the right session. Any instance can load the session from the shared store. A system may still enable affinity to take advantage of local caches or reduce some data store traffic, but session correctness must rely on the shared repository.

| Criterion | Sticky Sessions with Local Sessions | Spring Session with Shared Store |
| --- | --- | --- |
| Where session data lives | One instance's memory | Shared Redis or database |
| Request hits another instance | Usually fails to find the session | Can load the same session |
| When an instance stops | Session may be lost | Session remains in store if the store stays operational |
| Affinity dependency | Usually required | Not required for correctness |
| Access overhead | Minimal external store traffic | Additional network or database calls |
| Components to operate | Load balancer and instances | Load balancer, instances, and session store |

## 4. Container Replication and Session Replication

In Docker or Kubernetes environments, container replication usually means running multiple replicas of the same application, such as multiple containers or Pods running the same image. Each replica has its own process, heap, and memory. Spinning up more containers does not automatically share memory across containers.

Therefore, if an application still stores `HttpSession` in the servlet container's memory, increasing the replica count exposes session routing failures. Replicas need a way to share state if users can be routed to any replica.

There are two concepts to distinguish:

1. **Application/container replication:** running multiple copies of the application to increase processing capacity, replaceability, and availability when one replica fails. This replication by itself does not replicate sessions.
2. **Servlet container session replication:** some servlet containers have clustering mechanisms to copy or synchronize session data across nodes. This mechanism depends on the container, cluster configuration, serialization format, and update propagation.

Spring Session offers a different option: storing sessions in a shared repository. Instances do not need to rely on the container's internal session replication mechanism to access session state together. Once Spring Session is chosen as the session storage owner, avoid configuring multiple mechanisms to manage the same session without a clear design, as that can cause confusion over the true source of data.

### Common Architecture When Running Multiple Replicas

A common architecture keeps application instances from storing critical session state in local memory and uses Redis or JDBC as the session store:

~~~mermaid
flowchart TD
    U["User"] --> L["Ingress / Load balancer"]
    L --> P1["Pod / Container 1<br/>Spring Boot + Spring Session"]
    L --> P2["Pod / Container 2<br/>Spring Boot + Spring Session"]
    L --> P3["Pod / Container N<br/>Spring Boot + Spring Session"]
    P1 --> R[("Shared Redis")]
    P2 --> R
    P3 --> R
    O["Monitoring, alerting, and backups"] -.-> R
~~~

When scaling replicas up or down, each new replica only needs to connect to the same session store and use compatible configuration. When a replica is replaced, other replicas continue reading sessions from the data store. Resilience when Redis or the database fails must still be designed separately; multiple application replicas cannot automatically compensate for an unavailable session store.

## 5. Configuring Spring Session with Redis

Redis is commonly chosen when fast session access is required and you can operate a shared data store for multiple instances. With Spring Boot, add the dependencies compatible with your Spring Boot version:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
~~~

Example configuration in `application.yml`:

~~~yaml
spring:
  session:
    store-type: redis
    timeout: 30m
    redis:
      namespace: spring:session:shop
      flush-mode: on-save
      save-mode: on-set-attribute
  data:
    redis:
      host: redis
      port: 6379
~~~

Meaning of key settings:

- `store-type` selects Redis as the session store when multiple storage options exist.
- `timeout` sets the maximum inactive interval for a session. Choose a value balanced for security and user experience.
- `namespace` creates a dedicated key prefix for the application's session data. Each application or environment should have an appropriate namespace to avoid data collisions.
- `flush-mode` determines when session changes are pushed to Redis. `on-save` typically batches changes and writes them at the end of request processing; immediate flush modes can increase Redis round-trips.
- `save-mode` controls which session attributes are persisted. Choosing the right mode balances simplicity and write volume.

Spring Boot can auto-configure Spring Session when the required dependencies and Redis connection are present. If the application does not use Spring Boot auto-configuration, you can configure it manually with `@EnableRedisHttpSession` and provide a `RedisConnectionFactory`. Do not enable two independent configurations managing the repository without explicit intent.

All application replicas must point to the same Redis, use the same namespace, and share compatible session settings. In real environments, add authentication, TLS, secret management, connection pooling, timeouts, and HA configuration for Redis according to your infrastructure. Never put Redis passwords into source code.

### Using JDBC Instead of Redis

If the system already has a relational database and wants to store sessions on that same data infrastructure, Spring Session JDBC can be used. Add the Spring Session JDBC module, configure a shared `DataSource`, and let Spring Session manage the session tables. Instances must connect to the same database and schema.

JDBC can be suitable when you want to reduce the number of infrastructure types to operate or leverage existing database transactions, backups, and administration. In return, reading and writing sessions adds load to the database. Evaluate request volume, session size, connection pooling, indexes, and expired session cleanup policies. Both Redis and JDBC can provide a shared session store; the choice depends on load, latency, operations, and durability requirements.

## 6. Cookies, Expiration, and Session Data

Browsers typically send session cookies automatically on requests matching domain, path, and SameSite policies. Cookies should contain only a random, hard-to-guess session ID. User data and business state are kept on the server side in the repository.

When using HTTPS in production environments, session cookies should carry appropriate protection attributes:

- `HttpOnly` restricts browser-side JavaScript from reading the cookie.
- `Secure` instructs the browser to send the cookie only over HTTPS connections.
- `SameSite` helps control whether cookies are sent in cross-site requests; choosing `Lax`, `Strict`, or `None` must align with the application's navigation and login flows.
- `Domain` and `Path` must restrict scope to the application needing the cookie.

Spring Session supports cookie configuration via `CookieSerializer`. The following bean example illustrates setting several basic attributes; enable `Secure` only when the application is accessed over HTTPS:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
~~~

Session lifetime must be clearly defined. When the inactivity period elapses, the repository treats the session as expired and the user must create a new session or log in again. The TTL in the data store must match the application's timeout. Avoid extending sessions indefinitely merely to spare users from logging in again.

Store only necessary attributes in the session, such as a user ID, cart ID, or a few small preferences. Avoid storing entire large entities, binary data, objects heavily sensitive to class versions, or unnecessary secrets. Attributes must be compatible with the serialization mechanism the repository uses. This is especially critical during rolling updates: two application versions running concurrently may read session data written by the other version.

After successful authentication, apply session fixation protection using the application and framework's security mechanisms. On logout, invalidate the session so the shared repository no longer serves that session to other instances. Deleting the cookie in the browser must also use the same name, domain, and path used when creating the cookie.

## 7. Verifying That Sessions Are Shared Across Two Instances

A practical check should run two instances of the same application, both connected to the same Redis and using the same namespace. To verify session sharing, send two requests directly to two different ports using the same cookie. This confirms the repository works even without sticky sessions.

Example of a simple endpoint for testing:

~~~java
import jakarta.servlet.http.HttpSession;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class VisitController {

    @GetMapping("/visits")
    Map<String, Integer> visits(HttpSession session) {
        Integer count = (Integer) session.getAttribute("visits");
        count = (count == null) ? 1 : count + 1;
        session.setAttribute("visits", count);
        return Map.of("visits", count);
    }
}
~~~

Run the application on two ports, such as 8081 and 8082. Then use the same cookie jar for two requests:

~~~bash
curl -i -c session.cookie http://localhost:8081/visits
curl -i -b session.cookie http://localhost:8082/visits
~~~

The expected result is that the first request returns `visits` equal to 1, and the second request returns `visits` equal to 2. That shows the second instance read the session attribute written by the first instance. The cookie jar saves the cookie from the first response and sends it back in the second request.

Also verify the following scenarios:

1. Send multiple alternating requests to both instances and confirm session data persists.
2. Stop the instance that created the session, then send a request to the remaining instance. The session is still readable as long as data in the shared store remains valid.
3. Wait past the configured timeout and confirm the session expires as designed.
4. Log out on one instance, then resend the old cookie to the other instance and confirm the session has been invalidated.
5. Shut down or disrupt the session store connection in a test environment to observe how the application handles errors, timeouts, and alerts.
6. Run concurrency tests to detect overwritten attribute updates when multiple requests read and modify a session simultaneously.

The counter example above is only suitable for illustration. Two concurrent requests can both read the value 5, both compute 6, and the last write overwrites the earlier one. Spring Session shares storage, but it does not turn every read-modify-write operation on session attributes into an atomic transaction. For data requiring exact concurrent updates, use atomic store operations, transactions, or appropriate synchronization instead of relying on counters in `HttpSession`.

## 8. Operating Multiple Instances

When moving from a single instance to multiple replicas, inspect the application, load balancer, and session store together. Key operational points:

- **Session store availability:** deploy Redis or the database according to HA requirements, and set alerts for connection errors, latency, capacity, connection count, and failover state.
- **Timeout bounds:** configure sensible timeouts and connection pools so session store failures do not exhaust resources across every instance.
- **TTL and capacity:** set appropriate timeouts, monitor session counts and data sizes. Avoid retaining data that is no longer needed.
- **Compatibility during updates:** application versions running side by side in a rolling deployment must be able to read session structures written by the other version. Prefer small, simple, stable attributes; plan migrations when changing structures.
- **Data isolation:** use a distinct namespace per application and environment unless intentional session sharing is designed. Sharing a Redis cluster does not mean all applications should read the same session set.
- **Security:** allow only necessary instances to access the session store, encrypt connections where appropriate, manage secrets securely, and do not log session IDs or sensitive content.
- **Event monitoring:** if business logic needs to process session creation, expiration, or deletion events, verify the repository's event emission configuration and event reception across multiple nodes. Do not assume all expiration notifications arrive reliably if Redis lacks the necessary notification configuration.

When the session store is unreachable, requests needing to read or write sessions may fail. Define clearly whether the application returns an error, prompts for re-login, or applies another policy. Automatically falling back to local sessions during a Redis outage often creates two inconsistent sources of state: one request might write a session to Redis while the next reads a different session from instance memory. Only use a fallback mechanism if you have explicitly designed and tested synchronization, recovery, and conflict resolution.

## 9. Choosing a Deployment Approach

Use the following guidelines when making a choice:

| Need | Suitable Deployment Approach |
| --- | --- |
| Single instance, small app, acceptable to lose sessions on restart | Default servlet container session may suffice |
| Multiple replicas and sessions must survive requests switching nodes | Spring Session with Redis or JDBC |
| Want to leverage local caches and accept backend affinity | Sticky sessions may be considered, while evaluating backend failure scenarios |
| Currently using servlet container clustering | Evaluate compatibility and operational cost; do not assume container replication equals Spring Session |
| Need horizontal scaling on Docker or Kubernetes | Multiple application replicas combined with a shared session store is the common model |

For Spring applications that need to run across multiple instances, Spring Session combined with Redis or JDBC usually establishes a clean boundary between request processing and session state storage. Sticky sessions can be an optional routing optimization. Container replication increases the application's capacity and replaceability; the shared session store is the component that enables replicas to continue working with the same user state.
