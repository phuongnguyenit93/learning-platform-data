# Shifting Off a Canary or Narrowing the Experimental User Cohort

A payment service is rolling out a new version to production via a 5% canary. At 09:14, the incomplete transaction rate in the cohort receiving the new version rises to 9%, while the control group sits near 0.4%. The release controller stopped ramping weight up to 20%. The coordinator asks: **“We already paused, so why are customers still failing?”**

Because **pausing promotion** only prevents expanding exposure. Sessions, connections, requests, and tasks already inside the canary can still execute. To actually reduce harm, you may need to **shift new traffic back to the stable version, narrow the cohort eligible for the feature, drain sessions or workers safely, and handle already-created data**. Yet shifting everything back to the old version is not automatically safe either: the stable version may lack capacity, fail to understand data written by the canary, or route switching may drop sessions and cause duplicate transactions.

The lesson **“Shifting Off a Canary or Narrowing the Experimental User Cohort”** belongs to the **Change Response** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It presents how to bound blast radius from an incident-causing rollout, coordinate Incident Command, classify impact, mitigate, verify user-facing recovery, communicate, run blameless postmortems, improve runbooks, and conduct response drills.

> **Principle:** When canary signals breach guardrails, prioritize **stopping exposure growth and reducing user impact safely**. Separate three jobs: hold the rollout from expanding, shift eligible requests off the canary, and verify in-flight flows and side effects are handled properly.

All service names, timestamps, figures, queries, and plans in this lesson are **illustrative examples**. They are not production operational directives for any specific platform; all routing, config, data, or user-session actions must follow real authority, policies, and runbooks.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **pause rollout, stop promotion, reduce weight, shift traffic, disable/retarget feature flag, drain, rollback**, and **abort**.
2. Identify **who actually receives the canary** across routing, cohorts, sessions, feature flags, background jobs, and client-side assignment.
3. Decide when to **halt growth**, **narrow**, **pull all new traffic off**, or **hold an existing cohort until a safe checkpoint** based on user impact and data risk.
4. Estimate traffic weights, stable-version capacity, dependency load, retries, and backlogs when shifting traffic.
5. Analyze state/session/cache/event/schema compatibility before requesting a full shift back to the old version.
6. Establish guardrails using version/cohort SLIs, denominators, traffic, data signals, and stop conditions.
7. Execute controls with audit, owner, timestamp, expected signals, and fallback under Incident Command.
8. Verify **actual** shifts at gateways/SDKs/instances and user impact rather than trusting the control plane alone.
9. Communicate partial mitigation status accurately, hand off remaining aftermath, and design drills/postmortems to exit canaries faster next time.

## 2. Action Dictionary: What Does “Exiting a Canary” Mean?

| Action | Direct Effect | What It Does Not Automatically Guarantee |
|---|---|---|
| **Pause rollout** | Halts advancing to the next promotion step | Current 5% traffic may still hit the canary |
| **Stop promotion** | Prevents promoting the artifact to the next region/cohort/stage | Canary Pods/instances already serving remain active |
| **Reduce traffic weight** | Lowers new requests routed to the canary backend per rule | Sticky sessions, existing connections, or background jobs stop automatically |
| **Shift new traffic off canary** | Routes new requests to the stable pool or a safe path | Target pool has capacity and reads canary data properly |
| **Retarget feature flag** | Narrows the group allowed to execute the canary feature | Allowlist rules or SDK caches stop serving it |
| **Disable feature flag** | Turns off feature branch per system mechanism | Prior side effects, orders, and sessions are reversed |
| **Drain canary** | Stops assigning new work, letting in-flight work finish or hand off safely | Every session has a safe handoff with zero timeouts |
| **Rollback artifact** | Redeploys/reselects old binary or image | Schemas, data, events, and clients are all compatible |
| **Abort deployment** | Attempts to stop the running workflow per tool semantics | Partially applied changes restore atomically |
| **Degraded/read-only mode** | Isolates risky write paths while keeping essential service | Users suffer no feature limitations |

Actions can be combined; **there is no one-to-one mapping between a UI button and user outcomes**. In some systems, stopping a rollout blocks only CI/CD while the service mesh or load balancer keeps routing to the canary. In others, toggling one flag suffices to cut off a faulty branch without changing Pods.

### 2.1. Stopping Expansion Does Not Mean Draining All Traffic

Suppose the canary takes 5% of requests. After pausing, that 5% keeps failing. If safety allows, traffic weight can drop to 0% for **new requests**, yet in-flight requests, sticky client sessions, or queue workers holding tasks must still be managed separately.

### 2.2. Pulling Traffic Does Not Necessarily Require Rolling Back the Binary

You can keep canary Pods up temporarily for investigation and evidence without routing new user traffic to them. That differs from redeploying the old version onto those Pods, deleting Pods, or reverting the entire release. **Do not destroy evidence or stateful resources by reflex**, especially when written data needs analysis.

### 2.3. Narrowing an Experiment Differs from Exiting a Canary

- **Narrowing:** cutting from 10% to 1% of a chosen group, or keeping only non-customer test traffic if needed and permitted.
- **Full customer exit:** setting routing weight to 0 for production users, or setting a verified fail-closed flag.
- **Holding an isolated canary:** serving synthetic/internal tests in a controlled environment or cohort—never interpreted as leaving real customers on failing paths for research.

When serious data risk exists, intentionally keeping an exposed cohort failing for a control comparison is usually **inappropriate**. The primary goal is reducing harm, not optimizing experiment quality mid-incident.

## 3. Traffic Flow Picture and Three Control Planes

~~~mermaid
flowchart TD
    U["Users / API clients"] --> E["Ingress / Gateway / Service Mesh"]
    E -->|Stable traffic| S["Stable pool: version A"]
    E -->|Canary traffic| C["Canary pool: version B"]
    U --> F["Flag evaluation / targeting"]
    F --> C
    S --> D["Data / Cache / Message Bus"]
    C --> D
    C --> W["Background jobs / Events"]
    W --> D
    P["CI/CD rollout controller"] -. "promote / pause" .-> C
    R["Routing control plane"] -. "weights / rules" .-> E
    G["Feature control plane"] -. "rules / revisions" .-> F
    O["SLI / traces / user journeys / business invariants"] -. "Observe" .-> U
    O -. "Observe" .-> S
    O -. "Observe" .-> C
~~~

In practice, three planes mutate differently:

1. **Release plane:** controls which artifacts deploy, replica counts, canary promotion, and image rollback.
2. **Traffic/assignment plane:** decides which requests or users hit stable vs. canary via weights, headers, cookies, consistent hashing, gateway/mesh, or feature flags.
3. **Data/state plane:** where requests, sessions, messages, and transactions persist; usually shared by stable and canary and does not auto-revert on route changes.

Never use a **rollout paused** notice as proof of **routing weight 0**, and even less as proof of **data safety**.

### 3.1. Labels Vary by Platform

A “canary” may be a Pod deployment, new region, image digest, feature flag, API version, service mesh subset, dark launch, mobile cohort, or cloud function alias. Exit mechanics differ. Before acting, identify the **actual exposure decision path**; never copy instructions from another platform blindly.

## 4. Reasons to Constrain a Canary Mid-Incident

| Signal Group | Example | Initial Response Direction |
|---|---|---|
| **Cohort SLI failure** | Error rate or checkout failures in B clearly exceed A | Pause promotion; check feasibility of routing off B |
| **Data risk** | B writes bad balances, order states, or duplicate webhooks | Protect write paths immediately; engage Data Owner; keep no test users |
| **Abnormal dependency load** | Retries from B saturate payment provider or DB | Halt expansion, safely load-shed, shift traffic if A can handle it |
| **Untrustworthy canary metrics** | Missing metrics, wrong version labels, zero denominator | Hold promotion, collect alternative evidence, never declare pass |
| **Errors isolated to region/tenant** | Only region A or tenant T on B sees timeouts | Isolate route/flag, inspect user journeys per group |
| **Silent business regression** | HTTP 200 yet fees miscalculated | Throttle/close risky flow and reconcile; do not rely on HTTP SLI |
| **Concurrent change amplifies risk** | Provider degrades while canary raises retries | Stop rollout; consider load-cutting or policy revert actions |
| **Insufficient standby capacity** | Stable pool not ready to absorb added load | Safely bound harm; verified scale/warm-up before shifting |
| **Environment shifted past assumptions** | A cannot read events/schema written by B | Do not blindly shift/roll back; consider compatibility bridge/degrade |

You do not need complete root cause to **stop a promotion that may spread errors**. Yet before actions that could corrupt data or overload stable regions, pass the matching safety gate.

### 4.1. Impact on a Small Segment Can Still Be Severe

A canary at only 1% of users does not mean minor consequences: that 1% could include enterprise customers, large payments, or mandatory flows. SEV reflects **impact severity and risk**, never rollout percentage alone.

## 5. Confirming Whether the Canary Caused Errors or Merely Coincided

A recent rollout near an incident is an **investigation candidate**. Maintain three log categories:

- **Fact:** “Requests tagged version B in region A show higher failure rate over window X, denominator Y.”
- **Hypothesis:** “B changed retry policy, overloading the provider and increasing timeouts.”
- **Unknown:** “Do cohorts A and B carry identical transaction/load mix? Are version labels applied accurately to every request?”

