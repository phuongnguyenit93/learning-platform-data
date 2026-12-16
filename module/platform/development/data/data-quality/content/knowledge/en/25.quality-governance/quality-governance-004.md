# Designing Rule Proposal, Approval, and Retirement Workflows

## 1. Why Must a Data Quality Rule Be Governed Like a Risk-Bearing Change?

A **DATA_QUALITY** system can evaluate completeness, validity, accuracy, consistency, uniqueness, and timeliness using SQL, Java, profiling, business rules, and pipeline monitoring. Yet a syntactically valid rule can still cause severe consequences when **enabled, threshold-adjusted, paused, or retired**:

- Raising the `NULL` allowance from 1% to 20% can make source data look "greener" while actual completeness remains unchanged.
- Changing `order_id` uniqueness from per-`tenant` to global can falsely block two legitimate orders across two tenants.
- Turning off a monetary reconciliation rule right when it detects an incident strips away the last line of defense.
- A rule reading an incomplete customer reference snapshot can emit millions of false `UNKNOWN_CUSTOMER` errors.
- Changing `quantity > 0` to `quantity >= 0` can alter business contracts with billing and fulfillment.
- Retiring a rule after a schema migration may be valid, **yet requires verified replacement coverage, consumer impact assessment, and audit history**.

Thus the question is not just *"Does the SQL/Java run?"*, but also:

> **Who is authorized to change a rule, what evidence proves the change is sound, when does it take effect, who is accountable for downstream impact, and how do we prove the old rule was retired safely?**

**Quality governance** establishes an evidence-backed decision mechanism; **rule testing** verifies technical behavior; **operations/monitoring** tracks runtime outcomes. All three are related, yet none replaces the others.

### 1.1. Learning Objectives

After this lesson, you can:

1. Model the **`DRAFT → PROPOSED → REVIEWED → APPROVED → SCHEDULED → ACTIVE → SUNSETTING → RETIRED`** lifecycle, alongside **`REJECTED`**, **`EMERGENCY_PAUSED`**, and **`SUPERSEDED`** where applicable.
2. Define **roles, approval responsibilities, Separation of Duties (SoD)**, and final accountability, including compensating controls for small teams.
3. Author a **rule change proposal** specifying purpose, scope, population/denominator, SQL/Java logic, data lineage, criticality, tests, downstream impact, rollback, and evidence.
4. Distinguish **version changes**, **threshold adjustments**, **severity changes**, **emergency pauses**, **sunsetting**, and **retirement**, rather than calling every state "disabled".
5. Design **approval gates**: owner/approver, test oracle, privacy, consumer notification, reference readiness, rollout/rollback, and replacement coverage.
6. Practice a suite of **10 synthetic change requests** with **4 eligible approvals and 6 mandatory blocks**, backed by an independent expected oracle.
7. Implement the sample policy in **PostgreSQL CTEs** and **Java 17**, verifying exact decision codes, reasons, and authorities—not just counting approvals.
8. Establish auditing, telemetry, release gates, emergency controls, impact analysis, incident handling, and governance effectiveness metrics.

### 1.2. A Rule Change Has Two Independent Planes

```mermaid
flowchart LR
    A["Proposed rule change"] --> B["Governance review"]
    B --> C{"Approval gates"}
    C -->|"BLOCK / REQUEST_CHANGES"| D["Fix proposal; no rollout"]
    C -->|"APPROVED"| E["Schedule effective version"]
    E --> F["Technical deployment + attestations"]
    F --> G["Monitor rule outcomes / consumer impact"]
    G --> H{"Continue / rollback / sunset?"}
    H -->|"Continue"| G
    H -->|"Rollback or emergency pause"| I["Controlled mitigation + audit"]
    H -->|"Retire"| J["Replacement/impact evidence"]
    J --> K["Archive evaluation history"]

    L["Data plane: source → evaluation → DQ findings"]
    F --> L
    L --> G
```

An `APPROVED` request in the **control plane** is not automatically `ACTIVE` in the **data plane**. You must verify deployment/version, effective timestamp, live evaluator heartbeat, source coverage, and consumer outcomes. Similarly, `RETIRED_APPROVED` does not mean the runtime has stopped executing or that historical results may be deleted.

## 2. Governance Vocabulary: Rule, Version, Scope, Decision, and Evidence

### 2.1. Identifying a Rule Properly from the Start

A rule needs a durable logical identifier plus a version:

```text
rule_id: DQ-REQUIRED-CUSTOMER
rule_version: 1.0.0
dimension: COMPLETENESS
dataset: orders
source: ORDER_API
tenant_scope: tenant-group-A
grain: logical_order_event
population: finalized orders expected by manifest
field: /customerId
predicate: customerId IS NOT NULL
action_on_fail: quarantine + source-owner notification
severity: CRITICAL
window: 5 minutes
effective_from: 2026-12-11T00:00:00Z
effective_to: null
```

This is an **illustrative contract**, not a live enabled rule. `rule_id` does not substitute for `rule_version`. Switching from a null check to nonblank/trim/canonicalization or changing denominator logic can alter downstream obligations even if the rule name stays identical.

A complete identity for **one evaluation result** typically requires:

```text
(environment, source, tenant, dataset,
 rule_id, rule_version, policy_version,
 execution_run_id, input_snapshot_id,
 reference_snapshot_id, window_start, window_end)
```

Depending on grain and contract, it also requires partition, entity identity, event version, and rule applicability/waiver context. If a dashboard merges v1 and v2 results without recording effective versions, apparent quality improvements or drops may **reflect rule edits rather than data shifts**.

### 2.2. Change Operations Are Not All Alike

| Action | Meaning | Key Controls |
|---|---|---|
| `NEW` | Introduce a new rule into the catalog, test, and propose activation. | Business meaning, owner, baseline, false-positive risk, initial rollout. |
| `CHANGE` | Modify predicate, threshold, population, severity, or behavior. | Semantic diff, regression/negative controls, compatibility, versioning. |
| `REPLACE` | Have a new rule version succeed an old rule within a specific scope. | Equivalent coverage, cutover/rollback, avoiding overlap or gaps. |
| `EMERGENCY_PAUSE` | Temporarily suspend **evaluation/blocking/notification** within bounded scope and time. | Incident, fallback, time limit, approver, post-incident review. |
| `SUNSET` | Announce upcoming rule retirement, run dual-run/monitoring, define exit criteria. | Consumer notices, replacement schedule, evidence, owner. |
| `RETIRE` | Permanently end rule/version enforcement within approved scope. | Replacement/coverage, terminal state, history retention, dashboard annotation. |
| `REJECT` | Deny the proposal. | Reason code and resubmission path. |

Some systems separate **disable evaluation**, **disable blocking**, and **disable notification**. These are **three distinct actions**: muting pagers must never turn `rule_outcome` into `PASS`, disabling blocking must never delete findings, and pausing the evaluator must create `NOT_EVALUATED` gaps in coverage.

### 2.3. Rule Policies and Exceptions/Waivers Must Be Versioned Separately

A defective record may receive a **time-bounded blocking exemption** via an approved waiver while the rule itself preserves its logic and state:

```text
rule_outcome=FAIL
waiver_status=APPROVED_FOR_SCOPE_UNTIL_2026-12-12
publication_decision=ALLOW_WITH_EXCEPTION
audit=scope + reason + approver + cutoff
```

Never edit a rule to return `PASS` for all records to simulate an exemption. **Rule result** is an observation; **waiver** is a controlled business decision; **release gate** evaluates both. Once the waiver expires, prior logic must resume across the exact scope with zero permanent exemptions.

## 3. Roles and Separation of Duties

### 3.1. Typical Roles

| Role | Primary Responsibility | Must Not Do by Default |
|---|---|---|
| **Rule proposer** | States problem, proposes predicate/threshold/impact and test evidence. | Self-approve all risks when policy mandates independence. |
| **Business/data owner** | Defines semantics, severity, consumer requirements, and accountability decisions. | Approve changes without understanding downstream/exception impact. |
| **Data steward / quality lead** | Standardizes dimensions, denominators, rule catalog, coverage, and traceability. | Cite reduced violation rates post-change as proof data improved. |
| **Data engineering / platform** | Reviews SQL/Java, performance, idempotency, deployment, rollback, and monitoring. | Treat passing syntax tests as a substitute for business approval. |
| **Privacy/security/compliance reviewer** | Reviews sensitive data, permissions, retention, and scope-specific risks. | Assume every rule needs identical legal approval; requirements depend on classification/policy. |
| **Consumer owner** | Confirms downstream contracts, SLAs, notices, and migration acceptance. | Treat silence as consent when policy demands explicit acknowledgment. |
| **Change approver** | Decides based on evidence, risk, SoD, and role reviews. | Alter rule/version post-approval without creating a change record. |
| **On-call/incident commander** | Uses emergency process when a rule causes disruption or needs immediate mitigation. | Disable a critical control indefinitely without compensating controls. |
| **Auditor / governance reviewer** | Verifies traceability, exceptions, expiries, and control effectiveness. | Alter test oracles to make metrics look better. |

Exact role names, approver counts, and authorities depend on the organization. This is a **training design model**, not a claim that every company has these exact departments. Small teams can use cross-team approvers or risk-appropriate **compensating reviews**, recording rationale, scope, and independence per internal policy.

### 3.2. Lifecycle RACI

Codes: **R** executes, **A** holds final accountability, **C** consulted, **I** informed.

| Activity | Proposer | Data Owner | Steward | Engineering | Approver | Consumer |
|---|---|---|---|---|---|---|
| Draft rule change proposal | R | A | C | C | I | C |
| Define business semantics/denominator | C | A | R | C | I | C |
| Write SQL/Java and test oracle | C | C | C | R/A | I | C |
| Review quality/coverage and rule version | C | A | R | C | I | C |
| Approve activation/cutover | I | C | C | C | A | C |
| Deploy and record effective version | I | A | C | R | I | I |
| Post-activation monitoring | I | A | R | R | I | C |
| Propose sunset/retire | R | A | R | C | I | C |
| Approve retire/critical exception | I | C | C | C | A | C |
| Retain history and evidence | I | A | R | R | I | I |

In this illustrative table, some rows mark **R/A** in engineering solely for execution quality; the **final change approver** must still remain independent of the proposer when SoD policy applies. If an organization enforces a RACI with **one single `A` per row**, map exact owners per workflow; never use a sample table to override an official authority matrix.

### 3.3. Separation of Duties (SoD) on Decisions

Example policy:

```text
proposal.requested_by != approval.approved_by
approval.roles include steward + engineering
privacy_review required when classification says so
consumer acceptance required for contract-breaking retirement
critical rule retirement requires verified replacement or
  explicit, time-bounded exception with strong escalation
```

If the same individual is both proposer and approver, the workflow must **`BLOCK_SELF_APPROVAL`** or route through a documented independent delegation policy. **Never** check inequality by comparing raw display-name strings alone: production needs authenticated identities, group memberships, and scoped effective permissions to prevent alt-accounts or role spoofing.

**SoD enforces authority and prevents conflicts of interest; it does not prove technical correctness.** Testing, profiling, business sign-off, and evidence remain mandatory. Conversely, green tests never make an invalid self-approval valid.

## 4. Designing a Rule Change Proposal: A Testable Contract

### 4.1. Twelve Minimum Information Groups

A proposal must go far beyond "raise threshold to cut noise". It must supply:

1. **Identity and action:** `request_id,rule_id,current_version,candidate_version,action`; environment, source, tenant, dataset, partition.
2. **Problem statement:** incident/defect evidence, business impact, consumer SLA, baseline metrics, and observation window.
3. **Dimension and semantics:** completeness, validity, accuracy, consistency, uniqueness, or timeliness; rule goal/cases.
4. **Population and denominator:** `expected_n,observed_n,eligible_n,evaluated_n,invalid_n`, grain, and empty/unknown policies.
5. **Predicate/code:** SQL query, Java validator, rule engine expression, and versioned build/config—not just screenshots.
6. **Reference dependencies:** source of truth, version/as-of cutoff, freshness, completeness, and join cardinality.
7. **Expected output and action:** reason codes, severity, pass/fail/not-evaluated, quarantine/block/review/notification.
8. **Testing evidence:** synthetic fixtures with positive/negative/boundary cases; regression, false positives, backfill/differential runs, and oracle.
9. **Data lineage and impact:** field/row/dataset dependencies, consumers, dashboards, contracts, and backward compatibility.
10. **Risk/privacy:** classification, sensitive fields/logs, regulatory/consumer controls where applicable; abuse/misconfiguration failure modes.
11. **Rollout/rollback/retirement:** dual-run/shadow, effective interval, traffic percentages, monitoring/watchdogs, fallbacks, stop conditions.
12. **Decision and accountability:** proposer, owner, stewardship/engineering/consumer reviewers, approver, signed evidence, expiry, and change ticket.

If a data source **lacks an expected manifest**, completeness over observed records does not prove source completeness. If a rule fails to evaluate because a reference is unavailable, emit `NOT_EVALUATED` rather than fabricating `PASS` from an unknown denominator. These definitions are governance substance, not mere technical plumbing.

### 4.2. Sample Rule Proposal (Illustrative Example)

```yaml
request_id: GOV-EXAMPLE-001
action: NEW
rule_id: DQ-REQUIRED-CUSTOMER
candidate_version: 1.0.0
scope:
  environment: training
  source: SYN_ORDER_API
  tenant: training
  dataset: orders
  grain: logical_order_event
dimension: COMPLETENESS
predicate: customer_id IS NOT NULL
population:
  expected_source: synthetic_manifest_v1
  eligible_definition: finalized logical orders
  measured_as_of: '2026-12-10T09:00:00Z'
  zero_denominator: NOT_EVALUATED
outcome:
  on_fail: QUARANTINE
  severity: CRITICAL
  reason_code: MISSING_CUSTOMER_ID
tests:
  oracle_ref: synthetic_customer_cases_v1
  required_tests_passed: true
  source_coverage_verified: true
  negative_and_positive_controls: present
rollout:
  deployment: shadow_then_enforce
  effective_from: '2026-12-11T00:00:00Z'
  rollback_ref: rollback_plan_v1
  owner_ack_required: true
security:
  data_classification: RESTRICTED_TEST_SCHEMA
  sensitive_raw_logging: false
review:
  requested_by: analyst-alpha
  business_owner: orders-owner
  engineering_review: APPROVED
  steward_review: APPROVED
  final_approver: governance-reviewer
  approval_record_ref: approval_event_v1
```

This is **reference YAML inside the lesson**, not a module file to create. In real deployments, never store a self-asserted `APPROVED` string inside the proposal as signature proof; IAM/workflow systems must issue **immutable approval events** bound to verifiable identities and authorities.

### 4.3. SQL Rule Definitions Must Specify the Exact Denominator

Example checking `DQ-REQUIRED-CUSTOMER` on a synthetic set:

```sql
WITH expected_events(event_id) AS (
    VALUES ('SYN-E01'::text),('SYN-E02'),('SYN-E03'),('SYN-E04')
),
observed(event_id,customer_id) AS (
    VALUES
      ('SYN-E01'::text,'C-SYN-01'::text),
      ('SYN-E02','C-SYN-02'),
      ('SYN-E03',NULL::text)
),
measured AS (
    SELECT
      (SELECT COUNT(*) FROM expected_events) AS expected_n,
      (SELECT COUNT(*) FROM observed) AS observed_n,
      (SELECT COUNT(*) FROM observed
       WHERE customer_id IS NULL) AS evaluated_missing_n
)
SELECT
  expected_n,observed_n,evaluated_missing_n,
  CASE WHEN expected_n=0 THEN NULL::numeric
       ELSE observed_n::numeric/expected_n
  END AS source_presence,
  CASE WHEN observed_n=0 THEN NULL::numeric
       ELSE evaluated_missing_n::numeric/observed_n
  END AS missing_rate_among_observed
FROM measured;
```

Result:

```text
expected_n=4
observed_n=3
evaluated_missing_n=1
source_presence=3/4=75%
missing_rate_among_observed=1/3=33.33...%
```

These two measures have **different denominators**. An unobserved source record `SYN-E04` must not be counted as `customer_id=NULL` without seeing its payload; it is a **source-presence gap** per manifest. The rule over three observations returns `FAIL` on `E03`, while source coverage flags missing `E04`; **never** conclude all four records were evaluated. A release gate may still block due to incomplete source data.

### 4.4. Threshold Changes Must Quantify Impact

Suppose a window rule alerts at missing rate `>= 1%`. Raising it to `>= 20%` reduces alerts. To evaluate:

- Run **shadow evaluation** of v1/v2 on the **exact same population and cutoff**, never comparing two days with different source mixes and calling it the rule's effect.
- Count windows switching `v1 FAIL → v2 PASS`, along with affected record counts, datasets/tenants, severities, and consumer impact.
- Use controlled synthetic regressions: 0%, 0.99%, 1%, 19.99%, 20%, plus empty/partial windows.
- Check false negatives against labeled incidents and business outcomes; never equate "fewer alerts" with "cleaner data".
- Specify exact operator (`>=` vs. `>`), rounding, numeric precision, and denominator.
- If the policy alters control obligations, require steward/consumer/owner approvals commensurate with risk, not just platform performance sign-off.

A threshold edit can constitute a **new rule version** even if SQL only changes a constant; mark baseline comparison/migration so dashboards do not misinterpret trends.

## 5. Rule Lifecycle: Logical States, Effective Time, and Consequences

### 5.1. Standard State Machine

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PROPOSED: submit with evidence
    PROPOSED --> IN_REVIEW: validate scope and ownership
    IN_REVIEW --> CHANGES_REQUESTED: missing or failed gates
    CHANGES_REQUESTED --> PROPOSED: revised proposal
    IN_REVIEW --> REJECTED: not acceptable
    IN_REVIEW --> APPROVED: authorized decision event
    APPROVED --> SCHEDULED: effective window booked
    SCHEDULED --> ACTIVE: verified deployment + cutover
    ACTIVE --> SUNSETTING: approved retirement plan
    SUNSETTING --> RETIRED: replacement/impact verified
    ACTIVE --> EMERGENCY_PAUSED: time-boxed incident override
    EMERGENCY_PAUSED --> ACTIVE: validated restoration
    EMERGENCY_PAUSED --> SUNSETTING: governed migration
    ACTIVE --> SUPERSEDED: successor version activated
    REJECTED --> [*]
    RETIRED --> [*]
```

This is an **illustrative state machine**; real policies may add `ROLLED_BACK`, `CANCELLED`, `SUSPENDED`, `EXPIRED`, `APPROVED_WITH_CONDITIONS`. Every state transition must record **actor, timestamp, evidence, current version, allowed transition, and reason**. Avoid direct database updates like `status='ACTIVE'` bypassing change events.

### 5.2. What Happens If a Proposal Has All Signatures Yet Deployment Is Incomplete?

```text
request=GOV-EXAMPLE-001
governance_decision=APPROVED
scheduled_effective_at=2026-12-11T00:00:00Z
deployment_state=NOT_STARTED
rule_runtime_state=INACTIVE
source_coverage=NOT_EVALUATED_BY_NEW_RULE
```

**Never** include this rule in the denominator of **actually executed rules** before activation. Watchdogs/release plans must also flag **approved-but-not-deployed** once past deadline; never treat approval as proof the pipeline evaluated data.

### 5.3. Selecting the Currently Effective Version

An example contract:

\[
\mathrm{ActiveRule}(s,t) = v
\quad\text{when}\quad
\mathrm{scopeMatch}(v,s)
\land \mathrm{effectiveFrom}_v \le t
\land (t < \mathrm{effectiveTo}_v\;\text{or no end}).
\]

In **`ENFORCEMENT`** mode, policy must guarantee **no two versions share the same scope/effective interval** unless an explicit precedence mechanism applies. In **`SHADOW`** mode, v1 and v2 may run concurrently for comparison while **only one version emits blocking effects**. Never accidentally double-quarantine, double-alert, or double-count shadow issues.

| State | Evaluated? | Can Block Data? | May Delete History? |
|---|---|---|---|
| `DRAFT`/`PROPOSED` | Test/sandbox only | No | No |
| `APPROVED`/`SCHEDULED` | Shadow per approved rollout | Not yet, before `ACTIVE` | No |
| `ACTIVE` | Yes, over applicable population | Yes, per severity/gate policy | No |
| `EMERGENCY_PAUSED` | Depends on evaluation vs. blocking pause; must be explicit | Per scoped override | No |
| `SUNSETTING` | May dual-run for coverage/consumer migration | Per cutover plan | No |
| `RETIRED`/`SUPERSEDED` | No new evaluations on old version post-cutover | No new enforcement | **Never** delete historical findings |

**Time of approval** ≠ **effective business time** ≠ **time of deployment**. If deployment misses the effective timestamp, log a deployment gap/incident and decide whether `effective_from` needs rescheduling/revision; never retroactively claim a rule ran when no evaluator existed.

### 5.4. Retirement Has at Least Three Distinct Outcomes

1. **Retire because the rule has no remaining contract:** schema field replaced, consumers migrated, all historical outcomes remain queryable.
2. **Supersede due to a new version:** v2 replaces v1, cutover with rollback and differential FP/coverage checks. Never share one version ID across v1/v2.
3. **Emergency pause:** halt blocking or evaluation during a time-bounded incident. At expiry, restore, issue an approved extension, or activate an approved replacement—**never extend indefinitely**.

Stopping a critical rule completely without a replacement or compensating control creates a blind spot against material defects. Fail closed or use an explicit exception workflow; never use `RETIRED` as a label to mask an outage.

## 6. Gates for Proposal, Approval, Release, and Retirement

### 6.1. Non-Interchangeable Gates

| Gate | Minimum Evidence | On Failure |
|---|---|---|
| **Scope/owner** | Rule identity, tenant/source/dataset, business owner, and explicit grain applicability. | `BLOCK_OWNER_OR_SCOPE` |
| **Segregation of duties** | Proposer differs from final approver; authenticated scoped authority. | `BLOCK_SELF_APPROVAL` |
| **Steward/engineering review** | Business meaning and executable semantics reviewed. | `BLOCK_REQUIRED_REVIEWS` |
| **Unit/regression tests** | Positive, negative, boundary, null/missing, reference, false-positive controls. | `BLOCK_TESTS` |
| **Privacy/security** | Data classification and approval when policy requires. | `BLOCK_PRIVACY` |
| **Rollout/rollback** | Shadow/canary, effective interval, objective stop criteria, owner, evidence. | `BLOCK_ROLLOUT` |
| **Replacement/migration** | Old/new coverage, scopes, compatible rule behavior, and rollback. | `BLOCK_REPLACEMENT` |
| **Consumer notification** | Contract owners know impact timing and acknowledge as required. | `BLOCK_CONSUMER_NOTICE` |
| **Emergency guardrails** | Incident ID, two-person decision, time limit, fallback, recheck/restore. | `BLOCK_EMERGENCY_SAFEGUARDS` |
| **Runtime verification** | Exact deployed build/version, evaluator heartbeat, metrics, release evidence. | `HOLD_NOT_ACTIVATED` |

**Approval gates differ from runtime activation gates.** The golden suite below evaluates **governance decisions at a fixed `as-of`**, without deploying or disabling any real rule. Never cite `APPROVE_*` outputs from this exercise as proof of a production deployment.

### 6.2. Special Considerations for `CRITICAL` Rules

A `CRITICAL` rule may gate publishing payment, customer, or mandatory source data. To retire it:

- Verify **identical protection scope**: source, tenant, grain, population, and consumers; a rule on another dataset is insufficient.
- Compare **behavioral equivalence or accepted risk delta**, not just similar names.
- Verify v2 or compensating controls are deployed with active coverage/heartbeats.
- Test `v1 PASS / v2 FAIL` and `v1 FAIL / v2 PASS` disagreements; define conflict handling.
- Preserve history and alerting to avoid cutover blind spots.
- Ensure rollback/fallback, impact owner, and risk-tiered approvals.
- For emergency pauses, use a **timeboxed exception** and continuously track the critical control gap.

In this training example, retiring a `CRITICAL` rule **without a verified replacement** is blocked. Real organizations occasionally grant executive risk exceptions under strict approval; such exceptions must be **separate records with explicit scope/time/reason/controls**, never faking `replacementVerified = true`.

### 6.3. Zero-Data and `NOT_EVALUATED` When a Rule Is Paused

An often-missed bug: a paused rule generates zero `FAIL`s, so a dashboard reading `COUNT(fails)=0` reports 100% healthy. Instead emit:

```text
eligible_records=10_000
evaluated_records=0
rule_result=NOT_EVALUATED_PAUSED
evaluation_coverage=0%
waiver/exception_id=EMERGENCY-INCIDENT-...
publication_effect=FALLBACK_REVIEW_OR_HOLD
```

Never treat paused evaluations as `PASS`. If only **notification** is muted while the evaluator runs, keep logging `FAIL`s and incidents; if **blocking** is paused while checks run, keep `FAIL` + `ALLOW_WITH_EXCEPTION`; if the evaluator itself is paused, report coverage gaps and fallbacks. **Specify the exact pause mode** in both proposal and decision.

## 7. Golden Dataset: Ten Proposals, Four Eligible, Six Blocked

To provide a transparent oracle, we construct **10 completely synthetic change requests** with zero real accounts or production systems. Each row represents one request in a **single policy evaluation** at `2026-12-10T09:00:00Z`. No real-world rule is deployed or disabled.

### 7.1. Fixed Policy for the Practice Lab

```text
as_of                     = 2026-12-10T09:00:00Z
default_effective_at      = 2026-12-11T00:00:00Z
max_emergency_pause       = 2 hours
steward_reviewed          = true for all 10 test requests
engineering_reviewed      = true for all 10 test requests
rollout_ready             = true for all 10 test requests
consumer_impact_reviewed  = true for all 10 test requests
history_retention_ready   = true for all 10 test requests
approval_authentication   = simulated; not real signed events
```

Except for fields varied in the table, the conditions listed above are **pinned to true in the fixture** to isolate individual failures. In production these are **facts requiring evidence from trusted sources**, never hardcoded like a demo. Requests only **simulate** whether formal/workflow gates pass.

### 7.2. Ten Synthetic Requests

| ID | Action | Rule / Candidate Version | Risk | Proposed Change |
|---|---|---|---|---|
| **Q01** | `NEW` | `DQ-REQUIRED-CUSTOMER / v1` | `CRITICAL` | Enable required customer check with full owner/reviews, oracle, and rollout. |
| **Q02** | `CHANGE` | `DQ-NULL-RATE / v2` | `WARN` | Proposer uses the exact same identity to final-approve. |
| **Q03** | `CHANGE` | `DQ-AMOUNT-PRESERVATION / v2` | `CRITICAL` | Regression tests fail; replacement plan prepared yet undeployed. |
| **Q04** | `RETIRE` | `DQ-AMOUNT-PRESERVATION / v1` | `CRITICAL` | Requests retiring a critical rule **without a verified replacement**. |
| **Q05** | `RETIRE` | `DQ-LEGACY-CHANNEL / v1` | `WARN` | Legacy rule no longer contracted; consumer notice/evidence complete. |
| **Q06** | `EMERGENCY_PAUSE` | `DQ-REF-CUSTOMER / v1` | `CRITICAL` | Incident `INC-SYN-006`, pause with fallback, expires in 1 hour. |
| **Q07** | `NEW` | `DQ-SOURCE-PRESENCE / v1` | `CRITICAL` | Proposal lacks a business/data owner. |
| **Q08** | `NEW` | `DQ-EMAIL-DOMAIN / v1` | `WARN` | Touches sensitive fields requiring privacy review, not yet approved. |
| **Q09** | `CHANGE` | `DQ-UNIQUE-ORDER / v2` | `CRITICAL` | Replacement/compatibility plan verified; staged cutover ready. |
| **Q10** | `RETIRE` | `DQ-TIMELINESS / v1` | `WARN` | Missing consumer notification acknowledgment for rule retirement. |

### 7.3. Detailed Input Data

Field semantics:

- `owner_id` is the accountable rule owner; `approver_id` is the proposed final decision identity.
- In the fixture, `owner_id` also serves as the **proposer** identity to demonstrate SoD simply. Production must store and verify **`requested_by` separately** from `owner_id`, final approvers, and any conflicting roles per the authority matrix.
- `tests_pass` reflects the pre-built test suite outcome, not merely "compiled cleanly".
- `privacy_required/privacy_approved` come from data classification and policy review.
- `replacement_verified` indicates evidence of scope-preserving replacement/cutover; mandatory true for `RETIRE CRITICAL`.
- `consumers_notified` is mandatory true for `RETIRE` in the fixture.
- `emergency_incident,emergency_expires_at,fallback_ready` apply only to `EMERGENCY_PAUSE`.
- `rollout_ready`, `steward_reviewed`, and `engineering_reviewed` are true across the fixture yet still checked by the algorithm.

| ID | Owner vs. Approver | Tests | Privacy Needed / Approved | Replacement Verified | Consumer Notice | Incident / Fallback / Expiry |
|---|---|---|---|---|---|---|
| Q01 | Different | `PASS` | No / Yes | No | Yes | N/A |
| Q02 | **Same identity** | `PASS` | No / Yes | No | Yes | N/A |
| Q03 | Different | **`FAIL`** | No / Yes | Yes | Yes | N/A |
| Q04 | Different | `PASS` | No / Yes | **No** | Yes | N/A |
| Q05 | Different | `PASS` | No / Yes | No | **Yes** | N/A |
| Q06 | Different | `PASS` | No / Yes | No | Yes | `INC-SYN-006` / **Yes** / 10:00 UTC |
| Q07 | **Missing owner** | `PASS` | No / Yes | No | Yes | N/A |
| Q08 | Different | `PASS` | **Yes / No** | No | Yes | N/A |
| Q09 | Different | `PASS` | No / Yes | **Yes** | Yes | N/A |
| Q10 | Different | `PASS` | No / Yes | No | **No** | N/A |

**Privacy note:** `privacy_approved=Yes` on rows with `privacy_required=No` is purely a fixture boolean default to avoid injecting extra errors; it does not imply real requests underwent privacy review. Real systems should persist `NOT_REQUIRED` separately from `APPROVED` for audit clarity.

### 7.4. Precedence Rules in the Sample Policy

When a request has **multiple failing gates**, `primary_decision_code` picks the first matching reason in this order; **all secondary failures remain logged** in detailed audits:

1. Missing owner → `BLOCK_OWNER`.
2. Missing approver or `proposer == approver` → `BLOCK_SELF_APPROVAL`.
3. Missing steward/engineering reviews → `BLOCK_REQUIRED_REVIEWS`.
4. Tests fail → `BLOCK_TESTS`.
5. Privacy-required yet unapproved → `BLOCK_PRIVACY`.
6. `NEW`/`CHANGE` missing rollout plan → `BLOCK_ROLLOUT`.
7. `CHANGE CRITICAL` missing verified replacement plan → `BLOCK_REPLACEMENT_PLAN`.
8. `RETIRE CRITICAL` missing replacement → `BLOCK_CRITICAL_REPLACEMENT`.
9. `RETIRE` missing consumer notice → `BLOCK_CONSUMER_NOTICE`.
10. `EMERGENCY_PAUSE` missing incident/fallback/timebox ≤ 2 hours → `BLOCK_EMERGENCY_SAFEGUARDS`.
11. If all conditions pass, return `APPROVE_NEW`, `APPROVE_CHANGE`, `APPROVE_RETIRE`, or `APPROVE_EMERGENCY_PAUSE` per action.

This order **selects a deterministic primary reason for testing**, not a mandate that operations fix blockers strictly in that sequence. Production should emit **all failed gates**, immutable controls, policy versions, and access records. A request missing both approver and privacy review must never become "privacy `PASS`" merely because primary code was SoD.

### 7.5. Independent Expected Oracle

| ID | Expected Decision | Meaning |
|---|---|---|
| Q01 | **`APPROVE_NEW`** | Eligible to proceed to formal approval/scheduling. |
| Q02 | **`BLOCK_SELF_APPROVAL`** | SoD failure; cannot self-sign. |
| Q03 | **`BLOCK_TESTS`** | Regression failed; replacement cannot be deemed safe. |
| Q04 | **`BLOCK_CRITICAL_REPLACEMENT`** | Lacks verified replacement control for a critical rule. |
| Q05 | **`APPROVE_RETIRE`** | Eligible for controlled retirement decision. |
| Q06 | **`APPROVE_EMERGENCY_PAUSE`** | Has incident, fallback, and 1-hour timebox within policy. |
| Q07 | **`BLOCK_OWNER`** | Lacks an accountable owner. |
| Q08 | **`BLOCK_PRIVACY`** | Missing required sensitive-data review. |
| Q09 | **`APPROVE_CHANGE`** | Tests/plan/cutover ready for critical rule v2. |
| Q10 | **`BLOCK_CONSUMER_NOTICE`** | Consumer notification obligation unmet. |

Expected summary:

```text
total_requests           = 10
governance_eligible      = 4
governance_blocked       = 6
unique_expected_codes    = 10
oracle_mismatches        = 0
runtime_deployments      = 0  (fixture does not deploy)
rules_actually_retired   = 0  (fixture has no runtime impact)
emergency_pause_applied  = 0  (simulated decision only)
```

Because every case triggers a different decision code, `unique_expected_codes` equals 10; this is **deliberate test-suite design**, not a claim that real batches always contain ten distinct failure categories.

\[
\mathrm{FixtureEligibleShare}=\frac{4}{10}=40\%,\quad
\mathrm{FixtureBlockedShare}=\frac{6}{10}=60\%.
\]

**Never** report 40% as a real organizational approval rate; these 10 requests were crafted to exercise policy branches, not sampled representatively.

### 7.6. Why Does Q06 Not Automatically Turn Off the Rule?

`APPROVE_EMERGENCY_PAUSE` is an **eligibility decision**, not executed here. A real system requires:

```text
decision recorded with trusted reviewer identities
incident INC-SYN-006 verified and in scope
pause mode and target tenant/source/partitions explicit
fallback/compensating control confirmed active
effective_from and expires_at verified
runtime config deployed with checksum/version
coverage + data release behavior watched
automatic expiry/review/restore reconciliation
```

An `expires_at` lacking timezone, owner, or runtime watchdog does not qualify as a safe time-boxed pause. In the fixture, `as_of=09:00Z` and `expiry=10:00Z` yield a **1-hour** duration within the **2-hour** limit, yet a real system also requires **pause start time**, incident creation time, and a maximum cumulative emergency extension policy.

## 8. Why Is Retiring a Rule a Data Change, Not Deleting Config?

### 8.1. Layered Retirement Checklist

| Layer | Question | Expected Evidence |
|---|---|---|
| **Business** | Did the rule's contract end or get replaced? | Consumer approvals, owner decision, rationale. |
| **Data** | Which grain/population/source did it protect? | Scope manifest, impacted partitions/tenants. |
| **Replacement** | Is coverage equivalent? | v1/v2 differential tests, critical control mapping, fallback. |
| **Runtime** | When does the old version stop, with zero gaps/overlaps? | Cutover IDs, effective windows, active version telemetry. |
| **Quality evidence** | Are historical results still queryable? | Immutable results, policy/rule version, archive/retention. |
| **Consumer** | Which dashboards, alerts, pipelines, and audits read it? | Consumer inventory and acknowledgments. |
| **Security/Privacy** | Are controls or retention impacted? | Classification, scope, and data handling reviews. |
| **Recovery** | What if a gap appears post-retirement? | Rollback/countermeasure/recommission plan. |

### 8.2. Two-Phase Sunsetting

**Phase 1 — preparation and dual-run:** old rule stays `ACTIVE`/enforcing while the new version or replacement runs in shadow; compare positive/negative samples, coverage, and alerts. Notify consumers of the change and define exit criteria.

**Phase 2 — cutover and archival:** obtain approval on evidence; switch enforcement to the new rule or retire per contract, creating a **single authoritative evaluation version**; verify runtime/consumers; close the old version's effective interval; and archive history. Post-cutover monitoring watches for gaps and false positives.

Steps may scale with risk, yet **never** skip evidence when retiring a critical rule. For Q05, the fixture policy lets a `WARN` legacy rule retire once consumer notices and standard checks pass. For Q04, a `CRITICAL` rule lacking a verified replacement cannot retire simply by noting "no longer relevant".

### 8.3. Never Delete Historical Results

If v1 previously flagged 500 errors, when v2 activates:

```text
historical_evaluation(v1) remains queryable
historical_finding(v1) retains rule_version and input snapshot
v2 evaluates new data or approved backfill
dashboard annotates policy cutover
SLO/data-quality trends use comparable rule versions or explicit breaks
```

Never take the new v2 and overwrite `rule_version` on v1 findings. If recomputing history under v2 for comparison, store a **separate replay run** tagged with `evaluated_at`, `input snapshot`, and `rule version` rather than pretending it was "observed when v1 ran".

### 8.4. When Sunsetting a Rule Creates Blind Spots

A timeliness rule might block publishing overly stale data. If retired leaving only a null-rate check, dashboards could receive **complete rows for the wrong day**. Two rules do not replace each other merely because both emit `PASS`/`FAIL`.

Evaluating a replacement requires comparing **quality dimension, population, input authority, severity, decision actions, and consumer consequences**. Never treat an unrelated `WARN` rule as an adequate compensating control for a `CRITICAL` financial reconciliation without an accepted risk review.

## 9. PostgreSQL: Verifying Approval Policy Across Ten Synthetic Requests

The example below runs in PostgreSQL using `VALUES` CTEs without creating tables, reading production data, or deploying changes. It computes **decision candidates** from Section 7's declared inputs and compares them against an **independently authored oracle**. In practice, review/test flags must originate from authenticated governance systems, not the proposer.

### 9.1. Self-Contained Query

```sql
WITH
settings(as_of, max_pause) AS (
    VALUES (
      TIMESTAMPTZ '2026-12-10 09:00:00+00',
      INTERVAL '2 hours'
    )
),
requests(
    request_id, change_action, rule_id, candidate_version,
    risk, owner_id, approver_id, tests_pass,
    privacy_required, privacy_approved,
    replacement_verified, consumers_notified,
    emergency_incident_id, fallback_ready, emergency_expires_at
) AS (
    VALUES
      ('Q01'::text,'NEW'::text,
       'DQ-REQUIRED-CUSTOMER'::text,'v1'::text,
       'CRITICAL'::text,'owner-01'::text,'approver-01'::text,
       TRUE,FALSE,TRUE,FALSE,TRUE,NULL::text,FALSE,
       NULL::timestamptz),
      ('Q02','CHANGE','DQ-NULL-RATE','v2',
       'WARN','actor-02','actor-02',
       TRUE,FALSE,TRUE,FALSE,TRUE,NULL,FALSE,NULL),
      ('Q03','CHANGE','DQ-AMOUNT-PRESERVATION','v2',
       'CRITICAL','owner-03','approver-03',
       FALSE,FALSE,TRUE,TRUE,TRUE,NULL,FALSE,NULL),
      ('Q04','RETIRE','DQ-AMOUNT-PRESERVATION','v1',
       'CRITICAL','owner-04','approver-04',
       TRUE,FALSE,TRUE,FALSE,TRUE,NULL,FALSE,NULL),
      ('Q05','RETIRE','DQ-LEGACY-CHANNEL','v1',
       'WARN','owner-05','approver-05',
       TRUE,FALSE,TRUE,FALSE,TRUE,NULL,FALSE,NULL),
      ('Q06','EMERGENCY_PAUSE','DQ-REF-CUSTOMER','v1',
       'CRITICAL','owner-06','approver-06',
       TRUE,FALSE,TRUE,FALSE,TRUE,'INC-SYN-006',TRUE,
       TIMESTAMPTZ '2026-12-10 10:00:00+00'),
      ('Q07','NEW','DQ-SOURCE-PRESENCE','v1',
       'CRITICAL',NULL,'approver-07',
       TRUE,FALSE,TRUE,FALSE,TRUE,NULL,FALSE,NULL),
      ('Q08','NEW','DQ-EMAIL-DOMAIN','v1',
       'WARN','owner-08','approver-08',
       TRUE,TRUE,FALSE,FALSE,TRUE,NULL,FALSE,NULL),
      ('Q09','CHANGE','DQ-UNIQUE-ORDER','v2',
       'CRITICAL','owner-09','approver-09',
       TRUE,FALSE,TRUE,TRUE,TRUE,NULL,FALSE,NULL),
      ('Q10','RETIRE','DQ-TIMELINESS','v1',
       'WARN','owner-10','approver-10',
       TRUE,FALSE,TRUE,FALSE,FALSE,NULL,FALSE,NULL)
),
reviews AS (
    SELECT
      r.*,
      TRUE::boolean AS steward_reviewed,
      TRUE::boolean AS engineering_reviewed,
      TRUE::boolean AS rollout_ready,
      TRUE::boolean AS consumer_impact_reviewed,
      TRUE::boolean AS history_retention_ready
    FROM requests AS r
),
evaluated AS (
    SELECT
      r.*,
      CASE
        WHEN r.owner_id IS NULL OR btrim(r.owner_id)=''
          THEN 'BLOCK_OWNER'
        WHEN r.approver_id IS NULL
          OR btrim(r.approver_id)=''
          OR r.owner_id=r.approver_id
          THEN 'BLOCK_SELF_APPROVAL'
        WHEN NOT r.steward_reviewed
          OR NOT r.engineering_reviewed
          OR NOT r.consumer_impact_reviewed
          OR NOT r.history_retention_ready
          THEN 'BLOCK_REQUIRED_REVIEWS'
        WHEN NOT r.tests_pass
          THEN 'BLOCK_TESTS'
        WHEN r.privacy_required AND NOT r.privacy_approved
          THEN 'BLOCK_PRIVACY'
        WHEN r.change_action IN ('NEW','CHANGE')
          AND NOT r.rollout_ready
          THEN 'BLOCK_ROLLOUT'
        WHEN r.change_action='CHANGE'
          AND r.risk='CRITICAL'
          AND NOT r.replacement_verified
          THEN 'BLOCK_REPLACEMENT_PLAN'
        WHEN r.change_action='RETIRE'
          AND r.risk='CRITICAL'
          AND NOT r.replacement_verified
          THEN 'BLOCK_CRITICAL_REPLACEMENT'
        WHEN r.change_action='RETIRE'
          AND NOT r.consumers_notified
          THEN 'BLOCK_CONSUMER_NOTICE'
        WHEN r.change_action='EMERGENCY_PAUSE'
          AND (
            r.emergency_incident_id IS NULL
            OR btrim(r.emergency_incident_id)=''
            OR NOT r.fallback_ready
            OR r.emergency_expires_at IS NULL
            OR r.emergency_expires_at <= s.as_of
            OR r.emergency_expires_at > s.as_of + s.max_pause
          )
          THEN 'BLOCK_EMERGENCY_SAFEGUARDS'
        WHEN r.change_action='NEW'
          THEN 'APPROVE_NEW'
        WHEN r.change_action='CHANGE'
          THEN 'APPROVE_CHANGE'
        WHEN r.change_action='RETIRE'
          THEN 'APPROVE_RETIRE'
        WHEN r.change_action='EMERGENCY_PAUSE'
          THEN 'APPROVE_EMERGENCY_PAUSE'
        ELSE 'BLOCK_UNSUPPORTED_ACTION'
      END AS actual_decision
    FROM reviews AS r
    CROSS JOIN settings AS s
),
expected(request_id, expected_decision) AS (
    VALUES
      ('Q01'::text,'APPROVE_NEW'::text),
      ('Q02','BLOCK_SELF_APPROVAL'),
      ('Q03','BLOCK_TESTS'),
      ('Q04','BLOCK_CRITICAL_REPLACEMENT'),
      ('Q05','APPROVE_RETIRE'),
      ('Q06','APPROVE_EMERGENCY_PAUSE'),
      ('Q07','BLOCK_OWNER'),
      ('Q08','BLOCK_PRIVACY'),
      ('Q09','APPROVE_CHANGE'),
      ('Q10','BLOCK_CONSUMER_NOTICE')
),
compared AS (
    SELECT
      e.request_id,e.change_action,e.rule_id,e.candidate_version,
      e.risk,e.expected_decision,evaluated.actual_decision
    FROM (
      SELECT r.request_id,r.change_action,r.rule_id,
             r.candidate_version,r.risk,x.expected_decision
      FROM requests AS r
      JOIN expected AS x USING(request_id)
    ) AS e
    JOIN evaluated
      ON evaluated.request_id=e.request_id
)
SELECT
    request_id,change_action,rule_id,candidate_version,risk,
    expected_decision,actual_decision,
    CASE WHEN expected_decision=actual_decision
         THEN 'MATCH' ELSE 'MISMATCH'
    END AS oracle_check,
    COUNT(*) OVER () AS total_requests,
    COUNT(*) FILTER (
      WHERE actual_decision LIKE 'APPROVE_%'
    ) OVER () AS eligible_requests,
    COUNT(*) FILTER (
      WHERE actual_decision LIKE 'BLOCK_%'
    ) OVER () AS blocked_requests,
    COUNT(*) FILTER (
      WHERE expected_decision<>actual_decision
    ) OVER () AS oracle_mismatches
