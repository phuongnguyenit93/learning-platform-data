# Platform, Version, and Configuration Matrix for Compatibility

Within **VALIDATION_TESTING_TEST_DESIGN**, a feature may work properly on a developer's machine yet fail on another operating system, browser, runtime, database, or configuration. Compatibility must be tested deliberately to verify that the product fulfills its contract across the environments the organization commits to support.

A compatibility matrix describes environmental dimensions, supported combinations, coverage levels, and expected outcomes. A well-structured matrix helps teams select tests with clear rationale, avoid missing high-risk combinations, and control the number of environments executed. The matrix is not an exhaustive list of every possible version in existence; it is a model of support scope and traceable testing decisions.

This lesson explains how to design a platform, version, and configuration matrix; define valid combinations; apply pairwise and risk-based selection; test upgrades, backward compatibility, and configuration; organize reproducible CI environments; and record expected results and discrepancy reports.

## 1. What Is Compatibility?

Compatibility is the degree to which a product operates properly according to its contract across published environments and combinations. One environment can differ from another in operating system, CPU architecture, runtime, browser engine, database engine, driver, protocol, configuration, or feature flags.

For example, a web application may need compatibility with:
- Supported browsers and versions.
- Desktop or mobile operating systems.
- Screen sizes and input methods.
- Server-side runtimes or frameworks.
- Database engines and versions.
- Drivers, client libraries, and protocols.
- TLS, locale, timezone, and encoding configurations.
- Feature flags or deployment modes.

Not every difference impacts every function. A matrix identifies which dimensions relate to which behaviors and where testing can uncover discrepancies.

## 2. Distinguishing Support Scope from Testing Scope

Two concepts must be recorded separately:

| Concept | Question |
|---|---|
| Supported environment | Which environments does the product commit to running on? |
| Tested environment | Which environments has the team tested, and to what depth? |
| Certified environment | Which environments passed formal certification if required by the product? |
| Unsupported environment | Which environments fall outside commitments and may be blocked or unguaranteed? |

A supported environment not yet executed in the current pipeline is a testing gap—it does not automatically become unsupported. Conversely, passing a smoke test on an environment does not mean the product commits to supporting full behavior there.

Product documentation, release notes, and support policies must stay consistent with the matrix. Never infer support scope merely because the application happens to run on a machine.

## 3. Defining Matrix Dimensions

A dimension is an environmental attribute that can vary and potentially affect outcomes.

Common dimensions:

| Group | Example Dimension | Illustrative Values |
|---|---|---|
| Client platform | OS, architecture, device class | Windows, macOS, Linux; x64, ARM64; desktop, tablet, phone |
| Browser | Browser family, engine, version | Chromium-based, Firefox, WebKit; supported major versions |
| Server runtime | Language/runtime, framework | LTS runtime, current runtime, framework version |
| Data layer | Database engine, version, driver | PostgreSQL, SQL Server; driver version |
| Protocol | HTTP, TLS, WebSocket | HTTP/1.1, HTTP/2, TLS policy |
| Configuration | Feature flags, limits, cache, auth mode | Feature on/off, timeouts, retries, pool size |
| Regional settings | Locale, timezone, encoding | vi-VN, en-US; UTC and local timezones |
| Deployment | Container, VM, cloud service | Base image, orchestrator, deployment topology |
| Hardware | CPU, memory, storage | x64/ARM64, RAM limits, storage types |

Include dimensions in the matrix only with justification. If a setting cannot vary in the product or does not affect the behavior under verification, avoid adding combinations merely to inflate the matrix.

## 4. Choosing Meaningful Version Values

Versions can be selected by:
- Minimum supported version.
- Active LTS version.
- Current stable version.
- Latest version within the support window.
- Soon-to-be-deprecated version needing upgrade validation.
- Legacy version still active in customer data or deployments.

Testing every patch release is unnecessary when the vendor guarantees intra-line compatibility and the team has supporting evidence. However, test specific patches containing security, driver, protocol, or known regression changes.

