# Mitigation Requirement

## 1. Lesson Objectives

In **threat modeling**, a threat scenario explains how an asset can be harmed. To change system behavior, translate that scenario into **mitigation requirements** — requirements that mitigate threats or risks.

A useful mitigation requirement must clearly state what the system must prevent, limit, detect, or recover; where it applies; what happens on failure; and what evidence confirms the outcome.

After this lesson, learners can:

- Distinguish mitigation requirements from high-level goals, solutions, and implementation tasks.
- Translate assets, threats, and risks into observable security behaviors.
- Specify scope, check timing, thresholds, and failure conditions.
- Connect requirements to authentication, authorization, data, logging, and recovery.
- Choose acceptance criteria and evidence proportionate to consequences.
- Assess residual risk and maintain requirements as the system evolves.

IDs, thresholds, and durations in this lesson belong to a hypothetical system. They are not universal standards or commitments.

## 2. What Is a Mitigation Requirement?

A **mitigation requirement** is a mandatory statement of behavior or condition that a system, process, or component must satisfy to address an identified threat scenario.

Example:

> Password reset tokens may be used only for the account and purpose bound at issuance; after one successful password change, all remaining reset tokens for that account must become invalid.

This requirement states asset, impact scope, and desired outcome. It can be verified by testing the token against another account, reusing it after success, and testing another previously issued token.

### 2.1. Mitigation Does Not Mean Eliminating All Risk

A control can:

- Block an impact path.
- Reduce likelihood or consequence scope.
- Detect behavior early enough to respond.
- Contain impact when another layer fails.
- Restore a safe state after an incident.

For example, rate-limiting reset requests reduces certain notification-flooding forms. It does not prove an actor cannot send from multiple distinct sources.

Requirements must state exact intent. "Emit alert" does not equal "block action"; "have backups" does not equal "recover within required time."

### 2.2. Distinguishing Statement Types

| Type | Example | What Is Missing If Used as a Requirement |
| --- | --- | --- |
| Goal | Prevent account takeover via password reset | Behavior, scope, and evidence |
| Treatment decision | Mitigate risk with expiring tokens and session controls | Concrete conditions to enforce |
| Requirement | Tokens expire after 15 minutes and cannot be reused after success | Needs full source, scope, and criteria |
| Architecture decision | Store token check digests and account security version | Must prove design satisfies requirement |
| Task | Add security version column and update API | Completed task does not prove right behavior |
| Test | Use token a second time and verify password stays unchanged | Only one piece of requirement evidence |
| Risk decision | Accept residual risk within approved scope | Does not replace implementation or evidence |

A requirement may mandate a specific mechanism when constrained for good reason. Still, keep the protective outcome clear so reviewers understand which scenario it addresses.

### 2.3. Not Every Risk Treatment Option Is a Mitigation Requirement

Disabling a feature, changing providers, or accepting risk can be treatment decisions. They need dedicated scope and authorized decision makers.

If a decision carries conditions, specify them. For instance, "reopen feature only after meeting verification requirements" must specify which requirements, who confirms, and what evidence.

Never turn "accepted" into a claim that an unimplemented control is effective.

## 3. Inputs for Writing Mitigation Requirements

Before writing, prepare at minimum:

| Input | Question to Answer |
| --- | --- |
| Asset | What value needs protection? |
| Objective or invariant | What must always hold true? |
| Threat scenario | Which actor or event causes harm via which path? |
| Scope and trust boundaries | Which APIs, jobs, data, privileges, or systems does behavior cross? |
| Consequence | What is lost if the scenario succeeds? |
| Existing controls | What already exists and with what evidence? |
| Assumptions | What remains unverified? |
| Accountable owners | Who manages risk, maintains controls, and holds decision authority? |

If a key condition is unknown, record a verification task. Never pick a solution and assume its underlying assumptions hold.

### 3.1. Phrasing Template

A practical template:

> **Target + applicable condition + mandatory behavior + outcome or threshold + failure behavior + verification method.**

Example:

> Upon receiving a token-based password-change request, the service must verify the token is active, matches the account, matches the purpose, and matches the security version; if unverifiable, deny the change. Tests must prove out-of-scope, expired, and already-used tokens cannot alter credentials.

