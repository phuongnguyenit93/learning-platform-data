# Shared Session State

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **shared session state** is a classic application of the **least common mechanism** principle.
2. Distinguish session IDs, cookies, access tokens, login state, and authorization state; identify where each is stored, used, and trusted.
3. Identify risks when multiple applications, tenants, or environments share Redis/session databases, cookies, signing keys, and session management mechanisms.
4. Design isolation across **application, tenant, workload identity, environment, action permissions, and session lifecycle** without breaking single sign-on needs.
5. Handle session fixation, replay, CSRF, session confusion, cache poisoning, stale permission state, session revocation, timeouts, and race conditions securely.
6. Build an architecture test matrix and document trade-offs among infrastructure reuse, consistency, availability, and blast radius.

## 1. How Does Least Common Mechanism Relate to Sessions?

**Least common mechanism** is a design principle advising to **minimize unnecessary mechanisms shared across principals or security domains**. The more parties depend on a mechanism, the greater the chance one party affects another, creates unintended information channels, contends for resources, or causes cascading failures.

For example, a platform has three applications:

- `shop.example.test`: shoppers placing orders.
- `support.example.test`: support staff viewing tickets.
- `admin.example.test`: administrators modifying roles and settings.

To keep things simple, all three use:

- The same cookie named `session` scoped across the entire `example.test` domain.
- The same Redis cluster with keys `sess:<session_id>`.
- The same session deserialization library and signing secret.
- The same service account permitted to read, write, and delete every session key.

If the support application is compromised, attackers may read or alter shopper or administrator session state; an authorization bug in a lower-sensitivity app can impact the entire platform. This is an overly broad **common mechanism**.

The principle does not demand running a separate physical Redis for every app. What must be reduced is **sharing of privileges, state, and failures across domains**. Infrastructure clusters can remain shared if isolation layers, policies, and tests verify the required boundaries.

> **Core invariant:** application A must not arbitrarily create, read, modify, reuse, or revoke sessions belonging to application B; tenant A must not turn its session state into permissions over tenant B.

## 2. What Is Session State—and What Is It Not?

A **session** represents an authenticated relationship or time-bounded interaction context between a principal and a service. **Shared session state** appears when multiple processes, instances, services, app domains, or tenants store or consume part of that state together.

Concepts to distinguish:

| Component | Role | Security Questions |
|---|---|---|
| **Session ID** | Unpredictable value used to look up server-side session state | Who owns it? Can it be leaked, fixed, reused, or logged? |
| **Session cookie** | Browser transport for a session ID or credential | Is the cookie host-scoped with appropriate `Secure`, `HttpOnly`, `SameSite`? |
| **Server-side session record** | Record of user, app, tenant, TTL, auth method, status | Which apps may read/edit it? How do revocation and role changes take effect? |
| **Access token** | Scoped, time-bounded, audience-bound credential for API calls | Do APIs verify signature/issuer/audience/scope and object access? |
| **Refresh token** | Credential used to obtain new tokens per protocol | Is it protected, rotated, and checked for reuse per design? |
| **SSO session** | Login state at the identity provider (IdP) | Does logging into the IdP automatically grant all permissions in every app? |
| **Authorization state** | Current roles, memberships, attributes, and decisions | Is it copied into sessions and kept stale after privileges change? |
| **CSRF token / nonce / state** | Anti-forgery or login-flow binding value | Is it accidentally shared across apps, sessions, or transactions? |

**Being logged in does not mean being permitted to do everything.** A valid session establishes part of the identity context; reading invoices, altering settings, or approving payouts must still be authorized on the **specific action and resource**.

### Two Different Kinds of "Sharing"

**Sharing infrastructure:** multiple services run on one Redis cluster while maintaining separate identities, keyspaces, resource limits, and permissions. This can be a sound trade-off when verified.

**Sharing authority:** any service can read/modify another's sessions, or app A's token is accepted as an admin session in app B. This form of sharing creates the most direct risk.

Never treat "separate Redis database indices" as proof of security isolation: in Redis, logical database indices are not an independent authorization boundary. Inspect ACLs, deployment topology, client credentials, networking, and app behavior.

## 3. Threat Model for a Shared Session Store

Assume a multi-tenant SaaS with a Public API, Support API, and Admin API, all connected to a session store.

```mermaid
flowchart LR
    B["Untrusted browser / client"] -->|"Per-app cookie/token"| G["Public gateway"]
    G --> P["Customer API"]
    G --> S["Support API"]
    G --> A["Admin API"]
    P -->|"Own identity + customer keyspace"| R[("Shared Redis infrastructure")]
    S -->|"Own identity + support keyspace"| R
    A -->|"Own identity + admin keyspace"| R
    I["Identity Provider / SSO"] -->|"Separate auth per client/audience"| P
    I --> S
    I --> A
    P --> D[("Business data")]
    S --> D
    A --> D
```

Boundaries to inspect:

1. **Browser → app:** users can alter cookies, headers, tenant IDs, URLs, and payloads. Accept only sessions/tokens issued and verified for that exact application.
2. **App → Redis:** workload identities must bound keyspaces and operations; never share a Redis admin credential.
3. **Redis → other apps:** shared infrastructure must never turn into cross-app session reading/editing.
4. **App → IdP:** SSO assertions must be validated for client, issuer, audience, nonce/state, and app conditions; never accept another app's ID token arbitrarily.
5. **App → business data:** a session containing `tenant_id` does not replace per-object policies. APIs and data layers must still enforce permissions.

### Actors and Scenarios to Assume

