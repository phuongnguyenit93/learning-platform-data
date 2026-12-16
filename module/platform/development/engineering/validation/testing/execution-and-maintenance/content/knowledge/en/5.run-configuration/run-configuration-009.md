# Creating a Test Run Identifier and Linking It to All Artifacts

A test run typically produces many types of evidence: individual test case results, JUnit or HTML reports, runner logs, screenshots, videos, network traces, performance metrics, and environment details. When a test fails, the team must trace this evidence back to the exact run, build, and configuration that produced it. If each tool saves files in its own way without a shared identifier, finding root causes can consume considerable time and risk mixing evidence from different runs.

**Test Run ID** provides a cross-cutting correlation key for a test execution. This identifier is generated before tests run, propagated to involved jobs and tools, written into results and artifact metadata, and then used to organize storage, queries, and traceability. Every artifact needs a clear link to the Test Run ID, along with finer details when the artifact belongs only to a specific suite, worker, test case, or attempt.

## 1. What Is a Test Run ID?

A Test Run ID is a unique identifier for a single orchestrated test execution. One test run may encompass multiple suites, jobs, shards, workers, and test cases. Those components share the same Test Run ID to indicate they belong to the same execution campaign.

For example, a pipeline runs regression across three environments. Each environment has its own job, yet all jobs are triggered from the same test request. They share the Test Run ID and have distinct Execution IDs to differentiate individual executions.

The identifier must satisfy these properties:

- **Unique:** never collides with another test run within the storage system's scope.
- **Stable:** remains unchanged throughout the run's lifecycle, even across multiple jobs or retries.
- **Filename-independent:** usable to locate artifacts even if files are renamed or moved to another system.
- **Propagatable:** runners, test frameworks, reporting systems, and artifact stores can receive and record this ID.
- **Secret-free:** never encodes tokens, passwords, personal data, or sensitive information into the ID.
- **Queryable:** stored as a dedicated field in metadata, test results, logs, and related defect records.

Do not use execution timestamps alone, branch names, or job names as a Test Run ID. Multiple runs can start at the same moment, on the same branch, or under the same job name. Those values are useful as metadata, but do not guarantee uniqueness.

## 2. Distinguishing ID Types Across the Testing Lifecycle

A testing system may involve multiple IDs. Each type needs a distinct responsibility so an overall campaign run is not confused with a single job run or a single test case.

| ID | Scope | Example Purpose |
|---|---|---|
| Test Run ID | One orchestrated test campaign execution | Link all suites, results, and artifacts of the run |
| Pipeline Run ID | One CI/CD pipeline execution | Trace back to the workflow or build that triggered testing |
| Build ID | One software build creation | Identify source code and artifacts under test |
| Execution ID | One specific job, suite, shard, or worker within a test run | Distinguish parallel execution branches |
| Attempt ID | One execution attempt of an execution or test case | Track retries without overwriting prior results |
| Test Case ID | Stable identifier of a test scenario | Track the same test across multiple runs |
| Result ID | One specific execution result record | Identify a test case's outcome within an attempt |
| Artifact ID | One specific evidence file or object | Retrieve reports, logs, screenshots, or traces |
| Trace ID | One linked chain of operations in an observability system | Trace requests across services in a test flow |

These IDs relate to one another without being interchangeable. For example, Build ID indicates which software was produced; Test Run ID indicates which campaign tested that software; Artifact ID points to a specific piece of evidence; Trace ID helps follow a request inside the application. Do not use Trace ID as Test Run ID, because a single test run can generate thousands of traces.

A common relationship structure:

```mermaid
flowchart TD
    R[Test Run ID] --> E1[Execution ID: UI suite]
    R --> E2[Execution ID: API suite]
    R --> E3[Execution ID: JVM suite]
    E1 --> A1[Attempt ID]
    E2 --> A2[Attempt ID]
    E3 --> A3[Attempt ID]
    A1 --> T1[Test Case Results]
    A2 --> T2[Test Case Results]
    A3 --> T3[Test Case Results]
    R --> M[Run Manifest]
    M --> F[Artifact IDs and locations]
```

The diagram shows one test run having multiple executions. Each execution can have multiple attempts; each attempt contains multiple test results and artifacts. In some tools, relationships are stored directly in a database or artifact index rather than instantiating exact objects matching the diagram.

## 3. Choosing How to Generate Test Run IDs

