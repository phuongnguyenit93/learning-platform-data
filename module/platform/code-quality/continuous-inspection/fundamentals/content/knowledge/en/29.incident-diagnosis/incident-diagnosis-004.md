# Report Mismatches Source or Bytecode of the Scanned Commit

A code quality inspection report is trustworthy only when its results are produced from the exact version of source code the team intends to evaluate. In a pipeline, the commit is checked out, source is built, bytecode is produced, the scanner runs, and the report is stored across multiple steps. If any step uses a workspace, artifact, or metadata from another commit, the report can point to nonexistent lines, detect already-fixed issues, miss new issues, or produce non-reproducible results.

This incident typically appears as a report mismatching the source or bytecode of the scanned commit. For example, a PR checks a new commit while the scanner reads class files from a previous build; a coverage report is produced from tests run on an older revision; the scanner analyzes sources in the current checkout while loading bytecode from a cached directory; or CI sends the wrong commit SHA to the analysis platform. Individual components may all succeed, yet they no longer describe the same revision.

To diagnose this, trace the entire provenance chain: which commit was checked out, which sources were built, which compiler and dependencies were used, which bytecode was produced, which inputs the scanner read, which analysis run the report belongs to, and which SHA the platform associated with the report. Once the point of divergence is identified, regenerate results from a clean checkout and verify that sources, bytecode, and reports belong to a single revision.

## Why Can Source and Bytecode Mismatch?

Source code is the input developers review and modify. Bytecode or compiled artifacts are compilation outputs that scanners may use to understand types, symbols, call graphs, or data flow. These two forms of data are directly related but not identical. Bytecode depends on source, compiler, compiler flags, dependencies, annotation processors, generated sources, and post-compile transforms.

A pipeline can enter an inconsistent state when:

- Checking out a new commit while retaining the build directory from a previous commit.
- Building only changed parts while other modules' class files remain stale.
- Running the scanner before the build finishes.
- The analysis job downloading artifacts from another pipeline or from a cache not keyed by commit.
- Build and scan running in separate workspaces while passing the wrong path.
- One job generating a coverage report from old tests while another job scans new sources.
- CI sending the wrong branch or commit SHA to the server.
- Checking out sources at commit A while building bytecode from commit B.
- Generated sources or bytecode enhancements being produced under a different configuration.
- Scanner receiving source paths and binary paths belonging to two different projects/modules.

These errors may not fail the pipeline. The scanner can still read files and emit a report, yet locations, finding statuses, coverage, or semantic analysis accuracy may be wrong.

## Distinguishing Revision Types in an Analysis Run

Before investigating, agree on the relevant revisions. In PR pipelines, they are not always identical:

- **Checkout revision:** the actual commit checked out into the job's workspace.
- **Head SHA:** the latest commit on the PR source branch.
- **Base SHA:** the commit on the target branch at the time of analysis.
- **Merge base:** the common ancestor commit used to determine changes.
- **Synthetic merge SHA:** a temporary commit created by the CI platform to test branch integration.
- **Build revision:** the revision of sources used to produce artifacts.
- **Analyzed revision:** the revision recorded by the scanner or platform for the analysis run.
- **Report revision:** the revision that a report—such as coverage, test results, or SARIF—actually represents.

A PR may be checked out as a synthetic merge commit. In that case, head SHA and analyzed revision can legitimately differ. What matters is that the pipeline records the relationship between them and ensures build, scan, and test reports all use the intended revision.

Do not record only the branch name. Branches can be updated, rebased, or force-pushed while a pipeline is running. A full commit SHA is a much more precise identifier for correlating results.

### Example Revision Metadata

~~~yaml
scm:
  repository: commerce-platform
  source_branch: feature/payment-validation
  target_branch: main
  head_sha: 4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6
  base_sha: 8b12f0a1d2c3e4f5a6b7c8d9e0f1a2b3c4d5e6f7
  merge_base_sha: 8b12f0a1d2c3e4f5a6b7c8d9e0f1a2b3c4d5e6f7
  checkout_sha: 4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6
  build_sha: 4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6
  analyzed_revision: 4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6
  coverage_report_sha: 4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6
~~~

The values above illustrate structure only. In real systems, capture SHAs from checkout and CI provider metadata; never fabricate or guess SHAs.

## Common Symptoms

Reports mismatching source or bytecode can be recognized by signs such as:

| Symptom | Likely relation |
|---|---|
| Finding points to a nonexistent line | Source and report belong to different revisions, or line mapping is wrong |
| Already-fixed finding still appears on new commit | Scanner uses stale bytecode, stale cache, or old analysis results |
| New finding does not appear despite source changes | Module not built/scanned, stale bytecode, or wrong scope |
| Scanner reports missing class, symbol, or type | Bytecode absent, wrong module, or incomplete classpath |
| Source analysis and binary analysis give unusual differences | Source/binary from different revisions or different compiler inputs |
| Coverage jumps/drops abruptly with unchanged tests | Coverage report belongs to another commit or old report reused |
| PR annotation appears on wrong file/line | Mismatched report revision, diff revision, or source path mapping |
| Results differ between two runners | Different workspace, cache, artifacts, or CI variables |
| Rerunning same commit makes finding disappear | Unclean build, unstable dependencies, or unstable input artifacts |
| Report attached to SHA other than checked-out commit | Wrong SCM metadata or scanner picked up wrong branch/PR context |

A single symptom alone is insufficient to pinpoint the cause. For instance, a finding pointing to the wrong line could also stem from the compiler omitting debug line information, generated code mapping, or wrong source maps. Cross-check revisions, artifacts, and locations before modifying configuration.

## Provenance Chain to Trace

An analysis run can be modeled along this chain:

~~~text
Git event
  -> checkout revision
  -> source workspace
  -> build inputs
  -> compiled bytecode/artifacts
  -> tests and coverage reports
  -> scanner inputs
  -> analysis run
  -> uploaded report
  -> server-side project/branch/PR association
~~~

Each arrow is a point where drift can occur. Record metadata at each step to know whether all inputs belong to the same revision.

### Information to Retain at Each Step

| Step | Evidence to retain |
|---|---|
| Git event | Repository, event ID, branch, PR/MR ID, head/base SHA |
| Checkout | Checkout SHA, working directory, working tree state |
| Source | Commit SHA, file list or source manifest, generated code state |
| Build | Build ID, build command, compiler/runtime, build status, dependency snapshot |
| Bytecode | Artifact ID, module, output path, build SHA, checksum if needed |
| Test | Test run ID, test suite, revision, pass/fail/skip status |
| Coverage | Report ID, generator version, revision, scope, report status |
| Scanner | Scanner version, analysis ID, source/binary paths, project key, branch/PR context |
| Upload | Artifact checksum, upload status, server task/analysis ID |
| Server result | Analyzed revision, branch/PR association, timestamp, quality gate status |

It is not always necessary to store full source or bytecode inside the manifest. Usually identifiers, paths, checksums, and provenance suffice to link to artifacts retained per policy.

## Ordered Diagnostic Process

When a mismatch is detected, investigate from the origin revision down to the final report. Do not start by clearing caches or randomly rerunning the scanner, as that can destroy evidence from the failing run.

### Step 1: Record the Problematic Analysis Run

Collect:

- Analysis ID or task ID on the platform.
- Pipeline ID, job ID, and attempt number.
- Repository and project key.
- Branch, PR/MR ID, and commit SHA shown by the report.
- Scanner version and run timestamp.
- Links to logs, SARIF, coverage report, and build artifacts.
- Run status: complete, partial, failed, canceled, or error.

Preserve original reports and logs before rerunning. If the pipeline retries or generates a new report, do not overwrite old artifacts.

### Step 2: Confirm the Actual Commit in the Workspace

Check the commit checked out by the job. In Git, you can run these commands inside the pipeline workspace:

~~~bash
git rev-parse HEAD
git status --short
git log -1 --format=%H
~~~

The resulting SHA must match the checkout revision recorded in pipeline metadata. If the working tree has uncommitted changes, determine whether they are valid generated files, pipeline-applied patches, or unexpected mutations.

For PRs, also compare head SHA and base SHA from the event payload. If CI checks out a synthetic merge commit, record that SHA and do not automatically treat its difference from head SHA as an error.

### Step 3: Inspect the Source Workspace

Confirm the scanner reads the directory containing sources from the verified checkout:

- Is the working directory the expected repository root or module root?
- Are source paths passed from an old CI variable?
- Do modified files exist in the workspace?
- Are there multiple checkouts or submodules with the same name?
- Were files copied from another workspace?
- Are there generated sources produced from another revision?
- Do exclusions accidentally drop files needing analysis?