| Actor / Incident | Initial Capability | Damage If Over-Shared |
|---|---|---|
| Tenant A user | Holds valid session for tenant A | Swaps tenant in session to view B's data |
| Low-privilege user | Holds customer app cookie | Mistakenly recognized as support/admin |
| Compromised service | Holds its own Redis credential | Reads/modifies sessions across all apps if ACLs are broad |
| Operator | Has session-store diagnostic access | Views raw session IDs, tokens, or edits session privileges out of band |
| Cache/serializer bug | Writes malformed structure or wrong key | Session confusion, stale permissions reused |
| Redis infra failure | Timeouts, data loss, lag, failover | Mass logouts or, far worse, failing open to `allow` |
| High-load tenant | Creates huge numbers of sessions or requests | Exhausts memory/connections and degrades other tenants |

**Never conclude a system is safe solely because session IDs have high entropy.** Randomness resists guessing; it does not stop a service holding store-wide read rights or an API missing object-level authorization.

## 4. Classic Bugs in Shared Session State

| Design Pattern | Potential Bug | Remediation |
|---|---|---|
| Cookie with `Domain=.example.test` across apps | Credentials sent to many subdomains; one weak subdomain widens shared-session risk | Prefer host-only cookies per app; use proper SSO protocols instead of sharing cookies |
| Redis key `session:<id>` shared across apps | Namespace collisions; overly broad read/write permissions | Prefix by env/app, separate ACLs/identities, audience-bound metadata |
| One shared signing secret for all apps | Key leak in a weak app compromises tokens across apps | Separate keys/purposes or key management with explicit audiences and policies |
| Trusting `is_admin=true` in any session | One service writes a flag and another trusts it as authoritative | Verify roles/policies per app, object, and policy version |
| Not rotating session ID after login | Session fixation: attacker knows ID before victim logs in | Issue new session ID on auth-level changes, invalidate old ID |
| Caching `ALLOW` keyed only by `user_id` | Permissions for app/resource A bleed into B | Key caches by subject, action, resource, tenant, and policy version |
| Missing absolute lifetime | Leaked sessions/credentials remain valid too long | Idle + absolute timeouts, revocation, and properly scoped sessions |
| Creating a "guest admin" on store failure | Dependency outage turns into privilege escalation | Fail securely; auth errors never auto-`PERMIT` |
| Logging cookies/raw tokens | Credentials copied into less-controlled log systems | Redaction, never log tokens, apply exposure response procedures |
| One tenant can create unlimited sessions | DoS against shared session store/auth gateway | Per-tenant quotas, rate limits, TTLs, resource bounds, and monitoring |

Distinguish **exposing a session ID** from **exposing a server-side record**. If the session ID is a bearer credential, anyone holding a live ID can impersonate the session within its scope. Seeing metadata without the raw ID carries a different risk profile, though metadata must still be protected.

## 5. Design Principle: Share Only What Is Truly Necessary

### 5.1. First Clarify the Reason for Sharing

Legitimate requirements typically include:

- Multiple instances of **the same application** recognizing a session behind a load balancer.
- Users wanting **SSO** across multiple apps while each app maintains its own access policy.
- **Global revocation** when an account is disabled, a device is lost, or a security incident occurs.
- A specialized worker verifying the identity behind a delegated task.

None of these requires all apps to share **the same cookie**, **the same session record**, or **full read/write access to the entire store**.

### 5.2. Pattern: Separate Authority per Application

With SSO, apps can authenticate via a shared IdP and then issue **their own sessions**. The Customer app has no reason to read Admin session records. Each app enforces policy over its own resources.

```mermaid
sequenceDiagram
    participant B as Browser
    participant I as Identity Provider
    participant C as Customer App
    participant A as Admin App
    B->>C: Access Customer
    C->>I: Protocol login flow
    I-->>C: Auth result for Customer client
    C-->>B: Host-only cookie for Customer
    B->>A: Access Admin
    A->>I: Separate auth flow, policy/step-up if needed
    I-->>A: Auth result for Admin client
    A-->>B: Host-only cookie for Admin
    Note over C,A: No sharing of raw session IDs or admin privileges
```

With OpenID Connect or OAuth 2.0, use proper flows and libraries (e.g., Authorization Code with PKCE for the matching client), validating `state`, `nonce` where applicable, issuer, audience, expiry, and client binding. **An ID token is not a generic session token** to be accepted indiscriminately by every backend.

### 5.3. When a Central Session Service Is Mandatory

A central session service can expose `ValidateSession`, `RevokeSession`, and `ListOwnSessions` scoped by calling application identity, rather than letting all services read/write Redis directly. If used:

- Calling services authenticate individually with scoped APIs and rate limits.
- Validation responses bind **application/audience, tenant, user, auth strength, and expiry**.
- Modify/revoke rights are separated; app A cannot revoke app B's admin sessions.
- Never return raw session IDs or secrets to services that do not need them.
- The central service becomes a **high-value component**: partition its own permissions, audit it, ensure resilience, and test fault isolation.

Centralization improves policy consistency yet **raises target value and blast radius** for one shared service. Decide via threat modeling rather than assuming centralization is always better.

## 6. Isolating Session State by Application, Tenant, and Workload

### 6.1. Logical Isolation in the Session Record

A session record should store server-established attributes:

```json
{
  "session_record_version": 1,
  "application": "customer-portal",
  "tenant_id": "tenant-a",
  "user_id": "user-42",
  "auth_strength": "password+mfa",
  "issued_at": 1800000000,
  "absolute_expires_at": 1800028800,
  "idle_expires_at": 1800001800,
  "revoked": false
}
```

This is a **metadata example**, not a cookie holding raw JSON. `application`, `tenant_id`, and `user_id` must be derived from trusted authentication/authorization mechanisms, never copied straight from request payloads and treated as verified.

