# Testing Both ON and OFF Branches During Transition Periods

## 1. Why Must Both Branches Be Tested?

Feature flags allow deploying code first and turning on new behavior at a controlled time or scope. While this reduces release risk, it creates multiple transitional states the application must handle correctly:

- New code is deployed while the flag is OFF.
- New code is deployed and the flag is ON for a user cohort.
- Old and new version Pods coexist during Rolling Updates or Canary releases.
- The flag switches from OFF to ON or ON to OFF while users are actively sending requests.
- The flag service slows down, disconnects, or serves stale cached values.
- The system rolls back to an older version while data created by the new branch already exists.

Testing only the ON branch is not enough. The OFF branch acts as the fallback when rollout has not started, when a kill switch triggers, or when the feature flag service goes down. If the OFF branch is broken, operations cannot safely shut off the new feature. Conversely, if the ON branch is under-tested, enabling the flag exposes business bugs, data corruption, or unintended side effects.

This lesson establishes how to test both states across the full transition lifecycle: before deployment, while versions coexist, during enablement, during emergency shutoffs, and during rollback.

## 2. Separating Application Version from Flag State

Application version and flag state are two independent dimensions:

- **Application version** determines which codebase is running, e.g., `v1` or `v2`.
- **Flag state** determines which code path executes, e.g., `OFF` or `ON`.
- **Traffic cohort** determines which requests/users/tenants receive that state or version.

One `v2` instance contains both old and new paths. A production cluster can simultaneously host `v1` Pods, `v2` Pods with the flag OFF, and `v2` Pods evaluating the flag ON for a cohort. Therefore, never record a release status merely as "`v2` deployed"; track exact version, config revision, flag state, and cohort.

| Version | Flag | Expected Behavior | Test Objective |
| --- | --- | --- | --- |
| `v1` | No flag / flag-unaware | Current baseline behavior | Baseline and continuity |
| `v2` | OFF | Backward-compatible behavior or designed fallback | Verify deploying new code does not auto-enable features |
| `v2` | ON | New behavior | Verify new functionality, data, and side effects |
| `v1` + `v2` coexisting | OFF | `v1` keeps old behavior; `v2` runs old fallback | Verify mixed-version rollout |
| `v1` + `v2` coexisting | ON for cohort | Only flag-aware code executes new behavior; `v1` stays safe | Verify cohort boundaries and compatibility |
| `v1` after rollback | Flag OFF or unevaluated | `v1` continues reading/writing existing data | Verify records written by `v2` do not break `v1` |

**Principle:** test the cross-product of `version × flag state × traffic cohort`, never each variable in isolation.

## 3. Flag Lifecycle During a Deployment

A release typically moves through these states:

~~~mermaid
stateDiagram-v2
    [*] --> V1Stable: v1 serving
    V1Stable --> V2DeployedOff: Deploy v2, flag OFF
    V2DeployedOff --> InternalOn: Enable ON for internal group
    InternalOn --> CanaryOn: Enable ON for small cohort
    CanaryOn --> ExpandedOn: Expand ON scope
    ExpandedOn --> FullyEnabled: Enable ON for all
    V2DeployedOff --> Disabled: Keep OFF or turn back off
    InternalOn --> Disabled: Kill switch
    CanaryOn --> Disabled: Flag rollback
    ExpandedOn --> Disabled: Flag rollback
    Disabled --> V2DeployedOff: Verify fallback
    FullyEnabled --> Cleanup: End transition window
    Cleanup --> [*]
~~~

Steps may be combined or skipped depending on risk. For changes affecting payments, schemas, or write flows, preserve separate verification gates to gather evidence before expanding.

### 3.1. Deploy First, Flag OFF

When deploying `v2` with the flag OFF:

- New Pods must start and become Ready.
- Requests continue executing the legacy path preserved in `v2`.
- No new side effects may fire merely because new code was loaded.
- New configs, secrets, and dependencies may initialize; verify initialization does not mutate production data or spike load unexpectedly.
- Metrics must confirm `v2` is running with the flag OFF.

This state proves artifact deployment is decoupled from feature activation.

### 3.2. Enable ON for Internal Group

Enable only for authenticated internal tenants or test accounts. Verify:

- Only the intended group sees ON; external users remain OFF.
- Flags evaluate server-side from trusted identities.
- New behavior works accurately with internal data and permissions.
- Toggling back OFF returns new requests to the OFF branch.
- Logs/metrics distinguish version, flag state, and cohort.

Never trust an arbitrary client-sent header as proof of internal membership. Evaluate allowlists server-side with auditing.

### 3.3. Enable ON by Cohort or Canary

When opening to a slice of users/tenants:

- Cohorts must remain stable throughout user journeys.
- Only flag-aware versions may enter the new branch.
- Older versions must continue operating cleanly on current state.
- Traffic routing and flag targeting must be observed separately.
- Stop criteria must exist if error rate, latency, or business KPIs breach guardrails.

Never assume 5% of users equals 5% of requests or 5% of load. A single large tenant can generate most traffic despite being a tiny share of accounts.

## 4. Test Matrix Across Version, Flag, and Traffic

Before starting, build a matrix and record evidence for each critical combination:

| Test Case | Version | Flag State | Cohort | Outcome to Prove |
| --- | --- | --- | --- | --- |
| T01 – Baseline | `v1` | Unsupported | All | Existing behavior remains accurate |
| T02 – Safe deploy | `v2` | OFF | All | Pods Ready, responses match legacy behavior |
| T03 – ON branch | `v2` | ON | Internal QA | New behavior accurate with valid side effects |
| T04 – OFF branch | `v2` | OFF | Internal QA | Fallback accurate, new logic never runs |
| T05 – Mixed version | `v1` + `v2` | OFF | All | Both versions serve smoothly together |
| T06 – Mixed version + cohort | `v1` + `v2` | ON for cohort | Internal/canary | Only eligible requests receive new behavior |
| T07 – Toggle ON → OFF | `v2` | ON then OFF | Same cohort | New requests return to fallback without dangling state |
| T08 – Flag provider unavailable | `v2` | Unreadable flag | All | Designed fail-safe behavior activates |
| T09 – Code rollback | `v1` after `v2` ran | OFF/unsupported | All | `v1` reads data created during `v2` |
| T10 – Unsynced cache | `v1` + `v2` | Temporarily mixed old/new values | Multiple Pods | Slow propagation causes no hazardous behavior |

Not every theoretical combination needs full E2E execution on every release. However, paths touching data writes, payments, authorization, and rollbacks require thorough testing. Use pairwise/risk-based selection for remaining combinations while still covering critical interactions.

## 5. Testing the OFF Branch

### 5.1. OFF Must Genuinely Preserve Legacy Behavior

When the flag is OFF, verify:

- Responses and API contracts match pre-feature behavior.
- Services or endpoints exclusive to the new branch are not called unnecessarily.
- No new fields/states are written that older versions cannot parse.
- No unintended new messages/events are emitted.
- No new jobs, emails, payments, or webhooks trigger.
- Legacy permissions, validations, and business rules remain intact.

For example, `orders v2` adds a new shipping method. When the flag is OFF, order creation uses the legacy shipping calculation, saves compatible statuses, and skips calling the new carrier integration.

### 5.2. OFF as Fallback and Kill Switch

OFF is relied upon when:

- A candidate is deployed but not yet verified.
- A cohort experiences bugs and new behavior must stop.
- The flag provider disconnects.
- Operations shrinks blast radius during an incident.
- Application rollback is underway.

Measure elapsed time from flipping OFF until every Pod stops running ON. If SDKs cache flags for 60 seconds, requests during that window keep hitting the old state. Account for propagation delay and add extra guards for sensitive operations.

### 5.3. OFF Must Not Break on Data Created by ON

Turning a flag off only switches future evaluations. It does not delete or convert already-written records. The OFF branch must safely handle data written while ON was active, or a separate compatibility/roll-forward plan must exist.

## 6. Testing the ON Branch

### 6.1. Functional and Business Rule Checks

With the flag ON, verify:

- The new code branch executes accurately for the enabled cohort.
- Validation, authorization, and business rules match specifications.
- Response schemas and semantics are valid.
- New dependencies use proper endpoints, timeouts, and credentials.
- Data writes commit accurately with idempotency.
- Logs, metrics, traces, and audits accurately record flag state and release ID.

Test valid inputs, boundary inputs, legacy records, and records created by the new branch—not just a single happy path.

### 6.2. Checking Side Effects

The ON branch can trigger:

- Database writes or order state transitions.
- Event publishing to queues/topics.
- Payment calls, emails/SMS, or webhooks.
- New files, objects, or cache keys.
- Background workers or scheduled jobs.

In production testing, use transactions, sandboxes, or synthetic tenants where appropriate. For irreversible real actions, bound the cohort tightly and set up reconciliation before enabling. Test idempotency so retries never create duplicate transactions.

### 6.3. ON Must Have a Clean Path Back to OFF

Toggle ON and then OFF within the same environment and cohort. Verify:

- New requests pick up OFF within the published propagation window.
- In-flight requests complete under consistent semantics.
- Sessions do not mix steps across branches in a way that corrupts data.
- New workers/jobs pause or revert to legacy behavior.
- Data created during ON remains readable.
- Dashboards clearly mark when the flag state changed.

## 7. Testing While Old and New Versions Coexist

### 7.1. Rolling Update

During Rolling Update, `v1` and `v2` Pods serve traffic together. Verify:

- `v1` needs no knowledge of the new flag to keep serving.
- `v2` with flag OFF remains compatible with `v1`.
- When enabling for a cohort, routers or flag SDKs direct only eligible requests into the new branch.
- Schemas/APIs/events stay compatible throughout overlap.
- Readiness probes and graceful shutdown prevent dropped requests during Pod replacement.

Do not test each Deployment in isolation. Test through the live Service/gateway while `EndpointSlice` holds both `v1` and `v2` Pods.

### 7.2. Blue-Green

With Blue-Green:

1. Stand up Green with the flag OFF.
2. Verify health, config, dependencies, and smoke tests.
3. Enable ON for internal users on Green if needed.
4. Cut traffic over as planned.
5. Keep Blue warm for rollback.
6. Before rolling back traffic, turn off the new behavior or verify Blue understands data written by Green.

Never assume switching routing back to Blue reverts data state. If Green wrote values Blue cannot parse, routing back perpetuates errors.

### 7.3. Canary

Canary layers two distribution controls:

- Router selects `stable` vs. `canary` version.
- Feature flag selects `OFF` vs. `ON` inside supporting versions.

These are distinct layers. A request routed to Canary with flag OFF still runs the fallback branch; a request hitting Stable cannot run the new branch if Stable lacks the code. Dashboards must track both `track` and `flag state` for accurate diagnosis.

### 7.4. Recreate

Recreate does not run old and new Pods concurrently inside the same Deployment, yet still requires testing:

- `v2` with flag OFF right after old Pods stop.
- `v2` with flag ON for a pilot cohort.
- Flag shutoff on failure.
- Restarting `v1` upon rollback.
- `v1` compatibility with data produced by `v2`.

Recreate removes Pod overlap inside a Deployment, but does not remove external consumers, clients, or sibling services sharing the same database or API.

## 8. Testing Propagation, Caching, and Flag Consistency

### 8.1. Why Pods Diverge in Flag State

Flag state can distribute via:

- SDK direct connection to feature flag service.
- In-process local cache.
- Periodic polling.
- Push/stream updates.
- ConfigMaps or environment variables.
- Sidecars/agents serving dynamic config.

Each mechanism has distinct propagation timing. During transitions, Pod A may receive ON while Pod B still sees OFF. If user requests bounce between Pods, behavior becomes inconsistent.

### 8.2. Measuring Propagation Time

Record:

- Timestamp operator changed the flag.
- Timestamp provider confirmed the new value.
- Timestamp each Pod/SDK received the update.
- Timestamp the first request executed the new branch or reverted to OFF.

Set a strict propagation cap. If exceeded, hold cohort traffic or disable per runbook; never expand rollout while Pods disagree on state.

### 8.3. Stale Caches and Provider Outages

Test scenarios:

- Cache stays ON after operator disables the flag.
- Provider is unreachable when a Pod boots.
- SDK tokens/credentials expire.
- Polling lags or streams drop.
- A new Pod boots with a different default than older Pods.

Define safe defaults per flag. For data writes or payments, defaulting OFF is usually safer. Some operational flags may retain last-known-good briefly based on risk assessment. Never apply a single fail-open or fail-closed rule across all flag types.

### 8.4. Consistent Flag Evaluation Within a Single Request

Evaluating the same flag multiple times within one request risks getting two different values mid-flight, causing half-old, half-new execution. Instead:

- Evaluate flags once at request entry or build a request context.
- Reuse that single evaluation result throughout the request flow.
- Persist assignments/cohorts for multi-step workflows to keep behavior stable.
- Log flag key, variant, and revision into traces/logs per policy.

For long operations or sensitive transactions, specify whether in-flight requests when the flag switches OFF finish under ON or abort safely. Never slice a transaction in half by flipping a flag.

## 9. Kubernetes Example: Configuring and Testing Both Branches

### 9.1. Static Config via ConfigMap

Example ConfigMap keeping the flag OFF:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-flags-r17
  namespace: prod
data:
  NEW_DELIVERY_FLOW: "false"
~~~

A Deployment loading it via environment variables:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-v2
  namespace: prod
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
      track: candidate
  template:
    metadata:
      labels:
        app: orders
        track: candidate
      annotations:
        flag-config-revision: orders-flags-r17
    spec:
      containers:
        - name: orders
          image: registry.example.com/orders:v2.4.0
          envFrom:
            - configMapRef:
                name: orders-flags-r17
~~~

This pins the config revision to the Pod template. When values load as environment variables, editing a ConfigMap in place does not update running containers; create a new revision and roll Pods. Never patch a ConfigMap in place and assume running Pods picked up the change.

### 9.2. Dynamic Flag Service

With a feature flag SDK, applications pick up state updates without restarting Pods. Test cache TTL, polling/streaming, provider outages, and propagation time. Manage flag names, defaults, and rules centrally; never store secrets or sensitive values in flag metadata.

### 9.3. Commands to Observe Rollouts and Pods

~~~bash
kubectl -n prod rollout status deployment/orders-v2 --timeout=5m
kubectl -n prod get deployment orders-v2
kubectl -n prod get pods -l app=orders,track=candidate -o wide
kubectl -n prod describe pods -l app=orders,track=candidate
kubectl -n prod get endpointslice -l kubernetes.io/service-name=orders
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

Inspect application logs by release ID and flag state. Never print secrets, tokens, or raw personal data to the terminal. If flag state is missing from logs/metrics, add telemetry before expanding rollout.

## 10. Automating Dual-Branch Testing

### 10.1. Unit Tests per Branch

Pseudocode:

~~~text
test flag OFF:
    context.flag = false
    result = create_order(valid_request)
    assert result uses legacy_delivery_rules
    assert no_new_carrier_event_was_emitted

test flag ON:
    context.flag = true
    result = create_order(valid_request)
    assert result uses new_delivery_rules
    assert exactly_one_delivery_event_was_emitted
~~~

Unit tests validate branch logic, though they do not test providers, caches, routers, or mixed-version behavior.

### 10.2. Integration Tests

Verify:

1. SDK returns OFF and ON accurately per rules.
2. Identity/cohort validation occurs server-side.
3. Provider outages yield configured defaults.
4. Cache propagation stays within bounds.
5. Dependencies are called on the intended branch and exact expected count.
6. Side effects are idempotent without duplication.

### 10.3. End-to-End Transition Test

An E2E transition run can execute:

1. Deploy `v2` with flag OFF.
2. Send requests and confirm fallback.
3. Enable ON for an internal tenant.
4. Send requests for that tenant and confirm the new branch.
5. Send requests for another tenant and confirm OFF.
6. Turn off the flag.
7. Wait for propagation and verify new requests return to fallback.
8. Inspect in-flight requests, sessions, queues, and persisted data.
9. In lab, roll back to `v1` and verify data remains compatible.

### 10.4. Controlled Combination Testing

Test counts escalate quickly across multiple flags—5 boolean flags yield 32 states before counting versions and cohorts. Prioritize:

- Thoroughly test flags affecting data writes, payments, authorization, and rollback.
- Use pairwise testing for lower-risk combinations.
- Test mutually dependent flags and toggle ordering.
- Retire expired flags to reduce branch debt and test bloat.
- Avoid flipping multiple new flags simultaneously when errors could become hard to attribute.

## 11. Data, Migrations, and Rollbacks

### 11.1. The ON Branch May Write Data the OFF Branch Cannot Parse

For instance, `v2` ON writes status `DELIVERY_SCHEDULED`, whereas `v1` only understands `NEW`, `PAID`, and `SHIPPED`. Turning off the flag switches `v2` code back to old logic, yet those new rows remain. Rolling the image back to `v1` can then crash `v1` reads.

