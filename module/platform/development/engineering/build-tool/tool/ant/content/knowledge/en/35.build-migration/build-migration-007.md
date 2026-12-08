# Criteria for Keeping Ant, Combining Tools, or Concluding a Build Migration

## 1. The Decision Problem After Evaluating a Migration

In a Java project using **Apache Ant**, evaluating a migration to Maven, Gradle, or another build system does not necessarily end with replacing every `build.xml`. Ant may continue serving some modules effectively, coexist with a new tool, or be retired once build capabilities have fully transitioned.

The core challenge is choosing an **operational state aligned with project needs and backed by evidence**:

1. **Keep Ant:** Ant remains the primary build tool for the evaluated scope, with clear maintenance boundaries and ownership.
2. **Combine tools (hybrid):** Ant and another tool coexist temporarily or long-term, each owning an explicit scope and set of outputs.
3. **Conclude migration:** The targeted scope meets acceptance criteria; the primary workflow uses the target tool and Ant execution paths in that scope are retired as planned.

All three outcomes **can be valid**. "Successful migration" does not automatically mean "delete every Ant XML file." If a project retains Ant because replacement costs and risks are high while current needs are well met, that can be a well-founded engineering decision. Conversely, if the project needs standardized dependency resolution, unified test/reporting, plugins, and modern IDE integration while current Ant configs impose heavy maintenance overhead, keeping Ant indefinitely may no longer make sense.

This lesson focuses on defining criteria, gathering evidence, designing tool ownership boundaries, and establishing acceptance gates to conclude a migration in a controlled manner.

## 2. Understand Ant's True Role in the Current System

Ant executes **targets** and **tasks** declared in `build.xml`. A project may use Ant to compile Java, run tests, copy resources, create JARs/WARs, generate code, build installers, or invoke external tools. These steps are typically wired via `depends`, properties, and auxiliary files.

Example:

```xml
<project name="legacy-app" default="package" basedir=".">
    <property name="src.dir" location="src"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="dist"/>

    <target name="clean">
        <delete dir="build"/>
        <delete dir="dist"/>
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"/>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/legacy-app.jar"
             basedir="${classes.dir}"/>
    </target>
</project>
```

This snippet describes a **workflow**, yet does not prove the project manages dependencies thoroughly, has tests, builds reproducible artifacts, or meets release readiness. Before deciding to migrate, inspect everything Ant actually controls:

| Area | Questions to Answer |
| --- | --- |
| Sources and resources | Which source sets does Ant compile? Are there generated files or environment-specific resources? |
| Dependencies | Do JARs come from `lib/`, Apache Ivy, an internal repo, or personal machine paths? Are versions pinned? |
| Testing | Which tests run via Ant? Are there integration tests, database-backed tests, or conditional skips? |
| Artifacts | Does it produce JAR, WAR, ZIP, installers, or multiple artifacts? Are there manifests, signatures, docs, or checksums? |
| Auxiliary tools | Are there `<exec>` shell calls, code generators, third-party tasks, custom Ant tasks, or standalone scripts? |
| CI/CD | Which targets does the pipeline call? Which outputs do release jobs consume? |
| Environment | Which JDK/Ant versions are needed? Are there dependencies on Windows, Linux, encoding, or filesystem behavior? |
| Users | Which commands do developers, CI, release engineers, and automation run? |

Never judge complexity merely by the line count of `build.xml`. A project with a short Ant file calling hidden external scripts can be harder to migrate than a long file composed of standard tasks.

## 3. Define Goals Before Selecting Tools

A sound decision starts with **the problems to solve**, not tool preferences.

For example, a project might aim to:

- **Reduce maintenance time:** replace bespoke scripts for fetching dependencies, aggregating reports, or wiring tests with standard mechanisms.
- **Improve reproducibility:** build from a clean checkout using pinned JDK and dependency versions.
- **Improve CI:** share commands with local workflows, propagate failure exit codes accurately, and provide clear test reports and artifacts.
- **Support multiple modules:** current inter-module dependencies and lifecycle orchestration have grown overly complex.
- **Lower JDK upgrade risk:** manage toolchains, compiler flags, and plugins consistently.
- **Keep a stable legacy product running:** avoid churning a low-change system whose outputs are highly sensitive.
- **Simplify onboarding:** allow new developers to build using documented, reproducibly installable tooling.

Each goal needs verifiable indicators. For example:

| Goal | Data to Collect | Illustrative Acceptance Criterion |
| --- | --- | --- |
| Automated clean build | Time from fresh checkout to `verify` | Succeeds on a standard runner without manual files |
| Reduce dependency errors | Missing-JAR or wrong-version failures over a measurement period | No hidden dependencies in user directories |
| Preserve product behavior | Tests, manifest, classpath, artifacts, and smoke tests | All required behaviors verified equivalent |
| Standardize CI | Commands, JDK, reports, exit codes | Local and CI share a documented, verified entry point |
| Maintainability | Number of mandatory custom scripts and manual steps | Every step has an owner, run method, and clear failure behavior |
| Reduce build time | Repeated measurements across comparable environments | Meets team-agreed threshold |

Thresholds such as "20% faster" or "completes within 10 minutes" are **examples only**, not universal requirements. If no baseline metrics exist, measure first before setting targets.

## 4. When Should You Keep Apache Ant?

Keeping Ant is justified when **the benefits of replacing it do not outweigh the costs and risks**, while the project continues to meet operational needs.

### 4.1. Signals Favoring Keeping Ant

**The build is already stable and reproducible.** From a clean checkout, the team can run standard targets to produce exact artifacts, tests run thoroughly, dependencies arrive via a clear mechanism, and CI fails accurately on errors.

**The project has specialized tasks.** Ant may integrate with an external compiler, a legacy code generator, device-specific packaging, or a specialized release flow. Porting those steps to another tool would introduce substantial glue code without meaningful payoff.

**Low rate of change.** A maintenance-mode application with few dependencies and infrequent edits may not benefit from a complex build lifecycle. However, low churn does **not** excuse skipping security updates, JDK maintenance, or testing.

**The team understands operations well.** Someone owns `build.xml`, main targets are documented, and a recovery plan exists if custom tasks or runtime environments break.

**No unmet requirements.** If the only reason to migrate is "newer tools are more popular" while functional needs remain unchanged, keeping Ant avoids a costly migration project.

### 4.2. Minimum Conditions When Choosing to Keep Ant

Keeping a tool does not mean keeping every existing flaw. An "intentionally maintained Ant" state should ensure:

1. **Primary commands are standardized**, such as `ant clean verify`, with documentation explaining which targets run tests and which produce artifacts.
2. **JDK and Ant versions are managed**, or covered by a supported version matrix.
3. **Dependencies do not rely on hidden files on maintainers' machines**; library origins and versions must be explicit.
4. **The build returns accurate exit codes**; `<exec>`, `<java>`, or test tasks must never silently swallow failures.
5. **CI validates clean builds and stores reports/artifacts** as required by the project.
6. **Critical scripts/custom tasks have assigned owners** and remediation plans when dependencies lose compatibility.
7. **Remaining risks are documented**, especially aging toolchains, scarce maintainer expertise, or shrinking build-environment support.

If an Ant build runs only on one person's laptop, lacks JARs in the repository, and has no environment documentation, "it currently works" is not strong enough evidence to keep it long-term.

### 4.3. Issues Worth Fixing in Ant Before Deciding to Migrate

Several problems can be resolved directly within Ant:

- Compile sources via `<javac>` with explicit `release`/`encoding`.
- Standardize properties and path IDs instead of hardcoding paths.
- Separate `clean`, `compile`, `test`, `package`, and `verify` targets.
- Adopt Ivy or a controlled dependency workflow instead of manually downloaded JARs.
- Wire testing into the primary CI target.
- Fix `<exec>` invocations that ignore error exit codes.
- Log non-sensitive environment and artifact details for easier diagnosis.

If these improvements satisfy your goals with modest effort, keeping Ant is viable. If every improvement requires substantial custom logic and forces you to maintain a bespoke build framework, that signals it is time to consider another tool.

## 5. When Should You Combine Ant with Another Tool?

**Combining tools** fits when part of the current build must stay intact while newer areas clearly benefit from Maven, Gradle, or specialized tooling.

Common scenarios:

| Scenario | Hybrid Approach |
| --- | --- |
| Legacy module relies on critical custom Ant tasks | Keep Ant for that module; new Java modules use Maven/Gradle |
| Existing build generates source code with legacy tooling | Ant runs codegen with defined outputs; new tool compiles and tests |
| Project needs standard dependency graphs and test lifecycles | Maven/Gradle manages new modules; Ant handles only custom packaging |
| CI needs gradual migration without halting releases | CI runs legacy and new builds in parallel for comparison during transition |
| One output must retain a legacy format | Ant builds the legacy artifact; newer steps build remaining artifacts |
| System spans relatively independent repositories/modules | Each part uses the best-fit tool; pipeline coordinates via artifacts or job dependencies |

Long-term coexistence works only with **clear boundaries**. If both Ant and Gradle compile the same sources and write into the same `build/classes` folder, output and artifact ownership become ambiguous.

### 5.1. Assign One Owning Tool per Output

Recommended boundary model:

