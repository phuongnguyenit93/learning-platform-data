# Account Recovery Policy Version Rollout

## 1. Policy Versioning Is Part of Security Decisions

**Policy version rollout is the controlled process of putting a new set of recovery rules into use while explicitly handling in-flight requests running under old rules.** It is more than updating a config file or deploying a new server build.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, policy decides which evidence users who lost a password, MFA, passkey, or authentication device may use to regain account control. A small change can directly affect takeover resistance:

- Enabling or deprecating a recovery channel.
- Changing identity verification requirements or required evidence levels.
- Altering token lifetimes, attempt budgets, or resend rules.
- Adding waiting periods, manual approvals, or risk-based conditions.
- Changing the privilege scope granted after verification.
- Altering how sessions and remaining recovery grants are revoked upon completion.

For example, version R12 allowed using email OTP to reset MFA. R13 requires additional evidence for high-risk accounts. If a request was created under R12 yet completes after R13 takes effect, the backend must know which rules apply. The outcome must never depend on which instance happens to receive the request.

A good rollout protects three things simultaneously:

1. Does not open weak recovery paths outside approved intent.
2. Does not leave users who lost authentication factors stranded due to unclear version transitions.
3. Can explain why a request continued, required additional evidence, restarted, or was denied.

Version names and durations in this lesson are design examples. They do not represent a mandatory policy applicable to every product.

## 2. Separating Policy Versions from Software Versions

### 2.1. Three Version Types Have Distinct Roles

| Version Type | Question Answered | Illustrative Example |
| --- | --- | --- |
| Policy version | Which specific rule set decides the request? | `recovery-R13` |
| Evaluator build version | Does running code understand and enforce those rules accurately? | `recovery-service-build-B` |
| Data schema version | Which structure do records and messages use? | `recovery-request-schema-3` |

One build may support multiple policy versions during transitions. Conversely, the same policy name must not carry different contents across machines.

Do not edit the contents of R13 directly and keep calling it R13. When rules must change, create a new version or a supplementary decision with clear identity and history. Otherwise, logs stating “R13” will fail to reconstruct the decision.

### 2.2. Policy Artifacts Need Identity and Scope

A conceptual description may include:

```yaml
policy_id: recovery-R13
schema_version: 3
policy_digest: "<fingerprint-of-approved-content>"
scope:
  recovery_purpose: replace_mfa
  account_tier: high_risk
required_capabilities:
  - evaluate_registered_recovery_evidence
  - enforce_recovery_wait
  - issue_scoped_setup_grant
transition_rule: require_explicit_migration
```

This is an illustrative structure in the lesson, not a complete production schema. In real systems, a policy artifact also needs an accountable owner, changelog, approvals, test scope, activation criteria, and halt plan.

Content fingerprints detect when components hold differing contents under one identifier. They do not grant authority to publish policy: write permissions, distribution channels, and config sources still require control.

### 2.3. Do Not Infer Security Level from Version Numbers

R14 being newer than R13 does not mean R14 is stricter along every dimension. R14 may shorten a waiting period for one cohort while raising evidence requirements for another.

Therefore, expressions like `max(request.version, active.version)` do not express safety rules. Inspect actual conditions: which evidence is mandatory, which channels are prohibited, whether account state permits continuation, and which privileges may be granted.

## 3. Binding Policy to In-Flight Requests

### 3.1. Record the Decision Upfront

Upon creating a request, the server should store enough data to explain the selection:

```text
request_id
account_id
recovery_purpose
created_at
assigned_policy_id
assigned_policy_digest
assignment_rule_version
cohort_id
request_revision
expires_at
```

These fields are an illustrative model. Account identity and purpose must be determined authoritatively on the backend. Clients must never send `policy_id=R12` to pick an easier path.

If a public step has not yet identified the account, a separate intake policy may be needed to curb abuse and avoid information leakage. Once the principal is identified, selecting a policy authorized to grant recovery must follow server rules; do not inherit an arbitrary choice from an anonymous request.

### 3.2. An Assigned Version Is Not a License to Ignore New Safety Conditions

Binding a version to a request keeps interpretation stable. It does not force the system to keep accepting a channel just discovered to be unsafe.

