# Reverting Configuration and Verifying Effective Scope

At 09:13, payment transaction failure rates spike sharply after a timeout adjustment. In the configuration management UI, the on-call engineer selects the previous revision and clicks **Revert**. The UI returns “Success.” Five minutes later, the overall dashboard turns green, yet customers in one region still report timeouts. Some Pods have not loaded the old revision; another user cohort remains targeted by a new feature flag; an environment variable still overrides the reverted parameter.

**Where has the configuration actually been reverted? And based on what evidence do we know users actually received the old configuration?** These are two different questions. Reverting is a **controlled change** returning a configuration set to a desired state; verifying effective scope is confirming **which entities actually received and executed** the change, then cross-checking business outcomes and side effects.

In the **Change Response** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, this lesson focuses on identifying, reverting, and verifying risky configurations during an incident. Content ties into capabilities for detection, impact classification, Incident Command organization, investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvements, and response drills.

> **Core message:** “Revert succeeded” is only a control-plane milestone. To declare mitigated or restored, you must prove the **effective revision**, **actual scope**, and **user journeys**. Nor is an old configuration automatically safe under current conditions.

Commands, queries, versions, timestamps, and metrics in this lesson are **learning examples**, not instructions to apply directly to production. All incident changes must follow organizational operational authority, runbooks, and data-protection rules.

## 1. Learning Outcomes

After studying this lesson, you can:

1. Distinguish **configuration revert**, application rollback, Git/IaC revert, feature flag off, secret recovery, and permission-source changes.
2. Trace the path **declared source → distribution mechanism → loaded config → effective config → user journey**.
3. Identify the effective revision across environment, region, tenant, cohort, instance, process, client, and time.
4. Detect risks from **config precedence, overrides, drift, TTLs, caches, restarts, watchers, eventual consistency, reconcilers, and feature flag targeting**.
5. Plan a revert with the **smallest useful scope**, accountable owner, safety conditions, expected evidence, and stop plan.
6. Confirm post-revert impact using segmented SLIs, traffic, end-to-end checks, data state, and related dependencies.
7. Evaluate scenarios where you **should not revert an entire bundle**, especially when old settings are stale, weaken security, or break data compatibility.
8. Organize Incident Command, write decision logs, communicate with calibrated confidence, and hand off remaining aftermath.
9. Design runbooks, tabletops, action items, and guardrails for fast reverts that do not cause a second incident.

## 2. Concepts to Distinguish Before Acting

| Concept | Practical Meaning | What Not to Assume |
|---|---|---|
| **Config change** | Altering a value, rule set, or policy affecting service behavior | That it is always minor and low-risk |
| **Config revision** | Identifier for a configuration version in the management system | That every process received the new revision |
| **Desired configuration** | State declared as wanted in Git, IaC, or config service | That it has already become live runtime state |
| **Effective configuration** | Value after precedence, overrides, targeting, and loading on an entity | That every entity holds the same value |
| **Revert configuration** | Creating a controlled change returning values/rules to a chosen revision | That past side effects are undone |
| **Rollback application** | Redeploying a prior artifact/binary | That environment, flags, policies, or data automatically revert |
| **Revert Git/IaC** | Changing the desired-state source and letting controllers apply | That cloud/provider state has converged with right permissions |
| **Feature flag off** | Switching a behavior branch per designed rules/targeting | That all clients update immediately and old data recovers |
| **Config drift** | Divergence between managed source and actual state | That it always stems from one person’s bad manual edit |
| **Propagation** | Propagating values/rules out to nodes or clients | That it happens atomically with zero lag |
| **Mitigation** | Reducing impact or blocking ongoing risk | That root cause is fixed |
| **Restoration** | Service journeys confirmed back to acceptable operating state | That all data aftermath and tickets are closed |

A “**configuration rollback**” is usually a **new change** pointing back to old values/revisions. It does not necessarily erase history, take effect immediately, or **undo** external transactions, emails, webhooks, or writes executed under the faulty config.

### 2.1. Three Questions About Configuration

1. **What does the declared source say?** Git commit, configuration service revision, IaC plan, or console rule?
2. **What is the executing entity actually using?** Which Pod/process, gateway, database, client SDK, or edge node? What is the final value after overrides?
3. **What are users experiencing?** Journey completion rates, latency, business errors, data impact, and which scope?

Each question needs an appropriate source of evidence. Never substitute the first question for the third.

## 3. Mapping the Configuration Lifecycle from Source to User

~~~mermaid
flowchart LR
    A["Declared source: Git / Config service / IaC / Console"] --> B["Review, approval, and version"]
    B --> C["Distribution: pipeline / reconciler / push / poll"]
    C --> D["Load: process / SDK / gateway / worker"]
    D --> E["Resolve precedence / overrides / targeting"]
    E --> F["Live behavior: request / job / transaction"]
    F --> G["User evidence: SLI / synthetic / support"]
    H["Cache / TTL / retry / session"] -. "Delays or fragments scope" .-> D
    I["Environment / secret / local override"] -. "Alters final value" .-> E
    J["Audit / change marker"] -. "Traceability" .-> B
~~~

A config revert traverses multiple planes:

- **Control plane:** operator chooses a value/revision and the system records the decision.
- **Distribution plane:** instances receive notifications, poll, roll out, or restart.
- **Data plane:** live requests, workers, and transactions execute under effective config.
- **Observation plane:** measurements prove outcome and impact scope.

Planes can fail independently. Control plane reports success while an offline node misses the config; runtime receives the config yet precedence keeps a different value; all Pods switch revisions yet requests still fail because a provider is degraded.

### 3.1. “Saved,” “Applied,” “Loaded,” “Effective,” and “Verified”

| Status | Minimum Evidence | Risk When Misunderstood |
|---|---|---|
| **Saved** | New revision recorded in management system | Not necessarily distributed |
| **Approved** | Change authority confirms per policy | Operation may not have run yet |
| **Applied** | Pipeline/controller executed operation within logged scope | May have applied to only part of resources |
| **Loaded** | Process/SDK confirms reading the revision | Could still be overridden post-load |
| **Effective** | Final value and rules applied to actual entities confirmed | Might hold for only one cohort/region |
| **Behavior verified** | Journeys, data, and SLIs improve per criteria | Needs observation window and backlog checks |
| **Restored** | IC declares recovery within verified scope | Does not automatically mean permanent fix or closed |

Use exact statuses to avoid saying “rolled back completely” when the system only reported *Saved*.

## 4. Configuration Sources and Override Paths Easily Missed

An application may pull configuration from many places simultaneously:

| Source | Example | Verification Point |
|---|---|---|
| **Code defaults** | Default timeout 5 seconds | Running version and fallback value |
| **Packaged file** | `app.yaml` or Helm values | Which file actually sits inside the artifact/container |
| **Environment variables** | `PAYMENT_TIMEOUT_MS=1000` | Which process/pod received the var; restart time |
| **CLI/startup arguments** | Command-line flags overriding files | Framework/runtime precedence rules |
| **Config service** | Revision 42 in config service | Revision loaded by SDK, polling/push status |
| **Feature flag** | Feature enabled for tenant T | Targeting rules, exposure, SDK cache, failure default |
| **Kubernetes/ConfigMap/Secret** | Keys mounted or injected as env | Volume refresh differs from env-at-start; did Pod restart? |
| **IaC/cloud resource** | LB timeout, WAF rule, IAM policy | Desired/observed state, propagation, audit |
| **Database parameter group** | `max_connections`, read replica settings | Dynamic or requires restart; which instances effective |
| **Service mesh/edge/CDN** | Retries, rate limits, routes, cache TTL | Proxy/config generation, edge POPs, sticky sessions |
| **Client/mobile SDK** | Local cache/config snapshot | App version, offline mode, TTL, and cohort |
| **Manual override/emergency path** | Console edits, hot overrides | Audit and drift; does override survive revert? |

**There is no universal precedence order** across all languages or tools. Some frameworks prioritize environment variables, some runtimes let remote config override files, and some feature flags evaluate last. Check the **actual rules of your application** rather than guessing from experience on another stack.

### 4.1. Example of Precedence Making Revert Look Ineffective

Suppose a system is designed with this priority order:

~~~text
code default:                    timeout = 5000 ms
packaged config file:            timeout = 4000 ms
remote config revision 42:       timeout = 2000 ms
environment variable override:   timeout = 1000 ms
effective value for Pod P1:      timeout = 1000 ms
~~~

An engineer reverts remote config from 2,000 back to 4,000 ms, yet **P1 still uses 1,000 ms** because the environment variable remains active. Pod P2 lacking the override switches to 4,000 ms, causing two Pods to behave differently. The fix is not clicking revert repeatedly; find **which config source wins precedence** on each entity.

### 4.2. Defaults When the Config Service Loses Connectivity