In a monorepo, check each module. Two modules might share the same build directory name while sitting in different checkouts or workspaces.

### Step 4: Confirm Build Revision

The build must run on the verified source workspace. Inspect build logs, task graphs, checkout SHAs, and artifact creation timestamps.

If the build runs in a different job, confirm the artifact was created from the same revision. Do not rely solely on artifact names or branch labels; use metadata such as commit SHA, pipeline ID, and checksums.

### Step 5: Inspect Bytecode and Classpath

If the scanner requires bytecode, verify:

- Output directory belongs to the right module.
- Class files were created in the current build.
- No stale class files from earlier builds remain in the output directory.
- Classpath and dependencies match the build.
- Scanner receives the right binary path.
- Dependent modules were built at the appropriate revision.
- Compiler flags and language target are recorded.

Check metadata files, creation times, and artifact checksums. Timestamps are only supporting signals, not strong proof, because caching, copying, or clock skew can distort times. For strict verification, generate checksums or an artifact manifest after building.

### Step 6: Inspect Test and Coverage Reports

Coverage reports must be produced by test runs on the same revision and corresponding binaries. Check:

- Did the test job check out the same SHA?
- Was the report generated after tests completed?
- Was the report fetched from the current pipeline's artifacts?
- Does the report path point to an old workspace or cache?
- Do source paths in the report match the checkout?
- Was the report merged with data from another module/revision?

If tests and scans run in separate parallel jobs, enforce explicit artifact dependencies. Never let the scanner read reports from a shared directory that another job could overwrite.

### Step 7: Inspect Scanner Invocation

Read the resolved scanner command or build plugin configuration:

- Is the project key right?
- Are source and binary paths right?
- Does branch/PR metadata match the event?
- Are report paths right?
- Is the scanner reading the config file in the expected working directory?
- Are CLI flags or environment variables overriding file values?
- Is incremental analysis or caching enabled in a way that skips new data?

If logs do not show effective configuration, generate a sanitized manifest before running to record input values and their sources. Never print tokens or secrets.

### Step 8: Verify the Revision Recorded by the Server

After the scanner uploads the report, check the analysis ID/task ID and metadata returned by the server:

- Project and branch updated.
- PR/MR ID if analyzing a PR.
- Recorded revision/commit SHA.
- Report processing timestamp.
- Whether the scanner task completed.
- Whether a newer report overwrote or updated the same branch.

If the server records a SHA different from checkout/build SHA, inspect SCM parameters and CI provider integration. If the server receives the right SHA yet findings still point to wrong lines, investigate bytecode/source mapping and debug metadata next.

## Common Causes and Verification Steps

### 1. Stale Build Output Remaining in the Workspace

This occurs frequently when runners reuse workspaces. Sources are updated, yet old class files stay in the output directory. An incremental build may not delete classes that no longer correspond to current sources.

Signs:

- Findings persist after source fixes.
- Class files have timestamps predating current checkout/build.
- Build logs compile only a subset of modules.
- Running a clean build changes results.

How to handle:

1. Preserve old artifacts and logs for investigation.
2. Identify affected output directories and modules.
3. Run a clean build in an isolated workspace.
4. Compare old and new bytecode checksums.
5. Run the scanner on the new binaries and verify findings.
6. Configure clean/rebuild for jobs requiring complete results.

You do not necessarily have to clean the entire repository in every pipeline if the build system has reliable incremental builds. However, when stale artifacts are suspected, run a clean build test to rule it out.

### 2. Artifact Downloaded from Another Pipeline or Commit

A pipeline may download artifacts using generic names such as latest, branch, or build-success. If another pipeline finishes later, the downloaded artifact may not belong to the commit being scanned.

Signs:

- Artifact name matches, yet commit metadata mismatches.
- Artifact build ID differs from the current pipeline.
- Two jobs on the same branch run concurrently.
- Coverage report or bytecode checksum differs from the corresponding build.

How to handle:

- Name artifacts with pipeline ID and commit SHA.
- Pass specific artifact IDs instead of using latest.
- Embed revision metadata in a manifest.
- Verify checksums after download.
- Reject missing or wrong-revision artifacts.

### 3. Scanner Runs Before Build Completes