Test Run IDs should be generated at the highest orchestration layer before launching child suites or jobs. Child jobs receive the same ID from the orchestrator; never generate a fresh Test Run ID per test case or per worker.

### 3.1. Using UUIDs

Random UUIDs are simple, easy to implement, and minimally platform-dependent. Example:

```python
from uuid import uuid4

test_run_id = f"tr-{uuid4()}"
print(test_run_id)
```

The generated value takes the form `tr-xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`. Collision probability for random UUIDs is low enough for most test systems; if strict uniqueness is required, enforce unique constraints in storage and handle collisions on record creation.

### 3.2. Using ULIDs or Time-Ordered UUIDs

ULIDs or time-ordered UUID versions are convenient for querying and partitioning data by time. Whichever format is chosen, use a standard library implementation rather than ad-hoc concatenation of timestamps and random numbers.

### 3.3. Combining a Readable Prefix with a Unique Suffix

Prefixes like `tr-` or a short business domain tag help operators recognize a test run identifier. The prefix aids readability only; the unique portion ensures collision avoidance. Avoid embedding emails, usernames, customer names, or branches that might contain sensitive details.

### 3.4. Do Not Use Timestamps as Unique IDs

Timestamps help with sorting and timing, but two pipelines can start within the same second or millisecond. Machine clocks can also drift. Store `created_at` separately in UTC format and use a truly unique ID as the correlation key.

## 4. Defining Test Run Boundaries and Handling Retries

Before implementing, the team must agree on what constitutes a single test run. Clear conventions keep reporting systems from merging unrelated runs or losing retry history.

A practical convention could be:

- One orchestrator campaign launch creates one new Test Run ID.
- Suites, jobs, shards, and workers launched in that campaign share the Test Run ID.
- Each job or suite gets its own Execution ID.
- Each retry creates a new Attempt ID while keeping links to the original Test Run ID and Execution ID.
- If a user relaunches the entire campaign, create a new Test Run ID and optionally record `parent_run_id` pointing to the prior run.

Example: `TR-A` runs three suites. The API suite fails on its first attempt due to a runner disconnect. When retrying only the API suite, the retry still belongs to `TR-A`, keeps the API suite's Execution ID, and gets a new Attempt ID. If an operator reruns full regression on a new build, that campaign creates `TR-B`, optionally recording `parent_run_id: TR-A` to capture the relationship between the two campaigns.

Do not overwrite old attempt artifacts or results when retrying. The old attempt is evidence of what happened; the new attempt is evidence of the subsequent try. If the CI tool automatically generates a pipeline attempt ID, save it as metadata and map it to the testing system's Test Run ID convention.

## 5. Generating and Propagating IDs Across the Execution Flow

The orchestrator should generate the Test Run ID once and pass it to all participating components. Propagation can occur via environment variables, CLI arguments, job metadata, context objects, or headers in test requests.

Common field names:

| Field | Role |
|---|---|
| `TEST_RUN_ID` | Shared ID of the entire execution campaign |
| `TEST_EXECUTION_ID` | ID of a suite, job, shard, or worker |
| `TEST_ATTEMPT_ID` | ID of the current attempt |
| `TEST_CASE_ID` | Stable ID of the test case running |
| `PIPELINE_RUN_ID` | ID of the CI/CD workflow launching the campaign |
| `BUILD_ID` | ID of the build under test |

Example snippet creating the ID in an orchestrator and passing it to a child process:

```python
import os
import subprocess
from uuid import uuid4

test_run_id = f"tr-{uuid4()}"
child_env = os.environ.copy()
child_env["TEST_RUN_ID"] = test_run_id

subprocess.run(
    ["pytest", "tests/"],
    env=child_env,
    check=False,
)
```

In this example, the test process receives the same `TEST_RUN_ID` via the environment. For multiple jobs across multiple machines, the orchestrator must store the ID in pipeline metadata and pass the exact same value to every job. Never generate independent IDs per job if they belong to the same test run.

### 5.1. Passing IDs to the Test Framework

The test framework can read environment variables or receive a fixture/context. Every test result should record Test Run ID, Execution ID, Attempt ID, and Test Case ID. If the framework supports test start/finish hooks, use hooks to attach metadata consistently rather than requiring every test to log it manually.

### 5.2. Passing IDs Through Requests to the Application

For APIs or distributed systems, Test Run ID can be passed in an accepted header or metadata field, such as `X-Test-Run-ID`. Use only agreed internal headers; never overwrite standard headers or send test IDs to production endpoints not designed to accept testing metadata.

