# Maintaining comprehensive test scope when change-based test selection is unreliable

Running the entire test suite after every change can be time-consuming, yet running only the tests selected by an impact analysis system carries risk: a seemingly local change can affect shared modules, schemas, configurations, contracts, or asynchronous flows not fully captured in the dependency map. If test selection data is missing or stale, a pipeline can turn green simply by skipping the exact tests capable of catching a regression.

The goal of change-based test selection is to shorten feedback loops while preserving risk-appropriate protection. When the reliability of change impact analysis is insufficient, teams must maintain a broad test scope: run mandatory suites, expand to indirect dependencies and shared components, and keep full regression at defined checkpoints. **Never treat "no related tests found" as proof of zero risk** if mappings, discovery, or dependency graphs are not yet trustworthy.

This article explains how to assess test selection confidence, identify broad-impact changes, design regression tiers, establish fallback conditions to larger or full suites, handle missing impact analysis data, and measure missed-regression detection in CI/CD.

## 1. Why can change-based test selection miss regressions?

Selective test execution uses source changes, dependency graphs, ownership, or coverage mappings to pick a subset of tests deemed relevant. This is helpful when repositories are large and test suites have long runtimes. However, the relationship between a modified file and affected behaviors is rarely simple.

A change can propagate through:

- Functions or modules invoked by many components.
- Interfaces, DTOs, schemas, events, or API contracts.
- Build configurations, dependency injection, and feature flags.
- Database migrations, queries, indexes, or shared data.
- System-wide authentication, authorization, logging, and error handling.
- Background jobs, queue consumers, and asynchronous workflows.
- Runtimes, browsers, container images, or foundational libraries.
- Test fixtures, mocks, test harnesses, and discovery logic itself.

If test mappings only record direct file-to-test links, they can miss cross-layer impacts or effects routed through runtime configuration.

### 1.1. "Not selected" differs from "tested and passed"

A test may be absent from the selected list because:

- It is genuinely unrelated.
- The dependency map lacks the relationship.
- Coverage metadata is outdated.
- Test discovery failed.
- Filters or tags were misconfigured.
- Changed files were not recognized.
- Dynamic tests generated at runtime were not materialized.
- A module or generated source sits outside the analysis scope.

Therefore, distinguish `NOT_SELECTED`, `NOT_DISCOVERED`, `EXCLUDED`, `SKIPPED`, and `PASSED`. Only `PASSED` proves the test executed and satisfied its conditions.

### 1.2. Time optimization must not sacrifice regression goals

Selective testing is a strategy for picking a subset from a defined regression scope. It does not alter quality requirements or support policies. Without sufficient evidence to narrow the subset, keep the scope broader.

## 2. Defining the standard regression scope

Before deciding which tests can be omitted in a run, define the standard test set that must protect the product.

### 2.1. Regression baseline

A regression baseline is the list of suites/tests deemed necessary for a given change type, release, or component. A baseline may include:

- Mandatory smoke tests.
- Unit and component tests of modified modules.
- Contract tests at provider/consumer boundaries.
- Integration tests for related dependencies.
- End-to-end tests for critical workflows.
- Security, migration, performance, or compatibility suites per risk policy.

Baselines must have versions and owners. Do not let a job infer the complete scope solely from whichever tests happened to be discovered in the current run.

### 2.2. Distinguishing product scope from execution scope

Product scope defines the behaviors, components, and workflows needing protection. Execution scope defines the specific tests, target configurations, and environments run.

A workflow may require verification across multiple runtimes or databases. When a matrix is required, each valid combination is a separate execution target; a pass on JDK 21 cannot serve as proof for JDK 17 if support policy requires both.

### 2.3. Protecting mandatory tests

Certain tests must run regardless of how small a diff looks:

- Smoke tests for core workflows.
- Contract tests for supported APIs or events.
- Migration/schema tests when databases change.
- Security tests for authentication/authorization boundaries.
- Tests for shared components or platform libraries.
- Regression tests tied to fixed severe defects.
- Tests required by release policy.

These tests should be declared as a mandatory suite, independent of impact selection.

## 3. Data sources for test selection

Reliable selection decisions require multiple data sources, not just a list of changed files.

### 3.1. Source diff

