# Concluding Experiments, Recording Decisions, and Cleaning Up Experiment Configurations

> **Lesson scope:** Concluding an A/B test in the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module. This lesson guides determining when to stop, locking analysis datasets, verifying sample quality, recording traceable decisions, rolling out or retiring variants, and safely cleaning up experiment configurations. The emphasis is preserving evidence and maintaining operational stability after the experiment concludes.

## 1. Why Does Concluding an Experiment Need a Dedicated Process?

An A/B test does not end merely because a dashboard shows one variant with higher conversion or because a team turned off a rollout flag. When stopping an experiment, the team needs to know:

- Has the experiment collected enough data according to design?
- Are grouping and exposure events valid?
- Are there sample ratio mismatches (SRM), late data, or measurement errors?
- Were any guardrails breached during the experiment?
- Are the results reliable enough for a decision, or merely early noise?
- Which variant was chosen, for what scope, and who approved it?
- Which variant do users receive after grouping stops?
- Which flags, routing rules, cohorts, and dashboards must be kept, converted, or deleted?
- Which data, analysis code, and decisions must be archived for audit or reproducibility?

Uncontrolled endings cause opposite mistakes: stopping early upon seeing favorable numbers, leaving experiments running forever after gathering enough data, deleting configs before saving evidence, or leaving a slice of users unexpectedly stuck on an experimental variant.

The conclusion workflow should be split into phases:

1. **Stop assignment:** stop admitting new users or altering existing assignments.
2. **Close exposure:** define when exposure ends and handle users mid-workflow.
3. **Data finalization:** wait for late events, reconcile data, and lock the analysis dataset.
4. **Decision:** evaluate primary metric, guardrails, uncertainty, and applicability scope.
5. **Release decision:** promote, iterate, roll back, or stop per approved decision.
6. **Cleanup:** remove flags, targeting, routes, and temporary resources per plan.
7. **Archive:** store data, configs, analysis code, decisions, and lessons learned.

Do not collapse everything into a single "turn off experiment" action. Stopping grouping, turning off a feature, shifting traffic, and deleting configs can occur at different times.

## 2. Distinguishing Conclusion Milestones

An experiment has multiple milestones. Documenting each milestone clarifies which data is counted and which users remain affected.

| Milestone | Meaning | Evidence to preserve |
| --- | --- | --- |
| **Assignment closed** | No new assignments issued for the experiment | Timestamp, rules, and distribution state |
| **Exposure ended** | End of window when users can encounter treatment | Final exposure event, cohort, and version |
| **Observation ended** | End of outcome measurement window per design | Observation window and late-event rules |
| **Data locked** | Final dataset reconciled and frozen for analysis | Snapshot/version, queries, and checksums if available |
| **Decision recorded** | Final decision approved and archived | Results, owner, rationale, decision date |
| **Rollout completed** | Chosen variant shipped per production rollout plan | Release ID, version, and post-rollout SLIs |
| **Cleanup completed** | Experiment config no longer controls runtime unexpectedly | List of handled flags/configs/routes |
| **Archived** | Experiment record retained per policy | Experiment record and storage location |

For example, assignment closes at 10:00 Monday, yet users who received treatment earlier can still place orders on Tuesday. If the outcome is defined as "purchase within 7 days after exposure," observation must continue until that window closes plus pipeline latency allowance. You cannot lock data the moment assignment stops.

Also distinguish stopping the experiment from disabling the feature. A winning variant may need to remain running for all users; a failed experiment may require shutting off treatment immediately; an experiment whose assignment stopped while outcomes still accrue may keep analytics flags in read-only mode.

## 3. Pre-Defining Stopping Conditions

Stopping conditions must be specified in the experiment plan before viewing results. Changing criteria after seeing which variant leads introduces bias into conclusions.

### 3.1. Stopping by Horizon and Sample Size

For fixed-horizon designs, define:

- Primary metric and calculation formula.
- Baseline rate or baseline mean.
- Practically meaningful Minimum Detectable Effect (MDE).
- Chosen statistical significance level and statistical power.
- Target sample size per arm.
- Minimum duration to cover daily/weekly cycles.
- Observation window and late-event waiting period.
- Data exclusion rules and handling of unexposed users.

Upon reaching target sample size, still verify data quality and guardrails before concluding. If the deadline arrives before reaching sample size, the result may be inconclusive; never lower requirements after inspecting results.

### 3.2. Stopping by Safety Rules

Some situations require immediate stopping without waiting for full sample size or horizon:

- Payment failure rates or corrupted transactions exceeding critical thresholds.
- Security incidents or improper access permissions.
- Crash, 5xx, or latency rates violating SLOs.
- Severe data loss, duplicate writes, or corruption.
- Treatment causing abnormal load on databases or dependencies.
- SRM or assignment bugs showing results are untrustworthy.
- Inability to measure exposure/outcomes accurately.

Safety stops need an owner and concrete actions: stop assignment, disable treatment flag, route traffic to stable, preserve data, and open an incident. A safety stop does not automatically make the other variant the "winner"; it may simply mean the experiment could not continue safely.

### 3.3. Stopping by Sequential Design

Some experiments are designed to inspect data repeatedly and stop early using sequential testing or alpha-spending rules. In those cases, strictly follow the pre-defined method and thresholds.

Never apply a fixed-horizon design and then peek at p-values hourly to stop as soon as p < 0.05. Arbitrary peeking inflates false-positive probability. If the organization needs flexible continuous decision-making, adopt an appropriate sequential method and document it upfront.

### 3.4. Non-Significant Results Do Not Mean Variants Are Identical

Failing to detect a difference may stem from a small true effect, insufficient samples, noisy metrics, or wide confidence intervals. Conclude equivalence/non-inferiority only when the experiment was explicitly designed for that goal with a pre-defined equivalence or non-inferiority margin.

## 4. Checklist Before Closing Assignment

Before halting new assignments, verify:

- Experiment ID, owner, hypothesis, and start/end timestamps are accurate.
- Primary metric, secondary metrics, and guardrails were not changed arbitrarily.
- Sample size and observation window are met, or an early stop reason is recorded.
- Grouping remained stable on the chosen randomization unit.
- Exposure was recorded when users actually saw/received treatment behavior.
- SRM and instrumentation bugs were checked.
- A plan exists for users currently mid-workflow.
- Decision approver and cleanup executor are identified.
- Plans exist to preserve configs, logs, queries, and snapshots for analysis.

### Go / No-Go Gate for Closing Assignment

| Gate | PASS condition | If not met |
| --- | --- | --- |
| Design | Hypothesis, metrics, and stopping rules clearly documented | HOLD or end as inconclusive |
| Sample | Planned sample size/duration met or safety stop triggered | Do not infer a winner |
| Assignment | SRM and allocation ratios verified | Investigate instrumentation |
| Exposure | Exposure events and cohorts are valid | Fix pipeline or note limitations |
| Guardrails | No unresolved severe breaches | Stop treatment / handle incident |
| Data pipeline | Late, duplicate, and missing events assessed | Do not lock dataset yet |
| Ownership | Decision owner and executor confirmed | Escalate before closing |

## 5. Stopping Grouping Without Biasing Outcomes

### 5.1. Stopping New Assignments

When closing assignment, stop admitting new users into the experiment. You can:

- Set experiment state to completed/closed in the experiment platform.
- Disable targeting rules or allocation for new cohorts.
- Preserve existing assignments during the observation window if required by design.
- Record the assignment version and close timestamp.

Never delete assignment history. It is required for intention-to-treat (ITT) analysis, SRM checks, and decision reproducibility.

### 5.2. Handling Already-Assigned Users

If a user was already assigned to treatment, define post-close behavior:

- **Sticky assignment:** users keep seeing the same variant through the end of the workflow.
- **Stop exposure:** treatment turns off immediately; outcomes already occurred remain logged.
- **Complete in-flight flow:** allow users to finish an active checkout/form/transaction before switching behavior.
- **Global kill switch:** shut off immediately upon safety risk, even for users mid-workflow.

