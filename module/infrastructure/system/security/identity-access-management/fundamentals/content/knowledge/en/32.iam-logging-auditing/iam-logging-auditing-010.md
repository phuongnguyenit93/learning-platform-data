# Token revocation: logging and auditing token revocation

## 1. What must audits prove was revoked?

**Token revocation** is ending the ability to use a token or related authorization scope per the system's mechanism, potentially before the token's inherent expiration.

In IAM logging and auditing, the question is not just "was the revoke API called?". It is necessary to determine:

- Who requested and who executed it?
- Which token, token chain, session, or grant falls within scope?
- Was the revocation state persisted at the authoritative component?
- Which verification points must receive the change?
- When is subsequent usage actually denied?
- Which scopes remain unhandled or lack sufficient evidence?

For example, Lan's account is suspected of credential exposure. The system stops allowing Lan's refresh token to issue new access tokens. If already-issued access tokens are still accepted by APIs, audits should not record "all of Lan's access was revoked".

A good trail accurately describes the scope and limits of the evidence. It does not turn receiving a request into an assertion that every service blocked every token.

## 2. Distinguishing tokens, sessions, and grants

| Object | Role | What must be determined when auditing revocation |
| --- | --- | --- |
| Access token | Presented to services to access resources | Do receiving services check revocation status or some validity mechanism? |
| Refresh token | Used to request new tokens per design | Which token or refresh token chain can no longer be used? |
| Authorization grant or delegation | Basis for a token issuance or access scope | Which tokens and new issuances does revoking the grant affect? |
| Session at identity provider | Maintains login context at identity source | Does it end this session and prevent the next login? |
| Session at application | Maintains application's own access state | Did the application receive and apply the session termination request? |

An application clearing browser cookies has not necessarily revoked tokens on the server. Conversely, revoking a refresh token does not necessarily terminate all existing application sessions.

If the system has tokens serving other purposes, such as login confirmation, explicitly log the type and purpose. Do not collapse everything into an access token type or assume all token types are handled by the same mechanism.

Relationships among tokens, grants, and sessions must be managed at authoritative sources. Do not infer relationships solely from email or an unverified token snippet.

## 3. Audit lifecycle of a revocation request

An illustrative milestone chain:

```text
Receive request
    -> verify authority and scope
    -> persist durable revocation state
    -> publish change to relevant components
    -> update cache or verification state
    -> observe and confirm per defined scope
```

The following events can be defined:

| Illustrative event | Evidence provided by event |
|---|---|
| `TOKEN_REVOCATION_REQUESTED` | A revocation request was received |
| `TOKEN_REVOCATION_DENIED` | Caller not permitted to execute requested scope |
| `TOKEN_REVOCATION_STATE_COMMITTED` | Authoritative state store saved the change |
| `TOKEN_REVOCATION_PROPAGATION_STARTED` | Change is being forwarded to places needing enforcement |
| `TOKEN_REVOCATION_ENFORCEMENT_RESULT` | An enforcement point reported application outcome in specific scope |
| `TOKEN_REVOCATION_PARTIAL` | Part of mandatory scope not yet completed |
| `REVOKED_TOKEN_USE_DETECTED` | Usage observed of a token the system determined was revoked |
| `TOKEN_REVOCATION_FAILED` | A required step failed per workflow definition |

Event names are design choices, not a mandatory schema.

If a system controls only new token issuance, its success state must carry that corresponding meaning. To assert blocking at resource servers, know the set of in-scope resource servers and obtain appropriate evidence from those locations.

## 4. Recording the right actor and affected account

### 4.1. User self-revoking

Lan may sign out of a device or disconnect an authorized integration herself. Audits must record Lan's verified identity and the scope Lan is permitted to revoke.

Permission to revoke one's own token does not grant permission to revoke others' tokens or all tokens in a tenant.

### 4.2. Administrator or incident response team

If Minh revokes Lan's access, distinguish:

```text
actor = security-operator-minh
targetSubject = user-lan
operation = revoke-access
scope = permitted scope
reasonReference = incident-128
```

Do not log actor as Lan merely because the token belongs to Lan's account.