Source diffs identify changed files, symbols, or modules. You must capture:

- Added, modified, deleted, and renamed files.
- Rename detection and generated sources.
- Non-source changes like build scripts, lockfiles, schemas, and configs.
- Submodule or shared library changes.
- Files altered by code generation.

If the diff uses the wrong base commit or ignores submodules, selection starts out incomplete.

### 3.2. Dependency graph

Dependency graphs describe calls, imports, injections, publish/subscribe links, schema references, or runtime dependencies. Both indirect dependencies and data paths must be considered.

For example, changing a shared date utility can affect billing, reporting, and scheduling even if those modules do not directly import the modified file.

### 3.3. Test-to-code coverage mapping

Coverage mapping links tests to the classes, methods, packages, endpoints, events, or workflows they actually touched. Mappings must record commit/build and collection method to avoid applying stale coverage data to new code.

Coverage does not prove a test checks the right assertions; it is merely a signal of executed code areas.

### 3.4. Ownership and component catalog

Owner metadata identifies teams responsible for modules, services, schemas, or platform capabilities. Component catalogs help spot shared services, common libraries, and cross-cutting components.

If a file lacks an owner or belongs to a shared area, expand selection scope and require review.

### 3.5. Runtime and configuration metadata

A change to configs, feature flags, build plugins, environment variables, or dependency versions can alter behavior even when source code is untouched. Selection must inspect relevant manifests and lockfiles, not merely scan source extensions.

### 3.6. Defect history and risk signals

History of defects, flaky tests, incidents, change failures, and test failures by component helps weight risky areas. A module that previously caused severe regressions deserves broader protective scope when modified.

## 4. Assessing confidence in change impact analysis

Before narrowing test scope, determine whether the system has sufficient data to make the decision.

### 4.1. Confidence questions

- Were the base commit and head commit identified accurately?
- Were all source, config, schema, build, and generated artifact changes detected?
- Is the dependency graph updated to the current commit?
- Does coverage mapping represent the current test suite?
- Do dynamic and parameterized tests have complete identities?
- Did test discovery finish completely?
- Are shared components and cross-service dependencies modeled?
- Were any tests disabled, quarantined, or excluded without valid reasons?
- Can the selection manifest explain why every test was selected or omitted?

If any critical question cannot be answered, do not assume impact analysis is accurate.

### 4.2. Confidence states

These states can be used:

| State | Conditions | Action |
|---|---|---|
| High confidence | Complete diff, fresh graph and mapping, successful discovery, no unanalyzed cross-cutting changes. | Can run selective suite per policy. |
| Medium confidence | Some metadata missing, yet impact scope can still be bounded via owner/risk review. | Expand to suites of neighboring components and dependencies. |
| Low confidence | Stale graph, incomplete discovery, broad change, or undetermined impact. | Run broad regression suite or full suite. |
| Invalid analysis | Wrong base/head, diff error, inconsistent manifest, or discovery failure. | Do not use selection result; halt planning or run defined fallback. |

### 4.3. Confidence is more than a single number

A confidence score can aggregate multiple signals, but a high score must not mask a missing mandatory precondition. For instance, a brand-new dependency graph does not compensate for failed test discovery. Hard gates like valid manifests, complete discovery, and complete diffs must pass before computing confidence.

### 4.4. Storing rationale and data sources

Each selection run must record:

- Base/head commits.
- Diff parser/version.
- Dependency graph revision.
- Coverage mapping revision.
- Test inventory revision.
- Selection policy revision.
- Confidence state and rationale.
- Mandatory suites and risk expansions.
- Lists of selected and not-selected tests with reason codes.

This enables reviewing selection decisions after a regression is discovered.

## 5. Classifying changes by impact scope

Not all changes share the same propagation potential. Classifying change types helps assign suitable regression levels.

### 5.1. Local changes

Example: fixing private logic in a module with no public contract changes, and no schema, config, or shared utility changes. If mappings are complete, module tests, near dependencies, and mandatory suites can run.

### 5.2. Interface or contract changes

Example: altering request/response DTOs, API endpoints, event schemas, public methods, or message formats. Must run contract tests for related producers and consumers, compatibility tests per support policy, and boundary integration tests.

Do not run only tests inside the package containing the DTO file.