FROM compared
ORDER BY request_id;
```

### 9.2. Expected Output and How to Read It

| Request | Actual Policy Decision | Oracle |
|---|---|---|
| Q01 | `APPROVE_NEW` | `MATCH` |
| Q02 | `BLOCK_SELF_APPROVAL` | `MATCH` |
| Q03 | `BLOCK_TESTS` | `MATCH` |
| Q04 | `BLOCK_CRITICAL_REPLACEMENT` | `MATCH` |
| Q05 | `APPROVE_RETIRE` | `MATCH` |
| Q06 | `APPROVE_EMERGENCY_PAUSE` | `MATCH` |
| Q07 | `BLOCK_OWNER` | `MATCH` |
| Q08 | `BLOCK_PRIVACY` | `MATCH` |
| Q09 | `APPROVE_CHANGE` | `MATCH` |
| Q10 | `BLOCK_CONSUMER_NOTICE` | `MATCH` |

The aggregate columns **repeat across all 10 rows**, each row showing:

```text
total_requests    = 10
eligible_requests = 4
blocked_requests  = 6
oracle_mismatches = 0
```

**Never `SUM` window statistics columns** across 10 rows and report 100 requests. For a single summary row, query `SELECT DISTINCT` over the global columns or aggregate from `compared` in a single `GROUP BY`.

### 9.3. The Danger of Storing Only `PASS`/`BLOCK`

The `CASE` logic consumes inputs **pre-normalized and trusted** per fixture. In production, it does not verify:

- Whether `owner_id`/`approver_id` identities are real and authorized for that rule/scope.
- Whether steward/engineering reviews are signed, issued before as-of, and unrevoked.
- Whether tests ran against the exact candidate code/rule version, input/reference snapshots, and negative controls.
- Whether privacy classification is accurate and evidence was reviewed per policy.
- Whether the replacement is genuinely `ACTIVE` and covers the exact source/tenant/dimension rather than being a proposer-supplied flag.
- Whether consumer notices were received and acknowledged per contract, not just "sent" clicks.
- Whether emergency incidents remain open, fallbacks are running, pause modes are explicit, and expiry watchdogs are deployed.
- Whether effective intervals overlap enforcing versions or leave coverage gaps.

**Thus `APPROVE_*` is the output of a "policy simulation gate", not an effective approval event.** A real workflow must verify all such evidence and record signed decisions before transitioning lifecycle state to `APPROVED`.

### 9.4. Guarding Against Missing Values and Unknown Actions

In the golden fixture, all booleans are non-null. On real data, missing `tests_pass`, `steward_reviewed`, or `replacement_verified` must yield **`UNKNOWN`/`BLOCK`**, never `COALESCE(NULL,TRUE)`. PostgreSQL uses three-valued logic: `NOT NULL` evaluates to `NULL`, and `CASE WHEN` branches match only `TRUE`. Therefore:

- Declare `NOT NULL` and default to **false/`UNKNOWN`** on gating flags, never true.
- Or test `IS NOT TRUE` instead of `NOT boolean` on mandatory gates.
- Validate actions against an allowlist and risks against a versioned taxonomy.
- Log primary + all failed gates, not just the first matching `CASE` branch.
- Define behavior when an external approval service is unavailable: **`HOLD`/`NOT_VERIFIED`**, never silent approval.

In this example, review flags are deliberately hardcoded `TRUE` to isolate six distinct failure reasons. Copying CTE `reviews` directly into production would create a **critical approval bypass vulnerability**.

### 9.5. Separating Decision from Runtime Enforcement

A deployment-check query on a rule registry should compare:

```sql
-- Illustrates a production contract table; does NOT depend on CTEs.
SELECT
    rule_id,rule_version,scope_key,
    governance_decision,
    desired_effective_at,
    runtime_state,
    deployed_build_digest,
    last_successful_evaluation_at
