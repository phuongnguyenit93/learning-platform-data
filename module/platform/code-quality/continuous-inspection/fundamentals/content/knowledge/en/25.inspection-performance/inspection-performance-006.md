# Inspecting Multiple Modules Without Missing Cross-Module Dependencies

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and coverage, duplication, and complexity metrics. For multi-module repositories, optimizing inspection time often starts by checking only the affected parts. However, a change in one module can break another module that depends on it. If a pipeline checks only the directory with direct edits, the team risks missing compilation failures, contract breaks, or integration issues downstream.

To select selectively and safely, you must understand at least two relationship directions. The **dependency closure** consists of modules that the changed module needs in order to build and test. The **reverse dependency closure** consists of modules that depend on the changed module and could be impacted. These two sets serve different purposes: dependency closure supplies inputs for building; reverse dependency closure identifies consumers needing re-verification.

Beyond dependencies declared in Gradle or Maven, repositories carry cross-module coupling via APIs, schemas, events, configurations, generated clients, database migrations, and runtime contracts. These relationships may not appear completely in the build graph. Therefore, an inspection strategy must combine the dependency graph, file-impact rules, tiered testing, and a fallback mechanism when scope cannot be determined.

This lesson covers how to build a dependency map, determine affected modules, select appropriate tests and scans, optimize Gradle/Maven and CI, aggregate reports, and retain necessary cross-module checks without trading reliability for speed.

## 1. Why Inspecting Each Module Independently Is Not Enough

A multi-module repository is often organized by domain, layer, service, or deployment unit. For example:

- **shared-contracts** defines DTOs, events, and API schemas.
- **payment-domain** holds payment business rules.
- **payment-application** orchestrates use cases and depends on domain.
- **checkout-api** invokes payment application.
- **reporting-worker** consumes payment events.
- **integration-tests** verifies flows spanning multiple modules.

If tests run only in the directory with edits, a contract change can render **checkout-api** or **reporting-worker** incompatible while the pipeline stays green. Failures might only surface when compiling consumers, deserializing events, or running contract tests.

### 1.1. Direct and Indirect Dependencies

Suppose:

~~~text
shared-contracts
      |
      v
payment-domain
      |
      v
payment-application
      |
      +----------> checkout-api
      |
      +----------> reporting-worker
~~~

If **payment-domain** changes:
- **payment-domain** must be built and tested.
- **payment-application** is a direct downstream consumer.
- **checkout-api** and **reporting-worker** may be indirectly affected.
- Integration tests covering checkout or event processing flows may need to run.

Testing **payment-domain** alone is insufficient to prove consumers remain compatible.

### 1.2. Directed Dependency Graph

Build relationships can be modeled as a directed graph. If A depends on B, we say the build edge goes from A to B under the convention "A needs B." When B changes, modules with a dependency path reaching B are consumers that may be affected.

Document the edge-direction convention explicitly in docs and tooling. Some diagrams draw arrows from dependency to consumer; others draw from consumer to dependency. Without consistency, affected-module selection algorithms can invert direction.

### 1.3. Checking the Changed Module Is Only Part of the Scope

A change may require:
- Building dependencies to obtain input classes or artifacts.
- Testing the changed module.
- Building and testing impacted consumers.
- Running contract or integration tests at module boundaries.
- Running quality analysis across the whole project or appropriate scope.
- Running the full suite when impact cannot be safely determined.

Thus, "run only the changed module" is a conditional optimization, not a default rule for all changes.

## 2. Distinguishing Types of Cross-Module Relationships

Build tools usually know part of the relationships. To scope inspection, recognize the different dependency types.

| Dependency Type | Example | Likely Present in Build Graph? | Appropriate Checks |
|---|---|---|---|
| Compile/build dependency | Module A uses classes from B | Usually yes | Compile and consumer unit tests |
| Runtime dependency | Service A calls service B | May be declared only | Contract, integration, or smoke tests |
| API/schema contract | DTOs, OpenAPI, protobuf, GraphQL schemas | May have generation tasks, not always | Compatibility and consumer tests |
| Event/message contract | Event producer and consumer share schema | Usually incomplete | Schema compatibility and consumer contracts |
| Database/schema dependency | Migration alters tables shared by services | May be absent from build graph | Migration validation and integration tests |
| Shared configuration | Feature flags, policies, YAML configs | Usually no | Config validation and affected service tests |
| Generated code | Client generated from schema | May have task dependencies | Regeneration, diff check, and consumer compile |
| Build logic/plugins | Convention plugins or version catalogs | Can affect every module | Broad or repository-wide build/verification |
| Deployment/runtime topology | Multiple services coordinate at deploy time | Rarely sufficient in build graph | End-to-end or environment tests |