### 5.1. High-Weight Correlation Clues

1. **Time alignment:** when B actually received traffic precedes errors, accounting for telemetry, cache, and batch lag.
2. **Exposure alignment:** failing users actually traversed B/flag, not merely the same region.
3. **Mechanistic plausibility:** traces, code/config diffs, and dependency states explain the errors.
4. **Differential evidence:** stable A and canary B diverge in comparable cohorts.
5. **Intervention evidence:** after constraining B, expected signals improve with sufficient traffic and minimal confounding interventions.
6. **Alternative explanations:** providers, DBs, routing, traffic mix, and clocks can affect both cohorts.

Do not wait for complete causal proof if you can safely halt promotion or disable a harmful branch. Yet never turn “canary then failure” into blame on the deployer.

### 5.2. Stable Is Not a Pure Control Group

Stable and canary can differ in region, tenant type, cookie affinity, client version, cache warmth, traffic volume, or order size. **Error rates cannot be compared raw** if group B carries harder transactions. You may need to segment by journey, region, device, customer tier, and aligned time windows.

## 6. Measuring Canary SLIs Without Letting Numbers Mislead

An appropriate signal ties to **eligible user journeys**, not merely HTTP 200 responses.

| Metric | Triage Value | Misinterpretation Risk |
|---|---|---|
| **Business success rate** | Eligible orders/checkouts succeeding with accurate state | One retried transaction may count multiple times |
| **HTTP 5xx/429** | Spots infrastructure/rate-limit errors | HTTP 200 can mask business errors |
| **Latency p95/p99** | Spots tail slowness in new version | Small samples and differing histogram buckets skew comparisons |
| **Request/eligible count** | Shows sample size and routing effectiveness | Zero traffic is not 100% success |
| **Error rate by version/region/tenant** | Pinpoints affected cohort | Missing labels or cardinality caps cause gaps |
| **Dependency saturation** | Separates B failing directly from B overloading downstream | Providers can also degrade independently |
| **Invalid states/duplicates** | Catches data damage invisible in HTTP | Requires correctness source and reconciliation |
| **Queue lag, DLQ, retry volume** | Catches async failures after routing stops | Avoid counting one message as multiple independent events |
| **Client/synthetic checks** | Catches pre-gateway failures or dropped requests | Synthetics may not cover every journey |

### 6.1. Why Denominators Matter

Example over 5 minutes: B processes 400 eligible transactions with 36 errors: B error rate = 36/400 = **9%**. A processes 7,600 transactions with 30 errors: A error rate = 30/7,600 ≈ **0.395%**. That contrast is notable, yet still check segments, “transaction” definitions, retries, and telemetry freshness.

If post-shift B receives only 2 transactions and both succeed, a 100% success rate on 2 samples **does not prove B is fixed**. When B gets 0 requests, display **no sample**, never auto-fill 100%.

### 6.2. Canary Errors Are Not Total Incident Impact

B’s error count can drop to 0 because traffic moved off B. Measure **total user good events**, errors in A, overall system traffic, and client/support channels. An accurate summary reads: **“Stopped new exposure to B and user flows recovered/or not in segments X/Y”**, not “B has no more bugs.”

### 6.3. Should SLO/Error Budget Drive the Decision?

SLOs and error budgets guide long-term reliability and release policy. Yet a canary corrupting data in 20 transactions can still require immediate halt even with ample 30-day error budget. Conversely, a low 30-day SLO from a past incident **does not prove** today’s canary is failing. Decide on **current impact, risk, and cohort guardrails**.

## 7. Identifying Cohorts and Actual Canary Assignment

Canaries are selected in many ways:

| Mechanism | Assignment Unit | Common Misunderstanding |
|---|---|---|
| **Weighted random routing** | Request or connection | 5% weight does not guarantee 5% of users |
| **Sticky cookie/session** | Session or user | Users already on B may stay on B after weight=0 |
| **Consistent hashing** | User ID, tenant ID, or key | Changing weights/nodes can shift keys unevenly |
| **Header-based routing** | Requests with header or client version | Clients keep sending canary headers despite global weight=0 |
| **Tenant allowlist** | Designated tenants | Tenant traffic share can vastly exceed tenant count share |
| **Feature-flag percentage** | Bucket by hashed identity, sometimes unauthenticated | 10% users != 10% requests; rule precedence differs |
| **Regional canary** | Whole region/zone/cluster | Load profile and dependencies may differ from stable |
| **Mobile app release** | Updating devices/users | Cannot force-roll back client binaries across devices immediately |
| **Async worker canary** | Consumer shard, job queue, task assignment | Changing HTTP routes does not stop running workers |

### 7.1. One User Can Hit Both B and A

With per-request routing, the same user may:
- Log in via A.
- Start checkout via B.
- View results via A.

If A cannot read state written by B, shifting off B can **increase errors post-shift**. You may need affinity until transaction completion, a compatibility path, or pausing new writes to prevent data corruption.

### 7.2. Count Users, Requests, and Transactions Separately

Suppose the canary holds **5% of users** who transact three times as often as others. If 5% of users drive 15% of transactions, impact hits far more than “5%.” Moreover, retries inflate request counts during failures, adding bias. State clearly **which denominator is used**.

### 7.3. Narrowing an Experiment Is Not Randomly Rotating Victims Mid-Incident

If conditions justify keeping validation active, pick a clearly defined cohort with proper consent/authority and telemetry. Never shuffle bugs from group to group to “even things out.” For safety/data bugs, **do not keep customer experiments running** just for extra samples.

## 8. Deciding: Pause, Reduce, Route-Off, or Rollback?

A useful sequence of questions:

1. **Is B still actively promoting?** If yes and safe, stop expansion immediately per runbook.
2. **Are already-exposed users still failing?** If yes, pausing is insufficient; adjust exposure/mitigation.
3. **Is shifting new requests back to A safe for current data and contracts?** If unknown, engage Data Owner and verify.
4. **Does A have capacity to absorb B’s load?** Assess capacity and dependencies.
5. **Are sessions/jobs unable to switch immediately?** Set safe drain/checkpoints and degraded policies.
6. **Can just the faulty feature toggle off instead of shifting all traffic?** If safe, consider scoped flag-off.
7. **If the shift fails, what next?** Stop rules, fallbacks, observation.
8. **Who decides and verifies?** IC coordinates, authorized owner acts, data verifier confirms.

### 8.1. Scenarios Favoring Fast Route-Off

- B causes clear 5xx/latency, A has capacity, zero schema/data/event change, and route-off is drilled.
- B hammers a provider via a retry bug; cutting traffic to B protects shared dependencies and other flows.
- Canary is a secondary feature with a tested kill switch and zero irreversible data side effects.

### 8.2. When You Must Not Blindly Shift

- A cannot interpret data written by B.
- B created sessions/transactions that cannot continue on A.
- A or target region lacks capacity.
- Risk of dual writers, split-brain, or cross-region replication lag.
- Routing shift could degrade a currently healthy region.
- Active migration/backfill with incompatible read/write paths.
- Zero telemetry to verify outcomes while data risk is high.

In these cases, use **safe flag-off, read-only, load shedding, compatibility patches, or drain to checkpoint**; waiting for full root cause is not the only option.

## 9. Simple Traffic-Weight Math and Inference Limits

Suppose 20,000 requests/min hit a gateway configured for 5% to B and 95% to A. Under uniform per-request balancing and steady load:

\[
R_B = 20\,000 \times 0.05 = 1\,000\ \text{requests/min}
\]

\[
R_A = 20\,000 \times 0.95 = 19\,000\ \text{requests/min}
\]

When B weight drops to 0, theoretically A absorbs 1,000 extra requests/min, climbing from 19,000 to 20,000 (**roughly +5.26% over A’s prior load**).

Reality can diverge due to:
- Session affinity and long-lived connections.
- Request retries/redirects and upstream caches.
- B handling requests slower and queuing backlog.
- Routers pinning by connection, user, or shard rather than request.
- Cyclical traffic; A and B having unequal capacity.
- Downstream connection, rate, or quota caps.
- Requests failing at ingress before reaching either A or B.

**Weight is control intent**, not exact exposed request count.

### 9.1. Example: A 2% Canary Still Overloads the DB

If each request to B makes 4 DB calls due to retries while A makes 1, 2% traffic to B drives a disproportionate DB share. At 10,000 transactions/min:

\[
Q_{\text{DB}} \approx 9\,800 \times 1 + 200 \times 4 = 10\,600\ \text{DB calls/min}.
\]

Without B’s retries, baseline is 10,000 calls/min. A mere 2% canary increases **total DB calls by 6%** here. Near saturation, that jump triggers nonlinear collapse. Never deduce exact call counts from weights without traces/metrics.

### 9.2. Pre-Shift Capacity Table