FROM dq_rule_registry
WHERE change_request_id=:request_id;
```

If `governance_decision=APPROVED` yet `runtime_state=NOT_DEPLOYED`, flag `APPROVED_NOT_ACTIVE` or escalate per SLA; never auto-mark `ACTIVE`. When retired, verify the old version stops **enforcing** in new scopes while history stays queryable. When emergency paused, check expiry/fallback/coverage rather than a single `enabled=false` boolean.

## 10. Java 17: A Policy Engine with an Independent Expected Oracle

The Java example below **touches no real systems, deploys nothing, and modifies no registry**. It simulates 10 requests with a pinned timestamp for repeatability, returns primary decision codes, and checks an **exact per-request oracle**. This is a unit test of decision logic, **not** a replacement for organizational IAM/signatures/approval evidence.

### 10.1. Types to Separate

- `Action`: `NEW`, `CHANGE`, `RETIRE`, `EMERGENCY_PAUSE`.
- `Risk`: `WARN` or `CRITICAL` per fixture taxonomy.
- `Request`: candidate change and **facts assumed pre-verified**, containing no raw production data.
- `DecisionCode`: versioned primary outcome.
- `Decision`: `requestId,code`; production also needs all failed gates, reviewer evidence, policy version, and observed timestamps.
- `evaluate`: pure function of `Request + asOf`, testable against an independent oracle.

**An `APPROVE` verdict from this program has zero side effects.** A separate production workflow must verify authorized approval events before applying activation or retirement.

### 10.2. `RuleGovernanceDemo.java` (Pure JDK 17)

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RuleGovernanceDemo {
    private static final Instant AS_OF =
        Instant.parse("2026-12-10T09:00:00Z");
    private static final Duration MAX_PAUSE =
        Duration.ofHours(2);

    public enum Action {
        NEW, CHANGE, RETIRE, EMERGENCY_PAUSE
    }
    public enum Risk { WARN, CRITICAL }

    public enum DecisionCode {
        BLOCK_OWNER,
        BLOCK_SELF_APPROVAL,
        BLOCK_REQUIRED_REVIEWS,
        BLOCK_TESTS,
        BLOCK_PRIVACY,
        BLOCK_ROLLOUT,
        BLOCK_REPLACEMENT_PLAN,
        BLOCK_CRITICAL_REPLACEMENT,
        BLOCK_CONSUMER_NOTICE,
        BLOCK_EMERGENCY_SAFEGUARDS,
        APPROVE_NEW,
        APPROVE_CHANGE,
        APPROVE_RETIRE,
        APPROVE_EMERGENCY_PAUSE
    }

    public record Request(
        String requestId,
        Action action,
        String ruleId,
        String candidateVersion,
        Risk risk,
        String ownerId,
        String approverId,
        boolean testsPass,
        boolean privacyRequired,
        boolean privacyApproved,
        boolean replacementVerified,
        boolean consumerNotified,
        String emergencyIncidentId,
        boolean fallbackReady,
        Instant emergencyExpiresAt,
        boolean stewardReviewed,
        boolean engineeringReviewed,
        boolean rolloutReady,
        boolean consumerImpactReviewed,
        boolean historyRetentionReady
    ) {}

    public record Decision(
        String requestId,
        DecisionCode code
    ) {}

    private RuleGovernanceDemo() {}

    // Creates a fixture; does NOT emit real approval events.
    // Last 5 flags are true per assumption in Section 7.1.
    private static Request fixture(
        String id, Action action,
        String ruleId, String version, Risk risk,
        String owner, String approver,
        boolean testsPass,
        boolean privacyRequired,
        boolean privacyApproved,
        boolean replacementVerified,
        boolean consumerNotified,
        String incidentId,
        boolean fallbackReady,
        Instant emergencyExpiresAt
    ) {
        return new Request(
            id,action,ruleId,version,risk,
            owner,approver,
            testsPass,privacyRequired,privacyApproved,
            replacementVerified,consumerNotified,
            incidentId,fallbackReady,emergencyExpiresAt,
            true,true,true,true,true
        );
    }

    public static List<Request> goldenRequests() {
        return List.of(
            fixture("Q01",Action.NEW,
                "DQ-REQUIRED-CUSTOMER","v1",Risk.CRITICAL,
                "owner-01","approver-01",
                true,false,true,false,true,
                null,false,null),
            fixture("Q02",Action.CHANGE,
                "DQ-NULL-RATE","v2",Risk.WARN,
                "actor-02","actor-02",
                true,false,true,false,true,
                null,false,null),
            fixture("Q03",Action.CHANGE,
                "DQ-AMOUNT-PRESERVATION","v2",Risk.CRITICAL,
                "owner-03","approver-03",
                false,false,true,true,true,
                null,false,null),
            fixture("Q04",Action.RETIRE,
                "DQ-AMOUNT-PRESERVATION","v1",Risk.CRITICAL,
                "owner-04","approver-04",
                true,false,true,false,true,
                null,false,null),
            fixture("Q05",Action.RETIRE,
                "DQ-LEGACY-CHANNEL","v1",Risk.WARN,
                "owner-05","approver-05",
                true,false,true,false,true,
                null,false,null),
            fixture("Q06",Action.EMERGENCY_PAUSE,
                "DQ-REF-CUSTOMER","v1",Risk.CRITICAL,
                "owner-06","approver-06",
                true,false,true,false,true,
                "INC-SYN-006",true,
                Instant.parse("2026-12-10T10:00:00Z")),
            fixture("Q07",Action.NEW,
                "DQ-SOURCE-PRESENCE","v1",Risk.CRITICAL,
                null,"approver-07",
                true,false,true,false,true,
                null,false,null),
            fixture("Q08",Action.NEW,
                "DQ-EMAIL-DOMAIN","v1",Risk.WARN,
                "owner-08","approver-08",
                true,true,false,false,true,
                null,false,null),
            fixture("Q09",Action.CHANGE,
                "DQ-UNIQUE-ORDER","v2",Risk.CRITICAL,
                "owner-09","approver-09",
                true,false,true,true,true,
                null,false,null),
            fixture("Q10",Action.RETIRE,
                "DQ-TIMELINESS","v1",Risk.WARN,
                "owner-10","approver-10",
                true,false,true,false,false,
                null,false,null)
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    // Pure function: no production calls, no permissions granted,
    // does not activate or stop any real rule.
    public static Decision evaluate(Request r, Instant asOf) {
        Objects.requireNonNull(r);
        Objects.requireNonNull(asOf);
        Objects.requireNonNull(r.action());
        Objects.requireNonNull(r.risk());
        if (blank(r.requestId()) || blank(r.ruleId())
            || blank(r.candidateVersion())) {
            throw new IllegalArgumentException(
                "MALFORMED_REQUEST_ENVELOPE");
        }

        DecisionCode result;
        if (blank(r.ownerId())) {
            result = DecisionCode.BLOCK_OWNER;
        } else if (blank(r.approverId())
            || r.ownerId().equals(r.approverId())) {
            result = DecisionCode.BLOCK_SELF_APPROVAL;
        } else if (!r.stewardReviewed()
            || !r.engineeringReviewed()
            || !r.consumerImpactReviewed()
            || !r.historyRetentionReady()) {
            result = DecisionCode.BLOCK_REQUIRED_REVIEWS;
        } else if (!r.testsPass()) {
            result = DecisionCode.BLOCK_TESTS;
        } else if (r.privacyRequired()
            && !r.privacyApproved()) {
            result = DecisionCode.BLOCK_PRIVACY;
        } else if (
            (r.action()==Action.NEW ||
             r.action()==Action.CHANGE)
             && !r.rolloutReady()) {
            result = DecisionCode.BLOCK_ROLLOUT;
        } else if (r.action()==Action.CHANGE
            && r.risk()==Risk.CRITICAL
            && !r.replacementVerified()) {
            result = DecisionCode.BLOCK_REPLACEMENT_PLAN;
        } else if (r.action()==Action.RETIRE
            && r.risk()==Risk.CRITICAL
            && !r.replacementVerified()) {
            result = DecisionCode.BLOCK_CRITICAL_REPLACEMENT;
        } else if (r.action()==Action.RETIRE
            && !r.consumerNotified()) {
            result = DecisionCode.BLOCK_CONSUMER_NOTICE;
        } else if (r.action()==Action.EMERGENCY_PAUSE
            && (
                blank(r.emergencyIncidentId())
                || !r.fallbackReady()
                || r.emergencyExpiresAt()==null
                || !r.emergencyExpiresAt().isAfter(asOf)
                || Duration.between(
                    asOf,r.emergencyExpiresAt()
                    ).compareTo(MAX_PAUSE)>0
            )) {
            result = DecisionCode.BLOCK_EMERGENCY_SAFEGUARDS;
        } else {
            result = switch (r.action()) {
                case NEW -> DecisionCode.APPROVE_NEW;
                case CHANGE -> DecisionCode.APPROVE_CHANGE;
                case RETIRE -> DecisionCode.APPROVE_RETIRE;
                case EMERGENCY_PAUSE ->
                    DecisionCode.APPROVE_EMERGENCY_PAUSE;
            };
        }
        return new Decision(r.requestId(),result);
    }

    // Oracle derived from golden dataset requirements.
    // NEVER derive expected from evaluate() itself.
    public static Map<String,DecisionCode> oracle() {
        return Map.of(
            "Q01",DecisionCode.APPROVE_NEW,
            "Q02",DecisionCode.BLOCK_SELF_APPROVAL,
            "Q03",DecisionCode.BLOCK_TESTS,
            "Q04",DecisionCode.BLOCK_CRITICAL_REPLACEMENT,
            "Q05",DecisionCode.APPROVE_RETIRE,
            "Q06",DecisionCode.APPROVE_EMERGENCY_PAUSE,
            "Q07",DecisionCode.BLOCK_OWNER,
            "Q08",DecisionCode.BLOCK_PRIVACY,
            "Q09",DecisionCode.APPROVE_CHANGE,
            "Q10",DecisionCode.BLOCK_CONSUMER_NOTICE
        );
    }

    public static void main(String[] args) {
        List<Request> requests = goldenRequests();
        Map<String,DecisionCode> expected = oracle();
        Set<String> seenIds = new HashSet<>();
        List<Decision> actual = new ArrayList<>();

        for (Request r : requests) {
            if (!seenIds.add(r.requestId())) {
                throw new IllegalStateException(
                    "DUPLICATE_REQUEST_ID");
            }
            Decision d = evaluate(r,AS_OF);
            if (expected.get(d.requestId())!=d.code()) {
                throw new IllegalStateException(
                    "ORACLE_MISMATCH: " + d.requestId()
                    + " expected=" + expected.get(d.requestId())
                    + " actual=" + d.code());
            }
            actual.add(d);
        }

        long eligible = actual.stream()
            .filter(d -> d.code().name().startsWith("APPROVE_"))
            .count();
        long blocked = actual.stream()
            .filter(d -> d.code().name().startsWith("BLOCK_"))
            .count();
        long distinctDecisionCodes = actual.stream()
            .map(Decision::code).distinct().count();

        if (requests.size()!=10 || expected.size()!=10
            || actual.size()!=10 || eligible!=4
            || blocked!=6 || distinctDecisionCodes!=10) {
            throw new IllegalStateException(
                "GOVERNANCE_CONTROL_TOTAL_MISMATCH");
        }

        actual.stream()
            .sorted(Comparator.comparing(Decision::requestId))
            .forEach(d -> System.out.println(
                d.requestId()+" -> "+d.code()));

        System.out.println(
            "PASS: requests=10, eligible=4, blocked=6,"
            + " oracle_mismatches=0, deployed=0, retired=0");
    }
}
```

### 10.3. How to Run and Expected Output

On a machine with JDK 17, save as `RuleGovernanceDemo.java` and run:

```text
javac RuleGovernanceDemo.java
java RuleGovernanceDemo
```

**Expected output per the illustrative code logic**:

```text
Q01 -> APPROVE_NEW
Q02 -> BLOCK_SELF_APPROVAL
Q03 -> BLOCK_TESTS
Q04 -> BLOCK_CRITICAL_REPLACEMENT
Q05 -> APPROVE_RETIRE
Q06 -> APPROVE_EMERGENCY_PAUSE
Q07 -> BLOCK_OWNER
Q08 -> BLOCK_PRIVACY
Q09 -> APPROVE_CHANGE
Q10 -> BLOCK_CONSUMER_NOTICE
PASS: requests=10, eligible=4, blocked=6, oracle_mismatches=0, deployed=0, retired=0
```

This **does not confirm Java was compiled/executed during authoring**, and Java printing `PASS` **does not prove real accounts/approvals are valid**. A dedicated QA step verifies execution and pedagogy; real deployments must add IAM, signed approvals, durable events, policy versions, and audits.

### 10.4. Lessons from Pure Decision Function Design

A pure decision function is convenient because:

- No production connection is needed to verify positive/negative cases.
- Identical input facts, policy, and `as-of` yield identical primary decisions.
- Any policy branch can be disabled in mutation tests to ensure the oracle catches regressions.
- Decision/evidence versions can be logged for independent replay/auditing.
- Changing code versions does not automatically alter live rule runtime states; actuation is separate.

However, production requires **trusted fact sources**: if a proposer can freely set `stewardReviewed=true` or `replacementVerified=true`, the policy engine is bypassed despite flawless Java logic.

### 10.5. Negative Tests That Should Be Added

| Mutation / Scenario | Expected |
|---|---|
| `Q06` `emergencyExpiresAt=2026-12-10T12:00:00Z` (3 hours past as-of). | `BLOCK_EMERGENCY_SAFEGUARDS`. |
| `Q06` `fallbackReady=false`. | `BLOCK_EMERGENCY_SAFEGUARDS`. |
| `Q06` missing incident ID. | `BLOCK_EMERGENCY_SAFEGUARDS`. |
| `Q05` missing consumer notice. | `BLOCK_CONSUMER_NOTICE`. |
| `Q04` add verified replacement with other flags unchanged. | `APPROVE_RETIRE` in model; runtime still needs cutover evidence. |
| `Q03` flip tests false→true, keeping verified replacement. | `APPROVE_CHANGE` in model. |
| `Q08` flip privacy false→true while classification still requires review. | `APPROVE_NEW` once real signed evidence exists; fixture only flips flag. |
| `Q01` missing steward review. | `BLOCK_REQUIRED_REVIEWS`. |
| `Q09` missing rollout plan. | `BLOCK_ROLLOUT`. |
| `Q02` change approver to an authorized reviewer distinct from owner. | `APPROVE_CHANGE` for `WARN` in fixture. |
| Two requests share `requestId` with different payloads. | `REQUEST_ID_CONFLICT`; never overwrite silently. |
| Reviewer revoked prior to effective time. | `HOLD`/`BLOCK` for invalidated approval. |
| Unknown action or unrecognized risk. | Do not `APPROVE`; validate envelope/policy taxonomy. |

**Never update the oracle alongside a bug just to get a green build.** For `Q03`, if tests fail, fix the rule or test setup with justification rather than changing expected `BLOCK_TESTS` to `APPROVE_CHANGE` to match broken output.

### 10.6. What Must SQL–Java Parity Compare?

Do not compare only `4 approvals` and `6 blocks`; two systems could both output 4/6 while `Q04` is wrongly approved and `Q05` is wrongly blocked, creating major risk. Compare:

```text
request_id
change_action
rule_id + rule_version
primary_decision_code
all_failed_gate_ids (if any)
policy_version + evaluation_as_of
approval identity/scope evidence (in real systems)
```

On the golden suite, **exact oracle agreement = 10/10** with zero missing/extra decision codes. A wrongly approved critical retirement **cannot be offset** by accidentally blocking a `WARN` request to preserve totals.

## 11. Designing Governance Data: Rule Registry, Approval Ledger, and Runtime Evidence

### 11.1. Never Overwrite a Single `enabled` Field

If a system stores only:

```text
rule_id = DQ-REQUIRED-CUSTOMER
enabled = false
```

then during an incident you cannot tell whether the rule is inactive because:

- It is in `DRAFT`, awaiting approval.
- It is `APPROVED`, awaiting deployment.
- It is scheduled to take effect tomorrow.
- It is `EMERGENCY_PAUSED` with an expiration.
- It is `RETIRED` with a replacement.
- The code runner crashed and stopped evaluating despite registry saying `ACTIVE`.
- Only notifications were disabled while evaluation kept running.

A sound rule registry separates **definitions**, **change requests**, **decisions**, **desired state**, **observed runtime state**, **exceptions**, and **historical evaluations**. Inferring all states from one `enabled` flag causes dashboards to misreport data coverage.

### 11.2. Six Core Data Objects

| Object | Grain / Key | What Does It Guarantee? |
|---|---|---|
| **Rule definition** | `rule_id,rule_version,scope_version` | Immutable predicate, dimension, impact, severity, and schema version. |
| **Change request** | `request_id,request_revision` | Who requested `NEW`/`CHANGE`/`RETIRE`/`PAUSE`, why, and with what evidence. |
| **Review/approval event** | `decision_event_id` | Which authorized reviewer decided at which time, policy version, and verdict. |
| **Activation interval** | `scope,rule_id,rule_version,mode,effective interval` | When a version is permitted to run in shadow or enforce mode. |
| **Runtime attestation** | `deployment_id,rule_version,runner_id,observed_at` | Which build is actually evaluating and how publication gates behave. |
| **Exception/waiver** | `exception_id,scope,effective interval` | What is exempted from blocking or paused, until when, and who is accountable. |

