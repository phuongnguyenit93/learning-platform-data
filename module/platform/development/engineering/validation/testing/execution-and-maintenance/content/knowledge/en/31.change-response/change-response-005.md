# Feature Flags, Toggle Timing, and Their Corresponding Test Lifecycle

Feature flags allow application behavior to be altered via configuration evaluated at runtime. Teams can deploy code first, enable features only internally, gradually open them to a user cohort, quickly turn them off during incidents, and remove old code branches once rollout completes. This approach lowers deployment risk, but introduces additional states that must be tested: flag off, flag on, enabled by cohort, unsynchronized config, and expired or deleted flags.

If tests run with only one flag state, teams can miss bugs in the remaining branch. If flags are toggled manually during tests, results can vary across runs. If flags remain long after a feature is released, the test suite must keep verifying unnecessary branches and the organization must maintain complex configurations.

**Feature flags, toggle timing, and their corresponding test lifecycle** is the practice of managing behavior-controlling configurations alongside a testing strategy from the moment a flag is created, verified, rolled out, operated, and disabled until removal. Each phase must define the flag state, target user group, expected behavior, required evidence, and required test suite.

Within the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, feature flags directly impact run configuration, test data, isolation, regression, and quality gates. Tests must prove both flag-on and flag-off behavior within required scopes; rollouts need observation and rollback criteria; cleanup must remove obsolete tests and code branches while preserving essential regression coverage.

## 1. What Is a Feature Flag?

A feature flag (also called a feature toggle) is a control mechanism allowing an application to select behavior based on runtime configuration or conditions. A flag typically has:

- A stable name or ID.
- A boolean on/off value or multi-state value set.
- Applicable environments.
- Targeting rules by user, tenant, region, cohort, or other attributes.
- Rollout percentage if using percentage rollout.
- Default value and fallback behavior.
- Owner, purpose, creation date, and expected expiration date.
- Change history and actor identity.

For example, an application may deploy a new checkout page but enable it only for internal employees first. The new code is already in the build, while the flag decides which requests enter the new flow. When observability data confirms stability, the team expands scope and enables it for all users.

Feature flags are not an authorization mechanism. A flag hiding a UI button does not replace server-side authorization checks. Users can still call APIs directly; servers must enforce permissions and tenant boundaries under an independent policy.

## 2. Separating Flag State from Rollout State

A flag can evaluate to enabled or disabled for a specific context while rollout progresses independently. Do not conflate these concepts:

- **Flag evaluation:** the result of evaluating the flag for a request/user/tenant, e.g., `true` or `false`.
- **Targeting:** rules determining which contexts receive which value.
- **Rollout stage:** deployment phase such as internal, canary, percentage, or general availability.
- **Lifecycle status:** governance status of the flag such as proposed, active, cleanup pending, or archived.
- **Application behavior:** the actual code branch executed after receiving the evaluation result.

For instance, a flag may have governance status `active`, rollout at 20%, and return `true` only for 20% of the eligible cohort. Users outside the cohort still receive `false`. A test checking only the `enabled` field in a dashboard does not prove the application executed the intended branch.

Tests must verify both the evaluation outcome and the application behavior after evaluation. When investigating failures, record context and config revision to know which request received which value.

## 3. Feature Flag Types and Testing Objectives

Common flag categories:

| Flag Type | Purpose | Risks Requiring Testing |
|---|---|---|
| Release flag | Hide or expose features during rollout | Both old and new branches, rollout, cleanup |
| Experiment flag | Segment groups to compare experiences or metrics | Stable assignment, non-overlapping cohorts, accurate metrics |
| Operational flag / kill switch | Enable/disable capabilities during operations or incidents | Fast disable, safe fallback, controlled side effects |
| Permission/entitlement-related flag | Control feature availability by plan or condition | Entitlement sync; authorization still checked independently |
| Configuration flag | Select algorithms, providers, or processing modes | Valid values, defaults, compatibility, and fallbacks |

A flag may serve multiple purposes, but should have one primary purpose and owner. Do not use long-lived release flags as substitutes for business configuration or permission systems without explicit design and policy.

## 4. Feature Flag Management Lifecycle

A typical lifecycle:

1. **Proposed:** define purpose, owner, scope, and removal plan.
2. **Created:** create flag with key, default, targeting, and metadata.
3. **Dark/deployed off:** code is deployed, but the flag is off for users.
4. **Internal:** enabled for developers, QA, or internal groups.
5. **Canary:** enabled for a small defined group.
6. **Progressive rollout:** expanded by percentage or cohort.
7. **General availability:** enabled for the entire supported scope.
8. **Cleanup pending:** preparing to delete the flag and old branch.
9. **Removed/archived:** code branch and flag configuration are no longer used.

Stage names may vary across organizations. What matters is that each transition has entry/exit criteria, an owner, corresponding tests, and evidence. A flag should not stay active indefinitely simply because nobody owns cleanup.

## 5. Defining Default States Before Writing Tests

Every flag needs an explicit default for failure scenarios:

- Flag does not yet exist in the provider.
- SDK has not yet loaded configuration.
- Config cache is empty or expired.
- Context lacks targeting attributes.
- Flag has an invalid value or incompatible schema version.
- Provider times out or loses connectivity.
- Application runs offline or starts before config is ready.

Defaults must match product design and safety requirements. For example, an unrolled feature may default to off; an operational switch protecting a critical capability may have a different fallback. Do not blindly set every flag default to `false` without analyzing consequences.

For each scenario, document:

- Evaluation value.
- Code branch executed.
- Whether the request proceeds or returns an error.
- Whether a local cached value is used.
- Whether warning logs/metrics are emitted.
- Impact on data or side effects.

## 6. Flag State Matrix to Test

A baseline matrix:

| Scenario | Flag Evaluation | Behavior to Verify |
|---|---|---|
| Flag off | `false` | Old branch or fallback executes |
| Flag on | `true` | New branch executes accurately |
| Flag missing | Default per policy | Safe, observable behavior |
| Context missing attributes | Default/targeting fallback | No crash or accidental privilege escalation |
| Provider unreachable | Cache/default per policy | Request handled properly under failure conditions |
| Config changed | New value per propagation contract | Effective timing is controlled |
| Flag expired or archived | Per migration/cleanup policy | No dependency on deleted key |
| User outside cohort | `false` or control variant | Does not receive out-of-scope feature |

Not every flag needs every case. Select cases based on flag type, provider architecture, risk, and propagation contract.

## 7. Testing the Flag-Off Branch

The off branch is often neglected because the old code existed before the new feature was added. However, new code can affect setup, dependencies, schemas, or shared state even when the flag is `false`.

Verify:

- Legacy behavior still satisfies requirements.
- New dependencies are not invoked unless required by the off branch.
- No unintended new events, records, or side effects are created.
- Legacy response contracts or UI are not altered.
- Evaluation does not significantly increase latency.
- Data migrations and compatibility remain intact.
- `false` genuinely selects the old branch rather than merely hiding UI elements.

The off branch is a critical regression layer during dark launches and progressive rollouts. If new code is deployed dark, a bug affecting the old branch can still impact all users.

## 8. Testing the Flag-On Branch

The on branch must thoroughly test the new behavior:

- Preconditions and valid/invalid inputs.
- Business rules and state transitions.
- API/UI contracts.
- Persistence and transactions.
- Events, notifications, and side effects.
- Authorization and tenant isolation.
- Error paths, timeouts, and dependency failures.
- Performance and resource usage if the change has impact.
- Telemetry and business metrics to observe.

Do not assert only that flag evaluation returns `true`. Verify that the application actually traverses the new branch and produces expected outcomes. Across multiple services, verify that flag context is propagated or evaluated consistently across boundaries.

## 9. Testing Targeting by User, Tenant, and Cohort

Targeting can be based on:

- User ID or account ID.
- Tenant/organization.
- Role or entitlement.
- Region/country.
- Platform/browser/app version.
- Cohort or experiment assignment.
- Permitted custom attributes.

For each rule, test both matching and non-matching cases. For example:

| Context | Rule | Expected |
|---|---|---|
| Internal user on allowlist | Match | Flag on |
| Regular user outside allowlist | No match | Flag off |
| Selected tenant | Matches tenant rule | Flag on |
| Other tenant | No match | Flag off |
| Context missing tenant ID | Insufficient attributes | Safe default |
| User lacking entitlement | Fails entitlement rule | Flag does not grant access |

Avoid using real emails or personal data unnecessarily. Use account aliases or stable test identities.

## 10. Distinguishing Targeting from Authorization

