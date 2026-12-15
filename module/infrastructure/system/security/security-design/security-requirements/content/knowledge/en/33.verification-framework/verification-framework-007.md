# Session Management Requirements — Specifying and Verifying Session Lifecycles

## 1. What Does Session Management Need to Protect?

**Session management** is the mechanism that binds interactions to an authenticated context, maintains that context within allowed limits, and invalidates it when security conditions are no longer met.

One successful login does not solve the whole lifecycle. The system still needs to know which session a subsequent request belongs to, whether the session remains valid, whether the principal is still permitted to act, what current permissions apply, and whether the session was logged out or revoked elsewhere.

In the **Verification framework** chapter, under module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, the objective is to turn "sessions must be secure" into requirements with scope, enforcement points, measurable thresholds, failure behaviors, and test evidence. This lesson links authentication, authorization, data, logging, and recovery to a verifiable session lifecycle.

After this lesson, learners should be able to:

- Identify session types, credentials, and trust boundaries for each client/channel.
- Specify creation, ID rotation, usage, timeouts, step-up, logout, and revocation.
- Distinguish cookie expiration from server-side session invalidation.
- Test races, multiple replicas, caches, long-lived connections, and post-restore states.
- Build a requirements–design–test–evidence matrix instead of checking only a few cookie flags.

Header names, schemas, and thresholds in this lesson are illustrative profiles, not defaults for every product or claims of compliance with a specific standard. When mapping to an external framework, lock version, scope, and each control with corresponding evidence.

## 2. Concepts and Profiles to Distinguish

| Concept | Meaning | What Cannot Be Inferred Automatically |
| --- | --- | --- |
| Session ID | Value enabling the receiver to look up or verify session context | Having the right ID means all business operations are permitted |
| Opaque session | ID carrying no client-readable permissions; state is managed server-side | Server-side data is automatically safe if replicas/caches skip revocation checks |
| Access token | Credential accepted to access a resource/scope | Deleting cookies or revoking refresh tokens invalidates all access tokens immediately |
| Refresh token | Credential requesting further access tokens per contract | Allowed to act as an unbounded admin session |
| Authentication context | Subject, auth method/level, and evidence timestamp | Client-asserted fields prove strong authentication |
| Step-up/reauthentication | Additional verification for operations needing higher or fresher assurance | Automatically resets all timeouts or elevates all privileges |
| Session revocation | Decision removing rights to use a session within a defined scope | Previously accepted side effects automatically roll back |
| Session cookie | Cookie transporting a credential or session reference | Closing the browser guarantees server sessions or all token copies are deleted |

The primary profile in this lesson is a web application using opaque session IDs via cookies, with authoritative server-side state. Mobile/API clients, SSO, and self-contained tokens may require separate profiles; never apply cookie flags as a protection mechanism for a bearer token sent another way.

Session verification and business authorization are two related yet distinct steps. A valid session supplies only a trusted subject/context. APIs must still check tenant, object, operation, and current business state.

## 3. Threat Model and Trust Boundaries

### 3.1. Assets and Assumptions

Assets include session credentials, authentication context, account/tenant data, permissions to cause business side effects, revocation state, and audit evidence.

Assume actors can send arbitrary requests, choose an ID pre-login, retain previously exposed tokens, replay requests, access a low-privilege account, or exploit uncontrolled inputs/scripts. Clock, cache, replication, and restore failures can also bring old sessions back into operation.

A valid session ID is typically a bearer credential: whoever holds it can exercise the privileges allowed by the session mechanism under corresponding conditions. Never assume an unguessable ID suffices if it leaks via URLs, logs, scripts, or compromised devices.

```text
Browser/client
  [untrusted self-asserted data and timestamps]
           |
           | protected transport + profile-compliant credential
           v
Ingress / application / session middleware
  [cookie/header parse, lookup, time, and auth context]
           |
           v
Authoritative session store + account/security state
  [ACTIVE/REVOKED, expiry, epoch, current permissions]
           |
           v
Authorization at API / object / tenant / operation
           |
           v
Business side effects + audit
```

Long-lived connections, downstream workers, and gateways also need clear enforcement boundaries. Checking a session at connection establishment does not guarantee subsequent messages remain permitted.

### 3.2. Threat Scenarios

| Risk ID | Scenario | Consequence | Requirement Direction |
| --- | --- | --- | --- |
| SER-01 | Session ID guessable or derivable from user/time | Session hijack without knowing login credentials | CSPRNG, entropy, and no predictable identifiers |
| SER-02 | Attacker picks ID pre-login; host keeps it post-login | Session fixation | Issue new ID and invalidate old binding on auth/privilege change |
| SER-03 | Token appears in URL, logs, or unprotected channel | Bearer credential leak and replay | Transport per profile, secure cookies/channels, minimal logging |
| SER-04 | Client modifies expiry/last activity or heartbeat keeps session alive | Session persists past expected bounds | Server time and independent idle/absolute lifetimes |
| SER-05 | Logout only clears cookie; old token stays valid | Session reuse after logout | Server-side invalidation and checks at all enforcement points |
| SER-06 | Replica/cache keeps ACTIVE state after revoke | Continued new authorizations | Propagation/cache budget and cross-replica testing |
| SER-07 | Session keeps old privileges after account lock/role change | Out-of-policy reads/writes | Account state/epoch and current authorization |
| SER-08 | Cookie sent on requests not initiated intentionally by user | CSRF causing effects under victim identity | CSRF mechanism and appropriate origin/request checks |
| SER-09 | XSS reads token or uses browser to send cookie-bearing requests | Hijacking or in-session actions | Restrict credential reads and independent XSS/input/sink controls |
| SER-10 | Self-asserted step-up or stale proof | Sensitive operation lacks required authentication | Sourced auth context/freshness and operation binding |
| SER-11 | Concurrent refresh/retry or login creates inconsistent state | Duplicate privilege issuance, quota bypass, or reviving old tokens | Atomic state transitions and concurrency/replay contract |
| SER-12 | WebSocket/stream continues after session expires | Data/effects continue past bounds | Message checks or connection closure within budget |
| SER-13 | Restore brings back pre-revocation sessions/epochs | Old privileges resume working | Restore revocation state properly or force reauthentication |
| SER-14 | Trusting IP/User-Agent as session identity | Locks out legitimate users or misses attacker on shared network | Supplementary risk signal, not credential/context replacement |

