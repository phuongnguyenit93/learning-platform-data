# Limitations of In-Memory Sessions When Running Multiple Application Instances

When a Spring MVC or Servlet application runs on only a single server, storing `HttpSession` in the process's memory usually works fine. The user sends a cookie containing the session ID; the server uses that ID to look up session data in memory and restores login state, shopping cart, or other temporary information.

Problems arise when the application is run as multiple instances behind a load balancer. Each instance is a separate process, typically running in its own JVM with its own memory space. A session created in instance A's memory does not automatically appear in instance B's memory. This is the core limitation that Spring Session solves by placing session data into a storage backend that multiple instances can access together, such as Redis or a relational database.

## 1. `HttpSession` in a Single Instance

In a standard Servlet model, a container like Tomcat manages `HttpSession`. When the application calls `request.getSession()`, the container looks up the session matching the session ID in the cookie. If no matching session exists and the call allows creating a new one, the container creates a session and stores its attributes in the process's memory.

The browser usually holds only a session identifier in a cookie, such as `JSESSIONID`. The cookie does not carry all login or cart data. The session ID helps the server look up the corresponding data on the server side.

With a single instance, the processing flow can be visualized as follows:

```text
Browser
    |
    | Cookie: JSESSIONID=abc123
    v
Application / Tomcat
    |
    | Look up abc123
    v
Instance Memory
    |
    +-- userId = 42
    +-- cartId = CART-908
    +-- lastVisited = /checkout
```

Within a single process, the container can find the session, update attributes, and enforce expiration times. This approach is simple, has low latency, and requires no separate storage service. However, the data exists only within the scope of the instance holding it.

## 2. What Happens with Multiple Instances?

A horizontally scaled system typically has a load balancer distributing requests across multiple instances. Each instance has its own memory:

```mermaid
flowchart TB
    C[Browser<br/>JSESSIONID=abc123] --> LB[Load Balancer]
    LB --> A[Instance A<br/>Session memory A]
    LB --> B[Instance B<br/>Session memory B]
    LB --> D[Instance C<br/>Session memory C]
```

Suppose a user logs in and the first request is routed to instance A. A creates session `abc123` and stores `userId=42` in its memory. The next request carries the same cookie but is routed to B. B receives the ID `abc123`, yet B's memory does not contain the session data created by A.

| Point in Time | Instance Receiving Request | Result When Storing Sessions Only in Local Memory |
|---|---|---|
| Login | A | A creates a session and stores `userId=42` |
| Open account page | B | B cannot find A's session; the application may treat the request as unauthenticated or create a new session |
| Open cart | C | C likewise lacks the cart data saved on A |

The browser still sends the same cookie ID, but that ID does not let B or C read A's memory space. Depending on how the application checks the session, the user may be prompted to log in again, see an empty cart, or lose the state of an in-progress workflow.

This is not a bug in cookies or the load balancer. The root cause is that session data is tied to a specific process while requests from the same user can land on different processes.

## 3. Major Limitations of In-Memory Sessions

### 3.1. Sessions Are Not Shared Across Instances

Each instance knows only the sessions it created itself or received through a dedicated replication mechanism. Without a sharing mechanism, other instances cannot look up, update, or delete that session.

The most obvious consequence is inconsistent user state when the load balancer switches requests to another instance. Some requests succeed, while the next request is treated as not logged in. Such bugs are often hard to reproduce if testing runs only a single instance or if the load balancer happens to send consecutive requests to the same server.

### 3.2. Reliance on Server-Pinned Sessions (Sticky Sessions)

A temporary workaround is configuring the load balancer to keep requests from the same client on the same instance. This mechanism is commonly called *sticky sessions* or *session affinity*.

Sticky sessions reduce the chance of requests being routed to an instance without the session data. However, they only maintain routing; they do not turn local memory into a shared session store.