Therefore, testing OFF after ON must exercise records created while ON was enabled—not just fresh requests on an empty database.

### 11.2. Expand–Migrate–Contract

To preserve smooth transitions:

1. **Expand:** add new columns/tables/fields backward-compatibly so older versions still run.
2. **Migrate:** backfill or transform data safely with invariant checks and idempotency.
3. **Switch:** turn on the flag or shift traffic once both branches are compatible.
4. **Observe:** keep fallback/rollback viable throughout the rollback window.
5. **Contract:** drop legacy structures only when no code, worker, client, or rollback path requires them.

Never run a destructive migration simply because a flag is currently OFF. Migration and feature enablement are independent decisions.

### 11.3. Distinguishing Flag Disable, Code Rollback, and Data Recovery

| Action | What Changes? | What Does It NOT Automatically Do? |
| --- | --- | --- |
| Turn flag OFF | Selects fallback branch for subsequent evaluations | Does not delete written data or reverse payments/events |
| Application rollback | Restores prior image/Pod template | Does not revert schemas, queues, or external side effects |
| Config rollback | Restores config/flag revision | Does not guarantee instant Pod adoption or repair data |
| Database restore | Restores DB via backup/PITR | Can lose recent valid data; does not undo external side effects |
| Roll forward | Ships a fix compatible with current data state | Requires testing and managing new migrations |

### 11.4. Rollback Readiness Criteria

Before releasing, establish:

- How fast can flag OFF propagate?
- Can the previous version parse schemas and data created while ON?
- Does Stable retain capacity to absorb full traffic?
- Are prior images/configs/secrets still available and authorized?
- Can workers, queues, and scheduled jobs pause/resume cleanly?
- If data is incompatible, who decides between roll-forward vs. restore?

## 12. Observability and PASS/FAIL Criteria

### 12.1. Telemetry Must Distinguish Version and Flag State

Attach attributes:

- `service`, `environment`, `release_id`, and image digest.
- `app_version` and `config_revision`.
- `flag_key`, evaluated state, and variant.
- Track/cohort/tenant group at appropriate granularity.
- Route, status, latency, and business outcome.

Never put `userId`, `email`, `orderId`, or `requestId` into high-cardinality metric labels. Keep detailed identifiers in access- and retention-controlled logs/traces.

### 12.2. Indicators to Compare Between ON and OFF

| Category | OFF Branch | ON Branch |
| --- | --- | --- |
| Functionality | Legacy/fallback behavior accurate | New behavior accurate |
| Reliability | No error/timeout rise caused by new code | No regressions breaching guardrails |
| Latency | No unintended calls to new dependencies | Latency and tail latency within SLO |
| Resources | No wasted background work | CPU/memory/connections within budget |
| Data | No unintended new fields/states written | Valid schemas and invariants |
| Side effects | No new events/emails/payments emitted | Exact counts, idempotent, reconcilable |
| Cohort | Ineligible users stay OFF | Only eligible cohort sees ON |
| Rollback | Fallback stable after shutoff | ON-created data remains compatible when reverting OFF |

### 12.3. Decision Matrix

| Result | Condition | Action |
| --- | --- | --- |
| PASS | Both ON/OFF valid, mixed-version stable, propagation met, data compatible | Proceed with planned rollout |
| HOLD | Missing telemetry, small sample, uneven propagation | Hold current cohort/traffic and gather more data |
| FAIL | Either branch fails, data bugs, duplicate side effects, auth bugs | Disable flag or halt rollout; investigate before re-opening |
| ROLLBACK | Severe outage or safe behavior cannot be assured | Set flag OFF, route traffic to Stable, repair data per runbook |

Never interpret "no metrics" as PASS. Without telemetry proving actual request flag states, you lack evidence to expand.

## 13. Common Mistakes When Testing Only One Branch

