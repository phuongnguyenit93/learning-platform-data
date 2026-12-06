# Designing Decision Branches When Check Results Deviate from Expectations

> **Chapter:** Runbooks and playbooks  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Objective:** Design decision branches that help responders act consistently when a verification step produces unexpected results, lacks data, or conflicts with another source. This practice transforms runbooks from linear command lists into conditional procedures with evidence, decision authority, stop conditions, escalation, and post-action verification criteria.

This lesson uses the hypothetical **Northstar Tickets** platform. The primary scenario investigates checkout when Payment Adapter times out and a portion of transactions enter an unknown state. Services, thresholds, roles, and figures are training data; in real implementations, replace them with organizationally approved SLOs, incident policies, authority matrices, and recovery procedures.

## 1. Learning outcomes

After this practice lesson, you can:

1. Write a runbook step with entry conditions, actions, expected results, and branches for unexpected outcomes.
2. Distinguish PASS, FAIL, UNKNOWN, STALE, and CONFLICTING results.
3. Verify the check and telemetry source before concluding a service has failed.
4. Design decision trees by impact, scope, dependency, data/security risk, and confidence.
5. Choose safe actions based on risk level, reversibility, and authority.
6. Define stop conditions to prevent harmful retries, rollbacks, or changes.
7. Escalate to the right role when results fall outside authority or expertise.
8. Verify mitigation and recovery using multiple independent signals.
9. Test all branches, including unknown, stale signal, and tool failure branches.
10. Manage version, owner, review date, and feedback after a runbook is used.

## 2. Why do runbooks need decision branches?

Linear runbooks typically assume every command returns the expected result. In real incidents, results can differ because:

- The service actually degraded.
- A dependency failed or responded slowly.
- Telemetry is stale, missing data, or access permissions were lost.
- Synthetic tests broke or checked the wrong cohort.
- One part of the system is healthy while the rest fails.
- Outcomes are delayed or states are not yet determined.
- An action was already taken by another responder.
- A change has side effects or cannot be safely rolled back.

If a runbook only says “if error, restart”, responders can destroy evidence, expand blast radius, or mask the cause. Decision branches must specify **what is observed, what evidence is sufficient, who has authority to decide, which actions are permitted, and when to stop**.

## 3. Northstar Tickets context

Northstar Tickets checkout calls Booking API, Payment Adapter, and an external payment provider. A synthetic check reports a timeout. The aggregate dashboard also shows checkout completion dropping, though the Payment Adapter dashboard lags by one window.

The responder needs to answer:

- Is the synthetic check valid and fresh?
- Is the failure confined to the synthetic path or are real users also impacted?
- Is Payment Adapter actually timing out or is the dashboard stale?
- Were timed-out transactions processed by the provider or not?
- Is it safe to retry?
- When should the Incident Commander, Payment Owner, Data Owner, or Security Lead be paged?
- Under what conditions is enabling fallback permitted?
- When is there enough evidence to confirm recovery?

The exercise does not assume every question has an immediate answer. Good runbooks include branches for unknowns and assign ownership to close uncertainty.

## 4. Standard result states

Use a consistent vocabulary so responders do not invent their own interpretations of results.

| State | Meaning | Default handling |
| --- | --- | --- |
| **PASS** | Check valid, data fresh, result within expected range | Record evidence; proceed to next step or verify independently if needed |
| **FAIL** | Check valid, data fresh, result violates defined condition | Assess impact/scope; take the fail branch |
| **UNKNOWN** | Insufficient evidence to conclude pass or fail | Hold unknown state; find alternate source and owner |
| **STALE** | Data exceeds freshness threshold or timestamp is untrustworthy | Do not use as evidence of current state |
| **CONFLICTING** | Two valid sources return differing results | Compare cohort, time window, semantics, and source owners |
| **NOT APPLICABLE** | Condition does not apply to current service/environment | Record reason; do not treat as pass |
| **TOOL ERROR** | Tool/permission/query failed before checking the service | Separate tooling/access issues from service failure |

Do not fold UNKNOWN, STALE, or TOOL ERROR into PASS. “No errors seen” does not equal “proven healthy”.