Document version interpretation explicitly:
- Major/minor/patch.
- Build or image digest when reproducibility is required.
- Stable, preview, or LTS channel.
- Support start and end dates.
- Auto-update policy vs. pinned version.

A label like "latest browser" is insufficient for reproducibility without recording the exact executed version.

## 5. Starting from Compatibility Behaviors and Requirements

Do not build a matrix merely by listing technologies. Start from behaviors to guarantee:

- Application starts up and connects.
- Users log in and sustain sessions.
- Key pages render and remain interactive.
- API requests/responses preserve schemas.
- Data reads and writes accurately.
- Migrations and backup/restore function properly.
- TLS, certificates, and authentication are compatible.
- File exports/imports preserve encoding and formatting.
- Background tasks and message consumers operate properly.
- Performance meets thresholds in supported environments.

Each requirement should map to one or more matrix dimensions. For example, rendering may depend on browser engine and OS; query semantics depend on database engine/version; TLS handshakes depend on runtime, cipher policies, and server endpoints.

## 6. Building a Basic Platform Matrix

Example supported combinations for a web application:

| Platform | Browser | Version Band | Test Level |
|---|---|---|---|
| Windows desktop | Chromium-based browser | Current and previous major | Smoke + critical regression |
| Windows desktop | Firefox | Current major | Smoke + browser functions |
| macOS desktop | WebKit browser | Current major | Smoke + critical regression |
| iOS phone | WebKit-based browser | Supported OS versions | Mobile smoke + responsive |
| Android phone | Chromium-based browser | Current major | Mobile smoke + responsive |

This matrix is illustrative. Real values must come from the product's support policy and valid usage data.

Each row should include:
- Stable combination ID.
- Specific dimensions and values.
- Status: supported, unsupported, or conditional.
- Applicable test suite.
- Owner or responsible team.
- Latest run result and evidence.

## 7. Modeling Valid Combinations and Constraints

Not every value across every dimension can combine validly. Examples:
- Browsers run only on specific OS/versions.
- Drivers support only specific database ranges.
- Newer runtimes require newer frameworks.
- ARM64 lacks images or native libraries for an older dependency.
- A feature flag is valid only when its backing service is enabled.

Capture these constraints as explicit rules rather than leaving test runners to deduce them.

Example:

~~~text
Constraint A:
  Runtime R5 requires Framework F4 or later.

Constraint B:
  Database driver D3 supports Database V14-V16.

Constraint C:
  Feature NEW_CHECKOUT can be enabled only when API version >= 3.
~~~

Test generators or planners must prune invalid combinations. Running an unsupported-by-design combination yields results invalid as normal compatibility tests.

## 8. Avoiding Excessive Cartesian Products

If a matrix has 5 OSes, 4 browsers, 3 runtimes, 4 database versions, and 6 binary feature flags, full combinations grow rapidly. Not every combination carries equal risk.

Common approaches:
- Full combination for a few small dimensions or ultra-critical functions.
- Pairwise testing so every valid value pair appears at least once.
- Higher-order combinations for high-risk interacting dimensions.
- Risk-based selection prioritizing high-impact combinations.
- Boundary/version-transition tests at support edges.
- Smoke tests across all committed environments when cost permits.

Pairwise reduces combinations yet does not guarantee three-way or higher interactions are covered. When runtime, driver, and database version interact specifically, add targeted combinations.

## 9. Pairwise Testing for Compatibility Matrices

Pairwise testing selects a subset of combinations so that every valid pair of values across dimensions appears at least once, respecting validity constraints.

Example with three dimensions:

- OS: Windows, macOS.
- Browser: Chromium, Firefox.
- Locale: vi-VN, en-US.

Full combinations have 2 × 2 × 2 = 8 rows. A pairwise set covers all valid pairs using fewer rows:

| Case | OS | Browser | Locale |
|---|---|---|---|
| C1 | Windows | Chromium | vi-VN |
| C2 | Windows | Firefox | en-US |
| C3 | macOS | Chromium | en-US |
| C4 | macOS | Firefox | vi-VN |

