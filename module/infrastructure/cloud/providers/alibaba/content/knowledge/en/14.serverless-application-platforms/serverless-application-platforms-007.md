# Versioning, Aliases, and Controlled Function Releases on Alibaba Cloud

## 1. Context and Objectives

In the **Serverless and Application Platforms** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, applications can use **Function Compute (FC)** to run HTTP handlers, background jobs, OSS object processors, scheduled tasks, or event reactions. Even without managing ECS nodes, operators still need to ship new code **without breaking users on the old version**, monitor errors, and roll back fast enough.

Suppose a function generating thumbnails from objects uploaded to OSS is running steadily. Developers swap the image-resizing library to support a new format, risking slower execution, bad metadata parsing, or higher memory use. Updating the version receiving 100% of live traffic directly risks breaking every file. The right tools are **versions**, **aliases**, and **canary releases**:

- **Version:** an immutable snapshot of code and configuration at publish time, identified by a version number.
- **Alias:** a stable logical name, such as **PROD**, that can be pointed from an old version to a new one.
- **Canary:** routing a percentage of invocations through the new version before ramping to 100%.
- **Rollback:** pointing the alias back to the previous stable version if errors appear.

After this lesson, learners can:

1. Distinguish **LATEST**, published versions, aliases, triggers, and version qualifiers in Function Compute 3.0.
2. Explain accurately what is snapshotted into a version vs. configured independently.
3. Build a release workflow **build → test → publish → smoke test → canary → promote/rollback**.
4. Design weighted traffic-shifting schedules and **go/no-go** criteria grounded in SLOs.
5. Verify which function version actually executed from **context** or response headers.
6. Align HTTP triggers, custom domains, API/event sources, and asynchronous invocations with aliases.
7. Plan schema/database compatibility, duplicate event handling, idempotency, and side-effect controls.
8. Evaluate cold starts, concurrency limits, warm capacity policies, quotas, and costs per alias.
9. Practice in a sandbox: simulate a failing new version, roll back, and verify routing back to the right version.

**Scope:** This lesson focuses on **Alibaba Cloud Function Compute 3.0**; FC 2.0 compatibility is explained separately. Console screens, API/SDK fields, routing policies, and service pricing can vary by region and release. Traffic weights, latencies, quotas, and costs in this lesson are **design examples**, not SLA commitments or measured live results.

## 2. Why Deploying Straight to 100% Traffic Is Risky

A function can pass unit tests yet fail on production data:

- A new library uses more RAM on large images.
- New code emits a different message format, breaking older consumers.
- New code passes against a test DB but breaks against production schema.
- A connection pool change overloads ApsaraDB RDS as concurrency scales.
- The function accessing OSS gets different RAM permissions after a config tweak.
- Cold starts on a new runtime/container image breach the p95 latency threshold.
- An idempotency logic change causes duplicate writes when events retry.

Two main release patterns can be distinguished:

| Type | Action | Potential blast radius |
| --- | --- | --- |
| **Big-bang release** | Switch all requests to new code immediately | Nearly all traffic |
| **Canary release** | Route a small share first, monitor, then ramp | A portion of calls, though side effects can still spread |
| **Blue/green via alias** | Keep two versions and flip the target name after tests | Fast cutover, fast code rollback |
| **Feature flag** | Toggle features in code without swapping artifacts | Depends on flag placement and compatibility |
| **Shadow test** | Mirror copies of inputs to compare outputs without side effects | Requires custom shadow pipeline; aliases do not mirror by default |

**Canary is not absolute isolation.** Even at 5% traffic, if new code alters database schemas, deletes objects, or emits malformed events, impact can spread to the remaining 95%. Therefore **code rollback capability** never substitutes for **backward-compatible data design**.

## 3. Function Compute 3.0: LATEST, Versions, and Aliases

When created, an FC function has **LATEST** for development and testing. On publish, FC creates a **published version** with an incrementing ID, such as 1, 2, 3. Aliases like **PROD**, **STAGE**, or **CANARY** are logical names pointing to published versions or supported traffic-splitting configs.

~~~mermaid
flowchart LR
    DEV["Code and config under development"] --> L["LATEST - editable"]
    L --> P1["Publish version 1 - immutable"]
    L --> P2["Publish version 2 - immutable"]
    L --> P3["Publish version 3 - immutable"]
    A["Alias PROD"] --> P1
    A -. "Canary 5%" .-> P2
    T["HTTP/event invoker targets PROD"] --> A
~~~

The diagram shows an **illustrative state**: PROD routes major traffic to version 1 with version 2 as canary; version 3 exists but receives no traffic via this alias yet. Publishing a version does not automatically repoint aliases.

### 3.1. Properties of LATEST

- Used to edit code/config during development.
- Can be invoked directly for testing when authorized.
- Production triggers should not point to **LATEST** by default if immutable releases are desired.
- Editing LATEST never modifies previously published versions.
- When publishing a new version, FC snapshots the supported state at publish time.

In pipelines, **deploying to LATEST** and **promoting alias PROD** are two separate steps. A successful deploy must not automatically open production traffic.

### 3.2. Immutable Published Versions

Per Function Compute 3.0 documentation, a published version:

- Gets an incrementing version number that **is never reused**.
- Is an **immutable snapshot** of code and version-scoped configurations.
- Can be invoked/tested directly by version number.
- Can be targeted by aliases or appropriately configured triggers.
- Can be deleted via administrative action, after checking no aliases/triggers still reference it.

For example, after publishing version 5, operators cannot "patch version 5" by uploading new code. To ship changes, edit **LATEST**, test, and **publish a new version**.

### 3.3. Aliases as Stable Pointers

Alias **PROD** lets callers keep a fixed invocation target while release teams switch versions behind it:

~~~text
Day 1:
  function = resize-image
  alias    = PROD
  major    = version 7

Day 2, canary:
  alias    = PROD
  major    = version 7 (95%)
  canary   = version 8 (5%)

On promote:
  alias    = PROD
  major    = version 8 (100%)
  canary   = none

On rollback:
  alias    = PROD
  major    = version 7 (100%)
  canary   = none
~~~

Callers must actually target **alias PROD** for alias changes to take effect. If an HTTP trigger or custom domain points directly to **version 7** or **LATEST**, updating the alias will not affect that path.

## 4. Exactly Which Configurations Are Snapshotted in a Version?

This is a common **Function Compute 3.0** pitfall. Alibaba Cloud docs distinguish settings captured inside a published version from settings managed independently.

| Component | Snapshotted in version? | Operational note |
| --- | --- | --- |
| Function code / container artifact reference | **Yes** | Underlying artifact/image must remain available |
| Runtime, handler, startup command | **Yes** | Test runtime compatibility with code |
| Instance type, instance concurrency, lifecycle hooks | **Yes** | Affects performance/cold starts |
| Layers | **Yes** | Ensure referenced layer versions are retained |
| Environment variables | **Yes** | Do not expect editing LATEST to update old versions |
| Logging configuration | **Yes** | Compare logs by version/alias |
| VPC/network config | **Yes** | RDS/OSS access and security groups may differ |
| Storage mounts and health checks | **Yes** | Test readiness and filesystem permissions |
| Custom DNS and execution role/permissions | **Yes** | Review RAM permissions before publishing |
| **Triggers** | **No** | Must be created/attached/verified per version or alias |
| **Asynchronous task settings** | **No** | Managed separately at version/alias level |
| **Auto scaling/elasticity policies** | **No** | Applied at **alias** level in FC 3.0 per docs |

### 4.1. Snapshots Do Not Freeze the External World

A version preserves FC-supported settings, yet does not freeze:

- Object contents in OSS or external databases.
- Secret values fetched at runtime from Secrets Manager.
- Actual permissions of a RAM role if external policies are edited.
- DNS records, external APIs, network gateways, endpoints, and resource quotas.
- Existence of external container images/layers if deleted elsewhere.
- Trigger/event source configurations or alias mappings.

Hence an unchanged published version can still start failing if an RDS password changes, an IAM policy is revoked, or a downstream endpoint goes down.

### 4.2. Source-of-Truth Governance Table