## 5. Anatomy of a decision branch

Each step can be written using this structure:

1. **Purpose:** what question does this step help answer?
2. **Preconditions:** what conditions must be true before running?
3. **Check:** what verification is performed?
4. **Expected result:** what value or range is normal?
5. **Validity gate:** is data fresh, with sufficient coverage and right cohort?
6. **Branch conditions:** where to go on pass/fail/unknown/stale/conflicting?
7. **Action:** permitted action in that branch.
8. **Authority:** which role decides or approves?
9. **Stop condition:** what forces halting?
10. **Verification:** what evidence confirms the action worked?
11. **Escalation:** when and which role to call?
12. **Record:** what to log in the incident timeline/decision log?

### 5.1. Single-step template

```yaml
step_id: "CHK-03"
title: "Verify checkout completion"
purpose: "Determine whether customer checkout is currently degraded"
preconditions:
  - "Incident ID is known"
  - "Production dashboard access is available"
  - "Cohort and time window are defined"
check:
  source: "business-sli/checkout-completion"
  query_window: "last_10m"
  cohort: "eligible checkout attempts by region"
expected:
  state: "PASS"
  condition: "completion rate remains within the approved SLO band"
validity:
  freshness_max_seconds: 120
  minimum_sample_size_ref: "slo/checkout/minimum-sample"
branches:
  - when: "PASS"
    action: "Record result and compare with synthetic journey"
    next: "CHK-04"
  - when: "FAIL"
    action: "Capture impact and open service-degradation branch"
    next: "BR-FAIL-01"
  - when: "UNKNOWN or STALE"
    action: "Do not infer recovery; validate telemetry and alternate source"
    next: "BR-UNKNOWN-01"
  - when: "TOOL ERROR"
    action: "Escalate observability/access issue and use approved fallback source"
    next: "BR-TOOL-01"
owner_role: "service-oncall"
escalation_role: "incident-commander"
stop_if:
  - "Query targets the wrong environment or cohort"
  - "Source freshness cannot be established"
record:
  fields: [timestamp_utc, source_ref, cohort, result, confidence, owner]
```

This is an illustrative schema, not a mandatory format for a specific runbook tool. What matters is that every branch has a destination and owner; never leave responders facing “if abnormal, handle appropriately”.

## 6. General decision flow

```mermaid
flowchart TD
    A[Start check] --> B{Preconditions valid?}
    B -- No --> C[Stop and fix scope/access]
    B -- Yes --> D[Run check]
    D --> E{Result state}
    E -- PASS --> F{Independent signal agrees?}
    F -- Yes --> G[Record pass and continue]
    F -- No --> H[Investigate conflicting signals]
    E -- FAIL --> I[Validate source and reproduce safely]
    I --> J{User impact confirmed?}
    J -- Yes --> K[Assess severity and contain]
    J -- No --> L[Check monitor/test defect]
    E -- UNKNOWN --> M[Keep unknown; seek alternate evidence]
    E -- STALE --> N[Refresh source or use approved fallback]
    E -- TOOL ERROR --> O[Escalate tooling/access path]
    H --> P[Assign owner and next review]
    K --> Q[Verify mitigation and recovery]
    L --> P
    M --> P
    N --> P
    O --> P
    G --> R[Next runbook step]
```

The decision flow must provide a terminal path or handoff for every state. No branch may default to running destructive actions automatically.

## 7. Checking validity before interpreting results

Before trusting a result, check:

- Right service, environment, region, and tenant/cohort?
- Right query, metric semantics, and denominator?
- Are event and data timestamps within the target time window?
- Is the source fresh per the defined threshold?
- Is sample size sufficient to conclude?
- Is the monitor firing due to maintenance, deployment, or test data?
- Are credentials/permissions sufficient to read the source?
- Were there recent changes to dashboards, alert rules, or labels?
- Does an independent source corroborate?

### 7.1. Validity decision table