An SDK may fall back to the last cached value, code defaults, or fail-open/fail-closed when unable to reach remote config. During an incident, inspect not just revisions but **behavior when the config service is unavailable**. Especially with security policies, “open everything” defaults create severe exposure.

### 4.3. Documentation Must Specify the “Source of Truth”

When both Git and consoles allow edits, define:
- Which source governs desired state.
- Which emergency edits may bypass normal flow and for how long.
- Who reconciles emergency changes back into Git/config-as-code.
- How drift is detected and resolved.
- Audit access to verify which value is **actually used** at runtime.

## 5. Configuration Categories and Specific Revert Risks

| Change Category | Example Causing Incident | Risk If Reverting Entire Bundle |
|---|---|---|
| **Timeout** | Timeout shorter than dependency latency | Old value too long, causing saturation and hung requests |
| **Retry/backoff** | Retry storm overloads provider | Old retries might lack idempotency or add new load |
| **Connection pool** | Pool too large pushes DB to max connections | Old pool may be too small for current traffic |
| **Rate limit / quota** | Blocks valid customers, 429s climb | Opening limits may overload backend or breach quota |
| **Routing/traffic split** | Routes to broken pool or wrong region | Old target lacks capacity; data/replication out of sync |
| **Feature flag** | Enables buggy flow for cohort | Turning off does not undo side effects; re-enables other flags in revision |
| **Cache TTL/invalidation** | Stale data, stampede on expiry | Reverting TTL does not purge stale entries |
| **Database parameter** | Changed isolation, pool, or query timeout | May need restart; old values unsafe for new schema/load |
| **IAM/policy/secret** | Lost read access or bad token rotation | Revert may grant overly broad access or revive exposed secrets |
| **WAF/security control** | False positives blocking good traffic | Returning to old rule may reopen security exposure |
| **Business rule** | Wrong pricing, fees, promos, eligibility | Old config may violate current policy and corrupt data |
| **Observability config** | Telemetry mis-sampled, alerts missing | Revert may cut visibility mid-incident |

Categorizing helps engineers avoid hitting “Revert All” simply because it is easy. For live transactional systems, **the smallest revert scope sufficient to cut harm** is usually easier to control, though inter-key dependencies must still be checked.

## 6. Effective Scope: More Than Just “Production”

Saying “applied to production” can hide major gaps.

| Scope Dimension | Question | Example |
|---|---|---|
| **Environment** | Which prod, staging, DR, or canary environment? | Production region A, not sandbox |
| **Region/zone/cluster** | Which regions received the revision? | A received it, B lags |
| **Service/component** | Which API, worker, gateway, scheduler, or consumer? | Checkout API changed, queue worker did not |
| **Instance/pod/process** | Which instances loaded the value? | 92/100 Pods received revision |
| **Traffic cohort** | What fraction of users/requests hit the new branch? | 10% canary, sticky sessions |
| **Tenant/account** | Which customer groups does the rule target? | Enterprise tenant T |
| **Client/device/app version** | Which mobile SDKs received the flag? | Older mobile versions cache longer |
| **Time window** | When does config apply, TTL expire, or effect end? | Effective after 60s poll |
| **Operation path** | Which read/write, GET/POST, sync/async, or batch? | API fixed while retry worker still fails |
| **Dependency/resource** | Which DB cluster, provider, LB, or secret scope? | Shared DB, gateway only in region A |

### 6.1. Effective Scope vs. Declared Scope

**Declared scope** is what the operator configured in the control plane. **Effective scope** is the set of requests and processes actually governed by the change over a given window.

Example: a flag targets 10% of users, yet sticky sessions push peak-hour traffic on the new branch to 23%, while a few edge nodes still cache old rules. Using “10%” to estimate failed requests without checking real exposure misjudges impact.

### 6.2. Blast Radius Can Exceed Config Scope

A retry change applied solely to checkout can still overload a shared database or payment provider, dragging down catalog, authentication, or other services. Thus, when checking revert effectiveness, measure both the **directly configured system** and **indirectly affected dependencies**.

### 6.3. Scope by Business Flow

Lowering a timeout may hurt only payment requests where the provider responds slowly, sparing checkouts using an internal wallet. A healthy global SLI can hide 100% failure in a smaller segment. Scope must describe **users, journeys, and trigger conditions**, not just service names.

## 7. Timeline: A Single Revert Has Many Timestamps

When mapping against an incident, distinguish:

1. **Change proposed** — proposed action, reason, and risk.
2. **Approved** — permitted per emergency change policy.
3. **Requested** — API/control plane receives revert request.
4. **Stored** — new revision saved and validated.
5. **Distributed** — config pushed or available to poll by nodes.
6. **Loaded** — process/SDK actually receives and parses it.
7. **Effective** — live requests/jobs follow the new rule.
8. **Observed impact** — SLIs/data shift.
9. **Verified** — team confirms scope and aftermath adequately to decide incident status.

### 7.1. Illustrative Timeline

~~~text
09:07:00+07:00  Checkout SLI in region A starts degrading
09:09:12+07:00  Alert pages on-call
09:12:30+07:00  IC declares incident, assigns roles
09:15:10+07:00  Revert config revision 42 -> revision 41 requested
09:15:13+07:00  Config control plane records revision 43 (values from 41)
09:16:00+07:00  60% application instances load revision 43
09:17:40+07:00  95% instances load revision 43
09:18:30+07:00  Mobile SDK group M still caches revision 42
09:20:00+07:00  Checkout SLI region A improves, region B still degraded
09:22:00+07:00  Runtime override found on some region B processes
09:26:00+07:00  Region B override safely corrected and reloaded
09:32:00+07:00  End-to-end checks pass; pending transactions remain
~~~

A system may save old values under a **new revision number (43)** to preserve audit history. Never assume “after revert we must see revision number = 41.” Check **contents/lineage and applied revision** per your tool’s actual design.

### 7.2. Clock Skew and Ingestion Delay

If config-service logs arrive late or instance clocks drift, dashboard ordering can differ from reality. Record timestamps with timezones, sources, event time vs. ingest time, and confidence. Concluding “revert had no effect because the dashboard stayed red at 09:16” can be wrong if the SLI lags 5 minutes.

## 8. Diagnosis: Did the Recent Config Change Really Cause the Incident?

A config change near incident start is an **investigation candidate**, not automatically the cause.

### 8.1. Six Confidence-Building Signals

- **Temporal alignment:** effective config appeared before or alongside symptoms, accounting for TTL/cache.
- **Scope alignment:** cohorts/regions/instances running the revision fail more than those without it.
- **Plausible mechanism:** timeout below latency tail, connection cap causing waits, policy blocking identity.
- **Runtime proof:** value is confirmed effective where failures occur, not merely committed in Git.
- **Controlled intervention:** after revert or flag-off, predicted signals improve within expected scope and lag.
- **Alternative hypotheses checked:** deployments, providers, traffic bursts, networks, data, and other changes.

For example, after raising retries from 2 to 5, requests to a provider surge and latency climbs. Reverting retries to 2 cuts attempts per transaction and improves SLIs—supporting evidence. Yet the provider might also have recovered concurrently, or a rate-limit change shifted traffic. **Never declare a single cause prematurely.**

### 8.2. Candidate Config Table

| Candidate | Effective Scope | Supporting Signals | Counter-Signals / Unknowns | Safe Verification Check |
|---|---|---|---|---|
| Timeout 1 second | Checkout API region A | Traces time out at 1s | Unknown overrides | Read effective value per Pod vs. latency |
| Retry count 5 | Payment adapter regions A/B | Attempts up, provider slow | Load could be rising naturally | Measure attempts per business transaction by revision |
| DB pool 400 | Workers region A | Connections/waits rising | DB connection cap unclear | Compare pool vs. DB limit; avoid heavy table scans |
| Flag “new-approval” | Tenant T | Errors cluster in tenant T | TTL and exposure unclear | Read flag evaluation events and per-tenant SLI |
| Gateway route change | Edge in one region | Edge synthetics fail | Backend also shows errors | Compare live routing and target health |

### 8.3. When Old Configuration Is No Longer Safe

Revision 41 may have worked once, yet:
- Servers/providers upgraded APIs and old timeouts no longer fit.
- Traffic grew, making the old connection pool a bottleneck.
- IAM/secrets rotated; old rules lack permissions or grant excessive access.
- Schemas and features changed; old policies corrupt data.
- Partners shifted regions or old routing paths lost capacity.

Then **reverting the entire revision 41 can fail or cause harm**. Technical lead must evaluate reverting a single key, adding a tested override, degraded mode, or fix-forward rather than forcing an old config just because it “used to run.”

## 9. Process for Selecting a Revert Plan and Limiting Blast Radius

Before changing anything, keep a plan brief enough for IC approval, technical-lead execution, and scribe logging.