Here, every OS–Browser, OS–Locale, and Browser–Locale pair appears. With realistic constraints, use covering-array generators or construct suites with verified coverage rather than picking randomly.

## 10. When Are 3-Way or Full Combinations Needed?

Increase coverage when evidence or risk warrants it:
- A past defect occurred only under a specific runtime, driver, and database version combination.
- Three feature flags interact to create a special business flow.
- An OS/browser/accessibility-mode combination impacts input handling.
- A security protocol depends simultaneously on runtime, TLS policy, and server configuration.
- Data migrations depend on schema version, database version, and feature rollout together.

Apply:
- 3-way for high-interaction dimension groups.
- 4-way or full combinations for a tiny, critical subset.
- Dedicated tests for each upgrade transition.

Do not raise combination order simply because "more is better." Document the risk or requirement motivating extra combinations.

## 11. Selecting Combinations by Risk

Evaluate combinations based on:
- Prevalence of the environment among users or deployments.
- Impact if a defect occurs.
- Likelihood of catching the bug at another layer.
- Technical divergence from the baseline.
- Defect history and recent changes.
- Difficulty of recovery or rollback.

Example prioritization table:

| Combination | Usage | Failure Impact | Novelty/Change | Priority |
|---|---|---|---|---|
| Current baseline | High | High | Low | High |
| New runtime + new driver | Medium | High | High | Very High |
| Older supported browser | Medium | Medium | Low | Medium |
| Unsupported preview OS | Low | Low | High | Monitor; do not block release if out of commitment |

Risk scores can rank combinations, provided the formula is explicit. Never let a composite score obscure a low-probability, catastrophic-impact case.

## 12. Defining Baselines and Reference Environments

A baseline is the standard combination for running the main regression suite. It enables release-to-release comparisons.

A baseline should specify:
- OS and build.
- Runtime/framework.
- Database and driver.
- Browser/device if client-facing.
- Container image or artifact digest.
- Feature flags and settings.
- Locale/timezone/encoding.
- Relevant CPU/RAM/storage resources.

Pin the baseline and record its fingerprint. If the baseline changes, log old/new versions, rationale, timestamp, and test evidence. Never silently swap baselines, making before/after runs incomparable.

## 13. Startup and Connectivity Tests Across Platforms

Compatibility smoke tests typically verify:
- Installer artifact or container starts up.
- Runtime loads dependencies.
- Service binds ports and reads configuration.
- Connections to database/broker/object storage succeed.
- TLS/certificates are accepted.
- Health endpoint reflects genuine status.
- One minimal business flow succeeds.

Smoke tests must catch platform-level incompatibilities. A health endpoint returning 200 without verifying key dependencies creates false confidence.

## 14. Testing Browser and Client Platform Compatibility

For web/mobile clients, choose tests by capability:
- JavaScript/API support.
- CSS layout and rendering.
- Form validation and input behavior.
- File downloads/uploads.
- Clipboard, camera, location, or notifications if used.
- Cookies, storage, and sessions.
- Navigation, history, and deep links.
- Keyboard, touch, and screen readers.
- Responsive layouts and orientation.

Do not check only that pages load. Pick critical user behaviors and observable assertions.

Examples:
- Logging in and refreshing tokens.
- Submitting forms with validation.
- Uploading files up to limits.
- Opening dialogs and navigating via keyboard.
- Downloading reports with valid filenames and encoding.

Browser automation can target multiple engines, yet verify the runner actually launches the intended browser binary and version.

## 15. Testing OS and Architecture Compatibility

OS/architecture differences can affect:
- File system path separators and case sensitivity.
- Permissions and user identities.
- Process signals and shutdown behavior.
- Native libraries and binary architectures.
- Line endings, encodings, and default locales.
- Network stacks, certificate stores, and DNS.
- File locking and atomic renames.
- Resource limits.

Tests should cover paths with spaces or Unicode when handling files; filenames differing only by case on case-sensitive OSes; missing permissions; process restarts; and matching binary architectures.

Never extrapolate Windows results to guarantee Linux/macOS compatibility. File system and process semantics differ.

