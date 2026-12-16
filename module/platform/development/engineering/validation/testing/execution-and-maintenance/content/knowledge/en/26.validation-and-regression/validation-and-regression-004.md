# Selecting regression scope by impact and dependencies

After each change, the team needs to select a regression test set broad enough to catch bugs spreading to related areas, yet focused enough for timely feedback. Running the entire test suite on every commit can slow down CI and make results hard to analyze. Running only the direct tests of the modified module risks missing consumers, API contracts, shared schemas, or dependent business flows.

A well-founded selection approach starts from the **change scope**, traces **forward and reverse dependencies**, maps impacted components to **tests capable of detecting bugs**, and expands according to risk level and uncertainty. The result is a clearly justified regression scope: knowing which tests were selected, why they were selected, which risks are covered, and what remains unverified.

## 1. What is regression scope?

Regression scope is the set of tests selected to confirm that a change has not broken previously working behavior. This scope may include:
- Direct tests for the modified code.
- Tests for components calling or called by that code.
- Tests for related APIs, events, schemas, or data contracts.
- Tests for business flows spanning multiple components.
- Tests for impacted configurations, migrations, access permissions, or infrastructure.
- A baseline group of smoke tests to verify critical paths.

Regression scope is not synonymous with every test that has the word "regression" in its name. It must be chosen based on the specific change and the relationships among components.

For example, changing currency rounding in a pricing service can affect shopping carts, invoices, payments, reports, and total-amount display APIs. Running only the service's unit tests can confirm the new formula, but does not confirm that consumers interpret the values under the same rule.

## 2. Why analyze impact and dependencies?

A change often has multiple propagation paths:
- **Direct impact:** modified files, methods, components, or configurations.
- **Dependency impact:** components depending on the changed part.
- **Contract impact:** consumers using the API, event, schema, or message format.
- **Data impact:** migrations, constraints, indexes, seeds, or stored state.
- **Runtime impact:** feature flags, permissions, timeouts, retries, transactions, and concurrency.
- **Operational impact:** build plugins, container images, runners, secret references, or deployment configs.

Dependencies can exist in source code, build graphs, runtime call graphs, data flows, event topologies, and deployment configurations. A simple package diagram does not capture all of these relationships. Multiple information sources must be combined and assumptions clearly documented.

If only modified files are considered, tests can miss consumers. If every test of every indirectly related module is selected without distinguishing impact levels, regression scope bloats and wastes time. Impact analysis helps target the behaviors likely to be affected.

## 3. Identify change scope before selecting tests

The first step is understanding precisely what changed. Do not start by picking tests by file or module name and guessing risks afterward.

Gather:
- Commit range or merge base and current commit.
- Modified, added, deleted, and renamed files.
- Changed public methods, APIs, events, schemas, or configurations.
- Added, upgraded, or removed dependencies.
- Migrations and data scripts.
- Changed feature flags, permissions, timeouts, retries, and concurrency.
- Impacted generated sources, annotation processors, or build plugins.
- Bug-fix goal and expected behavior after the change.

Git commands can help inspect source scope:
 
```bash
git diff --stat BASE...HEAD
git diff --name-status BASE...HEAD
git diff --find-renames BASE...HEAD
```

Replace `BASE` and `HEAD` with the actual revisions of the branches being compared. In pull requests, use the appropriate merge base; comparing against an arbitrary commit can distort the change scope. If the working tree has uncommitted changes, record staged, unstaged, and untracked files separately.

### 3.1. Classifying change types

| Change type | Impact to consider |
|---|---|
| Internal logic | Callers, callees, conditional branches, and business behavior |
| Public API | All consumers, validation, serialization, and compatibility |
| Database schema | Repositories, queries, migrations, transactions, and legacy data |
| Event/message | Producers, consumers, schema registry, retries, and ordering |
| Dependency version | API/behavior changes, transitive dependencies, and runtime |
| Configuration | Every component using the related key, profile, flag, or default |
| Security/permission | Endpoints, roles, policies, tokens, tenants, and access flows |
| Build/test tooling | Modules, plugins, test discovery, forks, and pipelines |
| UI component | Pages, state, navigation, accessibility, and backing APIs |