### 2.1. Build Dependencies Do Not Cover All Runtime Dependencies

Two services can communicate over HTTP without importing a shared library. The repository's build graph may not show that an API change in service B affects service A.

Conversely, a module may depend on a shared library at compile time yet not deploy alongside a service. Distinguish technical compile dependencies from operational relationships.

### 2.2. Contract Dependencies Must Be Declared Explicitly

For OpenAPI, protobuf, event schemas, or database schemas, maintain relationships among:
- Contract definition location.
- Client or model generation location.
- Producers.
- Consumers.
- Schema versions.
- Compatibility checks.

If a contract changes, the pipeline must locate both direct consumers and indirect consumers managed via registries or manifests.

### 2.3. Unknown Dependencies Must Lead to Broader Scope

If the pipeline cannot determine the relationships of a file or module, do not assume it affects no other modules. You can:
- Run all related checks.
- Consult owner lists or dependency manifests.
- Require updating the dependency map.
- Fall back to full verification for that PR.

Unable to determine scope is a state to handle, never proof of "no impact."

## 3. Dependency Closure and Reverse Dependency Closure

To select modules safely, separate two graph queries.

### 3.1. Dependency Closure: What a Module Needs to Build

If module A depends on B and C, A's dependency closure includes A, B, and C (along with required transitive dependencies).

This set is typically needed to:
- Compile module A.
- Resolve the classpath.
- Run unit tests needing artifacts from dependencies.
- Generate reports or package A.

Build tools usually construct dependency prerequisites automatically when a module's task is invoked. Still, verify the actual task graph, especially with generated sources, composite builds, or custom tasks.

### 3.2. Reverse Dependency Closure: Consumers Needing Re-Verification

If B changes, the reverse dependency closure comprises modules that directly or transitively depend on B.

This set helps find:
- Consumers needing recompilation.
- Tests potentially impacted by API changes.
- Contract tests.
- Integration tests.
- Modules building downstream artifacts.

Not every consumer needs its full test suite run. Verification depth can vary by change type, yet you must prove consumers were checked at an appropriate level.

### 3.3. Example of the Two Different Sets

~~~text
       foundation
        /     \
       v       v
    catalog  identity
       |       |
       v       v
    checkout  admin-api
        \     /
         v   v
       order-service
~~~

If **checkout** changes:
- Dependency closure may include **catalog** and **foundation**.
- Reverse dependency closure may include **order-service**.
- **identity** or **admin-api** may be unaffected if no dependency path exists.
- Contract or integration tests may broaden the scope further.

If **foundation** changes:
- The dependency closure of **foundation** may be small.
- Reverse dependency closure may be very large since many modules consume it.
- Most or all of the repository may need to run.

### 3.4. Do Not Take Only Direct Consumers

If B changes, A depends on B, and C depends on A, then C can be indirectly affected. Algorithms must compute the reverse transitive closure, not just one direct edge.

Even so, execution scope still depends on change type. An internal edit leaving APIs intact may require lighter consumer compilation/testing than a public contract change.

## 4. Determining Affected Modules from Git Changes

The first step in incremental inspection is extracting the changed file list between the PR revision and an appropriate base revision.

### 4.1. Use Merge-Base as the Comparison Anchor

For PRs, comparing against the merge-base of the source and target branches accurately reflects changes introduced by the source branch since divergence.

Git command example:

~~~bash
git fetch origin main
BASE=$(git merge-base HEAD origin/main)
git diff --name-status "$BASE"...HEAD
~~~

This example assumes a POSIX-style shell. In real CI, ensure sufficient history and the exact target branch are fetched. With shallow checkouts, merge-base may not be available.

