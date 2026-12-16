# Keeping Source Code, Bytecode, Reports, and Configuration from the Same Build

Code quality analysis results are only trustworthy when all relevant inputs describe the same build state. For Java projects, a scanner may require source code, compiled bytecode, test execution data, coverage reports, module paths, and analysis configuration. If the source comes from one commit while the bytecode or JaCoCo report comes from another build, the scanner may report issues at wrong locations, skip code, miscalculate coverage, or evaluate the quality gate based on inconsistent data.

The core principle is to **keep source, bytecode, test reports, coverage reports, and configuration within the same traceable build context**. An identical commit SHA is a necessary condition but not sufficient on its own: JDK, compiler options, dependency lockfiles, generated sources, build flags, test suites, and scanner configuration can all alter the results. Teams need to define a build identity, record the provenance of each artifact, and verify them before the scanner ingests the data.

In the **Continuous Inspection Fundamentals** module, this protects the reliability of coverage, duplication, complexity, rule findings, and quality gates. The goal is for every scanner conclusion to trace back to the exact source revision, binaries, reports, toolchain, and configuration that produced it.

## 1. Why Must All Inputs Belong to the Same Build?

A Java analysis run typically combines multiple types of data:

- **Source code:** `.java` files, automatically generated sources, and module source roots.
- **Bytecode:** `.class` files produced by the compiler from the corresponding source and dependencies.
- **Test execution:** unit test results, integration test results, and test runner execution data.
- **Coverage report:** JaCoCo data mapped from execution data back to classes and sources.
- **Build metadata:** modules, source sets, compiler options, JDK, dependencies, and generated sources.
- **Analysis configuration:** project key, source/binary paths, exclusions, rule profile, baseline, and scanner settings.

These inputs are interconnected. Bytecode is the compilation result of source under a specific toolchain and dependency set. Coverage is generated when tests execute that bytecode. XML reports map results back to classes and sources. The scanner uses these inputs to understand code structure, locations, and test coverage.

If components mismatch, the error might not immediately fail the pipeline. The scanner may sometimes still finish while ignoring reports, failing to map sources, or displaying abnormal measures. Therefore, consistency must be verified rather than merely checking the task exit code.

### 1.1. Example of Source and Bytecode Revision Mismatch

Suppose:

```text
Build A:
  commit = 7f3a91c
  source = PaymentService.java (revision A)
  bytecode = PaymentService.class (compiled from revision A)
  coverage = jacoco-A.xml

Build B:
  commit = c82d440
  source = PaymentService.java (revision B)
  bytecode = PaymentService.class (compiled from revision B)
  coverage = jacoco-B.xml
```

If the scanner checks out the source of B but receives bytecode and coverage from A, it is analyzing a combination that was never built or tested together. For instance, B adds an `if` branch that bytecode A does not have; report A cannot prove the new branch was tested. The scanner may report missing bytecode, fail to recognize lines accurately, or calculate coverage that does not reflect revision B.

### 1.2. The Same Commit Can Still Produce Different Results

Even when the source SHA is identical, a build can differ because of:

- Different JDK or compiler versions.
- Different compiler flags or annotation processors.
- Dependencies resolving to different versions due to missing locks/verification.
- Generated source varying by environment or inputs outside Git.
- Different test suites or test configurations.
- Different feature flags, system properties, or environment variables.
- Different exclusions, source roots, report paths, or scanner settings.
- Changes in scanner/analyzer versions or quality profiles.

Thus, the commit SHA is part of the build identity, not the entire build identity.

## 2. Establishing the Build Identity Concept

A build identity is the set of identifiers and metadata sufficient to pinpoint the inputs, tools, and configuration of a build run. There is no single mandatory schema across all systems, but a manifest can record the following fields:

| Component | Information to record |
|---|---|
| Source | Repository, commit SHA, tree state, submodule revisions |
| Build run | Pipeline ID, run ID, attempt, job ID, start/end timestamps |
| Toolchain | JDK vendor/version, Gradle wrapper, compiler version and flags |
| Dependencies | Lockfile/verification metadata, dependency graph, or checksum manifest |
| Build inputs | Build properties, source sets, generated-source inputs, and non-secret flags |
| Test | Test tasks/suites, framework version, test result identifiers |
| Coverage | JaCoCo version, execution data identity, XML report path and digest |
| Binary | Class output directories, module mapping, and digest/manifest |
| Analysis | Scanner version, project key, source/binary paths, exclusions, and report paths |
| Quality policy | Profile/rule configuration, baseline/reference branch, and gate definition if versioned |