```text
CI pipeline
   |
   +-- Ant: generate-legacy-sources
   |      └── build/generated/legacy/
   |
   +-- Gradle/Maven: compile + test
   |      └── build/libs/app.jar or target/app.jar
   |
   +-- Dedicated packaging tool (if needed)
          └── dist/release.zip
```

Ownership table:

| Output | Designated Owner | Consumer | Notes |
| --- | --- | --- | --- |
| `generated/legacy/*.java` | Ant | Gradle/Maven | Only one step may overwrite |
| `build/classes` or `target/classes` | New compiler tool | Test, package steps | Do not let Ant modify concurrently |
| `build/reports/tests` or `target/surefire-reports` | Test runner tool | CI | CI reads reports from the exact path |
| `dist/release.zip` | Selected packaging step | Deployment | Clear artifact origin and version |

Assigning a single "owner" per output prevents race conditions, stale files, and hard-to-reproduce bugs.

### 5.2. Choose the Orchestration Direction

Three patterns are common:

**CI orchestrates both tools:**

```text
CI:
  1. ant generate-legacy
  2. ./gradlew test assemble
  3. publish Gradle artifact
```

Pros: clear commands, separate logs, and easy-to-inspect failure states. Con: developers may need to run two commands locally unless a maintained wrapper script or composite entry point is provided.

**Ant invokes the new tool:**

```xml
<project name="bridge" default="verify">
    <target name="legacy-generate">
        <!-- Run legacy custom task to produce required output -->
    </target>

    <target name="modern-verify" depends="legacy-generate">
        <exec executable="gradle"
              dir="modern-module"
              failonerror="true">
            <arg value="verify"/>
        </exec>
    </target>

    <target name="verify" depends="modern-verify"/>
</project>
```

This is an **illustrative pattern**: it assumes `modern-module` defines a `verify` task and `gradle` is installed on `PATH`. In practice, prefer the project's Gradle Wrapper if using Gradle, and handle Windows/Linux launcher names appropriately. Ant `<exec>` must pass arguments, working directory, and failure propagation correctly. With `failonerror="true"`, a non-zero exit code fails the target so CI never reports false success.

**The new tool invokes Ant:**

```text
Gradle/Maven lifecycle
   |
   +-- Explicitly configured integration step
         |
         +-- ant -f legacy/build.xml generate-legacy
```

This fits when the new tool already owns most of the workflow and Ant handles only a specialized task. Configure timing, inputs/outputs, working directory, error propagation, and dependencies carefully. Never let Ant invoke Gradle while Gradle invokes that same Ant target, creating an infinite loop.

**Selection rule:** establish **one primary entry point** for developers and CI per buildable product, even if multiple tools run underneath. Document that primary entry point clearly.

### 5.3. Use Artifacts as the Contract Between Tools

When Ant generates source code or JARs consumed by Gradle/Maven, the interface contract should specify:

- Artifact paths and structure.
- Format version, encoding, and Java bytecode version if applicable.
- Rules for creating fresh outputs vs. cleaning old outputs.
- Completion criteria and `fail` conditions when artifacts are missing.
- Revision/version propagation if artifacts need traceability.
- Who has write permission vs. read-only access.
- Whether CI captures logs/reports from both sides.

For example, an existence check for an artifact produced by an earlier step:

```xml
<target name="verify-generated-source">
    <available file="build/generated/legacy/com/example/Generated.java"
               type="file"
               property="legacy.generated.exists"/>

    <fail unless="legacy.generated.exists"
          message="[verify-generated-source] Missing Generated.java from Ant generate-legacy"/>
</target>
```

Checking file existence is only a **preliminary check**; for critical artifacts, also validate schemas, contents, hashes, or run actual compilers/tests. Never treat `available` alone as complete integration proof.

## 6. When Should You Migrate Completely Off Ant?

Lean toward full migration when multiple conditions hold simultaneously:

- Most sources, tests, dependencies, and artifacts are cleanly modeled in the new tool.
- Ant serves only as a wrapper invoking scripts or calling the new tool itself without adding value.
- Maintaining two tools inflates CI complexity, onboarding effort, and troubleshooting costs.
- Legacy custom tasks can be replaced with standard plugins/tasks or cleanly interfaced steps.
- Remaining Ant targets have no external callers, or callers have a migration plan.
- Sufficient tests and evidence confirm the new artifact matches required behaviors.
- The new toolchain has clear owners, docs, dependency governance, and a rollback plan during rollout.

Example progression:

```text
Before:
  CI → ant clean verify package release

Transition:
  CI → ant legacy-generate
     → gradle clean test assemble
     → compare artifacts/reports

After:
  CI → gradle clean test assemble
     → publish new artifact

Ant portion:
  Removed from critical path,
  no remaining consumers, and no active tasks to maintain.
```