If requests are tracked via distributed tracing, keep Trace ID and Test Run ID as separate fields. Trace ID tracks a single request or operation chain; Test Run ID groups many requests, test cases, and artifacts within one run. Do not repurpose Test Run ID as Trace ID if tracing systems require different formats and lifecycles.

### 5.3. Attaching IDs to Structured Logs

Logs should carry separate identifier fields for querying:

```json
{
  "timestamp": "2026-12-11T10:15:30.125Z",
  "level": "ERROR",
  "message": "Checkout assertion failed",
  "test_run_id": "tr-6d5f9f72-9b8e-4e3a-92f0-2d1b3f9a8c10",
  "execution_id": "exec-api-01",
  "attempt_id": "attempt-02",
  "test_case_id": "TC-CHECKOUT-014",
  "build_id": "build-1842",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

The example above illustrates required fields. Logs may be emitted as JSON, structured events, or other formats, provided the IDs are independently queryable rather than concatenated into a hard-to-parse string.

## 6. Creating a Manifest to Link Artifacts

A manifest is an index record describing artifacts belonging to a test run. Every artifact should have a unique ID or reference, type, storage location, creation timestamp, associated execution/attempt, and checksum if integrity verification is needed.

Common artifact types:

- Test results: JUnit XML, JSON reports, test management exports, or per-case results.
- Summary reports: HTML reports, summaries, coverage reports, or quality gate outcomes.
- Logs: test runner, application, browser console, JVM, container, and dependency service logs.
- UI evidence: screenshots, videos, downloaded files, or failure state captures.
- Diagnostic data: network traces, HAR files, distributed traces, thread dumps, heap dumps, or core dumps when appropriate.
- Non-functional results: performance metrics, benchmarks, resource profiles, and security scan reports.
- Environment metadata: browser/OS/JDK versions, runner image digests, resolved configuration, seed/fixture versions, and service statuses.

Not every artifact type needs to be generated on every run. The manifest must reflect what was actually created, along with missing or not-applicable statuses if policy requires. Never create dummy paths merely to pad the artifact list.

Example JSON manifest:

```json
{
  "schema_version": "1.0",
  "test_run_id": "tr-6d5f9f72-9b8e-4e3a-92f0-2d1b3f9a8c10",
  "parent_run_id": null,
  "created_at": "2026-12-11T10:00:00Z",
  "finished_at": "2026-12-11T10:18:42Z",
  "status": "COMPLETED_WITH_FAILURES",
  "source": {
    "pipeline_run_id": "ci-92841",
    "build_id": "build-1842",
    "commit": "7f3c2a1",
    "artifact_digest": "sha256:<digest>"
  },
  "environment": {
    "profile": "staging",
    "browser": "Chromium <resolved-version>",
    "os_image": "<runner-image-digest>",
    "jdk_runtime": "<resolved-jdk-version>"
  },
  "artifacts": [
    {
      "artifact_id": "art-junit-api",
      "type": "junit-report",
      "uri": "<artifact-store>/tr-6d5f9f72-9b8e-4e3a-92f0-2d1b3f9a8c10/api/junit.xml",
      "execution_id": "exec-api-01",
      "attempt_id": "attempt-01",
      "sha256": "<checksum>"
    },
    {
      "artifact_id": "art-checkout-shot",
      "type": "screenshot",
      "uri": "<artifact-store>/tr-6d5f9f72-9b8e-4e3a-92f0-2d1b3f9a8c10/api/screenshots/checkout-failure.png",
      "execution_id": "exec-api-01",
      "attempt_id": "attempt-01",
      "test_case_id": "TC-CHECKOUT-014",
      "sha256": "<checksum>"
    }
  ]
}
```

Values in the example illustrate structure only. `uri` must point to the real location in the artifact store; checksums must be computed from the stored file contents. `finished_at` may be absent in an in-progress manifest and populated only upon completion.

### 6.1. Why Are Checksums Needed?

Filenames and paths indicate location, yet do not verify whether content was altered or corrupted during transit. SHA-256 can verify that a retrieved file matches the generated file. Checksums do not replace digital signatures or access control, yet detect content tampering or corruption and aid artifact reconciliation.

### 6.2. An Artifact Can Relate to Multiple Tests

A suite-wide video or log may hold evidence for multiple test cases. In that case, link the artifact to the Test Run ID and Execution ID; optionally add a list of Test Case IDs or timestamp ranges if supported by tooling. For a screenshot belonging to one test, add Test Case ID and Attempt ID. Do not duplicate files if a shared artifact can be safely referenced from multiple results.

## 7. Organizing Artifact Paths and Names

Storage paths should allow locating every artifact of a test run without relying on individual filenames. Reference structure:

```text
test-runs/
  tr-6d5f9f72-9b8e-4e3a-92f0-2d1b3f9a8c10/
    manifest.json
    metadata/
      environment.json
      matrix.json
      configuration-redacted.json
    executions/
      exec-ui-01/
        attempt-01/
          junit.xml
          runner.log
          screenshots/
          videos/
      exec-api-01/
        attempt-01/
          junit.xml
          application.log
          traces/
    summary/
      report.html
      results.json