## 16. Testing Runtime, Framework, and Library Compatibility

Upgrading runtimes or frameworks can alter:
- Deprecated or removed APIs.
- Garbage collection and memory behavior.
- Default TLS settings/cipher suites.
- Serialization and reflection.
- Thread scheduling and async runtimes.
- Dependency resolution.
- Native module loading.
- Exception or warning behavior.

Test matrices should include both the minimum supported runtime and the latest runtime in the support policy. During upgrades, run suites on both baseline and target versions to catch regressions.

When a runtime is no longer supported, include tests or policy checks ensuring deployment rejects it or displays an unsupported warning per design.

## 17. Testing Database and Driver Compatibility

Database compatibility goes beyond opening a connection. Engine/version differences can affect:
- SQL syntax and functions.
- Collation, case sensitivity, and sort order.
- NULL semantics.
- JSON, timestamps, and timezones.
- Decimal precision.
- Transaction isolation and locking.
- Constraints, indexes, and generated columns.
- Query planners and performance.
- Migration syntax and DDL behavior.

Tests should run critical repository/integration suites against actual supported engines and versions. In-memory substitutes are insufficient to prove production database semantics.

Drivers form an independent dimension too. A database version may work with an older driver while a newer driver changes pooling, timeouts, or type mapping. Record the exact engine + server version + driver version tuple.

## 18. Testing Protocols, TLS, and Authentication

Protocol compatibility must verify:
- Negotiated protocol versions.
- Cipher suites and certificate chains.
- Hostname verification.
- Client certificates if mutual TLS is used.
- Token formats, issuers, audiences, and signing algorithms.
- Headers, content types, and compression.
- Timeouts and keep-alive behavior.
- WebSocket or streaming behavior if applicable.

Do not test only happy-path handshakes. Test disallowed configurations, expired certificates, mismatched hostnames, and unsupported protocol versions. Expected behavior may be failing closed with a clear error.

Never weaken security policies just to make legacy combinations work if the product does not commit to supporting them.

## 19. Testing Configurations and Feature Flags

Configuration is a matrix dimension because the same binary can behave differently depending on:
- Feature flags.
- Timeout/retry limits.
- Cache modes.
- Authentication modes.
- Pool sizes.
- Regions/endpoints.
- Logging/telemetry levels.
- Data retention policies.
- Read/write modes.

For each setting, define:
- Valid values.
- Defaults.
- Min/max values.
- Interactions with other settings.
- Behavior when missing or invalid.
- Hot-reloadability at runtime.

Tests must distinguish invalid configuration from unavailable dependencies. For instance, a wrong endpoint is a persistent config error; temporary DNS failure is a dependency issue.

## 20. Feature Flags and Rollout Combinations

Feature flags can keep multiple behavioral versions active in a single release.

Tests should cover:
- Flag off: legacy behavior remains accurate.
- Flag on: new behavior works properly.
- Flag toggled mid-rollout.
- Users/tenants in different rollout cohorts.
- Flags dependent on other flags.
- Missing flags or invalid flag values.
- Flag rollback after new data has been written.

If a new flag alters data schemas, test backward/forward compatibility between old and new code during rollouts—not just UI toggles.

## 21. Testing Locales, Timezones, and Encodings

Locales and timezones affect parsing, formatting, and calculations:
- Decimal and thousands separators.
- Date/month formats.
- Month and weekday names.
- String sorting/collation.
- Case conversion.
- Unicode normalization.
- Timezone offsets and daylight saving time.
- Export/import encodings.

Tests should use meaningful data:
- Accented names and non-ASCII characters.
- Strings with combining marks (composed/decomposed).
- Monetary amounts with differing decimal separators.
- Dates straddling midnight across timezones.
- Timestamps near DST transitions if supported.

Store timestamps under a consistent convention, typically UTC, converting to display timezones only at boundaries. Test both stored data and displayed output.

## 22. Data Format and File Compatibility

Data formats evolve across versions:
- JSON/XML schemas.
- CSV delimiters, quoting, and encoding.
- File exports/imports.
- Binary serialization.
- Database schemas.
- Message/event schemas.

