# Feature Flags and Configuration Sets Requiring Verification

A test run is meaningful only when the software is executed with the expected configuration and feature states. The same build can yield different results when a feature flag is toggled on or off, when a service points to a sandbox or a real system, or when timeouts, locale, access permissions, and operational parameters change. If a team records only the build number without knowing the effective configuration, results become difficult to reproduce and can easily lead to wrong conclusions.

A **feature flag** is a mechanism that controls an application behavior or execution path at runtime. A **configuration set** is a group of configuration values managed as a unit for an environment, target, or deployment. Both can alter observable behavior and therefore must be treated as part of the test conditions.

This lesson focuses on identifying configuration that needs verification, verifying effective values, designing feature flag matrices, managing changes in CI/CD, and preserving sufficient evidence to reproduce results. The goal is not to test every conceivable combination, but to select important states based on requirements and risk.

After this lesson, learners can:

- Distinguish feature flags, static configuration, dynamic configuration, and secrets.
- Determine the effective configuration set for a run.
- Design test cases for enabled flags, disabled flags, targeting rules, and failure scenarios.
- Verify schemas, values, configuration sources, and cross-field dependencies.
- Organize configuration testing in pipelines and during phased rollouts.
- Detect configuration drift and handle unexpected changes.
- Store configuration evidence without exposing sensitive information.
- Manage flag lifecycles to prevent accumulating stale states and unwieldy combinations.

## 1. Feature Flags and Configuration Sets in Testing Operations

### 1.1. What Is a Feature Flag?

A feature flag (also called a feature toggle) is a condition enabling an application to select behavior at runtime. A flag can control enabling a new feature, switching to an algorithm, restricting a capability to a user group, or quickly turning off a component causing an incident.

A simple flag may have two on/off states. An advanced flag may have multiple variants or targeting rules based on user, tenant, region, role, device, or traffic percentage. Consequently, flag testing must specify both the flag value and the evaluation context.

Common flag categories:

| Flag Category | Purpose | Examples |
|---|---|---|
| Release toggle | Ship features while code is deployed but not yet open to all users | Enable the new checkout UI for the QA group |
| Operational toggle | Control operational behavior or disable a capability during an incident | Turn off background image processing when queues overload |
| Experiment toggle | Distribute variants to compare behavior | Split A/B cohorts for two presentation layouts |
| Permission or entitlement toggle | Control feature availability by service tier or granted entitlement | Unlock advanced reporting for eligible tenants |

These categories carry different risks. Flags governing access permissions must be tested alongside server-side authorization mechanisms. A flag that merely hides a button in the UI cannot replace permission checks on APIs or data.

### 1.2. What Is a Configuration Set?

A configuration set is a collection of values managed together and identifiable by version. It may include:

- Application parameters such as timeouts, quantity limits, locale, and timezone.
- Endpoints and connection modes to dependency services.
- Default feature flags and targeting rules.
- Logging, tracing, retry, and connection pool settings.
- References to secrets provisioned from a secret store.
- Schema, migration, or compatibility configuration versions.

Configuration sets must align with the environment and intended use. For instance, a staging configuration set might use a sandbox payment gateway, synthetic data, and an experimental flag turned on. A production configuration set uses different endpoints, limits, and rollout policies.

Not all systems package these values into a single file. Configuration may come from files, environment variables, configuration management systems, deployment platforms, or feature flag services. What matters is that the team determines the final effective values and the sources producing them.

### 1.3. Distinguishing Configuration Components

| Component | Characteristics | Verification Approach |
|---|---|---|
| Application default | Fallback value defined in code or schema | Confirm correctness when no override exists |
| Per-environment configuration | Values specific to development, staging, or production | Verify correct environment and version |
| Deployment configuration | Values passed during deployment or startup | Cross-check against manifests and deployment output |
| Dynamic configuration | Can change while the application is running | Record timestamp, version, and effective state |
| Feature flag | Determines behavior by value or context | Verify states, targeting rules, and fallbacks |
| Secret | Credentials or sensitive keys | Verify references and accessibility; do not print values |

Secrets should never be placed directly into publicly readable configuration sets or stored in test artifacts. Configuration sets should only contain secret references and the version information needed for traceability.

## 2. Determining Effective Configuration

A system may receive configuration from multiple sources. Without clear precedence rules, a team might see one value in a file while the application uses another.

### 2.1. Listing Configuration Sources

Before testing, list all sources capable of influencing behavior:

- Built-in defaults in the application or libraries.
- Configuration files managed in the repository.
- Environment-specific files or manifests.
- Environment variables supplied to the process.
- Deployment arguments or orchestration platform settings.
- Dynamic configuration management systems.
- Feature flag services and targeting rules.
- Per-request, per-tenant, per-user, or per-session parameters.

Precedence order among sources depends on product architecture. There is no single universal order applicable to all systems. The development team must document which source overrides which, when overrides are forbidden, and how the application handles unavailable sources.

### 2.2. Recording Effective Values Instead of Only Source Files

For example, a configuration file declares a timeout of 3,000 ms, yet a deployment environment variable sets it to 5,000 ms. If the report only attaches the file, investigators may misunderstand the execution conditions.

An effective configuration record should contain:

- Configuration key name.
- Safely filtered effective value.
- Source supplying the value or precedence layer applied.
- Version or identifier of the configuration set.
- Snapshot capture timestamp.
- Validation status of schema and cross-field rules.

For secrets, record only the reference name, secret version, or successful load status. Never record secret values, tokens, passwords, or private certificate contents.

### 2.3. Versioning Configuration Sets

Each configuration set used for a test campaign should have a stable identifier or version. When values change, create a new version or record the change using an agreed management mechanism.

Example:

    config_set_id: checkout-staging-v4
    environment: staging
    application_config_version: app-config-2026.12.11.2
    feature_flag_snapshot: flags-staging-184
    secret_references:
      payment_api_key:
        reference: secret://staging/payment-api-key
        version: "12"

The values above merely illustrate structure. Actual systems must use secret reference formats and version identifiers supported by the team's platform.

Do not silently edit a configuration set that has already served as evidence for a past run. When modifying it, record who changed it, why, when, safely filtered before/after values, and affected runs.

### 2.4. Snapshots and Dynamic Configuration

Dynamic configuration and feature flags can change while a test suite is executing. This creates a situation where two cases within the same run observe different states.

To avoid non-deterministic results:

- Capture a configuration and flag snapshot before execution.
- If supported by the system, pin the configuration version for the duration of the test run.
- If pinning is not possible, record change events and effective timestamps.
- Clearly note the flag evaluation context such as tenant, user group, or request context.
- Do not include sensitive user data in reports.
- When a flag changes mid-run, distinguish cases executed before and after the change.

A test run must retain enough information to answer: at the moment a case ran, which configuration and flags did the application observe?

## 3. Designing Verifiable Configuration Sets

A good configuration set requires clear structure, rules, and validity criteria. Simply saving a file with many values does not automatically make configuration safe or correct.

### 3.1. Schema and Required Fields

Define a schema for each configuration group:

- Key names and data types.
- Required and optional fields.
- Default values.
- Value ranges, bounds, and units.
- Accepted enum values.
- Cross-field relationships.
- Policy for missing keys, wrong types, or unsupported keys.

For example, timeout must be a positive integer within defined limits; retry count must not be negative; endpoints must have valid schemes and hostnames; production must not point to a sandbox unless explicitly permitted by policy.

### 3.2. Validating Cross-Key Relationships

Certain values are valid only in combination with one another. Examples:

- If the payment provider is `sandbox`, the endpoint must point to the sandbox.
- If the new checkout flag is enabled, the dependent API version must support the corresponding contract.
- If retries are enabled, the total expected wait time across attempts and backoff intervals must fit within the caller's request time budget.
- If storage is enabled, a bucket or storage class must be declared.
- If a specific locale is used, currency format and timezone must align with test requirements.

These conditions should be expressed as validations runnable before starting tests. Avoid discovering an invalid configuration combination only after numerous business tests have run.

### 3.3. Checking Drift Between Desired and Actual Configuration

Configuration drift occurs when the running configuration differs from the approved or expected configuration. Causes may include manual edits, stale environment variables, unsynchronized rollouts, unrefreshed caches, or a deployment job using the wrong manifest.

To detect drift:

1. Identify the desired configuration set and version.
2. Fetch the effective configuration snapshot from the application or platform.
3. Normalize comparable values.
4. Compare critical keys and classify discrepancies.
5. Record the source of differing values and their impact.
6. Block tests if differences violate mandatory conditions.

Do not compare secrets by printing values into reports. Compare secret references, secret versions, or load statuses via a secure mechanism.

