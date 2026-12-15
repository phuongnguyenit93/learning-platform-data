# Token mass revocation — Mass token revocation in incident response

## 1. Which privileges does mass revocation cut?

A system detects that account recovery links were written to a log store readable by unauthorized parties. Unexpired links can still change passwords or open a verification step. Fixing the log configuration only prevents further data exposure; already-exposed tokens must be handled within the incident scope.

Token mass revocation is invalidating a set of tokens or privileges derived from them under a controlled response decision. "Mass" can mean all tokens of one account, one tenant, one recovery type, one issuance batch, or one affected trust domain. It does not automatically mean signing out every user across the entire system.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, mass revocation cuts paths that could take over accounts when passwords, MFA, passkeys, authentication devices, or recovery infrastructure suffer an incident. The goal is twofold: old privileges in scope must be blocked, while legitimate users need a way to regain access using trustworthy new evidence and credentials.

This lesson presents how to determine scope, select mechanisms, execute decisions durably, verify across authorization points, and restore service. Example manifests, interfaces, and figures are learning models; they are not operational commands for a live system.

After this lesson, learners can:

- Distinguish revoking recovery tokens, sessions, access tokens, refresh families, and signing keys.
- Choose a scope sufficient to handle the incident while detecting out-of-scope effects.
- Understand why changing passwords, deleting cookies, or pausing token issuance is insufficient to revoke old privileges.
- Design a revocation wave with idempotency, checkpoints, and execution evidence.
- Verify new privilege issuance post-incident without reviving revoked tokens.

## 2. Identifying the incident before choosing a mechanism

### 2.1. Exposed tokens differ from the ability to forge tokens

An exposed list of bearer tokens allows using those tokens within the limits the system still accepts. A compromised signing key can allow creating additional validly signed tokens. A verification bug can cause the server to accept data that should never have been trusted initially.

These three situations require different measures. If an adversary still retains the ability to issue or forge tokens, revoking a known token list will not stop new tokens not yet on that list.

| Incident indicator | Scope to investigate | Response direction to evaluate |
| --- | --- | --- |
| Recovery URLs appear in logs | Token types, issuance batch, exposure window, read access locations | Revoke token cohort and linked grants; stop leak source |
| An account is compromised | Sessions, refresh family, recovery attempts, and altered methods | Revoke by subject and inspect newly granted privileges |
| Signing key or signing service controlled | All verifiers trusting the key and all token types using it | Remove compromised trust path, rotate key, and handle derived privileges |
| Purpose/tenant check flaw | Tokens that traversed the faulty verification branch | Block faulty branch, scope improperly granted privileges, revoke accordingly |
| Token store or replay store data loss | Tokens still acceptable when state is missing | Apply fail-closed policy; restore state or invalidate old generations |
| Recovery evidence modified without authorization | Contact channels, new MFA/passkeys, resulting sessions | Re-verify owner and remove unauthorized changes |

Investigative signals need reliability and authority commensurate with impact scope. An unverified public recovery request should not automatically become a mass session revocation command for the victim.

### 2.2. Cutting the source of privilege creation and cutting existing privileges

Halting token issuance on a faulty path stops new privileges from arising, but old tokens can still be used. Revoking access tokens blocks one access path, yet active refresh tokens can mint new access tokens. Deleting current sessions does not prevent old remember-me credentials from automatically logging back in.

Therefore, the plan must list both objects carrying privileges and paths capable of regenerating privileges. Do not use a single "logged out" state to represent all of them.

## 3. Cataloging objects and incident scope

### 3.1. Privileges commonly involved in account recovery