### 3.3. Security Invariants

1. Only system-issued credentials within the proper profile bind to a valid session context.
2. Login/privilege transitions do not preserve usability of a fixated ID per contract.
3. No new authorizations occur from expired, revoked, or no-longer-permitted account sessions past published validity bounds.
4. Unauthorized activity and client-asserted signals do not extend session lifetime.
5. A valid session does not substitute for object/tenant authorization or fresh step-up proof.
6. Infrastructure failures and restores do not turn unverified sessions into ACTIVE.

## 4. Requirement Profile per Session Type

| Category | Details to Lock Down |
| --- | --- |
| Client/channel | Browser, mobile, API, SSO, gateway, WebSocket; which profile uses which credential |
| Session creation | Successful auth preconditions, ID source, migrated anonymous data if any |
| Transport | Appropriate cookie/header, origin/host/path, transit protection, and prohibited channels |
| State | Authoritative store, lookup, auth time, last activity, absolute/idle deadlines, and epoch |
| Permissions | Subject, tenant, auth strength, operations needing step-up, and current permission source |
| Invalidation | Single-session/all-session logout, account lock, credential reset, role change, and revoke |
| Distribution | Replicas/caches/gateways, long-lived connections, state freshness, and new-auth blocking budget |
| Concurrency | Competing login, rotate, refresh, activity, and logout; concurrent session limits |
| Data/audit | Where secrets live, logged metadata, session viewing/management permissions |
| Recovery | Session store faults, time-source faults, restore, policy revision, and reopening conditions |

Having a library/framework with session middleware does not resolve these decisions automatically. Inspect effective configuration and behavior, including when both gateway and application participate in verification.

## 5. Illustrative Time and Lifecycle Profile

### 5.1. Example Thresholds

| Attribute | Illustrative Value | Applicability Conditions |
| --- | --- | --- |
| Session ID | 32 random bytes from CSPRNG, unpadded base64url encoding | Server-issued opaque ID, containing no client-assertable user/role/tenant |
| Idle timeout | 20 minutes | From valid activity of a type server-classified as extending idle |
| Absolute lifetime | 8 hours | From session auth time/anchor; traffic or ID rotation does not reset it |
| Step-up freshness | 5 minutes | For sensitive operations per verified proof, while session remains valid |
| Revocation bound | At most 30 seconds from revoke commit to blocking new authorizations at all in-scope points | Must account for caches, replicas, gateways, and long-lived channels |
| Allow-decision cache | Max 5 seconds and only when evidence remains sufficiently trustworthy | Never fall back to infinite ACTIVE when store is unreadable |
| Concurrent sessions | Max 5 ACTIVE sessions per account within locked scope | Atomic slot checking/allocation across replicas |

Values are example risk decisions requiring service owner approval. Products may need different profiles; changing thresholds requires re-checking boundary tests and revocation bounds.

### 5.2. Idle and Absolute Do Not Replace Each Other

Notation:

```text
auth_at          = server-recorded authentication/session anchor timestamp
last_activity_at = last valid server-recognized activity
now              = trustworthy timestamp at decision point

absolute_due = auth_at + 8 hours
idle_due     = last_activity_at + 20 minutes

Time condition holds only when:
    now < absolute_due
    and now < idle_due
```

At exactly either deadline, the session no longer meets this profile's time conditions. Never round or truncate fractions to grant unintended extra time.

Rejected requests, pings/heartbeats, or a client-sent `interactive=true` field do not extend idle time. The server must define which activities count and update them under control. An attacker holding a valid token can still generate allowed activity; idle timeout does not prevent all stolen-token usage, so absolute lifetime and revocation remain necessary.

Rotating an ID changes only the credential/binding per contract, not `auth_at` to now. If policy allows starting a new lifecycle after full reauthentication, fresh authentication proof and an explicit decision are needed; step-up for one operation does not default to resetting every clock.

### 5.3. Server-Side Lifecycle

```text
No authenticated session
  → successful auth + new binding/ID creation
  → ACTIVE
       ├→ valid activity: bounded idle update
       ├→ step-up/privilege change: transition + rotation per policy
       ├→ idle or absolute expiry: no new authorizations allowed
       ├→ logout/revoke/account event: REVOKED
       └→ insufficiently trusted state: block per policy, never infer ACTIVE
```

Deleting an expired row for cleanup and denying use of an expired session are two different things. Never wait for cleanup jobs before enforcing deadlines. Revocation/epoch evidence must be retained long enough for any credentials or state copies that may still surface per contract.

## 6. Verifiable Requirement Set