One commit can belong to multiple categories. For example, upgrading an authentication library simultaneously changes APIs, token validation, and the dependency graph; it must be evaluated across all three dimensions.

## 4. Modeling dependencies with graphs

A dependency graph represents nodes and the relationships between them. Nodes can be:
- Modules, packages, classes, or services.
- API endpoints, event types, or message schemas.
- Database tables, views, migrations, or caches.
- Feature flags, config keys, or permissions.
- Test suites, fixtures, or test datasets.
- External services or infrastructure.

An edge represents a meaningful relationship, such as A calls B, service A publishes event E, consumer C reads E, or test T verifies API A.

### 4.1. Distinguishing forward and reverse dependencies

Suppose Checkout service calls Pricing, Pricing reads Product Catalog, and Checkout writes to Order Database.

```mermaid
flowchart LR
    UI[Checkout UI] --> API[Checkout API]
    API --> CH[Checkout Service]
    CH --> PR[Pricing Service]
    PR --> CAT[Product Catalog]
    CH --> DB[(Order Database)]
    CH --> EVT[OrderCreated Event]
    EVT --> INV[Inventory Consumer]
    EVT --> MAIL[Notification Consumer]
```

If Pricing changes:
- Forward dependencies from Pricing to Product Catalog show what Pricing needs to operate.
- Reverse dependencies from Pricing to Checkout Service and other consumers show who may be affected when Pricing changes its contract or behavior.

When a node is modified, the candidate area typically expands along **reverse dependencies** to find consumers. However, not every consumer needs every test run. Examine whether the change breaks a contract or only alters internal implementation.

If modifying the Checkout consumer, it is not necessarily required to run all Product Catalog tests. Still, you must check the Pricing contract Checkout relies on and related integration flows.

### 4.2. Not every edge carries the same risk

Record relationship types and dependency levels:
- Compile-time dependency: code needs another type or module to build.
- Runtime dependency: a component calls a service, database, or library at runtime.
- Data dependency: shared read/write on tables, views, files, or caches.
- Contract dependency: shared adherence to an API, event, or schema.
- Configuration dependency: shared profiles, keys, flags, or secret references.
- Operational dependency: shared runners, images, networks, queues, or deployment units.
- Test dependency: tests sharing fixtures, resources, or execution order with other tests.

A purely build-time edge may carry less runtime risk than an edge sharing a schema or contract. Conversely, a change in a build plugin can affect all test discovery even without touching business code.

## 5. Tracing the blast radius

Blast radius is the scope of components and behaviors potentially impacted by a change. It can be identified in layers:
1. Directly modified nodes.
2. Direct callers/consumers.
3. Transitive dependencies with related data paths or contracts.
4. End-to-end business flows passing through those nodes.
5. Shared systems such as authentication, configuration, databases, or event platforms.

Do not expand the graph infinitely. Keep only paths with real relationships to the changed behavior. For instance, a shared class may be imported by dozens of modules, but if only comments or private implementation changed without altering observable behavior, you do not need to treat every module as high risk.

### 5.1. Evaluating edge impact severity

For each dependency, ask:
- Does the consumer call the changed method/endpoint/contract?
- Does the consumer rely on changed side effects, ordering, or timing?
- Are data, transactions, or caches shared?
- Is the same message/schema parsed or serialized?
- Are the same config/feature flags used?
- Do they run in the same process or share a resource pool?
- Can bugs emerge only under concurrency or specific data?

If the answer cannot be determined, mark the dependency as unknown. Do not automatically assume an unknown dependency is unaffected.

### 5.2. Separating implementation changes from contract changes

