# Blue-Green Deployment for Account Recovery Flows

In the **Deployment Operations** chapter, “Blue green recovery deployment” is the practice of releasing a new version of the account recovery flow using two parallel application environments: **blue** actively serving traffic and **green** staged to replace it. Traffic shifts to green once deployment gates pass, while blue is retained for a period to support incident response.

For `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the goal goes beyond keeping endpoints alive during deployment. The system must continue recovering accounts safely when users lose their password, MFA, passkey, or authentication device. A challenge issued before traffic cutover must still be handled accurately afterward; consumed tokens must never revive; recovery evidence must never grant broader authority; revoked sessions must never become valid again on rollback.

Blue-green separates staging a release from shifting traffic. It does not automatically solve data compatibility, policy synchronization, single-use token guarantees, or request races. Those properties must be explicitly engineered and enforced as prerequisites for cutover.

## 1. Two application colors, one authoritative security state

A common topology has two application pools sharing authoritative recovery state:

```text
                   Stable recovery domain
                              |
                       Traffic router
                       /             \
                  Blue                 Green
               version N            version N+1
                       \             /
                    Authoritative services
                  /           |            \
          Challenge store  Credential   Session/revocation
                  \           |            /
                 Policy, keys, quotas, and queues
```

The diagram illustrates logical relationships; not every component must live in a single database. The critical requirement is that blue and green must never hold two independent views of whether a challenge was used or a session was revoked.

If you clone the production database for green and let both colors process live recoveries on separate copies, the exact same token could be accepted once in each environment. Likewise, rolling back by restoring an old database snapshot can resurrect consumed tokens and credential states predating a user's password change.

If the architecture requires migrating the data layer as well, establish a separate write-ownership transfer and consistency plan: designate the authoritative writer, fence old writers from mutating state, migrate complete state, and verify before opening service. Switching application colors alone is not a data-migration plan.

### 1.1. Distinguishing application swaps from policy changes

Separate three activities whenever possible:

- Deploying new application code.
- Changing recovery policies and evidence requirements.
- Rotating keys, token formats, or data write permissions.

Changing all three simultaneously obscures root causes and narrows rollback options. When they must be combined, the release manifest must document dependencies, minimum permitted processing versions, and changes irreversible via traffic shifting.

### 1.2. Blue-green is not single-process exclusivity

During traffic cutover, older requests may still be executing in blue while new requests already arrive at green. Schedulers, consumers, and background jobs may also continue running in both colors. The design must tolerate that overlap rather than assuming “only one color ever sees a token”.

## 2. Why is recovery harder to deploy than a read-only API?

Recovery involves long-running transactions spanning minutes or days. A user receives an email before cutover and opens the link after cutover; an MFA-removal request awaiting review may traverse multiple releases.

Paths to account for include:

| Where it started | Where it continues | Condition that must be supported or controlled-rejected |
|---|---|---|
| Blue issues challenge | Green verifies | Green understands and enforces all old challenge constraints |
| Green issues challenge | Blue handles post-rollback | Blue supports new format/semantics, or is prevented from taking such requests |
| Blue starts review | Green approves | Decision remains bound to the right subject, action, and policy |
| Green changes password | Traffic shifts back to blue | New credential remains active; old state is never restored |
| One color consumes token | Other color receives retry | Must not execute twice; respond per idempotency contract |
| One color requests session revocation | Other color serves sign-in | Both respect the authoritative revocation state |

For passkeys, deployments must not lose registration challenges, account context, or permission to enroll a new credential. For MFA, an older version must never mistake password-reset evidence for permission to remove MFA. Compatibility must cover **authorization semantics**, not merely JSON parsing.

## 3. Establishing security invariants before choosing deployment tooling

A recovery blue-green plan should state explicitly what neither color may violate:

1. Each challenge grants authority only for its bound subject, tenant, and action.
2. No challenge completes successfully more than once due to color switching, retries, or lost responses.
3. Persisted expiration never extends automatically and attempt budgets never reset on version transitions.
4. Current policies and revocation decisions remain enforced at the completion boundary.
5. New credential states, new factors, and revoked sessions are never undone by traffic rollback.
6. Anti-abuse limits must never double merely because two application pools exist.
7. Recovery links always route users to trusted origins and never leak tokens into operational logs.
8. Dependency failures never become permission to skip verification.

Each invariant must tie to an enforcement mechanism. For example, “single-use token” requires an atomic state transition in the authoritative backend; an in-memory `if (!used)` check per node is insufficient.

## 4. Building a release manifest and compatibility matrix

Before opening green, know precisely what data it will encounter and what data blue might encounter after a rollback.

A release manifest might include:

```yaml
release:
  id: recovery-release-042
  blueArtifact: recovery-app-N
  greenArtifact: recovery-app-N-plus-1

  compatibility:
    challengeFormatsRead:
      - recovery-v1
    challengeFormatWrite: recovery-v1
    eventFormatsRead:
      - recovery-event-v1
    eventFormatWrite: recovery-event-v1
    requiresExpandedSchema: true
    minimumSecurityEpoch: 12

  routing:
    publicOrigin: https://accounts.example.invalid
    switchApiTraffic: true
    switchRecoveryCallbacks: true
    switchBackgroundOwnership: separately-controlled

  rollback:
    trafficRollbackAllowed: true
    blueMustReadGreenWrites: true
    databaseRestoreAllowed: false