Historical DQ evaluations/findings and data lineage maintain **separate grains** by dataset/rule/window/record/snapshot. The rule registry must not store raw customer payloads; store only access-controlled references to the evidence store.

### 11.3. Illustrative PostgreSQL DDL

The `CREATE TABLE` statements below are a **reference design**, not executed during authoring. Production requires full IAM/RLS, constraints, migrations, event signatures, retention, and transaction controls.

```sql
CREATE TABLE dq_rule_definitions (
    rule_id            text NOT NULL,
    rule_version       text NOT NULL,
    scope_key          text NOT NULL,
    dimension          text NOT NULL,
    severity           text NOT NULL,
    population_ref     text NOT NULL,
    predicate_ref      text NOT NULL,
    definition_digest  text NOT NULL,
    created_at         timestamptz NOT NULL,
    PRIMARY KEY (rule_id,rule_version,scope_key)
);

CREATE TABLE dq_change_requests (
    request_id         text PRIMARY KEY,
    action             text NOT NULL,
    rule_id            text NOT NULL,
    candidate_version  text NOT NULL,
    scope_key          text NOT NULL,
    request_revision   bigint NOT NULL,
    proposed_by        text NOT NULL,
    owner_id           text,
    lifecycle          text NOT NULL,
    risk_level         text NOT NULL,
    proposal_digest    text NOT NULL,
    evidence_ref       text NOT NULL,
    created_at         timestamptz NOT NULL,
    updated_at         timestamptz NOT NULL,
    CHECK (request_revision > 0)
);

CREATE TABLE dq_change_decision_events (
    event_id            text PRIMARY KEY,
    request_id          text NOT NULL
                        REFERENCES dq_change_requests(request_id),
    request_revision    bigint NOT NULL,
    policy_version      text NOT NULL,
    actor_id            text NOT NULL,
    actor_role          text NOT NULL,
    decision_code       text NOT NULL,
    decision_at         timestamptz NOT NULL,
    evidence_digest     text NOT NULL,
    authority_ref       text NOT NULL,
    previous_event_id   text,
    CHECK (request_revision > 0)
);

CREATE TABLE dq_rule_activation_intervals (
    activation_id       text PRIMARY KEY,
    rule_id             text NOT NULL,
    rule_version        text NOT NULL,
    scope_key           text NOT NULL,
    mode                text NOT NULL,
    effective_from      timestamptz NOT NULL,
    effective_to        timestamptz,
    change_request_id   text NOT NULL
                        REFERENCES dq_change_requests(request_id),
    deployment_id       text,
    applied_at          timestamptz,
    CHECK (mode IN ('SHADOW','ENFORCING')),
    CHECK (
        effective_to IS NULL OR effective_to > effective_from
    )
);

CREATE TABLE dq_rule_runtime_attestations (
    attestation_id     text PRIMARY KEY,
    activation_id      text NOT NULL
                       REFERENCES dq_rule_activation_intervals(
                           activation_id
                       ),
    runner_id          text NOT NULL,
    build_digest       text NOT NULL,
    rule_digest        text NOT NULL,
    source_snapshot_ref text,
    last_successful_evaluation_at timestamptz,
    observed_at        timestamptz NOT NULL,
    runtime_state      text NOT NULL
);

CREATE TABLE dq_rule_exceptions (
    exception_id       text PRIMARY KEY,
    rule_id            text NOT NULL,
    rule_version       text NOT NULL,
    scope_key          text NOT NULL,
    exception_kind     text NOT NULL,
    reason_ref         text NOT NULL,
    incident_ref       text,
    approved_by        text NOT NULL,
    effective_from     timestamptz NOT NULL,
    expires_at         timestamptz NOT NULL,
    fallback_ref       text,
    revoked_at         timestamptz,
    CHECK (expires_at > effective_from)
);
```

**What this design alone does not guarantee:**

- Zero overlapping effective intervals for two `ENFORCING` versions in the same scope.
- That `approved_by` actually holds authority and differs from the requester.
- That decision events cannot be `UPDATE`d/`DELETE`d by privileged accounts.
- That exceptions never exceed max duration or spoof owners/approvers.
- That deployment attestations are genuine and runtime rules match predicate digests.
- Canonicalized `scope_key` encoding without cross-tenant collisions.

Therefore pair this with **immutable append-only event policies, RLS/ACL, authenticated approvals, exclusion constraints/serializable transactions, and reconcilers**. DDL with primary keys is one safeguard, not a complete governance control plane.

### 11.4. Detecting Overlapping `ENFORCING` Versions

A rule may run `SHADOW` v2 alongside `ENFORCING` v1, yet must never accidentally run **two `ENFORCING` versions** on the same source/scope/time under this policy:

```sql
-- Standalone CTE: two illustrative intervals for same rule/scope.
-- V1 ends at 12:00, V2 starts at 11:55 => 5-minute overlap.
WITH active_intervals(
    rule_id,scope_key,rule_version,mode,
    effective_from,effective_to
) AS (
    VALUES
      ('DQ-UNIQUE-ORDER'::text,'training/orders'::text,
       'v1'::text,'ENFORCING'::text,
       TIMESTAMPTZ '2026-12-11 00:00:00+00',
       TIMESTAMPTZ '2026-12-11 12:00:00+00'),
      ('DQ-UNIQUE-ORDER','training/orders','v2','ENFORCING',
       TIMESTAMPTZ '2026-12-11 11:55:00+00',
       NULL::timestamptz)
)
SELECT
    a.rule_id,a.scope_key,
    a.rule_version AS version_a,
    b.rule_version AS version_b,
    GREATEST(a.effective_from,b.effective_from)
      AS overlap_starts_at,
    LEAST(
      COALESCE(a.effective_to,'infinity'::timestamptz),
      COALESCE(b.effective_to,'infinity'::timestamptz)
    ) AS overlap_ends_at
FROM active_intervals AS a
JOIN active_intervals AS b
  ON a.rule_id=b.rule_id
 AND a.scope_key=b.scope_key
 AND a.rule_version<b.rule_version
WHERE a.mode='ENFORCING'
  AND b.mode='ENFORCING'
  AND a.effective_from
      < COALESCE(b.effective_to,'infinity'::timestamptz)
  AND b.effective_from
      < COALESCE(a.effective_to,'infinity'::timestamptz);
```

Result: one row flagging **v1/v2 overlap from 11:55 to 12:00 UTC**. Changing `v2.effective_from` to 12:00 makes both intervals **adjacent under half-open `[start,end)`**, and the query reports zero overlaps.

**Post-hoc detection queries do not replace concurrency-safe unique constraints.** Production can use PostgreSQL `EXCLUDE USING gist` over scope and `tstzrange` with `btree_gist` or scoped/serializable locking transactions, verified by runtime attestations. Never create two active versions and rely on a dashboard to catch it afterward.

### 11.5. Approval Events Must Bind to a Specific Proposal Revision

Suppose `Q09` revision 1 was approved for predicate "unique per tenant", then prior to deployment the proposer edits it to "unique organization-wide" and increments to revision 2. **Approval for revision 1 does not authorize revision 2.**

```text
Q09 rev1:
  proposal_digest=hash-A
  approved_at=2026-12-10T09:00Z
  decision=APPROVED_FOR_REV1

Q09 rev2:
  proposal_digest=hash-B
  decision=REVIEW_REQUIRED
```

A safe deployment gate verifies `request_id,request_revision,proposal_digest,rule_definition_digest,policy_version,approval identity`. If any logic field changes post-approval, re-run review/approval per policy rather than preserving `APPROVED` on a mutated payload.

### 11.6. Never Purge Approvals and Findings Upon Retirement

When retiring v1, you must still trace:

```text
who requested retirement and why
who reviewed / approved which proposal revision
which rule/build version was active at each window
what DQ evaluations/findings were produced under v1
which consumers received the retirement notice
what replacement/exception was verified
when the runtime actually stopped enforcing v1
when the rule catalog was archived
```

This serves RCA, audits, and accurate historical replay—not rewriting v1 into v2 in the past. If retention/privacy policy requires purging raw evidence, retain controlled metadata and mark `EVIDENCE_EXPIRED` rather than pretending full evidence remains.

## 12. Safe Change Deployment: From Shadow to Retirement

### 12.1. Activation Workflow for `NEW`/`CHANGE`

1. **Approved proposal revision:** owner/reviewer/signer and test proofs verified.
2. **Freeze artifacts:** build digest, schema/rule version, reference snapshot, and config.
3. **Isolated shadow run:** v2 evaluator records new outcomes yet **does not** block data or send duplicate customer notifications per policy.
4. **Compare v1/v2:** identical snapshots/population/cutoff; compare reason codes, false positives, per-tenant coverage, latency, and resource cost.
5. **Canary rollout:** bounded scope with owner, monitor, and stop criteria; ensure no dropped expected partitions.
6. **Effective cutover:** single `ENFORCING` version per scope/time; log activation event and version boundaries.
7. **Runtime verification:** runner digest/version, heartbeat, actual rule evaluations, source presence, and consumer outputs.
8. **Post-activation watch:** monitor unexpected `FAIL`/`PASS`, missing coverage, quarantine rate, false alerts, and business impact.
9. **Rollback if needed:** versioned change without deleting current/old findings; apply compensating corrections if data was published.
10. **Close change:** signed evidence, actual cutover timestamps, owner acknowledgment, orphan/overlap checks.

**Shadow outcomes are not enforced production data quality:** shadow outputs may be saved for comparison, never mixed into official enforcement results to double-count findings.

### 12.2. Differential Testing Experiment

Rule v1: `quantity > 0`. Proposed v2: `quantity >= 0`. Evaluate on four synthetic quantities:

| Quantity | v1 | v2 | Delta |
|---:|---|---|---|
| −1 | `FAIL` | `FAIL` | Unchanged. |
| 0 | **`FAIL`** | **`PASS`** | Expands accepted data. |
| 1 | `PASS` | `PASS` | Unchanged. |
| 2 | `PASS` | `PASS` | Unchanged. |

This is a **material behavioral change requiring business owner sign-off**, never labeled "fewer false positives" until an authoritative policy confirms `quantity=0` is valid. If `quantity=0` represents cancellation or out-of-stock, check downstream contracts and classification; a passing compiler test does not resolve business semantics.

### 12.3. Risk-Based Stop/Rollback Criteria

Illustrative control criteria (must be calibrated):

```text
critical_rule_missing_coverage > 0  -> STOP / HOLD
unexpected rule engine exceptions    -> STOP
runtime digest != approved digest    -> STOP
reference snapshot unavailable       -> NOT_EVALUATED + FALLBACK
duplicate enforcer versions          -> STOP
critical reason-code drift           -> REVIEW immediately
unexpected consumer quarantine spike -> STOP canary
post-deploy event lag > agreed SLA    -> STOP/ROLLBACK depending cause
```

Never define rollback purely as "too many alerts", because alert volume may rise when a new rule **catches genuine defects** missed by the old rule. Inspect samples/evidence, consumer impact, and original policy; equally, never ignore critical failures just to keep a canary running.

### 12.4. Sunsetting and Retiring an Old Rule Version

A retirement plan:

```text
owner: assigned + acknowledged
rule to retire: DQ-UNIQUE-ORDER v1
successor: DQ-UNIQUE-ORDER v2
old_scope = new_scope: verified
old/new invariant coverage: reviewed
shadow diff and migration report: approved
consumer notices: accepted
cutover time UTC: explicit
v1 effective_to: exactly at cutover
v2 effective_from: exactly at cutover
observed v1 enforcing after cutover: false
observed v2 enforcing after cutover: true
history and audit: retained per policy
rollback: approved before cutover
```

If v1 covers `orders/tenantA` while v2 covers only `tenantB`, v2 **cannot** serve as a replacement to retire v1. If a `CRITICAL` rule retires before v2 runs, flag an **unprotected population gap** and fail release/escalate rather than assuming `PASS`.

### 12.5. Emergency Pause: Distinct from Retirement and Waiver

Example `Q06`:

```text
request=Q06
rule=DQ-REF-CUSTOMER/v1
action=EMERGENCY_PAUSE
incident=INC-SYN-006
as_of=2026-12-10T09:00:00Z
expires_at=2026-12-10T10:00:00Z
fallback=manual-reference-review in isolated workflow
decision_candidate=APPROVE_EMERGENCY_PAUSE
actual_runtime_pause=NOT_APPLIED_IN_FIXTURE
```

Specify explicitly whether pausing **evaluation**, **blocking**, or **notification**:

| Pause Mode | Data Quality Outcome | Publication Decision | Risk |
|---|---|---|---|
| **`NOTIFICATION_ONLY`** | `FAIL`/`PASS` still logged normally. | Blocking rules may remain in force. | Silent on-call; requires watcher/expiry. |
| **`BLOCKING_ONLY`** | `FAIL`s still computed and persisted. | May `ALLOW_WITH_EXCEPTION` per scope. | Consumers receive bad data; needs approved fallback. |
| **`EVALUATION_PAUSED`** | `NOT_EVALUATED_PAUSED` for eligible population. | `HOLD`/`FALLBACK`, never fake `PASS`. | Blind spot; must measure coverage gap. |

**Retire** permanently ends a rule/version's effectiveness; **waiver** conditionally exempts specific records/scopes; **emergency pause** is temporary incident mitigation. Never collapse all three into a `disabled` boolean.

### 12.6. Detecting Expired Emergency Pauses

A scheduler can check:

```sql
-- References the contract table introduced in Section 11.
SELECT
    exception_id,rule_id,scope_key,
    expires_at,approved_by,incident_ref
FROM dq_rule_exceptions
WHERE exception_kind='EMERGENCY_PAUSE'
  AND revoked_at IS NULL
  AND expires_at <= :as_of;
```

Upon expiration, the system must **reconcile runtime and fallback state**: automatically restore if safe per policy, or hold/alert and require a newly approved extension. Never blindly re-enable a failing rule without health checks, nor let a broken scheduler task extend pauses silently.

## 13. Tracking Governance Effectiveness and Detecting Control Gaps

### 13.1. What to Measure and With Which Denominator?

| Metric | Formula / Grain | Watch Out For |
|---|---|---|
| **Proposal completeness** | Proposals with all mandatory evidence / proposals entering review. | Do not count incomplete requests as approved. |
| **Approval eligibility share** | Gate-passed requests / evaluated requests. | Fixture's 4/10 rate is intentional, not organizational reality. |
| **SoD violation rate** | Requests flagged for conflict / SoD-checked requests. | Authenticated identities and role scopes must be trustworthy. |
| **Test-evidence coverage** | Requests with valid oracle/regression evidence / applicable requests. | "No test needed" requires a valid exception; never treat blank as `PASS`. |
| **Critical replacement readiness** | Critical retire/replace requests with verified coverage / critical requests needing replacement. | Replacement must be active/covering exact scope; matching name is insufficient. |
| **Consumer notice coverage** | Acknowledged consumers / consumers requiring notice in scope. | Never count "emails sent" as acknowledgments when policy requires acceptance. |
| **Approved-to-active lead time** | Duration from signed approval to runtime-verified activation. | Compute over activated requests only; report pending/censored separately. |
| **Approved-not-deployed backlog** | Approved requests past effective deadline without verified runtime. | Zero means nothing if registry coverage is incomplete. |
| **Critical unprotected scope** | Expected critical scopes missing an enforcing rule or compensating control. | Expected denominator comes from manifest/contract, not active registry alone. |
| **Expired emergency overrides** | Expired emergency exceptions unreconciled in runtime. | Needs a watchdog independent of the potentially paused evaluator. |
| **Decision audit completeness** | Decisions retaining actor/authority/revision/evidence/policy version / decisions required. | Complete fields alone do not prove approvals were authorized. |
| **Rollout rollback frequency** | Rollbacks / completed activations, broken down by cause. | Rising rollbacks may reflect better detection; interpret with context. |
| **Policy drift incidents** | Runs/enforcers executing a rule digest differing from signed proposal. | Critical even at low counts; alert separately. |
| **Post-change DQ coverage** | Evaluated eligible population / eligible expected population. | Separate data quality outcome from evaluation health. |

**Never optimize "highest approval count".** A system approving 100% of requests cannot stop dangerous changes. Conversely, a high block rate may signal effective governance or weak proposal quality. Track **reasons, severities, decision cycle times, remediations, and consumer impact**, not raw approval ratios alone.

### 13.2. Exact Figures on the Golden Fixture