| Artifact or setting | Owner | Versioning/rollback approach |
| --- | --- | --- |
| Function code/binary | CI/CD | Immutable artifact, publish new version |
| FC function config | Platform/CI | Version snapshot, inspect diffs |
| Alias PROD routing | Release controller/owner | Audit updates and roll back mapping |
| Triggers, custom domains | Platform integration | IaC and invoke tests against exact qualifier |
| Async task settings | Platform/operations | Managed independently of snapshots |
| DB schema | Data owner | Forward/backward-compatible migrations |
| OSS/RDS/VPC/RAM | Infrastructure owners | Independent IaC/auditing/recovery |
| Feature flags | Application owner | Toggle schedule and separate permissions |

An acceptable release record logs **image/code commit**, **published version**, **alias mapping**, **trigger target**, and downstream status. Writing only "deployed v2" leaves on-call responders lacking the data to roll back safely.

## 5. Distinguishing FC 3.0 and FC 2.0

In **Function Compute 3.0**, versions and aliases are **function-level** resources. FC 2.0 used a service model with different version/alias management. Alibaba Cloud compatibility docs note that migrated 2.0 functions can have shared or service-bound versions/aliases creating deletion constraints.

| Topic | FC 3.0 for new functions | FC 2.0/migrated entities |
| --- | --- | --- |
| Version/alias scope | Per function | May be service-scoped or carry compatibility constraints |
| Network/role/logging model | Per function and version snapshot | Some historical configs at service level |
| Published version | Immutable snapshot | Exists, with different scoping |
| Alias routing | Per function alias | Must consult legacy/API docs |
| CLI/API examples | Use FC 3.0 docs/SDK | Do not copy 2.0 service-level endpoints |
| Deleting version/alias | Check dependencies first | May be blocked on migrated functions |

**Important:** A REST API path like **/services/{serviceName}/aliases** belongs to **FC 2.0/legacy**; do not treat it as the right API for new FC 3.0 resources. In labs, use the FC 3.0 Console or SDK/Serverless Devs versions documented for FC 3.0.

## 6. Safe Release Flow: From Code to Traffic

~~~mermaid
flowchart TD
    A["Commit code + review"] --> B["Build artifact and test"]
    B --> C["Deploy code/config to LATEST"]
    C --> D["Smoke/integration test LATEST"]
    D --> E{"Quality passes?"}
    E -->|No| F["Fix, rebuild, do not open PROD"]
    E -->|Yes| G["Publish new immutable version"]
    G --> H["Invoke specific version for smoke test"]
    H --> I{"Tests and migration gate pass?"}
    I -->|No| J["Do not change alias, investigate"]
    I -->|Yes| K["Canary on alias PROD at small percentage"]
    K --> L["Monitor version-specific SLOs"]
    L --> M{"Pass go/no-go?"}
    M -->|No| N["Halt canary, roll back alias"]
    M -->|Yes| O["Step up weights incrementally"]
    O --> P["Promote major to new version"]
    P --> Q["Post-release monitoring and keep rollback version"]
~~~

### 6.1. Minimum Release Gates

| Gate | Mandatory check |
| --- | --- |
| Build | Reproducible artifact, zero secrets, tests pass? |
| Security | Dependency scans, image permissions, right RAM role? |
| Function config | Memory, timeout, network, environment, layers reviewed? |
| Compatibility | DB migrations, event schemas, idempotency, API contracts safe? |
| Published version | New version actually published and immutable? |
| Direct smoke | Invoked new version directly, bypassing PROD? |
| Alias routing | Which major/canary does PROD currently point to? |
| Metrics | Dashboards and logs split by resolved version? |
| Rollback | Does old major version still exist and handle current workload? |
| Approval | Who is authorized to update PROD and record change logs? |

### 6.2. Do Not Confuse Deploy, Publish, and Release

- **Deploy:** push new code/config into function LATEST.
- **Publish:** create an immutable version snapshot from LATEST.
- **Release:** shift traffic via alias, trigger, or controlled route.
- **Promote:** make the new version 100% major once gates pass.
- **Rollback:** switch routing to stop sending new traffic to the faulty version and revert to a stable one.

A pipeline can automate deploy/publish while requiring human approval or metric gates before updating alias PROD.

## 7. Creating a Version from LATEST in FC Console

Conceptual steps in the FC 3.0 UI:

1. Sign in to Alibaba Cloud as an authorized principal; select the right **region**.
2. Go to **Function Compute → Functions** and open the target function.
3. Under **Code/Configurations** of **LATEST**, deploy reviewed code or config changes.
4. Test LATEST with typical payloads and error cases; inspect request IDs, logs, and downstream calls.
5. Open **Versions / Version Management** and click **Publish Version**.
6. Enter release notes: commit SHA, rationale, schema compatibility, issue link, and approver.
7. Note the service-assigned version number, e.g., **12**, then directly invoke version 12 in Console.
8. Record version ID, code artifact digest, and snapshot config in the release log.
9. **Do not modify PROD** until smoke/integration/security gates pass.

Per FC 2026 guidance, publishing a new version requires code or config changes compared to the last published version. Avoid "publishing an empty version just to get a nicer number."

### 7.1. What to Test Before Publishing

- Handler returns expected outputs/errors per contract.
- Timeout, memory, and instance concurrency meet targets.
- Environment variables, layers, logging, and RAM role are accurate.
- VPC network/SG/OSS/RDS connect properly—no localhost/mock leftovers.
- Structured logs and correlation IDs work.
- Edge-case payloads: missing fields, large files, Unicode, batches, retries, timeouts.
- For container images: image platform/runtime/startup command match.
- Zero hardcoded secrets in source, images, or logged configs.

### 7.2. Published Versions Do Not Auto-Inherit Triggers

FC 3.0 docs specify **triggers are outside version snapshots**, so newly published versions **do not automatically gain triggers**. Configure explicit invocation paths (direct version test, trigger bound to alias, or dedicated triggers). If an operator assumes "publishing automatically shifts production HTTP," the new version may get zero traffic—or worse, triggers remain stuck on LATEST.

## 8. Creating Alias PROD and Managing a Stable Target

Once a stable version exists, create an alias under **Manage Aliases / Alias Management**:

~~~text
Function:        checkout-handler
Region:          region-sandbox
Alias name:      PROD
Major version:   11
Canary:          disabled
Description:     Stable production routing, approved release R-2026-11
~~~

This configuration is an **illustrative spec**, not live API JSON. Alias PROD routes 100% of alias invocations here to version 11.

### 8.1. Why Not Create a New Alias for Every Git Commit?

Aliases represent **purpose-driven environment or routing pointers**: PROD, STAGE, or standardized names. Versions are immutable snapshots per release. Renaming aliases on every release forces callers/triggers to update too, defeating the purpose of a "stable target."

### 8.2. Prevent Production from Calling LATEST

Common entry points:

| Entry point | Check before release |
| --- | --- |
| HTTP trigger | Version/Alias targeted by the trigger |
| Custom domain/path routing | Target function and Version/Alias per route |
| Direct InvokeFunction API/SDK | Qualifier set to alias PROD vs. pinned version |
| OSS/EventBridge/event triggers | Exact trigger target and qualifier |
| Time trigger | Bound to alias PROD vs. LATEST |
| Async tasks or destinations | Target destination/version/alias and task settings |
| Workflows/other services | Upstream endpoint/qualifier config |

**Updating an alias does not affect callers invoking a specific published version directly.** Safe releases require inventorying every entry point and ensuring production routes through the intended alias or follows a coordinated rollout.

### 8.3. Organizing Aliases

| Alias | Purpose | Principle |
| --- | --- | --- |
| DEV | Dev testing if needed | Short-lived; never attached to production data |
| STAGE | Pre-release testing | Points to published version with test downstreams |
| PROD | Stable production target | Requires approval, monitoring, rollback |
| CANARY | Separate test alias (if needed) | Distinct from weighted canary inside PROD |
| DR | Standby failover target per design | Does not automatically provide multi-region failover |

A **separate CANARY alias** and **weighted canary routing inside alias PROD** are two different patterns. Creating an alias named CANARY does not send 5% of production traffic there automatically; callers or routers must send traffic to it.

## 9. Canary Routing: Major and Canary Weights

FC allows configuring a **major version** and a **canary release version** with a traffic weight. Example:

~~~text
Alias PROD:
    Major version           = 11
    Canary version          = 12
    Canary version weight   = 5%

When an invocation hits PROD:
    Expected ~95% -> version 11
    Expected ~5%  -> version 12
~~~

Diagram:

~~~mermaid
flowchart TD
    USER["HTTP/SDK/trigger calls alias PROD"] --> A["Alias PROD weighted routing"]
    A -->|"~95% expected"| V11["Version 11 - major stable"]
    A -->|"~5% expected"| V12["Version 12 - canary"]
    V11 --> DB["DB / OSS / downstream"]
    V12 --> DB
~~~

**Note:** Weights distribute invocations probabilistically—not guaranteed exactly 5 out of 100 calls—and **are not user/session-sticky by default**. Consecutive calls from one user may hit different versions depending on routing. Design APIs for backward compatibility and external state management rather than assuming a user sticks to one version.

### 9.1. Estimating Canary Invocation Counts

Suppose an alias sees **20,000 invocations** in a measurement window at **5%** canary weight:

\[
E[N_{\text{canary}}]=20.000\times0,05=1.000
\]

Actual counts fluctuate. Assuming roughly independent draws with similar probability, the Bernoulli standard deviation estimate is:

\[
\sigma\approx\sqrt{n p(1-p)}
=\sqrt{20.000\times0,05\times0,95}\approx30,8
\]

This statistical model only illustrates **why you should not expect an exact 1,000**; real routing, triggers, retries, sample windows, and observability can diverge from independence.

### 9.2. Do Not Judge p99 on Tiny Samples

If the canary sees only **50 requests** in 10 minutes, p99 is noisy and misses rare bugs. Consider:
- Extending the observation window.
- Starting with diverse synthetic traffic.
- Waiting for sufficient invocation counts before deciding.
- Tracking error rates, p95, p99, and application metrics.
- Evaluating per payload type/tenant/region rather than just service-wide averages.

### 9.3. Canary Does Not Partition Database Writes

If version 12 writes a new column or changes event payloads, the same database and OSS still serve version 11. Therefore the release rule must be:

**Shared data state must remain readable and processable by both stable and canary during parallel execution.**

If that rule fails, even 1% canary traffic can break the remaining requests.

## 10. Stepwise Canary Schedule and Stop Criteria

Example schedule:

| Stage | Canary weight | Purpose | Gate before advancing |
| --- | ---: | --- | --- |
| Direct test | 0% | Invoke new version directly | Contract/integration pass |
| Canary A | 1% | Catch severe bugs | Error/latency not degraded |
| Canary B | 5% | Wider payload coverage | Sufficient samples and SLOs pass |
| Canary C | 10% | Observe downstream load | DB/OSS/event metrics healthy |
| Canary D | 25% | Validate under higher load | No abnormal cost/retries |
| Canary E | 50% | Side-by-side version comparison | SLOs and compatibility pass |
| Promote | 100% | New version becomes major | Approval and rollback ready |
| Post-deploy | 100% | Post-release watch | No late regressions |

**This is a suggested schedule, not an automatic built-in Console workflow.** Stepping weights automatically requires CI/CD automation/schedulers with metric gates and alias-update permissions; do not assume Function Compute executes this ladder by itself.

### 10.1. Illustrative Go/No-Go Rules

~~~yaml
# INTERNAL RELEASE POLICY SPEC ONLY, NOT FC YAML TO IMPORT.
release:
  function: checkout-handler
  alias: PROD
  stable_version: "11"
  candidate_version: "12"
  canary_steps_percent: [1, 5, 10, 25, 50]
  min_observation_minutes_per_step: 15
  minimum_candidate_invocations: 500
  pause_on:
    candidate_5xx_rate_above_percent: 1.0
    candidate_p95_latency_above_ms: 400
    downstream_db_errors_above_baseline: true
    security_alarm: true
  promotion_requires:
    - release_owner_approval
    - verified_rollback_target
    - schema_compatibility_pass
~~~

Thresholds and sample counts are **hypothetical**. On low-QPS functions, 500 calls might take hours; on critical transaction functions, a 1% error rate is far too high. Tailor gates to real SLOs, risk profiles, and service metrics.

### 10.2. Conditions Triggering Rollback

Trigger rollback when:

- Candidate **exception/error rate** rises clearly over stable with sufficient samples.
- Candidate drives sustained timeouts or p95/p99 SLO violations.
- Downstream DB/OSS errors or duplicate/missing side effects appear.
- Unexpected IAM denies, broken VPC connectivity, or secret mismatches occur.
- Cost/concurrency/cold starts spike abnormally.
- Security alarms, data corruption, or broken business invariants occur.

For data corruption or security issues, **do not wait for statistical sample thresholds**; halt the canary immediately under incident response.

## 11. Verifying Which Version Was Actually Invoked

In FC, handler context inputs or synchronous responses reveal both qualifier and resolved version.

Per FC canary documentation:

- **qualifier:** version or alias targeted by the caller.
- **versionId:** exact published version resolved from that qualifier.
- Header **`x-fc-invocation-function-version`** on synchronous invocation responses can reveal the executed function version.

### 11.1. Python Handler Example Reading Context

~~~python
# Illustrative Python event function per FC docs;
# verify exact SDK/runtime version and context attributes in use.
import json
import logging

def handler(event, context):
    service_meta = getattr(context, "service", None)
    qualifier = getattr(service_meta, "qualifier", "UNKNOWN")
    version_id = getattr(service_meta, "version_id", "UNKNOWN")
    request_id = getattr(context, "request_id", "UNKNOWN")

    logging.info(
        "invoked qualifier=%s resolved_version=%s request_id=%s",
        qualifier,
        version_id,
        request_id,
    )

    return json.dumps({
        "ok": True,
        "qualifier": qualifier,
        "resolvedVersion": version_id
    })
~~~

This illustrates an **event-style function**, not a full HTTP/framework handler. Attribute names vary by runtime/language/FC API version; check docs and test in Console. Return qualifier/version in responses only in **sandboxes**; avoid exposing internal release metadata on public production APIs needlessly.

### 11.2. Observation Expectations

| Call pattern | qualifier (illustrative) | resolved version |
| --- | --- | --- |
| Invoke LATEST directly | LATEST | LATEST |
| Invoke published version 11 | 11 | 11 |
| Alias PROD → version 11, no canary | PROD | 11 |
| Alias PROD 95% v11 / 5% v12 | PROD | 11 or 12 |
| After promoting PROD → version 12 | PROD | 12 |

If callers target PROD yet logs show qualifier **LATEST**, inspect the actual route/trigger/SDK invocation. Conversely, logging only alias name PROD **cannot** prove the candidate received 5%; you must log resolved versionId.

### 11.3. Correlation and Metric Labels

Log **request ID, function name, qualifier, resolved versionId, release ID/commit**, duration, status, and error code. Never dump sensitive payloads, tokens, AccessKeys, or customer data just to debug a canary.

If default monitoring lacks version-level metric labels, add **structured logging/log-based metrics** within cardinality and cost budgets. Always inspect version 11 and version 12 separately instead of hiding them inside a "PROD average."

## 12. Triggers, Custom Domains, and Alias Routing

An alias affects only invocations **referencing that alias**. Triggers and service integrations in FC can be pointed to a specific version or alias.

### 12.1. HTTP Triggers

For HTTP functions:
1. Create an HTTP trigger per FC capabilities.
2. Set **Version or Alias = PROD**, avoiding default LATEST when production requires alias control.
3. Choose proper auth (signature/JWT/bearer or supported scheme); never leave unauthenticated in production for convenience.
4. Confirm live requests through the endpoint show the resolved version matching PROD.
5. After shifting weights, inspect per-version logs/headers and error rates.

**If an HTTP trigger is pinned to version 11**, updating PROD to 12 will not move that trigger's traffic. Always inspect the version/alias field inside the trigger itself.

### 12.2. Custom Domains and Path Routing

FC allows custom domains to map URL paths to specific functions and versions/aliases:

~~~text
https://api.example.invalid/orders/*   -> checkout-handler : PROD
https://api.example.invalid/media/*    -> image-handler    : PROD
https://api.example.invalid/internal/* -> admin-handler    : STAGE (sandbox only)
~~~

**This is a logical example**, not a real domain or full config. When managing custom domains, audit each path route's target version/alias and auth/HTTPS policy. Never accidentally route a public production domain to STAGE or LATEST.

### 12.3. OSS, EventBridge, and Time Triggers

