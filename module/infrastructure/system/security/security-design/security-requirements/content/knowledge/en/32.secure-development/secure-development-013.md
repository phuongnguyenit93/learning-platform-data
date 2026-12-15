# Defect severity and SLA

## 1. Problem to solve

A security defect can only be managed consistently when an organization knows how severe it is, who owns it, which milestones must be met by when, and what evidence closes the obligation.

Statements like "Critical bugs are fixed immediately" or "High bugs are fixed in two weeks" omit vital decisions: when does the clock start, does it use calendar hours or business hours, does "fixed" mean merged code or deployed, does changing owners reset deadlines, and does downgrading severity erase past-due violations?

In the **Secure development** chapter of module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, this lesson turns risk-control objectives into measurable, verifiable requirements. Defect classification, response, mitigation, remediation, verification, auditing, and recovery must connect across the development lifecycle.

After this lesson, learners should be able to:

- Separate severity, priority, risk, confidence, and remediation status.
- Define SLA milestones, time sources, calendars, and completion criteria.
- Manage severity changes, duplicates, team transfers, exceptions, and controlled pauses.
- Accept fixes across the right artifacts, configurations, and deployment scope.
- Design audits, metrics, alerts, and deadline-logic tests.

Tiers, time budgets, and thresholds in this lesson are illustrative policies, not default commitments or universal mandates. When adopting for a product, risk owners and involved teams must lock them to concrete scope.

## 2. Distinguishing severity, priority, risk, and SLA

| Concept | Primary question | What must not be inferred |
| --- | --- | --- |
| Severity | If exploited in the defined context, how grave are the impact and preconditions? | That every bug of equal severity must be worked in identical queue order |
| Priority | Right now, which item needs attention first and with what urgency? | That a lower-priority task automatically has lower severity |
| Risk | Likelihood/consequence in a concrete environment and timeframe, factoring controls and exposure | That a single tool severity score equals the entire risk decision |
| Confidence | How certain is the available evidence? | That unverified items have zero impact |
| Status | Which step is work at: intake, triage, mitigating, fixing, verifying, accepted risk, etc.? | That manually changing a status proves technical milestones passed |
| Defect SLA | Commitments on milestones, deadlines, scope, pass criteria, and ownership | That one due date describes every handling phase |

Here, SLA means a handling commitment defined by the organization, whether applied internally or as part of a specific agreement. Internal targets and external commitments can differ in scope and authority; systems must record which policy applies rather than inferring obligations from ticket labels.

For instance, a Medium severity bug actively abused in an exposed path may demand high priority and incident handling. Conversely, a High bug in an unshipped scope still needs deadline management and release-gating; zero live traffic does not downgrade potential impact to Low.

When signs of active attack/incident exist, containment and incident response follow dedicated triggers. An illustrative 72-hour permanent-fix SLA never permits waiting 72 hours before stopping ongoing harm.

## 3. Building a grounded severity rubric

### 3.1. Dimensions to evaluate

An assessment should cover at least:

- Impact on confidentiality, integrity, availability, and business invariants.
- Scope of affected resources, tenants, users, environments, and data.
- Access preconditions: networking, authentication, starting privileges, user interaction, or required configs.
- Reachability of the defective path, complexity, and evidenced exploitation assumptions.
- Currently effective controls and their limits.
- Evidence, open uncertainties, confidence, and verification owner.

Do not pick the worst imaginable impact without explaining the path and assumptions. Nor downgrade severity solely for lacking a complete PoC when credible evidence shows an unauthorized access path.

Tool scores or labels are one input. If applying a scoring method, record the method/version, selected factors, and mapping to organizational severity. Never assume all scanners, bug classes, and environments share one scale.

### 3.2. Illustrative rubric

| Tier | Guiding description in example policy | Evidence to clarify |
| --- | --- | --- |
| Critical | Credible exploit path with very high impact on admin privileges, broad data/scope, or core invariants | Access conditions, effective privileges gained, scope, controls, and exposure |
| High | Significant impact on critical data/privileges/functions under defined conditions | Tenant/object bounds, entry privileges, data/effects, and prerequisites |
| Medium | Bounded impact or exploitability yet still meaningfully violates security requirements | Proven constraints, residual risk, and effective controls |
| Low | Low direct impact in assessed context, typically needing defense-in-depth or limited deviation | Why impact is low, assumptions to preserve, and re-evaluation triggers |
| Undetermined | Insufficient data to finalize severity | Provisional severity per approved principle, owner, and triage deadline; never default Low |

This rubric is a specification starting point, not a rigid lookup table from bug names. "Authorization flaw" spans vastly different scopes; "missing header" has no fixed severity absent effect and context analysis.

### 3.3. Provisional severity and edit authority

When data is incomplete, assign provisional severity alongside stated assumptions. Policy must define choosing an appropriately conservative tier and a triage deadline; never leave items "undetermined" indefinitely with zero deadline.

Downgrading a finding requires rationale and matching approval authority. Never lower tiers merely because deadlines approach, staffing is tight, or vendors lack patches. Those affect remediation/exception plans, not technical impact.

