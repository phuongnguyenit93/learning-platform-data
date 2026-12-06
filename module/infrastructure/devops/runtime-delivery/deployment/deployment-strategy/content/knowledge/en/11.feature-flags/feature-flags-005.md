# Choosing Safe Default Values When the Flag Management Service Is Unreachable

> **Chapter:** Feature Flags  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing Recreate, Rolling Update, Blue-Green, and Canary deployment strategies by downtime, resources, and risk level. Learners practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or the cloud.

## Learning Objectives

After this lesson, learners can:

1. Distinguish the flag management service (control plane) from the in-application flag evaluator (evaluation/data plane).
2. Choose fallback values based on the impact of enabling or disabling a feature rather than defaulting every flag to `false`.
3. Distinguish fail-open, fail-closed, last-known-good, and code defaults.
4. Design caching, TTLs, bootstrapping, and behavior when flag configs are stale or missing.
5. Keep applications serving safely when unable to reach the flag management service.
6. Build telemetry, network-fault tests, and runbooks for feature flag incidents.
7. Recognize when feature flags are unsuitable substitutes for authorization or independent emergency kill switches.

## 1. The Problem: Flag Management Services Can Become Unreachable

Feature flags allow changing application behavior without re-releasing binaries or images. Operations teams can enable a new feature for a cohort, shut off a buggy flow, or vary behavior by environment.

However, the flag management service is itself a dependency. It can fail due to:

- Network outages, DNS failures, or routing issues.
- Expired TLS certificates or authentication errors.
- Overload, rate limiting, or timeouts on the flag service.
- SDK failing to fetch configuration at startup.
- Local cache loss after Pod restarts.
- Malformed or schema-incompatible config snapshots.
- Interrupted configuration update pipelines.

If an application calls the flag service synchronously on every request, an outage in this dependency can cascade across the entire API. If the application evaluates locally without proper fallbacks, caches, or safety rules, disconnect behavior becomes unpredictable.

**Core design question:** when the latest flag state cannot be fetched, what configuration should the application use to minimize risk to users, data, and the system?

No single default fits all flags. Disabling a flag is usually safe for an optional experimental feature, yet harmful if the flag gates a mandatory workflow. Enabling a flag may sustain business operations, or it may trigger uncontrolled writes and side effects.

## 2. Distinguishing the Control Plane from the Evaluation Plane

### 2.1. The Flag Service Should Not Sit on the Request Path

A common architecture consists of:

- **Control plane:** UI/API managing flags, rules, targeting, rollout percentages, auditing, and config distribution.
- **SDK or in-app evaluator:** fetches config snapshots, caches them, and evaluates flags locally against request/user/tenant context.
- **Application:** uses evaluation results to select code paths.

Diagram:

```mermaid
flowchart TD
    O[Operator / Release pipeline] --> CP[Feature flag control plane]
    CP -->|Config update / stream / polling| SDK[SDK and local evaluator]
    SDK --> Cache[Snapshot cache]
    R[Request + user/tenant context] --> APP[Application]
    Cache --> SDK
    SDK -->|Flag value + reason| APP
    APP --> DEP[Database / Queue / Services]
    CP -. unavailable .-> SDK
    SDK -. last-known-good / default .-> APP
```

When the control plane disconnects, the SDK continues evaluating from the local snapshot, eliminating network dependency on the request serving path.

If every request synchronously queries a remote flag API, application latency and availability become directly coupled to that service. For frequently evaluated flags, prioritize local evaluation or explicitly bounded caching.

### 2.2. Handling Two Distinct Failure Modes Separately

| Scenario | Impact | Typical Appropriate Handling |
| --- | --- | --- |
| Control plane unreachable, SDK still holds snapshot | New changes cannot arrive; local evaluation continues | Use last-known-good within data-age policy |
| SDK has never fetched config | No snapshot available to evaluate | Use declared code default or block startup if config is mandatory |
| Cache lost after restart | New Pod lacks recent config | Bootstrap from safe snapshot or code defaults |
| Downloaded config invalid | Risk of applying broken/partial state | Retain last valid snapshot, reject broken snapshot |
| SDK evaluation error | Application cannot determine flag result | Use per-flag fallback and record evaluation error |
| Control plane up but flag data wrong | Syntactically valid yet business-hazardous values | Validation, reviews, auditing, and config rollback |