### 5.3. Cross-cutting changes

Example: logging, security filters, transaction wrappers, serialization, error handlers, date/time utilities, common libraries, or dependency injection. These changes can affect many services. Run suites per the component catalog and broader regression.

### 5.4. Configuration or build changes

Changing build plugins, dependency lockfiles, compiler flags, container images, CI scripts, feature flags, or environment variables can impact entire modules. Scope must follow consumers of that configuration and typically expands test scope.

### 5.5. Data and migration changes

Schema migrations, indexes, constraints, seeds, backfills, or query plans require migration tests from legacy data states, old/new application compatibility if rollouts skew versions, and regression on related read/write workflows.

### 5.6. Test infrastructure changes

Modifying test runners, fixture frameworks, browser setups, mock servers, test discovery, or sharding can change results across the entire suite. Run test platform validation plus a broad regression scope to verify tests are still discovered and executed accurately.

## 6. Expanding from changed files to dependency closure

Selecting only tests directly touching changed files is rarely enough. Expand through the dependency graph in appropriate directions.

### 6.1. Direct impact

First gather tests with direct coverage or mapping to modified symbols/modules. This is the starting set, not the final set.

### 6.2. Transitive impact

Expand to:

- Callers of changed APIs/methods.
- Replaced callees or dependencies.
- Consumers of events/schemas.
- Services reading data written by the changed component.
- Components sharing the same library or config.
- Workflows combining related modules.

Trace dependency direction by behavior, not solely by import graphs.

### 6.3. Boundary expansion

For changes at service boundaries, add contract tests, integration tests, and smoke tests for workflows crossing the boundary. For databases, add read/write, migration, and schema compatibility tests.

### 6.4. Risk expansion

Add tests based on defect history, criticality, data sensitivity, traffic, and rollback feasibility. Even a tiny change in an authorization or payment boundary may demand broad testing.

### 6.5. Hop limits must not be arbitrary

Capping graph traversal at one or two hops reduces test counts but misses distant dependencies. If using hop limits, prove the graph captures enough relationships, retain mandatory tests, and maintain a full regression safety net. For shared libraries or event chains, a wider closure may be needed.

## 7. Using test coverage mappings properly

Coverage mapping shows which tests execute which code regions, but data limitations must be understood.

### 7.1. Coverage tied to builds

Coverage must bind to commit/build, test inventory, and environment. Do not pull mappings from an old build once code or tests have shifted significantly.

### 7.2. Coverage does not prove valuable assertions

A test can execute a method without checking its outcome. Therefore, combine coverage with test ownership, assertion quality, contract mappings, and defect history.

### 7.3. Missing coverage must lower confidence

If a package has significant code uncovered by test mappings, changes in that package cannot rely solely on coverage-based selection. Expand the suite or require mapping additions before permitting selective-only gates.

### 7.4. Collecting coverage in representative runs

Nightly or scheduled full regressions can refresh coverage mappings. Record test version, commit, environment, and test outcome so mappings from incomplete or failed runs are discarded.

### 7.5. Monitoring coverage drift

When source code grows while coverage mapping stays static, mappings may be stale or new code lacks tests. Use drift as a trigger for review.

## 8. Designing test scope tiers

Rather than a binary choice between "related tests" and "all tests," design rule-governed expansion tiers.

| Tier | Scope | Used when |
|---|---|---|
| Tier 0 | Smoke and mandatory gates | Every change. |
| Tier 1 | Direct tests of the changed module | Local change, reliable mapping. |
| Tier 2 | Dependency closure and contract boundaries | Indirect dependencies or interface changes. |
| Tier 3 | Broad component/integration regression | Shared components, configs, data, or medium/low confidence. |
| Tier 4 | Full regression suite | Unreliable impact analysis, cross-cutting changes, or release gates. |

Tiers do not replace one another. Tier 2 includes Tier 0 and policy-mandated tests. Full regression must also include mandatory tests and required execution targets.

### 8.1. Tier 0 always runs

Smoke tests check that the system starts and core workflows operate. They are not sufficient to prove full regression safety.

### 8.2. Tier 1 applies only to well-bounded changes

If changing private implementation with complete graphs/mappings, module tests give fast initial feedback. However, merge/release policies may still mandate Tier 2 or Tier 3.