On every request, the app verifies:

1. Does the session ID exist and remain unrevoked?
2. Does the record belong to **the exact application** receiving the request?
3. Does the session match the verified tenant and user in context?
4. Have neither idle timeout nor absolute timeout elapsed?
5. Is the auth strength sufficient for sensitive actions? Is step-up needed?
6. Does the user **currently** hold permission on the action/resource?

**A valid session is a prerequisite, not an `allow` for every operation.**

### 6.2. Store and Protocol Isolation

Example logical partitioning:

```text
prod:customer:sess:<hash(session_id)>
prod:support:sess:<hash(session_id)>
prod:admin:sess:<hash(session_id)>
staging:customer:sess:<hash(session_id)>
```

Prefixes organize keys, avoid collisions, and assist auditing. However, **prefixes are not ACLs**. If a support credential holds `GET` and `SET` on all keys, it can still read/alter `prod:admin:sess:*`.

The design should add:

- Distinct identities/credentials for Customer, Support, Admin, and environments.
- ACLs restricted to needed **key patterns and commands**; never grant Redis admin rights to business apps.
- Network-restricted access and appropriate TLS to the store.
- Limits on record size, session count, and maximum TTL.
- Server-side metadata checks even when ACLs already bound keyspaces.
- Separate resources or instances when data policy, risk level, or resilience requires it.

### 6.3. Sample Storage Permission Matrix

| Principal | Logical Scope | Desired Commands/Capabilities | Forbidden |
|---|---|---|---|
| `customer-api` | `prod:customer:sess:*` | Create/read/revoke customer sessions | Read Admin/Support sessions, alter ACLs |
| `support-api` | `prod:support:sess:*` | Authorized support staff sessions | Toggle customer admin flags |
| `admin-api` | `prod:admin:sess:*` | Manage admin sessions per policy | Edit arbitrary system keys, disable audit |
| `session-revoker` | Session scope authorized for revocation | Revoke/mark invalidation | Mint admin sessions or read unneeded secrets |
| `ops-session-maintenance` | JIT ops permissions, task-limited | Inspect health, handle approved incidents | Standing full-privilege credentials |

**Note:** Redis ACLs and exact isolation features depend on version, deployment mode, and clients. Verify policies with real commands and check whether admin privileges can be bypassed via another mechanism. When sharing a cluster, also control **shared resources** (memory, CPU, connections, eviction, backups, failover).

## 7. Cookie Scope: Avoiding Collapsing Multiple Apps into One Session Domain

Browsers send cookies based on domain/path and cookie attributes; misconfiguration can send session IDs to more apps than intended.

### 7.1. Host-Only Cookies

A host-bound cookie omitting the `Domain` attribute is usually best to limit recipients. Example over HTTPS:

```http
Set-Cookie: __Host-customer_sid=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

Notes:

- The `__Host-` prefix requires `Secure`, `Path=/`, and **no `Domain`** in supporting browsers, preventing accidental broad scoping.
- `Secure` instructs browsers to send the cookie over appropriate secure connections, though it does not replace proper TLS or server-side checks.
- `HttpOnly` reduces JavaScript access to cookies, yet **does not stop all XSS exploits** or browser-initiated requests.
- `SameSite=Lax` mitigates some CSRF; it **does not replace** CSRF tokens/Origin checks for state-changing actions when the threat model demands them.
- `Max-Age` governs only browser cookie storage; **server-side expiration must be enforced independently**.

Customer and Admin cookies should have distinct names/scopes. Using `Domain=.example.test` pulls subdomains into the cookie's send scope, shifting the trust model and raising exposure from weak or compromised subdomains.

### 7.2. The "Same-Site" vs. "Same-Origin" Issue

`SameSite` relies on **site**, which differs from **origin** (scheme, host, port). Two subdomains can be same-site while remaining distinct origins. Therefore, never assume `SameSite` cookies block malicious requests sent from another subdomain on the same site.

For state-changing endpoints, apply appropriate CSRF defenses, Origin verification where feasible, session/action-bound tokens, and never execute sensitive actions merely because the browser attached cookies automatically.

### 7.3. Rotate Session IDs on Privilege Changes

After login, authentication step-up, or sensitive privilege changes, **issue a new session ID per policy** and invalidate the old session credential. This mitigates **session fixation**, where an attacker tricks a victim into using a pre-known session ID.

ID rotation must be atomic or cleanly coordinated with the store; never leave two credentials valid indefinitely merely to reduce transition races.

## 8. Session Lifecycle: Issue, Verify, Rotate, Revoke, Expire

```mermaid
flowchart LR
    A["Authentication succeeds"] --> B["Issue new high-entropy session ID"]
    B --> C["Store record by app/tenant + TTL"]
    C --> D["Verify on every request"]
    D --> E{"Valid and within scope?"}
    E -- "No" --> F["Reject, zero side effects"]
    E -- "Yes" --> G["Check action/resource permissions"]
    G --> H{"Auth level/privilege changed?"}
    H -- "Yes" --> I["Rotate session ID, invalidate old ID"]
    H -- "No" --> D
    I --> D
    D -. "Logout/revoke/expiry" .-> J["Delete or mark revoked"]