Never arbitrarily flip a user's assignment from treatment to control mid-experiment. Doing so creates contamination and complicates analysis. If treatment must be shut off for safety, record the timestamp and affected cohort, and analyze both actual exposure and ITT per design.

### 5.3. Keeping the Grouping Unit Consistent

If the randomization unit is user, do not switch to session upon closing. If the unit is tenant, do not toggle a tenant on and off across sessions without recording it. Assignment history should retain:

- Experiment ID.
- Randomization unit and stable subject ID.
- Variant/arm.
- Assignment timestamp.
- Allocation/config version.
- Exposure timestamp and event.
- Cohort/strata if applicable.
- Any emergency changes or overrides.

## 6. Waiting for Late Data and Locking the Dataset

### 6.1. Late-Arriving Events

Events can arrive late due to offline mobile usage, queue backlogs, retries, batch imports, or downstream processing. Locking the dataset the instant assignment closes can drop valid outcomes.

Specify:

- Event-time vs. ingestion-time.
- Maximum expected lateness.
- Watermark or pipeline completion criteria.
- Deduplication rules.
- Handling of events arriving after dataset lock.
- Whether re-opening analysis is allowed if severe data bugs are found.

For example, purchase outcomes are counted within 7 days after exposure and the event pipeline can lag up to 24 hours. If the final exposure occurs on day 30, lock the dataset only after both the observation window and late-arrival allowance have elapsed per policy.

### 6.2. Data Quality Reconciliation

Before locking the dataset, verify:

- Assignment counts per variant against expected allocation.
- Sample Ratio Mismatch (SRM).
- Exposure event counts and assignment-to-exposure conversion rate.
- Missing/duplicate events by user, session, or transaction.
- Rate of events failing to join with assignments.
- Anomalous event timestamps or events outside the observation window.
- Excluded records and exclusion rationales.
- Unique user/tenant counts and cohort distributions.
- Completion status of ETL/stream processing jobs.
- Metric denominators and attribution windows.

SRM is a strong warning sign of bugs in randomization, logging, eligibility, or pipelines. Never interpret causal effects normally while SRM remains unexplained.

### 6.3. Freezing Metric Definitions

Save the exact SQL/query versions, event schemas, metric definitions, denominators, attribution windows, exclusion rules, and timezones. If a metric definition changes after inspecting results, record the rationale, old/new versions, and whether everything must be recomputed.

### 6.4. Creating an Analysis Snapshot

The final dataset should have an immutable identifier or explicit version. Store:

- Snapshot ID or partition range.
- Creation timestamp and watermark.
- Row counts per variant.
- Schema version.
- Query/code commit.
- Checksums or integrity metadata if supported.
- Source tables and last update timestamps.

You do not necessarily need to copy raw personal data into the experiment record. Prefer storing aggregates, metadata, queries, and references to access-controlled data warehouses.

## 7. Final Analysis Before Decision

### 7.1. Analyzing Per Original Plan

The final report should answer:

1. What was the original hypothesis?
2. Did the primary metric improve in the expected direction?
3. What are the effect size and confidence interval?
4. Did any guardrails degrade?
5. Did results differ across pre-registered segments?
6. Were there SRM, missing exposures, data quality issues, or contamination?
7. Is the result practically significant enough to ship?

Never report only p-values. Report effect size, confidence intervals, sample sizes, and metric baselines so decision-makers understand impact magnitude.

### 7.2. Intention-to-Treat and Exposure Analysis

ITT analysis keeps users in their initial assignments even if they never saw treatment, depending on design definitions. Actual-exposure analysis answers a different question and risks selection bias if exposed users differ systematically from unexposed users.

The report must state which analysis is primary and which is diagnostic. Never swap to whichever method yields better-looking numbers after viewing data.

### 7.3. Segment Analysis

Segments help uncover varying impacts across platforms, regions, customer tiers, or devices. However:

- Prioritize segments pre-registered in the hypothesis/analysis plan.
- Report sample sizes and uncertainty for every segment.
- Adjust for multiple comparisons or label as exploratory.
- Never ship exclusively to one segment simply because a post-hoc slice yielded a small p-value.
- Check whether treatment indirectly affected the control group.

### 7.4. Conclusions Are More Than "A Wins" or "B Wins"

Conclusions can fall into several categories:

| Outcome | Meaning | Suggested action |
| --- | --- | --- |
| **Positive** | Reliable, practically meaningful lift with healthy guardrails | Consider promoting per rollout plan |
| **Negative** | Treatment causes degradation or breaches guardrails | Stop treatment, consider rollback/repair |
| **No clear effect** | Insufficient evidence of a meaningful difference | Keep control or design a new experiment |
| **Inconclusive** | Insufficient samples, corrupted data, or too short a run | Do not declare a winner; investigate or rerun |
| **Heterogeneous** | Effects differ across pre-registered segments | Evaluate segment-specific rollout if justified |
| **Safety stop** | Stopped for risk, not a statistical verdict | Handle incident and note analysis limitations |

An experiment without a winner still adds value if it rules out a false hypothesis, exposes instrumentation bugs, or establishes safety limits.

## 8. Recording Decisions for Auditability

Decisions must be stored in a formal record rather than buried in chat messages, dashboards, or meeting notes.

### 8.1. Decision Record Contents

A decision record should include:

| Field | Content |
| --- | --- |
| Experiment ID | Unique identifier |
| Owner / approver | Owner and final approver |
| Hypothesis | Pre-registered hypothesis |
| Dates | Start, assignment close, exposure end, data lock, decision |
| Randomization | Unit, allocation, stratification, and eligibility |
| Variants | Control/treatment and main configurations |
| Metrics | Primary, secondary, guardrails, denominators, and windows |
| Sample | Assigned, exposed, and analyzed units per arm |
| Quality checks | SRM, missing/duplicate events, late data, contamination |
| Results | Effect size, intervals, p-value if relevant, practical impact |
| Safety | Guardrails, incidents, and stop rules |
| Decision | Promote, iterate, stop, inconclusive, or rollback |
| Rationale | Reasoning, trade-offs, and limitations |
| Rollout plan | Cohorts, percentages, schedule, and rollback triggers |
| Cleanup | Flags/configs/routes to clean up and deadline |
| Artifacts | Snapshot, queries, code commits, dashboards, and reports |

### 8.2. Decision Record Example

~~~yaml
experiment:
  id: checkout-new-pricing-2026-11
  owner: checkout-team
  status: completed
  assignmentClosedAt: "2026-11-30T10:00:00Z"
  dataLockedAt: "2026-12-08T12:00:00Z"
  randomizationUnit: user
  variants:
    control:
      allocation: 50
      artifact: checkout-v1
    treatment:
      allocation: 50
      artifact: checkout-v2
      flag: checkout.newPricing
  primaryMetric:
    name: completed_checkout_rate
    direction: increase
    observationWindow: 7d
  guardrails:
    - payment_error_rate
    - p95_latency
  quality:
    srm: passed
    lateEventsChecked: true
    exposureCoverage: 0.98
  result:
    outcome: positive
    decision: promote_gradually
    rationale: "Primary metric improved; guardrails remained within limits."
  cleanup:
    flag: remove_after_rollout
    owner: checkout-team
    dueDate: "2026-12-15"
~~~

This is a custom illustrative structure, not a standard schema of any specific experiment platform. In practice, add dataset snapshots, analysis commits, effect sizes, confidence intervals, sample counts, and approval records. Never put personal data or secrets into YAML.

### 8.3. Record Non-Promoted Decisions Too

If an outcome is inconclusive or negative, still record:

- Why it was not promoted.
- Whether instrumentation or sample issues occurred.
- Whether to rerun with a revised hypothesis/MDE.
- Whether product or dependency fixes are needed before retrying.
- Which conditions should not be repeated.
- How configurations and flags were cleaned up.