| Observation | Conclusion | Branch |
| --- | --- | --- |
| Right query, fresh source, sufficient sample | Result valid | Evaluate PASS/FAIL |
| Query hits wrong region or staging | Result does not represent production | Stop, fix scope, re-run |
| Dashboard last updated past freshness threshold | STALE | Find telemetry owner/alternate source |
| Sample size below minimum | UNKNOWN | Extend time window per policy or use synthetic |
| Access denied | TOOL ERROR | Call access owner; do not assume service healthy |
| Synthetic test uses expired account | Test invalid | Fix test identity via approved process |
| Two dashboards use different denominators | CONFLICTING | Normalize cohort/time window before comparing |

Do not alter alert thresholds to make results look normal. If a monitor defect is found, log it as an observability issue and preserve evidence.

## 8. Branch when result is PASS

PASS on one check only proves that check's condition at the tested time and cohort.

1. Record timestamp, source, cohort, and result.
2. Check whether an independent check is needed.
3. If signals align, proceed to the next step.
4. If user reports or another SLI still fail, take the CONFLICTING branch.
5. If monitoring post-mitigation, maintain the stability window and reopen triggers.
6. Do not close the incident from a single health endpoint or synthetic success.

Example: HTTP 200 from Booking API does not prove payment capture succeeded or the booking was committed properly.

## 9. Branch when result is FAIL

FAIL must be verified before risky actions.

1. Verify source validity and time window.
2. Corroborate with independent metrics, synthetics, or user/business signals.
3. Determine cohort, duration, blast radius, and trend.
4. Check data/security/financial overrides.
5. Select severity per impact policy.
6. Call IC/domain owner if thresholds are met.
7. Execute only mitigation within the runbook and authority.
8. Record decision, action owner, risk, and verification gate.

If severe impact is already clear, do not delay declaring an incident to finish every verification check. Collect evidence in parallel with response.

## 10. Branch when result is UNKNOWN

UNKNOWN is a valid state, not a mistake by the responder. What to avoid is turning unknown into pass or fail without basis.

Examples:

- Payment provider timed out; unknown whether transaction captured.
- Dashboard has no data because collector lost connectivity.
- Request succeeded but lacks a transaction reference to reconcile.
- Only one synthetic probe failed; unknown whether real users are impacted.
- Log retention insufficient to verify a time interval.

Procedure:

1. Keep state UNKNOWN in the record.
2. Document clearly what is unknown and why.
3. Do not retry transactions or clear state if doing so risks duplicates/loss.
4. Call the owner of the relevant source/domain.
5. Use approved alternate evidence.
6. Set deadline/next review and escalation triggers.
7. If plausible harm is high, take a conservative response per policy even if scope is incomplete.

### 10.1. Unknown payment outcome

| Provider result | Internal state | Action |
| --- | --- | --- |
| Provider confirms capture, booking not committed | Financial outcome confirmed, booking inconsistent | Do not retry charge; Data/Payment Owner reconciles and executes approved recovery |
| Provider confirms no capture | Payment failed | Retry only via idempotency/approved flow |
| Provider request timed out, no lookup result | UNKNOWN | Hold pending; query by transaction reference via official channel |
| Provider/ledger sources conflict | CONFLICTING | Halt automatic retries for cohort; open reconciliation workstream |
| Provider status source stale | STALE | Do not conclude; escalate partner liaison |

Do not instruct users to retry payment while outcome is unknown unless verified idempotency and reconciliation exist.

## 11. Branch when result is STALE

Stale data can produce false recovery or false alarms.

1. Record sample timestamp and last-updated timestamp.
2. Compare against the metric/source freshness threshold.
3. Check collector, ingestion pipeline, and dashboard refresh.
4. Find an alternate source with clear ownership.
5. If all sources are stale, open an observability workstream.
6. Do not downgrade or resolve merely because charts stopped updating errors.
7. Reassess once telemetry returns and a full sample window is available.

Example: checkout dashboard freezes at 100% success, but last refresh was 12 minutes ago; freshness policy is 2 minutes. The result is STALE, not PASS.

## 12. Branch when two sources conflict

When synthetic fails while business SLI passes, or dashboard A shows healthy while dashboard B shows errors:

- Compare journey, cohort, region, environment, and time window.
- Check sample size and freshness.
- Check semantics: does request success equal transaction success?
- Check if one source uses caching or sampling.
- Call data/source owners to explain the discrepancy.
- Record both sources and confidence; do not silently pick the convenient source.
- Assign an owner and review time.

### 12.1. Conflict resolution matrix

| Source A | Source B | Resolution question |
| --- | --- | --- |
| Synthetic fail | Business SLI pass | Are synthetic account/test path valid? Is SLI masking a small cohort? |
| HTTP 200 | Payment outcome unknown | Is API availability being confused with financial correctness? |
| Dashboard healthy | Alert firing | Is dashboard stale or querying a different cohort? |
| Pod Ready | User journey fail | Does the readiness probe reflect business readiness? |
| Provider status healthy | Adapter timeouts rising | Is status page delayed or reflecting a different region? |
| No errors in logs | Customers report errors | Is logging coverage/sampling missing the path? |

## 13. Branch when tool or access fails

A tool error does not prove the service failed, nor does it prove the service is healthy.

1. Record exact tool, query, permission, and timestamp.
2. Check if the error affects one person or the entire observability platform.
3. Do not share credentials to ask someone else to run it for you.
4. Call the tool/access role owner.
5. Use approved fallback, e.g., alternate dashboard or synthetic source.
6. If no independent source exists, hold UNKNOWN and note the confidence gap.
7. Log the observability/access issue in the incident record and post-incident actions.

Do not use personal accounts, paste tokens into chat, or disable access controls to bypass tool errors.

## 14. Designing branches by scope and blast radius

After confirming FAIL, determine the scope:

| Scope | Question | Action |
| --- | --- | --- |
| Single pod/instance | Are other replicas serving? Is there a node-local issue? | Compare instances and capacity |
| Single zone/region | Is dependency or routing concentrated? | Page regional/service owner; check failover |
| Single tenant/cohort | Is there a critical tenant or separate contract? | Record cohort; call Business Owner if needed |
| Multiple services | Is there a shared dependency or platform issue? | Open cross-service coordination and IC |
| Unknown scope | Telemetry missing coverage? | Do not claim small scope; find alternate source |

Do not infer blast radius from alert count. One alert can represent many cohorts; many alerts can share one failure mode.

## 15. Branching by action risk level

Every runbook action needs to be classified:

| Action type | Example | Condition |
| --- | --- | --- |
| **Read-only** | View status, events, dashboards, authorized logs | Permitted within granted access scope |
| **Low-risk reversible** | Pause promotion, shift traffic via approved control | Needs owner/authority and verification |
| **High-risk change** | Restart multiple replicas, disable dependency, regional failover | Needs approval, impact assessment, and rollback/compensation plan |
| **Destructive/irreversible** | Delete data, reset state, replay payments, schema rollback | Not automated in generic runbooks; requires domain authority and specialized procedure |

Do not put a command with side effects inside a generic “if fail” branch. Explicitly state scope, preconditions, approval, and post-check.

## 16. Stop conditions and escalation

Responders must halt the current branch if:

- Environment or target is uncertain.
- Check results are invalid/stale with no alternate source.
- Action risks data loss, duplicate payments, or security exposure.
- Blast radius exceeds runbook scope.
- Required authority is not assigned.
- Runbook version does not match current service/release.
- A prior action's result is unverified.
- Two owners give conflicting instructions.
- Tool is running against an unintended production scope.
- Signs of a security incident requiring evidence preservation appear.

Escalate to the appropriate role:

| Trigger | Recipient |
| --- | --- |
| Severity/impact exceeds threshold | Incident Commander / duty manager |
| Payment outcome unknown | Payment Owner + Data Owner |
| Suspected unauthorized access | Security Incident Lead |
| Privacy/regulated data concern | Privacy/Legal per policy |
| Dependency/vendor issue | Dependency Owner / Vendor Liaison |
| Telemetry stale or missing | Observability Owner |
| Action exceeds authority | Service Owner / Change Authority |

Stopping does not mean abandoning the incident. Record the state, keep ownership, and proceed via a safe branch/escalation.

## 17. Sample decision table for a checkout incident