| Change | Can consumers be affected? | Verification direction |
|---|---|---|
| Refactor private method, behavior unchanged | Generally lower | Unit tests and direct component tests |
| Change algorithm while preserving output contract | Can affect edge cases/performance | Boundary, property, and consumer tests |
| Change API field or data type | High | Contract, serialization, and consumer integration |
| Change event ordering/delivery | High | Producer/consumer, retry, and idempotency |
| Change schema or constraints | High | Migration, repository, and legacy data |
| Change config defaults | Depends on consumers using the key | Config resolution and profile tests |
| Change permission/auth policy | Broad | Role matrix, endpoints, and negative tests |

These are evaluation guidelines, not absolute rules. A private refactor can still cause regressions if it changes transaction boundaries, exceptions, timing, or side effects.

## 6. Mapping impacted components to tests

Once candidate components are identified, you need to know which tests actually verify their behavior.

Build a mapping matrix:
- Test ID or test class.
- Tested component/API/schema.
- Test type: unit, component, contract, integration, end-to-end.
- Data and config conditions.
- Real dependencies, mocks, or stubs.
- Reason for selecting the test.
- Last executed time and current status.
- Mapping confidence.

Example:

| Impacted component | Candidate test | Goal |
|---|---|---|
| Pricing calculation | PricingServiceTest | Formulas, boundaries, and rounding |
| Checkout consumer | CheckoutPricingContractTest | Checkout understands the new response |
| Order persistence | OrderRepositoryIT | Transactions and persisted data |
| OrderCreated event | OrderEventContractTest | Schema and compatibility |
| Inventory consumer | InventoryEventIT | Event handling, retries, and idempotency |
| Checkout flow | CheckoutJourneyE2E | Critical business flow |

One test can cover multiple nodes; one node can be tested across multiple layers. Do not count the number of tests as the sole coverage metric. What matters is having suitable tests to catch the type of regression under consideration.

### 6.1. Using coverage to find candidate tests

Coverage data can show which tests executed modified methods/classes/files. Test impact analysis can use coverage mapping to re-run tests whose execution paths pass through that code.

However, coverage has limitations:
- Old coverage may not represent new code or new configurations.
- A test passing through a method does not mean it asserts the changed behavior properly.
- Reflection, dependency injection, generated code, and dynamic dispatch can make mappings incomplete.
- Async callbacks or out-of-process consumers may fall outside the original test's coverage.
- Contract/schema/data dependencies may not appear in line coverage.
- Tests covering only happy paths can miss boundary and failure paths.

Use coverage to generate a candidate list, then inspect the assertions, data, and dependencies the tests actually verify.

### 6.2. Combining static and dynamic impact analysis

| Analysis source | Information provided | Blind spots |
|---|---|---|
| Static dependency graph | Imports, calls, module and type references | Reflection, runtime routing, and data flows |
| Build graph | Module/task dependencies for compile/package/test | Undeclared runtime dependencies |
| Code coverage | Which files/methods a test executed | Assertions and contracts are not proven |
| Runtime trace | Actual service calls, requests, and events | Only reflects executed scenarios |
| Contract registry | Producers/consumers and schemas | Unregistered consumers or outdated registry |
| Ownership/config map | Teams, configs, and shared resources | Actual relationships may differ from docs |
| Test metadata | Tags, suites, components, and test types | Tags may be stale or overly broad |

Combining multiple sources reduces blind spots. When sources conflict, choose the broader scope until the mapping is verified.

## 7. Selecting tests by risk type

Not all tests have the same ability to detect every kind of bug.