You do not need to cram every detail into one sentence. Separate statement, acceptance criteria, and design notes, keeping links clear.

### 3.2. Choosing Appropriately Sized Requirement Units

A statement like "secure account recovery" packs too many goals together. Split into requirements covering:

- Token generation and lifetime.
- Account and purpose binding.
- Single-use enforcement.
- Transport and token data protection.
- Session revocation.
- Account enumeration and flooding defenses.
- Audit trails and recovery.

Split finely enough that each piece has an owner and is verifiable. Avoid over-splitting to the point of losing coupling—such as checking tokens and updating passwords independently when they must be atomic.

## 4. Running Example: Password Reset

### 4.1. Scope and Valid Flow

A hypothetical system manages accounts, passwords, reset tokens, and account security versions directly. Users request recovery via a previously verified address.

Intended flow:

1. User submits an account identifier.
2. Service returns a generic notice without disclosing account existence.
3. For eligible cases, service issues a token and sends instructions via registered recovery channel.
4. Recipient uses token to request password change.
5. Service validates token and approved password policy.
6. Upon success, password changes, related tokens invalidate, and old sessions revoke as required.
7. Necessary audit trail records without raw passwords or tokens.

Initial address verification and changing recovery addresses are dependencies that must be governed. If the recovery channel is compromised, valid tokens sent there cannot protect the account. Assess that risk rather than assuming single-use tokens solve it.

Admin routes touching credentials must also be examined so core invariants are not bypassed.

### 4.2. Assets and Conditions to Protect

| Asset | Condition to Protect |
| --- | --- |
| Account control | Only authorized workflows alter credentials |
| Reset tokens | Unguessable within design bounds, unleaked, exact purpose, lifetime, and account |
| Passwords and sessions | Changed consistently; old sessions stop working within revocation limits |
| Account-existence info | Not leaked via public responses outside policy |
| Instruction delivery channel | Not abused for flooding or delivering tokens to wrong parties |
| Audit trail | Traceable issuance, denials, usage, and outcomes without copying secrets |
| Recovery state | Does not reactivate previously revoked tokens or credentials |

### 4.3. Threat Scenarios

| ID | Scenario | Consequence |
| --- | --- | --- |
| T-MR-01 | Actor reuses a spent token, or two requests race past validation | Unauthorized password change or inconsistent state |
| T-MR-02 | Token applied to another account, purpose, or security state | Account takeover via scope mismatch |
| T-MR-03 | Token appears in logs, storage, links, or out-of-scope redirect targets | Token holder gains unintended recovery power |
| T-MR-04 | Compromised session remains usable after user resets password | Actor retains access despite credential rotation |
| T-MR-05 | Different responses for existing vs. non-existing accounts | Aids account enumeration |
| T-MR-06 | Flood of reset requests overwhelms delivery channel or disrupts users | Service outage, cost, or obstructing real recovery |
| T-MR-07 | Support staff uses admin route bypassing controls | Unauthorized credential modification |
| T-MR-08 | Restoring old backup brings back revoked tokens, sessions, or security state | Restores unauthorized access |

These are hypothetical scenarios for specification. Without evidence, never call them confirmed defects in a real system.

## 5. From Scenarios to Architectural Decisions

```mermaid
flowchart LR
    A["Assets and conditions to preserve"] --> T["Threat scenarios"]
    T --> R["Risk and scope"]
    R --> M["Mitigation requirements"]
    M --> D["Design and implementation"]
    D --> V["Testing and evidence"]
    V --> E["Residual risk assessment"]
    E --> M
```

Example with T-MR-01:

- Objective: one token never yields multiple effective password changes.
- Requirement must state single-use and consistency with credential updates.
- Design may use conditional state transitions and account security versions.
- Testing must cover retries, concurrency, and mid-step faults.
- Conclusion must inspect password, token, session states, and evidence—not just status codes.

Saying "check token then mark used" is insufficient. Two processes may read the token as unused before either updates it. Checking and state transitions must coordinate consistently.

## 6. Example Mitigation Requirement Set

### 6.1. Tokens, Scope, and State Transitions

Values like 128 bits, 15 minutes, and 60 seconds are parameters of this lesson's hypothetical policy.

