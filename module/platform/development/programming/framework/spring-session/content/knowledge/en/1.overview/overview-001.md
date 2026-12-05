# What Is a Session and Why Does HTTP Need a State Retention Mechanism

## Lesson Objectives

After this lesson, you will be able to explain why web applications need to associate multiple HTTP requests with the same context; distinguish between HTTP, cookies, Session IDs, and session data; describe the lifecycle of a session; understand the role of Spring Session in multi-instance deployments; and recognize issues related to timeouts, concurrency, and security when storing session state.

## 1. The Problem: Each HTTP Request Is Processed Independently

HTTP operates on a request/response model. The browser sends a request, and the server processes it and returns a response. The next request is a brand-new exchange. By HTTP's design, the server does not automatically remember the contents of a previous request to apply to the next request.

Imagine a user opening an online store:

1. The user views a product page.
2. The user adds a product to the shopping cart.
3. The user opens the checkout page.
4. The user logs in.
5. The user confirms the order.

Each step typically generates a separate HTTP request. The request to view the cart does not inherently state which product was added in the previous step. Likewise, the checkout request does not inherently carry the entire context of the purchasing flow.

An application can still function without maintaining state across requests. For example, an exchange rate lookup endpoint can receive the complete currency codes in each request and return the result immediately. However, many web features need to connect requests into a continuous experience: shopping carts, multi-step workflows, language preferences, login state, or a partially filled form.

This is why applications need a mechanism to associate requests with the same context.

### What Does "Stateless HTTP" Mean?

"Stateless" here means that the HTTP protocol itself does not require the server to store a client's application state between requests. It does not mean that:

- The server is not allowed to store data.
- The browser is not allowed to send cookies.
- All requests must go through the same TCP connection.
- Web applications cannot have login or shopping carts.

Applications can build state mechanisms at the application layer. Cookies, sessions, tokens, and databases are common ways to achieve this.

Keeping a TCP connection open or using HTTP keep-alive does not replace a session either. A user can send multiple requests over different connections; proxies, browsers, or load balancers can open and close connections on their own. A network connection is not a stable user identity.

## 2. What Is a Session?

A session is a time-bounded context area that an application uses to associate multiple requests with the same usage visit of the application.

A session typically has three components:

| Component | Role |
|---|---|
| Session ID | A random, hard-to-guess identifier used to look up the right session |
| Session data | Application attributes that need to be retained across requests, such as a cart ID or workflow state |
| Session store | The component that stores and retrieves session data, such as server memory, Redis, or a relational database |

In the server-side session model, the browser typically holds only the Session ID in a cookie. The business data of the session is stored on the server side. When the next request arrives, the browser sends back the cookie; the application uses the Session ID to look up the corresponding session data.

Illustrative example:

- The browser holds a cookie with the value `SESSION=abc...`.
- The session store keeps a record corresponding to that ID.
- The record may contain `cartId`, `locale`, or information serving the current workflow.
- When the next request sends this cookie, the server finds the exact record and continues processing.

The cookie value in the example above is only an illustrative string. An actual Session ID must be generated using a secure random number generator and be sufficiently unpredictable.

### A Session Is Not Synonymous with a Logged-In Account

A session is the context of an application usage visit. A user can have a session before logging in, for example to store a temporary shopping cart. Authentication state indicates whether a user has been authenticated and what identity they hold.

An application can store authentication information in a session. Spring Security can also store `SecurityContext` via a session in a standard web configuration. However, session and authentication are two distinct concepts: a session can exist for an anonymous user, and an application can also be configured to authenticate using a mechanism that does not use an HTTP session.

### A Session ID Is a Lookup Key, Not Business Data

A Session ID should be an opaque value: the client only sends it back without needing to understand its internal contents. The application uses the ID to look up the session in the data store.

Names, emails, access permissions, or sensitive data should not be embedded directly into the Session ID. A guessable or stolen ID can allow someone else to take over the victim's session. Therefore, the ID must be sufficiently random, transmitted over HTTPS, and protected like a bearer credential.

## 3. Cookies Connect the Browser to the Session

A cookie is an HTTP mechanism that allows a server to instruct the browser to store a name/value pair and send it back in matching requests.

When a session needs to be created, the server typically returns a `Set-Cookie` header. The browser stores the cookie and then sends a `Cookie` header in subsequent requests that match the domain scope, path, and security conditions.

Abbreviated example:

~~~http
HTTP/1.1 200 OK
Set-Cookie: SESSION=opaque-session-id; Path=/; HttpOnly; Secure; SameSite=Lax
~~~

The subsequent request might contain:

~~~http
GET /cart HTTP/1.1
Host: shop.example
Cookie: SESSION=opaque-session-id
~~~

The cookie name depends on configuration. Traditional servlet containers typically use the name `JSESSIONID`; Spring Session typically uses its own cookie and allows configuring the name, attributes, and how the ID is resolved.

Cookies do not necessarily contain session data. In the server-side session model, the cookie primarily carries the Session ID; the data is stored in a server-side repository.

### Important Cookie Attributes

- `HttpOnly`: prevents browser-side JavaScript from reading the cookie via standard cookie APIs. This attribute reduces certain risks of cookie theft via XSS, though it does not eliminate XSS vulnerabilities.
- `Secure`: instructs the browser to send the cookie only over HTTPS connections. Production environments should use HTTPS and enable this attribute for session cookies.
- `SameSite`: controls cookie transmission in cross-site navigation or request contexts. `Lax` is often a balanced choice for many web applications; `Strict` is tighter; `None` allows sending in cross-site contexts and must be accompanied by `Secure` on modern browsers.
- `Path` and `Domain`: define the URL or host scope for which the browser sends the cookie.
- `Max-Age` or `Expires`: define how long the browser retains the cookie.

`HttpOnly`, `Secure`, or `SameSite` should not be treated as substitutes for all other security measures. For example, session cookies still need CSRF protection through appropriate configuration, CSRF tokens, or defense mechanisms suited to the application's architecture.

### Session Cookies and Server-Side Session Expiration Are Two Different Things

A cookie without `Expires` or `Max-Age` is commonly called a session cookie: the browser manages it according to the browser session lifecycle. However, that does not guarantee that the session data on the server still exists until the browser is closed.

The server may expire a session after 30 minutes of inactivity even though the cookie remains in the browser. Conversely, the browser may restore session cookies after a restart depending on the browser's session restore behavior.

Therefore, it is important to distinguish between:

- **Cookie lifetime**: how long the browser keeps and sends the cookie.
- **Session lifetime**: how long the store keeps the session data.
- **Max inactive interval**: the duration a session can go without being accessed before expiring, depending on how the repository implements it.

## 4. The Lifecycle of a Session

A typical lifecycle consists of the following steps.

### Step 1: The First Request Has No Session ID

The browser sends a request without a session cookie. The server can respond without creating a session if the endpoint does not need state. A session is usually created only when requested by the application or framework.

With the Servlet API:

- `request.getSession()` returns the current session or creates a new one if none exists.
- `request.getSession(false)` returns the current session if one exists, or `null` if none exists; this call does not create a new session.

This distinction is useful for endpoints that only want to check for an existing session without accidentally creating a new one.

### Step 2: The Server Creates the Session

When the application needs to store state, it creates a session. The repository allocates or records a Session ID, saves the attributes, and sets the expiration according to configuration.

The response typically sends the Session ID back to the browser via `Set-Cookie`.

### Step 3: Subsequent Requests Send Back the Cookie

The browser automatically sends the matching cookie. The session management component reads the Session ID, looks up the corresponding record in the repository, and attaches the session to the request processing context.

The application can read or update session attributes just as when working with `HttpSession`.

### Step 4: The Session Is Updated and Extended

When the application modifies attributes, the repository needs to save changes according to its mechanism. An access may refresh the expiration time or TTL, depending on the session store's policy and configuration.

You should not assume that every change is written to the data store immediately at the exact line calling `setAttribute`. Some modes may batch changes and write them when the request finishes.

### Step 5: The Session Expires or Is Invalidated

A session can end because:

- It exceeds the inactivity timeout.
- The user logs out and the application explicitly invalidates the session.
- An administrator or operational process deletes the session.
- The repository is configured to evict data according to its own policy.

Once a session has expired or been invalidated, the old Session ID can no longer be resolved to a valid session. A subsequent request can then create a new session if the application asks for one.

Overview diagram:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring App
    participant R as Session Repository

    B->>A: GET /cart (no session cookie)
    A->>R: Create session when requested by app
    R-->>A: Session ID and session data
    A-->>B: Response + Set-Cookie
    B->>A: GET /cart (sends Cookie)
    A->>R: Look up session by Session ID
    R-->>A: Session data
    A->>A: Process request with HttpSession
    A->>R: Save changes and update expiration
    A-->>B: Response
~~~

## 5. What Types of State Should an Application Keep?

Sessions are suitable for small data scoped to a single usage visit that needs to be accessed across multiple requests.

Some common cases:

| Use Case | Data That Can Be Stored in a Session |
|---|---|
| Anonymous shopping cart | Cart ID or temporary item identifiers |
| Multi-step workflow | Workflow ID, current step, validated temporary data |
| UI preferences | Language or display preferences for the current session |
| Web authentication | Security context or reference information for login state |
| One-time notifications | Flash messages to display after a redirect |

A session is not a long-term storage location for all user data. Completed orders, customer profiles, resource ownership, and financial data should reside in a business database with its own lifecycle and consistency rules. The session can hold IDs referencing those records.

A practical rule is to store in the session only the amount of data needed to continue the next request. Avoid storing large files, images, entire ORM entity graphs, or copies of business data that may change frequently. Large session payloads increase the cost of reading, writing, network transfer, and serialization.

## 6. What Part Does Spring Session Solve?

The Servlet API defines `HttpSession`, allowing applications to create, read, update, and invalidate sessions. With a default servlet configuration, sessions are usually managed by the servlet container. If the application runs on a single server, session data may reside in that process's memory.

Local storage has limitations when deploying multiple instances. Suppose a system has two instances:

- The first request is load-balanced to instance A. A creates a session in A's memory.
- The next request is routed to instance B.
- B does not have A's session record and therefore cannot restore the state.

Sticky sessions can be configured so the load balancer tries to route the same user back to the same instance. This reduces cases where requests switch servers, but it still ties the session to that instance; when an instance fails or load needs to be redistributed, the user experience can be disrupted.

Spring Session provides a session management layer that can replace the container's local storage with a shared repository. Applications continue working through the `HttpSession` API, while Spring Session manages Session ID resolution and reading/writing session data from the configured store.

Two common options:

- **Redis**: stores sessions in a shared key-value store. Redis supports TTL, making it well-suited for time-limited session data accessed by multiple instances.
- **JDBC**: stores sessions in a relational database. This approach is useful when the infrastructure already has a relational database and you want to manage sessions via database tables.

When all instances use the same repository, a request can arrive at instance A or B and still look up the shared session, provided the instances use compatible configurations and the repository is operational.

### Processing Flow with Spring Session

In a Servlet application, Spring Session integrates at the filter layer. The filter wraps the request/response so that the application's `HttpSession` calls are delegated to the Spring Session repository. As a result, controllers continue using the familiar Servlet API without having to write Redis or SQL code in every endpoint.

Overview flow:

1. The browser sends a cookie containing the Session ID.
2. Spring Session's filter resolves the ID.
3. The repository reads the session from Redis or JDBC.
4. The request is passed to the controller with the corresponding `HttpSession`.
5. When the request completes, changes are saved according to the repository's flush mode.
6. The store applies the TTL or expiration policy.

Spring Session does not automatically make the entire application stateless. The application still relies on session state; the difference is that the state can be stored where multiple instances can access it together.

## 7. Example of Using HttpSession in a Spring Application

The following controller illustrates how to store a small value across multiple requests. The goal is to clarify the session API; a real shopping cart should be managed with a proper domain model and data store.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CartSessionController {

    @PostMapping("/cart/items")
    public String addItem(HttpServletRequest request) {
        // Create a session if the current request does not have one yet.
        HttpSession session = request.getSession();

        Integer count = (Integer) session.getAttribute("cartCount");
        int nextCount = (count == null) ? 1 : count + 1;

        session.setAttribute("cartCount", nextCount);
        return "Items in session: " + nextCount;
    }

    @GetMapping("/cart/count")
    public int getCount(HttpServletRequest request) {
        // Do not create a new session just for reading.
        HttpSession session = request.getSession(false);

        if (session == null) {
            return 0;
        }

        Integer count = (Integer) session.getAttribute("cartCount");
        return (count == null) ? 0 : count;
    }
}
~~~

After the first `POST /cart/items` request, the application creates a session and returns a session cookie. When the browser calls `GET /cart/count`, the cookie is sent back, the session is found, and the `cartCount` value is read.

If the browser does not send the cookie, or the session has expired, the read endpoint returns `0`. This does not mean that cart data has been deleted from the business system; this example only stores an illustrative counter in the session.

### Centralized Storage Configuration

With Spring Boot, you can add the appropriate Spring Session module and configure the connection to Redis or JDBC. Here is an example of common dependencies for Redis in a Gradle project managed by Spring Boot's dependency management:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
~~~

Example connection and session timeout configuration:

~~~properties
spring.data.redis.host=localhost
spring.data.redis.port=6379
spring.session.timeout=30m
~~~

