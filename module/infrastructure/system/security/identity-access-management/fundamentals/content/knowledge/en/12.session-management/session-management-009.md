# Session Rotation — Rotating Session Identifiers

An application creates a session when a visitor opens the login page. After the user enters the right password and completes MFA, the application keeps using the exact original session ID. If an attacker already knew or imposed that value before login, that value can become the means to use the victim's authenticated session.

**Session rotation** is replacing a session's binding value or secret identifier with a new value, while controlling the validity of the old value and the context carried forward. In this lesson, the focus is web sessions using cookies containing opaque session IDs with server-side state.

In IAM, rotation protects boundaries between authentication and privilege levels. It must coordinate with MFA, lifetime management, session revocation, SSO, and authorization. Merely changing a string in a cookie does not prove old access privileges have lost validity.

After this lesson, learners can choose when to rotate, distinguish rotation from renewal or reauthentication, use appropriate Servlet/Spring mechanisms, and explain bugs when multiple requests race.

## 1. What Does Rotation Change, and What Must Stay Separate?

A logical session may have context such as subject, tenant, authentication time, and expiration. The session secret is the value the client presents to use that context. Rotation can swap the secret while continuing part of the session context.

```text
Before rotation:
    secret S0 → logical session L, generation 0

After rotation:
    secret S1 → logical session L, generation 1
    secret S0 is no longer usable per defined validity rules
```

`S0`, `S1`, and `L` are illustrative symbols only. They are not how real values are generated. A stable internal reference like `L` must also never be accidentally accepted as a secret in place of `S1`.

| Operation | What Changes | What Cannot Be Automatically Inferred |
| --- | --- | --- |
| Session rotation | Secret/ID or session binding generation | User just reauthenticated |
| Activity update | Idle timeout related data | Overall limit can be arbitrarily extended |
| Reauthentication | Authentication evidence re-supplied and verified | All other sessions of the same account are elevated |
| Step-up | Context meets new or stronger authentication requirements | Merely rotating ID satisfies MFA |
| Logout/revocation | Session is ended within chosen scope | Rotating current ID revoked all copies |
| Refresh token rotation | OAuth refresh token is replaced during token issuance | App session cookie or IdP session also rotated |

RFC 9700 describes refresh token rotation as a mechanism to protect refresh tokens, including lineage between successive values to detect reuse. That is a different object and process from rotating a web application's session ID. [Source: RFC 9700, Section 4.14.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2)

A system may use both, yet must enforce each mechanism in the right place. Rotating `JSESSIONID` does not automatically invalidate refresh tokens accepted by the authorization server.

## 2. Why Is Rotation Important at the Login Boundary?

### 2.1. Session Fixation

In session fixation, an attacking party tries to get the victim to use an ID they already knew before the victim authenticates. If the ID remains unchanged after login, that known secret can continue carrying the new privileges.

```mermaid
sequenceDiagram
    participant X as Attacking Party
    participant B as Victim Browser
    participant A as Application
    X->>B: Try to impose or share a known ID
    B->>A: Pre-login access with S0
    B->>A: Complete authentication per policy
    A->>A: Switch to S1 and authenticated context
    A-->>B: Issue new cookie S1
    X->>A: Attempt to use S0
    A-->>X: Disallow S0 from using post-auth privileges
```

OWASP recommends changing the session ID after privilege level changes, especially during login, to prevent session fixation. The old ID must not continue to be used for the changed privilege context. [Source: OWASP — Renew the Session ID After Any Privilege Level Change](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change)

The key point is the privilege boundary. If the application switches the cookie to S1 yet still lets S0 resolve to the same authenticated context, rotation has not severed the access path using the old secret.

### 2.2. Limits Against Session Hijacking

Rotation can render an old copy unusable. However, one should not promise that periodic ID rotation will evict every attacker holding a session.

If an attacker can still read the new cookie via malware or an ongoing leak path, they can obtain S1. If the system allows anyone holding S0 to exchange it for S1, they can even follow the rotation chain without stealing again.

