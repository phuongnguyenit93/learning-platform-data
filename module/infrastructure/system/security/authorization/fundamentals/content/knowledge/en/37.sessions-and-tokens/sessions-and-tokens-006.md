# Token revocation: invalidating token validity

## Lesson objectives

After this lesson, learners can:

1. Distinguish **token expiration** (`expiration`) from **token revocation** (`revocation`) and explain why a JWT with a valid signature can still be unacceptable.
2. Choose appropriate revocation mechanisms for **access tokens**, **refresh tokens**, **sessions**, and tokens verified online or offline.
3. Design logout, lost-device, privilege revocation, account disablement, and tenant switching flows according to defined impact scopes.
4. Validate tokens on the server alongside **subject, action, resource, context** and current permissions; handle caches, multiple instances, and in-flight requests.
5. Write tests and gather evidence demonstrating that revocation takes effect on time, including refresh token reuse scenarios.

## 1. What problem does token revocation solve?

In `SECURITY_AUTHORIZATION_FUNDAMENTALS`, **authentication** determines identity, while **authorization** decides whether the subject may perform an action on a specific resource in a specific context. A token is a vehicle carrying or referencing credentials and delegated scope; a syntactically and cryptographically valid token **does not automatically prove that permissions remain valid**.

**Token revocation** is the act by an authoritative party of making a token or set of related tokens **no longer accepted before their normal expiration time**, according to system policy. Typical scenarios:

- A user logs out of one device or requests **logout from all devices**.
- A device or refresh token is stolen; the user reports loss of session control.
- An employee leaves the organization; the account or session is locked.
- An administrator revokes a role, scope, object-level permission, or tenant membership.
- The system detects that a refresh token was reused after rotation.
- An OAuth application or grant is no longer authorized by the account owner.

Distinguish the following:

| Concept | What happens | What must be checked |
|---|---|---|
| Expiration | Token passes `exp` (or expires per session store) | Check time, accounting for reasonable clock skew |
| Revocation | Token is invalidated before expiration | Reference authoritative revocation state or version |
| Permission revocation | Role/grant/ACL/attribute for an action changes | Recompute authorization from current permissions; may not require killing every token |
| Account/session disable | Account or session is locked | Every token bound to that state must be blocked per contract |

**Example:** Alice holds a JWT access token with `exp=12:00` and role `admin`. At 10:30 an administrator removes the role. At 10:31, the JWT signature and `exp` remain valid. If the API merely decodes the role from the JWT and allows `invoice.export`, the `ALLOW` decision may be stale. The system needs one of two mechanisms: binding and checking current permission validity when processing requests; or explicitly defining an acceptable delay window and ensuring that window is never exceeded.

## 2. Which tokens are revoked and at what scope?

| Type | Primary role | Common verification and revocation methods |
|---|---|---|
| **Opaque access token** | Non-self-describing string representing API access | Resource server/API gateway queries authorization server or state store (introspection); flip status to inactive |
| **JWT access token** | Contains signed claims; API can verify offline | Verify signature, `iss`, `aud`, `exp`, `nbf`, etc., plus denylist, session state, permission version/epoch, or short lifetime per contract |
| **Refresh token** | Requests new access tokens from authorization server | Invalidate at token endpoint/grant store; use rotation, reuse detection, and token family revocation where appropriate |
| **Session cookie / session ID** | Maintains browser login session | Invalidate session ID in session store or via version; clearing client-side cookies is only supplemental |
| **ID token (OpenID Connect)** | Conveys authentication event info to client | Not used as an access token to call APIs; logout/session revocation requires separate mechanisms |

A token may be tied to **one session**, **one device**, **one client application**, **one grant**, **one tenant**, or **one privilege version**. Before implementing, define the exact **revocation target**:

- **A single token**: invalidate that specific token, typically via `jti` or token ID.
- **A single session/device**: invalidate tokens bound to that session while keeping sessions on other devices active.
- **A grant or refresh token family**: block continued token exchanges across the entire grant/rotation lineage.
- **All sessions of a subject**: e.g., when locking an account or responding to identity compromise.
- **A specific permission/scope/tenant**: block the revoked action while allowing remaining valid permissions to continue.