How the repository is specifically activated depends on the Spring Boot version and application configuration. With appropriate auto-configuration, Spring Boot can register Spring Session Redis when the required modules are present. Some Servlet configurations explicitly use `@EnableRedisHttpSession`. Choose one configuration approach compatible with your version and avoid registering two overlapping session configurations.

If choosing JDBC, the application uses the Spring Session JDBC module and configures an appropriate `DataSource`. You must create the Spring Session schema according to the guide for the version in use; do not assume column names or table structures across versions.

When using an external store, check how session attributes are serialized. If storing custom Java objects, the data types and serializer must be compatible across instances. Changing a class structure during a rolling update can prevent old instances from reading data written by new instances. Storing simple values or stable DTOs helps reduce risk.

## 8. Sessions in Multi-Instance Systems

A shared repository allows multiple instances to read and write sessions concurrently. This helps the application scale horizontally without forcing users back to the same server.

Example:

~~~text
                    +------------------+
Browser -----------> Load Balancer
  Cookie: SESSION   +--------+---------+
                             |
                  +----------+----------+
                  |                     |
             +----v----+           +----v----+
             | App A   |           | App B   |
             +----+----+           +----+----+
                  |                     |
                  +----------+----------+
                             |
                    +--------v---------+
                    | Redis / JDBC     |
                    | Shared Session   |
                    +------------------+
~~~

Both App A and App B look up the Session ID in the same repository. The first request can hit A, and the next request can hit B while still continuing the session.

However, a shared repository does not solve every distributed systems issue:

- Redis or the database becomes a critical operational dependency. If the store is unavailable, the application may be unable to read or write sessions.
- Network latency and serialize/deserialize operations affect request processing time.
- Concurrent requests may read the same stale state and overwrite each other's changes.
- Instances must align on cookie configuration, namespace, serializer, and timeout policies.
- When deploying a new version, you must account for the ability to read session data written by older versions.

The session repository should be monitored like an infrastructure component: track latency, error rates, capacity, session count, TTL, and connection health.

## 9. Concurrent Requests and Session Updates

A user might open multiple tabs or send multiple requests almost simultaneously. For example, two requests both read `cartCount = 2`, each increments it to `3`, and then both write it back. The final result may still be `3` instead of `4`. This is the lost update problem.

Storing sessions in Redis or JDBC does not automatically turn the application's read-modify-write sequence into an atomic transaction. How to handle this depends on business requirements:

- If the value can be recomputed, slight discrepancies are acceptable, or strict accuracy is not required, clearly define the desired consistency level.
- If the data requires accurate updates, store the business data in a data store that supports appropriate transactions or atomic operations.
- Avoid using a single session attribute as a high-contention counter.
- Avoid having multiple requests overwrite a large object in the session when they only update different parts of it.

Sessions are suited for holding navigation context or references to data. Operations that must guarantee business correctness should have their own synchronization and transaction mechanisms.

## 10. Expiration, Logout, and Lifecycle Management

A session needs an expiration time so stale data does not persist indefinitely. The inactivity timeout is commonly called the session timeout or max inactive interval. When there is no activity within the configured duration, the session expires and the repository can delete the corresponding data.

Logging out typically requires invalidating the current session. With the Servlet API:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

After invalidation, the application should not continue using the old session object. With Spring Security, use the framework-provided logout flow or configure it properly to clean up the `SecurityContext`, session, and related cookies.

When a user logs in, the application needs to protect against session fixation. An attacker may try to trick a victim into using a Session ID that the attacker already knows. After successful authentication, the session ID should be rotated or the session recreated according to the framework's protection mechanism. Spring Security has session fixation protection strategies; keep the appropriate configuration rather than handling it manually with ad-hoc code.

Invalidating the session on the server and deleting the cookie in the browser are two distinct actions. Deleting the cookie tells the browser to stop sending the old ID; invalidating ensures that the session ID no longer points to a valid session on the server. The logout flow should handle both aspects according to the application's configuration.

## 11. Security Principles When Using Sessions

A Session ID can allow whoever holds it to continue using the session. Therefore, the ID and session data must be protected throughout the entire lifecycle.

1. **Use HTTPS** for all flows involving session cookies and enable `Secure` in production environments.
2. **Enable `HttpOnly`** for session cookies so JavaScript cannot read the cookie via standard APIs.
3. **Choose an appropriate `SameSite`** setting and implement CSRF protection for state-changing operations.
4. **Use a sufficiently random, unpredictable Session ID**; never generate IDs using timestamps, sequential numbers, or user information.
5. **Rotate the ID after authentication or privilege changes** using session fixation protection mechanisms.
6. **Invalidate the session on logout** and apply timeouts appropriate to the application's sensitivity level.
7. **Do not log Session IDs in public logs**, URLs, error messages, or analytics data accessible to multiple people.
8. **Minimize sensitive data stored in the session**; store only necessary information and enforce access policies on the data store.
9. **Check authorization on the server side on every request**. Having a valid session does not mean the user is authorized to access every resource.
10. **Monitor for anomalous access**, such as the same session appearing from multiple locations or devices inconsistent with normal usage patterns.