| ID | Requirement | Acceptance Criteria |
| --- | --- | --- |
| MR-01 | Tokens must be generated from a cryptographic random source with at least 128 bits of entropy; valid for 15 minutes server-side | Review generator and encoding; string length never replaces randomness proof; test token before, at, and after expiry |
| MR-02 | Tokens must bind at issuance to account, password-reset purpose, and security version; reject client-altered scopes | Account A's token cannot reset B; tokens for other purposes or stale versions are rejected |
| MR-03 | Consuming token, updating password, and invalidating token must be atomic; one token yields at most one successful password change | Two concurrent requests never produce two valid changes; mid-step faults never leave token usable in invalid state |
| MR-04 | Upon successful password change, all previously issued reset tokens for that account become invalid | Issue two tokens, use one successfully, then test the other; password cannot change |
| MR-05 | Token verification store saves only appropriate verification digests, never raw tokens; app excludes raw passwords and tokens from logs and diagnostics | Inspect stores and success, error, retry paths; use tagged canary values to cross-check outputs |

128 bits in MR-01 describes generated entropy, not simply a 128-character string. Long strings derived from timestamps or predictable inputs fail this requirement.

In the example, tokens are time-valid when server decision time is **strictly less than** expiration. At exact expiration, tokens reject. Check this at the actual change decision, not merely when opening the page.

A digest can be derived from a random token for usage lookup. It does not replace unpredictable tokens or access controls on the verification store.

If an email delivery queue temporarily holds the token for dispatch, that constitutes a secret copy requiring separate scope, privileges, and retention. You cannot claim tokens are protected solely because the verification table omits raw values.

### 6.2. Channels, Responses, and Limits

| ID | Requirement | Acceptance Criteria |
| --- | --- | --- |
| MR-06 | Reset links must use the service's trusted origin; app-controlled transmission flows must use protected channels and never send tokens to out-of-scope targets | Tampering with headers or URL params does not alter token destination; inspect redirects, analytics, and loaded resources for token leaks |
| MR-07 | For well-formed requests, public responses must not distinguish existing accounts via status codes, structure, or message text | Compare existing, non-existing, and ineligible accounts; omit recovery address or existence hints; separately review timing signals |
| MR-08 | In the example, accept at most 3 issuance requests per identifier in a rolling 15-minute window and 20 per source in a rolling 5-minute window; limits must not lock account login | Test boundaries and concurrency; rules apply uniformly to existing and non-existing identifiers; hitting limits never disables valid login |
| MR-09 | New passwords must pass approved policy checks and be stored via dedicated password-protection mechanisms; never store or log plaintext | Non-compliant passwords reject before taking effect; inspect code, storage configs, logs, and related copies |

MR-07 does not automatically eliminate all enumeration channels. Timing differences, rate limits, or other behaviors can still leak signals. Assess and verify those bounds per risk assessment rather than claiming identical response times without evidence.

An illustrative response may return the same `202` status and generic message:

> If the request meets conditions, instructions will be sent via the registered channel.

This response does not assert delivery succeeded. Format errors and rate limits may return distinct responses per policy, provided they never differ merely because an identifier exists.

Per-source rate limits must rely on trusted architectural source identification, never blindly trusting client headers. One IP address also does not equal one person: evaluate distributed attacks and shared networks.

### 6.3. Sessions, Privileges, Auditing, and Recovery

| ID | Requirement | Acceptance Criteria |
| --- | --- | --- |
| MR-10 | After successful password change, old sessions must be rejected on all new authenticated requests within at most 60 seconds | Record success timestamp, test across session types and API paths; past cutoff, old sessions no longer accepted |
| MR-11 | Admin routes altering credentials must verify current permissions, role-required MFA, and log actor, target account, and reason | Support staff without rights, wrong scope, or missing auth conditions cannot modify credentials; no routes bypass core invariants |
| MR-12 | Token issuance, rejection, usage, password changes, session revocation, and privileged ops must emit protected trails; credential changes bind to durable records before confirming completion | Events correlate with outcomes; business identities cannot alter or delete evidence; logging failures never confirm invalidly |
| MR-13 | Recovery must prevent previously revoked tokens, sessions, and credential states from reopening from old backups; primary-store loss drill reaches opening readiness within 4 hours | Restore old backup predating subsequent state changes; reconcile authoritative security state before opening; old tokens and sessions still reject |
| MR-14 | When token, security version, or required permissions cannot be verified, service must never default-allow credential changes | Simulate unavailable dependencies, missing data, and ambiguous results; zero unlawful changes, proper error states and alerts |