However, not every project needs to reach that final state. **Concluding a migration project** can mean formally deciding to retain a portion of Ant when those targets have owners, clear boundaries, and sustainable operations. Distinguish between *concluding a migration project because objectives are met* and *retiring Ant entirely*.

## 7. Decision Matrix: Keep, Combine, or Replace

The table below helps evaluate each criterion. Ratings of "low/medium/high" should be backed by project evidence, not gut feel.

| Criterion | Favors Keeping Ant | Favors Combining Tools | Favors Full Migration |
| --- | --- | --- | --- |
| Ant build stability | High; clean builds reproduce reliably | Stable in legacy areas; new parts need another tool | Frequent errors hard to solve within Ant |
| Reliance on custom tasks | Many critical tasks with no drop-in replacement | Keep only specialized tasks | Replaced or no longer needed |
| Dependency graph | Simple and clearly managed | Partial advanced management needed | Most of the project benefits from new tool's lifecycle/dependencies |
| Module count and variants | Few, easy to track | Legacy and new modules cleanly separated | Complex multi-module synchronization needed |
| Dual-tool operating cost | Zero added overhead | Acceptable with explicit boundaries | Exceeds the value of keeping Ant |
| Artifact-change risk | High; equivalence is hard to verify | Requires shadow runs/transition phase | Sufficiently covered by tests and gates |
| JDK/toolchain upgrade needs | Ant meets requirements well | Old Ant in one branch; new branch needs upgrades | Ant/custom tasks block upgrades |
| Team capability | Maintainers know Ant well | Owners exist on both sides | Team is proficient in the new tool |
| Migration time and budget | Constrained; no urgent driver | Can migrate module by module | Sufficient resources and acceptance roadmap |

### 7.1. Practical Scoring Template

You can evaluate options using **weights**, for example:

| Criterion | Example Weight | Keep Ant (1–5) | Combine (1–5) | Replace (1–5) |
| --- | ---: | ---: | ---: | ---: |
| Meets functional needs | 30% | 4 | 5 | 5 |
| Rollout risk | 25% | 5 | 4 | 2 |
| Two-year maintenance cost | 20% | 2 | 3 | 5 |
| Reproducibility and CI | 15% | 3 | 4 | 5 |
| Team skill and onboarding | 10% | 4 | 3 | 4 |

Scores in this table are **hypothetical illustrations**, not defaults for any real project. When computing weighted totals, use:

\[
S_{\text{option}}=\sum_i w_i \times s_i,\qquad \sum_i w_i=1.
\]

Here `w_i` is the team-agreed importance weight and `s_i` is the evidence-backed score. Weighted totals clarify trade-offs, but **never override mandatory constraints**: a high-scoring option must still be rejected if it violates legal, security, artifact, or operational requirements.

### 7.2. Set "Disqualifying Conditions" Before Scoring

Examples of conditions that immediately disqualify an option:

- Cannot produce an artifact accepted by the current deployment system.
- Cannot run mandatory tests, yet the pipeline still reports success.
- Part of the build relies on personal credentials or an unsupported custom task.
- No recovery plan exists if a release-mechanism change causes major impact.
- Unable to verify that codegen, package signing, or security checks remain intact.

Define these conditions from project realities. Never let a high "maintainability" score compensate for losing a mandatory capability.

## 8. Verifying Equivalence Between Ant and the New Tool

A migration delivers value only when **required outputs and behaviors** are preserved. Both commands returning exit code `0` is a necessary condition, not sufficient proof.

### 8.1. Map Responsibilities Before Implementing

Example mapping table:

| Responsibility | Current Ant | Target Tool | Outputs to Compare |
| --- | --- | --- | --- |
| Clean outputs | `clean` | `clean` | No stale artifacts interfering |
| Source generation | `generate-sources` | Chosen task/plugin | Generated sources, encoding, class names |
| Main compilation | `compile` | `compileJava` or `compile` | Target release, classes, resources |
| Test compilation | `compile-tests` | `compileTestJava` / `test-compile` | Test classpath and discovered test count |
| Test execution | `test` | `test` | Test pass/fail/skip and reports |
| Packaging | `package` | `jar`/`assemble`/`package` | Artifacts and critical metadata |
| Docs generation | `docs` | Equivalent task/plugin | Required files/formats/links |
| Publishing | `publish` | Equivalent task/job | Destination, access controls, version, idempotency |

Task names above are **examples** that vary across tools and plugins. Read actual build scripts to establish equivalence rather than inferring from names alone.

### 8.2. Verify Across Multiple Levels

**Level 1 — Build interface:** standard commands exist for clean, verify, and package, locally and in CI; errors exit non-zero whenever they must fail.

