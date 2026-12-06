# Naming and Tracing Results of Individual Matrix Elements

In a monorepo, a single change may need testing across multiple runtime versions, operating systems, CPU architectures, databases, or packages. GitLab CI/CD supports `parallel:matrix` to expand one job into multiple child jobs, each receiving a different combination of variables. While this keeps test matrix definitions concise, job counts grow rapidly, and each job needs a clear identity so operators know which combination it is testing.

If matrix element names are inconsistent, logs and artifacts are easily confused; if multiple jobs write to the same path during artifact aggregation, results can overwrite each other. A sound convention needs stable combination identifiers, traceable metadata keyed by pipeline/job/commit, separate result paths per run, and summary reports that trace back to the originating job.

In the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, matrices are commonly used to run the same test suite across multiple build/test environments. This lesson focuses on naming, recording metadata, and tracing each element from the pipeline graph through reports and artifacts.

## 1. `parallel:matrix` creates multiple jobs from one definition

A single job can be expanded into multiple jobs using `parallel:matrix`:

```yaml
test:
  stage: test
  parallel:
    matrix:
      - OS: [linux, macos]
        NODE_VERSION: ["20", "22"]
        DATABASE: [postgres16, postgres17]
  script:
    - ./ci/test.sh
```

With three axes containing 2, 2, and 2 values respectively, GitLab creates 8 jobs from one job definition. Each job receives a variable combination, such as `OS=linux`, `NODE_VERSION=20`, `DATABASE=postgres16`. Matrix values act as environment variables inside the job, allowing scripts to select the corresponding image, dependencies, or configuration.

GitLab displays generated jobs using the base name plus matrix values. For example, a displayed name looks like `test: [linux, 20, postgres16]`. The exact name depends on the job name, variable declaration order in the config, and each element's values.

Matrices reduce YAML duplication, not the number of executed jobs. Each element still consumes a runner slot, execution time, logs, and can produce separate artifacts.

## 2. Assigning a stable identifier to each combination

Do not rely solely on job position in the pipeline graph or long display names. Add an identifier variable such as `MATRIX_ID` to each combination. This ID should be:

- Unique within the job's matrix.
- Short, readable, and consistently named.
- Free of spaces, `/` slashes, or characters awkward in file paths.
- Representative of key dimensions such as OS, runtime, and database.
- Unchanged across pipelines when the technical combination has not changed.

Example convention:

| Combination | `MATRIX_ID` |
|---|---|
| Linux, Node 20, PostgreSQL 16 | `linux-node20-pg16` |
| Linux, Node 22, PostgreSQL 16 | `linux-node22-pg16` |
| macOS, Node 20, PostgreSQL 17 | `macos-node20-pg17` |
| Windows, Java 21, MySQL 8 | `windows-java21-mysql8` |

Identifiers should be formed from dimensions meaningful for distinguishing results. Never put secrets, usernames, or sensitive data into `MATRIX_ID`, because it can appear in job names, logs, artifact paths, and reports.

### Declaring a matrix with `MATRIX_ID`

```yaml
matrix_tests:
  stage: test
  parallel:
    matrix:
      - MATRIX_ID: [linux-node20-pg16]
        PLATFORM: [linux]
        NODE_VERSION: ["20"]
        DB_IMAGE: [postgres:16]
      - MATRIX_ID: [linux-node22-pg16]
        PLATFORM: [linux]
        NODE_VERSION: ["22"]
        DB_IMAGE: [postgres:16]
      - MATRIX_ID: [macos-node20-pg17]
        PLATFORM: [macos]
        NODE_VERSION: ["20"]
        DB_IMAGE: [postgres:17]
```

Each mapping describes a group of values; array values within the same mapping form a Cartesian product. In the example above, each mapping has only one value per variable, producing one element each. Adding multiple values to `NODE_VERSION` or `DB_IMAGE` makes GitLab generate additional combinations within that mapping.