A build ID can be an ID issued by CI or an internal ID derived from normalized metadata. What matters is that every artifact created or transferred across the pipeline can be linked back to the same build ID.

### 2.1. Commit SHA and Build ID Solve Different Problems

- Commit SHA identifies Git content at a specific revision.
- Build ID identifies a specific execution run with its toolchain, dependencies, flags, and environment.

One commit can be built multiple times with different JDKs, dependency caches, or configurations. Each run needs its own build/run identity for comparison and investigation.

### 2.2. Do Not Write Secrets into Manifests

Manifests should only store non-sensitive metadata. Do not write tokens, passwords, private keys, or secret values into provenance files. If you need to confirm a confidential configuration was selected, store only a secret reference name or non-disclosing version identifier per organizational policy.

## 3. Source Code Must Match Bytecode

For Java, the scanner may use source to analyze structure and bytecode to understand symbols, types, call graphs, or other required information. Bytecode paths must point to outputs produced from the exact source revision and build configuration being analyzed.

### 3.1. Causes of Mismatch

- The scanner checks out a new commit but downloads class files from a previous commit's artifact.
- Workspaces are reused without clearing stale class outputs.
- Module compile tasks do not run after source changes due to misconfigured task inputs/outputs.
- The scanner points to the wrong `build/classes` directory of another module.
- A multi-module build uploads bytecode for only a subset of subprojects.
- Generated source is created after compilation, or the scanner uses different source from what was compiled.
- The build uses different compiler flags than the scanner context or binary artifact.

### 3.2. Verifying Class Outputs

Before the scanner runs, verify:

1. Checkout SHA matches the revision of the analysis run.
2. Compile tasks ran or outputs were reused from a valid cache matching current inputs.
3. Class directories contain `.class` files for the modules to be analyzed.
4. Class outputs were generated from the corresponding source and generated sources.
5. Scanner binary paths do not point to the wrong directory or module.
6. No stale outputs remain in the workspace.

For example, a Java scanner might need the corresponding class output path such as `module-a/build/classes/java/main`. Exact property names depend on the scanner/plugin; configure them according to product documentation and the actual Gradle structure.

### 3.3. Do Not Compile Different Source and Analyze Current Source

Multi-job pipelines sometimes check out source in the scanner job while downloading bytecode from a build job. This is a valid pattern if both jobs use the same commit and build inputs. If source checks out a moving branch head, or build artifacts were generated from a different revision, the scanner may combine mismatched data.

Pass the commit SHA/build ID in an artifact manifest and verify it in the scanner job before using class files.

## 4. Test Execution and Coverage Reports Must Match Bytecode

Coverage is not just an XML file. It is the result of tests running on class files instrumented or observed by a coverage agent, then mapped via execution data and class/source metadata.

Conceptual flow:

```mermaid
flowchart TD
    A[Source + generated source] --> B[Compile with defined toolchain]
    B --> C[Bytecode of current build]
    C --> D[Unit/integration tests run on that bytecode]
    D --> E[JaCoCo execution data]
    E --> F[JaCoCo XML report with class/source mapping]
    B --> G[Scanner reads source and bytecode]
    F --> H[Scanner imports coverage report]
    G --> I[Analysis task]
    H --> I
```

If tests run on bytecode A, but the XML report is generated from execution data B or the scanner uses class output C, coverage mapping can be incorrect.

### 4.1. JaCoCo Execution Data and XML Reports

The JaCoCo agent collects execution data while the JVM runs tests. The report task combines execution data with class files and source directories to produce a report. Ensure:

- Agent and JaCoCo report task versions are compatible.
- Execution data belongs to the current test run.
- Class directories contain the bytecode actually executed by tests.
- Source directories match the bytecode.
- The XML report is generated after tests finish.
- The scanner imports the correct XML report path.

An XML file may exist and still be invalid if class/source mapping is wrong or execution data is empty. Inspect logs and report contents, not just file existence.

### 4.2. Unit Tests and Integration Tests

If coverage needs to aggregate multiple test suites, execution data from all suites must belong to the same build identity and class outputs. Tests running in separate containers/service processes must be instrumented and export execution data to the aggregation step. Do not combine reports from different builds just because they share the same module name.

### 4.3. Test Reports Also Need Revision Identity

