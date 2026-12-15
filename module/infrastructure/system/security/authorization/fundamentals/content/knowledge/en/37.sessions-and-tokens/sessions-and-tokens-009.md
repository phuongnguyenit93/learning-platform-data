# Refresh token authorization: controlling permissions when using refresh tokens

In systems using OAuth 2.0 or similar session mechanisms, an **access token** typically has a short lifetime. When the access token expires, the application can use a **refresh token** to request a new access token without forcing the user to log in on every request. This mechanism improves user experience, yet also creates a path for long-lived session continuity. If a refresh token is stolen, used by the wrong client, or keeps working after permissions are revoked, an attacker can retain access far longer than intended.

**Refresh token authorization** is the set of checks at the **authorization server** that decide whether a refresh token is still permitted to exchange for new tokens, what permissions the new token may carry, for which client, tenant, and resources, and how the old refresh token must be handled. This lesson belongs to the **Session and token** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It ties into authorization by **subject – action – resource – context**, RBAC, ABAC, per-object/tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

Guiding principle: **possessing a valid refresh token does not mean being permitted to perform every action on resources**. A refresh token allows requesting new tokens within the boundaries of an active grant/session; the resource server must still check actual permissions for every operation.

## Learning objectives

After this lesson, learners can:

1. Explain the roles and differences among access tokens, refresh tokens, login sessions, OAuth grants, and resource access decisions.
2. Identify the conditions the server must verify before exchanging a refresh token: client, subject, grant, tenant, scope, audience, lifetime, context, and policy.
3. Design **refresh token rotation**, replay detection, token family revocation, and concurrent request handling.
4. Analyze how changes to roles, ACLs, or ABAC policies affect permissions issued in new access tokens.
5. Apply storage, auditing, monitoring, and testing practices to mitigate token leaks, privilege escalation, and cross-tenant access.

## 1. What job does a refresh token perform?

### 1.1. Distinguishing the concepts

| Component | What is it used for? | What to remember about authorization |
| --- | --- | --- |
| **Login session** | Tracks login state, device, lifetime, and security conditions | An existing session does not by itself prove the user may operate on resources |
| **Access token** | Presented to APIs/resource servers to invoke resources and actions within a limited lifetime | Must verify issuer, audience, expiration, and request-specific permissions |
| **Refresh token** | Presented to the authorization server/token endpoint to obtain new tokens | Never used as a bearer credential to access business APIs |
| **OAuth grant** | Records that a client was authorized to access a set of scopes/resources for a subject | New tokens must never exceed the bounds of the still-valid grant |
| **Role/ACL/policy** | Defines the subject's actual permissions on objects/tenants/context | May change between two refreshes; never treat old decisions as permanent truth |

Example: user `u_42` logs into a project management app in tenant `t_acme`. The client receives:

```text
access_token:
  used to call APIs in audience=project-api
  scope="project:read document:update"
  10-minute lifetime (illustrative only)

refresh_token:
  sent only to the authorization server's token endpoint
  belongs to grant of user u_42, client web-bff, tenant t_acme
  can be independently revoked, rotated, and expired
```

If the access token expires after 10 minutes, the client can send the refresh token to the token endpoint. However, if within those 10 minutes an admin revoked the user's `project_editor` permission, the authorization server must issue the new token reflecting **permissions and grants still permitted at refresh time**. The resource server must also enforce authorization on incoming requests.

### 1.2. Authentication and authorization at two distinct points

1. **At refresh:** the authorization server verifies the issued token, valid client or holder key, still-active grant, whether the subject/session may continue, and that requested permissions stay within limits.
2. **At API call:** the resource server verifies the access token and decides whether the specific action is permitted on the current resource, tenant, and context.

These two decisions serve different purposes. The token endpoint may grant `document:update` scope under a still-valid grant, yet the API still rejects `PATCH /documents/doc_17` if the document is locked, belongs to a different tenant, or the subject no longer holds the appropriate role. Conversely, denying a refresh does not automatically invalidate previously issued access tokens immediately if they remain unexpired and the system lacks revocation/introspection or dynamic permission checks.

## 2. Controlled refresh token flow