| Component | Must Verify | If Unmet |
|---|---|---|
| **Stable pool A** | Current RPS, headroom, CPU/memory/threads/pods, warm-up | Controlled scale/warm-up or load shedding |
| **Gateway/mesh** | Weight/generation, healthy targets, drain, connection limits | Never shift 100% in an untested jump |
| **Database** | Active/waiting connections, IOPS, queries, replica lag | Cap concurrency/traffic; prioritize core flows |
| **External provider** | Quota/rate, latency, retry budgets | Load shed, backoff, contractual fallbacks |
| **Queue/workers** | Consumer lag, in-flight tasks, DLQ, and formats | Drain/checkpoint/adapter before moving jobs |
| **Target region** | Routing, session locality, RPO/replication, writer fencing | Do not shift writes without consistency |
| **Telemetry** | Samples, traffic, and SLIs by version/tenant/region | Keep bounds and restore visibility before expanding |

A well-vetted route-off carries a **load-shift forecast** and **stop condition** if A or dependencies degrade.

## 10. Sticky Sessions, Long-Lived Connections, and Safe Draining

Setting B’s weight to 0 typically affects only **new target selection**. These flows can stick to B:

- Long-lived TCP/gRPC/WebSocket connections.
- Backend-pinned HTTP keep-alive connections.
- Session cookies pinned to B.
- Long requests, uploads/downloads, streaming responses.
- Mid-flight multi-step transactions.
- In-flight background jobs/workers already holding tasks.
- Client SDKs caching flag assignments.

### 10.1. Three States to Distinguish

- **No new assignments:** zero new requests/sessions/jobs routed to B.
- **Draining:** letting already-assigned work finish or transition under safe rules.
- **Quiescent:** zero remaining active work on B within verified scope.

If B receives no new requests yet holds 17 WebSocket sessions, never claim “0 users remain on B.” Measure connections and application-level work, not just request counters.

### 10.2. Draining Principles

1. Stop creating new assignments.
2. Count in-flight requests, sessions, and jobs by version—not just Pod counts.
3. Choose drain timeouts matching service contracts and harm risk.
4. For idempotent requests, retry per policy.
5. For transactions with side effects, **never blindly retry** without knowing commit state.
6. If draining stalls, authorized owners evaluate stop/compensate/fallback.
7. Once B takes zero new work, keep inspecting data and downstream systems.

### 10.3. Session Affinity and Backend Compatibility

If A cannot read B’s sessions, breaking affinity to force users to A can log users out, wipe carts, or mishandle payments. You may need:
- Compatible session decoders.
- Brief, controlled sticky sessions for old sessions until safe checkpoints.
- Tested session migration paths.
- Temporarily disabling new writes/checkouts on risky paths.
- Business-approved user guidance.

Do not hold sessions on B indefinitely if those sessions corrupt data; Data Owner and technical lead must balance the risks.

## 11. Feature Flags: Narrowing Cohorts Goes Beyond Percentage Sliders

A common rule set has multiple layers:

~~~text
flag: checkout-new-flow
global enabled: true
denylist: users with incompatible client -> false
internal allowlist: test team -> true
enterprise allowlist: tenant-T -> true
percentage rollout: 10% of remaining eligible identities
fallback on SDK failure: false
~~~

Lowering percentage from 10% to 0% **still evaluates true for tenant-T and the internal allowlist** under this order. To exit a canary, understand your platform’s **evaluation precedence** and fallback branches.

### 11.1. Risks of Changing Cohorts Mid-Transaction

Toggling a flag mid-flow can:
- Run step one on B and the final step on A.
- Shift pricing or tax logic mid-checkout.
- Drop a newly required field mid-transaction.
- Switch endpoints/providers before results return.
- Alter retry state after a client already sent a request.

Design an **assignment boundary**: pin version per transaction when needed, or build compatible transitions. When active flows corrupt data, prioritize blocking side effects and managing unclear transactions.

### 11.2. SDK Caches and Offline Cohorts

Control-plane flag-off does not guarantee immediate pickup by mobile/offline SDKs. You may need server-side enforcement, compatibility fallbacks, or API gating to protect unsynced clients; verify authority, business logic, and data safety for those too.

### 11.3. Verify Cohorts Across Three Sets

- **Declared:** whom rules/targeting aim at in the control plane.
- **Evaluated:** whom SDKs/runtimes actually return true for, and at which revision.
- **Exposed:** which requests/transactions truly execute the new branch.

Never use count of users with flag true as a one-to-one proxy for affected transactions, or vice versa.

## 12. Traffic Shifting at Ingress, Load Balancers, and Service Mesh

For routing-based canaries, a common step is **shifting weights** from B back to A. Yet the rule layer and assignment mechanism govern real outcomes.

| Routing Layer | What to Verify | Typical Risk |
|---|---|---|
| **Ingress / API gateway** | Route precedence, header/cookie matchers, target groups, weights, reload generation | Higher-priority route still sends requests to B |
| **L7 service mesh** | VirtualService/route rules, subset labels, service discovery, sidecar config | Unsynced proxies or missing endpoints in stable subset |
| **L4 load balancer** | Connection-level split, drain timeouts, persistent connections | Weight 0 yet existing connections stay on B |
| **DNS weighted routing** | TTL, resolver caches, regions, health targets | Cannot guarantee immediate cutover across all clients |
| **Application-level router** | Experiment assignment, session keys, tenant rules | Cookie/DB assignments pin users to B |
| **Regional traffic manager** | Health/priority, latency routing, replication, capacity | Target region saturates or lacks synced data |
| **Serverless alias** | Alias weights, active versions, async invocation semantics | Queued/running invocations still execute prior version |

### 12.1. Do Not Apply One Shift Recipe to Every Platform

An illustrative weight configuration might look like:

~~~yaml
# Pseudo-configuration: illustrative only, NOT a production resource.
routing:
  service: checkout
  stable:
    revision: checkout-v8-stable
    requested_weight: 100
  canary:
    revision: checkout-v9-canary
    requested_weight: 0
  checks:
    - verify_rule_precedence
    - verify_actual_request_distribution
    - verify_inflight_sessions
    - verify_stable_capacity
    - verify_business_success
~~~

This is a **descriptive template**, not valid YAML for Kubernetes, service meshes, or live clouds. Even at weight 0, a higher-priority rule (header match, cookie, failover) may still match, or the control plane may not have pushed config to proxies. Confirm effective config on gateways/proxies and real request metrics.

### 12.2. Overlapping Route Example

~~~text
Rule 1: if X-Canary-User=true -> backend B
Rule 2: otherwise weighted: A=100%, B=0%
~~~

Even with Rule 2 setting B=0%, requests carrying the canary header still hit B because Rule 1 matches first. Check **priority, matchers, and cohorts**, not just weights. Do not strip unrelated auth or policy rules “just to be safe.”

### 12.3. Connections Do Not Close Automatically

Use graceful draining and monitor active connections. For streaming or WebSocket backends, apply clean handoffs or timeouts. **Forcibly severing connections** can break long operations and provoke client retries of already-committed transactions; never do it rashly just because B’s metrics have not hit 0.

## 13. When the Canary Uses Versioned Deployments

In progressive delivery, a release controller may automatically:
1. Update a fraction of replicas.
2. Run metric analysis.
3. Promote by stage or target.
4. Create or adjust routes to new Pods.
5. Roll back on guardrail failure.

Mid-incident, track **both sets of states**:

| State | What to Confirm |
|---|---|
| **Deployment/release state** | Controller is paused, degraded, aborted, or rolling back |
| **Runtime image state** | Which image digest runs and receives requests on each Pod |
| **Routing state** | Which rules send requests to B; actual weights |
| **Traffic received** | Real eligible requests hitting A/B over time |
| **Background execution** | Which B workers/crons still run jobs |
| **Data state** | Did B write formats/schemas/messages differing from A? |

A controller reporting **rollout aborted** does not prove image B vanished or data reversed. Sometimes B Pods linger to drain; sometimes the controller merely halted the next stage.

### 13.1. Keep Evidence Without Continuing Harm

If root-cause analysis requires evidence after pulling traffic from B, preserve allowed log snapshots, traces, artifact IDs, config revisions, and runtime state. Never keep a canary that risks losing funds/data **serving live customers** just to gather more logs. Reproduce in an isolated environment after protecting users.

### 13.2. Non-Atomicity of Canary Reduction

If traffic weights, replica counts, and flag targeting shift simultaneously, transient states arise:
- Routes point to A before A warms up.
- B Pods scale down while sticky sessions still point to B.
- Server flags turn off while client caches stay on.
- Some proxies load new rules while others lag.

Sequence safely: **confirm target capacity & compatibility → halt new assignments → drain → scale down replicas only when truly unneeded**. Exact order varies by platform and failure mode, yet must be chosen intentionally.

## 14. When the Canary Is a Mobile/Client App or Browser Experiment

Not every canary lives on the backend. A buggy mobile app canary already shipped to devices **cannot be remotely uninstalled**.

### 14.1. Available Levers

- **Server-side feature disable:** disable side-effecting endpoints/branches safely and compatibly.
- **Remote config targeting:** restrict who is entitled to use the feature, accounting for cache/offline states.
- **Designed kill switch:** disable risky functionality while preserving safe transactions.
- **API compatibility layer:** handle old/new client requests without corrupting data.
- **Block/soft-gate specific flow:** require updates or temporarily disable functions only with clear policy grounds.
- **App release/hotfix:** push a patched release, recognizing users will not update simultaneously.