| Plan Element | Question to Answer |
|---|---|
| **Objective** | Which user impact will be reduced? |
| **Source and revision** | From which revision/value to which; which source of truth? |
| **Scope** | Which keys, services, instances, regions, tenants, cohorts, APIs/workers? |
| **Coupling** | Must other keys or schema/data dependencies change together? |
| **Distribution** | Push, poll, restart, mount refresh, CDN TTL; roughly what propagation delay? |
| **Authority** | Who proposes, approves per policy, executes, and monitors? |
| **Baseline evidence** | Baseline SLIs/traffic, effective config, errors, data risk, load? |
| **Expected signals** | Where revision lands; how errors and business metrics improve? |
| **Stop condition** | When to halt, undo, or escalate on unexpected impact? |
| **Fallback** | If old config fails, can we tune keys, roll forward, or degrade? |
| **Communication** | Who needs notice; what grounds exist before stating any ETA? |
| **Observation window** | When is enough data collected across TTL, caches, jobs, and representative traffic? |

### 9.1. Choosing the Smallest Useful Scope

During an incident, reverting one cohort/canary first reduces risk and provides a control group. However, if a configuration causes wide data loss, **never intentionally keep a group of users failing solely to preserve a control cohort**. When a safe path exists, prioritize protecting users while weighing spread speed and severity.

### 9.2. Avoid Bundling Unrelated Actions

If timeout revert, code rollback, and route changes happen simultaneously, determining what helped becomes impossible while new interactions emerge. The IC should keep **one shared change log** and coordinate execution. When severe harm forces parallel actions, explicitly document each owner, dependency, and distinct signal.

### 9.3. Assessing the Cost of Waiting

With 1,500 eligible transactions/min, 8% current failure rate, and 0.5% baseline, over 12 minutes assuming steady traffic and rates, **excess** failed transactions are roughly:

\[
1\,500 \times (0.08-0.005) \times 12 = 1\,350.
\]

This estimates transaction volume only, not unique customers or financial cost. Where double-charging or data corruption exists, risk **cannot be captured by failure rate alone**. The calculation illustrates waiting cost—never an excuse to skip vital safety checks.

## 10. Safety Gates Before Configuration Revert

Check four condition groups before acting:

### 10.1. Business and Data Safety

- Does the config affect **data writes, billing decisions, state machines, retries, or idempotency**?
- Are old values still valid against current schemas, data, and service contracts?
- Will toggling a flag leave pending jobs or payments stranded?
- Have transactions already gone to providers that revert cannot recall?
- Will old config overload backends or break consistency?

### 10.2. Infrastructure and Security Safety

- Does it alter IAM, WAF, network policies, certificates, or secrets?
- Would revert grant broader permissions, revive exposed credentials, or reopen risky routes?
- Are standby regions/replicas affected; is capacity sufficient?
- Could automation overwrite the change?
- Do backups, audits, and monitoring remain intact?

### 10.3. Deployment Safety

- Is the old revision available and tested under compatible conditions?
- Does the revert tool have **atomic or partial** semantics?
- Is a restart/reload required, and what disruption does restarting pose?
- Can scope be canary-limited?
- Is there a way to halt if metrics worsen or state fails to converge?
- Have concurrent changes and manual overrides been inventoried?

### 10.4. Evidence Safety

- Is there a reliable source proving before/after **effective** values?
- Do we have segmented SLIs and traffic, not just global numbers?
- Are synthetic/end-to-end tests and data-integrity checks ready?
- Are time-to-effective and an observation window matching TTL/batches defined?
- If telemetry breaks, do alternative signals exist to confirm recovery?

> **Safety gate:** If old configuration risks **unacceptable data loss, business corruption, or security exposure**, do not revert merely because it is easy. Propose an alternative mitigation and engage data/security authorities.

## 11. Practical Decision Tree in Incident Command

~~~mermaid
flowchart TD
    A["SLIs or users show degradation"] --> B["Triage impact, SEV, assign IC/technical roles"]
    B --> C["Map current scope and related config changes"]
    C --> D{"Is new config expanding impact?"}
    D -- "Yes" --> E["Hold promotion/rollout safely"]
    D -- "No or unclear" --> F["Verify effective values and evidence"]
    E --> F
    F --> G{"Is a safe prior revision/value available?"}
    G -- "Evidence confirms" --> H["Plan key/cohort revert with expected signals"]
    G -- "No / missing mandatory condition" --> I["Block unsafe revert; consider flag/degrade/fix-forward"]
    H --> J["Confirm authority; execute with control"]
    J --> K["Verify loaded/effective scope and propagation"]
    K --> L["Check SLIs, traffic, data, and journeys"]
    I --> L
    L --> M{"Harm reduced and recovered within scope?"}
    M -- "Not yet" --> N["Stop/escalate, update hypotheses and options"]
    N --> F
    M -- "Yes" --> O["Declare mitigated/restored with evidence, backlog owners"]
    O --> P["Postmortem, runbooks, guardrails, and drills"]
~~~

The diagram imposes no rigid wait timer: **when user risk is clear, the IC can limit blast radius immediately**, with safety checks and approvals scaled to the action. Distinguish “promotion paused” from “faulty config no longer effective”: cohorts holding the bad revision may still suffer impact.

## 12. Reverting Feature Flags and Targeting Rules

Feature flags alter behavior without code deploys, separating **release time** from **user exposure time**. When a flag is suspected, inspect rule structure and execution scope.

### 12.1. A Flag Can Have Multiple Rule Layers

For example, a `checkout-new-flow` flag may evaluate in order:

~~~text
Flag checkout-new-flow
  global enabled = true
  emergency off = false
  allowlist: internal users -> enabled
  target: enterprise tenant T -> enabled
  percentage rollout: 15% of remaining eligible users
  fallback on SDK/network error -> false
~~~

When reverting rules, understand **how your system evaluates targeting priority**. Lowering rollout percentage from 15% to 0% still leaves allowlisted users and tenant T enabled. Disabling globally may halt a business group that depends on the new flow. A change can succeed technically yet fail business needs.

### 12.2. Questions Before Flag-Off

1. Does the flag control **UI** or **data side effects**?
2. Are multiple flags coupled? Does disabling flag A trigger risky fallback B?
3. How do groups receive the flag: tenant, region, version, random bucket, sticky session?
4. When turned off, how are in-flight multi-step sessions handled?
5. Could the flag alter **record/event formats** making old readers incompatible?
6. Does the SDK use caching, streaming updates, polling, or error defaults?
7. Can **evaluation results/exposure** be measured by cohort?
8. If re-enabled post-incident, what canaries and data guarantees are needed?

### 12.3. “Off” Does Not Undo Side Effects

A flag enabling a new promo algorithm may already have written orders with new totals. Turning off the flag does not repair those orders. If a client started checkout without receiving the outcome, toggling rules mid-session can put one user through two flow versions. Review **state transitions and idempotency** with the Data Owner before treating flag-off as safe.

### 12.4. Verifying by Effective Evaluation

Appropriate evidence includes:

| Layer | Check |
|---|---|
| **Control plane** | Old rule/revision or emergency-off saved |
| **SDK/process** | When clients received revision and confirmed load |
| **Evaluation** | Which percentages/tenants actually evaluate true vs. false |
| **Traffic** | Requests carry appropriate exposure labels without missing samples |
| **Business outcome** | Good/bad events and data in the affected cohort |
| **Residual effects** | Sessions, pending jobs, old/new records, and customer support |

Avoid forcing every request to log high-cardinality labels or private info. Design segmented telemetry with controlled cost and security.

## 13. Application Config: Env, Files, ConfigMaps, and Restart/Reload

**The configuration loading mechanism** dictates how a revert reaches runtime.

### 13.1. Environment Variables vs. Mounted Files

For example, a Kubernetes workload may consume a ConfigMap:
- If keys inject as **environment variables at Pod startup**, updating the ConfigMap **does not change env vars inside running processes**; controlled rollout/restart is usually needed.
- If the ConfigMap is **mounted as a standard volume**, file contents can update after a delay, yet the application **must re-read the file** to take effect. Mount modes such as `subPath` behave differently and must be verified against actual usage.
- If the app reads config once on boot, file updates do not alter running behavior.
- With hot reload, check failed validation/reload handling, multi-key atomicity, and invalid-config behavior.

These are general principles; verify exact behavior for your actual frameworks, controllers, and orchestrators.

### 13.2. Risks of Restarting to Load Config

Restarting many Pods mid-incident can cut capacity, drop local sessions, spike DB connections, or interrupt active workers. Ensure you:

1. Confirm which processes actually need restart and why.
2. Check readiness, termination grace periods, connection draining, and Pod disruption budgets.
3. Preserve serving capacity across rolling batches.
4. Identify stateful jobs and retry/idempotency rules.
5. Verify effective versions/configs after each batch.
6. Halt if error rates, latency, or data risk climb.

If config hot-reloads safely, avoid restarting everything. If reload is impossible, run a **controlled rolling restart**—never “restart all” simply because clicking revert did not shift metrics instantly.

