# Spring Session and Sharing Sessions Across Multiple Applications

## Objectives and Scope

Within the **Spring Data Redis** chapter, this lesson covers using Redis as an HTTP session store with Spring Session, and evaluates the conditions required for sessions to work across multiple instances or multiple Java applications.

After this lesson, you will be able to:

- Trace the path from a browser cookie to the session repository in Redis.
- Configure a Servlet application so instances share sessions cleanly.
- Distinguish sharing a session store, sharing cookies, and sharing login state.
- Design namespaces, attribute contracts, and compatible serializers.
- Explain timeouts, TTLs, save modes, flush modes, and concurrent request races.
- Verify logout, rolling deployments, and Redis failures with a concrete test plan.

Examples use **Spring Boot 3.5.x, Spring Session 3.5.x, Spring Data Redis 3.5.x, and Java 17 or later** as the API baseline. This defines an illustrative scope rather than a claim about the latest releases. Code examples target Servlet applications with `HttpSession`; WebFlux applications use `WebSession` and reactive repositories—do not copy Servlet configuration directly onto WebFlux.

## 1. Sessions Are No Longer Bound to One JVM's Memory

### 1.1. The Problem with Local Session Storage

Suppose requests pass through a load balancer across two instances, A and B:

```text
request 1 -> A: creates session, stores theme=dark in A's RAM
request 2 -> B: presents cookie, but B's RAM lacks that session
```

Sticky sessions reduce instance hopping under normal conditions. However, they do not replicate data to B when A stops, nor do they preserve sessions during traffic shifts, deployments, or node failures.

With Spring Session, a repository stores session state outside the JVM. In a Redis setup, Spring Session's filter replaces the `HttpSession` implementation seen by application code, avoiding manual `GET`/`SET` session boilerplate in every service. See [Spring Session with Spring Boot](https://docs.spring.io/spring-session/reference/3.5/guides/boot-redis.html).

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant A as Instance A
    participant R as Redis session repository
    participant B as Instance B
    Browser->>A: Request without session cookie
    A->>R: Save session and attributes
    A-->>Browser: Set-Cookie containing session identifier
    Browser->>B: Request carrying the same cookie
    B->>R: Look up session by identifier
    R-->>B: Session data
    B-->>Browser: Response using the shared session state
```

Cookies typically carry a session identifier, not serialized Java objects. Base64 or cookie formatting is not encryption. Redis holds session data via the repository; getting the browser to send the right cookie and having the application read the right store are two separate requirements.

### 1.2. Spring Session Does Not Authenticate Users by Itself

Storing `theme=dark` stores a preference; it does not prove a user is authenticated. Spring Security manages authentication and the `SecurityContext` separately; Spring Session can supply the backing store for that flow.

If writing custom login filters or controllers, follow proper `SecurityContext` persistence and session strategies. Simply setting a `userId` attribute and trusting it across applications is a separate authentication design that must be thoroughly vetted. See [Spring Security session management 6.5](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/session-management.html).

## 2. Three Sharing Scopes to Separate Clearly

| Scope | Characteristics | Coupling to Manage |
|---|---|---|
| Multiple instances of one app | Same functionality, usually compatible schemas/versions | Routing, shared store, rollouts, and concurrency |
| Multiple apps sharing one session | Read/write a shared attribute set and possibly share auth state | Cookies, serializers, classes, namespace, timeouts, trust boundaries |
| Single sign-on across apps | Users authenticate through a common identity provider | Auth protocols, per-app sessions, logout, and authorization |

The first case is the standard use case for distributed sessions. The second demands tighter contracts: one application can mutate state that another application relies on for decisions.

If the actual requirement is SSO across independent applications, evaluate identity protocols such as OpenID Connect rather than forcing apps to share raw session objects. Each application can keep its own session while users authenticate via a central identity provider. This is an architectural choice—not a feature unlocked merely by adding Redis; see [Spring Security OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/login/core.html).

Never share sessions across `dev`, `staging`, and `production` simply because they can reach the same Redis cluster. Namespaces and credentials must reflect strict sharing boundaries.

## 3. Starting with Spring Boot

### 3.1. Dependencies

In a project using the Boot 3.5.x parent or BOM:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-data-redis</artifactId>
    </dependency>
</dependencies>
```