```text
requests assessed                = 10
eligible decision candidates     = 4
blocked decision candidates      = 6
unique primary codes             = 10
oracle matches                   = 10/10

blocked due to self-approval     = 1  (Q02)
blocked due to failed tests      = 1  (Q03)
blocked critical retirement     = 1  (Q04)
blocked due to missing owner    = 1  (Q07)
blocked due to privacy review   = 1  (Q08)
blocked due to consumer notice  = 1  (Q10)

CRITICAL requests                = 6  (Q01,Q03,Q04,Q06,Q07,Q09)
CRITICAL eligible                = 3  (Q01,Q06,Q09)
CRITICAL blocked                 = 3  (Q03,Q04,Q07)
WARN requests                    = 4  (Q02,Q05,Q08,Q10)
WARN eligible                    = 1  (Q05)
WARN blocked                     = 3  (Q02,Q08,Q10)

runtime rule activations         = 0  (demo)
runtime rule retirements         = 0  (demo)
runtime emergency pauses         = 0  (demo)
```

\[
\mathrm{ExactOracleAgreement}=\frac{10}{10}=100\%,\qquad
\mathrm{CriticalGateBlockShare}=\frac{3}{6}=50\%.
\]

**These ratios come from a curated synthetic test suite**, not real governance KPIs. In particular, "critical gate block share" is not the real-world rate of critical risks detected; many request and incident types do not appear in the fixture.

### 13.3. A Zero Does Not Always Mean Success

| Dashboard Display | Proper Interpretation |
|---|---|
| `0 active exceptions` | Either no exceptions exist, or the exception registry stopped syncing. Reconcile heartbeats and expected states. |
| `0 rule failures` | Rules may be paused/retired/unexecuted; check evaluation coverage. |
| `0 unprotected critical scopes` | Trustworthy only if scope inventory/contracts are complete and version coverage is verified. |
| `0 incident notifications` | Either no incidents occurred, or paging was silenced / pipeline broke. |
| `100% approvals reviewed` | Still verify actor authority, proposal revision, evidence digest, and policy timestamp. |

Governance quality is itself a **data quality problem**: workflow records must be complete, valid, authentic, state-consistent, deduplicated, and timely. A dropped, misversioned, or untimestamped approval log can break audits even while evaluators keep running.

### 13.4. Reconciling Expected Rules Against Observed Runtime

Two-way reconciliation:

```text
expected_control_scope:
  environment,tenant,dataset,rule_family
  enforcing_rule_version,criticality,effective_at

observed_runtime_scope:
  runner_id,rule_digest,rule_version,mode,
  last_evaluated_at,eligible_n,evaluated_n

compare:
  expected_active - observed_active        => MISSING_ENFORCEMENT
  observed_active - expected_active        => UNAPPROVED_ACTIVATION
  expected_version != observed_version     => VERSION_DRIFT
  evaluated_n < eligible_n                 => COVERAGE_GAP
  two enforcers for same scope/time        => OVERLAPPING_RULES
```

Never generate `expected_active` from the observed runtime registry itself as an oracle: if a rule disappears from runtime, both sides omit it and falsely `PASS`. Expected inventory must derive independently from **signed policies + scope/consumer manifests**.

### 13.5. Post-Cutover Monitoring Must Separate Policy Drift from Data Drift

Suppose invalid rate drops from 10% to 2% after v2 replaces v1. Three hypotheses:

1. Underlying data genuinely improved.
2. v2 altered the predicate/denominator, skipping more records.
3. The pipeline evaluated a smaller population or a reference was unavailable.

Compare `eligible/assessed/unknown` counts and run v1/v2 on the **same input snapshot** to isolate policy effect, while checking input distributions/lineage for data drift. **Never merge v1 and v2 into an unannotated trend line** and claim defects fell 80% due to better source data.

### 13.6. Who Reads Which Metrics?

- **Data owner:** business-dimension impact, critical unprotected scopes, consumer acknowledgments.
- **Steward:** rule catalog accuracy, coverage, exemptions, denominators, and version drift.
- **Engineering:** runtime attestations, deployment gaps, false alerts, latency, rollbacks/CPU.
- **Privacy/security:** approval authorities, sensitive-field rules, waiver/exception scopes, access audits.
- **Executive/governance review:** aggregate decision cycle times, overdue control gaps, approved risk exceptions, and remediation effectiveness.

In multi-tenant environments, dashboards and logs must never expose raw customer/order evidence across tenants; request titles, field names, object paths, and reviewer IDs can also be sensitive. Apply access control to **governance metadata** too.

## 14. Runbooks: When a Rule Needs Changing, Pausing, or Retiring

### 14.1. Standard Workflow for a `NEW`/`CHANGE` Request

1. **Create ticket:** requester states problem, owner, scope, dimension, current/candidate versions, and proposed effective time.
2. **Check schema and population:** grain, source manifest, denominator, missing/unknown/reference semantics.
3. **Lock business semantics:** expected `PASS`/`FAIL`, risk, consumer consequences, severities.
4. **Inspect code and data flow:** SQL/Java, field lineage, source/ref snapshots, UDF/config/build digests.
5. **Verify tests:** positive/negative/boundary, mutation, differential v1/v2, false-positive cases, load/latency, and reproducibility.
6. **Authority reviews:** steward, engineering, privacy/security as needed, consumers/owners, and SoD—no self-signing.
7. **Decision:** approved/rejected/request changes with primary + all reason codes, policy version, actor, and evidence.
8. **Schedule:** effective window, canary/shadow, hold/rollback criteria, valid approvals.
9. **Deploy/attest:** rule digest/runtime state/observed coverage, zero overlapping enforcement.
10. **Post-deploy monitoring:** baseline outcomes, invalid counts, missing evaluations, consumer errors, on-call.
11. **Close change:** evidence, owner acknowledgment, historical version and incident records.

If any mandatory step lacks evidence, `WAITING_FOR_EVIDENCE` or `BLOCKED` is appropriate—never default `APPROVED`.

### 14.2. When Q03 Fails Regression Tests

`Q03` proposes changing `DQ-AMOUNT-PRESERVATION` v1→v2 yet `tests_pass=false`:

- Halt approval/activation; leave existing runtime controls unchanged.
- Record **test IDs, expected/actual findings, input snapshots, build digest**, and failure reasons.
- Determine whether the bug lies in the candidate predicate or the test oracle; never alter expected outputs to match broken actuals.
- After fixing the candidate, bump request revision/artifact digest and re-run tests.
- If semantics changed relative to the approved request, return to business/steward review.
- Consider `APPROVE_CHANGE` only once suites and evidence pass.

Never "temporarily disable the red test" to ship a `CRITICAL` rule based on code review alone.

### 14.3. When Q04 Requests Retiring a `CRITICAL` Rule Without Replacement

`Q04` has owner, reviewers, and passing tests, yet `replacement_verified=false`:

1. Identify which scope loses protection and which consumers depend on the rule.
2. Locate a successor control covering the same dimension/authority/grain with evidenced coverage.
3. Until available, **`BLOCK_CRITICAL_REPLACEMENT`** and keep v1 `ENFORCING`.
4. If v1 is causing a live outage, open a separate **emergency incident**; never use a retirement ticket as a "quick off switch".
5. If leadership authorizes an extraordinary risk acceptance, follow **risk-acceptance/compensating-control policy** with scoped duration/signatures—never fake `replacement_verified=true`.
6. Once a verified successor exists, plan cutover/rollback and consumer notices, then review the revised retirement request.

This is where governance protects data controls **before an incident occurs**, not just in post-mortems after a rule was deleted.

### 14.4. When Q06 Requires an Emergency Pause

`Q06` has incident ID, fallback, and 10:00 UTC expiry, yet operational state machines require:

- **Confirm reason/authority:** incident exists, valid actor/role, valid timestamp.
- **Lock scope:** explicit tenant/source/rule version/partitions and pause mode—never disable the whole module.
- **Record affected population:** counts left unevaluated/unblocked, expected manifests, downstream `HOLD`/`ALLOW` conditions.
- **Verify fallback:** manual review/alternate rule has an owner and capacity, not just a document name.
- **Publish pause event:** signed event + runtime digest + activation interval/expiry.
- **Watchdog:** pre-expiry reminders, runtime state reconciliation, alerts if fallback fails.
- **Restore or extend:** strictly per policy without unbounded extension; require incident follow-up.
- **Post-incident review:** root cause of why the rule broke, bug fix, replay of skipped records, documented waivers.

An approved pause does not turn `NOT_EVALUATED_PAUSED` into `PASS` to release data arbitrarily. Any exception release requires a **separate release decision** with scope, approvers, and audit.

### 14.5. When Q08 Touches Sensitive Data Without Privacy Review

An email-domain rule may handle emails/customer identifiers inside evaluators/logs. When classification requires privacy review:

1. Confirm **no raw production emails are copied** into repositories, test fixtures, or tickets.
2. Assess data minimization, hashing/tokenization assumptions, retention, and access.
3. Verify logs/alerts omit raw emails, API tokens, and sensitive dynamic keys.
4. Obtain review from the authorized role; record signed decision against the candidate revision.
5. Use synthetic test emails (e.g., `example.invalid`) and test-only sinks.
6. Until completed, maintain `BLOCK_PRIVACY`; never use "it is just a format check" to skip mandatory reviews.

Privacy gates do not mean every request needs the same department's sign-off; applicability depends on classification/risk/policy. Yet when `privacy_required=true`, tight deadlines never justify assuming approval.

### 14.6. When Q09 Is Approved Yet Deployment Causes Overlap

`Q09` qualifies for `APPROVE_CHANGE` in the fixture. Suppose cutover from `v1 ENFORCING` to `v2 ENFORCING` schedules v2 five minutes before v1 expires:

- Hold the change in **`HOLD_ACTIVATION`** or roll back the canary.
- Inspect effective intervals and actual runtime attestations per scope.
- Distinguish `SHADOW` v2 (allowed to overlap) from `ENFORCING` v2 (overlap forbidden per contract).
- If records were checked/blocked twice, reconcile finding idempotency and downstream side effects.
- Fix the schedule via a revisioned change event; never silently overwrite history.
- Revalidate v1/v2 outcomes and owner sign-off before declaring cutover complete.

Sound approval does not guarantee sound deployment; **control-plane attestation** and **data-plane verification** are two distinct gates.

### 14.7. When Q10 Requests Retirement Without Notifying Consumers

Timeliness rule v1 may feed SLA dashboards or downstream alert tools. Before retiring:

- Build the consumer inventory from lineage and dependency contracts.
- Communicate semantic/effective-time changes, replacements, or dashboard impacts.
- Verify owner/consumer acknowledgments per policy; never substitute `email_sent=true` for `consumer_notified` if contracts require acceptance.
- Verify backfills/history and how past results remain accessible post-retirement.
- Update request/evidence versions, rerun gates, and retire only when satisfied.

A rule no longer marked critical **does not mean every consumer knows it was turned off**.

### 14.8. When the Governance Dashboard Is Green Yet the Rule Stopped Evaluating

Signals requiring investigation:

```text
approved rule registry says ACTIVE
runtime attestation absent or stale
eligible population > 0
evaluated population = 0
DQ_FAIL_COUNT = 0
dashboard = GREEN
```

This may indicate a **monitoring blind spot**, not passing data quality. Check source/runner watchdogs, expected vs. observed evaluations, stale approvals/config digests, and consumer gate statuses. When evaluators are missing, open operational incident `MISSING_RULE_EVALUATION` and handle by severity—never retire a rule simply because it stopped firing alerts.

### 14.9. When Is a Change Truly Complete?

**`NEW`/`CHANGE`** completes only when signed proposal revision, deployed digest, effective time, runtime heartbeat, evaluation coverage, consumer effects, and post-deploy review all align. **`RETIRE`** completes only when the old enforcer stops in scope, verified replacements/accepted exceptions operate, history stays queryable, and consumers are reconciled. **`EMERGENCY_PAUSE`** closes only after pause restoration or approved transition, skipped records are processed, and fallbacks have zero remaining gaps.

Never use `decision_candidate=APPROVE_*` or `change_ticket=CLOSED` as proof of runtime/consumer outcomes.

## 15. Practice Exercises

All exercises below use the **golden dataset `Q01`–`Q10`** and fixed timestamp **`2026-12-10T09:00:00Z`** unless stated otherwise. Each data change in a question is an **independent scenario**: do not accumulate mutations from earlier questions. Exercises test **policy simulation logic**, without executing real approvals or affecting runtime. In answers, state the **decision code**, rationale, required evidence, scope, and post-decision data-plane state.

### Exercise 1 — Identifying Objects and Lifecycle

1. Distinguish `rule_id`, `rule_version`, `change_request_id`, `decision_event_id`, and `activation_id`.
2. Why does `APPROVED` not equal `ACTIVE`?
3. Distinguish `SHADOW` and `ENFORCING` during a dual-run window.
4. Why must a `RETIRED` rule retain historical evaluation findings?
5. Distinguish `EMERGENCY_PAUSE`, `WAIVER`, and `SUNSET`/`RETIRE`.
6. A rule is marked `ACTIVE` yet the runner lost its heartbeat. Can we conclude the rule is actively evaluating?
7. If proposal revision 2 edits the predicate after revision 1 was approved, does the old approval cover revision 2?
8. For `Q01`, may `APPROVE_NEW` from the SQL CTE immediately write `runtime_state=ACTIVE`?

### Exercise 2 — Evaluating All Ten Requests

1. State the action/rule/version and expected decision for each of `Q01`–`Q10`.
2. Which requests are eligible, and why are they not yet runtime deployments?
3. Which requests are blocked, and by which gate?
4. Count `CRITICAL` and `WARN` requests, separating eligible vs. blocked by risk level.
5. `Q04` has a business owner and passing tests—why is it still blocked?
6. Why can `Q05` retire under the sample policy while `Q04` cannot?
7. At what UTC hour does `Q06` expire? What is the pause duration from as-of?
8. Can we infer an organization's real approval rate from `4/10`? Why or why not?

### Exercise 3 — Mutations on SQL Policy

Keep the original oracle first to observe mismatches, then author a newly approved oracle when semantics change:

1. `Q02` changes approver to an independent `reviewer-02`. What is the new decision?
2. `Q03` changes tests from `FAIL` to `PASS`, keeping verified replacement. What does the decision become?
3. `Q04` confirms `replacement_verified` with other flags unchanged. New decision?
4. `Q05` sets `consumers_notified=false`. New decision?
5. `Q06` sets expiry to `2026-12-10T12:00:00Z`. New decision?
6. `Q06` keeps expiry 10:00 yet sets `fallback_ready=false`. New decision?
7. `Q07` assigns owner `owner-07`. New decision?
8. `Q08` obtains signed privacy approval and flips flag to true. New decision?
9. `Q09` flips `rollout_ready` from true to false. New decision?
10. `Q10` completes consumer notice. New decision?

### Exercise 4 — Java 17, Oracle, and Fact Trustworthiness

1. How many `Qxx` lines and summary lines should `RuleGovernanceDemo` print?
2. Why does the code use `Instant.parse(...)` instead of `Instant.now()` for golden tests?
3. Why must `oracle()` be written independently of `evaluate()`?
4. If the branch blocking `RETIRE CRITICAL` without replacement is deleted, which request must fail tests?
5. If checks verify only `eligible=4,blocked=6`, could two swapped decisions slip through?
6. If a proposer passes `stewardReviewed=true` without a signed event, does a pure function guarantee governance?
7. If a request with the same `requestId` is resubmitted with different content, how must it be handled?
8. Does the code actually sign approvals, enable rules, or pause an evaluator?

### Exercise 5 — SoD, Roles, and Approval Evidence

1. For `Q02`, why is identical identity an issue?
2. Can a data engineer who coded and self-tested a rule unilaterally approve a critical policy change?
3. What makes an approval valid for a specific proposal revision?
4. A reviewer's authority is revoked prior to effective date; may the old event authorize activation?
5. Why do different display names not prove independent approvers?
6. For a two-person team, propose a compensating control preventing one person from deciding critical changes alone.
7. When a consumer does not reply to a retirement notice, can a sent email count as `consumer_notified=true`?
8. Distinguish **code correctness**, **business acceptance**, **privacy**, and **final authority** reviews.

### Exercise 6 — Active Intervals, Shadow, Cutover, and Rollback