### 13.3. Example Runtime Version Check

~~~text
Expected after revert:
  desired config revision: 43 (values restored from revision 41)
  app release: checkout-v2.8 (unchanged)
  region A: 100% healthy instances report effective revision 43
  region B: 100% healthy instances report effective revision 43
  no process-level override for payment timeout
  worker and scheduled jobs evaluated separately

Evidence sources:
  config service audit + runtime exposed revision + canary requests
  per-region SLI + synthetic checkout + transaction reconciliation
~~~

100% of **reporting instances** is insufficient if inventory is incomplete. Compare against expected instance counts, autoscaling, unreachable nodes, and requests hitting old endpoints. Distinguish **coverage** from **pass rate among observed nodes**.

## 14. GitOps, IaC, and Configuration Drift

### 14.1. Reverting Git Differs from Editing Runtime Directly

In GitOps, the flow may look like:

~~~text
Git commit R42 -> desired config state -> GitOps reconciler
                                         |
                                         v
                                 runtime resources
                                         |
                                         v
                                  service behavior
~~~

A revert may create commit R43 holding R41’s values. The controller then applies R43. If the controller fails or is suspended, desired state will not converge. Conversely, if on-call manually edits runtime while Git still holds R42, the reconciler may **push the faulty config right back**.

When investigating:
- Which Git revision is source of truth?
- Is sync/reconcile running or paused?
- What errors or partial applies does the controller report?
- Do runtime objects carry the right generation/revision?
- Is there drift or a temporary manual override?
- Who reconciles state after emergency edits?

### 14.2. Reverting IaC Requires Checking Observed State

An IaC change may touch DNS, database parameters, security groups, IAM, or load balancers. Reverting a commit/plan **is not a reverse transaction**: resources may be partially applied, carry new dependencies, or have been edited by others.

Cross-check:
1. Intended plan against actual apply audit.
2. Current resource state against desired state.
3. Cloud/control-plane propagation timing.
4. Impact of old values on connectivity, data, and security.
5. Write sources, replication, and failover safety when altering routing/stateful resources.
6. Stop points and forward repair to a stable state if revert cannot run atomically.

**Never blindly apply a “reverse plan” for fast recovery** without owner review; reverting an IAM rule can accidentally reopen invalid permissions.

### 14.3. Drift Does Not Mean Blaming On-Call

Drift can stem from:
- Another team’s emergency console edit.
- Autoscaler/controller adjustments.
- Provider default changes.
- Processes pending reload or unready resources.
- Partially failed applies.
- Undocumented precedence rules across systems.

Postmortems should examine organizational and technical conditions making drift hard to see—**missing audits, unclear source of truth, missing reconciliation tests, or weak runbooks**—rather than concluding “someone made a bad manual edit.”

## 15. Gateway, Network, DNS, and CDN Configuration

Edge configurations can alter user behavior **before requests ever reach the backend**. Thus, reverting backend config may leave symptoms untouched.

| Surface | Example Change | Evidence to Check |
|---|---|---|
| **API gateway** | Timeout, retry, rate limit, route, auth policy | Policy version, upstream target, path request statuses |
| **Load balancer** | Target groups, weights, health checks, draining | Healthy targets, real request distribution, capacity |
| **Service mesh** | Route splits, retry budgets, mTLS policies | Proxy config generation, per-route metrics, cert identity |
| **DNS** | Records, TTL, weighted routing | Regional resolver replies, propagation, client caches |
| **CDN/edge** | Cache policy, WAF, origin selection | POPs/regions, cache status, origin replies, WAF hits |
| **Firewall/network policy** | Inbound/outbound allow rules | Effective policies, handshakes, safe connection traces |

### 15.1. Uneven TTLs and Caching

DNS TTL only describes part of cache duration; client OSes, browsers, resolvers, proxies, or keep-alive connections can hold old state longer depending on real policy and behavior. CDNs and SDKs follow their own rules. Never use a single TTL value as a **guaranteed ETA for when all users receive a revert**.

### 15.2. Traffic Shifts Can Create False-Green SLIs

After changing routes, a broken backend may get almost no traffic, making its error rate fall. Yet users may still fail at DNS/edge. Check:
- Total client/ingress requests and per-backend volume.
- User-facing success SLIs.
- Traffic distribution across regions/tenants/targets.
- Synthetic probes from representative locations.
- Session and data consistency after regional shifts.

### 15.3. Limiting Concurrent Changes

If gateway reverts timeouts while apps restart and cloud updates DNS, isolating what restored service becomes impossible. The IC needs action sequencing, or at minimum a clear decision log covering mandatory parallel edits, expected signals, and risks.

## 16. Database Parameters and Data-Related Config

Reverting a database setting is uniquely sensitive because it affects **all shared clients** and sometimes forces restarts or failovers.

| Parameter | Scenario | Safety Check |
|---|---|---|
| **Connection cap** | Limit too low triggers connection refused/waits | Actual connections, client pools, DB headroom, restart feasibility |
| **Query/statement timeout** | Aborts valid queries or prolongs locks | Query duration distribution, transactions, locks, workload |
| **Isolation/transaction setting** | Concurrency semantics shift | Data invariants, deadlocks, phantom/lost updates per engine |
| **Replication/consistency** | Lag or stale reads climb | Replica state, read/write sources, RPO, and correctness |
| **Checkpoint/buffer/cache** | I/O pressure or evictions | Memory, disk, latency, and capacity risk |
| **Connection routing** | Reads/writes sent to wrong endpoint | Writer election/fencing, routing, transaction correctness |

Some parameters are **dynamic**, some require **restart**, and behavior varies by DB engine/managed service. Before reverting, check **effective values per instance and restart conditions**; never treat console values as proof of running state.

### 16.1. Pool Math Involves More Than One Number

Suppose each Pod allows max 40 connections, the service scales from 10 to 30 Pods, and the database accepts 500 connections. Potential peak demand:

\[
30 \times 40 = 1\,200\ \text{connections}.
\]

This number **does not prove 1,200 real connections exist**, since pools allocate dynamically, hold different max idle counts, and clients may underuse them. Yet it shows an old config safe at 10 Pods can break at 30 Pods. Before reverting DB connection caps or pools, observe **active/waiting connections, total clients, autoscaling, workload, and resource limits**.

### 16.2. Avoid Using Restarts as “Root-Cause Experiments”

Restarting a database mid-incident can cause downtime, failovers, transaction rollbacks, or workload replays. If genuinely needed per plan and authority, weigh backups, replication, disruption tolerance, active transactions, and verification plans. Never default to “we changed config, let’s restart just to be sure.”

## 17. Reverting Secrets, IAM, and Security Configuration

This category **must never follow a mechanical “return to old version” rule**.

### 17.1. Secret Revert Differs from Secret Rotation

If a new secret breaks connectivity, returning to the old secret is appropriate only when it **has not been revoked, was not compromised, remains externally accepted, and is permitted**. If old credentials are suspected compromised, reactivating them escalates security risk. Coordinate with Security Lead, system owners, and rotation policy.

### 17.2. IAM and Least Privilege

Suppose a new policy accidentally strips object-storage read rights, causing 403s. You can:
- Inspect effective identity and denied actions/resources.
- Restore **specific least-privilege permissions** per approved policy.
- Avoid reverting an entire legacy policy that granted overly broad admin access.
- Verify object reads succeed via service flows and audit that unintended access stays closed.

**Never paste tokens, keys, private certificates, or customer data into incident chat/postmortems.** Reference IDs, versions, rotation times, service identities, and error classes suffice in most cases.

### 17.3. WAF/Protective Rules

Disabling or reverting a WAF rule may restore legitimate customer traffic while reopening an exploited path. When suspecting false positives:
- Collect rule IDs, block rates, and false-positive evidence.
- Test narrower scopes or targeted exceptions for valid cohorts.
- Obtain security approval proportional to risk.
- Watch anomalous traffic, not just success SLIs.
- Plan durable policy tuning post-mitigation.

A reliability incident can simultaneously be a security incident; open the proper coordination track rather than assuming ops Incident Command holds full authority.

## 18. Clients, Offline SDKs, Batches, Workers, and Long-Lived Sessions

Some targets applying configuration **sit outside running server Pods**.

### 18.1. Mobile/Web Clients

- Clients may hold flag caches from prior app launches.
- Offline devices cannot receive new rules immediately.
- Older app builds may carry different default flags.
- Long connections or active sessions may stick to old flows.
- Client error telemetry may be sampled or delayed.

If backend reverts while clients still send payloads for the old branch, verify **contract/backward compatibility** and fallbacks. You cannot guarantee every device “updated config” after a fixed timer in all cases.

### 18.2. Workers and Scheduled Jobs

A job may:
- Load config at startup and run for hours.
- Hold a batch-wide config snapshot.
- Retry with old parameters even after APIs updated.
- Keep writing data under bad rules after UI/APIs look healthy.
- Be launched later by a scheduler or queue.

