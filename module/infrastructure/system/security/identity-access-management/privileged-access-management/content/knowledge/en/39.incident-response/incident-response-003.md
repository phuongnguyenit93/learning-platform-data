# Revoke Active Token in PAM Incident Response

## 1. Why Must Active Tokens Be Revoked?

In a Privileged Access Management (PAM) system, administrators typically do not use root passwords for every operation. After authenticating, receiving approval, and obtaining time-bound privileges, they may be issued an access token, refresh token, session cookie, or short-lived credential to access sensitive infrastructure.

When an account compromise, anomalous administrative session, or exposed token is detected, locking the account and changing the password are not enough to conclude access has been cut off. An already issued token may continue to be accepted by APIs, gateways, or target services until it expires or receives a revoked state.

**Revoke active token** means making an active token no longer permitted to authorize protected actions before its natural expiration time. In a PAM incident, the practical goal is to block continued use of privileged access, encompassing both paths to obtain new tokens and paths to use old ones.

Running example throughout the lesson:

- Administrator `ops-an` receives JIT access to operate the payment service for 30 minutes.
- PAM issues access tied to grant `grant-482` and session `pam-session-127`.
- An access token is issued for the management API; a refresh token allows obtaining further access tokens within the grant window.
- SOC detects this API being called from an unexpected device, while the administrative session exhibits actions contrary to the change request.
- The response team must cut off ongoing access, preserve evidence, and prove that enforcement points have stopped accepting those privileges.

This lesson focuses on revoking token-based access. Root cause investigation, data recovery, and credential rotation are related but separate tasks that must be coordinated within the same response plan.

## 2. Distinguishing Token, Grant, and Session

### 2.1. Access Token

An access token is presented to a resource to perform an operation. Tokens are typically bounded by subject, audience, permissions or scope, expiration timestamp, and potentially device or sender-binding mechanisms.

A token may be an opaque string looked up server-side or a signed self-contained structure like a JWT. These are two representation formats; they do not by themselves dictate the entire revocation mechanism. A JWT can still be checked online for status, while an opaque token can still be accepted too long if the target service caches validation results for too long.

### 2.2. Refresh Token

A refresh token is used to request new access tokens according to the issuer's policy. It should not be sent to every business API like an access token.

Revoking a refresh token blocks one path to obtaining new access tokens, but does not inherently invalidate already issued access tokens. Conversely, revoking one access token does not guarantee blocking an active refresh token. During incident handling, both paths must be addressed.

### 2.3. Grant or Entitlement

A grant is the authorization relationship behind tokens: who may do what, on which resource, under which request, and for how long. One grant may spawn multiple access tokens or active sessions.

If only the detected token is revoked, other tokens under the same grant may remain active. Terminating the entire grant enables the system to block all privileges derived from that authorization decision, provided issuing and enforcement components apply this state.

### 2.4. PAM Session and Target-System Session

A PAM session may represent an access flow through a proxy, portal, or session broker. The target system may create additional application sessions, SSH connections, database connections, or background jobs based on the initial authentication.

Revoking a token does not guarantee that all established connections close automatically. A connection that only authenticates at startup can continue executing commands unless re-validation or forced session termination exists. Therefore, distinguish:

| Object | What Revocation or Termination Aims to Achieve | What Is Not Guaranteed by This Action Alone |
|---|---|---|
| Single access token | Block subsequent use of the token at points checking revocation | Does not block other tokens or refresh paths |
| Refresh token or token family | Block continued token issuance from the affected refresh chain | Does not automatically invalidate already issued access tokens |
| Privileged grant | Terminate approved authorization and related issuance paths | Does not automatically close all target-side sessions without integration |
| PAM session | Cut off the access stream directly controlled by PAM | Does not guarantee direct or other application sessions are closed |
| Resource-side session | Drop connections or sessions already accepted by the resource | Does not automatically block new logins via another path |
| Root credential | Prevent further use of the old secret for new authentication | Does not inherently revoke all existing tokens or sessions |

An effective response often must act on multiple objects in the table, scoped to known compromise indicators.

