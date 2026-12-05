# Namespaces, Cookie Names, and Configuration Must Be Consistent Within the Same Application

When deploying Spring Session across multiple instances, nodes must identify sessions using the exact same conventions. Each request can be routed by the load balancer to instance A or B; both must read the same cookie, connect to the same session store, use the same namespace, and understand the same data format. If configurations drift, users may be logged out randomly, create multiple parallel sessions, or see different session state depending on which node handles the request.

In this lesson, "the same application" means instances serving the same logical application and the same user base. Those instances must share compatible session configuration. Independent applications or separate environments such as staging and production typically need separate namespaces, cookie scopes, or data stores to avoid accidentally reusing each other's sessions.

This lesson focuses on three distinct configuration layers:

- **Redis namespace or JDBC table/schema:** determines where the application's session data is stored.
- **Cookie name and cookie scope:** determines which session ID the browser sends to the application.
- **Session configuration:** determines how nodes interpret, serialize, renew, save, and expire sessions.

## 1. Why Must Every Node Have Consistent Configuration?

Suppose an application has three instances behind a load balancer:

```mermaid
flowchart TD
    B[Browser] --> LB[Load balancer]
    LB --> A[Application node A]
    LB --> C[Application node B]
    LB --> D[Application node C]
    A --> R[(Shared Redis)]
    C --> R
    D --> R
```

The browser sends the session ID cookie. The receiving instance uses a resolver to read the cookie, then uses the repository to look up the session in Redis or JDBC. Nodes can only share sessions if the entire path is compatible:

1. The browser sends the right cookie name, domain, and path.
2. All nodes use the same resolver or equivalent configuration.
3. All nodes connect to the same Redis deployment or the same JDBC database/schema.
4. All nodes use the same namespace/table mapping.
5. Serializers and session attribute representations are compatible.
6. Timeouts, save modes, flush modes, and expiration policies do not conflict.

If A writes to one namespace while B reads from a second namespace, B will not find the session even though both connect to the same Redis instance. If A issues a cookie with one name while B only looks for a cookie with another name, B may create a new session. Both mistakes are often misdiagnosed as load balancer errors or lost sessions.

## 2. Distinguishing Namespace and Cookie Name

A namespace is the server-side identifier for a region of session data. With Redis, Spring Session uses the namespace to prefix keys managed by the repository. A cookie name is the browser-side cookie name holding the session ID used by the server to look up the session.

| Component | Where Does It Live? | What Is It Used For? | Example |
| --- | --- | --- | --- |
| Redis namespace | Redis keyspace | Partitions the application's session keys | `acme:portal:sessions` |
| JDBC table/schema | Database | Selects the table/schema storing sessions | `SPRING_SESSION` in the application schema |
| Cookie name | Browser request/response | Identifies the cookie holding the session ID | `PORTALSESSION` |
| Cookie path | Browser | Determines which URL paths receive the cookie | `/portal` or `/` |
| Cookie domain | Browser | Determines which hosts receive the cookie | Host-only or `example.com` |
| Session ID | Cookie and repository key | Identifies a specific session | Value issued by Spring Session |

A namespace is not a cookie name. Changing the namespace does not automatically change the cookie in the browser; changing the cookie name does not automatically migrate session data to a new namespace. Both layers must be configured separately and must remain compatible across instances.

The cookie carries only an identifier, not the full session attributes. Never store business data or access permissions inside the session ID cookie.

## 3. Choosing a Stable Redis Namespace for a Logical Application

Spring Session Redis supports namespace configuration to separate keys of applications sharing a Redis instance. With Spring Boot, the commonly used property is:

```properties
spring.session.redis.namespace=acme:portal:sessions
```

Every instance of the Portal application must use the exact same namespace value. If node A uses `acme:portal:sessions` while node B uses `acme:portal:session` (missing the trailing `s`), they can write to and read from two completely different sets of keys.

A manageable naming convention typically includes:

- Organization or system name.
- Logical application name.
- Deployment environment if Redis is shared across environments.
- A `sessions` segment to identify the data type.

Examples:

```text
acme:portal:prod:sessions
acme:portal:staging:sessions
acme:admin:prod:sessions
```

The values above are illustrative conventions only. What matters is that every instance belonging to the same application and environment uses the exact same namespace. Production and staging should not share a namespace because they could read each other's sessions by mistake, overwrite entries, or delete each other's data.

A namespace separates keys by convention, but it is not a security boundary. You still need Redis ACLs, network isolation, separate credentials, and least-privilege permissions. A client with full access to Redis can read multiple namespaces unless restricted by ACLs.

## 4. JDBC Tables and Schemas Must Also Be Consistent

If using Spring Session JDBC, instances of the same application must connect to the same database/schema and the same session tables. The table name can be configured with the corresponding Spring Boot property, for example:

```properties
spring.session.jdbc.table-name=SPRING_SESSION
```

Property names and schema/table configurability depend on your Spring Boot/Spring Session version. Check against your active dependencies; do not blindly copy properties from another version.

Key principles:

- All nodes in the same logical application use the same schema and table mapping.
- Nodes use a compatible schema, including columns, indexes, and data types.
- Schema migrations must be rolled out in a controlled manner before or alongside the application rollout.
- Do not let one node write to a new table while another reads only from the old table.
- If multiple independent applications share a database, separate schemas/tables or follow a clear naming convention.

A Redis namespace and a JDBC table name serve the same partitioning purpose at the storage layer, but their mechanisms differ. Do not apply Redis properties to JDBC or vice versa.

## 5. Configuring a Consistent Cookie Name

With Spring Boot Servlet applications, the cookie name can be configured with:

```properties
server.servlet.session.cookie.name=PORTALSESSION
```

Every instance of the same application must use the same cookie name. If A issues a `PORTALSESSION` cookie while B only looks for `JSESSIONID`, requests arriving at B will lack the identifier B expects and may create a new session.