In your revert plan, identify **worker versions/configs**, in-flight states, checkpoints, DLQs, and side effects. Sometimes you must **drain to a safe point** or stop pulling new jobs before restarting workers; never kill all processes before verifying data correctness.

### 18.3. Long-Lived Data Flows and TTLs

Configuration may be selected at session start and pinned for the entire session, even if the control plane flips mid-way. Forcing a new rule mid-workflow can yield mixed business states. Define **session stickiness and change boundaries**: finish under the starting rule or migrate safely between states.

## 19. Post-Revert Effective-Scope Verification Matrix

Technical leads can use a table like this after execution:

| Target | Declared Scope | Effective Revision/Value | Verification Coverage | Business Signals | Status |
|---|---|---|---|---|---|
| Checkout API region A | 100% region A | Revision 43, timeout 4s | 20/20 Pods, current inventory included | Checkout SLI region A recovers, traffic normal | **Passed in scope** |
| Checkout API region B | 100% region B | 18 Pods rev43, 2 Pods env override 1s | 18/20 Pods | Per-instance SLIs still show timeouts | **Failed** |
| Payment workers | Worker fleet | Old config snapshot on 3 in-flight jobs | 37/40 workers; 3 tracked separately | Queue lag drops, pending remains | **Partial pass** |
| Mobile clients | Cohort M | Subset still caching revision 42 | Incomplete exposure telemetry | Support still sees reports | **Insufficient evidence** |
| Gateway / edge | Unchanged per plan | Current generation | Probed regions checked | Edge synthetics normal | **No evidence of fault source** |

This is a composite example. Fractions like 20/20 or 37/40 mean something only when **inventory is grounded**. If 5 nodes stop reporting telemetry, never say “100% of runtime received it” just because the remaining reporting nodes match.

### 19.1. Three Types of Scope

- **Declared scope:** what control-plane targeting specifies.
- **Loaded scope:** nodes/SDKs confirming receipt of the revision.
- **Effective scope:** live requests/jobs actually evaluated under the new value.

Instances can have **loaded the new revision while active requests finish under the old revision**. For long transactions, document this boundary and handling plan rather than saying “config effective everywhere” when merely loaded.

### 19.2. Pass/Fail Criteria

- **Passed:** runtime and user behavior in scope hold credible evidence with zero unhandled data risk.
- **Partial pass:** subset applied/healthy; remainder has an inventory, owner, and bounds.
- **Insufficient evidence:** telemetry or inventory missing; cannot assert success.
- **Failed:** revert did not take effect where needed or symptoms persist.
- **Blocked:** prior option fails safety gates or lacks required authority.

Clear grading helps the IC declare **mitigated/restored accurately by scope**, avoiding overstated progress.

## 20. Primary Case Study: Timeout Reverted Yet One Region Still Fails

**Hypothetical scenario:** checkout calls payment adapter through a gateway. Config service tracks timeouts by revision; a subset of Pods in region B holds an environment override. No tool currently displays per-instance effective values automatically.

### 20.1. Initial Facts

- Normally, payment success sits near 99.6% over the short triage window.
- At 09:07, checkout success drops in regions A/B, sharpest on transactions with high provider latency.
- Revision 42 lowered timeout from 4 seconds to 1 second in production.
- Region A uses remote config; region B mostly uses remote config except two Pods retaining an env var override from an old test.
- Mobile SDKs cache a retry-related feature flag.

### 20.2. Coordination Timeline

| Time (UTC+7) | Evidence / Events | Decision and Meaning |
|---|---|---|
| **08:58** | Revision 42 saved targeting production | Not guaranteed immediate runtime adoption |
| **09:01** | Region A loads rev42; region B rolls incrementally | Log runtime effective time |
| **09:07** | Checkout SLI drops; support gets reports | Triage impact, assess SEV |
| **09:12** | IC opens incident; Technical Lead and config owner join | Establish channels, single status source |
| **09:14** | Traces show timeouts right at 1 second | Mechanism-consistent hypothesis |
| **09:16** | Decide to revert timeout to 4 seconds if compatible | Check downstream capacity, retry/data risk |
| **09:17** | Config service saves revision 43 restoring rev41 values | Control-plane revert succeeds |
| **09:19** | Almost all region A Pods run rev43; SLI starts improving | Do not declare full-system restored |
| **09:22** | Region B retains two Pods with 1-second override; some jobs hold old snapshots | Check precedence and in-flight work |
| **09:25** | Config owner fixes overrides at source of truth; rolling reload per runbook | Supplemental emergency change with authority/stop conditions |
| **09:29** | Region B runtime revision and effective values verified | Keep monitoring SLIs and data invariants |
| **09:35** | New transactions recover; 28 client-timeout transactions need reconciliation | IC weighs scoped restored; assigns Data Owner |
| **10:00** | Teams verify remaining consequences and notify users | No blind replays of unknown transactions |
| **Afterward** | Postmortem on overrides, config telemetry, and guardrails | Systemic improvement without blame |

All timestamps, numbers, and revisions are hypothetical for training only.

### 20.3. Why Was the First Revert Insufficient?

**Control-plane revision 43 was right**, yet two region B Pods kept 1 second due to **environment override precedence**, while in-flight workers kept old snapshots. Watching only the config service “Success” page would have missed region B’s divergence.

### 20.4. Why Not Restart Everything Immediately?

A full restart can:
- Cut capacity mid-outage.
- Spike connections to providers/DB.
- Force job retries causing duplicate side effects.
- Fail to clear the override if the environment variable stays at 1 second.
- Contaminate evidence on the failure mechanism.

Instead, inspect effective sources, fix overrides at the proper source, and reload in controlled batches with before/after signals.

### 20.5. Grounded Conclusions

- **Evidence timeout config contributed:** effective 1-second value matches traces and failing cohort, improving post-revert.
- **Evidence propagation/overrides caused uneven recovery:** region B held stale effective values.
- **Cannot conclude all older transactions finished:** client timeouts may have succeeded at the provider.
- **Restored for new transactions** holds only once end-to-end checks, regional SLIs, and data checks pass, with pending items owned.

### 20.6. Action Items from the Case

| Contributing Condition | Improvement | Success Test |
|---|---|---|
| Per-Pod effective config invisible | Non-sensitive revision + value-hash telemetry by Pod/region | Drill locates divergent node within target time |
| Forgotten env overrides | Drift detection and precedence inventory | Alerts trigger on unapproved overrides |
| No timeout canarying | Config promotion gates using per-region checkout SLIs | Simulated 1s timeout auto-halts rollout |
| Worker snapshots hold old config | Handoffs/checkpoints and job config-version telemetry | Drill inspects in-flight jobs and backlog |
| Unclear client retry states | Idempotency and transaction reconciliation | Timeout tests cause zero double charges |
| Comms relied on global dashboard | Segmented SLI/support views by region/cohort | Tabletop avoids premature restored declarations |

## 21. Contrasting Case Study: Feature Flag Reverted for the Wrong Audience

**Hypothetical scenario:** product enabled “express-checkout” for an enterprise tenant plus 10% canary users. After checkout SLI degraded, on-call lowered rollout percentage from 10% to 0% and announced “flag disabled.”

Problem: **enterprise tenant allowlist rules outranked percentage rollout**. That tenant stayed on express checkout while canary users exited.

### 21.1. Proper Investigation Approach

1. Read the **full rule evaluation order**, not just percentages.
2. Check targeting by tenant, device/app version, and region.
3. Inspect exposure events or real effective evaluations per cohort.
4. Measure end-to-end SLIs for the affected tenant and control groups.
5. Check whether the feature wrote new-format orders/data.
6. If disabling the tenant rule too, verify authority and side effects first.
7. Log rule/revision names and effective time; check SDK TTL.
8. Never declare all users healthy while a priority tenant still fails.

### 21.2. When Not to Disable Globally

Some customers may hold records/states supported only by the new flow. Global flag-off could strand active sessions. Design proper fallbacks and verify schemas/data. You may prefer **narrowing scope** or letting active transactions finish while halting new ones; business owners and technical lead decide.

## 22. Additional Case Study: Policy Revert Weakens Security

**Hypothetical scenario:** a new IAM policy accidentally triggers 403s for a customer-record service. The prior policy granted broad read access across the entire bucket, whereas current security policy mandates least privilege. Someone proposes reverting the entire old policy to “restore fast.”

Analysis:
- Impact warrants triage; broken permissions are a plausible fault source.
- Reverting the old policy restores access yet **reopens out-of-policy broad permissions**.
- Security Lead must evaluate **minimum permissions needed** alongside platform owner.
- You can craft a narrow emergency policy adjustment for that specific service identity and resource, audited and time-boxed.
- Post-change, verify record reads work **with right permissions**, while confirming out-of-scope access stays blocked.
- If an old credential was revoked or suspected leaked, **never re-enable** for convenience.
- Postmortem checks why preflight permission tests and policy canaries missed false positives.