| Risk | Suitable tests |
|---|---|
| Wrong condition or algorithm | Unit tests, property-based tests, boundary tests |
| Wrong collaboration within a component | Component tests with required real dependencies |
| Incompatible API/schema | Contract tests, serialization/deserialization tests |
| Wrong transaction or persistence | Repository/database integration tests |
| Lost, duplicate, or out-of-order events | Producer/consumer integration tests |
| Wrong config/profile | Configuration tests and deployment smoke tests |
| Cross-service business flow | Selective end-to-end tests |
| Permission or security policy | Positive/negative authorization tests |
| Race condition or shared state | Controlled concurrency/stress tests |
| Impacted build or test discovery | Build validation and test selection smoke tests |

A passing unit test does not replace a contract test when a public schema changes. End-to-end tests also do not replace unit tests for boundary conditions because it is hard to tell precisely which branch was exercised.

## 8. Prioritizing by risk level

When the candidate test list is large, prioritize across multiple dimensions rather than picking only tests closest to the code.

Dimensions to consider:
- **Business impact:** could a bug corrupt money, access permissions, data, or critical transactions?
- **Dependency reach:** how many consumers or critical flows depend on it?
- **Degree of contract change:** did public APIs, events, schemas, or configs change?
- **Detectability by existing tests:** are mappings and assertions reliable?
- **Bug history:** has the component/test had prior regressions or flaky failures?
- **Change complexity:** large refactors, dependency upgrades, or migrations increase uncertainty.
- **Recoverability:** could a bug cause data loss or hard-to-reverse side effects?

Low/medium/high tiers can support decisions. Do not treat numeric scores as exact bug probabilities without sufficient historical data.

### 8.1. Illustrative priority matrix

| Impact | Dependency reach | Priority |
|---|---|---|
| High | Broad or shared contract | Run contract, integration, and critical flow tests; consider full suite |
| High | Narrow | Run direct, boundary, and related integration tests |
| Low | Broad | Verify contract/compatibility and smoke tests of primary consumers |
| Low | Narrow | Direct tests and appropriate local regression |

Business impact can be high even with a single consumer, such as payment authorization. Conversely, broad dependency reach does not automatically give every test equal priority; distinguish critical components from lightly used consumers.

### 8.2. Controlled scoring example

Teams can use a 1–3 scale per dimension:
- Impact severity: 1 low, 2 medium, 3 high.
- Dependency reach: 1 local, 2 multiple components, 3 multiple services/contracts.
- Change uncertainty: 1 clear and small, 2 some assumptions, 3 large or missing mapping.
- Failure history: 1 rare, 2 prior bugs, 3 recurring regressions.

Total scores help order reviews, but should not be used as a rigid threshold to drop tests automatically. For instance, permission changes or data migrations may mandate certain tests even if the total score is low. Mandatory rules by change type must be defined separately.

## 9. Building layers of regression scope

A useful model divides tests into layers so CI provides staged feedback.

```mermaid
flowchart TD
    CH[Change detected] --> A[Direct tests]
    A --> B[Impacted component and contract tests]
    B --> C[Critical journey and integration smoke]
    C --> D[Broader regression suite]
    D --> E[Full suite or release validation]
```

### 9.1. Direct tests

Includes tests for the modified method, class, component, or config. This layer usually runs fast and provides initial feedback.

Do not stop here if the change has callers, consumers, or shared contracts.

### 9.2. Impacted component and contract tests

Includes tests of impacted components per the dependency graph, producer/consumer tests, and contract tests. This is an essential layer for catching bugs propagating across module/service boundaries.

### 9.3. Critical journey and integration smoke

Select the most important business flows traversing the related components. For example, a Pricing change must check at least cart creation, total calculation, and order placement if those flows rely on pricing.

### 9.4. Broader regression and full suite

Expand when:
- The dependency graph has many links or is incomplete.
- Public APIs, schemas, auth, or shared libraries change.
- Migrations or broad data changes exist.
- Test impact mapping has low confidence.
- Historical bugs show broad impact areas.
- Release is imminent or the change carries high risk.

The full suite is a broad verification layer, not necessarily required for every commit. Any decision to skip it must have a clear rationale and accountable owner.

