# Disabling Features with Feature Flags

In service incident management (*Incident Management*), sometimes the fastest way to reduce impact is to **stop running a failing feature** to keep critical business flows operating. A *feature flag* is a mechanism commonly used for this: the system evaluates a configuration value when processing a request and decides which functional branch to take, allowing part of the behavior to be turned off without redeploying the entire application.

This lesson belongs to the **Impact Mitigation** chapter of the `DEVOPS_INCIDENT_MANAGEMENT` module. Disabling a feature must tie into severity assessment, *Incident Command* coordination, recovery verification, crisis communication, and root-cause remediation through blameless postmortems, runbook improvements, and response drills. It is a **mitigation measure**, not automatically a permanent fix.

**Learning Objectives**

- Understand feature flags and the role of a *kill switch* in incident response.
- Assess preconditions for a safe OFF operation, impact across user segments, and dependencies.
- Organize the workflow for deciding, toggling the flag off, verifying effectiveness, rolling back, or continuing mitigation if the measure fails.
- Distinguish configuration state, active runtime state across instances, and service recovery outcomes.
- Record decisions, communicate impact, and manage the flag lifecycle after an incident.

## 1. What Is a Feature Flag and When Is It Used as a Kill Switch?

A **feature flag** (also called a *feature toggle*) is a decision point in code or operational configuration that controls whether a behavior executes. Instead of redeploying whenever a function needs to stop, authorized personnel can change the flag value in a configuration management platform; the application uses that value when evaluating the execution path.

Example: a product detail page loads personalized recommendations. When the recommendation service slows down and drives up page latency, the on-call team can turn off the `product.recommendations.enabled` flag so the page continues showing the product, price, and buy button **without calling the recommendation service**.

A *kill switch* is the use of a flag to **rapidly disable a potentially harmful behavior branch**. It can be a dedicated flag designed for emergency response, or a release flag with a pre-prepared and tested OFF path.

### Flag Types and Their Relevance During Incidents

| Flag Type | Normal Purpose | Usability During an Incident |
|---|---|---|
| **Release flag** | Gradually enable new functionality, decouple deploy from release | Turn off the new path and fall back to the verified path when still compatible |
| **Operational/kill switch** | Quickly stop risky behavior or dependencies | Often best suited for mitigation if the OFF path is designed safely |
| **Experiment flag** | Split A/B groups, measure experiments | Can shift failing cohorts to the control branch, but must account for generated state |
| **Permission/entitlement flag** | Tie feature access to accounts or service tiers | **Do not** toggle arbitrarily or use instead of auth/authorization; may violate commitments and access controls |

**A flag is not a magic switch:** if application code does not check the flag at the right point, or still calls the broken dependency when OFF, flipping the flag will not resolve the incident. Flags also do not automatically stop tasks already in queues, undo data writes, or guarantee that clients receive the new configuration immediately.

## 2. Conditions for a Flag to Truly Mitigate Impact

A feature flag should be designed **before an incident** with verifiable properties:

1. **Clear behavior on the OFF branch.** Turning off recommendations still shows products; turning off secondary writes keeps core data consistent. Never let the OFF state return a 500 error or route into an untested branch.
2. **Enforced in the right place.** Backend flags must actually prevent the dangerous call or write. Merely hiding a UI button does not stop APIs, old app versions, or background jobs from calling it.
3. **No hard dependency on the failing component.** If reading a flag requires calling a disconnected flag management service, you must know the fallback default, cache, and expiration behavior. Defaults must be chosen for the **safety of the specific flow**, with no blanket OFF rule for all features.
4. **Known blast scope.** Ability to disable globally, by region, tenant, user group, environment, or traffic percentage. Different groups may receive different configurations due to precedence rules.
5. **Evidence the flag took effect.** The system can observe the actual value evaluated by the application, execution rate of the new branch, errors, and user-flow latency.
6. **Change permissions and audit logs.** On-call responders have appropriate permissions, and each change records who, when, before/after values, reason, and related incident.
7. **Safe testing and re-enabling.** Both OFF and ON paths are tested in suitable environments; re-activation uses controlled rollout if the feature still carries risk.