| Object | Required outcome if in scope | What must not be assumed automatically |
| --- | --- | --- |
| Unused recovery token | Cannot continue sensitive flow | Old login sessions lost privileges |
| Post-verification recovery grant | Cannot complete via revoked transaction | Blocking input token automatically invalidates exchanged grants |
| Session ID | New requests with old ID are not authorized | Remember-me cannot create new sessions |
| Access token | Resource server rejects by deadline | Refresh token or root grant is revoked |
| Refresh token/family | Cannot obtain further in-scope privileges | Previously issued access tokens immediately expire everywhere |
| Backup recovery codes | In-scope codes are no longer usable | TOTP seed or passkey is also invalidated |
| Compromised MFA/passkey | Cannot re-authenticate with that method | All previously issued sessions are terminated |
| Compromised signing key | Signatures from that key are no longer trusted at relevant points | Rotating only the new issuing key is sufficient |

A grant exchanged from an old token needs sufficient linkage or generation info to be handled in the same scope. If this link is lost, blocking the input token can leave privileges active at later recovery steps.

### 3.2. Manifest clarifying affected objects

Before executing, define scope using durable, reviewable, and reconcilable data. Example:

```yaml
incidentRef: recovery-log-exposure-example
manifestVersion: 1
scope:
  issuer: https://identity.example.test
  tenantRef: tenant-test-a
  purposes:
    - PASSWORD_RECOVERY
    - MFA_RECOVERY
  issuanceCohortRef: affected-delivery-batch-example
actions:
  - revoke-pending-recovery-tokens
  - revoke-derived-recovery-grants
  - review-derived-authenticated-sessions
enforcement:
  policyRef: incident-recovery-revocation-policy
excluded:
  - unrelated-tenant-scopes
  - independent-unaffected-credentials
```

This is an illustrative structure. Labels with `example` do not identify a real incident. If the system lacks reliable cohorts, use other investigative sources or expand scope based on justified decisions; do not guess cohorts from claims an adversary could forge.

Distinguish token counts, account counts, grant counts, and session counts. One account can have many tokens, and one used token can lead to many subsequent privileges. Do not report "revoked 10,000 users" from a counter of 10,000 token records.

If scope relies on issuance time, state timezone, resolution, and timestamp source clearly. Clock skew or tokens whose `iat` was signed by a compromised key can make timestamp-based scoping unreliable.

## 4. Invariants of a revocation wave

A plan should state completion criteria before running. For a defined scope, invariants may include:

1. Old tokens and grants in scope cannot create mutations or new privileges after the committed effective point.
2. Refresh, remember-me, and subsequent privilege-issuance paths do not restore revoked privileges.
3. Subjects or credential types outside scope are not invalidated due to erroneous lookups.
4. Re-running the same decision does not alter scope or unintentionally increment generations again.
5. Node restarts, redelivered events, or cache recovery do not revive old privileges.
6. Legitimate users can start a new journey after trust sources are restored.
7. Reporting distinguishes committed decisions from privileges actually blocked at enforcement points.

Revocation does not reverse previously committed changes. If an exposed token was used to add an adversary's passkey, that passkey and resulting privileges must be handled per the investigation; revoking the input token does not fix account state by itself.

A request authorized before the revocation point may still be executing. Especially sensitive operations need a re-check contract at commit or an equivalent mechanism. Do not promise to block all in-flight operations merely by updating a revocation list.

## 5. Selecting mechanisms fitting the architecture

| Mechanism | Best fit | Limitations to handle |
| --- | --- | --- |
| Update token state in store | Opaque tokens and stateful recovery | Every verifier must actually look up current state |
| Revoke grant or refresh family | Block ability to issue further access tokens | Must handle already-issued access tokens and refresh races |
| Token ID/digest denylist | Defined token set needing targeted blocking | Must identify exact targets, retain markers long enough, and sync caches |
| Scoped epoch/generation | Block a class of old tokens with small state | All issuance/verification paths must participate; does not fix trusted compromised keys |
| Timestamp cutoff | Systems already supporting token age checks | Sensitive to clocks, resolution, and claim source |
| Remove signing key from trust domain | Compromised key or signing service | Broad scope; key caches and pinning configs may retain old trust |
| Short TTL | Reduces natural lifetime of privileges | Lifetime limit, not an immediate revocation mechanism |