Basic OAuth 2.0 request example:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh_token_value>
```

This example only illustrates structure. In real deployments, the token endpoint must run over HTTPS, enforce **client authentication** for confidential clients, or verify appropriate sender binding/rotation for public clients. Never let refresh tokens appear in query strings, URLs, analytics, or raw request logs.

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant DB as Grant/Token store
    participant PDP as Policy / Identity state
    participant RS as Resource server

    C->>AS: POST token (grant_type=refresh_token)
    AS->>AS: Verify client, TLS, holder proof if present
    AS->>DB: Look up token, check status/rotation
    AS->>PDP: Check grant, subject, tenant, scope, policy
    alt Token, grant, and context valid
        AS->>DB: Transaction: consume old token, store new token, audit
        DB-->>AS: Commit succeeded
        AS-->>C: New access token + new refresh token if rotating
        C->>RS: Request with new access token
        RS->>RS: Verify token and authorize action/resource
        RS-->>C: API result
    else Invalid or revoked
        AS-->>C: invalid_grant or corresponding error
    end
```

Never issue a new access token before the server has verified and committed refresh token state under the chosen protection mechanism. If any step fails, never return tokens as though the refresh succeeded.

### 2.1. Decision checklist at the token endpoint

| Question | Meaning | Outcome when unmet |
| --- | --- | --- |
| Does the refresh token exist and remain valid? | Check issued token, expiration, active/revoked/used status | Reject; issue no new tokens |
| Is the client the exact client bound to the grant? | Prevent client B from exchanging client A's token | Reject with `invalid_grant` or appropriate client auth error |
| Did the client prove the bound secret/key? | Verify confidential client or sender-constrained proof | Reject; never skip verification |
| Are the grant/session and subject still active? | Logout, admin revoke, disabled user, session timeout | Reject or require re-login |
| Are the tenant and resource audience still allowed? | Prevent refresh from switching to ungranted tenants or APIs | Reject or restrict to permitted set |
| Are requested scopes within the existing grant? | Prevent asking for `admin` or new permissions | Reject requests exceeding grant |
| Does current policy permit continuation? | Risk, MFA, consent, session lifecycle, org governance | Reject, require interactive/step-up auth where appropriate |
| Was the token reused after rotation? | Detect possible replay from token leak | Handle per reuse-detection policy and revoke family |
| Is the operation concurrent with a permission change? | Avoid issuing tokens based on stale permission snapshots | Use appropriate consistency/versioning mechanisms |

Relying solely on a JWT-formatted refresh token's signature and `exp` field **is insufficient**: server-side grant/session or revocation status must be checked. Many systems use **random opaque** refresh tokens with state stored at the authorization server for clean rotation and revocation. If self-contained tokens are used, the design must still handle used/revoked states and replays; signatures do not solve those problems.

## 3. Scope, audience, and tenant: refresh never escalates privileges

### 3.1. Do not escalate scope beyond the initial grant

Suppose an OAuth grant issued:

```text
subject:      user:u_42
client:       web-bff
tenant:       t_acme
audience:     project-api
scopes:       [project:read, document:update]
```

On refresh, the client may request keeping the same scopes or **narrowing scopes** within the active grant/policy. Sending `scope=tenant:admin` when the grant lacks that permission must be rejected by the server. Nor should scopes be silently upgraded simply because the user recently received a higher role; new OAuth permissions typically require a corresponding authorization/consent flow.

This requires distinguishing:

- **Scopes delegated to the client**: upper bound the client may use from the current grant.
- **Effective permissions of the user**: RBAC/ABAC/ACL across tenants and resources at evaluation time.
- **Scopes of the new access token**: never exceed the grant; if current policy requires narrowing, scopes may be reduced or the refresh rejected.

The constraint can be expressed in a simple example:

```text
newAccessScopes ⊆ priorGrantScopes
newAccessScopes ⊆ scopesAllowedByCurrentPolicy
```

**Never use this scope intersection to replace object-level authorization.** A `document:update` scope does not specify which documents may be edited. When executing updates, the resource server still checks `documentId`, owner, project, tenant, and ABAC conditions.

### 3.2. Prevent switching tenants or audiences via refresh

A user may belong to both `t_acme` and `t_beta`, yet a refresh token issued for a grant in `t_acme` should not automatically exchange for an access token in `t_beta`. Similarly, a refresh token bound to `project-api` cannot arbitrarily ask for `billing-api` permissions if the grant does not cover that resource.