Archiving only winning experiments creates survivorship bias when evaluating the organization's experimentation program.

## 9. Executing the Decision: Promote, Iterate, Stop, or Rollback

### 9.1. Promote

If treatment meets criteria, do not necessarily turn it on at 100% immediately. Roll out in stages:

~~~text
Experiment complete
       |
       v
Promote approved
       |
       v
10% production rollout
       |
       v
Guardrail + smoke test
       |
       v
50% rollout
       |
       v
Guardrail + business verification
       |
       v
100% rollout
       |
       v
Post-release soak
       |
       v
Cleanup experiment configuration
~~~

A/B tests describe outcomes under experimental conditions; production rollouts still require health checks, SLOs, capacity checks, data compatibility, and a rollback plan. Never treat statistical results as a substitute for operational validation.

### 9.2. Iterate

If results are unclear or only part of the hypothesis held, design a new experiment. Create a new experiment ID or version, document updated hypotheses/metrics/variants, and avoid extending the old experiment by shifting goals after seeing results.

### 9.3. Stop

If treatment delivers no practical benefit or degrades guardrails, keep control or return to stable behavior. Stop assignment and disable treatment per runbook; check generated data before cleaning up flags.

### 9.4. Rollback

If treatment causes technical or business failures, stop immediately per safety policy. Depending on root cause:

- Turn off the feature flag.
- Route traffic back to stable.
- Roll back the artifact.
- Stop workers/consumers.
- Run data repair or compensation.

Never treat marking an experiment status as `completed` as proof that production has been rolled back or rolled out.

## 10. Cleaning Up Experiment Configurations Without Breaking Operations

Cleanup is a controlled phase. The goal is removing expired experiment rules while preserving everything needed for operations, analysis, audits, and recovery.

### 10.1. Classifying Resources Before Cleanup

| Component | Action upon conclusion | What to preserve |
| --- | --- | --- |
| Assignment rule | Close or archive; stop new assignments | Assignment history and allocation version |
| Experiment flag | Convert to final product config or remove post-rollout | Audit logs, owner, and decision record |
| Targeting/cohort | Remove temporary rules once unreferenced | Cohort definitions and sample metadata |
| Traffic routing | Restore standard production routes | Route history and release records |
| Experiment SDK key | Revoke if experiment-only and unused by consumers | Secret rotation/audit record |
| Temporary dashboard | Archive or convert to operational dashboard | Snapshots, queries, and report links |
| Analysis job | Unschedule and delete temporary compute | Code, queries, and final outputs |
| Event instrumentation | Keep shared events; remove experiment-only events safely | Schema/version and data lineage |
| Test data | Purge per retention/privacy policy | Needed aggregates or artifacts |
| Temporary namespace | Delete after checking dependencies | Manifests and lab results if needed |

Never delete event logs or assignment tables the moment an experiment stops. They may be needed for audits, re-analysis, incident investigation, or verifying conclusions later.

### 10.2. Promoting Treatment to Default Configuration

If treatment is selected, two common patterns apply:

- **Remove flag:** update code so treatment becomes the default behavior, then remove the control branch and flag after rollout stabilizes.
- **Keep operational flag:** retain the flag if it serves as a long-term operational kill switch, update its name/owner if needed, and place it under periodic review.

Do not keep every release flag forever. Temporary flags multiply code branches, test combinations, and inconsistent behavior risks. Equally, never delete an active operational kill switch merely because the experiment ended.

### 10.3. Ordered Cleanup Sequence

A safe sequence:

1. Archive decision record, dataset snapshot, queries, and dashboards.
2. Close assignment and targeting.
3. Confirm active users are in their final state per policy.
4. Promote/roll back treatment per release plan.
5. Keep or convert the flag into an operational kill switch/production config if needed.
6. Remove temporary allocation rules, cohorts, and test traffic routes.
7. Stop temporary jobs/workers/analysis tasks.
8. Remove experimental code branches once unreferenced and past the rollback window.
9. Revoke experiment-specific secrets/credentials.
10. Delete temporary resources after owner confirmation.
11. Verify no stale references, alerts, or automation point to deleted configs.