## 3. Where Does Revocation Actually Take Effect?

### 3.1. Three Parts of a Revocation Chain

A system might mark "revoked" in a database while the resource still accepts the token. To avoid confusion, view revocation in three parts:

1. **Decision:** identify the token, grant, session, or subject to block.
2. **Distribution:** propagate the revoked state to issuers and relevant enforcement points.
3. **Enforcement:** those points reject subsequent use, prevent re-issuance, and terminate sessions if policy requires.

```mermaid
flowchart TD
    A[Detect privileged incident] --> B[Identify related grant, tokens, and sessions]
    B --> C[Persist durable revocation decision]
    C --> D[Block new token issuance and refresh]
    C --> E[Distribute state to enforcement points]
    E --> F[Gateway or service rejects old token]
    E --> G[Terminate running sessions if needed]
    D --> H[Verify effectiveness and preserve evidence]
    F --> H
    G --> H
```

If an API has a direct access path bypassing the gateway, updating the gateway is insufficient. If the system spans multiple regions or clusters, confirmation from one cluster does not represent all clusters serving affected resources.

### 3.2. Tokens Looked Up Online

For tokens checked via a state store or introspection service, enforcement points can learn that a token is no longer active. However, actual revocation latency still depends on:

- Read/write consistency time of the state store.
- Caching of "active" results at the gateway or service.
- Event delivery or cache invalidation latency.
- Fallback behavior when the status service is unreachable.
- Access paths that do not use the same validation mechanism.

If a token's status is cached as valid for 5 minutes, an immediate revocation at the token issuer may still leave a window of token acceptance at the resource. Cache policies must be designed according to privilege sensitivity, not solely to reduce load.

### 3.3. Self-Contained Tokens Validated Offline

Suppose a resource only checks a JWT's signature, issuer, audience, and expiration using a cached public key. It does not query token status, check grant version, or receive revocation lists.

In this design, flipping a flag on the token issuer cannot make the resource know the JWT is revoked. Unexpired tokens can still pass deployed checks.

Ways to add access-cutting capability include:

- Checking a revocation list by token identifier.
- Checking grant state or version before sensitive operations.
- Enforcing online checks at a mandatory point across all access paths.
- Using short-lived access tokens to bound residual exposure while blocking re-issuance.
- Temporarily blocking access at the network or resource layer when token revocation fails to meet response needs.

Short lifetimes limit exposure duration of a leaked token; they are not equivalent to immediate revocation. If a system can only wait for token expiration, the incident report must explicitly state that limit and compensating containment controls.

### 3.4. Do Not Use Signing Key Rotation as Routine Revocation

Signing keys are typically shared across many tokens and subjects. Rotating or removing a key can cause widespread impact, while resources still caching the old key continue accepting tokens unless designed to handle that case.

Signing key compromise requires a dedicated response process with verifier inventory and key-update verification. For a single affected token or grant, targeted revocation mechanisms usually provide better scope control.

## 4. Selecting Revocation Scope

### 4.1. Distinguish What Is Known from What Is Suspected

An alert may pinpoint an exact exposed token, or merely indicate an account performing anomalous actions. Revocation scope must reflect evidence certainty.

| Scenario | Scope Likely Needing Revocation | Additional Checks |
|---|---|---|
| Specific token found in logs | That token and its re-issuance path if also potentially exposed | Other tokens under same grant, copy locations, log access |
| Refresh token exposed | Refresh token or family, related access tokens per platform capability | Replay re-issuance, source session, source device |
| Administrative session hijacked | Session's grant and tokens; terminate PAM and target sessions | Parallel sessions, exchanged tokens, running jobs |
| Privileged account compromised | Account's related grants and sessions; block new issuance | MFA, devices, other credentials, direct privileges outside PAM |
| Workload compromised | Affected instance or workload tokens and issuance paths | Other replicas, shared secrets, service outage impact |

This is a selection framework, not an automatic "revoke everything" rule. The incident commander or authorized role decides scope based on risk, containment capability, and operational impact.