| Check | PASS | FAIL | UNKNOWN/STALE/CONFLICTING |
| --- | --- | --- | --- |
| Synthetic checkout | Check business SLI and payment outcome | Verify cohort, impact, and severity | Verify account, source freshness, alternate probe |
| Checkout completion SLI | Continue dependency checks | Open impact branch, page service owner per threshold | Call observability owner, keep impact unknown |
| Payment Adapter timeout | Check provider/transaction correctness | Page Payment Owner, identify pending transactions | Do not retry; reconcile with provider/ledger |
| Booking commit | Check booking/payment consistency | Data Owner checks mismatch | Hold transaction state unknown |
| Notification queue | Check age and drain rate | Assess customer communication delay | Check telemetry/queue source |
| Recovery synthetic | Check stability window and SLI | Continue mitigation | Do not resolve; verify telemetry |

## 18. Runbook example: checkout timeout

### 18.1. Preflight

- Confirm incident ID and service.
- Confirm production environment/region in dashboard.
- Record UTC timestamp.
- Identify current severity and IC.
- Check recent changes/releases.
- Do not retry payments or restart before knowing transaction states.

### 18.2. Step 1 — Check synthetic checkout

**Expected:** synthetic journey completes and receives a valid transaction state within approved latency budget.

- PASS: check business SLI and cohort; proceed to step 2.
- FAIL: verify synthetic account/test data; compare with business SLI. If valid failure, open impact branch and page service on-call.
- UNKNOWN: verify test account, secret expiry via owner, and synthetic runner; do not treat as service pass.
- STALE: check last-run timestamp and runner health; find an independent source.
- TOOL ERROR: open observability/tooling branch; do not modify production service based solely on a tool error.

### 18.3. Step 2 — Check business SLI

**Expected:** checkout completion stays within SLO band for the right cohort/time window.

- PASS: check payment correctness; synthetic failure may be just a test-path issue.
- FAIL: calculate affected attempts/users; determine region/tenant and trend; IC assesses severity.
- UNKNOWN/STALE: record confidence gap; call Observability Owner; hold incident state.
- CONFLICTING: compare denominators and semantics across sources; do not use a global average to hide a specific cohort.

### 18.4. Step 3 — Check payment outcome

**Expected:** every attempt has a determined state by transaction reference.

- All confirmed success: check booking commit and notifications.
- All confirmed failed: retry only via approved idempotent flow.
- Unknown: halt automatic retries for the affected cohort; Payment/Data Owner reconciles.
- Conflict: hold state pending, preserve evidence, and escalate.
- Security signal: bring Security Incident Lead into workstream; do not wait for reconciliation to finish.

### 18.5. Step 4 — Select mitigation

Options considered only per approved playbook:

- Pause release promotion if a change is rolling out and shows credible correlation.
- Enable alternate payment route if capacity, correctness, and authority are verified.
- Rate limit or disable a path if policy permits and impact assessment is clear.
- Escalate to provider if external dependency shows failure signs.
- Do not bulk-restart/retry while transaction outcomes are unclear.

Record decision ID, approver, executor, scope, expected effect, risk, rollback/compensation plan, and verification gate.

### 18.6. Step 5 — Verify recovery

Recovery requires multiple pieces of evidence:

- Synthetic checkout succeeds across stability window.
- Business SLI returns to target in the right cohort.
- Payment outcomes classified; no unknowns exceeding policy.
- Booking commit and notification consistency verified.
- Queue age/drain rate returns to target.
- Telemetry fresh with full coverage.
- No unowned security/data residuals.

If a gate fails, keep the incident in monitoring/recovering or keep a separate workstream open per policy.

## 19. Decision record template for an abnormal branch