Session IDs in URLs are especially prone to exposure via browser history, server logs, screenshots, and referrer headers. For modern web applications, cookies are usually the more suitable choice.

## 12. When to Use Sessions and When Not To

Sessions are not a mandatory choice for every API.

| Need | Typically Suitable Approach |
|---|---|
| Web app needing an anonymous cart, wizard, or UI state | Server-side session |
| Multiple instances needing shared session state | Spring Session with Redis or JDBC |
| Stateless API where each request carries independent credentials | Token or appropriate stateless authentication mechanism |
| Business data requiring long-term persistence and transactions | Business database |
| Data that can be recomputed and is not tied to a user session | Cache or appropriate computation mechanism |

Tokens such as JWTs can carry claims that the server verifies without looking up a session on every request. However, self-contained tokens are generally harder to revoke immediately before expiration without adding extra verification mechanisms or revocation lists. Tokens also need to be protected during storage and transmission.

Using cookie-based sessions can still be suitable for traditional web apps, even when frontend and backend are separated. The important consideration is that cookies are sent automatically, so CSRF, CORS, and SameSite policies must be handled properly for the deployment model.

The decision should be based on requirements: how fast sessions need to be revoked, whether server-side state is needed, number of instances, client types, authentication approach, and operational capability for the storage backend.

## 13. Common Misconceptions

**"HTTP is stateless, so applications cannot remember users."**  
HTTP does not automatically retain application state between requests, but applications can link requests using cookies, sessions, tokens, or other data.

**"A session is a cookie."**  
A cookie is the medium the browser uses to store and send information. In the server-side session model, the cookie usually contains only the Session ID; the session data resides on the server or in the repository.

**"Sessions are only for logged-in users."**  
A session can be created before login to hold a shopping cart, UI preferences, or a temporary workflow.

**"Closing the browser immediately deletes the session on the server."**  
Not necessarily. Server-side sessions are typically cleaned up according to timeout or repository policies. Browser-side cookies and session data have separate lifecycles.

**"Using Redis makes all session updates safe under concurrency."**  
Redis enables sharing state, but it does not automatically make the application's read-modify-write sequence an atomic operation.

**"Using Spring Session makes the application stateless."**  
The application still maintains session state. Spring Session changes how sessions are managed and stored so multiple instances can share them.

## 14. Self-Check

1. Why do two consecutive HTTP requests not automatically share application data?
2. What is the role of a Session ID? Why should personal information not be embedded in the ID?
3. Does a session cookie expiring when the browser closes mean that the session data in Redis is deleted immediately?
4. How does `getSession()` differ from `getSession(false)`?
5. Why can storing sessions in the memory of a single instance cause state loss when a request is routed to another instance?
6. What problem does Spring Session help solve when using Redis or JDBC?
7. Why is a valid session still not sufficient to conclude that a user is authorized to access a resource?
8. What error can occur when two concurrent requests update the same session attribute?

### Suggested Answers

1. HTTP processes individual request/response exchanges and does not specify that the server automatically retains application context across requests.
2. A Session ID helps locate the exact session record. The ID must be unpredictable and must not reveal business data or personal information.
3. No. Browser-side cookies and server-side session TTLs are managed separately.
4. `getSession()` creates a session if one does not exist; `getSession(false)` only returns the existing session or `null`.
5. Another instance does not have the session copy residing in the local memory of the first instance.
6. Spring Session provides a mechanism to store and retrieve `HttpSession` through a shared repository.
7. Session authentication and resource authorization are two separate steps; the application must still enforce permission checks on the server side.
8. A lost update can occur when both requests read the same stale value and overwrite each other's results.

## Conclusion

HTTP provides a way to exchange requests and responses, but it does not automatically maintain application state across requests. Sessions add a time-bounded context so applications can connect multiple requests into a continuous user visit. The browser typically sends the Session ID via a cookie, while session data is stored on the server side.

In a Spring application, `HttpSession` provides a familiar API for working with sessions. Spring Session allows offloading storage to a repository such as Redis or JDBC, enabling multiple instances to access the same session state. For this mechanism to work securely and reliably, you need to manage timeouts, logout, cookies, Session ID security, stored data, and concurrent updates.