Preserve old/new severity history, actor, timestamp, rationale, and deadline impact. When correcting initial misclassifications, never overwrite history as though the old tier never existed.

## 4. Threat model for the defect handling workflow

### 4.1. Assets and assumptions

Assets include trustworthiness of risk decisions, on-time remediation capability, fix evidence, and sensitive details inside defect records. Flawed workflows can leave severe defects alive long-term or yield compliance reports diverging from reality.

Assume data-entry mistakes, routing delays, lagging sync tools, or limited-privilege actors trying to make dashboards look cleaner. No attacker needs to compromise the system for deadlines to reset, defects to close unverified, or owners to disappear.

| Risk ID | Scenario | Consequence | Requirement direction |
| --- | --- | --- | --- |
| SLR-01 | Waiting for verification/PoC before setting start anchor | Hides how long the defect was known | Anchors from trusted sources, recording intake and discovery events |
| SLR-02 | Unclear severity defaults to Low or stays pending forever | Delays handling potentially severe bugs | Provisional tiers, triage deadlines, and escalations |
| SLR-03 | Team transfer, rescan, duplicate merge, or ticket import resets clock | Extends deadlines without a risk decision | Preserve anchors/history/scope and merge rules |
| SLR-04 | Downgrading severity near deadline | Erases breaches or weakens remediation urgency without basis | Approvals, audits, and deadlines do not auto-relax |
| SLR-05 | Using business hours when policy mandates calendar hours | Wrong due dates, especially over weekends or timezone shifts | Versioned calendars/units/timezones and boundary tests |
| SLR-06 | Marking fixed upon code merge | Defect persists in artifacts/deployments | Evidenced milestones and closure scope |
| SLR-07 | Treating mitigations or accepted risk as permanently fixed | Masks residual risk and remaining obligations | Separate containment, fix, verification, and exceptions |
| SLR-08 | Unbounded pauses or double-counting overlapping pauses | Uncontrolled deadline extension | Pause authority, intervals, applicable clocks, and interval union |
| SLR-09 | Reopen/regression creates unlinked new ticket | Loses history and risk age | Reopen rules and evidenced new episodes |
| SLR-10 | Delayed alerts, missing owner, or broken sync | Overdue items sit unhandled | Routing, alert deadlines, retries, and escalations |
| SLR-11 | Restore loses policy revisions or breach history | Misjudges obligations and reporting | Preserve events, policy versions, and controlled recalculation |
| SLR-12 | Logs/tickets expose credentials, PoCs, or customer data | Expands exposure from defect tracker itself | Access controls and evidence minimization |

### 4.2. Invariants

1. Every active deadline has an explainable anchor, policy revision, scope, and passing milestone criteria.
2. State transitions, owner edits, or finding recreations never erase elapsed time.
3. Severity or closure is never settled solely to shrink overdue counts without basis.
4. Mitigations, risk acceptance, and fixed remain distinct in both workflows and metrics.
5. Deadline edits require authority and audits; breach history is never silently deleted.

## 5. Defining SLA milestones

### 5.1. Separating milestones

| Milestone | Illustrative pass condition | Insufficient to count as passed |
| --- | --- | --- |
| Acknowledged | System/responsible team confirms receipt with owner/routing per contract | Automated email lacking accountability if policy requires real owner |
| Triaged | Initial scope, severity/rationale, uncertainties, owner, and next-step plan established | Merely changing label to In Progress |
| Contained/mitigated | Harm-reduction control applied and verified within committed scope | Unapplied plans or undeployed configs |
| Fix available | Fix exists ready for verification | Commit/PR without proving artifacts or behaviors work |
| Fix verified | Fix passes required security/business checks on exact target | Tests on wrong build or fixer's verbal confirmation alone |
| Deployed/remediated | Committed deployments/supported branches handled per contract with evidence | New artifact built while production runs old build |
| Closed | Closure reason and matching milestones/scopes sufficiently evidenced and authorized | Marking Done without stating fixed, not affected, duplicate, or accepted risk |

Not every defect shares identical containment milestones, yet policy must state when they apply and when non-applicable is allowed. Never use `N/A` to dodge an active obligation.

### 5.2. Anchors and time sources

Separately record receipt time, trusted discovery time, ticket creation time, triage, and milestones. In the example, `T0` is the earliest time with trusted evidence that an in-scope defect candidate was received/observed by the system; do not wait for full exploit completion or team assignment to start.

For external reports, submitter-claimed timestamps are not automatically organizational receipt times. For internal scanners, verified observation events may apply per contract. Late ticket creation must preserve earlier evidenced anchors.

Incomplete reports record missing items, requester owner, and provisional state. During triage, do not automatically shift clocks to the last supplemental message. Spam or out-of-process submissions receive distinct classification rather than mixing with pending defects.

Store cross-system timestamps in standard calendar time and display with timezone offsets. Internal latency measurement uses reliable clocks; never let handlers edit completion timestamps via free-form inputs to backdate SLA compliance.

### 5.3. Calendar hours vs. business hours

Examples in this lesson use calendar hours: 1 day = 24 hours, without skipping weekends or holidays. Deadlines store as absolute instants; UI timezones never shift that instant.

