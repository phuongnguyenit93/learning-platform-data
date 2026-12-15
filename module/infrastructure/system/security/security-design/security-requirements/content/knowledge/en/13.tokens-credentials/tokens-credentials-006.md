# Token rotation

## 1. What does token rotation change?

Token rotation is the process of replacing a token with a new token under a controlled policy, while explicitly defining the state and acceptance deadline of the old token. The goal is typically to limit how long a secret remains in use, support replay detection, transition credentials, or mitigate token-compromise risks.

Generating a different string is insufficient to conclude rotation is complete. If the old token remains accepted indefinitely by every API, the system has merely added another credential rather than fully enforcing a replacement policy.

For example, an integration service uses token `T1`. The system issues `T2`, the service switches to using `T2`, and enforcement points must then reject `T1` per the agreed deadline. If one node still accepts `T1` due to a stale cache, rotation has failed the requirement on that node even if an admin screen displays success.

In security requirements specifications, you must answer: which token types are rotated, who may request rotation, what triggers it, whether overlap is allowed, what permissions the new token carries, and what evidence confirms the old token is no longer valid.

## 2. Distinguishing rotation, renewal, revocation, and key rotation

| Activity | Core content | What must not be inferred |
|---|---|---|
| Issuing an additional token | Creating another access credential | That the old token is invalidated |
| Renewal | Allowing a lifecycle to continue per policy | That the secret changed or the absolute limit reset |
| Rotation | Transitioning from an old token to a new one with replacement rules | That every token type must use the exact same transition method |
| Revocation | Stopping acceptance of a token or set of tokens | That the client already holds a valid replacement credential |
| Expiration | A token ceases to be valid upon reaching a time boundary | That prior token theft was detected or remediated |
| Signing-key rotation | Changing the key used to issue or verify signed tokens | That every old token automatically loses validity immediately |

A signed token and a token-signing key are two separate objects. When a new key is used for issuance while the old key remains trusted by recipients, tokens signed by the old key may continue to be valid until expiration per policy. Conversely, removing the old key from the trust set can affect many tokens simultaneously, not just the one token needing replacement.

Therefore, never use signing-key rotation as an arbitrary substitute for revoking a specific session or token. Both processes need their own scope, transition plan, and evidence.

Rotation also cannot fix every consequence of an incident. If an attacker still has read access to the secrets store or controls the client, new tokens can continue to be stolen. Incident procedures must address the leak source and the basis for minting new tokens, not merely repeat secret generation.

## 3. Choosing policy by token type

### 3.1. Access tokens

A system may issue a new access token while the previous one has not yet expired. This can be valid behavior if policy permits multiple access tokens to coexist. State clearly whether new issuance revokes the prior token or merely creates an additional token within lifecycle limits.

For tokens validated independently at resource APIs, issuing a new token at the token service does not automatically inform every API of the new state. If the old token must stop being accepted early, a corresponding enforcement mechanism is needed such as status checks, permission versions, or revocation enforcement by recipients.

### 3.2. Refresh tokens

In a single-use refresh token rotation model, each valid refresh consumes the current token and creates the next token. The old token may be kept as a state record to detect reuse, rather than retaining authority to start a new chain.

Related tokens typically require a chain link to determine handling scope when reuse is detected. However, an overlap window meant for machine integration tokens must not be applied automatically to single-use refresh tokens. Policy must explicitly cover retries, lost responses, and concurrency.

### 3.3. Integration tokens and machine credentials

For machine services, rotating a token may involve multiple instances, job schedules, secrets stores, and deployment pipelines. A transition window allowing both old and new tokens can support controlled rollovers, yet must be bounded and applied only where risk permits.

Not every API key or machine credential shares the same semantics. Specifications must state the actual secret type, how recipients verify it, and the unit being rotated. The shared word "token" is not enough to decide single-use, concurrent-use, or generational revocation behavior.

## 4. From risk to replacement policy

