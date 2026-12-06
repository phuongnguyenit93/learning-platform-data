# Identifying the Affected Module Scope in a Large Repository

This lesson belongs to the **Monorepos and Matrices** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches practical GitLab CI/CD pipeline design using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate a safe software delivery workflow.

In a monorepo, a single repository can contain multiple applications, libraries, and services. When a commit changes only one module, running builds and tests for the entire repository can be time-consuming. However, looking only at the changed directory is not enough: a change in a shared library can affect many applications that depend on it. The pipeline needs to identify both directly changed modules and indirectly affected modules, and then select the right jobs, tests, and environment matrices.

After this lesson, learners can design path-to-module mapping rules, compute the affected scope using a dependency graph, use `rules:changes` for simple cases, generate a child pipeline for a dynamic list of modules, organize tests with `parallel:matrix`, and safely handle cases where the change scope cannot be determined.

## 1. Why does a monorepo need to identify the affected scope?

Suppose a repository contains the following components:

```text
repo/
├── apps/
│   ├── storefront/
│   ├── admin/
│   └── mobile-api/
├── services/
│   ├── orders/
│   └── payments/
├── libs/
│   ├── contracts/
│   ├── auth-client/
│   └── ui-kit/
├── infra/
├── tools/
└── .gitlab-ci.yml
```

If a commit only modifies `apps/storefront/`, the pipeline may only need to build and test storefront and the components that directly depend on it. If a commit modifies `libs/contracts/`, multiple services and applications may need to be retested because they share that data contract.

Identifying the affected scope helps:

- Reduce pipeline duration by not running unrelated jobs.
- Focus runner resources on the modules that actually need building and testing.
- Run additional tests for consumers affected by changes in a shared library.
- Maintain quality when changes propagate across multiple dependency layers.
- Produce clear results so reviewers know which parts have been verified.

Pipeline optimization is only meaningful if required tests are not skipped. When the system cannot reliably determine the affected scope, it should expand the test scope rather than silently skipping modules that might be impacted.

## 2. Distinguishing direct changes from transitive impact

Two steps need to be separated:

1. **Find directly changed modules:** map changed files to the module that owns them.
2. **Compute affected modules:** expand the set of direct modules to the modules that depend on them, including transitive dependencies if required by policy.

Example dependency graph:

```mermaid
flowchart TD
    C[libs/contracts] --> O[services/orders]
    C --> P[services/payments]
    A[libs/auth-client] --> O
    A --> S[apps/storefront]
    U[libs/ui-kit] --> S
    U --> D[apps/admin]
    O --> S
    P --> S
```

Arrows represent the direction of dependency: `services/orders` uses `libs/contracts`, so when `libs/contracts` changes, `services/orders` may be affected. If `apps/storefront` uses `services/orders`, changes in `libs/contracts` can propagate further to storefront.

If a changed file is inside `services/orders/`, the direct module is `orders`. Consumers such as `storefront` may need integration or contract tests, without necessarily rebuilding every unrelated library.

### Forward and reverse dependency graphs

In a manifest, edges are typically declared in the direction of a module depending on another module:

```text
storefront -> orders
storefront -> payments
orders -> contracts
payments -> contracts
```

When `contracts` changes, you need to traverse the edges in reverse to find consumers: `orders`, `payments`, and then `storefront`. This is equivalent to finding nodes that can reach the changed node in the forward dependency graph, or traversing the reversed graph starting from the changed module.

You should not assume every edge requires rebuilding every consumer completely. Dependencies can be classified as follows:

| Dependency type | Example | Typical verification scope |
| --- | --- | --- |
| Compile/runtime | Module A imports library B | Build and unit test A when B changes |
| API/contract | Service A calls B's API | Consumer and provider contract/integration tests |
| Test-only | A uses a fixture or test utility from B | Run related tests; a release build may not be needed |
| Tooling/build | Modules share a plugin or build script | Verify all modules using that tool/config |
| Documentation | Module-specific README or docs | Lint/build docs; no need to run runtime tests if unrelated |