If the scan job does not depend on the build job or compile task, the scanner may read old class files or an empty directory.

Signs:

- Scanner start timestamp precedes build finish.
- Build and scan run in parallel without artifact dependencies.
- Scanner logs report missing classes or incomplete binary paths.

How to handle:

- Declare dependencies across build, test, coverage, and scan jobs.
- Consume artifacts published after a successful build.
- Inspect the job graph, not just visual YAML ordering.
- Fail preflight if required build artifacts do not exist or have the wrong revision.

### 4. Source and Binary Paths Belong to Different Modules

In a monorepo or multi-module build, a source root parameter might point to module A while the binary path points to module B's output.

Signs:

- Findings name classes that do not exist in the opened module's sources.
- Scanner reports missing symbols or types.
- Identical filenames appear across multiple modules.
- Results are wrong only for certain modules.

How to handle:

- Store module ID alongside source path and binary path.
- Use build plugins carrying project/module metadata where appropriate.
- Check source-to-binary mapping per module.
- Avoid broad wildcards if they pick up classes from multiple modules or revisions.
- Verify dependency graph and classpath.

### 5. Wrong Branch or Commit Metadata Passed

The scanner may analyze the right sources yet send the wrong branch or SHA to the server. Then the report attaches to another branch/PR or new-code baselines are miscalculated.

Signs:

- Analysis appears on an unexpected project or branch.
- Server records a commit SHA different from checkout.
- PR annotations do not match the current diff.
- New-code issue counts are anomalous.

How to handle:

- Use metadata from the CI provider's current event.
- Avoid manually constructing branch names from strings that could be escaped or truncated.
- Check head/base/merge-base according to pipeline type.
- Verify server-side analysis metadata after upload.

### 6. Shallow Clone or Missing SCM History

A shallow checkout may lack the history needed to compute blame, merge base, or changes across revisions. This can distort new-code classification or commit-finding linkage.

Signs:

- Scanner logs warn of missing blame/SCM data.
- Baseline branch cannot be found.
- PR analysis treats all code as new code or fails to identify changed lines.

How to handle:

- Fetch sufficient history per scanner requirements.
- Fetch the base branch or baseline revision.
- Verify the merge base exists in the local repository.
- Verify blame data on relevant files.

Not every analysis needs a full clone. Fetch the amount of history required by the tool and note if SCM metadata is incomplete.

### 7. Generated Sources or Code Transformations

Some projects generate code from schemas, annotation processors, protocol compilers, transpilers, or bytecode enhancement. Sources read by the scanner may be generated files, while bytecode is produced after another transformation step.

Signs:

- Findings point into generated files or line mappings without corresponding sources.
- Bytecode contains classes/methods absent from checked-out sources.
- Results change when generators or annotation processors run.

How to handle:

- Clearly distinguish original sources from generated sources.
- Record generator version and input schemas.
- Run generation before compilation per build lifecycle.
- Save generator outputs or checksums when reproducibility is needed.
- Configure exclusions deliberately, avoiding accidentally excluding code needing inspection.
- Use tool-supported source maps or mappings if findings should appear on original sources.

### 8. Different Compiler or Build Flags

Bytecode can differ despite identical source SHAs if compiler version, target level, optimization, annotation processors, or build profiles differ.

Signs:

- Local and CI produce different bytecode from the same commit.
- Certain warnings or symbols appear in only one environment.
- Compiler/runtime versions in logs mismatch.

How to handle:

- Lock compiler and build tool versions.
- Use wrappers or container images with fixed versions/digests.
- Record compiler flags and build profiles.
- Check dependency locks and annotation processors.
- Rebuild bytecode from a clean checkout to compare.

### 9. Cache Not Keyed by Inputs

Caches can hold build outputs, dependencies, or reports. If the cache key omits essential factors, the pipeline may restore stale artifacts.

Signs:

- Errors happen only on cache hits.
- Running with cache disabled gives different results.
- Cache key depends only on branch or job name.

How to handle:

- Include commit, lockfile, compiler version, and relevant build configuration in the cache key.
- Separate dependency caches from build outputs if lifecycles differ.
- Do not cache commit-specific reports without binding them to revision.
- Keep a clean-run path for verification when suspecting cache issues.

### 10. Reused or Mis-merged Reports

Coverage, test reports, or SARIF files may be downloaded from old artifacts or merged from multiple jobs. Without provenance checks, a report can represent a different revision.

