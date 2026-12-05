# Inspecting Actual Beans and Verifying That Sessions Are Stored in the Right Place

Declaring dependencies or setting properties in `application.yml` is not enough to prove an application is using the expected session store. An application may include both Redis and JDBC starters, run with multiple profiles, rely on Spring Boot auto-configuration, or define custom application beans. What you need to verify is **which repository is actually created in the ApplicationContext, whether the session filter participates in requests, and whether data from a real HTTP session appears in the intended store**.

This lesson walks through inspecting Spring Session beans at application startup, checking auto-configuration conditions, inspecting the Servlet filter, creating a test session via HTTP, and verifying the data in Redis/JDBC. The workflow also shows how to detect when an application falls back to `MapSessionRepository`, when configuration is overridden by a profile, or when a session is not saved because the request has not finished.

## 1. Distinguish Declared Configuration from Runtime State

Spring Boot can create a repository based on dependencies, configuration properties, application type, and existing beans. For example, having the Spring Session Redis dependency does not by itself prove the Redis repository is active: an application-declared repository bean might prevent the corresponding auto-configuration from running, or the active profile might supply a different setting.

Layers to distinguish:

| Component | Role | What to Verify |
| --- | --- | --- |
| Dependency | Brings implementation and auto-configuration onto the classpath | Are the right starter and compatible version present? |
| `SessionRepository` | Reads, saves, finds, and deletes sessions | Which implementation class is the runtime bean? |
| `SessionRepositoryFilter` | Connects the Servlet API to the repository | Is the filter registered in the Servlet container and invoked on requests? |
| `CookieSerializer` | Reads and writes the cookie carrying the session ID | Are the name, domain, path, and security attributes correct? |
| Data store | Stores the actual session | Does the corresponding Redis key or JDBC row appear after the request? |

The verification flow should move from the ApplicationContext to the HTTP request and then to the data store. Each step answers a different question: the bean shows which implementation the application selected; the filter shows whether requests pass through Spring Session; the cookie shows whether the browser returns the right identifier; the data in the store shows whether the session was persisted where intended.

```mermaid
flowchart TD
    A[Dependencies and profile config] --> B[ApplicationContext]
    B --> C{Runtime SessionRepository}
    C -->|Map| M[Stored only in JVM heap]
    C -->|Redis| R[Redis repository]
    C -->|JDBC| J[JDBC repository]
    B --> F[SessionRepositoryFilter registered?]
    F --> H[Send request to create session]
    H --> K[Inspect Set-Cookie and follow-up request]
    K --> V[Verify key or row in store]
```

Do not draw conclusions from a single signal. For instance, seeing a key in Redis does not prove the current request used that key; the key might belong to another application or an older session. Conversely, seeing a Redis repository bean does not prove responses save changes if the filter is misregistered or the request fails before completing.

## 2. Inspect `SessionRepository` in the ApplicationContext

The most direct approach is querying the Spring container for beans of type `SessionRepository`. You can add a temporary `ApplicationRunner` under a diagnostic profile to log bean names and runtime classes:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.session.SessionRepository;

@Configuration
@Profile("session-diagnostics")
public class SessionBeanDiagnostics {

    private static final Logger log =
            LoggerFactory.getLogger(SessionBeanDiagnostics.class);

    @Bean
    ApplicationRunner logSessionRepository(
            ConfigurableApplicationContext context) {
        return args -> {
            String[] names = context.getBeanNamesForType(SessionRepository.class);

            if (names.length == 0) {
                log.warn("No SessionRepository bean found");
                return;
            }

            for (String name : names) {
                Class<?> type = context.getType(name);
                log.info("SessionRepository bean={} implementation={}",
                        name, type == null ? "unknown" : type.getName());
            }
        };
    }
}
```

This example logs only the bean name and class name—never session IDs, cookies, Redis credentials, or session attributes. Once the implementation is identified, compare it against your configuration target:

- If the runtime class is `MapSessionRepository`, sessions live in an in-memory map on the JVM heap. Adding the Redis dependency yet still getting this class usually signals that Redis configuration was not activated or another bean replaced the default choice.
- If the runtime class belongs to the Redis repository family, check the connection factory, namespace, and connectivity to the right Redis database/cluster next.
- If the runtime class belongs to the JDBC repository family, check the `DataSource`, schema, and actual database next.

The exact class name may vary by Spring Session version and chosen repository type—for example, a repository supporting principal/index lookups versus a simpler implementation. Record the actual class name from the running process instead of guessing from dependency names.

If multiple `SessionRepository` beans exist, check which bean is wired into the filter. Some configurations may fail to resolve a unique bean; others may rely on `@Primary` or custom wiring. A list of beans alone does not show which bean handles requests. Inspect the filter configuration and run an end-to-end request test.

Place the diagnostic class under a dedicated profile, such as `session-diagnostics`, and enable it only in development or testing environments. You do not need to keep this runner active in production once investigation is complete.

## 3. Inspect `SessionRepositoryFilter` and Filter Ordering

`SessionRepositoryFilter` is the bridge between Servlet `HttpSession` and the repository. If the filter is not registered in the Servlet container, controllers may continue using the container's default session even when a Spring Session repository exists in the ApplicationContext.

You can inspect the filter bean similarly:

```java
import org.springframework.session.web.http.SessionRepositoryFilter;