Functions reacting to OSS, EventBridge, MNS, or timers can bind triggers to a version/alias per integration capabilities. However:
- Different trigger types do not share identical UI or semantics.
- Certain **one-way integrated triggers** are configured on the **event source** rather than FC Console.
- Triggers can carry separate invocation permissions and async settings.
- Publishing a new version **does not snapshot triggers**.

In your release checklist, record:
- Event source (bucket, event type, topic, cron).
- Trigger ID/name.
- Selected qualifier/alias.
- Retry, DLQ/destination, and task mode settings.
- Event source permission to invoke the function.
- Test result confirming which version processed a new event.

### 12.4. Do Not Create Duplicate Triggers as an Improvised Canary

Creating **two independent triggers** on the same OSS event type to call version 11 and version 12 risks processing every event twice rather than splitting traffic 95/5. That is not weighted alias routing.

To compare outputs side by side without duplicate side effects, build an intentional **shadow/test copy** architecture with idempotency and isolated downstreams—never equate duplicate triggers with canary routing.

## 13. Synchronous vs. Asynchronous Invocations When Updating Aliases

With **synchronous invocation**, callers wait directly for the response. With **asynchronous invocation**, FC buffers requests into an internal queue for later execution, with configured retries and destinations.

### 13.1. Release Semantics Comparison

| Aspect | Sync HTTP/API | Async/event/task |
| --- | --- | --- |
| When caller receives outcome | Typically after handler completes | Typically on acceptance, processed later |
| Entry points | HTTP trigger, SDK Invoke, custom domain | OSS/EventBridge/timer/async invoke & other integrations |
| Needs right alias? | Yes | Yes, on the invocation/trigger/destination itself |
| Retries | Caller/proxy may retry | FC/event source may retry per config |
| Duplicate side-effect risk | Yes if client retries | Especially high due to source at-least-once semantics |
| Observability | Latency/HTTP status + invocation metrics | Queue delay, task status, retries, DLQ/destinations, eventual completion |
| Rollback effect | New calls follow new routing | No guarantee on already-queued or running work |

**Core takeaway:** When modifying an alias, verify FC routes **new** requests per the new mapping; do not assume already-started executions or queued events magically switch versions. Qualifier binding and version resolution timing depend on API/trigger/task type.

### 13.2. In-Flight Work Is Not Automatically Undone

Suppose version 12 processed 10,000 images and wrote bad metadata before operators rolled back. Pointing PROD back to version 11 **will not fix** those 10,000 records, unsend emitted messages, or undo committed transactions.

You need:
- Results tagged with **release/version**.
- Stored idempotency keys and processing statuses.
- Scripts/procedures to **reconcile/compensate** affected data.
- Dead-letter/failure destinations for unprocessable events.
- Traceable RequestIDs/TaskIDs and executed versions.
- Never blindly replay events with non-idempotent side effects.

### 13.3. Async Settings Live Outside Version Snapshots

In FC 3.0, **async task settings** are not saved inside function version snapshots; they are managed independently at function/alias/version scopes as supported. Before releasing, review:

- Async invocation mode and Task Mode status.
- Request timeout/lifetime and retry limits.
- Success/failure destinations.
- Dead-letter or failed-event handling.
- Concurrency, rate limits, and upstream backpressure.
- Permissions for involved principals to invoke destinations.
- Exact alias/qualifier used by event sources and destinations.

**Do not assume a code rollback rolls back independently changed retry/destination settings.** Version infrastructure/release policies alongside function versions.

### 13.4. OSS Image-Processing Event Example

~~~mermaid
flowchart LR
    OSS["OSS object created"] --> TR["OSS / EventBridge trigger"]
    TR --> ALIAS["FC alias PROD"]
    ALIAS -->|"Stable"| V11["v11 resize"]
    ALIAS -->|"Canary"| V12["v12 resize"]
    V11 --> OUT["OSS output and metadata DB"]
    V12 --> OUT
    OUT --> EV["Downstream consumer"]
~~~

If v12 writes to the same output object key v11 uses, guard against races/overwrites and enforce idempotency. Output keys can include source object version and transform version, or rely on conditional writes/DB uniqueness per your data model.

## 14. Database, Object Schema, and Event Contract Compatibility

Versions and aliases only manage **code routing**; they do not spin up a separate database per version. During canary runs, v11 and v12 usually share ApsaraDB RDS, OSS, topics/queues, and external APIs.

### 14.1. Expand-and-Contract Rule for Schemas

When adding a field needed by v12:

1. **Expand:** add the new column/field in a way compatible with v11, keeping defaults or nullability as required.
2. **Deploy compatible code:** v11 still reads rows written by v12; v12 handles older rows.
3. **Canary v12:** route 1–5% traffic; monitor errors and data consistency.
4. **Promote v12:** shift to 100% while preserving temporary rollback safety.
5. **Contract:** drop old columns/fields only after zero callers/versions depend on them and the rollback window closes.

~~~mermaid
flowchart TD
    DB0["Old schema"] --> EXPAND["Expand schema, keep old fields"]
    EXPAND --> BOTH["v11 and v12 share DB"]
    BOTH --> CANARY["Canary v12"]
    CANARY --> PROMOTE["Promote v12"]
    PROMOTE --> HOLD["Keep schema compatible during rollback window"]
    HOLD --> CONTRACT["Contract, drop old fields after approval"]
~~~

### 14.2. Event Schema Example

A versioned event payload can look like:

~~~json
{
  "eventType": "image.processed",
  "schemaVersion": 2,
  "eventId": "evt-7c29",
  "sourceObjectId": "object-133",
  "sourceObjectVersion": "v3",
  "transformVersion": "resize-v12",
  "status": "SUCCESS",
  "outputKey": "derived/object-133/v3/resize-v12.webp"
}
~~~

**Illustrative payload only.** Older consumers must tolerate additive fields or use intentional schema-aware routing. Never rename mandatory fields in a single release assuming "5% canary makes it safe."

### 14.3. Idempotency on Retries

A business key can be formed as:

~~~text
idempotency_key =
  (source_bucket, source_object_key, source_object_version,
   transformation_type, desired_output_schema_version)
~~~

Which fields belong in the key depends on business semantics: if comparing outputs from both v11 and v12 on the same object, include transformation version. If **only one final published output** is allowed, prevent two versions from overwriting the same destination unpredictably.

**Enforce idempotency** with DB unique constraints, compare-and-swap state transitions, optimistic locking, or checkpoints. Never do a non-atomic "check if exists, then write" because concurrent invocations can arrive simultaneously.

### 14.4. External Secrets and IAM Are Live Dependencies

A version snapshot freezes env vars and execution role config at publish time, yet **RAM role policies** or runtime-fetched secrets can change externally. Never assume version 11 can still roll back cleanly if an old password was revoked or a VPC route was removed. Verify **rollback readiness against live dependencies** before releasing.

## 15. Warm Capacity, Cold Starts, and Alias-Level Scaling Limits

Function Compute scales instances automatically, yet canaries must account for **cold starts** and resource differences between versions.

### 15.1. Why Can a Candidate Look Slow in the First Few Minutes?

A newly published version with no prior traffic may need to:
- Allocate execution environments.
- Download code/layers or container images.
- Start runtimes/handlers and initialize connection pools.
- Establish VPC/OSS/RDS links and load configs.
- Begin serving once instances are ready.

A 1% traffic slice gets far less volume than stable, leaving candidate instances **colder**. When comparing v12's p99 over the first 60 seconds against warm v11, note those test conditions explicitly.

### 15.2. Alias-Bound Elasticity/Minimum Instances Policies

Per FC 3.0 2026 docs, **auto scaling/elasticity policies** are managed at the **alias level**, outside version snapshots. Where supported, configuring **minimum instances** keeps warm capacity ready to reduce cold starts for versions behind the alias.

Verify:
- Which alias holds the policy?
- Which major/canary versions receive warm capacity under the active policy?
- Do quotas/concurrency permit the candidate to scale?
- Does cold-start latency jump noticeably at 0%, 1%, and 5%?
- What is the minimum/provisioned capacity cost during the release window?
- Must policies be adjusted on promote or rollback?

**Do not assume setting one minimum instance on an alias warms both canary and stable proportionally.** Read current docs on alias policy behavior and measure p95 cold starts.

### 15.3. Per-Version Response Time

An illustrative breakdown:

\[
Latency_{\text{total}} \approx T_{\text{queue}}+T_{\text{cold-start}}+
T_{\text{handler}}+T_{\text{downstream}}
\]

