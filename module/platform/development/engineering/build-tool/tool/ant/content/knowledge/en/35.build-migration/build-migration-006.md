# Comparing Artifacts, Reports, and Behavior Before and After Build Migration

When migrating a Java project from **Apache Ant** to another tool such as Gradle or Maven, or reorganizing `build.xml` files and Ant tasks, the goal is not merely getting the new build command to return `BUILD SUCCESSFUL`. A migration can be considered complete only when the team proves that **produced artifacts, inspection reports, and actual runtime behavior** uphold the same commitments that existed prior to migration, aside from explicitly approved changes.

For example, a project might compile cleanly under both Ant and Gradle, yet the new JAR lacks `META-INF/services`, drops `Main-Class` from its manifest, or omits required configuration files. Conversely, two JARs with differing hashes may simply reflect different packaging timestamps or ZIP entry orderings. Therefore, **comparing the right artifacts at the right granularity** matters far more than running `sha256sum` on two files alone.

This lesson explains how to establish an Ant *baseline*, assemble an evidence suite for the new build, compare artifacts, reports, and behavior, and wire those checks into CI/CD gates to decide whether to cut over officially or remediate further.

## 1. Define Clearly What "Equivalent" Means

Before writing comparison commands, define the **build contract** that users, applications, and release systems rely upon. No single definition of "two builds are identical" fits every project.

| Comparison Layer | Core Question | Example Evidence |
| --- | --- | --- |
| **Artifacts** | Does the build produce the expected type, count, names, contents, and file structure? | JAR/WAR/ZIP, archive entry lists, manifest, resources, checksums |
| **Reports** | Do tests, quality checks, coverage, and reports execute and record accurately? | JUnit XML, total tests, failures, errors, skipped, coverage, static analysis warnings |
| **Behavior** | Does the built program or tool behave as before across critical scenarios? | Exit codes, meaningful stdout/stderr, API responses, functional results, runtime compatibility |
| **Build workflow** | Do critical tasks still run in the right order with proper failure conditions? | Target/task mappings, dependencies, JVM flags, CI jobs, and exit codes |
| **Reproducibility & release** | From a fixed commit and inputs, can the verified artifact be reproduced and released accurately? | Toolchains, locked dependencies, SBOMs, hashes, commit info, and artifact provenance |

At least three levels of equivalence are common:

1. **Byte-for-byte identical:** both files share the same SHA-256 hash. This is strong proof of identical contents, yet often too strict for artifacts containing timestamps or dynamically generated metadata.
2. **Structurally/content equivalent:** required classes, resources, manifest, embedded libraries, and permissions match, even if ZIP timestamps or entry ordering differ.
3. **Behaviorally equivalent as required:** critical inputs yield equivalent outputs, failure modes match, and integration interfaces remain intact; bytecode may differ due to compiler versions or optimizations.

Never automatically assume Level 3 permits ignoring differences at Level 2. For libraries published to external consumers, public APIs and version metadata are part of the contract; for signed distributions, signatures and archive structure carry real operational weight.

## 2. Lock Scope and Experimental Conditions Before Comparing

A trustworthy comparison keeps all influential input variables consistent:

- **Same source commit**, resources, and input configs; avoid building Ant from an older commit and the new build from a commit that already changed application logic.
- **Verifiable toolchain:** JDK version, file encoding, locale/timezone, Ant and replacement tool versions, and bytecode-affecting compiler flags.
- **Identified dependencies:** direct and transitive versions, repository sources, internal libraries, and loaded Ant plugins/tasks.
- **Identical test execution:** profiles/environments, test filters, database configs and test data, timeouts, and required environment variables.
- **Two clean, independent output directories:** prevent stale files or build caches from creating the illusion that the current run generated an artifact.
- **Identical check policies:** never relax failure thresholds, disable tests, or skip report generation just to get the new build through.

Example baseline profile record:

```yaml
# Example comparison profile, not a built-in Ant configuration.
sourceCommit: "<full-git-commit-id>"
baseline:
  tool: "Apache Ant"
  version: "<record-from-ant-version>"
  command: "ant -f build.xml clean verify package"
candidate:
  tool: "Gradle"
  version: "<record-from-gradle-version>"
  command: "./gradlew clean test jar"
environment:
  java: "JDK 21 (same vendor and patch level when comparing bytecode)"
  os: "<record-os-and-architecture>"
  locale: "<record-locale>"
artifacts:
  - logicalName: "application-jar"
    baselinePath: "legacy-dist/sample-app.jar"
    candidatePath: "build/libs/sample-app.jar"
checks:
  - "archive-entries-and-critical-metadata"
  - "test-results"
  - "runtime-smoke"
```