JUnit XML or other reports must be tied to the commit/build/run. If a pipeline loads a stale test report, dashboards may show tests passing even though tests did not run on the current code. Saving test task IDs, report digests, module names, and run metadata helps catch this.

## 5. Build Configuration and Toolchain Are Part of the Evidence

Identical source alone is not enough to conclude binaries are identical. Compilers and build environments can alter bytecode, generated sources, or test behavior.

### 5.1. JDK and Compiler Options

Record:

- JDK vendor and version.
- Java toolchain version selected by Gradle.
- `sourceCompatibility`/`targetCompatibility` or `--release`.
- Compiler flags and annotation processors.
- Encoding and options affecting compilation.
- Plugin versions involved in compiling or generating sources.

Do not record only the runner's Java version if the Gradle toolchain can choose a different JDK. Record both the runtime running Gradle and the toolchain used to compile if they differ.

### 5.2. Dependency Resolution

Dependencies can change between two builds if version ranges, dynamic versions, or repository states allow newer versions to resolve. That can change compilation/tests even if the source SHA is unchanged.

Practices to follow:

- Use dependency locking where appropriate.
- Enable dependency verification/checksums per policy.
- Pin plugin and build tool versions.
- Store lockfiles and dependency metadata in provenance.
- Control repositories/mirrors and avoid unverified sources.

### 5.3. Build Flags and Environment

Properties such as feature flags, profiles, locales, timezones, environment variables, or system properties can alter generated source and test behavior. Record non-sensitive values that affect the build. Do not put secrets into provenance; if secrets alter build content, redesign to avoid making build outputs depend on non-reproducible secrets.

### 5.4. Generated Source

Generated source should be treated as part of the source/binary pair. Record generator versions, schema/template inputs, and output paths. Ensure the scanner analyzes the generated source and the bytecode compiled from that exact source. If generated source is not stored in Git, artifacts or build steps must regenerate it consistently.

## 6. Scanner Configuration Must Also Be Bound to the Build Context

Even when source, bytecode, and reports match, the scanner can produce different results if its configuration changes.

Items to record:

- Scanner/plugin versions.
- Project key and module mapping.
- Source roots and test source roots.
- Binary/class directories.
- Coverage report paths.
- Exclusions and inclusions.
- Effective rule profile and parameters.
- New-code definition/reference branch/baseline.
- Server-side analyzer version or profile revision if provided by the system.

### 6.1. In-Repository Configuration vs. External Configuration

Part of the configuration may live in `build.gradle`, `sonar-project.properties`, or workflow YAML. Another part may reside on the server, such as quality profiles, gates, or project settings. To reproduce results, you need to know both parts and when they took effect.

If profiles or gates change between build time and server processing time, record the revision/version or at least the timestamp and applied configuration according to product capabilities. Do not assume the project key by itself defines an immutable configuration.

### 6.2. Exclusions Affect How Measures Are Interpreted

Coverage exclusions, source exclusions, and duplication exclusions can change the scope or denominator. If configuration changes, coverage/duplication ratios can change even though source did not change. Saving the list or digest of exclusions helps compare analyses fairly.

## 7. Build Once, Analyze the Same Outputs

A useful principle in multi-job pipelines is to build once and pass those exact outputs to the analysis step. This reduces the chance of build jobs and scanner jobs producing different binaries due to environment or dependency resolution differences.

Model:

```mermaid
flowchart LR
    A[Checkout revision] --> B[Build/test job]
    B --> C[Bytecode + reports + manifest]
    C --> D[Upload immutable artifacts]
    D --> E[Analysis job]
    E --> F[Verify manifest and digests]
    F --> G[Checkout same source SHA]
    G --> H[Scanner imports exact outputs]
    H --> I[Quality gate for this build]
```

The scanner job needs source to analyze, so it can check out the exact commit SHA recorded in the manifest. Bytecode and reports are downloaded from the build job. Before scanning, verify their manifest matches the source checkout.

### 7.1. When Should You Rebuild in the Scanner Job?

If the scanner requires compiling in the same workspace or the plugin manages compile tasks, the scanner job can run both build and scan in a single job. In that case, the task graph must ensure compile/test/report execute in the proper order. If split across jobs, do not independently rebuild bytecode unless toolchain, dependencies, and all build inputs are pinned and compatible.

### 7.2. Do Not Mix Outputs from Multiple Runs

Artifact names should include the build/run ID or commit prefix. Do not download `latest-coverage.xml` from shared storage without verifying the manifest. A delayed job could overwrite a file of the same name belonging to a newer run.