If an organization uses business calendars, lock timezone, open/close hours, holidays, calendar versions, after-hours rules, and calendar-update handling. "Three business days" cannot simply add 72 hours while claiming contract compliance.

Never round timestamps to fudge boundaries. An acceptance rule might be: evidenced completion at `completed_at <= due_at` is on time; incomplete with `now > due_at` is overdue. Equality semantics at exact deadlines must align across code, APIs, dashboards, and reports.

## 6. Illustrative deadline policy

All budgets in the table run from `T0` for the same scope, in calendar time. They are not additive in sequence; spending one hour triaging does not add one hour to the fix deadline.

| Severity | Acknowledge | Triage | Containment/mitigation when applicable | Verified remediation within committed scope |
| --- | --- | --- | --- | --- |
| Critical | 15 minutes | 1 hour | 4 hours | 72 hours |
| High | 4 hours | 24 hours | 3 days | 14 days |
| Medium | 24 hours | 5 days | 10 days | 30 days |
| Low | 5 days | 10 days | Per approved plan if needed | 90 days |

For defects with active harm, incident workflows may demand faster action than these targets. Priority or extra incident clocks must never slow down existing remediation clocks.

Policy must state which environments/supported branches "verified remediation" covers, who verifies, and with what evidence. A team may separate deadlines for fixed artifacts vs. handled deployments; if so, name and track two distinct milestones.

For example, `T0 = 2026-11-27T08:00:00Z` gives a Critical defect a remediation deadline of `2026-11-30T08:00:00Z`. Displayed in UTC+07:00 that is 15:00 on those same dates—the exact same two absolute instants, not seven bonus hours.

## 7. Verifiable requirement set

Requirements below use the illustrative policy in section 6. Each product must confirm owners, scope, calendar versions, and evidence prior to adoption.

| ID | Requirement | Owner | Passing evidence |
| --- | --- | --- | --- |
| DSLA-01 | Every defect class has approved scope, owner, applicable milestones, budgets, and closure criteria. | Product/security owner | Complete fields; missing policy/owner caught and routed rather than left deadline-less |
| DSLA-02 | Severity relies on a versioned rubric recording impact, conditions, scope, controls, rationale, and confidence. | Triage/security | Two cases under same rubric yield explainable classifications rather than blind scanner labels |
| DSLA-03 | Unfinalized severities carry provisional tiers, owners, and triage limits; never default Low or infinite pending. | Triage | Cases lacking PoCs yet with credible signals get provisional tiers and active clocks |
| DSLA-04 | Priority and incident workflows stay separate from severity/SLA; active harm has dedicated containment triggers. | Response/product owner | Active-abuse cases enter response flows without waiting out longer fix deadlines |
| DSLA-05 | T0 uses trusted sources/timestamps linking intake/observations/tickets; never shifts on triage, import, or updates. | Defect platform | Delayed ticket creation or sync preserves evidenced anchors; anchor edits require authority and audit |
| DSLA-06 | Policy specifies calendar/business units, timezones, versioned calendars, precision, and boundary rules. | Platform/policy owner | Timezone, weekend/calendar, and completed_at boundary tests obey contract |
| DSLA-07 | Milestones pass only with prescribed evidence for exact target/scope; manual status edits grant no completion proof. | QA/product owner | Clicking Done, merging PRs, or typing dates fails clocks without artifact/test/deploy proof |
| DSLA-08 | Upgrading severity never resets T0; for open example clocks, new due = min(existing due, T0 + new budget). Downgrades never auto-relax or delete history. | Triage/risk owner | Upgrade/downgrade, already-past new due, and permission tests; preserves old/new revisions and reasons |
| DSLA-09 | Transfers, duplicates, merges/splits, and rescans preserve anchors, history, and obligations per impacted scope. | Product/platform | Earlier-T0 duplicates are not lost on merge; reassigning never resets due |
| DSLA-10 | Verified mitigations satisfy only their matching clock; never halt permanent fix/remediation clocks or mark fixed. | App/security | Verified feature toggles pass containment while permanent-fix clocks remain open per policy |
| DSLA-11 | Exceptions/accepted risks require authority, scope, rationale, residual risk, compensating controls, expiration, and review triggers; never reported as fixed on time. | Risk owner | Wrong-scope/expired exceptions fail; metrics separate accepted risks from remediated |
| DSLA-12 | Pauses require approved conditions, recording clock, start/end, actor, and reason; merge overlaps rather than double-counting or erasing past breaches. | Policy owner/platform | Pending vendor does not auto-pause; overlaps and open-ended pauses handled per contract |
| DSLA-13 | Fixed closures link fixes, security/business tests, and artifacts/deployments/branches per scope. | QA/release | Fixed source with vulnerable production does not report globally complete |
| DSLA-14 | Reopens distinguish incomplete fixes from evidenced new regressions/exposures; preserve links and history instead of creating unlinked tickets to erase age. | Product/QA | Reopening bad closures preserves old obligations; regressions start new episodes per policy linked to history |
| DSLA-15 | Pre-due warnings and overdue escalations exist; e.g., check clocks every 5 min, alert overdue within 10 min of reliable detection. | Operations/platform | Overdue injections, missing owners, or failed deliveries prove timely routing/escalation |
| DSLA-16 | Audits and metrics retain policy/clock/severity revisions, milestone proofs, exceptions/pauses, and breach history without leaking secrets/PoCs/excess data. | Platform/security | Decisions reconstructible; editing severity or closing tickets preserves breach events |
| DSLA-17 | APIs/workflows restrict who edits severity, anchors, milestones, pauses, exceptions, and closures; tracker/policy outages never auto-pause clocks. | IAM/platform | Low-privilege edits and sync failures produce zero unauthorized closures/extensions or obligation-free states |
| DSLA-18 | Restores/imports and policy changes preserve events with revisions, recalculate controllably, and test boundaries; never use import date as new T0. | Platform/ops | Restores yield accurate deadlines/histories; valid rebaselines record separately without overwriting old duties |