Signs:

- Report timestamp or generator run does not match pipeline.
- Report references file paths/modules absent from the checkout.
- Report checksum stays unchanged despite source/test changes.

How to handle:

- Attach revision and run ID to the report manifest.
- Merge reports only from jobs on the same commit and expected scope.
- Fail or mark partial when a module is missing.
- Keep original reports prior to merging for traceability.

## Checking Source and Bytecode in Practice

Specific steps depend on language and build tool. The goal is to confirm sources, compiled artifacts, and scanner inputs come from a single build.

### Checking Repository and Working Tree

~~~bash
git rev-parse HEAD
git status --short
git diff --exit-code
~~~

If the pipeline intentionally applies patches or generates files before building, record the patches and workspace state. Never assume checkout SHA alone describes all sources if the working tree was modified.

### Checking Build Outputs

For a Java project using Maven, one test can be:

~~~bash
./mvnw clean verify
~~~

With Gradle:

~~~bash
./gradlew clean build
~~~

These commands are examples. Use the project's standard tasks and ensure they produce all bytecode/test reports the scanner requires. If the build has multiple modules, verify all in-scope modules are processed.

### Inspecting Class Files

In JVM projects, suitable tools such as javap can inspect generated classes:

~~~bash
javap -classpath target/classes -c -l com.example.PaymentService
~~~

Bytecode and line number tables help verify methods and mapped lines. However, javap does not prove which commit a class file belongs to. Combine it with build logs, artifact manifests, checksums, or a clean build with clear provenance.

### Checking Artifact Checksums

Generate checksums for artifacts after building and compare between producer and scanner jobs. For example, in an environment with sha256sum:

~~~bash
sha256sum target/classes/com/example/PaymentService.class
~~~

A checksum shows whether two files have identical content; it does not by itself prove which commit built that content. Therefore, record checksums alongside build ID, commit SHA, compiler version, and module.

### Checking File Mapping

For scanners using source and binary simultaneously, verify:

- Source root corresponds to the built module.
- Binary root contains that exact module's output.
- Package/class names match.
- No duplicate class files from another module or revision precede it on the classpath.
- Debug metadata is sufficient if the scanner needs line mapping.
- Source maps are generated properly when transpilation or bundling is involved.

## Distinguishing Source Mismatch from Line Mapping Mismatch

These two incidents can look alike, yet have different causes.

**Source mismatch** occurs when source or binary belongs to a revision different from the one attached to the report. For example, the scanner reads new sources alongside old class files.

**Line mapping mismatch** occurs when source and binary were built from the same revision, yet location mapping metadata is inaccurate or improperly generated. For example, the compiler omits line number tables, generated code lacks source maps, or the scanner uses the wrong source root.

| Symptom | Source/revision mismatch | Line mapping mismatch |
|---|---|---|
| Already-fixed finding persists | Common | Possible if location is wrong |
| Class/method absent from current source | Possible | Possible with generated code |
| SHA differs between checkout and build | Strong evidence | Not necessarily |
| Source and bytecode share SHA yet lines wrong | Less likely | Likely |
| Clean build on same checkout fixes it | Often | Possible if build adds debug/source maps |
| Source map/debug metadata missing | Not required condition | Relevant evidence |

Do not manually shift line offsets to mask a mismatch. Verify revision and mapping first, then configure scanner/build properly.

## Coverage Report Mismatching Commit

Coverage is typically produced by a test runner or coverage agent and imported by the scanner. Reports can contain source paths, class names, line coverage, or branch coverage. If generated from another commit, metrics can reflect old code behavior.

### Signs

- Large coverage swings without corresponding test or source changes.
- Report includes deleted or renamed files.
- A new file shows coverage even though tests never executed it.
- Scanner warns it cannot find source files for the report.
- PR coverage matches the previous run identically despite code changes.

### How to Verify

1. Check which SHA the test job checked out.
2. Check coverage generator version and command.
3. Check report creation time, artifact ID, and checksum.
4. Confirm the report was published from the same pipeline/commit.
5. Check whether source paths in the report match the scanner workspace.
6. Confirm the report was not merged with another module or run.
7. Rerun tests and coverage from a clean checkout if needed.

Do not turn missing reports into 0 coverage. If a report does not belong to the right revision or lacks sufficient scope, mark the metric invalid for that analysis run.