### 7.3. Immutable Artifacts

Once uploaded, do not overwrite an artifact with the same ID. If a rebuild is needed, create a new artifact with a different run/attempt ID. This preserves history and lets you verify exactly which data the scanner used.

## 8. Provenance Manifest for an Analysis Run

A manifest links inputs together and catches mismatches. Illustrative YAML example:

```yaml
build:
  id: "ci-5812-attempt-1"
  repository: "commerce/order-service"
  commit_sha: "c82d440-full-sha"
  source_tree: "tree-object-id"
  started_at: "2026-12-13T09:00:00Z"

toolchain:
  gradle_wrapper: "8.x"
  gradle_runtime_jdk: "17.x"
  compile_jdk: "17.x"
  compiler_release: "17"

inputs:
  dependency_lock_digest: "sha256:..."
  build_config_digest: "sha256:..."
  generated_source_manifest: "generated-sources.json"

outputs:
  - name: "main-classes"
    path: "service/build/classes/java/main"
    digest: "sha256:..."
  - name: "jacoco-xml"
    path: "service/build/reports/jacoco/test/jacocoTestReport.xml"
    digest: "sha256:..."
  - name: "junit-results"
    path: "service/build/test-results/test"
    digest: "sha256:..."

analysis:
  scanner_version: "pinned-version"
  project_key: "commerce-order-service"
  profile_revision: "profile-revision-if-available"
  baseline: "main"
```

This is an illustrative structure, not a mandatory schema. Values must be generated by CI/build tools and never filled in by assumption. JSON, YAML, or an official platform attestation format can be used.

### 8.1. Digests Help Verify Artifacts

SHA-256 can be computed for reports, class archives, or manifests. When downloading artifacts in the scanner job, recompute the digest and compare against the recorded value. Digests detect altered or mis-fetched files, though they do not prove an artifact came from the right source if the original build job did not record trustworthy provenance.

### 8.2. Manifests Must Be Protected

Manifests are generated with artifacts and passed through the pipeline. If the manifest creator is an untrusted job, the analysis job should not treat manifest contents as trusted evidence just because the file is syntactically valid. Verify the source workflow, run ID, and commit from the CI platform; validate metadata against events/APIs or attestations when needed.

## 9. Gradle: Linking Compile, Test, JaCoCo, and Scanner

With Gradle, the task graph helps produce inputs in order. Conceptual example:

```groovy
plugins {
    id 'java'
    id 'jacoco'
    id 'org.sonarqube' version '<compatible-pinned-version>'
}

tasks.named('test') {
    useJUnitPlatform()
}

tasks.named('jacocoTestReport') {
    dependsOn(tasks.named('test'))
    reports {
        xml.required = true
    }
}

sonar {
    properties {
        property 'sonar.java.binaries',
            layout.buildDirectory.dir('classes/java/main').get().asFile.absolutePath
        property 'sonar.coverage.jacoco.xmlReportPaths',
            layout.buildDirectory.file('reports/jacoco/test/jacocoTestReport.xml')
                .get().asFile.absolutePath
    }
}

tasks.named('sonar') {
    dependsOn(tasks.named('classes'))
    dependsOn(tasks.named('jacocoTestReport'))
}
```

This is an example for a standard Java module. Binary/report path properties and task names must be checked against your SonarScanner for Gradle version and project layout. If the project has custom source sets, generated sources, or multiple test suites, extend class directories and report inputs accordingly.

### 9.1. Inspecting the Task Graph

```bash
./gradlew sonar --dry-run
```

This command shows which tasks are included in the graph and their planned execution order. It does not run compile/test/report, so it does not yet prove outputs exist or match the revision.

### 9.2. Running the Build and Checking Reports

```bash
./gradlew clean test jacocoTestReport sonar --info
```

In an actual build, inspect logs to see which tasks ran, which were up-to-date, where reports were written, and whether the scanner imported the reports. If `sonar` already depends on the proper tasks, CI can invoke the final task following project conventions; avoid running tasks across separate jobs without transferring artifacts and metadata.

### 9.3. Verifying Source/Binary Paths

If the scanner requires class directories, verify those directories contain class files matching the analyzed source. Do not configure an overly broad common path if it contains stale outputs or bytecode from other modules.

## 10. Multi-Module Builds and Aggregate Reports