### 4.2. Do Not Rely Only on Account Name

One person may hold multiple valid grants for different purposes. One service account may be used by multiple instances. If records only contain `username`, the response team struggles to revoke accurately without causing broad disruption.

Identifiers that should be linkable include:

- User or workload subject.
- Time-bound grant or entitlement.
- PAM session and target session, if applicable.
- Token identifier or refresh token family as a safe reference.
- Client, audience, scope, and affected resources.
- Approval ticket or incident ID.
- Instance, device, or issuing region when disambiguation is needed.

It is unnecessary to collect full token strings into the incident record to maintain these links. Storing raw tokens creates another exposure point for authentication material.

### 4.3. Exchanged Tokens or Delegated Privileges

An initial token may be exchanged for another token targeting a different resource. An administrative session can also create new credentials or a delegated session on a target system.

Do not assume revoking the source token automatically revokes all derived privileges. Runbooks must verify revocation propagation for each integration. If automatic propagation is absent, enumerate and handle related derived tokens or sessions via the target system's mechanisms.

## 5. Revocation Workflow in a PAM Incident

### Step 1 — Open Incident Context and Confirm Targets

Associate the request with the incident ID, initiating person or mechanism, reason, and intended scope. Confirm identifiers from authoritative sources rather than copying potentially colliding display names or unverified alert fields.

In the example, the initial target is `grant-482`, linked to `pam-session-127` and the payment service management API. SOC needs to know whether this session is active, the granted entitlement is still valid, and the alert event genuinely relates to that grant.

Authority to perform revocation must be assigned prior to incidents. For emergency actions pre-authorized in the runbook, use the audited emergency flow; extra control gates should not inadvertently create delays allowing unauthorized access to continue.

### Step 2 — Block Paths to Obtain New Tokens

Depending on the system, it may be necessary to:

- Suspend the affected JIT grant.
- Block refresh or revoke the related refresh token family.
- Halt token issuance for the isolated session or workload.
- Restrict login or require re-authentication after remediating account and device.
- Stop delegation flows that could recreate cut-off privileges.

Blocking new issuance and revoking existing tokens should belong to one consistent response decision. If the two steps execute separately, handle the possibility of a refresh occurring in between.

Never reset a grant back to active simply to make an administrative task easier to run. If rescue access is needed, use a separately managed break-glass path with distinct scope and independent evidence.

### Step 3 — Persist Durable Revocation State

The state must survive restarts, retries, and temporary connectivity loss. A queue message or local cache entry should not be the sole record of a revocation decision.

Depending on design, the state may be:

- A record of the revoked token retained until it can no longer be accepted.
- The grant transitioned to suspended or revoked status.
- An incremented grant version causing tokens with older versions to be rejected.
- The session or token family marked no longer usable for issuance.

Record request ID, reason, actor, commit timestamp, state version, and affected objects. Timestamps serve as operational evidence; unsynchronized clocks should not be the sole mechanism determining which tokens remain valid.

### Step 4 — Distribute to All Relevant Enforcement Points

Push state to gateways, services, brokers, or session managers matching the architecture. Invalidate "active" caches if supported, while maintaining durable state checks to recover after a component misses an event.

Track application per point individually. A result like the following indicates revocation is not yet complete across the full scope:

```text
request: revoke-ir-091
target: grant-482
issuance: BLOCKED
gateway-region-a: ENFORCED
gateway-region-b: ENFORCED
direct-admin-api: UNCONFIRMED
target-session: TERMINATION_PENDING
overall: PARTIALLY_ENFORCED
```

`PARTIALLY_ENFORCED` must trigger work on the missing pieces, such as isolating the direct path or terminating the target-side session. Never rename this status to "success" merely because the request was accepted.

### Step 5 — Handle Active Sessions and In-Flight Operations

Verify whether the resource re-evaluates the token on every request or only at connection creation. Cases requiring attention include:

- Long-lived WebSocket or streaming connections.
- Authenticated terminal, SSH, or database sessions.
- Transactions already executing after passing initial authorization checks.
- Queued or already launched background jobs.
- Processes creating persistent accounts, keys, or privileges on target systems.