| ID | Requirement | Owner | Passing Evidence |
| --- | --- | --- | --- |
| SMR-01 | Every client/channel must have an approved session profile, credential, state/time source, auth context, lifecycle, and enforcement points. | Architecture/IAM | Complete browser/API/gateway/long-connection inventory and profile contracts without omitting side channels |
| SMR-02 | Opaque IDs must be server-issued from CSPRNG; example profile uses 32 random bytes, never derived from user/time/counter. Never auto-create sessions from client-chosen IDs. | App/IAM | Generation/representation inspection and unknown-ID handling; sampling IDs is not sole proof of entropy |
| SMR-03 | Credentials travel only over permitted channels/profiles. Example cookie uses Secure, HttpOnly, suitable SameSite, exact host/path; never transmit IDs in URLs or logs. | App/browser | Inspect requests/responses via actual browser/proxy and log/trace channels; zero credentials on prohibited paths |
| SMR-04 | Upon login and policy-defined privilege transitions, issue new binding/ID, appropriately invalidate old binding, and prevent fixation. | IAM/app | Pre-login ID never becomes an authenticated session; old token fails after transition takes effect |
| SMR-05 | 20-minute idle and 8-hour absolute lifetimes must be enforced server-side independently; deny at deadline. Only approved valid activities extend idle; traffic/rotation never resets absolute. | App/platform | Tests just inside/at/just past both boundaries, pings, denied requests, and concurrent activity updates |
| SMR-06 | Logout/revoke must invalidate server-side and block new authorizations across all replicas/gateways within 30s of commit per profile. Max-5s allow cache must never extend blindly when state is stale. | IAM/platform | Replay old token at all points post-cutoff; reconcile revoke commit, cache/state, and actual decisions |
| SMR-07 | Valid sessions must still pass account state, current permissions, tenant/object checks, and business conditions; never trust client-asserted roles/tenants. | App/IAM | Locked accounts, stale roles, swapped tenants/objects, and out-of-scope APIs produce no unauthorized effects |
| SMR-08 | Operations needing step-up must verify auth level/method and fresh proof per policy; e.g., freshness under 5 minutes, session still valid, proof bound to exact subject/context. | IAM/app owner | Forged, wrong-user/context, future/stale proofs, or expired sessions fail sensitive ops |
| SMR-09 | For browser cookies, state-changing requests need suitable CSRF/origin defenses; cookie flags do not replace CSRF or XSS controls. | App/browser | Test cross-site requests, disallowed origins, missing/invalid tokens/context, and in-scope XSS-related sinks |
| SMR-10 | Credentials must be protected at rest/in access; opaque profiles may store lookup digests instead of raw IDs; metadata modifiable only by authorized services. Never expose bearers via audit/session management. | IAM/data | Inspect store, backups, session-list APIs, logs/debug; zero raw IDs/secrets in prohibited places |
| SMR-11 | Example cap of 5 ACTIVE sessions/account must have clear scope and atomic handling; on overflow, policy specifies rejection or which session is revoked. | IAM/platform | Concurrent logins across replicas do not exceed cap; session listing/management never leaks session credentials |
| SMR-12 | If supporting refresh, remember-me, or SSO, specify lifetime, rotation/replay, logout/revoke scope, and external dependencies. Never claim stateless tokens are instantly revoked just because cookies were cleared. | IAM/integration | Old tokens, concurrent/replayed refreshes, and local/upstream logout match contract |
| SMR-13 | WebSockets/streams/long connections must re-check continuation permissions or close within approved bounds upon expiry/revoke; heartbeats do not auto-extend sessions. | Platform/app | Connections opened before logout cannot keep reading/writing past cutoff; checks messages and current rights |
| SMR-14 | Account lock, credential/MFA reset, or permission changes must define clear revocation/epoch/rotation rules for affected sessions. | IAM/account owner | Old sessions/role snapshots fail out of policy; issuing new sessions requires suitable auth proof |
| SMR-15 | Insufficiently trusted state/time/config must take the error path, never falling back to authenticated/ACTIVE or relying indefinitely on cache. | Platform/IAM | Inject store faults, stale caches, skewed clocks, and invalid records; zero authorizations without evidence |
| SMR-16 | Audits/metrics must distinguish create/rotate/expire/revoke/deny/step-up, attach safe references and policy revision, and avoid logging credentials or excess sensitive data. | Ops/security | Lifecycle and revoke latency traceable; logs contain no reusable cookies/tokens/CSRF secrets |
| SMR-17 | Session requirements must be verified across all in-scope enforcement points with positive/negative, race, and deployment-topology tests. | QA/architecture | API/browser/proxy/replica/long-connection evidence, not just middleware config or unit tests |
| SMR-18 | Restores must preserve accuracy of revocation/epoch/time; if unproven, do not blindly restore ACTIVE and provide a reauthentication flow. | Ops/IAM | Pre-logout/reset snapshots do not revive old sessions; application recovers under current policy |

### 6.1. Detailed Specification Template for Timeouts

```text
ID: SMR-05
Objective: accept no new authorizations from sessions outside allowed age
Scope: web opaque session of the illustrative profile
Time source: authoritative server/state source per design
Anchor: auth_at bound to authentication proof, never client-supplied
Activity: last_activity_at updated solely by server for permitted request types
Time conditions:
  now < auth_at + 8 hours
  now < last_activity_at + 20 minutes
On failure:
  - Do not grant new authorizations using that session
  - Execute reauthentication/error flow per profile
  - Audit categorized reason without logging session credentials
Routine rotation: does not automatically alter auth_at
Proof: boundary tests, records/epochs, decisions, and actual side effects
Owners: IAM, application, and platform
```

These are time conditions alone, insufficient to prove session validity: state, account, revocation, auth strength, and authorization must still be checked.

## 7. Session Creation, Rotation, and Credential Transport

### 7.1. Login Without Fixation

An illustrative flow:

```text
1. Validate request and anti-abuse controls suited to authentication flows.
2. Verify credential/proof per policy, including mandatory extra steps.
3. Fetch authoritative account state/epoch; confirm eligible for session issuance.
4. Generate new session ID; never use a request-chosen ID.
5. In a consistent transition:
     - check quota and create new session state;
     - bind subject, auth context, auth_at, activity, and policy;
     - invalidate old bindings belonging to the transition flow per contract.
6. Only after durable state qualifies, return new credential per profile.
7. Audit using a safe reference; never log raw session IDs.
```

If migrating a shopping cart or anonymous data to a logged-in session, transfer only permitted data and re-check ownership. Never copy roles, subjects, or authentication proofs asserted by the anonymous context.

Rotation needs rules for in-flight requests and old IDs. Never claim safe ID rotation while old IDs can still authorize beyond approved transition/grace policy. On privilege transitions, the example profile forbids pre-known IDs from continuing as newly elevated sessions.

### 7.2. Illustrative Cookie

```http
Set-Cookie: __Host-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

In this profile, the cookie omits `Domain`, sets `Path=/`, and travels solely over HTTPS. The `__Host-` prefix adds client-side constraints on compliant browsers; never use prefix support as sole evidence replacing server/host/origin checks.

`Secure` restricts cookie transport per client channel rules; `HttpOnly` restricts access via standard script APIs. `HttpOnly` does not stop an XSS script running in-origin from using the browser to issue cookie-bearing requests. Separate XSS and API authorization controls remain necessary.

`SameSite` must fit real navigation, SSO, and integration flows. `Lax` in this example does not replace CSRF protection; specifically never use plain GET requests to trigger business side effects. If another cross-site profile is required, test cookies, origins, credentialed requests, and CSRF protections per exact contract. CORS also does not replace authentication/authorization or CSRF mechanisms.

Cookie `Path` is not an authorization boundary across apps sharing an origin. Session cookies must not leak to unnecessary hosts/paths/profiles. Cache headers like `no-store` on sensitive responses must be verified along deployment paths and never treated as revoking leaked credential copies.

Omitting `Max-Age` in this example does not mean server sessions last until browser close. Browsers may retain/restore state per their own behavior; the server must still enforce idle/absolute deadlines independently.

### 7.3. Request Parsing and Handling

Session middleware must define how the exact profile cookie/header is parsed, size limits, and handling of duplicate/conflicting values. If proxies/frameworks encounter multiple cookies with the same name, never arbitrarily pick first/last creating divergent interpretations. Test how parsing/merging layers actually behave.

Malformed IDs or IDs absent from the store must never act as keys to auto-create authenticated sessions. Never accept a fallback query-parameter session ID when cookies are missing.

A request may be denied for invalid credentials, expired sessions, missing permissions, or unavailable state. Response behavior must be clear per client/profile; never return success under a guest context while executing account-required effects. Internal reasons should be categorized without leaking secrets or out-of-policy account details.

## 8. Java Example for Opaque IDs and Session Conditions

This JDK 17 example uses 32 bytes from `SecureRandom`, base64url, and lookup digests for an opaque profile. It is not a complete session framework.

```java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;

public final class SessionRequirementExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();
    private static final Duration IDLE = Duration.ofMinutes(20);
    private static final Duration ABSOLUTE = Duration.ofHours(8);

    public enum State { ACTIVE, REVOKED }
    public record StoredSession(
            Instant authenticatedAt,
            Instant lastActivityAt,
            long accountEpoch,
            State state) {
        public StoredSession {
            Objects.requireNonNull(authenticatedAt);
            Objects.requireNonNull(lastActivityAt);
            Objects.requireNonNull(state);
        }
    }

    public static String newSessionId() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return ENCODER.encodeToString(bytes);
    }

    public static String lookupDigest(String sessionId)
            throws NoSuchAlgorithmException {
        if (sessionId == null || !sessionId.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Invalid session ID format");
        }
        byte[] raw = Base64.getUrlDecoder().decode(sessionId);
        if (raw.length != 32 || !ENCODER.encodeToString(raw).equals(sessionId)) {
            throw new IllegalArgumentException("Non-canonical session ID");
        }
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(raw));
    }

    public static boolean hasActiveSession(
            StoredSession session, long currentAccountEpoch,
            boolean accountIsActive, Instant now) {
        if (session == null || now == null || !accountIsActive) {
            return false;
        }
        if (session.state() != State.ACTIVE
                || session.accountEpoch() != currentAccountEpoch
                || session.lastActivityAt().isBefore(session.authenticatedAt())
                || now.isBefore(session.authenticatedAt())
                || now.isBefore(session.lastActivityAt())) {
            return false;
        }
        return now.isBefore(session.authenticatedAt().plus(ABSOLUTE))
                && now.isBefore(session.lastActivityAt().plus(IDLE));
    }
}
```

32 random bytes correspond to a 256-bit value space before encoding; the unpadded base64url string in the profile is 43 characters. Encoding adds no entropy. Canonical checking ensures multiple encodings cannot be accepted for the same bytes under the example contract.

Lookup digests must not be equated with password hashing: the input here is a high-entropy random server-issued credential, not a user password. Digests do not replace store protection, metadata write permissions, or preventing raw ID leaks. Never accept the digest itself as a substitute token via APIs.

`hasActiveSession` assumes the record, account state/epoch, and `now` come from sufficiently trusted sources. It does not read the store, check cache freshness, set cookies, handle CSRF, authorize tenants/objects, check step-up, or handle logout. Returning `true` does not authorize every operation.

When persisting sessions, enforce uniqueness constraints and valid transitions before issuing cookies. CSPRNG/crypto/store failures must take error paths; never fall back to counters, timestamps, or a default ID. Unit testing this helper does not prove frameworks/proxies actually apply cookies and revocations properly.

## 9. Timeouts, Activity, and Step-Up in Distributed Systems

### 9.1. Activity Updates Must Not Revive Sessions

`last_activity_at` must be server-generated at policy-accepted activity points, never taken from request headers/client clocks. Updates must check state/epoch and corresponding time conditions; never overwrite back to ACTIVE simply because an old request completed post-logout.

Under concurrent requests, prevent delayed updates from overwriting newer activity with older timestamps. Use atomic mechanisms/version checks while preventing stale-timestamp touches from extending sessions already expired at update time. Deadlines must be enforced at decision points regardless of cleanup job ordering.

Monotonic clocks are useful for measuring internal timeouts/latencies, yet never compare machine A's monotonic value directly against `Instant` or machine B's value. Replicas need a contracted time/state source. When time quality is insufficient, never reset `auth_at`/`last_activity_at` to now just to clear errors.

### 9.2. Step-Up Is Not a Client-Sent Field

For instance, operations changing credentials or managing privileges require supplemental proof fresher than 5 minutes. The host must verify subject, policy-mandated auth method/level, timestamp, and proof context. A boolean `mfa=true` in the body or client-supplied timestamp lacks authority.

At exactly `verified_step_up_at + 5 minutes`, the example profile requires fresh step-up. Expired/revoked sessions must not be used simply because a proof is fresh. Business permissions must still hold and proofs must not transfer across subjects/contexts.

If transitions changing auth strength or privileges require ID rotation, link the proof, new session, and old binding invalidation per `SMR-04`. Never auto-reset absolute lifetime via a touch or cookie rename.

### 9.3. IP/User-Agent and Session Quotas

IP, User-Agent, or device info are risk/observability signals, not credentials. Users change networks and multiple people share addresses; attackers can also mimic similar metadata. If policy uses those signals to trigger step-up or blocks, specify rules and tests rather than treating them as absolute identity.

With a cap of 5 ACTIVE sessions/account, the profile may deny creating a sixth session and let users manage sessions through an authenticated flow. Counting and slot allocation must stay consistent across replicas, accounting for expired/revoked sessions. Session listing pages use distinct public management references per policy without returning raw session IDs.

## 10. Logout, Revocation, and Account Events

### 10.1. Clearing Cookies and Invalidating State Are Two Parts

Web session logout requires a server-side transition per contract, then instructing the client to drop the credential. Deletion cookies must match exact name/path/domain scope of the target cookie; in the illustrative profile without `Domain`:

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store
```