Setting `MATRIX_ID` alongside configuration variables lets readers see the combination's identity directly in the pipeline graph and scripts. When modifying matrix axes, update IDs according to convention and verify no two combinations share the same ID.

## 3. Understanding how GitLab constructs matrix job names

GitLab auto-generates names for each child job using the base job name and matrix values. This makes combinations easy to glance at, though names can grow long with many axes or verbose values.

Key points to remember:

- Child job names are formed from the base job name and matrix values in the order variables appear in the config.
- Changing the base job name or matrix values changes the generated job names.
- Job names must be unique; combinations producing identical names can overwrite other job definitions in the pipeline.
- Job names are capped at 255 characters; when using `needs`, the job name limit is 128 characters.
- `parallel:matrix` currently enforces a limit of at most 200 jobs generated from a single job definition.

Therefore, use short, meaningful matrix values and avoid cramming long metadata into names. Full details such as commit SHA, pipeline URL, image digest, runner, or test command belong in metadata reports.

Do not use the job name string as a unique storage key across runs. The job name describes the combination type; `CI_JOB_ID` distinguishes each specific execution attempt.

## 4. Combination identity vs. run identity

A matrix element has a stable identity at the configuration level and a distinct identity for each execution run.

| Field | Scope | Used for |
|---|---|---|
| `MATRIX_ID` | Matrix combination | Identifying the specific runtime/platform/database configuration. |
| `CI_PROJECT_ID` | Project | Identifying the project containing the pipeline. |
| `CI_PROJECT_PATH` | Project path | Displaying a human-readable namespace/project. |
| `CI_PIPELINE_ID` | Pipeline | Identifying the pipeline run across the GitLab instance. |
| `CI_PIPELINE_IID` | Pipeline within project | Per-project incrementing pipeline ID, convenient for display. |
| `CI_JOB_ID` | Job attempt | Distinguishing a specific job execution, including retries. |
| `CI_JOB_NAME` | Job | Job name in configuration/pipeline graph. |
| `CI_COMMIT_SHA` | Source revision | Identifying the exact source code tested. |
| `CI_COMMIT_REF_NAME` | Branch/tag | Identifying the ref that created the pipeline. |
| `CI_JOB_URL` | Job | Direct link to job logs and status. |
| `CI_PIPELINE_URL` | Pipeline | Link to the entire pipeline graph. |

A practical traceability key can look like:

```text
project_id / pipeline_id / matrix_id / job_id / commit_sha
```

`MATRIX_ID` stays constant when the same combination runs again; `CI_PIPELINE_ID` changes on a new pipeline; `CI_JOB_ID` changes when a job is retried. This lets you answer both questions: "Which pipelines ran this combination?" and "Which attempt produced this result?".

## 5. Creating dedicated artifact directories per matrix job

Each matrix job has its own workspace, but when a downstream job downloads artifacts from multiple jobs, files sharing the same relative path can overwrite each other. For example, if every job generates `reports/junit.xml`, an aggregation job might keep only one file depending on download order.

Create directories keyed by pipeline, matrix ID, and job ID:

```text
results/
  <pipeline-id>/
    <matrix-id>/
      <job-id>/
        metadata.json
        junit.xml
        test.log
        coverage.xml
```

Path pattern:

```bash
RESULT_DIR="results/${CI_PIPELINE_ID}/${MATRIX_ID}/${CI_JOB_ID}"
mkdir -p "$RESULT_DIR"
```

Benefits:

- Results from two combinations never collide.
- Retries receive a new `CI_JOB_ID`, preserving attempt history when artifacts are retained.
- New pipelines get separate directories, preventing results from different commits from mixing.
- Downstream jobs can traverse all of `results/` to aggregate outcomes.

Do not use branch names as the sole path segment because branches can contain characters requiring escaping, can be renamed or deleted, and do not distinguish multiple pipelines on the same branch. GitLab-issued numeric pipeline and job IDs are far more stable.

## 6. Recording traceable metadata