- If the instance holding the session is stopped, restarted, or crashes, the session data in its memory can be lost. Requests rerouted to another instance still cannot find the session.
- During a new version deployment, scaling instance counts, or load rebalancing, routing may change and users can lose their sessions.
- An instance with many pinned users may bear heavier load than other instances, reducing load distribution efficiency.
- Background jobs or internal requests running on another instance still cannot access local sessions without a sharing mechanism.

Therefore, sticky sessions may fit as an interim measure or for small systems with clear operational bounds. They cannot replace a shared session store when scalability and fault tolerance are required.

### 3.3. Session Loss When a Process or Server Stops

A JVM's memory generally does not survive after the process exits. If an instance restarts, is replaced during deployment, or is reclaimed by a container orchestrator, sessions residing solely in that instance's memory can vanish.

This makes deployments, autoscaling, and failure recovery directly impact the user experience. If the system must preserve login state across instance replacements, session data must be stored somewhere independent of each instance's lifecycle.

### 3.4. No Single Shared State for Login and Logout

Suppose a user logs out when the request is handled by A. A removes the session from its memory, yet B may still hold stale session data if B previously received a copy or maintained its own local store. Conversely, if A updates permissions or session details, other instances do not automatically receive that change.

When session state is not properly shared or synchronized, revoking sessions, forcing re-login, invalidating sessions on password change, and handling multiple devices become complex. Each instance may make decisions based on a different state.

### 3.5. Scalability Limited by Each Instance's RAM

Sessions consume the application's heap memory. As concurrent users grow, the total memory dedicated to sessions increases as well. If one instance holds more sessions than others, memory pressure becomes unevenly distributed.

As the heap nears capacity, garbage collection may occur more frequently, increasing latency. If memory runs out, the process can hit `OutOfMemoryError` and crash. Adding more instances spreads out traffic, but also fragments session data across more independent memory spaces.

### 3.6. Difficulty Managing Expiration and Session Lifecycle System-Wide

Each instance can manage inactivity timeouts and cleanup for its own sessions. Without a shared store, observing the total session count, locating a user's sessions, deleting sessions from an admin control point, or enforcing a uniform expiration policy is much harder.

Stale sessions may continue occupying memory if timeout settings or cleanup processes are misconfigured. Conversely, overly short timeouts can log users out while they are still working. Session lifecycle management needs to be designed as a unified application-wide policy.

### 3.7. Difficulty Testing Real Distributed System Behavior

Testing with a single instance usually fails to uncover session-sharing bugs. Multi-instance testing must confirm that the same session ID is read, updated, and invalidated consistently when requests pass through different instances.

Scenarios to verify include: logging in on A then accessing B; logging out on B then sending a request to A; restarting an instance; session expiration; two concurrent requests updating the same session; and the session store becoming temporarily unreachable.

## 4. Approaches and Their Limitations

| Approach | Effect | Limitations to Consider |
|---|---|---|
| Sticky sessions | Keeps a client's requests on one instance | Sessions lost if the instance fails; uneven load distribution; no state sharing across nodes |
| Container-level session replication | Synchronizes sessions across servers via container capabilities | Requires cluster configuration, data transfer, and serialization compatibility; operations tied to the platform |
| Shared session store | All instances read and write the same source of session data | Requires operations, security, monitoring, and fault-tolerance design for the storage backend |

For Spring applications that need to run on multiple instances, Spring Session provides a shared session management layer. The application continues working with the Servlet `HttpSession` API, while session data is stored through an out-of-process repository.

## 5. How Does Spring Session Solve the Problem?

Spring Session replaces the container's default `HttpSession` storage with a Servlet filter layer and a session repository. `SessionRepositoryFilter` integrates into the request/response processing chain, providing the application with an `HttpSession` mapped to the repository. The repository is responsible for loading, saving, updating, and deleting session data.

When configuring multiple instances to share Redis or JDBC, the processing flow can be visualized as follows:

```mermaid
flowchart TB
    C[Browser<br/>Cookie with session ID] --> LB[Load Balancer]
    LB --> A[Instance A<br/>Spring Session]
    LB --> B[Instance B<br/>Spring Session]
    A --> R[(Shared session store<br/>Redis or JDBC)]
    B --> R
```