## 3. Building a path and module ownership map

The first step is to determine which module owns each directory or group of files. The map must be clear, reviewed, and updated as the repository evolves.

Example ownership table:

| Path | Direct module | Notes |
| --- | --- | --- |
| `apps/storefront/**` | `storefront` | Storefront-specific source, tests, and config |
| `apps/admin/**` | `admin` | Admin-specific source, tests, and config |
| `services/orders/**` | `orders` | Order processing service |
| `services/payments/**` | `payments` | Payment service |
| `libs/contracts/**` | `contracts` | Shared library with many consumers |
| `libs/auth-client/**` | `auth-client` | Shared authentication client |
| `libs/ui-kit/**` | `ui-kit` | Shared UI components |
| `infra/**` | `platform` or all | May affect multiple modules depending on scope |
| `.gitlab-ci.yml`, `.gitlab/ci/**` | `pipeline-config` or all | CI workflow changes can affect every module |
| Root lockfile/build config | Per build system | Usually requires checking multiple or all modules using that config |

Shared paths need specific rules. For example, `libs/contracts/**` must not be mistakenly assigned to the first module in the list. Root files such as `package-lock.json`, `pom.xml`, `settings.gradle`, `gradle/libs.versions.toml`, `Dockerfile`, or `.gitlab-ci.yml` can affect many modules and require special handling.

### Leave no file outside the map

If the detector cannot map a changed path, there are three options:

- Assign that path to a defined ownership module.
- Assign it to a `shared`/`platform` group and expand the test scope per policy.
- Run the entire pipeline as a safe fallback.

Do not ignore unrecognized files. A build config file or shared script can have a broader impact than a source file inside a module.

## 4. Identifying changed files in Git

To compute the affected scope, the pipeline needs to know the set of changed paths compared to an appropriate baseline. The comparison baseline differs by pipeline type:

| Pipeline type | Typical comparison baseline | Purpose |
| --- | --- | --- |
| Merge request pipeline | Merge request diff base or target branch | Get MR changes relative to the target branch |
| Branch push pipeline | Previous commit of the push | Get changes in the current push |
| Scheduled/manual pipeline | An explicit comparison ref such as default branch | Avoid treating all files as changed due to no push event |
| Tag/release pipeline | Release ref compared to a chosen baseline commit/tag | Identify changes since the release milestone or run the full suite per policy |

GitLab provides `rules:changes` to check changed paths without running `git diff` manually for each job. When a dependency graph or complex logic is needed, a detector job can use Git diff and a module manifest to generate the list of affected modules.

### Git diff in a detector job

Illustrative shell example for obtaining the list of changed files:

```bash
git fetch origin "$CI_DEFAULT_BRANCH"
BASE_SHA="${CI_MERGE_REQUEST_DIFF_BASE_SHA:-$CI_COMMIT_BEFORE_SHA}"
HEAD_SHA="${CI_MERGE_REQUEST_SOURCE_BRANCH_SHA:-$CI_COMMIT_SHA}"

if [ -z "$BASE_SHA" ] || [ "$BASE_SHA" = "0000000000000000000000000000000000000000" ]; then
  echo "No usable comparison base; use full validation"
  exit 2
fi

git diff --name-status --find-renames "$BASE_SHA" "$HEAD_SHA"
```

This is an illustrative skeleton and must be adapted to the project's pipeline sources and conventions. In an MR context, `CI_MERGE_REQUEST_DIFF_BASE_SHA` and `CI_MERGE_REQUEST_SOURCE_BRANCH_SHA` help obtain the diff of changes on the source branch; in a push context, the previous commit and current commit are used. `CI_COMMIT_BEFORE_SHA` can be an all-zero string in some cases such as a new branch. If shallow clone is used, the base commit might not exist in the local repository; you must fetch enough commits or increase clone depth appropriately.