### 14.2. Constraining Client-Segment Canaries

With cached SDK flags or offline devices:
- Never claim “0 users on feature B” right after control-plane disable.
- Inspect client versions, SDK revisions, last updates, feature fallbacks, and API paths.
- Separate **offline** users from active ones.
- Protect state on the backend since clients cannot update instantly.
- If the server rejects B requests, return safe errors/messages so clients do not retry endlessly.

### 14.3. Privacy

Cohort metrics can touch customer IDs, device IDs, and sensitive payloads. Never dump user ID lists or session tokens into incident chat just to verify routing. Use authorized aggregate metrics or minimal technical IDs, obeying retention and security policies.

## 15. Protecting Data Before Returning Traffic to Stable

Key question: **“Does version A understand the state created by B?”**

| Change Type in B | Risk When Shifting Back to A | Check |
|---|---|---|
| **New enum/state** | A misreads `PAID`/`PENDING_REVIEW` or rejects | Old-reader/new-data, state-machine tests |
| **Schema migration** | A queries dropped columns or fails new constraints | Effective schema, migration checkpoints, compatibility |
| **New event schema** | Consumer A fails reading B messages from queue | Producer B → consumer A contract tests |
| **New cache/session** | A fails parsing, drops sessions, or misreads | Versioned cache tests, selective invalidation |
| **External payments** | Request timed out while provider charged | Idempotency keys, authoritative ledger, reconciliation |
| **Multi-writer state** | A/B race updating records | Concurrency/locking, writer ownership, transaction bounds |
| **New API/client** | Mobile client B calls endpoints absent in A | Contract/canary client tests |
| **New secret/IAM policy** | A uses obsolete permissions or credentials | Service identity, permission tests, secret versions |

A system can keep **B running** with the risky feature toggled off while fixing compatibility before exiting traffic—often better than rushing an image rollback. Conversely, when A is fully compatible, shifting traffic back to A is usually lower risk than rushing a hotfix.

### 15.1. Should You “Rewind Data to Pre-Canary”?

Never restore a database from backup solely to facilitate a rollback. Backups/PITR risk wiping valid post-restore transactions and skewing events/outboxes/providers. Separate **code rollback**, **flag/routing revert**, and **data restore**, requiring Data Owner/RPO/RTO authority if data recovery is genuinely needed.

### 15.2. Irreversible Side Effects

- Orders already dispatched to carriers.
- Payments committed by providers.
- Emails/SMS/webhooks emitted.
- Jobs that durably wrote or deleted data.
- Events already processed by other consumers.

**Routing off B does not undo those actions.** You need reconciliation, valid compensation, idempotency protection, and user notifications for any fallout.

### 15.3. Safety Gates by Action Type

| Option | Mandatory Conditions |
|---|---|
| **Reduce weight B** | A has capacity, A understands B’s data, routing avoids dual writers or severe session loss |
| **Disable flag** | Fallback preserves valid state, effective scope known, prior side effects owned |
| **Rollback image** | Schema/API/event/cache/security compatibility and trustworthy artifact |
| **Read-only/degrade** | Critical flows protected, pending data safe from double writes, clear user limitations |
| **Region failover** | Replication, writer fencing, capacity, RPO, and split-brain checked |
| **Stop/drain workers** | Safe checkpoints, ack/retry semantics, queue durability, and idempotency |

Never approve an option just because nearly everything is “green” if there is **one red flag for data loss**.

## 16. Consumer Canaries, Queues, and Tasks Independent of HTTP Routes

A canary may be queue-reading consumers, cronjobs, or background workers. Shifting HTTP traffic to stable **does not automatically stop B producers/consumers**.

### 16.1. Four Ways to Stop Background Work

| Action | Objective | Risk |
|---|---|---|
| **Stop new enqueue** | Prevent new tasks from entering B’s path | May grow input backlog or disrupt business flows |
| **Pause new consumption** | Stop B from pulling new tasks | Messages sit; deadlines/retention may expire |
| **Drain in-flight** | Let B finish already-pulled tasks to checkpoint | Faulty job may keep causing side effects; evaluate |
| **Reassign to A** | Hand remaining tasks to consumer A | Event formats, state ownership, and idempotency may be incompatible |

### 16.2. Do Not Treat Ack as “Business Complete”

An acked message may have fired a side effect without persisting to the DB, or a consumer may have acked erroneously. When pulling worker B, check:
- Queue delivery semantics and visibility timeouts.
- In-flight messages, retries, dead-letter queues (DLQs).
- Producer/consumer schema versions.
- Business transaction IDs and deduplication.
- Durable checkpoints and replayability.
- Business deadlines if delayed.
- Post-incident backlog impact on the system.

Never purge DLQs or replay everything to “clean up” metrics before checking authoritative status.

### 16.3. When to Hold B Until a Safe Checkpoint

A data migration/job may have processed 70% of records. Killing it mid-way leaves a hard-to-repair hybrid state. If verified that B can finish its active step **without ongoing harm**, the Data Owner may drain to checkpoint and block the next step. That differs from leaving B open to fresh customer transactions.

## 17. Combining Traffic Shifts with Freezing Nonessential Changes

While pulling B back, other teams may concurrently:
- Upgrade the stable cluster.
- Scale down replicas to save cost.
- Change database connection caps.
- Deploy an API client expecting B’s schema.
- Edit DNS or gateways.
- Run a DB-heavy backfill.

The IC should consider a **scoped change hold** to stabilize the recovery path: pause nonessential changes to the stable pool and loaded dependencies. Yet never block **emergency mitigations**, security protections, backups, or authorized capacity adjustments.

### 17.1. Never “Freeze Everything” Mechanically

Overbroad freezes can break autoscaling and backups or block verified rollbacks. Specify exact services/regions/dependencies, held change types, timestamps, exception authority, and reassessment criteria. In-flight stateful work (migrations/IaC) must be checked for safe points rather than killed unconditionally.

## 18. Risk-Based Canary Response Decision Tree

~~~mermaid
flowchart TD
    A["Canary SLI/guardrail degrades or users report errors"] --> B["Verify impact, SEV, version, and cohort"]
    B --> C["Block promotion if safe and authorized"]
    C --> D{"Serious data risk or side effects?"}
    D -- "Yes" --> E["Protect write paths, engage Data Owner, cut exposure immediately"]
    D -- "Unclear / no" --> F["Compare route-off, flag-off, drain, rollback"]
    E --> F
    F --> G{"Is A data-compatible and has capacity?"}
    G -- "Yes" --> H["Plan new-request shift with scope and guardrails"]
    G -- "No / unknown" --> I["Flag/degraded mode, adapter, or safe fix-forward"]
    H --> J["Execute; verify effective routing and active sessions/jobs"]
    I --> J
    J --> K{"User SLIs, traffic, and data invariants pass?"}
    K -- "No" --> L["Stop; check fallbacks/investigate; IC updates decision"]
    L --> F
    K -- "Yes" --> M["Declare mitigated/restored within verified scope"]
    M --> N["Hand off aftermath, postmortem, and re-test guardrails"]
~~~

**Decision trees do not replace authority or system-specific facts.** When shift safety is unknown, never blindly set weight to 0; hold promotion, isolate writes, or restrict features while running urgent checks.

## 19. Stepwise Traffic-Shifting Plan During an Incident

A **conditional** example with canary B at 20%:

1. **Confirm state:** B version, routing method, actual traffic, clients/sessions, SLIs, and data risk.
2. **Stop promotion:** prevent auto-ramping from 20% to 50% during triage.
3. **Check A:** capacity, dependency headroom, data/event/session compatibility.
4. **Pick step size:** drop 20% → 5% → 0%, or straight to 0% if severe and safe; there is no single fixed sequence.
5. **Log the change:** requested weights, control-plane generation, effective routing, timestamp.
6. **Observe:** A/B traffic, overall and cohort SLIs, latency, DB/provider, queues, and data.
7. **Manage residual sessions/jobs:** drain or safe fallback per business path.
8. **Confirm scope:** B takes no new customer assignments, count remaining sessions, track lingering data.
9. **Keep faulty version blocked:** retry only after fix, guardrails, and policy approval.

### 19.1. When to Drop Straight to 0?

If B causes severe failures, A has capacity and compatibility, and route-off is drilled, **dropping new traffic straight to 0** protects users better than stepping through 15%, 10%, 5% just for telemetry. Still check in-flight work and side effects, and never report “all users back on A” before measuring.

### 19.2. When to Step Gradually?

When A lacks warm-up or target capacity is tight, a sudden jump can overload it. Scale capacity and step via checkpoints with stop conditions. However, if B actively **corrupts data**, teams must not keep serving bad traffic just to follow a slow ramp; consider **isolating writes or entering degraded mode** until A is ready.

### 19.3. Suggested Action Matrix