## 10. Example: Pricing Service contract change

Suppose Pricing Service changes its response field `totalAmount` from an integer to a fixed-scale decimal. This is a contract change and can impact multiple consumers.

```mermaid
flowchart TD
    P[Pricing Service response] --> C[Checkout Service]
    P --> Q[Quote API]
    P --> I[Invoice Service]
    C --> O[Order Service]
    I --> R[Reporting]
    Q --> UI[Web UI]
```

Regression scope to consider:
1. Pricing unit tests: rounding, scale, currency, and boundaries.
2. Pricing serialization tests: JSON representation and backward compatibility.
3. Contract tests for Checkout, Quote API, and Invoice.
4. Integration tests for Checkout -> Order and Invoice -> Reporting if price mapping is used.
5. UI/API smoke tests for screens or endpoints displaying totals.
6. Legacy data tests if invoices or reports read records stored in the prior format.

If the change is purely implementation while the response contract remains unchanged, consumer tests can be narrowed after confirming serialization and semantic outputs are identical. If consumers parse numbers as integers or re-round them, expand to include those consumers.

## 11. Example: database schema change

Suppose changing the `customer.status` column from a free-form string to a constrained enum. Impact extends beyond the migration:
- Repository queries and mappings.
- API validation and serialization.
- Batch jobs or reports reading legacy values.
- Consumers updating statuses.
- Fixtures, seeds, and test data.
- Rollbacks or staggered service version deployments.

Select tests:
- Migration tests with the corresponding database engine.
- Tests reading both legacy data and new data.
- Repository integration tests for every affected query.
- API/contract tests for status values.
- Consumer tests for update flows.
- Upgrade/rollback tests if deployment must support multiple coexisting versions.

If the migration is not backward-compatible, running tests with the old service version against the new schema may be a mandatory requirement of the deployment strategy. Regression scope must reflect actual deployment order.

## 12. Handling asynchronous and event-driven dependencies

Dependencies via events are often invisible in synchronous call graphs. One service publishes an event and consumers process it later; the producer may pass while the consumer fails.

When changing events or messages:
- Locate producers, consumers, and schemas/versions.
- Identify delivery semantics: at-most-once, at-least-once, or business-level exactly-once.
- Verify ordering, duplicates, retries, and dead-letter handling.
- Verify backward/forward schema compatibility.
- Verify idempotency and state when consumers reprocess.
- Check whether data is updated before or after publishing.
- Check consumer lag and how tests wait for event completion.

Candidate tests should include producer contracts, consumer contracts, serialization tests, broker integration tests, and idempotency checks. End-to-end tests only verify overall flows; they may not pinpoint which consumer dropped or misprocessed a message.

## 13. Handling shared dependencies and shared components

Shared libraries, authentication services, logging, configuration clients, database migration frameworks, or test fixtures can impact many modules.

When changing a shared component:
1. Identify the versions used by each consumer.
2. List direct and transitive consumers.
3. Inspect public APIs, default behaviors, and exception contracts.
4. Check compatibility between the new version and un-upgraded consumers.
5. Run tests of the shared component and representative consumers.
6. Expand to consumers with high criticality or distinct usage patterns.
7. Confirm dependency/build graphs are up to date.

Running every single consumer is not strictly necessary if representatives can be chosen based on distinct usage patterns. However, there must be evidence that grouped consumers actually exercise the same behavior; otherwise, select broader tests.

## 14. Putting regression scope into CI/CD

A pipeline can organize stages:
 
| Stage | Content | Goal |
|---|---|---|
| Pre-merge fast | Direct unit and static checks | Fast feedback for small changes |
| Impacted regression | Tests by dependency and coverage mapping | Verify impacted areas |
| Integration smoke | Contracts and critical journeys | Verify component/service boundaries |
| Post-merge broader | Broader regression | Catch interactions outside initial selection |
| Release validation | Full or risk-based release suite | Verify release build |

