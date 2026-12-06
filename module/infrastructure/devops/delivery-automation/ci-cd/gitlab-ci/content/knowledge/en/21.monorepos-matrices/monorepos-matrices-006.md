# `parallel:matrix` for Version, Platform, or Configuration Combinations

A repository often needs testing across multiple runtime versions, operating systems, CPU architectures, or service configurations. In a monorepo, different components may also need distinct combinations: frontend runs across multiple Node.js versions, backend tests against multiple database versions, and a worker needs to run on Linux and Windows. Writing a separate job for every combination makes `.gitlab-ci.yml` quickly grow long, repetitive, and hard to maintain.

GitLab CI/CD supports `parallel:matrix` to generate multiple jobs from a single shared definition. Each job receives its own set of values as CI/CD variables while sharing the script and base configuration. GitLab creates these jobs in parallel within the same pipeline, making it easy to verify many combinations without manually duplicating configuration.

This lesson belongs to the module on designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. In the Monorepos and Matrices chapter, learners will design version, platform, and configuration matrices; understand how GitLab generates combinations; connect jobs with `needs:parallel:matrix`; manage per-combination artifacts/caches; and control job counts so pipelines do not exceed Runner capacity.

## Learning objectives

After this lesson, learners can:

- Explain how `parallel:matrix` creates multiple jobs from a single job definition.
- Calculate the number of jobs generated from value lists in a matrix.
- Design matrices for runtimes, OSes, architectures, databases, or monorepo components.
- Use multiple matrix groups to generate only compatible combinations.
- Access matrix variables in scripts, images, tags, and artifact names.
- Connect corresponding jobs using `needs:parallel:matrix`.
- Avoid overwriting artifacts and caches between combinations.
- Estimate job count, duration, and Runner load before expanding a matrix.
- Recognize limitations and cases where a child pipeline is needed instead of a static matrix.

## `parallel` and `parallel:matrix`

The `parallel` attribute can create multiple copies of the same job. When given an integer, GitLab creates that number of identical jobs and provides `CI_NODE_INDEX` and `CI_NODE_TOTAL` to distinguish positions in the group.

~~~yaml
split_tests:
  stage: test
  parallel: 4
  script:
    - ./ci/run-test-shard.sh "$CI_NODE_INDEX" "$CI_NODE_TOTAL"
~~~

In this example, four jobs run the same command, with each job processing a different shard. This approach is suited for splitting a large test suite.

`parallel:matrix` extends that approach by assigning different configuration values to each job:

~~~yaml
test_runtime:
  stage: test
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
  script:
    - ./ci/test-node.sh "$NODE_VERSION"
~~~

GitLab creates two jobs: one receives `NODE_VERSION=20` and the other receives `NODE_VERSION=22`. The script is shared, while each job's behavior can vary based on its matrix variables.

Choose numeric `parallel` when splitting data or test shards. Choose `parallel:matrix` when each job needs to run with a specific configuration such as a version, platform, or component.

## How does a matrix generate combinations?

Inside a matrix group, each identifier can hold one or more values. When a group has multiple identifiers with multiple values, GitLab computes the Cartesian product: every value of one variable is combined with every value of the others.

Example testing on two operating systems, two runtime versions, and two databases:

~~~yaml
integration_test:
  stage: test
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        NODE_VERSION: ["20", "22"]
        DATABASE: ["postgres14", "postgres16"]
  script:
    - ./ci/integration-test.sh "$OS" "$NODE_VERSION" "$DATABASE"
~~~

The number of jobs generated is:

\[
2 \times 2 \times 2 = 8
\]

The combinations are:

| OS | NODE_VERSION | DATABASE |
|---|---:|---|
| ubuntu | 20 | postgres14 |
| ubuntu | 20 | postgres16 |
| ubuntu | 22 | postgres14 |
| ubuntu | 22 | postgres16 |
| alpine | 20 | postgres14 |
| alpine | 20 | postgres16 |
| alpine | 22 | postgres14 |
| alpine | 22 | postgres16 |