Keep versions aligned via Boot's BOM. Do not mix Spring Session, Spring Data, and driver versions from mismatched generations.

Boot includes auto-configuration for Spring Session. In a matching Servlet app, you do not need `@EnableRedisHttpSession` just to duplicate auto-configuration. If you intentionally use manual configuration annotations, auto-configuration may back off; make sure you know which configuration takes effect. See [Spring Boot Spring Session 3.5](https://docs.spring.io/spring-boot/3.5/reference/web/spring-session.html).

### 3.2. Local Configuration for Two Instances

```yaml
spring:
  application:
    name: session-demo
  data:
    redis:
      host: 127.0.0.1
      port: 6379
      database: 0
      connect-timeout: 500ms
      timeout: 1s
  session:
    timeout: 30m
    redis:
      namespace: learning:session-demo:v1
      repository-type: default
      flush-mode: on-save
      save-mode: on-set-attribute

server:
  port: ${APP_PORT:8080}

app:
  instance: ${APP_INSTANCE:A}
```

Both instances share the same endpoint/database, namespace, and session contract; only ports and instance labels differ. Connection and command timeouts here are illustrative, not universal production limits.

`spring.session.timeout` sets the session duration in Boot. If omitted, Servlet setups fall back to `server.servlet.session.timeout` as documented. Avoid letting applications silently apply differing policies to the same shared session. Repository, namespace, flush, and save properties are listed in [Boot properties 3.5](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

Production Redis setups require TLS, ACLs, credentials, and proper topology. Because a session store sits on the request critical path, define clear resource budgets and recovery objectives.

## 4. Example Sharing a Preference Between A and B

This example stores only a theme string. It implements neither login nor authorization and never exposes the session ID in the response body.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import java.util.Map;
import java.util.Set;

@RestController
@RequestMapping("/session-demo")
public class SessionDemoController {
    private static final String THEME = "demo.ui.theme";
    private final String instance;

    public SessionDemoController(@Value("${app.instance:A}") String instance) {
        this.instance = instance;
    }

    @PostMapping("/theme")
    public Map<String, Object> setTheme(
            HttpServletRequest request,
            @RequestParam String theme) {
        if (!Set.of("light", "dark").contains(theme)) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Unsupported theme");
        }
        HttpSession session = request.getSession(true);
        session.setAttribute(THEME, theme);
        return Map.of("instance", instance, "theme", theme);
    }

    @GetMapping
    public Map<String, Object> read(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return Map.of("instance", instance, "present", false);
        }
        Object stored = session.getAttribute(THEME);
        String theme = stored instanceof String text ? text : "light";
        return Map.of("instance", instance, "present", true, "theme", theme);
    }

    @PostMapping("/invalidate")
    public Map<String, Object> invalidate(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
        return Map.of("instance", instance, "invalidated", true);
    }
}
```

`getSession(false)` avoids creating a new session during a read or invalidation request when none exists. Avoid eagerly creating `HttpSession`s on health or public endpoints unless needed, as that floods Redis with useless sessions and cookies.

When Spring Security is active, POST endpoints must follow configured authentication and CSRF rules. Never disable CSRF just to make a demo work; see [CSRF protection 6.5](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html).

### Sequential Verification Steps

1. Start A on port 8080 and B on port 8081 with the same Redis/namespace and distinct instance labels.
2. Using one browser profile or shared cookie jar, POST theme `dark` to A and wait for the response.
3. Send GET to B. Expect `instance=B`, `present=true`, `theme=dark`.
4. Stop A and read again from B. The saved session should still work as long as Redis retains valid data.
5. Invalidate at B, then read from A once A restarts. Assuming no concurrent in-flight requests, the old session is gone.

These steps use the same browser identity. Opening a fresh incognito window lacks the existing cookie and therefore does not test whether B can read A's session.

Cookies are not isolated by port the way server sockets are. During localhost testing, two apps on different ports can receive the same host/path cookie; avoid accidental collisions with other local demos. Cookie domain, path, and port rules are defined in [RFC 6265](https://www.rfc-editor.org/rfc/rfc6265.html).

## 5. Cookies and Namespaces Are Two Independent Gates

### 5.1. Common Matrix

| Cookie Sent to B? | B Uses Same Store/Namespace? | Possible Outcome |
|---|---|---|
| No | Yes | B lacks the old session ID; may create a new session |
| Yes | No | B receives the ID but cannot find it in its store |
| Yes | Yes | Sharing can succeed, subject to data and permission compatibility |
| Unintended cookie name collision | Different namespaces | Apps continuously overwrite each other's cookies, dropping user sessions |

Sharing a Redis instance does not make apps share sessions automatically. Sharing a cookie name is not enough either. Both layers must be configured consistently with your sharing or isolation intent.

### 5.2. Customizing Cookies When Needed

If two apps sit under different context paths on the same host and intentionally share sessions, a shared cookie path may be required:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration(proxyBeanMethods = false)
public class SessionCookieConfig {
    @Bean
    public CookieSerializer cookieSerializer() {
        DefaultCookieSerializer cookie = new DefaultCookieSerializer();
        cookie.setCookieName("LEARNING_SESSION");
        cookie.setCookiePath("/");
        cookie.setUseHttpOnlyCookie(true);
        cookie.setSameSite("Lax");
        return cookie;
    }
}
```