Targeting decides which users are included in an experience or rollout. Authorization decides whether an actor is permitted to perform an action on a resource.

For example, a flag enables an invoice management page for 10% of users. Users in the cohort still need the proper permission to view their tenant's invoices. Unauthorized users must not gain access just because the flag evaluates to `true`.

Tests should cover all combinations:

- Flag on + authorized actor.
- Flag on + unauthorized actor.
- Flag off + authorized actor.
- Flag off + unauthorized actor.

Authorization expectations must follow security policy. Never let flag evaluation substitute for server-side access control or expose new APIs to unauthorized actors.

## 11. Percentage Rollouts and Cohort Stability

Percentage rollouts typically select cohorts using hashing or deterministic assignment based on a key such as user ID. Verify:

- The same subject receives stable assignments per contract.
- Increasing rollout percentage does not randomly flip already-enabled cohorts outside policy.
- Users/tenants are not assigned to incompatible variants.
- Hashing/bucketing behaves accurately at boundaries.
- Assignment does not depend on test order or worker.
- Missing or changing context keys are handled properly.
- Cohort distribution matches statistical goals when needed.

Do not test percentages by expecting exactly 20 out of 100 users in a small sample. Hash assignment may not produce exact ratios on small samples. To verify distribution, use sufficiently large samples, tolerances, and agreed statistical methods; unit tests for bucketing should check deterministic boundaries.

## 12. Testing Variants in Experiment Flags

Experiment flags may return multiple variants such as `control`, `treatment A`, and `treatment B`. Tests must verify:

- Variants belong to the configured set.
- Assignment is stable per the experiment contract.
- Control and treatment are grouped accurately.
- Ineligible subjects receive no assignment.
- Metric events tag the right experiment/variant.
- Exposure events are neither duplicated nor omitted per contract.
- Variants do not leak data or alter access permissions.
- Results are reproducible in tests using fixed assignments.

Do not hardcode a production user into a treatment for testing. Use synthetic identities or controlled test contexts. For statistical experiments, integration tests verify assignment/telemetry; evaluating product impact requires separate analytical methods.

## 13. Flag Activation Timing

Flags can be enabled:

- Immediately after deployment.
- On a defined schedule.
- When health/metric criteria are met.
- After manual approval.
- By cohort or rollout percentage.
- After migrations or dependencies are ready.
- Upon an event or business state.

Tests must verify triggers and effective timing. If scheduled, specify timezone, clock source, inclusive/exclusive boundaries, and behavior when the scheduler runs late.

Do not assume flag updates take effect instantaneously if the provider uses polling, caching, or asynchronous propagation. Expected timing must come from the flag service contract and product requirements.

## 14. Testing Schedules and Time Boundaries

For scheduled flags, test:

- Before start time.
- Exactly at start time per rule.
- After start time.
- Before end time.
- Exactly at end time.
- After expiration.
- Late or repeated scheduler execution.
- Clock skew or misconfigured timezone.

Use a controllable clock in unit/component tests to avoid waiting in real time. Example:

~~~java
@Test
void featureIsEnabledAtConfiguredStartTime() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-12-11T10:00:00Z"),
        ZoneOffset.UTC
    );

    FeatureWindow window = new FeatureWindow(
        Instant.parse("2026-12-11T10:00:00Z"),
        Instant.parse("2026-12-12T10:00:00Z")
    );

    assertTrue(window.isActive(clock.instant()));
}
~~~

This is an illustrative example. Boundary conditions must follow the contract and may be inclusive or exclusive. Do not let tests depend on the runner machine's timezone.

## 15. Disabling Flags and Rollback Timing

Disabling a flag can be an operational mitigation during an incident or the end of a rollout. Tests must verify:

- The off value propagates to all instances.
- New requests route to the proper fallback branch.
- In-flight requests complete per policy.
- In-progress background jobs/consumers behave as specified.
- Side effects are not duplicated during the branch switch.
- State created by the on branch remains compatible with the off branch.
- Cache/config refreshes do not retain stale state past the limit.
- Monitoring confirms traffic shifted back to the off branch.

Do not assume disabling a flag undoes written data. If a feature created new schemas, records, or events, rollback behavior requires explicit design such as compatibility, compensation, or roll-forward.

## 16. Kill Switches and Operational Flags

Kill switches are typically used to disable a capability during incidents. Because impact can be large, tests must verify:

- Authorized actors/roles can toggle the switch.
- Changes produce audit records.
- The flag takes effect within the specified target time.
- Fallback does not cause data loss or violate invariants.
- Alerts trigger if the provider/config fails.
- Re-enabling works after recovery conditions are met.
- Toggling does not accidentally disable independent capabilities.

Kill switch testing should occur in safe environments with synthetic data and test dependencies. Do not test disabling production capabilities or changing live flags without authorization and an approved operational plan.

## 17. Separating Tests by Flag Lifecycle Stage

Not every test must run at every stage. A sample strategy:

| Stage | Goal | Key Tests |
|---|---|---|
| Created | Valid configuration and defaults | Unit/config validation, schema, missing key |
| Dark/deployed off | New code does not impact users | Off-branch regression, compatibility, no unintended side effects |
| Internal | New branch works for a small cohort | On-path tests, roles, data, telemetry |
| Canary | Catch issues at small scale | Smoke, integration, health/business metrics |
| Progressive rollout | Safe expansion | Targeting, cohort stability, performance, error rates |
| General availability | New behavior is default | Full required regression, old path compatibility |
| Cleanup pending | Prepare to remove flag | Flag removal tests and remaining behavior |
| Removed | No dependency on flag | Build, static search, post-cleanup regression |

Specific stages and test sets depend on risk. For a low-impact content flag, testing can be lighter than for a flag altering payments, authorization, or data models.

## 18. Test Matrix for Flag Lifecycle

A matrix for a release flag may include:

| Test ID | Flag State/Context | Behavior to Confirm | Stage |
|---|---|---|---|
| FF-01 | Off, regular user | Legacy flow remains correct | Dark |
| FF-02 | On, internal user | New flow is correct | Internal |
| FF-03 | On, unauthorized user | Server still denies | Internal |
| FF-04 | Missing flag | Policy default applies | Created |
| FF-05 | Provider unavailable | Proper fallback applies | Created/Canary |
| FF-06 | Cohort outside targeting | Does not receive feature | Canary |
| FF-07 | Config just changed | Propagation meets SLA | Progressive |
| FF-08 | Flag off after being on | State and side effects remain safe | Rollback |
| FF-09 | Flag removed | No key dependency remains | Cleanup |

Each test case should record requirement, owner, test data, environment, and evidence. A clear matrix shows which tests are required for the gate at each stage.

## 19. Avoiding Flag Combination Explosion

When a system has many flags, combinations grow rapidly. With `n` binary flags, there can be `2^n` configurations. Do not run every combination if many flags are independent or certain combinations are unsupported.

Select combinations based on:

- Flags with dependencies or mutual exclusions.
- Two flags affecting the same component/state.
- Flags altering APIs/schemas/data.
- Flags related to security, payments, or permissions.
- Defect history from flag interactions.
- Valid combinations permitted in production.
- Default and fallback combinations when providers fail.

Pairwise/combinatorial testing can cover pairs of values for independent flags, while keeping dedicated tests for high-risk combinations and critical invariants. Pairwise testing does not guarantee catching defects that only occur when three or more conditions coincide.

Do not generate invalid combinations and treat failures as product defects. Document constraints between flags and enforce validators at configuration time.

## 20. Controlling Ordering and Interactions Between Multiple Flags

When multiple flags govern the same flow, determine:

- Which flag has higher precedence?
- Is one flag effective only when another is enabled?
- Which combinations are forbidden?
- What is the fallback value when one flag is missing?
- Is the flag evaluated once per request or multiple times across steps?
- Can a single request observe different config revisions across services?

Example:

~~~text
new_checkout_enabled = true
new_payment_provider_enabled = false

Expected:
- Checkout uses the new UI.
- Payment remains on the approved provider path.
- No request is sent to the disabled provider.
~~~

This is an illustrative example. Dependencies and precedence must be defined in design/contracts. If two flags must switch atomically, use versioned configurations or atomic rollout transactions instead of assuming separate updates will synchronize.

## 21. Testing Propagation and Caching

Flag providers may distribute configurations via polling, streaming, local caches, or push notifications. Tests must identify:

- Current config revision.
- Maximum time for changes to take effect.
- Behavior when an instance receives config late.
- Behavior when caches expire.
- Behavior on app restart.
- Behavior when the provider disconnects.
- Whether a request is guaranteed a consistent evaluation snapshot.
- Whether logs/metrics identify instances running stale config.

