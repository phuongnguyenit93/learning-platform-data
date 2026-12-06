# Coordinating Multiple Flags and Controlling Combinatorial Test Explosion

**Chapter: Feature Flags**

This lesson belongs to `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Feature flags allow enabling, disabling, or tuning a behavior without necessarily redeploying the application. When a service has multiple flags affecting its execution flow simultaneously, the number of possible states grows rapidly. Testing every combination can exceed team capacity; testing each flag only in isolation easily misses cross-flag interaction bugs.

The goal is selecting a justified test set: modeling dependencies and constraints among flags, applying pairwise or higher-order testing where appropriate, prioritizing high-risk combinations, and managing flag lifecycles to shrink the state space you must maintain.

## 1. Why Does the Number of Combinations Grow Rapidly?

A boolean flag has two states: on and off. With $n$ independent flags, the number of combinations is:

```text
Number of combinations = 2^n
```

| Boolean Flags | Combinations |
| ---: | ---: |
| 1 | 2 |
| 4 | 16 |
| 6 | 64 |
| 8 | 256 |
| 10 | 1,024 |
| 12 | 4,096 |
| 15 | 32,768 |
| 20 | 1,048,576 |

If some flags take more than two values, combinations grow even faster. For instance, 8 flags with 3 values each yield:

```text
3^8 = 6,561 combinations
```

In practice, flags represent several types:

- Boolean: on/off.
- Variant: choosing algorithm A, B, or C.
- Percentage: 0%, 10%, 50%, or 100% allocation.
- Targeting rule: enabled by user, tenant, region, or internal group.
- Configuration flag: adjusting timeouts, limits, or processing thresholds.

Not every combination is valid or meaningful. Some flags depend on others; some are mutually exclusive; some operate only on a specific schema version or user segment. Model the state space first before counting tests.

## 2. Building a Flag Inventory and Identifying Blast Radius

Before constructing a test matrix, catalog all flags affecting the service.

| Attribute | Information to Record |
| --- | --- |
| Flag key | Stable, unique flag identifier |
| Purpose | Behavior or decision controlled |
| Value type | Boolean, variant, percentage, or rule |
| Default value | Behavior when config is missing or provider fails |
| Owner | Accountable team |
| Scope | Service, route, tenant, user, or region |
| Dependency | Flags or preconditions required beforehand |
| Exclusion | Flags or modes that must not be enabled simultaneously |
| Data impact | Schema, cache, event, or data effects |
| Risk | Severity if a combination fails |
| Lifecycle | Release, experiment, operational, permission, or other type |
| Expiry / review date | Date to evaluate or remove the flag |

Group flags by behavior and impact domain. For example, flags modifying checkout, pricing, and payment are far more likely to interact than a flag changing UI colors.

Never treat flag names as sufficient documentation. Document meaning, valid values, owners, and dependencies so test authors understand real configurations.

## 3. Modeling Dependencies and Constraints

Two common relationships:

- **Dependency:** flag A is only meaningful or allowed when flag B is already enabled.
- **Exclusion:** two flags or variants must not be enabled at the same time.

Consider a checkout service with four flags:

| Symbol | Flag | Meaning |
| --- | --- | --- |
| C | `checkout_v2` | Enables new checkout flow |
| P | `pricing_v2` | Enables new pricing engine |
| R | `risk_engine_v2` | Enables new risk scoring engine |
| A | `async_invoice` | Issues invoices asynchronously |

Constraints:

- `checkout_v2 = on` requires `pricing_v2 = on`.
- `risk_engine_v2` and `async_invoice` are independent in this example.
- If `pricing_v2` does not yet support the current schema, `checkout_v2` must not be enabled.

Valid conditions can be expressed as:

~~~text
checkout_v2 == on  =>  pricing_v2 == on
~~~

Other constraint examples:

~~~text
new_payment == on  => payment_api_version == v3
legacy_mode == on  => new_mode == off
region == "EU"     => privacy_policy == "strict"
variant != "B"     => experiment_group != "B"
~~~

Enforce constraints both in flag configuration and in tests. If the system permits invalid combinations, add validation or guardrails to block releases from proceeding.

Never discard a combination merely because it seems rare. An uncommon combination might still represent a critical payment, authorization, or data migration path.

## 4. Exhaustive Testing: When to Test Every Combination

Exhaustive testing runs every valid combination. It is the best option when the state space is small and each combination can be tested at acceptable cost.

Use exhaustive testing when:

- Flag or variant counts are low.
- Logic heavily impacts money, access control, or data integrity.
- Flags have tight dependencies that shrink valid combinations significantly.
- Automated tests execute fast and reliably.
- A critical state set must be fully verified prior to cutover.

For instance, 4 independent boolean flags have 16 combinations, easily covered at unit or integration level. With 15 independent flags, 32,768 combinations make test suites slow and hard to triage; narrow the space using constraints, pairwise coverage, and risk-based testing.

Exhaustive coverage across flag states does not mean all data inputs, users, routes, and concurrency conditions are covered. Document explicitly which dimensions are covered.

## 5. Pairwise Testing: Covering Every Pair of Values

Pairwise testing selects a test suite such that every valid pair of values across every pair of flags appears at least once. It builds on the practical observation that most interaction bugs stem from two factors combining.

For our four flags C, P, R, A with constraint $C \Rightarrow P$, an illustrative pairwise test set looks like:

| Test | C: checkout v2 | P: pricing v2 | R: risk v2 | A: async invoice |
| ---: | --- | --- | --- | --- |
| 1 | Off | Off | Off | Off |
| 2 | Off | Off | On | On |
| 3 | Off | On | Off | On |
| 4 | Off | On | On | Off |
| 5 | On | On | Off | Off |
| 6 | On | On | On | On |
| 7 | Off | Off | On | Off |
| 8 | On | On | Off | On |

This matrix merely illustrates a set covering valid value pairs in the model above. Every row satisfies $C \Rightarrow P$. In real test suites, use a covering-array generator and re-verify pair coverage after applying constraints.

Advantages:

- Shrinks test count compared to exhaustive testing.
- Covers every valid two-flag state pair.
- Fits many boolean or multi-variant flags well.
- Easier to run in CI as flag counts grow.

Limitations:

- Does not guarantee catching bugs triggered only when three or more flags interact.
- Does not automatically cover data inputs, roles, regions, browsers, or concurrency unless modeled as dimensions.
- Output quality depends on constraint accuracy and input value modeling.

Pairwise coverage is a solid baseline, not proof that every hazardous combination has been checked.

## 6. Higher-Order Testing: When 3-Way or Higher Interactions Matter

Some bugs surface only when three or more conditions hold simultaneously. Examples:

- `checkout_v2` + `pricing_v2` + `risk_engine_v2` miscalculates totals.
- New cache + `async_invoice` + retries creates duplicate invoices.
- Permission flag + tenant targeting + API v3 leaks data.
- New feature flag + schema migration + legacy worker drops events.

Higher-order testing checks every valid combination of $k$ flags at once:

- 2-way: pairwise.
- 3-way: every valid triple of values.
- 4-way: every valid quadruple of values.

Increasing $k$ grows test counts sharply, so focus higher $k$ on high-risk flag clusters rather than the entire system.

For example, apply pairwise across all 12 flags, while running 3-way across `{checkout_v2, pricing_v2, risk_engine_v2, payment_api_v3}` because those four jointly affect transactions.

Select $k$ based on:

- Impact severity if a bug hits.
- Number of flags touching the same flow.
- Past incidents and interaction bug history.
- Degree of data or schema coupling.
- Testability and execution cost.

## 7. Risk-Based Testing: Prioritizing High-Impact Combinations

Not all combinations carry equal likelihood or impact. Combine combinatorial coverage with risk scoring.

A simple scoring model:

```text
Risk score = Likelihood × Impact × Interaction factor
```

Score each factor on an internal scale such as 1–5. Treat this as a prioritization aid, not exact statistical probability.

| Scenario | Likelihood | Impact | Priority |
| --- | --- | --- | --- |
| UI color flag + tooltip flag | Low to medium | Low | Pairwise or smoke test |
| Checkout v2 + pricing v2 | High | High | Integration and higher-order |
| Payment v3 + new retry + idempotency flag | Medium | Very high | Exhaustive within cluster, fault injection |
| Permission flag + tenant targeting | Medium | Very high | Permission matrix and cross-tenant access tests |
| Cache v2 + schema migration + legacy worker | Medium | High | Compatibility, replay, and rollback tests |

High-priority domains:

- Payments, pricing, tax, refunds, and reconciliation.
- Authentication, authorization, and tenant isolation.
- Database schemas, event schemas, and message consumers.
- Retries, idempotency, cache invalidation, and concurrency.
- Flags altering allocation algorithms or core business rules.
- Flags controllable simultaneously by overlapping targeting rules.

## 8. Combining Covering Arrays with Constraints

A covering array represents a test suite covering every valid sub-combination of size $k$. With constraints, only valid rows enter the generated suite.

Process:

1. List flags and possible values.
2. Define dependencies, exclusions, and environment conditions.
3. Build an automatically checkable constraint model.
4. Pick strength: 2-way, 3-way, or higher.
5. Generate the covering array.
6. Filter out rows violating constraints.
7. Verify coverage across all valid pairs or $k$-tuples.
8. Add high-risk scenarios and critical business flows.
9. Version the test set alongside the flag model for reproducibility.

Illustrative pseudocode:

~~~text
flags = load_flag_model()
constraints = load_validity_rules()

all_candidates = generate_combinations(flags)

valid_cases = [
    case for case in all_candidates
    if constraints_are_satisfied(case, constraints)
]

suite = generate_covering_array(
    valid_cases,
    strength=2
)

assert covers_all_valid_pairs(suite, valid_cases)

suite += add_high_risk_scenarios(flags, constraints)
run_tests(suite)
~~~

This is a conceptual workflow. Real generators build covering arrays directly from the model and constraints without materializing the full Cartesian space first. When combination counts are huge, avoid building exhaustive lists in memory just to filter them.

Each test case should record:

- Flag model version.
- Set of flag values.
- Applied constraints.
- User/tenant/region context.
- Dataset or fixture.
- Expected result.
- Coverage strength and risk group.
- Test outcome, release ID, and commit SHA.

## 9. Testing Targeting and Real-World User Contexts

Feature flags are rarely simple global booleans. One flag can evaluate differently by user, tenant, region, plan, or cohort.

Test across targeting dimensions:

| Targeting Dimension | Test Cases |
| --- | --- |
| User | Allowlisted user, non-allowlisted user |
| Tenant | Pilot tenant, standard tenant, custom-configured tenant |
| Region | Enabled region, unsupported region, unknown-region fallback |
| Plan / entitlement | Entitled tier vs. unentitled tier |
| Cohort / percentage | User stays consistently in one cohort without unexpected switching |
| Role | Admin, operator, member, anonymous |
| Environment | Development, staging, production |

With percentage rollouts, grouping should remain deterministic by a suitable ID such as `userId` or `tenantId`. Avoid re-randomizing per request when users must keep one variant throughout a session.

Verify rule precedence. For example, allowlists may outrank percentage rollouts; tenant rules may override region rules. Without defined precedence, the same user can receive conflicting evaluations across services.

## 10. Testing Interactions with Data and Application Versions

Flags can alter database reads/writes, caches, events, or APIs. When two app versions coexist during Rolling Update or Blue-Green deployments, active flag combinations must stay compatible with existing data.

Example schema change flow:

1. Add new fields backward-compatibly.
2. Deploy code capable of reading both old and new structures.
3. Enable the flag to write the new field for a pilot cohort.
4. Inspect data and verify consumers.
5. Expand rollout once data validates cleanly.
6. Switch read logic to the new field.
7. Remove old fields only after no code or consumer depends on them.

Never enable a flag writing a new schema if older workers or services cannot parse it. Test state pairs such as:

- New app + old schema.
- New app + new schema.
- Old app + expanded schema.
- Flag ON + old worker.
- Flag OFF + data already written in the new format.

Rolling back a flag does not undo already-written data. For incompatible changes, plan a roll-forward fix or controlled reverse migration.

## 11. Controlling Flags During Progressive Rollouts

Feature flags and deployment strategies work together while owning distinct duties:

- Deployment strategies decide which code version receives traffic.
- Feature flags decide which behavior inside that code activates for a user group.
- Observability confirms both the code version and flag state that handled each request.

A rollout matrix to track:

| Release Version | Flag State | Cohort | Meaning |
| --- | --- | --- | --- |
| Stable 3.1 | `checkout_v2` off | All users | Legacy behavior |
| Candidate 3.2 | `checkout_v2` off | Shadow/test | Verify new code with feature disabled |
| Candidate 3.2 | `checkout_v2` on | Internal cohort | Verify new feature with small internal group |
| Candidate 3.2 | `checkout_v2` on | 5% users | Controlled external expansion |
| Candidate 3.2 | `checkout_v2` on | 100% users | Complete rollout if guardrails pass |

When diagnosing bugs, logs and traces should capture release ID and evaluated flag variants. Never log full targeting payloads or PII; log only keys and variants needed for investigation.

A typical release workflow:

1. Deploy code with flags defaulting to off.
2. Run smoke tests in the off state.
3. Enable for internal cohort.
4. Run pairwise/higher-order tests across related flags.
5. Open to a small percentage of users.
6. Compare error rate, latency, and business metrics by version + flag variant.
7. Expand gradually while guardrails hold.
8. Disable or roll back the flag on bugs; roll back code if the release itself is broken.
9. Once stable, retire the flag and legacy code as planned.

Never leave flags lingering indefinitely after rollout finishes. Old flags bloat supported states and expand test matrices.

## 12. Feature Flag Lifecycle and Cleanup

Every flag should track lifecycle stages:

| Stage | Goal | Action |
| --- | --- | --- |
| Planned | Define purpose and owner | Declare key, default, dependencies, and review date |
| Implemented | Code supports the flag | Test on/off states and fallbacks |
| Internal | Enabled for internal group | Verify behavior and telemetry |
| Rolling out | Expanding by cohort/percentage | Track metrics per flag variant |
| Fully enabled | Broadly enabled | Prepare removal of legacy code branch |
| Cleanup | Remove obsolete flag and logic | Delete config, legacy branch, and obsolete tests |
| Archived | No longer evaluated at runtime | Preserve history and close owner task |

Distinguish flag types:

- **Release flag:** governs feature launch; usually short-lived.
- **Experiment flag:** supports experiments and retains cohort/variant tracking.
- **Operational flag:** toggles runtime behavior or load shedding; can live longer with an operational owner.
- **Permission flag:** controls entitlements or access; governed as access logic rather than rollout tooling.

Do not delete operational or permission flags merely because they are old. Evaluate purpose and dependencies before cleanup.

## 13. Observing and Diagnosing Interaction Failures

Aggregate metrics hide bugs occurring only under one flag combination. Tag telemetry with bounded dimensions:

- Release ID or service version.
- Key flag names and variants.
- Route template.
- Region or cohort.
- Business outcome.
- Error category.

Never place `userId`, `email`, `sessionId`, or arbitrary targeting values in high-cardinality metric labels. Use access-controlled logs/traces for per-request investigation.

When an interaction failure surfaces:

1. Identify the request's version and flag variants.
2. Reproduce user/tenant/region context using safe fixtures.
3. Inspect dependencies and constraints between flags.
4. Narrow the failing combination by toggling flags off one by one in a controlled way.
5. Re-run tests against identical datasets and state.
6. Determine whether the bug stems from code version, flag rules, data, or cross-service interaction.
7. Add a regression test for the failing combination.

Binary isolation can shrink large combinations, provided valid constraints are respected. Flipping one flag can alter the workflow and mask the root failure because dependencies shifted; verify minimized cases with controlled tests.

## 14. Lab: Building a Multi-Flag Test Matrix

Run in lab or staging using a simulated checkout service with four flags C, P, R, A from the earlier example and constraint $C \Rightarrow P$.

**Step 1 – Model the flags**

- Record each flag's name, value type, and default.
- Declare dependencies and exclusions.
- Identify affected routes, tenants, roles, and data.
- Mark flags touching money, permissions, or data writes.

**Step 2 – Compute the state space**

- Calculate theoretical combinations.
- Apply constraints to find valid combinations.
- Document invalid combinations and reasons.
- Assign clusters to exhaustive, pairwise, or 3-way testing.

**Step 3 – Generate the test suite**

- Generate a pairwise covering array for the general flag set.
- Verify valid-pair coverage.
- Add higher-order cases for checkout/pricing/risk/payment.
- Add defaults, provider timeouts, and unreadable-config cases.

**Step 4 – Execute tests**

- Run unit tests per flag.
- Run integration tests for combinations.
- Run targeting tests by user/tenant/region.
- Run data contract and migration tests.
- Log version, flag variants, and test case IDs in results.

**Step 5 – Inject an interaction failure**

- Inject a controlled bug triggered only when three flags are enabled together.
- Verify the pairwise suite can miss the 3-way bug.
- Add 3-way tests and confirm the bug is caught.
- Verify flag rollback and data compatibility.

**Step 6 – Cleanup**

- Identify flags finished rolling out.
- Remove verified release flags and legacy code paths.
- Update catalog and ownership records.
- Re-run the remaining active test suite.

### Record Sheet

| Item | Result to Record |
| --- | --- |
| Flag inventory | Key, type, default, owner, and lifecycle |
| Dependency | Preconditions that must be enabled first |
| Exclusion | States that must not combine |
| State space | Total combinations vs. valid combinations |
| Coverage | Exhaustive / pairwise / 3-way / risk-based |
| Test suite | Test count and verified coverage |
| Context | User, tenant, region, role, and dataset |
| Data compatibility | Schema, events, caches, and workers |
| Observability | Release ID, flag variants, errors, and business metrics |
| Cleanup | Removed flags, owners, and review dates |
| Conclusion | Pass / Fail / Inconclusive and remaining risks |

## 15. Completion Criteria

A multi-flag system is under control when operations and engineering teams prove:

- Every active flag has an explicit key, purpose, owner, default, and lifecycle.
- Dependencies, exclusions, and constraints are modeled and checked automatically.
- Theoretical vs. valid combination counts are known.
- Exhaustive testing covers small spaces or critical high-risk clusters.
- Pairwise or higher-order strength is chosen by interaction and risk level.
- Covering arrays are re-verified for coverage after constraint filtering.
- Targeting across user, tenant, region, role, and cohort is tested.
- Schemas, events, caches, and workers stay compatible during rollout.
- Logs/metrics/traces identify versions and flag variants without cardinality spikes or data leaks.
- Release flags are cleaned up upon completion; operational and permission flags retain owners and dedicated workflows.

Flag count alone does not determine test quality. Quality comes from accurate state modeling, explicit constraints, risk-aligned coverage, and retiring obsolete flags. Pairwise keeps routine interaction testing practical; higher-order and exhaustive testing guard the highest-consequence flows.