### 3.4. Example Test Configuration Set

    config_set_id: checkout-staging-v4
    environment: staging
    application:
      locale: vi-VN
      timezone: Asia/Ho_Chi_Minh
      request_timeout_ms: 3000
      retry_limit: 1
    integrations:
      payment_provider: sandbox
      payment_endpoint: https://sandbox.example.test
    feature_flags:
      coupon_v2:
        default: false
        targeting:
          qa_tenant:
            enabled: true
      checkout_summary:
        default: true
    secrets:
      payment_api_key_ref: secret://staging/payment-api-key

This is an illustrative example. Do not use placeholder endpoints in real environments. Values, keys, and targeting rules must match the application's schema. Secrets are referenced only, never stored directly.

## 4. Designing Feature Flag Tests

Flag testing must verify both behavioral branches and how the system decides which branch applies to a given context.

### 4.1. States to Consider

For a boolean flag, at minimum verify:

- Enabled: the new path is taken and meets requirements.
- Disabled: the old path or fallback behavior continues working properly.
- Missing value: the application applies the specified default.
- Flag service unreachable: the application applies the designed safe fallback.
- Invalid value or undeclared flag: handled per contract, logged, and causes no unexpected behavior.

There is no single right fallback for every flag. Flags controlling permissions or sensitive operations usually require a fail-safe default per security policy. Flags controlling an experimental UI may have a different fallback. The team must document expected behavior for each flag.

### 4.2. Verifying Targeting

If a flag applies by group, define permitted and non-permitted contexts:

| Case ID | Context | Expected Flag Outcome |
|---|---|---|
| FLAG-TARGET-001 | Targeted QA tenant | Enabled |
| FLAG-TARGET-002 | Tenant outside the list | Disabled |
| FLAG-TARGET-003 | User lacking required attributes | Uses default |
| FLAG-TARGET-004 | Ineligible role | Flag not enabled for this role; API still rejects over-privileged requests |
| FLAG-TARGET-005 | Request without valid context | Defined fallback |

Targeting checks must use controlled test data. Do not rely on personal accounts or user groups changing outside the process. If a flag uses percentage rollouts, specify deterministic bucketing and how cohorts are recorded in reports.

### 4.3. Checking Cross-Component Consistency

A flag may be read by the frontend, API gateway, and multiple backend services. If each component receives a different state, users may see the new UI while the API still processes using the old contract.

Verify:

- All relevant components use the exact same flag key and type.
- Flag configuration versions are compatible across services.
- Flag refresh and caching behavior are consistently understood.
- Change propagation latency stays within defined bounds.
- When one service has not yet updated, the system handles it per compatibility policy.
- Reports can identify flag evaluations per component when investigating.

Do not assume flag changes apply instantaneously. If the system uses caches or polling, verify synchronization timing as designed.

### 4.4. Flags Do Not Replace Authorization

Feature flags typically control user experience or processing paths. They are not a sole data protection mechanism. If a capability requires permissions, APIs and data layers must still enforce authorization independently.

For instance, hiding an "Export Report" button in the UI is insufficient to prevent users from calling the export endpoint directly. Tests must confirm the API rejects unauthorized users regardless of what state the UI flag renders.

## 5. Building a Configuration and Flag Test Matrix

With many flags and parameters, combinations grow rapidly. With `n` independent boolean flags, total states can reach `2^n`. Do not default to running all combinations in every pipeline.

### 5.1. Risk-Based Case Selection

Prioritize states:

- Default of each flag.
- Enabled and disabled states for critical flows.
- Targeted and non-targeted user groups.
- Boundary or invalid configurations.
- Mutually dependent flag combinations.
- Fallback state when the configuration service is unavailable.
- Transition states during rollout and rollback.
- Combinations that previously caused defects or recently changed.

If two flags do not affect the same flow, there is no need to test every combination of them. If two flags interact, create dedicated cases for combinations that can alter outcomes.

### 5.2. Example Test Matrix

Suppose the application has flags `coupon_v2` and `checkout_summary`:

| Case ID | coupon_v2 | checkout_summary | Tenant | Key Outcome to Verify |
|---|---|---|---|---|
| CFG-FLAG-001 | Off | On | QA | Legacy flow applies promo code; order summary is displayed |
| CFG-FLAG-002 | On | On | QA | New flow calculates discount accurately; order summary is displayed |
| CFG-FLAG-003 | On | Off | QA | New flow works; summary section honors disabled state |
| CFG-FLAG-004 | Off | Off | QA | Legacy flow works; summary is hidden and payment does not depend on it |
| CFG-FLAG-005 | On by targeting | On | Unlisted tenant | Unlisted tenant still receives default behavior |
| CFG-FLAG-006 | Flag source unreachable | Default | QA | Declared fallback behavior is used and diagnostic logs are emitted |

