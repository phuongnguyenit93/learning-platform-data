# Concurrent Session — Managing Multiple Simultaneous Sessions

## 1. What Is a Concurrent Session?

A concurrent session is a situation where a single account has multiple active login sessions within the same timeframe. For example, an instructor logs in to the learning platform on a laptop, a phone, and another browser.

Allowing multiple sessions is a design decision, not inherently a security flaw. An IAM system must define what counts as a session, where limits apply, and how to handle a new login that exceeds the limit.

After this lesson, learners can distinguish session count from request/device count, choose appropriate limit policies, design safe admission of new sessions under contention, and understand the scope of Spring Security's concurrent session mechanisms.

| Scenario | Is It Necessarily Multiple Sessions? |
| --- | --- |
| Two tabs in same browser, same cookie | Usually the same session |
| Multiple parallel HTTP/2 requests | Can all belong to one session |
| One session opens an additional WebSocket | Does not automatically create another login session |
| Two browser profiles holding different cookies | Can be two sessions |
| Phone and laptop logging in separately | Usually two sessions per product model |
| Access token refreshed multiple times | Not necessarily multiple logical sessions |

Definitions must rest on credentials and state managed by the system. Do not use tab count, TCP connection count, or IP count as session count.

OWASP treats allowing simultaneous logons as an application decision, while recommending the ability to view and terminate existing sessions. See [OWASP — Simultaneous Session Logons](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#simultaneous-session-logons).

## 2. Choosing a Policy When Multiple Sessions Coexist

A policy must specify both the limit and the action when the limit is reached. Writing only "maximum one session" without stating which session is kept creates unpredictable behavior.

| Policy | When New Login Exceeds Limit | Considerations |
| --- | --- | --- |
| Allow multiple sessions | Admit new session | Convenient UX; requires management and revocation capabilities |
| Reject new session | Keep existing sessions, reject new login | Need path to handle abandoned sessions or lost devices |
| Admit new, terminate another | Select old session by rule and revoke | May interrupt someone currently working |
| Let user choose | Verify sufficiently then let user pick session to end | Permission to view/manage list must be protected |

If choosing to terminate another session, specify "earliest created session," "least recently active session," or another rule. Those concepts are not identical. Activity timestamps also require a trusted server source and can be affected by background polling.

### 2.1. There Is No Single Number Suitable for Every Account

Learners may need to use a phone and a computer simultaneously. Support staff may need multiple operational windows. A privileged admin session may have a separate limit and require fresher reauthentication.

Numbers such as one, two, or three sessions are illustrative product policies, not proof by themselves that the system meets a specific authentication assurance level.

### 2.2. Reaching the Limit Does Not Prove an Attack Is Underway

Users may forget to log out or lose connectivity. Conversely, an account with only one session can still have an adversary reusing the exact same session credential. Concurrent session control supports risk and operational management; it does not replace MFA, session ID protection, or hijacking detection.

### 2.3. Changing Limits When Privileges Change

If an account is elevated or policy changes from three sessions down to one, define what happens to existing sessions. It can take effect immediately or via a designed transition; do not let each node decide differently.

Changing limits does not grant additional permissions to a session. Every operation must still be evaluated against current permission sources and required authentication context.

## 3. Identifying the Right Subject and Counting Scope

### 3.1. Use Stable Identifiers

A policy key can be built from tenant, subject, and application group:

```text
session_limit_scope = (tenant_id, stable_subject_id, application_group)
```

This is an example-specific model. In federated identity systems, subjects must be interpreted alongside issuer and a verified account mapping. Do not merge two people simply because email or display name collides.

Usernames can change, emails can be reassigned, and display names are not unique. Using them as counting keys without stable rules can miss sessions or apply limits to the wrong person.

### 3.2. Per Application, Per Tenant, or Organization-Wide?

A one-session limit in application A does not automatically limit sessions in B. An IdP session limit also does not automatically equal the sum of all relying party sessions.

If a product wants a shared quota across multiple applications, it needs a mechanism identifying the same subject, a shared registry, and corresponding enforcement rules. Merely sharing one login page is insufficient for an organization-wide quota.

### 3.3. One Device Is Not Always One Session

One machine can hold multiple browser profiles or multiple applications. One browser can use multiple accounts across different cookie scopes. A client-sent device ID is not grounds to exempt limits or automatically conclude it is an old session.

Device labels, User-Agent, and IP are useful for UI/risk, but are not cryptographic device identifiers. Do not use them in place of session ownership.

## 4. Logical Session Model and Lifecycle

A model can separate the session management ID from the bearer secret used for access:

```text
security_session_id: internal ID for management and auditing
session_credential:  secret or cookie used when accessing
tenant_id, subject_id, policy_scope
state: RESERVED / ACTIVE / REVOKED / EXPIRED
created_at, last_accepted_activity_at, overall_expires_at
authentication_time, authentication_context
security_version, policy_version
```

The internal ID must never become a login credential. Rotating the session ID to prevent fixation can preserve a single logical session, so it does not need to consume an extra slot merely because the cookie rotated.

### 4.1. Distinguishing States

```mermaid
stateDiagram-v2
    [*] --> Reserved: Eligible for admission, time-limited slot held
    Reserved --> Active: Creation and session issuance completed
    Reserved --> Expired: Not completed within deadline
    Active --> Revoked: Logout or policy revocation
    Active --> Expired: Session expired
    Revoked --> [*]
    Expired --> [*]
```

`RESERVED` is a design option when session creation spans multiple steps. If reservation is unnecessary, `ACTIVE` can be created immediately in one atomic transaction. Do not add states merely to complicate the flow.

If using reservations, they must count toward held capacity and have an expiration. Counting only `ACTIVE` lets two requests both grab the last slot and both transition to active.

### 4.2. Logically Expired Sessions Differ from Cleaned-Up Records

A key remaining in a data store is not necessarily an unexpired session. Counting must examine state and time per server rules, not simply row count or whether a cleanup job has run.

Conversely, a session still capable of access must not be omitted from the count merely because a local cache does not see it. The definition of active state must align with permission enforcement points.

### 4.3. Pending MFA and Recovery Have Separate Quotas

A transaction that only entered a username or completed a password is not yet a session with full MFA. Do not let insufficiently verified requests occupy long-lived authenticated session quotas or evict valid sessions.

MFA, recovery, and reservation transactions still need separate limits on count, duration, and rate to prevent abuse. Not counting them as full sessions does not mean they can be created without bounds.

## 5. Admitting New Sessions After Appropriate Evidence

A conceptual sequence:

```mermaid
flowchart TD
    A[Login request] --> B[Validate input and rate limits]
    B --> C[Complete required evidence for session]
    C --> D[Evaluate policy and current quota]
    D --> E{Slot free or eviction possible?}
    E -- No --> F[Reject or open controlled session-selection flow]
    E -- Yes --> G[Reserve slot and create session atomically]
    G --> H[Issue session credential to client]
    G --> I[Revoke displaced session and audit decision]
```

If using a "new login replaces old login" policy, the new session's authentication conditions must be satisfied before evicting the current session. If merely knowing a username triggers eviction, an adversary can repeatedly kick the account owner out.

### 5.1. Re-Logging In on the Same Browser

Logging in again or reauthenticating a session can update a logical session rather than consuming an additional slot. Define this clearly in the model, without bypassing limits simply because the client claims "this is the old device."

### 5.2. Retries and Client Missing the Cookie

A request may succeed in creating a session yet the response gets lost on the network. If every retry creates a new session, the counter may fill up even though the user never saw a completed login.

A design can use a server-managed login transaction ID to recognize duplicate completion. That ID must be bound to the same transaction/subject and not grant authentication privileges itself. Unclaimed sessions also need reasonable expiration/cleanup policies.

### 5.3. Other Authentication Paths Must Also Go Through Policy

Form login, SSO callbacks, custom authentication APIs, remember-me, and recovery-upgrade flows can all create or restore sessions. Restricting only one controller leaves other paths bypassing limits.

Each path must be integrated per the framework and assurance requirements. Do not treat a device-remembering flag or a recovery grant as a reason to create full sessions outside quota.

## 6. Preventing Race Conditions When Multiple Logins Arrive Simultaneously

Suppose the limit is three sessions, and two currently exist. Requests A and B both read the count:

```text
A reads 2, sees one slot remaining.
B reads 2, sees one slot remaining.
A creates the third session.
B creates the fourth session.
```

Both requests "checked the limit," yet the total limit is still exceeded. Reading a list and then writing separately is not atomic.

### 6.1. A Single Decision Point for the Same Scope

If strict quotas are required, an operation capable of serializing admission decisions for the same scope is needed. Database transactions with row locks, appropriate atomic operations in a shared store, or a dedicated admission service can be used.

An illustrative algorithm:

```text
BEGIN TRANSACTION
    Lock policy/admission row of (tenant, subject, application_group).
    Read effective limit and policy version.
    Determine sessions/reservations currently holding slots at current time.
    If slot available:
        create session or reservation bound to login transaction.
    If full and policy rejects new session:
        do not create new authenticated session.
    If full and policy replaces session:
        select sessions to revoke per deterministic rule.
        revoke/mark loss of privileges and hold slot for new session.
    Write audit/outbox event within the same decision.
COMMIT
```

Every session-creating path in that scope must follow the same mechanism. A local lock inside a single JVM only coordinates requests of that JVM; other nodes do not obey that lock.

### 6.2. Distributed Locks Need Proper Lifecycles

If using a distributed lock with a lease, handle lease expiration while a process is still running. Merely putting a lock name in Redis does not prove subsequent writes still hold authority.

The design must ensure writes are protected at the right moment, with version checks or fencing mechanisms preventing stale actors from continuing to write when needed. The goal is a consistent decision at the chosen commit point, not merely an API call named "lock."

### 6.3. A Counter Alone Is Insufficient Without Lifecycle Binding

A counter that increments on login without decrementing on timeout will block valid users. A counter that decrements twice on logout or duplicate events can go negative or grant extra slots.

If using a counter, source state and idempotent update rules are required. Duplicate or out-of-order events must be considered alongside reconciliation mechanisms. Do not assume TTL automatically solves all races between counting, revocation, and session creation.

## 7. Revocation Decisions Must Be Enforced Upon Access

### 7.1. A Registry Is Not the Entire Enforcement Path

A row marked `REVOKED` only has security effect if components accepting sessions/credentials check that status. If a gateway or resource server keeps accepting an old token without revocation data, the user retains actual access.

Therefore, clarify whether the limit refers to records considered active by the registry or contexts actually permitted to access. If zero privilege overlap is required, verification and revocation mechanisms must satisfy that; an eventually consistent registry update to caches does not guarantee immediacy.

### 7.2. In-Flight Requests and Long-Lived Connections

Session revocation does not automatically cancel an already-permitted request or roll back a committed transaction. Privileged operations may need state checks at appropriate business decision points.

WebSockets, streams, or long-lived connections need mechanisms to re-check or close when the session is no longer allowed. Limiting logins while ignoring open connections fails to enforce the full scope promised to users.

### 7.3. Expiration and Logout Must Release State Properly

Logout, timeout, manual revocation, and session replacement can all act on the same record. Transitioning to a terminal state must be idempotent so slots are not released twice.

If the session cookie is only deleted on the client while the server session stays active, both security and counts can be wrong. The server must decide validity and expiration; a browser closing unexpectedly does not guarantee a logout event occurred.

NIST describes timeouts, reauthentication, and session lifecycles; expiration milestones must be enforced per policy at the relying party. See [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

## 8. Spring Security Example: Rejecting New Logins When Quota Is Full

The following example is for a Spring Boot Servlet application using form login and an in-memory registry. It illustrates a single-active-session policy; it does not include MFA implementation, a distributed registry, or custom atomic admission.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.core.session.SessionRegistryImpl;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.session.HttpSessionEventPublisher;

@Configuration
@EnableWebSecurity
public class ConcurrentSessionConfig {
    @Bean
    SessionRegistry sessionRegistry() {
        return new SessionRegistryImpl();
    }

    @Bean
    HttpSessionEventPublisher httpSessionEventPublisher() {
        return new HttpSessionEventPublisher();
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http, SessionRegistry sessionRegistry) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/error").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .sessionManagement(session -> session
                .maximumSessions(1)
                .maxSessionsPreventsLogin(true)
                .sessionRegistry(sessionRegistry));
        return http.build();
    }
}
```

`maximumSessions(1)` sets the per-user limit in the registry. `maxSessionsPreventsLogin(true)` chooses to reject new authentications when the limit is reached; with `false`, the framework permits the new one and invalidates an existing session per the corresponding strategy. See [Spring Security — ConcurrencyControlConfigurer](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/config/annotation/web/configurers/SessionManagementConfigurer.ConcurrencyControlConfigurer.html).

`HttpSessionEventPublisher` delivers HttpSession lifecycle events to Spring Security mechanisms. Ensure the listener is properly registered in the deployment type in use. A listener not triggered properly can leave the registry holding stale state. See [Spring Security — Configuring Concurrent Session Control](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html#ns-concurrent-sessions).

### 8.1. Principals Must Be Identified Consistently

`SessionRegistryImpl` uses the principal object as a map key in memory. With a custom `UserDetails`, `equals()` and `hashCode()` must reflect the same stable user and match tenant. Do not include mutable attributes like login time in equality, which causes every login to be treated as a different person.

### 8.2. Marking Invalid and Handling on the Next Request

In Spring Security's registry/`ConcurrentSessionFilter` mechanism, a session marked expired is handled when a request passes through the corresponding filter. Do not infer that marking it immediately cancels all connections, in-flight requests, or OAuth tokens issued by another component.

### 8.3. Custom Flows Require Explicit Integration

If writing custom filters/controllers to authenticate and persist the security context, do not assume concurrent session control automatically runs like standard form login. The session strategy and state store must be integrated per framework rules.

With MFA, the point at which policy applies to a full session must match achieved evidence. The baseline configuration above does not add MFA or resolve all assurance requirements of the IAM module.

## 9. Multiple Nodes: Shared Storage and Atomic Admission Are Two Requirements

### 9.1. In-Memory Registries Only See Their Own State

If node A and node B each use `SessionRegistryImpl`, a user can have one session visible to A and one visible to B. Each node may think it is under the limit while the system total already exceeds it.

Sticky sessions can keep one browser returning to the same node, yet logins from another browser can still hit another node. They do not replace a shared state source for cluster-wide quotas.

### 9.2. Shared-Store-Backed Registries

Spring Session provides `SpringSessionBackedSessionRegistry`, retrieving information from the repository and supporting concurrent session management in clustered environments. The repository must be able to look up sessions by principal and map principals consistently.

See [Spring Session — SpringSessionBackedSessionRegistry](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/security/SpringSessionBackedSessionRegistry.html). Merely changing where cookies/sessions are stored is insufficient; the registry used by policy must also read from the right source.

### 9.3. A Shared Source Does Not Eliminate Read-Then-Write Races

Even when two nodes view the same list, both can read one slot remaining before either writes. If the product requires strict limits on every admission, serialization mechanisms and consistency levels of the entire admission operation must be checked.

This is an additional architectural requirement and cannot be proven merely from the system "using Redis" or "using Spring Session." Commit decision points, retries, disconnects, and failover must be defined.

### 9.4. When the Shared Store Is Unavailable

If quotas cannot be determined and the requirement is strict, do not automatically create new sessions using an empty local registry. That fallback destroys the exact property being protected.

Whether existing sessions may continue depends on state verification mechanisms and incident policy. There must be an explicit operational decision, never silently skipping revocation checks just so requests continue succeeding.

Caches and events aid performance, yet require defined versions, lifetimes, and revocation latency. A late-arriving notification must not automatically make a revoked session active again.

## 10. Concurrent Sessions in SSO and Token Systems

### 10.1. IdP Sessions Are Not Identical to Relying Party Sessions

An IdP session can allow creating sessions across multiple applications. Conversely, an application may retain its own session after the IdP session changes, depending on implemented mechanisms.

Therefore, "one session at the IdP" does not automatically mean "one session for the entire ecosystem." Clearly specify whether limits apply at the IdP, at each relying party, or at a shared session management service. Logout/revocation mechanisms must reach wherever credentials are accepted.

When an SSO callback creates a new application session, it must also go through the application's policy. Do not skip quotas simply because the user did not re-enter a password on the relying party's page.

### 10.2. Do Not Count Access Tokens as Sessions

One logical session may receive many access tokens via refresh. Counting each token as a new session can cause users to hit quotas after a few refreshes despite using only one application.

A model can link multiple credentials to the same `security_session_id` or server-managed grant. The mapping must be validated and have a lifecycle; clients must not send an arbitrary ID to evade quotas.

Refresh token families, application sessions, and IdP sessions are also not always the same object. Policy must define relationships rather than inferring from field names.

### 10.3. Revoking a Session Does Not Strip a JWT's Signature

Marking a session displaced does not automatically invalidate self-contained access tokens before `exp`. If resource servers only check signatures and timestamps, old tokens may still be usable during the remaining window.

If immediate rejection of old sessions is required, state/session-version checking or a corresponding revocation model on the access path is needed. If latency until access token expiration is accepted, treat that as a real policy limit.

Revoking refresh tokens prevents minting new access tokens per grant conditions, yet does not by itself prove all old access tokens are rejected. Session limits and token mechanisms must be designed together.

## 11. Session Management UI, Privacy, and Auditing

### 11.1. Display Enough for User Recognition

A session list can show login time, recent activity, client type, and device label. If displaying location, understand it may be a network-based estimate rather than the user's exact location.

Do not return bearer session IDs, cookies, or tokens in the listing API. Use a separate management ID and verify the caller is authorized to view/revoke that exact session belonging to the account and tenant.

An endpoint `DELETE /sessions/<management-id>` must not allow ending someone else's session merely by knowing the ID. For state-changing browser actions, apply CSRF controls and reauthentication when policy requires.

### 11.2. Messaging When Quota Is Reached

Before verifying sufficient permissions, do not disclose "this account currently has three sessions on which devices." After sufficient evidence, guide the user to terminate a session or proceed through an appropriate support process.

If choosing a new session to replace an old one, clearly inform why the old session ended, avoiding making users think their password changed on its own or all in-progress work lost data. Business forms need controlled session-expiration handling, never auto-resubmitting sensitive actions under another account.

### 11.3. Safe Events and Auditing

```text
event_type=SESSION_ADMISSION_REJECTED
tenant_id=tenant-7
subject_id=u-104
policy_scope=learning-portal
policy_version=concurrent-session-v2
limit=2
active_slot_count=2
login_attempt_id=attempt-internal-id
```

This is protected internal data, not full JSON returned to an unauthenticated user. Audits can log admission, replacement, revocation, expiration, and sync results to enforcement points.

Do not log cookies, session credentials, or refresh tokens. IP, client, and activity time data also need appropriate authorization and retention periods. Session administration UI is a privileged function, not open to every support staff member.

### 11.4. Monitoring Operational Quality

Useful metrics include quota rejections, displaced sessions, expired reservations, revocation latency, and drift between registry and repository. Many cases of "quota full yet no device can log in" can indicate lifecycle or retry bugs.

Do not rely solely on clean counter numbers on a dashboard. Understand whether credentials in the real world still have access, especially with multiple nodes or self-contained tokens.

## 12. Limits to Understand About Concurrent Session Control

A one-session limit does not block two parties from using the same copy of a cookie. They can both appear as one logical session. Detecting and preventing session hijacking requires credential protection, reauthentication, and appropriate risk controls.

Limits also do not prove there is no account sharing. A group can take turns logging in or share one copied context. Do not treat session quotas as proof of unique identity per human.

Conversely, multiple sessions are not inherently suspicious behavior. It could be a legitimate user needing access from a phone and laptop. Overly strict policies can cause disruption and pressure to open support bypasses.

A balanced choice may differ among learners, operators, and privileged accounts. What matters is clear definitions, proper enforcement scope, and reliable session management paths, rather than picking a number and ignoring the lifecycle.

For workload identities or service accounts, machine-appropriate grant/credential models and capacities are needed. Do not apply human browser session quotas directly to every process or worker running under a workload identity.

## 13. Applied Scenario and Verification Points

A learning portal allows up to two sessions per person. Two nodes share a session store, yet each node has an in-memory registry. A user already has one session and simultaneously logs in from a phone and another browser profile.

If each node reads incomplete state or both decide from a stale count, total sessions can exceed two. Relying only on sticky sessions or adding a Redis read before creation does not prove the race has been handled.

A plan must indicate the state source, scope locking, reject/replace policy, and where old credentials are rejected. The following scenarios help evaluate the design:

| Scenario | Target Outcome |
| --- | --- |
| Multiple tabs with same cookie | Do not automatically increase session count |
| Multiple requests in same session | Not mistaken for multiple logins |
| Two logins compete for last slot | Admission decision obeys required consistency level |
| Wrong password or missing MFA | Does not evict currently authenticated session |
| Abandoned reservation | Expires and releases slot exactly once |
| Login response lost, client retries | Does not create extra sessions outside design |
| Session ID rotated against fixation | Not unnecessarily counted as a new logical session |
| Timeout/logout receives duplicate events | State and counts are not erroneously decremented |
| Login on another node | Applies same subject and policy scope |
| Displaced session still holds JWT or WebSocket | Enforced within defined revocation scope and latency |
| User changes username or another tenant has same email | Does not falsely merge or miss subjects |
| Quota full while shared store fails | Does not silently drop limit via undesigned local fallback |

Choose between rejecting new sessions and replacing old sessions for two groups: learners using phones/laptops and administrators performing sensitive actions. For each group, define quota scope, admission timing, concurrent request handling, session-expiration UX, and responsibilities of related SSO applications.