```

### 8.1. Two Expiration Clocks

- **Idle timeout:** limits inactivity duration. If using sliding renewal, update consistently and prevent forged keep-alive requests from extending sessions improperly.
- **Absolute timeout:** caps maximum session lifetime regardless of activity. Never let idle refreshes extend past the absolute cap.

Exact TTLs depend on application risk. Admin sessions generally warrant shorter lifetimes and more frequent step-up than low-sensitivity read sessions.

### 8.2. Logout and Revocation

On logout, account lock, password reset, or suspected session compromise, enforce clear rules on which sessions are revoked. Deleting the browser cookie **is insufficient** if the server still accepts the old session ID; deleting the server record renders the old credential useless.

In multi-instance architectures, all request handlers must observe revocation within the defined **acceptable lag**. If using local session caches, enforce short TTLs/invalidation or appropriate policy versioning.

### 8.3. Sessions and Permissions Have Different Lifecycles

A support agent remains logged in while their `customer:export` permission is removed. Their session may remain valid for other actions; the API must check **current** permissions when exporting data. Storing `is_admin=true` in the session without refreshing violates permission revocation requirements.

Depending on design, apps can query policy per request, cache with appropriate version/TTL, or use scoped short-lived credentials. Publish **maximum revocation lag**, especially for admin permissions and sensitive data.

## 9. Python Example: App- and Tenant-Scoped Session IDs

The following uses standard Python to simulate a server-side session store. It stores the **SHA-256 digest of a random session ID** as the lookup key, binds records to `application` and `tenant_id`, and enforces both idle/absolute expiration. This demonstrates invariants, **not production Redis**.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import re
import secrets


@dataclass
class SessionRecord:
    application: str
    tenant_id: str
    user_id: str
    issued_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    revoked: bool = False


class DemoSessionStore:
    def __init__(self):
        self._records: dict[str, SessionRecord] = {}

    @staticmethod
    def _digest(raw_session_id: str) -> str:
        return hashlib.sha256(raw_session_id.encode("ascii")).hexdigest()

    def issue(
        self, *, application: str, tenant_id: str, user_id: str,
        now: datetime, idle_ttl: timedelta, absolute_ttl: timedelta
    ) -> str:
        # Caller must verify identity/context BEFORE calling issue().
        if not all((application, tenant_id, user_id)):
            raise ValueError("Missing authenticated session context")
        if idle_ttl <= timedelta(0) or absolute_ttl <= timedelta(0):
            raise ValueError("TTL must be positive")
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("Use an aware UTC datetime")
        raw_id = secrets.token_urlsafe(32)  # ~256 bits entropy
        self._records[self._digest(raw_id)] = SessionRecord(
            application=application,
            tenant_id=tenant_id,
            user_id=user_id,
            issued_at=now,
            idle_expires_at=min(now + idle_ttl, now + absolute_ttl),
            absolute_expires_at=now + absolute_ttl,
        )
        return raw_id

    def validate(
        self, raw_id: str, *, application: str, trusted_tenant_id: str,
        now: datetime
    ) -> SessionRecord | None:
        if not raw_id or not application or not trusted_tenant_id:
            return None
        # Invalid input (including Unicode) must be rejected without
        # triggering ASCII encoding errors on client requests.
        if not isinstance(raw_id, str):
            return None
        if re.fullmatch(r"[A-Za-z0-9_-]{20,128}", raw_id) is None:
            return None
        record = self._records.get(self._digest(raw_id))
        if record is None or record.revoked:
            return None
        if now >= record.idle_expires_at or now >= record.absolute_expires_at:
            return None
        if record.application != application:
            return None
        if record.tenant_id != trusted_tenant_id:
            return None
        return record

    def revoke(self, raw_id: str) -> None:
        # Must be called ONLY AFTER verifying permission to revoke session.
        if not isinstance(raw_id, str):
            return
        if re.fullmatch(r"[A-Za-z0-9_-]{20,128}", raw_id) is None:
            return
        record = self._records.get(self._digest(raw_id))
        if record is not None:
            record.revoked = True
```

### Why Does This Example Check Those Fields?

1. `secrets.token_urlsafe(32)` creates high-entropy session IDs; **never** use `random`, timestamps, user IDs, or predictable sequences.
2. Records store only the digest of the session ID; if the metadata store is read, attackers cannot directly reuse raw IDs as credentials. This **does not** protect if raw IDs leaked via cookies, logs, or requests.
3. `application` prevents Customer sessions from authenticating as Admin even if one side somehow obtains the same raw ID.
4. `trusted_tenant_id` must be resolved server-side from verified host/route and identity context; **never** read from arbitrary client-chosen query params.
5. Idle and absolute expiration are checked on use rather than relying solely on store TTL eviction.
6. `revoke()` here has no internal authz; callers must check **who may revoke which session** before calling. Production needs a dedicated authorized revocation API.
7. This example does not auto-extend idle TTL; real systems must define activity/refresh rules and update atomically under concurrent instances.

To perform **rotation after login/step-up**, mint a new session from verified context and invalidate the old session **within a consistent coordinated flow**. Never log either old or new IDs; issue the new cookie only after the new record persists.

### Unit Test: No Cross-Application or Cross-Tenant Session Reuse

```python
def test_session_is_scoped_and_revocable():
    store = DemoSessionStore()
    now = datetime.now(timezone.utc)
    sid = store.issue(
        application="customer",
        tenant_id="tenant-a",
        user_id="alice",
        now=now,
        idle_ttl=timedelta(minutes=30),
        absolute_ttl=timedelta(hours=8),
    )

    ok = store.validate(
        sid, application="customer", trusted_tenant_id="tenant-a", now=now
    )
    assert ok is not None and ok.user_id == "alice"

    # Cannot use Customer session to access Admin.
    assert store.validate(
        sid, application="admin", trusted_tenant_id="tenant-a", now=now
    ) is None

    # Cannot switch tenants merely by passing ID or editing parameters.
    assert store.validate(
        sid, application="customer", trusted_tenant_id="tenant-b", now=now
    ) is None

    # Check idle timeout: no infinite extension by activity.
    assert store.validate(
        sid, application="customer", trusted_tenant_id="tenant-a",
        now=now + timedelta(minutes=31)
    ) is None

    store.revoke(sid)
    assert store.validate(
        sid, application="customer", trusted_tenant_id="tenant-a", now=now
    ) is None


def test_unknown_or_invalid_session_does_not_allow():
    store = DemoSessionStore()
    now = datetime.now(timezone.utc)
    assert store.validate(
        "not-a-valid-session", application="customer",
        trusted_tenant_id="tenant-a", now=now
    ) is None
    assert store.validate(
        "phiên-không-hợp-lệ", application="customer",
        trusted_tenant_id="tenant-a", now=now
    ) is None
```