In Gradle multi-project builds, each module has its own source, class outputs, test tasks, and reports. The root scanner can analyze multiple modules, so the manifest should record the module-to-output mapping.

Example:

| Module | Source | Bytecode | Coverage report |
|---|---|---|---|
| `order-domain` | `order-domain/src/main/java` | `order-domain/build/classes/java/main` | `order-domain/build/reports/jacoco/test/jacocoTestReport.xml` |
| `order-api` | `order-api/src/main/java` | `order-api/build/classes/java/main` | `order-api/build/reports/jacoco/test/jacocoTestReport.xml` |
| `order-service` | `order-service/src/main/java` | `order-service/build/classes/java/main` | `order-service/build/reports/jacoco/test/jacocoTestReport.xml` |

These paths are examples. What matters is that each module's reports, source, and bytecode share the same build identity. If using an aggregate report, the aggregate task must receive execution data/classes/sources from modules of the same build.

### 10.1. Avoiding Mixed Module Outputs

Two modules may have classes with the same name or similar packages. If the scanner points to the wrong binary directory, it can map source to bytecode from another module. Keep module mappings explicit and verify the project structure.

### 10.2. Modules Without Coverage

A module may have no tests or fall outside coverage scope. Record the status and reason explicitly; do not generate an empty report and treat it as a valid 0% coverage if the module did not actually participate in measurement. Nor should modules be silently excluded because they fail the gate.

### 10.3. Submodules and Generated Source

If the repository uses Git submodules, save the revision of each submodule. If the build generates source from schemas or generators, save versions and input identities. Two builds with the same superproject SHA but different submodule or generator inputs can still produce different bytecode.

## 11. Multi-Job CI Configuration

When build/test and scanner run in different jobs, artifact transfers must preserve the links between inputs.

An example flow:

```mermaid
flowchart TD
    A[Checkout commit SHA] --> B[Capture build manifest]
    B --> C[Compile and test]
    C --> D[JaCoCo XML + JUnit + class outputs]
    D --> E[Compute digests]
    E --> F[Upload immutable artifacts]
    F --> G[Analysis job checks out same SHA]
    G --> H[Download artifacts by run/build ID]
    H --> I[Verify manifest, SHA, and digests]
    I --> J[Configure scanner paths]
    J --> K[Submit analysis]
    K --> L[Wait for exact task and quality gate]
```

### 11.1. Build Job

The build job must check out a fixed revision, select the toolchain and dependency state, compile/test, generate reports, and write the manifest. Artifacts must include the outputs the scanner needs and verification metadata.

### 11.2. Analysis Job

The analysis job checks out the same commit SHA, downloads the exact artifacts of the run, validates the manifest/digests, and configures the scanner with corresponding source/binary/report paths. Do not use `latest` artifacts or files from a shared workspace without verification.

### 11.3. Failure Policy

If a required report is missing, a digest mismatches, a build ID mismatches, or the source SHA differs, stop the analysis or mark the result invalid per policy. Never substitute a stale report to make the pipeline pass.

## 12. Reproducible Builds and Their Limits

Reproducible builds are the ability to produce identical outputs from the same source and build inputs under controlled conditions. They help detect drift and increase confidence, though not every project produces byte-for-byte identical artifacts due to timestamps, archive ordering, environment, or tooling.

Even without full byte-for-byte reproducibility, teams can improve repeatability by:

- Pinning Gradle wrapper, JDK, compiler, and plugins.
- Locking dependencies and verifying checksums.
- Standardizing locale, timezone, and relevant build flags.
- Controlling generated sources and schema inputs.
- Avoiding dependencies on current timestamps or unversioned network data.
- Saving build manifests and digests for critical inputs/outputs.
- Using immutable artifacts across jobs.

If output digests differ between two builds of the same commit, compare toolchain, dependencies, environment, and task inputs before concluding there is an incident.

## 13. Signs of Inconsistent Inputs