In multi-tenant systems, explicitly store `tenant_id` (or allowed tenant set if the grant design supports it) and corresponding audience/resource indicators. When switching tenants is needed, the server must verify membership, policy, and grant for the target tenant. If switching tenants requires new authorization, run that flow instead of using refresh tokens as a shortcut.

Suspicious request example:

```json
{
  "grant_type": "refresh_token",
  "requested_tenant": "t_beta",
  "requested_scope": "tenant:owner",
  "requested_audience": "billing-api"
}
```

These field names illustrate an internal protocol, not default OAuth token endpoint parameters. The server must reject any attempt to exceed the grant or switch to unapproved boundaries, even if the client sends all fields or the old access token once carried a high role.

### 3.3. Permissions revoked between two refreshes

A typical sequence:

```text
10:00 User has project_editor, receives access token AT-1.
10:04 Admin revokes project_editor on project:p_17.
10:05 Client sends refresh token to request AT-2.

Authorization server:
  - verifies refresh token + client + grant;
  - loads current permission info per consistency requirements;
  - omits revoked project_editor permission from AT-2;
  - may downscope, reject refresh, or issue AT-2 with
    still-valid scopes, per app contract and policy.

Resource server:
  - must still authorize every operation against specific resources.
```

An already-issued `AT-1` may remain unexpired. If it is a self-contained JWT and the resource server only checks signature/`exp`, role revocation might not affect `AT-1` yet. Meeting immediate-revocation requirements calls for appropriate mechanisms such as introspection/revocation, dynamic API permission checks, effective permission versions, or very short access token lifetimes paired with a defined acceptable revocation lag. **Refresh token rotation does not automatically revoke old access tokens.**

## 4. Initial refresh token issuance: who should hold long-lived tokens?

Not every client or OAuth flow needs a refresh token. The authorization server should decide based on client type, risk, requested scopes, session continuity needs, and organizational policy.

| Client model | Common management approach | What to avoid |
| --- | --- | --- |
| Web backend/BFF (confidential client) | Store refresh token on server, authenticate client at token endpoint; browser holds only a protected session cookie | Sending refresh tokens down to HTML/JavaScript unnecessarily |
| Browser-based SPA (public client) | Consider BFF; if keeping refresh tokens in browser, apply appropriate protections like rotation/sender constraints as platform permits | Storing long-lived tokens in `localStorage` and assuming XSS cannot steal them |
| Mobile/native app (public client) | Authorization Code + PKCE; store tokens in OS-provided secure storage, rotation/sender constraints when available | Hardcoding a shared client secret into publicly distributed apps |
| Service-to-service via client credentials | Usually request fresh access tokens via client authentication when needed | Issuing long-lived refresh tokens for client credentials without clear need and policy |

A **public client** cannot keep a shared client secret truly confidential like a server. Measures like **refresh token rotation** or **sender-constrained tokens** (e.g., bound via DPoP/mTLS keys where appropriate) mitigate replay of leaked tokens. Rotation and sender constraints address different risks and may be combined when architecture and policy warrant.

Upon issuance, record at least: subject, client, grant ID/family ID, scopes and audience, tenant, creation time, absolute expiration, max idle duration, session/device, and revocation policy. User logout or admin session revocation must propagate to the corresponding refresh grant.

### 4.1. Where to store refresh tokens?

- **Backend/BFF:** tokens sit in an access-controlled server store; browser cookies represent only the session. Cookies should carry appropriate `Secure`, `HttpOnly`, `SameSite`, minimal `Domain/Path` scope, and CSRF protection if cookie-authenticated.
- **Native/mobile:** use Keychain/Keystore or OS secret storage; avoid logs, clipboards, and unprotected backups.
- **Browser JavaScript:** minimize script access duration and surface; XSS can read tokens or send requests as the user. Where architecture allows, a BFF avoids browsers directly holding refresh tokens.
- **Infrastructure:** transmit only over TLS; never place in URLs/queries, analytics, exception dumps, request traces, or crash reports.

**Hash tokens in server storage:** for high-entropy random opaque refresh tokens (e.g., at least 256 bits), store hashes/HMAC digests rather than raw token strings. Hashing aids lookup/verification; table read restrictions, encryption at rest for sensitive data, HMAC key protection (if used), and never logging raw tokens remain necessary.