This matrix is a purposeful selection example, not an exhaustive set for every product. For flags affecting permissions, payments, or data, add dedicated security and integrity checks.

### 5.3. Combinatorial and Pairwise Testing

Pairwise testing can reduce combinations when many independent parameters exist. However, it does not replace understanding relationships between flags and configuration. High-risk interactions must be explicitly specified even if pairwise selection does not pick them.

Matrices can be structured into three tiers:

- **Base tier:** defaults and on/off states for each critical flag.
- **Interaction tier:** combinations of flags or parameters with dependencies.
- **Extended tier:** multi-environment, cohort, configuration, and service-version matrices run on a schedule or pre-release.

Each row in the matrix needs a stable ID and clear expected result. Avoid creating tests solely to inflate combination counts without a clear verification objective.

## 6. Verification Workflow Before and During a Run

Configuration verification should execute before business tests that depend on it, followed by monitoring changes throughout the run.

1. **Lock the target:** identify environment, build, configuration set, flags, and user groups to verify.
2. **Verify sources:** confirm files, environment variables, manifests, and flag services come from right sources.
3. **Validate schema:** check required fields, types, value ranges, and cross-field rules.
4. **Resolve effective values:** retrieve the final configuration used by the application.
5. **Verify flags by context:** evaluate each flag with the defined tenant, user, role, or request context.
6. **Compare with baseline:** detect drift and unexpected differences.
7. **Execute tests:** run cases per the matrix and record configuration versions.
8. **Monitor changes:** log events if flags or dynamic configuration change mid-run.
9. **Aggregate and decide:** `PASS`, `FAIL`, `BLOCKED`, or `WARN` per published criteria.

If configuration validation fails, dependent tests should be blocked. Do not continue running a long regression suite on bad configuration, as results can generate many secondary failures.

### 6.1. Example Configuration Verification Test Cases

| Case ID | Objective | Condition | Expected Outcome |
|---|---|---|---|
| CFG-REQ-001 | Check required key | Missing `payment_provider` | Validation rejects before execution |
| CFG-TYPE-002 | Check timeout type | `timeout` is a string instead of a number | Schema error naming the key |
| CFG-RANGE-003 | Check retry range | Negative `retry_limit` | Configuration is invalid |
| CFG-ENV-004 | Check endpoint by environment | Staging uses sandbox endpoint | Effective value matches baseline |
| CFG-FLAG-005 | Check enabled flag | `coupon_v2` enabled for QA tenant | New path is taken |
| CFG-FLAG-006 | Check disabled flag | `coupon_v2` disabled | Default path works |
| CFG-DRIFT-007 | Detect drift | Runtime value differs from config set | Block or warn per policy |
| CFG-SECRET-008 | Check secret reference | Secret reference does not exist | Fail safely without printing secret value |

### 6.2. Example Effective Value Verification

A preflight step can read effective configuration from a protected internal endpoint or application admin API. The result should be normalized into a secret-free record.

    effective_config:
      config_set_id: checkout-staging-v4
      environment: staging
      request_timeout_ms: 3000
      retry_limit: 1
      payment_provider: sandbox
      feature_flags:
        coupon_v2:
          value: true
          evaluated_for: qa-tenant
          rule_id: qa-tenant-rollout
      validation:
        schema: PASS
        required_keys: PASS
        cross_field_rules: PASS
      snapshot_time: "2026-12-11T09:00:00+07:00"

This is an illustrative record. Endpoints and access permissions must follow the product's security design. Never expose a public endpoint leaking full internal configuration.

## 7. Integrating Configuration Verification into CI/CD

Configuration and feature flags should be verified whenever changes occur or before opening testing gates.

### 7.1. Checkpoints in the Pipeline

A pipeline can include steps:

- **Pre-deploy:** validate schema, required keys, data types, and secret references.
- **Post-deploy:** confirm build, effective configuration, and service status.
- **Pre-smoke test:** confirm environment-specific flags, endpoints, and data.
- **Pre-regression:** check flag matrix and configurations affecting regression scope.
- **Pre-release:** confirm rollout targets, distribution percentages, rollback policies, and reviewed flag states.

If config validation fails, the pipeline should stop at the corresponding gate and save reports. Do not put secret values into artifacts or CI logs.

