# SessionRegistry Integration for Account Recovery

## 1. Purpose and Scope

After a user recovers their password, MFA, passkey, or authentication device, the system must decide what prior login sessions are still allowed to do. Updating a password in the database does not by itself prove another browser has lost access: that browser may hold an HTTP session containing previously created authentication information.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, `SessionRegistry` integration connects account recovery decisions to HTTP sessions tracked by Spring Security. This lesson focuses on three questions:

1. How do we find the right sessions of the right account?
2. Where is marking sessions expired enforced?
3. How do we handle propagation lag, partial failures, and logins concurrent with recovery?

The examples use a **Servlet** application, `jakarta.servlet` APIs, and lambda-based `SecurityFilterChain` configuration. They are learning patterns to integrate into an application with real authentication; they do not assert that any specific dependency version or Java structure already exists in a repository. When implementing, select compatible Spring Boot, Spring Security, and Spring Session versions via the application's dependency management.

Servlet `SessionRegistry` is not the `WebSession` management API for WebFlux. A system combining Servlet, reactive, and bearer tokens must define each access-acceptance mechanism separately.

## 2. Running Problem

Suppose internal account `tenant-a/account-42` has three sessions:

| Illustrative Session | Origin | Initial State |
|---|---|---|
| S1 | Personal browser | Logged in |
| S2 | Work computer | Logged in |
| S3 | Unrecognized device | Logged in |

The user reports a lost MFA phone and completes a verification method accepted by the organization. The example's policy requires replacing the authentication method and revoking privileges of all sessions issued prior to the recovery decision.

Merely updating MFA and returning "success" leaves S3 able to keep using its stored authentication. Merely logging out the browser performing recovery may not affect S1, S2, and S3 elsewhere.

The design needs to record an explicit decision:

> For this account, authentication privileges belonging to older generations are no longer accepted after the committed security change point.

`SessionRegistry` helps locate and mark registered sessions. It is one part of enforcing that decision; snapshot limits and in-flight requests must be handled additionally.

Revocation policy depends on recovery type and risk. Do not assume every password-reset email request, every wrong OTP entry, or every visit to a support page must log out the entire account. If an attacker can trigger logout using an unverified request, recovery itself becomes a disruption tool.

## 3. Components and Responsibility Boundaries

| Component | Role in This Lesson |
|---|---|
| `HttpSession` | HTTP session and attributes managed by the container or Spring Session |
| `SecurityContextRepository` | Saves and loads security context for requests |
| `SessionRegistry` | Looks up session records by principal or session ID |
| `SessionInformation` | Session details and expiration flag |
| `SessionAuthenticationStrategy` | Session-related hook upon authentication success |
| `ConcurrentSessionFilter` | Checks whether a session has been marked expired on requests passing through it |
| `HttpSessionEventPublisher` | Translates Servlet session lifecycle events into Spring events |
| Recovery service | Determines target account, verification conditions, and revocation scope |
| Account security state store | Durable source for revocation decisions per application design |

Do not equate the registry with a store holding all sessions. `SessionRegistryImpl` keeps tracking information in process memory; having an entry does not mean the registry object can fetch and manipulate every `HttpSession` across all machines.

Key API operations:

| API | Correct Semantics |
|---|---|
| `getAllSessions(principal, false)` | Gets known sessions not yet marked expired |
| `getAllSessions(principal, true)` | Includes entries already marked expired |
| `getSessionInformation(sessionId)` | Looks up an entry; may return `null` |
| `registerNewSession(sessionId, principal)` | Registers session information |
| `removeSessionInformation(sessionId)` | Removes tracking information from the registry |
| `refreshLastRequest(sessionId)` | Updates last-request timestamp of the corresponding entry |

These are the interface semantics; do not infer further that removing an entry deletes the session from every backend. [Spring Security — SessionRegistry](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/SessionRegistry.html)

### 3.1. The Registry Is Not an Identity Verification Source

Having a session in the registry does not prove the person requesting recovery is the account owner. Authority to invoke revocation must be established from a verified recovery flow, or from an administrative session with proper authority and scope.

Do not create a public endpoint like:

```text
POST /recovery/expire-sessions
body: { "username": "any name" }
```

and directly use that value to log out someone else. Even a route with `permitAll()` must still verify the token, case state, attempt count, risk conditions, and authorization in the domain layer.

## 4. How Do Active, Expired, and Destroyed Differ?

`SessionInformation` describes active, expired, and destroyed sessions. Calling `expireNow()` marks the entry as expired. Invalidating the session through the actual session mechanism is a separate step. [Spring Security — SessionInformation](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/SessionInformation.html)