## 5. Refresh token rotation and reuse detection

**Refresh token rotation** means each refresh token can be used successfully only once: on refresh, the server marks the old token used and returns a new token within the same **token family/grant**. The new token remains bound to the subject, client, tenant, audience, and grant scope.

```mermaid
flowchart TD
    A[RT-1 active] --> B[Valid client refresh]
    B --> C[Transaction: RT-1 used, RT-2 active]
    C --> D[Client receives AT-2 and RT-2]
    D --> E[Client uses RT-2 next time]
    C --> F{Someone reuses RT-1?}
    F -- Yes --> G[Reuse/replay detected]
    G --> H[Revoke token family and audit]
    H --> I[Require re-authentication/re-authorization]
```

| Token status | Refreshable? | Meaning |
| --- | --- | --- |
| `active` and unexpired | Yes, if client/grant/context valid | Must transition to `used` upon success |
| `used` | No | Resubmission may indicate replay, lost response, or concurrent requests |
| `revoked` | No | Logout, incident response, admin revoke, or policy |
| `expired` | No | Exceeded token/grant/session lifetime |

### 5.1. Why do we need a token family?

If RT-1 leaks, the legitimate client might already have exchanged RT-1 for RT-2 while an attacker holds RT-1. When RT-1 reappears, the authorization server detects reuse. Because the server cannot always tell the genuine client from the attacker, standard practice is **revoking the entire family** to cut off RT-2 and any subsequent tokens, forcing re-login.

A family usually corresponds to one authorization/client/device session. Avoid revoking all of a user's sessions when policy only calls for cancelling one family; conversely, broad incidents may require revoking all sessions. Audits must state the exact scope revoked.

### 5.2. Race conditions during concurrent refreshes

Suppose two tabs or two requests on the same device both send RT-1:

```text
Request A: RT-1 -> succeeds, RT-1 used, receives RT-2.
Request B: RT-1 -> sees used; replay mechanism may revoke family.
```

Both requests came from the legitimate client, yet can lock out the session. The preferred fix is **serializing refreshes on the client**, such as sharing a single Promise/lock across requests in a BFF/app. If multiple processes share the session, coordinate or route appropriately. Avoid blind automatic refresh retries without knowing whether the prior request committed.

Some systems allow a very brief replay tolerance or return the previously recorded result; this requires strict client/holder binding, genuine idempotency, and replay risk evaluation. Never enable a blanket grace period for reusing RT-1 because attackers can exploit that window too. Explicitly balance **replay security** against **retry resilience**.

### 5.3. Revocation, absolute lifetime, and idle timeout

The server should manage separately:

- **Absolute lifetime:** latest timestamp a grant/family may refresh, never extended indefinitely by rotations.
- **Idle timeout:** family expires if no valid refresh occurs within a defined period.
- **Token expiration:** lifetime of an individual refresh token; never exceeds grant limits.
- **Revocation:** invalidated by logout, password/policy change, disabled user, admin investigation, or replay detection.

New refresh tokens must be bounded by these limits. Never mint a new token valid past `grant.absolute_expires_at` by unconditionally computing `now + TTL`.

## 6. State and transaction design at the authorization server

### 6.1. Minimal data model

**Grants/families** and **issued token instances** can be separated. Condensed SQL example:

```sql
CREATE TABLE refresh_grants (
    family_id           uuid PRIMARY KEY,
    subject_id          text NOT NULL,
    client_id           text NOT NULL,
    tenant_id           text NOT NULL,
    allowed_scopes      text[] NOT NULL,
    allowed_audiences   text[] NOT NULL,
    holder_key_id       text,
    absolute_expires_at timestamptz NOT NULL,
    idle_expires_at     timestamptz NOT NULL,
    revoked_at          timestamptz,
    revoke_reason       text,
    revision            bigint NOT NULL DEFAULT 1
);

CREATE TABLE refresh_token_instances (
    id           uuid PRIMARY KEY,
    family_id    uuid NOT NULL REFERENCES refresh_grants(family_id),
    token_digest text NOT NULL UNIQUE,
    status       text NOT NULL
        CHECK (status IN ('active', 'used', 'revoked')),
    issued_at    timestamptz NOT NULL,
    expires_at   timestamptz NOT NULL,
    used_at      timestamptz
);

CREATE UNIQUE INDEX uq_active_refresh_per_family
    ON refresh_token_instances(family_id)
    WHERE status = 'active';
```