## SARIF and Static Analysis Reports

For SARIF reports, check fields describing tool, invocation, result, and location. SARIF can carry artifact URIs, regions, partial fingerprints, and version control provenance if emitted by the tool.

Points to verify:

- Tool name and version in the run.
- Invocation status and execution timestamp.
- Does the artifact URI correspond to repository root?
- Do region lines/columns belong to the analyzed revision?
- Were fingerprints computed from the right finding and source context?
- Does version control provenance include repository URI and revision ID?
- Was the report stitched together from multiple runs?

Not every SARIF report contains full commit SHAs or fingerprints. When absent, the pipeline must store external metadata linking the report to the specific analysis run. Do not infer revisions from report filenames.

## Setting Up CI to Prevent Recurrence of Mismatches

A reliable pipeline passes a single revision consistently through checkout, build, test, scan, and reporting. Design the job graph so artifacts are consumed only after producers finish and provenance is verified.

### Design Principles

1. Define a single analyzed revision per pipeline run.
2. Check out an explicit revision; never rely solely on branch names as identifiers.
3. Build and test from the same checkout or artifacts with verifiable provenance.
4. Do not share build outputs across runs unless keyed by revision.
5. Run the scanner only after required build artifacts are ready.
6. Coverage reports must come from test runs of the same revision.
7. Artifact names and manifests must carry pipeline ID, commit SHA, and module.
8. Cross-check server metadata after upload.
9. On mismatch, fail or mark the run invalid instead of publishing a pass.
10. Retain original logs and reports for investigation.

### Dependency-Ordered Pipeline Example

~~~yaml
jobs:
  checkout-and-build:
    steps:
      - checkout:
          revision: $CI_COMMIT_SHA
      - run: git rev-parse HEAD
      - run: ./mvnw clean verify
      - publish:
          artifact: build-output
          metadata:
            commit_sha: $CI_COMMIT_SHA
            pipeline_id: $CI_PIPELINE_ID

  quality-analysis:
    needs: [checkout-and-build]
    steps:
      - checkout:
          revision: $CI_COMMIT_SHA
      - download:
          artifact: build-output
          require_matching_commit: $CI_COMMIT_SHA
      - run: ./scripts/verify-artifact-provenance.sh
      - run: ./scripts/run-quality-scanner.sh
      - run: ./scripts/verify-analysis-revision.sh
~~~

This is illustrative pseudoconfiguration, not runnable YAML across all CI providers. Replace checkout syntax, artifact dependencies, and pipeline variables with actual syntax for your platform. The essential behavior is that the artifact consumer verifies commit SHA and pipeline ID before scanning.

### Using Isolated Workspaces

If runners reuse workspaces, include a mechanism to clean build outputs or create separate workspaces per pipeline. Isolated workspaces prevent leftover files from previous runs and reduce the risk of two jobs overwriting the same directory.

If caching is used, cache only data safe to reuse. Cache keys must capture inputs affecting outputs—such as lockfiles, compiler versions, build configurations, and revisions when caching commit-specific artifacts.

### Never Use "latest" Artifacts

Artifact names such as latest, current, or branch-latest invite race conditions when multiple pipelines run concurrently. Fetch artifacts by specific ID or by a key tuple of repository, commit SHA, pipeline ID, and module.

If the CI provider does not support querying artifacts by such metadata, generate a manifest with checksums and verify immediately after downloading.

## Preflight Revision Checks Before the Scanner

Before invoking the scanner, add a preflight step confirming sources and artifacts are aligned.

Preflight should verify:

- Checkout SHA equals the expected analyzed revision.
- Build manifest records the same SHA.
- Artifact ID belongs to the current pipeline.
- Source and binary paths exist.
- Required modules have build outputs.
- Artifact checksum matches the producer manifest.
- Coverage report belongs to the same revision and test run.
- SCM metadata is sufficient for branch/PR analysis.
- No undeclared working tree mutations exist.

If any mandatory condition fails, preflight should halt the scanner or mark the analysis invalid per policy. Do not proceed to produce a seemingly successful report lacking consistency.

### Example Build Artifact Manifest