Never clean up a flag before rollout completes if production apps still read that flag. Never delete routing configs before confirming traffic has returned to standard paths.

### 10.4. Checking for Lingering References

Search code and configs to catch:

- Flag keys still queried after deletion from the control plane.
- Experiment IDs still emitted in events.
- Cohort rules still matching new users.
- Dashboards/alerts still querying retired experiment metrics.
- CronJobs or pipelines still running old analysis jobs.
- Experiment-only service accounts or secrets.
- Test routes or headers still handled by gateways.

After removal, run tests and inspect logs for "flag not found" errors, wrong defaults, or uncontrolled code branches.

Cleanup needs an owner, deadline, and completion proof. If a cleanup step retries after a pipeline timeout, repeated execution must never delete production configs or wipe archived records. Make cleanup idempotent: verify current state before mutating, scope strictly to the Experiment ID, and audit every action. Data repair/compensation also requires idempotency keys or transaction references so retries never create duplicate adjustments.

## 11. Preserving Records and Reproducibility

A sound decision should remain explainable months later. Readers must be able to trace which data, code, and methodology produced the conclusion.

### 11.1. What to Preserve

- Experiment charter/hypothesis and pre-registered analysis plan.
- Experiment ID, owner, approver, and timeline.
- Randomization unit, allocation, eligibility, and assignment history reference.
- Exposure definition and instrumentation version.
- Metric definitions, SQL/queries, denominators, and attribution windows.
- Dataset snapshot or table partitions with watermarks.
- Code commit/container version of the analysis pipeline.
- SRM, data quality, and guardrail reports.
- Per-variant results, effect size, confidence intervals, and sample counts.
- Decision, rationale, limitations, and approvals.
- Rollout/rollback records.
- Cleanup checklist and completion evidence.

### 11.2. Access Control and Retention

Experiment records may contain user data or sensitive information. Apply:

- Least privilege for raw assignment/exposure data.
- Masking or aggregation in reports.
- Retention per data policies.
- Audit logs for access and modifications.
- Never store tokens, secrets, or raw payment data in decision records.
- Link to access-controlled data systems instead of copying arbitrarily.

### 11.3. Re-Analyzing Without Rewriting History

If a SQL bug or event schema flaw is found after a decision is recorded, never overwrite the old result silently. Create a new analysis version documenting the reason, changes, updated results, and approver. Keep links between the original and updated decisions.

## 12. Operational Example on Kubernetes and Feature Flags

### 12.1. ConfigMap for Lab

Example experiment flag configuration:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-experiment
  namespace: demo-ab
data:
  flags.yaml: |
    experiments:
      checkout-new-pricing:
        state: completed
        assignmentEnabled: false
        treatmentEnabled: false
        selectedVariant: control
~~~

This is a custom application schema for the lab. A Kubernetes ConfigMap does not interpret experiment fields natively; the application or controller must read and enforce them.

### 12.2. Closing Assignment and Disabling Treatment

Update the lab config:

~~~bash
kubectl -n demo-ab patch configmap checkout-experiment --type merge -p '{"data":{"flags.yaml":"experiments:\n  checkout-new-pricing:\n    state: completed\n    assignmentEnabled: false\n    treatmentEnabled: false\n    selectedVariant: control\n"}}'
~~~

After updating, verify the application reloaded the file or roll out Pods if config is injected via environment variables. Never assume patching a ConfigMap updates every running process instantaneously.

### 12.3. Checking Status After Closing

~~~bash
kubectl -n demo-ab get configmap checkout-experiment -o yaml
kubectl -n demo-ab get pods -l app=checkout -o wide
kubectl -n demo-ab get events --sort-by=.lastTimestamp
~~~

Check each instance's config revision/logs, exposure metrics, and live requests. If using an external flag provider outside Kubernetes, verify state in both the control plane and runtime SDKs.

### 12.4. Rolling Out the Selected Treatment