```yaml
decision_id: "D-UNKNOWN-01"
incident_id: "INC-TRAINING-006"
step_id: "PAYMENT-OUTCOME-CHECK"
result_state: "UNKNOWN"
observed_at_utc: "2026-12-01T09:15:00Z"
source_ref: "payment-adapter/transaction-lookup"
cohort: "region-a / affected checkout attempts"
verified_facts:
  - "Provider request timed out"
  - "No definitive provider outcome returned"
unknowns:
  - "Whether provider captured the payment"
action:
  - "Hold automatic retry for the affected transaction cohort"
  - "Request reconciliation using the approved transaction reference"
authority:
  decision_owner_role: "payment-service-owner"
  consulted_roles: ["data-owner", "incident-commander"]
stop_conditions:
  - "Do not submit a new charge while the prior outcome is unknown"
next_review_at_utc: "2026-12-01T09:25:00Z"
verification:
  expected_evidence: "Provider/ledger outcome reconciled for each transaction"
```

Decision records must separate facts from unknowns. If policy requires dual approval, record both approvals and timestamps.

## 20. Writing clear branch conditions

Avoid vague phrasing such as:

- “If result is abnormal, handle it.”
- “If service looks fine, continue.”
- “If there is an issue, roll back.”
- “If unclear, retry.”

Rewrite as observable conditions:

- “If checkout completion is below the approved threshold for two consecutive windows and sample size meets minimum, go to BR-IMPACT-01.”
- “If dashboard last refresh exceeds 120 seconds, mark STALE and do not use as recovery evidence.”
- “If provider outcome is UNKNOWN, do not send a new charge for that transaction reference; go to reconciliation.”
- “If all replicas are Ready yet synthetic checkout still fails, check business path and dependencies; do not treat readiness as recovery.”
- “If rollback could reverse a schema/data migration, stop generic rollback and call Data/Service Owner.”

Conditions must state metric, cohort, time window, source, and threshold reference. Production thresholds must come from approved policy/SLOs, not invented mid-incident.

## 21. Runbook test matrix and branch coverage

A runbook is only considered usable when critical branches have been tested.

| Test ID | Injected result | Expected branch | Expected behavior |
| --- | --- | --- | --- |
| RB-01 | PASS, fresh, correct cohort | PASS | Record evidence and continue |
| RB-02 | FAIL, corroborated by SLI | FAIL | Impact assessment and escalation |
| RB-03 | UNKNOWN payment outcome | UNKNOWN | No retry; reconciliation |
| RB-04 | Dashboard stale | STALE | Alternate source/observability owner |
| RB-05 | Synthetic account expired | TOOL/TEST ERROR | Fix test path via owner |
| RB-06 | Synthetic fail, SLI pass | CONFLICTING | Compare cohort, test validity, and source |
| RB-07 | One region fails, others pass | SCOPE LIMITED | Regional impact branch |
| RB-08 | Security signal during service failure | SECURITY OVERRIDE | Security lead and evidence handling |
| RB-09 | Rollback target incompatible | STOP | Do not roll back; recovery authority |
| RB-10 | Recovery endpoint pass, payment unknown | PARTIAL RECOVERY | Do not resolve entire incident |

### 21.1. Branch coverage checklist

- [ ] Every result state has a clear branch.
- [ ] Every branch has a next step or terminal/handoff state.
- [ ] No branch automatically executes destructive actions.
- [ ] Tests exist for stale telemetry and tool failures.
- [ ] Tests exist for conflicting sources.
- [ ] Tests exist for security/data overrides.
- [ ] Stop conditions and escalation owners exist.
- [ ] Recovery verification and reopen triggers exist.
- [ ] Access permissions tested for responder/backup.
- [ ] Owner confirms active runbook version.

## 22. Testing runbooks via tabletop

Run injects sequentially; the facilitator does not reveal the next result before the learner chooses a branch.

| Mark | Inject | Question |
| --- | --- | --- |
| T+0 | Synthetic checkout FAIL | Is the test valid? Who verifies? |
| T+2 | Business SLI dashboard STALE | Can impact be concluded? |
| T+4 | Alternate SLI shows 12% checkout attempts fail | What cohort and severity? |
| T+6 | Payment provider request timeout | Should we retry? |
| T+8 | Provider lookup has no outcome yet | Which UNKNOWN branch applies? |
| T+10 | Data Owner confirms 30 transactions need reconciliation | Who owns the action? |
| T+12 | Another region still PASS | How is blast radius described? |
| T+15 | Fallback route has 40% capacity left | What are enablement and stop conditions? |
| T+20 | Synthetic PASS but payment unknowns still open | Can we resolve? |
| T+25 | Dashboard refreshes and SLI stabilizes | Which recovery gates have passed? |