Lesson: **revert does not automatically equal safe**; for security and data, choose a recovery state fitting current standards rather than blindly reapplying a historical snapshot.

## 23. Post-Revert Verification Plan: From Runtime to User State

A strong plan walks sequential layers:

### 23.1. Layer A — Control Plane and Inventory

- Desired revision/value saved in the right source.
- Operator and timestamp audited.
- Entities in declared scope fully inventoried.
- Offline/unreported instances listed explicitly; not dropped from denominator.
- Controllers/pipelines/GitOps stopped reapplying the faulty state.

### 23.2. Layer B — Effective Value

- Every needed instance/process group received the revision.
- Final value after precedence/overrides confirmed.
- SDK/edge/worker caches passed propagation bounds or are mitigated.
- Pre-revert in-flight requests/jobs still running old snapshots classified.
- No uncontrolled concurrent changes mutating values again.

### 23.3. Layer C — Journeys and SLIs

- Synthetic end-to-end checks in representative regions/cohorts.
- Good/bad SLIs across affected segments.
- Total traffic volume healthy—no “false green” from dropped requests.
- Latency, 429/5xx, queue lag, and dependency saturation improve per predicted mechanism.
- Verify business accuracy beyond HTTP 200.

### 23.4. Layer D — Data and Side Effects

- Zero duplicate transactions, invalid state transitions, lost records, or purged queues.
- Pending/unknown transactions preserved for reconciliation.
- Tasks executed under faulty config inventoried with owners.
- If only part of impact cleared, update status as **mitigated/partially restored** instead of full close.

### 23.5. Layer E — Stability and Handoff

- Observed long enough across TTL, retries, batches, caches, and representative traffic.
- IC confirms restored status within clear scope.
- Comms receives evidence and remaining limitations.
- Root-cause work, data reconciliation, and runbook fixes have owners/deadlines.

### 23.6. Simpson’s Paradox and Aggregate Metrics

An aggregate SLI can rise simply because traffic shifted from a failing tenant to a healthy one. Avoid deception by:
- Comparing before/after cohorts under the **same eligible-request definition**.
- Checking sample sizes and traffic per segment.
- Flagging groups with **zero remaining traffic** instead of celebrating zero errors.
- Watching cohort mix changes over time.
- Cross-checking support reports or synthetic tests in suspect segments.

You need not establish complete statistical causation to declare mitigation. Yet **evidence of user scope and data accuracy** is mandatory for recovery decisions.

## 24. Roles and Authority in Incident Command

Config reverts are production changes that can touch many teams simultaneously. Separate **commander**, **technical proposer**, **executor**, **approving authority**, and **business-outcome verifier**.

| Role | Responsibility in Config Revert |
|---|---|
| **Incident Commander (IC)** | Prioritizes user protection, sets SEV, coordinates changes, checkpoints, and unified status |
| **Technical/Operations Lead** | Proposes revert or alternatives; assesses risk, expected signals, and stop/fallback conditions |
| **Configuration Owner** | Verifies source of truth, revisions, precedence, targeting, audits, and revert mechanics |
| **Release/Platform/GitOps Owner** | Manages controllers, reloads/restarts, IaC, drift, and runtime inventory |
| **Domain/Data Owner** | Checks business accuracy, pending transactions, retries/idempotency, and reconciliation |
| **Security/Change Authority** | Approves per policy for emergency, IAM, secret, WAF, or sensitive-data changes |
| **Scribe/Timeline Keeper** | Logs versions, scope, timestamps, actions, evidence, and open uncertainties |
| **Communications Lead** | Updates impact, verified scope, guidance, and next notice times |
| **Support/Customer Liaison** | Gathers customer reports, tenant scope, and backlog aftermath records |
| **Service Owner** | Confirms critical journeys, restored criteria, and post-incident improvement priority |

### 24.1. Sample RACI

| Activity | A — Accountable | R — Responsible | C — Consulted | I — Informed |
|---|---|---|---|---|
| Assess impact/SEV | IC per policy | On-call/IC | Service Owner, Support | Relevant teams |
| Propose timeout revert | Technical Lead | Config Owner | Platform/Data Owner | IC |
| Approve gated emergency change | Policy Change Authority | Designated approver | Security/Data Owner, IC | Scribe |
| Execute revert | Authority for change type | Config/Release Owner | Technical Lead | IC, Scribe |
| Verify effective scope | Technical Lead | Config/Platform Owner | Observability | IC, Comms |
| Declare restored | IC per process | Technical Lead supplies evidence | Service/Domain Owner | Support, Comms |
| Reconcile remaining transactions | Data/Business Owner | Payment Operations | Technical Lead | IC |

Small teams can combine roles, yet **the IC never implicitly holds authority to alter secrets, purge queues, or bypass data approvals**. Proposers must state clearly who may execute and who tracks aftermath.

### 24.2. Single Shared Action Log

To avoid collisions, every team records: change ID, change type, revision/key, scope, owner, authority, status (queued/running/applied/effective), expected signal, stop condition, and review time. If gateway swaps routes while apps revert timeouts, both teams see it to interpret effects and interactions.

## 25. Sample Decision Log and Applied-Scope Record

### 25.1. Adaptable YAML Sample

~~~yaml
# Descriptive example, not an ITSM schema or runnable config.
incident:
  id: INC-EXAMPLE-505
  severity: SEV2
  service: checkout
  commander: incident-commander
  impact_started_at: "2026-12-01T09:07:00+07:00"
  affected_journey: "payment confirmation"
  observed_scope: ["region-a", "region-b"]
  unknowns:
    - "Outcome of some client-timed-out payments"

config_revert:
  decision_id: DEC-07
  owner: checkout-config-owner
  proposed_at: "2026-12-01T09:16:00+07:00"
  source: managed-config-service
  changed_keys: ["payment.timeout_ms"]
  from_revision: 42
  restore_values_from_revision: 41
  resulting_revision: 43
  target:
    environments: ["production"]
    regions: ["region-a", "region-b"]
    services: ["checkout-api"]
  propagation: "SDK polling with runtime override checks"
  safety_checks:
    - "Old timeout remains safe for current downstream capacity"
    - "No security controls are widened"
    - "Retries do not create duplicate payment side effects"
  expected_evidence:
    - "Effective timeout is 4000 ms on targeted processes"
    - "Checkout success SLI improves in affected cohorts"
    - "Request volume has not silently dropped"
    - "No new invalid or duplicate payment states"
  stop_conditions:
    - "Increased downstream saturation"
    - "Unexpected data integrity issues"
    - "No reliable telemetry to verify recovery"
  fallback: "Reevaluate partial revert or provider-safe degraded mode"

verification:
  control_plane: revision_43_saved
  region_a:
    expected_instances: 20
    confirmed_instances: 20
    effective_timeout_ms: 4000
    journey: passed_within_observed_sample
    status: verified_in_scope
  region_b:
    expected_instances: 20
    confirmed_instances: 18
    outstanding:
      - "2 instances have environment overrides"
    journey: partially_degraded
    status: not_yet_verified
  data_follow_up:
    owner: payment-operations
    item: "reconcile client-timed-out payment attempts"
  next_review: "2026-12-01T09:30:00+07:00"
~~~

`region_a` status is **verified within region A**, not proof all production recovered. Region B still has failing instances; older transactions need reconciliation. The sample logs **coverage** (20 expected / 18 confirmed), not just pass percentage across Pods reporting telemetry.

### 25.2. Short Bridge Note

~~~text
CONFIG REVERT DECISION — 09:16 UTC+7

Impact:
  Payment success degraded in regions A and B since about 09:07.
Evidence:
  Timeout traces align with effective 1000 ms in affected cohort.
Hypothesis:
  Revision 42 contributes to early payment timeout.
Action:
  Restore payment.timeout_ms = 4000 via controlled revision 43.
  Do not revert unrelated security or retry keys.
Owners:
  IC coordinates; Config Owner executes; Data Owner checks outcomes.
Safety:
  Confirm provider capacity, pending payment attempts and retry policy.
Expected:
  Effective value 4000 ms at target runtime; checkout SLI recovers.
Stop if:
  Downstream saturation, invalid payment states or missing telemetry.
Verify:
  Runtime inventory, override/precedence, synthetic checkout, data.
Next:
  Evaluate after verified propagation, not merely console success.
~~~

Link to audits/dashboards rather than pasting tokens, PII, or secrets into chat. Never turn hypotheses into conclusions simply because a revert plan was approved.

## 26. Communicating Post-Revert Before Verification Finishes

### 26.1. Initial Internal Update

> **09:18 (UTC+7) — INC-EXAMPLE-505.** The team submitted a timeout revert; config service saved revision 43. We are verifying effective values across APIs, workers, and affected regions. No basis yet to declare the entire service restored. IC will update SLI and data results after the checkpoint.