**Do not conflate "unreachable" with "`flag=false`."** Those are distinct states and must be observed separately.

## 3. Choosing Defaults by Per-Flag Risk

### 3.1. First Rule: Define Exact Flag Semantics

Before picking a default, answer:

1. What does the system do when the flag is on?
2. What does the system do when the flag is off?
3. If the wrong value runs for 30 minutes, what is the worst consequence?
4. Which behavior preserves data, access boundaries, and safe availability?
5. Can you recover simply by flipping the flag, or will irreversible side effects occur?

Avoid vague names like `new_behavior` or double-negative flags. Names should describe the enabled behavior, such as `enable_new_checkout`, `use_new_search_index`, or `enable_bulk_export`.

### 3.2. Fallback Selection Matrix

| Flag Type | When Enabled | When Disabled | Common Fallback Consideration | Rationale |
| --- | --- | --- | --- | --- |
| Unstable new feature | Runs new code path | Keeps legacy behavior | Disabled | Limit blast radius when latest state is unknown |
| Optional performance optimization | Uses new cache/algorithm | Uses stable path | Disabled if old path remains safe | Prefer correctness over unverified optimization |
| Resource-heavy task | Allows large exports/batches | Rejects or defers task | Disabled or throttled | Prevent resource exhaustion |
| Business-critical capability | Allows core workflow | Workflow disabled | May default enabled if proven safe | Disabling could interrupt core business |
| Kill switch to stop risky work | Permits work (if enable-oriented) | Halts work | Choose clear polarity; maintain independent emergency path | Disconnected control plane cannot deliver a fresh disable command |
| Access/security rule | Grants access | Denies access | Deny when undetermined | Never open access because a dependency failed |
| Migration or new data writes | Writes new schema/format | Preserves old format | Usually off if old code remains compatible | Avoid writing records unreadable by older code |
| UI experiment | Shows new variant | Shows current experience | Disable new variant | Keep user experience stable |

This table provides guidance, not rigid rules. Safe values depend on exact consequences and whether legacy behavior remains viable.

### 3.3. `false` Is Not Always Fail-Safe

Examples:

- `enable_new_payment_flow=false` routes users back to the proven legacy checkout.
- `disable_recommendation_engine=false` keeps the engine running and can overload the system. Negated names invite default mistakes.
- `allow_sensitive_export=true` opens a sensitive action when the evaluator errors.
- `enable_legacy_writer=false` accidentally shuts off the sole working write path.

Document the **end behavior** of each value rather than writing bare `true`/`false`. Flag documentation should record owner, purpose, default state, on/off consequences, and expiration.

### 3.4. Separating Feature Flags from Authorization

Feature flags control product releases and runtime behavior. They must never be the sole authority deciding whether a user can read, modify, export, or delete data.

If the flag service fails:

- Permission decisions must still rely on trusted authorization policies.
- When permissions cannot be verified, sensitive operations should usually be denied (fail-closed).
- Never default to "allow" just to keep the application moving.
- A flag may gate whether a feature is active after authorization succeeds, but it never replaces access checks.

## 4. Fail-Open vs. Fail-Closed

### 4.1. Defining by Protected Action

- **Fail-open:** when state cannot be determined, allow the action or take the less restrictive direction.
- **Fail-closed:** when state cannot be determined, deny or disable the action under consideration.

Neither maps universally to `true` or `false`. Identify the exact protected action.

For `enable_bulk_export`:

- Fail-open: evaluator errors permit exporting.
- Fail-closed: evaluator errors block exporting.

For `enable_legacy_read_path`, "fail-closed" interpreted blindly as `false` would disable the stable read path. Evaluate flag semantics before labeling.

### 4.2. Choosing by Sensitivity