### Three State Layers to Distinguish

| Layer | Verification Question | Example |
|---|---|---|
| **Desired config** | Does the control plane show the flag as OFF? | `product.recommendations.enabled=false` saved at 10:12 |
| **Effective runtime state** | Which value are backends, workers, edge, and clients actually evaluating? | 98% of requests take the OFF branch; one region still has stale cache |
| **User impact** | Have errors, latency, successful transactions, and data improved? | Product page p95 dropped, but one customer segment still hits errors |

**Successfully toggling the value only proves the first layer.** Concluding "mitigation succeeded" requires measuring the second and third layers.

## 3. Designing the OFF Branch: Reducing Errors Without Breaking the Core Flow

### Pseudocode Example for an Optional Feature

The Python example below illustrates placing a flag check on the **backend** before calling the recommendation service. This is architectural illustrative code, not a direct integration with a specific SDK.

```python
def build_product_page(request, feature_flags, catalog, recommender):
    # Core data is fetched independently of the optional feature.
    product = catalog.get_product(request.product_id)

    # Flag is evaluated on the backend with the proper tenant scope.
    recommendations_enabled = feature_flags.evaluate(
        "product.recommendations.enabled",
        context={"tenant_id": request.tenant_id},
        default=False,  # Safe only because recommendations are optional.
    )

    recommendations = []
    if recommendations_enabled:
        # In real deployments, timeouts, circuit breakers, and error observability are required.
        recommendations = recommender.for_product(request.product_id)

    return render_page(
        product=product,
        recommendations=recommendations,
    )
```

Here, the OFF branch returns an empty recommendation list and **does not call `recommender`**; core product functionality remains intact. Using `default=False` is appropriate only because this is an optional feature, and it must be tested when the SDK or config source is unreachable.

Do not copy this default pattern to flags controlling **authentication, authorization, fraud checks, compliance checks, or transaction correctness**. For those behaviors, fallback behavior when the flag source fails must follow dedicated risk analysis and safe design; losing connection to the flag service must never bypass protective controls.

### Cases Where OFF Can Still Cause Errors

- The UI hides a button, but the backend and background jobs still write data along the new path.
- The OFF branch is rarely used and is incompatible with the database/schema after recent changes.
- Turning off a write flow leaves records in a "request received" state with no task processing them.
- Users are mid-way through an old transaction session; changing logic mid-flight yields inconsistent results.
- The flag SDK caches values for a long TTL; older application versions lack the check point.
- Dependent flags or precedence rules override the OFF setting; e.g., a tenant override stays ON.
- OFF drives abnormal load into a fallback or standby region, causing a cascading incident.

Therefore, when assessing a flag, review the **ON path, OFF path, running tasks, and already-created state**.

## 4. Choosing Disablement Scope: Least Impact While Remaining Effective

Not every incident warrants disabling a flag for all users. Before making a change, identify which region or cohort sees errors, where the feature executes, and how configuration precedence rules work.

| Scope | When Appropriate | Points to Check |
|---|---|---|
| **Single tenant/group** | Errors stem from a specific group's data or feature | Precedence rules, accurate group identification, fairness, and notifications |
| **Single region** | Infrastructure/dependency errors concentrated in one region | Cross-region user routing, synced data, background jobs |
| **Percentage of traffic** | Want controlled verification when re-enabling | Stable bucketing, session stickiness, sufficient sample size to detect errors |
| **Global** | Broad impact or risk of spreading harm | Loss of functionality for all customers, customer support, downstream services |

**Choose the smallest scope sufficient to block the source of harm.** If the risk is corrupted writes or double-charging across all regions, global disablement may be necessary even if it lowers availability. Conversely, a recommendation branch failing in only one region can be isolated locally once rules are verified.

For percentage-rollout flags, understand the user/session consistent-bucketing algorithm. Changing a rule can move users between processing branches, causing inconsistent experiences or half-finished states; in transactional flows, avoid switching branches mid-session without a compatibility strategy.