When a session is suspected of compromise, decisions may require revocation and reauthentication with appropriate evidence. Pure rotation generates no fresh evidence of who controls the session.

## 3. Choosing Rotation Timing by Event

| Event | Considerations |
| --- | --- |
| Transition from anonymous to authenticated | Issue new session binding after required authentication steps |
| Completing MFA or step-up | Separate prior context from context with fresh evidence if design requires |
| Entering or leaving privileged mode | Control ID, permissions, and session data at the change boundary |
| Switching account, tenant, or impersonation mode | Scrub unauthorized carryover context, not just rotate ID |
| Periodic renewal | Define interval, handoff, concurrency handling, and old ID |
| Password change or MFA reset | Determine which sessions are revoked/reauthenticated; not just rotate open session |
| Logout | End session and related IDs; do not create a new authenticated generation |

Not every event necessarily uses the same function or policy. For instance, a multi-step login flow may have a limited pre-MFA session. Regardless of how many times the ID rotates, that session must still not call APIs requiring MFA until required evidence is verified.

When downgrading privileges or ending impersonation, retained context must also be controlled. Rotating the ID while keeping old privileges in the security context fails to enforce the privilege-reduction decision.

### Do Not Rotate After Every Request by Default

A page may send many parallel requests. Changing the ID on every response can create competing generations, out-of-order cookie errors, and heavy session-store write load.

The design needs reasons for when to rotate: authentication boundaries, privilege changes, or policy-based renewal. More frequent rotations do not automatically prove higher protection.

## 4. Rotation Must Not Erase Authentication History

An illustrative context may separate milestones:

```text
logical_session_ref: internal-session-reference
generation: 4
subject_ref: internal-subject-reference
authentication_time: timestamp when evidence was verified
last_activity_at: timestamp of policy-recognized activity
last_rotation_at: timestamp of most recent session binding rotation
overall_expires_at: overall deadline established by policy
revoked_at: null
```

Updating `last_rotation_at` does not mean `authentication_time` may be updated. Similarly, creating a new record to hold S1 should not inadvertently reset all limits as if the user just logged in.

NIST distinguishes overall timeout and inactivity timeout; successful reauthentication can reset both per the guideline's rules. ID rotation itself is not a reauthentication event. [Source: NIST SP 800-63B-4 — Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b.html#reauthentication)

For example, a product mandates reauthentication after at most 8 hours and ID renewal every 30 minutes. These are illustrative parameters, not a standard configuration for every application.

```text
Hour 0:   authentication complete.
Hour 0.5: rotate S0 → S1, no new authentication evidence.
Hour 1:   rotate S1 → S2, no new authentication evidence.
Hour 8:   must still enforce reauthentication requirement per policy.
```

If every ID rotation adds another 8 hours without checking fresh evidence, renewal defeats the overall limit. Anyone holding a session could keep extending access.

Changing cookie `Max-Age` also does not fix this issue. Context acceptance duration must be enforced by the verifier or server, not solely by whether the browser decides to keep sending the cookie.

## 5. Designing Transitions in the Session Store

### 5.1. Invariants to Preserve

With a custom-built rotation mechanism for opaque sessions, conditions such as the following must be defined:

- New secret is generated by an appropriate cryptographic random mechanism, not predictably derived from the old ID.
- Only permitted context is carried over to the new generation.
- Old ID does not continue accessing new privileges contrary to handoff policy.
- Overall limit, authentication trail, and revocation status are not cleared by rotation.
- Two concurrent operations do not create branches that simultaneously hold unintended privileges.
- Logout or revocation is not invalidated by a pending rotation operation.

In framework/container applications, prefer the mechanism provided by the framework and understand its contract. Invariants still require inspection at integration points such as shared session stores, caches, or custom authentication.

### 5.2. Pseudocode for a Conditional Transition

This is a mental model for custom session stores, not an instruction to replace the Servlet container's internal mechanism:

```text
Identify rotation-permitted event and verified context.
Prepare a new secret using CSPRNG.

In an atomic session-store operation:
    Read logical session and generation presented by request.
    Check still active, unexpired, and unrevoked.
    Check expected generation and event conditions.
    Create new binding attached to permitted context.
    Increment generation and terminate old binding validity per policy.
    Preserve timestamps not allowed to reset.
    Persist a state transition with deterministic outcome.

After store confirms success:
    Return new cookie over appropriate channel.
    Do not expose secrets in logs or diagnostic content.
```

If writing S1 succeeds yet the response fails to reach the client, the client may lose the ability to continue using S0. The system needs a controlled recovery path, such as reauthentication, rather than making S0 valid indefinitely to avoid any UX errors.

When keeping tombstones or generation history to detect reuse, do not keep plaintext secrets in logs. Internal history must be bounded and must not become an endpoint that exchanges old IDs for new IDs.

### 5.3. Rotating Only Lookup Keys Is Not Enough for Every Architecture

In a multi-node cluster, one node may still cache S0 after the primary store switches to S1. The system must know which node is authoritative for validity and how caches are refreshed.

Sticky sessions may assist routing but do not by themselves prove revocation validity on other nodes or after failover. Actual serving paths must be tested, not merely observing a new record in the primary store.

## 6. Java Servlet: getSession(true) Differs from changeSessionId()