In a flow using `ConcurrentSessionFilter`, when a request carrying a marked session traverses the filter, the filter executes logout handlers and invokes `SessionInformationExpiredStrategy` instead of continuing the normal request. The filter also updates session activity appropriately. [Spring Security — ConcurrentSessionFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/session/ConcurrentSessionFilter.html)

```mermaid
sequenceDiagram
    participant R as Recovery service
    participant G as SessionRegistry
    participant B as Browser holding old session
    participant F as ConcurrentSessionFilter
    participant A as Protected resource

    R->>G: Find sessions for matching principal
    R->>G: SessionInformation.expireNow()
    Note over G: Entry marked expired
    B->>F: Next request with old cookie
    F->>G: Look up session ID
    G-->>F: Expired entry
    F->>F: Logout handlers and expired strategy
    F-->>B: Re-authentication required
    Note over F,A: Request does not proceed to resource
```

Three design consequences follow:

- An idle browser will not necessarily have its cookie cleared when the server marks the entry.
- A request that already passed the check point before the revocation decision may still be executing.
- Endpoints routed through a different security chain without a corresponding check must be evaluated separately.

Do not use `registry.removeSessionInformation(id)` in place of `expireNow()`. With an in-memory registry, removing the entry prematurely can prevent the filter from seeing the expired flag of an existing session. Entry cleanup should be tied to actual session lifecycle.

## 5. Baseline Configuration for a Single Node

The following example illustrates an application with one node, standard form login, and HTTP sessions. An authentication provider or `UserDetailsService` must be supplied separately by the application.

```java
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.core.session.SessionRegistryImpl;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.session.HttpSessionEventPublisher;

@Configuration
public class RecoverySecurityConfiguration {

    @Bean
    SessionRegistry sessionRegistry() {
        return new SessionRegistryImpl();
    }

    @Bean
    HttpSessionEventPublisher httpSessionEventPublisher() {
        return new HttpSessionEventPublisher();
    }

    @Bean
    SecurityFilterChain applicationSecurity(
            HttpSecurity http,
            SessionRegistry sessionRegistry) throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/recovery/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(form -> form.permitAll())
            .sessionManagement(session -> {
                session.sessionFixation(fixation ->
                    fixation.changeSessionId()
                );

                session.maximumSessions(-1)
                    .sessionRegistry(sessionRegistry)
                    .expiredSessionStrategy(event -> {
                        var response = event.getResponse();
                        response.setStatus(
                            HttpServletResponse.SC_UNAUTHORIZED
                        );
                        response.setHeader(
                            "Cache-Control", "no-store"
                        );
                        response.setContentType(
                            "application/json;charset=UTF-8"
                        );
                        response.getWriter().write(
                            "{\"code\":\"REAUTHENTICATION_REQUIRED\"}"
                        );
                    });
            });

        return http.build();
    }
}
```

`maximumSessions(-1)` configures unlimited sessions in the example while enabling the DSL's concurrent-session infrastructure. If the product requires a session cap, choose an appropriate limit and behavior rather than copying this value verbatim. `sessionRegistry(...)` must point to the exact same bean used by the recovery service. [Spring Security — ConcurrencyControlConfigurer](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/config/annotation/web/configurers/SessionManagementConfigurer.ConcurrencyControlConfigurer.html), [ConcurrentSessionControlAuthenticationStrategy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/ConcurrentSessionControlAuthenticationStrategy.html)

The example preserves the default CSRF mechanism. Permitting access to recovery URLs is not a reason to disable CSRF for the entire cookie-based application. State-changing endpoints need protection designed around their actual exchange mechanism.

### 5.1. Use the Same Registry Instance

A common mistake is the security configuration creating one registry while the recovery service calls `new SessionRegistryImpl()` on another. The service will observe an empty list even while the user is logged in.

Pass the registry via dependency injection. Do not create a new registry per request and do not hold a separate registry inside each business service instance.

### 5.2. Track Session Lifecycle

`SessionRegistryImpl` handles session-destroyed events. For Servlet sessions, register `HttpSessionEventPublisher` in the appropriate web environment; the bean above illustrates typical configuration in a Spring Boot Servlet application. With WAR deployments or manually configured containers, verify the listener is actually registered. [Spring Security — SessionRegistryImpl](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/SessionRegistryImpl.html)

Without lifecycle notifications, stale entries can linger after timeout or logout. This distorts counts and session-limit enforcement.

Seeing the bean in the application context is not enough. Observe whether actual logouts or timeouts cause the corresponding entries to be cleaned up.

### 5.3. Multiple SecurityFilterChains

