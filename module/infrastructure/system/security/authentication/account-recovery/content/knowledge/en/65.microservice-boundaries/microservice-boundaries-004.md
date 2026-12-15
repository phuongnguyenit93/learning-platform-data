# Risk service responsibility — Responsibility of the risk evaluation service

## 1. Where does the risk service stand in account recovery?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, account recovery aims to bring the legitimate account owner back into the system when they lose a password, MFA, passkey, or authentication device. This flow must accommodate unusual circumstances of valid users while limiting an attacker's ability to abuse recovery paths to take over accounts.

The risk service analyzes relevant signals and produces an evaluation for **a specific recovery action in a specific context**. For example: does a password reset request from a new device require additional evidence; does replacing MFA shortly after a recovery email change require review; or does the current request show sufficient abuse indicators that it must be stopped?

The risk service does not answer the entire question "who is the account owner?" Nor does it directly reset passwords, issue single-use tokens, delete MFA, or revoke sessions. Those actions belong to distinct authoritative services and require verifying evidence, state, and execution permissions.

Two questions must be kept separate:

- **Which requirements has the evidence satisfied?** This is the result of checking recovery codes, authenticator verification, channel verification, or identity proofing workflows.
- **Given the current evidence and context, what additional conditions does this action require?** This is what the risk service can evaluate under risk policy.

A familiar device can reduce suspicion, but it does not replace a one-time code. Conversely, a new network address may increase suspicion, but it does not prove the user is an attacker.

## 2. Responsibility boundaries across services

Naming services is not enough to establish boundaries. It must be specified who owns which data, who has authority to conclude what, and who may modify account state.

| Component | Primary responsibility | Should not decide on its own |
| --- | --- | --- |
| Recovery service | Coordinate the recovery transaction, select valid steps, combine results, and control progress | Treat a low risk score as identity evidence |
| Risk service | Normalize signals, evaluate action-specific risk, recommend or decide conditions per policy contract | Verify user secrets in place of verification services; directly mutate credentials |
| Verification service or component | Check codes, links, authenticators, or assigned evidence; return results with trusted provenance | Expand permission from one piece of evidence to every recovery action |
| Identity proofing or review workflow | Evaluate identity evidence per process and record review outcomes | Assume any document automatically links to a pseudonymous account |
| Credential service | Own passwords, MFA, passkeys, and authorized credential mutations | Bypass execution authorization because the call comes from an internal service |
| Session service | Enforce session lifecycle, refresh tokens, security versions, or corresponding revocation mechanisms | Infer that every recovery request requires revoking all sessions |
| Notification service | Send notifications or challenges per authorized commands, controlling templates and channels | Allow sending to a new channel to self-prove account ownership |

The risk service may own evaluation records, policy versions, and feature data used for computation. That does not make it the authoritative owner of account records, authenticators, or sessions.

For example, the fact that "the recovery email changed a few minutes ago" should originate from the service owning contact channels. The risk service consumes the corresponding event or API rather than modifying email tables itself for scoring convenience.

## 3. Scoring and policy decisions are two separate responsibilities

A model may output a score of `0.82`, yet that number alone does not say what to do. Scores may represent probabilities, rankings, or an internal scale; their meaning depends on the model and calibration.

Meanwhile, a policy decision must state clearly whether the system should allow proceeding, require additional evidence, route to review, or stop the transaction. The exact same assessment can lead to different requirements for resetting a password versus replacing all MFA.

Two common ways of drawing this boundary exist:

1. The risk service provides only assessments and signals. Another policy component maps the result to recovery requirements.
2. The risk service houses both the assessment and adaptive policy, returning business-meaningful conditions to the Recovery service.

Both approaches work if the contract is explicit. Trouble arises when the risk service thinks it is merely advisory, while the Recovery service treats the result as authoritative permission to reset the account.

In this lesson, assume the risk service returns a **conditional decision under risk policy**. The Recovery service enforces that decision within the recovery flow alongside mandatory account conditions and evidence.