**Limitations:** this code tests only session constraints. It does not enforce invoice authorization, SSO, CSRF defense, TLS, cookie attributes, concurrency, Redis ACLs, rate limiting, or revocation API authz. Real systems also need to:

- Verify the user remains active and permitted for the specific action/resource.
- Validate session IDs against the right cookie/client, host, and request origin.
- Use stores with TTLs, atomic updates, size limits, and appropriate audits.
- Handle session fixation, token theft, CSRF, step-up, recovery, and failure modes.
- Never accept a raw session ID merely because its format matches demo patterns; look up the authoritative record.

## 10. Authorization Model Independent of Shared Sessions

An API should separate:

1. **Session validation:** returns verified identity, application, tenant, and auth strength.
2. **Authorization:** evaluates whether that identity holds `action` permission on the current `resource`.
3. **Execution:** performs the operation within verified data, version, and condition bounds.

Example invariants:

```text
session.application == accepting_application
session.tenant_id == trusted_request_tenant
session.valid_now == true
policy.permit(session.user_id, action, resource_id, tenant) == true
resource.tenant_id == tenant
=> only then may the action execute within that scope
```

Never store an unbounded `is_admin=true` flag for every app to trust. Even when sessions originate from an IdP, **Admin API authorization** may require different roles and MFA than the Customer API.

If sessions carry snapshotted permission metadata, include `policy_version`, expiry, and an invalidation strategy. Permissions revoked on the policy server must not be resurrected by stale session records.

## 11. Session Caching and Distributed Consistency

### 11.1. Caching Can Create a "Hidden Common Mechanism"

Applications sometimes combine central Redis with per-instance in-memory session caches. When a user logs out on instance A, instance B may continue accepting its stale local copy. If Admin API and Customer API share a cache keyed only by `user_id`, confusion worsens.

Cache keys need **sufficient security context**, for example:

```text
<environment>:<application>:<session-digest>:<policy-version>
```

Resource-level authorization records may also require `action`, `resource_id`, tenant, and policy-affecting attributes; never force every decision into one simplistic cache key.

### 11.2. Cache TTLs Must Not Override Security Constraints

Short TTLs cap stale session windows yet **do not automatically achieve instant revocation**. For admin apps, define acceptable revocation lag. If policy demands near-immediate revocation, implement explicit invalidation/central checks or fault-handling aligned with that requirement.

### 11.3. Race Conditions Across Logout, Refresh, and Permission Changes

Consider:

1. Request R1 reads a valid session.
2. An operator revokes permissions or the user logs out.
3. R1 executes a sensitive action using the stale decision.

There is no single rule for every business flow. Define **revocation semantics**: may previously authorized in-flight requests finish, or must permissions be verified at commit time? For fund transfers, permission edits, or deletions, verify at execution using transactions/versions and authoritative state.

In Redis, separate `get/check/set/delete` calls are not atomic together. Use transactions, controlled Lua scripts, or versioned compare-and-set patterns where needed; **never assume that because individual Redis commands are atomic, an entire workflow is atomic**.

## 12. Session Fixation, Hijacking, and Session Confusion

### 12.1. Session Fixation

**Session fixation** occurs when an attacker makes a victim adopt a session ID already known to the attacker, and the server keeps accepting that ID post-login. Mitigate by issuing fresh IDs at trust-level transitions, rejecting arbitrary client-supplied session IDs, and invalidating old IDs.

### 12.2. Session Hijacking

**Session hijacking** is taking over an active session, typically via cookies/tokens leaked through XSS, logs, TLS/config bugs, malicious extensions, or compromised devices.

Mitigations include proper cookie attributes, TLS, expiries, anomaly detection, scope restrictions, step-up for sensitive actions, and revocation. Rigid IP/user-agent binding breaks mobile users and **is not a universal cure**; weigh against the threat model.

### 12.3. Session Confusion

This is the risk of an app or tenant **misinterpreting session context**, such as:

- A Customer session accepted by the Admin API because both share secrets/serializers.
- A session with `tenant=a` accepted on a `tenant=b` request.
- A service looking up records by `user_id` while ignoring application or session ID.
- MFA completed in app A treated as satisfying step-up requirements for operation B despite stricter rules.

Remediation: bind `issuer/client/audience/application/tenant`, verify trusted origin, permissions, and expiry at every step, and separate keys/credentials where needed.

### 12.4. CSRF When Using Cookies

Browsers attach cookies automatically to in-scope requests. A malicious site can try triggering state-changing requests from an already logged-in user. Depending on flows, apply CSRF tokens, Origin verification, proper HTTP methods, and appropriate `SameSite`.

**CORS does not replace CSRF protection**; CORS mainly governs whether cross-origin JavaScript can read responses, not whether requests get sent.

## 13. Separating SSO from Sharing Session IDs

A common requirement is: "Log in once and use Customer, Support, and Admin without re-entering passwords." That does not require all three apps to **read the same session record**.

Proper pattern:

- **IdP** manages the shared authentication session and identity assertion protocol.
- **Customer app** maintains its own session with customer business permissions.
- **Support app** maintains its own session supporting ticket/delegation flows with distinct actor and subject.
- **Admin app** maintains its own session with action-specific step-up/MFA and stricter lifetimes.
- When an account is locked, apps support logout/invalidation mechanisms or bounded lifetimes per policy.

If implementing **single logout**, define scope and timing clearly. One app deleting its own cookie does not automatically clear the IdP session or other apps' sessions. Conversely, IdP logout does not always purge all local session records immediately; integrate front-channel/back-channel logout or matching session/token lifecycles.

### Never Reuse Tokens Across Audiences

A token issued for `customer-api` must not be accepted by `admin-api` simply because the signature is valid and the issuer matches. **Audience, scope, client, and auth conditions** must match the receiver. Because bearer tokens grant capability to whoever holds them within scope, verify them on every call.

## 14. Infrastructure Sharing Must Also Bound DoS Risk

Least common mechanism goes beyond authorization. A shared Redis cluster can be disrupted if one tenant or service:

- Creates massive numbers of sessions, exhausting memory.
- Holds excessive connections or runs CPU-heavy commands.
- Stores unusually large session records.
- Causes critical keys to be lost via eviction or wrong TTL policies.
- Triggers bursts raising latency and causing auth failures across other apps.

Safeguards:

1. Cap session counts, creation/refresh rates, and record sizes per user/tenant/app.
2. Set proper TTLs and monitor key counts, eviction rates, memory, latency, errors, and replication lag.
3. Partition quotas or separate instances/pools when criticality differs sharply.
4. Never mix evictable cache data with critical session state in the same eviction domain **without evaluating data-loss policy**.
5. Design graceful degradation: on Redis failure, APIs may return `503` or require re-login; **never** turn store failures into `authenticated=true`.
6. Test real HA/failover behavior, including dropped active sessions and ordering of revoke events after failover.

**A shared session store is a shared dependency.** Even with zero authorization flaws, an outage caused by one domain can lock another app out of authenticating users. That is also what least common mechanism seeks to reduce.

## 15. Verification Process After Modifying Shared Session State

Whenever adding an app, changing cookie scopes, updating middleware, or moving from in-memory sessions to Redis, compare before/after states against these questions:

| Change | Security Question | Evidence |
|---|---|---|
| Adding an app sharing the IdP | What permissions does the new app get; can it accept wrong-audience tokens? | Issuer/audience/client tests and separate policies |
| Connecting a new service to Redis | Which credential does it use, and which keys may it read/write? | Real ACLs, network policies, identity-based tests |
| Changing cookie `Domain` | Can cookies leak to less-trusted subdomains? | Browser inspection, headers, cross-origin flows |
| Changing session serializer/schema | Can old apps misparse new session records? | Versioning, migration, and rollback tests |
| Caching sessions at edge | Does permission revocation incur new lag? | Multi-instance logout/disable user tests |
| Increasing session TTL | How long can leaked credentials be abused? | Risk assessment, idle/absolute timeout tests |
| Embedding roles in sessions | Can stale roles still be used post-revocation? | Concurrent role-change and policy-version tests |
| Consolidating Redis clusters | Which tenants/services can contend for another's resources? | Quotas, fault injection, failover/load tests |
| Enabling support impersonation | Can actor and subject be confused, or permissions exceed the ticket? | Audits, scopes, SoD, cross-tenant tests |

Post-rollout, verify **runtime reality**: live Redis ACLs and active principals, actual keyspaces, browser-issued cookies, TTLs, session invalidation rates, secret-free logs, and whether legacy sessions remain unexpectedly valid.

## 16. Security Test Matrix for Shared Session State

| ID | Scenario | Expected Result |
|---|---|---|
| S01 | Valid Customer session used at Customer API | Authenticates exact user/tenant, then policy decides action/resource |
| S02 | Customer cookie sent to Admin API | Rejected as an admin session |
| S03 | Tenant A alters `tenant_id` query to B | Cannot access tenant B data or sessions |
| S04 | Support API uses its Redis credential to read Admin keys | Blocked by Redis ACL/identity |
| S05 | Low-privilege service attempts `SET` on another service's session record | Modification blocked; no forged privileges |
| S06 | User supplies a pre-chosen session ID before login | Post-login system issues new ID and invalidates/ignores old ID |
| S07 | Old cookie replayed after logout/revocation | Produces no valid session past policy revocation point |
| S08 | Idle timeout elapsed while record still lingers in storage | Server rejects via timestamp validation |
| S09 | Continuously active session passes absolute timeout | Cannot extend indefinitely via idle refresh |
| S10 | Admin role revoked while session stays alive | Sensitive actions stop working within allowed lag |
| S11 | Admin action requires MFA/step-up not met by Customer session | Denied or prompts appropriate step-up |
| S12 | State-changing CSRF request from disallowed origin | Blocked by chosen CSRF defenses with zero side effects |
| S13 | `__Host-` cookie issued by valid app | Carries `Secure`, `Path=/`, no `Domain`, exact scope |
| S14 | Support staff logs in on behalf of customer | Audit records real actor and subject; scope bounded to ticket |
| S15 | Redis or policy backend times out | Never auto-authenticates/allows; fails safely |
| S16 | Session record has malformed schema, empty tenant, or tampering | Never deserializes to broad rights; never defaults to `allow` |
| S17 | Logout on instance A, request sent to instance B | Revocation state consistent within SLA |
| S18 | Concurrent refresh and revoke requests on same session | Race never resurrects a revoked session |
| S19 | Service creates huge session counts or oversized keys | Quotas/rate limits protect other apps |
| S20 | Redis failover/restore from old snapshot | Never accidentally revives revoked sessions outside policy; check version/epoch handling |
| S21 | Same IdP issues tokens for Customer and Admin | Each API enforces distinct audience, scope, and auth strength |
| S22 | Deployment widens Redis ACLs or cookie `Domain` | Security diff catches it, requiring review and testing |
| S23 | Session ID/token appears in logs, analytics, or traces | Leak detected, redacted, and rotation/revocation executed |
| S24 | Old session calls a report download URL after access revocation | API/storage enforces download policy or tightly scoped capability |