If treatment is chosen and becomes default behavior, deploy an artifact with the experiment branch removed after code review and testing:

~~~bash
kubectl -n production set image deployment/checkout checkout=registry.example.com/checkout:v3
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

This command illustrates an image update, not a complete production workflow for every environment. Follow your organization's manifest/GitOps pipeline and verify image digests, readiness, SLIs, data compatibility, and rollback before concluding the release.

## 13. Experiment Conclusion Checklist Template

### Before Closing Assignment

- [ ] Stopping rules met, or safety stop/inconclusive reason recorded.
- [ ] Primary metric, guardrails, and analysis plan confirmed.
- [ ] SRM and data quality checked.
- [ ] Sample size, exposure coverage, and observation window recorded.
- [ ] Handling for in-flight users defined.
- [ ] Decision approver and cleanup executor confirmed.

### Before Locking Data

- [ ] Attribution/observation window completed.
- [ ] Late events passed watermark or handled per policy.
- [ ] Duplicate/missing events checked.
- [ ] Assignment and exposure properly joined.
- [ ] Queries, metric definitions, and schema versions saved.
- [ ] Dataset snapshot/version created.
- [ ] Exclusion rules and data limitations documented.

### Before Recording Decision

- [ ] Effect size and uncertainty included, not just p-value.
- [ ] Guardrail and safety results included.
- [ ] Practical significance evaluated.
- [ ] Segment analyses classified as confirmatory or exploratory.
- [ ] Outcome classified as positive/negative/no clear effect/inconclusive.
- [ ] Owner, approver, rationale, and rollout plan documented.

### Before Cleanup

- [ ] Assignment rules closed.
- [ ] Treatment promoted, disabled, or rolled back per decision.
- [ ] In-flight users handled.
- [ ] Long-term retained flags have an owner and purpose.
- [ ] Deletion plan exists for temporary flags/cohorts/routes/jobs.
- [ ] Dashboards, queries, and audit data archived.
- [ ] Secrets, namespaces, workers, and temporary resources reviewed.
- [ ] No lingering references to deleted configs.
- [ ] Post-cleanup confirmation obtained from service owner.

## 14. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Stopping when dashboard shows a favorable p-value | Inflated false positives from peeking | Use pre-defined fixed-horizon or sequential stopping rules |
| Closing assignment and locking data simultaneously | Misses late-arriving outcomes | Separate assignment close, observation end, and data lock |
| Deleting assignment history | Cannot reproduce ITT/SRM or audits | Archive references and retain per policy |
| Changing metrics after viewing results | Biased conclusions | Version analysis plans and log every change |
| Treating non-significance as equivalence | Conclusions exceed evidence | Use equivalence/non-inferiority design if needed |
| Archiving only winners | Loses knowledge from negative/inconclusive tests | Archive every decision record |
| Promoting 100% the instant A/B finishes | Ignores operational risks outside the experiment | Roll out in stages with SLOs and rollback |
| Disabling flags before handling active workflows | Users disrupted or incomplete data | Define in-flight policy and safety overrides |
| Deleting a flag used as a production kill switch | Loses emergency shutoff capability | Separate release flags from operational flags |
| Deleting events/schemas too early | Breaks pipelines and historical reports | Retain instrumentation and lineage per retention policy |
| Cleaning up configs before archiving | Loses grouping info and reproducibility | Archive first, clean up afterward |
| Not verifying propagation | Some instances keep serving treatment | Verify config revisions/acks and runtime metrics |

## 15. Practice: Concluding an A/B Test

### Objectives

- Close assignment while preserving exposure/outcomes.
- Wait for late events and lock the dataset.
- Check SRM, metrics, and guardrails.
- Write a reproducible decision record.
- Promote or stop treatment.
- Clean up flags/cohorts/configs without deleting data that must be retained.

### Lab Prerequisites

- `demo-ab` experiment namespace or equivalent sandbox.
- Experiment ID with control and treatment.
- Simulated assignment/exposure events and outcome table.
- Dashboard or analysis notebook.
- Feature flag provider or mock ConfigMap.
- Dataset containing late-arriving events and some duplicate events.
- No real personal data in the lab.