Tests should cover:
- New consumers reading old data.
- Old consumers handling new data per policy when rolling upgrades are supported.
- Appropriate defaults for new fields.
- Removed or renamed fields not causing unintended data loss.
- New enum values handled safely.
- Unknown fields preserved, ignored, or rejected per contract.

Retain fixtures from prior releases to verify backward compatibility. Never generate test data solely with current code, as that does not represent historical records.

## 23. Backward, Forward, and Rolling Compatibility

| Type | Meaning | Testing Example |
|---|---|---|
| Backward compatibility | New version reads/understands old data or requests | New code reads legacy schema records |
| Forward compatibility | Old version handles new data within defined bounds | Old consumer ignores unknown fields |
| Rolling compatibility | Multiple versions run concurrently during upgrades | Old and new nodes read/write shared data |

Not every system commits to all three. Clarify the deployment model and API/data contracts.

For rolling deployments, a crucial test is whether new code runs safely while old nodes remain active. Destructive migrations or immediate column renames can break old nodes before rollout completes.

## 24. Testing Upgrades and Downgrades

An upgrade path should verify:
1. Install current version.
2. Seed representative data using current schema.
3. Upgrade to new version following real runbooks.
4. Run migrations and verify data.
5. Boot new application.
6. Run regression and integration checks.
7. Test rollback/downgrade if supported by commitment.

Downgrades are not always safe. Once the new version writes data incomprehensible to the old version, binary rollback alone may fail. Tests must identify downgrade limits and backup/restore prerequisites.

Test upgrades from both the minimum supported version and widely deployed versions. When many upgrade paths exist, prioritize data-risk paths and major schema migrations.

## 25. API Compatibility Between Consumers and Providers

API compatibility requires checking:
- Methods, paths, and status codes.
- Request/response schemas.
- Required/optional fields.
- Enums and defaults.
- Error contracts.
- Pagination and sorting.
- Authentication/authorization.
- Idempotency and retry semantics.
- Rate limits and timeouts.

Contract tests verify consumers and providers obey agreements. Beyond schema checks, test semantics: keeping a field name while changing its meaning breaks compatibility even if the JSON schema stays intact.

When changing APIs, document:
- Additive vs. breaking change?
- How long must legacy consumers remain functional?
- Versioned endpoints or headers?
- Deprecation window?
- Sunset date for old versions?

## 26. Selecting Test Suites by Matrix Tier

Not every combination needs the entire regression suite. Suites can be tiered:

| Suite | Purpose | Typical Scope |
|---|---|---|
| Install/startup smoke | Catch non-starting environments | Every supported combination in minimum matrix |
| Compatibility smoke | Verify core behaviors | Each representative combination |
| Focused regression | Verify behaviors affected by specific dimension | Relevant browsers, DBs, runtimes, or configs |
| Full regression | Verify all critical flows | Baseline and high-risk combinations |
| Upgrade/migration suite | Verify version and data transitions | Supported upgrade paths |
| Performance/security suite | Verify environment-dependent NFRs | Target platforms and configurations |

Tie suites to test requirements rather than selecting by environment name alone.

## 27. Planning Execution in CI

A pipeline can split execution:

- Pull request: baseline smoke and fast tests on key combinations.
- Main branch: compatibility smoke using pairwise or representative matrix.
- Nightly: broader regression, browser/OS/database matrix, and upgrade tests.
- Release candidate: full regression on baseline and all high-risk combinations.
- Scheduled support check: verify newly released browser/runtime/database versions per support policy.

This is an organizational example, not a rigid schedule. Pick cadence based on execution time, release frequency, and platform churn.

Pipelines should store results by combination ID to compare across releases. When a runner is unavailable, explicitly log `NOT RUN` or `INFRASTRUCTURE BLOCKED`—never report `PASS`.

## 28. Reproducing Test Environments

Compatibility results are valid only if exact execution environments are known.

