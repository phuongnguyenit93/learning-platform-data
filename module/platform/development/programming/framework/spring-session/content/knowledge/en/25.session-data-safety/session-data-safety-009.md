# Minimizing Personal Data and Retention Duration

Spring Session enables Servlet or WebFlux applications to store session state in a shared store such as Redis or JDBC. Because sessions can hold authentication details, user preferences, and temporary business state, the session store also holds personal data requiring lifecycle governance. A session lingering after a user leaves the application, an attribute that is no longer needed, or an old backup still expands the scope of exposed data.

The design principle is storing only information genuinely needed for subsequent requests, retaining it for the shortest duration satisfying business needs, and ensuring data is deleted or no longer usable once expired. Spring Session provides timeouts and session save/delete mechanisms; the application must still decide which data enters the session, when to remove attributes, and how to govern backups, logs, remember-me credentials, and other data copies.

## 1. A Session Is Not a User Profile

A session is temporary state bound to a usage interval of the application. It typically serves purposes such as:

- Holding the `SecurityContext` or authentication state needed across requests.
- Holding a reference ID to a shopping cart, active workflow, or short-lived draft.
- Holding UI or language preferences within the session scope.
- Holding a nonce or anti-CSRF data per framework security mechanisms.
- Tracking the current step of a multi-request workflow.

Sessions should never become full copies of user profiles, business databases, or long-term storage. If a request needs an address, phone number, or profile details, it is usually sufficient to store `userId` in the session and load needed fields from an access-checked service.

For example, instead of storing the entire user object:

```java
// Avoid placing the entire personal profile into the session
session.setAttribute("user", userEntity);

// Prefer storing a minimal identifier when re-lookup is needed
session.setAttribute("userId", userId);
```

`userId` can still qualify as personal data if linkable to an individual. However, storing an internal identifier generally reduces data volume, avoids duplicating unneeded fields, and lowers serialization risk from large entities.

## 2. Inventory Session Attributes Before Storing Them

List every attribute and answer four questions: what is its purpose, which requests need it, is the data sensitive, and when can it be deleted?

| Attribute | Worth Storing? | How to Minimize Data and Retention |
|---|---|---|
| `SecurityContext` | Yes, if using session-based authentication | Store only essential auth info; set proper timeout and invalidate on logout |
| `userId` | Possibly | Use internal ID; load profile from primary source when needed |
| `cartId` | Often suitable | Store reference ID; cart contents and expiry belong in the business store |
| `cart` with full items/prices | Usually unnecessary | Store `cartId`; fetch cart contents from the service |
| `email`, phone number, address | Only with clear necessity | Avoid duplicating; if truly needed, remove as soon as the business step finishes |
| Passwords, OTPs, secret access tokens | Should not | Keep only inside the required auth flow; never persist long-term in sessions or logs |
| Payment card data, CVV | No | Use payment providers and appropriate reference tokens |
| ORM entities and lazy collections | Avoid | Convert to small DTOs or IDs |
| Large lookup results | Usually not | Use a separate cache with TTL and size limits if genuinely needed |

Not every piece of account-related data belongs in the session. Never store a value merely because accessing it in a controller feels convenient. Every attribute increases session size, serialization/deserialization cost, Redis/JDBC capacity, and blast radius upon unauthorized access.

## 3. Do Not Store Unnecessary Secrets or Sensitive Data

Avoid storing the following in sessions unless there is a concrete technical requirement, short lifespan, and evaluated safeguards:

- Plaintext passwords, password hashes, or security-question answers.
- OTPs, recovery codes, or one-time verification codes after they have been consumed.
- Third-party access/refresh tokens when not required for the next request.
- Full payment card numbers, CVVs, or payment authentication data.
- Identity document contents, financial records, or health data unneeded for the active flow.
- Entire user profiles or replicated copies from authoritative systems.

If the application must hold credentials to call another system, use a secrets store or token store with access control, encryption, and revocation capability. The session can hold only a handle or reference ID. Never put secrets inside the session ID cookie; the cookie should hold an unpredictable random identifier while state stays server-side.

`HttpOnly`, `Secure`, and `SameSite` protect specific aspects of the session ID cookie. They do not encrypt attributes inside Redis/JDBC and do not automatically make personal data inside the session safe. Protecting the backing store and minimizing stored data remain separate requirements.

## 4. Store Small, Stable DTOs

When temporary state must be stored, define a DTO containing only required fields:

```java
public record CheckoutSessionState(
        String checkoutId,
        String cartId,
        String currentStep,
        long createdAtEpochSecond) implements Serializable {
}
```

Example setting the attribute:

```java
session.setAttribute("checkoutState", new CheckoutSessionState(
        checkoutId,
        cartId,
        "ADDRESS",
        Instant.now().getEpochSecond()));
```

Do not put names, addresses, emails, and full order contents into the DTO if the current step needs only `checkoutId` and `currentStep`. When displaying information, reload data from the business source with ownership and authorization checks.

Session DTOs should keep stable schemas across running instances. When changing classes or serializers, test data compatibility during rolling deployments. Old session data may survive until its TTL expires, so do not delete classes/fields the moment a new version ships if old instances or old sessions still need to read them.

## 5. Set Purpose-Appropriate Session Lifetimes

Spring Session manages maximum inactivity duration via `maxInactiveInterval`. With the Servlet API, applications can set timeout in seconds:

```java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(20 * 60); // 20 minutes of inactivity
```

With Spring Session, the repository uses this value to compute expiration time. In Spring Boot configuration, a default session timeout can be set via your version's property, commonly `spring.session.timeout` or the corresponding starter configuration. Check configuration metadata for your exact Boot/Spring Session release.

Do not pick an excessively long timeout just to avoid users having to sign in again. Weigh:

- Sensitivity of data and privileges in the session.
- Risk level if a device is lost or a cookie is stolen.
- Average time users need to complete workflows.
- Whether remember-me or re-authentication flows exist.
- Whether stricter timeouts are needed for admin accounts or sensitive operations.

An application might use a 20-minute default timeout for regular sessions, a shorter timeout for admin workflows, and require re-authentication before password changes or payment confirmation. Specific numbers must derive from the threat model and product needs; no single value fits every application.

## 6. Session Timeout Differs from Cookie Max-Age

Server-side lifetime and browser cookie lifetime are two distinct mechanisms:

| Mechanism | Where Applied | Meaning |
|---|---|---|
| `maxInactiveInterval` | Spring Session/repository | Session becomes invalid after an inactivity period |
| Cookie `Max-Age`/`Expires` | Browser | How long the browser retains and sends the session ID |
| Remember-me validity | Spring Security | Lifetime of long-lived credentials able to re-authenticate users |
| Per-attribute TTL | Application logic | How long a specific attribute remains valid for use |

A session cookie without `Max-Age` is normally a browser-session cookie, yet that does not automatically expire the server-side session when the browser closes. The session may remain in Redis/JDBC until timeout or invalidation. Conversely, a cookie may persist in the browser after the server session expires; the server must still reject the old ID.

Do not set cookie Max-Age to several days and assume the server session lives just as long. Likewise, do not treat remember-me cookies as session cookies. Remember-me can mint a new session after the old session expires and requires its own lifetime, revocation, and protection policies.

## 7. TTL and Cleanup in Redis

With the Redis repository, Spring Session stores session data as namespaced keys/hashes and applies TTLs to manage lifecycles. When a session is accessed, last-access time and expiration may be updated per repository behavior. In some indexed implementations, the repository maintains additional expiration markers and sorted sets to support expiration event handling.

Key points to understand:

- Sessions expire logically once `maxInactiveInterval` is exceeded.
- Redis key TTLs let Redis physically reclaim expired data.
- Auxiliary keys may carry separate lifetimes or cleanup schedules to support events.
- Expiration notifications can arrive late; never rely on physical deletion timing as the sole basis for authorization.
- Namespaces separate sessions between apps/environments, yet do not replace Redis ACLs and access control.

Do not manually alter TTLs on session keys using raw Redis commands unless you understand repository internals. Manual edits can desynchronize hashes, expiration markers, indexes, and events. Use Spring Session APIs or supported cleanup mechanisms.

With managed Redis or Redis Cluster, verify persistence, replication, keyspace notifications, and eviction policies. If Redis is configured to evict under memory pressure, sessions can vanish earlier than the intended timeout. That behaves differently from intentional retention policies and must be monitored.

## 8. Cleanup in JDBC and Physical Deletion Timing

With the JDBC repository, session metadata typically resides in `SPRING_SESSION`, and attributes reside in `SPRING_SESSION_ATTRIBUTES`. `EXPIRY_TIME` represents logical expiration. A periodic cleanup task deletes expired rows; exact deletion timing depends on schedules, database load, and repository configuration.

This means:

- A session may already be logically expired while its physical row temporarily remains.
- `findById` queries must never restore an expired session just because the row has not been cleaned up yet.
- Attribute rows must be deleted alongside the session via foreign-key cascades or repository logic.
- Infrequent cleanup increases storage usage and physical data retention duration.
- Overly frequent cleanup can add database load, locks, and I/O contention.

In production, use migrations to manage schemas/indexes and monitor expired row counts, cleanup durations, and table sizes. Do not run ad-hoc `DELETE` statements on session tables while the application runs; out-of-band deletes can bypass required events or auxiliary relationships.

## 9. Remove Attributes as Soon as They Are No Longer Needed

Not all data needs to live until the entire session expires. Once a user finishes a step, temporary data can be deleted immediately:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.removeAttribute("checkoutState");
    session.removeAttribute("temporaryVerificationCode");
}
```

`getSession(false)` avoids creating a brand-new session just to remove attributes. In WebFlux, use `WebSession.getAttributes().remove(...)` and let the WebSession lifecycle persist changes along the reactive chain; if persistence must be confirmed before the next step, compose `session.save()` into the publisher.

Moments when temporary data should be deleted:

- After an OTP is verified or expires.
- After a checkout flow completes or is canceled.
- After a user switches accounts or tenants.
- After temporary elevated access is granted and consumed.
- After a draft is committed to the authoritative business store.
- Upon logout or session revocation.

When removing an attribute, verify the repository actually persists the removal. Under `SaveMode.ON_SET_ATTRIBUTE`, mutations via the session API are tracked; if an attribute is a mutable object, mutating it internally without calling `setAttribute` again may go undetected. For sensitive data, use `removeAttribute` and test reading back from the repository.

## 10. Individual TTLs per Attribute

Spring Session normally applies timeouts to the entire session and does not provide automatic independent TTLs for every attribute. When an attribute should stay valid for only a few minutes while the session lives longer, the application must manage its expiration explicitly.

One approach is storing an envelope containing the data and expiration timestamp:

```java
public record ExpiringValue<T>(T value, Instant expiresAt)
        implements Serializable {
}
```

When storing:

```java
session.setAttribute("verificationState",
        new ExpiringValue<>(verificationState,
                Instant.now().plus(Duration.ofMinutes(5))));
```

When reading:

```java
@SuppressWarnings("unchecked")
ExpiringValue<VerificationState> stored =
        (ExpiringValue<VerificationState>) session.getAttribute("verificationState");

if (stored == null || !stored.expiresAt().isAfter(Instant.now())) {
    session.removeAttribute("verificationState");
    throw new IllegalStateException("Verification state has expired");
}