If the application has separate chains for web, API, and admin, map URLs to their actual chains. Old sessions must be checked on every path where they could still grant access.

An expired strategy returning JSON is the example's choice. HTML applications may redirect to an appropriate login page; APIs usually require machine-readable error codes. Never put session IDs, contact addresses, or sensitive investigative reasons in the response.

## 6. Principal Keys Must Be Stable and Tenant-Scoped

`getAllSessions(...)` takes a **principal**, not always a username. With an in-memory registry, finding the right entries depends on how the principal acts as a lookup key.

Incorrect example:

```java
// Wrong if the registry stores CustomUserDetails as the principal.
registry.getAllSessions(account.getEmail(), false);
```

An email address can change during recovery itself. Two tenants can also have accounts sharing the same email. Therefore, the principal design should carry an immutable identifier such as:

```text
AccountKey = (tenantId, internalAccountId)
```

In a custom `UserDetails`, `equals()` and `hashCode()` should align with the chosen account identity. Do not include mutable password hashes, changeable authority lists, or incrementable security generations in principal equality.

The excerpt below illustrates the idea; other `UserDetails` fields and methods are supplied by the application:

```java
@Override
public boolean equals(Object other) {
    if (this == other) {
        return true;
    }
    if (!(other instanceof AccountPrincipal that)) {
        return false;
    }
    return tenantId.equals(that.tenantId)
        && accountId.equals(that.accountId);
}

@Override
public int hashCode() {
    return java.util.Objects.hash(tenantId, accountId);
}
```

The design must also preserve symmetry across principal types and avoid an inheritance hierarchy altering equality rules. A principal used as a key must never mutate fields participating in its hash while residing in the registry.

During recovery, use the account ID obtained from the verified recovery case and map it to a compatible principal. Never derive the target account from a new email field submitted by the client in the final step.

If a legacy system uses username as the key, plan how sessions tied to the old name will be handled when the username changes. Do not assume reloading the user after an email change will automatically locate all prior entries.

## 7. Service to Mark Observable Sessions

The following pattern performs one narrow task: find entries for a system-identified account and mark them expired. It does not verify recovery tokens, change passwords, or claim every request on every node has been blocked.

`PrincipalLookup` is an application-implemented boundary. For an in-memory registry, its result must be compatible with the registered principal; it is not simply forcing a username string into an arbitrary object.

```java
import java.util.Objects;

import org.springframework.security.core.session.SessionInformation;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.stereotype.Service;

@Service
public final class LocalSessionExpirationService {

    private final SessionRegistry registry;
    private final PrincipalLookup principalLookup;

    public LocalSessionExpirationService(
            SessionRegistry registry,
            PrincipalLookup principalLookup) {
        this.registry = registry;
        this.principalLookup = principalLookup;
    }

    public ObservedExpiration markAllObserved(AccountRef account) {
        Objects.requireNonNull(account, "account");

        Object principal = Objects.requireNonNull(
            principalLookup.resolve(account),
            "principalLookup returned null"
        );

        var snapshot = registry.getAllSessions(principal, true);

        int marked = 0;
        int alreadyExpired = 0;

        for (SessionInformation info : snapshot) {
            if (info.isExpired()) {
                alreadyExpired++;
            } else {
                info.expireNow();
                marked++;
            }
        }

        return new ObservedExpiration(
            snapshot.size(),
            marked,
            alreadyExpired
        );
    }

    public record AccountRef(String tenantId, String accountId) {
        public AccountRef {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(accountId, "accountId");
        }
    }

    public record ObservedExpiration(
        int observed,
        int marked,
        int alreadyExpired
    ) {
    }

    public interface PrincipalLookup {
        Object resolve(AccountRef account);
    }
}
```

Usage preconditions:

- `AccountRef` is constructed from server data whose execution permission is verified, not bound directly from a public request.
- `PrincipalLookup` has an implementation registered as a bean.
- The service uses the same registry as the security chain.
- Callers understand this is a policy marking **the entire currently visible snapshot**.
- Backends may throw errors; callers must never swallow errors and report full revocation.

A result of `observed=3, marked=3` only states the loop observed and invoked expiration on three entries. It does not measure real devices, active users online, refresh tokens, or rejected requests.

A result of `observed=0` is also not automatically success: the account might genuinely have no sessions, the principal lookup might be wrong, the registry might be on the wrong node, or an authentication path might not register sessions.

### 7.1. Why Not Accept Session IDs from the User?

Session cookies are security-sensitive session identifiers. When a "manage devices" UI is needed, provide a separate display ID mapped server-side with ownership checks. Never expose raw session IDs to the browser for use as administrative identifiers.