Each matrix job should write a metadata file alongside its reports. Metadata identifies which combination, commit, image/service versions, and job URL produced the report.

Example using `jq` to generate JSON safely:

```bash
jq -n \
  --arg matrix_id "$MATRIX_ID" \
  --arg platform "$PLATFORM" \
  --arg node_version "$NODE_VERSION" \
  --arg db_image "$DB_IMAGE" \
  --arg project_id "$CI_PROJECT_ID" \
  --arg project_path "$CI_PROJECT_PATH" \
  --arg pipeline_id "$CI_PIPELINE_ID" \
  --arg pipeline_iid "$CI_PIPELINE_IID" \
  --arg job_id "$CI_JOB_ID" \
  --arg job_name "$CI_JOB_NAME" \
  --arg commit_sha "$CI_COMMIT_SHA" \
  --arg ref_name "$CI_COMMIT_REF_NAME" \
  --arg job_url "$CI_JOB_URL" \
  --arg pipeline_url "$CI_PIPELINE_URL" \
  '{
    matrix_id: $matrix_id,
    platform: $platform,
    node_version: $node_version,
    database_image: $db_image,
    project_id: $project_id,
    project_path: $project_path,
    pipeline_id: $pipeline_id,
    pipeline_iid: $pipeline_iid,
    job_id: $job_id,
    job_name: $job_name,
    commit_sha: $commit_sha,
    ref_name: $ref_name,
    job_url: $job_url,
    pipeline_url: $pipeline_url
  }' > "$RESULT_DIR/metadata.json"
```

`jq --arg` handles JSON string escaping, avoiding errors when branch or job names contain special characters. You can also include tool versions, image digests, test suite names, exit codes, runner descriptions, or timestamps if available and helpful for investigation. Never write tokens, passwords, private keys, or secret variable values into metadata.

Metadata should describe the exact artifact tested. If a job pulls an image from a registry, record the actual image digest rather than only a mutable tag like `latest`.

## 7. Example matrix pipeline with reports and metadata

The following example runs the same test suite across two Node versions and one PostgreSQL version. `ci/test-matrix.sh` is a project script accepting arguments and writing JUnit XML to the supplied path.

```yaml
stages:
  - test
  - report

matrix_tests:
  stage: test
  image: "node:${NODE_VERSION}-alpine"
  services:
    - name: "$DB_IMAGE"
      alias: db
  variables:
    DB_HOST: db
    DB_PORT: "5432"
  parallel:
    matrix:
      - MATRIX_ID: [linux-node20-pg16]
        PLATFORM: [linux]
        NODE_VERSION: ["20"]
        DB_IMAGE: [postgres:16]
      - MATRIX_ID: [linux-node22-pg16]
        PLATFORM: [linux]
        NODE_VERSION: ["22"]
        DB_IMAGE: [postgres:16]
  script:
    - apk add --no-cache jq
    - |
      case "$MATRIX_ID" in
        *[!a-z0-9-]*|'')
          echo "Invalid MATRIX_ID: $MATRIX_ID" >&2
          exit 2
          ;;
      esac

      RESULT_DIR="results/${CI_PIPELINE_ID}/${MATRIX_ID}/${CI_JOB_ID}"
      mkdir -p "$RESULT_DIR"

      jq -n \
        --arg matrix_id "$MATRIX_ID" \
        --arg platform "$PLATFORM" \
        --arg node_version "$NODE_VERSION" \
        --arg db_image "$DB_IMAGE" \
        --arg project_id "$CI_PROJECT_ID" \
        --arg pipeline_id "$CI_PIPELINE_ID" \
        --arg job_id "$CI_JOB_ID" \
        --arg commit_sha "$CI_COMMIT_SHA" \
        --arg job_url "$CI_JOB_URL" \
        '{matrix_id:$matrix_id, platform:$platform, node_version:$node_version,
          database_image:$db_image, project_id:$project_id, pipeline_id:$pipeline_id,
          job_id:$job_id, commit_sha:$commit_sha, job_url:$job_url}' \
        > "$RESULT_DIR/metadata.json"

      set +e
      ./ci/test-matrix.sh \
        --platform "$PLATFORM" \
        --node-version "$NODE_VERSION" \
        --database "$DB_IMAGE" \
        --junit "$RESULT_DIR/junit.xml" \
        > "$RESULT_DIR/test.log" 2>&1
      test_exit_code=$?
      set -e

      jq --arg exit_code "$test_exit_code" \
        '. + {test_exit_code: ($exit_code | tonumber)}' \
        "$RESULT_DIR/metadata.json" > "$RESULT_DIR/metadata.tmp"
      mv "$RESULT_DIR/metadata.tmp" "$RESULT_DIR/metadata.json"

      exit "$test_exit_code"
  artifacts:
    when: always
    paths:
      - results/
    reports:
      junit: "results/**/junit.xml"
    expire_in: 14 days

aggregate_matrix_results:
  stage: report
  when: always
  needs:
    - job: matrix_tests
      artifacts: true
  image: alpine:3.20
  script:
    - mkdir -p results summary
    - find results -type f -name metadata.json -print | sort
    - ./ci/summarize-matrix-results.sh results/ summary/
  artifacts:
    when: always
    paths:
      - summary/
    expire_in: 30 days
```