"Revoking a refresh token" does not automatically invalidate already-issued **JWT access tokens** at APIs. Invalidating associated access tokens depends on the authorization server, resource server design, and security contract; it must be implemented and tested separately.

## 3. Defining when revocation takes effect

Timestamps to distinguish:

1. `t_requested`: revocation command arrives at the system.
2. `t_committed`: authoritative source records the token/session/grant as revoked.
3. `t_effective`: time by which all enforcement points must obey the new state.
4. `t_observed`: time when tests observe the first rejection or the last `ALLOW`.

For sensitive permissions, the system may commit that **all new requests starting after a successful revocation response are rejected**. If eventual synchronization is permitted, define maximum lag `W` and ensure new requests from `t_committed + W` onward cannot use old tokens.

Never claim "immediate revocation" if the server simply waits 15 minutes for a JWT's `exp` to lapse. Likewise, revocation cannot retroactively undo a response or side effect completed **before** the effective cutoff. For requests already in flight but not yet committed on sensitive operations, specify whether a re-check immediately before execution is required.

### Distinguishing timestamps with cached data

When checking session or token status via cache, `cacheTTL` cannot exceed the policy's acceptable staleness limit without another versioning/invalidation mechanism. Watch for this bug:

```text
10:00:00  JWT access token issued, expiring at 10:15
10:02:00  API caches session=ACTIVE state for 5 minutes
10:03:00  Administrator invalidates session in authoritative store
10:03:02  API reads cached session=ACTIVE, still returns ALLOW
10:07:00  Cache expires, API finally begins returning DENY
```

This scenario violates an immediate-revocation contract; it also violates a two-second max-lag contract. Tests must measure **API output**, not just confirm that the database update succeeded.

## 4. Revocation strategies

### 4.1. Opaque tokens and online checks

The resource server receives an opaque token and sends it to the authorization server (or queries an authoritative store). The result includes `active` status along with needed trusted attributes. Once revoked, the token becomes inactive; subsequent requests are denied per contract.

**Pros:** supports per-token/grant/session revocation and fast propagation. **Trade-offs:** adds network lookup, latency, service dependency, and risk of caches returning stale `active` results. For sensitive operations, define clear rules when the verification service is unavailable: never default to allow because a lookup failed.

In OAuth 2.0, RFC 7662 defines **token introspection**; when a token is inactive, the minimal response contains `"active": false`. Do not confuse introspection with the token revocation endpoint itself.

### 4.2. Self-verifying JWTs and denylists

JWT access tokens with valid signatures typically remain accepted offline by APIs until `exp`. A denylist by `jti` (or one-way token fingerprint) stored until token expiration can be added:

```text
If signature/issuer/audience/type/time invalid -> REJECT
If jti is in denylist -> REJECT
If session/user is locked -> REJECT
If scope/tenant/resource fails current policy -> DENY
Otherwise -> proceed with action
```

Denylists require each request to consult sufficiently fresh state; denylist caches or Redis disconnects can weaken revocation guarantees. Key entries by issuer/token namespace to avoid ID collisions and retain revocation entries until `exp` plus allowed clock skew.

Do not store raw bearer tokens in logs or denylist stores when safe identifiers can be used. Hashing tokens reduces exposure in state stores, though hashing techniques, keys, and data-correlation risks must be managed; JWT `jti` values must be generated unpredictably and signatures verified before trusting them.

### 4.3. Session version, subject epoch, and permission version

A way to perform bulk revocation is maintaining a **monotonically increasing version** in an authoritative source:

```text
user-42: session_version = 8
access token: session_version = 7
=> token is no longer valid, even though signature and exp are unexpired
```

When a user selects "logout all sessions", increment `session_version`. For single-device revocation, use `session_id` or a per-session version. For role/scope changes, use a subject, tenant, or grant `authz_version` and force re-evaluation on version mismatch.

**Points to note:**