MR-10 governs subsequent new requests, not retracting content downloaded prior to password change. Long-lived connections or jobs need separate rules if in risk scope.

The 60-second window is an explicit chosen bound, not instant revocation. If business cannot tolerate that window, revise requirement and design accordingly.

In MR-12, persisting a durable event within the same consistency boundary as the change differs from immediate delivery to a central audit store. If forwarding asynchronously, use approved anti-loss, reconciliation, protection, and backlog monitoring.

In MR-13, an old backup alone cannot know revocations occurring afterward. Design requires sufficiently durable security-state sources or re-establishment plans. If accurate state cannot be established, never reopen assuming old data is safe.

## 7. Consistent Design and Failure Behavior

### 7.1. A State Model for Reasoning

To illustrate MR-02 through MR-04, a token verification record can store:

- Account reference.
- Token verification digest.
- Purpose.
- Issuance and expiration timestamps.
- Security version at issuance.
- Consumed state.

The account holds a current security version. On successful password change, the version increments or rotates per design. Tokens and sessions tied to old versions fail validation per corresponding rules.

The version is not a secret replacing tokens. It is state metadata requiring reliable management.

Conceptual pseudocode:

```text
completePasswordReset(presentedToken, proposedPassword):
    validateProposedPassword(proposedPassword)

    withinOneConsistencyBoundary:
        record = findAndProtectTokenRecord(presentedToken)
        account = findAndProtectAccount(record.accountReference)

        require tokenMatches(record, presentedToken)
        require record.purpose == PASSWORD_RESET
        require decisionTime < record.expiresAt
        require record.securityVersion == account.securityVersion
        require record.isUnused

        replaceProtectedPassword(account, proposedPassword)
        changeSecurityVersion(account)
        markTokenConsumed(record)
        persistLinkedAuditEvent(account, record)

    return committedResult
```

This is not production code. "One consistency boundary" must be implemented via mechanisms fitting the system, including concurrency control and rollback when uncommitted.

If passwords reside in an external identity provider, never assume updates share one local transaction. Redesign protocols, intermediate states, reconciliation, and failure handling to meet the same requirements.

### 7.2. Never Infer Business State from Response Errors

A connection can drop after changes commit yet before the client sees the response. "Did not receive success" does not prove the password stayed unchanged.

Avoid:

- Auto-reverting the token to unused when commit outcome is ambiguous.
- Executing a second change under the already-consumed entitlement.
- Reporting success when only partial mandatory state updated.
- Returning sensitive details in error explanations.

Tests must cover committed and uncommitted failures, not just exceptions thrown prior to writes.

### 7.3. Failure Behavior Table

| Condition | Behavior to Specify |
| --- | --- |
| Invalid, expired, or spent token | No password change; response leaks no out-of-policy account info |
| Verification store unavailable | Do not skip checks; log error and follow handling path |
| Instruction delivery fails | Do not switch to unverified channel; generic response hides account existence |
| Failure before commit | Leave no partial updates putting token or password in invalid state |
| Response lost after commit | Preserve committed result; handle retries without reusing entitlement |
| Session revocation misses deadline | Alert and limit impact per approved plan; never silently treat as passed |
| Central audit store disrupted | Follow approved durable-write and forwarding mechanism; if unmet, do not confirm completion |
| Insufficient security state post-recovery | Keep paths able to reuse old state closed; reconcile or re-establish per plan |

Delivery failures may need bounded retries. Factor in token lifetime, send caps, and duplicate-message risks rather than blindly adding infinite retries.

## 8. Selecting Evidence Depth

Requirements impacting account takeover require evidence matching paths that could subvert decisions:

- Design reviews of tokens, scope, and security versions.
- Authorization and denial-condition tests.
- Retry, two-token, concurrency, and mid-step fault tests.
- Auditing session configs, caches, and places tokens pass through.
- Inspecting logs, error messages, and delivery queues.
- Recovery drills with post-backup security changes.
- Independent verification when policy or risk requires.