Key highlights:

- `MATRIX_ID` distinguishes combinations and is validated to contain only lowercase letters, digits, and hyphens.
- `CI_PIPELINE_ID` distinguishes pipelines; `CI_JOB_ID` distinguishes each job attempt.
- Metadata is written before running tests and updated with the exit code afterward.
- `artifacts: when: always` preserves reports and logs even when tests fail.
- `results/` paths differ across matrix jobs so downloading multiple artifacts causes no overwrites.
- The aggregation job uses `needs` to download artifacts from matrix elements; `when: always` allows summarizing even when test jobs fail.

This is a structural example; Node images, PostgreSQL services, package managers, and `ci/test-matrix.sh` arguments must match your real project. In production environments, pin images/services by digest if strict reproducibility is required. If installing `jq` in every job adds overhead, use a CI image that already bundles `jq` and needed tools.

## 8. Aggregating results without losing provenance

The aggregation job should generate a table or JSON index with one row per `MATRIX_ID` and one record per attempt. At minimum, include these fields:

| Field | Purpose |
|---|---|
| Matrix ID | Combination being tested. |
| Platform/runtime/database | Actual matrix variables. |
| Commit SHA | Source revision. |
| Pipeline ID/URL | Pipeline run. |
| Job ID/URL | Specific attempt and logs. |
| Exit code/status | Test outcome. |
| Artifact path | Location of reports/logs. |
| Image/package digest | Exact component tested. |

Example summary record:

```json
{
  "matrix_id": "linux-node20-pg16",
  "platform": "linux",
  "node_version": "20",
  "database_image": "postgres:16",
  "commit_sha": "abc123...",
  "pipeline_id": "81234",
  "job_id": "90127",
  "test_exit_code": 0,
  "job_url": "https://gitlab.example.com/group/project/-/jobs/90127",
  "artifact_path": "results/81234/linux-node20-pg16/90127/"
}
```

Never report only a raw summary like "7/8 tests passed". When a combination fails, reviewers must immediately know which runtime, platform, and database failed and jump straight to the exact job log.

## 9. Distinguishing matrix results and retries

When a matrix job is retried, GitLab creates a new execution with a new `CI_JOB_ID`. `MATRIX_ID`, `CI_PIPELINE_ID`, and `CI_COMMIT_SHA` still identify the same combination within the same pipeline and source revision.

| Situation | MATRIX_ID | Pipeline ID | Job ID |
|---|---|---|---|
| Initial run | `linux-node20-pg16` | `81234` | `90127` |
| Retry of same job | `linux-node20-pg16` | `81234` | `90188` |
| New pipeline on different commit | `linux-node20-pg16` | `81302` | `90240` |

