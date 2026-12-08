# Residual Risk Review in Business Logic Security

## 1. What Is Residual Risk?

**Residual risk** is the portion of risk that remains after treatment measures have been applied. In business logic security, this may be the remaining likelihood or consequence of broken authorization, skipped steps, content tampering, resource exhaustion, or executing a business operation multiple times.

NIST defines this term as the risk remaining after safeguards or risk responses have been implemented. See [NIST CSRC Glossary: Residual risk](https://csrc.nist.gov/glossary/term/residual_risk).

A **residual risk review** re-examines scenarios, control effectiveness, and evidence to determine:

- What can still happen?
- Under what conditions, on which assets, and across what scope?
- What are the consequences, likelihood, and uncertainty?
- Must we further mitigate, avoid the activity, share part of the consequence, or accept it under explicit conditions?
- Who is accountable, what signals monitor it, and when must it be reviewed again?

Having residual risk does not automatically mean the design failed. Yet calling an issue "residual risk" does not turn it into an accepted or resolved problem either.

This lesson belongs to the **Threat Modeling** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module. The focus is on evaluating risk across business rules, object-level authorization, state machines, transactions, idempotency, and corresponding test evidence.

## 2. Distinguishing Three Evaluation Points

| Concept | Meaning in This Lesson | What to Avoid |
| --- | --- | --- |
| Inherent risk | Baseline risk level before accounting for the controls being evaluated | Leaving the baseline so vague everyone pictures a different system |
| Current residual risk | Assessment after controls genuinely active in the defined scope | Counting planned future controls as already effective |
| Target/projected risk | Expected level after completing additional treatment plans | Presenting forecasts as verified results |

Example:

```text
Scenario: replaying a refund decision after a timeout.

Current:
- Internal identifier and idempotency key exist.
- Retry handling after provider's guarantee window is unconfirmed.

Planned:
- Block blind replay after that window.
- Switch to an outcome-clarification workflow.

Conclusion:
- Planned protection cannot lower current risk
  until implementation and proper evidence exist.
```

All three points must use the same assets, scenarios, and sufficiently aligned scope. Shifting from "system-wide financial loss" to "a single request" may lower a score merely by changing the question.

## 3. Do Not Confuse Risk with Work Status

### 3.1. Related but Distinct Concepts

| Information | Meaning | Automatically Proves Risk Decreased? |
| --- | --- | --- |
| Threat scenario | Sequence that can lead to bad consequences | Not yet; need conditions and controls |
| Confirmed vulnerability | A weakness backed by evidence | Not yet; need impact and exploit paths |
| Merged pull request | Code has been integrated | Does not prove proper deployment |
| Deployed control | Mechanism active in target environment | Needs scope and effectiveness verification |
| Passing tests | Evidence for a set of conditions | Does not implicitly cover all paths and situations |
| Accepted risk | Authorized decision under recorded conditions | Does not make the weakness disappear |
| Out-of-scope item | Not directly analyzed in this model | Not equivalent to risk acceptance |

Current risk may include an unfixed vulnerability. Keep vulnerability and remediation tracking explicit; never relabel it to create the impression controls are complete.

### 3.2. Do Not Conclude from Control Count

A list saying "has JWT, transactions, idempotency, and audit" leaves unanswered:

- For which targets and actions is the JWT accepted?
- Which rows does the transaction keep consistent?
- What are the scope and retention of the idempotency key?
- Does audit prevent, detect, or merely reconstruct events?

A mechanism can work exactly as designed while still leaving an abuse path. For instance, a 5,000,000 VND per-request cap does not stop someone from creating multiple requests without a corresponding aggregate cap.

## 4. Required Inputs for a Review

### 4.1. Lock Down Baseline and Scope

Before evaluating, identify:

- Process, design version, and environment under review.
- Assets and business invariants to protect.
- Actors, usable privileges, and entry paths.
- Cancellation, timeout, retry, background-processing, and operational-intervention branches.
- Enabled controls, meaningful configuration, and external dependencies.
- Changes since the previous assessment.

Do not assume production has a control simply because a feature branch has it. If multiple tenants, versions, or providers have differing configurations, state which group conclusions apply to.

### 4.2. Build an Evidence Table per Scenario

| Evidence Group | What It Helps Confirm | Common Limitations |
| --- | --- | --- |
| Business specification | Rules and permitted outcomes | May be ambiguous or outdated |
| Design and write paths | Where controls sit, related data | Does not prove runtime uses exact path |
| Deployment config | Enabled mechanisms and limits | May differ across tenants or instances |
| Unit tests | Policy logic under described conditions | Does not fully simulate transactions or external systems |
| Integration/concurrency tests | Specific constraints, rollback, and contention | Must match real database and execution paths |
| Mid-flight flow/error tests | Retries, duplicate events, and late outcomes | Simulation may diverge from external contract |
| Telemetry and reconciliation | Operational behavior, discrepancies, and handling time | Observes only what system can detect |
| Recovery drills | Ability to find, halt, or clarify operations | Old results may go stale after changes |

Evidence groups complement one another. Not every risk requires the same level of testing, but evidence must match the claim being made.

### 4.3. Assign Maturity Accurately to Controls

You can track states separately such as:

```text
Proposed → Implemented → Verified in stated conditions
                       → Operationally monitored
```

This is an illustrative representation, not a mandatory standard state scale.

An implemented control lacking sufficient evidence still holds design value, yet confidence in its effectiveness must be stated honestly. Neither assume "unverified" equals guaranteed failure nor guaranteed success.

## 5. Evaluating Controls by Objective and Bounds

### 5.1. Which Part of the Scenario Does Each Control Affect?

| Control | Main Potential Effect | Residual Risk Area to Inspect Next |
| --- | --- | --- |
| Object-level authorization | Blocks wrong order/tenant/customer actions | Missed paths, wrong scope, stale permission data |
| State machine and conditional updates | Blocks skipped steps and concurrent transitions | Do all write paths enforce the condition? |
| Budget-reservation transaction | Prevents over-acceptance within coordinated scope | Cross-object or external-system aggregate rules |
| Idempotency | Limits duplicate side effects for same operation | New keys, TTL, scope, and provider contract |
| Separation of duties | Reduces single-principal completion of sensitive actions | One person with multiple accounts, collusion, or misassigned roles |
| Limits/caps | Bounds scope or loss magnitude | Accumulation over time, multiple accounts, or multiple channels |
| Audit and alerts | Detection, investigation, accountability | Harm may occur before detection |
| Reconciliation and recovery | Clarifies outcomes, fixes discrepancies, or handles aftermath | Latency, missing data, and irreversibility |

Evidence must show the mechanism protects the right invariant. For example, a transaction on an order line item does not automatically protect a customer's aggregate limit across orders.

OWASP summarizes control categories such as server-side checks, workflow enforcement, concurrency, and anti-replay in the [Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html). During review, link each mechanism to concrete abuse paths.

### 5.2. Checking Coverage

A control working on the customer API might be unused on the support API. A primary worker might keep command identifiers stable while a replay tool generates new ones.

For each control, specify:

- Protected objects, actions, and statuses.
- Direct and asynchronous paths it must cover.
- Validity window.
- Dependencies such as permission sources, clocks, or registries.
- Behavior when components fail, data is missing, or timeouts occur.

Defaulting to allow on missing data, falling back to client values, or skipping checks to "keep processing" can leave far greater residual risk than anticipated.

### 5.3. Detective Controls Do Not Erase Immediate Harm

An alert after a duplicate refund may help stop subsequent ones. It does not prove the first one was prevented or recovered.

Likewise, reimbursing money later does not undo a personal data exposure. When assessing what remains, consider both recoverable and irreversible consequences.

If relying on manual reconciliation, verify owners, access privileges, response times, and whether they possess sufficient evidence to clarify outcomes. An unrehearsed runbook does not prove recoverability.

## 6. Estimating Residual Risk and Expressing Uncertainty

### 6.1. Rewrite the Scenario Post-Controls

Do not merely write "high before, low after." Describe the conditions under which consequences can still occur:

```text
After control C:
- Which privileges or conditions does the actor still need?
- Which path must they take?
- Which mechanisms now block parts of it?
- Which cases remain unblocked or unconfirmed?
- How far can consequences spread and how long can they last?
```

For example, after per-order authorization checks, unauthorized outsiders may be blocked. Risk from an authorized employee misusing privileges still requires evaluation across caps, separation of duties, and observability.

### 6.2. Likelihood and Impact Must Be Grounded

Assessment can be qualitative or quantitative depending on organizational data and policy. When using levels like low, medium, high, define criteria and applicable timeframes.

Practical questions include:

- Is the remaining path public or does it require special privileges?
- Does it require rare aligned conditions, or just ordinary retries?
- Can it be repeated many times at low cost?
- Is impact bounded to one order, one tenant, or many customers?
- Does the system enforce a genuine cumulative limit?
- Within what timeframe are losses detected and halted?
- Is evidence representative of the environment, timeframe, and actor under review?

Single-attempt success rate does not equal annual loss frequency. An action unlikely per attempt can still matter if repeated at high volume.

If a control only reduces likelihood, do not automatically lower impact too. Conversely, a verified aggregate cap can reduce loss magnitude within a specific scope even if the abuse path remains.

### 6.3. Avoid False Precision

Scores 1–5 are usually conventional ordinal ranks. Multiplying two scores does not create a probability or expected loss value. If the organization uses a matrix, apply its intended semantics and rules faithfully.

Likewise, do not multiply "failure probabilities" across layers without evidence of independence and compatible measurement. Two layers sharing one permission source or one admin account can fail together.

If data is lacking, state uncertainty, value ranges, or items needing confirmation. Zero incident records may reflect lack of observability, not zero incidents.

NIST SP 800-30 discusses uncertainty in assessments and clear ways to communicate results. See [Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final).

### 6.4. Separating Risk Level from Assessment Confidence

| Finding | How to Interpret |
| --- | --- |
| High impact, unconfirmed likelihood, low confidence | Needs further evidence or risk-path containment before concluding |
| Bounded impact, verified limiting mechanism | Damage scope is grounded; does not mean probability is zero |
| Low rating resting on unconfirmed assumptions | Conclusion is weaker than the "low" label implies |
| High rating with clear evidence | Sound basis to prioritize and select appropriate treatment |

Never use low confidence as a reason to lower risk ratings. For severe consequences, missing evidence is precisely why decisions must remain cautious.

## 7. Example: Time-Bounded Idempotency and Refund Replay

### 7.1. Illustrative Assumptions

Consider a refund flow having:

- An approved decision to refund 1,000,000 VND for the original transaction.
- Local execution record and stable business identifier.
- Idempotency key sent to provider preserved across retries.
- Database transaction reserving refund budget.
- Webhooks and reconciliation job.
- Provider **hypothetically** guarantees deduplication for at least 24 hours by contract.
- Application allows automatic or manual replay up to 72 hours.

Numbers and provider capabilities in this section are purely hypothetical for analysis. They do not describe any specific payment service's policy or project test results.

### 7.2. Sequence Causing Residual Risk

```text
T0:
- Worker sends command with key K.
- Provider executes the refund.
- Response is lost; local data enters UNKNOWN state.

After guarantee window:
- Provider may no longer retain deduplication records for K.
- Worker or operator replays with the same key K.
- Command may be treated as a new request.
```

After 24 hours does not mean the provider definitely deleted the key. Yet under the hypothetical contract, there is insufficient assurance that replaying at hour 48 will not refund again.

Storing the key longer in the application database does not extend how long the provider remembers it. A single local record also does not stop an outbound call from being treated as new when an unresolved operation is resent.

If the order total is large enough, two 1,000,000 VND payouts might not exceed captured funds while still violating the rule: **one decision executes at most once per policy**.

### 7.3. Goal-Based Review Table

| Assumed Control | What It Already Supports | What Remains Missing |
| --- | --- | --- |
| Internal unique operation | Prevents creating arbitrary extra execution objects | Unresolved when UNKNOWN operations may be resent |
| Stable key K | Deduplicates within provider's committed conditions | Unsubstantiated across the entire 72-hour replay window |
| Budget transaction | Protects local ledger quantities when executed properly | Does not roll back external refunds |
| Webhook | Updates upon valid events | May be delayed, duplicated, or never arrive |
| Reconciliation | Provides a way to clarify discrepancies | Needs timing, data, owners, and handling privileges |
| Per-refund cap | Bounds a single specific refund | Does not automatically cap repeated or cumulative payouts |

A review checking only "has idempotency key" misses the mismatch between time windows.

### 7.4. Treatment Direction Needing Further Evaluation

You can design the system so that once safe resend grounds expire, the operation transitions to outcome clarification instead of blindly reissuing refund commands.

```mermaid
flowchart TD
    U["Operation with unknown outcome"] --> Q{"Still eligible for safe resend per contract and policy?"}
    Q -->|Yes| R["Retry with same identity and payload"]
    Q -->|No or unclear| C["Query, reconcile, or controlled exception handling"]
    R --> V["Verify outcome"]
    C --> V
    V --> S["Update status and budget per evidence"]
```

Safety conditions are not merely comparing current hours against a constant. You must understand the provider's clock origin, key scope, comparison fields, latency, clock skew, and semantics when whether a request was accepted is unknown.

A temporary "not found" query response does not always prove an old command cannot complete later. Workflows must rely on authoritative states and contracts for the next decision.

After the change, questions remain:

- Does reconciliation detect the exact transaction?
- Who handles long-pending items?
- Could budget accidentally be released while outcomes remain unknown?
- Does halting replays unacceptably delay valid requests?
- Can operational tools bypass the new guardrails?

Lower the current assessment only after obtaining evidence of those controls and bounds.

### 7.5. Useful Conclusion Phrasing

Weak conclusion:

> Has idempotency and logs so risk is low.

More concrete conclusion:

> In this model, provider deduplication does not cover the entire window during which the application allows replay. When outcomes remain UNKNOWN beyond the guaranteed window, the same decision may execute again. Replay paths must be constrained and outcome-clarification capability verified; there is insufficient basis to use planned controls to lower the current rating.

This is an illustrative analytical conclusion, not a confirmed finding about a deployed system.

## 8. Selecting Responses and Accountable Owners

### 8.1. Common Treatment Directions

| Direction | Meaning | Example in Refund Flow |
| --- | --- | --- |
| Mitigate | Add or improve controls | Restrict replay per contract, guard transitions, verify reconciliation |
| Avoid | Eliminate risky activity or condition | Disallow automatic replay once safe grounds expire |
| Share/transfer partially | Allocate part of consequences or obligations with another party | Contracts and mechanisms providing clearer processing guarantees |
| Accept | Authorized party decides to retain risk within recorded thresholds and conditions | Monitor remaining latency with clear ownership and review criteria |

Directions can be combined. Sharing part of financial loss does not erase consequences to data, reputation, or operations. Acceptance must come with monitoring per policy.

NIST IR 8286B links response selection to organizational risk appetite and risk profiles. See [Prioritizing Cybersecurity Risk for Enterprise Risk Management, 2025 update](https://csrc.nist.gov/pubs/ir/8286/b/upd1/final).

### 8.2. Separating Responsibilities

| Role | Illustrative Responsibility |
| --- | --- |
| Risk owner | Accountable for managing risk within assigned scope |
| Acceptance decision-maker | Decides within organizational authority limits and criteria |
| Implementer | Builds controls and supplies evidence |
| Reviewer | Inspects scenarios, assumptions, and suitability of evidence |
| Operator | Monitors signals, handles anomalies, and maintains recoverability |

One person may hold multiple roles if organizational policy permits. However, never assume the developer modifying code holds authority to accept any business consequence.

If risk exceeds authority or violates a mandatory condition, escalate to the proper level. A sign-off from someone lacking authority does not make the risk valid.

### 8.3. Conditional Acceptance Must Reflect Real State

If a decision depends on enabling control C before operation, then until that condition completes, the status remains pending treatment or pending decision per process.

You can record acceptance of the remaining portion alongside an improvement plan, provided you distinguish:

- Mandatory conditions that must already hold now.
- Ongoing obligations maintained during acceptance.
- Time-bound follow-up actions.
- Milestones or events triggering re-review.

Silence, sprint end, or lack of objections must never be presented as a substantiated acceptance decision.

## 9. Residual Risk Record Template

A record should let someone who missed the review understand the decision:

| Field | Content to Record |
| --- | --- |
| ID and links | Related threat scenario, invariant, change, or incident |
| Scope/baseline | Flow, environment, tenant, provider, and applicable version |
| Remaining scenario | Actor, preconditions, action sequence, and consequence |
| Current controls | Mechanisms, scope, and meaningful configuration |
| Evidence | Source, timestamp, test conditions, and limitations |
| Current assessment | Likelihood, impact, range, uncertainty level |
| Planned measures | Work required, owner, and results to prove |
| Target risk | Forecast post-plan, kept distinct from current state |
| Decision | Response, authorized approver, rationale, and conditions |
| Monitoring | Signals, thresholds, responder, and escalation criteria |
| Review | Expiry or trigger events, status, and change history |

NIST IR 8286A describes bringing scenarios, likelihood, and impact into risk registers to support decisions. See [Identifying and Estimating Cybersecurity Risk for Enterprise Risk Management, Rev. 1](https://csrc.nist.gov/pubs/ir/8286/a/r1/final).

An illustrative record for the example:

```text
ID: RR-REFUND-02
Invariant: one refund decision must not execute again on reprocessing.
Scope: UNKNOWN operations, workers, and replay tools.

Residual part:
- 72-hour replay window exceeds the 24-hour deduplication guarantee
  of the hypothetical contract.

Evidence status:
- Mechanisms in the example are design assumptions.
- Must confirm contract and test post-window paths.
- No real test results exist in this lesson.

Proposed treatment:
- Restrict resends when safe grounds no longer hold.
- Complete and verify outcome-clarification workflow.
- Keep status and budget of unknown items isolated.

Status:
- Pending further treatment/evaluation; not yet an acceptance decision.

Accountable owner:
- Must be assigned per actual organizational process.

Review triggers:
- Deployment evidence available, provider change, retry-window change,
  duplicate payouts observed, or UNKNOWN backlog exceeds SLA.
```

You do not need an ultra-granular scoring scale to expose this gap. What is needed are the scenario, consequences, missing evidence, and accountable owner to proceed.

## 10. Verifying Controls Used to Lower the Assessment

### 10.1. Invariant-Based Verification Matrix

The scenarios below are suggestions for a concrete implementation of the model; this lesson does not report them as already executed.

| Scenario | What Must Be Proven |
| --- | --- |
| Two 800,000 VND requests compete for 1,000,000 VND left | Do not accept both at full amount if policy forbids auto-reducing payload; no orphaned holds |
| Request creation fails after reserving budget | Local data rolls back cleanly |
| Same operation and key retried within allowed contract conditions | One corresponding business effect, despite multiple network calls |
| UNKNOWN operation replayed past guarantee window | Does not blindly resend command; enters designed clarification workflow |
| Request-idempotency record expires | Long-lived business constraint still prevents re-running used decision |
| Worker stops after side effect but before saving outcome | Operation can be found and clarified, not inferred as unexecuted |
| Ops tool replays using a new key | Does not bypass decision/execution constraints |
| Webhook from valid source with wrong order, amount, or currency | Does not falsely transition to succeeded or alter ledger quantities |
| Client sends `approved` flag or alters content post-approval | Backend enforces exact conditions and approved version |
| Support privileges revoked mid-processing | Behavior meets revocation commitment at defined decision point |
| Limit exists on customer API while support path is added | Support path does not bypass limits the model relies upon |
| Reconciliation job delayed or missing input data | Condition is detected and handled responsibly, without arbitrarily releasing UNKNOWN |
| Pause risky tasks triggered | Blocks new work cleanly while handling existing obligations per policy |

If a control is the primary basis for a conclusion, tests must be able to detect when the corresponding guard is missing or misapplied. A test calling only the happy path rarely suffices for claims about logic-attack handling.

### 10.2. Matching Evidence to Environment

In a Java application, policy may pass unit tests while the repository uses non-atomic writes. A provider mock retaining keys forever can mask window-expiry risks in the external system.

Document clearly:

- Database and transaction behavior tested.
- Participating entry points and instances.
- How genuine overlap is created for concurrency tests.
- How timing, timeouts, lost responses, and duplicate messages are simulated.
- Which provider contract clauses are simulated and which still need separate confirmation.
- Data observed after process or component restarts.

Time can be controlled in tests to check before, at, and past deadlines. That does not replace verifying where the external contract starts its clock.

### 10.3. Inspect Outcomes, Not Just Response Codes

A request returning an error may still have caused side effects before failing. A table holding one operation may still correlate to two external refunds.

Inspect state, budget, events, actual actor, and outcomes across relevant boundaries. For execution counts, distinguish:

```text
Number of technical requests
Number of business decisions
Number of accepted operations
Number of external side effects actually occurred
```

They are not necessarily equal. Evidence must match the invariant the conclusion relies on.

## 11. Monitoring Retained Risk

### 11.1. Metrics Must Link to Risk Hypotheses

| Risk Area | Signals to Watch | Response to Define |
| --- | --- | --- |
| Long-lived UNKNOWNs | Oldest operation age, count, and involved amount | Clarifying owner, escalation threshold, and cap on new tasks |
| Replays outside safe conditions | Blocked attempts, call sources, related IDs | Investigate triggering tool or automated path |
| Ledger mismatch with provider | Duplicates, missing entries, or wrong amounts | Reconcile and act based on evidence |
| Grant scope violations | Rejections per customer/order/tenant, ID-swapping behavior | Review authorization and potential account abuse |
| Splitting to evade limits | Aggregates per principal, resource, and window | Re-examine cumulative caps and grant basis |
| Loss of observability | Collector down, missing events, failing queries | Restore evidence and assess impact on decisions |
| Disabled controls or config drift | Differences across environments/tenants/instances | Confirm scope where conclusions still hold |

A pretty dashboard does not prove anyone responds. You need access permissions, accountable owners, escalation paths, and overload-handling procedures.

### 11.2. Using Numbers Accurately

If 95% of operations clarify within 15 minutes, that does not guarantee every operation resolves within 15 minutes. Inspect the tail, the oldest item, and the amount that can keep accumulating.

A low error rate across huge transaction volume can still create major consequences. Conversely, several technical errors may have retried safely without becoming business losses.

Define numerators, denominators, scope, and measurement periods. Distinguish healthy operational metrics from direct evidence of risk.

### 11.3. Preparing Containment Capability

Depending on policy, you may need ways to pause an execution path, revoke grants, narrow new-task scope, or route operations to controlled handling.

Know at which stage stopping takes effect. Commands already sent externally are not automatically recalled just because the app stopped a worker.

Halting processing must also not lose track of pending obligations. Never delete UNKNOWN operations or return budget merely to make pending queues look cleaner.

Such plans can reduce availability or raise operational overhead. Those impacts must be weighed alongside protecting funds and workflow correctness.

### 11.4. Acceptance Requires Review Triggers

Common triggers include:

- Reaching the organization's scheduled review date.
- Controls disabled or key evidence no longer representative.
- Changes to retry windows, contracts, scope, or providers.
- Adding new APIs, workers, support tools, or intervention paths.
- Hitting backlog, loss, or abuse-behavior thresholds.
- Incidents, near misses, or new scenarios invalidating assumptions.
- Changes in accountable individuals or teams.

When acceptance conditions no longer hold, bring the risk back into the decision workflow per process. Never auto-renew old conclusions solely because no new incident was reported.

## 12. Considering Cumulative Risk and Shared Dependencies

### 12.1. Per-Request Caps Are Not Total Loss Bounds

Suppose a privilege allows at most 5,000,000 VND per request. One hundred such requests total 500,000,000 VND if remaining conditions allow.

This figure merely illustrates accumulation, not an actual loss estimate. To state a bound, you need accepted count, timeframe, total budget, principal privileges, and every cash-out path.

A counter capping local request amounts also fails to cap external payouts if replays trigger extra side effects without creating new requests. Controls must cover the quantity that actually produces the consequence.

Daily limits also require defining business day, attribution timestamp, pending-item handling, and period-boundary behavior. Do not use a "has cap" label to conclude across every time window.

### 12.2. Multiple Layers Can Share a Single Point of Failure

Example:

- Customer API and support API both trust a client-sent `owner` field.
- Worker and replay tool both use a buggy key-generation library.
- Business records and investigation logs can both be edited by one admin account.
- Multiple auth checks rely on a cache failing to meet revocation SLAs.

Do not treat these as independent defenses merely because they span multiple layers. Identify shared data sources, admin privileges, and common failure modes.

### 12.3. Separate Risks Can Chain Together

A permission-revocation delay, a broad export feature, and an audit gap can combine into hard-to-detect data exfiltration.

Conversely, the same incident may appear across multiple risk rows. When aggregating impact, avoid double counting or assuming scenarios are independent without evidence.

Low/medium/high labels are not numbers that add directly. Aggregate by asset, threat source, shared conditions, and consequence scope.

## 13. Running a Review Cycle with Clear Outputs

A streamlined process can work as follows:

1. **Lock baseline:** confirm flows, environment, assets, and relevant changes.
2. **Select scenarios:** start from invariants and paths able to break them.
3. **Map controls:** record status, scope, expiry, and dependencies.
4. **Assess evidence:** separate known facts from unsubstantiated claims.
5. **Write residual risk:** describe still-feasible sequences, consequences, and uncertainty.
6. **Compare against criteria:** use organizational thresholds and authority.
7. **Decide response:** assign owners, conditions, and suitable deadlines.
8. **Verify and monitor:** after changes, re-evaluate posture instead of merely closing tickets.

Participation from business, engineering, QA, integrations, and operations catches gaps a single team misses. OWASP places review and validation inside threat modeling, assessing both controls and the model itself. See [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html#review-and-validation).

### Record Status Must Reflect Reality

An illustrative status set could be:

| Status | Meaning |
| --- | --- |
| `NEEDS_EVIDENCE` | Insufficient evidence for a decision |
| `TREATMENT_OPEN` | Remediation plan not yet completed/verified |
| `PENDING_DECISION` | Assessment prepared, awaiting appropriate decision-maker |
| `ACCEPTED_MONITORED` | Valid acceptance decision with monitoring in place |
| `RETIRED` | Scenario no longer applies per evidence, history retained |

This is a teaching convention. Organizations may use different statuses as long as they distinguish the corresponding realities.

An accepted risk still needs monitoring. A scenario should be retired only when assets, operations, or conditions genuinely changed—not merely because a task deadline passed.

## 14. Hasty Conclusions That Skew Reviews

| Hasty Conclusion | What to Re-examine |
| --- | --- |
| "Added transactions so no more races." | Right rows, right invariant, right isolation level, and all write paths? |
| "Idempotency keys kept a week so provider deduplicates a week." | Both mechanisms may have different TTLs and semantics |
| "No incidents seen so likelihood is low." | Are detection capability and observability data sufficient? |
| "Alerts cut losses near zero." | Detect before or after harm; who responds and how fast? |
| "Two approvers means abuse is impossible." | Are independence basis, role assignment, and collusion checked? |
| "Low risk because no exploit proof exists." | Missing evidence does not prove low likelihood |
| "Provider is liable so app has zero risk." | Data, money, operational, and contract impacts still need review |
| "Task closed so risk record closes." | Did treatment, verification, and acceptance actually complete? |
| "Each amount is small so total impact is small." | Can it repeat, split, swap principals, or run across multiple channels? |
| "Accepted once means valid for every release." | Are baseline, scope, and review triggers still true? |

A useful review does more than add severity labels. It must clarify what can still go wrong, the basis for trusting limits, accountable owners, and next actions.

## 15. References

- [NIST CSRC Glossary: Residual risk](https://csrc.nist.gov/glossary/term/residual_risk) — definition of residual risk across NIST sources.
- [NIST SP 800-30 Rev. 1: Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final) — risk assessment, uncertainty, and maintaining risk information.
- [NIST IR 8286A Rev. 1](https://csrc.nist.gov/pubs/ir/8286/a/r1/final) — scenarios, likelihood, impact, and risk registers.
- [NIST IR 8286B-upd1](https://csrc.nist.gov/pubs/ir/8286/b/upd1/final) — prioritizing, responding to, and monitoring risk in an enterprise context.
- [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html) — review and validation in threat modeling.
- [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html) — business rule controls and testing.

The scenarios, amounts, 24/72-hour windows, and record statuses in this lesson are illustrative. When applying them, use your organization's actual contracts, acceptance criteria, data, and authority.