If an admin tool calls an internal service to execute, preserve both the human operator and executing workload identity if needed. This separates who made the decision from which component altered state.

### 4.3. Automated revocation

A policy may automatically revoke upon detecting refresh token reuse, account lockout, or permission changes.

Audits should record the decision source, policy version, and triggering event. A risk alert does not by itself prove account compromise; records must retain the actual reason used by the system.

### 4.4. Unverified inputs

A request containing an arbitrary token is insufficient to conclude the sender owns the token or the declared target is accurate.

Record the caller's authentication state and establish the target account only after cross-referencing a trusted source. Do not use an unverified token payload to log a successful revocation result for a user.

## 5. Schema helping link requests with actual outcomes

Fields may include:

| Field | Meaning |
| --- | --- |
| `eventId` | Unique identifier of an event |
| `schemaVersion`, `eventType` | Semantics and structure version |
| `occurredAt`, `recordedAt` | Occurrence time and collection time |
| `revocationOperationId` | Links the entire revocation attempt |
| `requestId`, `correlationId` | Technical processing tracking |
| `actor`, `targetSubject` | Actual executor and affected subject |
| `tenantId`, `environment` | Organizational scope and environment |
| `tokenType`, `tokenReference` | Type and reference carrying no token usability |
| `grantReference`, `sessionReference` | Related relationships once validly determined |
| `requestedScope`, `appliedScope` | Requested scope and processed scope |
| `stateVersion` | Change version for cross-checking application |
| `result`, `reasonCode` | Structured outcome and reason |
| `enforcementPoint` | Where blocking is applied or verified |

`tokenReference` must be a management reference, not a bearer token string usable for access. If using a mechanism to derive a matching value from a token, assess sensitivity, linkability, and usability of that value. Do not assume every hash is appropriate for broad logging.

A session reference in audits must likewise not be a session cookie or login secret.

## 6. Example: revoking a refresh token does not mean blocking all access tokens

### 6.1. Token issuer persisted revocation state

Illustrative example with dummy data:

```json
{
  "eventId": "evt-revoke-201",
  "schemaVersion": 1,
  "eventType": "TOKEN_REVOCATION_STATE_COMMITTED",
  "revocationOperationId": "revoke-op-81",
  "service": "token-service",
  "environment": "production",
  "tenantId": "tenant-an-binh",
  "actor": {
    "type": "user",
    "id": "security-operator-minh"
  },
  "targetSubject": {
    "type": "user",
    "id": "user-lan"
  },
  "tokenType": "refresh_token",
  "grantReference": "grant-ref-712",
  "appliedScope": "refresh-token-family",
  "stateVersion": 18,
  "result": "COMMITTED",
  "reasonCode": "INCIDENT_RESPONSE",
  "reasonReference": "incident-128"
}
```

The event states that revocation state for the refresh token family was saved at the token service per design. It does not say all issued access tokens or all application sessions are no longer usable.

If the term "family" is used, the system must define precisely which tokens belong to that chain and the data source establishing the relationship.

### 6.2. An API confirms applying the change

```json
{
  "eventId": "evt-revoke-208",
  "schemaVersion": 1,
  "eventType": "TOKEN_REVOCATION_ENFORCEMENT_RESULT",
  "revocationOperationId": "revoke-op-81",
  "service": "contract-api",
  "environment": "production",
  "tenantId": "tenant-an-binh",
  "targetSubject": {
    "type": "user",
    "id": "user-lan"
  },
  "appliedScope": "configured-grant-access-checks",
  "stateVersion": 18,
  "enforcementPoint": "contract-api-authorization",
  "result": "APPLIED"
}
```

The example assumes the API has a grant-status checking mechanism and applied the corresponding version. This outcome is valid only within the declared scope.

Do not infer that reporting services, external apps, or open connections also updated without evidence from those places.

## 7. Understanding revocation mechanisms to avoid recording false conclusions

### 7.1. Reference tokens or online status checks

When recipients query authoritative state, revocation can be reflected in subsequent checks.

However, cached results, dependency errors, or an access path skipping status checks can make actual behavior differ from the commit time at the source.

Audits must know which points check, what freshness bounds exist, and when the change was applied.

### 7.2. Locally verified self-contained tokens