Never rely solely on branch names as proof. Branches can be updated, renamed, or checked out in different states; commit SHAs are precise identifiers.

### 4.2. Handle Renames and Deletions

The change list must capture:
- New files.
- Modified files.
- Deleted files.
- Renamed or moved files.
- Mode or symlink changes if build-relevant.
- Submodule pointer changes.

If you collect only new filenames after a diff, a file deleted from module A may fail to trigger affected-module selection. Read diff status and retain both old and new paths when handling renames.

### 4.3. Map Files to Modules

Establish clear mapping rules:
- Module source paths.
- Test paths.
- Build files and convention plugins.
- Generated sources.
- APIs/schemas.
- Shared configs.
- Root-level files.
- Files outside modules that affect multiple modules.

You can maintain a module manifest:

~~~yaml
modules:
  payment-domain:
    paths:
      - "payment-domain/src/**"
    build_file: "payment-domain/build.gradle.kts"
    depends_on:
      - "shared-contracts"
    consumers:
      - "payment-application"
  payment-application:
    paths:
      - "payment-application/src/**"
    build_file: "payment-application/build.gradle.kts"
    depends_on:
      - "payment-domain"
      - "shared-contracts"
    consumers:
      - "checkout-api"
      - "reporting-worker"
~~~

This is a conceptual example. Generate manifests from the build graph whenever possible, then supplement with runtime/contract links not expressed by the build tool.

### 4.4. Root-Level Files Can Affect the Entire Repository

Changes to the following typically require expanding scope:
- `settings.gradle` or `settings.gradle.kts`.
- Root `build.gradle` or `build.gradle.kts`.
- Parent or aggregator `pom.xml`.
- Version catalogs.
- Maven parent/plugin management.
- Gradle convention plugins, `buildSrc`, or included builds.
- Wrapper and toolchain configs.
- CI workflows or reusable pipelines.
- Scanner configs, quality profile mappings, or source exclusions.
- Lockfiles, dependency constraints, or repository configurations.

Never map these files to a single arbitrary module. They can alter how every module is built or analyzed.

## 5. Inspection Scope Selection Algorithm

A practical workflow can follow these steps:

1. Obtain base SHA and head SHA.
2. List changed files, including renames/deletions.
3. Map files to modules and dependency types.
4. Identify directly changed modules.
5. Compute dependency closure needed to build.
6. Compute reverse dependency closure needed to check consumers.
7. Add related contract, integration, and configuration checks.
8. Expand scope according to change type.
9. If the graph or mapping is untrustworthy, run full verification.
10. Record selected modules and rationale.

~~~mermaid
flowchart TD
    A["PR head SHA and base SHA"] --> B["Get list of changed files"]
    B --> C["Map files to modules / contracts / build logic"]
    C --> D{"Mapping and graph complete?"}
    D -->|No| Z["Full verification"]
    D -->|Yes| E["Identify changed modules"]
    E --> F["Compute dependency closure"]
    E --> G["Compute reverse dependency closure"]
    F --> H["Build prerequisites"]
    G --> I["Select consumer tests"]
    H --> J["Add contract and integration checks"]
    I --> J
    J --> K["Run module inspection"]
    K --> L["Aggregate reports and Quality Gate"]
    L --> M["Publish scope and evidence"]
~~~

### 5.1. Selecting by Change Type

Not every change inside a module carries the same impact.

| Change Type | Suggested Scope |
|---|---|
| Private implementation edit, no contract change | Changed module and its tests; consumer compile per risk |
| Public API or shared type change | Changed module, reverse consumers, and contract tests |
| Schema/event/protobuf/OpenAPI change | Producer, generated clients, consumers, and compatibility tests |
| Database migration change | Migration module, services using the schema, and relevant integration tests |
| Shared library change | Reverse transitive consumers; potentially expand to full suite |
| Build logic, plugin, or toolchain change | All modules governed by that build configuration |
| Root scanner config or quality profile mapping change | Corresponding analysis scope, usually whole project |
| CI workflow or required checks change | Test pipeline across all affected jobs/branches/events |

### 5.2. Implementation Changes Can Still Impact Consumers