| Scenario | Objective | Rules to clarify |
|---|---|---|
| Scheduled rotation | Limit the age of secrets in use | Cadence, absolute limits, and transition windows |
| Single-use enforcement | Limit replayability of refresh credentials | Atomic consumption and handling reappearance of old tokens |
| Device or deployment change | Move access to a newly authorized context | Client binding, scope, and installation confirmation |
| Permission or resource-scope change | Prevent old tokens from retaining out-of-policy permissions | Which tokens must be revoked and where enforcement checks changes |
| Suspected or confirmed token leak | End usability of compromised credentials | Invalidation deadline, whether overlap is forbidden, and grounds for re-issuance |
| Owner departure or integration end | Terminate access no longer valid | Revoke rather than automatically issuing a replacement token |

A token-leak event must not automatically be handled like routine scheduled rotation. If an old token is confirmed untrustworthy, keeping it active for an extended period to avoid disruption may contradict incident response goals.

Similarly, an owner leaving is not a reason to automatically issue a new token with the same permissions to another owner. Responsibility changes and issuance conditions must be verified via the relevant identity and resource workflows.

## 5. Security invariants across token generations

Rotation must preserve required constraints or narrow them per policy, never silently expand privileges. Typical invariants include:

- Represented identity and client must match the approved authorization basis.
- Tenant, audience, resources, and scopes must not widen merely because a token is rotated.
- Session or grant absolute deadlines must be preserved if policy specifies a shared lifecycle.
- Authentication timestamp and assurance-level data must reflect real authentication events, never artificially refreshed simply by issuing a new token.
- Old tokens that were revoked, consumed, or expired must never return to active due to retries, slow sync, or old configuration restores.
- Rotation activity must be traceable via non-secret identifiers for tokens, grants, and related chains.

New values must be generated via mechanisms suited to the token type. Changing representation, adding a prefix, or Base64-encoding the old value does not produce an independent secret. For structured signed tokens, sufficient data and issuance rules must be defined so generations are properly distinguished; distinct strings still do not replace state checks.

Requests for a new token must be authenticated and authorized. During normal rotation, the old token may participate in proving authority per contract. When handling a token confirmed compromised, merely presenting that compromised token should not by itself suffice to receive a replacement secret carrying the same privileges; trusted grounds per the chosen recovery workflow are required.

## 6. State models and overlap windows

### 6.1. Example model for machine integration tokens

A model might use the following states. This is an illustrative choice, not a mandatory schema for every system:

| State | Meaning | Acceptance condition |
|---|---|---|
| `PREPARED` | New token record created, awaiting activation condition | Not yet usable at resource APIs unless policy permits |
| `ACTIVE` | Current token | Usable within granted scope, lifetime, and conditions |
| `GRACE` | Old token usable only during transition phase | Not past original expiry and not past overlap deadline |
| `REVOKED` | Revoked | Never accepted |
| `EXPIRED` | Expired | Never accepted even if record has not been purged |

In a single-use refresh token model, `CONSUMED` indicates the token was already used to advance to the next generation. Never treat `CONSUMED` as `GRACE` if the contract forbids reuse.

When an old token transitions to `GRACE`, the end time must be determined from the finalized transition event. Using the old token must never push the overlap deadline forward again. Its effective lifetime must also never exceed its original expiration merely by participating in rotation.

Example:

```text
oldTokenAcceptUntil = min(oldTokenOriginalExpiry, rotationGraceDeadline)

Old token is accepted only when:
    state permits usage
    and evaluation time < oldTokenAcceptUntil
    and all other authorization conditions remain valid
```

If an incident requires immediate revocation within committed limits, state transitions can go straight from `ACTIVE` or `GRACE` to `REVOKED`. Overlap must not continue merely because a routine rotation schedule has not finished.

### 6.2. Transitions must not leave orphaned secrets

`PREPARED` tokens that are never activated need expiration bounds and cleanup rules. An abandoned rotation request must not accumulate multiple usable tokens unknown to the owner.