Each combination is a separate job. GitLab can schedule these jobs concurrently depending on Runner capacity, concurrency settings, and project limits.

### Calculating the job count

For a matrix group whose variables contain \(n_1, n_2, \ldots, n_k\) values respectively, the number of combinations in the group is:

\[
N = \prod_{i=1}^{k} n_i
\]

If the matrix has multiple independent map groups, the total number of jobs is the sum of combinations across each group:

\[
N_{total} = N_1 + N_2 + \cdots + N_m
\]

For example, if the first group has 2 runtime versions and 2 OSes, and the second group has 1 runtime and 1 OS, the total job count is \(2 \times 2 + 1 \times 1 = 5\).

Calculating the job count before committing the configuration helps predict pipeline duration, required Runners, and the volume of artifacts and caches created.

## Generating only valid combinations

A Cartesian product can produce unsupported combinations. For instance, an app might support runtime 20 on Alpine and runtime 20 or 22 on Ubuntu. Writing a single matrix with both OSes and both runtimes generates four combinations, one of which is invalid.

You can declare multiple map groups to constrain combinations:

~~~yaml
compatibility_test:
  stage: test
  parallel:
    matrix:
      - OS: ["ubuntu"]
        NODE_VERSION: ["20", "22"]
      - OS: ["alpine"]
        NODE_VERSION: ["20"]
  script:
    - ./ci/test-runtime.sh "$OS" "$NODE_VERSION"
~~~

This yields three jobs:

| OS | NODE_VERSION |
|---|---:|
| ubuntu | 20 |
| ubuntu | 22 |
| alpine | 20 |

Each map in the list is a separate combination group. Values within the same map are multiplied together; separate maps are added together. This lets you express a compatibility matrix directly in YAML.

`parallel:matrix` does not have an include/exclude syntax like some other CI tools. When you need to omit combinations or describe asymmetric compatibility pairs, split them into explicit map groups. Never generate the entire Cartesian product hoping the script will skip invalid jobs on its own.

## Matrix variables inside jobs

Each matrix value is injected into the job environment as a CI/CD variable. Scripts can use these variables to select tool versions, config files, or test commands:

~~~yaml
test_component:
  stage: test
  parallel:
    matrix:
      - COMPONENT: ["api", "web", "worker"]
        RUNTIME: ["20", "22"]
  script:
    - ./ci/test-component.sh "$COMPONENT" "$RUNTIME"
~~~

This matrix creates six jobs. For example, one job runs API on runtime 20, while another runs worker on runtime 22. The script is shared, receiving different component and runtime arguments.

Identifier names should follow CI/CD variable conventions: uppercase letters, digits, and underscores, starting with a letter or underscore. Use descriptive names like `OS`, `ARCH`, `NODE_VERSION`, `DATABASE`, `COMPONENT`, or `FEATURE_SET`. Avoid colliding with predefined variables such as `CI_COMMIT_SHA` or `CI_JOB_ID`, which can cause conflicts and confusing behavior.

Matrix variables are public job configuration values. They can appear in job names, the UI, logs, and pipeline metadata. Never put passwords, tokens, private keys, or sensitive data into a matrix. Use protected CI/CD variables or a secret manager for credentials.

## Version and platform matrices

A common use case is testing a library or application across multiple runtime versions and platforms:

~~~yaml
stages:
  - test

test_runtime:
  stage: test
  image: "node:$NODE_VERSION-$OS_FAMILY"
  parallel:
    matrix:
      - NODE_VERSION: ["20", "22"]
        OS_FAMILY: ["alpine", "bookworm"]
  script:
    - node --version
    - npm ci
    - npm test
~~~

The matrix creates four jobs corresponding to two runtimes and two image variants. The image tag is selected via matrix variables. In real projects, verify that those image tags exist and match the Runner architecture.

If different OSes require different Runners, map matrix variables to Runner tags:

~~~yaml
test_platform:
  stage: test
  parallel:
    matrix:
      - RUNNER_TAG: ["linux-amd64"]
        ARCH: ["amd64"]
      - RUNNER_TAG: ["linux-arm64"]
        ARCH: ["arm64"]
  tags:
    - "$RUNNER_TAG"
  script:
    - ./ci/test-architecture.sh "$ARCH"