A self-contained token may remain valid in signature and lifetime even after the associated account or grant was revoked at the source.

To block before natural token expiration, the system may need supplementary mechanisms such as revocation state, permission versions, or update events at recipients. Details depend on design.

Putting a token onto a revocation list has no effect on an API that never checks that list.

### 7.3. Refresh tokens and subsequent issuances

Revoking a refresh token usually aims to prevent its use in new token requests per the system's mechanism.

Already-issued access tokens must be considered separately. Audits should clearly show "preventing new issuances with this credential" and "blocking already-issued tokens" are two scopes requiring different evidence.

### 7.4. Signing keys and broad blast radius

When handling incidents involving signing keys, ceasing trust in a key can affect many tokens and subjects.

Rotating a key to sign new tokens does not automatically make recipients reject all tokens under the old key. Track accepted key sets, recipient caches, and the scope of trust removal.

Audits must not record "all tokens revoked" merely because a new key was generated.

## 8. Distinguishing recording time from effective time

A distributed revocation may have multiple milestones:

```text
T1: authoritative store receives request
T2: revocation state committed
T3: event emitted
T4: enforcement point A applies
T5: enforcement point B applies
T6: subsequent usage observed denied
```

T2 does not necessarily equal T4 or T5. T6 proves one specific check denied access, not that every access path is safe.

Time fields need clear semantics. If logging `effectiveAt`, define whether it refers to the state store or an enforcement point. With multiple points, per-point outcomes may be needed instead of an unsubstantiated global timestamp.

Clocks and propagation latency can affect comparisons. When confirming the same change was applied, operation identifiers and state versions are often more useful than comparing timestamp strings alone.

Latency from commit to application confirmation at a point can be measured, provided the measured set of points and missing-data cases are explicitly noted. An average does not show whether the slowest point has finished.

## 9. Transactions, event delivery, and retries

### 9.1. Do not emit success before durable state

If the system emits audit "revoked" and then the state-saving transaction rolls back, the trail will not reflect reality.

Emitters must distinguish request, commit result, and delivery result. Persisting events durably alongside state changes helps recover emission after process interruptions.

### 9.2. Distinguish event receipt from enforcement

A queue acknowledging receipt of a message does not mean the enforcement point updated its access checks.

Even a consumer that read the message can encounter errors updating local caches or state. Audits must reflect authoritative milestones rather than collapsing everything into `SUCCESS`.

### 9.3. Tolerating duplicate and late events

Retries can deliver an event multiple times. Receivers need event IDs or change versions to avoid unintended side effects.

A late-arriving old event must not revert state back to accepting a revoked token. Update mechanisms must consider logical order or version conditions per design.

Audits still need to distinguish repeated delivery attempts of one change from multiple independent revocation operations.

### 9.4. Retaining enforcement data long enough

If a revocation record is deleted while the token can still be accepted, recipients may lose grounds to deny.

Retention of enforcement-serving state must tie to token lifetime, re-issuance capability, skew, and the specific revocation model. It need not equal audit retention for investigation.

Do not use audit cleanup or log retention limits as a reason to prematurely purge still-needed security state.

## 10. Sessions and long-lived connections

A revoked token does not automatically sever an already-open connection unless the application has a mechanism to re-check or terminate the connection accordingly.

For real-time connections, long-running downloads, or background jobs, determine:

- Are permissions checked on open, periodically, or before each action?
- Does a revocation event terminate the connection?
- Does a running job stop, narrow scope, or finish under a defined delegated permission?
- Is termination confirmed at the owning component?

Audits must record accurate outcomes. "Sent close-connection request" differs from "connection closed". "Job requested to cancel" differs from "no longer producing results".

Revocation does not claw back data already downloaded beforehand. During investigation, identify accesses occurring before and during the change propagation window to assess impact scope.

## 11. Avoiding token and sensitive data exposure in logs

Do not log:

- Access token or refresh token strings.
- `Authorization` headers, session cookies, or client secrets.
- Full requests to revocation endpoints if containing tokens.
- URLs, queries, or bodies carrying credentials.
- Full decoded JWTs merely for investigative convenience.
- Secrets or verification data used in the revocation workflow.