**Level 2 — Task scope:** identical source sets, resources, generated files, test suites, and mandatory skip conditions.

**Level 3 — Artifacts:** filenames, JAR/WAR/ZIP layouts, critical entries, manifests, runtime configs, and classfile compatibility.

**Level 4 — Behavior:** smoke tests and integration tests against the target runtime; the new artifact behaves like the old one at integration boundaries.

**Level 5 — Reproducibility and operations:** clean checkout, standard CI runner, pinned dependencies, clear failure reporting, and working release/rollback if in scope.

Distinguish **functional equivalence** from **byte-for-byte identity**. Two JARs may differ in timestamps, entry order, or metadata yet contain equivalent executable programs. If the project mandates reproducible artifacts, hashes must match under controlled build conditions; otherwise, compare manifests, classes, resources, and runtime behavior.

### 8.3. Example of Gathering Artifact Evidence

With two artifacts built into separate folders:

```bash
jar tf artifacts/ant/app.jar
jar tf artifacts/new/app.jar

javap -verbose -classpath artifacts/ant/app.jar com.example.App
javap -verbose -classpath artifacts/new/app.jar com.example.App
```

On Linux/macOS, compute:

```bash
sha256sum artifacts/ant/app.jar
sha256sum artifacts/new/app.jar
```

On Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath artifacts/ant/app.jar
Get-FileHash -Algorithm SHA256 -LiteralPath artifacts/new/app.jar
```

If hashes differ, investigate differing files/metadata before assuming logic changed. If hashes match, that proves identical bytes at comparison time, yet **does not by itself prove** all deployment requirements were exercised.

### 8.4. Define "Sufficiently Equivalent"

Each project type carries a different contract. For example:

- **Library:** artifact coordinates, public API, bytecode compatibility, transitive dependencies, and test outcomes.
- **Web application:** WAR/JAR, resources, classpath, port/config, startup, health checks, and integration tests.
- **Desktop application:** installer, resources, signatures, bundled runtime, and post-install paths.
- **CLI tool:** binary name, flags/arguments, exit codes, stdout/stderr, and cross-OS execution.
- **Code generator:** generated file paths, schemas, encoding, idempotency on re-runs, and impact on sources.

"Sufficiently equivalent" must be agreed upon **before removing the legacy build path**, avoiding relaxing criteria later when missing functionality surfaces.

## 9. Incremental Migration Strategy

Incremental migration surfaces discrepancies early without destroying a working build path before evidence exists.

### Phase A — Inventory and Establish a Baseline

Collect:

- List of targets invoked locally, in CI, by releases, and by automation.
- Inputs/outputs of each target, custom tasks, scripts, properties, and dependencies.
- Supported Ant, JDK, library, and OS versions.
- Standard clean-build commands.
- Test reports, sample artifacts, build times, and common failures.
- Side-effecting tasks: uploads, signing, deploys, or creating/deleting data outside the workspace.

An input/output map—not copying `build.xml` line-by-line into a new DSL—is the right basis for choosing migration boundaries.

### Phase B — Choose a Low-Coupling Scope

For instance, migrate a standalone library module with simple dependencies, or migrate compile/test without release steps. Avoid starting with a complex release target that builds, signs, and deploys all at once before understanding the entire flow.

### Phase C — Build the New Path Alongside the Old Path

During this phase:

```text
Source revision X
    |
    +-- Ant clean + verify + package
    |        └── artifacts/ant/
    |
    +-- New tool clean + verify + package
             └── artifacts/new/