| State | Option Worth Considering | Verification |
|---|---|---|
| B fails; A healthy & compatible | Shift new traffic off B + safe drain | A SLI, traffic, B assignments, data |
| B fails; A lacks capacity | Warm-up/scale A, rate limit/degrade, controlled shift | Saturation, queues, user journeys |
| B wrote new data A cannot read | Keep compatible path, flag-off/patch/adapter | Old-reader/new-data and invariants |
| B fails in one feature only | Retarget/disable flag per safety gate | Flag evaluations, cohort SLI |
| B is a consumer job | Stop new work + safe checkpoint/drain | Queue lag, message formats, retries |
| B is client/mobile | Remote config + backend safety gate | Actual client exposure, API outcomes |
| B is a DR region | Traffic manager + replication/fencing checks | Writer safety, RPO, regional SLI |

## 20. Post-Canary-Reduction Verification: Six Evidence Gates

### Gate 1 — Control-Plane Intent

Are decision ID, requested weights/rules, deploy stage, timestamp, and operator/authority recorded? If the control plane saved changes without runtime confirmation, mark **requested**, not **fully exited**.

### Gate 2 — Effective Routing

Which proxies/gateways/SDKs picked up the policy? Do higher-priority header rules, sticky cookies, DNS/TTLs, or unsynced controllers override it? Measure actual request distribution, not just UI sliders.

### Gate 3 — Residual Exposure

Are active connections, sessions, in-flight requests, queued jobs, or stale-snapshot mobile clients still on B? Remaining items need a scoped list, owner, and safety plan.

### Gate 4 — Stable Capacity

Do A, databases, providers, gateways, and queues have headroom? Did shifting spike connections/retries, p99 latency, or errors on A?

### Gate 5 — Users and Data

Do journey SLIs, traffic, synthetic/client probes, cohort errors, payment/order invariants, duplicate/missing counts, and pending transactions pass? Never accept 5xx=0 when traffic is zero.

### Gate 6 — Stability and Status Decision

Observed long enough for TTLs, caches, retries, sessions, and batches? IC can declare **mitigated**, **partially restored**, or **restored within scope** on evidence, handing off aftermath and monitoring.

### 20.1. Distinguishing Four Conclusions

| Conclusion | Condition |
|---|---|
| **Promotion stopped** | Pipeline/controller no longer expands B |
| **New traffic shifted** | Eligible new requests no longer go to B in verified scope |
| **Canary drained** | Zero active sessions/tasks remain on B at verification time in scope |
| **Service restored** | Users served accurately, sufficient traffic, data safe, backlog owned |

These four milestones can occur far apart. Report only the milestone actually achieved—never substitute “resolved.”

## 21. Queries Measuring Traffic and Errors by Version

Illustrative PromQL assuming counters labeled by version, eligible, and outcome. Do not copy verbatim to live dashboards if metric names, labels, or measurement rules differ.

~~~promql
# Requests per second by server version (illustrative).
sum by (version) (
  rate(checkout_requests_total{
    environment="production",
    eligible="true"
  }[5m])
)
~~~

~~~promql
# Failure fraction by version, conditional on nonzero traffic.
sum by (version) (
  rate(checkout_transactions_total{
    environment="production",
    eligible="true",
    outcome="failure"
  }[5m])
)
/
sum by (version) (
  rate(checkout_transactions_total{
    environment="production",
    eligible="true"
  }[5m])
)
~~~

Notes:
- Metric and label names are hypothetical. Maintain a consistent **business transaction** denominator.
- At zero denominator, queries return NaN/missing series; never convert that to 0% error.
- Version-level aggregates can hide failing regions/tenants; segment when trustworthy data exists.
- If version is tagged only at the gateway while requests fail to reach backends, comparisons skew; cross-check ingress/clients.
- Never put user IDs as high-cardinality labels or private info into metrics.
- When evaluating p95/p99, align histogram buckets or measurement methods, checking sample counts and confidence rather than a handful of requests.
- If load distribution changed post-shift, account for traffic mix, provider status, and concurrent changes.

## 22. Case Study A: Failing Checkout Canary Successfully Shifted Off

**Illustrative scenario:** stable checkout A serves normally; 10% canary B changed retry algorithm. No schema migration, event format, or session change occurred; Data Owner verified A reads/writes data accurately.

### 22.1. Timeline

| Time (UTC+7) | Observation | Decision |
|---|---|---|
| **09:00** | B v8.2 starts taking 2% of requests | Mark release and version labels |
| **09:05** | B ramps to 10% after initial checks | Record cohort and traffic volume |
| **09:11** | B errors hit 8%, A ~0.3%; provider calls rise | Triage impact/SEV, verify samples |
| **09:13** | Promotion controller prepares 25% step | Authorized promotion pause; keep evidence |
| **09:16** | Technical lead confirms B retries amplify provider latency; A compatible | Assess shift-off and capacity |
| **09:19** | A has headroom for +10%; Data Owner clears data path | IC approves route-off per policy |
| **09:21** | Requested B weight 0; route controller writes new generation | Do not declare restored yet |
| **09:23** | Gateway routes most new requests to A; 35 connections remain on B | Watch drain and sessions |
| **09:27** | B new assignments near 0; 12 sessions finishing | Do not kill transactions forcibly |
| **09:32** | All eligible new checkouts hit A; regional SLIs and total traffic stable | Check data invariants and backlog |
| **09:40** | New journeys restored; 18 unknown transactions have reconciliation owner | IC announces scoped status |
| **Afterward** | B stays blocked until fix/test guardrails | Postmortem; improve retry budgets and canarying |

All numbers are hypothetical and do not describe a real system.

### 22.2. Why Was “Pause” Not Enough?

Within B’s 10% traffic, each request retried multiple times and congested the provider, hurting A too. Pausing only blocked going to 25%. Shifting **new requests off B** cut user harm and shared load; draining existing connections still needed separate tracking.

### 22.3. What Confirmed Recovery?

- Actual routing / request distribution matched target.
- A absorbed added load with healthy SLIs, latency, and capacity.
- Total eligible transactions succeeded, not just B errors dropping.
- Synthetic end-to-end checks passed across representative regions/cohorts.
- Queues, retries, and provider saturation dropped.
- Unknown transactions were reconciled rather than blindly replayed.
- Stability held across transaction, timeout, and client TTL windows.

**Zero new requests on B is not a permanent fix for B.** Release B stays held until patched, tested, and re-canaried per policy.

## 23. Case Study B: Flag Narrowed Yet a Tenant Keeps Failing

**Hypothetical:** “instant-payout” enabled for 10% of users via percentage rollout and for tenant T via high-priority allowlist. T’s SLI drops clearly while others stay normal.

On-call lowers percentage to 0%. The summary dashboard shows 0% rollout, yet tenant T still receives the new feature because **the allowlist still evaluates true**.

### 23.1. Analyzing the Oversight

1. Multi-rule systems mean percentages do not represent all targeting.
2. Declared percentage differs from effective exposure.
3. If tenant T generates heavy traffic, canary request share can stay high at 0% percentage.
4. SDK caches can retain old rules after edits.
5. For transactions already started under the new flow, toggling mid-flight can leave incompatible states.

### 23.2. Safe Adjustment Plan

- Inspect full rule order; verify allowlists and user/client cohorts.
- Check whether disabling T alone risks data/session state.
- If safe, apply the targeted edit with owner, audit, and expected signals.
- Verify effective evaluation/actual exposure for T post-propagation.
- Track T’s journey SLI, not just global.
- Hand off already-side-effected transactions to the domain owner.
- Post-incident, add automated guardrails checking **effective targeting**, not just percentage sliders.

**Avoid a rule like “always disable globally to be safe”** if active stateful sessions need a clean finish path.

## 24. Case Study C: Exiting Canary Overloads Stable

**Hypothetical scenario:** catalog service canary B serves 30% of traffic. B shows rising latency and 5xx, yet stable pool A already runs at high CPU with DB connections near cap. Shifting 30% new requests straight to A risks tipping A over.

### 24.1. Numbers to Analyze

| Fact | Illustrative Value | Meaning |
|---|---|---|
| Total requests | 50,000/min | Baseline at triage |
| B weight | 30% | By request count, B takes ~15,000/min |
| A weight | 70% | A currently handles ~35,000/min |
| Verified A capacity | ~40,000/min at acceptable SLI | Insufficient headroom for +15,000 |
| DB connections | 92% of cap used | Load jump could hit cap |
| Queue backlog | Rising | Traffic shift may slow batches further |
| User impact | B 8% errors, A 0.6% errors | Must cut harm without causing a new outage |

If B routes off under steady traffic, A faces 50,000/min—above its tested 40,000/min; that is a **safety warning**, not a guaranteed crash forecast. Observe actual resources, autoscaling, and dependencies.

### 24.2. Viable Decisions

- **Stop promotion immediately**; do not expand B.
- **Cut harm on B** via feature flags/degraded mode if safe.
- **Scale A with verification**, avoiding DB connection bursts.
- **Prioritized rate limiting/load shedding**, clearly communicating limits; protect essential APIs.
- **Step down weights via checkpoints** if B does not corrupt data and full shift cannot run immediately.
- If B causes **bad data**, consider **temporarily blocking risky writes** rather than letting users write corrupt data during warm-up.
- Evaluate a **third path** such as another healthy region, only after verifying capacity, replication, and writer fencing.
- Assign an owner and stop condition for each step.

### 24.3. What If You Forced Routing to A Immediately?