Record:
- OS name, version, build, and architecture.
- Browser/runtime/framework version.
- Database engine, server version, and driver.
- Container image digest or VM image.
- Feature flags and relevant settings.
- Locale, timezone, and encoding.
- CPU, RAM, and resource limits when impactful.
- Test suite version, commit SHA, and artifact version.
- Timestamp, runner ID, and log/report location.

Pin versions or use immutable images for reproducibility. If using auto-updating browsers, capture the actual executed version rather than just the channel name.

Never write secrets into artifacts or logs. Log setting names and loaded status without exposing secret values.

## 29. Separating Product Defects from Test Environment Failures

A failed test may result from:
- Product regression.
- Environment running a different version than expected.
- Runner missing dependencies or resources.
- Incompatible test data.
- External service disruption.
- Flaky tests or race conditions.

Triage requires collecting fingerprints and logs before classifying. If the environment diverges from the matrix, mark as invalid run or infrastructure failure and re-run on the proper environment. Never dismiss product bugs as "flaky" without evidence.

Use unambiguous result statuses:
- `PASS`: test ran on exact target combination and met expected results.
- `FAIL`: test ran on valid environment and exhibited wrong behavior.
- `BLOCKED`: unable to run due to external blockers.
- `NOT RUN`: not scheduled or not yet executed.
- `INVALID`: environment did not match declared configuration.

## 30. Expected Results for Compatibility Tests

Expected results must go beyond "application runs." Specify:
- Concrete business behavior.
- UI display or API response.
- Stored data and formatting.
- Dependency interactions.
- Response time or resource bounds if NFR-related.
- Error handling and fallbacks.
- Capabilities allowed to vary by environment.

Example:

~~~text
Test ID: COMP-DB-DRIVER-004

Environment:
  Database engine: supported version V
  Driver: supported driver D
  Runtime: supported runtime R

Given:
  A record contains Unicode text and a decimal amount.

When:
  The application inserts, reads and updates the record.

Then:
  Unicode content is preserved.
  Decimal precision matches the data contract.
  The transaction commits successfully.
  No driver warning or conversion error occurs.
~~~

Expectations must align with specific data and environmental requirements. Avoid asserting on transient warnings unless they violate contracts.

## 31. Tracing Requirements, Combinations, and Test Cases

Each test case should link:
- Requirement ID or compatibility policy.
- Dimension/value combination ID.
- Test ID.
- Expected behavior.
- Test suite and coverage level.
- Run result, build, and environment.
- Defect ID if failed.

Example traceability matrix:

| Requirement | Combination | Test | Expected |
|---|---|---|---|
| COMP-BROWSER-01 | Windows + Browser A current | COMP-LOGIN-001 | Login and session refresh succeed |
| COMP-DB-02 | DB V + Driver D | COMP-DATA-004 | Decimal precision and Unicode preserved |
| COMP-RUNTIME-03 | Runtime R-next | COMP-START-002 | Service boots and health checks pass |
| COMP-LOCALE-04 | vi-VN + UTC+7 | COMP-DATE-006 | Dates/times format per locale rules |

If a combination was skipped, expose the gap visibly. Never infer coverage from raw test case counts.

## 32. Managing End-of-Support and New Versions

Update the matrix when:
- Vendors release new versions.
- Current versions reach end-of-support.
- Users migrate to new platforms.
- Dependencies bump major versions.
- Security or protocol policies change.
- Regressions emerge on a specific combination.

Matrix update workflow:
1. Identify policy source and effective date.
2. Assess impact on users and deployments.
3. Choose versions to add or retire.
4. Determine combinations and suites to execute.
5. Update automation/runners.
6. Retain evidence and release notes.

Never drop an environment from the matrix solely because CI currently lacks a runner. Decide the support policy first, then adjust coverage.

## 33. Analyzing Results and Single-Combination Failures

When a test fails on only one combination, compare against baseline:
- Which versions differ?
- Which configurations differ?
- Are any undeclared constraints missing?
- Does the bug reproduce when changing only one dimension?
- Is there a two-way or three-way interaction?
- Did test data or locale differ?