Stripping tokens from main audits is insufficient if proxies, tracing, or error messages still log them.

A safer approach is constructing events from an allowlist of permitted fields, using management references without access rights, and limiting identity linkage per need.

Token, grant, or session identifiers may still be sensitive data even though not credentials. They require appropriate query permissions, retention periods, and export controls.

Context like IP address or user agent only aids correlation; it does not prove who holds the token. Client-declared fields must be bounded, normalized, and kept separate from system-verified data.

## 12. Token not found, already revoked, and external responses

A revocation request may contain a nonexistent, already-expired, or previously revoked token.

API contracts may use indistinguishable external responses to avoid disclosing token states. Even so, internal audits must accurately log what can be determined:

```text
REQUEST_ACCEPTED
    is not automatically equivalent to
MATCHED_TOKEN_STATE_CHANGED
```

If the token cannot be identified, do not assign it to an account taken from unverified input and do not log that a specific account was revoked.

If the token is already revoked, a repeated request may produce no additional state change. Audits can log `ALREADY_REVOKED` or a no-change outcome per model, linked to the current operation.

This is also why one must not count endpoint success responses as the number of newly revoked tokens. The two metrics measure different things.

## 13. Observing and investigating post-revocation activity

Using a revoked token is a noteworthy signal requiring context:

- The client may still hold an old token copy.
- An in-flight request may arrive after revocation time.
- A deployment region may not have updated yet.
- The token may have been copied and used by another party.
- A job or integration may not have handled revocation outcomes properly.

Detection events should link to the revocation operation, timestamp, and verification point. Do not re-log the token to prove it was used.

Useful metrics include:

| Metric | Meaning to keep clear |
| --- | --- |
| Revocation requests received | Request volume, not change count |
| Revocation changes committed | State confirmed by authoritative source |
| Enforcement points applied | Coverage across monitored point set |
| Unconfirmed changes | Backlog or evidence gap |
| Per-point application latency | Time elapsed between defined milestones |
| Usages denied post-revocation | Behavior observed on checked paths |
| Partial or errored revocation outcomes | Remaining scope needing action |

"No requests seen using the old token" does not prove the token was blocked. It only means no usage was observed within the available data scope.

Audit read and export permissions must be restricted by role and tenant. If one customer can view token references and activity history of another tenant, the audit system has created a data leak path.

## 14. Testing revocation trail accuracy

| Scenario | Evidence to verify |
| --- | --- |
| User self-revokes a permitted session | Actor and scope recorded accurately |
| Admin revokes for someone else | Real executor and target account separated |
| Client requests out-of-authority scope | Does not alter state beyond authority |
| State-writing transaction rolls back | No false commit success emitted |
| Process crashes post-commit before sending audit | Capable of re-emitting from durable state |
| Queue received yet enforcement point not updated | Not treated as fully applied |
| One enforcement point errors | Partial outcome and incomplete point clearly visible |
| Duplicate or out-of-order events | Does not restore usability of revoked token |
| Revoke refresh token while access tokens exist | Audit does not assert all access tokens are blocked |
| Old connection stays open | Connection termination state reflects reality |
| Token not found or already revoked | No changes fabricated or wrong subject assigned |
| Old token re-presented | Event links accurately without logging credential |
| Inspect proxy and tracing logs | No tokens, cookies, or client secrets |
| Cross-tenant audit query | Returns no data outside granted scope |

Reconcile audits against source state and enforcement point behavior. Checking only that "a log line exists" is insufficient to prove that line's content is accurate.

## 15. Applying to Lan's incident

Minh has authority to request revoking Lan's access in An Binh. The authoritative source verifies the request and explicitly records Minh as actor, Lan as target account, and the operation scope.

If initially revoking the refresh token family, audits record preventing further use of that chain per the token service's mechanism. Access tokens, application sessions, and long-lived connections are handled under separate scopes.

As enforcement points apply the change, they emit outcomes linked to the same operation and version. Unconfirmed points remain visible in tracking status rather than being hidden behind a global success label.

Through this event chain, investigators know which request was accepted, which changes became durable, where access was blocked, and what still lacks sufficient evidence. That is the foundation for token revocation auditing to support incident response and accountability.