`--name-status --find-renames` preserves the change status along with the path. For renamed files, the output includes both old and new paths; for deleted files, the deleted path is still recorded. The detector needs to parse statuses `A`, `M`, `D`, `R`, or `C` and map all relevant paths to the ownership map.

### Handling renames and deletes

A file moved from `services/orders/` to `services/payments/` can affect both the old and new modules. If the detector only inspects the new path, it can miss the deletion from orders. Similarly, deleting a configuration file can alter build behavior even though there is no new file left to check.

Therefore, when computing affected modules, take both the old path and new path for renames, and take the deleted path for deletes. Then merge the module ownership of all related paths.

## 5. Using `rules:changes` for small monorepos or stable structures

With a moderate number of modules and simple path mappings, you can declare a separate trigger job for each module. `rules:changes` ensures a job only appears when there are changes in the listed paths.

```yaml
stages:
  - components

storefront-pipeline:
  stage: components
  rules:
    - changes:
        - apps/storefront/**/*
        - libs/ui-kit/**/*
        - libs/auth-client/**/*
  trigger:
    include:
      - local: '.gitlab/ci/storefront.yml'
    strategy: mirror

orders-pipeline:
  stage: components
  rules:
    - changes:
        - services/orders/**/*
        - libs/contracts/**/*
  trigger:
    include:
      - local: '.gitlab/ci/orders.yml'
    strategy: mirror

payments-pipeline:
  stage: components
  rules:
    - changes:
        - services/payments/**/*
        - libs/contracts/**/*
  trigger:
    include:
      - local: '.gitlab/ci/payments.yml'
    strategy: mirror
```

In this example, changing `libs/contracts/` triggers both orders and payments. However, if the dependency graph has multiple layers, consumers must be listed in the relevant rules or you must use a detector capable of computing the closure. `rules:changes` does not automatically understand the application's dependency graph.

### Choosing a comparison baseline with `compare_to`

In scheduled, web, or manual pipelines not tied to a push event, `rules:changes` may evaluate to true because there is no suitable default diff. You can specify `compare_to` to compare against an explicit ref:

```yaml
orders-pipeline:
  rules:
    - changes:
        compare_to: 'refs/heads/main'
        paths:
          - services/orders/**/*
          - libs/contracts/**/*
  trigger:
    include:
      - local: '.gitlab/ci/orders.yml'
    strategy: mirror
```

`compare_to` helps define a comparison baseline for pipelines without a push event or when selecting a specific baseline. The ref must exist and be comparable by GitLab. Syntax and variable support in `compare_to` depend on the GitLab version; verify on your deployed instance.

### Limitations of path rules

- Rules only see changed paths; they do not know which module imports or calls which module.
- Root configs, lock files, and shared scripts must be included in the mapping.
- For pipelines without a push event, consider `compare_to`.
- For a new branch, GitLab may treat all paths as changed under the default comparison context.
- Too many globs/paths can become hard to maintain and bloat the YAML configuration.

`rules:changes` is well-suited for static, easy-to-explain mappings. When you need transitive dependency computation, matrix generation from a dynamic module list, or handling hundreds of modules, consider a detector and dynamic child pipeline.

## 6. Computing affected modules using a dependency graph

For large monorepos, maintain a manifest describing modules and dependencies. Simple JSON example:

```json
{
  "modules": {
    "storefront": {
      "paths": ["apps/storefront/**"],
      "dependsOn": ["orders", "payments", "auth-client", "ui-kit"]
    },
    "orders": {
      "paths": ["services/orders/**"],
      "dependsOn": ["contracts"]
    },
    "payments": {
      "paths": ["services/payments/**"],
      "dependsOn": ["contracts"]
    },
    "contracts": {
      "paths": ["libs/contracts/**"],
      "dependsOn": []
    },
    "auth-client": {
      "paths": ["libs/auth-client/**"],
      "dependsOn": []
    },
    "ui-kit": {
      "paths": ["libs/ui-kit/**"],
      "dependsOn": []
    }
  }
}
```