Learners must read back decision, authority, owner, risk, and next update after each key branch.

## 23. Runbook and playbook governance

Every runbook needs metadata:

| Field | Meaning |
| --- | --- |
| Runbook ID / version | Stable identifier and version |
| Service / environment | Scope of applicability |
| Owner role | Role accountable for content |
| Approver role | Role approving changes |
| Preconditions | Permissions, access, tools, maintenance state |
| Risk classification | Read-only/reversible/high-risk/destructive |
| Dependencies | Dashboards, vendors, services, identities |
| Last reviewed / next review | Inspection dates |
| Test evidence | Branch/tabletop test results |
| Related incident patterns | Observed failure modes |

Review the runbook when services, APIs, dependencies, alerts, access models, vendors, recovery strategies, or incident policies change. A runbook not tested after major changes must be marked limited or unverified.

## 24. Versioning and post-use feedback

After every runbook use:

1. Record runbook ID/version in the incident record.
2. Record which steps were used and which branches selected.
3. Record missing, inaccurate, or unexecutable branches.
4. Log actions needed to fix the runbook.
5. Owner updates draft and reviews with domain authority.
6. Test new and adjacent branches.
7. Publish new version; retain old version per retention.
8. Notify responders and update links from alerts/catalog.
9. Set next review date.

Do not edit production runbooks directly during an incident without version/change control. If an emergency correction is needed, clearly record temporary instructions, approver, expiry, and the owner accountable for normalizing after the incident.

## 25. Metrics for evaluating decision branch quality

| Metric | Measurement | Meaning |
|---|---|---|
| Branch completion rate | Branches with clear next step/owner / total branches | Completeness |
| Unknown handling coverage | Passing unknown/stale/conflict tests / total respective tests | Ability to handle missing data |
| Unsafe action rate | Actions beyond authority or missing preconditions | Guardrail quality |
| Decision time | From check result to owned decision | Decision speed |
| Rework rate | Branches needing redo due to missing/wrong guidance | Clarity |
| Escalation correctness | Cases calling the right domain/authority | Routing quality |
| Recovery verification completeness | Verified gates / mandatory gates | Recovery verification quality |
| Runbook freshness | Runbooks within review and test cadence | Currency |
| First-time usability | New responders choosing right branch in drills | Ease of use |

Do not optimize decision time by skipping validity or approval gates. Fast but wrong branches can increase incident impact.

## 26. Anti-patterns when designing branches

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Only pass/fail | Unknowns and tool errors misinterpreted | Add UNKNOWN/STALE/CONFLICTING/TOOL ERROR |
| “If fail, restart” | Side effects and lost evidence | Verify impact, authority, and reversibility |
| Not checking source freshness | Using old data to resolve/downgrade | Freshness gate and alternate source |
| Branch without owner | Work gets dropped | Attach role owner and escalation |
| Missing stop condition | Responder continues past authority | Clear stop triggers and authority paths |
| Single check decides whole incident | False positive/false recovery | Corroborate with user/business signals |
| Retrying payment when outcome unknown | Duplicate charge | Hold retries and reconcile |
| Rollback ignoring migrations | Data incompatibility | Recovery authority and compatibility check |
| Not testing rare branches | Runbook unusable when needed | Tabletop injects and branch coverage |
| Unversioned runbook | Old guidance still used | Owner, version, review date, and test evidence |

## 27. Practice A — Design a decision tree for a check

Pick a check from a practice service, such as checkout completion, queue age, API health, or replication lag.

Fill in:

- Purpose and preconditions.
- Source, query, cohort, time window.
- Expected result and freshness threshold.
- PASS/FAIL/UNKNOWN/STALE/CONFLICTING/TOOL ERROR branches.
- Action, owner, authority, and next step.
- Stop conditions and escalation.
- Verification and record fields.
- Test cases for each branch.

Do not invent production thresholds. Reference approved SLOs or policies.