If multiple transitioning tokens are allowed, count limits and generational links must be defined. A loop of rotation requests must not become a way to mint unlimited valid credentials.

## 7. Operable rotation flow

For machine integration tokens with a transition phase, a workflow might include:

1. Verify the person or service requesting rotation has authority for the exact identity and resource.
2. Create the new token with policy-compliant scope, lifetime, and generational linkage; protect the secret distribution path.
3. Install the new token into the client's storage and confirm via an appropriate check, avoiding unintended business side effects.
4. Activate the switchover per contract; mark explicit overlap start and end times if applicable.
5. Monitor each consumer or instance still using the old token within observability scope.
6. Invalidate the old token no later than the deadline, reconcile across enforcement points, and record outcomes.

Activation and installation ordering depends on platform capabilities. If the system only allows testing a token once active, clearly document the window where the new token becomes effective rather than assuming all phases are atomically isolated.

```mermaid
flowchart TD
    A[Rotation request verified] --> B[Prepare new token and scope]
    B --> C[Distribute and switch client per contract]
    C --> D[Apply old-token policy]
    D --> E[Reconcile across enforcement points]
    E --> F{Old token rejected on schedule?}
    F -->|Yes| G[Close rotation with evidence]
    F -->|No| H[Alert and remediate non-converged consumers]
    H --> E
```

For single-use refresh tokens, replacement happens inside a single refresh request rather than a multi-step deployment campaign. Even so, state updates must be controlled and results returned only in alignment with durably persisted data.

## 8. Concurrency, lost responses, and recoverability

### 8.1. Two requests rotating the same token

If two requests read the current token concurrently and each writes a new token, two generations might both appear as the successor. The system needs an authoritative ordering via mechanisms like transactions, conditional updates, or equivalent coordination.

Update conditions must include required state and version. A slow request must not overwrite a newer generation or erase a recent revocation decision. In multi-region systems, unsynchronized replicas must not independently reach the same conclusion about the current token.

Idempotency keys can help recognize a re-sent rotation request, yet must bind to the verified subject, scope, and request payload. Knowing a request ID alone must not grant someone else's secret token.

### 8.2. Lost response after commit

The server may have replaced the token while the client never received the response. If the client retries with the old token, the system needs deterministic behavior: controlled duplicate handling, retrieval via an authorized channel, or requiring fresh authentication.

The raw token value cannot be recovered from a one-way hash. If the contract requires returning the exact issued token, the architecture needs a protected additional mechanism, such as retaining recoverable results for a bounded time. This must be specified alongside access controls and data-purge deadlines.

Never leave an unlimited retry window just to avoid requiring re-login. With single-use tokens, a legitimate client retry and an adversary replay can look very similar. Appropriate trade-offs and proof mechanisms must be finalized rather than assuming IP address or device name suffices to tell them apart.

### 8.3. Deployment rollbacks must not resurrect old tokens

Application version rollbacks or restoring an older configuration must not make revoked tokens valid again. Lifecycle state must be preserved independently of releases or restored via workflows that do not break security decisions.

If a new token has not yet been successfully distributed, pausing rollout or re-issuing under an authorized workflow may be necessary. However, a token confirmed compromised should not be reactivated as a routine recovery fallback.

For incident-driven rotation, completion requires more than the client using the new token. Confirmation is needed that the leak source was addressed within workflow scope and the exposed credential is no longer accepted by enforcement points within finalized limits.

## 9. Effectiveness across distributed systems

### 9.1. Issuing a new token does not automatically update state everywhere

Opaque tokens can be checked via a state store or centralized validation service. Signed tokens can be verified locally at each service without reading state every time. Both models have latency windows and failure modes that must be specified.

If an API checks only access token signatures and lifetimes, minting a replacement token does not automatically make it reject the old token. To commit to early invalidation deadlines, the design must provide sufficient state and enforcement mechanisms at that API.