- Comparing only `iat >= revoked_after` can suffer from timestamp resolution and clock skew boundary bugs. Monotonic versions are usually cleaner to check.
- Ensure version updates occur inside the authoritative commit transaction; version caches and replicas must follow the same consistency contract.
- Object/tenant permissions can change without the user's version changing; versions must cover the right **decision dependencies**.
- Permission changes do not necessarily require revoking the entire session. The system can keep the authenticated session intact while **recomputing authorization** for affected actions.

### 4.4. Short-lived access tokens and controlled refresh tokens

One way to reduce exposure is short-lived access tokens paired with online-verified, revocable refresh tokens. After revoking the refresh token, the client cannot obtain new access tokens, yet **existing access tokens remain usable until expiration** unless additional blocking exists. Therefore, **short lifetimes shrink the exposure window; they do not equate to immediate revocation**.

For high-privilege operations, combine short lifetimes with online session/permission status checks and immediate invalidation during incidents.

## 5. Typical revocation flow

```mermaid
sequenceDiagram
    participant U as User / Admin
    participant AS as Authorization Server
    participant DB as Session / Grant Store
    participant C as Cache / Event Bus
    participant API as Resource Server
    U->>AS: Revoke session / grant / token
    AS->>DB: Commit REVOKED or increment version
    DB-->>AS: Committed
    AS->>C: Invalidate and broadcast new version
    AS-->>U: Result per contract
    U->>API: Send old token
    API->>API: Verify token + check fresh state
    API-->>U: 401 / access denied
```

The crucial point is that **the resource server must actually enforce the new state**. Emitting a `session_revoked` event does not prove every API instance has cleared its cache. If a revocation endpoint reports success before the change reaches all required enforcement points, the contract must publish the lag bound and enforce mechanisms guaranteeing that bound.

### OAuth 2.0 token revocation (RFC 7009)

OAuth 2.0 defines a **revocation endpoint** for clients to ask the authorization server to revoke a token. Illustrative HTTPS request:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

token=<REDACTED>&token_type_hint=refresh_token
```

In practice, the client must be authenticated or identified according to client type and server-supported methods; send over HTTPS, and never put tokens in query strings or logs. `token_type_hint` is a lookup optimization hint, **not proof of token classification**. The server must control which clients may revoke which tokens/grants, preventing arbitrary callers from invalidating other users' tokens.

Per RFC 7009, a successful response is typically HTTP `200`, even if the submitted token was already invalid or unrecognized; do not infer from HTTP `200` that all related access tokens immediately stopped working. The server must support revoking refresh tokens and should support revoking access tokens; invalidating sibling tokens under the same grant depends on policy and implementation support. Verifying post-revocation state at the **resource server** is what confirms effectiveness on resources.

## 6. Refresh token rotation and reuse detection

Refresh tokens typically live longer than access tokens, making them prime targets if leaked. **Refresh token rotation** issues a new refresh token on each refresh and marks the previous one as used:

```mermaid
flowchart TD
    A["Client sends refresh token R1"] --> B{"Is R1 active and unused?"}
    B -->|Yes| C["Atomic transaction: mark R1 used"]
    C --> D["Issue new access token + R2"]
    B -->|No, suspicious reuse| E["Evaluate replay / incident"]
    E --> F["Revoke token family or require re-login"]
    B -->|Revoked or expired| G["Reject"]