```

This is an illustrative schema defined by the deployment system. The fields do not create guarantees by themselves; deployment controllers and operators must verify each condition. `databaseRestoreAllowed: false` reinforces that rolling back this release must never restore an old snapshot over live recovery state.

Minimum matrix to review:

| Component | Green reads blue-created state | Blue reads green-created state | Condition for direct rollback |
|---|---|---|---|
| Challenge | Understands format, purpose, expiry, and state | Does not drop new constraints | Bidirectional semantic compatibility |
| Credential | Reads required types and parameters | Verifies new credentials | Never creates credentials blue mishandles |
| Policy | Enforces mandatory conditions | Does not skip new conditions | Blue still meets minimum policy |
| Event | Consumers understand old events | Old consumers handle new events safely | Clear contract for retries and versioning |
| Session | Honors old revocations | Honors new revocations | Shares the same authoritative revocation source |
| Review | Reads evidence and decisions | Does not lower approval requirements | Compatible state model |

If any cell fails, never label the release broadly “rollback-safe”. Keep the old write format initially, split capability rollouts, or exclude blue from sensitive completions. When reverting to blue is unsafe, plans must specify rolling forward with a fix and temporarily restricting affected operations.

## 5. Evolving databases via expand–migrate–contract

Blue-green typically requires an overlap window where both old and new versions operate concurrently. Breaking schema changes are incompatible with this overlap.

An applicable sequence:

```text
EXPAND: add compatible structures
    → deploy application capable of reading both old and new state
    → MIGRATE: backfill data under control
    → confirm no old writers/readers remain needing support
    → CONTRACT: drop old structures in a separate release