A conceptual relationship can be written as:

```text
Permitted to apply change =
    evidence satisfies baseline requirements
    AND additional requirements from risk policy are satisfied
    AND recovery authorization matches exact account and action
    AND authorization is unused and unexpired
    AND account state still allows the change
```

This relationship is not an additive scoring formula. Never use a favorable risk score to compensate for missing evidence or an expired token.

## 4. Inputs the risk service needs to understand

### 4.1. Context of the action

An evaluation request must bind to an action such as `START_RECOVERY`, `VERIFY_RECOVERY_EVIDENCE`, `RESET_PASSWORD`, or `REPLACE_MFA`. These names only illustrate an internal contract, not mandatory API names.

The risk service also needs to know the transaction phase, account type, sensitivity level, and verified evidence context. A single generic outcome should not be applied to every action merely because they share the same `accountId`.

Resetting a password while the user still holds a strong authenticator differs from replacing MFA when they have no remaining factor. An instructor account with classroom administration privileges may also need stricter conditions than an account restricted to reading public content.

### 4.2. Signals and trusted sources

| Signal group | Examples | What needs to be controlled |
| --- | --- | --- |
| Recovery history | Recent request count, failed attempts, multiple channels requested consecutively | Changing methods or changing IPs must not erase linked history |
| Account state | Recent email change, recent MFA change, compromise reports | Must know authoritative source and data freshness |
| Device and session | Familiar device signals, session age, revocation events | Cookies or device fingerprints can be stolen or spoofed |
| Network and inferred location | Unusual access origin, networks with high abuse volume | VPNs, network switches, or travel can be legitimate behavior |
| Verified evidence | Evidence type, verification timestamp, proven scope | Received from a trusted verification component, never self-asserted from the browser |
| Abuse correlation | One source targeting many accounts, many sources targeting one account | Must be scoped by purpose, access permissions, and tenant boundaries |

The browser may report timezone, device type, or passkey support. That data can be useful, yet it should not be treated as immutable truth. Client-sent values like `mfaVerified=true`, `trustedDevice=true`, or `riskScore=0` must be ignored or verified via server-side sources.

The risk service typically only needs to know which policy an evidence item passed. It does not need live OTPs, plaintext backup codes, passwords, private keys, or document images just to compute a score.

### 4.3. Missing data does not mean a benign signal

A signal may be absent due to a new device, user tracking restrictions, an upstream data failure, or unsynchronized events. The system should distinguish:

- Observed value that is not suspicious.
- No data available yet to evaluate.
- Data exists but is too stale.
- Data source is currently unavailable.

If all missing cases are turned into a `0` score, the system can inadvertently reward attackers by dropping signals.

Conversely, a missing device fingerprint should not automatically mean fraud. Users blocking trackers, using new browsers, or relying on assistive technologies still need valid verification paths. Policy must represent uncertainty and choose handling accordingly.

## 5. Evaluation request contract

A clear contract binds the result to the subject, transaction, action, and evaluated state snapshot. The example below uses internal identifiers rather than real email addresses or phone numbers.

```json
{
  "requestId": "risk-req-81",
  "tenantId": "tenant-learning-a",
  "accountId": "account-482",
  "attemptId": "recovery-917",
  "phase": "BEFORE_CREDENTIAL_CHANGE",
  "action": "REPLACE_MFA",
  "accountSecurityVersion": 42,
  "recoveryStateVersion": 7,
  "verifiedEvidenceRef": "evidence-set-63",
  "proposedChangeDigest": "digest-of-bound-change-context",
  "contextRef": "server-context-24"
}
```

`verifiedEvidenceRef` must point to a trusted result, not an arbitrary user-created string. Depending on architecture, the risk service may inspect the reference via API or receive an integrity-protected summary from an authenticated origin.

`proposedChangeDigest` illustrates binding the evaluation to the proposed mutation. If an evaluation covered keeping the existing recovery email unchanged, it cannot be reused for a plan that both replaces MFA and transfers the email to someone else. An immutable state reference can serve instead of a digest if it achieves the same goal.