If the first request hits A, A reads or creates the session in the shared store. When the next request hits B with the same session ID, B looks up the same store and retrieves the corresponding data. Session state no longer depends on the memory of the instance that received the previous request.

The critical point is that all instances must use the same data store, the same namespace, and compatible configurations. Merely adding the Spring Session library without configuring a shared repository does not solve session sharing.

### 5.1. Redis

Redis is often chosen when low-latency session access and a large number of sessions are required. Spring Session stores session data in Redis and can also apply an expiration time for each session. Redis suits short-lived state data and can be deployed as a dedicated service for multiple application instances to connect to.

In return, the system must manage Redis memory capacity, expiration and eviction policies, connection authentication, transport encryption, backups or recovery capabilities, latency monitoring, and cluster health. If Redis becomes unavailable, requests needing to read or write sessions may fail or be unable to proceed through the application's authentication flow.

### 5.2. JDBC

Spring Session can also store sessions in a relational database. This approach is useful when the organization already has a well-managed database infrastructure and wants to reuse the same operational platform. Instances access the session tables together, enabling them to read and update session state across multiple servers.

You must create the schema according to the guide for the Spring Session version in use, and manage indexes and expired session cleanup jobs. Storing sessions in the database can increase query load and contend for resources with business data. Monitor query latency, row counts, and the rate of expired data deletion.

| Criterion | Redis | JDBC |
|---|---|---|
| Common characteristics | Fast access, suited for short-lived session data | Uses existing relational database infrastructure |
| Operations | Requires managing memory, TTL, cluster, and recovery policies | Requires managing schema, indexes, queries, and cleanup |
| Load risks | Pressure on Redis memory and network | Increased read/write load on the database |
| Best fit | When low latency is prioritized and Redis infrastructure is available | When integrating with an existing JDBC platform is prioritized |

## 6. Example of Configuring Spring Session with Redis

The following example illustrates how to enable the Redis repository in a Spring Boot application using the Gradle Kotlin DSL. Use a Spring Session version compatible with your project's Spring Boot version; when the project uses Spring Boot dependency management, there is no need to manually pick an incompatible Spring Session version.

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
```

Servlet session configuration can be enabled via annotation:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class HttpSessionConfiguration {
}
```

In this example, the maximum inactive interval for a session is 30 minutes. Redis connection settings can be placed in `application.yml`:

```yaml
spring:
  data:
    redis:
      host: redis.internal
      port: 6379
      timeout: 2s
```

Hostname, port, authentication credentials, and TLS configuration must match the deployment environment. Passwords or access keys should be supplied by the environment's secrets management mechanism, not hardcoded in source code. For Spring Boot versions that support auto-configuring Spring Session, you can use the auto-configuration mechanism as documented for that version; choose one consistent configuration approach to avoid duplicate declarations.

Once configured, business code can continue using `HttpSession`:

```java
@GetMapping("/profile")
public String profile(HttpSession session) {
    Long userId = (Long) session.getAttribute("userId");
    if (userId == null) {
        return "redirect:/login";
    }
    return "profile";
}
```

The snippet above demonstrates reading a session attribute. When a request is handled by another instance, Spring Session uses the shared repository to retrieve the session with the same identifier. The application does not have to manually send full session data between instances.

## 7. Issues That Still Need Handling When Using a Shared Session Store

Spring Session removes dependence on each instance's local memory, but it does not make all distributed systems challenges disappear automatically.

### 7.1. The Session Store Becomes a Critical System Component

If Redis or the database becomes unreachable, operations that need to read or write sessions can fail. Configure appropriate timeouts and connection pools, and monitor connections, latency, capacity, and access errors. For systems requiring high availability, the session store needs proper redundancy and recovery plans.

Do not automatically let all requests proceed as if the user were unauthenticated when the session store fails. That behavior can lead to incorrect authorization decisions. The application should define a clear failure policy: reject requests that require a session, return an appropriate error, and record the incident for operations to investigate.