A could spike 5xx, latency, and queue depth; frontends/gateways could retry and amplify load. B’s error metric drops from zero traffic while **overall user success gets worse**. That is why every canary-exit plan needs a **stable capacity gate** and real request-volume monitoring.

### 24.4. Lesson from the Counter-Example

**Exiting a canary is a harm-reduction measure, not an end in itself.** Protecting users means evaluating **system-wide post-shift service**. When both B and A face pressure, controlled degradation, concurrency caps, or throttling nonessential background jobs may be needed.

## 25. Roles, Authority, and Incident Command Coordination

In a canary incident, release engineering, SRE, gateway, data, and feature owners can pull in different directions. One coordinator must hold the **shared goal, status, and decision log**.

| Role | Responsibility |
|---|---|
| **Incident Commander (IC)** | Assigns SEV by impact, coordinates owners/cadence, decides harm-reduction priorities, declares restored scope |
| **Technical/Operations Lead** | Analyzes SLIs/cohorts, proposes shift/flag/drain, expected signals, risks, and stop conditions |
| **Release/Canary Owner** | Checks artifacts/digests, promotion status, pipelines, fleet versions, and rollout holds |
| **Traffic/Gateway/Mesh Owner** | Checks route precedence, weights, config generation, real request splits, and session draining |
| **Feature Flag Owner** | Verifies rules/targeting, SDK revisions, exposure, and fallbacks |
| **Data/Domain Owner** | Checks schemas, transaction states, queues, idempotency, side effects, and session completion |
| **Platform/Capacity Owner** | Checks A headroom, autoscaling, quotas, dependencies, and backup/DR if relevant |
| **Change/Security Authority** | Grants authority or controls emergency changes per risk and policy |
| **Scribe/Timeline Keeper** | Logs facts, unknowns, decisions, actions, times, effects, and handoffs |
| **Communications Lead** | Updates impact and confidence; sets internal/customer update cadence |
| **Support/Customer Liaison** | Reports user issues, affected cohorts/tenants, guidance, and post-incident aftermath |

### 25.1. Clear Authority Does Not Slow Recovery When Prepared Upfront

Standard actions can be **pre-authorized for on-call**: pausing promotion, toggling a pre-vetted safe flag, or reducing weights per runbook. Switching writers, restoring data, or widening IAM permissions requires distinct authority.

If teams must wait on multiple approvers just to stop a guardrail-violating canary, fix **pre-authorization and stop-path testing** before incidents. Still, **SEV1 does not implicitly authorize risky data edits outside policy**.

### 25.2. One Production Change at a Time When Feasible

The IC must know if teams are concurrently:
- Rolling back binaries.
- Toggling flags.
- Shifting routes.
- Changing concurrency/DB pools.
- Restarting workers.
- Failing over regions.

Step actions sequentially when feasible to isolate expected signals. When severe impact demands parallel actions, log **dependencies, owners, timestamps, rationale, and risks** so improvements are not misattributed to a single action.

### 25.3. Who Declares B Has Zero Exposure?

Traffic owner verifies routing and runtime; domain owner verifies data/transactions; technical lead synthesizes user SLIs; **IC declares status within evidenced scope** per policy. Never let a CI/CD “rollout successful” status auto-resolve an incident.

## 26. Sample Decision Log and Exposure Record

Below is an **illustrative** structure—not a verbatim schema for GitOps, service meshes, or ITSM tools:

~~~yaml
incident:
  id: INC-EXAMPLE-606
  severity: SEV1
  service: checkout
  commander: checkout-ic
  detected_at: "2026-12-01T09:13:00+07:00"
  affected_journey: "payment confirmation"

observations:
  stable_version: "checkout-v8.1"
  canary_version: "checkout-v8.2"
  current_canary_weight: 10
  canary_failure_fraction: 0.08
  stable_failure_fraction: 0.003
  sample_window: "5m"
  data_risk: "payment outcomes need reconciliation"
  unknowns:
    - "Number of clients retaining old feature assignment"
    - "Remaining in-flight sessions on canary"

decision:
  id: DEC-09
  status: approved_for_controlled_shift
  action: "stop promotion; move eligible new traffic from B to A"
  owner: gateway-operations
  authority: "preapproved incident traffic-shift runbook"
  safety_gate:
    stable_capacity: verified
    old_reader_new_data: verified_in_current_scope
    session_transfer: "drain with transaction-safe policy"
    event_consumers: "not modified by this route change"
  expected:
    - "Canary new-assignment rate approaches zero"
    - "Stable traffic increases within its tested capacity"
    - "Customer payment-success SLI improves without traffic loss"
    - "No new duplicate-payment trend"
  stop_conditions:
    - "Stable saturation or error rate exceeds guardrail"
    - "Incorrect payment state or unexpected duplicate appears"
    - "Routing cannot be verified with available telemetry"

execution:
  promotion: stopped
  requested_canary_weight: 0
  gateway_generation: "example-generation-47"
  actual_canary_new_assignments: verifying
  draining_sessions: monitoring
  remaining_worker_jobs: separate_owner_review

verification:
  stable_capacity: pending_post_shift_observation
  client_traffic: pending
  per_cohort_sli: pending
  data_invariants: pending
  restored_scope: not_declared
  residual_follow_up:
    owner: payment-operations
    action: "reconcile unknown payment results"
  next_checkpoint: "2026-12-01T09:30:00+07:00"
~~~

Values 0.08 (**8%**) and 0.003 (**0.3%**) hold meaning only alongside eligible-transaction definitions and windows. Numbers are hypothetical. Never copy user data, secrets, or tokens into YAML. Audit every verdict update rather than overwriting decision history.

### 26.1. Short Bridge Summary

~~~text
09:20 UTC+7 / DEC-09
Impact: checkout canary v8.2 has significantly elevated failures.
Facts: promotion stopped; 10% requested traffic was still on B.
Safety: A capacity and data compatibility verified for new requests.
Action: shift new eligible traffic to A, then drain B safely.
Not equivalent to: deleting canary, refunding or replaying payments.
Expected: B new assignments near zero; stable and global user SLI improve.
Observe: real routing, active sessions, traffic, DB/provider saturation,
         synthetic checkout and pending transaction outcomes.
Stop: stable overload, data integrity violation or missing evidence.
Next checkpoint: after routing propagation and representative traffic.
~~~

### 26.2. Practical Live-Status Table

| Surface | Requested | Effective | Remaining | Owner |
|---|---|---|---|---|
| Release promotion | Stop | Controller confirmed | No new stages | Release Owner |
| Gateway weights | B=0 | Checking proxy generation & traffic | Some old rules/connections | Traffic Owner |
| Feature flag | Retarget or off if needed | Checking SDK cohort evaluation | Offline/cached clients | Flag Owner |
| Consumer workers | No new work | Checking queue assignment | In-flight jobs | Queue Owner |
| User impact | Checkout recovery goal | Checking cohort SLIs | Pending payments | Technical/Data Owner |

Fill in “Effective” only with evidence. Any row still “Checking” **must never count as PASS**.

## 27. Communicating While Pulling Traffic Off a Canary

### 27.1. Initial Technical Update

> **09:18 (UTC+7) — INC-EXAMPLE-606.** Checkout is degraded in the cohort receiving canary v8.2. We stopped rollout expansion; the canary still serves a fraction of requests. Technical Lead and Gateway Owner are verifying stable capacity and transaction compatibility to shift new requests off the canary. No final root-cause conclusion yet. IC will reassess after the routing and SLI checkpoint.

Key distinction: separate **promotion stopped** from **traffic shifted**.

### 27.2. Update Post-Route-Off While Sessions Remain

> **09:27 (UTC+7).** Routing was adjusted so new requests no longer hit the canary within verified scope. Existing connections/sessions are draining under safe handling; teams are tracking payment journeys and pending data. We have not yet declared restored for all transactions created during the disruption.

Only state “new assignments = 0” if truly verified across scope. If only saved in the control plane, write **“submitted routing adjustment.”**

### 27.3. Customer Notice

> **09:25 (UTC+7) — Mitigating.** We confirm some users are encountering errors completing payments. Engineering has constrained the experimental feature’s scope and is verifying safe recovery. If your transaction shows unclear status, please verify via support before submitting the same request again. Next update at **09:40 (UTC+7)**.

Retry advice must be confirmed by the domain/payment owner. Avoid ungrounded ETAs or saying “fully rolled back” while states remain unverified.

### 27.4. Scoped Restored Notice

> **09:40 (UTC+7) — New transactions operational.** We verified payment journeys across tested cohorts and regions and continue observing stability. Transactions with unclear outcomes during the outage remain under reconciliation via support channels.

Use this template only with real evidence. Never announce “all transactions succeeded” before old data is reconciled.

## 28. Runbook: Exiting a Canary or Narrowing Cohorts

~~~text
RUNBOOK — Safe canary exit / narrow exposure during an incident

PURPOSE
  Stop unnecessary user exposure to a degraded canary while preserving
  service capacity, transaction correctness and recovery evidence.

TRIGGER
  Canary guardrail fails, user SLI degrades, data integrity is at risk,
  or uncontrolled promotion may expand incident impact.