1. v1 `ENFORCING` from 00:00 to 12:00; v2 `ENFORCING` from 11:55 same day. How many minutes of overlap?
2. If v2 starts at exactly 12:00, is there any overlap under `[start,end)`?
3. If v2 runs in `SHADOW` from 11:55 to 12:05, can it coexist with `ENFORCING` v1?
4. If v1 ends at 11:55 and v2 starts at 12:00, how long is the coverage gap?
5. During shadow mode, should v1 `FAIL` and v2 `FAIL` be summed as two data defects on the same record?
6. If `Q09` is `APPROVED` yet runtime digest differs from approved digest, how does the gate react?
7. When rolling back post-cutover, may v2 history be rewritten as v1 to keep tables neat?
8. Why does production need exclusion/transaction controls rather than post-deploy overlap SQL queries alone?

### Exercise 7 — Emergency Pause and Quality Coverage

1. `Q06` has incident, fallback, and 10:00 expiry; what is the simulated decision?
2. If expiry exceeds two hours or is already past as-of, what is the outcome?
3. When disabling **notification only**, how should rule outcomes be stored?
4. When disabling **blocking only**, may failing data publish without an approved exception?
5. When disabling **evaluation** with `eligible_population=10,000` and `evaluated=0`, what are DQ coverage and data-quality status?
6. Can silence/`ACK` turn `FAIL` into `PASS`?
7. When a pause expires, should the old rule automatically re-enable unconditionally?
8. Continuously extending an emergency pause without review erodes which controls?

### Exercise 8 — Governance Metrics and Interpretation

1. Compute eligible share, blocked share, and oracle agreement on the sample set.
2. Compute `CRITICAL` eligible/blocked rates and `WARN` eligible/blocked rates.
3. Which block reasons appear exactly once?
4. Why is a 40% approval share not "40% rule quality"?
5. Why can `0 FAIL` appear when the runtime fails to execute a rule?
6. What is `approved_not_deployed_backlog` and what denominator should be used?
7. Suppose invalid rate drops from 10%→2% after v2 cutover—can we claim the source improved 80%?
8. Name five key governance watchdog metrics and two signs an exception is being abused.

### Exercise 9 — Runbook for Invalid Changes

1. When `Q03` tests `FAIL`, what steps come before resubmitting?
2. When `Q04` requires halting a `CRITICAL` rule immediately due to a live outage, use retirement or a separate emergency incident?
3. When `Q08` lacks privacy review, what data must be protected across fixtures, logs, and tickets?
4. When `Q09` is approved yet two `ENFORCING` versions run concurrently, what must be checked and fixed?
5. When the registry says `ACTIVE` yet evaluations are zero, should dashboards turn `GREEN`?
6. When a retired rule still emits new findings under the old `rule_version`, how should the system respond?
7. When `Q10` consumers object to retiring the timeliness check, can it retire under the sample policy?
8. What evidence is required to conclude a change is truly `COMPLETED`?

### Exercise 10 — Production Workflow Design for Three Sources

Suppose a platform has three sources (`ORDER_API`, `CRM_SYNC`, `PAYMENT_LEDGER`), multiple tenants, critical amount rules, `WARN` null-rate rules, and critical timeliness rules. A schema update is preparing to ship while a reference service suffers an outage.

1. Design a proposal schema with at least 15 fields covering identity, scope, denominator, code, tests, and rollback.
2. Define a minimal role matrix preventing self-approval and assigning owners for every critical control.
3. Distinguish `NEW`, `CHANGE`, `RETIRE`, and emergency pause workflows for a `PAYMENT_LEDGER` rule.
4. Propose positive/negative test suites and a differential runbook on identical input snapshots.
5. When a reference outage leaves rules `NOT_EVALUATED`, how should governance/quality gates behave?
6. Design idempotent actuation/outbox and runtime attestations preventing two workers from enabling two rule versions simultaneously.
7. Explain how to preserve historical results across policy edits and annotate cutovers on dashboards.
8. Propose at least ten fields for a signed approval/retirement audit event.
9. Select three non-negotiable conditions even when teams want fewer alerts.
10. Design a post-change verification checklist confirming zero lost source coverage, zero unprotected critical scopes, and zero stale emergency pauses.

## 16. Answers, Operational Checklists, and Summary

### 16.1. Exercise 1 — Lifecycle and Identifiers

1. `rule_id` is the stable logical rule identifier; `rule_version` defines predicate/threshold/population semantics at a point in time. `change_request_id` identifies one change submission; `decision_event_id` identifies a specific reviewer approval/rejection action; `activation_id` identifies a planned or applied runtime effective interval/mode.
2. `APPROVED` means policy review accepted a sufficiently evidenced proposal revision; `ACTIVE` requires deploying the exact artifact/version, effective timestamp, runtime attestation, source/evaluation coverage, and consumer readiness. Approvals can lag deployment or deployments can fail.
3. `SHADOW` runs the new version to log comparison results without official blocking effects; `ENFORCING` is the version authorized to affect data releases/gates in scope. When both evaluate the same record, shadow findings are not a second business defect.
4. Historical v1 results remain essential for RCA, audits, explaining past reports, evaluating policy cutovers, and preventing teams from "erasing" past incidents.
5. `EMERGENCY_PAUSE` temporarily suspends a capability within scoped/timeboxed incident bounds; `WAIVER` is an approved release/record/scope exemption while rule outcomes stay `FAIL`; `SUNSET` is the phase-out schedule; `RETIRE` is the terminal end of a version's effectiveness.
6. **No.** Registry `ACTIVE` is only desired/control state. Runner heartbeat, deployment digest, actual evaluated counts, and source manifests are observed runtime evidence; if missing, emit `MISSING_EVALUATION`/`HOLD`.
7. **No.** Proposal revision 2 has a different digest and requires fresh review/approval per policy. Revision 1's decision does not automatically cover mutated content.
8. **No.** `APPROVE_NEW` is a candidate inside the SQL demo. Real execution requires formal signed decision events, scheduling, deployment, effective/version checks, and runtime evidence. Actual activations in the fixture equal **0**.

### 16.2. Exercise 2 — Decisions Across Ten Requests

| Request | Action | Rule/Version | Decision | Explanation |
|---|---|---|---|---|
| Q01 | `NEW` | `DQ-REQUIRED-CUSTOMER/v1` | `APPROVE_NEW` | Has owner, distinct approver, tests/reviews, and rollout. |
| Q02 | `CHANGE` | `DQ-NULL-RATE/v2` | `BLOCK_SELF_APPROVAL` | Same identity requested and approved. |
| Q03 | `CHANGE` | `DQ-AMOUNT-PRESERVATION/v2` | `BLOCK_TESTS` | Regression tests `FAIL`. |
| Q04 | `RETIRE` | `DQ-AMOUNT-PRESERVATION/v1` | `BLOCK_CRITICAL_REPLACEMENT` | `CRITICAL` rule lacks verified replacement. |
| Q05 | `RETIRE` | `DQ-LEGACY-CHANNEL/v1` | `APPROVE_RETIRE` | `WARN` legacy rule with consumer notice and reviews met in fixture. |
| Q06 | `EMERGENCY_PAUSE` | `DQ-REF-CUSTOMER/v1` | `APPROVE_EMERGENCY_PAUSE` | Incident/fallback present; expiry within 2 hours. |
| Q07 | `NEW` | `DQ-SOURCE-PRESENCE/v1` | `BLOCK_OWNER` | Owner omitted. |
| Q08 | `NEW` | `DQ-EMAIL-DOMAIN/v1` | `BLOCK_PRIVACY` | Requires privacy review, not yet completed. |
| Q09 | `CHANGE` | `DQ-UNIQUE-ORDER/v2` | `APPROVE_CHANGE` | Critical replacement plan verified, tests and rollout complete. |
| Q10 | `RETIRE` | `DQ-TIMELINESS/v1` | `BLOCK_CONSUMER_NOTICE` | Consumer notification gate unmet. |

Eligible requests: **Q01, Q05, Q06, Q09** (4 total). Blocked: **Q02, Q03, Q04, Q07, Q08, Q10** (6 total). Eligibility does not imply **real signing or deployment**; the fixture contains no actuator or live registry.

`CRITICAL` comprises **Q01, Q03, Q04, Q06, Q07, Q09** = 6, with **Q01, Q06, Q09** = 3 eligible and **Q03, Q04, Q07** = 3 blocked. `WARN` comprises **Q02, Q05, Q08, Q10** = 4, with **Q05** = 1 eligible and **Q02, Q08, Q10** = 3 blocked.

`Q04` requires a verified replacement or explicit executive risk acceptance because it is a **critical retirement**; `Q05` is a legacy `WARN` rule that met consumer impact/notice checks in the sample policy. Never assume every `WARN` rule can be deleted without review.

`Q06`: `as_of=09:00 UTC`, `expires_at=10:00 UTC`, duration **1 hour**, within the 2-hour limit. **No** live runtime pause occurs in the fixture.

\[
\mathrm{FixtureEligibleShare}=\frac{4}{10}=40\%,
\quad \mathrm{FixtureBlockedShare}=\frac{6}{10}=60\%.
\]

These are **ratios from 10 author-crafted test requests**, not an organization's real approval rate or "40% rule quality".

### 16.3. Exercise 3 — SQL Mutations

Results below assume **mutating only the stated field**, leaving all other reviews/flags at golden dataset defaults:

| Independent Mutation | New Decision | Rationale |
|---|---|---|
| `Q02` approver changed to independent `reviewer-02`. | **`APPROVE_CHANGE`** | SoD passes; `WARN` `CHANGE` tests/rollout pass. |
| `Q03` tests `FAIL`→`PASS`. | **`APPROVE_CHANGE`** | Critical `replacementVerified=true` passes the next gate. |
| `Q04` `replacementVerified` false→true. | **`APPROVE_RETIRE`** | `CRITICAL` replacement and consumer notice both pass in model. |
| `Q05` `consumersNotified` true→false. | **`BLOCK_CONSUMER_NOTICE`** | `RETIRE` requires notifying consumers. |
| `Q06` expiry 10:00→12:00 (`as_of` 09:00). | **`BLOCK_EMERGENCY_SAFEGUARDS`** | 3-hour duration exceeds 2-hour cap. |
| `Q06` `fallbackReady` true→false. | **`BLOCK_EMERGENCY_SAFEGUARDS`** | Lacks compensating control. |
| `Q07` owner null→`owner-07`. | **`APPROVE_NEW`** | All remaining gates pass. |
| `Q08` `privacyApproved` false→true. | **`APPROVE_NEW`** | Privacy gate passes assuming real signed approval. |
| `Q09` `rolloutReady` true→false. | **`BLOCK_ROLLOUT`** | Cannot activate without rollback/canary plan. |
| `Q10` `consumersNotified` false→true. | **`APPROVE_RETIRE`** | Remaining gates satisfied. |

**Note:** `Q06` asks to "set expiry to 12:00" without changing `as_of`, giving a 3-hour span. For **`Q04`**, changing from `BLOCK` to `APPROVE` is model-only; production must still verify the successor **is actually running**, zero overlaps/gaps, consumer impact, and audit retention.

If you keep the **original oracle** in SQL/Java while mutating inputs, the mutated case must return `MISMATCH`. That is the **expected behavior of a regression test** when fixtures change without approving a new oracle—never alter the oracle to mask broken logic.

### 16.4. Exercise 4 — Java and Trust Boundaries

1. Java prints **10 lines `Q01..Q10`** plus one summary line `PASS: requests=10, eligible=4, blocked=6, oracle_mismatches=0, deployed=0, retired=0`.
2. `Instant.parse` pins `as-of` so `Q06` always tests the same 1-hour deadline regardless of when it runs. `Instant.now()` would cause golden tests to drift over time.
3. The oracle defines expected results from **requirements**. Generating the oracle via `evaluate()` and comparing against itself allows a bug to shift both expected and actual identically while keeping tests green.
4. Removing the branch blocking `RETIRE CRITICAL` without replacement turns **`Q04`** into `APPROVE_RETIRE`, causing the exact oracle check to `FAIL`.
5. **Yes.** One false block and one false approval preserve the `4/6` totals; compare exact `requestId→decisionCode` pairs, especially for critical controls.
6. **No.** Synthetic input flags must be backed by signed approval/test artifacts, authorities, and revisions. A pure function cannot stop a caller from passing `true`.
7. Resubmitting the same `request_id` with identical revision/payload can be handled idempotently; same ID/revision with a different payload must emit **`REQUEST_ID_CONFLICT`** and quarantine/audit; a valid new revision requires fresh approval.
8. **No.** The code makes zero IAM calls, emits no signed events, creates no tables, and calls no deploy/pause APIs. It solely evaluates in-memory policy and prints expected results.

### 16.5. Exercise 5 — Separation of Duties and Valid Approvals

1. `Q02` has `owner_id=approver_id=actor-02`, violating **independent final approval**. One individual could bypass checks or hide impacts of their own proposal. The gate emits `BLOCK_SELF_APPROVAL` regardless of whether SQL executes cleanly.
2. A data engineer reviews code and tests technically; for **`CRITICAL` business policy** changes, data owner/steward/final approver sign-offs per the authority matrix are required. Never let code authors unilaterally alter business rules.
3. A valid approval binds `request_id,request_revision,proposal_digest,rule definition/build digest,scope,decision,actor authenticated identity,authority at decision time,policy_version,decision_at`. When proposal content mutates, revision/digest changes and old approvals no longer apply.
4. If authority is revoked prior to cutover, **never assume the old approval remains valid** without checking revocation/effectiveness policy. Revalidate authority at request and deployment time, or obtain re-approval from an authorized person.
5. Distinct display names can mask the same user, group accounts, or secondary accounts. Enforce **IAM principal IDs, role memberships, delegated authorities, scopes, and separation rules**—never compare raw display strings.
6. In a two-person team: the proposer must not final-approve their own critical change; obtain approval from an independent owner/steering committee or authorized cross-team reviewer, plus signed risk acceptance, audit, and post-change review. **Compensating controls must enforce genuine independence per policy**, not merely asking a teammate to click approve.
7. If policy requires **consumer acknowledgment**, a sent email does not prove consumer acceptance. `Q10` must remain `BLOCK_CONSUMER_NOTICE` until contracted evidence arrives; if policy requires delivery confirmation only, record that distinction clearly without conflating the two.
8. **Engineering review** verifies code/performance/idempotency; **business owner** verifies semantics/consumer impact; **privacy/security** verifies data risks and permissions where applicable; **final authority** decides based on full evidence, risk, and SoD. No review substitutes for another when gates require both.

### 16.6. Exercise 6 — Effective Intervals and Cutover

1. `v1=[00:00,12:00)`, `v2=[11:55,+∞)` ⇒ overlap from 11:55 to 12:00 = **5 minutes**, risking double enforcement.
2. If v2 starts at exactly 12:00, adjacent half-open intervals **do not overlap**; at 12:00 sharp, v1 ends and v2 begins.
3. **Yes**, provided v2 runs in `SHADOW` with no official blocking/alerting side effects. `v1` stays the sole `ENFORCING` version; shadow outputs remain separated without multiplying business defects.
4. `v1` ends at 11:55 while `v2` starts at 12:00 ⇒ **5-minute unprotected gap** with zero enforcing control in scope; requires `HOLD`/alert/rollback or schedule adjustment.
5. **No.** The same logical record can produce differing v1/v2 evaluations; store by rule version/experiment mode rather than summing them into two business errors or double-quarantining when policy allows one enforcer.
6. `approved_digest != deployed_digest` ⇒ **`STOP`/`HOLD`** and investigate unapproved artifact/config drift; never report activation `PASS` even though `Q09` passed governance review.
7. **Never** overwrite/delete v2 results into v1. Rollbacks are **versioned changes** preserving historical outcomes/side effects and actual effective intervals while reconciling consumer effects.
8. A query detecting overlaps after two workers already deployed runs **too late** to stop double processing; use transactions/exclusions/locks, writer fencing, idempotency, and runtime attestations. Queries remain valuable as watchdogs and audit controls, not preventive gates.

### 16.7. Exercise 7 — Emergency Pause and Data Consequences