Every operation revoking a specific session must still verify that the session belongs to the authorized account and tenant. Knowing an ID does not imply permission to revoke or inspect the session's metadata.

### 7.2. Intentional Limits of the Sample Service

A snapshot does not lock concurrent in-flight authentications. The sample also lacks issuance-generation metadata to distinguish valid new sessions from pre-recovery sessions.

Therefore, do not wire `markAllObserved()` directly into an outbox consumer that retries multiple times without adding policy. A later retry could see a new session created after recovery and proceed to log out a user who just signed in legitimately.

The sample suits understanding the API and expiring all observable sessions at a point in time. Subsequent sections describe the contracts needed when recovery requires revocation by security milestone.

## 8. Transaction Ordering of Recovery and Session Revocation

Completing a recovery typically involves several related changes:

1. Verify case, token, and verification proof.
2. Consume the token atomically to prevent reuse.
3. Update password or authenticator binding per policy.
4. Increment the account's security version if required by policy.
5. Record the revocation decision and required work.
6. Apply the decision across relevant session and token mechanisms.

This is a **recommended lesson design**, not a distributed transaction provided out of the box by `SessionRegistry`.

### 8.1. Why Not Expire First and Commit Later?

If sessions are marked first and the authenticator-update transaction rolls back, the user can be logged out even though recovery failed. In-memory registry state does not roll back along with the database.

Conversely, if changes commit and the process dies before calling the registry, old sessions may remain unmarked.

Separate the committed business state from revocation application progress. A durable workflow can write an outbox record inside the same transaction as the account update:

```text
BEGIN DATABASE TRANSACTION

  lock/check recovery case state per design
  verify token is valid and usable for the exact action
  consume token with atomic condition

  update approved credential or authenticator
  increment account.securityGeneration: 17 -> 18

  record recovery outcome
  write outbox:
    eventId
    tenantId
    accountId
    invalidateBeforeGeneration = 18
    policyVersion
    reasonCode

COMMIT

consumer:
  read committed event
  apply revocation by generation and scope
  record per-mechanism outcome
  retry failures in a controlled manner
```

Field names and numbers above are illustrative. If accounts and tokens reside in different stores, design corresponding consistency; do not assume a `BEGIN ... COMMIT` block automatically spans every system.

### 8.2. Post-Commit Callbacks Are Not Durable Work Delivery

An in-process `AFTER_COMMIT` listener can help reduce latency. However, the process can still stop after commit before the listener finishes. A callback alone does not prove work will be retried.

An outbox or durable job-dispatch mechanism must persist the event and progress. Consumers must tolerate duplicate events, network failures, and partial target completion from an earlier attempt.

Never put the old password hash back to "roll back recovery" when post-commit session revocation fails. The old credential may be the compromised one. Keep the committed security decision, track unapplied revocations, and enforce blocking controls.

### 8.3. When Should the Result Be Returned to the User?

Clearly define what the product commits to:

| What Has Completed | What Can Be Accurately Reported |
|---|---|
| Recovery verification unfinished | Continue with appropriate verification step |
| Credential replaced and committed | Credential change has been recorded |
| Revocation being applied | Part of security processing is continuing |
| Access acceptance points satisfy verification conditions | Completion state may be announced per policy |

Do not use a `success=true` flag to hide that the session backend is failing. On the other hand, do not report "password change failed" if the new password already committed, causing the user to keep retrying a consumed token.

Internal details may be granular by event and target; public responses must still avoid disclosing account existence, MFA configuration, or other users' session state.

## 9. Security Generation to Cover Login Races

Suppose only a registry snapshot is used:

```text
T1: Login L reads old credential and begins authenticating.
T2: Recovery commits credential change.
T3: Recovery scans registry; L's session is not visible yet.
T4: Login L finishes and registers its session.
```

L's session was derived from pre-recovery state yet falls outside the revocation snapshot. Having a thread-safe data structure in the registry does not make those four business steps atomic.

### 9.1. The Generation Model

An example design adds:

```text
Account:
  securityGeneration = G

Authenticated session metadata:
  tenantId
  accountId
  authenticationGeneration = g
```

When the account increments from 17 to 18, sessions carrying `g=17` are treated as stale. Access-checking points can require `g == G`.

Two critical constraints:

- `g` must correspond to the **snapshot used for authentication**. Never authenticate using generation-17 credentials and then read 18 and stamp it onto the session as if authentication used the new state.
- `G` must be read from a source satisfying the checkpoint's consistency requirements. Stale caches can allow old sessions to continue during the stale window.