In this example, `verify` and `package` are merely **illustrative target names** for an existing Ant build. Each project must plug in its actual commands, as Ant imposes no universal standard target sequence across all `build.xml` files.

Intentional environmental changes—such as migrating to Gradle while simultaneously upgrading the JDK—must be documented separately because they can skew conclusions. Whenever possible, change one factor across separate passes: **hold JDK/dependencies constant to compare the tool switch first; then upgrade JDK/dependencies as separate changes**.

## 3. Capture the Ant Baseline Before Modifying the Build

Do not wait until `build.xml` is deleted to ask "what did the old build produce?" Before migrating, collect full evidence from a clean, successful Ant build tied to a specific commit.

### 3.1. Record Ant Commands and Environment

In a dedicated checkout for the baseline:

```bash
ant -version
ant -diagnostics
java -version
```

Then run the project's actual targets. For example, if the Ant build defines `clean`, `test`, and `package`:

```bash
ant -f build.xml clean test package
```

`ant -diagnostics` can print environment paths and other details; share only necessary excerpts and avoid exposing logs containing CI secrets. If any target has side effects (uploads, releases, sending external data), select an **equivalent non-mutating build/check target** rather than running `release` for comparison experiments.

Record not just the *intended* command, but also the actual command executed, exit code, tool versions, working directory, `-D` arguments, targets executed, and final artifact paths.

### 3.2. Preserve Identifiable Outputs and Reports

After building, save an isolated snapshot, for example:

```text
comparison/
├── baseline/
│   ├── build-environment.txt
│   ├── build.log
│   ├── dist/
│   │   └── sample-app.jar
│   ├── reports/
│   │   ├── test-results.xml
│   │   └── coverage.xml
│   └── inventory.json
└── candidate/
    ├── build-environment.txt
    ├── build.log
    ├── dist/
    │   └── sample-app.jar
    ├── reports/
    └── inventory.json
```

This is a **reference layout** for a comparison directory, not an Ant default. Real reports may live elsewhere and span multiple XML/HTML files. When archiving results, keep private keys, tokens, passwords, and non-releasable data out of the evidence bundle.

If the baseline itself failed, do not treat that result as a passing standard. Classify pre-existing failures and define criteria: which defects must be fixed, and which belong on an evidence-backed exception list. Having the new build fail in the exact same broken way does not prove a successful migration.

## 4. Map Ant Targets to Work in the New Build

Ant organizes work around targets and `depends`; Gradle uses a task graph, and Maven uses lifecycles and plugins. Differing names do not mean behavior must differ, yet **the existence of a new task does not guarantee it runs the same checks Ant ran**.

| Work to Preserve | Example in Ant | Example Migrated to Gradle | Evidence to Observe |
| --- | --- | --- | --- |
| Clean outputs | `clean` | `clean` | No stale artifacts remain after cleaning |
| Compilation | `compile` + `<javac>` | `compileJava` | Same sources/resources, required flags, and dependencies |
| Testing | `test` + `<junit>` or `<junitlauncher>` | `test` | Full test suite, failures fail the build, reports preserved |
| Packaging | `jar`/`package` + `<jar>` | `jar` or custom packaging task | JAR contains expected contents, manifest, and artifact specs |
| Additional checks | `<checkstyle>`, `<exec>`, custom tasks | Equivalent plugin/task | Rules and failure thresholds preserved |
| Documentation | `javadoc` + `<javadoc>` | `javadoc` | Required pages, links, and resources present |
| Release | `release` depending on checks | CI stage or `publish` task | Releases only verified artifacts |

Names in the table are **common examples**, not automatic one-to-one mappings. For example, Ant might build a WAR, a fat JAR, or multiple distribution files; Gradle's default `jar` only archives outputs of `sourceSets.main` and does not automatically replicate Ant's extra packaging logic.