If v12 uses more CPU or memory, latency/cost changes even at 5% traffic. During analysis:
- Compare **warm** latencies separately from cold starts.
- Monitor memory/GC, timeouts, and instance concurrency.
- Watch RDS connection counts when FC scales rapidly.
- Compare throughput/errors by resolved version.
- Include minimum instance charges if configured.

### 15.4. Canary and Downstream Saturation

A canary taking 10% traffic while adding **8 extra DB queries per invocation** significantly raises DB load. Look beyond FC error rates and monitor downstreams:

| Dependency | Metrics |
| --- | --- |
| RDS | QPS, connections, slow queries, CPU/IOPS, lock waits |
| OSS | Request errors, latency, object consistency, bucket cost |
| EventBridge/MNS | Queue backlog, retries, DLQ, consumer lag |
| VPC/network | Connection errors, timeouts, bandwidth |
| KMS/Secrets Manager | Token/access errors, API rate/quotas, latency |

## 16. Observing Version-Specific SLOs and Designing Alarms

A release is safe only with **clear stop/rollback criteria**. An aggregate dashboard on alias PROD can mask failures when stable handles 95% and candidate handles 5%.

### 16.1. Mandatory Metrics

| Metric | Why needed? | How to split |
| --- | --- | --- |
| Invocations | Confirms candidate actually receives calls | Major/canary resolved version |
| Error rate | Evaluates logic and platform errors | By version; do not merge into PROD |
| Handler exceptions | Code/dependency bugs | By version + error type |
| Duration p50/p95/p99 | Catches latency regressions | By version + warm/cold if available |
| Cold start duration/count | New candidate may lack warm instances | By version |
| Timeouts / throttles | Quotas/concurrency/networking | By version/alias/region |
| Memory/CPU utilization | Candidate may consume resources differently | By version/instance |
| Async retries / DLQ | Failures can surface asynchronously | By task/trigger/version |
| Business correctness | Valid outputs, orders, checksums | By release ID |
| Downstream saturation | Shared RDS/OSS/queues may bottleneck | By dependency |
| Cost | Higher duration, minimum instances, logs | By release/window where measurable |

Not every metric carries a version label out of the box. You may need **structured logs, Tracing Analysis, or custom metrics**; verify exact metric names and capabilities in current FC/CloudMonitor docs.

### 16.2. Simulated Observation Table

| Time | Canary weight | v11 error rate | v12 error rate | v12 p95 | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| 10:00 | 0% | 0.1% | no data yet | none yet | Direct smoke |
| 10:15 | 1% | 0.1% | 0.1% | 210 ms | Continue once sample sufficient |
| 10:45 | 5% | 0.1% | 0.2% | 225 ms | Continue monitoring |
| 11:15 | 10% | 0.1% | 2.5% | 780 ms | **Rollback** |
| 11:20 | 0% | 0.1% | draining tail | draining tail | Verify routing |

These are **simulated numbers**, not live Alibaba Cloud metrics.

### 16.3. Catching Simpson's Paradox Errors

Suppose v11 takes 95,000 requests at a 0.1% error rate and v12 takes 5,000 requests at a 3% error rate:

\[
Failures_{\text{stable}}=95.000\times0,001=95
\]

\[
Failures_{\text{canary}}=5.000\times0,03=150
\]

\[
ErrorRate_{\text{PROD}}=
\frac{95+150}{100.000}=0,245\%
\]

An aggregate PROD error rate of 0.245% might not trip a coarse alarm, while the candidate is failing **3%**. Always **gate by resolved version** against baseline.

### 16.4. Small Samples and Low Error Rates

At 1%, seeing 30 candidate invocations with zero errors does not prove the true error rate is 0%. Wait for sufficient samples, expand synthetic testing, or shift weights cautiously based on risk.

Never treat p99 over a few dozen requests as sufficient proof. For sensitive transactions, enforce business-level assertions and thorough test suites rather than relying solely on canary statistics.

## 17. CI/CD and Release Permission Separation

A secure pipeline separates who can **build/publish versions** from who can **shift PROD traffic** when change governance requires it.

### 17.1. CI/CD Stages

~~~mermaid
flowchart TD
    C["Commit + code review"] --> B["Build artifact, scan, test"]
    B --> D["Deploy LATEST sandbox/target function"]
    D --> T["Integration + contract + security test"]
    T --> P["Publish immutable version"]
    P --> S["Direct smoke test version ID"]
    S --> APP{"Approval + observability ready?"}
    APP -->|No| STOP["Keep PROD on stable"]
    APP -->|Yes| CAN["Update PROD canary weight 1%"]
    CAN --> MON["SLO + dependency + cost gate"]
    MON --> DEC{"Pass?"}
    DEC -->|No| RB["Rollback PROD, incident record"]
    DEC -->|Yes| NEXT["Increment weights stepwise"]
    NEXT --> FIN["Promote stable 100%"]
    FIN --> POST["Post-release monitoring and cleanup"]
~~~

### 17.2. Internal Release Manifest

~~~yaml
# INTERNAL RELEASE SPEC ONLY, NOT YAML FOR IMPORTING INTO FUNCTION COMPUTE.
release_id: "2026-11-29-checkout-042"
function: checkout-handler
region: "configured-region"
artifact:
  git_commit: "example-commit-sha"
  image_or_code_digest: "sha256:example-digest-from-pipeline"
versions:
  stable: "11"
  candidate: "12"
alias:
  name: PROD
  major: "11"
  canary: "12"
  canary_weight_percent: 5
gates:
  security_scan: pass
  integration: pass
  schema_backward_compatible: true
  downstream_capacity_reviewed: true
rollback:
  alias_major: "11"
  disable_canary: true
  data_compensation_runbook: "runbook-ref"
approval:
  owner: "team-platform"
  change_ticket: "change-ref"
~~~

Digests/commits above are placeholders, not real hashes. Release manifests can live in CI/CD for audit and rollback, and **must never contain passwords, AccessKeys, or private event payloads**.

### 17.3. Checking Alias State Before Modifying

A release pipeline should:

1. **Read current alias mapping** and snapshot version/weights.
2. Confirm the mapping matches expected state (no concurrent release in flight).
3. Use **serialization/release locks**, optimistic concurrency, or compare-and-swap if supported by the API/controller to prevent two pipelines racing on PROD.
4. Apply the weight update via an authorized single operation.
5. **Read back the alias** afterward, confirming major/canary/weight.
6. Verify live resolved versions from actual invocations.
7. Log audit trails: release ID, timestamp, operator, and gate outcomes.

If two teams update alias PROD concurrently, pipeline B can overwrite pipeline A's mapping. Never check state once at the start and assume nothing changed mid-release.

### 17.4. Least-Privilege RAM Permissions

Separate roles:

| Role | Appropriate permissions | Should not hold by default |
| --- | --- | --- |
| Developer | Deploy/test in dev/sandbox | Modify production PROD alias |
| CI publisher | Publish reviewed versions | Update production alias without passing gates |
| Release controller | Read versions/aliases, update authorized aliases | Delete all functions or alter account-wide RAM |
| On-call operator | View metrics/logs and roll back per runbook | Read unneeded plaintext secrets |
| Security/auditor | Inspect audit policies/release metadata | Directly modify production routing |

Exact RAM actions/resources depend on **FC 3.0 OpenAPI and IAM policy specs**; consult docs. Never grant wildcard **`fc:*` / `Resource:*`** just to clear an Unauthorized error in a release pipeline.

### 17.5. IaC and Drift

Function code/config, aliases, triggers, custom domains, and async settings should be managed via supported IaC/Serverless Devs/CI tooling. If an operator edits an alias in the Console during an incident and forgets to update the source of truth, the next pipeline run may push traffic back onto the broken version.

Your runbook must specify:
- Whether emergency Console overrides of IaC state are allowed during incidents.
- Who reconciles source of truth after a rollback.
- Which system is authoritative for the PROD alias.
- Alerts for alias mapping drift.
- Guards preventing pipelines from auto-re-promoting a failed candidate.

## 18. Rollback: Fast for Routing, Never Undoes Data

The ideal rollback **points alias PROD back to the previous major version** and **removes the canary**.