## 5. Feature Flag Disablement Workflow in Incident Command

```mermaid
flowchart TD
    A["Confirm impact and suspected failing feature"] --> B["Verify flag controls the exact execution branch"]
    B --> C{"Is the OFF branch safe and measurable?"}
    C -->|Yes| D["IC locks in scope, owner, stop thresholds"]
    C -->|Not yet| E["Gather more evidence or pick another mitigation"]
    E --> B
    D --> F["Record prior state, toggle flag in audited system"]
    F --> G["Verify config propagates to evaluation points"]
    G --> H{"Did impact drop and does data stay correct?"}
    H -->|Not yet| I["Stop, restore value, or switch to safe option"]
    I --> B
    H -->|Yes| J["Monitor, reconcile, communicate degradation"]
    J --> K["Investigate bug, test fix, re-enable under control"]
    K --> L["Remove workaround, update runbook and postmortem"]
```

### Step 1 — Determine Impact and Hypothesis

Record the start time, affected user segments, failing functions, severity per the organization's SEV conventions, spread rate, and measurement signals. Form a concrete hypothesis: "Calls to the recommendation service when the new version is enabled are causing product page timeouts," rather than "the app is slow."

Measure the baseline before making changes: error rate, p95/p99, dependency call count, page load time, core purchase flows, and current backlog if any.

### Step 2 — Check Suitability and Safety of OFF

Before pressing the button, the technical lead confirms:

1. Exact flag, exact environment, and active rules; the prior value is recorded.
2. OFF truly stops the failing branch, including backend, background jobs, and related call channels; otherwise, clearly bound what is **not** controlled by the flag.
3. The OFF path is tested against the current schema, APIs, data formats, and client versions.
4. It does not block core operations or bypass protective controls; if functional degradation is necessary, know the user-facing message.
5. There is a way to measure the change's effect and signals that mandate stopping/re-evaluating.
6. There is a path back to the previous value if things worsen; understand that re-enabling **does not undo** written or deleted data.

In severe incidents, check time should be timeboxed to urgency, yet essential data-safety and security constraints must still hold. If OFF has never been tested, treat it as a risky change—never assume safety just because the action is simple.

### Step 3 — Lock In Roles and Decision Details

- **Incident Commander (IC):** coordinates priorities, disablement scope, owner, update checkpoints, and decisions when outcomes fall short.
- **Technical lead/on-call:** verifies the flag, OFF path, dependencies, executes the change, and measures before/after states.
- **Communications lead:** notifies support and stakeholders of impact and paused features, and sets the next update checkpoint.
- **Business/data/security specialists (when needed):** assess hard-to-reverse consequences and how to handle backlogged data.

One person may wear multiple hats in a minor incident, but clearly record who holds decision authority and who executed the action to avoid overlapping changes.

### Step 4 — Record Prior State and Make One Controlled Change

Record the **flag name, environment, rule, scope, old value, new value, config version, timestamp, operator, and incident ID**. Use the organization's authorized flag management UI/API with audit logging. If cross-checks apply to global or high-risk changes, follow the emergency procedure.

Change only one well-understood rule group at a time when conditions allow, so effects can be attributed. Flipping `enabled=true` to `false` is the execution step; do not mark the incident recovered at this point.

### Step 5 — Confirm the Flag Takes Effect on the Execution Path

Distinguish **when config is saved** from **when the application uses the new value**. Depending on architecture, configuration propagates via streaming, polling, caches, or client bundles; propagation can lag and be uneven.

Verify using appropriate signals:

- Metrics/logs without sensitive data showing flag evaluations by variant and region/version, with bounded labels to avoid high cardinality.
- Call volume to the disabled service drops as expected; do not look only at the flag vendor's dashboard.
- Key instances, workers, clients, and regions are applying the OFF value as designed.
- No specific rule or stale cache continues routing some users into the failing branch.