A single scan or happy-path test proves neither single-use, account binding, nor post-recovery invalidation.

Tie evidence to version, environment, configuration, mock data, and test limits. If conclusions rest on unverified assumptions, record them clearly and resolve before decisions exceed that scope.

## 9. Test Matrix and Evidence Criteria

### 9.1. Testing Both Valid and Forbidden Behavior

| Test | Expected Result | Related Requirements |
| --- | --- | --- |
| Use valid token for exact account, purpose, and timeframe | Changes password per policy, updates state and trail | MR-01 to MR-04, MR-09, MR-12 |
| Use A's token to request changing account B | Neither B nor any out-of-scope account changes | MR-02 |
| Use token for another purpose | Rejected, zero credential changes | MR-02 |
| Use token just before, at, and after expiry | Only time-valid case proceeds | MR-01 |
| Replay token after one success | Produces no additional effective change | MR-03 |
| Two concurrent requests using one token | At most one effective change; data and evidence consistent | MR-03 |
| Issue two tokens, use one successfully | Remaining token cannot change password | MR-04 |
| Inject faults before and after commit point | Zero half-done state or bad token reactivation | MR-03, MR-12, MR-14 |
| Alter origin or redirect via client data | Never routes token to out-of-scope destination | MR-06 |
| Compare existing, missing, and ineligible accounts | Public response meets non-disclosure policy | MR-07 |
| Test limits on existing and missing identifiers | Identical limit rules; login never locked | MR-08 |
| Change password then use old sessions across API paths | Rejected within at most 60 seconds | MR-10 |
| Under-privileged staff uses admin route | No credential modification | MR-11 |
| Trigger errors with tagged mock token and password | Absent from logs, diagnostics, or forbidden outputs in scope | MR-05, MR-09 |
| Business identity tries editing or deleting evidence | Rejected | MR-12 |
| Restore stale backup with subsequently revoked tokens and sessions | Old rights do not reopen; proper reconciliation or re-establishment | MR-13 |
| Verification dependency unreachable | Never default-allows password change | MR-14 |

Token-leak tests must separate forbidden outputs from the approved instruction delivery channel where tokens may legitimately appear by design. Even approved channels need proper permissions and lifecycles.

Password tests should use mock data. Reports need not store plaintext passwords solely to prove changes; verify login and state behavior inside test environments.

### 9.2. Outcomes to Reconcile After Concurrency Tests

For two requests using the same token, verify:

- Exactly one valid change committed.
- Token cannot be reused.
- Account security version is accurate.
- No password update occurred unbound to a valid token.
- Evidence reflects each request's exact outcome.
- Old sessions cease working within limits.
- No retry process reverses the result.

Seeing one success response and one error response is insufficient. The error might have returned after the second process already wrote an unintended change.

### 9.3. Measuring Thresholds Properly

| Threshold | Start and End Timestamps to Record |
| --- | --- |
| 15-minute token | From trusted issuance time to token-consumption decision time |
| 60-second session revocation | From successful password change to when all in-scope new-request paths reject old sessions |
| Rolling window limit | Based on counted events, normalized identifier, and server time |
| 4-hour recovery | From declared recovery start until data, permissions, and mandatory security checks meet opening criteria |

Specify environment and scenario conditions. Measuring one session type does not represent all session types; one primary-store loss drill does not prove survival across every disaster.

### 9.4. Evidence Scope Must Be Explicit

A report should answer:

1. Which requirements and versions were verified?
2. Which access paths, configurations, and session types were in scope?
3. Which cases passed, failed, or remain untested?
4. Which assumptions were confirmed?
5. Are there differences between test and deployment environments?
6. Did verifiers meet independence requirements if applicable?
7. Which subsequent changes would invalidate conclusions?

Evidence must suffice to re-evaluate decisions while being protected against unauthorized alteration and sensitive disclosure.

## 10. Example Traceable Requirement Record

The YAML below illustrates a requirement under specification, not live deployment outcomes:

```yaml
requirementId: MR-03
title: consistent-single-use-password-reset
requirementStatus: specified
implementationStatus: not-yet-verified

source:
  threatModelReference: TM-RESET-DEMO-V1
  threatReferences:
    - T-MR-01
  riskReference: R-RESET-REPLAY

securityObjective: "One token never yields multiple effective password changes."

scope:
  operation: complete-password-reset
  components:
    - reset-api
    - token-verification-store
    - credential-store
    - account-security-version
    - linked-audit-record

statement: >
  Consuming the token, updating the password, and invalidating recovery
  entitlement must be atomic. One token may yield at most one successful
  password change, even under retries or concurrent processing.

failureBehavior:
  - "Disallow changes when conditions cannot be verified."
  - "Never revert token to unused when commit outcome is unclear."
  - "Never confirm completion when mandatory state is missing."

dependencies:
  - MR-02
  - MR-04
  - MR-09
  - MR-12

acceptanceCriteria:
  - "A successfully used token cannot be reused."
  - "Two concurrent requests cannot produce two effective changes."
  - "Mid-step faults leave no state violating conditions."
  - "Outcomes have linked evidence without raw secrets."

verificationPlan:
  - TC-RESET-REPLAY
  - TC-RESET-CONCURRENCY
  - TC-RESET-PARTIAL-FAILURE

responsibility:
  riskOwnerRole: account-service-business-owner
  controlOwnerRole: identity-service-owner
  verifierRole: assigned-security-verifier

reviewTriggers:
  - token-storage-change
  - credential-provider-change
  - transaction-boundary-change
  - account-security-version-change
```

Planned test IDs are not passing evidence yet. Upon implementation, add results, version, environment, verifier, and remaining limits.

Never mark a requirement "verified" simply because the evidence field holds a link. Evidence substance and scope must match the requirement.

### 10.1. Bidirectional Traceability

Trace in both directions:

- From T-MR-01 to MR-03, MR-04, atomic design, and tests.
- From MR-03 back to assets, objectives, and scenarios justifying the requirement.

One requirement can mitigate multiple scenarios, and one scenario can need multiple requirements. Never force one-to-one mapping if it obscures critical dependencies.

If a requirement comes from a baseline or mandatory source without a specific scenario, preserve that source and evaluate scope. Threat modeling is no excuse to drop confirmed mandatory requirements.

## 11. Residual Risk Decisions and Requirement Lifecycle

### 11.1. Separate Intended Targets from Assessed Outcomes

Before implementation, teams expect single-use tokens to reduce replay risk. Afterward, verify with evidence:

- Does the mechanism operate across all in-scope paths?
- Can admin routes or dependencies bypass it?
- Can concurrency faults or recovery revive old rights?
- What risk remains from recovery channels or non-instant session revocation?
- Is uncertainty low enough to decide?

Never treat planned target risk as actual residual risk.

### 11.2. Making Decisions Under Proper Authority

Options include:

- Requiring more evidence.
- Continuing mitigation.
- Pausing or narrowing features.
- Accepting residual risk with conditions and expiration.
- Escalating due to impact, conflicts, or out-of-authority requests.

An unmet mandatory requirement must follow source authority and approved exception processes. Risk owners cannot unilaterally waive every requirement.

For instance, if session revocation across a legacy API remains unverified, you cannot claim MR-10 passed. Shut down that path, add controls, or seek formal exception; never write "accepted" and mark the requirement passed.

### 11.3. Events Requiring Requirement Updates

| Change | What to Re-Examine |
| --- | --- |
| Changing token generator or encoding | Unpredictability, lookup matching, data crossing layers |
| Changing lifetime or issuance policy | Deadlines, limits, retries, user impact |
| Switching to external identity provider | Consistency boundaries, failures, revocation, reconciliation |
| Adding session types or new APIs | Revocation coverage and unverifiable-state behavior |
| Changing trusted origin, reset page, or analytics | Token exposure via links and outputs |
| Changing logs, notification queues, or stores | Permissions, payloads, copies, retention, diagnostic data |
| Changing backups and recovery plans | Ability to re-establish latest security state |
| Incidents or test results contradicting assumptions | Control effectiveness and residual risk |

Every change must identify affected requirements, design, and evidence. Re-testing everything for minor edits is unnecessary, but justify re-verification scope.