Include `CI_JOB_ID` in the artifact path so two attempts do not overwrite each other when retaining both old and new results. Even if policy only keeps the final attempt's artifacts, still record the job ID in metadata so reports are never misattributed.

When analyzing flaky tests, preserve attempt history and retry status. Do not collapse a failed attempt and a subsequent passing attempt into a single untraced pass; record which attempt was final and why it was retried.

## 10. Using `needs:parallel:matrix` when depending on a specific element

A downstream job may need the output of a single matrix element rather than waiting for the entire matrix. `needs:parallel:matrix` lets you specify the exact combination to depend on.

```yaml
stages:
  - build
  - publish

build_images:
  stage: build
  parallel:
    matrix:
      - OS: [linux, windows]
        ARCH: [amd64, arm64]
  script:
    - ./ci/build-image.sh "$OS" "$ARCH"

publish_linux_amd64:
  stage: publish
  needs:
    - job: build_images
      parallel:
        matrix:
          - OS: linux
            ARCH: amd64
  script:
    - ./ci/publish-image.sh linux amd64
```

In `needs:parallel:matrix`, the order of identifiers must match the order of identifiers in the source job's `parallel:matrix` declaration. If you reorder `OS` and `ARCH` in the source job, update the order in the dependency accordingly. The specified dependency values must identify an exact matrix element.

If a downstream job needs all elements, you can declare `needs` on the matrix job without filtering `parallel:matrix`; in that case, store artifacts in separate paths as shown earlier to avoid overwrites. Mind artifact size limits and download only necessary files.

## 11. Avoiding job name and artifact collisions

Common issues typically come from names or paths that are not unique enough:

| Error | Cause | Prevention |
|---|---|---|
| Matrix job gets overwritten / element missing | Two combinations generate the same job name due to duplicate values or indistinguishable configs. | Ensure every combination has a unique name and unique `MATRIX_ID`. |
| Job name too long | Too many axes or long values; `needs` has a tighter name limit. | Shorten values, use compact codes; move long metadata into JSON. |
| Artifact loses files from other elements | Multiple jobs write to the same relative path when downstream downloads artifacts. | Include pipeline ID, matrix ID, and job ID in paths. |
| Report does not show which combination produced it | JUnit/XML/coverage file lacks metadata or uses a generic filename. | Store reports in matrix-specific directories alongside metadata. |
| Retry overwrites previous result | Artifact path contains only matrix ID, not job ID. | Add `CI_JOB_ID` when retaining multiple attempts. |
| Downstream downloads too many artifacts | `needs` pulls the entire matrix when only one combination is needed. | Use `needs:parallel:matrix` to select the exact element. |
| Summary report shows only final status | Script records only pass/fail and drops job URL, commit, and attempt. | Keep metadata records per job/attempt. |

## 12. Do not use dotenv as a matrix data store

`artifacts:reports:dotenv` is useful for passing a few environment variables from an earlier job to a later job. However, it is not suited for storing multiple independent matrix records.

If multiple matrix jobs export the same variable like `MATRIX_ID` in dotenv and a downstream job downloads all artifacts, colliding variable names can cause unexpected overwrites or precedence issues. Dotenv also represents lists of combinations, nested data, and attempt history poorly.

Instead, use:

- A dedicated `metadata.json` per matrix job to store configuration and provenance.
- Standard per-job JUnit XML, coverage XML, or reports.
- A JSON/CSV index generated by the aggregation job from every element's metadata.
- Dotenv only for values a downstream job needs as a single variable with a clearly defined source.

Never place secrets inside dotenv reports because artifacts can be downloaded according to project/job permissions.

## 13. Tracing in the GitLab UI

When investigating a matrix element, follow this path:

1. Open the pipeline via `CI_PIPELINE_ID` or `CI_PIPELINE_URL`.
2. Locate the child job by `MATRIX_ID` or the matrix values displayed in the job name.
3. Open the job via `CI_JOB_URL` or `CI_JOB_ID`.
4. Verify commit SHA, ref, runtime/database images, and metadata.
5. Download artifacts from that exact job attempt.
6. If retried, compare the job ID, exit code, and artifact path of each attempt.
7. If the failure occurs in only one element, rerun just that combination rather than the entire matrix when workflow policy allows.

The job URL links directly to logs and status; the pipeline URL shows the full graph. When reporting a failure, attach both URLs along with the matrix ID and commit SHA.

## 14. Large matrices and controlling scale

A matrix's job count is the product of value counts across axes within each mapping, summed across mappings. For example, 3 runtimes × 2 databases × 2 platforms produces 12 jobs. Increasing to 8 runtimes × 5 databases × 3 platforms creates 120 jobs.

Before expanding a matrix:

- Compute the expected number of combinations and check against GitLab limits.
- Prioritize combinations that represent real supported targets rather than all theoretical permutations.
- Separate a small smoke matrix for every commit and a full matrix on schedules/nightly runs where appropriate.
- Use `rules` or controlled child pipelines to run matrix groups on demand.
- Ensure the runner pool has enough concurrency and jobs do not hold resources longer than needed.
- Restrict artifacts/reports to files needed for debugging and auditing.
- Set appropriate `expire_in` values; important release outputs should reside in an artifact/registry system with its own retention.

`parallel:matrix` has a maximum limit of 200 jobs per job definition. Beyond count, watch job name lengths, total pipeline job counts, and downstream artifact/report processing capacity.

## 15. Recommended naming convention

A practical convention you can adopt:

```text
<platform>-<runtime><version>-<database><version>-<arch>
```

Examples:

- `linux-node20-pg16-amd64`
- `linux-node22-pg17-arm64`
- `windows-java21-mysql8-amd64`
- `macos-python312-sqlite`

You do not have to include every axis in the ID if it does not alter behavior. However, if two combinations can behave differently, the ID must distinguish them. Avoid generic names like `matrix-1` or `matrix-2` if matrix ordering may change; attribute-based IDs are far more stable.

## 16. Checklist before using matrices in a pipeline

- Every combination has a unique, readable `MATRIX_ID`.
- Matrix values are short, stable, and free of sensitive data.
- Job names stay within limits and do not collide after GitLab expands them.
- Combination count is calculated upfront and stays within the `parallel:matrix` limit.
- Metadata records project, pipeline, job, commit, matrix ID, and job URL.
- Artifact paths include pipeline ID, matrix ID, and job ID when retry history is needed.
- JUnit/coverage/logs are stored separately per element.
- Aggregation jobs download artifacts with unique paths to prevent overwrites.
- `needs:parallel:matrix` uses the exact identifier order of the source job.
- Dotenv is not used to merge multiple matrix records sharing variable names.
- Summary reports preserve status, exit code, and links to original jobs.
- Artifact retention matches debugging, review, and audit needs.

## 17. Key takeaways

`parallel:matrix` creates multiple child jobs from a single job definition; GitLab derives names from the base job and matrix values. For durable traceability, assign a unique `MATRIX_ID` to each combination alongside `CI_PROJECT_ID`, `CI_PIPELINE_ID`, `CI_JOB_ID`, `CI_COMMIT_SHA`, and `CI_JOB_URL`. Store reports and metadata in isolated paths keyed by pipeline, matrix, and job to avoid overwrites during artifact aggregation or retries. Use `needs:parallel:matrix` when downstream jobs need only one combination, and keep JSON/JUnit/coverage per job instead of merging records via dotenv. That way, every result can be traced from summary reports back to the exact combination, commit, pipeline, and execution attempt in GitLab.

## References

- [GitLab CI/CD YAML syntax: `parallel:matrix`](https://docs.gitlab.com/ci/yaml/#parallelmatrix)
- [GitLab CI/CD YAML syntax: `needs:parallel:matrix`](https://docs.gitlab.com/ci/yaml/#needsparallelmatrix)
- [GitLab predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