`dependsOn` describes which modules the current module depends on. When a module changes, the detector traverses the reversed graph to find direct and indirect consumers.

### Algorithm for computing the affected set

1. Retrieve the list of changed files between the base and current commit.
2. Map each file to its owning module; for renames, consider both old and new paths.
3. Add direct modules to the `changed` set.
4. Build the reverse graph: if A depends on B, add A to B's consumer list.
5. Traverse from each module in `changed` through the reverse graph to collect all consumers that need verification.
6. Merge results, deduplicate, and sort deterministically.
7. If any file is unmapped, the manifest is invalid, or the base SHA is invalid, fall back to full validation.

Example output:

| Changed file | Direct module | Affected modules after expansion |
| --- | --- | --- |
| `apps/admin/src/page.tsx` | `admin` | `admin` |
| `libs/contracts/order.ts` | `contracts` | `contracts`, `orders`, `payments`, `storefront` |
| `services/orders/src/api.ts` | `orders` | `orders`, `storefront` |
| `libs/ui-kit/button.tsx` | `ui-kit` | `ui-kit`, `storefront`, `admin` |
| `.gitlab-ci.yml` | `pipeline-config` | All modules or module groups per policy |

The graph must reflect actual dependencies. If the manifest misses an edge, the detector may fail to run tests for an affected consumer. Generate the manifest from the build system or periodically verify synchronization between the manifest and real dependency configurations.

### Classifying impact instead of just choosing build/test everything

An affected module does not mean every type of test needs to run. You can attach metadata for impact type:

| Change | Unit test | Integration/contract | E2E | Release build |
| --- | --- | --- | --- | --- |
| Internal module source | Yes | Per module | Per related business flow | When packaging is needed |
| Public API/contract | Yes | Related consumers/providers | Dependent flows | Usually yes |
| Test-only file | Related tests | Depends on content | Usually no | Not necessarily |
| Build config/toolchain | All modules using config | Per scope | May be needed | Yes |
| Module-specific documentation | Lint/build docs | No | No | No |
| Shared pipeline config | Pipeline validation and impacted modules | Per policy | Per policy | Per policy |

Classification helps the pipeline choose the right level of testing. For shared API or schema changes, consumers must be verified. For isolated documentation changes, running docs validation alone may suffice.

## 7. Organizing module jobs with child pipelines

When each module has its own build/test graph, the parent pipeline can trigger a child pipeline for each affected module. This keeps each module's configuration independent and lets the parent aggregate status.

```yaml
stages:
  - detect
  - components

detect-changes:
  stage: detect
  script:
    - ./tools/affected-modules.sh > affected-modules.txt
    - test -s affected-modules.txt
  artifacts:
    paths:
      - affected-modules.txt
    expire_in: 1 day

storefront-child:
  stage: components
  rules:
    - changes:
        - apps/storefront/**/*
        - libs/ui-kit/**/*
        - libs/auth-client/**/*
  trigger:
    include:
      - local: '.gitlab/ci/storefront.yml'
    strategy: mirror

orders-child:
  stage: components
  rules:
    - changes:
        - services/orders/**/*
        - libs/contracts/**/*
  trigger:
    include:
      - local: '.gitlab/ci/orders.yml'
    strategy: mirror
```

This is a static approach, suited when the number of modules is small or mappings rarely change. The `detect-changes` job in the example outputs the module list for observability; the trigger jobs use independent `rules:changes`. With a complex dependency graph, static trigger jobs cannot read `affected-modules.txt` to evaluate `rules` in the same pipeline, because rules are evaluated when the pipeline is created before the detector job runs.

To accurately generate the list of child pipelines based on the detector output within the same run, use a dynamic child pipeline.

## 8. Dynamic child pipelines for the changed module list

Dynamic child pipelines fit when the number of modules is large or the affected set is computed from a dependency graph. A detector/generator job:

1. Obtains the list of changed files.
2. Reads the module/dependency manifest.
3. Computes the affected set.
4. Generates a child pipeline YAML containing only the triggers/jobs of modules that need to run.
5. Validates the YAML configuration and uploads the file as an artifact.
6. A trigger job reads the YAML artifact and creates the child pipeline.

```yaml
stages:
  - detect
  - components

generate-affected-pipeline:
  stage: detect
  script:
    - ./tools/detect-affected-modules.sh
    - ./tools/generate-child-config.sh affected-modules.json > child-pipeline.yml
    - ./tools/validate-ci-config.sh child-pipeline.yml
  artifacts:
    paths:
      - child-pipeline.yml
      - affected-modules.json
    expire_in: 1 day

run-affected-modules:
  stage: components
  trigger:
    include:
      - artifact: child-pipeline.yml
        job: generate-affected-pipeline
    strategy: mirror
```

`child-pipeline.yml` is generated by the job and read by GitLab to create the child pipeline. Jobs in this file can represent each affected module or trigger deeper children per component. Dynamically generated YAML is executable CI configuration; it must be validated, and untrusted data must not be concatenated directly into shell/YAML without escaping or validation.

If no module needs to run, the generator must still produce a valid child configuration, such as a job reporting `No affected modules`. If the detector is uncertain due to a missing base, invalid manifest, or unrecognized path, generate a full validation configuration. Never leave the child config empty or jobless and treat that as a successful test result.

### Fallback when the detector is uncertain

If the detector cannot obtain the base SHA, fails to parse the manifest, encounters an invalid dependency cycle, or sees a file without ownership mapping, generate a configuration that runs all modules/quality gates. Never generate an empty child pipeline and report success when the detector actually failed.

You can represent detector status in non-sensitive output:

```text
MODE=FULL
REASON=UNKNOWN_CHANGED_PATH
MODULES=admin,orders,payments,storefront
```

Or when the scope is determined:

```text
MODE=SELECTIVE
REASON=DEPENDENCY_GRAPH
MODULES=contracts,orders,payments,storefront
```

These lines are metadata for logging/auditing and contain no secrets. Save `affected-modules.json` with the pipeline so reviewers know why modules were selected.

## 9. Using `parallel:matrix` to test multiple variants

After determining affected modules, you may need to run a module across multiple runtime versions, operating systems, architectures, or configurations. `parallel:matrix` creates multiple job instances from a single job definition using variable combinations.

```yaml
compatibility-tests:
  stage: test
  parallel:
    matrix:
      - JAVA_VERSION: [17, 21]
        OS_FAMILY: [debian, alpine]
  image: 'registry.example.invalid/ci/java-${JAVA_VERSION}:${OS_FAMILY}'
  script:
    - java -version
    - ./scripts/test-compatibility.sh
```

GitLab creates jobs for the Java 17/21 and Debian/Alpine combinations. The corresponding images must exist in the registry and be compatible with the project. If not all combinations are valid, design the matrix accordingly or use explicit combination lists instead of generating an oversized Cartesian product.

### Matrix and affected modules solve two different problems

- **Affected module detection** decides which modules need to run.
- **Matrix** decides which variants each module is tested against.

`parallel:matrix` does not automatically detect changed modules. With a dynamic module list, you can generate child YAML containing jobs for each module; within each child job, use a matrix for runtime/OS/architecture. This combines dynamic scope selection with controlled variant testing.

Example generated child YAML structure for two modules:

```yaml
stages:
  - test

test-orders:
  stage: test
  parallel:
    matrix:
      - JAVA_VERSION: [17, 21]
  image: 'registry.example.invalid/ci/java-${JAVA_VERSION}:debian'
  script:
    - ./tools/test-module.sh orders

test-payments:
  stage: test
  parallel:
    matrix:
      - JAVA_VERSION: [17, 21]
  image: 'registry.example.invalid/ci/java-${JAVA_VERSION}:debian'
  script:
    - ./tools/test-module.sh payments
```