For example, an access token with 5 minutes remaining cannot be claimed revoked across all APIs within 30 seconds if APIs merely wait for expiration without extra status checks. Either change the mechanism or commit to a different risk-appropriate bound.

### 9.2. Caches and change events

Positive caches can keep old tokens accepted; negative caches can reject new tokens during transition. Lifetimes, versions, and refresh mechanisms must be defined accordingly.

If using rotation or revocation events, the event channel must be protected and handle duplicates, late arrivals, and out-of-order delivery. Stale events must not flip a token from revoked back to active. Merely publishing a message successfully does not prove consumers applied it.

Reconciliation must cover in-scope token acceptance points: gateways, direct APIs, reachable internal services, deployment regions, and long-lived connections if any. A token blocked at the gateway yet still accepted via a direct path fails that whole-scope requirement.

### 9.3. State errors do not mean the token is valid

When required rotation or revocation state cannot be read, behavior must be finalized based on risk. For sensitive operations requiring current state, never assume the token remains valid simply to keep serving traffic.

Transient errors should be separated from invalid or expired token conclusions at an appropriate level for the client, without disclosing internal secrets. Retry or failover strategies must not bypass lifecycle controls.

## 10. Translating into verifiable requirements

The timelines below are examples from a hypothetical system. When applying them, select values suited to the specific token type, deployment model, and risk.

| ID | Sample requirement | Expected evidence or verification scenario |
|---|---|---|
| TR-01 | The system must inventory managed token types, owners, resource scopes, rotation conditions, and revocation units. | Cross-check a session token, refresh token, and integration token against their policies. |
| TR-02 | New tokens must not widen identity, client, tenant, audience, or scope beyond authorization grounds; shared absolute deadlines must be preserved if required by policy. | Attempt rotation requests altering scope and perform multiple consecutive generations. |
| TR-03 | In a single-successor model, two concurrent requests must not create out-of-policy dual valid branches; returning success must bind to durably persisted state. | Send concurrent requests to multiple nodes and inject faults at commit points. |
| TR-04 | Transitioning integration tokens may overlap for at most 15 minutes without exceeding original expiry; using the old token must not extend the window. | Use the old token repeatedly before and after the transition deadline. |
| TR-05 | When a token is confirmed compromised, the system must execute incident policy and reject the old token at in-scope enforcement points within at most 30 seconds of revocation commit. | Replay test tokens via gateway, direct APIs, and in-scope regions. |
| TR-06 | In single-use refresh token rotation, consumed tokens must not spawn extra generations outside the retry contract; verified reuse must follow family policy. | Replay old tokens inside and outside defined retry mechanisms. |
| TR-07 | Every rotation must have deterministic behavior on lost responses; duplicate-request identification must not let one client receive another's secret. | Drop response after commit; resend with matching and mismatched subject bindings. |
| TR-08 | Revoked tokens must not return to active via stale events, application rollbacks, or cache restores. | Reorder events and redeploy a prior version after a revocation. |
| TR-09 | Completion status must rely on evidence that the new token works where required and the old token is rejected per policy. | Reconcile results at each enforcement point rather than checking only issuance records. |
| TR-10 | Logs, traces, reports, and operational messages must not contain raw tokens; new token distribution paths must be access-controlled. | Inspect channels using identifiable test tokens and verify access permissions. |
| TR-11 | When mandatory state for verifying validity on administrative actions cannot be read, the system must not assume old tokens are valid. | Disconnect the state store or validation service and attempt actions across access paths. |

TR-04 is the routine transition policy, whereas TR-05 applies to confirmed incidents. The two paths must be clearly separated so routine windows do not inadvertently prolong compromised token access.

Time requirements need start milestones, end milestones, clock-skew bounds, and concrete observation scopes. If caches or independent verifiers cannot meet 30 seconds, do not mark compliance simply because the issuing service changed state.

## 11. Example: token rotation for an order-sync service