In integration tests, update the flag via a test control plane/API and wait according to the propagation contract. Avoid fixed sleeps when polling revision or observable state with a clear deadline is possible.

If the system allows a propagation window, expected results must state that window. Do not require every instance to switch in the exact same millisecond if the architecture does not guarantee atomic propagation.

## 22. Keeping Evaluation Stable Within a Request

A single request might call the flag provider multiple times. If configuration changes mid-request, a flow could run half on the old branch and half on the new branch.

For flows needing consistency, consider:

- Evaluating flags once at the request/workflow boundary.
- Passing the evaluation context or immutable snapshot through steps.
- Recording config revision and variant in traces.
- Defining behavior when long-running workflows span a flag change.
- Ensuring background jobs use snapshots or defined policies.

Tests should toggle flags mid-request to verify consistency if that is a system risk. Do not assume every flag needs snapshotting; the choice must rely on workflow contracts and side effects.

## 23. Deterministic Tests with Flag Providers

Tests must not depend on production flags or manual dashboard toggles. Use a test control mechanism scoped to test environments:

- Fake provider returning deterministic values.
- In-memory provider with a flag/context map.
- Supported test SDK or test data source.
- Dependency injection for the evaluator.
- Versioned and checksummed config fixtures.

Pseudocode example:

~~~java
@Test
void usesLegacyFlowWhenFlagIsOff() {
    FeatureFlagProvider flags = new InMemoryFlagProvider()
        .with("new-checkout", false);

    CheckoutService service = new CheckoutService(flags, legacyGateway);

    CheckoutResult result = service.checkout(validOrder());

    assertEquals("LEGACY", result.flow());
    verify(legacyGateway).submit(any());
    verifyNoInteractions(newCheckoutGateway);
}
~~~

This is an illustrative example; class names and APIs depend on the framework. The test proves both the output and which dependency was invoked. For the on-branch test, set evaluation to `true` and verify the new gateway is used.

Do not add flag override endpoints reachable from production just for testing. If test controls are needed, restrict them by environment, identity, network policy, and audit; never let end users alter behavior arbitrarily.

## 24. Testing Against Real Flag Services

Fake providers test application logic, not integration with the real provider. Include integration tests verifying:

- SDK initialization and config loading.
- Client/service authentication.
- Flag key and type mapping.
- Targeting context serialization.
- Cache/refresh behavior.
- Provider timeouts and retries.
- Evaluation details/reasons if provided.
- Metrics/logging and error handling.

Run against an isolated test project/environment. Use dedicated test flag keys and never write to production projects. Keep network-dependent integration tests bounded so the entire suite does not become flaky; unit tests should still use deterministic fake providers.

## 25. Managing Test Data by Flag Context

Flag targeting can depend on user, tenant, region, role, or cohort. Test data must reconstruct context:

- Stable user ID/alias.
- Tenant ID and ownership.
- Role/permissions.
- Region/locale.
- App version/platform.
- Cohort/experiment assignment.
- Feature flag config revision.

Do not share mutable users/tenants across parallel tests if altering assignments or data can interfere. Create dedicated namespaces or synthetic identities per run/worker.

If the provider hashes user IDs into buckets, do not change IDs across attempts when trying to reproduce the same cohort. When testing new assignments, document clearly that it uses a different identity.

## 26. Isolation Between Tests and Workers

Flag tests must control both configuration and resources:

- Separate flag keys/namespaces per suite or environment.
- Per-run/per-test context IDs where possible.
- No global flag toggled concurrently by multiple tests.
- Never clean up configs owned by another worker.
- Record the config revision used by each test.
- Restore initial state after tests.
- Verify cleanup succeeded.

If test A enables a flag while test B expects it off, results become timing-dependent. Run evaluation tests with fake providers or dedicate separate projects/namespaces for integration tests.

## 27. Testing Misconfigurations and Invalid Values

Flag configurations can break due to typos, type mismatches, or targeting rules:

- Non-existent key.
- Boolean supplied as a string.
- Percentage outside valid range.
- Variant missing from enum.
- Rule missing an attribute.
- Two rules with ambiguous precedence.
- Environment pointing to the wrong project.
- Incompatible config schema version.

Config validation tests must reject or fall back per policy, log enough detail to investigate, and avoid accidentally enabling features. Never let malformed configs silently resolve to enabled unless that is approved behavior.

