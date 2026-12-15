# Feature Flag Rollout — Controlled Deployment of Account Recovery Flows

## 1. What problem does a feature flag rollout solve?

**Feature flag rollout** controls the active scope of new behavior via configuration while the supporting source code is already deployed. Operations can start with a small group, observe outcomes, and then expand, pause, or terminate the rollout under defined conditions.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the rolled-out behavior might be a new recovery UI screen, how verification providers are selected, a new token format, or an authenticator re-enrollment workflow when users lose MFA, passkeys, or authentication devices.

Recovery differs from an ordinary UI change because a single request can span emails, multiple devices, waiting periods, and support reviews. A misconfiguration may not merely break a page; it can alter the conditions for regaining access to an account.

For example, the system enables a `candidate` flow for 1% of accounts. A user receives an email under that flow, but upon opening the link, another node re-evaluates the flag and switches to `baseline`. If the two flows use different evidence or tokens, the user gets stuck; if the system bypasses checks to let them proceed, the risk far exceeds a UX glitch.

Consequently, a recovery rollout must simultaneously govern cohort selection, policy versioning, in-flight state, compatibility, and revocation conditions. Flipping a flag from `false` to `true` does not capture the full impact.

Schemas, flag names, revisions, timestamps, percentages, and Java code in this lesson are illustrative designs. They are not defaults of any feature flag platform, not universal security thresholds, and do not represent a real deployment.

## 2. Distinguishing deployment, activation, and security decisions

A recovery change typically passes through three distinct decisions:

1. **Deployment:** placing source code and required components into the runtime environment.
2. **Activation:** selecting the scope permitted to use the new behavior.
3. **Authorization:** determining whether a specific request meets eligibility conditions to execute a recovery operation.

Feature flags participate primarily in activation. They do not replace verifying recovery tokens, permissions on the target account, or the evidence level needed to remove MFA.

```mermaid
flowchart TD
    A[Verified application and config artifacts] --> B[Server-side rollout selector]
    C[Context from authoritative source] --> B
    B --> D[Selected variant and policy revision]
    D --> E[Persisted on recovery request]
    E --> F[Verify evidence and current state]
    G[Revocations and emergency restrictions] --> F
    F --> H[Allow or deny specific operation]
```

Baseline conditions must not vanish when a different branch is chosen. For instance, tokens must still bind to the right account and purpose; evidence must still be valid; single-use grant consumption still requires proper concurrency controls; revoked tokens must never become reusable merely because a flag changed.