Separate three condition groups:

| Group | Examples | How Used |
| --- | --- | --- |
| Rules bound to request | Step order, evidence types, setup scope | Used to interpret the running workflow per transition contract |
| Currently active mandatory conditions | Emergency-banned channel, revoked version, mandatory minimum floor | Must be evaluated when performing sensitive operations |
| Current account and privilege state | Account deleted, token consumed, factor revoked, security restrictions | Never replaced by a snapshot taken at request creation |

In this lesson, the second group is referred to as **currently active mandatory safety conditions**. It is a concrete set of meaningful conditions, not a single version number.

For instance, a request bound to R12 might continue under the old workflow during a routine transition. Yet if the account's email was just flagged untrusted for recovery, still carrying R12 does not make email codes valid again.

### 3.3. Four Ways to Handle In-Flight Requests

| Transition Decision | When Potentially Appropriate | What Must Be Clarified |
| --- | --- | --- |
| Continue under bound version | Change does not require immediately dropping old requests | Expiration, exception scope, and active conditions must still hold |
| Require supplemental evidence | Old evidence is partially usable yet insufficient | Which extra evidence, lifetime, and how current privileges are restricted |
| Controlled restart | Old state semantics cannot cleanly map | Revoke old tokens/grants and avoid granting unlimited retry budgets |
| Deny or revoke | Request privilege is invalid or no permitted path remains | Internal reason, appropriate message, and authorized support path |

Do not merely flip `assigned_policy_id` from R12 to R13 and treat all completed steps as meeting R13. Prove the old evidence carries the same meaning, freshness, bindings, and trust level required by the new rules.

If R13 adds a waiting period after verification completes, an old request lacking a reliable verification timestamp cannot be assumed to have “waited long enough” since `created_at`.

### 3.4. Do Not Unintentionally Extend Old Grants

Suppose old tokens had a shorter lifetime than the new policy. Activating the new policy must not automatically extend old tokens. If re-issuance is needed, it is a separate action with proper checks and budgets.

Similarly, switching versions must not reset guess counters, resurrect consumed tokens, or erase active waiting periods. Attackers should not gain extra attempts simply by recreating a request under another version.

## 4. Re-Checking at Grant Issuance and Completion

### 4.1. Evaluating Once at Request Creation Is Insufficient

A request can span multiple points in time:

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery Service
    participant P as Policy Source
    participant S as State Store
    U->>R: Create request
    R->>P: Select policy and transition rule
    R->>S: Store request bound to version
    U->>R: Submit evidence
    R->>P: Evaluate active mandatory conditions
    R->>S: Record result and narrow grant if allowed
    U->>R: Complete factor replacement
    R->>P: Re-check active conditions
    R->>S: Consume grant and update under control
```

Meanwhile, policy may change, accounts may be disabled, codes may be revoked, or another request may complete recovery.

Therefore, identify security-impacting decision points: issuing challenges, accepting evidence, issuing setup grants, and executing final changes. Not every UI screen needs identical full re-evaluation, yet no privilege-creating point may be skipped.

### 4.2. Setup Grants Must Carry Sufficient Bindings

A post-verification setup grant may reference:

- Exact account and recovery request.
- Exact operation, such as adding a new MFA factor only.
- Verification outcome and policy used for issuance.
- Lifetime, single-use flag, and revocation status.
- Request state version or security milestone to match against.
- Conditions that must be re-verified when the grant is used.

A valid signature and a `policy_id` field inside a token alone do not guarantee the grant remains usable after an emergency revocation decision. Usage points must enforce live-state awareness per design.

### 4.3. Avoiding Gaps Between Evaluation and State Write

Pseudocode illustrating coordination goals:

```text
completeRecovery(requestId, setupGrant):
    read authoritative request, evidence, and grant
    read bound policy and transition decision
    read active mandatory conditions along with their revisions
    read current account state and security milestones

    determine whether request continues, supplements, restarts, or is denied
    if not permitted:
        record required outcome and exit without modifying factors

    within conditional update scope:
        confirm request has not changed or completed
        confirm setupGrant is valid and unused
        confirm decision revisions remain eligible
        confirm account lifecycle conditions
        consume setupGrant and write permitted change
        record events for notification, revocation, and audit

    if conditions changed:
        re-evaluate under transition policy; do not skip checks
