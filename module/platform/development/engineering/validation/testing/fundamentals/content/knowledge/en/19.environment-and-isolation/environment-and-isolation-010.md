# Recording Configuration So Others Can Reproduce Results

## 1. Why Must a Test Result Be Accompanied by Configuration?

A payment API test passes on staging in the morning. That afternoon, another team member runs the exact same test case and gets a different result: first the payment provider returned APPROVED, later it returned PENDING. Both people used the same test ID and identical order data. Upon investigation, the team finds differing feature flags, a changed default scenario in the provider sandbox, and mismatched HTTP client timeouts.

An identical test case does not mean identical execution conditions. Outcomes also depend on build, runtime, application configuration, feature flags, database/schema, dependencies, access permissions, time, data, and environment resources. Without recording this information, others cannot tell whether they are reproducing the same test or a different scenario.

**Test configuration** is the set of parameters and choices governing how the system, test runner, and dependencies behave during a run. Recording configuration links outcomes to the conditions that produced them, supports failure reproduction, enables comparisons across builds/environments, and clarifies the limits of evidence.

The goal is not dumping every environment variable or copying operational secrets into reports. The goal is recording enough behavior-affecting details, citing configuration sources and versions, while protecting secrets and sensitive data.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build testing fundamentals from error, defect, and failure to verification, validation, test levels, and test types; learning to design test cases, prepare data/environments, choose manual or automated testing, log defects, and assess risk-based coverage. This lesson belongs to the **Environment and Isolation** chapter and focuses on recording configuration so others can understand and recreate a test run's conditions.

After this lesson, you can:

- Explain why test results must be tied to configuration and environment versions.
- Distinguish configuration, data, build, environment, and runtime state.
- Identify configuration groups to record based on test objective and risk.
- Create a traceable configuration manifest or snapshot.
- Record configuration sources, precedence, versions, and effective values.
- Protect secrets, tokens, and sensitive info in test artifacts.
- Detect configuration drift and analyze differences across runs.
- Determine reproducibility levels and limits when dependencies or environments fluctuate.

## 2. How Does Configuration Affect Test Behavior?

A single configuration value can alter code branches, connectivity, permissions, timeouts, or data interpretation. Thus, two test runs with identical inputs yet differing configs can produce different outcomes without any change to the test case.

### 2.1. Feature Flag Example

Suppose an app has two fee calculation paths:

- `shipping-v1`: calculates fee by region.
- `shipping-v2`: calculates fee by membership tier and order threshold.

Tests use the exact same cart and customer, yet:

- Run A has `shipping-v2 = false`.
- Run B has `shipping-v2 = true`.

Different results are expected behavior because the two runs test two versions of the business rule. If reports omit the feature flag, the team might mistakenly conclude the build changed or the test is flaky.

### 2.2. Timeout and Retry Example

One HTTP client has:

- 2-second timeout.
- Max 1 retry.

Another run has:

- 10-second timeout.
- Max 3 retries.

A dependency taking 4 seconds causes the first run to FAIL and the second run to PASS. If the objective is testing retry policy, timeout and retry counts belong directly to the test basis and must be recorded.

### 2.3. Configuration Can Even Change the Expected Result

Examples:

- Locale and timezone change how dates and times are formatted or parsed.
- Tax rates and policy versions change order totals.
- Role mappings change access permissions.
- Cache TTL alters when new data becomes visible.
- Currency precision and rounding modes alter monetary amounts.
- Database collation affects string comparisons.
- Feature flags alter processing flows.

Not every configuration needs recording in every test. Record those capable of affecting the objective, expected result, or reproducibility.

## 3. Distinguishing Configuration from Other Execution Condition Components

A good report does not lump everything into a single “environment” field. Separate groups so readers know what may need restoring.

| Component | Description | Example |
|---|---|---|
| **Build/artifact** | Code version and deployable package | Commit SHA, image digest, build number |
| **Runtime/platform** | Execution platform | OS, runtime, framework, architecture |
| **Configuration** | Parameters and flags controlling behavior | Feature flags, timeouts, retries, locale |
| **Environment/topology** | Infrastructure and component layout | Staging, containers, region, replica count |
| **Dependencies** | Services/libraries called or integrated | Database, broker, payment sandbox, API version |
| **Test data** | Data used to trigger behavior | Customer, order, voucher, seed data |
| **Initial state** | State before test execution | Order PENDING_PAYMENT, account LOCKED |
| **Execution context** | Runner execution conditions | Runner version, command, browser, worker |
| **Observation/evidence** | Evidence captured | Responses, logs, traces, DB state, reports |