```

For instance, suppose the system adds `authorization_scope` to recovery. Adding a nullable column alone does not guarantee safety. Answer: what authority do old challenges lacking this field represent? Can blue still insert challenges without a scope? Does green interpret a missing value as broader authority?

One transition pattern defines explicitly that the legacy format maps only to one narrow known action, rejects cases that cannot be safely inferred, and preserves compatible write formats during the rollback window. If old data cannot be interpreted without guessing privileges, require restarts for that challenge group under approved policy.

### 5.1. Migrations must not recreate lost authority

Backfills must preserve `consumedAt`, `revokedAt`, attempt counts, and expirations. Never turn unreadable values into `PENDING` and allow re-verification. Every state transition needs clear rules and verification of affected row counts.

Backfills can also contend with live requests. Use conditional updates to avoid overwriting newer state; throttle load, locks, and latency on the recovery backend. A migration that finishes cleanly yet overloads the rate-limiting backend can still trigger an authentication outage.

### 5.2. Contracting must wait for all consumers

API servers are not the only schema users. Slow consumers, support jobs, review tools, or blue instances kept warm for rollback may still depend on old fields. Drop structures only after confirming zero remaining consumers and formally closing the compatibility window.

## 6. Preserving token and challenge lifecycles across cutover

Recovery links should use a stable domain, such as:

```text
https://accounts.example.invalid/recovery/continue?token=<opaque-token>
```

Never embed blue or green hostnames into links sent to users. If an old link points directly to one color, retiring that color ties recovery to deployment lifecycles. With multiple origins or tenant domains, mappings must be verified and controlled at a trusted layer.

### 6.1. State must live outside each color's memory

A challenge may need to store attributes such as:

```text
challengeId, tokenDigest
subjectId, tenantId, purpose
formatVersion, policyRevisionAtIssue, securityEpochAtIssue
issuedAt, expiresAt, attemptCount, attemptBudget
evidenceState, reviewState
consumedAt, revokedAt, stateVersion
```

Persist server-determined `expiresAt` rather than recomputing it from the handling version's TTL. Swapping application builds must never grant extra time or extra attempts.

If an intermediate step requires cookies or pre-login sessions, both colors must understand the format, protection mechanisms, and policies of that state during the compatibility window. Sticky routing improves UX but never replaces shared state design or cross-version readability.

### 6.2. Token verification paths must not trust arbitrary keys

For signed or MACed tokens, green must verify still-valid artifacts against the permitted key set. Key selectors inside tokens must map only into a trusted server keyring; never let tokens specify an arbitrary URL or secret path.

Do not force key rotation merely because colors changed. Decoupling key lifecycles from process lifecycles keeps control over outstanding artifacts. If a key is simultaneously revoked due to an incident, acceptance of old artifacts must obey the revocation decision—even if blue previously accepted them.

For opaque tokens backed by server state, do not assume signing keys exist. Green must share the designed lookup and digest-verification mechanism. Either way, parsing a token never replaces verifying single-use state, purpose, tenant, and completion authorization.

### 6.3. The completion point must share a single arbiter

Both colors can receive the same token nearly simultaneously. Both could read unused state if they perform check-then-update separately.

The business operation needs an atomic boundary or durable state machine ensuring only one caller wins completion authority. The pseudocode SQL below illustrates claiming a state transition only; it is not the entire credential-change transaction:

```sql
UPDATE recovery_challenge
SET state = 'COMPLETING',
    state_version = state_version + 1,
    completion_operation_id = :operation_id
WHERE challenge_id = :challenge_id
  AND state = 'VERIFIED'
  AND state_version = :expected_version
  AND expires_at > :server_now
  AND revoked_at IS NULL;