Compare tests, artifacts, logs, timings, and behavior.
```

Both paths must use **isolated output directories** to prevent file contention. If both share a dependency cache, understand cache locking and isolation mechanics.

### Phase D — Switch the Primary Path in One Clear Change

Once equivalence criteria pass, update CI so the new tool becomes the **primary build path** for the migrated scope. During transition, Ant may remain available for rollback or comparison, with a defined sunset window and accountable owner.

Never allow both pipelines to publish the same artifact coordinates to a release repository without coordination; doing so risks overwrites or untraceable artifacts.

### Phase E — Narrow or Retire the Ant Portion

Evaluate any remaining Ant targets:

- Do any callers still invoke them?
- Are any artifacts produced exclusively by Ant?
- Have all mandatory tests/manifests/resources been migrated?
- Can CI and developers run a single unified build command?
- Is there an intentional reason to retain Ant for legacy support?

Delete build files/targets only after confirming no required dependencies remain. If keeping Ant in a hybrid model, document the rationale, scope, owner, and scheduled review date.

## 10. Establish Acceptance Gates to Conclude the Migration

A migration project should define a clear **Definition of Done** per scope. For example:

| Criterion Group | How Proven | Status |
| --- | --- | --- |
| Complete functional scope | Target → new task map; zero mandatory steps omitted | Mandatory |
| Clean build from fresh checkout | Runs on standard runner with pinned toolchain | Mandatory |
| Managed dependencies | Explicit origins and versions; no mysterious local JARs | Mandatory |
| Correct compile/test | Test reports, bytecode release level, failure modes verified | Mandatory |
| Contract-compliant artifacts | Verified names, contents, APIs, manifests, and functionality | Mandatory |
| CI uses new path properly | Clear primary job/target; logs and exit codes reflect failures | Mandatory |
| Deployment/rollback | Rollback procedure defined for release-impacting changes | Risk-dependent; typically mandatory for releases |
| Legacy Ant callers | Migrated or wrapped with an explicit sunset timeline | Mandatory when retiring Ant |
| Documentation and owners | Local/CI guides updated; clear maintainers for new toolchain | Mandatory |
| Post-cutover monitoring | Track failures, build times, and deployments over a review period | Recommended |

In practice, teams can add gates for security, SBOMs, artifact signing, dependency licenses, vulnerability scans, or performance benchmarks if already part of the contract. Replacing Ant with a new tool does not satisfy those obligations automatically.

### 10.1. Distinguish "Scope Complete" from "Retire Ant"

**Scope complete:** module `core-api` migrated to Maven/Gradle, builds and tests fully, and all callers use the new path. The repository still uses Ant for `legacy-packager`; this does not invalidate completing `core-api` if the scope was clearly bounded.

**Full Ant retirement:** zero Ant targets remain on the build/test/release critical path, all required custom tasks have been replaced or extracted into standalone components, callers are updated, and supported paths no longer require Ant docs or installation. Only then is there justification to delete or archive the corresponding `build.xml`.

**Decision to stay hybrid:** Ant continues producing a contracted legacy artifact while new modules run on the new tool, CI coordinates both clearly, and the project concludes in an accepted mixed operational model. In that case, do not force deleting Ant merely to chase "100% migration."

### 10.2. Do Not Conclude Based Solely on "Green CI"

A green CI status can be insufficient if:

- The `verify` target does not actually run mandatory tests.
- The new tool builds a JAR missing resources or manifest entries.
- An `<exec>` script swallows errors instead of failing the build.
- CI runs a newer JDK while production runs an older JVM.
- A codegen or packaging branch runs only during releases and was never tested.
- Local builds rely on files developers must create by hand.
- An external job outside the repository still invokes a deleted Ant target name.

A strong acceptance gate checks **the committed scope** and documents supporting evidence. If a condition cannot be tested, explicitly log the residual risk and its owner before declaring completion.

## 11. Reducing Risk While Maintaining Two Systems During Transition

Running Ant and a new tool concurrently introduces distinct risks.

### 11.1. Maintain a Single Source of Truth for Dependency Versions

If Ant uses `lib/example-api-1.2.jar` while Gradle/Maven resolves `example-api:1.4`, the two pipelines can produce different bytecode or behavior. Inventory all dependencies and versions, then designate which system serves as the authoritative config source at each stage.

For example:

| Dependency | Legacy Ant | New Tool | Action |
| --- | --- | --- | --- |
| Internal API | JAR in `lib/` | Dependency from internal repository | Pin version and checksum verification |
| Logging library | Local JAR | Declared dependency | Check version/transitive conflicts |
| Test framework | Legacy Ant task and JARs | New plugin/test runner | Compare discovered tests and skip/failure handling |
| Java platform | `source/target` | Toolchain/`release` | Standardize target Java runtime |

### 11.2. Never Write to the Same Output Directory

If both Ant and Gradle write into `build/classes`, one build can pick up stale classes from the other. Use separate directories:

```text
build/ant-classes/
build/ant-dist/
build/gradle-output/       # Or standard directories managed by Gradle
```

If the new tool defaults to a folder like `build/`, avoid placing Ant outputs inside subdirectories cleaned by the new tool. Hand off artifacts between regions only through explicit, owned transfer steps.

### 11.3. Never Let Two Pipelines Publish Simultaneously

In shadow builds, **run and archive artifacts for comparison**, while granting publish/deploy permissions solely to the designated primary path. Allowing both pipelines to publish version `1.0.0` can leave the repository with an artifact of unknown provenance.

When transferring release authority from Ant to the new tool, establish an explicit cutover point and clear traceability from commit/release to published artifact.

### 11.4. Avoid Circular Calls and Silent Failures

An orchestration hazard:

```text
Ant target verify → calls Gradle verify
Gradle verify     → calls Ant target verify
```

This creates a logical infinite loop. In hybrid setups, pick one orchestration direction or let CI drive each step sequentially.

Additionally, if Ant invokes an external command via `<exec>`, ensure non-zero exit codes fail the build promptly:

```xml
<exec executable="mvn"
      dir="modern-module"
      failonerror="true">
    <arg value="-B"/>
    <arg value="verify"/>