This is far more accurate than “fully rolled back” when only control-plane confirmation exists.

### 26.2. Partial-Recovery Internal Update

> **09:24 (UTC+7).** Region A has adopted the reverted timeout per inventory and checkout SLI is improving. Region B still has a set of processes holding local overrides; Config Owner is remediating per runbook. Prior timed-out transactions are being reconciled separately by Payment Operations. Full-system recovery scope remains under verification.

This prevents support from advising region B users as if the outage is over.

### 26.3. Customer Update

> **09:25 (UTC+7) — Investigating.** We confirm some customers are experiencing errors completing payments. Engineering is executing safe recovery steps. Some transactions remain in an unclear status; please check status via support before resubmitting the same request. Next update at **09:40 (UTC+7)**.

Retry guidance must be confirmed by business owners against real behavior. Customers rarely need technical revision numbers if they do not inform their actions; communicate honestly on scope, progress, and impact.

### 26.4. Update When New Flows Are Restored

> **09:40 (UTC+7) — New payment functionality restored.** We verified payment journeys across confirmed cohorts and regions and continue observing stability. Unclear-outcome transactions from the disruption window remain under reconciliation and dedicated support.

Use such wording only with evidence; never claim “all transactions safe” before reconciliation finishes.

## 27. Runbook: Controlled Revert and Effective-Scope Verification

~~~text
RUNBOOK — Controlled configuration revert and effective-scope verification

PURPOSE
  Reduce incident impact safely by reverting a specific configuration.
  Verify control-plane status, effective runtime values and user outcome.

TRIGGERS
  - SLI / customer impact plausibly related to a recent config change
  - Authorized rollback candidate and reliable observed state exist

1. TRIAGE & COMMAND
   - Confirm affected journey, region/tenant, SEV and data risk.
   - Assign IC, Technical Lead, Config/Platform Owner, Scribe.
   - Bring Data/Security/Change Authority when necessary.
   - Pause unsafe promotion to limit blast radius where appropriate.

2. IDENTIFY SOURCES
   - Capture change ID, exact keys, old/new revisions and effective time.
   - Determine source of truth, file/env/CLI/SDK overrides and precedence.
   - Check GitOps/IaC controller, manual drift and concurrent changes.
   - Inventory all affected runtime objects and traffic cohorts.

3. SAFETY GATE
   - Verify old values still meet data/security constraints.
   - Check schema, retry, idempotency, capacity and dependencies.
   - Understand actual revert semantics and reload/restart implications.
   - Set scope, owner, authority, expected signal, stop and fallback.

4. EXECUTE
   - Revert target keys/rules, not unrelated controls.
   - Record request/saved/applied/loaded/effective timestamps.
   - Coordinate restarts and stateful jobs; preserve capacity and audit.
   - Keep one decision log across teams and automated change surfaces.

5. VERIFY EFFECTIVE SCOPE
   - Compare expected inventory with confirmed processes/clients.
   - Check revision and final values after targeting and overrides.
   - Evaluate TTL, polling, cache, restart and long-lived sessions.
   - List offline/unreported nodes and old-snapshot workers explicitly.
   - Do not claim 100% using only the instances reporting metrics.

6. VERIFY OUTCOMES
   - Check per-cohort SLI, request volume and end-to-end journey.
   - Compare client/ingress/synthetic signals where needed.
   - Check provider/DB saturation, queue/DLQ and data invariants.
   - Track unknown/pending transactions and side effects already sent.
   - Observe stability long enough for relevant TTL, retries and batches.

7. DECLARE & HAND OFF
   - IC declares mitigated/partially restored/restored by evidence.
   - Specify any unverified regions, users, flows or data risks.
   - Assign residual items, owner and next review; notify stakeholders.

8. PREVENT RECURRENCE
   - Keep unsafe config promotion blocked until guardrail validated.
   - Reconcile emergency change into source of truth; remove drift.
   - Postmortem without blame; improve config tests, audit and runbook.
   - Drill propagation, overrides, partial application and safe fallback.
~~~

The runbook is an operational framework, not production scripts. Admin endpoints can expose secrets, so design non-sensitive revision/value telemetry without logging credentials. Execute changes strictly per real policies and authority.

### 27.1. Stop Conditions

Evaluate stopping, reverting, or escalating if:
- Runtime receives values **outside intended scope**.
- Additional instances pick up wrong revisions or impact spreads.
- DB/provider saturation, bad writes, or duplicates climb.
- Broken telemetry eliminates verification visibility.
- Reconcilers continuously overwrite changes preventing convergence.
- Old values restore dangerous security policies.
- Any initial plan stop condition triggers.

Distinguish **unexpected outcomes** from **unverified new impact**; both warrant review before expanding changes.

## 28. Tabletop: Conflicting Configuration Sources

### 28.1. Seven Drill Turns

**Turn 1 — Checkout SLI degrades after timeout edit.** Learners separate impact, effective time, and hypotheses without blaming the config editor.

**Turn 2 — Revert sent successfully.** Config service records revision 43, yet runtime data is missing. Learners demand loaded/effective scope instead of declaring restored.

**Turn 3 — Override.** Two Pods still use 1-second timeout from env. Learners trace precedence, target source to fix, and decide whether rolling restart is needed.

**Turn 4 — Targeting.** Setting percentage rollout to 0 still exposes the allowlisted tenant. Learners check rule evaluation/exposure.

**Turn 5 — Long-running jobs.** API recovers yet payment queue lag climbs. Learners ask about checkpoints, retries, config snapshots, and side effects.

**Turn 6 — Security.** Old policy holds overly broad permissions; Security Lead blocks full revert. Learners choose a least-privilege solution.

**Turn 7 — Global metric green, one region loses traffic.** Learners check client/ingress/synthetics alongside per-region SLIs and hand off pending transactions.

### 28.2. Evaluation Criteria

| Capability | Passing Evidence |
|---|---|
| **Triage** | Describes impact/SEV without premature causal claims |
| **Source/precedence** | Identifies source of truth and winning override |
| **Revision** | Separates saved, loaded, effective, and user outcome |
| **Targeting** | Pinpoints tenants, cohorts, and rule evaluation order |
| **Safety** | Refuses reverting to weak security or corrupting data |
| **Command** | Clear roles, authority, decision log, and checkpoints |
| **Coverage** | Compares expected vs. confirmed inventory including silent nodes |
| **Recovery** | Checks SLIs, traffic, end-to-end, queues, and data |
| **Communication** | Accurate partial statuses and update schedules |
| **Learning** | Improvements include verification tests, owners, and deadlines |

Start in tabletops or isolated environments. Live production drills require explicit scope, authority, stop conditions, and risk review.

## 29. Applied Exercises with Solutions

### Exercise A — Console Success

Remote config reverts timeout from 1 to 4 seconds. Console shows success, yet 10/50 Pods still fail.

**Question:** What to check next?

**Guidance:** Runtime revision/effective value, inventory, env/CLI overrides, reloads/restarts, traffic distribution, and per-instance SLIs. Never assume “recovered” or “revert totally failed.”

### Exercise B — Higher Revision Number After Revert

Restoring values from revision 18 creates revision 22.

**Question:** Was the operation wrong?

**Guidance:** Not necessarily. Systems often write a new revision containing old values to preserve audits. Inspect keys/values, targeting, and effective state.

### Exercise C — Reverting an Entire Policy

A new revision changed timeouts and tightened WAF rules blocking malicious traffic. The timeout broke checkout; the team proposes reverting the whole revision.

**Question:** What is the risk?

**Guidance:** Could reopen security exposure. Evaluate reverting only the timeout key with Security Lead while keeping verified WAF protections intact.

### Exercise D — Allowlist Targeting

A flag enables for tenant T via allowlist plus 15% via percentage rollout. On-call sets rollout percentage = 0.

**Question:** Does T stop receiving the flag?

**Guidance:** Not if allowlist outranks percentage and still evaluates true for T. Inspect rule evaluation order and actual exposure.

### Exercise E — Environment Override

Files and remote config set `retry = 2`, yet processes receive env `retry = 5`, where env holds highest precedence.

**Question:** What is the effective value?

**Guidance:** 5 under those rules. Fix the override at its source and reload/restart if needed; reverting remote config alone will not solve it.

### Exercise F — ConfigMap and Processes

A ConfigMap updated, yet Pods consume keys as environment variables at startup.

**Question:** Do processes pick up the new value automatically?

**Guidance:** Usually not; requires a controlled rollout/restart or designed reload mechanism. Assess capacity and in-flight jobs.

### Exercise G — SDK Caches and Offline Devices

SDK polls every minute, yet mobile apps stay offline for hours.

**Question:** Can you promise 100% of clients updated after one minute?