~~~mermaid
flowchart LR
    T["PROD: v11 major + v12 10%"] --> BAD["Error gate fails"]
    BAD --> R["Update PROD: v11 100%, no canary"]
    R --> CHECK["Readback alias + invoke PROD + verify resolvedVersion"]
    CHECK --> MON["Monitor new requests, active tasks, and downstream"]
    MON --> FIX["Fix LATEST, publish v13 rather than editing v12"]
~~~

### 18.1. Practical Rollback Steps

1. Confirm error/gate failure or incident commander directive.
2. Halt the canary weight-progression pipeline and lock releases to avoid overwrites.
3. Read current alias PROD and confirm v11 is the latest known-good version.
4. Update alias to **v11 as 100% major, canary disabled**.
5. Read back the alias immediately to verify.
6. Send a few test invokes **via PROD** and check resolved version.
7. Monitor errors/metrics on new traffic, in-flight tasks, and event retries.
8. Assess already-written side effects; clean up orphans or compensate data per runbook.
9. Keep v12 for forensics; publish v13 when shipping the fix.
10. Record audit logs, RCA, and criteria before attempting another release.

### 18.2. What Does Not Roll Back?

| Item | Reverted by changing alias? |
| --- | --- |
| Code handling **new alias invocations** | Yes, switches back to older published version |
| Completed invocations | **No** |
| DB migrations and written rows | **No** |
| Overwritten/deleted OSS objects | **No** |
| Published messages | **No** |
| External IAM/RAM policies | **Not by default** |
| Custom domain routes pinned to a version | **No** |
| Independently modified trigger/async configs | **No** |
| Third-party side effects, payments | **No** |
| In-flight/already-queued tasks | **Not guaranteed** |

### 18.3. Risks of Deleting Old Versions

Per FC 3.0 docs, do not delete versions still referenced by aliases or triggers. Deleting a version does not clean up all callers automatically; an alias targeting a deleted version throws errors. Check dependencies and maintain a **rollback retention window**.

Keep a set of recent versions and retain at least the current stable release across your SLO rollback window, bounded by organizational policy and service limits.

### 18.4. Old Versions Can Become Unrunnable

If v11 expects:
- A database column that was dropped.
- A secret/token that was revoked.
- A layer/image artifact that was garbage-collected.
- An IAM role whose permissions changed.
- An external API that was deprecated.

then switching the alias back to v11 will fail. Check **rollback readiness** in the release gate against current data and live dependencies.

## 19. Costs of Canaries, Versions, and Aliases

Aliases and published versions structure routing, while releases generate costs through:

- Function invocations and compute duration.
- Instance specs, concurrency, and minimum/reserved capacity per policy.
- SLS logging, observability, tracing, and custom metrics.
- Network egress, VPC/NAT, and downstream services.
- OSS, RDS, MNS/EventBridge requests or data transfer.
- Artifact/image storage and retention where billed.
- CI/CD synthetic tests and canary runs.

**Do not assume creating aliases automatically incurs fees or makes everything free**; check live Function Compute pricing by region, instance type, and usage mode.

### 19.1. Compute Estimation Formula

Suppose:
- Total 100,000 invocations in a period.
- Stable gets 95%, candidate gets 5%.
- Stable averages **250 ms**, candidate **400 ms**.
- Both share the same assumed memory config.

Total invocation seconds:

\[
I_{\text{stable}}=100.000\times0,95\times0,25=23.750\ \text{s}
\]

\[
I_{\text{canary}}=100.000\times0,05\times0,40=2.000\ \text{s}
\]

\[
I_{\text{total}}=25.750\ \text{invocation-seconds}
\]

If all ran on stable at 250 ms:

\[
I_{\text{baseline}}=100.000\times0,25=25.000\ \text{invocation-seconds}
\]

The canary adds roughly **750 invocation-seconds** in this simplified model. **This is not a real dollar bill**: actual prices depend on GB-seconds/CPU, instance type, minimum instances, request charges, discounts, logs, networking, and product billing rules.

### 19.2. Failure Costs Matter Too

A 5% canary writing bad objects or triggering 10x retries can cost far more than extra compute duration. When assessing cost, include:
- Retry multipliers and duplicate work.
- Reconciliation/compensation cost.
- DB/OSS downstream request growth.
- Customer/support overhead from errors.
- Retained provisioned warm capacity after rollback.
- Synthetic traffic and extra logging.

## 20. Security During Function Compute Releases

Versions/aliases form a critical **control plane**: anyone authorized to repoint alias PROD can redirect all production traffic to unreviewed code.

### 20.1. Control Layers

1. **Least-privilege RAM permissions** for publishing versions vs. updating aliases.
2. **Approval + audit** on PROD alias and trigger updates.
3. **Artifact integrity**: reproducible builds, checksums/signatures, SBOMs, and scans.
4. **Environment/secrets**: never log AccessKeys; never embed secrets in source.
5. **Execution role**: scoped strictly to required OSS/RDS/APIs.
6. **Ingress authentication**: HTTP triggers/custom domains must enforce proper auth.
7. **Network/VPC**: allowed connectivity to RDS/OSS/secrets manager.
8. **Side-effect guards**: DB grants, OSS prefixes, event deduplication.
9. **Rollback controls**: only owners/on-call may execute emergency mapping changes.
10. **Post-release audit**: confirm final routing, acting principals, and zero config drift.

### 20.2. Header/Log Leaks

A response header carrying resolved version is not a secret, yet leaks deployment details. If clients do not need it, use internal traces/logs instead of exposing version metadata on public APIs.

Never log:
- Credentials or authorization headers.
- User data or full sensitive payloads.
- Active pre-signed OSS URLs.
- Unneeded personal identifiers in release metrics.

Log request ID, release ID, qualifier, versionId, latency, error class, and a controlled correlation ID.

### 20.3. Canary and Divergent IAM Permissions

Because roles/permissions belong to version snapshots, major and canary versions can carry **different role configs**. A canary might:
- Hit 403 reading OSS.
- Write into an unintended bucket/prefix.
- Fail reaching RDS due to wrong VPC/SG.
- Call unapproved external APIs.

Test permissions on the **actual candidate version** before shifting traffic. Never grant RAM wildcards just to make a canary pass.

## 21. Lab A: Publishing Versions and Switching Aliases Without Canary

**Prerequisites:** Sandbox account with FC enabled and permissions for functions, versions, and aliases; no production triggers or sensitive data. If no sandbox is available, complete via **config modeling and state tables**, explicitly noting it was not run on Cloud.

### 21.1. Preparing the Demo Function

Create a Python event function returning only:
- Success status.
- A behavior/test-release tag.
- Qualifier/versionId from context if supported by the runtime.

Do not connect to live databases or write production objects. Illustrative handler:

~~~python
import json

MESSAGE = "hello-v1"

def handler(event, context):
    service = getattr(context, "service", None)
    return json.dumps({
        "message": MESSAGE,
        "qualifier": getattr(service, "qualifier", "UNKNOWN"),
        "version": getattr(service, "version_id", "UNKNOWN")
    })
~~~

If your FC runtime/SDK context uses different attributes, check the docs and adapt. Never return these metadata fields on public production endpoints unnecessarily.

### 21.2. Steps

1. Create function **release-sandbox** per FC 3.0 guide.
2. Deploy **MESSAGE = hello-v1** to LATEST, run Test Function, and inspect logs.
3. Publish a new version; record the assigned number **v1** (exact ID set by FC).
4. Create alias **PROD** pointing major version to v1, canary disabled.
5. Invoke alias PROD and verify resolved version is v1.
6. Edit LATEST to **MESSAGE = hello-v2** and test LATEST.
7. Publish new version v2; invoke v2 directly.
8. Verify alias PROD **still points to v1** until you explicitly update it.
9. Edit alias PROD major to v2, canary disabled.
10. Invoke PROD and confirm version v2; log the change.
11. Roll back PROD major to v1 and verify the result.
12. Keep v1 intact until all exercises and rollback checks finish.

### 21.3. Observation Table

| Step | LATEST | Published versions | Alias PROD | Version invoked via PROD |
| --- | --- | --- | --- | --- |
| After publishing v1 | hello-v1 | v1 | none yet | — |
| After creating PROD | hello-v1 | v1 | v1 | v1 |
| After editing LATEST | hello-v2 | v1 | v1 | v1 |
| After publishing v2 | hello-v2 | v1, v2 | v1 | v1 |
| After promote | hello-v2 | v1, v2 | v2 | v2 |
| After rollback | hello-v2 | v1, v2 | v1 | v1 |

