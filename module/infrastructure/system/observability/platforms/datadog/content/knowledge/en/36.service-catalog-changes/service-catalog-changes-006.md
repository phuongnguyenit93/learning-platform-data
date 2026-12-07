# Scorecards and tracking operational standards

A Catalog containing complete service names does not yet show whether those services meet the organization's operational standards. Platform teams need to know which services lack contacts, observability, or troubleshooting guides, who is responsible for fixing them, and whether progress actually improves over time.

This lesson belongs to the **Catalog and changes** chapter, guiding how to use Datadog Scorecards to express standards, track outcomes, and turn gaps into remediation work. The entities, rules, numbers, and records below are self-constructed for a lab. This article does not create rules, run workflows/DDSQL/APIs, send outcomes, modify Catalog, or send reports to others.

## 1. Scorecards turn standards into checks

Datadog Scorecards evaluates entities in Catalog against rules. Default sets exist for Production Readiness, Observability Best Practices, and Ownership & Documentation; default evaluation runs every 24 hours. See [Scorecards](https://docs.datadoghq.com/internal_developer_portal/scorecards/).

One way to visualize the workflow:

```mermaid
flowchart LR
    E[Entity in Catalog] --> S[Select applicable scope]
    S --> R[Rule and evidence]
    R --> O[Outcome per entity]
    O --> A[Owner picks up remediation]
    A --> V[Re-evaluate and track]
```

Example goal for the lab group: every running service must have a responsible team, an appropriate troubleshooting guide, and the ability to find needed signals. Those goals must be broken down into explainable rules, not just a single “production ready” label.

| Component | Role in evaluation |
|---|---|
| Entity | Specific object that must meet the standard |
| Rule | A criterion with scope and check logic |
| Scorecard | Group of rules serving a governance objective |
| Outcome | Result of one rule for one entity |
| Rule owner | Team maintaining the definition and evaluation logic of the standard |
| Entity owner | Team addressing gaps on objects under its responsibility |

The last two owners may differ: platform maintains instrumentation standards, while checkout fixes its own service configuration. When a rule fails due to faulty evaluation logic, do not assign every application team to alter resources just to satisfy a broken check.

## 2. Distinguishing adopted standards from reliability outcomes

Scorecards can help track whether a practice has been adopted, yet practice compliance and user-facing outcomes are two different kinds of evidence.

| Hypothetical lab rule | Evidence the rule can support | What it does not prove on its own |
|---|---|---|
| Has owner Team | A responsible team is declared per criteria | The team will handle every incident properly |
| Has runbook link | A documentation entry point exists | Content is always accurate, accessible, and covers all failures |
| Has related SLO | A measurement target exists | The SLI is fully representative or the SLO is currently met |
| Has related monitor | Detection configuration is recorded | No false negatives or notifications always reach target |
| Has version data | Can slice by version in inspected sources | New version definitely has no regressions |

Scorecards do not replace SLOs, monitors, or incident investigation. A service passing all rules can still suffer real errors; a service failing metadata checks does not automatically mean it is breaking requests.

Use both layers together: standards reduce known gaps; metrics, logs, traces, incidents, and SLOs verify operational effectiveness. If scores are high yet on-call engineers still cannot find investigative paths, examine rule quality and actual usage rather than adding more rules just to raise check counts.

Do not call an internal scorecard an external compliance certification without the corresponding requirements, scope, and audit process. In this lesson, “meeting the standard” only means satisfying the stated rule definition and evidence.

## 3. Starting from default rules and selecting what fits

You can inspect built-in rules in each set, read their conditions, and enable what fits the environment. Default rules initially target `kind:service`; required data varies by rule. See [Scorecard Configuration](https://docs.datadoghq.com/internal_developer_portal/scorecards/scorecard_configuration/).

Do not enable every rule and treat every failing entity as equal priority. For instance, a library with no standalone traffic does not necessarily need the same telemetry criteria as an HTTP service; a rarely run job may need a different time window than an API continuously serving requests.

Lab selection workflow:

1. Read the actual criterion, not just the rule title.
2. Identify which entity kinds and lifecycle stages make the criterion meaningful.
3. Check evidence sources and observation limits.
4. Pick importance level together with the responsible maintainer.
5. Test on a small set with known expected cases.
6. Review misleading outcomes before expanding scope.

A rule detecting documentation presence is a good starting point to find services lacking guides. If the next goal is practiced runbooks, add a criterion with evidence of practice; do not interpret an existing link check as testing drills.

Default rules help start quickly, while organizational standards must reflect how real systems operate. Customization should preserve rationale and explainability rather than dropping hard rules merely to turn the board green.

## 4. Writing a contract for each standard

Before creating a custom rule, write a short contract. It ensures the check author and evaluated teams understand the same thing.

```text
Name: Checkout investigation runbook has an active maintainer.
Purpose: assigned responders can find an appropriate investigation guide.
Applicable entities: lab services in agreed operational stages.
Evidence: designated metadata source and documentation record.
Pass: meets all explicit criteria of the rule.
Fail: in scope yet evidence shows criteria are not met.
Not applicable: exclusion conditions with documented rationale.
Insufficient evidence/collection error: recorded separately with handler.
Rule owner: team maintaining the standard.
Entity owner: team fixing service gaps.
Evaluation cadence and freshness requirement: per lab needs.
Remediation guide: where to start and how to re-verify.
```

This is a design record, not an API payload or list of Datadog native fields. Do not add these fields arbitrarily to entity schemas or the rule API without corresponding support.

A rule should answer a small enough question that a failure gives clear action. A rule “service must be good” neither indicates which data to check nor what to fix. A rule “owner must be an existing Team in the chosen source” is testable, yet must state how to handle Team renames, inherited entries, or syncing sources.

Also avoid stuffing too many unrelated conditions into one rule. If a single rule checks owner, log correlation, SLO, and backups, one failure barely tells recipients what to fix. Group individual rules inside a scorecard to maintain the big picture.

## 5. Choosing scope before interpreting outcomes

Applicable scope must be defined by metadata and real intent. For custom rules using Workflow/API, the UI currently requires at least one entity kind in scope; for DDSQL, scope sits in `WHERE`. See [Custom rules — Create custom rules](https://docs.datadoghq.com/internal_developer_portal/scorecards/custom_rules/#create-custom-rules).

Example lab scope statement:

```text
Applies to services confirmed as operating in the lab.
Does not apply to pure libraries or retired entries
when outside this standard's definition.
```

When implementing, translate that statement into UI/query-supported conditions and verify against real entities. Do not assume every `env` or `lifecycle` tag is complete simply because fields exist to filter on.

A major risk is entities missing metadata dropping out of scope. If a rule filters for entities that already have an owner in order to check ownership, unowned entries may become invisible. Then the score does not prove the entire catalog has owners.

Track the expected set, the scoped set, and the delta. For new services or legacy data, specify onboarding criteria rather than granting indefinite automatic exemptions.

Scope is also a setting that can alter results without changing a single service. When editing scope, record before/after entity counts and the rationale. Do not use excluding failing entities from scope as proof that adoption increased.

## 6. Distinguishing pass, fail, skip, and missing data

The outcomes API currently uses three values: `pass`, `fail`, `skip`. Some screens also display `no data` when no result exists yet; do not send strings like `unknown` or `no data` as an out-of-schema API state. See [Update Scorecard outcomes](https://docs.datadoghq.com/api/latest/scorecards/update-scorecard-outcomes/) and [Using Scorecards](https://docs.datadoghq.com/internal_developer_portal/scorecards/using_scorecards/).

A meaningful lab operational convention might be:

| Case | Meaningful handling |
|---|---|
| In scope, full evidence, meets criteria | Pass per agreed criteria |
| In scope, readable source shows missing required item | Fail with specific reason |
| Defined non-applicability rationale applies | Skip and record reason/scope |
| Source fails or read permission insufficient | Record evaluation error; do not fake compliance evidence |
| No appropriate outcome yet | Track as unevaluated and investigate cause |

Distinguish “read metadata and confirmed no runbook exists” from “could not read metadata due to integration failure”. If a runbook is required, the first case can fail; the second is missing evidence about the object and requires fixing the check or data source.

`Skip` is not another word for pass. Nor should it be applied automatically to all collection errors, as that hides hard-to-check items from the denominator and inflates scores artificially.

If the organization grants an approved exception for a still-applicable requirement, record it explicitly as an exception with an approver and review date. Do not use a nicer status to hide unmet standards.

## 7. Reading overall scores with the right denominator

Datadog states the overall scorecard score reflects results across rules, not the percentage of entities passing every rule. Skipped/disabled items are excluded from scoring under that mechanism. See [How scores are calculated](https://docs.datadoghq.com/internal_developer_portal/scorecards/scorecard_configuration/#how-scores-are-calculated).

Manual calculation example with three entities and three applicable rules, all having valid results and no skips:

| Entity | Valid owner | Has documentation per rule | Has observational evidence per rule | Passes |
|---|---|---|---|---:|
| checkout-lab | Pass | Pass | Pass | 3/3 |
| inventory-lab | Pass | Fail | Pass | 2/3 |
| billing-lab | Fail | Pass | Fail | 1/3 |

There are 6 pass outcomes out of 9 evaluated pairs, or 66.67% by the table's calculation. Yet only 1/3 of entities pass all three rules, or 33.33%. The two percentages answer two different questions.

Because the table applies the same number of rules to each entity, the average of the three entity percentages also equals 66.67%. Do not infer from this example that every report or grouping with differing denominators aggregates identically. When scope/skips vary across entities, inspect the view definition and raw counts.

Suppose inventory's documentation fail is changed to skip for a documented reason. The illustrative set shrinks to 8 pairs, still 6 passes, raising the rate to 75%. No service added documentation in that change.

A rising score can come from fixing gaps, changing scope, skipping, disabling rules, or adding/removing entities. Reports should explain which factor changed. Track expected entity counts, outcome counts, skips, missing data, and enabled rules rather than just a single percentage line.

## 8. Using levels to show improvement order

Scorecards supports three levels to group expectations from foundational to advanced practices. See [Getting Started with Internal Developer Portal — Scorecards](https://docs.datadoghq.com/getting_started/internal_developer_portal/#step-2-evaluate-entity-quality-with-scorecards).

A lab design might look like:

| Level | Hypothetical goals | Governance question |
|---|---|---|
| 1 | Has owner, intake path, and minimal observational evidence | During an incident, does the team know who acts and what to inspect? |
| 2 | Has maintained runbook, suitable SLO, and version context | Can changes and incidents be investigated consistently? |
| 3 | Advanced checks per system needs | Which maturity practices merit further investment? |

This is a self-constructed classification, not a default rule list or mandatory product mapping. Choose levels based on goals and feasibility rather than putting every rule at the basic level just to force adoption.

Under the levels mechanism, an entity must satisfy the corresponding rules to advance; do not use a high average score to imply a failing foundational requirement was offset by many easy items. Reference [Group rules into levels](https://docs.datadoghq.com/internal_developer_portal/scorecards/scorecard_configuration/#group-rules-into-levels).

Distinguish standard progress level from service tier, incident severity, and SLO targets. A Level 3 entity does not automatically serve requests better than every Level 1 entity, nor does it justify ignoring ongoing impact.

When changing levels or rules, record the effective date. An entity dropping a level because a new standard was added differs from a service configuration regression; both need clear explanation in reports.

## 9. Custom rules need a method to produce outcomes

Creating a rule and evaluating a rule are two separate tasks. A definition with name, description, owner, and scope is not itself a program that knows how to inspect every data source.

You can start with evidence-backed manual evaluations, use queries over Datadog data, or use appropriate collectors/Workflows/APIs. Do not automate an unclear criterion merely to generate outcomes faster.

With the current DDSQL method, the query must return `entity_kind`, `entity_key`, and `state`; scope sits in `WHERE`. After successful testing, Datadog evaluates every 4 hours. Evaluation shows the last successful run, while Last Updated marks when the outcome changed. See [Custom rules — DDSQL](https://docs.datadoghq.com/internal_developer_portal/scorecards/custom_rules/#evaluate-custom-rules-using-ddsql).

This lesson does not provide guessed table/column names. When practicing, use editor-supported sources and templates, verifying entity keys against known test cases. A query returning fewer rows can omit entities that should fail if joins/filters are written poorly.

Example logic bug: wanting to verify every service has a runbook, yet starting the query from a table containing only documentation records. Services without documentation will have no result row. Design from the expected entity set and check corresponding evidence, rather than letting missing cases vanish.

For manual evaluation, store the rationale and verification source. It suits criteria requiring content judgment, yet does not keep outcomes fresh automatically after documentation or services change.

## 10. Example sending outcomes via current API

The Scorecards API currently has an endpoint to update multiple outcomes asynchronously:

```text
POST /api/v2/scorecard/outcomes
```

The illustrative payload below uses a fake ID and lab entity; it has not been sent:

```json
{
  "data": {
    "type": "batched-outcome",
    "attributes": {
      "results": [
        {
          "rule_id": "RULE_ID_LAB",
          "entity_reference": "service:checkout-lab",
          "state": "fail",
          "remarks": "Lab: metadata source readable yet missing runbook evidence per criteria."
        }
      ]
    }
  }
}
```

Check schema, site, and permission scopes at [Update Scorecard outcomes](https://docs.datadoghq.com/api/latest/scorecards/update-scorecard-outcomes/). A `202 Accepted` response indicates the request was accepted; read back results to confirm the intended outcome applied.

Do not copy `/outcomes/batch` from old examples into new implementations without checking current references; the old route is listed as deprecated in [Scorecards API](https://docs.datadoghq.com/api/latest/scorecards/).

Rule ID must point to the right criterion, and entity reference must point to the right entity/namespace in the environment. A syntactically valid string does not prove it matches the service under evaluation.

Readback can be done via UI or appropriate API; [List all rule outcomes](https://docs.datadoghq.com/api/latest/scorecards/list-all-rule-outcomes/) describes filtering and pagination. When reading many entities, do not treat a single returned page as proof the entire catalog was evaluated.

Never put tokens in remarks or shared records. Results need rationale clear enough to act on, not raw source dumps or collector credentials.

## 11. Designing an evaluator that can detect its own failures

A scheduled evaluator should separate reading evidence, making decisions, and publishing outcomes. Illustrative flow for a runbook rule:

```text
Fetch expected entity set within defined scope.
For each entity:
  If definitely not applicable: record skip with policy rationale.
  If required source cannot be read: record evaluation error for separate handling.
  If read succeeds and required item is missing: record fail with evidence.
  If all criteria are met: record pass with evidence.
Reconcile processed entity count against entities lacking outcomes.
Submit valid outcomes, then read back results.
Log run timestamp and missing/delayed parts.
```

This is descriptive pseudocode, not an executed action/script or an extra API state for errors. When the collector fails, alerting and audit trails must be designed separately; do not convert every error into `skip` or leave stale `pass` outcomes masquerading as newly verified.

If implementing with Workflow Automation, verify required actions, read permissions, schedule, and outcome publishing steps. A workflow test passing on one entity does not prove it handles pagination, new entities, or broken source data.

The workflow UI has publish status and execution history; clicking Save does not mean triggers run as expected. Check deployment lifecycle at [Build workflows](https://docs.datadoghq.com/actions/workflows/build/). Only run/publish within assigned practice scope, as live workflows can write outcomes or execute other actions.

If switching evaluators, assign one authoritative writer per rule/entity pair. Two jobs writing with different logic can flip results back and forth without any service changing.

## 12. Managing freshness and evidence

The date an outcome changed and the date evidence was last checked may differ. A rule passing repeatedly does not necessarily change the outcome each time; conversely, editing a remark today does not prove the source data was read successfully today.

Lab evaluation records should retain milestones as needed:

| Information | Helps explain |
|---|---|
| Rule/evaluator version | Which criterion and logic produced the result? |
| Source data window | Which time period does the evidence cover? |
| Last successful read/evaluation | How recently was the source checked? |
| Last outcome submission/readback | How far have results propagated to Scorecards? |
| Unprocessed parts | Which entities lack outcomes or still have collection errors? |

These milestones are an operational design, not automatically native fields in every Scorecards response. If stored outside remarks, use a team-managed tracking system; do not add undocumented fields to API payloads.

Choose required freshness per criterion. Stable owner metadata has different needs from hourly operational signals. Evaluating more frequently does not help if an integration reads stale cache or the source misses checked cases.

Do not assume old outcomes expire or flip to fail after a TTL unless that mechanism actually exists in configuration. Detect stalled evaluators, lost source permissions, or missing new entities so readers know what remains unverified.

For rules based on recent data, “not observed” can mean low service activity, lost data sources, or wrong filters. Design evaluations per contract rather than forcing every service onto the same telemetry cadence and treating the result as absolute maturity.

## 13. Turning gaps into owned work

A `fail` outcome is only useful when readers understand what needs fixing and who can handle it. In the lab model, the rule owner maintains standard semantics and the evaluator; the entity owner coordinates service improvements. Those two roles may belong to two different teams.

For example, platform owns the rule “service has an investigation runbook”. Payments owns `checkout-lab`. If Catalog metadata was read successfully yet the runbook is missing, payments adds documentation and proper links; if the evaluator misread a field or missed part of the schema, platform fixes the evaluator. Do not assign collection bugs to application teams just so every row has an assignee.

A small remediation record might include:

| Content | Self-constructed example |
|---|---|
| Target | `service:checkout-lab`, lab environment |
| Rule and version | `runbook-present`, criterion version 2 |
| Gap | Missing runbook link satisfying contract |
| Evidence | Read metadata, timestamp, and permitted source |
| Contacts | Service owning team; platform supports evaluator |
| Work needed | Write runbook, verify on-call access, update metadata |
| Close condition | Source fixed, re-evaluation succeeded, and new outcome verified |

These fields are a work-tracking design, not a mandatory Scorecards schema. You can link to appropriate tickets or docs while avoiding secrets in remarks, screenshots, or tokenized URLs.

Fix the root cause at the source before marking work complete. Manually marking `pass` just because a ticket was opened makes Scorecards contradict reality. To track work progress, track ticket status separately and keep the outcome faithful to rule conditions.

A low score does not automatically halt deployments. An organization wanting to use standards as a release gate must explicitly design policy, exceptions, decision authority, and fallback when evaluation sources break. In this lesson, Scorecards is evidence supporting operational prioritization; this lesson does not build a release gate or execute automated remediation.

## 14. Reading trends alongside scope changes

An upward trend chart may mean services improved, or it may come from dropping hard rules or excluding failing entities. To explain trends, preserve both criterion history and the evaluated object set.

Self-constructed example: initially 10 services exist, and one rule applies to all 10; 6 services `pass`, 4 services `fail`. That set's rate is 60%. If a filter changes so the four failing services leave scope, the remaining set hits 100% without fixing a single service.

Two views help answer two different questions:

- **Current scope:** how well are entities currently subject to the standard doing?
- **Fixed comparison cohort:** how did the initially selected entities and rules change over the review window?

This is an analytical framing from this lesson, not a claim that every built-in chart locks a fixed cohort with one button. If the UI does not express the exact question, use a report with matching data and definitions rather than attributing that math to the chart on screen.

Datadog provides Scorecards Performance reports to inspect history and filter by supported dimensions. When using them, verify that the report's actual scope, timeframe, and aggregation match the team's question. [Scorecards Performance documentation](https://docs.datadoghq.com/internal_developer_portal/eng_reports/scorecards_performance/)

Lab comparison records should capture at least: timestamp, enabled rules, criterion versions, entity set, `pass/fail/skip` counts, missing results, and scope changes. If a new rule is added, before and after overall scores no longer reflect the same standard set; annotate that change.

Reading results by team also requires context. A team with more legacy systems, low-activity services, or broader standard scope may carry heavier remediation work. Do not use a single average score to judge which team performs better without knowing denominators and responsibility differences.

Prioritize gaps by operational impact: a critical service lacking an accountable owner may deserve attention before adding a rarely used documentation link. Adding many easy rules to inflate scores does not resolve high-impact gaps.

## 15. Rolling out standards step by step

A good standard needs shared understanding, readable evidence, and feasible fixes. Before broad rollout, use a small lab group of entities representing varied cases: complete metadata, missing required data, valid exceptions, and source errors.

Recommended sequence:

1. Write the rule contract and confirm the source can measure that condition.
2. Pick a small scope, publish how outcomes are interpreted, and name a contact for questions.
3. Test samples with known expected outcomes, including evaluator failure cases.
4. Record gaps, separating data errors from criterion or evaluation-logic bugs.
5. Agree on remediation priority, review cadence, and evidence freshness.
6. Expand scope once teams can explain outcomes and handle common issues.

This is a recommended internal rollout workflow. Do not assume creating a custom rule automatically accomplishes communication, training, or assignment.

For exceptions, records should state which requirement is unmet, rationale, scope, approver, compensating controls, and review date. A review date in documentation does not automatically expire an outcome; automating that requires a separately designed and verified mechanism.

Do not turn exceptions into `skip` merely because it makes overall scores prettier. `skip` should follow the contract for non-applicable cases. When a requirement still applies yet is temporarily waived, express it honestly according to organizational policy.

When modifying a rule, assess impact upfront: changing scope can add or drop entities; changing criteria can flip many outcomes; changing levels alters the completion path. Record versions and rationale so readers distinguish real improvements from policy edits.

When retiring an evaluator or changing evaluation methods, specify which writer remains authorized to publish results. Do not let old and new jobs both write outcomes for the same entity–rule pair and rely on whichever happened to write last.

## 16. Viewing results and organizing work in Datadog

When you have access to a lab environment, start from a known entity and a rule with existing evidence. Open the corresponding Internal Developer Portal/Scorecards area on your active site; screen names and layouts may vary by version or permissions.

A purposeful inspection should answer:

1. Does this entity have the right identifier to track?
2. Which rules apply, and who owns each criterion?
3. What does the current outcome say, and which source and timestamp explain it?
4. Which level does the rule belong to, and what condition remains for the next step?
5. If no result appears, is it out of scope, missing an outcome, or an evaluation error?

Do not use outcome overrides to “fix the UI”. Only adjust manually when that method matches the contract, has evidence, and has an accountable owner; keep in mind an automated evaluator may overwrite it later.

Using Scorecards documentation describes viewing results, trends, and creating scheduled reports. Sending reports involves workflows and destinations; appropriate configuration, permissions, and organizational approval are required before running. This lesson only describes usage and does not create workflows or send reports. [Using Scorecards documentation](https://docs.datadoghq.com/internal_developer_portal/scorecards/using_scorecards/)

When multiple entities need improvement toward the same goal, Internal Developer Portal Campaigns can organize a work drive tied to rules and deadlines. Campaigns help track remediation efforts; having a campaign does not prove rules have passed. [Campaigns documentation](https://docs.datadoghq.com/internal_developer_portal/campaigns/)

For instance, the lab group might plan a drive “add runbooks for payment services”. Before creating it for real, identify entities, rules, contacts, and completion criteria. Do not blast notifications or trigger remediation just to test reading an article.

## 17. Practice exercise: three services and three standards

This exercise uses self-constructed data and can be done on paper or permitted lab records. You do not need to call APIs, create rules, or connect real accounts to understand interpretation.

### 17.1. Define scope and criteria

Choose three entities `checkout-lab`, `inventory-lab`, and `billing-lab`, all `kind:service`. Three rules apply to all three in round one:

- **R1 — Has owner:** metadata points to a valid responsible team per the lab contract.
- **R2 — Has runbook:** has a runbook link that operational contacts are permitted to open.
- **R3 — Has version-tracking evidence:** lab source confirms compliance with published version criteria.

These rules are teaching models, not claims of matching exact names or logic of Datadog default rules. Keep requirements small and clear; for instance, R2 must not be extrapolated into “runbook has been drilled successfully” when evidence only checks the link.

### 17.2. Read data and record outcomes

Suppose sources were read successfully for all three services:

| Entity | R1 | R2 | R3 | Action needed |
|---|---|---|---|---|
| `checkout-lab` | pass | pass | pass | Monitor freshness, keep source accurate |
| `inventory-lab` | pass | fail | pass | Add runbook meeting contract |
| `billing-lab` | fail | pass | fail | Identify owner and add version evidence |

There are 6 `pass` outcomes out of 9 scored outcomes: 66.67%. Only `checkout-lab` passes all three rules. Record both observations to avoid misreading 66.67% as two-thirds of services meeting all standards.

Create a remediation record for `inventory-lab`: what source was read, what is missing, who fixes it, and what evidence closes it. After documentation is added, re-evaluate R2. If criteria are met and readback confirms the new outcome, this set has 7/9 `pass`, roughly 77.78%; two of three services pass all three rules.

### 17.3. Introduce a collection error into the scenario

In the next round, suppose the source checking versions for `billing-lab` denies access permissions. This is a collection process failure; it does not prove R3 is currently passing or failing at the new timestamp.

The record must explicitly note R3 for `billing-lab` is unverified, with timestamp and cause. If an old `fail` outcome still displays, do not call it a newly evaluated result. If it was previously `pass`, do not treat that score as proof the source still works.

Do not send an invented state like `unknown` to an endpoint accepting only the three specified values. Storing collection errors, displaying freshness, or detecting broken evaluators is a separate operational design. Restore permissions, re-read the source, and publish an outcome once evidence exists.

Also count expected entity–rule pairs and pairs with newly verified evaluations. This coverage indicator tells readers how trustworthy the run was; it is not automatically a default field in Scorecards.

### 17.4. Introduce a non-applicable case into the scenario

Suppose the organization later adds a shared library entity kind. The standard “has runtime deployment version tracking evidence” may not fit that library; re-confirm the definition rather than skipping it merely because collection is hard.

There are two design options depending on the contract: restrict rule scope to deployable kinds, or use `skip` for non-applicable cases when the rule should still express them. Document the choice because it affects scope counts and denominators. Never exclude `billing-lab` just to hide a failing result.

At the end of the exercise, learners should be able to explain which case is a missing standard, which is an evidence error, which is non-applicable, and what action each requires.

## 18. Common interpretation mistakes

| Confusion | Appropriate handling |
|---|---|
| Has owner so on-call responders can definitely be reached | Check contract; ownership metadata and dispatch readiness are separate evidence |
| Has SLO so the service is meeting its SLO | Inspect reliability results and relevant time window separately |
| Overall score equals percentage of entities passing all rules | Check aggregation method, outcome counts, and individual entities |
| `skip` equals `pass` | Explain non-applicability criteria and denominator impact |
| Missing outcome means compliant | Check scope, evaluator, permissions, and missing data |
| Last outcome change equals last successful source read | Check evaluation logs and collection evidence |
| Creating a rule creates automatic evaluation | Determine outcome generation method, triggers, and readback |
| API accepting request means all outcomes display accurately | Check async processing and read back necessary results |
| Changing filter raises score so system improved | Record scope changes and compare on an appropriate cohort |
| Changing owner metadata grants rule-editing permissions | Verify actual permissions separately |
| Every service must have identical recent data | Tailor criteria to workload types and operating conditions |
| High score justifies ignoring a critical gap | Inspect critical rules, affected entities, and operational impact |

When hard-to-explain results appear, return to the contract, entity, source, and timestamps. Fix how things are expressed before scaling a report that causes multiple people to misread the same number.

## 19. Handoff record and lesson completion criteria

A lab record can use the template below. This is a descriptive template to read and fill out, not a payload to send to Datadog:

```text
Standard objective:
Scorecard and rule:
Criterion version:
Entity kind and scope:
Evidence source and access conditions:
Evaluation method:
Expected evaluation cadence and required freshness:
Most recent successful evaluation:
Expected / verified entity-rule pairs:
Counts of pass / fail / skip / missing fresh results:
Scoring formula and denominator:
Scope or rule changes during period:
Priority gaps and remediation contacts:
Re-evaluation and work closure conditions:
Exceptions, approver, and review date:
Readback evidence:
```

Learners complete the lesson when they can write a verifiable standard, choose a reasonable scope, explain the three valid outcomes, and distinguish them from missing fresh evidence. For the three-service example, calculate the overall score accurately, recognize that the count of entities passing all rules is a different question, and explain why changing scope can raise the score.

A Scorecard has value when it helps operations teams spot gaps, locate the right owners, and verify improvements with data. Keep criteria clear, evidence appropriately fresh, and denominators explainable so scores inform decisions about the system.