`HttpServletRequest.changeSessionId()` rotates the ID of the session currently bound to the request. This method has existed since Servlet 3.1 and throws `IllegalStateException` if no session exists. `getSession(true)` only creates a new one when needed; if a session already exists, it returns that session. [Source: Jakarta Servlet — HttpServletRequest](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletRequest.html#changeSessionId())

Therefore, the following snippet does not guarantee rotation:

```java
// May return the exact old session, with the same ID.
request.getSession(true);
```

Illustrative snippet for ID handling in an application-managed Servlet flow:

```java
import jakarta.servlet.http.HttpSession;

// Assumes required authentication steps have been verified by server.
// This snippet only illustrates session mechanics, not login implementation.
HttpSession existing = request.getSession(false);

if (existing == null) {
    request.getSession(true);  // No session yet: create new context.
} else {
    request.changeSessionId(); // Session exists: rotate identifier.
}
```

Do not additionally call this inside a success handler merely to "be extra sure" when the framework already handles rotation. Identify which component owns the state transition to avoid double rotation and breaking session-ID-tracking integrations.

### Rotating ID Does Not Scrub All Attributes

`changeSessionId()` reuses the existing session rather than creating a clean session. Retained data still requires an appropriate trust level.

For example, language preference can be carried forward if validated. However, an attribute carrying roles, tenant, or `mfaVerified` status must not be taken from arbitrary anonymous data and kept after login.

If the application chooses to destroy the old session and create a new one, decide the list of data allowed to transfer. Copying every attribute can drag along improper context; copying nothing can lose necessary business state. This is a data boundary decision, not a choice based solely on API names.

ID rotation also does not replace principal management, security context, or resource authorization. Those parts must be handled by the appropriate authentication/authorization flows.

## 7. Spring Security: Let the Session Strategy Do Its Part

Spring Security has built-in session fixation protection in login flows. Documentation describes `changeSessionId`, `newSession`, and `migrateSession` with differing session/attribute handling. [Source: Spring Security — Session Fixation Protection](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html#ns-session-fixation)

The following example illustrates choosing `changeSessionId` in Servlet-based Spring Security configuration. The bean is placed in an appropriate configuration class; account sources and other login components are configured separately.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .sessionManagement(session -> session
            .sessionFixation(fixation -> fixation.changeSessionId()));

    return http.build();
}
```

This configuration expresses the strategy for the form login flow; it does not implement MFA, fine-grained resource authorization, or every product step-up event. Do not infer that a custom controller manually assigning authentication passes through the exact same process.

When writing custom authentication flows, integrate the session management mechanism and persist the security context per the exact framework version. Merely setting a principal in one request and manually editing cookies does not guarantee state is properly restored on the next request.

CSRF tokens are also artifacts with their own lifecycle. Retaining or reissuing them during state transitions depends on how the framework manages them. Ensure forms receive the current state; do not disable CSRF just to fix an error after rotation.

## 8. Concurrent Requests and Out-of-Order Responses

### 8.1. Two Requests Simultaneously Trying to Rotate S0

A browser may send A and B both carrying S0:

```text
A: reads S0, generation 5, active state.
B: reads S0, generation 5, active state.
A: wants to transition to S1.
B: wants to transition to S2.
```

If both are written unconditionally, the store might keep two valid branches or the last response might set a cookie the store no longer accepts.

A custom design can use compare-and-set on generation and state, appropriate locking, or an equivalent mechanism so only one transition wins. The other side needs a deterministic outcome; never reinitialize an authenticated session from a stale snapshot.

For events like completing MFA, event evidence consumption must also be controlled. Do not merely let one cookie win while the same evidence is reused to create multiple distinct privileged contexts contrary to design.

### 8.2. Old Response Overwriting New Cookie

Request B may start before rotation yet return a response after A. If B rewrites the old cookie or handles an error by improperly deleting the new cookie, the user may lose their session.

Test response ordering and how cookies are written across containers, proxies, and custom code. Client-side coordination can help reduce contention, yet validity decisions must still be protected by the server because the client is not a trusted source.

A UX bug should not be fixed by letting every ID that ever existed remain usable. If transition support is needed, it must have an explicit scope and duration.

## 9. Grace Periods and Races with Logout

### 9.1. Grace Periods Must Not Open a Path to New Privileges

Periodic renewal can be designed with a short handoff window to handle in-flight requests. OWASP describes a safety interval and also notes the race where a party holding the old ID obtains the new ID before the user. [Source: OWASP — Renewal Timeout](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renewal-timeout)

When evaluating that mechanism, answer:

- What is S0 accepted for during the handoff window?
- Who gets to receive S1, and what evidence is required beyond knowing S0?
- When is S0 definitively eliminated?
- Does this window preserve overall limits and revocation state?

In particular, S0 from before login or before a privilege-elevation step must not be exchangeable for S1 carrying new privileges merely by presenting S0. Doing so reconnects the exact boundary rotation is meant to protect.

A handoff window is also a limit on protection claims. While S0 remains accepted, a copy of S0 can still hold value within that scope; do not claim the old secret has been completely invalidated.

### 9.2. Rotation Must Not Revive a Logged-Out Session

Consider the event sequence:

```text
1. A reads active session and prepares rotation.
2. B performs logout, marking session revoked.
3. A proceeds to write new generation from data read in step 1.
```

If step 3 does not check current status/version, a terminated session can be recreated. A successful logout then no longer means what the user expects.

One protection in a custom store is allowing rotation to write only when the session is still active and the version still matches. Logout changes status/version, causing the write from the stale snapshot to fail. No session-saving path should bypass terminated state to restore privileges.

Logout scope must cover all IDs of the same logical session per design, including generations still accepted during handoff. Deleting only a current key while aliases or pending renewal requests can reissue secrets leaves an access path open.

## 10. Boundaries with SSO, Privileges, and Incidents

### Local Sessions and IdP Sessions

An application may rotate its local session cookie after receiving an authentication result from the IdP. That does not mean the IdP's cookie or every other SSO application's cookie rotated.

If policy requires fresh evidence, receiving a new assertion or response does not by itself prove the user just re-entered a factor. The application must evaluate authentication information provided by the trusted issuer per the integration contract, rather than treating local rotation time as authentication time.

### RBAC/ABAC Permissions

Rotation does not automatically re-fetch current permissions from the policy source. If the application keeps carrying a stale role snapshot into the new session, the user may retain revoked privileges.

When switching tenants or admin mode, define which attributes may be reused and which permissions must be re-evaluated. A new session ID does not make client-supplied permission data trustworthy.

### Credential Reset and Suspected Compromise

After a password change or MFA reset, the system may need to revoke multiple related sessions and artifacts per policy. Rotating the current browser's ID does not end sessions on other devices or already-issued access tokens.

If a session secret is suspected stolen, the leak cause must be evaluated. Rotation will not solve a proxy still logging cookies, a malicious script still running, or an endpoint still returning session secrets in diagnostic responses.

Workload credentials, token signing keys, and API keys have separate lifecycles. Do not describe rotating a human's session cookie as having rotated those secrets.

## 11. Auditing Without Logging Session Secrets

A rotation event can contain stable internal references and generation numbers instead of session secrets:

```text
event_type: SESSION_ROTATED
logical_session_ref: internal-session-reference
subject_ref: internal-subject-reference
reason: AUTHENTICATION_COMPLETED
previous_generation: 5
current_generation: 6
authentication_context_ref: verified-context-reference
policy_version: session-policy-v2
```

Do not write S0, S1, full `Cookie` headers, or `Set-Cookie` headers into routine logs. If using a correlation reference, ensure that reference is never accepted as a login credential.

Metrics can track successful rotations, generation conflicts, old ID usage, and store write errors. Labels should be reasons and outcome categories, not user IDs or session secrets.

A request using S0 after rotation may be an in-flight request or a sign of unauthorized reuse. Consider context before concluding, while still enforcing the prescribed validity rules.

If caches or multiple deployment regions exist, monitor how fast changes take effect at verifiers. One cannot conclude the mechanism works everywhere merely from seeing one `SESSION_ROTATED` log on the login-handling node.

## 12. Scenarios to Verify

| Scenario | Target Outcome |
| --- | --- |
| Anonymous session exists before login | After auth, prior ID cannot use new privileges |
| Calling only `getSession(true)` when session exists | Do not mistake returning old session for rotation |
| Login fails | No session with authenticated privileges is created |
| Awaiting MFA | Any ID at this stage remains bound by pre-MFA restrictions |
| Step-up completes | New context matches evidence; old ID does not inherit new privileges |
| Sensitive attribute existed before login | Not retained as trusted permission data merely because ID rotated |
| Multiple renewals without reauthentication | Overall limit and auth time are not improperly extended |
| Two requests rotate concurrently | No unintended privilege branches or indeterminate cookies |
| Old response arrives after rotation response | Does not inadvertently overwrite new state with old data |
| Logout races with rotation or session-save | Does not recreate authenticated session after logout |
| Old ID within grace period | Strict scope/limit; cannot escalate to new privileges |
| Another node still caches old ID | Verification validity matches architectural guarantees |
| New cookie fails to reach client | Deterministic outcome and recovery path, not keeping old ID indefinitely |
| Account permissions were revoked | Rotation does not restore stale privilege snapshot |
| Only rotating local cookie in SSO | Do not claim all IdP sessions or tokens rotated/revoked |
| Tracing, access logs, and error handling enabled | Do not leak secrets before/after rotation |

Race cases must pass through actual container/session store mechanisms. A unit test merely checking that two ID strings differ does not prove fixation protection, revocation, or post-logout recovery safety.

## 13. Synthesis Scenario

An administrative portal has an anonymous session storing UI language. A user completes login and MFA. The system transitions to a new session binding, keeping valid UI data while building the permission context from verified authentication results.

While the page has multiple parallel requests open, periodic policy requires ID renewal. The session mechanism ensures a deterministic transition outcome, does not reset the MFA timestamp, and does not infinitely extend the overall limit.

The user clicks logout while a renewal request is still processing. The session store marks termination against the current version; the pending request cannot write back an active generation from stale data. Other IDs usable for the same logical session also cannot continue exchanging for new secrets.

A sound design must control all three parts: the new secret is issued for the right context, the old secret loses validity properly, and every state transition respects time limits and revocation decisions. That is the practical meaning of session rotation in the IAM access lifecycle.

## References

- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [Jakarta Servlet 6.1 — HttpServletRequest.changeSessionId](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletRequest.html#changeSessionId())
- [Spring Security — Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b.html#session-management)
- [RFC 9700 — Refresh Token Protection](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14)