## 28. Testing Flag Provider Failures

Failure modes:

- Timeout or network partition.
- Expired authentication/token.
- Rate limiting.
- SDK initialization failure.
- Malformed config response schema.
- Stale local cache.
- Provider returning an evaluation error.

Expected results must clearly state whether to use last-known-good, default, or fail the request. For instance, a non-critical release flag might continue using a cached value; an operational switch might require a different policy fallback. Do not apply a single fallback to all flag types.

Tests should verify:

- Whether the request continues or is rejected.
- Which fallback value is chosen.
- Logs/metrics do not leak secrets.
- Circuit breakers/retries act per policy.
- When the provider recovers, new configs apply properly.
- No duplicate side effects occur when switching to fallback.

## 29. Tracking Flags in Logs, Traces, and Metrics

For investigation, reports should include:

- Flag key or alias.
- Evaluation result/variant.
- Config revision or provider version.
- Environment.
- Context category, avoiding unnecessary personal data.
- Reason code if supported by the SDK.
- Request/trace ID.
- Timezone-aware timestamp.

Do not log raw user attributes, tokens, or secrets. Log user/tenant aliases or appropriate hashes to correlate logs without exposing real identities.

Rollout metrics should track both technical health and business outcomes:

- Error rate, latency, and timeouts.
- Crashes/exceptions.
- Dependency usage.
- Conversion or completion metrics if approved.
- Data integrity/invariants.
- Cohort size and exposure.

Do not declare a rollout safe solely because error rates are low if business metrics or data correctness deteriorate.

## 30. Criteria for Expanding Rollout

Before increasing percentages or adding cohorts, verify:

- Required test suites pass on the exact build.
- No unresolved critical defects or hard gates.
- Error rates/latencies are within thresholds.
- Business metrics and invariants pass.
- Cohort assignment is stable.
- Support/operations know how to observe and roll back.
- An accountable owner decides the next step.

Each rollout step requires proceed, halt, and rollback criteria. Do not automatically expand rollout purely based on elapsed time if policy requires metrics or approval.

## 31. Criteria for Halting Rollout and Rolling Back

Halt expansion or disable the flag when:

- Critical errors or security/data integrity signals appear.
- Error rates/latencies exceed approved thresholds.
- Business metrics drop beyond tolerance.
- New dependencies overload or cause cascading failures.
- Cohorts/targeting are misapplied.
- Data or state appears incompatible with the fallback.

Before rollout, determine:

- Who has authority to disable the flag.
- Target time for propagation to complete.
- How to verify every instance received the new value.
- How in-flight requests/jobs are handled.
- Whether data/schemas remain compatible when reverting to the old branch.
- Whether compensation or roll-forward is needed.

Flag-based rollback only switches code paths. It does not automatically undo database writes, emitted messages, or external side effects. Those require a separate recovery plan.

## 32. Testing Rollback Before It Is Needed

In a staging or test environment:

1. Enable the flag and perform actions creating new state.
2. Verify state, events, and side effects.
3. Disable the flag via the operational mechanism.
4. Send new requests and verify the fallback branch.
5. Read back state created while the flag was on.
6. Verify no duplicates or data loss.
7. Check in-progress background jobs.
8. Confirm telemetry reflects the new state.

If new state is incompatible with the old branch, do not declare rollback safe just because the flag turned off. Migration compatibility, compensation, or a roll-forward plan is required.

## 33. Test Lifecycle Aligned with Flag Lifecycle

The test suite must evolve alongside the flag:

### When a New Flag Is Created

- Test key/type/default.
- Test targeting and evaluation.
- Test off branch.
- Test on branch.
- Test missing key/provider failure.
- Test authorization independently of the flag.

### During Flag Rollout

- Test cohort/percentage and propagation.
- Test config revision.
- Smoke and integration tests on cohorts.
- Test metric/event instrumentation.
- Test rollback and fallback.

### When the Flag Reaches General Availability

- Confirm new behavior is default.
- Determine how long the off branch must remain for rollback.
- Retain compatibility tests per release support policy.
- Assess whether the test matrix can be streamlined.

### During Cleanup

- Verify the flag is no longer needed for rollback.
- Remove the old code branch via change review.
- Remove config and targeting rules.
- Update test selection and metadata.
- Keep regression tests for the new behavior.
- Verify no flag references remain.