Use controlled comparison: hold unrelated dimensions constant and vary one dimension to isolate causes. Then test related pairwise or higher-order combinations to pinpoint interactions.

If a defect triggers only under three specific conditions together, add a targeted regression test for that combination and record the constraint/coverage rationale. Expanding the entire matrix is unnecessary.

## 34. Common Mistakes When Designing Compatibility Matrices

1. **Listing every conceivable version.** Bloats the matrix and disconnects from support policy.
2. **Failing to separate supported from tested.** Creates unverified commitments.
3. **Testing only the baseline.** Misses OS, browser, runtime, or driver defects.
4. **Running unnecessary full Cartesian products.** Inflates cost without proportional risk coverage.
5. **Treating pairwise as absolute proof.** Misses three-way and higher interactions.
6. **Omitting invalid-combination constraints.** Wastes runners and produces confusing results.
7. **Using unpinned `latest` labels.** Prevents reproducibility.
8. **Not storing environment fingerprints.** Prevents comparing runs.
9. **Asserting only startup.** Misses business logic and data bugs.
10. **Using in-memory databases to claim SQL compatibility.** Ignores real engine semantics.
11. **Skipping upgrade/rolling deployment tests.** New versions can break data or legacy nodes.
12. **Ignoring locale/timezone/encoding.** Bugs surface only in specific regions or inputs.
13. **Treating unavailable runners as PASS.** Hides coverage gaps.
14. **Failing to update matrices when support policy changes.** Tests run against obsolete scopes.
15. **Not tracing requirements to combinations and tests.** Leaves unknown gaps in verified commitments.

## 35. Compatibility Matrix Design Checklist

- [ ] Support policy and supported environments list are clear.
- [ ] Supported, tested, certified, and unsupported are distinguished.
- [ ] Platform, version, and configuration dimensions have clear testing rationale.
- [ ] Minimum, current, LTS, and target upgrade versions are identified.
- [ ] Validity constraints on combinations are documented.
- [ ] Baseline is pinned with recorded fingerprint.
- [ ] Pairwise or covering arrays are used where suitable.
- [ ] High-risk interactions have dedicated 3-way/full combinations.
- [ ] Smoke, regression, upgrade, and protocol/data compatibility tests exist.
- [ ] Concrete expected results exist for each behavior.
- [ ] Database tests run on target supported engines/drivers.
- [ ] Locale, timezone, encoding, and architecture are evaluated if relevant.
- [ ] CI tiers runs across pull requests, nightly, and releases.
- [ ] `NOT RUN`/`BLOCKED`/`INVALID` statuses are separated from `PASS`.
- [ ] Every run records environment, build, config, and test suite version.
- [ ] Requirements, combinations, and test IDs link traceably.
- [ ] Support matrix updates alongside vendor lifecycles.

## 36. Applied Exercise

An order management platform has:
- Web client running on Windows and macOS.
- Chromium-based, Firefox, and WebKit-based browsers.
- Two supported server runtime lines.
- Two database engines, each with two supported versions.
- Two database drivers.
- Feature flag `NEW_CHECKOUT` on/off.
- Two locales: `vi-VN` and `en-US`.

Design the matrix:

1. Identify dimensions and supported values.
2. Write constraints eliminating invalid runtime, database, and driver combinations.
3. Select a baseline.
4. Build a pairwise set for combinable dimensions.
5. Add 3-way combinations for high-risk interactions.
6. Assign smoke, regression, and upgrade suites per group.
7. Write at least five test cases with Given–When–Then and expected results.
8. Specify environment fingerprints to store in CI.
9. Define reporting rules when a runner is unavailable.
10. Describe how to update the matrix when a browser or runtime reaches end-of-support.

**Self-assessment criteria:** The matrix reflects support policy; valid combinations are defined; pairwise coverage is verified; high-risk interactions are added; expected results are measurable; outcomes are reproducible and traceable to requirements.

A platform, version, and configuration matrix turns compatibility promises into testing evidence. When support scope, combination constraints, coverage levels, and execution environments are explicitly documented, teams control costs while focusing on the differences most likely to cause product failures.