1. TRIAGE & COMMAND
   - Confirm affected user journey, SEV, traffic, cohorts, data risk.
   - Assign IC, Technical Lead, Release Owner, Routing/Flag Owner,
     Data Owner and Scribe as needed.
   - Freeze unrelated risky promotions in the necessary scope.

2. IDENTIFY EXPOSURE
   - Determine artifact/version, feature flag, region and route rule.
   - Record current desired weights, actual traffic and sample sizes.
   - Inspect rule precedence, sticky sessions, mobile cache and workers.
   - Preserve changes/timestamps, facts, hypotheses and unknowns.

3. STOP EXPANSION
   - Pause next rollout promotion if safe and authorized.
   - Verify controller stopped; do not assume current canary vanished.
   - Keep a single owner for changes to routing and targeting.

4. SAFETY GATE FOR EXIT
   - Verify stable A capacity, warm-up, dependencies and rate budgets.
   - Verify A reads data/events/sessions produced by B correctly.
   - Check in-flight payments, idempotency, writer state, queue/DLQ.
   - Check routing/policy/security consequences of traffic shift.
   - Define scope, expected signals, stop/fallback and authority.

5. REDUCE EXPOSURE
   - Select route weight, flag retarget/off, stop new job assignment,
     drain or other least-risk mitigation.
   - For severe unsafe writes, protect data immediately by approved
     degraded/read-only/circuit strategy if necessary.
   - Record requested change and actual control-plane version.
   - Coordinate concurrency; avoid unexplained overlapping changes.

6. VERIFY EFFECTIVE ROUTING
   - Check real request distribution by version, region and cohort.
   - Check proxy generation, headers/cookies, SDK evaluation, TTL.
   - Check active sessions, long-lived connections and in-flight work.
   - Track nodes/clients missing telemetry instead of treating as safe.

7. VERIFY USER OUTCOME AND DATA
   - Check total traffic, client/ingress/synthetic SLI and stable headroom.
   - Confirm affected business journey and cohort SLI improve.
   - Validate payment/order invariants; inspect queue/backlog/DLQ.
   - Do not replay unknown transactions without reconciliation.
   - Observe stability long enough for cache, TTL, retries and batches.

8. DECLARE STATUS AND HAND OFF
   - Distinguish promotion stopped, traffic shifted, drained, restored.
   - IC announces scope supported by evidence and residual risks.
   - Assign owner/checkpoint for pending transactions and customer issues.

9. PREVENT RECURRENCE
   - Keep canary release blocked until fix and guardrails verified.
   - Reconcile emergency routing/flags into source of truth.
   - Blameless postmortem, capacity/compatibility tests and drills.
   - Test stop/shift/drain paths and cohort metrics before next release.
~~~

The runbook is a **decision framework** containing no live routing, DB-editing, or worker-killing commands. Operators must use tested platform runbooks under policy authority.

### 28.1. “Zero Remaining Traffic” Metrics Need Context

When backend B shows zero new requests:
- Confirm counters are fresh, telemetry intact, and inventory complete.
- Check WebSockets/gRPC, workers/crons, and already-open sessions.
- Never treat falling CPU on B as proof all users shifted.
- Never delete B’s data or queues just to zero out metrics.
- With offline clients, never promise every device picked up a remote flag.

## 29. Tabletop: Drilling Pause and Canary Exit

A strong drill introduces **new signals that shift the plan**, rather than just asking which button to push.

### 29.1. Seven Drill Turns

**Turn 1 — Bad canary:** Checkout B takes 5% traffic with high errors. Learners check SLIs, denominators, SEV, and halt promotion.

**Turn 2 — Pause insufficient:** B still gets 5% of requests. Learners inspect gateway/flag state and propose reducing exposure without calling it restored.

**Turn 3 — Tight stable capacity:** A only has 3% headroom. Learners evaluate scaling/warm-up or degraded mode instead of blindly shifting 5%.

**Turn 4 — Sticky sessions:** Weight B=0 yet 40 sessions remain finishing payments. Learners arrange safe draining and forbid duplicate retries.

**Turn 5 — Feature allowlist:** Percentage B=0 yet enterprise tenant still sees the feature. Learners trace rule precedence and exposure.

**Turn 6 — New schema:** B wrote states A cannot read. Learners block incompatible shifts/rollbacks and seek safe compatibility adapters/flag-off.

**Turn 7 — False-green dashboard:** B errors drop to 0 while total app traffic drops 80%. Learners check ingress/clients, confirm user recovery, and hand off unknown transactions.

### 29.2. Grading Criteria

| Capability | Passing Evidence |
|---|---|
| **Impact & SEV** | Evaluates by user journeys and data risk, not just 5% rollout |
| **Containment** | Halts promotion early when guardrails fail |
| **Exposure** | Distinguishes weights, real requests, user sessions, SDKs, and queues |
| **Capacity** | Verifies A/dependency headroom prior to shift |
| **Compatibility** | Checks data/events/sessions and writer states |
| **Execution** | Has owner, authority, decision, expected signals, and stop conditions |
| **Verification** | Total traffic, user SLIs, per-cohort, data invariants, and stability |
| **Communication** | Does not say restored when merely paused or routed off |
| **Learning** | Defines action items and recurrence-prevention tests |

Begin with paper tabletops, then move to sandboxes or controlled game days. Run production drills only with explicit scope, risk, stop conditions, and live impact monitoring approved.

## 30. Mistakes and Reflexes Likely to Cause a Second Incident

| Unsafe Reflex | Why It Can Be Wrong | Better Alternative |
|---|---|---|
| “Pause means the canary vanished.” | B still serves existing cohorts | Check actual routing and in-flight traffic |
| “Weight B=0 means 0 users on B.” | Sticky sessions, header rules, client caches, workers | Measure real exposure and residual state |
| “1% canary isn’t serious.” | Small cohorts can hold key payments or corrupt data | Set SEV by impact/risk |
| “Immediate route-off is always safe.” | A may lack capacity or misread B’s state | Capacity/compatibility safety gate |
| “Stable worked earlier so it’s healthy.” | Load, schemas, providers, and config evolved | Test against current state |
| “Scale B Pods to 0 to stop errors.” | Breaks sessions/jobs and triggers duplicate retries | Stop new assignments and drain safely |
| “B error rate=0 post-shift means fixed.” | B simply gets zero traffic | Track overall user SLIs, not just B |
| “Setting flag percentage to 0 turns it all off.” | Allowlists, rule precedence, and SDK caches | Verify effective targeting |
| “Keep failing canary on customers to watch.” | Continues needless harm | Protect users; reproduce in isolation |
| “Image rollback reverses data.” | Schemas, messages, and external effects remain | Data Owner and compatibility tests |
| “Stopping HTTP route stops workers.” | Consumers/jobs follow separate paths | Separate queue/worker plan |
| “One passing synthetic probe suffices.” | Misses other regions/tenants/clients | Check cohorts, volume, and data |
| “Exit canary then immediately re-release.” | Without knowing cause/guardrails, failure repeats | Keep promotion blocked; revalidate and fresh canary |
| “Deployer was careless.” | Hides missing guardrails, observability, and stop paths | Blameless review with concrete owners/actions |

## 31. Applied Exercises with Solutions

### Exercise A — Pause and Route-Off

B handles 5% traffic with high payment failure rates. Release owner pauses the pipeline, yet B still takes requests.

**Question:** Is mitigation finished?

**Guidance:** No. Pause only halts promotion. Verify remaining B traffic, evaluate route-off/flag-off per safety gates, manage active sessions/jobs, and track user SLIs.

### Exercise B — Weight-Shift Load Math

A takes 19,000 requests/min and B takes 1,000 requests/min. Assume all traffic is shiftable and total rate holds steady.

**Question:** After B=0, how much does A receive, and by what percentage does A increase?

**Guidance:** A ≈ 20,000/min, increasing by 1,000/19,000 ≈ **5.26%**. This is an estimate; reality must account for stickiness, caches, retries, and A’s headroom.

### Exercise C — 2% Canary Increases DB Calls

B has 2% traffic; each B transaction makes 4 DB calls vs. 1 for A. Total 10,000 transactions/min.

**Question:** Roughly how many total DB calls occur, and how much increase vs. all-A?

**Guidance:** 9,800 × 1 + 200 × 4 = **10,600/min**, up 600/10,000 = **6%**. Near DB saturation, even a small percentage jump causes major effects.

### Exercise D — 0% Weight with Remaining WebSockets

Gateway sets B=0%, yet 50 WebSocket connections remain open to B.

**Question:** Can you declare 0 users on B?

**Guidance:** No. Weights usually affect new assignments; existing connections persist. Inspect session lifecycles, drain/handoff, and real user counts.

### Exercise E — Stable Lacks Capacity

Canary B serves 30% of 50,000 requests/min; A handles 35,000/min and is only proven stable up to 40,000/min.

**Question:** Is shifting B directly to A safe?

**Guidance:** Not yet. A could face 50,000/min, exceeding its tested 40,000. Consider warm-up/scaling, load shedding, degrading, or checkpointed step-downs depending on B’s harm.

### Exercise F — Flag Percentage Zeroed

One tenant is allowlisted for a new feature; everyone else uses percentage assignment. On-call lowers percentage from 10% to 0%.

**Question:** Does the allowlisted tenant lose the feature?