```

The conditional update scope here is a design requirement. One local database transaction does not automatically make separate policy stores, state stores, and services consistent. If an emergency block must take effect before any subsequent write, the system needs coordination or an authoritative checkpoint providing that guarantee.

When using caches, revocation messages, or periodic polling, document potential propagation lag. Do not claim instant blocking when enforcement points are still allowed to use stale data for a window.

Notifications and revocations in external systems need safe retry mechanisms with outcome tracking. Recording an event to do something does not mean external sessions have finished being revoked.

## 5. Preparing Compatibility Before Activation

### 5.1. Deploy Supporting Code First, Activate Rules Later

A commonly useful sequence:

1. Prepare data schemas and messages so components can read new states under a compatible contract.
2. Roll out evaluators supporting the new policy to relevant endpoints.
3. Verify ability to read, evaluate, and enforce obligations of the new version.
4. Activate policy for a selected small scope.
5. Retire old schema support only when no live requests or rollback paths depend on it.

Being able to “parse” a field does not mean “enforcing correctly.” A service that reads a waiting-period field yet ignores it is not ready to handle a policy requiring waiting periods.

### 5.2. Do Not Silently Downgrade to Old Versions

If an instance does not understand a mandatory security rule, it must not skip the rule or downgrade the request to R12 to proceed. Options include routing to a compatible evaluator, returning a controlled waiting state, or rejecting sensitive operations.

Inspect web APIs, mobile apps, support tools, background workers, and session-minting services. If one path still runs the old version, actors may seek out that path even after the primary UI has migrated.

Asynchronous messages should explicitly reference the request, revision, and version for interpretation. A worker reading a “verified” message without knowing under which policy it was verified may grant privileges exceeding the actual check.

### 5.3. Software Rollback Scenarios

Old builds may not understand data written by R13, or may fail to check new mandatory conditions. Hence, “redeploying the old binary” does not automatically create a safe rollback.

Before activation, know which fallback build can still read the data and enforce retained safety conditions. Never remove old fields or alter data semantics prematurely while operational recovery paths still depend on them.

## 6. Phased Rollout

### 6.1. Review Changes and Sample Decision Sets

Before enabling a new version, describe changes in concrete behavioral terms. For example: “High-risk group MFA replacement requires additional pre-registered evidence” is far more testable than “increase recovery security.”

Scenario sets must cover losing each factor type, losing multiple factors at once, restricted accounts, expired tokens, concurrent requests, manual flows, and related system failures. The goal is understanding differences between old and new decisions, not merely validating config syntax.

Each change should have expected outcomes: who continues, who supplements evidence, who is denied, and which reason code is recorded. If the affected cohorts cannot yet be explained, expanding rollout will be hard to control.

### 6.2. Parallel Evaluation Without Side Effects

During parallel evaluation, often called *shadow evaluation*, the active policy still makes real decisions. The new version only computes results for comparison.

```text
Inputs with identical semantics at the same evaluation point
    -> active version: real decision
    -> new version: hypothetical outcome, no privileges granted