### Practice A — Closing Assignment

1. Record current allocation and assignment counts.
2. Set experiment state to closed and stop issuing new assignments.
3. Preserve existing users' assignments under sticky assignment policy.
4. Record assignment close timestamp and last exposure.
5. Verify new users are no longer added to the experiment.

### Practice B — Finalizing Data

1. Wait for observation window to finish.
2. Ingest late events up to the watermark.
3. Deduplicate by event ID/transaction ID.
4. Join assignments with exposures and outcomes.
5. Check SRM, missing exposures, duplicates, and metric denominators.
6. Create final dataset snapshot and save query/code versions.
7. Mark the dataset locked.

### Practice C — Making the Decision

1. Compute primary metric per analysis plan.
2. Report effect size, confidence interval, and sample counts.
3. Check guardrails and safety incidents.
4. Separate confirmatory results from exploratory segments.
5. Choose promote, iterate, stop, or inconclusive.
6. Record owner, approver, rationale, and rollout plan.

### Practice D — Cleanup

1. Turn off assignment and treatment per decision.
2. If promoting, deploy the chosen behavior via health-checked rollout.
3. If stopping, return users to control and verify runtime state.
4. Retain operational kill switches if still valuable.
5. Archive decision record, snapshot, dashboards, and queries.
6. Remove temporary cohorts, allocation rules, analysis jobs, and resources.
7. Verify code/configs contain no references to deleted flags.

### Lab Log

| Milestone | Assignment | Exposure | Dataset | Decision | Config |
| --- | --- | --- | --- | --- | --- |
| Baseline | 50/50 | Started | Collecting | None | ON |
| Close | No new issues | Monitor in-flight | Unlocked | Awaiting data | Assignment OFF |
| Finalize | Closed | Ended | Watermark reached | Analyzing | Read-only |
| Decision | Closed | Recorded | Snapshot locked | Promote/Stop/Iterate | Per decision |
| Rollout | Unchanged | No longer testing | Archived | Deploying | Treatment default or OFF |
| Cleanup | Closed | History saved | Kept per retention | Approved | Temporary rules cleaned |

## 16. Self-Check Questions

1. Why does assignment close not mean data lock?
2. If an outcome has a 7-day attribution window and the last user was exposed today, when is the dataset eligible to lock?
3. Why should assignment history not be deleted after an experiment ends?
4. When can a safety stop not be treated as proof that treatment lost?
5. Why must stopping rules not be changed after viewing p-values?
6. If there is no statistically significant difference, can you conclude the two variants are equivalent?
7. What information must be preserved so others can reproduce a decision?
8. Why does a promoted treatment still need a guarded production rollout?
9. When should a flag be kept after an experiment ends?
10. Before deleting cohorts, routes, and analysis jobs, what must be verified?

**Reference answers:** (1) assignment stops admitting new users, yet outcomes and late events can still arrive; (2) after 7 days plus the pipeline's late-arrival allowance/watermark; (3) needed for ITT, SRM, audits, and re-analysis; (4) a safety stop only proves a risk required halting, not necessarily sufficient statistical evidence about efficacy; (5) increases bias and false positives; (6) no, equivalence/non-inferiority designs and pre-defined margins are required; (7) hypothesis, allocation, unit, metrics, queries, snapshot, samples, results, guardrails, decision, and approvals; (8) A/B tests do not test all capacity, startup, dependency, and production rollout risks; (9) when the flag serves as an operational kill switch or necessary runtime setting; (10) archival, in-flight user handling, dependency/reference checks, final decision, and retention compliance.

---

**Operational principle:** concluding an experiment is an evidence-backed workflow: close assignment on time, wait for and lock data under control, record decisions alongside result limitations, execute decisions through a separate release gate, and only then clean up temporary configs. Preserve data and mechanisms needed for audits, operations, and recovery; delete only components confirmed to have no remaining dependencies.