~~~json
{
  "repository": "commerce-platform",
  "commit_sha": "4f82a1c9d1f3b4a8c7e6d5a4b3c2d1e0f9a8b7c6",
  "pipeline_id": "98142",
  "build_id": "98142-build",
  "module": "payment-service",
  "build_tool": "Maven",
  "compiler": "JDK 21",
  "artifact": "payment-service-classes.zip",
  "artifact_sha256": "example-checksum",
  "build_status": "success"
}
~~~

The checksum in this example is a placeholder. Real systems must compute checksums from actual artifacts and verify them at download. A manifest does not replace signatures or artifact integrity controls if the threat model requires publisher authentication.

## Incident Analysis in Monorepos and Multi-Module Projects

Monorepos increase confusion risk because multiple modules may build in separate jobs, use different compilers or dependencies, and output artifacts into similarly named directories.

For each module, store:

- Module ID and repository root.
- Source root.
- Build command/task.
- Compiler/runtime version.
- Dependency snapshot.
- Binary output path.
- Artifact ID/checksum.
- Commit SHA.
- Scanner scope and report status.

### Dependent Module Cases

If module A builds against module B, B's bytecode must match the dependency revision A consumes. Module B might not appear in the current PR, yet its artifact must still be unambiguously identified: built from the same commit, fetched from a version-locked dependency repository, or using a published release artifact.

Never mix class files of unknown origin on the same classpath. When a dependency is a published artifact, record its version and checksum rather than assuming it belongs to the current repository commit.

### Per-Module Tracking When Aggregating Reports

If a module build fails, the overall report must indicate that the module was not analyzed. Do not report the entire run complete if part of the mandatory scope was omitted without policy approval.

## When Should You Run a Clean Build?

A clean build is a useful test when stale artifacts are suspected, though not strictly required for every pipeline if cost is high and incremental builds are well-controlled.

Run a clean build when:

- Findings do not disappear after fixing code.
- Class files have timestamps or checksums mismatching the current build.
- Results differ between runners.
- Build tasks compile only a subset of modules.
- Generated sources or annotation processors changed.
- Cache shows signs of returning stale artifacts.
- Scanner reports symbols or classes mismatching sources.

After a clean build, compare results with the original run on the same commit and same scanner/profile. If results change, pinpoint which artifact or build step caused the drift before applying long-term pipeline fixes.

## Distinguishing Data Errors from Scanner Defects

Do not blame every mismatch on the scanner. Classify the cause:

| Cause category | Example | Evidence |
|---|---|---|
| SCM metadata | Server received wrong commit SHA | Checkout SHA differs from analyzed revision |
| Workspace | Source tree contains unexpected changes | Git status or file manifest |
| Build | Stale bytecode or missing module build | Build logs, artifact timestamps/checksums |
| Dependency | Classpath uses different dependencies | Lockfile/resolved dependency manifest |
| Cache/artifact | Downloaded wrong output from another pipeline | Artifact ID, pipeline ID, checksum |
| Coverage/test | Report from another test run or revision | Test run ID, report manifest |
| Source mapping | Inaccurate line tables/source maps | Debug metadata and source maps |
| Scanner configuration | Wrong source/binary/report path | Effective config and scanner logs |
| Scanner defect | Valid identical inputs yield wrong or unstable output | Minimal reproducer, run metadata, and full logs |

Only conclude a scanner defect after verifying inputs and configuration. A minimal reproducer on a clean checkout helps vendors or scanner maintainers investigate faster.

## Creating a Reproducible Reproducer

When suspecting the scanner mishandles matching sources and bytecode, build a reproducer:

1. Pick the minimal commit demonstrating the issue.
2. Create a clean checkout at that exact SHA.
3. Lock build tool, compiler, and dependencies.
4. Run the build using the recorded command.
5. Create a manifest and checksums for artifacts.
6. Run the scanner with the resolved configuration.
7. Save logs, reports, analysis ID, and server metadata.
8. Document expected result and actual result.
9. Repeat under identical conditions to verify stability.
10. Redact secrets and sensitive data before sharing.

A good reproducer should be as small as possible while preserving the failing condition. Do not send entire source repositories or production data if a sample module demonstrates the issue.

## Preserving Evidence and Avoiding Data Tampering

When handling a mismatch, do not immediately delete the failing run's workspace or artifacts. Evidence may be needed to pinpoint which step produced wrong data.

Retain:

- Pipeline logs and job graph.
- Checkout SHA and working tree status.
- Build logs and dependency snapshot.
- Bytecode artifacts or checksums.
- Original test/coverage reports.
- Sanitized scanner invocation.
- Scanner logs and raw reports.
- Analysis ID and server-side metadata.
- Clean rebuild comparison results.

After investigating, clean artifacts per retention policy. Do not keep sources, bytecode, or reports longer than necessary if data policies mandate limits.

## Common Diagnostic Mistakes

- **Looking only at branch names:** fails to identify the actual commit.
- **Assuming build success means fresh bytecode:** incremental builds can retain old classes.
- **Checking only source paths:** overlooks binary paths and classpaths.
- **Using "latest" artifacts:** downloads wrong artifacts from concurrent pipelines.
- **Running scanner in parallel with compile:** scanner reads incomplete outputs.
- **Not verifying coverage reports:** consumes reports from other revisions or test runs.
- **Clearing caches immediately:** destroys evidence needed to trace the cause.
- **Relying solely on timestamps:** does not prove which commit an artifact belongs to.
- **Assuming head SHA is always analyzed SHA:** overlooks synthetic merge commits.
- **Ignoring shallow clones:** missing history breaks blame or new-code baselines.
- **Merging multi-module reports without checking revisions:** inconsistent aggregated data.
- **Manually shifting line offsets:** masks source mapping or revision mismatches.
- **Marking runs complete when modules were skipped:** creates a false sense of full scan coverage.
- **Concluding scanner defect too early:** before ruling out build, cache, dependency, and metadata errors.
- **Failing to keep original reports:** cannot compare before and after pipeline fixes.

## Remediation and Post-Fix Verification Process

Once the cause is found, make the smallest necessary fix and verify on the same commit:

1. Document root cause and evidence.
2. Fix checkout, build dependencies, artifact selection, scanner paths, or SCM metadata at the source.
3. Use a clean workspace or clean build when needed.
4. Confirm source SHA, build SHA, and report SHA align by design.
5. Confirm bytecode was generated in the current build.
6. Confirm test/coverage reports belong to the right revision.
7. Run the scanner and verify effective configuration.
8. Confirm the server records the right project, branch/PR, and analyzed revision.
9. Open representative findings and check file/line mapping.
10. Compare before/after reports and archive evidence.
11. Add CI regression checks to prevent recurrence.

Do not merely confirm a green pipeline. Verify report contents match sources and artifacts, because a pipeline can exit successfully while analyzing the wrong revision.

## Source/Bytecode Mismatch Diagnostic Checklist

- [ ] Identified repository, head SHA, base SHA, merge base, and analyzed revision.
- [ ] Checkout SHA verified in workspace.
- [ ] Working tree has no unexpected changes.
- [ ] Scanner reads the right source roots and modules.
- [ ] Build executed on the right checkout revision.
- [ ] Build tool, compiler, flags, and dependencies recorded.
- [ ] Bytecode/binary path belongs to the right module and current build.
- [ ] No stale class files or artifacts from other pipelines exist.
- [ ] Artifact ID, pipeline ID, commit SHA, and checksums cross-checked.
- [ ] Scanner ran after build and required reports completed.
- [ ] Test/coverage reports belong to the same revision and test run.
- [ ] Source paths, binary paths, and source mappings align.
- [ ] Branch/PR metadata and server-side analyzed revision are accurate.
- [ ] Skipped scopes/modules are clearly surfaced.
- [ ] Clean build or reproducer used where needed.
- [ ] Root cause confirmed with evidence.
- [ ] CI includes preflight or artifact validation to prevent recurrence.

## Conclusion

Reports mismatching source or bytecode usually stem from checkout, build, test, artifact transfer, scanner, and upload steps failing to represent a single revision. Diagnosis must begin by recording the analysis run and verifying checkout SHA, then tracing source workspace, build inputs, bytecode, coverage reports, scanner invocation, and server-stored metadata. Clean builds, artifact manifests, checksums, and source mappings are valuable evidence to distinguish stale artifacts, wrong workspaces, wrong SCM metadata, and actual scanner defects. Pipelines should bind artifacts to commit SHAs and pipeline IDs, verify provenance before scanning, avoid "latest" artifacts, and never report runs complete when mandatory scope was not analyzed. When every report ties clearly to its corresponding sources, bytecode, and commit, teams can trust findings, coverage, and quality gates while reproducing issues reliably whenever investigation is needed.