For example, writing “staging” is insufficient. You need to know which build, config, database version, dependencies, and test dataset staging was running.

### 3.1. Effective Configuration Differs from Declared Configuration

A config file may set timeout to 5 seconds, yet an environment variable overrides it to 2 seconds. A feature flag defaulting to false may be turned on specifically for a tenant. A secret manager may supply a different endpoint from the manifest value.

Therefore, record:

- Configuration source.
- Precedence order.
- Effective value at runtime.
- How the value was captured and snapshot timestamp.

Saving only the original config file may fail to reproduce behavior.

## 4. Configuration Groups Commonly Worth Recording

Not every field below is mandatory. Select based on the test's objective and risk.

| Group | Information to Record | Example |
|---|---|---|
| Build | Commit, build ID, artifact/image digest | `git_sha`, `image_digest` |
| Runtime | OS, runtime, framework, architecture | Linux x86_64, pinned Java runtime version |
| Application config | Profile, endpoints, timeouts, retries, cache | `http_timeout_ms=2000` |
| Feature flags | Flag name, value, scope | `shipping-v2=true` for test tenant |
| Policy/business rules | Version, effective date, tenant scope | Pricing policy V3 |
| Database | Engine/version, schema migration, collation, isolation | PostgreSQL version, migration 018 |
| Dependencies | Service version, API version, sandbox scenario | Promotion sandbox scenario A |
| Identity/security | Roles, scopes, issuer, certificate reference | Test role `ORDER_VIEWER` |
| Time | Clock mode, timezone, fixed instant, time source | Fixed UTC instant |
| Network | Region, proxy, TLS mode, latency profile | Simulated latency 100 ms |
| Resources | CPU/memory limits, replicas, connection pools | 2 replicas, 1 GiB memory |
| Client | Browser, OS, device, locale, viewport | Browser version, vi-VN |
| Test runner | Framework, runner version, parallelism, seed | pytest version, seed 4815 |
| Data | Fixture version, generator seed, dataset ID | `checkout-fixture-v4` |

### 4.1. Record Exact Versions Instead of Names Alone

“PostgreSQL database” is insufficient if versions differ in behavior or query optimizers. “Chrome” is insufficient when tests rely on browser behavior. “Payment sandbox” is insufficient if the provider hosts multiple API versions or scenarios.

Record exact versions or references to an artifact/version manifest. If an exact version cannot be known, state that explicitly instead of guessing.

### 4.2. Record Effective Values, Not Only Defaults

A test run can pull configuration from many places:

- Code defaults.
- Profile config files.
- Environment variables.
- Command-line arguments.
- Secret/config managers.
- Remote feature flag services.
- Tenant-level overrides.

Record which source determined the final value. If tenant or request overrides apply, record that scope.

## 5. Configuration Sources and Precedence

In many applications, configuration is merged from multiple sources. Precedence varies by framework and architecture; no single precedence rule fits every system.

### 5.1. Example Source Chain

~~~text
Code defaults
    ↓
Environment profile file
    ↓
Environment variables
    ↓
Deployment/Helm values
    ↓
Secret/config manager
    ↓
Remote feature flag / tenant override
    ↓
Effective runtime configuration
~~~

This diagram is illustrative. Actual ordering may vary, and some sources merge rather than overwrite completely.

### 5.2. Recording Precedence

A manifest can record, for example:

~~~yaml
configuration_sources:
  - name: application-defaults
    revision: "commit:abc123"
    priority: 10
  - name: staging-profile
    revision: "config-repo:4f2a91"
    priority: 20
  - name: deployment-values
    revision: "release:2.4.1"
    priority: 30
  - name: remote-flags
    snapshot_id: "flags-20261214-001"
    priority: 40
~~~

This is an illustrative format, not a mandatory schema. Record precedence matching the actual mechanism used by the application.

### 5.3. When Should Snapshots Be Captured?

Configuration values can change mid-test:

- Feature flags updated from a remote service.
- Secrets rotated.
- ConfigMaps redeployed.
- Tenant overrides altered.
- Autoscaling changing replica counts.