~~~

Each job is picked up only by a Runner that has the matching tag and is permitted to run jobs for the project. Tag names are a GitLab Runner configuration and do not automatically provision new Runners. Verify you have enough Runners for every platform in the matrix; otherwise, some jobs will remain pending.

Do not combine all OSes, architectures, and runtimes into a single matrix if they are incompatible. Split into map groups or separate jobs to keep the relationship between images, Runners, and test suites clear.

## Configuration matrices for monorepos

In a monorepo, component directories can share a pipeline while having distinct configurations. A matrix can express components, runtime versions, and test types:

~~~yaml
component_test:
  stage: test
  parallel:
    matrix:
      - COMPONENT: ["api", "web"]
        NODE_VERSION: ["20", "22"]
      - COMPONENT: ["worker"]
        NODE_VERSION: ["22"]
  script:
    - ./ci/test-component.sh "$COMPONENT" "$NODE_VERSION"
  artifacts:
    name: "$COMPONENT-node$NODE_VERSION"
    when: always
    paths:
      - "reports/$COMPONENT/"
    expire_in: 1 week
~~~

The `api` and `web` group is tested on two runtimes, while `worker` is tested only on runtime 22. Artifact names include both component and runtime to distinguish outputs. Report paths are also separated by component so multiple jobs do not overwrite the same filenames when artifacts are downloaded.

If each component has its own dependency manifest, the script should change into the right directory:

~~~sh
cd "components/$COMPONENT"
npm ci
npm test
~~~

Do not rely on a matrix to detect changed directories automatically. A matrix is a static list of combinations declared when the pipeline is created. If you want to create jobs only for changed components, combine with `rules:changes` or design a child pipeline driven by the component list. Verify how `rules` apply to individual jobs expanded from a matrix in your GitLab version.

### Matrices by feature/configuration

You can use a matrix to test feature flags or configuration profiles:

~~~yaml
configuration_test:
  stage: test
  parallel:
    matrix:
      - FEATURE_SET: ["minimal", "standard"]
        AUTH_MODE: ["mock", "oidc"]
      - FEATURE_SET: ["full"]
        AUTH_MODE: ["oidc"]
  script:
    - ./ci/test-config.sh "$FEATURE_SET" "$AUTH_MODE"
~~~

This matrix creates five jobs. The `minimal` and `standard` feature sets are tested with both auth modes; `full` is tested only with OIDC. The listed combinations express the configuration contract the team actually supports.

If matrix values toggle features on or off, the script must validate the values and select the matching configuration. Never let an unrecognized value silently fall back to production settings or a weaker security mode.

## Job names generated from a matrix

GitLab constructs job names from the base job name and the matrix values. Example:

~~~yaml
test:
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]
  script:
    - ./ci/test.sh "$OS" "$ARCH"
~~~

Jobs are named using `test` and each value tuple, such as `test: [ubuntu, amd64]` or `test: [alpine, arm64]`. These names help viewers identify which combination each job tests.

Notes to keep in mind:

- Job names are auto-generated; you cannot assign arbitrary custom names per combination within a single matrix definition.
- Two combinations producing the same job name will collide. Ensure values and combinations remain distinct.
- Keep names short, especially when using `needs`. GitLab enforces a maximum job name length, with stricter limits applied in certain `needs` cases.
- Do not put sensitive data or long strings into matrix values because they can appear in job names.

If each combination needs a completely custom name or vastly different logic, consider declaring separate jobs or generating a child pipeline with custom configs.

## Connecting matrix jobs with `needs:parallel:matrix`

When one matrix job needs outputs from another matrix job, you must specify which job depends on which combination. Declaring `needs` on the base job alone makes the consumer depend on all jobs expanded from that matrix and download more artifacts than necessary.

Example building by OS and architecture:

~~~yaml
stages:
  - build
  - test