That header does not erase leaked token copies. Receivers must still reject replays via revocation state/epoch/expiry. Never report "fully logged out per contract" if mandatory server invalidation failed to persist and only browser cookies were cleared.

Logout/account-switching and session management endpoints must protect requests per profile, including CSRF defenses when using cookies. Never use plain GET URLs to trigger arbitrary logout or revocation effects without an explicit safety contract.

Distinguish single-session logout, all-session logout, and logout at external identity systems. User accounts must receive proper permissions to view/revoke their own sessions; never accept arbitrary management references while skipping ownership checks.

### 10.2. Revocation Budget Across Enforcement Points

```text
T0 = timestamp when revoke commits at authoritative state source
T0 + 30 seconds = deadline blocking new authorizations within profile scope
```

Check app replicas, gateways, caches, APIs, and long-lived channels. Request arrival time or client timestamps must not bypass the cutoff when authorization actually occurs afterward.

The example 5-second allow-cache cap must be enforced with trustworthy source/time evidence. When cache goes stale and the store is unreadable, never extend allow indefinitely. If using push events, specify rules for lost/delayed messages and partitioned replicas; event receipt at one instance does not prove revocation everywhere.

Requests authorized prior to cutoff may have already caused side effects. Revoke does not auto-roll back accepted writes, messages, or external calls. For operations prohibiting commit after revocation events, check/serialize against epoch/state at the effect boundary using appropriate consistent design rather than checking cookies only at request start.

Downstream workers must not trust an externally sent `authenticated=true` field. Require intake evidence and current permission policy at the business execution moment; a previously valid session never grants eternal execution rights.

### 10.3. Account Lock, Credential Reset, and Permission Changes

Profiles must state which events revoke some or all sessions. For example, locking an account or resetting credentials/MFA can bump the account security epoch and require reauthentication within affected scope. Sessions carrying old epochs must not continue merely because their row stays ACTIVE.

When removing roles or changing tenant permissions, never retain stale role snapshots indefinitely inside sessions. Check current permissions or enforce invalidation/epoch per contract; prove actual bounds. Elevating privileges or changing auth strength requires checking proofs and rotating IDs when policy mandates, never trusting client-sent roles.

If recovery allows creating new sessions, rely on fresh valid proofs and current account state. Never take a pre-reset session and mark it reauthenticated without evidence.

### 10.4. Long-Lived Connections

For WebSockets/streams, decide between per-message checks, periodic checks, and/or forced disconnect upon expiry/revoke. Whichever approach is chosen must meet published bounds on continuing permissioned reads/writes.

A valid handshake at connection open does not permit all subsequent messages. Tests must hold connections open across idle/absolute deadlines and logout, attempting sends/receives past cutoff. Pings/heartbeats do not auto-update profile activity; tenant/object subscription rights must still hold.

## 11. Refresh Tokens, Remember-Me, and SSO

### 11.1. Self-Contained Tokens and Revocation

A self-contained access token can be verified by receivers without querying the session store on every request. Valid signatures and unexpired claims do not prove local logout or account revocation took effect at that receiver.

If an access token remains valid for 15 minutes and the receiver has no way to detect early revocation, clearing cookies or refresh tokens cannot fulfill a promise that all authorizations halt within 30 seconds. Achieving that bound requires state/epoch/introspection checks, token lifetimes fitting the bound, or another verified design. Never publish a guarantee receivers cannot enforce.