For long-running tests, a start-time snapshot may fail to describe conditions mid-run or at the end. For long or high-risk tests, record snapshot timestamps, config revisions, and any changes occurring during the run.

## 6. Configuration Manifest for a Test Run

A **configuration manifest** is a structured description of the versions, values, and references needed to understand or recreate execution conditions.

A manifest should:

- Carry an ID tied to the test run.
- Include timestamps and timezone.
- Identify the build/artifact.
- Record critical effective configuration values.
- Record dependency and dataset versions.
- Record sources, revisions, and precedence.
- Contain only secret references or redacted status, never raw secrets.
- Be storable alongside test reports or CI artifacts.

### 6.1. Condensed Manifest Example

~~~yaml
test_run:
  id: "RUN-CHECKOUT-20261214-001"
  started_at: "2026-12-14T09:00:00Z"
  timezone: "UTC"
  purpose: "Verify checkout pricing and payment callback"

application:
  build: "2.4.1"
  commit: "abc123def456"
  image_digest: "sha256:example-digest"

runtime:
  os_image: "linux-test-image-v7"
  runtime_version: "runtime-version-pinned"

configuration:
  profile: "staging"
  policy_version: "pricing-v3"
  http_timeout_ms: 2000
  retry_max_attempts: 1
  flags:
    shipping_v2: true
    payment_callback_v2: false

dependencies:
  database:
    engine: "postgresql"
    version: "pinned-test-version"
    schema_revision: "migration-018"
  payment_provider:
    mode: "sandbox"
    api_version: "provider-api-v2"
    scenario: "approved-then-callback"

test_data:
  fixture_version: "checkout-fixture-v4"
  seed: 4815
  namespace: "run-checkout-20261214-001"

execution:
  runner: "test-runner-version-pinned"
  parallel_workers: 2
  browser: "not-used"

secrets:
  payment_api_key:
    reference: "secret-manager://test/payment/key"
    status: "available-at-runtime"
    value: "[REDACTED]"
~~~

The versions, IDs, and URIs above are illustrative placeholders. Do not use them as real configuration values. Manifests must reflect actual run data and comply with organizational security policies.

### 6.2. Manifests Do Not Need to Inline Every Value

A manifest can hold references to:

- Commits or artifacts.
- Config repository revisions.
- Secret manager paths/versions.
- Feature flag snapshots.
- Dataset/fixture versions.
- Container image digests.

References must remain stable and retrievable by authorized personnel. If a reference is deleted or unreadable, reproducibility degrades.

## 7. Recording Configuration by Objective and Test Level

Not every test level needs the exact same manifest.

| Objective/Level | Critical Configuration | Details Usually Omissible |
|---|---|---|
| Unit test | Runtime, libraries, locale/clock if relevant, test data and seed | Production topology, unused external providers |
| Component test | Build, component profile, dependency mode, policies, and feature flags | Whole-system infrastructure |
| Integration test | API/schema versions, DB/broker version, auth, timeouts, network, and transaction settings | Browser UI if out of scope |
| System test | Builds of involved services, routing, flags, IAM, dataset, sandboxes, and topology | Low-level internals irrelevant to conclusions |
| Acceptance/UAT | Release candidate, roles, workflows, policies, locale, and representative data | Low-level knobs not impacting acceptance criteria |
| Performance test | Resource limits, replicas, workload, data volume/distribution, network, cache, and DB config | UI content unrelated to bottlenecks |
| Security test | IAM, roles/scopes, TLS, gateway, policies, dependency versions, and test identities | Raw secrets or real personal data |

### 7.1. Unit Tests

Unit tests typically run in-process with few dependencies. Still, record runtimes and libraries if they affect precision, parsing, date/time, or serialization. If using random generators, save the seed.

### 7.2. Integration Tests

Explicitly state real vs. simulated dependencies. Database version, schema revision, transaction isolation, broker version, API contract, and auth scopes can determine outcomes.

### 7.3. System/Performance Tests

For system tests, record builds of involved services alongside routing/feature flag configs. For performance tests, add resource limits, topology, workload profiles, data volume, cache state, and network profiles. Without these, throughput comparisons across runs are meaningless.

## 8. Recording Security Configuration Without Exposing Secrets

Reproducibility is never a justification for placing passwords, API keys, or private keys in reports, logs, or repositories.