### 7.2. Data Types Stored in Sessions and Serialization

Session attributes are persisted across a storage boundary. Serializer configuration determines how data is converted into a storable and restorable format. If using Java serialization, data types must satisfy its requirements; if using JSON, structure and type names must stay stable according to the serializer configuration.

Store small, clear values with stable structures such as user IDs, cart IDs, or a simple DTO. Avoid storing large ORM entities directly, objects tied to open resources, or objects containing complex circular references. When deploying a new version, plan for the ability to read sessions previously written by the older version.

### 7.3. Concurrent Requests Can Update the Same Session

A browser can send multiple requests almost simultaneously, such as loading a page and calling an API to update notifications. Two requests can read the same session state and write back changes in different orders. Do not assume that all operations on `HttpSession` are locked like a single transaction across all instances.

Keep session data minimal and avoid using it to store business state that requires concurrent updates. For data requiring strong consistency, store it at the business layer and use transactions, locks, or atomic operations suited to that data store. When updating a session attribute, replace the value with a new object and call `setAttribute` explicitly rather than only mutating a mutable object deeply and expecting every repository configuration to detect the change.

### 7.4. Session Lifetime and Expired Data

Session lifetime must align with security and user experience requirements. An overly long TTL increases how long session data lingers; an overly short TTL can log users out mid-workflow. Check inactivity timeouts, maximum lifetimes if the application has such a policy, and behavior when a session expires.

Do not rely on session expiration or deletion events as the sole trigger for critical business logic. Events may arrive late or be disrupted when the data store or network encounters issues. Business tasks such as releasing resources or updating order statuses need their own dedicated mechanisms that are safe to run idempotently.

### 7.5. Cookies, Session IDs, and Security

A shared session store does not replace cookie protection and authentication safeguards. In HTTPS environments, session cookies should be configured with `Secure`, `HttpOnly`, and `SameSite` tailored to the application's navigation flows. Do not put sensitive data directly into cookies unless the application has an appropriate protection design. The Session ID must be kept confidential like a credential.

When integrating Spring Security, ensure proper filter ordering and session management policies. After authentication, the application must apply session fixation protection according to the security configuration; on logout, invalidate the session in the shared repository so other instances stop accepting that session as well.

## 8. Testing Multi-Instance Behavior

An important test is running at least two application instances pointing to the same Spring Session store. You can execute the following scenario:

1. Send a login request to instance A and keep the session cookie returned by the server.
2. Send a request to read account details to instance B with that exact cookie. B must read the corresponding login state.
3. Send a logout request to B.
4. Send an authenticated request to A with the old cookie. The request must be rejected or redirected to login according to application policy.
5. Restart A and send a request with a valid session to B to confirm the session does not depend on A's lifecycle.
6. Let the session expire according to TTL and verify that all instances treat that session as no longer valid.

Beyond the basic flow, test two requests updating the same session, connection failures to the data store, recovery of the data store after an outage, and the ability to read session data written by a previous application version. These tests help catch serialization errors, timeouts, concurrent update bugs, and inconsistent configurations across instances.

## 9. Design Principles for Deployment

- Use a shared session store when the application runs multiple instances and needs to preserve state as requests move between instances.
- Store only minimal data in the session. Use reference IDs to business data instead of putting entire carts, orders, or entities into the session.
- Choose Redis or JDBC based on workload characteristics, latency requirements, and your organization's operational capabilities.
- Configure TTL, serializer, cookies, and data store access permissions explicitly; synchronize configuration across all instances.
- Design the session store with monitoring, timeouts, connection security, and recovery plans.
- Test login, session reads, updates, logout, and expiration as requests pass across multiple instances.
- Do not use sessions as the system of record for business logic requiring transactions or complex concurrent updates.

In-memory sessions suit simple applications running on a single instance because they are easy to deploy and fast to access. When an application runs multiple instances, local session data creates dependencies on routing and individual process lifecycles. Spring Session combined with a shared data store lets instances observe the same session state, while introducing requirements around store operations, data management, and testing system consistency.