### 7.2. Separating Static and Runtime Checks

Static checks detect schema errors, missing keys, wrong value types, invalid references, or production configuration mistakenly pointing to a sandbox. Runtime checks confirm the application actually loads and uses the right values after configuration sources merge.

Both are necessary. A syntactically valid file does not prove the application received the right values; conversely, an application starting up successfully does not prove all settings match test objectives.

### 7.3. Managing Phased Rollouts

When enabling a flag by cohort or percentage, verify each phase:

1. Flag starts in a safe default state.
2. Enable for internal groups or QA tenants.
3. Inspect logs, metrics, and business flows in the pilot group.
4. Expand according to defined rollout criteria.
5. Monitor errors and stop conditions.
6. Complete rollout or revert to the previous state.

Do not use a single passing smoke run to automatically turn a flag on for all users. Rollout decisions must weigh operational signals, risk, and blast radius.

### 7.4. Configuration and Flag Rollback

Define in advance how to recover when configuration or flags cause defects:

- Who has permission to change flag states?
- Can the previous configuration version be restored?
- Does the change propagate to all instances?
- Does the cache need refreshing?
- Does the application need rolling back alongside configuration?
- What evidence confirms the rollback took effect?

A flag rollback can reduce impact quickly, yet does not replace fixing the root cause. After rollback, rerun smoke tests or critical checks to confirm recovery.

## 8. Analyzing Failures Caused by Configuration or Feature Flags

When tests fail, determine whether actual behavior stems from a software bug, configuration, targeting, or rollout state.

| Cause Category | Symptoms | Investigation Direction |
|---|---|---|
| Wrong configuration set | Build is right, but one or more effective values are wrong | Cross-check config set, override sources, and snapshot |
| Wrong feature flag | Legacy or new flow picked unexpectedly | Check key, default, rules, and evaluation context |
| Wrong targeting | A tenant or user receives the wrong variant | Check context attributes, cohort, and rule priority |
| Cache or sync issue | One instance sees new flag, another sees old flag | Check version, polling interval, and invalidation |
| Missing secret or permission | Dependency connection fails post-deploy | Check reference, scope, and expiration; do not print secrets |
| Drift | Runtime differs from baseline | Identify source of change and time of divergence |
| Incompatibility | Flag enabled while dependent service does not support it | Cross-check API versions and rollout sequence |
| Wrong test setup | Test runs with unexpected tenant, role, or environment | Check fixtures and passed context |

Triage workflows should retain:

1. Run ID, build, commit, and environment.
2. Config set ID and effective configuration snapshot.
3. Flag key, evaluated value, rule ID, and safely filtered context.
4. Failure timestamp and configuration change events.
5. Expected result and actual result.
6. Logs, traces, correlation ID, and involved services.
7. Failure classification, owner, and remediation actions.

If root cause cannot yet be determined, keep the failed or blocked status and note unknowns clearly. Never change a result to `pass` simply because toggling a flag or retrying changed behavior once.

## 9. Evidence and Reproducibility

A test result is reproducible only when others can restore not just the build, but also the configuration set and flag evaluation context.

A run manifest should record:

| Category | Information |
|---|---|
| Identification | Run ID, timestamp, executing person or job |
| Software | Build, commit, versions of involved services |
| Environment | Environment, region, test tenant, device if needed |
| Configuration | Config set ID, version, configuration sources, and filtered snapshot |
| Feature flags | Flag keys, evaluated values, rule or cohort IDs |
| Secrets | Secret references and versions; never record values |
| Results | Test ID, Case ID, expected, actual, status, and duration |
| Evidence | Logs, traces, reports, correlation IDs, and linked defects |

If flags change during execution, store the change events and timestamps. Without this information, two runs on the same build cannot be accurately compared.

Protect data throughout the workflow:

- Do not write secrets, tokens, cookies, or private keys into logs.
- Do not expose full internal configuration via public endpoints.
- Filter personal data and tenant details before sharing reports.
- Restrict read access to configuration snapshots by role.
- Store only values necessary to explain results.

## 10. Managing Feature Flag Lifecycles

Flags are created to serve specific needs. Without owners and removal plans, stale flags accumulate, multiplying combinations requiring testing and making application behavior harder to understand.

Every flag should carry minimal metadata:

- Unique key and purpose description.
- Flag type and accountable owner.
- Default and fallback when the flag service is unavailable.
- Targeting rules and required context attributes.
- Affected services or flows.
- Creation date, review deadline, or planned removal date.
- Associated test cases and dashboards.
- Enable, disable, and rollback conditions.