| Symptom | Root Cause | Prevention |
| --- | --- | --- |
| Deploy succeeds, feature turns on immediately | Bad default flag or missing config | Set safe defaults and test `v2` OFF first |
| Flag turned off yet some Pods run ON | Slow cache/propagation or stale Pod config | Measure propagation, pin config revisions, verify per Pod |
| ON works yet OFF returns errors | Fallback branch untested or data changed | Test OFF after ON against ON-created data |
| `v1` fails on rollback | `v2` wrote schemas/values `v1` cannot read | Expand–Migrate–Contract and test rollbacks |
| Users see inconsistent behaviors | Unstable cohort or multiple evaluations per request | Sticky assignment and single-eval request context |
| Flag provider outage breaks requests | Missing default/cache policy | Define per-flag fail-safes and test outages |
| Payments/events fire twice | Retries or both branches triggering side effects | Idempotency, deduplication, and event count checks |
| Flag OFF yet workers run new logic | Workers miss flag check or scheduler unpaused | Audit all producers, consumers, and jobs |
| Dashboards cannot tell which branch failed | Missing flag state/version labels | Add telemetry before rollout |

## 14. Lab: Dual-Branch Testing of `orders`

**Scenario:** `orders v1` is serving production. `v2` adds a new delivery method behind `NEW_DELIVERY_FLOW`. The team wants to deploy `v2` first, enable internally, then Canary to a slice of tenants while keeping rollback open.

### Part A – Preparation

1. Record image digest, config revision, schema revision, and flag owner.
2. Define default OFF, internal allowlist, and Canary cohort.
3. Verify whether migrations remain `v1`-compatible.
4. Inventory side effects: order writes, event publishing, carrier calls, notifications.
5. Lock error/latency/business guardrails and propagation limits.

### Part B – Testing OFF

1. Deploy `v2` with flag OFF.
2. Send sample order creation requests.
3. Confirm legacy delivery logic, responses, and data match expectations.
4. Confirm zero calls to new carrier API and zero unexpected new events.
5. Compare metrics against `v1` baseline.

### Part C – Testing ON

1. Enable flag for an internal tenant.
2. Resend sample requests with flag ON.
3. Verify new logic, schemas, events, and responses.
4. Test idempotency using controlled retries.
5. Turn off the flag and verify new requests return to OFF.

### Part D – Testing Transition

1. In lab, run `v1` and `v2` concurrently.
2. Send requests through Service/gateway confirming both `v1` and `v2` serve.
3. Enable the flag for a cohort on the supporting version only.
4. Simulate flag provider outage and stale cache.
5. Roll back to `v1` and validate records written while `v2` was ON.
6. Record propagation latency, error counts, side effects, and data checks.

**Completion criteria:** Learners verify both OFF and ON branches work; distinguish version, flag state, and cohort; test mixed-version transitions, propagation, and provider outages; and verify data stays safe across flag disablement and rollbacks.

## 15. Pre-Enablement and Pre-Expansion Checklist

### Versions and Config

- [ ] Image digest, release ID, and config revision recorded.
- [ ] Default flag OFF verified.
- [ ] Legacy version needs no awareness of the new flag to keep serving.
- [ ] Config/secrets and flag provider have explicit outage/cache policies.

### OFF and ON Branches

- [ ] OFF branch preserves fallback behavior and API contracts.
- [ ] ON branch fulfills functionality and business rules accurately.
- [ ] Side effects bounded, idempotent, and reconcilable.
- [ ] Cohorts/allowlists authenticated server-side and stable.
- [ ] Tested ON → OFF transition and measured real propagation latency.

### Transition and Data

- [ ] Critical `version × flag × cohort` combinations tested.
- [ ] Rolling/Canary mixed-version operation verified error-free.
- [ ] Blue-Green cutover and return remain data-compatible.
- [ ] Schema/data follow Expand–Migrate–Contract where needed.
- [ ] Workers, queues, schedulers, and consumers honor matching toggle rules.

### Observability and Recovery

- [ ] Metrics/logs/traces distinguish version, flag state, and release ID.
- [ ] Guardrails exist for errors, latency, resources, and business KPIs.
- [ ] HOLD/FAIL/ROLLBACK criteria and owners defined.
- [ ] Old Stable/images/configs preserved with adequate capacity.
- [ ] Rollback tested against data generated by the ON branch.

**Key takeaway:** A feature flag is only safe when both branches are verified across realistic transitional states. The OFF branch must act as a reliable fallback; the ON branch must execute logic and side effects accurately; coexisting versions must stay data-compatible; and flag updates must propagate to Pods within bounded time. Verify every one of these checks before expanding cohorts or closing the rollback window.