A private edit can alter runtime behavior without changing an API. For instance, a tax module keeps its method signature yet changes rounding behavior. Consumers still compile cleanly, yet business outcomes shift.

Therefore, scaling back consumer testing must consider contract semantics and risk, not merely whether an API signature changed.

### 5.3. Expand Scope When the Graph Changes

If a PR modifies dependency declarations, version constraints, or module manifests, the very graph used for test selection has changed. In such cases, run a broader scope or validate the new graph independently before trusting selection results.

## 6. Tiered Cross-Module Verification

A solid strategy neither runs all tests on every PR nor runs only unit tests inside the edited module.

Tiers can be structured as:

| Tier | Scope | Goal |
|---|---|---|
| Module-local | Changed module | Compile, unit tests, lint, static analysis |
| Dependency build | Dependency prerequisites | Ensure valid classpaths and input artifacts |
| Consumer validation | Reverse dependencies | Compile and test impacted consumers |
| Contract tests | Producer/consumer contracts | Check API, event, or schema compatibility |
| Integration tests | Related module groups | Verify coordinated flows |
| Full verification | Entire repository or project | Safety net when selective scope is insufficient |

### 6.1. Module-Local Checks

This is the fast-feedback tier:
- Module compilation.
- Unit tests.
- Static analysis of module source.
- Module coverage report.
- Applicable rule and quality gate checks.

Passing module-local checks only proves that module under executed conditions. It does not prove consumer compatibility.

### 6.2. Consumer Validation

For impacted consumers, you can run:
- Consumer compilation.
- Consumer module tests.
- Generated client checks.
- Serialization/deserialization checks.
- Contract tests.

Running the entire integration suite is unnecessary if a compile or contract check suffices for the change type; base the decision on risk and test coverage.

### 6.3. Contract Tests

Contract tests verify that producers and consumers share the same contract understanding. Examples:
- Required fields in REST responses.
- Event schema compatibility.
- Message versions.
- Enum values or error codes.
- Database view or stored procedure contracts.

Contract tests are especially valuable when modules deploy independently or communicate over a network unrepresented in the build graph.

### 6.4. Integration Tests

Integration tests verify multiple modules cooperating in a flow. Select suites along impacted paths, such as:
- Checkout calling payment.
- Payment emitting events.
- Reporting worker consuming events.
- Migration creating schemas read by services.

Suites need clear owners and module/contract mappings so CI can select them accurately.

### 6.5. Full Verification

Run the full suite when:
- Root build logic or toolchain changes.
- The dependency graph cannot be constructed.
- Changed files fall outside mappings.
- Shared contracts have undeclared consumers.
- The graph itself just changed.
- Modules were deleted/renamed and mappings are not yet updated.
- Scanners or test selection fail.
- Changes are high-risk or release policy requires it.

Full verification can run on special PRs, merge queues, nightly runs, or before releases.

## 7. Integrating with Gradle Multi-Project Builds

Gradle organizes multi-project builds via a project hierarchy and task graph. Project dependencies tell Gradle which tasks need outputs from other projects. However, the task graph does not automatically decide which downstream tests must run when a dependency changes.

### 7.1. Selecting Module Tasks

Example:

~~~bash
./gradlew :payment-domain:check
~~~

Gradle schedules prerequisite tasks required for the selected task per the dependency graph and build config. This builds the target module along with needed dependencies.

However, the command above does not automatically run tests for every module depending on **payment-domain**. If **checkout-api** consumes that module, include consumer tasks in the selection or use an affected-module selection mechanism.

### 7.2. Running Consumer Modules as Well

Example assuming **payment-application** and **checkout-api** are impacted consumers:

~~~bash
./gradlew :payment-domain:check \
  :payment-application:check \
  :checkout-api:check
~~~

Gradle can reuse task outputs and the dependency graph to avoid unnecessary work, yet task graph and cache behavior must be verified. The module list must come from reliable impact analysis, never arbitrarily hardcoded per workflow.

### 7.3. Distinguishing Prerequisites from Dependents

- **dependsOn** expresses that the current task needs another task to finish.
- Project dependencies express that one module needs outputs from another module.
- Running a consumer task may pull in compiling its dependencies.
- Running a dependency task does not automatically pull in testing its consumers.

