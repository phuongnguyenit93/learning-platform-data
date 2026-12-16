# Running Old and New Behavior in Parallel During Transition Phases

When replacing a service, algorithm, API, or business flow, cutting over directly from the old behavior to the new behavior can carry high risk. A compatibility bug or business discrepancy that only surfaces under real data can disrupt users immediately after cutover. Running old and new behavior in parallel during a transition phase enables the team to observe outputs of the new version, compare them against the serving behavior, and gather evidence before transferring official authority.

This technique is commonly called shadow execution, shadow traffic, dual-run, or parallel run depending on the implementation. What they share is that two processing paths receive equivalent inputs over a period of time. However, usually only one path is permitted to produce official effects on the system. For comparison results to be meaningful, the team must control input data, side effects, processing order, latency, acceptable differences, and how disagreements between the two versions are handled.

## 1. Goals of Parallel Execution

Parallel execution tests new behavior under near-real conditions before replacing the old behavior. Goals can include:

- Confirming the new version returns equivalent results to the current version for cases where behavior must remain unchanged.
- Detecting intentional or unexpected business discrepancies.
- Measuring performance, latency, error rate, and resource usage of the new processing path.
- Verifying data, schema, API, and dependency compatibility.
- Evaluating behavior on rare edge cases not yet covered by synthetic test data.
- Producing sufficiently trustworthy evidence to decide whether to cut over, continue testing, or roll back.

Parallel execution does not by itself prove the new version is correct. Both versions can return the same wrong result due to shared corrupt data or shared misunderstanding of a requirement. Therefore, comparisons between the two versions must be combined with independent oracles such as business requirements, data invariants, API contracts, regression testing, and targeted manual checks.

## 2. Distinguishing Shadow Run, Dual-Run, and Traffic Splitting

Different execution models carry different risk levels and meanings. Use accurate terminology so everyone understands which path is authorized to take effect.

| Execution Mode | How It Works | Path Producing Official Result | Purpose |
|---|---|---|---|
| Shadow execution | Copies input to the new version; new output is only observed | Old version | Test the new version without affecting user responses |
| Parallel computation | Both versions compute results from the same input; new output is compared | Usually the old version | Compare logic, algorithms, or decisions |
| Dual-write | Both paths write to the target system or two data stores | Source of truth must be explicitly defined | Storage migration or data synchronization; higher risk |
| Traffic splitting | Splits live requests between old and new versions by percentage | The version receiving the request | Canary or gradual traffic shifting |
| Blue-green cutover | Prepares a parallel new environment, then switches traffic | The environment routed to | Cutover with the ability to revert to the previous environment |

Shadow runs are typically suitable when evaluating new behavior without returning its output to users. Traffic splitting is a separate step: a subset of users actually receives responses from the new version. Dual-write may be necessary in certain data migrations, but should not be treated as safe shadow mode because both paths produce side effects.

## 3. Basic Architecture Model

A common shadow model keeps the old version as the primary processing path while duplicating input to the new version in observation mode. The new output is stored for comparison without altering the primary response.

```mermaid
flowchart TD
    A[Incoming request or event] --> B[Router / event dispatcher]
    B --> C[Old version - primary]
    B --> D[New version - shadow]
    C --> E[Official response or side effect]
    D --> F[Shadow output]
    E --> G[Comparison / audit]
    F --> G
    G --> H[Metrics, diff, and reports]
```

The shadow path should have appropriately isolated permissions and resources. If the new version writes directly to the database, sends emails, initiates payments, or emits downstream events, duplicating requests can cause duplicate effects. Those side effects must be blocked or stubbed, or routed into an isolated test-only data area.

A solid design explicitly specifies:

- Which input source is duplicated and at what point.
- Whether payload, headers, identity, correlation ID, and event order are preserved.
- Which version is authorized to return responses and write official data.
- Where shadow results are stored, who has access, and for how long.
- How to handle the shadow path when it is slow, fails, or increases load.
- The mechanism to stop shadow execution immediately when risk arises.

## 4. Selecting Representative Inputs and Ensuring Equivalence

Comparisons are only valuable if both versions process equivalent inputs. Requests, events, business commands, or data snapshots may be mirrored. Note factors that can alter results:

- Payload and schema version.
- Identity, role, tenant, and access permissions.
- Headers, locale, timezone, feature flags, and configuration.
- Receipt time, business timestamp, and event order.
- Data state at processing time.
- Dependencies, caches, external services, and model/rule versions.
- Random seeds, system clocks, and non-deterministic factors.