### 7.1. Detailed specification template for remediation deadlines

```text
ID: DSLA-08 / remediation clock
Objective: severity edits never reset risk age within the same scope
Anchor: T0 from trusted event per DSLA-05
Unit: calendar time, deadline stored as an Instant
Budget: per active severity and policy revision
When upgrading severity with open clock:
  candidate_due = T0 + budget(new_severity)
  effective_due = min(existing_due, candidate_due)
If effective_due is already past and milestone unmet:
  - Record overdue status, route/escalate per policy
  - Never grant a fresh budget from severity-edit time
When downgrading severity:
  - Requires policy-compliant rationale/authority
  - Never auto-relax existing_due or erase breach history
Owner: triage, risk owners, and defect platform
Evidence: T0, severity revisions, budgets, before/after dues, and milestone proofs
```

Policy must state how completed milestones are handled when fixing initial misclassifications. Never silently rewrite historical timestamps or outcomes; if measurement adjustments are needed due to bad data, record justified corrections preserving before/after views.

## 8. Clocks, state transitions, and exceptions

### 8.1. One ticket can hold multiple clocks

```text
Intake / trusted observation → T0
           |
           +→ acknowledge clock
           +→ triage clock
           +→ containment clock if applicable
           +→ remediation/verification/deployment clocks per scope
```

Clocks need not run sequentially. Completing triage does not set a new T0 for remediation if policy anchors all budgets at T0. One milestone may pass while another clock runs overdue.

Workflows may include New, Triaging, Assigned, Mitigating, Fixing, Verifying, Deployed, and Closed. Accepted Risk, Not Affected, and Duplicate are distinct grounded dispositions, not synonyms for Fixed.

### 8.2. Pauses: no automatic halting by default

The example policy defaults to zero automatic pauses. Understaffing, waiting on vendors, waiting on deploy windows, or tracker disconnects do not stop time. When special pauses are permitted, specify which clock, authority, start/end conditions, max duration, and risk monitoring while waiting.

For clocks permitting valid pauses, active obligation time can be expressed as:

```text
active_elapsed(t)
  = elapsed(T0, t)
    - duration(union(valid_pause_intervals) intersect [T0, t])

due = earliest time active_elapsed(t) reaches the clock's budget
```

Only policy-validated intervals enter the calculation. Open-ended pause intervals need caps and automatic re-evaluation conditions; never treat a `Paused` flag as an indefinite delay license.

For example, a 4-hour calendar clock starts at 08:00 the same day. Two approved pauses are 09:00–10:00 and 09:30–10:30. Their union lasts 1 hour 30 minutes, so the deadline is 13:30—never double-counted as 14:00.

Post-overdue approvals never erase occurred breach events. Correcting calendars/anchors due to wrong initial measurement data is an audited data correction, distinct from post-deadline risk acceptance.

### 8.3. Mitigations and accepted risks

Mitigations require verification criteria: deployed scope, blocked attack paths, remaining residual risks, monitoring, and invalidation triggers. A WAF rule on paper or a disabled flag in staging does not prove production is mitigated.

Accepted risks need scope, expiration, and an authorized risk owner. If deadlines adjust via an approved workflow, retain both original and new deadlines/conditions; reports must distinguish approved exceptions from on-time remediation.

Never lump fixed, false positives, duplicates, and accepted risks into one "resolved on time" count. Each disposition answers a different question with different evidence.

### 8.4. Duplicates, splits, and reopens

When merging duplicates, retain initial observations and select the right anchor per scope per policy. Newer tickets must never erase earlier evidenced timestamps. When splitting across teams/targets, preserve links and matching clocks without granting fresh budgets to existing scope.

If a defect closed mistakenly or fixes failed, reopens keep old obligations/history. If verified remediation completed and a separate change later caused a regression, a new episode/exposure may open with an evidenced anchor while linking the prior defect and history. Changing a ticket number alone does not make it a new defect.

For newly discovered scope later, record distinct timestamps/rationales and check for earlier evidence. Never retroactively lump products onto start dates predating their existence, nor use late discovery to wipe known obligations on older scopes.

## 9. Implementing deadline calculation and auditing

### 9.1. Data should be managed as sourced events

Minimum records need defect ID, scope/episode, T0 with evidence/source, severity/priority/confidence revisions, owner history, policy/calendar revisions, per-clock budgets/dues, pause/exception decisions, milestone proofs, and deployment statuses.