If using Spring Session with `CookieHttpSessionIdResolver`, the cookie serializer defines the cookie name and cookie attributes. It can be configured via a bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("PORTALSESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

This example assumes the application uses a cookie-based session ID resolver and a Spring Session version providing these APIs. If the application already declares a `CookieSerializer` bean, treat that bean as the active configuration source; Boot properties may no longer be the sole place determining cookie behavior. Avoid declaring two competing configuration sources.

Pick one canonical configuration source for the cookie name and ensure every node boots with the same value. When using multiple profiles or environment variables, inspect the resolved values after configuration binding.

## 6. Cookie Path and Domain Must Be Chosen Deliberately

A cookie with `Path=/portal` is sent by the browser only to URLs under that path. If node A issues a cookie with path `/portal` while node B returns a cookie with path `/`, the browser may hold two cookies with the same name but different scopes. Requests might send both or choose one according to path-matching rules, making issues hard to diagnose.

For instances of the same application, unify the cookie path. If the application is deployed under a dedicated context path, pick an appropriate path and confirm the `Set-Cookie` response header is identical across all nodes.

If `Domain` is unset, the cookie is normally host-only and is sent only to the host that issued it. If a shared domain such as `example.com` is set, the cookie can be sent to multiple subdomains according to browser rules.

Only set a shared domain when you genuinely need to share cookies across subdomains. If multiple independent applications share a broad domain and path, their cookie names can collide. Consider using distinct cookie names or distinct paths per application.

Cookie attributes that should stay consistent:

- `Secure`: sends the cookie only over HTTPS. Should be enabled in production; if TLS terminates at a reverse proxy, configure forwarded headers so the application recognizes the original request was HTTPS.
- `HttpOnly`: blocks JavaScript access to the cookie via browser APIs, reducing direct cookie theft via scripts.
- `SameSite`: controls cookie transmission in cross-site contexts. `Lax`, `Strict`, or `None` must be chosen based on navigation flows, SSO, and cross-site requests; `None` requires `Secure` in modern browsers.

Nodes returning inconsistent `Set-Cookie` headers can cause the browser to alter cookie attributes depending on which node handled the request. In particular, if one node omits `Secure` or changes `Domain`/`Path`, the browser may store a second differently scoped cookie or overwrite the active cookie.

## 7. Distinct Cookie Names When Multiple Applications Share a Domain

Suppose the same domain hosts:

- Portal at `/portal`.
- Admin at `/admin`.
- Helpdesk at `/support`.

If all three use the default cookie name and cookie path `/`, the browser can send the same cookie name to multiple applications. The applications can overwrite each other's cookies or read the wrong session ID from the shared cookie name.

You can separate them with distinct cookie names:

```properties
# Portal
server.servlet.session.cookie.name=PORTALSESSION

# Admin
server.servlet.session.cookie.name=ADMINSESSION

# Helpdesk
server.servlet.session.cookie.name=HELPDESKSESSION
```

Or use distinct paths if the architecture and deployment routes guarantee proper browser scoping. Distinct cookie names are usually easier to observe and prevent collisions when applications share a domain.

Do not share a session between two applications merely by giving them the same cookie name. To genuinely share sessions, they must also align on repository, namespace, serialization, cookie resolver, security rules, and how `SecurityContext` is interpreted. Sharing sessions across independent applications can increase coupling and widen the blast radius if one application has a vulnerability.

## 8. Cookie Names and Namespaces Are Not Security Mechanisms

Using an obscure cookie name or a complex namespace does not replace real security controls:

- Session IDs must be generated with sufficient randomness by the framework.
- Use HTTPS and `Secure` cookies.
- Enable `HttpOnly` and select an appropriate `SameSite` policy.
- Protect against session fixation with Spring Security mechanisms.
- Restrict Redis/database permissions.
- Do not write session IDs or cookies to logs.
- Set appropriate session lifetimes and revoke sessions on logout or account lock.

Namespaces only partition data. Cookie names only help the browser send the right cookie. Neither proves that the request sender is a legitimate user; access control still depends on a secret session ID and the application's authentication/authorization logic.

## 9. Other Session Settings That Must Be Aligned

Beyond namespace and cookies, instances of the same application need compatible configuration for settings that affect how sessions are saved and restored.

Example Redis configuration in Spring Boot:

```properties
spring.session.redis.namespace=acme:portal:prod:sessions
spring.session.redis.flush-mode=on_save
spring.session.redis.save-mode=on_set_attribute

server.servlet.session.timeout=30m
server.servlet.session.cookie.name=PORTALSESSION
server.servlet.session.cookie.path=/
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
```

Property names and enum values may differ across Spring Boot/Spring Session versions. Use the configuration supported by your project's version and verify it at application startup.

Items to align:

| Setting | Why Must It Be Consistent? |
| --- | --- |
| Session repository type | If one node uses Redis and another uses JDBC or a local store, they will not see the same data |
| Redis namespace or JDBC schema/table | Ensures every node reads/writes the same session set |
| Cookie resolver and cookie name | Every node must read the same identifier from the browser |
| Cookie path/domain/SameSite/Secure/HttpOnly | The browser must send the same cookie under the same scope and policy |
| Session timeout | Prevents one node from treating a session as valid while another treats it as expired |
| Flush mode and save mode | Prevents differences in when and which attributes are written |
| Serializer and class model | Every node must be able to decode data written by any other node |
| Principal index | Looking up sessions by user must work consistently |
| Expiration/cleanup policy | Prevents nodes from retaining or deleting sessions under conflicting rules |
| Encryption/signing keys if present | Every node must be able to decrypt/verify data created by another node |

Not every configuration difference causes immediate session loss, but differences can trigger non-deterministic behavior when requests switch nodes or when sessions are updated.

## 10. Serializers and Cross-Node Data Compatibility

Redis/JDBC stores session attributes; nodes must be able to read data written by other nodes. If one node uses Java serialization while another uses a JSON serializer or a different class layout, sessions may fail to deserialize.

Principles:

- Use the same serializer and configuration on every node belonging to the same logical application.
- Keep session attribute classes compatible across rolling deployments.
- Avoid storing complex objects, ORM proxies, Spring beans, request/response objects, or classloader-bound objects.
- Prefer small, stable DTOs, or store IDs instead of full domain objects.
- If switching serializers is necessary, plan data migration and old/new version compatibility.
- If session attributes are encrypted, every node needs the same key ring or compatible key rotation mechanism.

A new node must not emit data that old nodes cannot read while both are actively serving traffic. Use an expand/contract strategy: first deploy code that can read both old and new formats, then switch the write format, and finally remove support for the old format after legacy sessions expire.

## 11. Rolling Deployments and Blue/Green

During a rolling deployment, some nodes run the old version while others run the new version. During this window, both versions typically read from and write to the session store concurrently.

To avoid session loss:

1. Keep the namespace and cookie name stable if it remains the same logical application.
2. Maintain serializer and session attribute schema compatibility between the two versions.
3. Keep timeout and cookie scope compatible.
4. Do not change namespace, cookie name, and session format all in one rollout without a migration plan.
5. Monitor deserialization errors, session misses, and spikes in newly created sessions.
6. Only remove legacy configuration after all nodes have rolled over and old sessions no longer need to be read.

If blue and green are two independent environments requiring separate sessions, use separate namespaces and cookie scopes. If blue and green serve the same logical application during a transition period, share a namespace only when both versions are data-compatible and security-compatible. Never share a namespace between two versions that cannot read each other's sessions.

Changing the cookie name can stop browsers from sending the existing cookie to the application, even though the old session still exists in Redis. Changing the namespace can prevent the application from finding existing sessions even though the browser still sends the right cookie. If migration is needed, establish a dual-read/controlled migration plan or accept requiring users to log in again; never change them haphazardly across nodes.

## 12. Consistent Configuration via Environment Variables

In production, avoid manually editing configuration files on individual instances. Use shared deployment manifests, ConfigMaps/secrets, or a configuration service to supply identical values.

Example environment variable names following Spring Boot relaxed binding:

```text
SPRING_SESSION_REDIS_NAMESPACE=acme:portal:prod:sessions
SERVER_SERVLET_SESSION_COOKIE_NAME=PORTALSESSION
SERVER_SERVLET_SESSION_COOKIE_PATH=/
SERVER_SERVLET_SESSION_COOKIE_HTTP_ONLY=true
SERVER_SERVLET_SESSION_COOKIE_SECURE=true
SERVER_SERVLET_SESSION_TIMEOUT=30m
```

For cookie names and namespaces, you can add safe startup logging that records only non-sensitive configuration values such as namespace and cookie name. Never log session IDs, cookie values, tokens, or secrets. If an environment uses multiple profiles, verify which profiles are active and inspect bound values; avoid having one node run with the default profile while another runs with the production profile.

One operational check is generating a secret-free configuration fingerprint:

- Logical application name.
- Environment.
- Session repository type.
- Redis namespace or JDBC schema/table.
- Cookie name/path/domain.
- Session timeout.
- Serializer identifier/version.

Nodes of the same logical application should report the same fingerprint. If they differ, raise an alert before the node accepts traffic.

## 13. Validating Configuration at Application Startup

You can use a component that validates required bound properties:

```java
@Component
public class SessionConfigurationCheck implements ApplicationRunner {

    private final Environment environment;

    public SessionConfigurationCheck(Environment environment) {
        this.environment = environment;
    }

    @Override
    public void run(ApplicationArguments args) {
        String namespace = environment.getProperty(
                "spring.session.redis.namespace");
        String cookieName = environment.getProperty(
                "server.servlet.session.cookie.name");

        if (namespace == null || namespace.isBlank()) {
            throw new IllegalStateException(
                    "Spring Session Redis namespace must be configured");
        }
        if (cookieName == null || cookieName.isBlank()) {
            throw new IllegalStateException(
                    "Session cookie name must be configured");
        }
    }
}
```

This is a minimal check example for a Redis and Spring Boot application. If using JDBC, check the table/schema instead of the Redis namespace. If the cookie serializer is configured via a bean, inspect the actual bean's settings rather than checking only properties that may have been overridden.

Local checks validate only the current node's values. To compare across instances, expose a configuration fingerprint via an internal health/info endpoint or metric, keep that endpoint protected, and exclude secrets.

## 14. Reverse Proxies, TLS Termination, and Secure Cookies

In production, TLS often terminates at a load balancer or reverse proxy. Backend application instances may receive internal HTTP connections even though browsers connect over HTTPS. If the application does not recognize the original scheme, `Secure` cookies or redirects can be generated incorrectly.

You should:

- Configure the proxy to send trustworthy `Forwarded` or `X-Forwarded-*` headers.
- Configure Spring Boot to process forwarded headers according to your version.
- Only trust headers from controlled proxies; do not allow external clients to spoof scheme/host.
- Enable `Secure` cookies for HTTPS environments.
- Keep host, path, and domain uniform across nodes.
- Inspect `Set-Cookie` in the browser through the load balancer, not only by calling individual nodes directly.

Do not disable `Secure` just to work around cookie issues when TLS terminates at the proxy. Fix the forwarded-header configuration and verify responses are generated using the original scheme.

## 15. Session Fixation and Session ID Rotation

Spring Security includes session fixation protection to rotate the session ID after successful authentication. This does not mean the cookie name or Redis namespace changes.

Typical flow:

1. A user accesses the site before login and has an unauthenticated session.
2. Login succeeds.
3. Spring Security applies its session fixation strategy, typically changing the session ID or creating a new session depending on configuration/container.
4. Spring Session saves the new session and the resolver issues a cookie containing the new ID.

All nodes must understand the same cookie name and the same repository/namespace so post-login requests can restore the new session. Do not keep the old session ID in a custom cookie or header after Spring Security has rotated the ID.

## 16. How to Detect Configuration Drift Across Nodes

Common symptoms:

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Request to A is logged in, request to B is treated as anonymous | Different cookie name, different namespace, or different repository | Compare cookie resolver, namespace, and Redis/database endpoints |
| A new session is created on every node switch | Node is not reading the same cookie or same store | Inspect `Set-Cookie`, cookie path/domain, and session repository |
| One application overwrites another application's session | Overlapping cookie name/path or shared namespace/table | Separate cookie scope and namespace/schema |
| Session misses after rollout | Namespace changed or incompatible serializer | Compare config fingerprints and deserialization errors |
| Multiple cookies with the same name appear | Different paths/domains | Inspect browser cookie store and `Set-Cookie` headers |
| Some nodes report sessions expired early | Different timeouts, clocks, or expiration policies | Compare timeouts, clock sync, and repository policies |
| Logout takes effect on only one node | Local session store or deletion misses the shared repository | Verify the active repository and connection endpoints |
| `Secure` cookie is not sent | TLS/proxy scheme not recognized or accessed over HTTP | Check forwarded headers and URL scheme |

When diagnosing, route test requests to each node via internal routing/diagnostics. Do not log cookie values or session IDs to compare them. Compare cookie names, cookie attributes, namespaces, and configuration fingerprints instead.

## 17. Multi-Instance Testing

A unit test with a single application context does not prove two nodes share the same configuration. Write integration tests running two independent application instances against a shared Redis or JDBC database.

Basic scenario:

1. Start node A and node B with the same namespace, cookie serializer, and repository.
2. Send a login or session-creation request through A.
3. Save the cookie from A's response into the test client's cookie jar.
4. Send the next request to B using that cookie.
5. Verify B reads the attribute written on A.
6. Update the session through B, then read it back through A.
7. Log out through B, then send the old cookie to A and verify the session is no longer valid.
8. Repeat with realistic cookie path/domain/SameSite settings through a proxy if applicable.

Intentional misconfiguration tests:

- Give node B a different namespace and verify a session miss occurs.
- Give node B a different cookie name and verify the resolver fails to read A's cookie.
- Run two applications on the same Redis with separate namespaces and verify they cannot see each other's sessions.
- Test rolling deployments with compatible and incompatible serializers to validate policy.
- Verify `Set-Cookie` headers from every node have identical name, path, domain, `Secure`, `HttpOnly`, and `SameSite`.

In tests, disable sticky routing or target nodes explicitly so requests genuinely traverse two processes. If every request always hits A, the test fails to verify sharing.

## 18. Common Configuration Mistakes

- **Different namespaces across nodes:** session data gets split into multiple key sets.
- **Different cookie names:** one node cannot read the session ID issued by another node.
- **Inconsistent cookie path/domain:** the browser sends different cookies depending on URL or host.
- **Same cookie name across independent applications:** the browser may send the wrong cookie and applications overwrite each other.
- **Changing namespace during rollout without migration:** old sessions remain in the old namespace while new nodes do not read them.
- **Different serializers or class versions:** one node cannot decode sessions written by another node.
- **Different timeout/save/flush modes:** session state behaves differently depending on which node handles the request.
- **Assuming namespace is a security boundary:** Redis ACLs and network access still need proper configuration.
- **Testing only with sticky sessions:** bugs surface only when requests switch nodes.
- **Fixing Secure cookie issues by disabling Secure:** masks forwarded-header bugs and weakens cookie protection.
- **Failing to separate staging and production:** test sessions can be read or deleted by the production application.

## 19. Pre-Release Checklist

Before putting multiple instances into service, verify:

- [ ] Nodes of the same logical application use the same Redis deployment or JDBC database/schema.
- [ ] Redis namespace or JDBC table/schema is identical across all nodes.
- [ ] Cookie name is identical across instances.
- [ ] Cookie path/domain/SameSite/Secure/HttpOnly are consistent and match the architecture.
- [ ] Only one effective cookie configuration source exists; properties and custom serializers do not conflict.
- [ ] Repository type and serializer are compatible.
- [ ] Session timeout, save mode, flush mode, and expiration policy are uniform.
- [ ] Session attributes remain compatible between old and new versions during rolling deployments.
- [ ] Staging and production use separate namespaces or data stores.
- [ ] Redis ACLs/database credentials and network access are restricted.
- [ ] Forwarded headers are securely configured when TLS terminates at a proxy.
- [ ] A configuration fingerprint exists to detect node drift without exposing secrets.
- [ ] Tested cross-node flows: A creates session, B reads, B updates, A reads, and cross-node logout.
- [ ] No logs contain cookie values or session IDs.

## 20. Knowledge Check

You have mastered this lesson if you can answer:

- How does a namespace differ from a cookie name in location and function?
- Why do two nodes using the same Redis still fail to share sessions if their namespaces differ?
- How do cookie path and domain affect how the browser sends session cookies?
- Why should independent applications on the same domain consider distinct cookie names?
- Which settings besides namespace and cookie name must be consistent across instances?
- Why must serializers and session attribute schemas stay compatible during rolling deployments?
- How does changing a cookie name differ from changing a namespace?
- Why does a namespace not replace Redis ACLs or network isolation?
- How can you test and prove that requests actually traversed two different instances?

Within a single logical application, the namespace defines the server-side session data region, while the cookie name and scope determine which session ID the browser sends to the application. Nodes must share the same repository, namespace, cookie resolver, serializer, and lifecycle policies so requests can switch nodes and still restore the same session. When multiple applications or environments share infrastructure, separate namespaces and cookie scopes deliberately; during rollouts, maintain data compatibility until every node has safely transitioned.