When mapping, document **inputs, dependency conditions, outputs, and failure conditions** for every step. If legacy Ant ran a `generate-sources` target before `<javac>`, a Gradle build that forgets the generator might still pass locally using leftover generated sources from a prior run. Clean builds on a fresh runner usually catch this bug.

## 5. Small Example: Two Configurations Producing the Same JAR Type

Suppose a project has source `src/main/java/demo/Main.java` and needs a runnable JAR named `sample-app.jar`.

```java
package demo;

public final class Main {
    public static void main(String[] args) {
        System.out.println("Build migration demo");
    }
}
```

### 5.1. Apache Ant Baseline

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="sample-app" default="package" basedir=".">
    <property name="source.dir" location="src/main/java"/>
    <property name="classes.dir" location="build/ant-classes"/>
    <property name="dist.dir" location="legacy-dist"/>

    <target name="clean">
        <delete dir="build/ant-classes"/>
        <delete dir="legacy-dist"/>
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${source.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/sample-app.jar"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="demo.Main"/>
            </manifest>
        </jar>
    </target>
</project>
```

Baseline commands:

```bash
ant -f build.xml clean package
java -jar legacy-dist/sample-app.jar
```

Ant compiles the class, builds a JAR with a manifest supporting `java -jar`, and the program prints `Build migration demo`.

### 5.2. Gradle Candidate

A minimal Gradle Groovy DSL configuration for the same project:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.named('jar') {
    archiveBaseName.set('sample-app')
    archiveVersion.set('')
    manifest {
        attributes('Main-Class': 'demo.Main')
    }
}
```

Commands when the project has a valid Gradle wrapper:

```bash
./gradlew clean jar
java -jar build/libs/sample-app.jar
```

On Windows, use `gradlew.bat clean jar`. The `build.gradle` above uses the Java plugin and a JDK 21 toolchain; the Ant build must be run with a matching toolchain if you intend to compare bytecode under equivalent conditions. This example illustrates **class and manifest packaging** without declaring tests, resources, dependencies, or release tasks of a real project.

The two JARs sit at **different paths**, yet can satisfy the same contract: logical name `sample-app.jar`, containing `demo/Main.class`, declaring `Main-Class: demo.Main`, running cleanly, and printing the same message. In a real migration, also inspect everything else legacy Ant performed beyond this minimal example.

## 6. Comparing Artifacts: From Filenames to Archive Structure

### 6.1. Verify Artifact Count, Types, and Logical Names

First, verify which artifacts each build must produce:

- JAR, WAR, ZIP, or a distribution file set?
- Under what names are artifacts emitted? Do they include versions, classifiers, or architectures?
- Which files are primary artifacts, and which are debug/source/docs?
- Which **paths** do deployment steps or artifact consumers expect?
- Which config resources, scripts, licenses, metadata, or signature files must be packaged?

Changing artifact paths is normal when switching tools; update consumers or provide an intentional compatibility layer. However, dropping an artifact expected by a downstream job is a functional defect even if compilation succeeded.

### 6.2. Compare Whole-File Checksums for Byte-for-Byte Checks

If policy requires strictly identical artifacts, compute SHA-256:

```bash
sha256sum legacy-dist/sample-app.jar
sha256sum build/libs/sample-app.jar
```

On Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "legacy-dist/sample-app.jar"
Get-FileHash -Algorithm SHA256 -LiteralPath "build/libs/sample-app.jar"
```

**Matching hashes** prove identical byte contents under that hash algorithm; **differing hashes** prove only that the two files differ at the byte level. Differences may stem from changed classes/resources, or from entry ordering, ZIP timestamps, compression settings, or build metadata. Never dismiss differing hashes without checking which components changed.

### 6.3. Inspect Entries and Manifests Inside JARs

The JDK ships `jar` to list archive contents:

```bash
jar tf legacy-dist/sample-app.jar
jar tf build/libs/sample-app.jar
```

For directly runnable JARs, confirm at minimum that `META-INF/MANIFEST.MF` contains the proper `Main-Class`. For libraries, inspect public API classes, resources, `META-INF/services`, `module-info.class` (if using the Java Module System), and consumer-facing metadata. For WARs or fat JARs, directory layout and embedded dependencies are also part of the contract.

Do not compare `.class` files alone: a new JAR may preserve every Java class yet lack configuration files, project-bundled truststore certificates, templates, i18n bundles, or SPI service registrations. Such omissions often surface only at runtime.

### 6.4. Generate Comparable Content Manifests with Python

For JAR/ZIP archives, you can compare **entry names and per-entry SHA-256 hashes**. The standard-library Python script below has no build-tool dependencies; it also flags duplicate entry names so entries are not silently overwritten in a dictionary.

Create `tools/jar_inventory.py` in your comparison workspace:

```python
#!/usr/bin/env python3
import hashlib
import json
import sys
import zipfile


def inventory(path):
    result = {}
    with zipfile.ZipFile(path, "r") as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            if info.filename in result:
                raise ValueError(f"Duplicate archive entry: {info.filename}")
            content = archive.read(info)
            result[info.filename] = hashlib.sha256(content).hexdigest()
    return result


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python jar_inventory.py <jar-or-zip>")
    print(json.dumps(inventory(sys.argv[1]), indent=2,
                     ensure_ascii=False, sort_keys=True))
```

Run the script twice:

```bash
python tools/jar_inventory.py legacy-dist/sample-app.jar > ant-entries.json
python tools/jar_inventory.py build/libs/sample-app.jar > new-entries.json
```

With Git, inspect differences using:

```bash
git diff --no-index -- ant-entries.json new-entries.json
```

`git diff --no-index` exits `1` when differences exist; in CI, treat diffs as signals requiring investigation or blocking depending on policy. Because the JSON sorts keys by entry name, ZIP entry ordering and timestamps do not affect the diff. However, the script **does not inspect file permissions, compression flags, timestamps, ZIP signatures, or empty directories**; if those matter for your artifact, check them separately. It also treats nested JARs inside a fat JAR as single binary entries without unpacking them recursively.

For `META-INF/MANIFEST.MF`, even a single-line difference like `Created-By` triggers a diff. This is intentionally conservative: normalize only fields verified not to affect the contract, after confirming they are unused by runtime, signing, or release traceability.

### 6.5. Classify Differences Before Concluding

| Detected Difference | Acceptable? | Verification Step |
| --- | --- | --- |
| Different ZIP timestamps or entry order | Possibly, if non-contractual metadata only | Compare entry lists and per-entry content hashes; check reproducible build requirements |
| Missing or altered `Main-Class` | Usually no, if `java -jar` is needed | Inspect manifest and test launching the JAR |
| Missing `.class` or altered public API | Usually no, unless intentionally changed | Check class structure, API compatibility, and consumer tests |
| Missing `META-INF/services` | Can break `ServiceLoader` discovery | Run service-loading smoke tests and compare resources |
| Changed dependencies inside a fat JAR | Must be reviewed individually | Check dependency graph, versions, and runtime behavior |
| Different compression level, unchanged bytecode | Acceptable under functional equivalence | Verify contents and signing/artifact digest requirements |
| Missing config files or launch scripts | Usually no | Run packaging/deployment smoke tests |
| Changed output paths | Acceptable if pipelines/consumers are updated | Audit upload, download, deploy, and runbooks |

For signed JARs, changing any content or signature-related metadata can invalidate signatures. **Verify signatures after packaging with appropriate tools**, rather than stripping old signatures as a "normalization" trick to make diffs pass.

## 7. Comparing Test and Quality Reports

Two builds that both produce a JAR and exit `0` can still differ in verification depth: the new build might skip tests, run only a subset, or omit reports that CI previously used to gate releases.

### 7.1. Compare Test Suites, Counts, and Statuses

In JUnit XML, useful fields include test count, failures, errors, skipped count, and individual test-case names. For example:

```xml
<testsuite name="demo.UserServiceTest"
           tests="12" failures="0" errors="0" skipped="1">
    <!-- Individual test cases are recorded here. -->
</testsuite>
```

A comparison table might look like this (**illustrative numbers**):

| Metric | Ant Baseline | New Build | Action Needed |
| --- | ---: | ---: | --- |
| Test cases executed | 120 | 120 | Compare test names, not just totals |
| Failures | 0 | 0 | Pass if scope and conditions match |
| Errors | 0 | 0 | Pass if scope and conditions match |
| Skipped | 2 | 5 | Explain why 3 extra tests were skipped |
| Integration test suites | 8 | 0 | Not equivalent; locate missing task |

Matching test counts alone is insufficient: one group of tests may have been substituted for another. Whenever possible, compare **test identities** (`classname`, `name`), statuses, and required suites per contract. Depending on frameworks and report formatters, XML files vary in timestamps, hostnames, stdout/stderr, and ordering; compare **meaningful** fields rather than demanding byte-identical XML.

### 7.2. Compare Coverage and Static Analysis Under Equivalent Conditions

Coverage metrics produced by different plugins/tools may measure differently. Even on identical source code, line/branch coverage percentages can shift because:

- Certain integration tests no longer executed.
- Instrumentation or class filters changed.
- Auto-generated sources are now included in the denominator.
- Coverage tool versions or calculation rules differ.

To compare percentages directly, hold source scope, test sets, and measurement settings constant, or document what changed. Higher coverage does not prove equivalence if the executed test list changed.

Similarly, lint, Checkstyle, PMD, or static analysis reports require comparing **rulesets, severities, file scopes, warning categories, and exit-code policies**. If legacy Ant blocked `error`-level violations while the new build generates a report yet exits cleanly, enforcement weakened even though an HTML report still exists.

### 7.3. Ensure CI Still Collects Reports

Report paths commonly differ across tools:

```text
Ant example:    build/reports/junit/TEST-demo.UserServiceTest.xml
Gradle example: build/test-results/test/TEST-demo.UserServiceTest.xml
```

Update CI upload paths accordingly. Both builds can execute tests properly, yet CI shows "0 tests" simply because the report collector still points at the legacy folder. Distinguish between **tests not running**, **reports not generated**, and **reports existing where CI does not read them**.

On test failures, keep uploading logs/JUnit XML via appropriate conditional CI steps for debugging while **preserving the failing status of the verification step**. Never enable `continue-on-error` on mandatory tests merely to retain reports.

## 8. Comparing Runtime Behavior of the Built Product

Once artifact structure is verified, test what users and integrated systems actually observe.

### 8.1. Command-Line Application Behavior

For the JAR example in Section 5:

```bash
java -jar legacy-dist/sample-app.jar
java -jar build/libs/sample-app.jar
```

Both versions are expected to print `Build migration demo` and exit `0`. In real projects, also verify error scenarios:

- Are valid and invalid arguments handled consistently?
- Do exit codes conform to the published CLI interface?
- Do outputs preserve expected content and machine-readable formatting?
- Do file inputs/outputs match expected paths, encodings, and permissions?
- Does the program handle the same environment variables and JVM properties?

When comparing, separate **stdout** from **stderr** and record exit codes independently. Switching error messages onto stdout in a new build can break downstream scripts parsing output even when text looks similar.

### 8.2. Service/API Behavior

For server applications, practical checks include:

| Area | What to Compare |
| --- | --- |
| Startup | Server starts from the new artifact with the right entry point, port, and profile |
| API | Routes, HTTP statuses, JSON schemas, key headers, and standard errors |
| Security | Auth/authz config, TLS, resource permissions, and secret policies |
| Resources | Templates, static assets, `application.properties`, logging config, and `ServiceLoader` |
| Data interaction | Connections, transactions, migrations, schemas, and error handling |
| Operations | Shutdown, health checks, signal handling, logging, and resource usage |

Do not run comparisons against two live systems sharing mutable data just to collect metrics. Prefer isolated test environments and **known input datasets**, especially for operations sending notifications, processing payments, or mutating records.

### 8.3. Compare Meaningful Outcomes Rather Than Raw Logs

Logs contain differing timestamps, random IDs, thread names, and file paths. Byte-comparing raw logs produces endless noise unrelated to business behavior. Normalize **recognized volatile fields** (such as timestamps in test logs), then compare key events and outcomes:

```text
Scenario: create-user-valid
Input:     same request fixture
Expected: HTTP 201, JSON has valid id, user persisted properly
Ant:      PASS
New build: PASS

Scenario: create-user-invalid
Input:     missing required field
Expected: HTTP 400, defined error code
Ant:      PASS
New build: FAIL (HTTP 500)
```

This example shows that **an artifact can package cleanly yet behave differently**. Any `FAIL` result must block cutover or be addressed as an intentional, approved interface change—never ignored because "the build was green."

## 9. Comparing Behavior of the Build Process Itself

Another migration goal is preserving the **operational semantics** teams rely on—such as test commands, environment parameters, stop conditions, and generated files.

Test scenarios beyond the happy path:

1. **Clean build:** delete outputs, compile, test, package; rely on zero stale files.
2. **Compilation failure:** test a temporary branch with a Java compile error; both Ant and the new build must fail at verification.
3. **Test failure:** an intentionally failing test must fail the CI job; never emit failure XML and proceed to publish.
4. **Missing required dependency:** never silently create a JAR missing classes/resources or substitute an unapproved dependency.
5. **Misconfiguration:** missing required properties/secrets must fail loudly rather than falling back to unsafe defaults.
6. **Repeated runs:** after a successful build, re-running with unchanged inputs must yield contract-consistent results; pay special attention to generated sources and incremental builds.
7. **Fresh runner environment:** from a clean checkout and empty dependency cache, the build must reproduce the artifact against published repository access rules.

In Ant, a `package` target may depend on `test`; when migrating to Gradle, `jar` by default **does not necessarily depend on `test`**. If CI simply replaces `ant release` with `./gradlew jar`, the test gate gets dropped. Choose an aggregate task (such as `check` alongside `jar`) or define explicit pipeline dependencies, and verify that publishing depends on passing verification jobs.

Parameters also require intentional mapping: `-Denv=prod` passing an Ant property **does not automatically translate** to how Gradle reads project properties, system properties, or environment variables. Identify which category each property belongs to, where it is read, and how to pass it cleanly in the new build.

## 10. Building a Comparison Matrix with Acceptance Criteria

A useful comparison report states explicit status and evidence rather than concluding vaguely that "both builds are equivalent." For example:

| Check | Ant Baseline | Candidate | Conclusion | Evidence / Action |
| --- | --- | --- | --- | --- |
| Package `sample-app.jar` | Yes | Yes | Pass | Logical name, format, and consumer paths confirmed |
| `Main-Class` | `demo.Main` | `demo.Main` | Pass | Manifests of both JARs |
| Whole-JAR hash | A | B | Needs analysis | Entry inventory; did timestamps or contents change? |
| Critical entries | 24 | 23 | Fail | Missing `META-INF/services/...` |
| Unit tests | 120/120 | 120/120 | Partial pass | Compare test list and skipped cases |
| Integration tests | 8/8 | Not run | Fail | Add corresponding task/job |
| CLI success | Exit `0` | Exit `0` | Pass | Smoke test with identical input |
| CLI invalid input | Exit `2` | Exit `0` | Fail | Fix error handling or CLI contract |
| CI blocks publish on test failure | Yes | Unverified | Not met | Perform failure injection |

Numbers, hashes, and conclusions in this table are **purely illustrative**. A real matrix requires specific report or artifact paths, source commit, environment, reviewer, and links to CI jobs. Define "pass" criteria before running the comparison rather than moving goalposts after seeing results.

Classify findings into three buckets:

- **Unacceptable differences:** missing APIs/resources, altered runtime errors, dropped tests, bypassed release gates, unapproved dependency version changes.
- **Acceptable explained differences:** new output folder names, non-contractual archive timestamps, ZIP entry ordering, HTML reports with altered layouts carrying identical test data.
- **Intentional changes:** JDK upgrades, library upgrades, packaging restructuring, or behavior fixes; require separate requirements, evidence, and approval rather than being labeled "equivalent" by default.

## 11. Organizing Comparisons in CI/CD

A safe migration period can keep both build paths running long enough to gather evidence:

```mermaid
flowchart TD
    S["Fixed commit + locked inputs"] --> A["Ant baseline: clean, build, test"]
    S --> B["Candidate: clean, build, test"]
    A --> A1["Ant artifacts and reports"]
    B --> B1["New artifacts and reports"]
    A1 --> C["Compare structure, tests, and metadata"]
    B1 --> C
    C --> D["Smoke / contract / integration tests"]
    D --> E{"Acceptance criteria met?"}
    E -->|No| F["Block cutover and candidate release"]
    E -->|Yes| G["Allow migration approval step"]
```

Both jobs can run in isolated environments to prevent output collisions. Next, a `compare` job fetches artifacts/reports **from the exact same commit** and runs comparison scripts. In pipelines with release permissions, `publish` must depend on `compare` and all mandatory tests succeeding; never put `continue-on-error` or `if: always()` on deployment steps.

Exit-code rules must be unambiguous: if comparison detects **unapproved differences**, the script must exit non-zero and CI must block. Printing a `FAIL` table to the console while still exiting `0` creates false-green pipelines. During exploratory trials, a comparison job may run in observation mode per policy, provided it is distinct from official release gates and never declared passing while significant differences remain.

### Example Pseudocode for a Comparator

```text
baseline = load_artifact_and_test_manifest("baseline/")
candidate = load_artifact_and_test_manifest("candidate/")

compare_expected_artifact_set(baseline, candidate)
compare_required_archive_entries(baseline, candidate)
compare_manifest_and_dependencies(baseline, candidate)
compare_test_case_identity_and_status(baseline, candidate)
compare_quality_gates_and_exit_status(baseline, candidate)
run_same_runtime_contract_tests_for_both()

if has_unapproved_difference_or_required_check_failed:
    write_comparison_report()
    exit_nonzero()

write_comparison_report()
exit_zero()
```

This is an **illustrative algorithm**, not runnable code. When implementing it, record artifact identifiers, check names, and check types; distinguish infrastructure/missing-report errors from reports showing failing tests. Missing evidence for a mandatory gate should be treated as **failed**, never assumed passing.

## 12. Avoiding Common Misconceptions

### "Both commands succeeded, so the migration is done"

The new build might skip tests, linting, code generation, or resource packaging. Inspect the task graph, reports, and actual artifacts. Exit code `0` is a **necessary condition**, not complete proof.

### "The two JARs have different SHA-256 hashes, so the new build is broken"

Differences can come from ZIP timestamps, entry order, or compiler flags; classify root causes before concluding. If your organization mandates reproducible builds, byte differences still require policy remediation, but they do not automatically imply broken application logic.

### "Both JARs have the same name and nearly the same size, so they are equivalent"

Filenames and sizes do not prove contents. One missing resource or altered `Main-Class` can break startup. Compare entries, metadata, and behavior.

### "Identical coverage percentages mean the same tests ran"

Coverage may be measured by a different tool, filter, or test set. Compare test identities and measurement setup before comparing percentages.

### "Comparing outputs from a single local run is enough"

Local results can depend on caches, leftover generated files, and personal configs. Run at least one **clean build in a reproducible environment**, comparing against the exact same commit.

### "Minor differences can just be stripped from the report"

If normalizing timestamps or paths, **document the normalization policy and evidence showing why those fields lie outside the contract**. Never strip `META-INF` entries, config files, or dependencies wholesale just to make two lists match.

### "If the application builds right, releasing is safe"

A pipeline could still pass the wrong artifact to `publish` or pick up an artifact from an earlier run. Maintain traceability linking commit, verify job, checksum, and published file. If the Ant baseline is purely a reference build, ensure the legacy path cannot cause unintended side effects during parallel runs.

## 13. Decision and Handover Workflow for Migration

Once evidence is gathered, hand over a migration through the following sequence:

1. **Lock the contract:** which artifacts, tests, behaviors, environments, and release conditions must be preserved.
2. **Record the Ant baseline:** store commit, actual commands, toolchain, artifacts, reports, and exit codes for critical scenarios.
3. **Build the candidate independently:** run a clean build and the same test suite; store outputs under distinct identifiers.
4. **Compare across layers:** whole-file hashes, entries/resources/manifests, dependencies, test/quality reports, and smoke/contract tests.
5. **Resolve differences:** fix bugs or document intentional, approved changes; avoid hiding errors by disabling checks or lowering thresholds.
6. **Test failure paths:** inject compile/test failures or missing config files to confirm CI blocks candidate publishing.
7. **Approve and switch default:** update CI commands, artifact paths, report configs, and user documentation; retain rollback capability within policy limits.
8. **Monitor post-cutover:** use operational checks and metrics to spot discrepancies that surface only under real usage.

A minimal handover evidence pack includes the target/task mapping table, environment profile, artifact list and archive structures, test/report comparison table, smoke/contract test results, explanations for accepted differences, CI gate status, and rollback instructions. Reviewers must be able to trace **which exact artifact was verified and from which source it was built**.

In an Apache Ant build migration, a passing replacement tool is only the starting point. Proving **correct artifacts, complete reports, matching behavior, and reliable CI failure propagation** is what justifies switching the official build path without silently breaking project commitments.