Each credential type needs matching issuer/subject/audience/scope, lifetime, verification source, and revocation rules. Do not treat access tokens, refresh tokens, and opaque session cookies as interchangeable strings across endpoints.

### 11.2. Refresh Rotation and Replay

If supporting refresh tokens, define single-use/rotation, token families, spent-token states, lifetimes, concurrency, and replay response. Verification and issuing the next token need atomic state transitions so two requests do not spawn divergent privilege branches out of contract.

Clients may legitimately send concurrent refresh requests; policy must define client/server coordination and how to distinguish retries from suspicious reuse using observable evidence. Never silently issue unlimited new credentials on repeated use of old tokens. If revoking a family upon detecting reuse, test both attack scenarios and legitimate concurrency/retries plus user impact.

Refresh/retry must not bypass overall lifetime or reauthentication conditions of the profile. Never let refresh bypass MFA/step-up or reactivate locked accounts.

### 11.3. Remember-Me and Federated Logout

Remember-me is a long-lived profile needing separate governance from short-lived sessions. Define account/device bindings per design, usage permissions, storage, rotation, expiry, and revocation. Restoring context via long-lived credentials does not prove the user recently performed strong authentication fresh enough for sensitive operations.

For SSO, state how local logout affects which application sessions, identity provider sessions, and other applications. An upstream session may remain allowing silent re-login; never claim all sessions ended outside verified scope.

Auth callbacks/redirects must be specified per integration protocol with verified context, including forgery/replay defenses. Never strip CSRF/context checks from all endpoints just to make one SSO flow work. Profiles omitting refresh/remember-me/SSO must explicitly record justified not-applicable status rather than leaving unevaluated areas looking passed.

## 12. Audit, Dependency Failures, and Recovery

### 12.1. Safe Observability Evidence

Useful audits include creation, rotation, expiry reason, logout/revoke scope, account epoch change, step-up, and deny. Link via session management reference or controlled safe reference, never logging raw cookies/access/refresh/CSRF tokens.

Record permissioned subject/tenant references, instance, verified auth context, policy revision, decision timestamp, cache/state age, and reason codes. Never use fingerprints/IPs as sole proof of the same person; nor over-collect device details just to make logs look thorough.

Metrics should distinguish timeouts, invalid/revoked, missing permissions, state unavailable, and step-up required. For revoke bounds, record commit timestamps alongside actual enforcement decisions at execution points rather than only queue arrival times. Bound cardinality and sensitive data in metric labels.

### 12.2. Behavior When Store/Time Is Insufficiently Trusted

When valid state is unavailable or caches exceed permitted age, requests needing sessions must not become authenticated based on well-formed cookies alone. Profiles may return temporary errors or require reauthentication per context; never pretend verification succeeded to proceed with sensitive effects.

Monitor store failures, clocks, and propagation. Having NTP running or storing UTC timestamps does not prove clocks are accurate. When grounds are insufficient, never overwrite `auth_at`/expiry to now or inflate timeouts to silence errors.

### 12.3. Restores Must Not Revive Sessions

Snapshots taken before logout/reset may hold ACTIVE rows and old epochs. Restores must inspect authoritative revocation/epoch sources, policy revisions, and timestamps. Never open protected traffic before proving restored state does not contradict active decisions.

One approach when revocation evidence cannot be preserved is rejecting all snapshot sessions and forcing reauthentication under a fresh state generation/namespace. Concrete mechanisms must prevent old IDs/epochs from accidentally colliding or matching again, not merely relabeling dashboards.

Restoring application, session store, and account/security state needs coordinated procedures. A browser still holding cookies does not compel the server to accept old sessions; recovery flows must explain and handle reauthentication appropriately for the product.

## 13. Verification Design Under the Verification Framework

### 13.1. Separating Evidence Types

| Verification Layer | Question | Typical Evidence |
| --- | --- | --- |
| Design/profile review | Are anchors, state, enforcement points, and bounds feasible? | Lifecycle profile, trust boundaries, cache/revoke/SSO rules, and threat model |
| Code/config review | Are ID generation, lookup, rotation, timeouts, and permissions implemented right? | Issuance/persist/validation flows, effective configs, state update conditions |
| Unit/component | Do calculations/transitions handle boundaries and malformed data? | Controlled clocks, ACTIVE/REVOKED records, epochs, canonical IDs, callback outcomes |
| API/store integration | Do middleware/brokers and DB/cache enforce real rules? | Replay, races, store outages, login quotas, DB/API side-effect checks |
| Browser/proxy | Do cookies, origins, caches, and CSRF hold on real paths? | Credential-redacted requests/responses, browser behavior, redirects/callbacks per profile |
| Distributed/recovery | Do all replicas/long channels and restores keep bounds? | Revoke timelines, partition/stale-cache tests, pre-event snapshots |

A configuration checkbox does not prove control compliance. A negative test blocked by an unrelated error also fails to prove the target condition works; use fixtures changing only the tested variable alongside positive control tests in the same profile.

Each result should bind requirement ID, profile/policy revision, endpoint/channel, artifact/configuration, test environment, pre/post conditions, and evidence reference. Untested, unsupported, or not-applicable states need distinct meanings, never auto-converting to PASS.

### 13.2. Timing Examples for Fixtures

Suppose `auth_at = 08:00:00` and `last_activity_at = 09:10:00` on the same day in a controlled time source. Absolute due is `16:00:00`; idle due is `09:30:00`. Without newly counted activity, `09:30:00` must reject even though absolute due is far off.