**Guidance:** No. Connectivity, caches, app lifecycles, and offline state skew effective scope. Measure exposure and design safe fallbacks.

### Exercise H — Connection Pools

Pool max is 40/Pod, 30 Pods, DB max connections 500.

**Question:** What is known and what is unknown?

**Guidance:** Theoretical peak is 1,200 connections, exceeding DB cap; unknown whether all are open. Check active/waiting connections, pool behavior, autoscalers, and real load.

### Exercise I — Clean Metrics from Lost Traffic

After route revert, backend 5xx drops to 0 while request volume drops to 5%, and synthetic logins still fail.

**Question:** Is it restored?

**Guidance:** Insufficient evidence. Inspect clients, DNS/edge, ingress, regional traffic, and end-to-end journeys.

### Exercise J — Timeouts and Payment Retries

200 client transactions timed out; the provider may have processed them. After reverting timeout, someone proposes replaying all of them.

**Question:** Is that safe?

**Guidance:** No. Reconcile via business transaction/idempotency keys and authoritative state sources. Reverting config does not undo external side effects.

### Exercise K — Old Secret Revoked

A new rotation broke the app, yet old credentials are suspected leaked.

**Question:** Re-enable the old credentials?

**Guidance:** Never automatically. Security Lead must restore auth without reactivating risky credentials, obeying least privilege.

### Exercise L — GitOps Overwrites Hotfix

On-call manually edits timeout in runtime; the controller reapplies the bad Git value.

**Question:** What was missed?

**Guidance:** Synchronizing source of truth/desired state and reconciler. Use GitOps emergency workflows or controlled pausing, then verify convergence.

### Exercise M — Region Missing Telemetry

Region A’s Pods all report effective revision; region B lacks telemetry. Console states all production updated.

**Question:** Sufficient to conclude 100% effective?

**Guidance:** No. Verify region B inventory and independent signals; mark insufficient evidence instead of dropping silent nodes from the denominator.

### Exercise N — Killing Workers to Force Reload

Workers run long batches holding old config snapshots. The IC proposes killing all workers.

**Question:** What risks need checking?

**Guidance:** In-flight tasks, checkpoints, acks/retries, idempotency, side effects, and backlog. Choose controlled drain/safe stop/restart with worker/data owners.

### Exercise O — Old Config Unfit for New Load

Pool 20/Pod worked with 10 Pods; now there are 50 Pods and higher volume. New config 50/Pod overloaded the DB.

**Question:** Is returning to 20/Pod always right?

**Guidance:** No. Old values may ease connection pressure yet spike queuing. Assess DB cap, active/waiting counts, traffic, latency, and cohort SLIs.

### Exercise P — Reverting 3 Keys at Once

One revision altered timeout, retries, and cache TTL, yet error signs point mainly to timeouts.

**Question:** Revert everything or one key?

**Guidance:** Check inter-key dependencies. Scoped revert is safer if independent; if retry/timeout must move together to avoid storms, revert that pair. Avoid touching unrelated cache TTL without analysis.

## 30. Blameless Postmortems and Improving Revertability

A report stating only “on-call forgot to restart Pods” overlooks **invisible effective config, unclear precedence, weak cohort guardrails, and thin runbooks**.

### 30.1. Learning Questions

- Why did a broad config change lack canarying and auto-stop on bad SLIs?
- Could requested/saved/effective times be tied to impact start?
- Were source of truth, local overrides, and controller drift clear?
- Did runtime telemetry show coverage and versions without exposing secrets?
- Were configs changed by coupled key groups or haphazard revisions?
- Were old values re-checked against current load, schemas, IAM, and providers?
- Were worker/client SDK caches documented in runbooks?
- Was emergency approval authoritative and fast enough?
- Were pending transactions and side effects fully reconciled?
- Is there a test proving revert works better next time?

### 30.2. Verifiable Action Items

| Gap | Action | Role-Based Owner | Verification |
|---|---|---|---|
| Effective value invisible | Instrument non-sensitive revision/hash per Pod/region | Platform/Service Owner | Drill locates config-skewed node |
| Forgotten overrides | Drift detection and precedence inventory | Config Platform | Test override triggers alert |
| Global SLI hides failing cohort | Segmented SLIs and synthetic probes | Observability/SRE | Bad canary caught before promotion |
| Config rollout lacked gates | Canary + stop condition on checkout SLI | Release/Service Owner | Bad timeout auto-halts rollout |
| GitOps overwrites emergency edits | Desired/runtime reconciliation workflow and audit | Platform Owner | Revert drill avoids reapplying bad config |
| Workers hold snapshots | Config-version telemetry and safe checkpoints | Worker/Data Owner | Drill neither drops nor duplicates jobs |
| Confusing flag targeting | Test rules across tenant/cohort/precedence | Feature Flag Owner | Allowlist + percentage test passes |
| Overly broad legacy policy | Emergency least-privilege path | Security | Permission recovery stays within scope |
| Unclear pending transactions | Reconciliation and idempotency runbook | Payment Operations | Timeout test creates zero double charges |
| Unmeasured propagation | Track time-to-effective and inventory coverage | Config Platform | Drill quantifies lag and unknowns |

Every action item needs an owner, priority, deadline, and verification test; closing a ticket does not prove effectiveness. Blameless means examining **tooling, procedural, and contextual conditions** enabling errors, without erasing operational records or accountability for improvements.

## 31. Quick Bridge Reference Table

| What You Just Heard | What to Ask Next |
|---|---|
| “Already reverted.” | Which key/revision? Saved, loaded, or effective? |
| “Console Success.” | Which runtimes actually received it; is inventory complete? |
| “Applied 100%.” | 100% of what; are any nodes silent? |
| “Flag off.” | Do allowlists/targeting/caches still return true for anyone? |
| “Region A is healthy.” | What about B, workers, clients, and special tenants? |
| “Restarted everything.” | What about capacity, in-flight jobs, and stop conditions? |
| “Old value used to work.” | Do load, schema, providers, and policies still fit? |
| “Config revert doesn’t change data.” | Did retries, business rules, or side effects shift? |
| “Error rate is zero.” | Are traffic/samples and client/ingress paths healthy? |
| “Revert fixed it so it caused it.” | Could concurrent changes, providers, or cohorts confound it? |
| “IC said reuse the old secret.” | Is the old credential valid, safe, and permitted? |
| “Restored.” | Are journeys, segments, data, and backlogs verified? |

## 32. End-of-Lesson Checklist: Revert Right and Verify the Right Scope

- [ ] **Impact:** Journeys, SEV, scope, timing, and data risk logged?
- [ ] **Roles:** IC, technical lead, config/platform owners, and data/security authorities clear?
- [ ] **Sources:** Config tracked across Git, files, env, config service, IaC, flags, and console?
- [ ] **Precedence:** Winning source known? Fallback when source fails known?
- [ ] **Revision:** Exact prior/current revisions and keys to revert identified?
- [ ] **Scope:** Regions, tenants, cohorts, client versions, instances, and workers mapped?
- [ ] **Mechanism:** Plausible technical path beyond mere time correlation?
- [ ] **Safety:** Old values safe for data, load, providers, IAM/WAF/secrets, and retries?
- [ ] **Authority:** Operator, audit, expected signals, and stop/fallback clear?
- [ ] **Blast radius:** Can promotion be halted while protecting the failing cohort?
- [ ] **Propagation:** Accounted for push/poll, cache/TTL, restarts, offline clients, long jobs?
- [ ] **Desired/actual:** Checked GitOps/IaC/controllers, drift, and manual overrides?
- [ ] **Coverage:** Expected vs. confirmed inventory complete, including silent nodes?
- [ ] **Effective:** Actual values on processes/SDKs/routes confirmed?
- [ ] **Outcome:** SLIs, traffic, end-to-end, and business invariants met?
- [ ] **Residual:** Queues, pending transactions, and caches/sessions owned?
- [ ] **Stability:** Observed across TTL/retries/batches and representative traffic?
- [ ] **Communication:** Facts, hypotheses, partial status, and next update time clear?
- [ ] **Resume:** Faulty config blocked from re-shipping until guardrails exist?
- [ ] **Learning:** Postmortem, config tests, runbooks, and drills have test-backed actions?

Five core questions to avoid equating “clicked revert” with “recovered”:

> **Which value or rule was reverted, and who is actually using it?**  
> **Is the revision merely saved, or effective across required cohorts, instances, and tasks?**  
> **Is the old configuration still safe for current data, load, dependencies, and security policy?**  
> **What user and data evidence shows impact decreased?**  
> **Which scope remains unverified, who owns it, and what will we improve next time?**

**Reverting configuration is a conditional mitigation; verifying effective scope tells you how far users are actually protected.** When teams master source of truth, override precedence, runtime revisions, targeting, propagation, and lingering data, Incident Command can declare recovery accurately. Evidence-based runbooks, cohort guardrails, and partial-convergence drills make future reverts both faster and safer.