Stages can run in parallel if tests are independent and data is isolated. Ensure selected tests are not skipped due to misconfigured filters or altered test discovery.

### 14.1. Attaching metadata to tests

Tags can be applied by component, layer, and criticality. JUnit example:
 
```java
@Tag("component:pricing")
@Tag("layer:unit")
@Tag("criticality:high")
class PricingCalculatorTest {
    // tests
}
```

Tags must follow consistent conventions and be maintained alongside code. Avoid overloading a single tag with too many meanings. Metadata can be stored in a separate manifest if the framework lacks suitable tag support.

### 14.2. Do not let CI filters silently drop tests

After selecting tests by impact:
- Log the list of selected tests and reasons.
- Log discovered tests, excluded tests, and applied filters.
- Fail if selection is empty outside explicitly allowed cases.
- Save the impact analyzer version and mapping data.
- Track disabled, quarantined, or skipped tests.
- Check whether total selected test count is anomalous compared to history.
- Maintain an expansion fallback if mappings or coverage are unavailable.

A green pipeline that ran zero tests is not proof of successful regression testing.

## 15. When must regression scope expand?

Start with the smallest test set that protects the changed behavior. Then expand whenever any of these conditions occur:
- The change touches shared APIs, schemas, events, or libraries.
- Unmapped consumers exist.
- Test coverage is insufficient or coverage data is stale.
- Dynamic dependencies, reflection, or configuration make the graph incomplete.
- Concurrency, transactions, or timing changes.
- History shows defects leaking to other modules.
- Direct/impacted tests pass but integration smoke fails.
- Security, permission, or hard-to-recover data changes occur.
- Release policy requires full validation.

When expanding, record the trigger condition. This helps the team understand why one commit runs more tests than another.

## 16. Evaluating regression scope quality

Measure effectiveness using multiple metrics:
- Regression escape: defects slipping past the selected test scope.
- Impacted test recall: proportion of genuinely impacted critical tests that were selected.
- Selection precision: proportion of selected tests reasonably related to the change.
- Runtime: feedback latency per stage.
- Failure diagnosis time: time to locate the relevant test/component.
- Flaky rate and retry rate of tests in the scope.
- Mapping freshness: how up to date dependency/coverage metadata is.
- Skipped/disabled rate: critical tests bypassed.

Precision and recall involve trade-offs. Selecting too broadly slows CI; selecting too narrowly increases defect escapes. Do not optimize execution time by cutting tests without tracking quality impact.

### 16.1. Reviewing missed tests

After a production defect or CI escape:
1. Locate the actual component and dependency that caused the bug.
2. Check whether the selected regression scope contained that node.
3. Determine whether mapping was missing or the selection rule was wrong.
4. Add tests or update the dependency graph.
5. Add mandatory rules for similar change types.
6. Re-measure runtime and coverage of the updated regression scope.

A defect escape is data for improving impact analysis, not merely a reason to add an isolated test.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Running only tests of modified files | Misses consumers and contracts | Trace reverse dependencies |
| Running all repository tests on every commit | Slow CI and noisy signals | Layer regression by risk |
| Relying solely on line coverage | Misses schemas, events, and weak assertions | Combine contracts, runtime, and data mapping |
| Treating all dependencies as equal risk | Poor test prioritization | Record edge types and criticality |
| Ignoring asynchronous dependencies | Producer passes while consumer fails | Map event producers/consumers |
| Using stale mappings | Selects tests from outdated graphs | Version and check freshness |
| Not saving selected test lists | Cannot audit selection | Store test selection manifests |
| No fallback when impact analysis fails | False green pipelines or missing tests | Expand suite when mapping is unreliable |
| Skipping flaky/quarantined tests without replacements | Loss of critical coverage | Track status and replacement tests |
| Ignoring migration/rollback | Failures during multi-version deployments | Test compatibility per rollout plan |