State versions are not decorative. They allow the enforcing component to detect that the account, evidence set, or transaction changed after evaluation. To be effective, the contract must specify who increments versions, when they increment, and where they are checked.

`requestId` supports correlation or idempotency by design. If used for idempotency, reusing the same ID with a different payload must be rejected or handled as a conflict; never return an old decision for new content.

## 6. Outcome contract: returning enforceable conditions

An illustrative result:

```json
{
  "assessmentId": "assessment-551",
  "requestId": "risk-req-81",
  "tenantId": "tenant-learning-a",
  "accountId": "account-482",
  "attemptId": "recovery-917",
  "action": "REPLACE_MFA",
  "accountSecurityVersion": 42,
  "recoveryStateVersion": 7,
  "outcome": "REQUIRE_ADDITIONAL_EVIDENCE",
  "requirementSetId": "mfa-replacement-enhanced-v3",
  "policyVersion": "recovery-policy-18",
  "modelVersion": "recovery-risk-6",
  "evaluatedAt": "2026-11-24T03:00:00Z",
  "validUntil": "2026-11-24T03:02:00Z",
  "inputCompleteness": "PARTIAL",
  "reasonCodes": ["NEW_DEVICE", "RECENT_RECOVERY_CHANNEL_CHANGE"]
}
```

The two-minute window here only illustrates assessment validity. Actual validity must match signal volatility, action impact, and pre-execution revalidation behavior.

An outcome set can be defined as follows:

| Outcome | Meaning in contract | Recovery service behavior |
| --- | --- | --- |
| `CONTINUE_UNDER_BASE_POLICY` | No extra risk conditions at evaluation time | Proceed to check baseline evidence and remaining execution preconditions |
| `REQUIRE_ADDITIONAL_EVIDENCE` | Must satisfy an identified set of additional requirements | Plan valid verification, collect results, and re-evaluate as needed |
| `REQUIRE_REVIEW` | Requires an authoritative review workflow | Hold the transaction in waiting state; do not grant credential change permission yet |
| `DENY_ATTEMPT` | Current transaction may not proceed per policy | Stop the transaction, record reasons, and offer permitted next paths |
| `UNDETERMINED` | Insufficient basis to conclude, e.g., critical data source missing | Apply defined fallback/degraded policy for that action |

`CONTINUE_UNDER_BASE_POLICY` is neither login permission nor MFA reset permission. `DENY_ATTEMPT` also does not automatically require permanently locking the account or revoking all sessions. If a decision needs broader impact than the current transaction, it must go through separate authority and workflows.

Do not return only an `approved: true` field. That hides what was approved, what conditions remain, and how long it remains valid.

### 6.1. Additional conditions must match practical availability

If the risk service demands re-authentication via the exact phone the user just reported lost, the Recovery service has no useful way to execute it. Both services must agree on requirement catalogs and acceptable fulfillment options under policy.

For example, a requirement set may allow another enrolled authenticator or a suitable review process. The Recovery service selects an available option within permitted bounds; it does not substitute a date-of-birth question just to make the flow succeed.

When no eligible option is available, the flow transitions to defined outcomes such as review, hold, or unrecoverable. User difficulty does not alter the quality of existing evidence.

### 6.2. Do not let outcomes become unintended capability secrets

An `assessmentId` used for lookup should not by itself suffice to invoke the password reset endpoint. If results cross multiple services, integrity must be protected, issuers authenticated, recipients checked, and usage scope bound.

Even when signed, the enforcing party must still check expiration, account, action, versions, and related state. A signature only helps prove the payload came from the signer and was not altered; it does not guarantee the data is fresh or unrevoked.

## 7. Evaluating risk at meaningful checkpoints