The dynamic generator only includes `test-orders` and `test-payments` in the child if the affected set contains those two modules. Each job then expands into the Java variants to test.

### Controlling matrix size

With 12 modules, 3 Java versions, 2 operating systems, and 2 architectures, a full matrix can create up to 144 jobs before counting other variants. A large number of jobs increases runner queue time, cost, and reporting complexity.

You should:

- Run the full matrix only for modules or changes that require broad compatibility testing.
- Use a default runtime for regular commits and the expanded matrix for nightly/release runs.
- Exclude unsupported combinations or those with no testing value.
- Limit concurrency according to runner capacity and shared services.
- Split matrices by module group so hundreds of jobs are not created in a single child pipeline.

## 10. Classifying shared files and repository-wide changes

Some changes do not belong to a single module. If handled improperly, the detector can underestimate the affected scope.

| File group | Example | Suggested scope |
| --- | --- | --- |
| Root build config | `pom.xml`, `settings.gradle`, root `package.json` | All modules using the corresponding build system |
| Lockfile | `package-lock.json`, `pnpm-lock.yaml`, `gradle.lockfile` | Modules sharing that dependency graph |
| Shared library | `libs/contracts/**`, `libs/auth/**` | The library and all direct/transitive consumers |
| CI config | `.gitlab-ci.yml`, `.gitlab/ci/**` | Pipeline validation and modules impacted by the new logic |
| Container/base image | Base Dockerfile, build image config | Modules using that image |
| Tooling | `tools/**`, lint/test scripts | Modules invoking the changed tool or script |
| Deployment/infra | `infra/**`, Helm chart, Terraform | Related services/environments or full release depending on scope |
| Documentation | `docs/**`, isolated READMEs | Docs checks; may not require building applications |

For root files with global impact, use a `global` group that causes the detector to run full validation. Only narrow the scope when there is evidence that the change does not affect other modules.

## 11. Integrating affected module results into the pipeline

The list of affected modules should become an inspectable and traceable output. Example `affected-modules.json`:

```json
{
  "baseSha": "0123456789abcdef0123456789abcdef01234567",
  "headSha": "89abcdef0123456789abcdef0123456789abcdef",
  "mode": "selective",
  "directlyChanged": ["contracts"],
  "affected": ["contracts", "orders", "payments", "storefront"],
  "reason": "reverse-dependency-closure"
}
```

Metadata helps reviewers and auditing systems know which commits the detector compared, which modules changed directly, and why consumers were added. If `mode` is `full`, record a reason such as `unknown-path`, `missing-base`, or `manifest-error`.

### Keeping artifacts tied to the right commit

The detector and child pipeline must use the same commit/ref. Record `CI_COMMIT_SHA`, base SHA, and pipeline ID in metadata; parent-child pipelines run on the same ref/commit as the parent. Do not download the affected modules list from an older pipeline just because the artifact name matches.

If a job needs an artifact from the parent, use an appropriate artifact-passing mechanism such as `needs:pipeline:job` with the pipeline ID and producer job. Do not assume a child pipeline automatically inherits the parent's workspace.

## 12. Security and reliability of the change detector

The change detector decides which jobs run, so bugs in the detector can skip critical tests. A few principles:

1. The module/dependency manifest must be reviewed like code and have tests for closure logic.
2. Do not allow commit/MR inputs to inject arbitrary shell commands or YAML into the generator.
3. Escape module names and paths when generating YAML; allow only modules in the controlled manifest.
4. If the diff or manifest cannot be parsed, run full validation.
5. Do not let untrusted pipelines write artifacts/caches that protected pipelines consume as trusted data.
6. Do not grant production secrets to the detector or child tests that do not need them.
7. Record metadata on base/head SHA and the affected set so missed tests can be investigated.
8. Restrict runners and network access by job type.

A detector should only reduce jobs when it determines the scope using reliable data. If the detector fails, running extra tests costs time but preserves the quality gate; skipping modules when scope is unclear can introduce bugs into the main branch.