Thus, if module B changes and A depends on B, running **:B:check** does not guarantee **:A:test** runs. Add A's tasks explicitly when A is a consumer needing verification.

### 7.4. Task Avoidance and the Task Graph

Gradle avoids redundant task execution via up-to-date checks, build caching, and task avoidance. This saves time yet does not replace impact analysis.

A task marked **UP-TO-DATE** or restored from cache can still hold valid results if inputs/outputs and cache keys are exact. A task omitted from the graph due to flawed selection yields no verification evidence at all.

Distinguish:
- Task selected and executed.
- Task selected and up-to-date.
- Task selected and restored from cache.
- Task not selected.
- Task skipped by condition.
- Task failed.

### 7.5. Convention Plugins and Build Logic

If **buildSrc**, included builds, or convention plugins change, many projects may be affected even if source paths are untouched. Such changes should trigger broader inspection, typically every project applying that plugin.

If build logic has its own dependency graph, compute impact from plugins to all projects applying them.

### 7.6. Parallel Execution

Gradle can run tasks in parallel when the task graph and config permit:

~~~bash
./gradlew --parallel --max-workers=4 :payment-domain:check :checkout-api:check
~~~

The worker count is illustrative. Measure runner resources, memory, test isolation, and contention. Do not enable parallel execution if tasks share undeclared mutable output files or concurrency-unsafe environments.

## 8. Integrating with Maven Multi-Module Builds

The Maven reactor orders module builds in a multi-module project based on their relationships.

### 8.1. Selecting Modules with `-pl`

Maven allows selecting reactor projects with **-pl** (projects list). Example:

~~~bash
mvn -pl payment-domain verify
~~~

This selects the specified module. If the module needs artifacts from other reactor projects, add **-am** to include required prerequisites in the build.

### 8.2. Adding Dependency Prerequisites with `-am`

~~~bash
mvn -pl payment-domain -am verify
~~~

**-am** (also make) instructs Maven to build reactor projects needed by the selected module, resolving upstream input dependencies.

### 8.3. Adding Downstream Consumers with `-amd`

~~~bash
mvn -pl payment-domain -amd verify
~~~

**-amd** (also make dependents) instructs Maven to include projects depending on the selected project in the reactor build. This is the crucial direction when modifying modules used by consumers.

When both dependency prerequisites and downstream dependents are needed, combine them:

~~~bash
mvn -pl payment-domain -am -amd verify
~~~

Verify the actual reactor project list and effective POMs, especially with undeclared dependencies, environment profiles, or modules outside the reactor. These flags reflect only relationships Maven's reactor knows about; they do not auto-detect runtime or schema dependencies.

### 8.4. Verifying Reactor Selection

Use Maven logs or project-listing flags to confirm:
- The target module is selected.
- Dependency prerequisites are included.
- Downstream consumers are included when required.
- Unrelated modules are properly excluded.
- Build order respects dependencies.

Never assume **-pl** combined with **-am** tests downstream consumers. **-am** targets upstream dependencies; use **-amd** or dedicated test selection to verify consumers.

### 8.5. Parent POMs and Plugin Management

Changes to a parent POM, dependency management, plugin management, or shared profiles can affect many modules. If the parent POM is the root configuration, run broader reactor verification. If a plugin config applies only to a subset of modules, that subset may be selected after verifying relationships.

## 9. Cross-Module Dependencies Outside the Build Graph

The build graph is not a complete map of the system. Also maintain contract and runtime relationships.

### 9.1. API Contracts

If a producer module changes a REST API:
- Identify the schema or OpenAPI artifact.
- Regenerate clients if applicable.
- Check consumer compilation.
- Run provider/consumer contract tests.
- Verify backward compatibility per versioning policy.

If edits are strictly documentation or descriptions with no contract impact, lighter validation can be used. Semantic diffs are required, not just path filters.

### 9.2. Event and Message Schemas

If a producer changes an event:
- Check schema compatibility.
- Identify subscribed consumers.
- Check enums, required fields, default values, and versioning.
- Run deserialization or contract tests.
- Verify consumers handle old and new events when backward compatibility is required.

Consumers may live in separate repositories; in that case, use a contract registry, consumer inventory, or cross-repository pipelines.