Critical events require actor or process identity, grounded `occurred_at`, `received_at`, rationale, and before/after versions. Never trust client-typed timestamps to mark milestones on time. When trusted system proof arrives late, correction flows verify true timestamps, keep receipt history, and flag adjusted measurements.

An alert-sent event and a confirmed SLA breach may need separation when correcting measurement errors. Retain correction trails instead of deleting original logs, while stopping false breach reporting once proven erroneous.

### 9.2. Java example for unpaused calendar clocks

This JDK 17 snippet illustrates absolute deadlines, boundary checks, and tightening on severity upgrades. Input timestamps must be verified by business layers; the code does not authenticate evidence or edit permissions.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class DefectSlaClock {
    public enum State { OPEN, MET_ON_TIME, MET_LATE, OVERDUE }

    public static Instant dueAt(Instant anchor, Duration budget) {
        Objects.requireNonNull(anchor);
        Objects.requireNonNull(budget);
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        return anchor.plus(budget);
    }

    public static State evaluate(
            Instant anchor, Duration budget, Instant now,
            Instant verifiedCompletedAt) {
        Objects.requireNonNull(now);
        Instant due = dueAt(anchor, budget);
        if (now.isBefore(anchor)) {
            throw new IllegalArgumentException("Current time precedes anchor");
        }
        if (verifiedCompletedAt != null) {
            if (verifiedCompletedAt.isBefore(anchor)
                    || verifiedCompletedAt.isAfter(now)) {
                throw new IllegalArgumentException("Invalid completion time");
            }
            return verifiedCompletedAt.isAfter(due)
                    ? State.MET_LATE : State.MET_ON_TIME;
        }
        return now.isAfter(due) ? State.OVERDUE : State.OPEN;
    }

    public static Instant tightenedDue(
            Instant existingDue, Instant anchor, Duration newBudget) {
        Objects.requireNonNull(existingDue);
        Instant candidate = dueAt(anchor, newBudget);
        return candidate.isBefore(existingDue) ? candidate : existingDue;
    }
}
```

`Duration.ofHours(72)` means 72 calendar hours, not three business days. When `verifiedCompletedAt` equals due, result is MET_ON_TIME. When incomplete and `now` equals due, the example stays OPEN at the exact boundary; immediately past due becomes OVERDUE per published rules.

The code omits pauses, business calendars, multi-scope/episodes, adjustment permissions, or breach-history persistence. Never drop it directly onto a different policy assuming it fits. `tightenedDue` also confers no authority to edit severities or reapply to completed milestones.

Invalid time proofs or out-of-domain calculations must surface as data/config errors rather than catching and returning MET_ON_TIME. When late completion shifts state from OVERDUE to MET_LATE, event logs must retain the overdue history; finishing later never erases prior breaches.

## 10. End-to-end examples and boundary cases

### 10.1. Upgrading severity does not grant 72 fresh hours

Suppose a scope has `T0 = 2026-11-27T08:00:00Z`, initially High. Policy remediation deadline is `2026-12-11T08:00:00Z`.

At `2026-11-29T20:00:00Z`, evidence confirms Critical for the defect already known since T0. Under the tightening rule for open clocks:

```text
candidate_due = T0 + 72 hours = 2026-11-30T08:00:00Z
effective_due = min(2026-12-11T08:00:00Z, candidate_due)
              = 2026-11-30T08:00:00Z
remaining time at upgrade = 12 hours
```

Never set due to 72 hours from relabeling time. If `candidate_due` is already past, the outcome is overdue requiring escalation—not a reason to pick a new anchor. If fresh incident signals arise, open incident/containment clocks per policy without pushing back existing remediation duties.

### 10.2. On-time mitigation yet late remediation

In a separate fixture, a Critical bug shares T0. Containment is verified at `2026-11-27T11:00:00Z`—3 hours elapsed, meeting the 4-hour budget.

The fix merges at 48 hours, yet deployment across committed scope is verified complete only at `2026-11-30T16:00:00Z`—80 hours elapsed. If the contract's remediation milestone includes deployment with a 72-hour cap, remediation is 8 hours late even though containment passed and PR merged ahead of deadline.

Store both outcomes. Never report every ticket SLA passed just because mitigation succeeded, nor withhold credit for on-time containment because permanent fixes shipped late.

### 10.3. Time and scope boundaries

| Fixture | Outcome under 72-hour clock from T0 |
| --- | --- |
| Evidenced completion at exact `2026-11-30T08:00:00Z` | MET_ON_TIME |
| Completion at deadline plus 1 nanosecond, now not before completion | MET_LATE; never truncate fractional units to round to on-time |
| Uncompleted, now past deadline | OVERDUE |
| Status Done without milestone proof | Creates no completion; clock still evaluated against real proof |
| Artifact B fixed while committed deployment A remains | Full-scope deployment/remediation milestone unmet |
| UI switches to UTC+07:00 | Changes display only, leaving Instant and budgets unchanged |

## 11. Alerts, escalation, and effectiveness metrics

### 11.1. Pre-due warnings and overdue alerts

Thresholds may alert at 75% and 90% clock consumption, escalating once overdue. For clocks with valid pauses, percentages follow policy-calculated active time rather than raw elapsed time contradicting dashboards.

For instance, the platform checks every 5 minutes and finishes dispatch/routing within 5 more minutes, meeting a max 10-minute target from when clocks truly go overdue per trusted time sources. That is detection/notification latency, not 10 bonus minutes added to defect SLAs.

Alerts must identify the clock, due/anchor, severity, scope, owner, and needed action. If owners are missing or routing fails, provide queues/retries/backup escalations; emitting an unreceived event does not fulfill accountability.

To prevent infinite spam, deduplicate by defect/scope/clock, revision, and threshold. Yet deduplication must not suppress new escalations when severity/scope changes. Monitor schedulers, notification queues, and delivery failures.

### 11.2. Metric denominators must be explicit

For a closed reporting period, a cohort might include all applicable remediation clocks with due dates in that period per published rules:

```text
on_time_rate
  = clocks in cohort with verified remediation at or before due
    / total applicable clocks in cohort