This table shows **expected logic**, not measurements from a live Alibaba Cloud account.

## 22. Lab B: Weighted Canary and Rollback

Continuing from Lab A. Assume v1 is healthy while v2 fails on a subset of payloads.

### 22.1. Creating a Candidate Version with Controlled Failure

In **sandbox LATEST**, modify the handler to:
- Throw an error on events with **simulateFailure: true**.
- Succeed on other payloads.
- Log versionId to permitted logs.

Never feed malicious events or trigger infinite loops; protect costs/quotas and isolate from other workloads.

Logic example:

~~~python
import json

def handler(event, context):
    payload = json.loads(event.decode("utf-8")) if isinstance(event, bytes) else event
    if payload.get("simulateFailure") is True:
        raise RuntimeError("Sandbox controlled canary failure")

    service = getattr(context, "service", None)
    return json.dumps({
        "status": "ok",
        "resolvedVersion": getattr(service, "version_id", "UNKNOWN")
    })
~~~

This snippet illustrates valid dict/JSON payloads and does not cover all event/SDK shapes. Sandbox only—never deploy intentional faults to production functions.

### 22.2. Shifting Traffic

1. Publish a new candidate version, e.g., v3, after direct testing.
2. Verify PROD major is v1 with no canary before making edits.
3. Open Manage Aliases → PROD → Modify.
4. Set **Canary Release Version = v3**, **Weight = 5%**, keeping major v1.
5. Read back alias config to confirm 95/5.
6. Send test requests **via alias PROD**; record resolved version (not just qualifier).
7. Tally counts landing on v1 vs. v3. Do not expect exact 95/5 over a small batch.
8. Send a share of `simulateFailure` payloads in the sandbox; watch per-version errors.
9. Once the gate fails, **disable canary** and revert PROD to 100% v1.
10. Invoke via PROD again, confirming no new requests hit the candidate after propagation.
11. Log request IDs, before/after alias mappings, rollback decision, and recovery time.
12. Clean up unneeded sandbox resources while retaining versions per lab rules.

### 22.3. Statistical Experiment

Suppose you send 2,000 invocations at 5% weight; expected candidate hits are around **100**. Actual results vary. Report:
- Total invocations.
- Hits per resolved version.
- Observed candidate share.
- Candidate-only errors.
- Candidate vs. stable p50/p95 if sample size allows.
- Time from rollback request to verified alias readback.
- Remaining in-flight/async tasks requiring handling.

Never conclude "5% of users got canary" solely by counting raw invocations.

## 23. Lab C: Triggers and HTTP Routes Must Target the Alias

### 23.1. HTTP Triggers

1. Create an HTTP trigger **in the sandbox** with an appropriate auth mode.
2. Bind the trigger to **alias PROD** instead of LATEST.
3. If using a custom domain, point a test path to function + alias PROD.
4. Call the authorized endpoint and verify versionId via internal logs/headers.
5. Switch alias PROD (v1 → v2) and verify **client URLs need no changes**.
6. Deliberately point another route directly to v1 to confirm updating PROD does not affect it.
7. Restore proper routing and list all other entry points requiring audits.

### 23.2. OSS/EventBridge Triggers

1. Create a sandbox bucket/prefix or test event source.
2. Create the trigger choosing **Version/Alias = PROD** where supported.
3. Emit **one single test event** with an idempotency key.
4. Inspect resolved version and output.
5. Enable a 5% canary and emit controlled test events.
6. Confirm retry/destination/task settings stay independent of version snapshots.
7. Never create duplicate triggers on the same event source targeting two versions unless intentional fan-out is desired.
8. Run cleanup and handle logs/anomalies per policy.

### 23.3. Negative Test Checklist

| Test | Expectation |
| --- | --- |
| HTTP trigger pointing to LATEST | Updating alias leaves that route unchanged |
| Direct Invoke version v1 | Always hits v1 regardless of PROD mapping |
| PROD alias with 5% canary | Both v1 and v2 appear in logs with enough samples |
| Candidate wrong IAM | Candidate version errors; never patch with admin wildcards |
| Candidate incompatible DB migration | Halt release; do not add weight |
| Alias rollback | New alias invocations revert to stable |
| Async queued work | May still be active/retrying; requires reconciliation |
| Deleting a referenced version | Must be rejected per retention/review rules |
| Custom domain path pinned directly to version | Unaffected by PROD updates |
| Canary with 0 samples | Proves neither routing nor quality |

## 24. Case Study: Releasing an OSS Image-Processing Function

### 24.1. Architecture and Requirements

An e-commerce platform runs on Alibaba Cloud:

- Users upload product photos to **OSS**.
- Object-created events route to **Function Compute**.
- The function resizes, creates thumbnails, and writes outputs back to OSS.
- Metadata in **ApsaraDB RDS** marks READY only after valid output is confirmed.
- Dashboards require 99.9% of valid images to complete within target time.
- Developers want to upgrade the resizing library with zero downtime.

~~~mermaid
flowchart TD
    USER["User uploads image"] --> OSS["OSS source bucket"]
    OSS --> EVENT["Event trigger"]
    EVENT --> PROD["FC alias PROD"]
    PROD -->|"Stable major"| V7["Version 7"]
    PROD -->|"Canary 5%"| V8["Version 8"]
    V7 --> OUT["OSS output"]
    V8 --> OUT
    OUT --> RDS["RDS metadata/status"]
    RDS --> API["Spring Boot API reads status"]
~~~

### 24.2. Specific Risks

1. Version 8 may output malformed images while still returning 200.
2. Events can retry; two runs with the same key might overwrite outputs.
3. A corrupt image can OOM the handler.
4. Metadata schema changes can break v7/v8 and the reading API.
5. V8 may need access to an OSS prefix that v7 lacked.
6. Rollback does not delete bad thumbnails already written.
7. With API caching/CDN, users may still see bad outputs after rollback.

### 24.3. Release Design

- Keep v7 as stable; publish v8 after testing 100+ diverse image samples.
- Have v8 write outputs to distinct or staging keys tagged with sourceVersion/transformVersion.
- Use DB unique constraints on operation IDs to prevent duplicate side effects.
- Canary v8 at 1%, checking output checksums/dimensions/formats alongside error rates.
- Step up 5→10→25→50% once sample counts and image QA pass.
- If p95 or business correctness fails, disable canary and hold v7.
- Run a reconciliation job to locate bad v8 outputs and regenerate them cleanly.
- After promotion, retain v7 for the rollback window and delay contracting the schema.

**Case takeaway:** For object-processing workloads, output correctness and idempotency matter just as much as HTTP error rates and latency. A canary with zero exceptions can still produce corrupt data.

## 25. Version and Alias Troubleshooting

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| Publish version does nothing | LATEST unchanged from last published version; missing permissions | Check code/config diff and RAM |
| Published version runs old code | Published before deploying to LATEST, or wrong region/function | Inspect version snapshot and release logs |
| Updated PROD yet requests still hit v1 | Trigger/custom domain/direct invoke targets pinned version or LATEST | Check qualifier at every entry point |
| 5% canary shows only v1 | Too few samples, traffic bypasses alias, aggregated metrics | Read back alias, check resolved version, sample size |
| Canary traffic split looks inaccurate short-term | Probabilistic routing, short window, retries | Wait for larger sample and inspect per-call logs |
| Alias still points to v1 after publishing v2 | Publishing does not auto-update aliases | Explicitly update alias major/canary |
| V2 logs qualifier PROD while thought on v1 | Logging only qualifier instead of resolved versionId | Log/return resolved versionId |
| New version has no trigger | Triggers are excluded from version snapshots | Bind trigger to proper alias/version |
| Custom domain still runs LATEST | Misconfigured path route mapping | Review route version/alias |
| Rolled back yet DB errors persist | Schema/side effects do not auto-revert | Reconcile data/migrations |
| Old version fails after rollback | External secrets/RAM/VPC/dependencies changed | Test rollback readiness |
| Async tasks still run v2 | Already queued/running work, qualifier semantics | Check task statuses, retries/destinations |
| Candidate p99 spikes | Cold starts, CPU/memory, VPC init, downstreams | Compare warm/cold + resource config |
| Candidate gets 403 OSS | Mismatched execution role/policy | Inspect version snapshot role and RAM |
| FC throttles when ramping canary | Concurrency/quotas/elasticity policy | Review alias policy and quotas |
| Cannot delete version | Referenced by alias/trigger or legacy FC 2.0 migrated object | Inspect references and compatibility |
| Deleting version breaks PROD | Alias still pointed to deleted version | Restore mapping and fix retention policy |
| Two pipelines overwrite alias | Releases not serialized | Locking/optimistic concurrency and auditing |
| Monitoring lacks version split | Logs/metrics missing resolved version | Add structured logs and custom dashboards |