This is a pedagogical model; production may require versioning, indexes, foreign keys, partitioning, device state, and historical purge policies. Used token records should be retained for an appropriate investigation window so reuse can be detected by digest; deleting every used token record immediately prevents identifying which family an old token belonged to for replay handling.

Raw tokens should be generated via a cryptographic random generator (`CSPRNG`), never predictable IDs. Token digests can use HMAC with a secret key over high-entropy tokens; comparisons/handling must resist leaks, and both storage and HMAC keys need independent protection.

### 6.2. Verification and rotation pseudocode

The TypeScript example below illustrates transactional rules. Functions like `verifyClientAndHolder`, `currentGrantPolicy`, and `issueAccessToken` are assumed interfaces that must be implemented securely for the real architecture:

```ts
async function refresh(request: RefreshRequest): Promise<TokenResponse> {
  // HTTP layer: TLS only, safe parsing, rate-limiting, never log tokens.
  const client = await verifyClientAndHolder(request);
  const digest = hmacTokenDigest(request.refreshToken);

  // Generate new random token before transaction; only return after commit.
  const nextSecret = randomOpaqueToken(32); // 32 random bytes.
  const nextDigest = hmacTokenDigest(nextSecret);

  const outcome = await db.transaction(async (tx) => {
    const record = await tx.refreshTokens.findByDigest(digest);
    if (!record) return { kind: "invalid" } as const;

    // Lock by family to serialize all rotations belonging to this family.
    const grant = await tx.refreshGrants.lockById(record.familyId);
    const token = await tx.refreshTokens.lockById(record.id);
    if (!grant || !token) return { kind: "invalid" } as const;

    // Token must not move to another client/tenant.
    // Client binding must be verified BEFORE reuse decisions.
    if (grant.clientId !== client.id ||
        !verifyHolderBinding(grant, client)) {
      await tx.audit.appendRejected(grant, "client_binding_mismatch");
      return { kind: "invalid" } as const;
    }

    if (grant.revokedAt) return { kind: "invalid" } as const;

    if (token.status === "used") {
      // Do not throw here: throwing would roll back the revocation too.
      await tx.refreshGrants.revoke(grant.familyId, "reuse_detected");
      await tx.refreshTokens.revokeActiveInFamily(grant.familyId);
      await tx.audit.appendReuseDetected(grant, token.id);
      return { kind: "replay" } as const;
    }

    const now = tx.databaseNow();
    if (token.status !== "active" ||
        token.expiresAt <= now ||
        grant.absoluteExpiresAt <= now ||
        grant.idleExpiresAt <= now) {
      await tx.audit.appendRejected(grant, "expired_or_revoked");
      return { kind: "invalid" } as const;
    }

    // Subject, tenant, resource audience, scopes, consent,
    // session status, and policy read/checked with sufficient consistency.
    const policy = await currentGrantPolicy(tx, grant, client, request);
    if (!policy.allowed) {
      await tx.audit.appendRejected(grant, policy.reason);
      return { kind: "invalid" } as const;
    }

    // Never escalate scope/audience beyond grant.
    const scopes = intersect(
      grant.allowedScopes,
      policy.currentAllowedScopes,
      policy.requestedScopes
    );
    const audiences = intersect(
      grant.allowedAudiences,
      policy.currentAllowedAudiences
    );
    if (!policy.requestIsWithinGrant) {
      await tx.audit.appendRejected(grant, "scope_or_audience_escalation");
      return { kind: "invalid" } as const;
    }

    const nextRefreshExpiry = minTime(
      grant.absoluteExpiresAt,
      now.plus(policy.refreshIdleTtl)
    );
    if (nextRefreshExpiry <= now) {
      return { kind: "invalid" } as const;
    }

    await tx.refreshTokens.markUsed(token.id, now);
    await tx.refreshTokens.insert({
      familyId: grant.familyId, digest: nextDigest,
      status: "active", issuedAt: now, expiresAt: nextRefreshExpiry
    });
    await tx.refreshGrants.updateIdleExpiry(
      grant.familyId, nextRefreshExpiry
    );
    await tx.audit.appendRotated(grant, token.id);

    // Access token reflects grant and policy verified inside transaction.
    const access = await issueAccessToken({
      clientId: client.id, subjectId: grant.subjectId,
      tenantId: grant.tenantId, scopes, audiences,
      policyRevision: policy.revision
    });
    return { kind: "issued", access } as const;
  });

  if (outcome.kind !== "issued") {
    // OAuth error mapping can be invalid_grant; never leak token existence.
    throw new OAuthError("invalid_grant");
  }
  return { accessToken: outcome.access, refreshToken: nextSecret };
}
```