String[] filterNames = context.getBeanNamesForType(SessionRepositoryFilter.class);
for (String name : filterNames) {
    Class<?> type = context.getType(name);
    log.info("Session filter bean={} implementation={}",
            name, type == null ? "unknown" : type.getName());
}
```

In a Spring Boot Servlet application, auto-configuration normally registers the filter when a matching repository exists. For WAR deployments or manual Servlet configuration, check the application's initializer/registration mechanism to verify the filter is added to the container's filter chain. Avoid registering the same filter twice through both auto-configuration and manual configuration.

The Spring Session filter must run before filters that read or write `HttpSession`, especially the Spring Security filter chain. If it runs after the security layer, Spring Security may read the session from the underlying container before Spring Session wraps the request. During diagnosis, check filter ordering in the Servlet container and test actual authentication behavior.

A filter bean existing in the context still does not prove the container invokes the filter. Stronger evidence is an HTTP request passing through the filter, issuing a session cookie, and a follow-up request with that cookie reading the same state. Therefore, combine bean inspection with the HTTP test in Section 6.

## 4. Use Spring Boot Actuator to Inspect Configuration Conditions

If the project already uses Spring Boot Actuator, the following endpoints aid investigation:

| Endpoint | Useful Information |
| --- | --- |
| `/actuator/beans` | List of beans, names, and dependency relationships in the ApplicationContext |
| `/actuator/conditions` | Auto-configuration conditions that matched or did not match, with reasons |
| `/actuator/configprops` | Configuration properties bound to `@ConfigurationProperties` beans |
| `/actuator/env` | Property values and configuration sources, useful for spotting profile or environment variable overrides |

Expose only the endpoints actually needed in a diagnostic environment. For example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,beans,conditions,configprops,env
```

These endpoints can expose internal bean names, paths, configuration values, and infrastructure details. Restrict access with Spring Security, an administrative network, or dedicated Actuator settings; never expose `/beans`, `/env`, or `/configprops` to the public Internet. Avoid placing passwords, tokens, or session IDs into exposed configuration.

In `/actuator/conditions`, search for auto-configurations related to Spring Session and Redis/JDBC. If a configuration was not applied, read the reason—such as a missing class on the classpath, missing required bean, non-matching property, or an existing application-declared bean. `/actuator/env` helps identify which profile supplied `spring.session.*`, `spring.data.redis.*`, or `spring.datasource.*`.

Actuator helps explain why a configuration was chosen; it does not replace testing session persistence. After reading the conditions, still verify the runtime repository and data persisted in the store.

## 5. Verify Configuration by Repository Type

### 5.1. When Targeting Redis

Check the following points:

1. Spring Session Redis and Spring Data Redis dependencies are on the runtime classpath.
2. The active profile specifies the right host/port or cluster configuration; final bound values are not overridden by environment variables or another profile.
3. `RedisConnectionFactory` is created and can connect to the target server/database.
4. The runtime `SessionRepository` bean is the expected Redis implementation.
5. The application- and environment-specific namespace is configured consistently across all instances.

Configuration example:

```yaml
spring:
  data:
    redis:
      host: redis.internal
      port: 6379
  session:
    timeout: 30m
    redis:
      namespace: orders:session:prod
```

If multiple environments or modules share Redis, namespaces separate keys. Every instance in the same application cluster must use the same namespace, compatible serializer, and matching cookie settings. Two instances using different namespaces will not find each other's sessions even when connected to the same Redis server.

After creating a session via HTTP and letting the response complete, use `SCAN` or a Redis administration tool to look up keys by namespace. With the example namespace above, you can start with:

```bash
redis-cli --scan --pattern 'orders:session:prod:sessions:*'
```

Do not run `KEYS *` against production Redis because that command can block the server when the keyspace is large. Exact key structure is an implementation detail that can change across versions; consult the namespace and documentation for your running version. When checking TTL, pick one session key from the scan output and inspect remaining lifetime with `PTTL`. Do not dump entire session payloads to terminals or logs because attributes may hold sensitive data.

If no keys appear, check whether the request actually created a session, whether the response finished, whether the filter ran, whether the repository connects to the right Redis instance, and whether the namespace matches where you are looking. If keys exist yet TTL or contents are unexpected, check timeout, flush mode, save mode, and how the application mutates attributes.