### 8.3. Tier 2 protects dependencies and contracts

Runs tests for callers, consumers, providers, integration boundaries, and directly impacted workflows. This is usually necessary for interface or shared dependency changes.

### 8.4. Tier 3 keeps scope broad under uncertainty

Used when change impact is insufficiently certain, though affected component or domain areas can be identified. Includes relevant suites by ownership, data flow, and risk.

### 8.5. Tier 4 is an explicit fallback

When graphs, mappings, or discovery are unreliable; when broad build/config/runtime changes occur; or when release policy requires it, run full regression. Do not let jobs silently downgrade tiers just because the full suite is slow.

## 9. Fallback rules when impact analysis is unreliable

Fallbacks must be pre-defined in the pipeline rather than left to ad-hoc operator discretion.

### 9.1. Mandatory expansion conditions

Switch to a broader suite or full regression when:

- Base commit or complete diff cannot be determined.
- Dependency graph is too stale or missing components.
- Coverage mapping is absent for the changed area.
- Test discovery errors or inventory drops abnormally.
- Public APIs, schemas, events, or shared libraries change.
- Builds, dependencies, runtimes, runner images, or test harnesses change.
- Migrations, data backfills, or transaction boundary changes occur.
- Security/authentication/authorization changes occur.
- Multiple modules/services change together without an impact map.
- Severe defects are linked to the changed area.
- Selection manifest cannot explain omitted tests.

### 9.2. Graduated fallbacks

- Missing mapping for one module: run the entire suite of that module and its direct dependencies.
- Missing graph for a shared component: run suites of all known consumers and component regressions.
- Invalid diff or discovery: discard selection result; run full suite if inventory can be safely verified, otherwise halt planning.
- Cross-cutting or release-critical changes: run full regression per policy.

### 9.3. Fallbacks must not degrade into skips

If the full suite cannot run due to infrastructure or quota, mark the run `INCOMPLETE`/`BLOCKED` and note what went unverified. Do not report Pass or treat unexecuted tests as irrelevant.

### 9.4. Exemptions require approval

If there is a reason the full regression cannot run, record the approver, exempted test scope, residual risk, expiration, and makeup run plan. An exemption does not make tests Pass.

## 10. Selection workflow from diff to execution manifest

A clear pipeline makes selection auditable and reproducible.

### 10.1. Planning steps

1. Identify base commit and head commit.
2. Generate complete diff, including renames, deletes, generated sources, and configs.
3. Classify change types.
4. Check dependency graph revision and freshness.
5. Check test inventory and discovery.
6. Extract direct impact from coverage and dependency mappings.
7. Compute dependency closure and boundary expansion.
8. Add mandatory suites and risk-based tests.
9. Assess confidence and apply fallback if needed.
10. Generate an immutable selection manifest.
11. Validate manifest and expected execution count.
12. Dispatch workers and store results by execution identity.

### 10.2. Illustrative pseudocode

~~~text
if diff_is_invalid or test_discovery_failed:
    stop_planning_or_use_verified_full_inventory()
else:
    selected = mandatory_tests()
    selected += direct_impact_tests(changed_symbols)
    selected += transitive_dependency_tests(changed_components)
    selected += contract_and_boundary_tests(change_types)
    selected += risk_based_tests(defect_history, criticality)

    confidence = assess(
        diff_completeness,
        graph_freshness,
        coverage_freshness,
        inventory_completeness,
        change_scope
    )

    if confidence == LOW:
        selected += broad_component_regression()
    if confidence == INVALID or change_is_cross_cutting:
        selected = full_regression_inventory()

    validate_selection_manifest(selected)
    execute_and_reconcile(selected)
~~~

This is a logic skeleton. Specific confidence thresholds, suite types, and fallbacks must be managed in versioned policy.

### 10.3. What must the manifest store?

- Run ID, commit, and build digest.
- Base/head commits.
- Changed files/symbols and change classification.
- Graph/coverage/inventory revisions.
- Selection policy revision.
- Confidence state and fallback reason.
- Mandatory, selected, and not-selected test IDs.
- Reason code for each test.
- Target configurations, shards, and expected count.
- Manifest checksum.

### 10.4. Do not mutate the manifest after dispatch