**Limitations to understand:** the pseudocode focuses on illustrating atomic rotation, replay detection, and scope checks. It omits full protocol details (response types, client authentication methods, DPoP/mTLS proofs, lifetime bounds, crash recovery, consent, transaction isolation, and token-signing failures). For transactions containing access-token signing code, consider side effects outside the DB; return tokens only after commit. If a signed JWT is generated inside a transaction that later rolls back, that JWT must never be returned to the client.

Additionally, `currentGrantPolicy` must verify that requested scopes are **valid**, rather than taking the intersection of an over-privileged request and returning a seemingly successful token. If policy requires revoking a scope, the server may downscope or reject, per application contract. For tenants, all account, membership, role, and resource queries must enforce tenant boundaries from trusted facts.

### 6.3. Concurrency, replays, and failure recovery

| Scenario | Desired behavior |
| --- | --- |
| Two requests use the same token simultaneously | Locks/transactions permit at most one valid rotation; the other follows reuse policy |
| Old token reused after a new token was issued | Detect `used`, audit reuse, revoke family per policy |
| Request probes whether a token exists | Uniform error responses, never leaking token/grant metadata |
| DB commit fails | Issue no new access/refresh tokens; never record rotation as succeeded |
| Response lost after commit | Client may need to re-authenticate; avoid blind retries with old RT |
| Authorization state changes concurrently | Enforce isolation/revisions and evaluate fresh facts; never issue tokens under superseded policy |
| Audit/transaction record fails | For sensitive actions, prefer rollback to avoid creating untracked sessions |
| Token endpoint overloaded | Rate limit/backpressure, return appropriate errors; never fail open by issuing tokens |

For **rejected** event audits inside a rolled-back transaction, log via an architecture-appropriate independent reliable observability stream; never expect rolled-back rows to persist. Conversely, successful rotations should commit alongside token state or via a transactional outbox to avoid active tokens lacking audit records.

## 7. ABAC context, sessions, and step-up authentication

Refresh can depend on factors beyond token signatures:

- User recently changed password, had their account locked, or was forced by an admin to re-login.
- The session established after MFA has aged past a sensitive action's threshold.
- Device or network became untrusted; risk engine demands re-verification.
- Grant consent expired, legal/organizational conditions changed, or tenant became inactive.
- Access scope includes administrative actions, yet policy requires higher authentication assurance than the current session holds.

For actions like modifying tenant permissions, large data exports, or financial operations, applications may require **step-up authentication** in an interactive flow before granting elevated access. Refresh tokens must never automatically elevate MFA assurance merely because an earlier session passed MFA. Servers must track `auth_time`, `amr`/`acr`, or trusted assurance facts whenever policies depend on them.

In OAuth flows, the token endpoint is generally not where a full interactive MFA challenge completes. If policy requires re-authentication, return an appropriate error and direct the client to the interactive authorization flow per system design. Never return high-privilege access tokens while re-authentication requirements remain unmet.

## 8. Auditing and monitoring refresh tokens

Key events to observe:

| Event | Fields to record | Purpose |
| --- | --- | --- |
| `refresh_token.issued` | grant/family ID, subject/client, tenant, scope/audience, expiry | Investigate issued sessions |
| `refresh_token.rotated` | family ID, old/new token ID or reference ID, timestamp, request ID | Trace rotation chains |
| `refresh_token.rejected` | verified client/tenant if known, reason code, request/trace ID | Detect timeouts, revocations, scope escalation |
| `refresh_token.reuse_detected` | family ID, token reference, timestamp, verified source | Detect reused tokens |
| `refresh_token.family_revoked` | acting principal, cause, scope, timestamp | Confirm revocation status |

**Never log raw refresh tokens, access tokens, cookies, client secrets, or DPoP private keys** in logs/audits. Internal token IDs or access-controlled digests usually suffice for correlation. IP/user-agent fields must align with privacy policies and never act as standalone identity proof.