### 5.2. When Targeting JDBC

Check:

1. Spring Session JDBC, Spring JDBC, and the database driver are on the runtime classpath.
2. `DataSource` connects to the right database/schema for the active profile.
3. The runtime `SessionRepository` bean is the expected JDBC implementation.
4. The version-matched Spring Session schema is deployed, including both session and attribute tables.
5. Database privileges allow reading, writing, and cleaning up expired sessions.

Spring Session JDBC typically uses the `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` tables. After creating a session with a test request, inspect metadata using a parameterized query:

```sql
SELECT SESSION_ID, EXPIRY_TIME, MAX_INACTIVE_INTERVAL
FROM SPRING_SESSION
WHERE SESSION_ID = :session_id;
```

`:session_id` is a bind parameter containing the raw session ID of the test session; never concatenate raw HTTP input into SQL strings. Cookie values may be encoded by `CookieSerializer`, so do not assume the raw cookie string equals `SESSION_ID` in the database. Obtain the raw ID via test-only instrumentation or decode it per the active serializer, and do not log that ID. Query only the metadata needed to verify the session. Do not dump attribute payloads or user information unnecessarily.

If no rows appear, verify that the database/schema you are inspecting matches the runtime `DataSource`, that the schema matches the Spring Session version, and that the request completed to persist the session. If rows appear with unexpected expiration times, check idle timeout, last access time, and timeout configuration.

In production, manage the schema via a migration tool. Do not indiscriminately enable automatic schema initialization on every production instance; multiple instances starting concurrently can cause DDL conflicts or require overly broad privileges.

### 5.3. When Runtime Is Still `MapSessionRepository`

`MapSessionRepository` stores sessions in JVM memory. No Redis keys or JDBC rows are expected for those sessions. This may be appropriate for unit tests or prototypes, but does not satisfy requirements for sharing sessions across independent instances or surviving restarts.

If production expects Redis/JDBC yet runtime uses Map, check:

- Active profiles (`spring.profiles.active`) and which configuration files were loaded.
- Whether dependencies were placed in a test-only scope or excluded from the runtime artifact.
- Whether a custom `SessionRepository` bean or `@EnableSpringHttpSession` configuration is replacing auto-configuration.
- Whether auto-configuration conditions were disabled by another property or bean.
- Whether the application is running the newly built artifact/container image rather than an older build.

After making adjustments, restart the application and re-verify the runtime bean class name. Do not look only at an edited YAML file and assume the running process picked up the new settings.

## 6. Create a Test HTTP Session and Verify the Cookie

An end-to-end check should write an attribute with a random value, send the cookie back on the next request, and verify the server reads the exact value. Only enable such a diagnostic endpoint under a development or test profile; never leave an arbitrary session read/write endpoint deployed in production.

Controller example:

```java
import java.util.Map;
import java.util.UUID;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/_test/session")
@Profile("session-diagnostics")
public class SessionDiagnosticsController {

    @PostMapping("/write")
    public Map<String, Object> write(HttpServletRequest request) {
        HttpSession session = request.getSession();
        String marker = UUID.randomUUID().toString();
        session.setAttribute("diagnosticMarker", marker);
        return Map.of("stored", true, "marker", marker);
    }

    @GetMapping("/read")
    public Map<String, Object> read(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return Map.of("stored", false);
        }

        Object marker = session.getAttribute("diagnosticMarker");
        return marker == null
                ? Map.of("stored", false)
                : Map.of("stored", true, "marker", marker);
    }
}
```

The `/write` endpoint calls `getSession()` to create or retrieve a session and sets a test marker. The `/read` endpoint uses `getSession(false)` so it does not inadvertently create a new session when the cookie is missing or invalid. The marker does not represent user data and exists solely for verification.

Send two requests using the same cookie jar:

```bash
curl -i -c cookies.txt -X POST http://localhost:8080/_test/session/write
curl -i -b cookies.txt http://localhost:8080/_test/session/read
```

On the first response, inspect the `Set-Cookie` header: the cookie name must match the configured `CookieSerializer`, such as Spring Session's default `SESSION` or your application's custom name. Verify `Path`, `HttpOnly`, `Secure`, and `SameSite` attributes against requirements. The second request must send that cookie back and return the same marker. Never copy real user cookies into tickets, chats, or logs.

If the first request returns the marker without `Set-Cookie`, check whether a session was actually created and whether the response was altered by a redirect/proxy. If the second request misses the marker, check whether the cookie was sent back, whether host/path/domain match, whether the session expired, whether the filter ran, and whether the repository persisted changes. Also wait for the first request to finish before inspecting keys or rows, since some save modes write changes at the end of the request.

## 7. Verify Two Instances Share the Exact Same Session

