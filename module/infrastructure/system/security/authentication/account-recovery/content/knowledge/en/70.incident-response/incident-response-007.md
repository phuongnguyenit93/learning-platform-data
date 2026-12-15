# Post incident recovery review — Reviewing account recovery after an incident

## 1. Objective: proving control restoration and reducing recurrence risk

After an account recovery incident, the API working again or the user signing in is not enough to conclude the account is safe. An old session may retain privileges, an unauthorized factor may still exist, or an unrevoked recovery grant may reopen an access path.

Post incident recovery review is a structured review process to determine what happened, who or which resources were affected, how effective recovery measures were, and what changes are needed to reduce recurrence risk.

Within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, reviews must cover passwords, MFA, passkeys, authentication devices, identity evidence, recovery channels, single-use tokens, and sessions. A good review connects these pieces into a single argument about account control.

This lesson uses models, states, and examples proposed by the author for a hypothetical system. Field names, milestones, and closure criteria must be adapted to the product's policies and architecture.

After this lesson, learners should be able to:

- Distinguish service restoration, account control restoration, and incident closure.
- Reconstruct timelines from trustworthy evidence while keeping unknowns explicit.
- Evaluate post-recovery privilege persistence paths.
- Analyze root causes and contributing conditions without stopping at individual blame.
- Define action items with owners, due dates, and acceptance evidence.
- Verify remediation effectiveness with tests and post-deployment observation.
- Close reviews without turning unhandled risks into `PASS`.

[NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) situates incident response within cybersecurity risk management, aiming to improve detection, response, and recovery. This lesson applies that context to the account recovery path; the templates below are not mandatory forms prescribed by NIST.

## 2. Distinguishing three outcomes commonly conflated

| Outcome | What was achieved | What is not automatically proved |
|---|---|---|
| Service operating again | APIs, providers, and UIs handle requests | Privileges of unauthorized actors were eliminated |
| Account owner regained control | Verified subject can access; related unauthorized access paths handled | Systemic cause was durably fixed |
| Incident closed per policy | Operational gates, evidence, and residual risks handled or accepted with authority | All long-term improvement work is finished |

One does not necessarily wait for all long-term work to finish before closing operational response. However, open items, remaining risks, compensating controls, and accountable owners must be explicit. Never mark an unverified control `PASS` just because a ticket was created.

A review can start once the incident stabilizes, while continuing to gather evidence on unrestored portions. If a review discovers unauthorized privileges remain active, that triggers returning to active incident handling rather than merely logging a future improvement note.

### 2.1. Four central questions

1. Which credential and privilege changes actually occurred?
2. Who was permitted to perform them, and which evidence was used?
3. Following recovery measures, which privileges can still operate?
4. What changes will prevent or limit the same failure mode next time?

These questions keep reviews from revolving solely around reset email counts or patch deploy times.

### 2.2. Reviews do not aim to single out someone to blame