If login detects that the generation changed during authentication, it must reject or re-authenticate against the new state before granting access. Merely updating the number in the session is privilege escalation without proof.

### 9.2. SessionRegistry Has No Built-In Generation Field

Standard `SessionInformation` does not provide an account security generation for this design. The application must store and look up trusted metadata in the session, an auxiliary index store, or an appropriate authorization component.

Do not use `getLastRequest()` as a proxy for authentication time: an old session can still have recent activity. Do not use the time an entry was read as the time the session was issued.

Metadata used for classification must be server-written and checked against the right tenant/account. If metadata is missing, define an explicit transition policy; never assign a new version to an old session automatically.

### 9.3. Selective Revocation When Events Retry

For an event `invalidateBeforeGeneration=18`, the consumer must distinguish:

| Observed Metadata | Illustrative Policy Action |
|---|---|
| Session generation 17 | Mark revoked |
| Session generation 18, valid authentication | Keep unless a newer decision requires revocation |
| Session generation 19 | Older event must not downgrade or blindly revoke at milestone 18 |
| No trustworthy generation | Handle per legacy/unknown session policy; log outcome explicitly |
| Tenant/account mismatch | Stop acting on that target and investigate mapping |

For legacy sessions missing metadata, policy may require re-authentication for safety. This must be decided and implemented intentionally, never silently treating missing data as valid new privileges.

A consumer serving this model needs an operation like:

```text
markSessionsIssuedBefore(account, targetGeneration)
```

rather than always calling `markAllObserved(account)`. It must read generation from trusted server data and re-verify required conditions before mutating the target.

Deduplicating by event ID avoids repeating an already-finished event, but it does not by itself handle crashes midway through a partial batch. Per-target operations still need to tolerate re-execution.

### 9.4. Blocking New Requests Differs from Cancelling In-Flight Requests

Once an access-acceptance point observes the new generation, it can reject old sessions on that check. This does not reverse a money transfer or email change that was already executed earlier.

For sensitive actions, it may be necessary to re-check generation inside the same consistency boundary as the business operation, or require step-up per policy. Checking at request start and writing data much later still leaves a race window.

WebSockets, background jobs, and long-lived connections require dedicated checking or disconnection mechanisms. They are not automatically re-scanned by a Servlet filter on every message merely because the HTTP session was marked expired.

## 10. The Current Session and Re-Authentication

After recovery triggered by suspected compromise, the simple option in the example policy is requiring re-login with the new credentials and necessary authentication steps. Do not automatically grant a full login merely because the user clicked a reset link.

A limited-privilege recovery session may permit re-registering an authenticator without permitting access to account data. This session type must be distinguished from full authentication in authorization and in revocation metadata.

### 10.1. Log Out the Browser Performing Recovery

Marking all entries and clearing the current request's context are two different things. If the recovery request runs inside an authenticated session, the application must handle the current session/context per policy rather than waiting for a later request to pick up the expired flag.

Spring Security has a chain of logout handlers to invalidate the HTTP session, process security context, and handle configured logout components. In a custom logout endpoint, integrate the exact handlers and `SecurityContextRepository` in use. Calling `SecurityContextHolder.clearContext()` alone does not prove the context was removed from persistence for subsequent requests. [Spring Security — Handling Logouts](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html)

Clearing cookies on the current response also affects only the browser receiving that response. The server cannot push cookie-deletion headers to offline devices.

If the credential change committed but the client lost connectivity before receiving the response, the system must still proceed with durable revocation work. Do not tie overall correctness to whether the browser rendered the success page.

### 10.2. Create a New Session After Authentication

When the user signs in again, session fixation protection must run. The new session must receive the valid authentication's generation and be registered through the real pipeline.

Do not choose to retain a session merely because its session ID matches the recovery request's session ID. An attacker could hold that very session, and the recovery session might only be unauthenticated or limited-privilege.

If a product has an exception allowing retention of the current session, it must prove that session satisfies fresh proof, privilege limits, and approved policy. That is a security domain decision; the registry does not decide exceptions on its own.

## 11. Multiple Nodes: Use a Shared Backend Supporting Principal Lookup

If Node A and Node B each use an isolated `SessionRegistryImpl`, recovery on A observes only A's registry. Sticky sessions do not merge two in-process memories into a shared source, and restarts can wipe registry data even while an external session store retains sessions.

One option is using Spring Session with a suitable repository and `SpringSessionBackedSessionRegistry`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.security.SpringSessionBackedSessionRegistry;

@Configuration
public class ClusterSessionRegistryConfiguration {