**Guidance:** Not if the allowlist still returns true. Check rule order and exposure; update targeting with business verification.

### Exercise G — B Writes New Enum

Canary B creates `PENDING_REVIEW`. A only knows `PAID`/`FAILED`; someone suggests shifting all transactions back to A.

**Question:** Main risk?

**Guidance:** A may mishandle states, triggering retries/double charges or false failures. Check old-reader/new-data compatibility, engage domain owner, and consider safe flags/degrade/fix-forward.

### Exercise H — Offline Clients

Flag-off saves at 10:00; mobile SDK polls every 60 seconds, yet some devices stay offline for hours.

**Question:** Can you say 100% of clients turned off after one minute?

**Guidance:** No. Verify effective client exposure and server-side safety/fallbacks; propagation to offline devices cannot be guaranteed.

### Exercise I — Global SLI Rises While Tenant Fails

After routing off B, global success hits 99.9%, yet tenant T still carries canary routing headers and fails all orders.

**Question:** Is the entire system restored?

**Guidance:** No. Check header rule precedence, tenant SLI, synthetics, and actual exposure. Document the still-failing scope.

### Exercise J — Separate Queue Consumers

HTTP routes returned to A; worker B keeps pulling messages and generating bad invoices.

**Question:** Why was route-off insufficient?

**Guidance:** Background workers use separate assignment. Stop new work, inspect checkpoints/in-flight tasks, event formats, and written fallout; do not blindly kill or replay.

### Exercise K — Payment Transaction Timeouts

100 client requests timed out; provider confirms 43 succeeded. The team wants to retry all 100 after shifting routes to A.

**Question:** Is that safe?

**Guidance:** No. Timeout does not mean failure; use business transaction IDs, idempotency, and authoritative reconciliation—never blind replays.

### Exercise L — Canary Metrics Drop to Zero Requests

After routing off B, B has no samples; the dashboard displays 100% success.

**Question:** Can you use this to confirm B’s bug is fixed?

**Guidance:** No. Missing requests tell nothing about B’s fix status. Track overall user success, traffic, A’s health, and keep B blocked from promotion.

### Exercise M — Per-Request Cohort Assignment

A router assigns 10% of requests randomly to B. One user completes a multi-step checkout.

**Question:** What is the risk?

**Guidance:** Steps can split across versions, causing session/transaction mismatches. Ensure cross-version compatibility or transaction-level stickiness plus safe draining.

### Exercise N — Rollback and “Legacy Data”

Release B altered schema; Data Owner has not verified A reads B’s data. Release owner argues we are only routing off, not rolling back binaries, so there is no risk.

**Question:** Is that reasoning sound?

**Guidance:** No. Routing off sends **new requests to A**, which must read data already written by B; compatibility matters even without binary rollback.

### Exercise O — Risk of Keeping Test Users

A canary miscalculates fees and overcharges. The team wants to keep 1% of customers on B for 30 minutes to capture logs.

**Question:** Appropriate?

**Guidance:** Do not keep users suffering data/money corruption solely for logs. Protect write paths, cut exposure, and capture evidence via snapshots or isolated environments per policy.

### Exercise P — Status Communication

The IC hears “rollout paused,” and the communications lead wants to announce “service recovered.”

**Question:** What evidence is missing?

**Guidance:** Real routing, remaining sessions/jobs, stable capacity, overall user SLIs, data invariants, stability, and backlog. Report accurately as “stopped expansion” until recovery evidence exists.

## 32. Blameless Postmortem: Improving Canary Exit Paths

A postmortem writing only “on-call failed to lower weights in time” skips essential questions:

- Did guardrails catch cohort business errors early enough?
- Did rollout controllers block promotion when telemetry was missing or SLIs failed?
- Were **pause/route-off/drain** paths drilled and pre-authorized?
- Could we see **actual routing and session exposure**, or only requested weights?
- Was stable capacity reserved to absorb exited canary load?
- Were old-reader/new-data, session, and event compatibility tests run?
- Did controls exist to halt bad writes without dropping committed transactions?
- Were feature flag targeting and allowlists automatically tested?
- Why did support spot errors before business alerts did?
- Were payment/queue reconciliation tools ready, or improvised under crisis?
- Which messages confused teams between paused and restored?
- What system conditions made on-call’s choices seem reasonable at the time yet still fail?

### 32.1. Verifiable Action Items

| Contributing Condition | Improvement | Role-Based Owner | Completion Evidence |
|---|---|---|---|
| Missing canary business SLIs | Add checkout SLIs by version/cohort/region with valid denominators | Observability/SRE | Simulated fault makes guardrail pause promotion |
| Unknown requested vs. actual weight | Expose routing generation and actual traffic split | Gateway Owner | Drill distinguishes weight 0 from active header routes |
| Stable overloads on shift | Capacity reserve/warm-up and automated pre-shift headroom checks | Platform Owner | Game day shift stays within saturation bounds |
| No safe session draining | Build transaction-aware draining and active-session tracking | Service Owner | Drill incurs zero duplicate payments on route-off |
| Event format B differs from A | B-producer → A-consumer contract tests | Messaging/Data Owner | Build/release blocks incompatible pairs |
| Allowlist keeps flag active | Test effective evaluation for rule priority and tenants | Feature Owner | Percentage=0 test still flags active allowlist |
| Extended client SDK cache | Controlled server-side safety/fallbacks | Client/Backend Owner | Offline client drill blocks risky side effects |
| Workers keep running | Worker safe-checkpoint runbook and queue version telemetry | Data/Platform Owner | Drill neither drops nor double-replays messages |
| Forgotten pending payments | Idempotency, ledger reconciliation, and ownership | Payment Operations | Provider-completed timeout tests produce zero duplicates |
| Comms confuses pause with restored | Scoped status model and vetted templates | Incident Process Owner | Tabletop roles report exact accurate state |

**Blameless does not eliminate job accountability.** Record exact decisions, owners, and outcomes while examining how missing tests, missing authority, or missing telemetry enabled mistakes. An item finishes only when tests verify improved capability, not when a ticket says “Done.”

## 33. One-Page Checklist: Exiting a Canary Safely

Before closing a decision to shift off B or narrow cohorts, verify:

- [ ] **Impact/SEV:** Journeys, affected users/transactions, data risk, scope, and severity confirmed?
- [ ] **Canary identity:** Artifact, config, feature revision, region, tenant, and real assignment mechanism known?
- [ ] **Evidence:** Good/bad SLIs across A/B, traffic, sample counts, and synthetic/client signals checked?
- [ ] **Promotion:** Unwanted expansion stopped per authority with controller confirmation?
- [ ] **Exposure:** How requested weight/flag differs from actual request/session/job exposure?
- [ ] **Routing priority:** Could headers/cookies/allowlists/mesh subsets still route traffic to B?
- [ ] **Capacity:** Stable pool, database, providers, and target regions have adequate headroom and warm-up?
- [ ] **Compatibility:** Can A read/write state, schemas, messages, and caches/sessions created by B?
- [ ] **Security/data:** No weakened IAM/WAF, duplicate writes, lost state, or split-brain?
- [ ] **Async:** B workers, queues, crons, in-flight jobs, and DLQs have owners and safe checkpoints?
- [ ] **Clients:** Mobile/offline/SDK caches have fallbacks and clear scope accounting?
- [ ] **Plan:** Shift scope, owner, authority, expected signals, stop/fallback, and checkpoints logged?
- [ ] **Execution:** Control-plane applied/effective state and real traffic distribution verified?
- [ ] **Drain:** In-flight sessions, streaming connections, transactions, and backlog handled safely?
- [ ] **User outcome:** Total eligible transactions, traffic, per-cohort SLIs, and end-to-end recovered?
- [ ] **Data outcome:** Pending/unknown transactions, duplicate/missing records, and queue lag tracked?
- [ ] **Stability:** Observed long enough across TTLs, retries, caches, sessions, and batches?
- [ ] **Status:** Distinguished promotion stopped, traffic shifted, drained, and restored?
- [ ] **Communication:** Internal and user updates state accurate confidence and next update times?
- [ ] **Residual work:** Aftermath has Data/Service Owners, plans, and clear deadlines?
- [ ] **Reintroduction:** B stays blocked from auto-promoting before fix, compatibility tests, and guardrails?
- [ ] **Learning:** Postmortem, runbooks, capacity, and exposure tests have verifiable action items?

Five questions to keep cadence during response:

> **Did we merely pause expansion, or stop new customers from hitting the canary?**  
> **Which users, sessions, jobs, and data still remain on the canary path?**  
> **Does stable have sufficient capacity and understand state created by the canary?**  
> **After shifting, did user journeys and data actually improve, or did canary backends simply stop receiving requests?**  
> **What remains unverified, who owns it, and how do we prevent the faulty version from re-opening?**

**Shifting off a canary or narrowing an experimental cohort is a verified exposure-reduction process, not merely dragging a weight slider to 0.** When teams combine version data, targeting rules, real routing, session/queue states, capacity, and data correctness, Incident Command bounds impact swiftly without triggering a second outage. A drilled canary-exit path with clear stop conditions and honest status communication is a core pillar of reliable DevOps incident management.