For active sessions, use PAM or resource session-termination capabilities per runbook. For running jobs, separately evaluate cancellation feasibility, consistency impact, and decision authority. Token revocation does not undo already executed operations or data already read.

### Step 6 — Verify from the Resource Perspective

Verification must cover both issuance and usage sides:

1. No new issuance or successful refresh from the revoked context.
2. Old tokens are rejected across in-scope access paths.
3. Sessions targeted for termination have actually closed or been isolated.
4. No new successful operations appear from cut-off privileges after the confirmed effective timestamp.
5. Out-of-scope accounts or workloads continue functioning as expected.

Do not use data-modifying operations to test a token in production. Prefer state verification tools, side-effect-free authorization check endpoints, or runbook-prepared tests. If an exposed token cannot be safely replayed, use enforcement-point evidence and approved observability mechanisms, documenting verification limits.

HTTP `401` or `403` may appear depending on protocol and resource design. Looking only at HTTP status codes is insufficient to distinguish a revoked token, wrong audience, missing permission, or service error. Cross-check internal reason codes and logs linked to the revocation request.

### Step 7 — Maintain Block State and Prepare Recovery

After confirming access is cut off, continue investigating the source account, device, or workload. Determine whether credentials must be rotated, auth factors re-enrolled, direct permissions fixed, or the token leak source remediated.

When resuming operations, issue a new grant and new token after required checks. A revoked token should never be "reopened" simply by deleting an entry from a blocklist. If using grant versioning, reactivation must ensure tokens carrying older versions remain invalid.

## 6. Handling Race Conditions Between Issuance and Revocation

### 6.1. Why Enumerate-and-Revoke Lists Can Miss Tokens

Consider this event sequence:

```text
10:15:00.100  Response worker enumerates tokens of grant-482.
10:15:00.120  An in-flight refresh request issues a new token.
10:15:00.150  Worker revokes tokens in the retrieved list.
```

If the system only blocks tokens in the initial list, the token issued in between may be missed. Repeating enumeration provides no solid guarantee while the issuance path remains open.

A stronger design combines halting the grant with checking an explicitly ordered state. The goal is that tokens issued before or during the race cannot continue carrying privileges of a revoked grant.

### 6.2. Example Using Grant Versioning

Suppose each grant has a monotonically increasing `generation`. Issued tokens are bound to the grant and corresponding generation. Enforcement points validate tokens against trusted grant state with a freshness policy meeting response requirements.

The following is pseudocode illustrating design, not an API of a PAM product:

```text
issueToken(grantId, subject, audience):
    transaction with serialization for grantId:
        grant = readGrant(grantId)
        require grant.state == ACTIVE
        require grant.subject == subject
        require audience is allowed by grant
        require grant.validUntil has not passed

        claims = buildClaims(
            grantId = grant.id,
            grantGeneration = grant.generation,
            subject = subject,
            audience = audience,
            expiresAt = boundedByPolicyAndGrant(grant)
        )
        return mintToken(claims)

revokeGrant(grantId, requestId, incidentId):
    transaction with serialization for grantId:
        if requestId already recorded:
            require previous target and action match this request
            return previous decision

        grant = readGrant(grantId)
        grant.state = REVOKED
        grant.generation = grant.generation + 1
        disableRefreshForGrant(grant.id)
        saveGrant(grant)
        recordDecision(requestId, incidentId, grant.id, grant.generation)
        enqueueDurableRevocationEventInSameTransaction(grant)

    return DECISION_RECORDED

authorize(token, resource, action):
    claims = validateTokenCryptographicallyAndStructurally(token)
    require claims are valid for this issuer, audience and time

    grant = readTrustedGrantState(claims.grantId)
    require grant.state == ACTIVE
    require claims.grantGeneration == grant.generation
    require grant permits claims.subject, resource and action
    require grant and token are both within their validity windows

    allow request
```

Two important constraints exist in this example:

- Issuance and revocation are consistently ordered for the same grant. Tokens issued before the revocation decision carry the old generation; after the decision, the grant is no longer active for further issuance.
- The resource actually verifies state and generation. Adding a claim to a token without checking it at enforcement creates no revocation capability.

If `readTrustedGrantState` returns stale cache data, old token acceptance persists for the duration that cache is used. The design must specify maximum staleness, behavior when state is unreachable, and containment measures when latency exceeds thresholds.

Writing the event in the same transaction illustrates the durable outbox pattern before distribution. It avoids situations where the database updates but the process crashes before sending notifications. A distributor still needs retries, deduplication, and recipient reconciliation.

Even with strongly consistent authorization checks, a request authorized before revocation may still finish afterward. To control particularly sensitive actions, resources may need re-checks at execution boundaries or policy-based session/transaction cancellation support.

## 7. Revocation Latency and Completion Criteria

### 7.1. Separating Timestamps

At a minimum, record:

- `detected_at`: when the system detected incident indicators.
- `requested_at`: when the revocation request was sent.
- `decision_committed_at`: when the revocation state was durably persisted.
- `enforced_at` per point: when each enforcement point confirmed application.
- `verified_at`: when verification within incident scope completed.

The gap between detection and request indicates response delay. The gap between decision and enforcement indicates distribution, cache, and application delay. Collapsing everything into a single "revoked at" label reduces accuracy when assessing control effectiveness.

### 7.2. Estimating the Token Acceptance Window

For a specific enforcement point, a conservative estimate is:

```text
State enforcement latency
≈ distribution latency + stale cache TTL + processing latency at enforcement point
```

This is an operational model, not a guaranteed formula for every architecture. Steps may overlap, a recipient may be disconnected, and clocks across systems may drift. Achieving a reliable upper bound requires actually enforced timeout, cache, error-handling, and containment policies.

Illustrative example: an access token has 8 minutes remaining, the gateway caches status for up to 20 seconds and supports event-driven early cache invalidation. If the event is missed but the cache expires per policy, the next lookup receives the revoked status. However, a direct API performing only signature verification could still accept the token until expiration. Never use the gateway's 20-second figure to describe system-wide effectiveness.

### 7.3. Reporting States Should Reflect Evidence

An operational state model may include:

| State | Meaning |
|---|---|
| REQUESTED | Request received, decision durability not yet proven |
| DECISION_RECORDED | State durably persisted, distribution and verification still required |
| PARTIALLY_ENFORCED | Some points applied, unconfirmed points remain |
| ENFORCED | In-scope enforcement points confirmed application |
| VERIFIED | Required verification checks completed and evidence saved |
| FAILED or UNCONFIRMED | Error occurred or insufficient evidence to conclude |

State names may vary by product. What matters is preserving the distinction between accepting a request and actually blocking access. A success response from a revocation endpoint may only confirm protocol-level request handling, not that all resources stopped accepting the token.

## 8. When Revocation Components Fail

### 8.1. Unreachable Status Service

If a resource cannot query token or grant status, it must apply the policy designed for that operation type.

For high-risk administrative privileges, a commonly considered choice is denying or pausing operations when status is insufficiently fresh. For continuity-critical flows, an organization may define specific mechanisms with explicit limits. This decision must be pre-established and tested, as both fail-open and fail-closed have impacts.

During an active incident, never silently fall back to accepting all tokens merely to bypass errors. If a point cannot guarantee access cutoff, apply authorized containment measures and mark that point unconfirmed until evidence is obtained.

### 8.2. Duplicate or Ambiguous Requests

Networks can drop after the server persists a decision but before returning the response. Revocation operations therefore need safe retry support:

- Use a stable request ID for the same action.
- Bind the request ID to exact target and scope; detect reuse of the ID for different content.
- Re-revoking an already revoked token must not make it valid again.
- Query processing status by request reference to distinguish "never ran" from "ran but response lost."

Do not generate unlimited new requests simply because a client times out. That complicates reconciliation, obscures the original decision, and risks overloading incident-handling components.