| Sign | Possible cause | How to check |
|---|---|---|
| Scanner reports missing bytecode | Compilation did not run or binary path is wrong | Inspect task graph and class directories |
| Source is analyzed but issue locations are abnormal | Bytecode/source revision mismatch | Compare SHA, build ID, and class output provenance |
| Coverage drops to 0 or abnormally low | JaCoCo report missing, empty, or mapping wrong | Inspect execution data, XML, and source/class directories |
| Coverage abnormally high after changing jobs | Stale report reused | Inspect run ID, commit SHA, and digest |
| One module receives coverage of another module | Incorrect aggregate path or class mapping | Inspect module manifest and report paths |
| Generated code is not analyzed | Generated source not created or source root missing | Inspect generator task and scanner source roots |
| Same commit yields different measures | JDK, dependencies, flags, profile, or exclusions changed | Compare build/analysis manifests |
| Scanner imports report successfully but gate is wrong | Report mismatches bytecode or baseline/config differs | Inspect task identity, profile, and new-code definition |
| Build cache returns unexpected output | Missing task input/output declarations or incomplete cache key | Inspect Gradle task model and cache metadata |
| CI only has reports from one module | Artifact collection missed subprojects | Cross-check module inventory and aggregate task |
| Scanner job uses artifact from another run | Non-unique artifact name/storage selection | Verify run ID, artifact ID, and manifest |

## 14. Investigation Workflow When Mismatch Is Suspected

1. Record the commit SHA and build/run ID of the analysis task.
2. Check source checkout and submodule revisions.
3. Read the build manifest to identify JDK, Gradle, compiler flags, and dependency state.
4. Verify class output directories and module mappings.
5. Check which test tasks ran and where execution data originated.
6. Check whether JaCoCo XML is parseable, has class/source mappings, and belongs to the current run.
7. Compare digests of report/class artifacts before and after job transfer.
8. Check scanner properties, exclusions, source roots, binary paths, and profile/baseline.
9. Read scanner logs to confirm whether reports were imported or skipped.
10. Re-run build/analysis with consistent inputs if provenance cannot be proven.

Do not simply clear caches or re-run the scanner without preserving evidence. When re-running, create a new run/build identity and keep logs/artifacts from the previous run for comparison.

## 15. Checklist for Ensuring Build Consistency

- [ ] Source checkout matches the commit SHA recorded in the build manifest.
- [ ] Submodules and generated-source inputs are identified.
- [ ] JDK runtime, compile toolchain, and compiler flags are recorded.
- [ ] Gradle wrapper, plugins, and dependency state are pinned/locked appropriately.
- [ ] Bytecode is produced from source and build inputs of the same build ID.
- [ ] Scanner binary paths point to the correct class outputs of each module.
- [ ] Test reports belong to the current test run.
- [ ] JaCoCo execution data is generated while running the matching bytecode.
- [ ] JaCoCo XML is generated from matching execution data, class files, and source roots.
- [ ] Scanner imports the exact report paths and confirms reports were read.
- [ ] Exclusions, profile, baseline, and scanner version are recorded.
- [ ] Artifacts include build/run ID and digest/provenance.
- [ ] Scanner job checks out the exact source SHA and downloads artifacts from the exact run.
- [ ] Outputs from multiple builds or incompatible modules are not mixed.
- [ ] Missing or mismatched reports cause the pipeline to error/invalidate per policy.
- [ ] Quality gate is fetched from the exact analysis task of the current build.

## 16. Key Terms to Remember

| Term | Meaning |
|---|---|
| Build identity | Set of identifiers describing source, toolchain, inputs, and build run |
| Provenance | Traceability information about the origin and creation process of an artifact |
| Source revision | Specific source version built/analyzed |
| Bytecode | Compiled code, such as Java `.class` files |
| Execution data | Execution records collected by a coverage agent |
| Coverage report | Report mapping execution data back to sources/classes |
| Generated source | Source generated from schemas, templates, or generators |
| Toolchain | JDK, compiler, build tool, and plugins participating in a build |
| Dependency locking | Mechanism pinning resolved dependency versions |
| Artifact digest | Hash value used to verify whether an artifact was modified |
| Aggregate report | Combined report across multiple modules or test suites |
| Reproducible build | Build capable of recreating identical outputs from identical inputs under controlled conditions |
| Stale artifact | Outdated artifact not belonging to the current build/revision |
| Analysis configuration | Configuration of scanner, scope, profile, baseline, and report paths |

Analysis results are only trustworthy when source, bytecode, test execution, coverage reports, and configuration are linked to the same build identity. Commit SHA is foundational, but you also need toolchain, dependencies, generated-source inputs, module mapping, scanner settings, and provenance. Build once and pass exact immutable artifacts to the analysis step, or run tasks in the same workspace with a well-defined dependency graph. Before the scanner ingests data, verify revision, build ID, report paths, and digests; if there is a mismatch or missing evidence, never substitute stale reports. This ensures coverage, issues, and quality gates accurately reflect the code that was built and tested.