### Negative Tests Must Inspect Side Effects

An HTTP `403` is not enough if the backend already enqueued a job or updated the DB before checking session/authorization. For each test, verify:

- Is the response safe without leaking out-of-scope identities/resources?
- Were DB, queues, session stores, caches, or storage modified improperly?
- Are the Redis/IAM permissions tested **the real workload permissions**, not mocks?
- Did audits record the right actor, app, tenant, action, and result without leaking raw session IDs?
- After retries, failovers, rollbacks, or revocations, does old state ever reappear?

Sample evidence record:

```text
TEST_ID: S04
ENVIRONMENT: isolated staging, synthetic data
ACTOR: support-api workload identity
TARGET: prod-test:admin:sess:<digest> (simulated key)
ACTION: GET outside support-api ACL scope
EXPECTED: permission denied, zero admin metadata/credential exposure
OBSERVED: <fill after test execution>
EVIDENCE: <effective ACLs, test logs, redacted audits>
RESULT: <PASS/FAIL>
OWNER: <responsible engineer>
```

Never mark `PASS` before executing tests, and never place real session tokens in test artifacts. Run Redis ACL or fault-injection tests only in authorized environments.

## 17. Practice Scenario: Shared Redis for Customer and Admin

A multi-tenant SaaS migrates from in-memory sessions to Redis to scale horizontally. Proposed design:

1. `customer-api`, `support-api`, and `admin-api` share one Redis cluster.
2. All three share the credential `redis-session-admin` with read/write access to all keys.
3. Cookie `session` uses `Domain=.example.test` with a 30-day TTL.
4. Session records contain `user_id`, `tenant_id`, `is_admin`.
5. Admin API checks only `is_admin`, without distinguishing application or session origin.
6. After demoting an employee, their session record keeps `is_admin=true` until natural expiration.
7. Logout clears only the current browser's cookie.
8. To "avoid impacting customers when Redis errors," middleware sets `allow=true` on timeout.

### Analysis

| Risk | Why Critical | Improvement |
|---|---|---|
| Over-privileged Redis credential | Compromising one API can alter sessions across all three apps | Per-app identities/ACLs, keyspaces, read/write perms; split store if needed |
| Broad-domain cookie | Sent to many subdomains, expanding trust surface | Host-only cookies per app; separate SSO via IdP |
| Shared `is_admin` session record | Weak app can effectively mint admin privileges | Verify application, auth strength, and admin policy server-side |
| Long TTL, no proper absolute policy | Leaked tokens remain valid too long | Idle/absolute timeouts, step-up, and rotation |
| Revoked role yet stale session | Demoted staff keep performing admin actions | Policy versions/invalidation/live permission checks |
| Logout only deletes cookie | Old raw session ID stays valid | Revoke record server-side and sync across instances |
| Timeout `allow=true` | Redis outage becomes auth bypass | Fail securely; return temporary errors or require controlled re-login |
| Shared Redis resources | One tenant/service can knock out sessions for all apps | Quotas, rate limiting, monitoring, and separate pools by risk |

### Implementable Improved Design

- **Customer, Support, and Admin** get separate session namespaces and host-only cookies.
- Each app's Redis account is scoped to its keyspace/commands; services never run with admin credentials.
- Identity provider enables SSO while apps manage their own sessions and authorization.
- Backends never trust client- or peer-supplied `tenant_id` or admin flags; sensitive permissions are verified via authoritative sources.
- Enforce high-entropy session IDs, rotation on login/step-up, timeouts, revocation, authz checks on use, and secret-free audits.
- Admin actions require scope, MFA/step-up, and current permissions; support impersonation tracks real actor, ticket, and tenant bounds.
- Run cross-app/cross-tenant tests, fault injection, and Redis ACL tests under real runtime identities; roll out incrementally so old/new session types cannot intermix.

### Self-Check Questions

1. Does adding three key prefixes while sharing the Redis root credential satisfy least common mechanism? **No.** Prefixes are conventions, not enforced boundaries.
2. Does splitting into three Redis instances fix Admin API trusting `is_admin` from clients? **No.** Proper policy and identity sources are required.
3. To support SSO, do all apps need one domain-wide cookie? **No.** An IdP enables SSO while apps keep separate sessions.
4. If Redis times out, should users become "temporary admins" to keep uptime? **No.** Auth/authz failures never grant permissions.
5. If a user holds a valid session, can they automatically export every tenant's data? **No.** Action/resource permissions are a separate check.

## 18. Architectural Options and Trade-Offs

| Option | Benefits | Costs / Risks to Address |
|---|---|---|
| One Redis cluster, separate ACLs and namespaces | Saves infrastructure, centralized ops | Compute/failover still shared; ACLs and isolation must be tested |
| Dedicated store for Admin, shared for lower-sensitivity apps | Cuts blast radius on admin flows | More complex ops, backups, HA, and monitoring |
| Centralized session service | More consistent revocation and policy | Becomes high-value target requiring dedicated hardening and HA |
| Per-app sessions + IdP SSO | Separates cookies/sessions/authz while keeping SSO UX | Must standardize protocols, logout, step-up, and error handling |
| Stateless signed tokens | Less store dependency for signature checks | Instant revocation harder; prevent cross-audience/scope misuse |
| Stateful opaque sessions | Easy record revocation and server context updates | Requires durable store, high availability, TTLs, multi-instance scaling |