A machine service uses token `T1` to read orders for tenant A. Multiple instances fetch secrets from a protected configuration store. Policy allows scheduled rotation with at most 15 minutes of overlap; when a token leak is confirmed, an emergency revocation path with separate bounds applies.

| Illustrative time | Event | Outcome to observe |
|---|---|---|
| 02:00 | Scheduled rotation request approved | Record tied to the exact service, tenant, and read scope |
| 02:01 | `T2` distributed and activated per contract | Client receives exact secret without changing to write permissions |
| 02:01 | `T1` enters transition phase | Overlap deadline is 02:16 or original expiry if earlier |
| 02:05 | Most instances use `T2` | Clear tracking remains of instances or jobs still using `T1` |
| 02:16 | Overlap ends | All in-scope points reject `T1` per requirement |
| 02:17 | A stale instance tries `T1` | Rejected and operationally remediated; old token is not auto-extended |

If evidence shows `T1` leaked at 02:07, the system must follow incident policy from revocation decision time rather than waiting until 02:16 merely because a scheduled transition was active.

A rotation record might look like this. This is illustrative data, not a mandatory product schema:

```yaml
rotationId: rotation-042
subjectId: order-sync-service
clientId: integration-a
tenantId: tenant-a
grantId: grant-7831
oldTokenRecordId: credential-record-17
newTokenRecordId: credential-record-18
allowedScopes:
  - orders:read
mode: SCHEDULED
activatedAt: '2026-11-27T02:01:00Z'
graceEndsAt: '2026-11-27T02:16:00Z'
oldTokenState: GRACE
newTokenState: ACTIVE
verificationState: PENDING
```

Record IDs are not token values. `newTokenState: ACTIVE` paired with `verificationState: PENDING` shows activation occurred without yet having sufficient evidence to close the rotation. Never place raw new tokens in records merely for verification convenience.

For jobs already accepted before the old token expired, decide separately whether the job may proceed and under what conditions results are retrieved. Rejecting new requests does not automatically dictate the lifecycle of already running work.

## 12. Acceptance scenarios and operational evidence

The following scenarios are inputs for future implementation and verification, not already executed test results.

**New token with identical scope:** Request rotating an order-read token. The new token must not access other tenants or gain write permissions, even if the subject holds other permissions under a separate grant.

**Concurrent requests:** Two nodes receive rotation requests for the same generation. Final state must follow the contract without spawning hidden branches or letting slow requests overwrite the current generation.

**Lost response:** The new token was saved, but the client never received it. Retries or recovery must preserve constraints and never revive the old token outside policy.

**Clients not yet switched:** One instance keeps using the old secret after overlap ends. The system must reject on schedule, emit operational alerts, and help remediate that instance rather than extending the window globally.

**Out-of-order events:** An older activation message arrives after a newer revocation message. The token must not revert to `ACTIVE`; authoritative versions and ordering must apply.

**Missed cache or path:** The old token is blocked at one gateway yet still accepted via direct API. Outcomes must be recorded as failing revocation scope, never treating the gateway as representative of all access paths.

**Rollback after revocation:** Redeploying the application or restoring pre-rotation configuration. Revoked tokens must remain rejected; old configurations must not restore unauthorized access.

**Reuse detection:** A single-use token reappears outside permitted retry mechanisms. Family enforcement must persist durably even when the endpoint returns an error; an exception must not roll back mandatory security decisions.

Evidence should correlate the request event, approving person or service, old and new token record IDs, policy version, deadlines, per-enforcement-point results, and pending errors. Never log raw token values, authorization headers, or related secrets.

Useful metrics include overdue rotations, age of active tokens, number of consumers still using old tokens, invalidation latency, distribution error rates, and verified replay counts. Unobservable enforcement points must be surfaced explicitly rather than counted as confirmed rejections.

A complete token rotation specification must govern both issuing new secrets and terminating the authority of old secrets. The boundary between those two—along with behavior under concurrency or faults—determines whether rotation limits risk or merely multiplies existing tokens.