```

Shadow evaluation must never:

- Send extra OTPs, emails, or SMS messages.
- Consume user tokens, backup codes, or attempt budgets.
- Mint setup grants, replace MFA, or open sessions.
- Overwrite live request state.
- Trigger external verification steps with real side effects unless specifically designed for this mode.

If the new version needs an evidence type the old flow never collected, the proper result may be “insufficient data to evaluate.” Never fabricate assumptions that the evidence passed and report the new policy as safe or high-completion.

Comparison inputs must share timestamps and interpretation. Comparing pre-revocation account state against post-revocation state introduces timing noise rather than policy differences.

### 6.3. Live Activation for a Limited Cohort

Once decision differences and compatibility are understood, the new version can go live for a small scope. From this point, outcomes have real impact on users, tokens, and access.

The initial group should be within evaluated scope, observable, and supportable. Do not assume sensitive admin accounts or users who lost all factors make good first guinea pigs merely because their numbers are small.

Explicitly record which version serves each cohort, start times, and halt criteria. A small percentage does not mean small security impact if that cohort holds high-privilege accounts.

### 6.4. Expand by Criteria, Not Schedule Alone

An illustrative plan might progress from a small cohort to a broader scope, then to all eligible accounts. Exact percentages are operational product decisions.

Each expansion must check:

- Zero privilege grants violating mandatory conditions.
- Zero policy-bypass API paths appearing.
- Outcome divergences explainable by intended changes.
- In-flight flows transitioning properly.
- Error rates, completion times, and support load within accepted bounds.
- Halt procedures still operable with current data state.

Never auto-expand simply because time elapsed when observational data is insufficient, completions are too few, or unexplained errors exist.

## 7. Stable Cohort Selection and Preventing Self-Selection

### 7.1. Server-Side Cohort Assignment

One illustrative approach combines a stable internal account ID, rollout ID, and a server-controlled assignment function. A keyed function may prevent outsiders from easily predicting or manipulating cohorts, depending on the threat model.

Never select versions based on:

- Client-sent parameters like `use_old_policy=true`.
- Cookies a user can clear to re-roll assignment.
- IP addresses when actors can rotate IPs.
- Newly generated unlimited request IDs created by the actor.
- Unverified new contact addresses or easily edited user attributes.

If the goal is keeping an account in one cohort, recreating requests or switching devices should not allow re-rolling cohorts arbitrarily. In multi-tenant systems, decide whether cohort scope includes tenant and role to prevent principals from receiving policies outside approved scope.

### 7.2. Expanding Percentages Does Not Auto-Mutate Old Requests

Account cohort assignment and binding a policy to a request are related yet distinct decisions. As rollout expands, an account may receive R13 for new requests while in-flight requests follow published transition rules.

Store the chosen decision at request creation. Do not recompute cohorts on every step and flip a single request back and forth between R12 and R13.

If in-flight requests must migrate, perform a conditional transition and log it clearly. Cohort expansion is not proof that prior steps met the new policy.

### 7.3. Anti-Abuse Must Persist Across Versions

When a user restarts under a new version, relevant code-send history, guess counts, and abuse signals should not be wiped. Account and purpose budgets must carry forward under appropriate transition policy.

Public responses must also not become an oracle revealing which cohort an account belongs to or which path is easier. Support may need version details to explain and assist; that does not mean exposing full cohort rules on anonymous endpoints.

## 8. Choosing Metrics and Halt Conditions

### 8.1. Monitor Both Security and Usability

| Metric Group | Examples to Monitor | Interpretation Notes |
| --- | --- | --- |
| Decision compliance | Grants despite missing evidence, skipped waits, banned version used | A single confirmed case may justify halting the affected path |
| Version consistency | Digest mismatch, unsupported evaluator, out-of-rule version switches | Not merely a UX bug if authorization outcomes change |
| Legitimate completion | Completion rates by lost-factor type and risk tier | Denominator and comparison group must be explicit |
| Evidence quality | Denials, supplements, support escalations by reason code | Rising denials may be intended or a bug |
| Anti-abuse | Resends, wrong guesses, target spraying, request recreation | Do not treat high blocked traffic as sole proof |
| Operational | Errors, latency, queues, policy distribution lag | Watch for execution points still on old versions |
| Post-recovery | Takeover complaints, abnormal factor changes, session revocation outcomes | Signals may arrive late and require investigation |

Rising completion rates do not prove improvement. They may result from an easier UI, a lower-risk initial cohort, or a skipped verification check.

Conversely, rising denial rates may be the expected result of closing a weak path. Inspect exact cohorts, reason codes, and whether legitimate users have proper alternatives.

### 8.2. Denominators and Observation Windows Must Match

Newly created requests have not had enough time to finish. Comparing completion rates of cohorts created today against cohorts running for days misleads.

Separate milestones: initiation, evidence receipt, acceptance, waiting-period completion, setup grant issuance, and completion. Also separate legitimate user requests from identifiable abusive requests.

Canary cohorts may differ from the rest in region, account type, or lost factor type. Descriptive metrics should note those differences; never infer causality from aggregate rates alone.

### 8.3. Map Alerts to Concrete Actions

For example, detecting a request completing without mandatory evidence requires a different response than a slight support queue uptick. Every critical signal should bind to an accountable owner and specific action:

- Pause scope expansion.
- Stop issuing new requests under the affected version.
- Temporarily halt a channel or operation type.
- Revoke unused grants within the faulty scope.
- Investigate completed accounts and handle sessions per authority.

Never assume a single kill switch handles all of the above. Halt scopes must be designed and verified separately.

## 9. Emergency Halt and Safe Rollback

### 9.1. Rollback Has Multiple Targets

| Target to Adjust | Example | What Rollback Cannot Do Automatically |
| --- | --- | --- |
| Policy selection for new requests | Stop assigning R13 | Does not change state of running R13 requests |
| Evaluators | Revert to prepared compatible build | Cannot recover data if schema changed incompatibly |
| In-flight requests | Continue, supplement, restart, or revoke | Cannot just rename version and call it done |
| Tokens and setup grants | Revoke by issuing version, purpose, or security milestone | Must not resurrect already-consumed tokens |
| Completed changes | Investigate, handle affected sessions and factors | Cannot pretend the transaction never happened |

If R13 already permitted binding a new MFA factor to an account, switching config back to R12 neither removes that MFA factor nor proves who the rightful owner is. Remediating outcomes requires an authorized decision, evidence, and separate audit trail.

### 9.2. Fallback Versions Must Meet Active Safety Conditions

Suppose R12 relied on a channel just determined to be disallowed. When R13 suffers an operational bug, reverting to R12 verbatim can reopen a takeover vector.

A safer choice may be using a compatible fallback build that still enforces banning that channel, or pausing the affected recovery type. Availability matters, yet never translates into waiving mandatory evidence.

Emergency decisions can be applied as an independent condition alongside the bound policy version. They require identity, scope, effective timestamp, accountable owner, and removal criteria. Never use an unlogged flag to silently alter the meaning of every version.

### 9.3. Rollback Operations Must Not Restore Old Privileges

Invariants to preserve:

- Consumed or revoked tokens stay invalid.
- Expired grants do not gain extra lifetime.
- Consumed attempt budgets are not reset just by changing versions.
- Security restrictions and deleted states remain in force.
- Removed factor data is not mechanically restored from old snapshots.
- Late-arriving messages must not re-issue grants under banned policies.

Database restores or queue replays must also respect these conditions. Re-apply relevant revocations and policy changes before letting sensitive points resume.

### 9.4. Handling Requests at Activation Boundaries

For each effective change, define the cutover point: can a request evaluated before the cutover yet not written finish? Must an already-queued job be re-evaluated?

If the requirement is blocking all grants after the cutover, enforcement must check that at the grant-issuing point. Updating an effective clock in a config store without coordinating write points is insufficient.

Use consistent clock sources and decision revisions. Do not rely solely on user device clocks to decide whether a request falls before or after the boundary.

## 10. Example: Migrating MFA Reset Policy from R12 to R13

### 10.1. Context

A service has two illustrative policies:

- **R12:** eligible cohorts may reset MFA after verifying email under the legacy workflow.
- **R13:** high-risk cohorts require additional pre-registered recovery evidence; if no eligible evidence remains, they may route only to an approved support workflow. Setup grants issued upon meeting conditions are narrow-scoped and single-use.

The change here raises evidence requirements for one cohort. Do not assume email alone suits every account, nor assume manual handling is automatically approved.

### 10.2. Migration Plan

| Stage | Action | Gate Before Next Step |
| --- | --- | --- |
| Preparation | Deploy evaluators understanding R13 and recording new evidence | Grant-issuing points capable of enforcing requirements |
| Shadow evaluation | Compute R13 decisions alongside R12 | Divergences and missing-data cases understood |
| Small cohort activation | Server assigns R13 to selected accounts | Zero rule-violating grants; support able to intake cases |
| Expansion | Expand scope via monitored decisions | Metrics and transition behavior meet criteria |
| Migration completion | Stop creating R12 requests; resolve remaining ones | No R12 requests holding grants past defined expiry |

Suppose normal transition policy allows some already-created R12 requests to continue until their original expiry, provided no active safety condition blocks them. That exception must be approved and documented; never let it arise accidentally because data could not migrate.

### 10.3. Four Requests at the Same Moment

| Request | Status | Handling Under Illustrative Policy |
| --- | --- | --- |
| A | Created under R12, unverified, no longer allowed to continue old version | Require controlled migration or restart; no bare label swap |
| B | Created under R12, eligible to continue with no new restrictions | Continue until old expiry, still checking active conditions at sensitive points |
| C | Created under R13, verified email yet lacking supplemental evidence | Do not grant MFA replacement yet; route to proper supplement or support path |
| D | Issued narrow grant yet evidence channel subsequently revoked | Re-check and deny or revoke per active decision |

If an incident bans the email channel as evidence for the entire cohort, request B cannot continue merely because it previously fell under an R12 allowance. Request D also cannot complete merely because the grant was signed before the incident.

### 10.4. When the New Version Increases Processing Errors

Suppose R13 has a bug preventing valid evidence of a certain type from being parsed properly. Operations pauses expansion, stops assigning new R13 requests, and switches to a compatible fallback evaluator.

Handle pending R13 requests separately: preserve valid evidence once interpretation is confirmed, re-evaluate with the patched evaluator, or transition under approved rules. Never silently downgrade everyone to R12 to drop the new evidence requirement.

If new grants must be issued after re-evaluation, handle old grants consistently. Retries must not mint multiple independent grants nor reopen unlimited guessing budgets.

## 11. Decision Trails and Version End-of-Life

### 11.1. Record Enough to Explain a Decision

A decision record may contain:

```text
decision_id, request_id, internal_account_id
recovery_purpose, request_revision
assigned_policy_id, assigned_policy_digest
evaluator_build, assignment_rule_version, cohort_id
transition_rule_id
current_safety_revision
evidence_references, evidence_result
decision, reason_code, decided_at
granted_scope, grant_reference
```

Evidence references are not raw evidence secrets. Never log tokens, OTPs, backup codes, private keys, or raw identity documents into decision logs. Operational data needs appropriate access scopes and retention durations.

These fields help answer “why was this request granted” or “why did two concurrent requests yield different outcomes.” They do not prove the decision was right if the evaluator itself has a bug; cross-check against permitted rules and evidence.

### 11.2. When Can Support for an Old Version Be Retired?

Inventory objects still referencing the old version: requests, unexpired tokens, setup grants, waiting periods, queues, support workflows, and rollback capabilities.

Retire old-version execution when no permitted objects still need it, or all have been migrated or revoked per explicit decision. Do not wait only for new requests using that version to hit zero.

Historical policy text and minimum audit trails for explainability may require separate retention lifecycles. Stopping new requests does not mean immediately deleting all decision-explanation records. Conversely, historical explainability is not a reason to retain all raw secrets and personal data indefinitely.

## 12. Properties to Maintain in a Rollout Specification

| Scenario | Property to Guarantee |
| --- | --- |
| Same policy ID across multiple instances | Contents verified consistent; divergence detected |
| Client alters version parameters or recreates request | Cannot self-select a weaker policy |
| Old request crosses activation timestamp | Deterministic transition rules and decision trail |
| New version requires absent evidence | Old step not treated as satisfied without proven equivalence |
| An instance lacks support for a mandatory rule | Does not skip or auto-downgrade version to grant access |
| Shadow evaluation | Does not send codes, consume evidence, or alter real privileges |
| Expanding rollout cohort | Does not flip the same request across policies mid-flow outside rules |
| Policy or state changes right before completion | Conditional updates block stale decisions from creating unauthorized grants |
| Halt or rollback | Does not resurrect terminated tokens, attempt budgets, sessions, or grants |
| Queue replays old messages | Does not re-issue independent grants from invalid decisions |
| Migration complete | Zero live objects depending on old version outside defined scope |
| Investigating a request | Can identify rules, evaluator, transitions, and decision rationale |

Recovery policy version rollouts must be expressed as enforceable decisions: which version is selected, how old requests transition, which conditions always check, and which scope halts during incidents. Only when these are clear can gradual rollouts or fallback reverts protect both account control and legitimate user recovery paths.