## 13. Diagnosing incorrect module scope selection

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Module does not run even though files changed | Wrong path glob, file outside ownership map, or incorrect base SHA | Check diff paths, rules, and module mapping |
| Too many modules run | Overly broad glob, root file treated as global, or extra edges in dependency graph | Check ownership and reverse dependency closure |
| Shared library changed but consumer does not run | Manifest missing dependency or graph traversed in wrong direction | Check `consumer -> dependency` edges and traverse reversed graph |
| MR pipeline runs all modules | No suitable compare base or new branch | Check MR diff base and `rules:changes` context |
| Scheduled pipeline misses required modules | `rules:changes` has no push diff to compare against | Use `compare_to` with an explicit baseline ref |
| Rename only runs the new module | Detector only reads new path and ignores old path | Include both old and new paths of renames |
| Deleting a file does not trigger the module | Diff filter excludes `D` or logic only processes existing files | Handle deleted paths in affected mapping |
| Empty child pipeline | Generator produces YAML with no jobs or rules exclude all jobs | Validate generated config and use full fallback when needed |
| Matrix creates too many jobs | Multiple matrix dimensions cross-multiplied | Limit dimensions, modules, and meaningful combinations |
| Job uses wrong artifact | Artifact from another pipeline/ref or missing commit metadata | Match pipeline ID, base/head SHA, and producer job |

Investigation workflow:

1. Confirm pipeline source, ref, commit, and the comparison base being used.
2. Inspect the list of changed paths, including renames/deletes.
3. Verify which direct modules the ownership mapping produces.
4. Check the dependency manifest and reverse closure.
5. Read `affected-modules.json` or the generated child YAML.
6. Inspect trigger jobs, the child pipeline graph, and matrix instances.
7. Confirm executed jobs use the right artifact for the current commit.

## 14. Rollout roadmap by repository scale

| Scale/situation | Suitable approach | When to upgrade |
| --- | --- | --- |
| Few modules, stable paths | `rules:changes` on static jobs/triggers | When mappings repeat or dependencies grow complex |
| Many modules with few dependencies | Ownership manifest + path-based detector | When needing to expand to transitive consumers |
| Monorepo with many shared libraries | Dependency graph and reverse closure | When the module list is dynamic or static YAML becomes too large |
| Dozens/hundreds of modules | Dynamic child pipeline generating jobs from the affected set | When further optimizing matrices, concurrency, and caching |
| Multiple runtimes/OS/architectures | `parallel:matrix` for selected modules | When matrices create too many combinations or runners lack capacity |
| Strict release/audit pipelines | Scheduled/tag full validation and provenance metadata | When needing advanced policies, approvals, and attestation |

You do not have to start with a complex dependency graph system. You can start with path mappings and `rules:changes`, then add a manifest and dynamic child pipelines as the repository grows. The key is keeping a safe fallback and regularly verifying mappings.

## 15. Affected-module pipeline design checklist

- Each module has a clear ownership path.
- Shared files, root configs, and tooling have explicit impact policies.
- The detector uses a base/head SHA appropriate for the pipeline source.
- Renames and deletes are included in the changed path set.
- The dependency graph models direction accurately and computes transitive consumers when needed.
- Unrecognized paths, missing base, or invalid manifest trigger full validation.
- `rules:changes` is used for static mapping; do not assume it understands the dependency graph.
- Dynamic child pipelines are used when the affected set is computed after the pipeline starts.
- `parallel:matrix` is used for variant testing, not as a replacement for change detection.
- Matrices are bounded by module, runtime, and runner capacity.
- Artifacts and metadata are tied to the exact commit/pipeline.
- Secrets, caches, and runners are separated by trust level.
- A report explains which modules ran and why they were selected.

Identifying the affected module scope bridges changes in Git with the CI work required. By combining ownership mapping, a dependency graph, `rules:changes`, dynamic child pipelines, and controlled matrices, a monorepo can run fewer jobs while preserving sufficient testing for both directly and indirectly impacted components.