    @Bean
    SessionRegistry sessionRegistry(
            FindByIndexNameSessionRepository<? extends Session> repository) {

        return new SpringSessionBackedSessionRegistry<>(repository);
    }
}
```

This configuration **replaces** the in-memory registry bean; do not add a duplicate bean alongside the single-node configuration. The application must also configure the session repository, backend connectivity, and Servlet session integration.

This adapter pulls information from Spring Session and supports concurrent session management across multiple nodes. Principal lookup must produce the exact string name Spring Session uses for indexing. The adapter does not support `getAllPrincipals()`; never use it as an API to enumerate all system users. [Spring Session — SpringSessionBackedSessionRegistry](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/security/SpringSessionBackedSessionRegistry.html)

### 11.1. A Repository Storing Sessions May Not Index by Account

The constructor requires `FindByIndexNameSessionRepository`, not just any `SessionRepository`. Verify the actual repository and principal index. [Spring Session — FindByIndexNameSessionRepository](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/FindByIndexNameSessionRepository.html)

With Redis, distinguish the basic repository from the indexed repository. How indexing, properties, and event support are enabled depends on the version in use; consult configuration for your exact version instead of mixing properties from different Spring Boot generations. [Spring Session — Redis Configurations](https://docs.spring.io/spring-session/reference/configuration/redis.html)

Deployment verification must answer:

- Does the principal name in the index distinguish tenants?
- Do sessions created via form login, OAuth login, or custom mechanisms share the same naming rule?
- Under what conditions does Node B observe a revocation performed by Node A?
- Do timeouts, deletions, and session ID rotations update the index correctly?
- When the repository fails, how does the application handle sensitive requests and revocation progress?

Do not assert that "using Redis" means every index, every node, and every request has instantaneous consistency.

### 11.2. Deleting Sessions in the Backend

If the design requires deleting a specific authorized session directly, `SessionRepository.deleteById(sessionId)` is the repository API for deletion. This is distinct from removing a tracking entry from the registry. [Spring Session — SessionRepository](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/SessionRepository.html)

Even after backend deletion, requests that already loaded the session or retrieved authentication earlier may still be running. Deletion must also be verified against flush/save modes, concurrent updates, and application read caches.

Never manually delete Redis keys by guessing a prefix to bypass repository APIs. Doing so can bypass indexes, events, and implementation storage rules.

### 11.3. Account Indexing and Tenant Identity

Suppose two tenants both have a user with username `minh`. If the principal index is simply `minh`, revocation can hit the wrong scope.

An index naming convention can combine tenant ID and internal account ID with unambiguous encoding. The convention must be applied from authentication creation through session storage and recovery lookup. Appending tenant only inside recovery without changing the login path creates two mismatched identifiers.

Legacy sessions using a different principal after a migration must be addressed with a transition plan. Never call `getAllPrincipals()` to scan everything and guess the target account.

## 12. Custom Authentication Must Participate in the Session Pipeline

A controller that manually calls the authentication manager and sets `SecurityContextHolder` may miss session registration, fixation protection, or context saving.

In Spring Security 6, the authentication mechanism is responsible for invoking `SessionAuthenticationStrategy`; do not assume a default `SessionManagementFilter` will automatically detect every new authentication. Persisting the context via the repository must also be done properly when writing custom login mechanisms. [Spring Security — Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)

Conceptual pipeline:

```text
authenticate credentials and required factors
    -> apply appropriate session authentication strategy
    -> create/set security context
    -> save context via configured repository
    -> return response