If missing tests are discovered after workers have started, create a manifest revision or supplemental run linked to the original run. Do not silently edit the expected set and invalidate reconciliation.

## 11. Types of changes requiring broad regression scope

Certain changes have inherently wide impact, even when the diff is tiny.

### 11.1. Public APIs and schemas

Adding fields, changing nullability, enums, pagination, error responses, or authentication headers can impact older consumers. Run contract verification and compatibility matrices across supported consumers.

### 11.2. Databases and persistence

Migrations, indexes, constraints, transaction isolation, ORM mappings, or query changes need read/write tests, migrations from legacy data, policy-aligned rollback/forward-fix tests, and dependent workflows.

### 11.3. Authentication and authorization

Changing middleware, token validation, role mappings, or policy engines affects many endpoints. Run security suites and permission tests across relevant roles/tenants, not just tests for the modified endpoint.

### 11.4. Shared libraries and frameworks

Changing common utilities, serializers, logging, HTTP clients, retry policies, or dependency injection can impact every consumer. Use the component catalog to define broad scope.

### 11.5. Builds and dependency lockfiles

Upgrading compilers, runtimes, plugins, or dependencies can alter behavior across modules without touching source files. Run build validation and regression on supported runtime targets.

### 11.6. Feature flags and configuration

One flag can control multiple workflows or services. Test both on/off states and key rollout combinations. If flag-to-component mapping is missing, expand regression.

### 11.7. Events and asynchronous workflows

Changing schemas, routing keys, retries, consumer groups, or ordering semantics requires producer/consumer tests, duplicate delivery, replay, and eventual consistency checks.

### 11.8. Test platforms and runners

Changing discovery, sharding, parallelism, fixture lifecycles, or report aggregation can cause tests not to run or yield wrong results. Run platform self-tests and reconcile expected inventory against actual executions before trusting selective results.

## 12. Combining mandatory, impact-based, and risk-based selection

Safe selection never relies on a single algorithm.

### 12.1. Mandatory tests

Always include mandatory tests per release, security, smoke, and critical workflow policies.

### 12.2. Impact-based tests

Select tests with direct or indirect ties to changed components, symbols, contracts, schemas, and data flows.

### 12.3. Risk-based tests

Supplement tests based on:

- Workflow criticality.
- Defect and incident history.
- Change complexity.
- Consumer/dependency count.
- Rollback feasibility.
- Data sensitivity.
- Runtime/configuration changes.
- Failure frequency or flaky history.

### 12.4. Scheduled broad regression

Run broad/full regression on a schedule, such as nightly or pre-release. Scheduled runs uncover dependencies not yet modeled in current mappings.

### 12.5. Do not substitute old passes for new execution

A test passing on a prior commit does not prove the new build is safe. Caches may be used for immutable artifacts if cache keys contain full commit, dependencies, config, test revision, and target environment; selection results must still show which tests actually executed.

## 13. Managing excluded, disabled, skipped, and quarantined tests

These statuses are frequently confused with unrelated tests.

### 13.1. Excluded

Tests omitted by filters or selection rules. Must record reason code and rule revision. Excluded does not mean executed.

### 13.2. Disabled

Tests known to discovery but turned off via annotations or configuration. Record owner, defect link, reason, and review deadline. Disabled tests inside the change area reduce selection confidence.

### 13.3. Skipped

Tests discovered or scheduled but not executed due to runtime conditions. Record skip reason and phase. If a mandatory test is skipped, the run fails the gate unless a valid exemption exists.

### 13.4. Quarantined

Flaky tests isolated from release gates that still run in monitoring jobs. Quarantine requires owner, issue, expiry/review date, and re-entry criteria for the main suite.

### 13.5. Missing result

Tests present in the manifest lacking a terminal result are missing, lost, or incomplete. Never reclassify them as excluded or skipped after a run finishes.

## 14. Organizing CI/CD across multiple checkpoints

Running the full suite at every step is unnecessary, provided it is explicit which checkpoint supplies which level of protection.