### 8.1. What Must Never Be Recorded in Raw Form

- Passwords, API keys, access tokens, refresh tokens.
- Private keys, signing keys, certificate private material.
- Database credentials.
- Session cookies.
- OTPs or recovery codes.
- Unnecessary personal information.

### 8.2. Record References and Metadata Instead

You can record:

- Secret reference name or secret manager path.
- Secret version ID if supported.
- Whether the secret was provisioned at runtime.
- Scope/role granted to the test credential.
- Rotation or expiration timestamps if relevant.
- Secure hash/fingerprint if permitted by policy and impossible to invert.

Example:

~~~yaml
credential:
  identity: "test-runner-payment"
  role: "PAYMENT_SANDBOX_CLIENT"
  secret_reference: "secret-manager://qa/payment-client"
  secret_version: "version-12"
  raw_value: "[OMITTED]"
~~~

Never inline secret values into manifests merely for others to copy. Anyone reproducing the run should receive separate authorization via the secret management process.

### 8.3. Redaction Must Be Verified

Before sharing artifacts:

- Inspect logs, screenshots, requests/responses, and manifests.
- Mask tokens, cookies, emails/phones, and identifying fields if unnecessary.
- Check whether stack traces dump environment variables.
- Never pass secrets on command lines where process lists or logs might capture them.
- Restrict artifact read permissions and retention windows.

Redaction should not strip away needed diagnostic metadata. Keep secret references, identities, scopes, and versions so authorized personnel can recreate conditions.

## 9. Time, Locale, and Randomness Configurations

These are commonly overlooked sources of variation.

### 9.1. Time and Timezone

Record:

- Whether the clock is real-time or fixed/test-controlled.
- Start and end timestamps of the run.
- Timezone of the runner, application, and data.
- Tenant/store timezone if applicable.
- Clock skew or sync mechanisms in distributed checks.

For instance, a voucher expiring at 00:00 `Asia/Ho_Chi_Minh` differs from 00:00 UTC. Writing “Jan 1” alone is insufficient.

### 9.2. Locale and Formatting

Record locale and settings affecting:

- Decimal and thousands separators.
- Date/month ordering.
- Language and collation.
- String sorting rules.
- Currency units and numeric display.

For example, `1,234` parses differently across locales. When testing parsing/formatting, locale is part of the test condition.

### 9.3. Random Seeds and Generators

For randomized data generation tests:

- Record the seed.
- Record generator version.
- Record distribution configs and bounds.
- Save minimal failing inputs.
- Record execution order if tests depend on order.

Identical seeds do not guarantee reproduction if generator versions or random consumption order changed. For important failures, save the generated inputs too, not just the seed.

## 10. Recording Dependency and Network Configuration

Dependencies can change versions or behaviors without any change to the application under test.

### 10.1. Dependency Information

- Service/library name and version.
- API/schema/contract version.
- Mode: real, sandbox, fake, stub, or service virtualization.
- Scenario/configuration ID.
- Endpoint identifier/region (without exposing URLs carrying embedded secrets).
- Timeouts, retries, circuit breakers, and connection pools.
- Rate limits and quotas if relevant.
- Certificate/CA reference when testing TLS.

### 10.2. Network Profile

If tests involve networking, record:

- Region or network segment.
- Proxies/gateways.
- TLS version and certificate reference.
- Latency profile, packet loss, bandwidth.
- DNS/routing assumptions.
- Firewall/security group revision.

Pure unit tests do not need full network details. Record them only when they influence the objective.

### 10.3. Sandbox Scenarios Can Change

A payment sandbox may offer multiple scenarios: approved, declined, pending, timeout, duplicate callback. Record scenario names and versions/snapshots if available. Writing only “sandbox” leaves others guessing which response path ran.

## 11. Detecting Configuration Drift

**Configuration drift** is divergence between active configuration and a defined baseline or expected settings. Drift can occur between two environments or within one environment over time.

### 11.1. Drift Examples

- Staging has `retry_max_attempts=3` while production has 1.
- A feature flag is manually enabled on one tenant.
- Staging DB migrations are ahead of production.
- Certificates rotated while the test runner kept an old certificate.
- Cache TTL changed after a deployment.
- One service uses a newer API version while another still uses the older one.

### 11.2. Comparing Manifests