| Action | Handling When Flag State Is Unknown |
| --- | --- |
| Sensitive data access | Independent authorization; deny if permissions cannot be verified |
| Writing under new schema | Do not open new write path until compatibility is verified |
| Sending emails, webhooks, or payments | Avoid unintended side effects; rely on idempotency and business rules |
| Optional UI features | Keep existing UI/behavior stable |
| Resource-intensive features | Throttle or disable extra work |
| Core workflows with proven fallback | Proceed via legacy path |
| Emergency stop switch | Independent control channel not solely dependent on the failing control plane |

### 4.3. Design Per Flag—No Single Global Default

An application holds flags spanning different risk tiers. A single global SDK fallback can push an entire application into broken behavior during an outage.

Declare fallbacks alongside flag declarations/evaluations:

- Reviewed alongside application code.
- Tailored per flag.
- Returned by the SDK when config is missing or evaluation fails.
- Logged with evaluation `reason` distinguishing remote config, cache, or default.
- Consistent across callers via shared definitions rather than ad-hoc caller defaults.

## 5. Last-Known-Good: Using the Most Recent Valid Configuration

### 5.1. Concept

**Last-known-good (LKG)** is the latest flag snapshot successfully downloaded, validated, and accepted. When the control plane becomes unreachable, the SDK keeps evaluating against this snapshot instead of immediately resetting every flag to code defaults.

Example:

1. At 10:00, the SDK downloads and validates snapshot revision 42.
2. At 10:05, the control plane loses connectivity.
3. The application keeps evaluating flags using revision 42.
4. Once connectivity returns, the SDK downloads the new revision, validates it, and swaps snapshots.

LKG softens short outages. However, snapshots hold historical state: if a flag was enabled prior to the outage and operators later try to disable it due to a bug, disconnected SDKs keep running the enabled state.

Hence LKG requires **maximum data age bounds** and dedicated policies for high-risk flags.

### 5.2. TTL and Max Staleness

Distinguish:

- **Refresh interval:** how often the SDK tries to fetch updates.
- **TTL/freshness:** window during which a snapshot is considered current.
- **Max staleness:** maximum age allowed for serving stale snapshots when disconnected.

Cache TTL does not have to equal max staleness. You might refresh every 30 seconds, accept LKG for up to 30 minutes, and then shift to per-flag fallbacks or degraded mode.

| Snapshot Age | Suggested Behavior |
| --- | --- |
| Fresh | Use current snapshot, continue background refresh |
| Past refresh interval, within max staleness | Keep LKG, log warning, retry with backoff |
| Beyond max staleness | Apply per-flag fallback; optionally restrict features |
| No valid snapshot available | Use code default; if mandatory for safety, stop serving affected flows |

Time bounds must reflect risk and flag churn rate. UI flags tolerate older snapshots longer than flags governing data writes or access restrictions.

### 5.3. Atomic Snapshot Updates

Never overwrite cached flags piecemeal. If a download breaks halfway, the app can evaluate an inconsistent mix of old and new flag revisions.

A safe update flow:

1. Download the full snapshot or a complete delta revision.
2. Check schema, version, signature/integrity if present, and publish timestamp.
3. Validate data types, targeting rules, and flag values.
4. Stage the snapshot in a temporary buffer.
5. Only swap to the new snapshot atomically once every check passes.
6. Retain the prior snapshot for recovery if post-update evaluation fails.

Never treat an empty or corrupted snapshot as valid config.

### 5.4. Where to Store Cache

| Storage Option | Advantages | Risks / Considerations |
| --- | --- | --- |
| In-memory inside SDK | Fast evaluation, no per-request network hop | Lost on process restart |
| Local file snapshot | Survives process restarts on same filesystem | Ephemeral Pods may lose files; needs atomic writes and file permissions |
| Persistent volume | Survives Pod restarts/reschedules depending on storage | Needs consistency, mount, and permission management |
| Local sidecar/agent | Isolates refresh from app request path | Adds dependency and lifecycle monitoring |
| Bootstrap config bundled with release | Available immediately at first startup | Can become stale; must be versioned and reviewed per release |

Never store secrets or unnecessary sensitive data in flag snapshots. Snapshots should contain only required evaluation rules with bounded permissions and retention.

## 6. Fallback Policy Across the Application Lifecycle

### 6.1. Initial Startup

When the SDK has no snapshot yet:

1. Initialize the evaluator with declared code defaults.
2. Begin fetching config from the control plane with retries.
3. Apply the snapshot only after validation succeeds.
4. Report readiness according to actual serving capability.
5. Record that the app is using code defaults; never pretend remote config succeeded.

If a flag is mandatory for safe operation and lacks a valid fallback, the app may stay unready for the affected routes or fail startup. Do not block the entire service simply because an optional UI flag failed to load.

### 6.2. Runtime Disconnection

- Continue local evaluation using LKG within policy limits.
- Never fall back to synchronous remote calls on every request.
- Retry with exponential backoff and jitter to avoid retry storms.
- Monitor snapshot age and connectivity state.
- Past max staleness, transition to per-flag fallbacks.
- If an emergency shutoff is needed, use an independently rehearsed override channel.

### 6.3. Connectivity Recovery

- Re-authenticate the connection identity.
- Download the new snapshot/version.
- Validate the entire payload before applying.
- Swap snapshots atomically.
- Record config revision, timestamp, and source.
- Monitor error rates after flag values update.
- Do not replay past side effects solely because a flag flipped, unless workflows are explicitly idempotent.

### 6.4. Corrupt New Snapshots

If a new snapshot has an unsupported schema, mistyped flag, or invalid rule:

- Reject the broken snapshot.
- Keep the valid LKG within max staleness.
- Emit clear errors including revision and source.
- Never wipe a valid cache just because a refresh failed.
- If LKG expires, drop to code defaults or degraded mode per policy.

## 7. Explicit Fallback Declaration Examples

### 7.1. Flag Policy Table

Example documentation config in a repository (illustrative values):

```yaml
flags:
  enable_new_checkout:
    default: false
    stale_policy: last_known_good
    max_staleness: 15m
    owner: payments
    impact: high
    fallback_reason: keep_legacy_checkout

  enable_bulk_export:
    default: false
    stale_policy: default_after_max_staleness
    max_staleness: 5m
    owner: data-platform
    impact: high
    fallback_reason: avoid_resource_exhaustion

  enable_recommendations:
    default: false
    stale_policy: last_known_good
    max_staleness: 60m
    owner: discovery
    impact: low
    fallback_reason: keep_optional_feature_disabled
```

This is a documentation pattern, not a universal provider schema. Fields like `owner`, `impact`, and `fallback_reason` aid reviews; the evaluator or policy engine must implement matching enforcement.

### 7.2. Caller Evaluation with Explicit Default

Pseudocode:

```text
result = flags.evaluate(
    key = "enable_new_checkout",
    context = request_context,
    default = false
)

if result.source == "code_default":
    emit_counter("flag_fallback_total", flag="enable_new_checkout")

if result.value:
    run_new_checkout()
else:
    run_legacy_checkout()
```

Implications:

- Callers specify a reviewed default.
- Evaluation returns both value and source/reason.
- The app knows whether values came from remote snapshot, LKG, or code default.
- The legacy path is only usable if kept compatible and maintained.

API names and result fields vary by SDK. Verify your SDK's contract; pseudocode is not vendor-specific syntax.

### 7.3. Do Not Use Fallbacks to Hide Config Errors

Avoid swallowing exceptions like this:

```text
try:
    value = remote_flag_service.get("enable_new_checkout")
except:
    value = false
```

and discarding all error details. Doing so silently runs wrong behavior and blurs genuine `false` values with connectivity failures.

When falling back, capture or return at least:

- Selected value.
- Value source: remote, cache/LKG, code default, or emergency override.
- Snapshot revision and age if available.
- Fallback reason: timeout, connection refused, invalid config, unknown flag, or SDK error.
- Frequency and duration of degraded state.

## 8. Emergency Flags and the Stale Configuration Problem

### 8.1. Why Kill Switches Need an Independent Control Path

Suppose a new feature corrupts data and operators must shut it off immediately. If apps only receive updates via the control plane while the control plane is unreachable, instances running LKG will keep the flag turned on.

Therefore, high-impact operations need an **emergency override** with an independent distribution channel, such as:

- Audited, controlled operational config per cluster/region.
- Strongly authenticated local admin/agent mechanism with bounded scope.
- A gateway-level or dependency-level kill switch blocking side effects.
- Mechanisms to halt consumers/workers or block routes independently of the flag control plane.

Independent channels must be secured, audited, and rehearsed. Never expose an unauthenticated public endpoint just for emergency toggles.

### 8.2. Evaluation Precedence Order

A typical order:

1. **Valid emergency override:** authenticated, scoped, time-bound emergency command.
2. **Validated fresh snapshot:** current configuration from control plane.
3. **Last-known-good:** latest valid snapshot within max staleness.
4. **Code default:** application-reviewed fallback.
5. **Restricted/degraded mode:** when no safe path exists to continue a specific operation.

Precedence must be explicit. For instance, an emergency "disable" override must outrank a stale snapshot holding the feature enabled. Never leave overrides active indefinitely; enforce TTLs, owners, and audits.

### 8.3. Never Make a Flag the Sole Data Protection Switch

If a feature can delete data, charge payments, or perform irreversible work, stack multiple defenses:

- Independent authorization and validation.
- Idempotency keys, transactions, and database constraints.
- Rate limits or quotas.
- Circuit breakers and kill switches at appropriate layers.
- Audit logs and reconciliation capabilities.
- Backup/restore or compensation procedures.

Feature flags select code paths; they do not replace data and business safeguards.

## 9. Impact on Readiness, Liveness, and Serving Availability

### 9.1. Do Not Let Control Plane Failures Trigger Liveness Restarts

If a liveness probe calls the flag service, any control plane disconnect restarts every Pod even though the process and local snapshots are working fine.

Generally:

- Liveness checks whether the process can keep running.
- Readiness indicates whether the app can serve permitted flows.
- Flag provider health belongs in dedicated metrics/health checks.
- Losing the control plane should not fail liveness while local evaluation works.

### 9.2. Readiness Depends on Flag Criticality

| Flag Type | Behavior When Provider Down | Suggested Readiness |
| --- | --- | --- |
| Optional UI/feature | Uses fallback or LKG | Service stays Ready |
| New flow with legacy fallback | Uses proven legacy path | Service stays Ready if fallback is healthy |
| Core workflow without safe fallback | Declines affected operation | Mark affected component/route unready or return controlled errors |
| Sensitive access control | Independent authorization; denies when unverified | Service stays Ready while specific action is denied |
| Data migration write flag | Blocks new write path when state unverified | Maintain approved safe write flow |

Avoid tying whole-service readiness to the control plane when most requests can still be served safely using LKG or defaults.

## 10. Observing and Alerting During Fallbacks

Applications must tell operators not only the flag value, but **why** it was selected.

### 10.1. Recommended Metrics

| Metric | Meaning |
| --- | --- |
| `flag_evaluation_total` | Evaluation count by flag and outcome |
| `flag_fallback_total` | Count of fallback usages |
| `flag_provider_connected` | Control plane connectivity status |
| `flag_snapshot_age_seconds` | Age of active snapshot |
| `flag_snapshot_revision` | Current config revision |
| `flag_config_rejected_total` | Snapshots rejected during validation |
| `flag_evaluation_error_total` | Evaluation errors by error type |
| `flag_emergency_override_active` | Whether an emergency override is active |

Restrict labels to bounded-cardinality dimensions such as service, environment, controlled flag key, and source. Never attach `userId`, `tenantId`, or `requestId` as metric labels. Use controlled logs/traces when investigating specific cohorts.

### 10.2. Suggested Alerts

- Control plane disconnected longer than allowed threshold.
- Snapshot age crosses warning or max-staleness threshold.
- Sudden spike in evaluations hitting code defaults.
- New snapshots being rejected.
- Critical flags running on LKG for too long.
- Emergency overrides activated or nearing expiration.
- Instances within one service running unintended differing revisions.

### 10.3. Explainable Evaluation Logs

A useful log record can contain:

```json
{
  "service": "catalog-api",
  "flag_key": "enable_new_search",
  "value": false,
  "source": "last_known_good",
  "reason": "provider_timeout",
  "snapshot_revision": 42,
  "snapshot_age_seconds": 180,
  "environment": "production"
}
```