### 9.3. Database Schemas and Migrations

One migration can affect multiple services sharing a database. Inspection scope should include:
- Migration validation.
- Schema compatibility.
- Services reading/writing modified tables.
- Backward/forward compatibility during deployment.
- Integration tests or migration tests.

Never assume a migration affects only the module holding the migration file.

### 9.4. Shared Configuration

Changes to feature flags, YAML configs, routing rules, or authorization policies can affect multiple modules. Maintain a consumer list or mapping from config keys to services/modules.

If no mapping exists, global config changes should trigger broad validation.

### 9.5. Generated Code

Generated clients or models may be produced from schemas. Identify:
- Source of truth.
- Generator version.
- Code generation tasks.
- Modules consuming generated outputs.
- Diff checking and reproducibility verification.

When a schema changes, run generation and consumer validation. Do not check only whether the generated output folder changed.

## 10. Optimizing Duration While Preserving Coverage

The goal is cutting redundant work while running every relevant check. Multiple techniques can work together.

### 10.1. Affected-Module Selection

Compute impacted modules from Git diffs and the dependency graph. Selection needs:
- File-to-module mappings.
- Build dependency graph.
- Reverse dependency graph.
- Contract/runtime dependency metadata.
- Root-level change rules.
- Fallbacks when mappings are incomplete.

### 10.2. Build Cache and Dependency Cache

Caching cuts compile and dependency-resolution time. However:
- Cache keys must include all inputs affecting outputs.
- Never reuse reports from other revisions.
- Never skip mandatory tests merely because build outputs are cached.
- Ensure caches cannot be poisoned across branches or trust boundaries.
- Invalidate caches when toolchains or plugins change.

Caching speeds up execution; it does not decide which modules need checking.

### 10.3. Parallelism

Independent modules can run in parallel if:
- The dependency graph allows it.
- Tests do not contend for shared resources.
- Test environments are isolated.
- Report outputs do not overwrite each other.
- Runners have adequate CPU and memory.

Too many workers can slow tests down via contention or trigger flaky behavior. Measure duration and resources instead of picking worker counts arbitrarily.

### 10.4. Tiered Test Selection

Run fast checks first:
1. Compile and unit test changed modules.
2. Compile/test impacted consumers.
3. Contract tests.
4. Relevant integration tests.
5. Full suite per policy or schedule.

If an early tier fails, later tiers may stop to save time while still retaining reports needed for investigation per policy.

### 10.5. Scheduled and Pre-Release Full Suites

Incremental PR checks do not replace full regression suites. Maintain:
- Nightly full verification.
- Scheduled full scans.
- Full suites before release.
- Full suites after build logic or dependency graph changes.
- Periodic audits of affected-module selection accuracy.

Nightly full runs catch relationships missed by incremental pipelines. When they catch a bug skipped by PR selection, update the dependency map and selection rules.

## 11. Incremental Inspection and Its Limitations

Incremental inspection analyzes only part of the source or modules based on changes. It reduces duration yet affects metrics and issues.

### 11.1. Source Selection Differs from Test Selection

Test selection chooses which tests to run. Source selection chooses which code the scanner analyzes. These two sets can differ.

For example, changing module A:
- Tests may need to run for A and consumers B/C.
- Static analysis may need to analyze A and impacted modules.
- Project-level Quality Gates may require whole-project analysis to compute Overall metrics accurately.

Do not blindly reuse the exact same module list for tests and scanners.

### 11.2. Overall Metrics May Require Full Project Scope

Metrics such as overall duplication, issue inventory, or Overall coverage require full scope for accurate comparisons. If a scanner receives only a subset of modules, results may not match full analysis.

If a platform supports incremental analysis, read carefully which metrics update and which carry over from prior analyses. Never present partial metrics as project-wide metrics.

### 11.3. New Code and PR Analysis

PR analysis typically focuses on diffs and New Code, yet still needs accurate SCM history, target branch, and metadata. If checkouts lack history or baselines are wrong, New Code scope can be misidentified.

### 11.4. When Incremental Results Cannot Be Trusted