If the two versions read data state at different moments, output differences may come from data changes rather than logic. For high-precision comparisons, use consistent snapshots, ordered event logs, or reproducible data copies.

For event-driven systems, consider ordering, retries, duplicate delivery, and idempotency. If an event is delivered twice or arrives out of order on one path, output differences might not reflect pure processing logic.

## 5. Controlling Side Effects to Prevent Duplicate Actions

This is the most critical safety requirement during parallel execution. The shadow version usually only needs to compute and produce evidence; it must not accidentally execute actions already performed by the primary version.

Side effects to audit:

| Side Effect | Risk When Duplicated | Control Measure |
|---|---|---|
| Database writes | Duplicate records, double state updates | Use a separate database/schema, transaction rollback, or mock adapter |
| Payments/refunds | Real transactions created twice | Do not call payment providers from shadow; use sandbox or stub |
| Email/SMS/push | Users receive duplicate notifications | Disable senders or route to a capture-only sink |
| Emitting events/messages | Downstream processes the same action twice | Block publishing or use a dedicated shadow broker/topic |
| Third-party API calls | Creates transactions, consumes quota, or incurs cost | Mock/stub, sandbox, or safe-endpoint allowlist |
| File/export generation | Duplicate or overwritten files | Use a separate namespace per run/version |
| Audit logs/analytics | Events double-counted | Tag as shadow and exclude from primary business reports |

Do not rely on a global config flag unless every layer of the application strictly honors it. Inspect adapters and side-effect call paths in every component. Dependency injection can swap real adapters for sink-recording adapters in shadow mode.

Idempotency keys help prevent an operation from executing repeatedly, but are not a reason to send every request through both versions. Keys must be designed around business semantics and used consistently across retries; wrong keys can block valid transactions or still allow duplicate effects.

## 6. Normalizing and Comparing Results

Outputs from the two versions will not always match byte-for-byte. Timestamps, field ordering, internal IDs, floating-point numbers, or metadata can differ even when business meaning is equivalent. Establish canonicalization rules before comparing.

Recommended steps:

1. Select business-meaningful fields and exclude unstable metadata from comparison.
2. Normalize collection order if order is not part of the contract.
3. Normalize timestamps to an agreed timezone and precision.
4. Use numeric tolerances if requirements allow margin of error; never use tolerance to hide business discrepancies.
5. Compare invariants such as totals, quantities, statuses, permissions, and data relationships.
6. Classify diffs into expected, unexpected, inconclusive, or comparison error.

Example diff report:

| Field | Old Version | New Version | Classification |
|---|---|---|---|
| `status` | `CONFIRMED` | `CONFIRMED` | Match |
| `total` | 125000 | 125000 | Match |
| `updatedAt` | 10:15:02.120Z | 10:15:02.141Z | Ignore timestamp delta within approved tolerance |
| `taxCode` | `TX-01` | `TX-02` | Unexpected diff requiring investigation |

Do not store only total diff counts. Retain investigable diff samples, request/event IDs, processing versions, timestamps, and log links. If outputs are too large, store full payloads in an artifact store with appropriate access controls and display only summaries in dashboards.

## 7. Defining Acceptance Criteria Before Running

Do not declare the new version passing simply because most outputs match. Criteria must be grounded in risk and business contracts, and agreed upon before observing metrics.

Example criteria:

- 100% of critical data invariants must match.
- Zero discrepancies in access permissions or tenant isolation.
- Unexpected diffs below a defined threshold for non-critical fields.
- Error rate of the new version does not exceed the allowed threshold.
- p95/p99 latency and resource usage stay within budget.
- Shadow processing does not increase primary response latency beyond limits.
- Zero real side effects triggered by the shadow version.
- All known differences have tickets, owners, and acceptance decisions.

Thresholds must distinguish severe defects from harmless formatting differences. A single diff in an authorization field can be far more severe than thousands of timestamp diffs. Therefore, apply rules per field or business category rather than relying solely on overall match rate.

## 8. Controlling Load, Latency, and Failures on the Shadow Path

Shadow traffic adds load to the new system and can add load to shared data sources or infrastructure. Mirroring 100% of requests without limits can make the new version generate nearly as much load as primary. Capacity planning and throttling mechanisms are required.

Measures:

- Start with a small traffic percentage or a selected subset of requests.
- Cap shadow concurrency, queue depth, request rate, and processing time.
- Use independent timeouts; a shadow timeout must never prolong primary responses.
- Enforce explicit backpressure and drop policies when queues fill up.
- Monitor CPU, memory, connection pools, network, and database load.
- Provide a circuit breaker or kill switch to halt shadow execution when thresholds are breached.
- Do not infinitely retry failed shadow requests.

If the goal is to measure full load capacity, design a dedicated load test. Production shadow traffic is often constrained by permissions, data, and impact; do not assume it replaces controlled benchmarks or performance tests.

## 9. Security and Privacy When Mirroring Traffic

Live requests may contain personal data, tokens, payment details, or customer records. Mirroring traffic to a new system expands where data is processed and stored.

Before enabling shadow mode:

- Identify the data types mirrored and processing purpose.
- Strip or tokenize secrets and unnecessary data.
- Apply equal or stricter access controls and appropriate encryption.
- Restrict logs, diffs, and artifacts by role; establish clear retention rules.
- Do not send sensitive data to sandbox environments or external providers without authorization.
- Log audit records of who enabled/disabled shadow, traffic scope, and storage locations.
- Define how shadow data is deleted when the transition phase ends.

If live data cannot be safely mirrored, use de-identified data or synthetic data with representative distributions. Verify whether de-identification alters relationships or distributions critical to the logic.

## 10. Observability and Tracing Across Both Processing Paths

Each request or event needs a shared correlation ID across the old path, new path, and comparator. Add version and execution-mode metadata to distinguish primary logs from shadow logs.

Information to store:

- Correlation/request/event ID and input timestamp.
- Old/new version, commit, or artifact digest.
- Mode: primary, shadow, canary, or comparison.
- Processing time per path, queue delay, and timeouts.
- Outcome, error class, and diff category.
- Resource usage and count of dropped or sampled requests.
- Artifact/log/trace IDs for detailed investigation.

Dashboards must separate shadow metrics from primary business traffic. Mixing shadow requests into production throughput or error rates distorts operational metrics. Enforce dedicated tags and clear exclusion rules for business reporting.

## 11. Transition Phases

A safe rollout plan typically moves through several stages. Do not jump straight to traffic splitting after a handful of matching comparisons.

| Stage | Activity | Gate to Next Step |
|---|---|---|
| 1. Offline replay | Run the new version on recorded requests/events or synthetic data | No critical errors; diffs are classified |
| 2. Small shadow | Mirror a limited traffic percentage with no real side effects | Stable resources, no unexplained severe diffs |
| 3. Expanded shadow | Gradually increase percentage or input diversity | Match, latency, error, and privacy criteria pass |
| 4. Canary | A subset of traffic receives responses from the new version | User-facing metrics and business invariants meet thresholds |
| 5. Cutover | Shift most or all traffic to the new version | Approved, observed long enough, and rollback ready |
| 6. Stabilization | Monitor post-cutover, keep fallback path for a defined period | No rollback triggers and data is stable |

Offline replay tests logic without impacting the live system, but cannot fully reproduce timing, concurrency, or live dependency states. Live-traffic shadow adds evidence while requiring data and load controls. Canary evaluates real user impact on a subset and carries higher risk than shadow.

## 12. Cutover and Rollback Plan

Before cutover, the team must define how traffic is switched, the authoritative data source, and how to revert. For data migrations, define schema compatibility, dual-read/dual-write if used, migration order, and handling of data written during transition.

A cutover plan should answer:

- Who is authorized to approve and execute the traffic shift?
- Is traffic shifted by percentage, tenant, region, or system-wide?
- Which metrics are monitored during and after cutover?
- What thresholds trigger halting rollout or rolling back?
- What actions revert feature flags, routers, or DNS?
- Is data written by the new version compatible with the old version?
- Is backfill, reverse migration, or reconciliation needed?
- Who is on call and what are the incident communication channels?

Rolling back the application does not mean rolling back data. If the new version writes a schema the old version cannot read, reverting to the old binary can take the system down. Design migrations to remain backward-compatible during the transition window, or prepare a verified data recovery plan beforehand.

## 13. Example Shadow Implementation for an API

Suppose a team is replacing an order fee calculation API. The old API still returns results to clients; the new API receives a copy of the request to compute outputs and store diffs. The following pseudocode illustrates separating primary and shadow paths:

```python
def handle_quote(request, old_service, new_service, diff_store, executor):
    # The old path continues deciding the official response.
    old_result = old_service.calculate(request)

    # Copy sanitized input; forbid shadow from writing real side effects.
    shadow_input = sanitize_for_shadow(request)
    executor.submit(
        compare_shadow,
        shadow_input,
        new_service,
        old_result,
        diff_store,
        request.correlation_id,
    )

    return old_result


def compare_shadow(request, new_service, old_result, diff_store, correlation_id):
    try:
        new_result = new_service.calculate_read_only(request)
        diff = normalize_and_compare(old_result, new_result)
        diff_store.write({
            "correlation_id": correlation_id,
            "result": diff,
        })
    except Exception as error:
        record_shadow_error(correlation_id, classify(error))
```

This is pseudocode, not a complete production implementation. Real systems require queue/concurrency limits, timeouts, submit error handling, redaction, retention, and guarantees that `calculate_read_only` emits no side effects. If the shadow task fails, the primary path must still behave deterministically; never let shadow failures break the primary response.

## 14. Testing and Verification Before Expanding Scope

Before expanding shadow traffic or cutting over, test both the comparison logic and operational safeguards:

- Test that the exact same input is sent to both versions.
- Correlation ID is preserved across both paths.
- Shadow creates zero real side effects.
- Timeouts, exceptions, or full queues on shadow do not affect primary.
- Diffs are normalized and classified accurately.
- Sampling does not drop high-risk cases requiring comparison.
- Shadow metrics are separated from primary business metrics.
- Kill switch halts shadow execution quickly.
- Logs and artifacts are sufficient to reproduce diffs.
- Cutover/rollback has been rehearsed in an appropriate environment.

Create test suites covering expected matches, expected diffs, unexpected diffs, timeouts, dependency errors, missing data, reordered events, and blocked side effects. For data migrations, verify counts, checksums, invariants, and read/write compatibility across both versions.

## 15. Common Mistakes

- **Allowing both versions to write live data:** causes duplicate transactions, notifications, or events.
- **Comparing raw outputs:** generates noisy diffs from timestamps, ordering, or unstable IDs.
- **Looking only at overall match rate:** hides a small number of critical diffs in permissions or currency.
- **Not limiting shadow load:** overloads shared databases or dependencies.
- **Letting shadow affect primary latency:** degrades user experience even though users do not receive new outputs.
- **Not storing correlation IDs:** makes it impossible to pair results from the same input.
- **Using live traffic without data review:** expands access and storage of sensitive data.
- **Cutting over without data rollback:** old binaries may fail to read newly written data.
- **Treating shadow match as sole proof:** both versions can be wrong in the same way.
- **Keeping shadow running indefinitely:** creates infrastructure cost and data risk without a completion decision.

## 16. Parallel Execution Operational Checklist

- [ ] Goal and mode (shadow, parallel computation, dual-write, or traffic splitting) are clearly defined.
- [ ] Old version is the authoritative source of results during the shadow phase.
- [ ] Inputs, identity, schema, timestamps, and ordering are controlled.
- [ ] Shadow side effects are blocked, mocked, or routed to an isolated sink.
- [ ] Shared correlation ID and primary/shadow distinguishing labels exist.
- [ ] Canonicalization, expected diff, and unexpected diff rules are agreed upon.
- [ ] Acceptance criteria for correctness, latency, errors, and resources are defined upfront.
- [ ] Load limits, timeouts, backpressure, sampling, and kill switch are in place.
- [ ] Data is protected, and redaction and retention are approved.
- [ ] Dashboards separate shadow metrics from primary business metrics.
- [ ] Appropriate offline replay, shadow, canary, and stabilization phases are planned.
- [ ] Cutover has an owner, approval, rollback thresholds, and a data plan.
- [ ] Side effects, shadow failures, diffs, and rollback have been tested.
- [ ] End date for shadow and clear transition criteria exist.

## Conclusion

Running old and new behavior in parallel reduces risk during system replacement by testing the new version on equivalent inputs before transferring authority. Success depends on keeping one authoritative source of results, blocking duplicate side effects, normalizing comparisons, controlling load, and protecting data. Teams must define acceptance criteria, inspect diffs by severity, prepare cutover/rollback, and set an end date for the transition period. Only when there is sufficient evidence of correctness, performance, and recoverability does switching to the new version have a reliable operational foundation.