Regarding MFA recovery, OWASP emphasizes that mechanisms to regain access must not create paths for attackers to bypass MFA and take over accounts. This is why rollouts must evaluate fallback paths as well, not only the primary flow. See [OWASP — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

A newer release is not necessarily stronger in every dimension. It might shorten wait times while changing providers, or strengthen evidence checks while introducing compatibility bugs. Never use a higher revision number as the sole criterion for concluding a policy is fit for use.

## 3. Separating the purpose of each flag type

Name and define flags according to the behavior they control. A broad flag like `recovery.enabled` is easily overloaded across too many unrelated tasks.

| Control type | Purpose | Illustrative example | Point that must be specified |
| --- | --- | --- | --- |
| Variant selection | Direct new requests to an approved flow | `recovery.password_reset.flow` | Which variant maps to which policy |
| Admission control | Permit intake of new requests | `recovery.new_requests.mode` | Halt all or only a specific method/scope |
| Shadow evaluation | Trial-compute decisions without applying side effects | `recovery.risk.shadow_mode` | Which components execute and must not write |
| Provider routing | Select permitted external service | `recovery.identity_provider.route` | Whether old evidence can transition to the new provider |
| Emergency restriction | Block a risky action or credential generation | `recovery.emergency.restriction` | Effect on new/old requests and distribution lag |
| UI presentation | Control display behavior | `recovery.ui.variant` | Must never substitute for backend execution authority |

An operation to “turn off candidate” can mean at least three different things: stop accepting new candidate requests, stop processing in-flight candidate requests, or revoke credentials issued by the candidate. These three meanings require three explicitly defined behaviors; never assume they happen together.

Authoritative emergency restrictions can veto in-flight requests. Conversely, adjusting an ordinary canary percentage should not accidentally rewrite the contract of already-created requests.

Flags that alter required evidence or fallback paths must be governed as security configuration. Never create a flag like `skip_identity_verification` and treat it as an ad-hoc fix for provider outages without a formal decision process.

## 4. Versioned rollout configuration model

Instead of reading multiple independent booleans whose versions can drift apart, use a configuration snapshot holding a compatible set of values. Every snapshot must be validated for schema, scope, referenced policies, and publisher authority before use.

The example below illustrates rolling out a password-reset email change in one region:

```yaml
schema_version: 1
rollout_id: REC-ROLLOUT-0028
config_revision: recovery-rollout-r104
change_ref: REC-CHANGE-0028
owner_team: identity-platform

scope:
  environment: production
  regions:
    - region-a
  recovery_methods:
    - PASSWORD_RESET_EMAIL
  tenant_policy_set_ref: TENANT-POLICY-SET-0028

assignment:
  unit: TENANT_ACCOUNT
  cohort_key_scheme: HMAC_TENANT_ACCOUNT_ROLLOUT_V1
  cohort_key_version: cohort-key-v3
  bucket_count: 10000
  candidate_basis_points: 100

policies:
  baseline: password-recovery-policy-r21
  candidate: password-recovery-policy-r22

admission:
  new_requests: ALLOW
  existing_requests: USE_PERSISTED_ASSIGNMENT

compatibility:
  reader_capability_ref: RECOVERY-READERS-0028
  writer_capability_ref: RECOVERY-WRITERS-0028
  token_format_ref: RESET-TOKEN-FORMAT-3

failure_behavior:
  unknown_variant: DEFER_NEW_REQUEST
  missing_snapshot: DEFER_NEW_REQUEST
  expired_snapshot: DEFER_NEW_REQUEST
  pinned_policy_unavailable: DEFER_COMPLETION

rollout_plan_ref: ROLLOUT-PLAN-0028
rollback_procedure_ref: RUNBOOK-ROLLBACK-0028
approved_record_ref: APPROVAL-0028
not_before: '2030-05-12T08:00:00Z'
```

In this example, 100 basis points out of 10,000 buckets equals 1%. That is the percentage of eligible entities assigned to the candidate under product rules; it does not automatically mean 1% of HTTP requests, 1% of hosts, or exactly 1% of live traffic.

One account may generate many requests, one large tenant may dominate traffic, and many entities never use recovery. Therefore, configured percentages and observed percentages must be measured separately.

`approved_record_ref` or a config filename does not by itself prove the configuration is trustworthy. The system must verify the source, publisher authority, and actual artifact. Even a validly signed snapshot proves only certain source/integrity properties per design; it does not prove the policy inside is bug-free.

When making changes, distinguish deploying configuration to hosts from selecting business cohorts. A platform may gradually distribute config across hosts while the application uses that config to select users. Without managing both layers, the effective blast radius can diverge from expectations. Deployment mechanisms by application, environment, configuration version, and strategy are described in [AWS AppConfig — Deploying a configuration](https://docs.aws.amazon.com/appconfig/latest/userguide/appconfig-deploying.html).

## 5. Stable cohort selection and trusted context

### 5.1. Choosing the right rollout unit

The rollout unit can be a tenant, an account, a recovery request, or a deployment group. The choice depends on the objective:

| Unit | Advantages | Limitations |
| --- | --- | --- |
| Tenant | Simplifies policy coordination and support for an organization | A large tenant can create broad impact even with few tenants selected |
| Account within tenant | Keeps experience relatively stable across attempts | Requires stable mapping and protection of identifying information |
| Recovery request | Easy to pin a single execution | Same account may see different variants across consecutive requests |
| Host or region | Convenient for infrastructure rollout | Users crossing hosts/regions may see inconsistent behavior unless assignment is persisted |

Do not re-randomize at each step. A user opening an email on a phone, resending, or failing over to another node must still be able to continue the exact request that was created.

### 5.2. Context must be constructed server-side

OpenFeature defines an evaluation context and targeting key to identify the subject being evaluated. Depending on the provider, omitting a targeting key can cause fractional targeting to behave unexpectedly. See [OpenFeature — Evaluation Context](https://openfeature.dev/specification/sections/evaluation-context/).

In recovery, security-relevant tenant, account, method, and region attributes must come from authoritative server-side sources. Never let query parameters like `cohort=baseline`, self-asserted headers like `risk=low`, or frontend cookies decide the evidence-verification path.

An attribute such as locale may be user-selected for UI, but must never be used to bypass a verification step. Every targeting attribute needs a clear source, trust level, and purpose.

### 5.3. Bucket stability

A design might deterministically map `(tenant_id, account_id, rollout_id)` to a bucket. If using HMAC to limit exposure of raw identifiers, use unambiguous canonical encoding, a stable key version, and identical algorithms everywhere decisions are made.

Never use client-supplied buckets and never treat bucket membership as proof of recovery eligibility. When ramping candidate from 1% to 5%, a nested selection approach keeps buckets fixed and raises the threshold from 100 to 500 out of 10,000 buckets. Changing the key or encoding at the same time can reshuffle cohorts and break that stability.

HMAC does not make data completely anonymous. Targeting keys can still correlate events and require protection, purpose limitation, and retention management. Avoid sending emails, phone numbers, verification records, or tokens to flag systems unless strictly needed for decisions.

### 5.4. Do not let starting multiple requests become a way to pick a weaker flow

If an account is randomly re-drawn on every attempt, a user or abuser can spawn repeated requests until landing on a preferred variant. Cohort assignment and abuse limits must be evaluated together.

Every variant shipped to production must meet current minimum security requirements. If baseline already carries an unacceptable flaw, do not keep it around as a control group assuming a small percentage makes the risk acceptable.

## 6. Pinning decisions for in-flight requests

When creating a recovery request, persist identifiers sufficient to resume and explain behavior. Do not store merely `candidate=true`, because what “candidate” means can change in a later configuration.

Example server-side metadata:

```json
{
  "requestRef": "RECOVERY-REQUEST-0194",
  "subjectRef": "ACCOUNT-0194",
  "tenantScopeRef": "TENANT-SCOPE-A",
  "method": "PASSWORD_RESET_EMAIL",
  "rolloutId": "REC-ROLLOUT-0028",
  "rolloutConfigRevision": "recovery-rollout-r104",
  "variant": "candidate",
  "policyRevision": "password-recovery-policy-r22",
  "tokenFormatVersion": 3,
  "createdAt": "2030-05-12T08:05:00Z",
  "expiresAt": "2030-05-12T08:15:00Z"
}
```

This is internal metadata, not an action-authorizing token. Knowing the request reference on the client does not grant completion rights.

During resend, code verification, or completion, the system loads the request and honors its persisted assignment. If migrating policies is necessary, define a concrete migration workflow: transition conditions, retained evidence, evidence needing re-verification, and handling of incompatible state.

### Pinned policy does not bypass current checks

Storing a revision does not permit a request to ignore consumed tokens, locked accounts, revocation orders, or authoritative emergency constraints. Completion decisions must still validate both the request's contract and current security state.

```text
Continue request = persisted policy revision
                  + request evidence and state
                  + current account state
                  + active revocation/restriction constraints
```

The plus signs represent a conjunction of conditions that must all hold. Never arbitrarily mix some fields from an old policy with some fields from a new policy and treat the result as an approved policy.

If the pinned policy can no longer be loaded or is no longer permitted, the system must defer, require additional verification, or restart per defined rules. Never silently drop an MFA-loss request into an easier password-reset flow just because a flag now returns baseline.

## 7. Defaults, provider errors, and stale snapshots

Default values must be chosen according to the semantics of the action. “Always return false on error” is not a universally safe rule for every flag.

For example, for `use_new_screen`, false may simply show the old UI. For `require_additional_verification`, false drops a security check. For `allow_new_requests`, false halts admission. Same boolean value, entirely different consequences.

OpenFeature specifies that evaluation returns the default upon abnormal errors; when no provider is registered, the no-op provider likewise returns the default. Detailed evaluation supplies error codes, reasons, or variants, though some metadata is best-effort. Thus, never treat “got a value” or “did not throw an exception” as proof that valid configuration was received. See [OpenFeature — Flag Evaluation API](https://openfeature.dev/specification/sections/flag-evaluation/).

### 7.1. Using explicit states in the integration layer

A product adapter can normalize outcomes into states such as:

- `RESOLVED`: resolved a configuration within permitted scope and conditions.
- `LAST_KNOWN_GOOD`: using a verified snapshot still within its acceptable window.
- `UNAVAILABLE`: no usable snapshot is available or determinable.
- `INVALID`: bad schema, out of scope, unrecognized variant, or invalid policy reference.

These names are an application design, not states returned automatically by every SDK. The integration layer must inspect actual provider values and metadata alongside revision/scope evidence required by the product.

An unknown variant such as `candidate-v-next` must not silently coerce into a permissive default. Nodes that do not support a variant need clear failure behavior and corresponding operational signals.

### 7.2. Last-known-good must be bounded

A previously valid snapshot may remain in use only while still compliant with current policy. Define its source, revision, maximum usable lifetime, scope, and invalidation conditions.

Never extend a snapshot's expiration on every cache read. If the source becomes unreachable, that pattern can preserve stale configuration forever and prevent stop commands from ever taking effect.

Separate eligibility to use an old rollout snapshot from current revocation checks. A still-valid cohort-selection snapshot does not prove a token is unrevoked or an account is unblocked.

### 7.3. Choosing error behavior per operation

| Operation | A designable choice | What must not be inferred |
| --- | --- | --- |
| Create new request when snapshot missing | Controlled deferral or fallback to baseline if still allowed by explicit contract | Every baseline is safe to fall back to |
| Resume request with persisted policy | Load pinned policy if still permitted and current state holds | Must re-evaluate canary percentage |
| Cannot load pinned policy | Defer completion or route per defined workflow | May drop checks to reduce errors |
| Cannot determine required revocation state | Block sensitive operations until reliable state is available | Rollout cache can substitute for revocation state |
| Canary telemetry lost | Pause scope expansion and investigate | No alarms means the rollout is healthy |

Providers may surface custom statuses and error details; these assist operational decisions but do not replace recovery business logic. Provider roles and resolution contracts are described in [OpenFeature — Provider](https://openfeature.dev/specification/sections/providers/).

## 8. Staged deployment and blast-radius limitation

Canarying is a bounded-scope, time-bounded deployment to evaluate whether a change should expand. This approach is detailed in [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/). For recovery, criteria around evidence, tokens, and post-recovery effects must be added rather than watching HTTP error rates alone.

An illustrative plan:

| Stage | Scope | Gate before advancing |
| --- | --- | --- |
| Pre-production testing | Synthetic data, test environments | Correct flow, compatibility, and error handling |
| Bounded shadow | Trial-compute decisions on allowed flows | Compare outcomes without creating recovery side effects |
| Controlled verification group | Managed test accounts | End-to-end journey checks and audit evidence |
| Small canary | Defined eligible production group | Adequate observability across security, availability, and support |
| Wave expansion | Increase percentage or add regions/tenants | No stop criteria breached and operational readiness confirmed |
| Completion | Full approved scope | Verify legacy requests, rollback readiness, and flag-removal plan |

Do not assume employee accounts represent all user behavior. They may use different devices, languages, or verification methods. Account for coverage across recovery methods, clients, and affected user populations.

### Shadow mode must truly produce zero side effects

Shadowing fits pure decision computation or comparing outcomes on authorized data. Never run two live flows in parallel and call one “shadow” if both send OTPs, consume grants, update MFA, or forward records to external providers.

If calling an external service is required for evaluation, separately authorize data transmission, cost, limits, and side effects. Rollout measurement techniques do not automatically authorize expanding data-processing scope.

### Controlled single-dimension changes

Changing risk algorithms, providers, token formats, and session policies in a single wave makes root-causing regressions difficult. Split changes when possible, or manage them as an evaluated, compatible bundle with fine-grained observability.

## 9. Token, data, and multi-version application compatibility

Feature flags cannot fix an old node that cannot parse a new token. Prior to activation, verify capabilities across every component that may receive requests within rollout scope, including workers, callback handlers, and supporting services.

A standard compatibility sequence is typically designed as:

1. Deploy ability to read both old and new data within permitted scope.
2. Verify readers, routing, and schemas before new writers emit new data.
3. Enable emitting new data for a bounded cohort.
4. Track legacy requests until their lifecycles end or they are handled per policy.
5. Remove old readers/schemas only after compatibility exit criteria are met.

This is a design ordering, not a requirement to accept every legacy format forever. If an old format carries unacceptable risk, revocation and restart may be necessary; that decision must be explicit.

### Example: changing token formats

Baseline issues format 2; candidate issues format 3. Before enabling candidate, nodes that might receive format-3 links must know how to parse and validate format 3. When disabling format-3 issuance, already-issued format-3 tokens still require deterministic handling: continue verifying per policy or explicitly revoke.

Never chain format-2 parsers, format-3 parsers, and a “permissive” parser that skips purpose, tenant, or required signature checks. Supporting multiple formats requires explicit classification and validation, not trying every parser until one accepts.

### Schema migrations and callbacks

Schema changes should avoid breaking application versions still serving traffic. When adding a `policy_revision` field, define what legacy records lacking that field mean; do not implicitly assign the latest revision to every old record.

Provider callbacks must correlate to persisted requests and provider transactions. If a routing flag flips from provider A to B, late callbacks from A must not silently become evidence for B or be validated solely because B is now the default provider.

Application rollback is feasible only if the target version still understands the data and states already emitted. “Can flip the flag off” does not mean “can revert to any old binary”.

## 10. Measuring rollouts with accurate denominators and timing

Recovery involves long latencies. Emails may arrive late, users may open links minutes later, and manual reviews may outlast infrastructure monitoring windows. Therefore, measure by cohort and request-creation time rather than just counting current-minute responses.

### 10.1. Metric groups

| Group | Examples | Proper interpretation |
| --- | --- | --- |
| Availability | Request-creation errors, provider timeouts, policy-load errors | Slice by variant, method, region, and revision |
| Funnel | Rates reaching verification, completion, expiration, restart | Use cohorts that have matured through the observation window |
| Security | Grant reuse, tenant mismatch, missing mandatory evidence | Treat as high-confidence alerts and prioritize investigation |
| Session/credential | Revocation failures, old tokens still accepted | Compare against committed revocation boundaries |
| Anti-abuse | Resends, failed attempts, request-creation counts | Enforce unified controls; never let variant switches reset quotas |
| Support & accessibility | Support escalations, drop-offs, client/locale errors | Look beyond aggregate ticket counts |
| Configuration | Failed/stale snapshots, cross-node revision skew | Distinguish blind spots from normal operation |

A completion rate can be defined as:

```text
cohort completion rate
    = requests in cohort reaching defined completion state
      / eligible requests in the same cohort with sufficient observation window
```

Clearly define how duplicates, retries, synthetic accounts, and abusive traffic are counted. Do not drop failure cases out of the denominator just to make metrics look healthier.

If candidate has been live for five minutes while baseline has an hour of history, direct completion-rate comparisons can skew due to latency. Also examine tenant, device, and method distributions; two non-equivalent cohorts can diverge even when implementation quality is unchanged.

### 10.2. Stop and expansion criteria

Pre-define events that require an immediate halt for investigation alongside metrics needing longer observation windows. For example, a single confirmed cross-tenant grant acceptance is never something to ignore just because overall error rates are low.

Availability thresholds must reflect baselines, SLOs, request volume, and measurement confidence. Never copy a percentage threshold from another system to declare a canary safe. Seeing zero bad events in a tiny sample does not prove zero bugs exist.

If automating rollbacks via alarms, verify that both alarms and execution permissions actually work. AWS AppConfig is an example supporting CloudWatch alarms to roll back configurations, under operational conditions described in [AWS AppConfig — Monitoring deployments](https://docs.aws.amazon.com/appconfig/latest/userguide/monitoring-deployments.html). Platform config rollback does not automatically undo application-level credential changes or already-sent notifications.

## 11. Java example: selecting policy for a new request

The following Java 17 example separates distribution decisions from recovery authorization. It does not depend on a specific flag SDK: an upstream adapter supplies a verified snapshot and cohort assignment from authoritative sources.

The selector handles **new requests** only. Existing requests must load persisted assignments rather than calling the selector to re-roll variants.

```java
import java.time.Instant;
import java.util.Objects;

public final class RecoveryRolloutSelector {
    public enum Outcome {
        ASSIGNED, DEFERRED
    }

    public enum PolicyAdmission {
        ALLOWED, FORBIDDEN, UNAVAILABLE
    }

    public record RequestContext(
            String tenantRef,
            String subjectRef,
            String method,
            String region) {
    }

    public record CohortAssignment(
            String rolloutId,
            String tenantRef,
            String subjectRef,
            int bucket) {
    }

    public record RolloutSnapshot(
            String rolloutId,
            String configRevision,
            String method,
            String region,
            Instant usableUntil,
            boolean pauseNewRequests,
            int candidateBasisPoints,
            String baselinePolicy,
            String candidatePolicy) {
    }

    public record Decision(
            Outcome outcome,
            String policyRevision,
            String configRevision,
            String reason) {
    }

    public interface CurrentPolicyAdmission {
        PolicyAdmission check(String policyRevision, RequestContext context);
    }

    private final CurrentPolicyAdmission admission;

    public RecoveryRolloutSelector(CurrentPolicyAdmission admission) {
        this.admission = Objects.requireNonNull(admission);
    }

    public Decision selectForNewRequest(
            RequestContext context,
            CohortAssignment cohort,
            RolloutSnapshot snapshot,
            Instant now) {

        Objects.requireNonNull(now, "now");
        if (context == null || cohort == null || snapshot == null) {
            return defer("MISSING_TRUSTED_INPUT");
        }
        if (!hasText(context.tenantRef()) || !hasText(context.subjectRef())
                || !hasText(context.method()) || !hasText(context.region())
                || !hasText(snapshot.rolloutId())
                || !hasText(snapshot.configRevision())
                || !hasText(snapshot.baselinePolicy())
                || !hasText(snapshot.candidatePolicy())) {
            return defer("INVALID_INPUT");
        }
        if (!Objects.equals(context.method(), snapshot.method())
                || !Objects.equals(context.region(), snapshot.region())
                || !Objects.equals(snapshot.rolloutId(), cohort.rolloutId())
                || !Objects.equals(context.tenantRef(), cohort.tenantRef())
                || !Objects.equals(context.subjectRef(), cohort.subjectRef())) {
            return defer("SCOPE_MISMATCH");
        }
        if (snapshot.usableUntil() == null
                || !now.isBefore(snapshot.usableUntil())) {
            return defer("SNAPSHOT_EXPIRED");
        }
        if (snapshot.candidateBasisPoints() < 0
                || snapshot.candidateBasisPoints() > 10000
                || cohort.bucket() < 0 || cohort.bucket() >= 10000) {
            return defer("INVALID_BUCKET_CONFIGURATION");
        }
        if (snapshot.pauseNewRequests()) {
            return defer("NEW_REQUESTS_PAUSED");
        }

        boolean candidate = cohort.bucket() < snapshot.candidateBasisPoints();
        String selectedPolicy = candidate
                ? snapshot.candidatePolicy() : snapshot.baselinePolicy();

        PolicyAdmission status = this.admission.check(selectedPolicy, context);
        if (status != PolicyAdmission.ALLOWED) {
            return defer("POLICY_NOT_CURRENTLY_ADMISSIBLE");
        }

        return new Decision(
                Outcome.ASSIGNED,
                selectedPolicy,
                snapshot.configRevision(),
                candidate ? "CANDIDATE_COHORT" : "BASELINE_COHORT");
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    private static Decision defer(String reason) {
        return new Decision(Outcome.DEFERRED, "", "", reason);
    }
}
```

A sample input set might use timestamp `2030-05-12T08:05:00Z`, snapshot valid until `08:15:00Z`, rate 100 basis points, and bucket 42. If the candidate policy is permitted by current admission, the selector returns `ASSIGNED` with the candidate policy. Bucket 420 returns the baseline policy under the same conditions. This is a flow-selection result, not permission to change passwords or MFA.

Integration boundaries to keep in mind:

- Java records only hold data; they do not prove a snapshot was approved or an assignment was not forged.
- Buckets must be computed server-side using the right algorithm and key version; never bind records directly from client request bodies.
- `usableUntil` is governed by freshness validation; never extend it upon cache reads.
- `CurrentPolicyAdmission` must consult authoritative state and handle indeterminate states. The convention returns `UNAVAILABLE`; infrastructure errors must never be converted to `ALLOWED`.
- If admission throws an exception, the application layer must treat it as a controlled error/deferral; never supply a fallback policy in a catch block to forge ahead at all costs.
- Before issuing credentials or committing side effects, the business layer must ensure current state and assignment remain valid under the system's concurrency guarantees.

After `ASSIGNED`, persisting the policy revision alongside the request, issuing tokens, and writing outbox entries must be coordinated within the product's transaction model. If request creation is retried, use proper idempotency so retries do not spawn two requests with different decisions unexpectedly.

## 12. Scoped kill switches and rollbacks

An effective kill switch must specify exactly what is being halted. Illustrative behaviors:

| Operational command | New requests | In-flight requests | Already-issued credentials |
| --- | --- | --- | --- |
| Reduce candidate to 0% | Select baseline if baseline is still allowed | Keep persisted assignment per policy | Does not alter lifetimes or revoke |
| Pause admission for one method | Temporarily stop creating new requests for that method | Continue or stop via separate command semantics | Not invalidated by default |
| Pause completion by scope | May still accept requests if policy allows | Block commits within defined scope | Requires active restriction enforcement |
| Revoke a token generation | New issuance follows separate decision | Tokens from revoked generation cannot be used | Rejected against revocation state source |
| Binary rollback | Depends on target binary capability and routing | Continues only if target understands state | Must not revive consumed/revoked tokens |

Never reset security epochs, flip `consumed=false`, or reload old token data to “go back to how things were”. Those actions can resurrect expired recovery authority.

A rollout that created new passwords, removed MFA, or enrolled authenticators cannot be undone by restoring an entire old database snapshot. Security consequences must be remediated intentionally for the exact affected accounts and evidence.

### When baseline is no longer allowed

Suppose candidate fixed a critical vulnerability in baseline, yet candidate hits email-delivery errors. Disabling candidate and returning to baseline may not be an approved option. You may need to halt that method, patch the bug, or use another evaluated route.

Runbooks should therefore list currently permitted policies and rollback conditions—never store just a “previous version” slot and blindly assume every prior version is safe.

### Propagation latency of stop commands

Updating a flag in the control plane does not guarantee every node receives it instantly. Measure propagation latency, confirm observed revisions, and define behavior when nodes cannot fetch new config.

If an operation requires tighter enforcement than flag-distribution latency allows, place enforcement at the execution point itself. Never use a dashboard showing `OFF` as sole proof that every request on every node has been blocked.

## 13. Protecting the control plane and targeting data

Permission to edit recovery flags can alter the experience, providers, or verification paths for large numbers of accounts. Scope permissions by environment, change type, and blast radius.

A workflow can separate config authors, sensitive-change approvers, and emergency-command operators. Emergency actions must still record who acted, when, which scope, and which revision took effect; never backdate timestamps to make history look like a planned deployment.

Browser clients should receive only UI-relevant data. Never pass admin keys, abuse-detection rules, or backend override capabilities to clients. A checkbox or local storage value may alter UI, but must never become authority to pick recovery policies.

### Limiting context and logs

Pass only attributes needed for evaluation. Prefer protected stable references rather than sending raw emails, phone numbers, identity profiles, IP addresses, or verification outcomes to external services by default.

Never log raw recovery tokens, OTPs, recovery codes, session cookies, or verification documents inside evaluation contexts, tracing baggage, or flag logs. Evaluation metadata can also contain sensitive data and must be vetted before emitting telemetry.

### Preventing torn configuration changes

If policy requires provider A and token format 3 together, do not read two independent flags at two different timestamps and accept an unevaluated combination. Use revisioned snapshots/bundles or a compatibility mechanism that validates combinations.

When the control plane supports revision-conditional updates, use them to prevent two operators from overwriting each other's plans. Otherwise, build equivalent safeguards in the pipeline so late-loading configs cannot overwrite a newer stop order.

## 14. Testing rollout boundaries

Test suites should target scenarios capable of altering recovery authority or stranding requests. Checking that a flag returns `true` does not prove a rollout is sound.

| Scenario | What must be proven |
| --- | --- |
| Same account, same rollout across multiple nodes | Assignment stays stable per chosen contract |
| Ramp percentage with same algorithm/key | Existing cohort is preserved if nested cohorts are required |
| Resend or open link on another device | Resumes the exact persisted request/policy |
| Region switch mid-request | Does not lose assignment or downgrade verification |
| Flag changes after token issuance | Token lifetime, purpose, and policy are not silently recomputed |
| Unrecognized variant or schema | Does not automatically fall into a permissive branch |
| Provider unready or absent | Adapter defaults match product policy |
| Snapshot exceeds usable lifetime | Does not renew locally forever |
| Client spoofs tenant, cohort, or risk | Cannot steer backend decisions |
| Persisted policy becomes banned | Does not continue solely due to pinned revision |
| Old provider callback arrives after route change | Correlated to the right request/provider transaction |
| Old node receives new token | Routing or compatibility handles it cleanly without weak fallback parsers |
| Kill switch issued mid-commit | Stop boundary matches commitments and concurrency guarantees |
| Rollback after token consumption | Consumed token remains rejected |
| Switching variants or spawning continuous requests | Does not accidentally reset abuse controls |
| Telemetry lost or alarms disabled | Rollout does not advance due to missing error signals |

Include regression tests for shared invariants across every variant: accurate subject/tenant, accurate purpose, single-use consumption, attempt limits, and post-recovery session behavior.

Concurrency tests must control execution schedules. For instance, hold a request right before completion, trigger an emergency restriction, and release the request to verify enforcement points. Running two random threads does not guarantee critical boundaries are tested.

Fault-injection tests also need clear boundaries: provider disconnects, stale caches, out-of-order configs, and delayed callbacks. Run them in permitted environments or groups rather than turning a production canary into an unplanned chaos experiment.

## 15. Illustrative rollout runbook

Suppose the identity team moves email password reset from policy r21 to r22. Both policies are approved for the target population during testing. R22 modifies one step of the journey while baseline verification checks remain enforced.

### Before activation

Owners confirm application artifacts, schemas, and readers can handle r22 state. The plan defines region A scope, cohort selector, config revision, stop criteria, on-call owner, and handling for in-flight requests.

Support tools must be able to look up requests by policy revision. Email templates and UI must describe actual behavior; do not let r21 notifications instruct users through steps that no longer exist in r22.

### Initial canary

Config r104 selects 1% of eligible entities. New requests are pinned to r21 or r22 with persisted assignments. Operations verifies both assigned request counts and actual node revisions rather than looking only at percentages in the flag admin UI.

Then observe across a window long enough for request lifecycles and associated latencies. Compare completion rates, provider errors, restarts, and security signals by method, region, and cohort.

### When compatibility errors appear

Suppose a subset of clients cannot complete the r22 screen. If r21 remains permitted, the team can pause new r22 request admission within the affected scope. Existing r22 requests are handled per runbook: resume after a fix, route to an evaluated flow, or ask users to restart with explanation.

Never take an in-flight r22 token and verify it under r21 merely to lower error rates. If a valid migration exists, the migration must specify accepted evidence and which states require re-checking.

### When expanding

Increase scope only after meeting the previous wave's gates while maintaining observability, support readiness, and rollback capability. When ramping from 1% to 5%, keep cohort rules stable and record a new revision. Never change bucketing keys or bundle in unevaluated policy changes simultaneously.

### Evidence to preserve

Each wave can record Change ID, rollout/config revision, policy mapping, scope, activation request time, observed enforcement time, test results, and expand/halt decisions. If nodes receive updates at different times, the report must reflect that transition window.

An example internal audit event:

```json
{
  "eventId": "ROLLOUT-EVENT-0028-01",
  "eventType": "RECOVERY_ROLLOUT_SCOPE_OBSERVED",
  "rolloutId": "REC-ROLLOUT-0028",
  "configRevision": "recovery-rollout-r104",
  "scopeRef": "PASSWORD-RESET-REGION-A",
  "candidateBasisPoints": 100,
  "baselinePolicy": "password-recovery-policy-r21",
  "candidatePolicy": "password-recovery-policy-r22",
  "activationEvidenceRef": "ACTIVATION-EVIDENCE-0028-01",
  "observedAt": "2030-05-12T08:02:00Z"
}
```

Emit an observed-scope event like this only once matching evidence exists. A config-update request accepted by an API does not prove the entire scope is running the new revision.

## 16. Completing the rollout and retiring flags on time

Reaching 100% candidate does not end rollout responsibilities. Baseline requests may still be in flight, old tokens unexpired, old provider callbacks pending, or support tickets still referencing the prior policy.

Completion criteria must cover observed scope, journey quality, security invariants, legacy-state handling, and the decision to keep or retire rollback paths.

A flag retirement sequence may follow:

1. Confirm candidate is the official behavior across the approved scope.
2. Stop creating new baseline requests once baseline is no longer part of the plan.
3. Resolve legacy requests/tokens per defined lifecycle and revocation decisions.
4. Update runbooks, support docs, and change evidence.
5. Remove legacy branch code and obsolete configuration once compatibility permits.
6. Remove override permissions, allowlists, and temporary flags; retain history per retention policy.

Never delete a flag first and let an implicit default become production behavior. When removing a key, code still reading that key must either produce deterministic outcomes or be removed alongside the compatibility plan.

Feature flag rollouts limit blast radius when changing recovery, but their effectiveness rests on concrete boundaries: variants select only permitted flows, assignments are stably persisted, revocation state stays enforced, and rollbacks never revive old credentials. When those boundaries are clear, operations can expand recovery flows backed by evidence rather than relying solely on a flag's on/off toggle.