This is illustrative data. Never log PII or secrets. Because flag evaluations happen at high frequency, apply sampling or aggregation to avoid cost bloat and log noise.

## 11. Failure and Edge-Case Testing

Do not test only when the control plane is healthy. Simulate failures before relying on fallbacks in production.

| Test Case | Expected Result |
| --- | --- |
| Control plane times out for minutes | Local evaluation continues from LKG |
| DNS fails to resolve | Retries use backoff; request path stays unblocked |
| SDK starts with no network | Code default or bootstrap snapshot used per policy |
| Pod restarts while control plane is down | Valid snapshot restored if persisted; otherwise reviewed defaults used |
| New snapshot fails schema validation | Snapshot rejected, valid LKG retained |
| Flag does not exist | Returns flag-specific default with reason `unknown_flag` |
| Snapshot exceeds max staleness | Defined fallback or degraded mode activates |
| Control plane recovers after outage | Snapshot downloaded, validated, and swapped atomically |
| Concurrent refreshes | Older snapshots never overwrite newer ones or mix states |
| Emergency override enabled | Valid override takes precedence and logs audit |
| Clock skew | Snapshots/overrides not blindly accepted based on skewed timestamps alone |
| SDK evaluation throws exception | Caller receives declared fallback and error metric increments |

### 11.1. Testing Offline Startup

1. Block network connectivity from Pod to control plane.
2. Start a fresh Pod with empty cache.
3. Verify critical flags return expected code defaults.
4. Check readiness against actual serving ability.
5. Send requests to both legacy flows and optional features.
6. Verify logs show `source` as `code_default`.
7. Restore networking and confirm new snapshots apply after validation.

### 11.2. Testing Stale Cache

1. Load snapshot revision N.
2. Cut connection to control plane.
3. Toggle flag values in the test environment to simulate an operator rollback.
4. Observe the app continuing to use revision N.
5. Measure time until max staleness expires.
6. Confirm per-flag fallback triggers past max staleness.
7. Verify alerts and emergency overrides.

This test is crucial for kill switches: without an independent control path, an enabled flag can stay active even after an operator tries to turn it off.

## 12. Runbook When the Flag Service Disconnects

### Step 1 — Determine Scope

- Is the control plane down regionally or in one cluster only?
- Which SDKs are affected?
- Which instances hold valid snapshots, and at what revision/age?
- Is evaluation running locally or hitting remote calls per request?
- Are any critical flags currently running on LKG/defaults?

### Step 2 — Assess Active Behavior

- Compare flag `source`/`revision` across instances.
- Identify flags affecting data writes, payments, exports, and permissions.
- Check which flags exceeded max staleness.
- Confirm whether fallbacks route the app onto compatible code paths.

### Step 3 — Mitigate Risk

- Pause rollout expansion if candidates rely on un-updated flags.
- Disable or throttle risky jobs via an approved emergency override.
- Maintain proven legacy flows.
- Restrict irreversible operations if flag states cannot be verified.
- Do not bulk-change defaults without understanding each flag's impact.

### Step 4 — Restore the Control Plane

- Check DNS/TLS/authentication/network.
- Verify control plane and config sources share consistent revisions.
- Let SDKs refresh with backoff retries.
- Validate snapshots before applying.
- Monitor revisions and sources across instances.
- Re-check business metrics once flag values update.

### Step 5 — Post-Incident Closure

- Confirm no instances remain on expired snapshots outside policy.
- Confirm emergency overrides are resolved or expired.
- Reconcile operations executed during degraded mode.
- Record timeline, root cause, impact, and preventive actions.
- Add fault-injection tests for any uncovered failure paths.

## 13. Common Design Mistakes