### 8.3. Pruning Revocation Lists Too Early

For token-based denylists, retain entries until the token can no longer be accepted by any relevant point, accounting for expiration and clock skew tolerances permitted by those points.

Deleting an entry while a token can still validate allows the old token to work again. For generation-based grants, never restore an old generation number upon reactivation. Revoked state must not vanish simply because a process restarts or a cache is cleared.

## 9. Preserving Evidence Without Exposing Tokens

A revocation record should suffice to answer: who decided, how far the decision reached, where it was enforced, and whether any successful access continued afterward.

Illustrative record example; identifiers are not real tokens:

```json
{
  "incident_id": "IR-2026-091",
  "request_id": "revoke-ir-091",
  "actor": "incident-responder-07",
  "subject_ref": "ops-an",
  "grant_ref": "grant-482",
  "pam_session_ref": "pam-session-127",
  "reason": "suspected_session_compromise",
  "scope": "grant_and_related_sessions",
  "issuance_state": "BLOCKED",
  "enforcement": [
    {"point": "admin-gateway-a", "state": "ENFORCED"},
    {"point": "admin-gateway-b", "state": "ENFORCED"},
    {"point": "direct-admin-api", "state": "UNCONFIRMED"}
  ],
  "verification_state": "PARTIAL",
  "evidence_refs": ["evidence-441", "evidence-442"]
}
```

Do not write raw access tokens, refresh tokens, cookies, private keys, or `Authorization` headers into logs, tickets, screenshots, or incident chats. Use non-privileged token identifiers or system-issued references. If fingerprinting a token is necessary, use an organizationally approved mechanism, protect keys when used, and limit linkability.

Audit logs must be access-controlled, integrity-protected, and appropriately retained. Evidence of rejected calls should indicate reasons such as `GRANT_REVOKED` or `TOKEN_REVOKED` in internal channels, while external responses provide only the minimum information required by security design.

Do not prolong unauthorized access just to collect complete evidence. Collect the minimum needed, cut off access per runbook, and preserve remaining logs or artifacts in parallel where possible.

## 10. Incident Handling Timeline Illustration

Suppose SOC concludes `grant-482` must be revoked. The timestamps below illustrate logging practices, not PAM latency guarantees.

| Milestone | Event | Assessment |
|---|---|---|
| 10:15:00 | Anomalous admin access detected | Incident handling begins |
| 10:15:05 | Responder submits grant revocation request | Request sent only; cannot yet conclude access is cut off |
| 10:15:06 | Grant revoked; refresh path blocked | New issuance prevented within identified scope |
| 10:15:08 | Both gateways apply new state | Old token rejected via both gateways |
| 10:15:10 | PAM terminal session terminated | Terminal stream closed; still need to check other sessions |
| 10:15:13 | Discovered direct API has not received state | Revocation is only partially enforced |
| 10:15:16 | Applied direct API containment per runbook | Remaining access path blocked |
| 10:15:21 | Verified no new issuance; old paths all rejected | Access cutoff confirmed within verified scope |

After the last milestone, the response team must still investigate operations performed earlier. If the token was used to create another credential or establish persistent privileges, blocking the original grant does not erase that aftermath.

When the service needs administration for recovery, use a new grant after verifying user, device, and work request. Records must tie the new issuance to the recovery decision, avoiding confusion with a continuation of the revoked session.

## 11. Common Design and Operational Mistakes

### Only Changing Password and Concluding Tokens Are Invalid

Issued tokens have separate lifecycles and validation mechanisms. Verify relationships between password changes, grants, refresh tokens, and existing sessions for each integration.

### Only Revoking the Refresh Token

The path to obtain new tokens is blocked, but old access tokens may remain usable. Mechanisms to cut off access tokens or apply containment are needed until they can no longer be accepted.

### Only Revoking One Access Token While the Grant Remains Active

Clients or attackers can obtain new tokens via still-open refresh, login, or delegation paths. Check re-issuance paths matching the compromise scope.

### Trusting a JWT Signature as Proof the Token Is Not Revoked