When two runs yield different results, compare:

1. Build/artifact and commit.
2. Effective configuration and override sources.
3. Feature flags and scopes.
4. Runtime and dependency versions.
5. Database/schema and seed data.
6. Identity, role, and secret version references.
7. Time, locale, and random seeds.
8. Network, resources, and topology.

Never compare only raw YAML files if runtime overrides arrive via environment variables or remote configs.

### 11.3. Config Diffs Require Context

Not every difference is a root cause. A diff matters only when it can alter the behavior under test. Record:

- Before/after values.
- Source of change.
- Timestamp of change.
- Applicable scope.
- Affected test objectives.
- Owner or change ID.

Do not fail tests merely because an unrelated metadata field differs.

## 12. Creating Snapshots and Ensuring Reproducibility

### 12.1. Immutable Snapshots

For important test runs, save snapshots or references to:

- Commit/build/image digest.
- Config repository revision.
- Feature flag snapshot.
- Schema/migration revision.
- Dependency versions.
- Data fixture/generator version.
- Test runner version and command.

Store artifacts per run ID so later runs never overwrite them.

### 12.2. Configuration as Code

Managing configs via versioned code/manifests helps:

- Review changes.
- Compare environments.
- Recreate environments.
- Identify who changed configuration.
- Link configurations to builds.

Secrets still require separate management; never commit them to repositories.

### 12.3. Reproducibility Has Multiple Levels

Absolute reproduction is not always achievable:

| Level | Meaning | Example |
|---|---|---|
| **Exact reproduction** | Restores identical build, config, data, dependencies, and required conditions | Deterministic test inside version-pinned containers |
| **Functional reproduction** | Restores sufficient conditions to reproduce behavior/defect | Using a compatible sandbox instead of live provider |
| **Approximate reproduction** | Reproduces partial conditions with remaining differences documented | Smaller DB for a scale-independent logic bug |
| **Not reproducible yet** | Missing info or inaccessible dependencies | Sandbox scenario deleted with no snapshot retained |

Reports must state which level was achieved. Never label approximate reproduction as exact.

### 12.4. Reproducibility Does Not Guarantee Exact Timing Replay

For race conditions or distributed systems, outcomes may depend on scheduling, network jitter, and concurrency. Manifests recreate many conditions, yet may not replicate exact microsecond timing. Save traces, event sequences, seeds, concurrency profiles, and relevant timestamps.

## 13. Configuration in CI/CD and Test Automation

Pipelines can run tests across multiple runners, containers, or environments. Configuration must be bound to every run.

### 13.1. Pipeline Metadata to Store

- Pipeline/job/run ID.
- Source commit and artifact digest.
- Runner image and tool versions.
- Parameters, profiles, and feature flags.
- Environment/namespace.
- Test suite and test selection.
- Parallel workers/sharding.
- Random seeds.
- Dependency versions and service modes.
- Exit status, reports, and artifact locations.

### 13.2. Avoid Implicit Configuration

Avoid relying on:

- Environment variables existing on one machine without declaration.
- Uncommitted local config files.
- Varying default values across runners.
- Randomized test execution orders without saving seeds.
- Remote flags changing mid-run.

Declare profiles and versions explicitly, validate configuration at run start, and snapshot publishable effective values.

### 13.3. Pre-Run Configuration Checks

An automated preflight step can:

- Verify build and config revisions.
- Check dependency health/versions.
- Check schema migrations.
- Check mandatory feature flags.
- Verify test data namespaces.
- Verify secret references exist without printing secrets.
- Write the manifest before tests begin.

If preflight fails, report BLOCKED or environment failure per convention; do not continue and attribute failures to the product.

## 14. Example: Reproducing a Failure in Checkout

Suppose run A reports an order total of 405,000 VND while run B reports 415,000 VND with identical test data. The team suspects configuration.

### 14.1. Comparing the Two Runs

| Component | Run A | Run B | Could Affect Outcome? |
|---|---|---|---|
| Build | 2.4.1 | 2.4.1 | No difference observed |
| Pricing policy | V3 | V3 | Identical |
| Feature flag `shipping-v2` | true | false | Yes, selects different fee branch |
| Tax policy | V2 | V2 | Identical |
| Locale | vi-VN | en-US | May affect parsing/formatting if inputs are strings |
| Database schema | migration-018 | migration-018 | Identical per snapshot |
| Promotion provider | sandbox scenario A | sandbox scenario A | No difference observed |
| Test data | fixture-v4 | fixture-v4 | Needs actual state verification |