1. Under the sample policy, `Q06` achieves **`APPROVE_EMERGENCY_PAUSE`**, with incident `INC-SYN-006`, fallback true, and expiry 10:00 UTC—exactly 1 hour from as-of.
2. If expiry exceeds 2 hours or precedes as-of, block with **`BLOCK_EMERGENCY_SAFEGUARDS`**. Extending an emergency exception requires a new event/approval, never mutating the old deadline and losing audit.
3. A **notification-only** pause still persists actual `rule_outcome=FAIL/PASS`, normal evaluation coverage, and `NOTIFICATION_SILENCED` status—never hiding data-quality findings.
4. A **blocking-only** pause does not authorize publishing `FAIL`s arbitrarily: require `ALLOW_WITH_EXCEPTION` or `HOLD`/`FALLBACK` per scope/approver/expiry while preserving findings and impact evidence.
5. `eligible=10_000,evaluated=0` ⇒ `evaluation_coverage = 0/10_000 = 0%` and `rule_outcome = NOT_EVALUATED_PAUSED` (or explicit not-evaluated reason), **not** `PASS = 100%`. Data publication may require `HOLD` or compensating review.
6. Silence/`ACK` is solely a communication/incident-awareness state and **never flips `FAIL` to `PASS`**. This holds even when on-call clicks "acknowledged" while the source remains broken.
7. Never re-enable **unconditionally** if the old rule caused an outage; at expiry, reconcilers check health, approved fallback/restore plans, runtime coverage, and incident extensions. `HOLD` + escalation may be required instead of blind restore or extension.
8. Unreviewed continuous extensions turn an emergency into a **permanently disabled control**, erasing visibility, consumer protection, owner accountability, and risk acceptance. Track duration, scope, cumulative time, approvals, incident status, and watchdog health.

### 16.8. Exercise 8 — Metrics and Denominators

\[
\mathrm{EligibleShare}=\frac{4}{10}=40\%,\quad
\mathrm{BlockedShare}=\frac{6}{10}=60\%.
\]

\[
\mathrm{ExactOracleAgreement}=\frac{10}{10}=100\%.
\]

Among `CRITICAL` (6 requests): eligible `3/6 = 50%`, blocked `3/6 = 50%`. Among `WARN` (4 requests): eligible `1/4 = 25%`, blocked `3/4 = 75%`. This is a **fixture distribution**, not representative of all policies.

Six primary block codes appear **once each**: `BLOCK_SELF_APPROVAL`, `BLOCK_TESTS`, `BLOCK_CRITICAL_REPLACEMENT`, `BLOCK_OWNER`, `BLOCK_PRIVACY`, `BLOCK_CONSUMER_NOTICE`. **Do not** extrapolate real-world failure prevalence from a frequency of 1.

The 40% approval share measures only **gate-eligible share across ten purposefully constructed requests**; its denominator is not eligible records in a DQ pipeline, and it does not measure data completeness or accuracy. A non-running runtime rule can emit **0 observed `FAIL`s** while `eligible_n > 0, evaluated_n = 0`; dashboards must report `NOT_EVALUATED`/`MISSING_RULE_EVALUATION`.

`approved_not_deployed_backlog` counts **approved changes past SLA/effective deadline without verified runtime activation/retirement**; its denominator can be total approved changes due, **separating pre-deadline pending and cancelled requests**. The fixture has 4 eligible candidates and 0 deployments because it does not run production—never treat those as "4 overdue deployments".

An invalid rate drop from 10%→2% after v2 cutover may stem from **policy/version changes, changed denominators, or falling source coverage**. Run v1/v2 side-by-side in shadow on the same snapshot to isolate policy effects, and monitor data drift/quality independently before claiming the source improved 80%.

Five recommended watchdog metrics: **critical unprotected scopes**, **approved/not-active over SLA**, **runtime rule digest drift**, **unreconciled expired emergency exceptions**, and **evaluation coverage/`NOT_EVALUATED`**. Supporting metrics: pending approval age, audit completeness, enforcement overlaps, alert delivery failures, and consumer notice gaps.

Two signs of exception abuse: **repeated pause extensions exceeding risk budgets without review** and **overly broad scopes or missing expirations**; also watch for waivers turning `FAIL` into `PASS` or expired-authority owners still signing.

### 16.9. Exercise 9 — Runbook for Investigating Invalid Changes

1. **`Q03` tests `FAIL`:** keep v1 enforcing, lock candidate build/config/evidence, compare expected vs. actual oracle on the exact fixture/snapshot, determine rule bug vs. test bug, fix and create a new proposal revision if semantics changed, re-run regression/performance/privacy checks, and re-submit for review/approval. Never disable failing tests to get approval.
2. **`Q04` needs urgent halt of `CRITICAL` rule due to outage:** open a dedicated **emergency incident** with approvers/owners/compensating controls/timebox; never abuse `RETIRE` as an "instant off button" without replacement. Extraordinary risk acceptance outside standard policy requires scoped, authorized exceptions and post-incident review.
3. **`Q08` privacy:** protect raw emails, customer IDs, dynamic field names, test payloads, logs, stack traces, CI artifacts, screenshots, request metadata, and reference links; never copy real records into repos. Synthetic fixtures use reserved domains and test-only sinks; privacy reviews verify classification, access, and retention.
4. **`Q09` overlap:** inspect desired intervals and actual attestations per runner/partition, digests, modes, effective timestamps, fencing, and idempotency ledgers. `HOLD` cutover or roll back one enforcer, reconcile doubly evaluated/blocked rows, repair the schedule via a revisioned decision, and confirm zero gaps/overlaps before closing.
5. **`ACTIVE` with zero evaluations:** never report `GREEN`; check source/runner heartbeats, expected vs. observed populations, and `last_successful_evaluation_at`. Emit `MISSING_RULE_EVALUATION`/`NOT_EVALUATED`; `HOLD` publication when critical scopes are unprotected.
6. **Retired yet still emitting findings:** inspect effective timestamps, event time vs. processing time, replay/backfill policy, and actual runner digest. If it is an audited **historical replay using `rule_version` v1 on an old input snapshot**, it may be legitimate; if it is **new evaluation outside the effective interval**, it is unapproved runtime drift requiring stop/quarantine and reconciliation.
7. **`Q10` consumer objects:** do not pass the consumer notice/acceptance gate if policy mandates acknowledgment and they have not accepted. Review impact, negotiate replacement/exception/effective time, log blocker, and defer retirement.
8. **Change completed:** requires signed approval for the exact revision, deployment/retirement event, verified runtime digest/version and effective interval, source/evaluation coverage, consumer outcomes, zero duplicate enforcers, valid exceptions, rollback readiness, and immutable audits/evidence—"ticket closed" is insufficient.

### 16.10. Exercise 10 — Production Design for Three Sources

**(1) Proposal schema (at least 15 fields):**

```text
request_id,request_revision,action
rule_id,current_version,candidate_version
environment,tenant_scope,source_system,dataset_id
quality_dimension,record_grain,population_definition
expected_source_manifest,denominator_policy
predicate_ref,code_digest,rule_config_version
reference_snapshot_ref,lookup_as_of
severity,reason_code,decision_on_fail
owner_id,proposer_id,approver_id,reviewer_roles
synthetic_oracle_ref,regression_result_ref
privacy_classification,privacy_review_ref
consumer_inventory,consumer_notice_evidence
effective_from,effective_to,rollout_plan_ref
rollback_ref,compensating_control_ref
proposal_digest,policy_version,created_at
```

Never embed raw card/customer/payment data in the proposal; evidence refs need proper access controls and retention.

**(2) Role matrix:** `ORDER_API`/`CRM_SYNC`/`PAYMENT_LEDGER` each have an accountable business/data owner by source/scope; stewards review rule semantics and denominators; engineering reviews builds/deployments; privacy/security reviews when classification requires; final approvers distinct from proposers hold criticality-matched authority; consumer owners approve contract-breaking retirements; on-call runs emergency workflows without self-extending exceptions. Critical `PAYMENT_LEDGER` rules may additionally require owner/finance/compliance risk sign-off per policy.

**(3) `NEW`/`CHANGE`/`RETIRE`/`PAUSE`:** `NEW` creates rule/owner/version plus shadow/tests; `CHANGE` diffs v1/v2 on identical snapshots; `RETIRE` requires verified replacement/consumer notices/history archival; emergency pause is incident-only, scoped, timeboxed, with fallback/expiry. Never substitute direct edits to `enabled` for any of these transitions.

**(4) Tests:** build synthetic orders/customers/payments and reference fixtures isolated from production, covering positive/null/missing, duplicate business keys, out-of-domain numbers, late events, missing references, amount mismatches, partial source coverage, date/timezone boundaries, and retries. Run v1/v2 on identical input snapshots in shadow, comparing exact reason/affected records and denominators; test rollback prior to cutover.

**(5) Reference outage:** reference-dependent FK/accuracy rules return `NOT_EVALUATED_REFERENCE_UNAVAILABLE`; never mark every customer `UNKNOWN` or fake `PASS`. Source presence and rule-evaluation coverage stay independent; critical release gates `HOLD` or use approved fallbacks; governance opens an incident with owner and post-recovery replay plan.

**(6) Idempotent actuation:** use immutable approval events + request revision/digest, scope-level locks/exclusions, writer fencing epochs, deployment operation IDs, and transactional/outbox reconciliation. Enforcers pick one version per scope/interval, runners log attestation digests, and consumer retries use stable IDs to avoid multiplying blocks. Audit all desired and observed states.

**(7) History v1/v2:** persist evaluation results keyed by `(rule_id,rule_version,source_snapshot,execution_run,cutoff)`, never overwriting. Dashboards mark policy cutover times, separating v1/v2 series or showing adjusted comparisons on the same snapshot—never claiming invalid rates fell due to source improvements when predicates changed.

**(8) Signed approval/retirement audit event:**

```text
decision_event_id
request_id,request_revision,proposal_digest
rule_id,current_version,candidate_version,scope
action,decision_code,policy_version
actor_principal_id,actor_role,authority_ref
steward_review_event_ref,engineering_review_ref
privacy_review_ref,consumer_notice_ref
test_oracle_ref,regression_summary_digest
reference_snapshot_ref,rollout_plan_ref,rollback_ref
critical_replacement_coverage_ref
effective_time,decision_at,expiration_time_if_any
incident_id_if_emergency,fallback_ref
prior_decision_event_id,signature_or_immutable_event_digest
runtime_attestation_ref,retirement_archive_ref
```

Fields require IAM protection, versioning, and retention; never trust unauthenticated actor names in client JSON.

**(9) Three conditions never to skip even when reducing alerts:** **preserve critical control coverage**, **never treat `NOT_EVALUATED` as `PASS`**, and **forbid self-approval/unauthorized retirement**. Additional invariants include consumer impact, privacy controls, and preventing double-enforcement from overlaps.

**(10) Post-change verification:**

```text
[ ] Approved proposal revision/digest = actual deployed rule digest
[ ] One intended ENFORCING rule version per critical scope/time
[ ] Old version has correct effective_to and archived results
[ ] Expected source partitions/windows are present or flagged
[ ] Eligible vs evaluated records reconciled; unknown is visible
[ ] Reference snapshot as-of and cardinality verified
[ ] No unapproved exceptions / expired pauses without reconciliation
[ ] All consumer notices and owner acknowledgements recorded
[ ] No duplicated quarantine/notification effects from retries
[ ] Canary/regression and rollback smoke tests match exact oracle
[ ] Runtime heartbeat, SLO and critical watch alerts operational
[ ] Signed final deployment/retirement report with owners and timestamps
```

For critical `PAYMENT_LEDGER`, if a scope lacks a verified enforcer/fallback or the evaluator misses eligible records, emit **`HOLD`/incident** per risk policy—never declare success merely because approvals were gathered.

### 16.11. Pre-Approval Checklist for a Rule Change

**A. Definition and Ownership**

1. `rule_id` and `candidate_version` immutable, with source/tenant/dataset/grain and owner.
2. Dimension, expected behavior, predicate, applicability, severity, and reason code clear.
3. Expected source population, manifest, denominator, and `NOT_EVALUATED` semantics unambiguous.
4. Current rule version and any alternative/existing coverage documented.
5. Data lineage, reference as-of, and consumer dependencies accurately scoped.
6. Proposal states business rationale, baseline evidence, and risk classification—not merely "fewer alerts".

**B. Reviews and Evidence**

7. Business/steward/engineering reviews from the right people, exact candidate revision, and still active.
8. Final approver authorized and independent of requester per SoD policy.
9. Unit/regression/negative/boundary tests have an **independent oracle**, never derived from actual outputs.
10. Performance, failure modes, source coverage, and unavailable-reference behavior verified.
11. Privacy/security review completed where classification requires.
12. Consumer acknowledgments/notices evidenced for contract changes or retirements.
13. Approval events bind proposal digest, policy version, and actor identity—never self-declared `approved=true`.

**C. Rollout, Pause, and Retirement**

14. Shadow/canary, effective UTC interval, rollback owner, and stop conditions explicit.
15. Critical replacement plan covers the same risk, dimension, grain, scope, and consumers, and is verified.
16. Zero unintended `ENFORCING` overlaps or gaps per source/tenant/partition.
17. `ACTIVE` only after runtime attestation, never from control-plane approval alone.
18. Emergency pause specifies incident, fallback, scope, pause mode, approver, and expiry.
19. Disabled rules never turn `FAIL` into `PASS` or evaluation coverage into 100%.
20. Retired/superseded versions preserve historical findings, decision/waiver histories, and consumer lineage.

**D. Monitoring and Auditing**

21. Desired registry state reconciled against observed runtime state.
22. Owners, statuses, pending/block reasons, and remediation deadlines visible.
23. Dashboards separate policy effects, data drift, and lost evaluations.
24. Alerts/watchdogs cover approved-not-active, expired pauses, missing critical coverage, and digest drift.
25. Corrections/replays preserve stable IDs, source/output versions, and idempotency.
26. Rule exceptions track scope/time/reason without hiding from control reports.
27. Governance/lineage metadata protected by permissions; raw sensitive payloads excluded from approval logs.
28. Change `CLOSED` state defined by **runtime/consumer evidence**, not ticket status alone.

### 16.12. Five Quick Self-Check Questions

**Question 1.** The proposer of `Q02` verifies test results and final-approves. Since all tests `PASS`, is it acceptable?

**Answer:** **No.** `Q02` violates **Separation of Duties**, yielding primary decision `BLOCK_SELF_APPROVAL`. Test evidence does not replace independent approval authority.

**Question 2.** `Q04` wants to retire a `CRITICAL` reconciliation rule without a verified replacement. Can it retire to cut alert noise?

**Answer:** **No under the sample policy**: `BLOCK_CRITICAL_REPLACEMENT`. For a real incident, use an authorized, timeboxed emergency/risk exception with fallback rather than deleting critical controls indefinitely.

**Question 3.** `Q06` gets `APPROVE_EMERGENCY_PAUSE`. Does that mean the rule is already paused?

**Answer:** **Not yet.** That is only a **decision candidate** in the fixture. Runtime pausing requires a signed event, exact scope/expiry, deployment attestation, and watchdog; the fixture executes zero live pauses.

**Question 4.** v1 `ENFORCING` until 12:00, v2 `ENFORCING` from 11:55. Does running two checks concurrently protect data better?

**Answer:** Not by default. There is a **5-minute overlap**, risking double-blocking and duplicate findings. To compare v2, run v2 in `SHADOW` mode; keep one enforcer per policy.

**Question 5.** Post-deployment, `COUNT(FAIL)=0` while `eligible_n=10000, evaluated_n=0`. Can dashboards show DQ `PASS`?

**Answer:** **No.** `evaluation_coverage=0%`, outcome `NOT_EVALUATED` or missing evaluation. Inspect monitor/runner/source and apply `HOLD`/fallback per risk.

### 16.13. Summary: Rules with Owners, Versions, Evidence, and Endings

A data quality governance process can be expressed as **four contracts**:

| Contract | Guarantees That Must Be Proven |
|---|---|
| **Proposal** | Rule/version/scope/denominator, business goal, impact, tests, and clear owner. |
| **Approval** | SoD, authority, steward/engineering/privacy/consumer reviews per policy, signed decision on exact revision. |
| **Activation** | Single enforcer per scope/time, verified artifact digest, source/evaluation coverage, and rollback. |
| **Retirement** | Verified sunset/replacement or accepted exception, timebox, runtime verification, consumer notice, and history. |

In the golden dataset, **10 requests** yield **4 eligible decisions** and **6 blocked decisions**. PostgreSQL and Java 17 verify exact per-request decisions, yet **0 rules are actually deployed or retired** because this lesson simulates only the governance gate. When integrating into a **DATA_QUALITY** pipeline, connect the policy engine to **authorized workflows, immutable approval ledgers, effective-dated rule registries, runtime attestations, quality gates, consumer impact analysis, and emergency watchdogs**.

**Takeaway:** **Governing a rule is not flipping an `enabled` column from false to true or back.** It is the evidence-backed discipline of **proposing accurately, approving by the right authority, activating the right version, monitoring the right population, and retiring within exact scope**. A paused rule does not auto-`PASS`, an approved rule is not auto-`ACTIVE`, and a retired rule never erases history. Applying these principles rigorously enables **DATA_QUALITY** to safeguard completeness, validity, accuracy, consistency, uniqueness, and timeliness even as policies, upstream data, and pipelines continuously evolve.