If direct flag-variant metrics are unavailable, use sampled traces, synthetic test flows, or dependency call rates to build confidence; clearly state what remains unverified.

### Step 6 — Confirm Mitigation and Handle Remaining Consequences

Compare before/after metrics over the same user set and an adequate observation window. Check **user impact**: pages load, core APIs succeed, valid order rates hold, downstream errors drop. Simultaneously check **data and backlog**: queues, timeouts, retries, in-flight sessions, correctness of initiated transactions.

If errors do not drop or new issues arise, the IC decides per agreed stop thresholds: revert the flag when **safe**, narrow impact, or switch to rollback, rate limiting, circuit breaker, or dependency isolation. Avoid toggling the flag back and forth uncontrollably, which obscures root-cause analysis and whipsaws users between states.

When the core service recovers while the secondary feature remains OFF, announce **mitigated/recovered with degradation**, noting unavailable functions and the tracking owner. Do not declare "permanently fixed" while the buggy code remains.

## 6. Illustration: Disabling Product Recommendations to Protect the Storefront

The following scenario is **purely a training hypothetical**; metrics are examples for practicing the workflow, not SLOs or standard thresholds for every system.

A new release turns on `product.recommendations.enabled` for all users. The Recommendation API occasionally takes 4–6 seconds to respond; the app waits synchronously, slowing down the product page as well. Customers struggle to add items to carts, while product and inventory data remain accurate.

| Hypothetical Time | Observation and Action | Interpretation |
|---|---|---|
| 10:05 | Product page load p95 rises from 450 ms to 5.2 seconds; add-to-cart rate drops | Impact on primary function, requires action |
| 10:08 | On-call confirms traces block waiting on Recommendation API; OFF branch skips this call | Basis for choosing kill switch |
| 10:10 | IC approves global flag disable; engineer saves old state, flips ON → OFF, logs audit | **Mitigation executed**, effectiveness not yet verified |
| 10:12 | Metrics show most page loads no longer call Recommendation API; checking one region with stale cache | Verify propagation, address cohort not yet receiving config |
| 10:17 | p95 drops to 600 ms, add-to-cart stabilizes; verified pricing, inventory, and checkout normal | Evidence of core-flow recovery; recommendations remain off |
| Post-stabilization | Team fixes recommendation timeout/fallback, adds OFF-path tests and load tests | Permanent fix work |
| Before re-enabling | Canary by small region/cohort, measure p95 and errors, expand gradually | Ensure the old issue does not reappear |

**Analysis:** turning OFF was valuable because recommendations are secondary and the OFF path was tested. However, a faster product page is **not enough** if pricing, inventory, ordering, or checkout are wrong. Furthermore, turning OFF did not fix the synchronous timeout mechanism; that must be fixed so a failing recommendation feature cannot break the purchase flow again.

### What If the Flag Has No Effect?

Suppose the console shows OFF, yet 40% of requests still call the Recommendation API. Hypotheses to check include config caching, tenant-level override rules, older app versions not checking the flag, or calls coming from another code path. Subsequent changes must be evidence-based: identify the exact evaluation points, update config/rules, or pick another solution such as cutting the call path at the backend layer. Do not keep toggling the flag back and forth without knowing why the discrepancy exists.

## 7. Situations Requiring Special Caution

| Situation | What Can Be Done | Must Not Be Overlooked |
|---|---|---|
| Recommendation/decorative feature causes timeouts | Disable optional feature, protect core flow | Conversion metrics, cache and page load, degraded experience |
| Payment retry flow risks double-charging | Isolate retry source or block new requests when needed | Idempotency, pending transaction states, provider reconciliation |
| New upload feature writes corrupted metadata | Stop the buggy write branch, optionally enter paused mode | Uploaded files, already-written metadata, background tasks, data-repair process |
| New UI fails while API still works | Can disable UI rollout to fall back to old flow | Open old clients, whether server supports old path and schema compatibility |
| Auth/fraud-check mechanism fails | Activate designed and approved safe degradation mode | **Never** simply use a flag to bypass auth, authorization, or security controls |
| Flag system/SDK unavailable | Check cached values, TTL, and designed default behavior | Avoid assuming every instance is OFF; do not change defaults without verification |

