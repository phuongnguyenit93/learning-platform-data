# Absolute Timeout

**Absolute timeout** is the maximum time limit of an authenticated session, measured from a milestone defined by policy. In the common model, when an authenticated session is established, the server locks in a deadline; subsequent activity does not automatically push that deadline back.

For example, a session established at 09:00 with an illustrative four-hour limit will lose eligibility for use at 13:00, even if the user continuously sends requests. Four hours here is only data for explanation, not a universal recommendation for every IAM application.

This limit helps prevent a session from existing indefinitely solely due to keep-alive activity, while setting a point requiring reauthentication. It complements session ID protection, MFA, and active revocation; it does not replace resource permission checks or session hijacking incident handling.

After this lesson, learners can identify the right timestamp milestones, distinguish absolute from idle timeout, spot sliding-renewal loop bugs, and describe enforcement in Java applications, tokens, and SSO.

## 1. What Does Absolute Timeout Limit?

Suppose a session ID is stolen. If the system only expires sessions on inactivity, the party holding the ID can send periodic requests to keep the session alive. The absolute limit sets a deadline independent of that activity.

OWASP describes absolute timeout as the maximum limit since the session was created, applying regardless of activity, after which reauthentication is required to establish a new session. Time limit enforcement must reside on the server side. [OWASP — Absolute Timeout](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#absolute-timeout)

In the lesson's model:

```text
absoluteExpiresAt = authenticatedSessionEstablishedAt + absoluteLifetime

absoluteExpired = serverNow >= absoluteExpiresAt
```

`authenticatedSessionEstablishedAt` is the milestone recognized by the server for establishing the authenticated session, not a client-claimed timestamp. At the exact deadline, the example chooses the rule that it has expired; a consistent boundary rule must be used across all components.

An unexpired session can still be rejected earlier if revoked, if the account is disabled, or if it no longer meets policy. Absolute timeout is an upper bound, not a guarantee the session can be used for that entire duration.

## 2. Distinguishing Session Clocks

| Mechanism | Milestone or Primary Data | Does Normal Activity Push the Deadline Back? |
|---|---|---|
| Idle timeout | Most recent valid activity | Yes, per the system's definition of activity |
| Absolute timeout of an authenticated session | Session establishment milestone and locked limit | No |
| Session ID rotation cycle | Time of ID issuance or rotation | May generate a new ID, but does not inherently extend the session |
| Freshness of sensitive authentication | Accepted authentication or supplemental verification event | Changes only after an appropriate authentication event |
| Token expiration | Expiration time of the specific token | New token gets new expiration, yet still depends on session or grant policy |
| Cookie lifetime | Browser cookie storage rules | Does not replace server-side validity decisions |

One terminology point to align: NIST uses **overall timeout** to limit the time since authentication or the previous reauthentication. Successful reauthentication within a session resets both overall and inactivity timeouts in the NIST model. That is an actual reauthentication event, different from a normal request or token rotation. [NIST SP 800-63B-4 — Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b.html#reauthentication)

Therefore, the design must state clearly whether it applies:

- A fixed limit for a specific authenticated session; upon expiration, a new session is established via reauthentication.
- An overall limit allowed to reset after policy-compliant reauthentication.

Do not use the word "absolute" to simultaneously claim a limit does not slide with activity while implicitly allowing background operations to reset it. Two descriptions produce two different behaviors.

## 3. A Timeline Example

Suppose a session has:

```text
Authenticated session established: 09:00
Absolute lifetime:                 4 hours
Idle timeout:                      30 minutes
Absolute deadline:                 13:00
```

The user has steady activity without violating idle timeout:

| Time | Event | Absolute Deadline After Event |
|---|---|---|
| 09:00 | Complete authentication and establish session | 13:00 |
| 10:15 | Read profile via API | 13:00 |
| 11:00 | Rotate session ID per policy | 13:00 |
| 12:50 | Send a valid request | 13:00 |
| 12:58 | Refresh token via non-reauthenticating mechanism | 13:00 for the session in question |
| 13:00 | Send request needing valid session | Old session no longer meets absolute limit |

After activity at 12:50, the idle deadline may be 13:20. However, the earlier effective limit remains 13:00:

```text
effectiveDeadline = min(absoluteExpiresAt, idleExpiresAt)
```

If the session had no activity since 11:00, idle timeout could end the session before 13:00. The two conditions complement each other; there is no need to wait for both to expire.

```mermaid
flowchart TD
    A[Request using session] --> B{Session exists and not revoked?}
    B -->|No| C[Reject using old session]
    B -->|Yes| D{Absolute deadline reached?}
    D -->|Yes| C
    D -->|No| E{Expired due to inactivity?}
    E -->|Yes| C
    E -->|No| F[Check auth level and resource permissions]
    F --> G[Update activity per policy]
```

## 4. Choosing the Right Start Milestone

An application may create an `HttpSession` before the user logs in to hold a shopping cart, CSRF state, or login transaction. The creation time of that object is not necessarily when the authenticated session begins.

For example:

```text
08:30: create anonymous session to display page
09:00: password and MFA complete
09:00: begin authenticated session period per policy
```

If business requirements limit lifetime from authentication, using 08:30 merely because it is `HttpSession.getCreationTime()` miscalculates the scope. Conversely, a system with a specific policy starting from session creation must enforce the exact published policy, without arbitrarily shifting the milestone.

A data model may separate:

```text
logicalSessionReference
authenticatedSessionEstablishedAt
absoluteExpiresAt
lastActivityAt
lastReauthenticationAt
currentSessionIdIssuedAt
status
policyVersion
```

These fields belong to the server. `currentSessionIdIssuedAt` changes when the ID is rotated, whereas `authenticatedSessionEstablishedAt` does not change merely due to ID rotation.

Separating milestones helps avoid three mistakes:

1. Treating an old anonymous session as authentication evidence from an earlier timestamp.
2. Treating every new ID as a new login.
3. Treating every new token as the user having just re-proven identity.

If milestone or expiration data is missing, handle it per corrupted-data or migration policy. Do not automatically assign `now` to all missing records and inadvertently extend old sessions.

## 5. Operations That Do Not Automatically Reset the Absolute Limit

| Operation | Reason Insufficient to Open a New Authentication Window |
|---|---|
| Reloading the page | Only proves the client keeps sending requests |
| Polling or heartbeat | Can run automatically without user interaction |
| Writing a session attribute | An application data change |
| Rotating the session ID | A change of the session's identifier |
| Extending TTL due to activity | Only appropriate for part of idle mechanics if not exceeding absolute limit |
| Refreshing token without reauthentication | Proves right to use refresh token, not fresh presence |
| Receiving a newly issued ID Token from SSO | Issuance time can differ from when user actually authenticated |

Buggy code often takes the form:

```text
onEveryRequest:
    session.absoluteExpiresAt = now + absoluteLifetime
```

If every request sets the deadline to a new interval measured from the present, the mechanism becomes sliding expiration. A user or session hijacker can keep pushing the deadline forward.

A similar bug occurs when the ID is rotated periodically:

```text
rotateSessionId:
    newId = generateId()
    copiedSession.absoluteExpiresAt = now + absoluteLifetime
```

The right approach in a fixed-limit model is preserving the logical session's deadline across ID rotation. Deadline reset policies should only trigger after an allowed reauthentication event, never via a convenient data-copy branch.

## 6. Enforcement Using Server-Side Time

A conceptual processing flow:

```text
session = loadSessionFromTrustedStore(request.sessionCredential)
if session does not exist: handle as unauthenticated

now = trustedServerClock()

if session is revoked:
    reject
if now >= session.absoluteExpiresAt:
    mark/terminate session per session management mechanism
    require reauthentication
if now >= session.lastActivityAt + idleTimeout:
    terminate session due to inactivity
    require reauthentication

check account, authentication level, and resource permissions
update activity if request qualifies as activity per policy
continue permitted processing
```

Do not read current time or deadlines from the client's body, query string, or local storage to make security decisions. UI countdowns only support UX.

Enforce on the request acceptance path, not solely in a periodic cleanup job. A session row still sitting in the database past its deadline must still be treated as invalid.

Nodes must use synchronized time and a unified storage convention, such as `Instant` representing an absolute point in time. Storing UTC avoids timezone confusion, though it does not fix a skewed server clock.

If there is a time skew tolerance, define and control it as part of policy. Do not add a few extra minutes at every layer and inadvertently sum tolerances past the intended limit.

## 7. Java Example: Comparing Fixed Deadlines

The following example illustrates a one-time deadline value and boundary check. It does not replace a framework's filter, session manager, or revocation mechanism:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class AbsoluteSessionDeadline {
    private final Instant expiresAt;

    private AbsoluteSessionDeadline(Instant expiresAt) {
        this.expiresAt = expiresAt;
    }

    public static AbsoluteSessionDeadline establish(
            Clock clock,
            Duration lifetime) {
        Objects.requireNonNull(clock);
        Objects.requireNonNull(lifetime);
        if (lifetime.isZero() || lifetime.isNegative()) {
            throw new IllegalArgumentException("Lifetime must be positive");
        }

        return new AbsoluteSessionDeadline(clock.instant().plus(lifetime));
    }

    public boolean isExpired(Clock clock) {
        return !Objects.requireNonNull(clock).instant().isBefore(expiresAt);
    }

    public Instant expiresAt() {
        return expiresAt;
    }
}
```

Only call `establish` at the permitted point where the authentication window is established. If recreating the object via `establish(clock, lifetime)` on every request, the deadline slides even though the `expiresAt` field itself is `final`.

The comparison uses `!now.isBefore(expiresAt)`, meaning time equal to the deadline is also considered expired. Scenarios to test are immediately before, exactly at, and immediately after the deadline.

`Clock` allows supplying an alternate time source, such as `Clock.fixed`, to test milestones without waiting hours. This is the purpose Java's API describes for replaceable clocks. [Java SE 21 — Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html)

### Note on Jakarta Servlet

`HttpSession.setMaxInactiveInterval(...)` configures the inactivity interval between requests. It does not mean "the session lives at most that many seconds since login." `getCreationTime()` returns when `HttpSession` was created and also does not inherently know the application's business authentication milestone. [Jakarta Servlet 6.1 — HttpSession](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession.html)

Use framework capabilities or store and enforce the server-side authentication milestone per the chosen architecture. When the session expires, invalidation must coordinate both the session record and framework security state; merely deleting a custom attribute may not end the login session.

## 8. TTL, Caching, and Update Contention

A session store may use TTL to delete data. TTL is a storage tool; it only reflects security policy if computed properly and checked consistently.

In a model with both idle and absolute timeouts:

```text
idleExpiresAt = lastActivityAt + idleTimeout
effectiveExpiresAt = min(idleExpiresAt, absoluteExpiresAt)
remainingTtl = max(0, effectiveExpiresAt - now)
```

Do not set the entire record's TTL to a new `absoluteLifetime` on every access. When updating idle TTL, it must still be capped at `absoluteExpiresAt`.

If a cache holds expired session data, the request-accepting component must still check the deadline in the data. If one request reads a session before expiration yet writes it back after an expiration task ran, the write must not revive the session.

Contention example:

```text
12:59:59: A reads session expiring at 13:00.
13:00:00: B detects expiration and invalidates session.
13:00:01: A writes back stale snapshot after updating activity.

Bug: A's write recreates the session as active.
```

Use conditional update rules, versioning, or session store capabilities to prevent recreating invalidated state. Setting a `status` value only in one node's memory does not protect the remaining nodes.

If timeout policy is tightened while sessions are active, define how it applies to old sessions. One illustrative approach takes the earlier of the existing deadline and the deadline computed from the original milestone under the new policy. Do not recalculate from `now` and inadvertently extend an old session.

## 9. Cookies, Access Tokens, and Refresh Tokens Have Separate Lifetimes

Cookie `Max-Age` or `Expires` controls how long the browser retains the cookie per protocol. They are insufficient to invalidate a copy of the session credential held by another client. The server must still check session expiration. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

A JWT access token has an `exp` claim to limit how long the token is accepted per JWT rules. A single token's `exp` does not inherently represent the entire session or grant lifetime policy that produced it. [RFC 7519, Section 4.1.4](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.4)

Suppose a product requires all access rights of a session to terminate at 13:00. If at 12:58 the system mints an access token valid until 13:13 and the API only checks the token, the API may still accept it after the web session has expired.

To meet that requirement, the architecture can choose an appropriate approach:

- Cap token expiration to the remaining lifetime of the bound session or grant per policy.
- Check the related session or grant state when accepting the token.
- Use revocation, introspection, or status information capable of meeting the allowed latency.

Example formula for a design proactively binding tokens to a session:

```text
accessTokenExpiresAt = min(now + tokenLifetime, session.absoluteExpiresAt)
```

This is a design choice to meet that requirement, not a mandatory rule for all OAuth tokens. Some grants are allowed to exist independently of interactive sessions; in such cases, the product must accurately describe the scope of session termination.

Refresh token rotation also does not automatically restart the user's authentication window. If a refresh token chain keeps receiving new deadlines measured from the present without preserving the original boundary when policy requires it, the loop can extend access beyond intended limits.

## 10. SSO and True Reauthentication Requirements

When an application session expires, redirecting the user to the IdP may immediately return an SSO result because the IdP session still exists. Receiving a new assertion or token does not by itself prove the user just interacted and reauthenticated.

In OIDC, `max_age` requests limiting the age of authentication at the OP; when using this parameter, the ID Token must contain `auth_time`. The RP needs to verify the token and evaluate the actual authentication time. `iat` is token issuance time and does not replace `auth_time`. [OpenID Connect Core — Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest)

If the goal is re-verifying the user when overall timeout expires, RP policy and IdP capabilities must coordinate. Do not set `lastReauthenticationAt = now` merely because a callback succeeded without checking whether it met reauthentication requirements.

Freshness requirements and authentication level requirements are also two different things. A very recent authentication that is weaker than what policy requires may still be insufficient. Values like `acr` and `amr`, if used, must be interpreted per the IdP and trust agreement.

When reauthentication satisfies requirements, the system may establish a new authenticated session or reset the overall period per the chosen model, while applying appropriate session ID rotation rules. This is an evidence-backed state transition, not an extension due to activity.

A step-up solely to confirm a specific transaction does not inherently reset deadlines for all sessions. One must determine whether policy treats that result as reauthentication for the session in question or scoped only to that action.

## 11. In-Flight Requests and User Experience

Session expiration does not turn back time to cancel an operation accepted earlier. Checkpoints must be defined according to business sensitivity.

For example:

- A short read request may be checked when processing begins.
- A sensitive command may need re-checking before an irreversible commit point.
- An already-accepted background task may continue under a separate authorization and tracking mechanism.
- WebSockets or long-lived connections need policies for checking or terminating after expiration, not only checking at handshake.

No single cookie invalidation automatically cancels all running work. The behaviors above must be designed around authority and task lifecycles, avoiding leading users to believe every effect stops in the exact same millisecond.

The UI can display warnings before expiration and allow starting reauthentication. However, a "Continue" button that only sends a heartbeat must not be used to reset absolute timeout without required authentication evidence.

When users are filling out forms, balance draft saving with data protection. Do not stash passwords, OTPs, or sensitive data in browser storage just to restore after login. After reauthentication, also do not automatically re-execute a sensitive command without ensuring the context and intent remain valid.

With multiple tabs, expiration of the same session must yield consistent server results. A tab showing remaining time due to a throttled timer must not cause APIs in that tab to continue accepting an expired session.

## 12. Auditing and Scenarios to Verify

An expiration event might record:

```text
eventType: SESSION_EXPIRED
reason: ABSOLUTE_TIMEOUT
sessionReference: reference code not usable as bearer credential
subjectId: session subject
absoluteExpiresAt: applied deadline
observedAt: time system detected or processed
policyVersion: relevant policy
```

`observedAt` may be later than the deadline if no request arrived at the deadline or a cleanup task ran afterward. This does not mean the session was usable during the waiting window. Distinguish logical expiration, detection time, and data deletion time.

Do not place real session IDs, cookies, or full tokens in logs for timeout correlation. Permissions to view audits and permissions to change session policies must be separated per the principle of least privilege.

The following scenarios help verify understanding:

1. Continuous activity only updates the idle deadline, not pushing back the absolute limit of the session in question.
2. At the exact deadline, all nodes use the same accept/reject rule.
3. Rotating the session ID preserves the logical session's deadline unless permitted reauthentication occurred.
4. Cookie still sent by browser yet expired session is still rejected.
5. `setMaxInactiveInterval` is not mistaken for an absolute lifetime setting.
6. TTL or stale snapshots do not revive an expired session.
7. Refresh tokens and access tokens do not inadvertently exceed a session limit the product committed to enforcing on them.
8. A new SSO callback is not automatically counted as a fresh user authentication.
9. Valid reauthentication establishes a new milestone per policy, whereas a heartbeat does not.
10. Long requests, background tasks, and long-lived connections are handled at designed checkpoints.

The value of absolute timeout lies in maintaining a security-meaningful time boundary. That milestone must be server-managed, never slide on normal activity, and only change upon an authentication state transition genuinely permitted by policy.