Operational alerts should watch for:

- Sudden spikes in `invalid_grant` or `reuse_detected` rates by client/tenant.
- Unusual refresh attempts from disparate networks or devices within the same family.
- Refreshes after logout/admin revocation or after subject disablement.
- Rotation transaction failures, DB/authorization server latency, and concurrent refreshes per family.
- Overly long-lived token families, abnormal active session counts, or high-scoped access tokens issued after permission changes.

Do not immediately assume every reuse event is an attack: concurrent requests, dropped network responses, or buggy client retries can also trigger it. Even so, family protection policies must stay consistent and signals analyzed via audits.

## 9. Testing refresh token authorization

To verify properly, test both **token endpoint outputs** and **effective authorization** when using new access tokens against APIs.

| Test scenario | Expected outcome |
| --- | --- |
| Valid refresh token, matching client/tenant/grant | Issues new access token within permitted scope/audience; rotates if enabled |
| Unissued or tampered token | Rejected per protocol; never reveals whether token exists |
| Absolute expiration or idle timeout reached | Refreshes rejected; re-authentication/re-authorization required per policy |
| Token revoked due to logout or admin action | No new token issued |
| Client A's token used by client B | Rejected even while token is unexpired |
| Wrong/missing holder proof for sender-constrained token | Rejected; never bypass binding |
| Requesting extra `tenant:admin` scope outside grant | Rejected; no privilege escalation |
| Requesting different audience or different tenant | Rejected if outside grant and policy |
| Admin revokes role before refresh | New access token omits lost permission; API denies disallowed action |
| Admin revokes role after old access token was issued | API enforces per system revocation contract; never assume rotation killed old tokens |
| Two concurrent refreshes use RT-1 | At most one rotation succeeds; remaining request follows reuse/race policy |
| Attacker replays RT-1 after RT-2 exists | Reuse detected and family revoked if required by policy |
| DB fails before commit or token signing fails | No new tokens returned as though succeeded |
| Grant disabled mid-refresh | No tokens issued from stale snapshots; proper isolation/revision used |
| Session MFA insufficient for new context | Re-authentication/step-up required; assurance never auto-elevated |
| Refresh token sent via URL or printed in logs | Tests detect and block leaks, safeguarding audits |

### 9.1. Scenario exercise

A system has two tenants `t_red` and `t_blue`. User `u_8` logs into client `web-bff` and receives refresh token RT-1 under grant:

```text
subject: u_8
client:  web-bff
tenant:  t_red
aud:     project-api
scopes:  [project:read, document:update]
grant absolute expiration: 2026-12-01T00:00:00Z
rotation: enabled
```

Handle these requests:

1. `web-bff` uses RT-1 for a valid refresh; server returns AT-2 and RT-2.
2. Another request reuses RT-1.
3. Client uses RT-2 to request `tenant:owner` and audience `billing-api`.
4. Admin revokes `u_8`'s `project_editor` role in project `p_17`, while the grant remains valid; client uses the next valid refresh token.
5. Past the grant's absolute expiration, client continues refreshing despite multiple rotations.

**Reference answers:** Request 1 succeeds if client, holder, subject, grant, and policy are valid; RT-1 becomes `used`, RT-2 becomes `active`. Request 2 is reuse, handled per policy—typically revoking the family and requiring re-login; in practice this causes subsequent RT-2 requests to fail until a new grant is issued. To examine cases 3–5 independently, assume step 2 happens in a separate copy of the scenario or does not occur. Request 3 must be rejected because scope/audience exceed the grant. In request 4, the new token must omit revoked permissions; `document:update` API on `p_17` must deny if policy no longer permits it. Request 5 must be rejected because rotation never extends `absolute_expires_at`.

## 10. Principles to remember

A refresh token is a **credential preserving the ability to request new tokens within a grant/session boundary**, not sufficient proof to access resources. The authorization server must verify **matching client, matching subject, matching tenant/audience/scope, valid context, and valid token/grant state**. Apply **rotation or sender constraints** according to client model and policy, detect replays, manage lifetimes, and perform audited revocations. When roles or policies change, new tokens must reflect still-effective permissions; resource servers remain responsible for checking authorization on every action, even when access tokens have not expired.