The lifecycle may include:

1. **Proposal:** document purpose, risk, owner, and scope.
2. **Creation:** define key, type, default, and fallback.
3. **Testing:** verify on/off branches, targeting, permissions, and compatibility.
4. **Rollout:** enable in phases and monitor signals.
5. **Stabilization:** confirm the feature is accepted and no longer needs temporary control.
6. **Removal:** delete the flag, obsolete code branches, unused config, and obsolete tests; update documentation.

A flag whose rollout is complete should not persist indefinitely without purpose. Before deletion, confirm the final state, remove unused branches, and update regression suites so tests are not kept for an unsupported state.

## 11. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Recording build only, omitting config set | Behavior cannot be reproduced | Record config set ID and effective snapshot |
| Checking only values in files | Misses overrides from runtime or environment | Verify values the application actually uses |
| Testing only enabled flags | Misses defects in default or legacy paths | Test on, off, and fallbacks according to risk |
| Not testing targeting | Users or tenants receive wrong variants | Test permitted and non-permitted contexts |
| Treating flags as security controls | APIs may remain accessible without authorization | Enforce independent authorization on the backend |
| Changing flags mid-run without recording | Inconsistent results within the same run | Pin snapshots or log change events |
| Letting old flags linger indefinitely | Combination counts and maintenance costs rise | Assign owners, review deadlines, and removal plans |
| Putting secrets into reports | Credentials leak | Store only secret references and versions |
| Turning a flag on globally after one smoke test | Expands risk prematurely | Roll out in phases with observability criteria |

## 12. Checklist for Reviewing Configuration Sets and Feature Flags

Before using a configuration set for a test campaign, the responsible person can confirm:

- [ ] Environment, build, and config set ID match the target.
- [ ] Schema, required fields, data types, and value ranges are verified.
- [ ] Cross-field rules and version compatibility are checked.
- [ ] Configuration sources and override order are documented.
- [ ] Effective values have been fetched and compared against baseline.
- [ ] No unexplained or unaccepted configuration drift exists.
- [ ] Feature flags have clear keys, defaults, fallbacks, and owners.
- [ ] Targeting is tested with representative and out-of-scope contexts.
- [ ] Interacting flags have risk-based test cases.
- [ ] Secrets are referenced only; logs and artifacts contain no sensitive values.
- [ ] Dynamic configuration does not change silently during test runs.
- [ ] Rollout, stop, and rollback plans are in place.
- [ ] Run manifests store configuration versions, flag evaluations, and evidence.
- [ ] Stale flags have review or removal plans.

## 13. Metrics to Improve Configuration Management

Metrics should reflect reliability and change control capability:

| Metric | Meaning | Usage |
|---|---|---|
| Config validation pass rate | Pre-run configuration quality | Track schema errors and invalid values |
| Configuration drift count | Divergence between desired and runtime state | Find out-of-band overrides or unapproved changes |
| Percentage of flags with owner and review deadline | Flag lifecycle governance level | Prioritize flags missing metadata |
| Flag case pass/fail rate by state | Reliability of behavioral branches | Analyze by build, tenant, and rule |
| Flag change propagation latency | Consistency across instances | Evaluate caching and refresh mechanisms |
| Count of unremoved stale flags | Maintenance debt and combinatorial complexity | Plan cleanup work |
| Percentage of runs with complete manifests | Result reproducibility | Improve evidence collection |

Do not optimize flag count or pass rate in isolation. A system with few flags yet uncontrolled targeting still carries risk. A system with many valid configurations yet no snapshots remains hard to reproduce defects against. Evaluate metrics alongside real-world impact and incident history.

## 14. Operational Principles to Remember

- Treat feature flags and effective configuration as part of test conditions.
- Identify configuration sources, precedence order, and versions before running.
- Validate schemas, value ranges, and cross-key relationships.
- Test enabled, disabled, default, fallback, and targeting states per risk.
- Do not use feature flags as a substitute for backend authorization.
- Record snapshots or change events so results are reproducible.
- Detect drift before running dependent business tests.
- Integrate validation into CI/CD and roll out in phases.
- Store contextual evidence without exposing secrets or sensitive data.
- Assign owners and review deadlines to retire unneeded flags.

When configuration sets are versioned and feature flags are tested in proper context, teams can explain why the same build produces differing behavior, reproduce exact failure conditions, and control risk when expanding or reverting capabilities.