</exec>
```

This assumes Maven is on `PATH` and `modern-module` is a Maven project. On Windows/Linux, verify launcher discovery in each environment. Here `failonerror="true"` prevents Ant from reporting success when the child process exits with an error.

## 12. Illustrating a Modular Transition Path

Suppose a project has:

```text
repository/
├── legacy-generator/
│   └── build.xml             # Generates Java sources in legacy format
├── service/
│   └── build.gradle          # Compiles, tests, packages
└── ci/
    └── pipeline-definition
```

Ant currently generates Java sources needed by `service`. If the generator is stable and difficult to replace, Ant can remain as an isolated step.

### 12.1. Ant Owns Code Generation

This `legacy-generator/build.xml` illustrates the output contract. Real code generation might use a custom task, so this example uses an existing template file to show artifact handoff:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="legacy-generator" default="generate-sources" basedir=".">
    <property name="input.file" location="templates/Generated.java"/>
    <property name="output.dir" location="../generated/legacy"/>

    <target name="check-input">
        <available file="${input.file}"
                   type="file"
                   property="input.exists"/>
        <fail unless="input.exists"
              message="[check-input] Missing templates/Generated.java"/>
    </target>

    <target name="generate-sources" depends="check-input">
        <mkdir dir="${output.dir}"/>
        <copy file="${input.file}"
              tofile="${output.dir}/Generated.java"
              overwrite="true"/>
        <echo level="info"
              message="[generate-sources] Created ${output.dir}/Generated.java"/>
    </target>
</project>
```

Here, `templates/Generated.java` must exist and be valid Java compatible with the new tool's source set. `<copy>` merely illustrates handoff—it is **not an actual code generator**. A real generator must emit outputs matching expected schemas/package names and fail clearly when generation fails.

For reproducibility, clean only `generated/legacy` before running per the generator step's contract; avoid sweeping into directories owned by the new tool.

### 12.2. CI Orchestrates Step by Step

Pseudo-pipeline:

```text
check out exact commit
  ↓
set up agreed JDK and Ant
  ↓
ant -f legacy-generator/build.xml generate-sources
  ↓
verify generated/legacy/Generated.java and output conditions
  ↓
set up pinned Gradle/Maven version
  ↓
run service tests + packaging
  ↓
verify artifacts, reports, and smoke tests
  ↓
publish only the selected artifact from the new tool
```

Here Ant holds one clear responsibility: producing sources from defined inputs. The new tool owns compilation, testing, and packaging. If the generator is replaced later, the team swaps only that step and verifies the output contract without rewriting the entire test/packaging pipeline.

### 12.3. When Can This Model Conclude?

There are two valid answers:

- **Stay hybrid:** the Ant generator remains a supported component with an owner and tests; primary CI runs both Ant and the new tool. Migration of `service` is complete.
- **Retire Ant:** the generator is replaced by another mechanism preserving the same output contract; no callers invoke Ant anymore; the new build command runs from a clean checkout with full gates. Only then can Ant be retired and uninstalled from this scope's build environment.

## 13. What Should an Architecture/Build Decision Record Contain?

The final decision should be clear enough for another team to understand why a tool was kept or replaced. A concise template:

```markdown
# Build Decision for Module service

## Context
- Which targets does Ant currently handle?
- What issues were measured or observed?

## Scope
- Which modules, artifacts, and CI jobs are covered?
- What lies outside the scope?

## Options Evaluated
- Keep Ant
- Combine Ant with a new tool
- Full migration

## Criteria and Evidence
- Artifact correctness
- Tests and compatibility
- Toolchain and dependencies
- Operational cost
- Release risk

## Decision
- Selected option
- Rationale and trade-offs
- Owner/output boundaries if hybrid

## Verification and Review Milestones
- Standard local/CI commands
- Completion gates
- Accountable owner
- Unresolved risks
```

This template prevents vague decisions like "keep Ant because it's familiar" or "use Gradle because it's modern." It also distinguishes **an intentional hybrid decision** from **an unfinished migration lacking an owner**.

## 14. Signals to Revisit the Decision

Even after deciding to keep Ant, revisit the decision if:

- A Java version upgrade breaks critical custom tasks.
- Manual dependency management causes recurring maintenance failures.
- New modules multiply rapidly and build coordination becomes unwieldy.
- CI is forced onto unsupported images or runtimes solely for one Ant step.
- New artifact mandates (SBOMs, signing, provenance, or compliance policies) are hard to meet in the current pipeline.
- The sole maintainer who understands custom tasks leaves without documentation or handover.
- Performance or time-to-feedback targets fail despite obvious optimizations.

Conversely, after choosing to migrate, re-evaluate if evidence shows risks exceed projected benefits. You can narrow the scope, migrate independent modules first, or settle on a stable hybrid boundary.

A sound engineering decision always includes **trigger conditions for re-evaluation** rather than treating any choice as permanent.

## 15. Decision-Making Exercises for Three Scenarios

### Scenario A — Low-Change Legacy Application

A Java 8 app has around ten Ant targets, one custom packaging task, and few dependencies. CI clean builds pass, tests exist, and artifacts release reliably. The company plans no architectural changes.

**Exercise:**

1. List costs and risks of migrating to Maven/Gradle.
2. Identify improvements worth making in Ant without changing tools.
3. Choose minimum gates to validate the decision to keep Ant.
4. Define conditions that force a review (such as needing a runtime upgrade or losing custom task support).

Hint: keeping Ant can be sensible if evidence shows low migration payoff, provided the current build remains maintainable and operable.

### Scenario B — Repository with a Legacy Generator and a New Service

An Ant task generates Java sources from a legacy model. A new service needs dependency graphs, integration tests, and a modern packaging lifecycle.

**Exercise:**

1. Assign owners for generated sources, classfiles, test reports, and final artifacts.
2. Design the pipeline so tools never write to the same output.
3. Choose the orchestration model: CI running two commands or one tool acting as orchestrator.
4. Define conditions required before the new service may publish.
5. Propose criteria for deciding whether to stay hybrid long-term or replace the generator.

Hint: combining tools often fits when the generator interface is clean and keeping it lowers migration risk.

### Scenario C — Most of the Build Has Already Migrated

Gradle compiles, tests, packages, and publishes. `build.xml` contains only one target calling `gradle build`; however, an old CI script still runs `ant release`.

**Exercise:**

1. Inventory callers still invoking Ant.
2. Check whether Ant still owns any independent output or capability.
3. Plan the update of CI scripts to the new primary entry point.
4. Choose acceptance gates before deleting the wrapper and dropping Ant from runners.
5. Propose a rollback plan during cutover if a release fails.

Hint: retiring Ant is justified once all callers and mandatory tasks have moved, equivalence evidence is verified, and releasing works properly.

## 16. Common Pitfalls When Reaching a Conclusion

| Mistake | Why It Is Dangerous | Improvement |
| --- | --- | --- |
| "Newer tools are always better" | Ignores risks in custom tasks, artifacts, and legacy systems | Decide based on goals and evidence |
| "If Ant still builds, keep it forever" | Ignores reproducibility, maintainer depth, and end-of-life toolchains | Set operational gates and review cycles |
| Running two tools into the same output | Mixes classes, resources, and stale files | Assign a single owner per directory |
| Both pipelines publish the same version | Impossible to tell which pipeline produced the release artifact | Grant publish rights to one pipeline at a time |
| Comparing only exit code `0` | Tests or resources may disappear while builds stay green | Compare task scope, reports, artifacts, and smoke tests |
| Dropping Ant before updating external callers | Legacy CI, scripts, and releases break | Inventory and migrate callers methodically |
| Keeping an Ant wrapper indefinitely | Adds overhead and obscures the real entry point | Document purpose, owner, and retirement date, or formalize hybrid |
| Assuming matching target names mean equivalent behavior | `verify` in two tools may run different tasks | Map actual behavior task by task |
| Assuming differing hashes mean broken functionality | ZIP/JAR files vary in timestamps/metadata | Compare manifests, classes, resources, tests, and byte-reproducibility rules |
| Ignoring the target runtime | Compilation passes while deployment fails on bytecode/classpath | Run smoke/integration tests on the supported runtime |

## 17. Conclusion

All three outcomes—**keeping Ant, combining tools, or concluding a migration**—can be the right engineering choice. Decisions rest on requirement fit, maintenance cost, reproducibility, change risk, and evidence preserving product commitments.

Keep Ant when the existing build meets requirements at reasonable cost with clear ownership. Combine tools when legacy and modern portions have clean input/output boundaries without overlapping owners or circular calls. Retire Ant from a migrated scope only when all mandatory work, callers, tests, and artifacts have transitioned, CI runs the new path reliably, and acceptance gates are verified.

A migration project can conclude successfully in an **intentionally maintained hybrid model**. What matters is that the decision is documented, operational boundaries are transparent, and the primary build path can be executed, verified, and maintained by the whole team.