```

Unless exactly one row is updated, the request must not proceed with credential changes as if it won. Evidence verification, current authorization, and revocation must still be checked at the appropriate authorization boundary; this SQL snippet does not include all of those conditions.

If challenges and credentials live in a suitable single transaction, tie the state transition directly to the credential change. If calling an external service is required, use an intermediate state, a durable operation ID, continuation or reconciliation mechanisms, and idempotency at the executor. Marking a token consumed before calling a non-resumable external service can strand users; calling the service first and marking afterward can allow duplicate effects.

A timeout does not prove the transaction failed. Retried requests must inspect the prior operation or authoritative state rather than re-granting authority simply because no response arrived.

## 7. Credentials, MFA, passkeys, and sessions must preserve semantics

Changing a password, removing MFA, and allowing new passkey enrollment are distinct actions. Blue and green must agree on which authority was granted and which postconditions are mandatory before declaring completion.

### 7.1. Never silently shift privilege models during a rollback window

Suppose green mints a grant meaning “allowed only to re-enroll a passkey”, while blue interprets that same field as “fully verified account”. Even though both versions parse the data cleanly, a rollback escalates privileges. That is a security compatibility failure.

With new grant formats, verify old versions interpret them accurately or ensure old versions never process that grant type. Unrecognized states must be rejected under control; never fall back to defaults that widen authority.

### 7.2. Revocation state must not live solely in one color's cache

An architecture may track an `authVersion` or per-account revocation watermark. Post-recovery, the authoritative watermark advances and authentication paths enforce matching rules. Blue and green must read or validate this state under the chosen latency and consistency contract.

Incrementing a number in the database does not instantly invalidate self-contained access tokens. If gateways or auth services do not check that watermark, tokens can remain accepted under the current design. Release plans must specify where revocation is enforced, tolerated lag windows, and behavior when the revocation backend is unavailable.

Never mark recovery complete with a promise that “old sessions were revoked” if the system only enqueued an event. If asynchronous processing is unavoidable, reflect unfulfilled postconditions accurately in state and access control; govern when users may sign in or alter subsequent factors.

### 7.3. Never carry recovery authority into normal sessions accidentally

If the system uses scoped recovery sessions, cookies and session records must explicitly represent purpose, lifetime, and completed steps. When green receives blue's cookie or vice versa, a recovery session must never be interpreted as a full authenticated session.

If the flow requires re-authentication after recovery, both colors must enforce it. An older build that auto-logs users in after password reset can break the new policy even when the credential change itself succeeded.

## 8. Anti-abuse limits must operate across both colors

Doubling instance counts must never double code-guessing or link-issuance budgets. Account, challenge, and related limits must rely on shared state or an enforcement service with suitable consistency.

For example, if each color allows five attempts per challenge via local counters, an attacker gains extra attempts by shifting routes. Identical threshold configs in two colors do not equal one shared budget.

Verify:

- Are subject normalization and limiter key construction compatible across versions?
- Are tenant and purpose properly scoped into keys?
- Are counters recreated under a new namespace after release?
- Does blue accidentally reset attempt counts written by green?
- When the limiter backend fails, do both colors apply matching appropriate restrictions?

Per-instance limits can protect local load, but should never be the sole safeguard for account-wide attempt budgets. Also guard against malicious requests easily locking out a victim's entire recovery capability; mitigations must weigh both takeover and denial-of-service risks.

If changing limiter algorithms or namespaces, plan state migration or dual enforcement during transition. Never assume fresh empty counters are harmless.

## 9. Consumers, schedulers, and notifications also have deployment colors

Load-balancer cutover typically shifts only HTTP paths. It does not stop schedulers in blue or swap queue-reading consumers. Starting green with all jobs enabled can leave both colors running periodic tasks or handling redelivered events concurrently.

### 9.1. Distinguishing job-run authority from deduplicated side effects

Leader election or leases determine who schedules work, yet do not guarantee a displaced consumer instantly halts in-flight side effects. When stale writers must be blocked, use fencing: issue monotonically increasing generation tokens and require storage targets to reject stale tokens. Fencing works only if the backend actually validates that token or generation.

Even with scheduler coordination, critical side effects still need durable idempotency. Queues can redeliver messages after timeouts; processes can crash after calling a provider but before acking.

### 9.2. Using operation IDs for business side effects

A notification or revocation task can carry identifiers like:

```json
{
  "eventId": "evt-1042",
  "eventVersion": "recovery-event-v1",
  "operationId": "recovery-op-8421",
  "challengeId": "challenge-7319",
  "eventType": "RECOVERY_COMPLETION_NOTIFICATION_REQUESTED",
  "policyRevision": 184
}
```

This is a metadata example containing no tokens or identity evidence. Real payloads require appropriate access control and data governance. `operationId` must bind to the authorized side effect rather than generating a fresh request ID on every retry.

Consumers should inspect required state, confirm the action remains permitted, and handle duplicate deliveries. If the provider supports idempotency, map stable identifiers per provider contract. If not, design to minimize and handle duplicates rather than claiming exactly-once delivery merely because an application flag was set.

### 9.3. Outboxes do not replace consumer idempotency

Transactional outboxes can record business changes and event intents atomically where supported. Relays can still redeliver messages. Consumers and downstream services must remain idempotent, especially for session revocation, credential replacement, and factor-enrollment grants.

Email delivery retries must never re-issue a new challenge per attempt. For pre-cutover events arriving afterward, consumers must never ignore active revocation orders simply because the event was emitted under an earlier revision.

## 10. Green readiness must reflect recovery serving capability

A process returning HTTP 200 on `/health` does not prove it can serve recovery. Distinguish:

| Check type | Purpose | Example |
|---|---|---|
| Liveness | Process retains basic execution health | Event loop or core components are not wedged |
| Readiness | Should it receive a specific traffic class? | Correct policy, schema, and required permissions |
| Functional check | Do live flows honor contracts? | Tokens issued by blue are handled accurately by green |
| Cutover gate | Is the entire system ready to flip colors? | APIs, workers, routing, and rollback readiness all pass |

Avoid turning transient provider errors into liveness failures that cause endless process restarts. Define which dependencies affect readiness for which operations, which operations may defer, and which must be blocked.

### 10.1. Green must be staged without unintended write authority

During pre-cutover checks, constrain scheduler and consumer authority per plan. Clarify which probes are read-only and which mutate data. A readiness probe must never send real recovery links or rotate passwords on every poll.

If test accounts run in production, scope them tightly with proper state cleanup. Test data must never target real user accounts. Never copy production secrets or personal verification evidence to secondary environments merely for realistic tests.

### 10.2. Health endpoints are not places to expose secrets

You may expose policy revision status, artifact IDs, and service readiness, but never tokens, full keyrings, provider credentials, or sensitive configs. Detailed operational views belong behind separate authorization; routing probes need only minimal status.

## 11. Gate-by-gate cutover procedure

A runbook may follow the steps below. State-changing steps require explicit human or automated ownership alongside pre-defined stop criteria.

### Step 1 — Define scope and compatibility window

Lock artifacts, required policies, challenge/event formats, schemas, and dependencies. Determine whether blue may process green-created data during the rollback window. List changes irreversible via traffic shifting.

### Step 2 — Prepare infrastructure and compatible schemas

Run required expand migrations and verify blue keeps operating cleanly. Stage green with least-privilege permissions, environment-accurate configs, and valid secret references. Do not enable all background jobs by default.

### Step 3 — Cross-version verification

Verify blue-to-green challenge handoffs, cross-color retries, revocation policies, quotas, and review states. Verify green-to-blue if direct rollback is claimed. Evidence must verify authorization semantics, not merely HTTP success codes.

### Step 4 — Prepare routing and background ownership

Map all entry points: challenge-issuance APIs, continuation pages, completion endpoints, provider callbacks, review tools, and internal call paths. Shifting one route while missing completion endpoints can split a request across incompatible versions.

Transfer or overlap consumer/scheduler authority through verified mechanisms. Never assume load-balancer rules handle this layer.

### Step 5 — Shift traffic

Activate routes using the chosen deployment mechanism and verify which color actually serves requests. Blue-green may include a bounded validation step before full cutover, yet any split traffic requires both versions to interoperate safely on live business paths.

Never infer complete traffic cutover from DNS edits alone. Caches, resolvers, long-lived connections, and internal calls can hold old paths. Define real traffic checkpoints and prove which backends still receive requests.

### Step 6 — Drain blue

Stop sending new traffic per plan while allowing in-flight requests to finish or safely resume under contract. Monitor transactions, consumers, leases, callbacks, and long-lived connections. Ensure retries landing on green never duplicate effects committed on blue.

### Step 7 — Post-cutover verification

Inspect business outcomes, per-version errors, verification latency, revocation execution, and notification lag. Confirm no old node continues issuing authority against policy or writing disallowed schemas.

### Step 8 — Close rollback window and decommission old version

Shut down blue only after meeting observability criteria, clearing in-flight requests, and finalizing compatibility decisions. Schema contractions or enabling new write formats can follow in a later step once returning to blue is no longer expected.

## 12. Draining does not mean waiting for every link to expire

Distinguish **in-flight process requests** from **user-pending recoveries**.

In-flight requests need time to finish transactions or reach durable resumable state. An unread link sitting in an inbox should not force blue processes to stay alive for the entire TTL when green supports that state and format.

Conversely, waiting a single HTTP timeout and killing blue is unsafe if background jobs hold RAM state or provider callbacks target blue's hostname directly.

Drain completion criteria should check:

- Blue receives no new requests outside intentionally retained paths.
- Zero critical transactions remain in an unknown state without reconciliation.
- Background jobs finished, handed off cleanly, or run under explicit planned authority.
- Old writer or scheduler authority is revoked and enforced by the backend where fencing exists.
- Callbacks and public links do not depend on blue hosts about to terminate.
- Temporary continuation state lives where active versions can read it.

How long to keep blue warm for rollback observation is an operational decision separate from draining. Size the window based on risk, traffic shape, and compatibility proof; never apply one magic number as if all recovery flows share the same lifecycle.

## 13. Rollback after security-relevant state changes

Traffic rollback redirects future requests to another version. It does not undo valid actions that already occurred.

Consider this timeline:

```text
10:00  Blue issues challenge C under a valid policy.
10:05  Traffic shifts to green.
10:06  Green uses C to complete a password reset via operation O.
10:06  New credential is written; postconditions execute as designed.
10:07  UI bug discovered in green; traffic shifts back to blue.
10:08  User or attacker replays C.
```

Blue must observe C is consumed or owned by operation O and refuse a second reset. It must also authenticate against the new credential and honor revoked session states. Restoring the 10:00 database to “match blue” would shatter these guarantees.

### 13.1. Conditions for direct rollback

Shift traffic back to blue only with evidence that:

1. Blue still satisfies active minimum policies and security watermarks.
2. Blue reads and accurately handles every state green wrote that it may encounter.
3. No schema or credential-format changes exist that blue misinterprets.
4. Sessions, quotas, and token usage states still consult the authoritative source.
5. Workers, callbacks, and routing have matching shift plans.

If any condition fails, keep safe paths open for available operations, restrict impacted operations, and ship an appropriate forward fix. Returning to a build ignorant of new security requirements is never a safe rollback merely because that build once ran stably.

### 13.2. Do not confuse operational rollback with compromise containment

If green is suspected compromised, remediation may require revoking affected secrets, artifacts, epochs, or challenges alongside impact investigation. Shifting traffic back to blue does not erase access an attacker already obtained.

If a key or channel was revoked, blue must obey the new decision. Never restore old configs to make it work again. Policy rollback requires a new revision keeping mandatory constraints intact.

## 14. Testing races introduced by cutover

Test suites should target cross-version and cross-state boundaries rather than running happy paths solely against green.

| Scenario | What must be proven |
|---|---|
| Blue issues, green verifies | Preserves expiry, purpose, tenant, and evidence |
| Green issues, rollback to blue | Handled cleanly or routed/rejected per published contract |
| Both colors receive same token concurrently | Only one operation wins completion authority |
| Commit succeeds, response lost | Retry performs no duplicate credential changes |
| Token expires right at color switch | Never revived by differing TTLs or clocks |
| Revision changes with budget nearly spent | No extra attempts granted outside migration policy |
| Epoch revoked mid-request | Cannot complete under newly revoked authority |
| Event redelivered after consumer switch | Does not re-issue challenges or duplicate grants |
| Session revoked right before rollback | Old session remains rejected per revocation contract |
| Blue retains stale connection or route | Cannot keep enforcing banned policies |
| Green loses limiter connectivity | Dependency failure never becomes unlimited attempts |
| Review spans multiple versions | Evidence is preserved and approval checks are not dropped |

Testing timestamps with controllable clocks in test environments reproduces boundary expirations. In production, define time-source contracts and clock-skew bounds; never trust client clocks to govern token validity.

### 14.1. Shadow traffic must never replay side effects

Never mirror live recovery completion requests to a green environment wired to real state solely to compare responses. Shadow requests could consume tokens, alter credentials, or send notifications.

To compare decisions, use synthetic data or an explicitly designed read-only evaluation mode with write permissions restricted at the right layer. Never capture real tokens or identity evidence into traffic-replay stores just for debugging convenience. An application-level `dryRun` flag is insufficient if a branch still calls external providers or writes via third-party libraries.

## 15. Observing cutover without leaking secrets

Observability sliced by color, artifact, and business stage separates rollout bugs from traffic shifts. Useful metrics include:

- Challenge issuance rates and provider errors.
- Verification success, expiration, budget-exhaustion, and revocation rates.
- Completion latency and operations stuck in intermediate states too long.
- Completion-claim conflicts and retries recognized as the same operation.
- Event lag, session revocation execution, and unreconciled failures.
- Active policy revisions, nodes below minimum policy, and remaining tasks in blue.

An aggregate error code like `RECOVERY_CHALLENGE_REJECTED` should be classified internally enough to investigate, while external user responses align with anti-enumeration goals and hide factor details.

Logs may record access-controlled internal challenge IDs or operation IDs alongside deployment version. Never log tokens, OTPs, recovery codes, full URLs containing tokens, credentials, or identity-evidence payloads. Reverse proxies and tracing pipelines must also strip or redact sensitive query parameters.

Rollout pause thresholds must derive from system baselines and risk. A low overall error rate can still hide a severe bug in a rarely used MFA-removal flow. Observe by critical action while avoiding unbounded user ID or tenant ID labels that cause metric cardinality explosions.

## 16. Mistakes that turn blue-green into a security downgrade path

### Swapping only the load balancer and calling deployment done

APIs may run green while consumers, schedulers, review tools, and callbacks still hit blue. Map every entry point and execution authority per side effect.

### Using separate databases and syncing later

For single-use token and credential state, “syncing later” allows both sides to grant authority from the same evidence. Enforce a single authority and proper writer handoff or consistency protocol rather than background replication.

### Keeping blue alive while letting it skip new requirements

A build kept warm for rollback must still satisfy current policy. Being able to parse data does not permit ignoring unrecognized purposes, reviews, or epochs.

### Changing TTL, token formats, and schemas together without a matrix

When failures occur, nobody knows which artifacts remain readable or which builds may process them. Split changes or document bidirectional compatibility before cutover.

### Resetting counters and caches for a clean slate on color switch

Fresh counters expand attack budgets; improperly cleared revocation caches can let old sessions back in. Distinguish safely rebuildable caches from authoritative security state.

### Rolling back via database snapshots

Old snapshots omit recently consumed tokens, new credentials, and post-snapshot revocations. Data restoration is an incident recovery procedure with strict business and security controls, not a routine tool for switching application colors.

## 17. Self-check questions

1. If a link was issued by blue before cutover and opened after blue shut down, which component continues handling it and where does it fetch state?
2. What evidence proves blue can accurately handle data written by green after a rollback?
3. Which mechanism arbitrates when two requests in different colors submit the same token concurrently?
4. If a user successfully changed their password in green but lost the response, what state will a retry hitting blue observe?
5. Are attempt-limit counters, session revocations, and epochs preserved across versions?
6. Who runs schedulers and consumers in each phase; what stops an old worker from acting after losing authority?
7. Do any routes, cookies, callbacks, or in-memory states bind recovery to a single color?
8. When blue no longer meets minimum policy, how will the runbook handle an incident in green?

Blue-green deployment for recovery succeeds when traffic can move between versions while granted privileges, revoked privileges, and per-recovery states stay intact. Rollback capability has value only when the target version continues enforcing every active security requirement.