build_binary:
  stage: build
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]
  script:
    - ./ci/build.sh "$OS" "$ARCH"
  artifacts:
    name: "binary-$OS-$ARCH"
    paths:
      - "out/$OS/$ARCH/"
    expire_in: 1 week

test_ubuntu_amd64:
  stage: test
  needs:
    - job: build_binary
      parallel:
        matrix:
          - OS: ubuntu
            ARCH: amd64
  script:
    - ./ci/test-binary.sh ubuntu amd64
~~~

The `test_ubuntu_amd64` job downloads artifacts only from the `ubuntu`/`amd64` combination of `build_binary`. If you want to create a full test matrix and pair each test job with the build job having the same `OS` and `ARCH`, you can use matrix expressions on supported GitLab versions:

~~~yaml
test_binary:
  stage: test
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]
  needs:
    - job: build_binary
      parallel:
        matrix:
          - OS: ['$[[ matrix.OS ]]']
            ARCH: ['$[[ matrix.ARCH ]]']
  script:
    - ./ci/test-binary.sh "$OS" "$ARCH"
~~~

Matrix expressions allow referencing the current matrix job's identifiers inside `needs:parallel:matrix` to create a one-to-one mapping. This feature was introduced in GitLab 18.6; verify your instance version and feature support before using it. The order of identifiers in the selector must match the order declared in the referenced job's matrix.

When matrix expressions are not yet supported, you can declare explicit `needs` selectors per job or structure multiple separate jobs. Do not replace the selector with `needs` on the entire matrix if the goal is for each test to receive only its corresponding build artifact.

A job that uses `needs` to select artifacts should not simultaneously declare `dependencies`. Choose one mechanism consistently per job.

### `needs` on the entire matrix

If a job needs to wait for all build combinations to complete, you can declare `needs` on the matrix job without selecting a single combination. The consumer then waits for all jobs created from the matrix and can download artifacts from all of them.

This fits report aggregation or release packaging jobs that require all platforms. If matrix jobs create files with the same name and path, downloading them together can cause overwrites. Make artifact names/paths unique using matrix variables or write an aggregation job that handles each output separately.

## Managing artifacts per combination

Each matrix job can produce its own artifacts. Artifact names should include the combination's identifying variables:

~~~yaml
build:
  stage: build
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]
  script:
    - ./ci/build.sh "$OS" "$ARCH"
  artifacts:
    name: "app-$OS-$ARCH"
    paths:
      - "out/$OS/$ARCH/"
    expire_in: 1 week
~~~

In this example, each job uploads its own directory and the artifact name includes both OS and architecture. This distinguishes files when downloaded from the UI or when downstream jobs need multiple artifacts.

If multiple matrix jobs produce the same artifact path, a job depending on the entire matrix will download files from multiple jobs and files with identical names can overwrite each other in download order. Do not assume GitLab merges identically named directories without conflicts.

Save only necessary files. Avoid uploading package caches, entire workspaces, or large debug files from every combination if downstream aggregation jobs do not use them. Set `expire_in` based on review retention needs; long-term release binaries belong in a package or container registry.

## Cache keys should include matrix variables

If a cache is shared across incompatible combinations, a job can restore dependencies or build outputs from a different platform. For instance, a native build cache for `amd64` should not be used as the build cache for `arm64`.

Add matrix variables to the cache key:

~~~yaml
test:
  stage: test
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]
        NODE_VERSION: ["20", "22"]
  cache:
    key:
      prefix: "npm-$OS-$ARCH-node$NODE_VERSION"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

The cache key combines the lockfile with runtime and platform configuration. For pure package caches containing no native binaries, broader sharing may work if the package manager guarantees safety; for build caches, compiler outputs, or native modules, separate by OS, architecture, and toolchain.

Caches are solely for acceleration. If a matrix job does not find a matching cache, the script must still be able to download dependencies or rebuild data. Never rely on cache as the sole input for release artifacts.

## Matrices and `rules`

`rules` determine whether a job is included in a pipeline and under what conditions it runs. When combined with a matrix, job-level `rules` can restrict the entire matrix group by pipeline source, branch, or tag:

~~~yaml
component_test:
  stage: test
  parallel:
    matrix:
      - COMPONENT: ["api", "web", "worker"]
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  script:
    - ./ci/test-component.sh "$COMPONENT"
~~~

In this example, the entire matrix group is created only for merge request pipelines or the default branch. If you want to run only components with changed files, do not assume the `COMPONENT` variable will be expanded inside every `rules:changes` path field. Check variable expansion limits in your GitLab version; when component lists are determined dynamically or selection logic is complex, a child pipeline generated by a preparation job is usually easier to control.

Do not use `rules` as a substitute for defining a valid matrix. If a component does not support a given runtime, express compatible combinations directly in matrix groups rather than generating jobs and filtering most of them out with rules.

## Job limits and Runner load

Every matrix combination creates a real job. GitLab limits a single matrix job to at most 200 permutations. Beyond this limit, projects are also subject to limits on total jobs per pipeline, concurrency, quotas, and Runner capacity.

A large matrix can:

- Leave many jobs waiting for Runners and lengthen total completion time.
- Increase source checkouts, dependency downloads, container startups, and cache restores.
- Increase artifacts, logs, reports, and storage usage.
- Generate high request volume against package registries, test databases, or shared services.
- Overload integration environments if many jobs run migrations or test-data setup concurrently.

For example, 4 OSes × 4 runtimes × 3 databases × 2 feature sets generates:

\[
4 \times 4 \times 3 \times 2 = 96\text{ jobs}
\]

If each job requires 3 Runner minutes with no concurrency cap, the total work equals 288 Runner minutes, though wall-clock time can be lower through parallelism. With only 8 Runner slots, the pipeline requires multiple scheduling waves and takes longer to finish.

### Selecting a minimal high-value matrix

You do not need to test every combination if many do not represent distinct risks. You can:

- Run the full matrix on nightly pipelines and run a smaller subset on every merge request.
- Test the lowest and highest supported runtimes on every OS, running remaining combinations on a schedule.
- Run the database compatibility matrix only for components that access the database.
- Separate fast smoke tests from full integration tests.
- Use `rules` to trigger only job groups relevant to changes, after validating your configuration.
- Limit concurrency or use `resource_group` for shared integration resources.

If you need a matrix that adapts to runtime data, discovered package lists, or repository configuration, consider generating a child pipeline with YAML produced by a preparation job. `parallel:matrix` is declared statically in pipeline configuration; scripts running after pipeline creation cannot modify an already-expanded matrix.

## YAML anchors and configuration reuse

If multiple jobs share the same matrix, a YAML anchor can reduce duplication:

~~~yaml
.linux_matrix: &linux_matrix
  parallel:
    matrix:
      - OS: ["ubuntu", "alpine"]
        ARCH: ["amd64", "arm64"]

build:
  stage: build
  <<: *linux_matrix
  script:
    - ./ci/build.sh "$OS" "$ARCH"

test:
  stage: test
  <<: *linux_matrix
  script:
    - ./ci/test.sh "$OS" "$ARCH"
~~~

Anchors are resolved within YAML and keep the same combination list across multiple jobs in one file. When sharing across included files or sharing complex logic, consider `extends` or an appropriate `include` mechanism. After reusing configuration, inspect the merged YAML to confirm each job retains the right stage, script, tags, needs, and artifacts.

## Common errors and resolutions

### More jobs than expected

Calculate the product of values in each matrix group. Identifiers in the same map multiply combinations; separate maps add jobs. Use multiple maps to describe compatible pairs rather than placing all values in one group.

### Job uses wrong version or platform

Check matrix variable names and values, image, script, and Runner tags. Print non-sensitive configuration values at the start of the job to confirm it is running the intended combination.

### Runners do not pick up certain jobs

Check whether Runner tags match the matrix variable used in `tags`, whether the Runner is allowed to run jobs for the project, and whether it supports the corresponding executor/image. Jobs with no eligible Runner stay pending.

### Test job downloads wrong artifact

Check `needs:parallel:matrix` or `dependencies`. If the job depends on the entire matrix, confirm downloading multiple artifacts is intentional and paths do not collide.