In multi-instance deployments, prove that requests can hit two separate processes and still read the same session. Run instances A and B on two ports with the same repository, namespace, cookie serializer, and timeout configuration. Create a session on A, then use the same cookie to read it on B.

For example, if A listens on port 8081 and B on 8082:

```bash
curl -i -c shared-cookies.txt -X POST http://localhost:8081/_test/session/write
curl -i -b shared-cookies.txt http://localhost:8082/_test/session/read
```

The read response from B must return `stored: true` with the same marker returned by A. Make sure the two requests actually hit two distinct processes; use non-sensitive instance ID logs or call each port directly in a test environment. Cookies are not bound to ports, though both requests must use the same valid host, path, and domain.

If A reads it yet B fails, check in order:

1. Are both processes actually using the same repository type and the same Redis/database?
2. Do the Redis namespace or JDBC schema/database match?
3. Do the cookie name, domain, path, and serializer match?
4. Are both processes using compatible serializers/data formats?
5. Did the request to B send the exact cookie issued by A?
6. Was the session deleted, expired, or logged out between the two requests?

If both instances use `MapSessionRepository`, this test will fail because each JVM has its own map. Sticky sessions can hide this problem when requests happen to land on A; testing A then B directly exposes whether data is truly shared.

## 8. Cross-Check Configuration, Cookies, and Store Data When Troubleshooting

The following table helps narrow down root causes from observed symptoms:

| Symptom | Possible Cause | Next Verification Step |
| --- | --- | --- |
| No `SessionRepository` bean | Spring Session configuration not activated or dependency missing at runtime | Check classpath, auto-configuration conditions, and Servlet configuration |
| Runtime repository is Map when expecting Redis/JDBC | Profile/custom bean override, unmatched auto-configuration, or stale artifact | Inspect `/actuator/conditions`, active profiles, and runtime bean class |
| Repository exists but no filter | Filter not registered or duplicate/broken Servlet configuration | Inspect filter registration, initializers, and filter ordering |
| `Set-Cookie` present but no key/row | Cookie only proves the server issued an ID; session not saved yet or checking wrong store | Wait for request completion, check repository, namespace/schema, and runtime connection |
| Key/row exists but next request creates a new session | Cookie not sent back, mismatched name/path/domain, incompatible serializer, or expired session | Inspect request `Cookie` header, response `Set-Cookie`, TTL, and cookie config |
| A can read, B cannot read | Two nodes use different stores/namespaces or one node uses Map | Compare runtime beans, effective config, and data stores across both nodes |
| Session lost after restart | Using Map or shared store lacks expected persistence | Check runtime repository and store persistence/failover settings |

Note that cookies carry session IDs and serializers may encode the value; do not assume cookies are encrypted or signed to protect contents. Actual session data resides in the server-side repository. Never log or send real cookies to others for troubleshooting. When sharing evidence, share only bean names, repository types, profile names, connection statuses, and non-sensitive test markers.

## 9. Pre-Deployment Verification Checklist

Before releasing session configuration to production, verify every item below:

- [ ] Active profile and property sources match the target environment.
- [ ] Exactly one repository is selected for the application and its runtime class matches the target.
- [ ] `SessionRepositoryFilter` is registered once and runs before filters requiring `HttpSession`.
- [ ] Cookie has appropriate name, domain, path, `HttpOnly`, `Secure`, and `SameSite` settings.
- [ ] A session-creating request issues a cookie; a follow-up request returns it and reads the stored marker.
- [ ] Redis keys or JDBC rows appear in the target data store under the right namespace/schema with the expected expiration.
- [ ] Two independent instances can read the same session using the same cookie.
- [ ] Logout and expiration ensure the session is no longer accepted on any instance.
- [ ] Diagnostic endpoints and sensitive Actuator endpoints are disabled or access-restricted after investigation.
- [ ] Logs and reports contain no cookies, session IDs, passwords, or session payloads.

## 10. Knowledge Self-Check

You know how to verify configuration once you can answer:

- Why do Redis dependencies and `spring.session.*` properties not guarantee the Redis repository is in use?
- How do you retrieve the bean name and runtime class of `SessionRepository` from the ApplicationContext?
- Why is having a `SessionRepositoryFilter` bean not enough to prove the Servlet container invokes the filter?
- How does `/actuator/conditions` help identify why an auto-configuration did not match?
- What should you inspect across `Set-Cookie`, request `Cookie`, Redis, or JDBC tables to confirm the same session?
- Why should you test requests across A and then B rather than testing only through a load balancer with sticky sessions?
- How do you share diagnostic results without exposing session IDs or sensitive data?

A Spring Session configuration is only verified when the runtime implementation is right, the filter actually processes requests, cookies preserve the same identifier, and the target data store holds readable state. Checking all of these layers separates bean configuration errors, Servlet integration errors, cookie errors, and storage errors, while confirming that multiple instances share a single session source as designed.