[Google SRE — Postmortem Culture: Learning from Failure](https://sre.google/sre-book/postmortem-culture/) describes postmortems as a means to document incidents, find contributing causes, and generate preventive actions. A blameless approach focuses on system conditions and the information responders actually had.

In recovery reviews, "support agent approved mistakenly" is not a complete explanation. Ask what evidence the UI displayed, where approval permissions were checked, whether tenant bindings existed, and why a single wrong decision could cause large impact.

Blamelessness does not mean omitting actors, permissions, and actions. Those facts must still be recorded accurately to reconstruct events; what to avoid is replacing mechanism analysis with labels like "carelessness."

## 3. Pinning scope, inputs, and roles

### 3.1. Review scope must have boundaries

A minimal scope section can record:

~~~yaml
review:
  incidentRef: synthetic-recovery-incident
  affectedService: account-recovery
  recoveryPaths:
    - password-reset
    - factor-rebind
  timeRange:
    startBasis: first-known-vulnerable-deployment
    endBasis: verified-containment-effective
  subjectScope:
    tenants: under-investigation
    accounts: evidence-based
  excludedAreas:
    - unrelated-authentication-changes
  unresolvedQuestions:
    - whether-all-resources-enforced-session-revocation
~~~

This is an illustrative document structure, not a change to module metadata schemas.

If the incident involved a shared component, identify other endpoints and recovery types using that component. Patching one reported endpoint does not prove other call paths are safe.

Time ranges should distinguish "vulnerable version deployed," "first anomalous behavior observed," and "containment became effective." These milestones can differ substantially.

### 3.2. Required inputs

| Input group | Used to answer |
|---|---|
| Effective policy and config snapshots | Which operations were permitted at the time? |
| Events from credential authority | Did passwords/factors actually change? |
| Grants and recovery transactions | What were the evidence, scope, state, and lifecycle? |
| Session and resource events | Where were old or new privileges used? |
| Support actions | Which actors viewed, approved, cancelled, or overrode? |
| Deployment and config timelines | Which system changes may be related? |
| Containment and verification results | Which measures actually took effect? |
| Verified account owner feedback | Which actions did the subject acknowledge or dispute? |
| Telemetry quality | Were there blind spots, late events, or missing data? |

Not all raw data needs copying into the review document. Keep references to controlled evidence vaults and present only fields needed for reasoning.

### 3.3. Participants and decision authority

Reviews typically need representatives from recovery/authentication, relevant sessions or resources, security/incident response, operations, and customer support. If providers or identity verification workflows contributed, include their owners.

Each part needs an explicit owner:

- Facilitator guards scope and open questions needing resolution.
- Evidence custodian tracks references, sources, and reliability.
- Technical owner explains mechanisms and test outcomes.
- Account recovery owner confirms each related privilege path.
- Authorized risk decision-maker approves residual risk per organizational policy.

One person may hold multiple hats in small teams. What matters is preventing responsibility from dissolving into "the team will handle it."

## 4. Building timelines from evidence, not isolated memory

### 4.1. Record events, decisions, and effects separately

A useful timeline includes columns:

| Milestone | Fact or decision | Source | Certainty | Significance |
|---|---|---|---|---|
| T0 | Deployed version with new privilege-granting path | Deployment record | Confirmed | Start of potentially affected window |
| T1 | First credential mutation linked to finding | Credential authority | Confirmed | Actual impact occurred |
| T2 | On-call received alert | Alert system | Confirmed | Operational response began |
| T3 | Session revoke request sent | Command/audit record | Request confirmed | Does not prove resources blocked |
| T4 | Resource rejected linked session | Test result and resource audit | Confirmed at tested resource | Effectiveness evidence |
| T5 | Account owner re-authenticated meeting conditions | Authentication authority | Confirmed | Partial access-restoration evidence |

A "revoke sent" event and a rejected resource call do not mean the same thing. Reviews need both milestones to evaluate how long old privileges remained usable.

### 4.2. Occurrence time differs from ingestion time

Retain at least source timestamps and collector ingestion times. If approval logs arrive after factor-change logs, do not conclude the factor changed before approval.

When critical ordering is needed, prefer versions, sequences, or commit orders from the appropriate authority. Two timestamps from two machines may lack precision to prove a race.

Insufficient facts must be explicitly noted: "order of cancellation and commit undetermined," rather than forcing a neat but false timeline.

### 4.3. Separating three assessment layers

~~~text
Fact:
  Two independent business mutations committed with the same grant.

Hypothesis under test:
  Two requests may have both passed the unused check.

Conclusion after reproduction:
  On version X, both transactions read unused state;
  credential change and grant consumption lacked an atomic boundary.
~~~

Never promote a hypothesis to a conclusion merely because it feels intuitive. If unreproducible or data is gone, retain the matching certainty level alongside risk-mitigation plans.

### 4.4. Preserving verifiable evidence

Each major conclusion should reference source, time window, and collection method. Keep originals or snapshots per the organization's evidence management mechanism, with integrity checks where appropriate.

A checksum can help detect edits to a capture; it does not prove the original source was truthful, the capturer was authorized, or data was unaltered beforehand.

Never place passwords, recovery tokens, TOTP seeds, private keys, or verification documents into broadly shared documents. Use synthetic IDs or references so authorized reviewers can verify.

## 5. Assessing impact scope in an auditable way

### 5.1. Distinguishing at-risk, impacted, and unauthorized use

| Category | Meaning | Required evidence |
|---|---|---|
| Potentially affected | Traversed vulnerable version or policy | Config, deployment, timestamps, and call paths |
| Confirmed impact | Credentials, factors, or privileges changed via relevant path | Mutation or authority records |
| Confirmed unauthorized use | Sufficient evidence of unauthorized actions | Links across actor, privilege, verification evidence, and behavior |
| Undetermined | Missing data or insufficient linkage | List of blind spots and next check steps |

Do not use at-risk grant counts to report compromised account counts. One account can hold many grants; a grant might never have been used.

Similarly, a successful credential mutation does not prove a malicious actor. Cross-check permitted operations, acting principals, and independent evidence.

### 5.2. Constructing the impact cohort

An analysis approach:

1. Identify vulnerable versions, configurations, and time windows.
2. Find grants, transactions, or actions that actually traversed that path.
3. Link to committed mutations using business identifiers.
4. Reconcile accounts and tenants from authoritative sources.
5. Trace sessions, factors, or credentials arising after the mutation.
6. Flag dossiers lacking data or inconclusive findings separately.

Do not group accounts by display email if the system is multi-tenant. Do not double-count the same mutation merely because a broker redelivered an event.

When presenting numbers, state explicit units: grants, transactions, mutations, or unique accounts. If samples miss data, state telemetry coverage and conclusion bounds.

### 5.3. Do not over-extrapolate an observation

If only recovery-token reuse to change a password is confirmed, business data exfiltration cannot yet be asserted. Assessing that requires observing access privileges and relevant resource activity.

Conversely, seeing no data-access logs does not prove zero access if resources logged insufficiently or collectors had blind spots.

A good phrasing is: "Confirmed two out-of-contract mutations; insufficient telemetry to conclude on all post-login activity during window X." This preserves both facts and limits.

## 6. Reviewing account control restoration

[OWASP Forgot Password Cheat Sheet — Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise) stresses that resetting a password may be insufficient when an actor still holds sessions or altered recovery info and MFA. Reviews must check related privilege paths, not just confirm the new password works.

### 6.1. Asset and evidence matrix

| Asset or privilege path | Review question | Effectiveness evidence |
|---|---|---|
| Password | Was credential changed per valid evidence and policy? | Authority confirmation and compliant sign-in |
| MFA | Were factors added/deleted without authorization or compromised? | Mutation reconciliation, verified subject, and factor state |
| Passkey | Which account owns the new credential, granted by what privilege? | Registration record, linked grant, and valid authentication test |
| Recovery channel | Which addresses remain safe and verified? | Independent verification, change history, and recorded decision |
| Recovery codes | Can old code sets still reopen privileges? | Lifecycle state and checks via permitted test flows |
| Unused grants/tokens | Must circulating privileges be invalidated per incident scope? | Outcome at grant verification point, not just sent commands |
| Sessions/access tokens | Do resources still accept sessions requiring revocation? | Probe requests to resources within protection scope |
| Refresh tokens | Can sessions be re-issued post-revocation? | Refresh results and usability of downstream credentials |
| API keys or long-lived credentials | Were persistence paths created post-recovery? | Creation/usage audits and actual validity state |
| Temporary support privileges | Have emergency or override rights ended? | Authorization checks and policy-governed expiry/revocation |

This matrix is a risk-based question list, not a mandate to wipe every asset automatically. Reviews must determine which assets matter, which actions were authorized, and what evidence suffices for conclusions.

Never arbitrarily test suspected credentials directly just to tick a checklist. Verification design must fit authorized testing processes and avoid creating extra impact on real accounts.

### 6.2. Confirming subjects with appropriate evidence

If an email channel is suspected compromised, sending a link to that exact email does not prove control returned to the right owner.

Reviews must know:

- Which evidence verified the account owner?
- Was that evidence independent of the suspected compromised path?
- Which staff member or service approved acceptance?
- Did the decision satisfy requirements for the account type and action?
- Were any newly added recovery details trusted prematurely?

Do not default to treating old channels as safe and auto-restoring them. Users may have changed them because the old channel was lost or compromised. Re-verify trust state case by case.

### 6.3. Passkey recovery is not recovering lost private keys

For passkeys, reviews usually inspect replacement credential enrollment and handling of linked credentials. Never write that the server "recovered the private key" unless the architecture actually does so.

Verify the enrollment grant matched account, tenant, purpose, and state, and the replacement credential bound via protocol verification and policy. Logging "register success" at a controller without reconciling the verifier or authority leaves missing evidence.

Not every old passkey must be deleted merely because one device was lost. Distinguish credentials confirmed compromised from safe credentials per product assessment and policy.

### 6.4. Session revocation must be verified at enforcement points

A review easily misses cases where the UI logged out while APIs still accept sessions. Test client types and resources within risk scope, including refresh paths and differently cached nodes.

For self-contained access tokens, invalidating refresh tokens does not immediately expire access tokens. Reviews must rely on actual mechanisms: version checks, introspection, revocation lists, TTLs, or other implemented controls.

Evidence should record:

~~~text
Target:
  Session type and resource tested.

Milestones:
  When revocation requested, when decision took effect,
  when verification ran.

Result:
  Whether old session was accepted or rejected by resource.

Coverage:
  Clients/resources tested and untested portions.
~~~

If only one representative resource was tested, record that exact scope. Do not turn one sample into proof all resources enforce the same mechanism unless architecture and checks support it.

### 6.5. Preserving evidence of legitimate operation

Alongside proving old privileges are blocked, verify legitimate subjects can still complete recovery and sign in under current conditions.

A system rejecting everyone passes many negative tests. Thus verification should pair:

- Disallowed credentials/grants are rejected.
- Valid credentials and evidence for the right account still succeed.

Similarly, an anti-replay patch must not make every legitimate client retry spawn a new case or lose visibility into an already-committed operation.

## 7. Analyzing root causes along control chains

### 7.1. Separating trigger, failure mechanism, and contributing conditions

| Analysis component | Example |
|---|---|
| Trigger | Two completion requests for the same grant arrive close together |
| Failure mechanism | Both read unused state then update separately, creating two mutations |
| Contributing condition | An endpoint uses a repository path bypassing atomic consumption |
| Prevention gap | Tests only ran sequentially using mocks |
| Detection gap | Monitoring counted error events instead of reconciling successful mutations |
| Amplification condition | Long grant lifetimes; new sessions or credentials omitted from initial handling |
| Recovery slowdown condition | Missing list of affected accounts/grants by business identifier |

Triggers are not the whole cause. A sound system must still handle concurrent requests or client retries without breaking single-use contracts.

### 7.2. Do not stop at "missing tests"

Missing tests explain why a bug escaped at one moment, not why the bug could mint unauthorized privileges.

Deeper analysis asks:

1. Which invariant should have held?
2. Which component possessed the data and authority to enforce it?
3. Which checks ran, and did they share the same boundary as the effect?
4. Which call paths could bypass checks?
5. Why did design, review, tests, or monitoring miss it?
6. Which conditions widened scope or impact duration?

Causal graphs avoid forcing everything into one linear chain:

~~~mermaid
flowchart TD
    A[Non-atomic grant consumption] --> X[Two mutations both committed]
    B[Endpoint uses separate write path] --> X
    C[Tests lack concurrency] --> D[Bug not caught pre-release]
    D --> X
    E[Track only verification failures] --> F[Delayed detection]
    X --> G[Credentials and privileges need review]
    F --> G
~~~

Diagrams depict hypothesized links requiring proof from code, configuration, reproduction, or appropriate evidence. They do not replace verifying each edge.

### 7.3. Analyzing decisions in contemporaneous context

For support actions, record what staff saw and what permissions they actually held at decision time. Avoid hindsight bias using facts that only surfaced post-incident.

For example, if the UI showed "evidence verified" without displaying that evidence belonged to an old version, action items may need to fix both the state model and decision presentation. A reminder to "read more carefully" fails to fix missing data.

### 7.4. Distinguishing temporary controls from root-cause fixes

Disabling a recovery branch stops the faulty path yet reduces users' ability to recover accounts. Adding rate limits curbs traffic yet does not make single-use grants atomic.

In reviews, tag each action by type:

- Containment: immediately reduces ongoing impact potential.
- Remediation: fixes affected states or privileges.
- Prevention: fixes mechanisms allowing the same failure class to recur.
- Detection: shortens time to recognize or scope impact.
- Recovery improvement: makes verification and control restoration more effective.

One task can serve multiple goals, yet needs a primary goal and matching evidence.

## 8. Evaluating response and recovery effectiveness

### 8.1. Ask what helped and what hindered

Reviews should preserve what worked well: an audit source with mutation IDs, a kill switch scoped strictly to one branch, or a playbook verifying accounts without trusting compromised channels.

For shortcomings, describe concrete impacts. "Process was slow" is less useful than "spent time identifying which resources enforce security versions because inventory was incomplete."

Useful questions:

- Did alerts fire before or after user reports?
- Could responders distinguish requests from committed mutations?
- Could affected cohorts be scoped without exporting secrets?
- Did revoke commands have enforcement outcomes and re-check mechanisms?
- Did old jobs or callbacks continue running post-containment?
- Did any measure lock out legitimate out-of-scope users?
- Were any emergency privileges or temporary bypasses left unrevoked?

### 8.2. Do not use response time as the sole metric

One team may respond fast yet only change passwords while missing refresh tokens. Another takes longer reconciling authorities yet catches long-lived credentials.

Weigh time alongside completeness of handled privileges, verification coverage, user impact, and conclusion quality.

If data does not reveal initial compromise time, never report an exact number named "actor dwell time." Use the exact starting anchor the metric actually measures.

### 8.3. Reviewing notifications and user experience

Check who required notification per policy, which channels were judged safe, and whether instructions helped users complete needed steps.

Never equate "provider accepted" with "user received and understood." Accepted, sent, delivered, opened, and responded states mean different things, and not all providers expose every state.

Notices should never force users to trust suspected compromised channels or leak secrets in content. Reviews should also inspect accessibility, language, and support steps when users lost their sole device.

## 9. Turning lessons into verifiable action items

### 9.1. Every item needs observable output

A minimal action item should include:

~~~yaml
action:
  id: RECOVERY-ACTION-01
  objective: enforce-single-mutation-per-grant
  ownerRole: credential-service-owner
  category: PREVENTION
  priorityBasis: confirmed-control-violation
  dueAt: agreed-target-date
  dependencies:
    - transactional-grant-repository
  acceptance:
    - concurrent-completion-cannot-create-two-mutations
    - credential-change-and-consume-remain-consistent-on-failure
    - authorized-recovery-still-completes
  verification:
    method: database-integration-and-api-tests
    evidenceRef: pending
  status: PLANNED
  residualRisk:
    temporaryControl: affected-path-restricted
    reviewOwner: incident-risk-owner
~~~

Values are illustrative lesson examples. Real owners must be clear individuals or units in the work-tracking system; generic labels fail when no one is obligated to finish.

Never mark `status=DONE` merely because code merged. Acceptance must be verified on the appropriate execution path, and deployment evidenced if the goal requires live production effect.

### 9.2. Comparing weak and strong action items

| Too vague | Verifiable phrasing |
|---|---|
| Improve token security | Bind consumption to tenant, account, purpose, state, and mutation within chosen consistency boundary |
| Add tests | Create test where two independent transactions use one single-use grant; only one mutation commits |
| Improve logging | Emit mutation events from authority with `grantRef` and `businessMutationRef`, testing missing or duplicate delivery |
| Train support agents | Change decision steps and displayed facts so stale evidence is rejected as current; drill new workflow |
| Revoke all sessions | Identify exact cohort and resources; verify revocation effect within policy bounds |
| Add monitoring | Detect two independent mutations from a single-use grant without counting duplicate events |

Training helps yet must pair with system condition changes when causes lie in permissions, states, or missing data.

### 9.3. Prioritizing by privilege path and residual risk

Typically prioritize paths still permitting unauthorized privilege creation or post-containment persistence. Next come items aiding impact scoping and reducing response time, followed by longer-term improvements per risk.

Not every incident demands replacing providers, rewriting all authentication, or rotating every key. Each action must tie to the failure mechanism and evidence scope. Overbroad changes can cause collateral impact without fixing the root cause.

If not fully fixed yet, record compensating controls, their limits, risk owner, and review dates. "Has a workaround" is not proof the risk is gone.

## 10. Verifying fixes and unintended side effects

### 10.1. Reproduce first, verify after

A valuable regression test fails on the buggy version and passes on the fixed version because the exact invariant is protected.

For single-use grant bugs, verify:

1. One valid request changes the right account's credential.
2. A second request creates no new mutation.
3. Two concurrent requests cannot both win.
4. Pre-commit failures do not leave credential and grant inconsistent.
5. Retries after dropped responses create no second effect.
6. Grants with wrong account, tenant, or purpose stay blocked.
7. Legitimate recovery still works post-fix.

Not every duplicate request must return an error. An idempotency mechanism may return the stored success result, provided no new mutation occurs and differing payloads are rejected per contract.

### 10.2. Choosing test layers that catch the failure mechanism

| Objective | Appropriate test layer |
|---|---|
| Policy scope and purpose | Unit/domain and API |
| Atomic consumption, rollback | Database integration |
| Recovery principal lacks business privileges | API with real middleware |
| Old sessions blocked | Real resources and session mechanisms |
| Old callbacks/jobs do not reopen privileges | Asynchronous integration |
| Account owner completes compliant recovery | Representative end-to-end flow |
| Detector distinguishes mutations from duplicate events | Labeled data replay |

Mocks speed up orchestration tests yet do not prove row locks, transactions, or resource revocations behave properly.

### 10.3. Checking shared paths

After fixing the discovered endpoint, locate paths sharing the same policy, repository, or adapter within review scope—for example: password reset, factor rebind, recovery codes, manual support, legacy APIs, and workers.

Conclude safety only for paths actually checked or proven to share fitting protection mechanisms. Record unchecked paths as risks or follow-up work.

### 10.4. Post-deployment observation

Watch both security outcomes and usability: anomalous mutations, grants rejected for right reasons, completion rates, recovery durations, and support ticket volume.

Never treat a quiet period without alerts as sole proof. Verify telemetry remains complete, detectors run, and fixes reached every required node or resource.

Canaries or staged rollouts limit blast radius, yet promotion criteria must match real change assumptions and risks.

## 11. End-to-end example: single-use grant creates two credential changes

The following example is entirely synthetic. All timeline timestamps are UTC.

### 11.1. Confirmed sequence

| Time | Event |
|---|---|
| 09:00 | New release includes a credential write path bypassing standard consume repository |
| 09:24 | Two independent mutations commit for the same single-mutation grant |
| 09:27 | Detector emits finding after reconciling with authority |
| 09:32 | Response team restricts affected write path |
| 09:37 | All instances serving that path confirm containment config |
| 09:45 | Revocation command issued for related privileges in identified cohort |
| 09:49 | First verification proves tested resource rejects old session |
| 10:20 | Account owner in verification sample completes verification and re-authenticates per policy |
| 11:00 | Fix verified in integration environment; not yet effective in production |

Reviews must not use 09:32 as full containment if other instances remained serving. Nor use 09:45 as when all sessions lost access when commands had only just been issued.

The 10:20 milestone proves only that the sample account recovered successfully. Reporting the whole cohort handled requires correspondingly scoped evidence.

### 11.2. Scope classification

Investigation found 1,200 grants traversing the vulnerable version or config within the window. This is a grant count, not compromised accounts.

Among them, two grants each had two independent mutations confirmed by the credential authority. Reviews must continue identifying unique accounts, actors, and resulting privileges.

If an account owner disputes an action yet dispute verification is incomplete, report under-investigation status accurately. Neither treat unverified disputes as final proof nor ignore them because logs show a token was accepted.

### 11.3. Proven root cause

Reproduction on the buggy build showed:

1. Two transactions concurrently read an unused grant.
2. Each transaction executed a credential change via a separate write path.
3. Marking the grant consumed did not share an atomic boundary with the change.
4. Pre-release tests used only sequential requests.
5. Initial detectors monitored verification failures, lacking cardinality checks on successful mutations.

The main conclusion is a business invariant not enforced atomically across all write paths. "Two requests arrived too close" is just the trigger. "Missing tests" is a prevention gap, not the entire failure mechanism.

### 11.4. Action plan and evidence

| Action | Objective | Acceptance evidence |
|---|---|---|
| Combine credential change and grant consumption into chosen consistency mechanism | Block two mutations from same single-use grant | Concurrency and rollback tests on representative database |
| Inventory write paths using the same grant | Block bypass paths | Endpoint/worker catalog and reconciliation results |
| Reconcile authority mutations by grant | Detect committed violations | Replay with duplicates and boundary-adjacent cases |
| Expand inventory of session revocation enforcers | Shorten control restoration | Resource list with recorded verification |
| Revise playbook on cohorts and counting units | Reduce misreported scope | Drill distinguishing grants, mutations, and accounts |

The first item may finish before the rest. Reviews must track individual item statuses and state compensating controls while gaps remain.

### 11.5. What cannot yet be concluded

If audit logs from one resource are missing for a period, reviews cannot assert related data went unaccessed. Document missing data scopes and next steps, or authorized risk acceptance decisions.

A review with explicitly managed unknowns is more trustworthy than one declaring "no impact" because no events were found.

## 12. Measuring recovery results and improvement effectiveness

### 12.1. Defining milestones before calculating

Trackable metrics:

~~~text
Observed detection time:
  findingCreatedAt - firstRelevantObservedEventAt

Effective containment time:
  containmentEffectiveAt - incidentRecognizedAt

Revocation latency:
  revocationEffectiveAt - revocationRequestedAt

Access restoration time:
  verifiedOwnerAccessRestoredAt - recoveryRemediationStartedAt
~~~

These milestones do not automatically reflect when an actor truly began intrusion. If only the first observed milestone exists, label it accurately.

For multi-source timestamps, specify time standards, error bounds, or how versions/sequences confirm ordering. Never report millisecond precision when sources are reliable only to coarser granularity.

### 12.2. Measuring security alongside recovery capability

| Metric | Useful interpretation |
|---|---|
| Accounts with full recovery verification | Evidenced scope, with completeness criteria defined |
| Undetermined accounts or resources | Unresolved risk and work |
| Ratio of privileges needing revocation verified effective | Containment execution capability, not just succeeded commands |
| Same-invariant violations post-fix | Recurrence indicator, paired with telemetry coverage |
| Recovery completion and support requests | Did fixes hinder legitimate users? |
| Ratio of action items accepted | Actual improvement outputs, not just ticket statuses |
| Time to scope cohort | Capability to investigate and recover by scope |
| Ratio of drills passing both negative/positive controls | Controls block bad privileges while preserving valid paths |

A ratio needs an explicit denominator. What does "100% sessions revoked" mean if inventory only listed browser sessions while omitting mobile app refresh tokens?

Accounts need not undergo identical verification sets. Yet applied or inapplicable criteria must be logged, avoiding dropping hard dossiers from denominators just to inflate percentages.

### 12.3. Zero recurrence does not prove risk is gone

Incidents can be rare or actors may not have retried. Effectiveness conclusions should combine:

- Mechanism verification at the fitting layer.
- Effective rollout across needed scope.
- Post-deployment observation with sufficient data.
- Drills or replays of failure-inducing scenarios.
- Impact assessment on legitimate recovery.

Never stretch a "no errors seen" window to substitute for a reproducible race test.

## 13. Writing reports and running review meetings

### 13.1. Pragmatic report structure

A self-contained report can include:

1. Summary of misbehavior and confirmed impact.
2. Service, tenant, account, and time-window scope.
3. Key events, decisions, and effective milestones.
4. Impact assessment methodology and evidence.
5. Failure mechanism, contributing causes, and control gaps.
6. Measures executed and verification outcomes.
7. What worked well and what hindered response.
8. Action items, owners, deadlines, and acceptance criteria.
9. Residual risks, open questions, and accountable owners.
10. Closure or reopening conditions for response handling.

Do not write longer than evidence demands. Small incidents can use brief reports yet still clarify mechanisms and actions.

### 13.2. Preparing before the meeting

Circulate drafts to responsible parties for verification within permitted scope. Ask them to correct facts, add references, and flag unsupported claims.

Isolate questions needing decisions into a dedicated section, for example:

~~~text
Decision needed:
  Allow reopening the factor-rebind branch before
  resource R completes revocation verification?

Information available:
  Grant fix passed integration tests and deployed.
  Main browser/API paths have verification outcomes.

Information missing:
  Legacy client refresh path not yet verified.

Decision-maker:
  Risk owner per policy.

Proposed compensating control:
  Keep the unverified client path restricted separately.
~~~

This illustrates how to record decisions in reviews, not an operational approval already executed.

### 13.3. Facilitating the review session

Follow the logic: facts → mechanism → impact → recovery evidence → improvements. Do not spend the whole meeting debating cause terminology before identifying which privileges remain active.

Every conclusion needs a certainty level. Every improvement item needs an owner accepting accountability, with appropriate criteria and timelines.

If a fact cannot be agreed upon, record the issue and next verification step. Never force consensus with vague phrases like "probably multiple factors" and close the item.

### 13.4. Sharing data at the right level

Lessons learned can be shared more broadly than evidence containing user identifiers or verification dossiers. Keep controlled links so authorized reviewers can still inspect.

Never paste tokens or sensitive verification info into comments, screenshots, or work-tracking tools. A review can become a second data leak if all raw evidence gets dumped into a broadly shared document.

Retention and sharing follow organizational policies, permissions, and applicable requirements. This lesson sets no universal retention period or legal notification mandate across systems.

## 14. Closing reviews, tracking open items, and reopening criteria

### 14.1. Using evidence-reflecting statuses

For each recovery verification check, statuses can include:

| Status | Meaning |
|---|---|
| `VERIFIED_PASS` | Evidence meets criteria within recorded scope |
| `VERIFIED_FAIL` | Evidence shows criteria unmet |
| `UNKNOWN` | Insufficient data or not yet tested |
| `NOT_APPLICABLE` | Inapplicable, with clear reason and scope |

`UNKNOWN` is not `PASS`. `NOT_APPLICABLE` is not a way to dodge a hard check; show that the asset or privilege path genuinely does not exist or is unrelated.

A verification record can look like:

~~~yaml
verification:
  control: old-session-denied-after-recovery
  scope:
    resource: protected-api-a
    clientType: mobile-refresh
  expected:
    rule: old-credentials-cannot-regain-access-after-effective-revocation
  result: UNKNOWN
  evidenceRef: null
  reason: resource-verification-not-yet-completed
  followUp:
    ownerRole: session-platform-owner
    actionRef: RECOVERY-ACTION-04
~~~

Do not flip this record to `PASS` because the session store recorded `revoked`. The evaluated criterion requires effectiveness at the resource and refresh path.

### 14.2. Conditions needing explicit decisions

Before closing operational response, check organizational gates for:

- Ongoing impact path blocked or suitably restricted.
- Impact cohort scoped sufficiently to protect evidence and manage risk.
- Linked privileges handled, with unverified parts explicitly documented.
- Legitimate subjects have a policy-compliant path to regain access.
- Open work and residual risks have appropriate owners and decisions.
- Telemetry sufficient to monitor recurrence indicators.
- Deployment status, temporary rights, and exceptions reconciled.

Exact criteria vary by severity, architecture, and risk level. Reviews do not invent exceptions on behalf of authorized decision-makers.

### 14.3. Tracking action items after operational closure

When operations close while improvement work remains open, maintain tracking inside work management systems. Review leads must know when deadlines slip or compensating controls approach expiry.

Action item acceptance should attach to an `evidenceRef` and a verifier. Changing ticket status without evidence risks leaving lessons untranslated into real controls.

Never delete open questions from the original report. Append outcomes and reasons when new evidence arrives so readers see how assessments evolved.

### 14.4. When to reopen?

Illustrative triggers:

- New accounts or tenants discovered under the same failure mechanism.
- Credentials or sessions thought blocked still work.
- Patch failed to reach a call path or node.
- New evidence refutes a key scope assumption.
- Compensating control expires before permanent fix completes.
- Same invariant violated again post-deployment.

The exact same incident ticket need not stay open indefinitely if tracking systems link follow-on incidents. What matters is reflecting new facts and ensuring risks never lose tracking ownership.

## 15. Practice exercises

### Exercise 1: Password changed yet refresh still works

A team announces recovery complete because the account owner signed in with a new password. Pre-incident refresh tokens still mint access tokens accepted by resources.

Rewrite the recovery conclusion and propose required evidence.

Answer hint: owner access was partially restored, yet old privilege paths fail revocation requirements if policy requires blocking them. Determine the refresh token cohort, revocation mechanism, effective milestone, and resource check results; keep status `FAIL` or `UNKNOWN` per facts.

### Exercise 2: 1,200 grants at risk

A report writes "1,200 accounts compromised" because 1,200 grants operated on the buggy version.

Identify the missing classification steps.

Answer hint: deduplicate accounts per tenant, determine which grants were actually used, link committed mutations, and separate legitimate effects from unauthorized use. At-risk grants are an investigation cohort, not confirmed compromised accounts.

### Exercise 3: Action item only says "add tests"

An incident stemmed from two concurrent requests using one grant, yet the improvement ticket only says "add unit test for password reset."

Write more verifiable acceptance criteria.

Answer hint: two independent transactions attempt to complete with a single-use grant; only one mutation commits, grant and credential stay consistent on rollback, retries create no new mutation, and a valid recovery still succeeds. The database integration layer must exercise real concurrency mechanisms.

### Exercise 4: What did the agent see?

An agent approved because the UI displayed "verified." Post-incident it emerged the evidence version had changed prior to approval, yet the UI did not surface that.

Analyze without stopping at individual blame.

Answer hint: check evidence version enforcement at authority, approval, and commit boundaries, UI-surfaced facts, override rights, and audits. Improvements may need server-side checks, state models, and decision UI fixes rather than just telling staff to be more careful.

### Exercise 5: Can it close with open items?

The buggy path is blocked and related privileges are verified. A dashboard improvement remains open with an owner and deadline.

State factors deciding operational closure.

Answer hint: check organizational gates, confirm the unfinished dashboard leaves no ongoing impact path or blind spot exceeding accepted risk, and document open items and compensating controls if needed. Neither demand every improvement finish first nor close solely because a ticket exists.

## 16. Outcomes to preserve after the review

Reviews should leave a verifiable argument: how well the failure mechanism is understood, which scope is evidenced, which controls are restored, and which actions will prevent or limit recurrence.

For recovery, the finish line is not a form working again or a password being changed. It lies in evidence that the rightful subject can continue using the account per policy, related unauthorized privilege paths have been handled, and remaining gaps carry clear management accountability.

## References

- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final): risk management context for incident detection, response, and recovery.
- [Google SRE — Postmortem Culture: Learning from Failure](https://sre.google/sre-book/postmortem-culture/): learning from incidents, analyzing contributing causes, and tracking improvements.
- [OWASP Forgot Password Cheat Sheet — Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise): reviewing account control when sessions, factors, or recovery details may have been compromised.