### 25.1. Isolation Flowchart

~~~mermaid
flowchart TD
    A["Error after FC release"] --> B{"Did request enter right alias PROD?"}
    B -->|No| C["Check trigger, custom domain, SDK qualifier"]
    B -->|Yes| D{"Does resolved version match expectation?"}
    D -->|No| E["Read back alias major/canary/weight, pipeline drift"]
    D -->|Yes| F{"Code, performance, or data error?"}
    F -->|Code| G["Roll back alias, inspect stack traces and tests"]
    F -->|Performance| H["Cold starts, instance concurrency, downstreams"]
    F -->|Data| I["Halt release, reconcile DB/OSS/events"]
    G --> J["Validate new requests + audit"]
    H --> J
    I --> J
~~~

Never respond to every release issue by bumping memory or granting RAM wildcards. Pinpoint the exact entry point, resolved version, snapshotted config, and downstream dependency.

## 26. Reasoning Exercises

### 26.1. Exercise A — Version Published Yet Users See Unreleased Code

Ops published version 8 and pointed alias PROD to version 7. However, the production HTTP trigger still targeted LATEST; once a developer deployed to LATEST, users hit unapproved features.

**Question:** Why didn't the alias protect production? **Hint:** Requests bypassed PROD; point the trigger/custom domain to the alias and verify qualifiers.

### 26.2. Exercise B — 5% Canary Has 100 Error-Free Invocations

You observe 100 candidate requests with zero errors and want to promote to 100%.

**Hint:** Small samples do not prove safety; consider confidence intervals, payload diversity, p95/p99, business correctness, downstream saturation, concurrency/cold starts, and observation duration.

### 26.3. Exercise C — Code Rolled Back, Corrupt Data Remains

V8 produced bad objects and marked metadata READY. Even after flipping the alias back to v7, users keep seeing errors on processed images.

**Hint:** Rollback only changes code for new invocations; quarantine/repair v8 outputs, run idempotent replay, purge caches, and audit the DB.

### 26.4. Exercise D — Unable to Roll Back to v7 After Promotion

A DB migration dropped a column that v7 reads.

**Hint:** Follow expand-contract migrations, keep schema compatibility throughout the rollback window, and test the old version before promoting aliases.

### 26.5. Exercise E — Triggers Accidentally Doubled

A developer created a new OSS trigger targeting v8 alongside the old trigger targeting v7, thinking that gave a 50/50 canary.

**Hint:** If both triggers match every event, work runs twice. Use one trigger targeting a weighted alias where supported, or build an intentional router.

### 26.6. Exercise F — Candidate Slow Due to Cold Starts

V8 has 0% errors, yet higher p95 than v7 while taking only 1% traffic.

**Hint:** Separate cold vs. warm runs, compare bootstrap dependencies, gather enough samples, and review alias minimum-instance/elasticity settings before blaming code regressions.

### 26.7. Exercise G — Alias Updated Twice Simultaneously

Pipeline A switches PROD v7→v8 at 5%; pipeline B immediately switches PROD v7→v9 at 10%.

**Hint:** Release race condition; enforce release locks/approvals/expected-state checks, auditing, and rollbacks grounded in live state rather than pipeline A's intent.

## 27. Pre- and Post-Production Release Checklist

- [ ] Right FC 3.0 function, region, account, and environment.
- [ ] LATEST holds tested code/config; production never invokes LATEST accidentally.
- [ ] New published version is immutable; version number, commit SHA, artifact digest, and config diff recorded.
- [ ] Candidate runtime, layers, env vars, VPC, storage, and RAM role verified.
- [ ] Triggers and async task settings inspected **separately** because they sit outside version snapshots.
- [ ] HTTP trigger/custom domain/event sources/SDKs invoke via alias PROD.
- [ ] Pre-release PROD major/canary/weight saved as rollback target.
- [ ] Candidate tested directly by version before receiving live traffic.
- [ ] Database/schema/event/OSS backward compatibility verified.
- [ ] Event handlers enforce idempotency and have data compensation paths for side effects.
- [ ] Least-privilege RAM for publishers and release controllers, with approvals/audits.
- [ ] Appropriate canary weights, observation windows, and sample-size gates defined.
- [ ] Metrics/logs/traces split by qualifier **and resolved versionId**.
- [ ] Dashboards track candidate errors/timeouts/p95/p99/cold starts, not just aggregate PROD.
- [ ] Downstream alerts cover RDS, OSS, EventBridge/MNS, and costs.
- [ ] Alias elasticity/minimum-instance policies and quotas reviewed.
- [ ] Mechanism ready to halt weight increases when errors appear.
- [ ] Rollback restores PROD to 100% stable, disables canary, and verifies via readback.
- [ ] On-call understands in-flight/queued tasks and side effects do not auto-revert.
- [ ] Published stable version remains intact and compatible with live dependencies.
- [ ] No parallel pipeline can auto-re-promote a failed candidate after rollback.
- [ ] Post-release monitoring held long enough and release outcomes recorded.
- [ ] Version retention and cleanup never delete active alias/trigger targets.
- [ ] Reviewed cost impacts across FC, logs, minimum instances, networking, and downstreams.

## 28. Official Documentation and Version Notes

The Alibaba Cloud guides below were verified for **Function Compute 3.0** as documented in 2026. Before Console/API changes, re-verify latest details per account, region, and product:

1. [Manage versions](https://www.alibabacloud.com/help/en/functioncompute/manage-versions) — immutable published versions, snapshot scope, triggers/async settings outside snapshots, version deletion notes.
2. [Manage aliases](https://www.alibabacloud.com/help/en/functioncompute/manage-aliases) — major version, canary release version, weights, rollback, and alias-bound configs.
3. [Use versions and aliases to implement canary release](https://www.alibabacloud.com/help/en/functioncompute/use-versions-and-aliases-to-implement-canary-release) — testing LATEST, publishing versions, canary splits, qualifier/versionId, and synchronous response headers.
4. [Function Compute 3.0 vs 2.0 compatibility](https://www.alibabacloud.com/help/en/functioncompute/feature-updates-in-function-compute-3) — function-level versions/aliases and legacy migration notes.
5. [Manage triggers](https://www.alibabacloud.com/help/en/functioncompute/manage-triggers) — trigger lifecycle, event sources, and one-way integration notes.
6. [Configure HTTP trigger](https://www.alibabacloud.com/help/en/functioncompute/configure-an-http-trigger-for-a-function-and-invoke-the-function-by-using-http-requests) — HTTP trigger Version or Alias, auth, and invocation.
7. [Configure custom domain names](https://www.alibabacloud.com/help/en/functioncompute/configure-custom-domain-names) — path routing to function/version/alias.
8. [Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) — async invoke, destinations, event processing, and monitoring.
9. [Asynchronous tasks](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task) — task mode, retries, task IDs, and task states.
10. [Alibaba Cloud Function Compute user guide](https://www.alibabacloud.com/help/en/functioncompute/user-guide-new) — distinguishing FC 3.0 vs. FC 2.0, Console, and operations.

**Legacy API note:** Some online API snippets still show **FC 2.0** service-level paths, such as `serviceName` in alias APIs. Never adopt them as FC 3.0 schemas without verifying actual OpenAPI/SDK versions. Policy YAML examples in this lesson are design models, **not valid templates for direct import**.

**Conclusion:** Published **versions** preserve immutable function snapshots; **aliases** provide stable entry points; **canary weights** let you expose a slice of calls to new code and monitor before promoting. Safe releases require verifying every trigger/route points to the alias, measuring by resolved version, keeping data and side effects compatible, guarding PROD update rights, sizing warm capacity, and maintaining rollback readiness. Switching an alias restores routing for new invocations, yet cannot undo written database rows, OSS objects, or queued asynchronous tasks—making releasing an **end-to-end change-control workflow**, not a single click on Publish.