### Artifacts overwrite each other

Include matrix variables in `artifacts:name` and `artifacts:paths`. Separate output directories by component, OS, architecture, or runtime.

### Cache shared across two architectures

Add `OS`, `ARCH`, runtime, or toolchain to the cache key. Share caches broadly only when the cached data is truly portable.

### Matrix fails to generate the right supported combinations

Split the matrix into multiple maps. Do not assume `parallel:matrix` has `include`/`exclude` syntax like GitHub Actions.

### Job names are too long or collide

Shorten matrix values and identifier names. Eliminate duplicate combinations and ensure every job has a unique name; note the shorter length limit when using `needs`.

### Pipeline exceeds Runner capacity

Reduce dimensions or values, move the full matrix to a scheduled run, choose a subset for merge requests, and monitor concurrency.

### Dynamic matrix does not update YAML

Matrices are expanded when GitLab creates the pipeline. If combinations must be computed from data or another job's output, generate a child pipeline from generated YAML instead of attempting to mutate a matrix after the pipeline starts.

## Matrix design workflow

When building a matrix for a project or monorepo, follow this order:

1. Identify the testing question: runtime versions, OS, architecture, database, component, or feature configuration.
2. List valid values and note any incompatible pairs.
3. Compute the job count per group and total permutations.
4. Select the full matrix for nightly runs or a high-value subset for merge requests.
5. Declare matrix variables with clear names that do not collide with predefined variables or contain secrets.
6. Use a shared script accepting matrix variables to run tests or builds.
7. Map OS/architecture to Runner tags and confirm matching Runners exist.
8. Use `needs:parallel:matrix` when downstream jobs only need outputs from the matching combination.
9. Separate artifact paths, artifact names, and cache keys per combination.
10. Check the 200-permutation limit, job name lengths, and concurrency.
11. Validate YAML and inspect the pipeline graph before merging.
12. Monitor duration, pending job counts, and artifact/cache storage, adjusting the matrix based on metrics.

## Key takeaways

- `parallel:matrix` generates multiple jobs from one definition and assigns different matrix variables to each job.
- Values in the same map form a Cartesian product; multiple maps are separate combination groups summed together.
- Use multiple maps to create only compatible versions, OSes, or configurations.
- Matrix variables can be used in scripts and fields supporting variable expansion; never store secrets in them.
- Job names are generated from the base job name and matrix values; keep them short and unique.
- `needs:parallel:matrix` lets a job depend on the matching upstream combination instead of the entire matrix.
- Matrix expressions were introduced in GitLab 18.6 to map the current matrix job's identifiers into the `needs` selector; check version support before use.
- Separate artifact names/paths and cache keys by combination to prevent overwrites or corrupted data.
- A matrix job has a maximum of 200 permutations; every combination consumes job slots, Runner capacity, network, and storage.
- Matrices are fixed at pipeline creation; use a child pipeline if combinations must be generated dynamically from runtime data.

## Self-check questions

1. A matrix has 3 `OS` values, 2 runtime values, and 2 database values. How many jobs does a single map create?
2. Why can two map groups express valid combinations better than a single Cartesian product?
3. How do matrix variables differ from predefined variables, and why shouldn't tokens be stored in them?
4. When is `needs:parallel:matrix` more useful than `needs` referencing the entire matrix job?
5. Why should artifact names/paths and cache keys include OS, architecture, or runtime?
6. A matrix creates 96 jobs, but Runners only have 8 slots. What affects total pipeline duration?
7. If the list of components to test is only known after another job runs, why is a child pipeline better suited than modifying `parallel:matrix`?

## References

- [GitLab: Run jobs in parallel](https://docs.gitlab.com/ci/jobs/job_control/#run-a-one-dimensional-matrix-of-parallel-jobs)
- [GitLab: Use matrix expressions in needs:parallel:matrix](https://docs.gitlab.com/ci/yaml/matrix_expressions/)
- [GitLab: needs:parallel:matrix](https://docs.gitlab.com/ci/yaml/#needsparallelmatrix)
- [GitLab: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