```

Directories and filenames here are examples. When using object storage or test management systems, physical directory structures like this may not exist. What matters is that every artifact has a stable reference and is searchable backwards by Test Run ID.

Do not cram all metadata into filenames. Filenames should be short and readable; attributes like browser, JDK, test case, attempt, and checksum belong in manifests or separate metadata. Avoid special characters, unnecessary spaces, and personal info in object keys.

## 8. Linking Test Results, Defects, and Evidence Management Systems

Test Run ID is valuable when used consistently everywhere traceability is needed. A test result should link to:

- Test Run ID and Execution ID.
- Attempt ID and Test Case ID.
- Build ID, commit, and artifact digest.
- Matrix ID/revision or resolved environment configuration.
- Outcome, start/end timestamps, and status.
- Related artifacts such as reports, logs, screenshots, or traces.
- Defect ID or incident ID if an issue was discovered.

When filing a defect, record Test Run ID, Test Case ID, build, environment, and links to evidence. Once the defect is fixed, reruns on a new build should create a new test run or follow the team's rerun convention, then link verification results back to the original defect. That lets reviewers compare discovery, fix, and verification runs.

If using a test management system, store Test Run ID as a filterable and searchable field. If using CI reports, attach the ID to properties or metadata of each testcase. If artifacts live across multiple systems, the manifest acts as the central index holding reference URIs or IDs.

## 9. Managing Test Run Lifecycle and Status

The Test Run ID is created prior to execution and persists until data is archived or retention expires. Test run status should reflect orchestration status, not merely test pass/fail counts.

A simple lifecycle:

1. **Created:** create the run record, ID, and initial metadata.
2. **Prepared:** verify build, environment, configuration, and test suite are ready.
3. **Running:** executions and test cases are executing; artifacts are produced incrementally.
4. **Finalizing:** collect results from jobs, compute checksums, build the manifest, and verify completeness.
5. **Completed:** execution finished and artifacts are stored per convention.
6. **Completed with failures:** execution finished, but tests failed or quality gates did not pass.
7. **Blocked/Aborted:** could not continue or was canceled; the manifest must still record the reason and collected evidence.

Actual status names may vary by tool. Separate orchestration state (run status) from quality outcome (test outcome). A test run can technically complete while having many failed tests. A blocked test run may lack enough results to assess quality.

### 9.1. Preventing Orphan Artifacts

Orphan artifacts are files or objects created without links to a Test Run ID or manifest. They are hard to find, prone to accidental deletion, and can waste storage. Pipelines should verify that:

- Every uploaded artifact has a Test Run ID.
- Every artifact in the manifest has an existing URI or ID.
- Every URI's metadata matches its corresponding run, execution, and attempt.
- Summary reports reference only results belonging to the right run.
- Artifacts are never overwritten by retries or other test runs.

If a job is canceled before uploading artifacts, record the missing artifacts if that affects completion criteria. An `always` step or CI equivalent can collect final logs, yet avoid marking the status as completed when finalization failed.

## 10. Security, Access Control, and Retention Periods

Test artifacts can contain sensitive data: tokens in headers, emails, customer data, session details, request/response bodies, or UI screenshots. Attaching a Test Run ID makes evidence faster to locate, but does not automatically make evidence safe.

Apply these principles:

- Use synthetic or anonymized data in test environments.
- Mask tokens, passwords, cookies, private keys, and credentials before saving logs or reports.
- Do not put secrets into Test Run IDs, filenames, object keys, or public metadata.
- Restrict artifact read permissions by role and business need.
- Use encrypted transit and storage per organizational policy.
- Set retention periods matching testing goals, audit requirements, and storage capacity.
- Log access or download history if required by evidence systems.
- Upon expiration, delete or anonymize artifacts per approved procedures; keep minimal metadata if needed for traceability.

Files like HARs, videos, heap dumps, or core dumps can contain more data than expected. Collect them only when needed for investigation and store them in areas with proper access control.

## 11. Complete Example Flow for Generating and Linking Artifacts

Suppose a pipeline launches a regression suite covering UI, API, and Java backend. An implementation flow can proceed as follows:

1. Orchestrator generates the Test Run ID and creates a `Created` record while logging Pipeline Run ID, Build ID, commit, and Matrix revision.
2. Orchestrator passes Test Run ID to three jobs. Each job generates its own Execution ID and first Attempt ID.
3. Jobs verify actual browser/OS, JDK, profile, and artifact digest. Environment metadata is written to the manifest or a dedicated environment file.
4. Test frameworks write Test Run ID, Execution ID, Attempt ID, and Test Case ID into each test result.
5. Runners save JUnit reports, logs, screenshots, videos, or traces under the right execution and attempt. Files upload to the artifact store with stable URIs.
6. When a test fails, reports record Result ID, Test Case ID, logs, and relevant screenshots. Filed defects reference Test Run ID and these artifacts.
7. If a job retries, preserve Test Run ID, create a new Attempt ID, and store artifacts under the new attempt branch.
8. When all jobs finish, the finalize step collects results, verifies artifacts, computes checksums, and produces the final manifest.
9. Orchestrator updates run status, aggregated outcomes, and manifest link in the test management system.

Consequently, starting from a single Test Run ID, an investigator can navigate to each execution, test case, attempt, defect, and artifact without guessing filenames or creation times.

## 12. Common Pitfalls and Prevention

| Pitfall | Consequence | Prevention |
|---|---|---|
| Generating separate IDs inside each job of the same campaign | Cannot group results into one test run | Generate ID in the orchestrator and pass it to all child jobs |
| Using timestamp or branch as unique ID | May collide or fail to distinguish runs | Use UUID/ULID and store timestamp/branch as metadata |
| Reusing Test Run ID for a brand-new full run | Mixes evidence and outcomes across two campaigns | Create a new run ID, linking via `parent_run_id` when needed |
| Overwriting reports on retry | Loses evidence of previous attempts | Create a new Attempt ID and store artifacts separately |
| Putting ID only in folder names | Results in reports or logs cannot be queried independently | Store ID as a metadata field in results, logs, and manifests |
| Lacking a central manifest | Hard to tell which artifacts exist or are missing | Build a manifest and verify URIs/checksums during finalization |
| Leaving artifacts without Test Run ID | Orphaned evidence, hard to trace | Require ID metadata when uploading artifacts |
| Mixing Trace ID with Test Run ID | Cannot distinguish a single request from the entire campaign | Store both IDs separately and pass each for its intended purpose |
| Saving logs containing secrets or personal data | Raises risk of leaking data via artifact stores | Redact data and restrict access permissions |
| Skipping post-upload artifact checks | Manifest may point to missing or corrupted files | Verify existence, checksums, and metadata before completing |

## 13. Test Run ID Implementation Checklist

- [ ] Boundaries of a test run are clearly defined.
- [ ] A unique, stable ID generation mechanism is chosen.
- [ ] ID is created once in the orchestrator before launching jobs.
- [ ] Every suite, job, shard, and worker in the same run receives the same Test Run ID.
- [ ] Execution ID and Attempt ID are managed separately.
- [ ] Retries preserve run/execution links while creating a new attempt.
- [ ] New full runs create a new Test Run ID and link parent if needed.
- [ ] Individual test results record Test Run ID, Test Case ID, and associated attempt.
- [ ] Logs and request metadata are queryable by Test Run ID.
- [ ] Artifacts carry an Artifact ID or stable reference, URI, and linking metadata.
- [ ] Manifests record build, commit, environment, configuration, and artifact list.
- [ ] Checksums are verified when policy requires integrity.
- [ ] Evidence is linked with defects and test management systems.
- [ ] Pipelines check for orphan artifacts, missing files, and mismatched metadata.
- [ ] Logs and artifacts are sanitized of secrets, access-controlled, and assigned retention periods.

A Test Run ID delivers real value only when generated consistently and carried throughout the entire execution lifecycle. When results, logs, configurations, environments, and artifacts share the same correlation key, teams can reproduce runs, investigate failures faster, compare attempts, and clearly prove which build was tested with which evidence.