Switch to full analysis if:
- Impacted modules cannot be determined.
- Root configuration changed.
- Source scope changed.
- The dependency graph is incomplete.
- The scanner does not support partial scope.
- Complex renames/deletions occurred.
- Unmapped generated sources or contracts exist.
- Prior analysis lacks complete data.

## 12. Reporting and Quality Gates in Multi-Module Repositories

Multi-module reports must indicate which modules were checked and which were not.

### 12.1. Explicitly State Analysis Scope

Each report should record:
- Project and branch.
- Commit SHA.
- Selected modules.
- Excluded modules and rationale.
- Dependency graph/version.
- Source scope and exclusions.
- Test suites executed.
- Analysis ID.
- Scanner and analyzer versions.

### 12.2. Do Not Aggregate Partial Reports as Overall

If reports exist only for A and B in project A/B/C, do not report A/B metrics as Overall project metrics. Mark them Partial or report strictly at module scope.

### 12.3. Module-Level Gates vs. Project-Level Gates

You can define:
- Module-local gates: check conditions for individual modules.
- Consumer/contract gates: check cross-module compatibility.
- Project gates: aggregate conditions across project scope.
- PR gates: evaluate New Code of the change.

Name and describe gates clearly. A passing module gate does not replace a project gate if project policy requires aggregation.

### 12.4. Module Statuses

An aggregated report can use:
- Passed: module thoroughly checked and passed.
- Failed: valid data yet conditions unmet.
- Pending: job or analysis incomplete.
- Missing: mandatory module lacks results.
- Skipped: module not run due to condition.
- Not applicable: policy confirms check does not apply.
- Error: cannot evaluate due to tool/infrastructure error.

Never convert Missing or Skipped into Passed when generating a project summary.

## 13. End-to-End Example: Changing `shared-contracts`

A PR modifies the **refundReason** field in the **PaymentRefunded** event. The repository contains:
- **shared-contracts**: schema definition.
- **payment-service**: producer.
- **checkout-api**: consumer.
- **reporting-worker**: consumer.
- **analytics-pipeline**: consumer in another repository.

### 13.1. Modules to Identify

When the schema changes:
- Build and test **shared-contracts**.
- Regenerate clients/models if applicable.
- Build and test **payment-service**.
- Run contract tests for **checkout-api** and **reporting-worker**.
- Verify **analytics-pipeline** via consumer inventory or contract registry.
- Run integration tests for the event flow.
- If schema compatibility rules are violated, the Quality Gate must fail or require policy-defined approval.

### 13.2. Why Running Only the Schema Module Is Insufficient

The schema module may compile and pass unit tests while consumers fail to deserialize the new event. Consumers may rely on enum exhaustiveness, required fields, or differing validation logic.

Thus, producer-local success does not prove consumer compatibility.

### 13.3. What If External-Repo Consumers Cannot Run in the PR?

You can:
- Run consumer contract verification from a registry.
- Publish a schema candidate and trigger consumer verification.
- Require consumer-owner compatibility confirmation.
- Run schema compatibility checkers.
- Hold release/deploy gates until required consumer statuses return.

Never ignore external-repo consumers merely because they sit outside the current reactor.

## 14. Practical Examples with Gradle and Maven

### 14.1. Gradle: Building a Module and Its Consumers

Suppose **:shared-contracts** is used by **:payment-service** and **:checkout-api**.

~~~bash
./gradlew :shared-contracts:check \
  :payment-service:check \
  :checkout-api:check
~~~

Gradle computes task prerequisites for selected tasks. The consumer list must come from dependency/impact analysis. If runtime consumers cannot be inferred from Gradle project dependencies, add dedicated contract/integration checks.

Inspect the task graph before executing:

~~~bash
./gradlew :shared-contracts:check \
  :payment-service:check \
  :checkout-api:check \
  --dry-run
~~~

### 14.2. Maven: Building a Module, Dependencies, and Dependents

With Maven reactor:

~~~bash
mvn -pl shared-contracts -am -amd verify
~~~

- **-pl** selects the target module.
- **-am** adds projects that the module needs.
- **-amd** adds projects depending on the selected module.

Inspect reactor build order and logs to confirm needed consumers are present. Runtime consumers or external repositories still need dedicated mechanisms.