Runs A and B share the same build yet differ in feature flags. That alone explains why two runs can follow different logic branches. Inspect effective flag scopes and verify tests ran with the intended profile.

### 14.2. Investigation Process

1. Preserve reports and manifests for both runs.
2. Confirm identical inputs and initial states.
3. Compare effective feature flags.
4. Verify override sources and snapshot timestamps.
5. Rerun with configuration pinned to the objective.
6. If results still differ, inspect locale, data state, dependencies, and timing.
7. Conclude: product defect, config drift, or test setup issue.

Never change expected values from 405,000 to 415,000 just to force a PASS. First establish which policy and configuration were required for the run.

## 15. Reporting Test Results Attached to Configuration Manifests

A solid report lets readers answer:

- Which tests ran?
- On which build and environment?
- What was the effective configuration?
- Which data and initial state were used?
- Real or simulated dependencies?
- Where are results and evidence?
- Which differences limit conclusions?

### 15.1. Report Template

~~~text
Test Run ID:
Purpose / Risk:
Test Suite / Test IDs:
Started / Finished (timezone):

Build:
  - Commit:
  - Artifact/image digest:

Environment:
  - Environment ID:
  - Runtime / OS:
  - Topology / resources:

Effective configuration:
  - Profile:
  - Config revision:
  - Feature flags and scope:
  - Policy version:
  - Timeout / retry / cache:
  - Locale / timezone / clock:

Dependencies:
  - Service/API versions:
  - Real / sandbox / stub / fake:
  - Scenario IDs:

Data:
  - Fixture/dataset version:
  - Namespace / seed:
  - Initial state:

Execution:
  - Runner/framework version:
  - Command/parameters:
  - Parallelism:

Results:
  - PASS / FAIL / BLOCKED / NOT RUN / INCONCLUSIVE:
  - Defect IDs:
  - Evidence links:

Security:
  - Secret references only; no raw secret
  - Redaction status:

Known differences / assumptions:
Reproduction level:
Owner / reviewer:
~~~

### 15.2. Attaching Manifests to Defect Reports

When opening a defect, link:

- Test run ID.
- Build/commit.
- Config manifest or snapshot reference.
- Test data ID and initial state.
- Request/correlation/trace IDs.
- Actual/expected results.
- Reproduction steps.

Developers can then recreate the needed conditions without lengthy back-and-forth questions.

## 16. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Recording only environment name “staging” | Unknown actual build/config/dependencies | Record environment ID, build, and config revision |
| Saving only original config files | Misses overrides and effective values | Snapshot effective config and precedence |
| Omitting feature flags | Same build executes different branches | Record flag values, scopes, and snapshot IDs |
| Writing “database” without version/schema | Hard to reproduce query/transaction behavior | Record engine, version, migration, and isolation |
| Omitting timeouts/retries | Timing failures unexplainable | Record relevant network/client policies |
| Storing raw secrets in manifests | Credential leakage | Use secret references/versions and redaction |
| Recording only the random seed | Unreproducible if generator/order changes | Save seed, generator version, and failing inputs |
| Treating manifests as full runtime snapshots | Misses mid-test changes | Record snapshot times and runtime changes |
| Omitting test data versions | Same test ID runs on different data | Attach fixture/dataset versions and namespaces |
| Comparing two runs ignoring config | Mislabels defects or flaky tests | Diff manifests and isolate relevant changes |
| Calling approximate reproduction exact | Readers overestimate evidence | State reproduction level and limits explicitly |

## 17. Process for Recording Configuration

1. **Identify objective and risks:** which configurations can affect behavior?
2. **List config sources:** code defaults, profiles, env vars, deployment, secret managers, remote flags.
3. **Establish precedence:** which source wins on override?
4. **Capture effective values:** snapshot at appropriate times.
5. **Attach versions:** build, runtime, dependencies, schema, policy, fixtures, and runner.
6. **Record environment context:** topology, resources, network, identity, time, and locale where relevant.
7. **Protect secrets:** record only references/versions and safe metadata.
8. **Create immutable manifest:** bind to run ID and archive with reports/artifacts.
9. **Check drift:** compare against baselines or prior runs when needed.
10. **Run tests and save evidence:** request IDs, traces, logs, and results.
11. **Document limits:** unpinned dependencies, environment differences, and reproduction level.
12. **Archive/cleanup:** apply appropriate retention and access controls.