Omitting `Domain` keeps the cookie host-scoped. Over real HTTPS, enable `Secure` properly and ensure the app detects HTTPS via trusted reverse-proxy headers. When defining a custom `CookieSerializer` bean, verify the effective options directly on that bean rather than assuming Boot properties still override it.

Spring Session supports customization via `CookieSerializer`, defaulting to cookie name `SESSION` and the context path. See [Custom Cookie guide](https://docs.spring.io/spring-session/reference/3.5/guides/java-custom-cookie.html) and [DefaultCookieSerializer API](https://docs.spring.io/spring-session/docs/3.5.0/api/org/springframework/session/web/http/DefaultCookieSerializer.html).

### 5.3. Sharing Across Subdomains Is Not Sharing Across All Domains

If A and B reside on subdomains within the same trust boundary, a shared parent `Domain` can be configured deliberately. Never set an overly broad domain merely for convenience, because every app under that cookie scope joins a wider security boundary.

You cannot use a cookie `Domain` to span two unrelated domains. CORS likewise does not expand cookie domain rules. For cross-origin requests, check credential flags, `SameSite`, `Secure`, and browser policies; "having a shared Redis" cannot fix a cookie the browser refuses to send.

Never log or expose full session IDs to debug routing. If correlation is needed, use a dedicated trace ID or policy-approved masked/hashed value—never turn logs into a store of live session credentials.

## 6. Namespaces and Attribute Contracts Across Applications

### 6.1. Isolate by Default, Share Intentionally

Set explicit namespaces:

```text
prod:shop:session:v1
prod:admin:session:v1
staging:shop:session:v1
```

If `shop` and `portal` truly share a session, they need the same target namespace, compatible repositories, and the same logical Redis data set. Namespaces are only a naming convention, not automatic ACLs. Enforce Redis permissions matching what each app may read or write.

Any app accessing a shared session store can alter sessions read by peer apps. Never allow a lower-trust app to write into the authentication/session space of a higher-security app solely because they belong to the same organization.

### 6.2. Define Names, Types, and Ownership

A minimal attribute contract might look like:

| Attribute | Type | Who Updates? | Rules |
|---|---|---|---|
| `common.ui.locale` | String | Authorized apps | Value must belong to supported locales |
| `common.ui.theme` | String | Authorized apps | `light` or `dark` |
| `shop.flow.checkoutId` | String | Shop | Holds ID only; primary state lives in business store |
| `portal.navigation.lastPage` | String | Portal | Never used for authorization decisions |

These are design examples, not attributes generated by Spring. Prefixing prevents two apps from both writing `user` or `state` with conflicting meanings.

Keep sessions small: IDs, preferences, and essential navigation state. Never store JPA entities with lazy associations, connections, request objects, large files, or an entire shopping cart as the sole source of business data. Large session objects inflate serialization, network, memory, and rollout costs.

### 6.3. Timeouts Must Share Business Meaning

A shared session can be touched by both A and B. Activity on B refreshes the idle timeout for the shared session, keeping A's session alive as well.

If two apps require different inactivity limits, align on one policy or separate their sessions. Beyond idle timeout, an absolute maximum session lifetime since login requires its own enforcement mechanism. Never confuse "30 minutes of inactivity" with "always expires 30 minutes after login."

## 7. Serialization and Rolling Deployments

### 7.1. Shared Storage Becomes a Binary Contract

Spring Session Redis defaults to Java serialization for attributes. When multiple apps share class names with differing versions, or one app lacks a class, reading the session can fail. See [Session serialization configuration](https://docs.spring.io/spring-session/reference/3.5/configuration/redis.html).

Implementing `Serializable` does not guarantee cross-version compatibility across schema changes. A fixed `serialVersionUID` also does not ensure old and new fields preserve identical semantics. Test bidirectional compatibility:

```text
old version A writes session
new version B reads and updates session
old version A reads data just written by B
```

Verify both directions during rolling rollout overlap, not merely "the new version can read sessions it created itself."

### 7.2. Switching to JSON Is a Migration

Spring Session allows supplying a `RedisSerializer<Object>` bean named exactly `springSessionDefaultRedisSerializer`. A serializer on an unrelated business `RedisTemplate` does not govern Spring Session automatically.

JSON improves observability and explicit contracts, yet still requires deciding object types, schema versioning, and safe deserialization. Never enable unrestricted polymorphic subtype deserialization from untrusted data as a shortcut past polymorphism errors.

If persisting Spring Security contexts or custom principals, include compatible Jackson modules/mixins matching your Security library version. A plain JSON serializer for String preferences will not automatically handle every authentication object.

### 7.3. Migration Options

| Option | Trade-offs |
|---|---|
| Keep format, make only compatible changes | Requires strict class/schema contracts and bidirectional tests |
| Read both old and new, write target format | Higher complexity; must distinguish formats accurately during transition |
| Planned namespace/cookie cutover | Can force users to start new sessions or re-authenticate |
| Split sessions across apps | Reduces object coupling; requires an identity mechanism if SSO is needed |

Never swap serializers in production expecting existing sessions to convert themselves. Define policies for active sessions, rollback safety, and user impact if re-login occurs.

## 8. Choosing Default vs. Indexed Repositories

### 8.1. Two Repositories Serve Different Needs

| Repository | Primary Purpose |
|---|---|
| `RedisSessionRepository` | Stores and looks up sessions by ID; does not publish session events in this API |
| `RedisIndexedSessionRepository` | Adds lookup by index/principal and corresponding session lifecycle events |

API references: [RedisSessionRepository](https://docs.spring.io/spring-session/docs/3.5.0/api/org/springframework/session/data/redis/RedisSessionRepository.html) and [RedisIndexedSessionRepository](https://docs.spring.io/spring-session/docs/3.5.0/api/org/springframework/session/data/redis/RedisIndexedSessionRepository.html).

In Boot 3.5, select `spring.session.redis.repository-type=indexed` when features require it. Do not enable `indexed` just because it sounds more complete: it adds extra data structures and management overhead.

If a feature needs to list or revoke sessions by principal, verify which repository bean is actually created and how principal names are extracted. Never assume having `HttpSession` in Redis automatically provides "list and log out all user sessions."

### 8.2. Expiration Events Are Not Durable Business Queues

Indexed repositories rely on expiration/event mechanisms. Redis keyspace notifications follow Pub/Sub semantics, and expiration event timing is not a precise business job scheduler. See [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/).

Never use "session expired event" as the sole trigger for refunds, order cancellations, or durable resource reclamation. Those workflows require authoritative state and dedicated recovery paths.

In managed Redis environments, `CONFIG` commands and notification settings may be restricted. Align repository requirements with infrastructure capabilities; never ignore startup configuration errors assuming events still fire.

### 8.3. Verify Indexes and Events Under Redis Cluster per Version

Spring Session 3.5 documentation notes a limitation when using the indexed repository with Redis Cluster: event subscriptions on one node may not receive notifications from other nodes, leaving some index cleanup incomplete.

Verify session lookup, cleanup, and events against your real topology. Limitations are documented in [Redis repository configuration 3.5](https://docs.spring.io/spring-session/reference/3.5/configuration/redis.html).

## 9. Physical Key TTL Differs from Logical Session Validity

### 9.1. Idle Timeout Is an Application-Level Check

A session tracks creation time, last accessed time, and max inactive interval. The repository uses these alongside Redis TTLs to determine whether a session remains valid.

With the indexed repository, certain backing keys may outlive the logical expiration window to support expiration event processing. Seeing a hash key still present in Redis does not prove `findById` treats the session as valid. Structure and TTL details depend on repository type and version; see [Spring Session expiration API](https://docs.spring.io/spring-session/reference/3.5/api.html).

Never write business logic assuming "every session key must have a TTL of exactly 1,800 seconds." Never manually edit TTLs or delete partial internal keys to extend or shorten sessions; let repository APIs and session policies manage internal keys.

### 9.2. Cookie Lifetime and Session Lifetime Are Not One Clock

If a browser still sends a cookie after the server session expired, that ID cannot revive old data. Conversely, deleting a cookie in one browser does not immediately purge server-side session data if other copies or in-flight requests exist.

Server idle timeout, cookie `Max-Age`, and login policies have distinct goals. Design them together, especially for "remember me" or hard absolute session limits.

### 9.3. Eviction and Persistence Failures

When Redis runs low on memory, eviction policies can drop keys; losing a session to eviction differs from normal business expiration. Under `noeviction`, writes can be rejected when memory fills. See [Redis eviction](https://redis.io/docs/latest/develop/reference/eviction/).

Persistence and replication settings determine what happens on Redis restart or failover. Requiring "users stay logged in if one app instance dies" differs from "no sessions lost if the entire Redis store loses data." Test against each committed failure model.

## 10. Flush Mode, Save Mode, and Concurrent Updates

### 10.1. Two Settings Answer Two Different Questions

| Setting | Question |
|---|---|
| Flush mode | When are changes written to the repository? |
| Save mode | Which attributes are tracked for persistence? |

`ON_SAVE` writes when save runs via repository/filter lifecycle; `IMMEDIATE` writes changes as early as supported. Neither acts as a request-wide transaction flag. See [FlushMode](https://docs.spring.io/spring-session/docs/3.5.0/api/org/springframework/session/FlushMode.html).

`ON_SET_ATTRIBUTE` tracks changes made through calls like `setAttribute`; `ON_GET_ATTRIBUTE` also saves attributes that were read; `ALWAYS` writes all attributes per save-mode semantics. See [SaveMode](https://docs.spring.io/spring-session/docs/3.5.0/api/org/springframework/session/SaveMode.html).

### 10.2. Mutable Objects Must Be Updated Explicitly

A common trap:

```java
Preferences preferences = session.getAttribute("common.preferences");
preferences.setTheme("dark");
// Forgot to call session.setAttribute(...).
```

Under attribute-set tracking, never assume deep mutations inside mutable objects are detected automatically like JPA dirty checking. Store small immutable objects or explicitly call `setAttribute` per save-mode contract:

```java
session.setAttribute("common.ui.theme", "dark");
```

Switching to `ALWAYS` writes more frequently, yet still does not prevent lost updates across concurrent requests.

### 10.3. Sharing Sessions Does Not Lock Concurrent Requests from the Same User

```text
A reads session counter = 5
B reads session counter = 5
A saves counter = 6
B saves counter = 6
```

Two increments yield 6. `synchronized(session)` inside one JVM cannot coordinate across separate JVMs. Immediate flushing does not make read–compute–write atomic either.

Never store balances, inventory, transaction counters, or critical invariants as session objects expecting distributed sessions to protect them. Keep business state in stores with version checks, atomic operations, or proper transactions; store only required identifiers in sessions.

### 10.4. Logout vs. In-Flight Requests

One request may load a session right before another request invalidates it. Work already started does not automatically abort simply because the session disappeared from the repository. Beyond repository overwrites, earlier requests may already have triggered external side effects.

When sensitive actions require strict revocation, validate authorization/state at the moment of execution—such as checking an auth version or account status from an authoritative store. Never rely solely on deleting cookies or firing a logout event to halt concurrent requests.

## 11. Sharing Logins Requires a Shared Security Contract

If two applications reconstruct the same security context, they must stay compatible across principal types, authorities, serializers, and authentication policies. Each application must still enforce authorization for its own resources.

Decisions to lock down include:

- Who is allowed to create or modify shared authentication state?
- How do password changes or permission revocations affect active sessions?
- What session fixation strategy rotates session IDs upon authentication changes?
- Does logout in one app end the global session or only that app's local state?
- How do apps handle CSRF tokens and shared security attributes?
- When an older app cannot deserialize a newer session, does policy force re-login?

Spring Security provides built-in session fixation protection and security context persistence; follow the flows for your deployed version. Never assign predictable session IDs derived from user IDs just "to make sharing easy." See [Spring Security Session Management](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/session-management.html).

Permission to read another app's session does not mean an app can blindly trust arbitrary custom attributes for access control. Sharing state means sharing a trust boundary; review that architecture before shipping.

## 12. Operations and Verification

### 12.1. Signals to Monitor

| Signal | Potential Issue Detected |
|---|---|
| Session creation rate and active session count | Endpoints accidentally creating sessions or bot traffic |
| Attribute/session payload size | Oversized objects inflating serialization and RAM |
| Session read/save latency | Redis, network, or application overload |
| Deserialization errors | Incompatible rollout, missing classes, or corrupted payloads |
| Session misses and unexpected re-logins | Cookie, namespace, expiration, eviction, or failover issues |
| Index/event cleanup errors | Misconfigured repository, topology, or notifications |
| Client queues and connection usage | Resource exhaustion or Redis disruptions |

Use aggregated metrics rather than attaching full session IDs as high-cardinality metric labels. Per-session labels explode metric cardinality and leak sensitive session identifiers into observability systems.

Define an explicit policy when Redis is unavailable. Never silently fall back to local JVM RAM sessions if the system promises shared sessions, as that fragments user state inconsistently. For authenticated requests, distinguish dependency unavailability from proof that a user lacks authorization.

### 12.2. Verification Matrix

| Case | What to Confirm |
|---|---|
| A creates session, B reads after response | Identical data when cookie, store, and namespace align |
| B uses a different namespace | Does not read A's data; cookies do not overwrite into a session-loss loop |
| Mismatched cookie path/domain | Diagnose in browser tools before blaming Redis |
| Stop instance A | Instance B continues using persisted session state |
| Two concurrent requests update the same attribute | Conflict behavior matches contract without assuming transactions |
| Session passes idle timeout | API rejects expired sessions even if physical keys linger temporarily |
| Invalidate alongside concurrent requests | Logout scope understood; sensitive actions remain protected |
| Old A / new B running together | Bidirectional deserialization and attribute semantics hold |
| Redis failover or simulated data loss | Behavior meets recovery and re-login objectives |
| Serializer/namespace change | Tested migration and rollback path |

Perform infrastructure fault tests only in authorized environments. Never delete session keys or modify `CONFIG` on production Redis just for a quick check.

### 12.3. Design Exercise

Using the A/B example, draft a sharing contract for two hypothetical apps, `shop` and `portal`:

```text
Goal: sharing preferences, sharing authentication, or SSO with separate sessions?
Cookie: name, host/domain, path, Secure, HttpOnly, SameSite.
Redis: factory/topology, namespace, credentials, and ACLs.
Repository: default or indexed, and which indexes/events are needed?
Data: attributes, types, schemas, owners, and size caps.
Lifetimes: idle timeout, cookie lifetime, and absolute max if any.
Concurrency: which attributes tolerate overwrites, and what moves to business stores?
Rollout: how old/new versions and serializers stay compatible?
Logout: scope, in-flight requests, and permission revocation.
Failures: Redis unavailable, failover, eviction, and recovery path.
```

The output should prove that requests routed to another instance use sessions strictly according to policy, while apps share only the state they can safely co-manage. Redis supplies the shared backing store; cookies, schemas, lifecycles, and trust boundaries determine whether sharing actually works reliably.