| Checkpoint | Suggested scope | Goal |
|---|---|---|
| Pull request | Mandatory + direct impact + dependency boundaries | Fast feedback, catch bugs near the change. |
| Merge/main | Broad component/integration regression per confidence | Verify changes in integrated context. |
| Nightly | Broad or full regression, compatibility matrix | Catch distant interactions and drift. |
| Pre-release | Full required regression + security/compatibility gates | Prove release readiness. |
| Post-deploy | Smoke and critical workflow verification | Verify actual deployed environment. |

### 14.1. PR gates are not the sole release evidence

PRs may use selective suites for fast feedback. Releases still require policy-mandated suites, especially when impact analysis is not yet fully proven.

### 14.2. Merge queues and cumulative changes

Individual PRs can interact when merged together. Per-PR selection does not always detect conflicts between concurrent changes. Run integration regression on merge results or merge queues.

### 14.3. Nightly updates mappings

Scheduled full runs supply fresh coverage, duration, and failure history. Update mappings only after verifying the run finished and test inventory is intact.

### 14.4. Post-deploy does not replace pre-release

Post-deploy smoke tests check only a subset of critical behaviors in the new environment. They do not replace regression needed prior to release.

## 15. Parallel execution and preventing dropped tests

When scope expands, schedulers must execute all tests and report statuses accurately.

### 15.1. Selection manifest as the source of expected tests

The manifest lists tests/execution units to run, target configurations, and reasons. Every test has a stable identity; parameterized invocations and matrix configurations must be distinguished.

### 15.2. Sharding must not alter scope

Sharding only partitions execution units across workers. The sum of units after sharding must equal the expected count in the manifest. Workers must not apply filters different from the planner's.

### 15.3. Post-run reconciliation

Reconcile:

- Expected execution units.
- Assigned units.
- Started units.
- Completed units.
- Failed, skipped, cancelled, and missing units.
- Retry attempts and reruns.

A run is complete only when every expected unit has an accounted-for terminal status.

### 15.4. Worker failures and reruns

When a worker disconnects, reclaim tasks per lease and attempt policies. Preserve prior attempt outcomes; reruns create new linked attempts or runs. Never overwrite an initial failure with a retry Pass.

### 15.5. Blocked full regression

If the full suite cannot run due to capacity or infrastructure, report `BLOCKED`/`INCOMPLETE`. Priority suites may run for feedback, but must never be treated as a complete substitute for mandatory scope.

## 16. Examples of keeping broad regression scope

### 16.1. Fixing a shared date utility

The diff touches only one utility file, yet the utility is shared by billing, reporting, and scheduling. Reporting's coverage map is stale.

Decision:

1. Run utility unit tests.
2. Run direct tests for billing and scheduling.
3. Expand the reporting suite because its mapping is stale.
4. Run contract/integration tests for date and timezone flows.
5. If consumers cannot be fully identified, run full regression at merge or nightly checkpoints.

Do not select only tests inside the package containing the modified file.

### 16.2. Changing an API response DTO

The provider adds an enum value and changes nullability. The dependency graph shows one consumer, but the registry lists older supported clients.

Decision:

- Run provider unit/component tests.
- Verify all active consumer contracts.
- Run provider-new/consumer-old compatibility tests.
- Run integration smoke tests for critical workflows.
- Expand the matrix if the contract inventory is incomplete.

### 16.3. Changing CI test discovery

A test framework plugin was upgraded and discovered test count dropped by 18%.

Do not treat 18 vanished tests as "unrelated." Halt selection planning, compare before/after inventories, identify missing tests, and proceed only once discovery is verified. If inventory cannot be restored, do not declare the run Pass.

### 16.4. Fixing a condition in an authorization filter

The diff is small, yet the filter applies to every endpoint. Run security regression across roles/tenants, plus contract and integration suites for critical workflows. Do not run only the controller test sitting alongside the filter file.

### 16.5. Changing dependency versions

The lockfile updates a serialization library used across multiple services. Expand to schema compatibility, consumer/provider contracts, and regression across services using the serializer. If the consumer map is incomplete, choose broad/full regression.

## 17. Measuring effectiveness and detecting selection misses

Selective testing is only trustworthy when teams measure decision quality, not just time saved.

### 17.1. Scope metrics

- Expected, selected, and executed test counts.
- Proportion of tests with reason codes.
- Excluded/disabled/quarantined test counts.
- Missing-result test counts.
- Coverage mapping freshness.
- Dependency graph completeness.
- Count of fallbacks to broad/full suites.