Denylists can use verified token identifiers or designed token digests instead of storing plaintext tokens. Digests themselves should not become a public API allowing arbitrary state probing. For short codes like OTPs, do not treat a fast hash as sufficient protection against all store leaks.

Do not substitute a plan with clearing all caches or flushing a shared data store. That can wipe single-use evidence, anti-abuse counters, or unrelated state, while failing to block self-contained JWTs at other verifiers.

### 5.1. OAuth revocation is not automatically a system-wide revocation API

[RFC 7009, Section 2](https://www.rfc-editor.org/rfc/rfc7009.html#section-2) describes the OAuth token revocation mechanism and effects that may apply to related tokens per server policy. A mass campaign still requires orchestration and scoping suited to the deployed system.

In particular, a `200` response from the revocation endpoint can occur when a token is revoked or when the submitted token is invalid. Thus, counting `200` responses does not prove the right tokens were affected, much less that all resource servers enforced the decision.

### 5.2. Application sessions and federated sessions must be viewed separately

Per the federation section in [NIST SP 800-63B, Session Management](https://pages.nist.gov/800-63-4/sp800-63b.html#session-management), sessions at the IdP and relying party are managed separately. Do not infer that ending a session on one side automatically ends all sessions on the other side.

Global logout or cross-application revocation plans must list the relying parties, APIs, and protocols in use. If a party lacks required enforcement support, record the gap along with chosen compensating controls; do not lump it into a completed state.

## 6. Epoch and generation: blocking a class of old tokens

### 6.1. Basic model

Suppose a recovery token or grant carries an integrity-verified generation, while the server holds the current generation for the exact scope:

```text
Scope: (issuer, tenant, purpose)
Before incident: currentGeneration = 12
Old token: generation = 12
Revocation decision: currentGeneration = 13

Token carrying generation 12 => no longer in accepted generation
New token after trust restoration => issued under generation 13
```

This is an additional verification condition. It does not replace signatures, expiration, account binding, purpose binding, used state, or mandatory MFA evidence.

Current generation must come from a trusted state source. If a token lacks a generation claim because it was issued under an old schema, do not default to assigning it the current generation. An explicit migration rule is needed to avoid turning old tokens into valid new ones.

If the system has a trust-domain-wide epoch, tenant epoch, and account epoch, tokens must satisfy all relevant scopes. Selecting only the most convenient epoch can miss revocation decisions in another scope.

### 6.2. Illustrating a clearly scoped Java guard

The example below uses `record` and expresses only the generation condition. `VerifiedTokenMetadata` is understood as metadata that has already passed integrity verification with a trusted issuer source; the snippet does not perform that step itself.

```java
import java.util.Objects;
import java.util.Optional;

final class RecoveryGenerationGuard {
    enum Purpose {
        PASSWORD_RECOVERY, MFA_RECOVERY, PASSKEY_RECOVERY
    }

    record Scope(String issuer, String tenantRef, Purpose purpose) {
        Scope {
            Objects.requireNonNull(issuer);
            Objects.requireNonNull(tenantRef);
            Objects.requireNonNull(purpose);
        }
    }

    record VerifiedTokenMetadata(Scope scope, long generation) {}

    record TrustedFence(Scope scope, long currentGeneration) {}

    enum GenerationDecision {
        MATCHED,
        OLD_GENERATION,
        UNEXPECTED_FUTURE_GENERATION,
        SCOPE_MISMATCH,
        STATE_UNAVAILABLE
    }

    GenerationDecision evaluate(
            VerifiedTokenMetadata token,
            Optional<TrustedFence> currentFence) {
        if (currentFence.isEmpty()) {
            return GenerationDecision.STATE_UNAVAILABLE;
        }

        TrustedFence fence = currentFence.get();
        if (!token.scope().equals(fence.scope())) {
            return GenerationDecision.SCOPE_MISMATCH;
        }
        if (token.generation() < fence.currentGeneration()) {
            return GenerationDecision.OLD_GENERATION;
        }
        if (token.generation() > fence.currentGeneration()) {
            return GenerationDecision.UNEXPECTED_FUTURE_GENERATION;
        }
        return GenerationDecision.MATCHED;
    }
}
```

`MATCHED` only means the generation matches, not that the token is eligible to change credentials. Other outcomes must not be converted into allow via a default value. Behavior when state is unreadable must follow the action type's policy; in sensitive recovery branches, state errors must not bypass revocation decisions.

This example does not implement lookup, cache freshness, persistence, generation overflow protection, or transactions. Value domain constraints and `TrustedFence` freshness must be designed at the appropriate layer. Do not label a cached snapshot "trusted" and assume it is newer than a revocation event.

### 6.3. Why generation is insufficient when signing keys are exposed?

If an adversary can still sign tokens and verifiers still trust that key, they can mint a matching generation claim. Therefore, incrementing generation does not replace removing forgery capability from the trust domain.

In a signing key incident, scope is not limited to observed tokens. Key material, signing services, and every verifier still accepting them must be handled. Generation can support lifecycle management once the issuance source is trusted again, but it is not independent proof of token origin.

## 7. Response sequence: establish blocking conditions first, clean up data later

A safe revocation wave typically has distinct stages. "Updated one million rows" is data-processing progress; "old credentials are rejected at authorization points" is the security outcome that must be proved.

```mermaid
flowchart TD
    A[Determine incident and scope] --> B[Block faulty privilege source]
    B --> C[Commit durable revocation decision]
    C --> D[Enforce at issuers and verifiers in scope]
    D --> E[Verify old privileges and refresh paths]
    E --> F[Clean up tokens, grants, sessions in batches]
    F --> G[Reopen new journeys with trusted source]
    G --> H[Confirm coverage and monitor post-incident]
```

Specific ordering depends on the incident and architecture. It may be necessary to isolate issuance points or temporarily block sensitive actions before updating all data. No single transaction automatically synchronizes all regions immediately if the architecture lacks that capability.

The key is avoiding treating a long-running batch scan as the sole barrier while the system continues issuing and consuming old tokens. Without generation or an equivalent blocking mechanism, a specified transition strategy is needed, such as pausing affected paths and verifying the pause has taken effect.

Concurrent issuance, token-to-grant exchange, and credential commit events must have explicit ordering semantics. Privileges issued before the revocation decision must fall into the handled set; those issued afterward must use the new state or be blocked until trust sources are restored.

## 8. Batch execution without losing consistency

### 8.1. Revocation decisions need their own idempotency

A job can re-run because a worker crashes after commit but before sending acknowledgment. If every retry increments generation, new tokens issued between attempts could be unintentionally revoked.

Use a decision identifier tied to incident, manifest version, and scope. Same identifier with same content returns the committed receipt. Same identifier with differing content must be detected as a conflict rather than silently expanding scope.

A transaction model for a single scope can be described as:

```text
BEGIN transaction for a scope
    Lock or control concurrency on scope state
    Read decision by (incidentRef, manifestVersion, scope, action)

    If decision already exists:
        Verify content digest matches
        Return old receipt; do not increment generation again
    If not exists:
        Check precondition of current state
        Generate new generation per monotonic increment rule
        Save decision with target generation
        Save outbox event in same transaction if using outbox
COMMIT
```

This is a semantic description, not SQL applicable to every database. With multiple scopes or shards, each part may commit at different times. Partial states must be recorded, and overall completion concluded only when every required scope passes its corresponding gate.

If another incident altered state, preconditions may no longer hold. The coordinator must reconcile against the new decision instead of overwriting with a lower generation or ignoring another active revocation wave.

### 8.2. Checkpointing on stable data

Once appropriate blocking conditions are in place, batch-process tokens, grants, sessions, and markers in the manifest. Choose stable pagination keys with clear cutoff criteria. Avoid offset pagination on a set undergoing deletion or state changes, as rows can shift positions and be skipped.

If set membership changes, know whether the batch processes a snapshot or a dynamic set protected by generation/fencing. An account switching tenants, a newly issued token, or a newly created grant must not fall into an unplanned state.

Checkpoints should contain scope, continuation key, reconciled record count, and committed batch outcome. Write checkpoints only after the corresponding work is durable. Do not checkpoint before commit and then treat skipped rows as revoked.

### 8.3. Load limiting and partial failure handling

Mass revocation can place concurrent load on databases, caches, event buses, KMS, notification systems, and support services. Use batch sizes, concurrency, and retry budgets tailored to measured environment capacity.

Retries must preserve the idempotency key. Distinguish transient errors from scope no longer matching the manifest, operator permission errors, or invalid data. Failed rows must not vanish into a "processed" counter; separate states are required for reconciliation.

Do not require a giant batch to hold open transactions across an entire campaign. Durable blocking decisions and data cleanup may use different mechanisms, but one must prove the transition window does not leave old privileges accepted outside contract.

## 9. Distributed enforcement: commit does not mean blocked everywhere

### 9.1. States to distinguish

A progress model may include:

| State | Meaning |
| --- | --- |
| `PLANNED` | Manifest and measures defined |
| `DECISION_COMMITTED` | Revocation decision durably stored |
| `ENFORCING` | Authorization/verification points applying new state |
| `PARTIAL` | Some scopes or enforcement points have not met conditions |
| `ENFORCED` | Mandatory points have evidence of passing enforcement gate |
| `CLEANUP_COMPLETE` | Data processing work per manifest reconciled |
| `RECOVERY_REOPENED` | New journeys active with restored trust source |

These states are design examples. `ENFORCED` should not be inferred merely because the event bus received a message or the database updated the expected row count.

### 9.2. Caches and introspection

[RFC 7662, Section 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) points out that caching introspection results can keep reporting a token as active after it has been revoked. Therefore, session caches, generation caches, introspection caches, and key caches must all be considered in the execution plan.

Actual latency depends on the processing chain and enforcement points. Do not take the smallest individual cache TTL as the bound for the whole system. A gateway may cache decisions, another service may cache generation, and a region may receive events late.

Define deadlines from a specified milestone, such as when the decision committed. After the deadline, requests using old privileges must be rejected at points within scope. If the system requires synchronous enforcement, do not arbitrarily add a waiting buffer to turn a violation into a pass.

If using invalidation events, they must tolerate redelivery, disconnection, and reordering. Consumers should process monotonically increasing versions so old events do not overwrite new state. When a node returns after an outage, it must sync sufficient state before serving sensitive privileges.

### 9.3. Failing points must not be hidden in averages

Even one node that has not applied revocation can remain a path to use exposed tokens. Reports must identify unreached nodes, regions, clients, or services alongside current measures such as isolating them from serving paths or blocking sensitive actions per design.

Do not treat a node with zero traffic as revoked. Do not treat a generic `200` health check as having loaded the new generation. Enforcement evidence must tie to state and authentication decisions at that exact point.

If the revocation-check dependency is unreadable, behavior must follow defined policy. An always-allow fallback on cache miss can nullify the entire campaign. Conversely, a service outage turning every request into `503` does not prove revocation state is durable; re-verify once the dependency recovers.

## 10. Signing key incidents: rotating keys and distrusting old keys

Routine key rotation typically allows an overlap window so old tokens continue verifying. When a key is compromised, keeping an overlap window can perpetuate forged token usage. Response plans must distinguish the two situations.

Questions to resolve include:

- Did the adversary obtain key material, permission to call the signing service, or permission to modify issuer config?
- Which token types, issuers, audiences, and applications share the same key domain?
- Do verifiers pin keys, cache JWKS long-term, or use independent config copies?
- Do different aliases or `kid` values reference the same exposed key material?
- Were sessions, refresh grants, or new authentication methods already created from untrusted tokens?

`kid` is a key-selection hint in verification context, not independent proof of trust. If an exposed key is still accepted under another alias, blocking a single `kid` string may be insufficient.

Putting a new key into KMS does not automatically make all verifiers stop trusting the old key. Trust policies must be updated, caches handled, and each relevant point verified. Nodes unable to update by the deadline must be handled via the chosen containment mechanism.

Do not limit investigation by `iat` or subject inside forged tokens if those claims could be signed by the adversary. When signatures no longer establish trusted origin, use infrastructure evidence and trust-domain scope to determine measures.

After fixing the issuance source, verify that valid new tokens work and tokens signed by the removed source are no longer accepted. Long-lived privileges created before containment took effect still require separate review.

## 11. Refresh, recovery grants, and message queues

### 11.1. Blocking further privilege creation

An in-scope refresh family must be revoked so active descendants cannot create new privileges against policy. Blocking only an old already-rotated refresh token can leave the family's current token active.

Consider a refresh attempt running concurrently with a revocation decision. If the refresh serializes before the decision, the privileges it creates must belong to the subsequently handled set. If it serializes after the decision, it must use the new state or be rejected per policy. Do not allow privileges to be born in a gap between the two rules.

Similarly, a recovery token might already have been exchanged for a grant used to enroll new MFA or passkeys. The completion path must recognize the corresponding generation/revocation decision; blocking only the link-opening step does not protect the final step.

### 11.2. Emails or SMS already in queues

During revocation, many messages containing old links may still await delivery or retry. Consumers should check attempt/generation per design before sending to reduce further distribution of unusable links.

However, already-sent messages cannot be assumed gone merely because queue records were deleted. The security boundary must still sit at the verifier. If a worker already pulled the message before cancellation, the old link must still be rejected when the recipient opens it.

Do not purge a shared queue just to remove relevant messages. Handle via appropriate scope, attempt, and generation info; keep metadata needed for reconciliation without storing plaintext tokens in logs or incident tickets.

### 11.3. Separating incident notices from privilege re-issuance

A notice stating "old links are no longer valid" does not necessarily need to contain a new recovery link. Users can be directed to the official service address or a designed process, avoiding a wave of messages auto-creating new tokens before trust sources are restored.

Do not send tokens, backup codes, or passwords in support ticket contents. Notification and verification channels must be chosen based on remaining account trustworthiness, especially if current email or devices are also suspected of being controlled.

## 12. Verification: measuring blocked old privileges, valid new privileges, and out-of-scope impact

### 12.1. Three mandatory verification groups by scope

| Group | Verification example | Common mistake |
| --- | --- | --- |
| Old privileges in scope | Active recovery tokens, grants, and refresh tokens prior to decision | Picking already-expired tokens so rejection proves nothing about revocation |
| Privileges outside scope | Tokens of unaffected tenants/purposes | Revoking everything and reporting success because all old tokens died |
| Valid new privileges | New recovery after trust source restoration | Reopening with old tokens or skipping mandatory verification steps |

Use authorized synthetic accounts and tokens for probes that can produce side effects. For real exposed tokens, access and investigation require separate evidence procedures; do not arbitrarily replay them against password-change endpoints just to see if the system blocks them.

Before the revocation decision, prove the synthetic credential is valid per contract. Afterward, resend the exact old evidence using a client that does not auto-refresh or auto-relogin. Oracles must distinguish authentication failures from business authorization errors, network errors, and server errors.

For private resources, check both status and that no private markers/data are returned. For recovery, verify no credential mutations, no new grants, and no unexpected revision increments beyond valid actions.

### 12.2. Checking easily missed paths

The verification matrix should cover branches matching the architecture:

1. Opaque tokens revoked in store and at verifiers across multiple enforcement points.
2. JWTs still within natural lifetime after generation or trust policy changed.
3. Caches warmed before the revocation decision committed.
4. Refresh families, remember-me tokens, and recovery grants derived from old evidence.
5. Node restarts, temporarily offline nodes, and old events arriving after new events.
6. Issuance/consumption requests in flight at cutover time.
7. Browsers/tabs with forms already open; subsequent submits remain blocked by server.
8. Old WebSockets or streams if they fall within privilege-blocking scope.
9. Legitimate users starting new journeys without lowering required verification levels.

Testing a single gateway does not prove all resource servers enforce it. Sending multiple requests through a load balancer does not guarantee hitting every node. Authorized routing or serving-instance info is needed to reconcile coverage.

### 12.3. Control-plane and data-plane evidence

The control plane shows whether decisions, generations, or trust keys were updated. The data plane shows whether real requests are allowed or denied. Campaigns need evidence from both.

A sanitized record might look like:

```text
incidentRef=recovery-log-exposure-example
scopeRef=tenant-test-a-password-recovery
decisionVersion=13
target=verifier-test-instance-2
probeCredentialRef=synthetic-old-generation-token
observedDecision=revoked
credentialMutation=false
phase=after-enforcement-deadline
```

Do not use bearer tokens, cookie values, OTPs, or recovery URLs as correlation IDs. A log stating "deny" while the response still contains private data must be treated as an issue, not confirmation of successful revocation.

## 13. Drill example: token exposure in a message batch

Suppose a test application discovers tenant A recovery tokens appearing in logs of a messaging adapter. Initial investigation shows signing keys and the issuer were not compromised. Figures and scopes below only illustrate decision-making.

### 13.1. Identifying and stopping the leak source

The response team confirms which adapter logged URLs, the affected data range, and where copies exist. Fixing the adapter, securing log stores, and preserving necessary evidence are handled per incident plan. Do not keep issuing over the path still leaking tokens.

The initial manifest targets one delivery cohort. However, existing generation only applies to all of tenant A's `PASSWORD_RECOVERY`, with no per-cohort generation. The team must choose between another supported cohort-blocking mechanism and expanding scope to all pending tokens of that purpose for tenant A.

If choosing the broader scope, document this impact in the manifest with justification. Do not claim tenant/purpose generation revoked only a small cohort when the architecture lacks that granularity.

### 13.2. Committing and enforcing the decision

The decision incrementing generation from 12 to 13 is stored with an idempotency key and incident metadata. In-scope verifiers begin applying the new generation per system mechanism. The issuer does not reopen until the leak source is fixed and the new authorization flow uses the right state.

A verifier not updated by the deadline is marked `PARTIAL` and handled via containment per plan. Do not cite a majority of nodes passing as justification to mark the whole scope `ENFORCED`.

Batch cleanup continues processing pending tokens, derived grants, and queued messages. If a worker dies after commit, the next worker resumes using the old receipt and checkpoint; generation is not incremented to 14 just from retries.

### 13.3. Checking consequences that already occurred

Some tokens in the cohort may have been used before revocation. Investigators trace attempts and audit events to identify which credentials, sessions, or authentication methods changed, rather than looking only at pending token lists.

If adversary privileges were added to an account, recovery needs an owner verification process and authorized handling of those privileges. Do not automatically restore all old recovery addresses, since an old address might have been abandoned due to loss or compromise.

### 13.4. Reopening legitimate flows

After verifying old tokens are rejected at required points, out-of-scope tokens still work, and the leak source is fixed, the system opens new recovery journeys using generation 13. Users receive appropriate guidance to restart.

Reopening does not decrement generation back to 12. If legitimate users were impacted, they receive new tokens or evidence via a safe process; exposed tokens are never restored just to reduce support ticket counts.

## 14. Restoring access without weakening verification

Mass revocation can log out many users or force them to redo recovery. Prepare clear notices explaining what no longer works, how to access official services, and how to report unauthorized activity.

Restoring service does not mean every user's account has been re-verified. Users still need evidence appropriate for lost passwords, lost MFA, or lost passkeys. A self-reported ticket with an email should not become a path bypassing all controls just because support volume is high.

If an authenticator is compromised, handle its binding separately from sessions and tokens. [NIST SP 800-63B, Loss, Theft, Damage, and Compromise](https://pages.nist.gov/800-63-4/sp800-63b.html#loss-theft-damage-and-compromise) addresses handling compromised authenticators. This reminds us that cutting sessions does not substitute for preventing re-authentication via a method no longer trusted.

Changes such as adding new MFA/passkeys or altering recovery channels need notifications via still-trusted channels per design. If the current channel is suspected controlled, do not treat sending a new link to that same channel as restoring account ownership.

Monitor login load, email/SMS volume, recovery completion rates, and support capacity after reopening. Rate limits and anti-abuse controls must remain effective; relaxing controls to clear a surge can create a new takeover path.

## 15. Completion gates and what must never be rolled back

A revocation wave can be closed when evidence meets defined criteria for the scope, for example:

- All decisions in the manifest are committed with no unreconciled portions remaining.
- Mandatory enforcement points have applied the required version or been appropriately isolated.
- Probes prove old tokens/grants are blocked and old privilege-regeneration paths no longer function.
- Out-of-scope checks find no unintended invalidations.
- New journeys operate using trusted issuance sources and evidence.
- Cleanup, retries, and notifications are tracked with clear owners for incomplete portions.
- Incident evidence is not further exposed through logs, tickets, or response artifacts.

Do not equate batch completion counts with enforcement coverage. If an independent resource server still accepts old tokens, reports must reflect that gap even if database cleanup reached 100%.

Keep generations and revocation decisions monotonically increasing. Application code rollbacks or backup restores must never revert trust policies, epochs, or denylists to states permitting old privileges. Data recovery plans must know how to re-apply security decisions newer than the snapshot.

Revocation markers need to be retained long enough for the lifecycle of tokens that could still be accepted, including clock tolerance and related caches. If keys were compromised, do not assume waiting out observed `exp` claims suffices, since the adversary might have minted tokens with arbitrary time claims. Distrusting the key is an independent part of containment.

Post-incident, examine why tokens reached logs, why cohorts were hard to determine, or which enforcement points lacked revocation capability. Improvements may include grant lineage metadata, per-purpose generation mechanisms, verifiable manifests, and cache/race drills; choose based on identified root causes.

## 16. Applied exercise

Design a drill for a test application having recovery tokens, recovery grants, sessions, and refresh tokens. Create at least two tenants and two purposes to verify scope.

Perform the following parts:

1. Write a manifest for a recovery token exposure incident, distinguishing direct objects from derived privileges.
2. Select a revocation mechanism and state its limitations when cohort generation is absent.
3. Establish a baseline using valid synthetic credentials inside and outside scope.
4. Implement an idempotent decision, then simulate worker death after commit before acknowledgment.
5. Re-run the same decision and verify generation does not increment unintentionally.
6. Warm caches before the event and verify enforcement at designated verification points.
7. Place a refresh or token-to-grant exchange on both sides of the cutover point using a barrier.
8. Restart a verifier and confirm old privileges do not revive.
9. Open a new journey and confirm appropriate evidence is still required for the recovery branch.
10. Change the assumption to a signing key incident and explain why the old epoch plan is insufficient.

Each part requires initial state, actions, deadlines if any, evidence sources, and coverage limitations. Do not mark an unobserved node as passing; do not replay real exposed credentials against sensitive operations just to produce test results.

Completion criteria are that the plan proves old privileges are cut within the right scope, no path regenerates privileges from revoked evidence, and legitimate users can receive new privileges after trust sources are restored.