**Stateless does not automatically mean safer than stateful**, nor vice versa. A validly signed JWT with an overly broad audience or stale long-lived claims still carries risk. A well-designed opaque session backed by overly broad Redis ACLs is also unsafe. Evaluate the **issuance path, usage path, and revocation path** together.

### Choosing by Actual Risk

A small platform can share a cluster for Customer and Support if ACLs/identities/schemas are cleanly split and shared infrastructure failure is acceptable. A product handling financial administration or highly sensitive data may require a **dedicated admin store and credentials**, approval workflows, step-up auth, short lifetimes, and strong revocation tests.

The number of Redis instances is not the sole security KPI. The key question is: **if one app, tenant, or credential is compromised, whose sessions can it interfere with and for how long?**

## 19. Sample Architecture Decision Record (ADR)

> **ADR-SEC-LCM-006 — Reduce Shared Session State Across Applications**
>
> **Context:** Customer, Support, and Admin plan to share a session store for scaling and SSO; cross-app/cross-tenant contagion is a risk if cookies, credentials, and role caches are shared.
>
> **Objective:** No service may read/modify another service's sessions or permissions outside controlled authorization APIs. Permission and session revocation latency must match risk level.
>
> **Options:** (A) Single shared cookie and Redis credential; (B) Single Redis cluster with separate identities/ACLs/keyspaces/cookies; (C) Dedicated store for Admin and Model B for remaining apps; (D) IdP SSO with separate sessions per app.
>
> **Decision:** Use separate app sessions and IdP SSO. Separate Admin sessions by permissions, cookies, and policy; physically separate Admin's store if risk/availability requires it. Each workload holds permissions solely for needed keyspaces/commands.
>
> **Controls:** High-entropy session IDs, application/tenant binding, host-only cookies, action/resource authorization checks, idle/absolute TTLs, rotation, and SLA-bound revocation; fail securely on session/policy store errors.
>
> **Trade-offs:** Higher effort managing multiple sessions and SSO/logout flows; cuts the risk of one weak app exposing or altering admin sessions and reduces privilege confusion.
>
> **Residual Risk:** Shared Redis infra can still fail/DoS; ACL drift, subdomain compromise, stale caches, live tokens, and revoke/refresh races remain possible. Owners assigned for monitoring and review.
>
> **Evidence:** Tests S01–S24, browser cookie verification, Redis ACL tests with real identities, multi-instance revocation, controlled chaos/failover, and post-deploy drift checks.

ADRs must state **which mechanisms remain shared and why that sharing is acceptable**, not merely say "added Redis to scale."

## 20. Pre-Release Checklist

- [ ] Listed every application, service, tenant, and environment sharing a session store or token infrastructure.
- [ ] Diagrammed trust boundaries across browsers, IdP, each app, session service/store, and data.
- [ ] Clarified sharing reasons: multi-instance, SSO, logout, or session management; never share solely for convenience.
- [ ] Session IDs have high entropy, cannot be guessed/chosen by clients, and are omitted from logs and unnecessary URLs.
- [ ] Session records bind exact application/audience, tenant, user, auth strength, timestamps, and revocation status.
- [ ] Cookie scope is minimized with `Secure`, `HttpOnly`, `SameSite` as appropriate; admin/customer never share cookies unnecessarily.
- [ ] State-changing endpoints enforce appropriate CSRF protections; CORS is never treated as CSRF defense.
- [ ] Redis/session stores enforce per-workload identities, keyspaces, and ACLs; no root/admin credentials given to apps.
- [ ] Redis DB indices, prefixes, or private networks are never treated as sole security boundaries.
- [ ] Policies protect secrets/signing keys, session records, backups, audits, and operator permissions.
- [ ] Sessions rotate on login or auth-level transitions per policy; old IDs are invalidated appropriately.
- [ ] Server-side idle timeouts, absolute timeouts, and TTLs are enforced consistently with no unbounded extension.
- [ ] Logout, account lock, and role revocation have designed semantics/SLAs across caches and multiple instances.
- [ ] Action/resource authorization runs independently of valid sessions; never trust stale `is_admin` or client-supplied tenants.
- [ ] Tokens/SSO assertions verify issuer, audience, client/scope, and expiration; tokens for other apps are rejected.
- [ ] No timeout/fallback branch converts `UNKNOWN` or `UNAVAILABLE` into `PERMIT`.
- [ ] Tested refresh/revoke races, failover/restore, schema/version mismatches, and resurrection of old sessions.
- [ ] Shared stores enforce quotas, rate limits, and monitoring for session creation, memory, eviction, and noisy neighbors.
- [ ] Negative tests cover cross-app, cross-tenant, missing permissions, session fixation, CSRF, exposed cookies, and policy failures.
- [ ] Tests inspect both responses and DB/queue/cache/store side effects, not merely HTTP status codes.
- [ ] ADR, owners, runtime evidence, incident/rollback plans, and post-change review schedule are in place.

**Remember:** Least common mechanism does not oppose every form of shared infrastructure. It requires **reducing unnecessary sharing of authority, sensitive data, and failure domains**. For shared session state, that means separating sessions by application and tenant, protecting cookies/credentials, restricting store permissions, verifying current authorization, and handling revocation/failover with proper semantics. When one weaker application is compromised, properly partitioned session mechanisms prevent attackers from automatically claiming privileges across the entire platform.