VerificationState value = stored.value();
```

This is an illustrative pattern. In real applications, validate types and schemas rather than using unchecked casts, use an injectable clock for tests, and handle concurrency when multiple requests read/delete simultaneously. Lazy deletion on read occurs only if the attribute is accessed; if prompt physical deletion is required even without requests, use a cleanup job or store that data in a backing store with native TTLs.

Never use per-attribute TTLs as a replacement for session timeout. The session can expire before the attribute TTL, invalidating the entire session. Conversely, an attribute expiring before the session must be rejected even while the session stays active.

## 11. Logout and Revoking Session Data

Logout must invalidate the session server-side and delete the cookie client-side. With Servlet:

```java
@PostMapping("/logout")
public ResponseEntity<Void> logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
    return ResponseEntity.noContent().build();
}
```

In Spring Security applications, prefer configured logout filters/handlers to clear SecurityContext, invalidate the session, and delete cookies with the exact name/path/domain. If remember-me is active, delete or revoke remember-me credentials via Spring Security's mechanism; invalidating the session alone does not revoke long-lived tokens.

For "log out all devices," look up sessions via the principal index if supported by the repository, revoke each session, and handle corresponding remember-me tokens. Cookies on other devices cannot be deleted directly if those devices do not receive a response, yet the server must reject old sessions/tokens per policy.

Never report logout complete if repository revocation fails. Design idempotent retries and log failures with masked correlation IDs; never write raw session IDs or tokens to logs.

## 12. Session Retention Is Not Retention of Every Copy

Deleting a session from Redis/JDBC does not mean every copy of the data vanishes immediately. Inventory all places where session data can appear:

- Redis replication, persistence files, snapshots, or backups.
- Database backups, transaction logs, replicas, and recovery copies.
- Application logs, traces, error reports, or dumps when attributes are accidentally logged.
- Intermediate caches, messages, or event payloads emitted by the application.
- In-memory state of in-flight requests.
- Exports/debug dumps created by operators.

Establish separate retention policies for backups and snapshots, restrict access permissions, encrypt at rest, and run scheduled deletion/expiration workflows. If a backup restore is ever required, assess the risk of resurrecting previously revoked sessions. For session stores, consider namespace/version changes or post-restore session invalidation strategies to prevent reactivating old credentials.

Logs should never contain full session attributes, cookies, Authorization headers, OTPs, emails, or tokens. For investigations, log only event type, non-sensitive attribute names, outcome, timestamp, and masked identifiers.

## 13. Protecting the Session Store and Data in Transit

Data minimization limits impact upon exposure; store security controls reduce unauthorized access:

- Use TLS for connections from applications to Redis/databases across any network not fully trusted.
- Use dedicated ACLs or database accounts for the service; grant least privilege on required key patterns/schemas.
- Never expose Redis ports to the Internet or user networks.
- Manage credentials with a secret manager and rotate them periodically.
- Encrypt disks/backups and control snapshot read permissions.
- Separate dev, staging, and production environments; avoid sharing namespaces or credentials.
- Restrict access to debug tools and dashboards capable of viewing session content.
- Monitor anomalous access, bulk exports, and TTL/cleanup configuration changes.

Cookie encryption is not session data encryption. `Secure` protects cookies over HTTPS; `HttpOnly` limits JavaScript access; data in Redis/JDBC still needs TLS, encryption at rest, and dedicated store access controls.

## 14. Personal Data in Principals and SecurityContext

Session-based authentication typically stores `SecurityContext`, which can reference `Authentication`, the principal, and authorities. If the principal is a large `UserDetails` carrying email, phone number, address, and many extra fields, all of that data may be serialized into the session.

Design a lean principal/session representation:

- Keep a stable subject/user ID and authorities needed for authorization.
- Avoid embedding the entire user profile inside the principal.
- Never store raw passwords or unnecessary credentials post-authentication.
- When authorization details change, plan how existing SecurityContexts are updated/revoked.
- Ensure principals serialize/deserialize reliably across instances and versions.

Do not arbitrarily strip SecurityContext down to a plain username string if the application needs authorities and other authentication details. The goal is storing strictly necessary security data without breaking Spring Security semantics.

## 15. Session ID Cookies and Data Scope

A session cookie normally carries only a random session ID rather than raw attributes. That is a strength of server-side sessions: personal data remains in the server store instead of client cookies. Nevertheless, the session ID is a bearer credential; anyone holding a valid ID can try to use the session.

Cookie configuration to review:

```java
@Bean
CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setCookiePath("/");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
```

Set `Secure` when serving over HTTPS, `HttpOnly` so JavaScript cannot read the cookie directly, and `SameSite` tailored to the application's cross-site/SSO flows. Cookie attributes do not replace CSRF protection. Narrow domain/path so cookies are never sent more broadly than needed. When TLS terminates at a proxy, configure trusted forwarded headers so the application detects the scheme accurately.

## 16. Monitoring Retention Without Collecting Extra Personal Data

Observability should measure session lifecycles without storing session contents. Useful metrics:

- Active session count per application/namespace.
- Sessions created, invalidated, and expired over a time window.
- Distributions of session age and inactivity duration.
- Attribute counts and average/p95/p99 session sizes if measured safely.
- Serialization/deserialization failures and repository errors.
- Expired JDBC rows awaiting cleanup or Redis expiration backlog.
- Failed logout counts and unclosed long-lived connections after revocation.

Prefer aggregate metrics; never label metrics with emails, usernames, session IDs, or tokens. High cardinality and identifying values inside metrics can turn monitoring into another personal data store.

Set alerts for abnormal session sizes, session lifetimes exceeding policy, sluggish cleanup, sudden spikes in session creation, and revocation failures. For investigations, rely on short-lived correlation IDs and masked identifiers.

## 17. Testing Retention Duration and Data Deletion

A test suite should confirm that data actually ceases to be usable after expiration or deletion:

1. Create a session and store only permitted attributes.
2. Verify no passwords, consumed OTPs, raw tokens, or redundant profile data appear in attributes.
3. Configure a short timeout and verify logical session expiration; requests using the old ID cannot restore the session.
4. For Redis, verify TTL/key cleanup in a test environment while accounting for repository grace periods and index keys.
5. For JDBC, verify `findById` does not return expired sessions and scheduled cleanup deletes metadata/attributes.
6. Call `removeAttribute` after a workflow completes; re-read the session to confirm the attribute is gone.
7. Test per-attribute TTLs: expired values must be rejected even while the session stays active.
8. Log out and verify the old session ID is no longer valid.
9. If using remember-me, verify tokens follow separate retention/revocation policies.
10. Verify cookie-deletion responses use the right name/domain/path and cookies are never logged.
11. Verify backups/restores or recovery procedures do not accidentally reactivate revoked sessions.
12. Verify logs, traces, and metrics contain no attribute contents or sensitive identifiers.

Do not rely solely on `Thread.sleep(timeout)` as proof that Redis TTL or JDBC cleanup ran. Use bounded polling to await observable state, inject test clocks when supported by the implementation, and verify both logical validity and physical deletion.

## 18. Sample Retention Matrix

Every data category needs a defined purpose, storage location, lifetime, and expiration action:

| Data Category | Appropriate Store | Purpose-Based Suggested Retention | Expiration Action |
|---|---|---|---|
| SecurityContext in session | Spring Session store | Per session inactivity timeout | Invalidate/expire session |
| Checkout step | Session or workflow store | Only until workflow completion | Remove attribute or workflow record |
| OTP state | Short-TTL verification store | A few minutes or per verification policy | Reject and delete |
| Cart ID | Session | Duration of user's active session | Remove attribute; cart has separate TTL |
| User profile | Business database | Per account data policy | Manage in authoritative source, never duplicate in session |
| Remember-me token | Persistent token store | Per long-lived login policy | Revoke token/series |
| Operational logs | Logging system | Per operational needs and org policy | Delete/anonymize on schedule |
| Redis/JDBC backups | Backup vault | Per approved backup/restore schedule | Expire or securely purge copies |

Durations in this table are illustrative categories; organizations must set concrete values based on business needs, threat models, and applicable data protection obligations. Never apply a single uniform TTL to all data categories.

## 19. Common Design Mistakes

| Issue | Consequence | Improvement |
|---|---|---|
| Storing full User/ORM entities | Bloated sessions, excessive personal data, fragile serialization | Use IDs or small DTOs |
| Keeping OTPs after verification | Used codes linger in the session store | Call `removeAttribute` immediately after use and test |
| Overly long session timeouts | Stolen credentials have a wide abuse window | Tune timeouts to sensitivity and require re-authentication |
| Deleting only cookies on logout | Server-side session stays valid | Invalidate via repository and delete cookies |
| Deleting session but forgetting remember-me | Long-lived tokens can log back in | Revoke remember-me separately |
| Using cookie Max-Age instead of server TTL | Cookie outlives session or vice versa | Manage the two lifetimes independently |
| Waiting for physical Redis/JDBC cleanup before rejecting | Expired sessions may still be accepted | Rely on repository logical expiration semantics |
| Logging full sessions on error | Creates extra copies of personal data/secrets | Log masked metadata, never payloads |
| Ignoring backups and replicas | Data persists outside the primary store | Set retention and access controls across all copies |
| Using sessions as long-term business storage | Hard to manage, reconcile, and prone to loss on expiry | Store business state in appropriate databases/services |

## 20. Project Adoption Workflow

1. Inventory every attribute currently placed into `HttpSession`/`WebSession`.
2. Identify each attribute's purpose, sensitivity, consumers, and deletion point.
3. Remove unneeded data; replace large entities with IDs or minimal DTOs.
4. Never store passwords, consumed OTPs, payment data, or raw credentials.
5. Select session inactivity timeouts aligned with risk and business flow duration.
6. Enforce per-attribute TTLs when data must expire sooner than the session.
7. Configure Redis TTL or JDBC cleanup and monitor real behavior.
8. Remove attributes right after business steps finish; invalidate sessions on logout.
9. Govern remember-me, access tokens, cookies, and backups under separate retention rules.
10. Protect Redis/JDBC, backups, logs, and monitoring with least privilege and data masking.
11. Test logical expiration, physical cleanup, logout, multi-instance behavior, and backup restores.
12. Periodically review the data inventory to prune obsolete attributes.

Data minimization and retention limits are two complementary control layers for Spring Session. Storing less data shrinks the impact when a session store is accessed; timeouts, TTLs, `removeAttribute`, invalidation, and cleanup bound how long data remains usable. For policies to hold in practice, inspect the session store, cookies, remember-me tokens, in-flight requests, logs, replicas, and backups together. Treat sessions as intentional temporary state, never as storage for personal profiles or long-lived business data.