```

Denominators must include unclosed clocks already overdue; counting only closed tickets introduces survivor bias while hard defects remain open. For active periods, separate pending-not-yet-due from breached rather than calling all unfinished clocks late.

Exceptions/accepted risks must never enter the "fixed on time" numerator. Separately report valid exceptions, overdue without exceptions, fixed late, not affected, and duplicates per published counting rules. Duplicates can be excluded from unique defect counts without erasing obligations/scopes on original cases.

If policy allows pauses or deadline rebaselines, reports specify active deadlines, revisions, and counts/reasons of adjustments. Show original deadlines alongside effective ones so obligation shifts are not hidden.

Measure acknowledge/triage/containment/remediation durations, open defect age, overdue duration, handling percentiles, and reopen rates. Avoid single averages that mask extreme outliers. Clarify which point-in-time severity drives breakdowns instead of rewriting history as though tickets always held current severities.

### 11.3. Interpreting results

A team with high on-time fix rates yet many expiring accepted risks or unowned scopes can still carry major risk. Quickly closing many Low tickets does not offset one lingering Critical.

Process metrics inform decisions rather than replacing risk assessments. Review impact, scope, evidence quality, unknowns, and deployment status alongside rates.

## 12. Protecting workflows, data, and recovery

### 12.1. Controlled privileges and mutations

APIs/UIs must separate rights to create/intake defects, assign owners, assess severity, approve downgrades, edit anchors, confirm milestones, pause, and accept risks. Someone permitted to edit descriptions must not automatically extend due dates or self-verify fixes.

Milestone proofs need source, target, version/artifact, test outcomes, deployment scope, and verifier identity. Evidence read rights must match sensitivity, keeping tokens, live payloads, customer data, or unneeded PoCs out of broad logs.

For concurrent updates, use appropriate versioning/transactions so severity revisions, owners, or tighter deadlines are never lost. Stale cached requests must never overwrite tighter due dates. Decisions, audits, and alert obligations must persist consistently or recover without dropping events.

### 12.2. System errors are not automatic pauses

Tracker/policy outages do not suspend risk. Retain intake/events durably, alert on lost observability, and restore clocks with original anchors.

When time sources lack reliability, never declare all milestones on time or edit timestamps to silence alerts. Log timing incidents, gather trusted proof, and adjust measurements with full audits. UTC is a representation format, not proof of clock accuracy.

On restore/import, retain policy/calendar revisions and events active at decision times. If organizations change policies for open cases, execute approved migrations/rebaselines recording before/after math without resetting T0. Never use import dates as new first-seen dates.

Breach histories, exceptions, pauses, and closure proofs must restore alongside tickets. Final status fields alone cannot reconstruct obligations or prove on-time compliance.

## 13. Acceptance testing matrix

Use controlled clocks, synthetic defect records, and test evidence sources. Inspect API decisions, persisted states, audits, alerts, and deployment scopes—not merely dashboard colors.

| Test ID | Test condition | Expected outcome | Traceability |
| --- | --- | --- | --- |
| T-DSLA-01 | Report has credible risk signal without full PoC; rubric/confidence changes | Provisional severity, owner/triage limit, and rationale; never drops to Low/infinite pending | DSLA-01, 02, 03 |
| T-DSLA-02 | Scanner/intake holds trusted event predating ticket creation; client submits another timestamp | Picks trusted anchor; keeps intake/observation/create separate without trusting self-reported T0 | DSLA-05 |
| T-DSLA-03 | Calendar clock crosses weekend; same Instant shown in another timezone; separate fixture uses versioned business calendar | Computes per exact policy/calendar; UI timezone leaves due unchanged; business calendar never swaps for arbitrary calendar hours | DSLA-06 |
| T-DSLA-04 | Completion at due, due + 1 ns, now at/past due, completion before anchor or in future | Accurate boundary/precision decisions; bad inputs never round or pass on time | DSLA-06, 07 |
| T-DSLA-05 | Status set Done, PR merged, or completed_at typed without artifact/test/deploy proof | No out-of-contract milestone pass; verification rights and evidence enforced | DSLA-07, 13, 17 |
| T-DSLA-06 | Upgrade High to Critical in same scope keeping T0; separate run has new candidate due already past | Picks min of old due and T0 + new budget; overdue logged/escalated without granting 72 fresh hours | DSLA-08 |
| T-DSLA-07 | Unauthorized severity downgrade vs. authorized edit to triage data | Unauthorized change blocked; valid edit carries rationale/revision without deleting breaches or relaxing due | DSLA-02, 08, 16, 17 |
| T-DSLA-08 | Team/assignee transfer, merging earlier-T0 duplicate, scope split, and rescan | Keeps exact anchor/obligations/history per scope; no reset on new tickets | DSLA-09 |
| T-DSLA-09 | Unapproved pending vendor; two allowed pauses 09:00–10:00 and 09:30–10:30 on 4h clock from 08:00 | Pending never auto-pauses; interval union yields 13:30 due; over-limit or wrong-clock pauses caught | DSLA-12 |
| T-DSLA-10 | Wrong-scope/expired accepted risk or post-breach approval | No unauthorized exemption; never counts as fixed on time or erases existing breaches | DSLA-11, 16 |
| T-DSLA-11 | Containment met at 3h while remediation/deployment finishes at 80h on 72h Critical clock | Containment passes separately; remediation 8h late; merge/mitigation never substitutes for deploy milestone | DSLA-10, 13 |
| T-DSLA-12 | Reopen from ineffective fix; separate run is regression after verified closure | First keeps old duty; new episode gets new anchor per rationale/policy while linking history | DSLA-14 |
| T-DSLA-13 | Two concurrent edits to severity/due; stale cached request tries overwriting; low-privilege edits anchor/pause | No lost revisions or overwriting tighter due with stale data; privilege checks and audits hold | DSLA-08, 17 |
| T-DSLA-14 | Clock hits warning/due/overdue, missing owner, scheduler/queue/delivery failures | Alerts/escalations meet 5/10-min contract when healthy; observation/delivery faults caught and handled | DSLA-15, 17 |
| T-DSLA-15 | Restore/import old data, policy/calendar updates, and tracker disconnects | Restores anchors/revisions/event history; import date or outages never act as auto-pause | DSLA-05, 18 |
| T-DSLA-16 | Closed-period cohort containing on-time fixes, late fixes, open overdues, accepted risks, and duplicates | Denominator/numerator obey published policy; never drops open overdues or counts accepted risk as on-time fix | DSLA-11, 16 |
| T-DSLA-17 | Evidence holds sensitive data, unauthorized reader, logs/debug dump records | Zero leakage of secrets/PoCs/excess data; audits capture source/actor/reason cleanly | DSLA-16, 17 |
| T-DSLA-18 | Valid defect, clear severity/policy/owner, proofs and deployment completed before due | Matching clock passes on time, closure holds rationale and traceability; positive case never blocks unconditionally | DSLA-01, 07, 13, 18 |

### 13.1. Given–When–Then acceptance criteria

**AC-01 — Anchors never shift during routing.** Given a trusted in-scope event at `2026-11-27T08:00:00Z`. When tickets are created later, transferred across teams, or merged as duplicates. Then T0 and known duties remain linked to the right event; due dates do not start from team-assignment time. Changes record actor/reason/revision.

**AC-02 — Provisional severity and tightening.** Given a case lacking final proof yet carrying credible signals. When intaken/triaged. Then it gets a provisional tier and policy deadline, never pending forever. For the open High remediation clock in example 10.1, When upgraded to Critical. Then due becomes `2026-11-30T08:00:00Z`, not 72 hours past relabeling.

**AC-03 — Exact boundaries and proofs.** Given a 72-hour clock from T0 and verified milestone proofs. When completion equals due. Then on time. When completion is due + 1 ns. Then late; no rounding flips outcomes. When only Done status or self-declared timestamps exist, Then no valid completion proof forms.

**AC-04 — Pauses/exceptions never erase risk.** Given default no-pause policy. When tickets wait on vendors. Then clocks keep running. With valid pauses on the 4-hour fixture, Then due calculates via interval union as 13:30. Accepted risks/exceptions report separately with scope/expiry and never count as on-time fixes or erase prior breaches.

**AC-05 — Completion per milestone and scope.** Given on-time containment proof while fix deployment misses remediation deadline. When evaluated. Then keep containment passed separately and remediation unmet/late. Close fixed only for proven scopes; unaddressed artifacts/branches/instances retain obligations/owners per contract.

**AC-06 — Honest reporting and recovery.** Given a cohort with open overdues and accepted risks plus severity/pause/clock history. When reporting periods or restoring/importing. Then metrics uphold denominator rules, accepted risks never turn fixed, anchors/revisions never reset, and grounded corrections store separately. APIs/status labels never overwrite history as if breaches never happened.

### 13.2. Evidence to retain

Save event/anchor fixtures, sources and confidence, scopes/episodes, policy/calendar revisions, severity history, before/after dues, pause/exception decisions, milestone proofs, artifact/deployment references, and actual audit/alert/metric states.

For deadline tests, control precision and time sources instead of sleeping for days. For workflows, test APIs/privileges/concurrency and missing proofs. For restores, reconcile links and recalculated clocks rather than just checking tickets reappeared.

Unit tests of time-addition helpers do not prove workflows enforce privileges or fixes deployed. Conversely, clean dashboard displays do not prove input anchors/milestones are trustworthy. Both calculation logic and evidence chains are required.

## 14. Traceability across the development lifecycle

```text
Objective: handle risk at the right tier, on time, and across right scope
  → SLR-xx: shifted anchors, bad downgrades, proofless statuses, flawed pauses/exceptions
  → DSLA-xx: rubric + clocks + owners + pass conditions + audits
  → Intake/triage registry + privileged workflows + evidence + deadline engine
  → T-DSLA-xx and AC-xx
  → Alerts, remediation, deployment verification, reporting, and recovery