For flows with irreversible side effects like fund transfers, data deletion, bulk notifications, or external syncing, **"OFF" only stops future actions** if the check sits directly before the side effect. Impact already generated must be inventoried and compensated per business procedures.

## 8. Sample Runbook for Kill Switch Operations

A useful runbook must be specific enough for another on-call responder to use under stress, using **real system values** instead of examples. Below is a decision record template, not directly runnable configuration.

```yaml
incident_id: "INC-EXAMPLE-105"
service: "product-page"
flag_key: "product.recommendations.enabled"
environment: "production"
action: "disable"
decision_owner: "Incident Commander"
executor: "On-call product-page"
requested_scope: "All regions"
previous_state: "enabled=true; record rule and revision before change"
new_state: "enabled=false"
started_at: "Record timestamp with timezone at time of action"
reason: "Recommendation API slow, driving up product page p95"
preconditions:
  - "OFF branch does not call Recommendation API"
  - "Pricing, inventory, and checkout operate independently"
  - "Verified rule and impact scope"
expected_effect:
  - "Call frequency to Recommendation API decreases"
  - "Product page p95 and error rate return to acceptable levels"
validation:
  - "Check actual evaluated flag values by region and version"
  - "Compare page load metrics and add-to-cart journey"
  - "Confirm product data and checkout are accurate"
stop_conditions:
  - "Product page errors rise after flag change"
  - "Checkout flow or data develops discrepancies"
backout: "Restore old rule after safety assessment; do not re-enable blindly"
residual_risks:
  - "Product recommendations unavailable"
  - "Some clients may still use stale configuration"
review_at: "Checkpoint agreed during shift and handoff"
follow_up: "Fix timeout/fallback, canary test, re-enable under control"
```

Beyond this record, a real runbook should specify **the flag control path, required permissions, rule precedence details, cache/TTL behavior, monitoring dashboards, and who can approve re-enabling**. Never place API tokens or secrets directly in runbook documentation.

## 9. Re-enabling the Feature and Cleaning Up Flags Post-Incident

Turning a flag off is only a temporary state in many situations. Leaving a flag OFF forever causes product behavior to branch in hard-to-test ways, deprives customers of committed functionality, and makes teams forget why the state exists.

Controlled re-enabling process:

1. **Verify root cause and fix:** use logs/traces/tests to confirm the failure mechanism; do not rely solely on the incident having quieted down.
2. **Test both branches:** ON and OFF with current schema, old/new clients, retry paths, caches, dependencies, and already-generated data.
3. **Set acceptance criteria:** error/latency levels, data correctness, alerts, backlog drain rate, and stop thresholds per system characteristics.
4. **Enable on a limited scope:** canary cohort or region with strong observability; verify results before ramping up.
5. **Monitor long enough:** especially for bugs appearing only after hours or under heavy load. Have a plan to flip the flag off immediately if the old failure returns.
6. **Close the loop:** update status info, runbook, and postmortem; decide whether to keep the flag as a long-term kill switch or delete an expired release flag.

Distinguish two closure paths:

- **Keep operational kill switch:** if the flag is a long-term safeguard with an owner, documentation, alerts, and regular drills.
- **Remove expired release/experiment flag:** once the target branch is confirmed stable, remove old code/paths, rules, and redundant dashboards in a controlled way; avoid technical debt from stale flags.

In the blameless postmortem, ask: Why did an optional feature's failure impact the core flow? Was the OFF path tested? Why did on-call spend time locating the flag? Was propagation fast enough? These questions drive improvements in architecture, observability, documentation, and drills.

## 10. Common Mistakes