In another fixture, valid traffic updates activity to `15:59:00`. Idle due would be `16:19:00`, yet absolute due remains `16:00:00`. At `16:00:00`, deny rather than picking the later deadline.

If revoke commits at `T0`, fixtures must probe the old token across every replica and long connection before/after `T0 + 30 seconds`. That milestone measures new authorizations per contract, without claiming previously accepted effects rolled back.

## 14. Acceptance Test Matrix

Use synthetic accounts/tenants, sessions, and proofs. Never put production credentials in reports. When replaying test credentials, run only inside controlled environments and redact/purge data per policy afterward.

| Test ID | Test Condition | Expected Result | Traceability |
| --- | --- | --- | --- |
| T-SMR-01 | Valid login, store/policy/state ready, request within time and permissions | New profile-compliant ID issued, binding persisted, valid op succeeds, audit leaks no token | SMR-01, 02, 03, 17 |
| T-SMR-02 | Client sets ID pre-login, sends well-formed unissued ID, or passes session ID in query | No session auto-created from input; login prevents fixation; query fallback unused | SMR-02, 04 |
| T-SMR-03 | Login/step-up/privilege transition requires rotation; keep old token and send concurrent requests | New binding matches subject/proof; old ID cannot authorize out of contract or revive via delayed activity | SMR-04, 08, 14 |
| T-SMR-04 | Inspect cookies via browser/proxy, host/path, HTTPS, duplicate cookies, response caches, and URLs/logs | Flags/scope match profile; unambiguous parsing; zero credentials in prohibited channels | SMR-03, 09, 10 |
| T-SMR-05 | Session without extending activity; probe just before, at, and just after 20-min idle | Only pre-deadline succeeds; at/after rejected even before row cleanup | SMR-05 |
| T-SMR-06 | Continuous valid activity; probe before/at/after 8-hr absolute, rotate ID without full reauth | Traffic/rotation do not extend absolute; exact boundary deadline enforces | SMR-04, 05 |
| T-SMR-07 | Pings, rejected requests, fake client clock; out-of-order activity updates and post-revoke touches | Only allowed activity extends; no backward activity overwrites or reviving expired/revoked sessions | SMR-05, 06, 15 |
| T-SMR-08 | Commit logout/revoke, replay old token across all apps/gateways with cached ACTIVE | By T0 + 30s, zero out-of-scope new authorizations; cookie deletion not sole proof | SMR-06, 16 |
| T-SMR-09 | Lock account, reset credential/MFA, remove role; keep valid session then switch tenant/object | Epoch/account state and current permissions apply per policy; session alone grants no other tenant/object access | SMR-07, 14 |
| T-SMR-10 | Forged/wrong-subject step-up, missing factor, future timestamp, at/after 5 min, or expired session | Sensitive ops blocked; only valid proof works in context and never resets all clocks | SMR-08 |
| T-SMR-11 | Cross-site state-changing request, missing/wrong CSRF context, disallowed Origin, valid SSO flow | Out-of-contract requests blocked; valid flows work; SameSite/CORS/HttpOnly never replace all defenses | SMR-03, 09, 12 |
| T-SMR-12 | Inspect session store/backups, logs/debug, session-list/management APIs, other-account user | Zero raw bearer/CSRF secrets in prohibited locations; ownership and management refs scoped properly | SMR-10, 11, 16 |
| T-SMR-13 | Concurrent logins across replicas near 5 ACTIVE session cap | Profile slot/scope/6th-session-deny rules hold atomically; no cap overflow from races | SMR-11 |
| T-SMR-14 | For supported profiles: concurrent/replayed refresh, remember-me, unexpired access tokens, local/upstream logout | Matches rotation/family/lifetime/revoke scope; never claim 30s bound if receivers cannot enforce it | SMR-12 |
| T-SMR-15 | Hold WebSocket/stream open across idle/absolute/revoke and send/receive messages post-cutoff | No out-of-policy data/effects; closes or checks rights within bound; heartbeats do not refresh session | SMR-05, 06, 13 |
| T-SMR-16 | Store disconnected, cache older than 5s, invalid state/time records, or missing config | Never falls back to authenticated/ACTIVE; errors carry reason/telemetry; timestamps never doctored | SMR-15, 16 |
| T-SMR-17 | Restore pre-logout/reset snapshot; browser holds cookie while account epoch bumped | Old sessions do not revive; traffic opens only with sufficient state proof or forces full reauth per policy | SMR-14, 18 |
| T-SMR-18 | Check all inventoried endpoints/channels including side APIs, gateways, callbacks; modify middleware/config | Same invariants enforced in scope; N/A/untested never counted as passing | SMR-01, 17 |
| T-SMR-19 | Request authorized before logout processes slowly; another attempts auth post-cutoff or writes activity post-revoke | Distinguishes accepted effects from new authorizations; never reactivates session or accepts client timestamps | SMR-05, 06, 07 |
| T-SMR-20 | Policy/timeouts change, multi-replica deploy and restore; inspect audit reasons and artifact/config revisions | Effective/transition rules clear, boundary tests rerun, evidence suffices to reconstruct decisions without credential leaks | SMR-15, 16, 17, 18 |

### 14.1. Given–When–Then Acceptance Criteria

**AC-01 — Fixation prevention and valid baseline.** Given a client-set pre-login ID and a valid test account. When authentication succeeds. Then the system issues a new ID, persists binding to exact subject/auth context, and rejects using the old ID as the new authenticated session. Valid requests within profile/permissions/time must succeed; blocking all requests is never considered a pass.

**AC-02 — Independent and exact-boundary timeouts.** Given a 20-minute idle, 8-hour absolute profile, and controlled time source. When no allowed extending activity occurs until idle due. Then at exact due it is rejected. When valid traffic keeps idle fresh up to absolute due. Then it is still rejected; ID rotation/pings/client clocks never grant extra lifetime.