```

| Objective | Requirements | Typical verification |
| --- | --- | --- |
| Grounded classification without infinite pending | DSLA-01, 02, 03, 04 | T-DSLA-01, 07; AC-02 |
| Accurate anchors, calendars, and time boundaries | DSLA-05, 06 | T-DSLA-02, 03, 04; AC-01, 03 |
| No resets on state or scope changes | DSLA-08, 09, 14 | T-DSLA-06, 08, 12, 13; AC-01, 02 |
| Mitigations/exceptions/pauses kept distinct from fixed | DSLA-10, 11, 12 | T-DSLA-09, 10, 11; AC-04, 05 |
| Evidenced completion across exact scope | DSLA-07, 13 | T-DSLA-05, 11, 18; AC-03, 05 |
| Trustworthy alerts, metrics, privileges, and recovery | DSLA-15, 16, 17, 18 | T-DSLA-13, 14, 15, 16, 17; AC-06 |

When changing rubrics, budgets, calendars, workflows, proof requirements, or approval rights, evaluate impact on open clocks and historical reporting. Specify whether updates apply only to new cases or migrate old ones, preventing config edits from silently altering obligations.

## 15. Common pitfalls and applied exercise

| Practice | Why insufficient | How to improve |
| --- | --- | --- |
| "Critical fixed immediately." | Lacks milestones, anchors, or pass criteria | Per-phase budgets, owners, and concrete evidence |
| "Low severity because PoC is missing." | Confuses low confidence with low impact | Provisional tiers, assumptions, and controlled triage limits |
| "Transferring teams restarts SLA." | Erases elapsed risk age | Preserve anchors and obligation history |
| "Upgrading to Critical grants 72 hours from now." | Can extend deadlines on known bugs | Tightening rules on open clocks from anchors/policies |
| "Disabling feature equals fixed." | May be temporary containment/mitigation | Retain residual risk and permanent-fix clocks per contract |
| "Merged before due means on time." | Fails to prove fix verified/deployed in scope | Separate milestones and artifact/deployment proofs |
| "Accepted risk equals closed fixed." | Confuses risk decisions with remediation | Distinct dispositions/metrics, scope/expiry, and accountability |
| "Paused twice adds both durations." | Overlapping intervals get double-counted | Take union of valid intervals for matching clocks |
| "Count only closed tickets for on-time rate." | Drops open overdues causing survivor bias | Explicit cohorts/denominators distinguishing pending/overdue/exceptions |
| "Restoring tickets yields fresh SLAs." | Loses anchors, policies, and breach history | Preserve events/revisions and audited corrections |

A team sets all unverified defects to Low. T0 starts when devs accept tickets, even though scanners flagged them earlier. Near deadlines, the team downgrades severity or flips to Pending Vendor to pause. They close Fixed at PR merge without checking production. Dashboards count only closed tickets, and data restores use import dates as creation dates.

Perform the following:

1. Identify at least six violated process risks and invariants.
2. Design a severity rubric covering impact, conditions, scope, controls, and confidence; distinguish priority.
3. Define T0, each milestone, time units, calendars, and completion proofs.
4. Write six requirements with IDs, owners, pass conditions, failure behaviors, and acceptance evidence.
5. Design handling for severity upgrades/downgrades, duplicates, overlapping pauses, accepted risks, and reopens.
6. Propose metrics preserving open overdues/exceptions alongside controls preventing history loss.
7. Specify tests for timezones, deadline boundaries, proofless completions, concurrency, and restores/imports.

Before accepting the specification, check:

- Do severity, priority, confidence, and status have distinct meanings and clear owners?
- Are rubrics, policy/calendar revisions, anchors, and time sources recorded?
- Do deadlines define exact milestones/scopes, units, and boundaries?
- Do undetermined states, transfers, duplicates, rescans, and imports avoid resetting defect age?
- Do severity edits carry rationale, authority, and deadline/history rules?
- Do mitigations, pauses, accepted risks, and fixed maintain distinct conditions/evidence/metrics?
- Do closures hold test/artifact/deployment proofs across committed scope?
- Do reopens/regressions and new scopes preserve history links and grounded anchors?
- Do alerts, routing, and lost observability have budgets/owners/escalations?
- Are APIs, audits, corrections, metrics, and restores tested against hiding violations?

Severity and SLAs carry value when they drive action backed by scoped evidence while preserving the truth about risk duration instead of merely swapping ticket labels.