### 17.1. Pre-Run Checklist

- [ ] Build/commit/artifact identified.
- [ ] Config revision and profile recorded.
- [ ] Effective feature flags and scopes verified.
- [ ] Policy/config versions align with test basis.
- [ ] Dependency versions/modes/scenarios recorded.
- [ ] Database/schema/seed data identified if relevant.
- [ ] Identity/role/tenant controlled.
- [ ] Timezone/clock/locale defined where relevant.
- [ ] Runner version, parameters, parallelism, and seed recorded.
- [ ] Secret references used instead of raw secrets.
- [ ] Manifest bound to test run ID.

### 17.2. Post-Run Checklist

- [ ] Results linked to manifest and build.
- [ ] Evidence includes appropriate request/correlation/trace IDs.
- [ ] Mid-run config changes recorded.
- [ ] Known differences and assumptions stated.
- [ ] Defect reports carry enough info to reproduce.
- [ ] Artifacts contain no secrets or out-of-scope sensitive data.
- [ ] Reproduction level accurately assessed.
- [ ] Data/environment cleanup and retention executed per policy.

## 18. Practice Exercises

### Exercise 1 — Finding Why Two Runs Differed

Two test runs share identical build and test data, yet run A PASSes and run B FAILs. Run A has `payment_callback_v2=true` and run B has false; timeouts are 5 seconds and 1 second respectively.

**Question:** Which differences could explain the outcomes? What else should be collected?

**Hint:** The feature flag may route to different callback flows; the shorter timeout may expire before run B receives the callback. Record effective configs, flag scopes, dependency scenarios, timestamps, and traces.

### Exercise 2 — Writing a Minimal Manifest

You need to reproduce an integration test with PostgreSQL and a message broker.

List at least 10 configuration/version fields to record.

**Hint:** Build/commit, runner version, DB engine/version, schema revision, isolation level, broker version, topic/config, service versions, timeout/retry, test data namespace, seed, feature flags, and environment ID.

### Exercise 3 — Handling Secrets in Reports

A test report currently contains an access token and database password so others can copy and rerun it.

Propose how to replace them while preserving traceability.

**Hint:** Remove raw values; record secret manager reference/version, identity, role/scope, and how to request access. Inspect other logs/artifacts for redaction.

### Exercise 4 — Distinguishing Config from Test Data

In a voucher test, which group do the following belong to: feature flag, voucher code, voucher status, tax policy version, random seed, database schema?

**Hint:** Feature flag and tax policy version are config/policy; voucher code is input/test data; voucher status is state data; random seed is execution/generator configuration; database schema is dependency/environment version. Classifications can follow the team's metadata model as long as documented clearly.

### Exercise 5 — Assessing Reproduction Level

A defect reproduces only on staging against a payment sandbox scenario that has since been deleted. The team has the build, config snapshot, and test data, yet cannot restore the provider scenario.

**Question:** Can this be called exact reproduction? What limitations must be noted?

**Hint:** No. It is incomplete reproduction, or approximate if the remainder can be simulated. Document the missing scenario, dependency differences, and remaining evidence gaps.

### Exercise 6 — Comparing Configuration Drift

Build a comparison table across two test environments for the same application. Pick at least six dimensions, listing differences, relevance to the test objective, and handling.

**Hint:** Compare build, flags, DB/schema, dependencies, timeouts/retries, identity, timezone, resources, and data versions. Not every difference is a blocker; tie each to failure modes and risks.

## 19. Key Takeaways

**Test results can only be understood and reproduced when tied to effective configuration and relevant execution conditions.** Recording an environment name or original config file is insufficient if builds, feature flags, dependencies, policies, data, clocks, and overrides can alter behavior.

Generate a manifest per test run, record configuration sources and precedence, snapshot effective values, version builds/dependencies/data, and protect secrets via references rather than raw values. When two runs diverge, diff manifests before concluding a defect or flaky test. Explicitly state the reproduction level and remaining differences. **A solid configuration record lets others understand the exact conditions a test ran under, recreate those conditions as far as feasible, and judge the limits of results accurately.**