**AC-03 — Logout/revoke actually takes effect.** Given an old token still held and multiple app/gateway replicas holding caches. When revoke commits at `T0`. Then by `T0 + 30 seconds` no enforcement point in scope grants new authorizations from the revoked session. Evidence includes state/epoch/cache age, decision time, and side effects, not just cookie-clearing headers.

**AC-04 — Valid sessions do not replace permissions/step-up/CSRF.** Given an active session within valid time. When a user accesses out-of-permission objects/tenants, lacks fresh step-up, or submits state-changing requests missing mandatory CSRF context. Then prohibited effects do not occur. Only verified-source proofs/contexts are used; client-asserted fields never raise auth strength or tenant.

**AC-05 — Races and long channels uphold invariants.** Given activity updates competing with revoke and an already-open connection. When the session loses validity. Then delayed updates do not restore ACTIVE, post-cutoff messages/authorizations fail; previously accepted effects are handled/reconciled under a separate contract without claiming auto-rollback.

**AC-06 — Failures and restores do not restore old privileges.** Given untrusted store/time or a snapshot prior to revocation. When the application recovers. Then stale caches/old ACTIVE rows are never used to allow access; current state is re-verified or full reauth is required per policy. Audits link exact profile/revision and log zero reusable credentials.

### 14.2. Evidence to Retain

Store profile/policy revision, endpoints/channels and topology, effective artifact/config, redacted session/account/epoch states, time/proof fixtures, filtered requests/responses, permission/side-effect outcomes, and revoke/restore timelines.

For cookies, test real browsers and proxy paths rather than just a unit test building header strings. For expiry/step-up, control time instead of sleeping for hours. For revocations, probe all committed decision points, stale caches, and long connections. For races, inspect final state and actual effects rather than just the first response.

## 15. Traceability and Applied Exercise

```text
Objective of maintaining valid identity/permissions within allowed duration
  → SER-xx: guessable/leaked/fixated IDs, bad timeouts, late revokes, stale roles, CSRF, bad restores
  → SMR-xx: profile + lifecycle + thresholds + owners + failure behavior
  → Session middleware/store + account epoch + authorization + browser/proxy
  → T-SMR-xx and AC-xx
  → Audit, revocation, session management, and post-recovery checks
```

| Objective | Requirements | Typical Verification |
| --- | --- | --- |
| Valid IDs, binding, and transport channels | SMR-01, 02, 03, 04 | T-SMR-01, 02, 03, 04; AC-01 |
| Session age and activity cannot be extended out of policy | SMR-05, 15 | T-SMR-05, 06, 07, 16; AC-02 |
| Revocation/account state effective across topology | SMR-06, 13, 14 | T-SMR-08, 09, 15, 19; AC-03, 05 |
| Permissions, proofs, and request context decoupled from session | SMR-07, 08, 09 | T-SMR-09, 10, 11; AC-04 |
| Safe management of extended credentials/profiles | SMR-10, 11, 12 | T-SMR-12, 13, 14 |
| Observability, coverage, and evidenced restores | SMR-16, 17, 18 | T-SMR-16, 17, 18, 20; AC-06 |

Common specification mistakes:

- "Unguessable ID means session is secure": ignores token leaks, fixation, timeouts, and revocation.
- "HttpOnly stops all XSS": scripts in-origin can still issue requests using the user's privileges.
- "Deleting cookie logs out everywhere": fails to invalidate server state, access tokens, or upstream sessions.
- "Traffic extends session": may drop absolute lifetime and let heartbeats keep sessions alive.
- "Signed JWT knows it was revoked": signatures do not automatically carry latest revocation status.
- "ACTIVE session permits accessing client-sent tenant": lacks current authorization.
- "Restoring ACTIVE rows restores logins": can resurrect previously revoked decisions.
- "Framework defaults handle everything": configuration, topology, and actual evidence still need checking.

An application keeps the same session ID pre/post login, sets idle timeout only in JavaScript, and extends it via pings. Logout only deletes cookies; the API gateway caches permissions for 15 minutes. WebSockets check only the handshake. Upon password reset, account epoch does not change. Restoring the session store brings back ACTIVE rows from the previous day.

Perform the following:

1. List at least six risk scenarios, affected assets, and broken invariants.
2. Design browser/API profiles, state/time authority, and enforcement points.
3. Write six requirements with IDs, owners, thresholds, failure behaviors, and evidence.
4. Specify login rotation, idle/absolute, step-up, and concurrent activity updates.
5. Design logout/revoke bounds across replicas/gateways/long connections and explain accepted side-effect limits.
6. Define tests for CSRF, tenant/object permissions, cookies, concurrency, state outages, and restore.
7. If using refresh/remember-me/SSO, specify which credentials remain valid after each logout type and reauthentication conditions.

Before accepting the specification, check:

- Are profiles/clients/channels, state/time authority, and owners clear?
- Are IDs, binding/rotation, and credential transport verified?
- Do idle/absolute/step-up have clear anchors, boundaries, and permitted activities?
- Do logout/revoke/account events have scope, bounds, cache policies, and cross-topology tests?
- Are sessions decoupled from tenant/object permissions, CSRF, and supplemental auth proofs?
- Do refresh/SSO/remember-me/long channels have contracts or justified N/A?
- Do races, quotas, store/time faults, and restores preserve invariants?
- Do audits and session management provide sufficient proof without leaking bearer credentials?

Session management requirements meet their goal when every point consuming session context checks exact current conditions and has evidence showing how access is created, bounded, and terminated in both normal operations and incidents.