```

The state store should retain the **refresh token identifier hash**, `token_family_id`, `session_id`, `client_id`, `expires_at`, status, and predecessor/successor links. Marking R1 used and creating R2 must be an **atomic transaction** or equivalent mechanism preventing two concurrent requests from exchanging R1 for two valid tokens.

If R1 appears again after being used, that signals potential replay/compromise; policy may revoke the entire family, raise alerts, and force re-authentication. However, **two parallel refresh requests sent by the same application** can also cause unintended reuse. Systems should reduce client-side contention (single-flight refresh), handle duplicates safely, and assess risk. Never turn a "grace period" into an opening where the same refresh token mints unlimited new tokens.

**Differential case to test:** single-device logout revokes only that device's family; logout-all must revoke all families/sessions belonging to the account per contract. Rotating a refresh token at the authorization server does not guarantee APIs block old access tokens if JWTs are still verified offline.

## 7. Authorization server and resource server must coordinate

An API must distinguish a **valid token for authentication** from **current permission to perform an action**:

```mermaid
flowchart TD
    A["Request + Bearer token"] --> B{"Signature / iss / aud / typ / exp valid?"}
    B -->|No| Z["401: Unauthenticated"]
    B -->|Yes| C{"Session / token / grant still active?"}
    C -->|No| Z
    C -->|Yes| D{"Action on resource and tenant permitted?"}
    D -->|No| E["403 or 404 per disclosure policy"]
    D -->|Yes| F["Execute on server + audit"]
```

For JWTs, signatures must be checked against explicit allowed algorithms, matching `iss`, `aud`, `typ`, `exp`, and `nbf` (if present). Never accept a token merely because the client declares a role/scope; never use an ID token as a bearer access token. Token/session state may come from online introspection, a denylist, or a version check. Final decisions must still check permissions against **trusted resources loaded on the server**, never trusting a client-supplied `resource_tenant_id`.

Pseudo-TypeScript example (dependency functions are abstractions that must be implemented securely):

```ts
async function exportInvoice(bearerToken: string, invoiceId: string) {
  const token = await verifyAccessToken(bearerToken, {
    issuer: EXPECTED_ISSUER,
    audience: "billing-api",
    tokenType: "access",
  }); // Verifies signature, alg allowlist, exp, nbf, iss, aud, typ.

  // Lookup uses a source fresh enough per revocation contract.
  const session = await sessions.getCurrent(token.sessionId);
  if (!session || session.revoked || session.userId !== token.sub) {
    throw new UnauthorizedError();
  }
  if (session.version !== token.sessionVersion) {
    throw new UnauthorizedError();
  }

  const invoice = await invoices.getById(invoiceId);
  if (!invoice) throw new NotFoundError();

  const allowed = await authorization.can({
    subjectId: token.sub,
    action: "invoice.export",
    resource: invoice, // Tenant and owner fetched from database.
    context: { sessionId: session.id },
  });
  if (!allowed) throw new ForbiddenError();

  // For long flows or high privileges, re-check at commit time per policy.
  return exportService.export(invoice);
}
```

This example intentionally uses abstract APIs; real systems must add tenant checks, race protections, and proper error handling. If token/session status lookup fails, especially on sensitive endpoints, enforce an explicit failure policy; never silently "temporarily allow" based solely on an old token.

**401 and 403:** invalid, expired, or revoked tokens typically return `401 Unauthorized` (with an appropriate challenge when using Bearer). Valid tokens lacking permission for the action/resource typically return `403 Forbidden`, or `404` if the system hides resource existence. Pick a consistent convention and verify **no side effects** occur upon denial.

## 8. Common design flaws

| Flaw | Why it is dangerous | Remediation |
|---|---|---|
| Only deleting browser tokens on logout | Stolen tokens continue being accepted by the server | Revoke session/grant server-side, then clear client cookies/tokens |
| Revoking refresh token and assuming access tokens die immediately | Old JWT access tokens may remain valid until `exp` | Check online/denylist/version at APIs or publish explicit lag bounds |
| Caching `active=true` for too long | Revocation decisions fail to reach enforcement points on time | Proper invalidation, version checks, bounded TTLs |
| Blocking only at the API gateway | Workers, WebSockets, jobs, or internal APIs may bypass the gateway | Enforce authorization at every trusted access point |
| Deleting one cache key and assuming safety | Other replicas or in-flight requests may write back stale `ALLOW` | Use monotonic versions, test write-after-invalidate, sync across instances |
| Putting `jti` in a denylist without protecting lookups | Network partitions cause checks to be bypassed | Define explicit fail policy, metrics, and test infrastructure failures |
| Revoking entire sessions for an ACL change | Over-broad invalidation disrupts service | Separate token/session revocation from permission re-evaluation |
| Skipping tenant/object checks after token verification | Tenant A token used to query tenant B resources | Server checks permissions by subject/action/resource/context |
| Logging raw bearer tokens in audit logs | Logs become a source for session hijacking | Log only safe IDs/fingerprints; mask secrets |

### Notes on cookies and logout

If sessions are carried via cookies, logout must invalidate the session server-side; sending an expired `Set-Cookie` deletes the browser copy but cannot stop copied tokens/session IDs. Cookies should carry appropriate `Secure`, `HttpOnly`, and `SameSite` flags, and state-changing cookie endpoints need CSRF protection. With OAuth or SSO, **application logout**, **identity provider logout**, and **OAuth grant revocation** may be three separate operations.

## 9. Testing token revocation

Tests must use **old tokens issued prior to revocation**, hit **multiple API instances**, and measure from when the change committed. Every test case should include a valid control request to avoid false passes where "everything is blocked."

| Test case | Setup | Action | Expected after effective point |
|---|---|---|---|
| RV-01 Revoke access token | Access token T can read resource | Revoke T | T rejected across all API replicas; unrelated valid T2 still works |
| RV-02 Revoke refresh token | R1 refreshes successfully | Revoke R1 | R1 cannot mint new access tokens; evaluate issued access tokens separately |
| RV-03 Single-device logout | Sessions S1 and S2 active | Revoke S1 | S1 tokens rejected; S2 works per policy |
| RV-04 Logout all devices | Two sessions with unexpired access tokens | Revoke all | Tokens from both sessions rejected within deadline |
| RV-05 Lock account | User logged in | Disable user | All endpoints for that user obey locked state |
| RV-06 Revoke role | Token states `role=admin` | Remove role on server | `admin.action` returns `DENY`; still-permitted operations may continue |
| RV-07 Switch/remove tenant | User accesses tenant A | Remove A membership | API returns no tenant A data, ignores old scope/claims |
| RV-08 Refresh token reuse | R1 rotated to R2 | Resend R1 | Reuse detected and handled per policy; no illegal parallel chains |
| RV-09 Concurrent refresh | Two concurrent requests use R1 | Atomic rotation | No two valid token branches outside design |
| RV-10 Lost cache invalidation | T active on A/B | Revoke; drop event to B | B still obeys revocation bound or fails safely |
| RV-11 Queued job | Token valid at enqueue | Revoke before worker exports data | Job re-checks per contract, produces no unauthorized output |
| RV-12 Race with in-flight request | Sensitive request processing | Revoke prior to commit | Behavior matches specification for re-checking at execution point |

Pseudo-Vitest integration test example (`fixture`, `auth`, `api` adapters provided by project):

```ts
import { expect, it } from "vitest";