Calling the risk service on every button click is unnecessary. Calling it only once at the start and reusing that result over a multi-day process is also unwise.

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery service
    participant K as Risk service
    participant V as Verification component
    participant C as Credential service
    participant S as Session service
    U->>R: Start recovery
    R->>K: Evaluate start action
    K-->>R: Conditions for current transaction
    R->>V: Verify evidence per valid plan
    V-->>R: Result bound to account and transaction
    R->>K: Evaluate pre-change with updated state
    K-->>R: Conditional, versioned, and bounded decision
    R->>R: Check sufficient evidence, scope, and state
    R->>C: Request bound, single-use change
    C-->>R: Applied or state conflict
    R->>S: Enforce required session policy
    S-->>R: Session handling result
    R-->>U: Permitted status and next steps
```

The diagram depicts responsibilities and decision checkpoints; it does not assume sequential calls form a distributed transaction. If a credential change succeeds while session handling fails, intermediate states and recovery mechanisms are needed.

Moments often worth re-evaluating include: new evidence arrival, recovery method change, proposed action payload change, assessment expiration, compromise reports, or right before a sensitive mutation.

Depending on the action, the initial phase may focus on abuse prevention and protecting outbound delivery channels. The pre-change phase focuses on execution preconditions and current security posture. Initial evaluation does not replace necessary final evaluation.

## 8. Freshness, caching, and time-of-check to time-of-use flaws

### 8.1. An unexpired result can still be stale

Suppose the risk service permits proceeding at security version `42`. Before MFA is replaced, the account owner reports compromise and the system moves to version `43` with extra protective flags.

If the enforcer only checks `validUntil`, it may accept a decision belonging to the old state. Therefore, expiration must accompany version bindings, action types, and meaningful invalidation conditions.

The critical atomicity boundary lies at the point of change: expected state must be checked and recovery permission consumed alongside the credential mutation using an appropriate mechanism. Never hold a database lock while waiting on a long network call to the risk service.

One approach is obtaining the evaluation first, then executing a conditional operation against the account and transaction versions. If a version changed, halt the operation to reload state and re-evaluate. This protects against changes participating in the defined versioning mechanism.

### 8.2. Distinguishing synchronous data from event-updated data

A feature in the risk service may update via events more slowly than the source data. Checking only a version in the Recovery service database does not prove the risk service has read every signal source up to the same point in time.

For signals that must take effect immediately, the design must choose an explicit mechanism: read the authoritative source at the decision point, check protective flags directly at the enforcement point, or require the risk service to confirm processing up to the needed version. If freshness conditions are unmet, return an undetermined status or hold per policy.

Signals used solely as predictive supplements can tolerate bounded, observable lag. Never promise that every decision instantaneously reflects all data if the system actually operates under eventual consistency.

### 8.3. Caches must preserve decision scope

Caching solely by `accountId` mixes distinct transactions or actions. A cached result needs a key or fingerprint reflecting every context parameter that genuinely affects the evaluation, such as tenant, account, transaction, action, evidence set, state version, and policy version.

Cache TTL must not exceed the specified usage validity. When policies change or invalidating signals arrive, the system must purge caches or require re-evaluation per design.

Never serve a cached benign result merely because the risk service is failing. If a degraded fallback to prior results is desired, define upfront which cases qualify, maximum staleness, and which checks must still run.

## 9. Risk service failure: handling per action

Timeouts, network failures, and capacity exhaustion do not mean the requester is low risk. Failure paths must be part of the contract rather than mapped to `score=0` so the UI keeps moving.

| Scenario | Designable handling direction | What to avoid |
| --- | --- | --- |
| Reading public recovery instructions | Still serve general content and options | Forcing all public content to depend on evaluation service |
| Initiating a link delivery request | Apply rate limits and approved fallback policy; may delay sending | Sending without limits because score lookup failed |
| Completing MFA or recovery channel change | Wait for re-evaluation, route to review, or apply explicitly permitted static policy | Treating failure as permission to apply changes |
| Evaluation missing required source | Return undetermined outcome and internal reason code | Hiding missing data inside a seemingly complete decision |

A static fallback policy is only valid if product policy permits it and its own preconditions remain enforced. It must not bypass baseline evidence, action bindings, or attempt limits.

Setting appropriate timeouts, capping retries, and circuit-breaking sustained upstream failures prevents cascading overload. Retries must preserve semantics: an evaluation call can be re-run, whereas sending challenges, opening cases, or mutating credentials have side effects requiring idempotency control at the owning service.

Users should receive an understandable status such as "Unable to verify completion conditions right now. You may try again later or use support channels." There is no need to expose which internal service failed or which rule triggered.

## 10. Events, synchronization, and duplicate suppression

The risk service commonly consumes events like `RecoveryAttemptFailed`, `RecoveryChannelChanged`, `AuthenticatorRevoked`, or `AccountCompromiseReported`. These are illustrative names; real contracts must specify payloads, versions, and origins.

Relevant events may contain:

- Unique event ID and schema version.
- Tenant, subject, and transaction ID as needed.
- Action type, outcome, and occurrence timestamp.
- State version or ordering sequence within the subject's scope.
- Correlation references for tracing without copying secrets.

Do not assume a broker delivers once or always in exact order. Consumers must deduplicate by event ID, recognize stale events, and update state per defined rules. An old "account normal" event must not overwrite a newer protective state simply because it arrived later.

When events must align with source data mutations, emitters can use transactional outbox or an equivalent mechanism. Outbox prevents lost messages between commit and publish, yet does not make transmission and processing instantaneous.

Responses from the risk service can also arrive late: the transaction was already canceled while the evaluation result returns. The Recovery service must check current state before accepting the outcome. Never resurrect a terminated transaction merely because a continue decision just arrived.

## 11. Protecting internal communication and access control

A risk service inside an internal network still needs caller service authentication, authorization checks, and purpose-scoped data minimization. Depending on infrastructure, workload identities, authenticated channels, and service-specific credentials can be used.

An authenticated call from the Recovery service does not automatically allow querying every tenant or exporting entire account histories. Scope parameters must be checked against the caller's authority, especially in multi-tenant systems.

Key points to uphold:

- Evaluation endpoints are not directly exposed to browsers.
- Callers cannot assert that evidence is valid without verification authority.
- Detailed reason codes, scores, and internal thresholds go only to parties with a need to know.
- Evaluation records and logs do not store one-time tokens or login secrets.
- Policy adjustment permissions are separated from evaluation request permissions and carry an audit trail.

Data such as IPs, device histories, and behavioral correlations can be sensitive. Minimal collection, purpose specification, retention limits, and access controls prevent the risk service from becoming an unbounded tracking store.

If cross-tenant abuse detection exists, access permissions and shareable results must be explicitly designed. Do not disclose another tenant's identities or activity to a customer merely to explain why an access origin was rated high risk.

## 12. Observability, explainability, and post-incident feedback

A system can return decisions very quickly and still be wrong or block legitimate account owners from completing recovery. Operational monitoring must cover both decision quality and recoverability.

| Metric group | Examples | How to interpret |
| --- | --- | --- |
| Availability | Timeout rate, latency, count of undetermined decisions | Reflects service availability, not whether the model is good or bad |
| Data freshness | Event lag, missing-source rate, results rejected due to stale version | Indicates input reliability at enforcement time |
| Policy behavior | Rates of additional evidence requested, review routing, or denials | Must be compared by action type and policy version |
| Recovery outcomes | Completion rate, wait duration, stuck case count | Must account for methods actually available to users |
| Post-recovery security | Takeover reports, reversed decisions | May arrive late and require feedback source verification |

Reason codes should help staff understand decisions at an appropriate level, such as "recent recovery channel change" or "mandatory data source not yet updated." A single score is insufficient for case explanation or incident investigation.

Never assume every successful recovery is a "legitimate account owner" label. Successful attackers can also sign in normally. Feedback used to tune models or policies needs clear provenance and confidence levels to avoid poisoning training data.

When changing policies, manage versions, assess impact, and keep rollback paths. A new policy can run in observation mode to compare behavior before affecting users, while avoiding extra side effects like sending challenges or locking transactions during shadow runs.

## 13. Practical scenarios and decision partitioning

### 13.1. Account owner loses phone while traveling

Minh loses his phone containing his passkey and OTP app on a business trip. He initiates recovery from a new computer on a previously unseen network. Device and location signals both differ from prior history.

The risk service may require additional evidence or review. It should not conclude takeover solely because the context is unusual. The Recovery service identifies eligible methods Minh can still use, such as an issued backup code or another registered authenticator.

Verification results return from a trusted source. Before replacing the lost factor, the system evaluates the action and new state, enforces exact permission scope, and handles sessions per policy. The risk service does not directly enroll the new device for Minh.

### 13.2. Attacker holds a session cookie on a familiar device

Someone else steals an account's session cookie and requests an MFA replacement. Network or device signals may look familiar, so the risk score is not necessarily high.

If the system preserves baseline evidence requirements and scoped MFA change authorization, a favorable risk outcome is insufficient for the action. If the Recovery service looks only at the score and skips verification, the boundary between signals and authority has been breached.

### 13.3. Recovery channel changes mid-transaction

An initial evaluation is produced before the recovery email changes. Afterward, a security event increments the state version or sets a flag requiring extra checks.

The old result must be detected at enforcement time or invalidated per contract. If the risk service's data replica has not yet received the event, the enforcer must still check mandatory preconditions at the authoritative source as designed. A long token validity window cannot be treated as proof that circumstances have not changed.

### 13.4. Risk service unavailable right before MFA replacement

A user completes a verification step, but the pre-change evaluation times out. The Recovery service preserves the valid evidence within its window and moves to a waiting state or an approved fallback path.

It does not write `risk=LOW` to finish quickly, nor force the user to retry indefinitely. If waiting exceeds the validity of the evidence or assessment, the system must require repeating the corresponding step. The UI should state the next step and preserve whatever can validly be retained.

## 14. Testing responsibility boundaries

| Test scenario | Required guarantee |
| --- | --- |
| Risk returns continue, but baseline evidence is missing | Credentials are not modified |
| Browser sends `trustedDevice=true` or `mfaVerified=true` | Does not become trusted verification data |
| Result belongs to another account, tenant, or action | Enforcer rejects its use |
| Same idempotency key with different payload | Conflict detected; does not return stale decision as applicable |
| Result unexpired, but account version changed | Halts mutation and requires handling new state |
| Mandatory signal source delayed or missing data | Not mapped to low risk |
| Risk demands a method the user no longer has | Selects only permitted equivalent option or transitions state appropriately |
| Evaluation API times out | Enters degraded policy for the exact action |
| Two completion requests use the same recovery authorization | At most one change takes effect under consumption controls |
| Events arrive duplicated or out of order | No unbounded miscounting or overwriting new state with old state |
| Evaluation result arrives after transaction canceled | Does not reopen the transaction |
| Credential changed, but session handling fails | Has state and recovery mechanism; does not claim sessions revoked when unexecuted |

These tests should target contract boundaries and action enforcement points. Testing only a scoring function misses the most dangerous bugs: wrong subject usage, stale result reuse, bypassed evidence, and repeated mutations.

## 15. Practice exercise

Design an evaluation contract for two actions: password reset and MFA replacement after losing a phone. For each action, specify baseline evidence, signals used by the risk service, valid outcomes, and where each condition is enforced.

Next, describe three changes requiring re-evaluation: changing the recovery channel, detecting account compromise, and altering the intended action payload. Identify which version or data source detects each change, along with lag limits if events are used.

Finally, address the case where the risk service goes down right before the Credential service receives the command. The design must state which state the transaction pauses in, which data remains valid, which continuation paths the user has, and what ensures an infrastructure failure does not become an account takeover vector.