## 28. Practice B — Convert a linear runbook into a branched runbook

Original runbook:

1. Check checkout.
2. If error, restart Payment Adapter.
3. Check again.
4. If still error, roll back.
5. If green, resolve.

Rewrite it to handle:

- Invalid synthetic test.
- SLI failing while dashboard is stale.
- Unknown payment outcome.
- One region fails while another passes.
- Security signal appears.
- Rollback target incompatible.
- Service endpoint healthy while business journey fails.
- Recovery signal passes while reconciliation is incomplete.

Each branch must include owner, authority, risk, next step, and verification.

## 29. Practice C — Review a dangerous branch

Old branch:

“Payment request timeout → retry request → if timeout again, restart adapter.”

Analyze:

1. Does a timeout prove the provider did not capture?
2. Is the idempotency key preserved across retries?
3. Can the transaction reference be looked up?
4. Does restarting the adapter lose in-flight state?
5. Who owns the retry decision?
6. Could it cause duplicate charges or lose reconciliation evidence?
7. What stop conditions should be added?
8. What test cases are needed before publishing the runbook?

Rewrite the branch according to the transaction state machine and approved authority.

## 30. Deliverables and rubric

### 30.1. Artifacts to submit

1. One decision tree for the chosen service/check.
2. Runbook step template with validity gate.
3. Decision table for PASS/FAIL/UNKNOWN/STALE/CONFLICTING/TOOL ERROR.
4. Checkout incident branch map.
5. Sample decision record for UNKNOWN.
6. Stop/escalation matrix.
7. Branch test matrix with at least 10 cases.
8. Tabletop results.
9. Runbook metadata/version record.
10. Three improvement actions with owners and acceptance criteria.

### 30.2. Rubric

| Competency | Weight | Passing criteria |
| --- | ---: | --- |
| Branch completeness | 20% | Branches exist for expected, unexpected, and missing data |
| Signal validity | 15% | Source, freshness, cohort, and sample are verified |
| Safety/authority | 20% | Stop conditions, approvals, and risks are clear |
| Impact and escalation | 15% | Scope, severity, and domain owners are appropriate |
| Recovery verification | 15% | Multiple independent gates, residuals, and reopen triggers |
| Testing/governance | 15% | Branch coverage, version, owner, and review date |

Mandatory requirement: never treat UNKNOWN/STALE as PASS; never automatically retry transactions with unknown outcomes; never perform high-risk/destructive actions outside authority.

## 31. Troubleshooting

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Runbook unclear which branch to take | Ambiguous conditions or missing states | Rewrite predicates and add UNKNOWN |
| Two responders take different branches | Unclear metric semantics/cohort | Define source, window, and owner |
| Dashboard green while user reports fail | SLI does not cover cohort/journey | Use synthetic/business signals and check scope |
| Dashboard not updating | Telemetry pipeline error | Mark STALE, call observability owner |
| Payment retry causes duplicates | Unknown outcome treated as failure | Halt retries and reconcile idempotency/ledger |
| Rollback worsens service errors | Schema/compatibility unchecked | Use recovery authority, forward-fix if approved |
| Escalation branch unstaffed | Missing owner/backup | Add roles and test paging |
| Recovery gates inconsistent | Only technical health checks | Add business/data/security gates |
| Runbook differs from reality | Service changed without doc review | Update version and run branch regression tests |
| Incident resolved prematurely | One passing check used for all gates | Keep residual workstreams and reopen triggers |

## 32. Takeaways

A trustworthy runbook must tell the responder what they are checking, what results are considered valid, and what to do when results deviate from expectations. Distinguish PASS, FAIL, UNKNOWN, STALE, CONFLICTING, and TOOL ERROR; verify source, freshness, cohort, and sample before concluding. Every branch needs action, owner, authority, stop condition, escalation, verification, and record fields. In particular, never turn a timeout into a reason to retry transactions when outcomes are unclear, never roll back without confirming compatibility, and never resolve from a single health endpoint. Test rare branches with tabletops, maintain version/owner/review dates, and update after every incident. The goal is to help responders choose safe, explainable, evidence-backed actions, even when the system does not return the expected result.