it("rejects access token of a revoked session", async () => {
  const user = await fixture.createUser();
  const session = await auth.signIn(user);
  const tokenBeforeRevoke = session.accessToken;
  const invoice = await fixture.createInvoiceFor(user);

  const warm = await api.exportInvoice(tokenBeforeRevoke, invoice.id);
  expect(warm.status).toBe(200);

  await auth.revokeSession(session.id);
  await fixture.waitForRevocationCommit(session.id);

  // Example assumes revocation contract takes effect immediately after commit.
  for (const replica of fixture.apiReplicas) {
    const response = await api.exportInvoice(
      tokenBeforeRevoke, invoice.id, { replica }
    );
    expect(response.status).toBe(401);
    expect(await fixture.exportArtifactExists(response.requestId)).toBe(false);
  }

  const unaffected = await auth.signInAnotherUserWithExportPermission();
  const control = await api.exportInvoice(unaffected.accessToken, invoice.id);
  // Practice fixture grants proper permission on the invoice to the control user.
  expect(control.status).toBe(200);
});
```

In systems with lag bound `W`, test at the **specified effective boundary** and afterward using a controlled clock or event barriers; avoid fixed `sleep` calls that make CI flaky. Before marking a test PASS, confirm the revocation committed, all relevant endpoints/replicas were tested, the API returned no data and created no side effects.

A test that only verifies `/revoke` returns HTTP `200` **does not prove the token is blocked at the resource server**.

## 10. Observing and auditing the revocation process

To investigate and prove effectiveness, record:

- **Who** requested revocation, **why**, and which tokens/sessions/grants and scopes were affected.
- Request timestamp, commit timestamp, new version, and contractual effective timestamp.
- Invalidation outcomes, unsynchronized instances/consumers, and counts of rejected accesses or lingering `ALLOW`s past the effective boundary.
- `request_id` or `correlation_id` linking the revocation operation to resource server checks.
- Incident conclusions, handler, and post-remediation test evidence.

**Never log access tokens, refresh tokens, session cookies, secrets, or personal payloads.** Use non-secret session references or protected fingerprints; logs must have access controls and retention policies.

Useful metrics: `revocation_effective_lag` (time from commit until token is no longer accepted), false `ALLOW` count past effective time, cache invalidation failure rate, suspicious refresh reuse count, and percentage of endpoints/jobs with revocation tests. Concluding "no bugs" requires sufficient coverage evidence; missing logs on a replica must be recorded as **unverified**, not PASS.

## 11. Scenario exercise: lost device and tenant permission revocation

A SaaS product has two tenants `alpha` and `beta`. Support agent `agent-7` uses a phone and a laptop; each device has its own refresh token. At 14:00, the agent reports the phone lost. An administrator revokes the phone session; the laptop must continue working normally. At 14:03, support access to tenant `beta` is also revoked, while permissions in `alpha` remain intact.

The API uses 20-minute JWT access tokens and caches `active` session state for 5 minutes. Only the phone's refresh token was revoked; the API only checks the JWT signature without checking session or server-side permissions.

**Questions:**

1. After 14:00, what can someone holding the phone continue doing if they extracted the access token? Why?
2. What design changes are needed to achieve "phone tokens blocked immediately upon successful revocation" without blocking the laptop?
3. After 14:03, what checks ensure the user cannot read `beta` data while retaining valid access to `alpha`?
4. Propose three test cases and the evidence to collect.

**Answer hints:**

- The old JWT access token can remain accepted until `exp`; revoking the refresh token only blocks minting future tokens, which is insufficient to revoke active access tokens.
- Bind tokens to a `session_id` with sufficiently fresh status checks, or a per-**phone session** denylist/`session_version`; ensure every resource server obeys the contract. Verify via control test that the laptop's access token remains allowed.
- After tenant permission changes, server-side authorization must check current membership/scope/ACL against the resource rather than relying solely on the JWT's tenant claim. `beta` requests must return `DENY` on time, while valid `alpha` requests still return `ALLOW`.
- Test (a) phone sends old access token after revocation → `401`; (b) laptop sends valid token for `alpha` resource → allowed; (c) laptop attempts to access `beta` resource after revocation → `403` or `404` per policy, with no data or side effects. Save request IDs, commit timestamps, statuses, decision logs, and tested replicas.

## 12. Checklist before considering revocation operational

1. Identified whether **token, session, grant, or permission** is revoked and which tenants/devices are affected.
2. Established an explicit **effectiveness contract** and maximum acceptable window for stale `ALLOW`s.
3. Unexpired access tokens are still checked for validity when required by policy; valid signatures are never confused with current permissions.
4. All **APIs, workers, jobs, gateways, and privileged flows** enforce the revocation mechanism properly.
5. Caches, replicas, delayed or lost events, state store outages, and races with new token issuance are all tested.
6. Refresh rotation is atomic; replay detection and revocation scopes follow policy.
7. Tested with **real old tokens**, alongside valid permission controls, checking both responses and side effects and storing secret-free evidence.

**Conclusion:** Token revocation is part of ensuring authorization over time. Only when **the right token or session is invalidated**, **enforcement points apply changes on time**, and **per-resource/tenant permissions continue to be checked on the server** can a system revoke access in a verifiable way.