### 11.4. Tracking Metrics

You can track:

> Ratio of mitigation requirements with passing evidence = applicable requirements with passing outcomes in examined scope / total applicable mitigation requirements in the same version.

Track separately:

- Unowned requirements.
- Criteria too vague to verify.
- Unverified assumptions.
- Failing or untested outcomes.
- Evidence invalidated by changes.
- Expiring or expired exceptions and decisions.

A high pass rate does not replace reviewing each mandatory requirement. If single-use enforcement or post-recovery revocation fails, decisions must reflect that exact consequence.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing "needs to be more secure" | No implementable or verifiable behavior | State condition, target, outcome, and evidence |
| Naming only a product or solution | Unclear which scenario it mitigates | Link to asset, threat, and protection goal |
| Saying "must be single-use" while ignoring concurrency | Two requests can both succeed | Specify consistency boundary and race tests |
| Checking tokens only on page load | Tokens may expire or lose validity before commit | Check at the protected decision step |
| Treating long strings as unpredictable tokens | Values can remain guessable | Specify entropy source and bits, not just format |
| Protecting token table while ignoring send queues | Tokens persist in poorly governed copies | Trace entire path and lifecycle |
| Returning identical text and claiming non-enumerability | Timing or rate-limit signals may remain | Assess and verify in-scope channels |
| Throttling recovery by locking account logins | Outsiders can lock out valid users | Separate issuance limits from login rights |
| Setting revocation windows while omitting legacy APIs or session types | Exposure continues via uncovered routes | Enumerate all session types and auth paths |
| Calling logger and treating as durable evidence | Mid-step crashes lose or skew trails | Design atomic recording and reconciliation |
| Restoring backups and reopening immediately | Revoked tokens or sessions return | Restore security state and check before opening |
| Closing requirements when dev tickets close | Protective outcome unproven | Separate build, verification, and risk decisions |

## 13. Applied Exercise

A password-reset service has this design:

- Tokens derive from account identifier and request timestamp.
- Tokens last 30 minutes without documented rationale.
- Tokens remain reusable until expiration.
- API returns different messages for existing vs. missing accounts.
- After password change, old sessions remain valid until original expiration.
- Error logs record full tokens.
- Backups run daily without drilling post-recovery handling of spent tokens.

Perform the following:

1. Write three asset-linked threat scenarios.
2. Select four mitigation requirements, each with acceptance criteria.
3. Distinguish parts already showing defect evidence from parts needing policy verification.
4. Propose tests for retries, concurrency, session revocation, and recovery.
5. State one residual risk unaddressed by single-use tokens.
6. Identify who confirms thresholds, who implements, and who decides residual risk.

### Self-Check Hints

- Scenarios can include token prediction, reusing tokens for additional password changes, extracting tokens from logs, and reusing old sessions post-recovery.
- Tokens require proper entropy, clear scope, approved lifetime, and atomic single-use enforcement.
- Session requirements must state session types, propagation bounds, and testing rather than merely "log user out."
- Logs do not need raw tokens to correlate events. Use managed references and proper access controls.
- Whether 30 minutes is acceptable depends on policy and risk; do not conclude every value other than 15 minutes is wrong.
- Deriving tokens from guessable inputs and allowing reuse demand direct design and evidence review, never masked by a seemingly short lifetime.
- Recovery needs sources or plans to re-establish revocation state. Daily backups alone do not prove that.
- Compromised recovery channels remain a risk unsolved by single-use tokens alone.
- Business and risk owners confirm consequences, thresholds, and approaches; control owners implement; verifiers assess evidence; authorized roles decide acceptance.

## 14. Lesson Outputs

For a specific scenario, learners should produce:

1. Clearly scoped assets, invariants, threats, and risks.
2. Mitigation requirements with behavior, thresholds, timing, and failure conditions.
3. Links to architectural decisions, dependencies, and owners.
4. Acceptance criteria and tests for valid, forbidden, concurrent, and error paths.
5. Evidence package tied to version, config, and limits.
6. Residual risk assessment, decisions, and change-driven review triggers.

The output must answer: **which scenario the requirement mitigates, what the system must do, where and when, what happens if it cannot, and what evidence confirms protection was achieved within the examined scope**.