Do not delete off-branch tests immediately upon reaching 100% rollout. They may still be needed during the rollback window or while older releases remain supported.

## 34. When Can a Flag Be Deleted?

A release flag can usually be cleaned up when:

- The feature is stable and enabled for the entire target scope.
- The rollback window has ended or another rollback plan exists.
- No remaining releases/clients require the old branch.
- Data/schemas are compatible with the new code.
- Product/business owners confirm the new behavior is standard.
- Operations confirms the kill switch is no longer needed, or has moved to a long-lived owned operational mechanism.
- Test suites and dashboards are updated.

Do not delete a flag just because its expiry date arrived if rollout is incomplete. Expiry is a trigger for review, not automatic proof that deletion is safe.

## 35. Cleaning Up Code and Tests After Flag Removal

When removing a flag:

- Remove obsolete code branches.
- Remove evaluator/SDK references if no other flags use them.
- Remove targeting rules and config entries.
- Update schema/config validation.
- Remove tests that only verify the deleted flag key.
- Retain new-behavior tests as the baseline.
- Retain compatibility tests if older releases remain supported.
- Remove fixtures, helpers, and environment overrides used solely for that flag.
- Update docs, runbooks, dashboards, and owner inventory.

Search for the key across source, config, tests, CI variables, deployment manifests, and observability queries. Check indirect references and generated configurations too.

Do not delete behavioral regression tests simply because the flag was removed. Instead, remove the flag setup and keep assertions on current behavior.

## 36. Test Flag Debt and Cleanup Deadlines

Flag debt occurs when flags outlive their original purpose, lack an owner, or nobody knows whether they can be deleted.

Every flag should have metadata:

- Accountable owner.
- Purpose/type.
- Created date.
- Expected expiry/review date.
- Rollout stage.
- Environments.
- Related requirement/feature.
- Test coverage and risk tier.
- Cleanup ticket.
- Rollback dependency.

Metrics to track:

- Overdue flags.
- Ownerless flags.
- Active flags without tests.
- Remaining legacy code branches.
- Tests serving only obsolete flags.
- Flags with complex or unused targeting rules.

Do not delete flags automatically based solely on age. Owners must evaluate release support, rollback, and data compatibility.

## 37. Distinguishing Release Flags from Long-Lived Operational Kill Switches

Release flags are temporary and require cleanup once rollout completes. Operational kill switches can be long-lived if backed by runbooks, owners, and operational procedures.

For long-lived kill switches:

- Maintain tests for on/off and fallback.
- Enforce access control and auditing.
- Configure alerts if the switch malfunctions.
- Maintain runbooks and on-call ownership.
- Run periodic tests in safe environments.
- Verify data compatibility when disabled.

Do not delete kill switch tests just because the flag is old. Assess purpose and operational requirements first.

## 38. Feature Flags in CI/CD

Pipelines may require multiple configurations:

- PR: run off/on branches using deterministic fake providers.
- Merge: run component/contract tests with pinned config revisions.
- Nightly: run integration tests against a flag provider sandbox.
- Release candidate: verify targeting, rollout config, and rollback.
- Deployment: verify actual flag state pre/post-deploy.
- Post-deploy: monitor metrics by variant/cohort.

Do not let PR tests depend on mutable flag states in shared dashboards. Pin config fixtures or isolate namespaces so results remain reproducible.

## 39. Attaching Flag Metadata to Test Reports

When tests fail, reports should record:

- Test ID/name and attempt.
- Flag key/alias.
- Evaluation result and variant.
- Context category or synthetic subject ID.
- Config revision.
- Provider/environment.
- Build/commit.
- Expected behavior and actual outcome.
- Trace/request ID.

Example:

~~~yaml
test_execution:
  test_id: checkout.new_flow.uses_v2
  run_id: ci-8421
  attempt: 1
  build: 4.8.2-rc.3
  flag:
    key: new-checkout
    value: true
    variant: treatment
    config_revision: cfg-104
    environment: staging
    context_alias: test-user-42
  expected: new checkout flow is selected
  actual: legacy flow was selected
  trace_id: trace-checkout-441
~~~

This is an illustrative schema. Do not include raw user attributes, tokens, or sensitive data in reports. Context aliases and config revisions must suffice to locate the evaluation record in an access-controlled system.