```

When combining concurrency control, fixation protection, and registration strategies, preserve proper order: check concurrency first, handle session ID rotation, then register the session with the post-fixation ID. `RegisterSessionAuthenticationStrategy` is the component that registers a session after successful authentication. [Spring Security — RegisterSessionAuthenticationStrategy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/RegisterSessionAuthenticationStrategy.html)

Do not just add a call to `registerNewSession()` to make a dashboard show session counts while skipping the rest. Conversely, if standard authentication filters are already configured via the DSL, do not inject a second pipeline causing duplicate execution.

Verify each login mechanism in the product. Form login being tracked does not prove custom passkey or assisted login paths are also registered.

## 13. Access Paths Outside HTTP Sessions

| Mechanism | What Revoking HTTP Sessions Leaves Unresolved | Control to Evaluate Separately |
|---|---|---|
| Remember-me | Durable cookie or token can recreate authentication | Revoke token / change acceptance conditions per design |
| OAuth refresh token | Can continue exchanging for access tokens | Revoke appropriate grant or token family |
| JWT access token | Resource server may verify independently of sessions | Version/introspection/denylist or architectural validity bounds |
| API key | Usually independent of browser sessions | Key lifecycle and scope policy |
| SSO at Identity Provider | Local logout does not automatically sign out all relying parties | Coordinate logout/revocation per protocol and provider |
| WebSocket | Open connection is not a new series of Servlet requests | Per-message authorization or close connections appropriately |
| Recovery grant | Temporary recovery privileges may reside in a different store | Consume, expire, and revoke per case/action |

The table is a design map, not a requirement to always revoke every credential type. Scope must align with compromise evidence and chosen recovery policy.

For example, revoking HTTP sessions while leaving a stolen persistent remember-me token intact allows an attacker to mint a new authentication. That new authentication may be registered as a new session; the registry does not know its input proof should have been rejected.

Similarly, registering a web `HttpSession` does not turn the registry into an inventory of all mobile app access tokens. Do not report "logged out of all devices" solely from the count of registry entries marked.

## 14. Implementation Verification Scenarios

Verification must observe **access privileges at the resource**, not merely flags inside the registry.

### 14.1. Basic Two-Browser Scenario

1. Log into the same account from two independent clients, creating sessions S1 and S2.
2. Confirm both can access an appropriate protected endpoint.
3. Complete recovery through a valid verification flow.
4. Send a new request using each old cookie.
5. Confirm requests are rejected or enter re-authentication per policy.
6. Sign in with the new credential and verify the valid path works.

Test both negative and positive cases. Both sessions returning HTTP 500 because the backend broke does not prove proper revocation. A UI page displaying "logged out" also does not replace API rejection of old privileges.

### 14.2. Behavioral Matrix

| Scenario | What Must Be Proven |
|---|---|
| Unverified recovery | Does not allow revoking an arbitrary account's sessions |
| Two accounts in the same tenant | Only the target account is affected |
| Same username across two tenants | No cross-tenant revocation |
| Email changed during recovery | Still locates pre-change sessions properly |
| Expired entry still in registry | New requests are blocked through the real chain |
| Session timeout or logout | Entries/indexes are cleaned up properly |
| Custom authentication | Sessions are registered and persisted properly |
| Another chain using the same cookie | No protection path is skipped |
| Two nodes behind a load balancer | Old cookies are rejected on the other node once revocation conditions commit |
| Login concurrent with recovery | Authentication from stale state cannot be assigned the new generation |
| Duplicate or late events | Valid new sessions are not blindly revoked by stale events |
| Session backend failure | Progress is not falsely reported as complete |
| Process stops after commit | Durable work continues |
| Remember-me or refresh token still present | Cannot recreate access using revoked proofs |
| Sensitive request in flight | Behavior matches published consistency boundary |

MockMvc can test filter chains and simulated sessions, but verifying real timeouts, container listeners, Redis, and multi-node behavior requires an appropriate environment. A test calling `expireNow()` and asserting `isExpired()` is true only proves the entry changed, not that the HTTP path enforces revocation.

### 14.3. Response Verification

Expired responses must not leak investigative status or session IDs. Clients must handle re-authentication codes via a controlled state transition, avoiding infinite retries of old requests or automatically replaying write actions after login.

For HTML redirects, confirm target URLs are reachable and do not loop. For APIs, confirm stable error codes and content types per contract.

## 15. Observability, Partial Failures, and Job Completion

An operational event might describe progress as follows; all values below are hypothetical:

```json
{
  "eventId": "recovery-session-revoke-demo-18",
  "tenantRef": "tenant-demo-a",
  "accountRef": "account-demo-42",
  "targetGeneration": 18,
  "mechanism": "HTTP_SESSION",
  "outcome": "MARKED_OBSERVED_SESSIONS",
  "observedCount": 3,
  "markedCount": 3,
  "attempt": 1,
  "verificationState": "PENDING"
}
```

Never log reset tokens, OTPs, password hashes, cookies, or raw session IDs in standard logs. If a session must be correlated across logs, use a managed reference or fingerprint; do not turn logging into a bearer credential store.

Separate the states:

```text
Recovery decision committed
    -> revocation work accepted
    -> each mechanism applied
    -> policy verification passed
    -> work completed