## 18. Practical workflow for selecting regression scope

Follow this workflow for each change affecting tests:
 
1. **Inspect the change.** Identify source, APIs, schemas, configs, dependencies, and expected behavior.
2. **Classify risk.** Evaluate impact severity, dependency reach, uncertainty, and bug history.
3. **List changed nodes.** Add modified components, contracts, data, and configs to the list.
4. **Expand dependencies.** Find callers/consumers, data flows, event consumers, and shared resources.
5. **Map tests.** Use metadata, coverage, contract registries, and test ownership.
6. **Select direct tests.** Cover directly modified code and behaviors.
7. **Select impacted tests.** Cover affected consumers, contracts, schemas, and integrations.
8. **Add critical journeys.** Select key business flows passing through the changed area.
9. **Check expansion conditions.** If mappings are missing or risk is high, add broader/full regression.
10. **Record selection manifest.** Save selected tests, reasons, excluded tests, and assumptions.
11. **Execute and evaluate.** Check discovery, skipped, flaky, and per-stage outcomes.
12. **Update mappings.** After defect escapes or dependency changes, update rules and metadata.

## 19. Sample manifest for regression scope

A manifest lets reviewers see where the test set came from and reproduce the selection:
 
```yaml
change:
  id: PR-4821
  base_revision: 91ab234
  head_revision: 7cd8910
  categories:
    - api-contract
    - business-logic

impact:
  direct_components:
    - pricing-service
  affected_consumers:
    - checkout-service
    - invoice-service
  affected_contracts:
    - pricing-response-v2
  uncertainty: medium

selection:
  direct_tests:
    - PricingCalculatorTest
    - PricingSerializationTest
  impacted_tests:
    - CheckoutPricingContractTest
    - InvoicePricingContractTest
  critical_journeys:
    - CheckoutJourneyE2E
  broader_suite_required: false

evidence:
  dependency_map_version: "2026-12-01"
  coverage_snapshot: "coverage-build-4821"
  selection_rule_version: "3"
```

This structure is illustrative. Real values must come from actual pull request analysis and current tooling. If no dependency map or coverage snapshot exists, explicitly record `missing` and increase test scope per policy; never fabricate placeholder versions.

## 20. Checklist before finalizing regression scope

**Change scope**
- [ ] Base/head revisions and changed files identified.
- [ ] Staged, unstaged, and untracked changes checked.
- [ ] Logic, API, schema, event, config, and dependency changes classified.
- [ ] Potentially affected behaviors and contracts identified.

**Dependencies and impact**
- [ ] Direct and transitive consumers/callers located.
- [ ] Runtime, data, contract, and config dependencies reviewed.
- [ ] Producers/consumers checked if async events exist.
- [ ] Criticality and blast radius assessed.
- [ ] Unknown dependencies marked and handled via fallback.

**Test selection**
- [ ] Direct tests exist for changed behavior.
- [ ] Necessary consumer/contract/schema tests included.
- [ ] Integration or critical journeys included for key flows.
- [ ] Boundaries, negative paths, and failure paths reviewed.
- [ ] Tags/filters verified not to drop tests.
- [ ] Reasons documented for selected and excluded tests.

**CI and evidence**
- [ ] Selection manifest and rule/mapping versions exist.
- [ ] Pipeline logs selected tests and discovered test count.
- [ ] Fallback exists when mappings are unavailable or unreliable.
- [ ] Skipped, disabled, quarantined, and flaky tests tracked.
- [ ] Per-stage results and runtimes saved.
- [ ] Defect escapes used to update dependency maps and test selection.

Selecting regression scope by impact and dependencies focuses testing on behaviors likely affected by a change. Start from the diff, expand through consumers and contracts, map to tests with appropriate assertions, and prioritize by business criticality, blast radius, and uncertainty. Store selection manifests and stage outcomes so decisions can be reviewed, reproduced, and improved after every defect escape.