### 14.3. Affected-Module Selection Pseudocode

~~~python
changed_files = git_diff(base_sha, head_sha)

if touches_global_build_or_ci_config(changed_files):
    selected_modules = all_modules
else:
    changed_modules = map_files_to_modules(changed_files)
    if mapping_is_incomplete(changed_files):
        selected_modules = all_modules
    else:
        prerequisites = dependency_closure(changed_modules)
        consumers = reverse_transitive_closure(changed_modules)
        contract_checks = affected_contract_consumers(changed_files)
        selected_modules = (
            changed_modules
            | prerequisites
            | consumers
            | contract_checks
        )

run_required_checks(selected_modules)
publish_selection_manifest(selected_modules)
~~~

This is a conceptual algorithm. Real implementations must handle file renames/deletions, graph cycles, module aliases, dependency versions, path normalization, and dependencies outside the build graph.

## 15. Common Mistakes

1. **Running only modules with changed files:** misses downstream consumers.
2. **Using only Maven's `-am`:** adds dependency prerequisites yet not necessarily dependents.
3. **Checking only direct dependencies:** misses indirect consumers.
4. **Treating the build graph as the entire dependency graph:** misses API, event, schema, database, and runtime coupling.
5. **Using overly simplistic path filters:** overlooks shared configs and dependencies.
6. **Ignoring renames/deletions:** module mappings can break.
7. **Not falling back when mappings are incomplete:** pipeline can skip impacted modules.
8. **Substituting module-local pass for project gate:** over-broad conclusions from narrow scope.
9. **Aggregating partial reports as Overall:** metrics fail to represent the whole project.
10. **Using caches instead of test selection:** caches do not determine which tests must run.
11. **Running uncontrolled parallelism:** causes contention and flaky tests.
12. **Not checking external-repo consumers:** schema/API changes can break other systems.
13. **Failing to update dependency maps:** selection graphs go stale over time.
14. **Skipping periodic full suites:** blind spots in incremental strategies go undetected.
15. **Not publishing selected modules:** reviewers cannot tell which checks ran.

## 16. Multi-Module Inspection Design Checklist

Before rolling selective inspection into CI, check:

- [ ] Module list and source/build paths exist.
- [ ] Build dependency graph is generated from a reliable source.
- [ ] Dependency edge direction convention is explicitly documented.
- [ ] Reverse dependency closure exists to locate consumers.
- [ ] Transitive dependencies are handled.
- [ ] API, event, schema, database, and config dependencies are mapped.
- [ ] Root build logic and CI config changes trigger appropriate scope.
- [ ] Git diff uses exact base/head SHAs and handles renames/deletions.
- [ ] Files map to modules or trigger a fallback.
- [ ] Dependency prerequisites are built.
- [ ] Downstream consumers are compiled/tested per risk level.
- [ ] Contract and integration tests are selected along impacted paths.
- [ ] Maven reactor uses `-am` and `-amd` properly when needed.
- [ ] Gradle task graphs include required consumer tasks.
- [ ] Parallelism and caching do not corrupt results.
- [ ] Scanner scope is distinguished from test selection.
- [ ] Partial analysis is never reported as Overall.
- [ ] Missing/Skipped modules are never converted into Passed.
- [ ] Full verification fallback exists for indeterminate changes.
- [ ] Nightly/full runs exist to validate selection accuracy.
- [ ] Manifests record selected modules and rationale.
- [ ] Dependency maps have an owner and update process.

## Conclusion

Safe multi-module inspection requires considering both dependency prerequisites and reverse consumers. When a module changes, build tools may prepare dependencies for compilation automatically, yet they do not automatically run tests for every impacted consumer. Nor does the build graph cover API, event, database schema, configuration, and runtime dependencies. Pipelines should compute Git diffs against exact revisions, map files to modules, calculate dependency closures and reverse transitive closures, add contract/integration tests, and fall back to full verification when graphs or mappings are untrustworthy. Gradle and Maven provide mechanisms to select tasks/modules, yet selections must be verified via task graphs or reactor logs. By publishing which modules ran, separating Partial/Missing/Skipped from Passed, and running periodic full suites, teams can cut CI duration while preserving cross-module quality control.