A valid signature proves the token was unmodified and signed by the key holder under the trust model. It does not prove the grant is still permitted to operate at the current time.

### Confirming Success Solely from Issuing Server Response

Enforcement points may hold stale caches, be disconnected, or ignore status. Evidence is required at the in-scope resources.

### Ignoring Long-Lived Sessions and Background Jobs

Tokens may only be checked at session creation or job launch. Resource-side termination or containment mechanisms are needed alongside impact analysis for cancellation.

### Broad Revocation Without Knowing Workload Dependencies

Revoking all tokens of a shared service account can halt multiple systems. Inventorying owners, instances, and dependencies helps pick a scope sufficient to stop the incident while controlling impact.

### Reactivating a Grant Causing Old Tokens to Become Valid Again

If a system simply flips `REVOKED` back to `ACTIVE` without version tracking, unexpired old tokens may be accepted again. Recovery must create a new authorization context while keeping old revocation decisions effective.

## 12. Lab Exercise in an Isolated Environment

### 12.1. Preparation

Use a test environment with no real data, featuring a token issuer, a gateway, and a test resource. Prepare:

- Two test subjects A and B with separate grants.
- One access token and one refresh path for A.
- One token for B to verify out-of-scope impact.
- A non-modifying authorization check endpoint.
- Issuance logs, enforcement logs, and correlation by grant or request ID.
- If supported, a long-lived connection and a direct access path to the resource.

Do not include raw tokens in the report. Use token aliases in notes; test tools must store them in a protected location and not print them to shared output.

### 12.2. Execution

1. Confirm both A and B can call the test endpoint with their respective privileges.
2. Record token lifetimes, cache policies, and points where revocation will be tested.
3. Revoke A's grant using a fixed request ID.
4. Verify A's refresh path no longer issues new tokens.
5. Test A's old token across each access path, recording timestamps and rejection reasons.
6. Verify A's long-lived connection has closed or can no longer execute blocked operations.
7. Confirm B's token continues functioning with proper privileges.
8. Resend the revocation request with the same request ID to verify safe idempotency.
9. Simulate an event-receiving point being disrupted, verify "partially enforced" status, and verify reconciliation when it recovers.
10. Create a new grant for A following a simulated recovery decision; verify old tokens do not become valid again.

If the environment supports concurrency control, perform an additional test of concurrent refresh and revocation. Verify that tokens spawned during the race cannot continue using privileges once the revocation state takes effect per system guarantees.

### 12.3. Deliverables

The lab report should include a diagram of issuance and enforcement points, revocation scope, per-point timeline, re-issuance check results, long-lived session check results, and remaining limitations. Clearly separate "request recorded," "enforced," and "verified."

An unsuccessful check remains valuable if the exact cause is identified, such as a direct API performing offline JWT validation only or un-invalidated caches. Never label it immediate revocation when observations show waiting for expiration is required.

## 13. Self-Check Questions

**Why can a token still work after an account is locked?**

Resources may only check signature and expiration, or may use stale status caches. Locking an account does not automatically propagate a revocation decision to every enforcement point.

**Which part of an incident does revoking a refresh token resolve?**

It blocks the path to obtain new access tokens tied to that refresh token per system mechanisms. Already issued access tokens and other re-issuance paths must be checked separately.

**Can you conclude access is cut off when the revocation endpoint returns success?**

Not enough. You must understand what level that response indicates, verify enforcement points, active sessions, and related issuance paths.

**Why may blocking a grant be more necessary than only listing tokens to revoke?**

An active grant can continue minting tokens while enumerating old ones. Blocking the grant and checking consistent state addresses new issuance and that race condition.

**Should a revoked token work again after an account is restored?**

No. Recovery operations require a new authorization context; revocation records or generations must continue causing old tokens to be rejected.

**What are the practical criteria to confirm complete revocation in an incident?**

In-scope re-issuance paths are blocked, relevant enforcement points have applied it, targeted sessions are handled, and verification evidence exists. Unconfirmed points must be documented explicitly with interim containment or open follow-up tasks.