1. **Defaulting every flag to `false`.** Turning off some flags breaks core workflows or removes the only fallback path; choose by behavior and risk.
2. **Calling the control plane synchronously per request.** An outage turns into broad failure and latency spikes; prefer local evaluation/caching.
3. **No LKG age limit.** Stale configs can hold a hazardous feature active indefinitely.
4. **Clearing cache on refresh errors.** A brief network blip wipes good snapshots; replace snapshots only after validation.
5. **Applying partial snapshots.** An instance mixes flags from different revisions; use atomic snapshots.
6. **Not distinguishing unknown flags from `false`.** Key typos or missing config deploys get hidden; log distinct reasons.
7. **Putting provider health in liveness probes.** Control plane failures mass-restart healthy Pods running local evaluation.
8. **Using feature flags as authorization.** Fallbacks can accidentally open access; authorization must stay independent.
9. **Kill switches depending solely on the failing control plane.** Emergency stops cannot propagate during outages; build an independent override path.
10. **Not observing value sources.** Operators assume remote values are live while instances run defaults/LKG.
11. **Untested offline startup.** Newly scaled Pods behave differently from older Pods holding warm caches.
12. **Keeping flags forever.** More flags complicate interactions and fallbacks; enforce owners, expirations, and cleanup plans.

## 14. Per-Flag Fallback Design Checklist

| Question | Required Evidence |
| --- | --- |
| What behavior does the flag control? | Clear description of enabled/disabled states |
| What is the impact when enabled? | Data side effects, load, dependencies, user impact |
| What is the impact when disabled? | Legacy path, degraded behavior, or stopped workflow |
| What is the code default? | Reviewed and tested value |
| How long is LKG valid? | Risk-based `max_staleness` |
| What happens upon expiration? | Default, restricted mode, or readiness policy |
| Is an emergency override needed? | Independent channel, permissions, audit, and TTL |
| How are snapshots validated? | Schema/version/integrity and atomic swap |
| Are metrics and alerts present? | Provider status, snapshot age, fallback counts |
| Have outages been tested? | Offline startup, stale cache, refresh recovery |
| Who owns it and when does it expire? | Accountable owner and review/removal date |

## 15. Self-Check Questions

**Q1.** The flag service goes down while the SDK still holds a valid snapshot. Must the application immediately flip every flag to `false`?

*Suggested answer:* No. It can continue using last-known-good within `max_staleness`. Past that limit, apply each flag's specific fallback.

**Q2.** Why do optional features often default to `false`, yet that rule cannot apply to every flag?

*Suggested answer:* Disabling optional features generally lowers risk, but some flags gate core business paths or fallbacks. Evaluate consequences of both states.

**Q3.** Does fail-closed always mean setting `flag=false`?

*Suggested answer:* No. Fail-closed means denying an action when state is undetermined. You must check what action the flag protects and whether `false` actually blocks it.

**Q4.** Why shouldn't authorization depend on the feature flag service?

*Suggested answer:* Feature flags govern release/behavior control; authorization requires dedicated policies and must deny access when unverified. Flags do not replace access control.

**Q5.** What does LKG help with, and what risk does it carry?

*Suggested answer:* LKG lets apps keep evaluating during control plane outages. Its risk is keeping a hazardous feature on via stale values; bound it with `max_staleness` and emergency overrides.

**Q6.** Why must snapshot updates be atomic?

*Suggested answer:* To avoid an instance evaluating flags across mixed revisions if a refresh is interrupted; swap only after full snapshot validation.

**Q7.** Should liveness probes fail when the feature flag control plane disconnects?

*Suggested answer:* No, as long as the process is healthy and local evaluation can serve traffic. Track provider health separately; tie readiness to the provider only when the business cannot operate safely without it.

**Q8.** If a feature must be turned off urgently during a control plane outage, what should be prepared?

*Suggested answer:* An emergency override with an independent channel, authentication, auditing, scope, and expiration—alongside checking already-created data/side effects.

## Conclusion

When the flag management service is unreachable, applications need **per-flag, risk-based fallback policies**. Favor local evaluation using the latest validated snapshot, bound LKG age, and fall back to reviewed code defaults or degraded modes. Never blanket-default every flag to `false` or make synchronous per-request control-plane calls.

Flags protecting data, access, or side effects require explicit fail-safes; authorization must stay independent of feature flags. For emergency switches, maintain an independent override channel so risk can still be mitigated during control-plane outages. Test offline startup, stale caches, invalid snapshots, and reconnection before relying on these policies in production.