```

Do not treat all states after "accepted" as equivalent. On partial failures, record which targets succeeded, which remain pending, and why, so work can resume.

Useful metrics:

- Latency from decision commit to enforcement per mechanism.
- Counts of pending, retried, and non-recoverable events.
- Unusual empty-lookup rates by authentication type.
- Sessions rejected due to old generation.
- Valid recovery completion rate and users experiencing repeated logouts.
- Health of repositories, indexes, and event pipelines.

Do not use session IDs or account IDs as unbounded-cardinality metric labels. Investigative details belong in access-controlled logs or case records.

### 15.1. Backend Failures and Request Acceptance Policy

If account generation has incremented while backend registry processing lags, a generation check can help protect new requests per design. The guarantee level depends on data sources, caches, and enforcement points.

If security state cannot be read, decide between fail-closed or restricting operations according to the product's risk classification. Never silently accept old sessions for sensitive actions just to return HTTP 200.

Conversely, do not turn a failure to list active devices into a reason to disable all recovery without support options. Distinguish observability functions from authorization decisions.

## 16. Diagnosing Common Failures

| Symptom | Hypothesis to Check | Remediation |
|---|---|---|
| User logged in yet lookup always returns empty | Wrong registry bean or wrong principal | Verify dependency injection and actual principal identity |
| Only some devices logged out | Single-node registry or another token mechanism | Inspect topology and credential inventory |
| Entry expired yet API still returns data | Request bypassed filter, wrong chain, or another auth path | Trace actual chains and authorization points |
| Session count grows indefinitely | Missing or broken lifecycle cleanup | Check timeout/logout events and index cleanup |
| Old sessions not found after email change | Mutable attribute used as key | Move to stable account identity with a migration plan |
| User who just logged back in gets logged out | Retry marking entire snapshot | Revoke by generation/cutoff using trustworthy metadata |
| Form login works, custom passkey lacks entries | Custom pipeline skips registration | Integrate session strategy and context repository |
| Redis has session yet registry lookup fails | Missing indexed repository or principal name mismatch | Check repository type and index naming convention |
| Removed entry yet session keeps running | Confused registry cleanup with session revocation | Use proper marking/deletion and enforcement points |
| Logs back in automatically after logout | Remember-me/refresh/SSO still issuing auth | Check mechanisms that recreate authentication |
| Recovery response dropped connection | Business outcome and response do not share fate | Look up outcome safely and continue durable work |

Every hypothesis requires confirming evidence. Do not resolve empty lookups by iterating every account for bulk revocation, or resolve principal mismatches by removing tenant checks.

## 17. Design Exercise and Solution Approach

A platform runs three nodes with HTTP sessions in a shared backend. A user loses their MFA phone; after verification, the system increments account generation from 31 to 32 and emits a revocation event. A login using old credentials is in flight while an event consumer retries after the user has legitimately signed back in.

Design:

1. Account/principal identity used across the three nodes.
2. Where authentication generation is stored and how that data is protected.
3. Ordering of token consumption, MFA binding update, and event emission.
4. Handling rules for generation 31 and 32 sessions.
5. How the consumer recovers after partially processing sessions.
6. How stale access is checked at protected endpoints.
7. Scope of remember-me, refresh tokens, and SSO to evaluate.

Appropriate solution approach:

- Accounts are identified by tenant and internal ID, consistent with the principal index.
- Generation is bound to the authentication snapshot; a login using state 31 must never self-label as 32.
- Recovery decision and durable event are persisted consistently with account changes within the architecture's transactional capabilities.
- Milestone-32 events revoke only older-generation access; retries never blindly log out validly issued generation-32 sessions.
- Sessions lacking metadata follow an explicit transition policy.
- Consumers persist progress and support safe re-execution; generation checks at access-acceptance points cover the required snapshot window.
- Tests send requests with old cookies to different nodes and verify new logins continue working.

A design that only says "call `expireNow()` on all sessions" fails to address login races, retries, and privileges outside HTTP sessions.

## 18. References

- [Spring Security — SessionRegistry](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/SessionRegistry.html): entry lookup and management contract.
- [Spring Security — SessionInformation](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/session/SessionInformation.html): tracked session state.
- [Spring Security — ConcurrentSessionFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/session/ConcurrentSessionFilter.html): enforcing expired entries on requests.
- [Spring Security — Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): integrating authentication and sessions.
- [Spring Security — RegisterSessionAuthenticationStrategy](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/authentication/session/RegisterSessionAuthenticationStrategy.html): registering sessions after authentication.
- [Spring Security — Handling Logouts](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): logout and security context handling.
- [Spring Session — SpringSessionBackedSessionRegistry](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/security/SpringSessionBackedSessionRegistry.html): registry adapter for session repositories.
- [Spring Session — Redis Configurations](https://docs.spring.io/spring-session/reference/configuration/redis.html): Redis repositories and indexing.

The account generation, outbox, operational state, and recovery policy patterns in this lesson are illustrative application designs. They must be implemented and verified separately alongside real authentication, session backends, and access-acceptance points.