| Misconception | Risk | Right Practice |
|---|---|---|
| "Dashboard shows OFF, so users have no errors." | Instances/clients still use stale cache or failing branch keeps running. | Measure evaluated variants, dependency calls, and actual SLIs. |
| "Feature flags are always reversible." | Prior data and side effects do not revert on their own. | Evaluate schema, transactions, queues, webhooks, and reconciliation methods. |
| "Hiding a UI button is enough to stop requests." | APIs, jobs, and old clients can still make calls. | Place control points on the backend or where side effects originate. |
| "Just turn everything OFF during an incident." | Broad loss of functionality and risk of disabling critical controls. | Pick the right flag, scope, OFF branch, and business risks. |
| "Every flag failing to connect should default OFF." | Some protective behaviors need fail-closed or custom designs. | Test default strategies per flow, especially for security and transactions. |
| "Once turned off, no need to fix the code." | Same error recurs upon re-enabling; flag becomes operational debt. | Assign fix work, verify, re-enable under control, and monitor. |
| "No need to log who changed the flag." | Lacks handoff clarity, traceability, and decision analysis. | Record audit trail, reason, decision-maker, owner, and re-evaluation time. |

## 11. Scenario Exercises

**Scenario A — Choosing the right flag.** After enabling recommendations, product page API p95 quadruples. Two flags exist: `recommendations.ui_visible` only hides the web section and `recommendations.backend_enabled` stops the backend from calling the recommendation service. Which flag will you disable?

*Hint:* If the slowdown originates in the backend call, hiding only the UI is **not enough**. Verify and use the flag that stops backend calls, then measure requests to Recommendation API and page p95. If the UI also retains state or shows errors, coordinate both per the runbook.

**Scenario B — Can we re-enable immediately?** After disabling the payment retry flag, 5xx errors drop, but 500 transactions remain in "processing" status and it is unclear whether the provider recorded payment. A team member suggests re-enabling retries to clear the queue.

*Hint:* Not ready to re-enable. Reconcile status and idempotency first; replaying could create duplicate charges. The IC should ask the business/payment owner to confirm a compensation plan before deciding to re-activate.

**Scenario C — OFF is not propagating.** The console is OFF in production, yet one region still sends 15% of requests to the ON branch after 10 minutes. On-call sees apps in that region using cached flags and some un-upgraded instances.

*Hint:* Do not claim full mitigation. Identify cache TTLs, rules, and code versions; consider traffic isolation or another response option if waiting for propagation does not meet urgency. Clearly note the still-impacted user segment in incident updates.

**Scenario D — Dangerous default state.** A flag controlling access checks defaults to `false` when the flag service is unreachable. Application code interprets `false` as "skip permission check." Someone proposes using this same pattern for all flags because it reduces service errors.

*Hint:* This is an unsafe design. Fallback decisions when the flag source fails must protect access rights according to system policy; never allow defaults to bypass controls. Separate permission flows from rollout patterns and test config-source failures.

## 12. On-Call Shift Checklist

Before disabling:

- [ ] Confirm impact, failure hypothesis, and the feature branch controlled by the flag.
- [ ] Confirm exact environment, flag name, scope, precedence rules, and current value.
- [ ] Check the OFF path, data consequences, critical flows, and components unaffected by the flag.
- [ ] Have an owner, execution permissions, backout path, success metrics, and stop conditions.

After disabling:

- [ ] Record before/after values, timestamp, operator, reason, and incident ID.
- [ ] Verify config propagation to actual evaluation points.
- [ ] Verify users and data are safe, and errors/latency/backlog improve.
- [ ] Communicate paused functions, recovery level, and next update checkpoint.
- [ ] Open work for root-cause remediation, re-enable conditions, and flag review date.

## Takeaways

A feature flag is a **powerful impact-mitigation tool when designed and tested for the OFF scenario**, especially for features decoupled from core flows. Good decisions in Incident Command always connect three questions: **Did we disable the right behavior? Did the system actually receive the new configuration? Have users and data recovered safely?** If you can only answer the first question, the response is not complete.

After the incident, fix the root cause, test controlled re-enabling, and fold lessons into runbooks, postmortems, and drills. A transparently operated kill switch cuts recovery time; a flag lacking an owner and a verified OFF path can become the source of the next incident.