### 17.2. Effectiveness metrics

- CI duration and feedback latency.
- Defects caught by selective suites.
- Defects caught only by broad/full regression.
- Escaped regressions after merge/release.
- Rate of selections expanded after review.
- Flaky rate by tier and environment.

### 17.3. Periodically comparing selective vs full regression

In scheduled runs, full suites can run and be compared against the selected set to measure whether omitted tests caught failures. This audits impact analysis quality, though one must not assume every failure unique to the full run is a selection miss; investigate environment and timing too.

### 17.4. Selection misses

A selection miss occurs when an unselected test later catches a regression related to the change. Analyze:

- Were changed files/symbols recognized?
- Was the dependency graph missing an edge?
- Was coverage mapping stale?
- Was change classification wrong?
- Did the test have sufficiently strong assertions?
- Did the regression require a new test?
- Were fallback rules bypassed?

Update mappings, policies, and regression baselines after every selection miss.

### 17.5. Do not optimize time metrics in isolation

Reducing CI time while increasing escaped defects is an unacceptable trade-off without controls. Track duration alongside defect escapes, test coverage, missing executions, and confidence states.

## 18. Checklist and decision matrix

### 18.1. Before narrowing test scope

- [ ] Base/head commits and diff accurately identified.
- [ ] Source, config, schema, build, and generated changes all recognized.
- [ ] Test discovery complete; inventory did not drop abnormally.
- [ ] Dependency graph at right revision and includes shared components.
- [ ] Coverage mapping sufficiently fresh and bound to build.
- [ ] Dynamic/parameterized tests have identities.
- [ ] Mandatory suites included.
- [ ] Contract, integration, and risk-based tests considered.
- [ ] Confidence state and rationale recorded.
- [ ] Selection manifest includes selected/not-selected reasons.

### 18.2. Decision matrix

| Condition | Scope to run |
|---|---|
| Small diff, complete graph/mapping/discovery, isolated component | Mandatory + direct impact + near dependencies. |
| Public interface or contract change | Mandatory + provider/consumer contracts + compatibility + integration boundaries. |
| Shared library, security, config, or build change | Broad component regression; full regression if consumer map is incomplete. |
| Migration, schema, or data flow change | Migration + read/write + compatibility + workflow regression. |
| Stale or missing graph/coverage | Broad component and dependency suites; full regression if unable to bound reliably. |
| Discovery error or invalid manifest | Halt planning; run full suite only when inventory is verified. |
| Cross-cutting or release-critical change | Full required regression per policy. |
| Full suite blocked by infrastructure | Record INCOMPLETE/BLOCKED, preserve evidence, and plan makeup run. |

### 18.3. During execution

- [ ] Workers execute the right manifest and target configurations.
- [ ] Shard assignments drop no execution units.
- [ ] Attempt and retry histories preserved.
- [ ] Mandatory tests not skipped outside exemptions.
- [ ] Artifacts bound to the right run/test/attempt.
- [ ] Cancellations and worker losses clearly recorded.

### 18.4. After execution

- [ ] Expected and actual execution counts reconciled.
- [ ] Missing results investigated.
- [ ] Selected, excluded, skipped, and disabled distinguished.
- [ ] Confidence and fallback reasons included in reports.
- [ ] Checkpoint-required full/broad regression completed or clearly marked blocked.
- [ ] Selection misses and escaped defects reviewed.
- [ ] Mappings, baselines, and policies updated when needed.

## Conclusion

Change-based test selection is safe only when diffs, dependency graphs, coverage mappings, inventories, and test discovery are sufficiently reliable. Regression scope must include mandatory tests, direct-impact tests, indirect dependencies, contract boundaries, and risk-selected tests. When changes are cross-cutting or impact analysis data is missing, expand to broader suites or full regression per policy.

A trustworthy pipeline stores versioned selection manifests with inclusion/exclusion reasons and confidence states; executes the exact expected set; reconciles every execution unit; and clearly flags blocked or incomplete runs. Scheduled broad/full regressions validate impact analysis quality and expose selection misses. This allows teams to speed up feedback when data is solid while maintaining comprehensive protection whenever selection safety cannot yet be proven.