## 40. Troubleshooting Feature Flags and Tests

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Test passes sometimes, fails sometimes | Flag changed between runs or shared config | Record config revision, pin fixtures, and isolate namespaces |
| Flag on, but code still runs old branch | Context mismatch or config not propagated | Check evaluation details, targeting, and instance revisions |
| Flag off, but new side effects occur | Side effect runs before flag check | Inspect call paths and assertion dependencies |
| Workers receive different variants | Unstable assignment key or config drift | Check identity, hash key, and config revision |
| Test passes alone, fails in parallel | Tests toggle the same flag or share users | Separate namespaces, contexts, and cleanup ownership |
| Provider failure crashes requests | Undefined or mishandled fallback | Check default/cache/retry policies |
| Flag disabled, but users still see feature | Caching/propagation or session snapshot | Check TTL, refresh, and effective timing |
| Flag rolled back, but data incompatible | Flags do not undo persistence/side effects | Check migrations and recovery plans |
| Flag expired, yet tests still need it | Tests depend on old branch or incomplete cleanup | Check release compatibility and update suite |
| Flag deleted, but build fails | References remain in tests/configs/pipelines | Search across all source and configuration |
| Experiment metrics mismatch cohort | Wrong exposure event or assignment | Check assignment, event deduplication, and context |
| Feature wrongly enabled for unauthorized user | Flag used instead of authorization | Fix server-side permissions and add negative tests |

## 41. Anti-Patterns to Avoid

- **Testing only flag-on:** misses regressions in the off branch.
- **Asserting only evaluation results:** fails to verify application behavior.
- **Toggling global flags in parallel tests:** causes races and non-deterministic outcomes.
- **Using production dashboards as test fixtures:** introduces uncontrolled changes and operational risk.
- **Treating flags as authorization:** can expose APIs or data without permission.
- **Leaving defaults undefined:** provider failures produce undefined behavior.
- **Assuming instantaneous propagation:** tests fail when caches/instances lag.
- **Using arbitrary sleeps for rollouts:** slows suites and remains flaky.
- **Deleting the off branch immediately at 100% rollout:** drops rollback windows or compatibility.
- **Keeping release flags indefinitely:** bloats combinations and suite cost.
- **Deleting tests alongside flags without keeping regressions:** loses protection for new behavior.
- **Evaluating percentages on small samples:** misjudges cohort distribution.
- **Logging raw identities/tokens in reports:** exposes sensitive data.
- **Disabling flags without checking created state:** overlooks data compatibility.
- **Lacking owners/expiry:** flag debt goes unresolved.

## 42. Feature Flag and Test Lifecycle Checklist

**When Creating a Flag**

- [ ] Has key, purpose, type, owner, and review/expiry date.
- [ ] Defaults and fallbacks are defined.
- [ ] Targeting context and precedence are clear.
- [ ] Tests exist for flag off, on, missing, and provider failures per risk.
- [ ] Authorization is tested independently.

**When Enabling and Rolling Out**

- [ ] Build/commit is verified.
- [ ] Internal/canary cohorts are defined.
- [ ] Percentage assignment is stable and traceable.
- [ ] Config propagation has an SLA/contract.
- [ ] Technical and business metrics have proceed/halt thresholds.
- [ ] Owner and rollback runbook exist.

**When Disabling or Rolling Back**

- [ ] Fallback branch works.
- [ ] In-flight requests/jobs are handled per policy.
- [ ] State, events, and side effects remain compatible.
- [ ] All instances received the new config per contract.
- [ ] Recovery/compensation is executed if needed.

**During Cleanup**

- [ ] Rollback window and release compatibility are reviewed.
- [ ] Flag and obsolete code branches are fully identified.
- [ ] Flag-specific tests are removed or converted under control.
- [ ] Regression tests for standard behavior remain.
- [ ] CI, configs, dashboards, and docs contain no stale references.
- [ ] Owner confirms cleanup and records the decision.

Managing feature flags alongside the test lifecycle lets teams roll out changes incrementally while keeping test results reproducible. Define defaults, targeting, effective timing, and fallbacks; test both on/off branches and provider failure cases; use config snapshots and isolated contexts for tests; set expansion or rollback criteria on evidence; and clean up flags and branches once operational need ends. The test suite should follow every stage, preserving regression coverage for standard behavior and removing obsolete flag checks only after confirmed decisions.
