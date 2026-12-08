# Optimizing Pipelines by Impacted Modules and Real Dependencies

**Topic:** Build Tool Gradle  
**Knowledge Group:** Build Performance

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **building only the module with changed files** is insufficient when that module has **downstream consumers**.
2. Distinguish the **project dependency** graph from the **task execution dependency** graph, as well as the two directions: **dependencies (upstream)** and **dependents (downstream)**.
3. Compute the **impacted module set** by combining changed files, file-owning modules, and the **reverse transitive closure** of the dependency graph.
4. Understand why running **:app:check** causes Gradle to build upstream library outputs **without automatically running all tests of those upstream libraries**; the pipeline must select the right check/test tasks explicitly.
5. Distinguish **api** vs. **implementation** in `java-library`, and separate **compile avoidance** / **incremental compilation** from choosing which modules require regression tests.
6. Design a **fail-closed** policy for global changes: `settings.gradle`, root Gradle config, `buildSrc`/`build-logic`, Gradle Wrapper, version catalogs, dependency locks, CI scripts, generated code, and unmapped files.
7. Build a **multi-project Gradle Groovy DSL + Java 17** repository with five modules (`:contracts`, `:billing`, `:notifications`, `:app`, and independent `:tools`), run the application, and verify modules with real tasks.
8. Write a Python 3 script using only the standard library to select **Gradle task paths** from a Git diff and dependency graph, supporting file deletions/renames and safe fallbacks.
9. Run the pipeline via a shell script with proper error handling that never swallows impact-analyzer failures or produces false-greens on unexpected empty task lists.
10. Combine module selection with **--parallel**, **Build Cache**, **Configuration Cache**, up-to-date checks, Java toolchains, tests, and build quality checks.
11. Structure layered verification: fast PR impacted checks, downstream consumer smoke/integration tests, scheduled full/regression builds, and release gates.
12. Measure **correctness before time saved**: false negatives, selected task count, cache hits, critical-path duration, diff-analysis overhead, and feedback speed.
13. Identify scenarios requiring wider module selection or full runs: API changes, runtime behavior, public resources, dependency substitution, `testFixtures`, annotation processors, schema contracts, and plugin/settings changes.

**Guiding principle:** Gradle executes only the task outputs genuinely needed inside a requested graph, thanks to its dependency graph, up-to-date checks, incremental compilation, and Build Cache. **Pipeline QA scoping** is a separate decision layer: you must select every module potentially impacted by a change, not merely directories containing edited files. A flawed impact strategy can run very fast while missing regressions.

## 1. Two Different Questions in a Pipeline

On a Git change, separate two questions:

**Question A — Which modules could be affected in behavior?**

For instance, library `:contracts` modifies a public data type used by `:billing` and `:notifications`. `:app` uses both of those modules. Thus `:billing`, `:notifications`, and `:app` are all potentially impacted, even though the Git diff only touches files under `contracts/`.

**Question B — Which tasks must Gradle execute to satisfy the selected checks?**

Once the pipeline requests `:app:check`, Gradle determines which upstream compilation/processing outputs are needed to compile and test `:app`. They are wired via task dependencies or variant-aware project dependencies. However, that **does not mean** `:contracts:check` or `:billing:check` was requested.

~~~text
Git diff
    |
    v
Changed files
    |
    v
Owners: :contracts, :billing, ...
    |
    v
Reverse dependency closure  ─────→ Impacted modules
                                     |
                                     v
                   Select :module:check tasks
                                     |
                                     v
                     Gradle task dependency graph
                                     |
                         +-----------+-----------+
                         |                       |
                   Upstream outputs        Tests/checks of
                   needed to consume       selected modules
                         |                       |
                         +-----------+-----------+
                                     |
                                     v
                        Actual QA / task outcomes
~~~

**Do not confuse one layer with the other.** Gradle's task graph does not automatically know your team wants regression tests run for every downstream consumer; conversely, a directory-based Git diff does not know your actual project dependency topology.

### 1.1. Four easily confused concepts

| Concept | Question answered | Example |
|---|---|---|
| Changed module | Which module owns the edited file? | `contracts/src/main/java/...` |
| Upstream dependency | Which module does this module need? | `:billing` needs `:contracts` |
| Downstream dependent | Which module needs this module? | `:app` needs `:billing` |
| Task dependency | Which task must finish before the selected task? | `:app:compileJava` needs classes/variant from `:billing` |

**Incorrect assumption:** “We edited a file in `:contracts`, so running `:contracts:check` alone is enough because Gradle builds everything related.” Gradle only runs tasks within the requested graph; it does not automatically trigger every downstream regression suite.

### 1.2. “Impacted” has multiple dimensions

1. **Compile affected:** Changing public API/ABI, classpath, type signatures, or annotations can force consumers to recompile.
2. **Runtime affected:** Keeping the ABI intact while changing method behavior, outputs/side effects, or runtime resources.
3. **Test affected:** Consumer tests asserting integrated behavior or assumptions may fail.
4. **Packaging affected:** Changing manifests, assets, service loader files, native libraries, or dependency versions.
5. **Build configuration affected:** Editing plugins, settings, Gradle properties, task wiring, generated sources, or CI scripts.
6. **Deployment/release affected:** Artifact coordinates, publication metadata, container images, migration scripts, and quality gates.

A change can let Gradle skip recompiling a consumer via **compile avoidance** yet still require **running consumer integration tests** because runtime behavior changed.

## 2. The Module Graph: Reading Direction Properly

Consider five modules:

~~~text
:contracts
    |
    +----------> :billing --------+
    |                             |
    +----------> :notifications --+--> :app

:tools                            (independent)
~~~

Arrows point **producer → consumer**. In `build.gradle`, dependencies are declared in the reverse direction:

~~~groovy
// billing/build.gradle
dependencies {
    api project(':contracts')
}

// notifications/build.gradle
dependencies {
    implementation project(':contracts')
}

// app/build.gradle
dependencies {
    implementation project(':billing')
    implementation project(':notifications')
}
~~~

Thus:

- **upstream(:app)** includes `:billing`, `:notifications`, and transitively `:contracts`.
- **downstream(:contracts)** includes `:billing`, `:notifications`, and `:app`.
- **downstream(:billing)** includes `:app`.
- **downstream(:notifications)** includes `:app`.
- **downstream(:app)** has no downstream project consumers in this example.
- **:tools** is unrelated to the modules above.

### 2.1. Reverse transitive closure

Suppose:

~~~text
DEPENDS_ON[:billing]       = {:contracts}
DEPENDS_ON[:notifications] = {:contracts}
DEPENDS_ON[:app]           = {:billing, :notifications}
DEPENDS_ON[:contracts]     = {}
DEPENDS_ON[:tools]         = {}
~~~

If changed modules are **C = {:contracts}**, the conservative impacted set is:

~~~text
I = C ∪ downstream(C)
  = {:contracts, :billing, :notifications, :app}
~~~

This is the **reverse transitive closure**. It includes the changed module itself plus every module directly or indirectly depending on it.

If changed modules are `{:billing, :tools}`:

~~~text
I = {:billing, :app, :tools}
~~~

`:notifications:check` is skipped despite sharing the repo, assuming the dependency graph is complete, no global files changed, and tests/behavior are independent. Note that upstream producer tasks may still appear in Gradle's task graph so `:billing`/`:app` can compile and run.

### 2.2. Lab impact matrix

| Changed files / module | Modules requiring checks | Modules that may only provide upstream build outputs |
|---|---|---|
| `:contracts` source | contracts, billing, notifications, app | `:tools` not needed |
| `:billing` source | billing, app | `:contracts` may be needed to compile/run |
| `:notifications` source | notifications, app | `:contracts` may be needed to compile/run |
| `:app` source | app | billing, notifications, contracts are upstream producers |
| `:tools` source | tools | App graph not needed |
| `:billing` and `:tools` | billing, app, tools | Upstreams of billing/app if needed |
| Root settings/plugin/wrapper changed | **Full suite** | All modules |
| Unknown owner or untrusted graph | **Full suite** | All modules |

**Note:** The check column refers to **QA task selection**, not a promise that unmentioned modules won't be configured by Gradle. Selecting a narrow set of tasks does not guarantee Gradle configures only those projects in every Gradle mode.

## 3. Gradle's Task Graph Is Not a Downstream Test Map

If you run:

~~~bash
./gradlew :app:check --console=plain
~~~

Gradle runs **:app:check** and its prerequisites. If `:app` has tests, they need compiled library outputs from `:billing`/`:notifications`/`:contracts` on the classpath. However, **:billing:check** and **:notifications:check** are not automatically in the graph, because the Java plugin does not turn a project dependency into a dependency on *the producer's test suite*.

**That is why the pipeline must explicitly select:**

~~~bash
./gradlew \
  :contracts:check \
  :billing:check \
  :notifications:check \
  :app:check \
  --console=plain
~~~

These tasks share upstream compilation dependencies; Gradle ensures producer outputs are not rebuilt redundantly.

### 3.1. Task selectors vs. absolute task paths

In a Gradle multi-project build:

~~~bash
./gradlew check
~~~

An **unqualified name without a leading colon** is a **task selector**: invoked from root, Gradle selects `check` across root and all matching subprojects. It is the standard way to run the **full-module check suite**.

By contrast:

~~~bash
./gradlew :check
~~~

is the **task path on the root project alone**. If the root project defines no `check` task, the command fails. Even if root defines `check`, it is not automatically an aggregator for child checks.

And:

~~~bash
./gradlew :app:check
~~~

selects only `:app`'s `check` plus its task prerequisites—**it does not run tests of dependency modules**.

**In CI:** Be explicit about whether you want the full task selector or a list of absolute task paths. Never replace `check` with `:check` carelessly.

### 3.2. --dry-run does not run tests

~~~bash
./gradlew :app:check --dry-run --console=plain
./gradlew :app:check :billing:check --dry-run --console=plain
~~~

`--dry-run` prints the planned task graph **without executing actions**. It helps verify task scope, but it is **not a QA PASS**. Run the real command and inspect reports and task outcomes.

### 3.3. --continue still fails CI if tests fail

~~~bash
./gradlew :billing:check :app:check \
  --continue --console=plain
~~~

If one task fails, `--continue` allows Gradle to proceed with remaining tasks **that do not depend on the failed task**. It never turns a failure into a success; the build still exits non-zero if anything failed. This maximizes feedback from independent modules in one pass.

## 4. `api` and `implementation`: Compile Optimization, Not a Substitute for Regression QA

Gradle's **java-library** distinguishes:

~~~groovy
dependencies {
    api project(':contracts')
    implementation project(':internal-helper')
}
~~~

- **api**: dependency types needed on consumers' compile classpaths because the library's public API exposes them.
- **implementation**: internal dependency of the library; regular consumers do not see it on their compile classpath, though runtime variants still include it.
- **runtimeOnly**: runtime only.
- **compileOnly**: compile time only, not automatically included at runtime.

For example, `:billing` exposes a public method returning `Invoice` from `:contracts`:

~~~java
public static Invoice invoice(String sku, int cents) {
    return new Invoice(sku, cents);
}
~~~

Because the public signature uses **Invoice**, `:billing` must declare **api project(':contracts')**. `:app` can then compile code referencing `Invoice` via `:billing`'s exported API classpath.

By contrast, `:notifications` uses **RecipientNames** from `:contracts` strictly inside a method body. Its public API returns only `String`, so **implementation project(':contracts')** fits.

### 4.1. Compile avoidance and ABI

Gradle Java compile avoidance skips recompiling downstream consumers when a dependency's **ABI** stays intact—such as changing logic inside a method body without modifying public signatures or return types. This is a compilation-task optimization.

However:
- Consumer runtime behavior can still change even with an unchanged ABI.
- Integration tests relying on public behavior can still fail.
- Generated resources/annotation processors can create broader coupling than standard ABIs reflect.
- Public constants, annotations, records, sealed types, generated clients, and reflection carry special cases.
- Public API changes propagate deeply to downstream modules.

**Safety rule:** ABI-based compile avoidance helps Gradle cut compiler work; a pipeline impact analyzer **must not skip downstream tests merely because a source diff appears confined to a method body**.

### 4.2. Never infer dependencies solely from import statements

A module can depend on another via:
- API classes on `compileClasspath`.
- Runtime service providers loaded via `ServiceLoader`.
- Reflection or class names in configuration.
- JSON schemas, SQL migrations, or protocol definitions.
- Generated sources from annotation processors.
- Packaged/copied resources.
- Native libraries.
- Test fixtures and integration test setups.
- Shared test utilities, Gradle plugins, version catalogs.
- External published modules or composite builds.

An impact graph built only by scanning Java `import` statements easily misses **runtime-only or resource dependencies**. Base it on Gradle dependency declarations/variants plus explicitly documented non-code edges.

### 4.3. Test fixtures and test-only changes

An edit under `module/src/test` might affect only that module's tests. However, if the module exposes **test fixtures** to consumers, changing fixture API or runtime behavior can impact downstream tests.

The simplest initial PR policy: **any change inside a module directory selects that module and its downstream consumers**. Once you have reliable telemetry, you can refine rules for verified private test-only edits; never drop downstream checks prematurely.

## 5. Designing a Multi-Layered Quality Pipeline

A practical pipeline balances latency and confidence:

| Layer | Trigger | Scope | Goal |
|---|---|---|---|
| Lint/format/secret scanning | Every PR | Relevant changes, global policy | Fast feedback |
| **Impacted module checks** | Every PR | Changed + reverse downstream closure | Rapidly catch relevant regressions |
| Integration/contract tests | PRs touching relevant interfaces/subsystems | Consumer scenarios, DB/API/service contracts | Verify cross-module behavior |
| Full checks | Scheduled, main branch, release, or policy | **./gradlew check** | Catch impact-rule false negatives |
| Build artifact/release | Main/release | Published artifacts | Reproducibility/provenance |
| Deployment smoke/end-to-end | Staging/release | Live or staging-like environment | Catch real integration failures |

**Never replace security, database migration, or release gates with simple source-module selection.** Gates spanning outside Gradle's project dependency graph require their own dedicated policies.

### 5.1. Fail closed when uncertain

An impact analyzer should default to **full checks** when:
- It cannot obtain a Git diff or merge-base.
- Any changed file lies outside the mapped module layout without explicit classification.
- `settings.gradle`, root `build.gradle`, or `gradle.properties` changes.
- Wrapper, plugin versions, version catalogs, or dependency locks change.
- `buildSrc`, `build-logic`, convention plugins, or init scripts change.
- The CI pipeline or the impact analyzer itself changes.
- Shared config files affecting multiple projects change.
- A new project is added or dependency edges change before the static graph updates.
- Unusual branch history or shallow checkouts lack diff history.

**Fail closed** means running full checks or failing CI with a clear message to update the graph—**never** silently selecting zero tasks.

### 5.2. Global changes vs. module-local changes

Examples:

~~~text
settings.gradle                          -> FULL
gradle/libs.versions.toml                -> FULL
gradle/wrapper/gradle-wrapper.properties -> FULL
buildSrc/src/main/java/...               -> FULL
build-logic/src/main/...                  -> FULL
ci/impacted_tasks.py                     -> FULL
.github/workflows/build.yml              -> FULL
billing/build.gradle                     -> FULL (conservative policy)
billing/src/main/java/...                -> billing + downstream
billing/src/test/java/...                -> billing + downstream (conservative)
tools/src/main/java/...                  -> tools
unknown-new-module/src/main/...          -> FULL
~~~

Because editing a module's `build.gradle` can alter **dependency declarations**, our lab script selects full checks whenever any `*.gradle` or `*.gradle.kts` file changes anywhere. A mature system can narrow this if backed by verified graph metadata, yet speed must never outrank graph trustworthiness.

## 6. Runnable Lab: Five Gradle Modules + Java 17

We build a small application matching the graph in section 2. Each module defines a **smokeTest** task executing a Java `main` class with pure-JDK assertions; the module's **check** task depends on `smokeTest`. That lets the lab **avoid downloading JUnit dependencies** while still running genuine verification tasks instead of `NO-SOURCE` tests.

**Note:** These are `JavaExec` smoke checks, **not JUnit `Test` tasks**. In production, use JUnit/Jupiter/TestNG suites alongside appropriate integration/contract tests; these smoke checks let us verify the pipeline cleanly using Java 17 and Gradle core plugins.

### 6.1. Requirements

- JDK 17 for running Gradle/JVMs or an installed Java 17 toolchain; running Gradle on JDK 17+ is recommended.
- A Gradle Wrapper compatible with JDK 17. Examples use Groovy DSL and long-standing Gradle APIs suitable for current Gradle releases.
- Git and Python 3 to run the impact script in section 8 (the Gradle/Java lab itself runs without Python).
- POSIX shell for `ci/check-impacted.sh`; on Windows use PowerShell or run inside Git Bash/WSL/Linux CI.
- No internet needed for external Java libraries; the Wrapper needs its Gradle distribution downloaded once if not yet cached.

### 6.2. Directory tree

~~~text
impact-pipeline-lab/
├── settings.gradle
├── gradlew                           # Gradle Wrapper if present
├── gradlew.bat
├── gradle/wrapper/...
├── ci/
│   ├── impacted_tasks.py
│   └── check-impacted.sh
├── contracts/
│   ├── build.gradle
│   ├── src/main/java/demo/contracts/
│   │   ├── Invoice.java
│   │   └── RecipientNames.java
│   └── src/test/java/demo/contracts/ContractsCheck.java
├── billing/
│   ├── build.gradle
│   ├── src/main/java/demo/billing/Billing.java
│   └── src/test/java/demo/billing/BillingCheck.java
├── notifications/
│   ├── build.gradle
│   ├── src/main/java/demo/notifications/Notifier.java
│   └── src/test/java/demo/notifications/NotificationsCheck.java
├── app/
│   ├── build.gradle
│   ├── src/main/java/demo/app/Main.java
│   └── src/test/java/demo/app/AppCheck.java
└── tools/
    ├── build.gradle
    ├── src/main/java/demo/tools/AuditLabel.java
    └── src/test/java/demo/tools/ToolsCheck.java
~~~

**In this structure, `:tools` is genuinely independent**, demonstrating how editing `:billing` avoids running `:tools`. Create exact class names, filenames, and paths, preserving capitalization.

### 6.3. settings.gradle

~~~groovy
rootProject.name = 'impact-pipeline-lab'

include 'contracts', 'billing', 'notifications', 'app', 'tools'
~~~

No root `subprojects { ... }` silently injecting plugins everywhere is needed. Each module's `build.gradle` is written explicitly to clarify ownership; in larger repos, Java toolchain/`smokeTest` settings can be shared via convention plugins applied explicitly per module.

### 6.4. contracts/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.register('smokeTest', JavaExec) {
    group = 'verification'
    description = 'Runs plain-JDK contracts smoke checks'
    classpath = sourceSets.test.runtimeClasspath
    mainClass = 'demo.contracts.ContractsCheck'
}

tasks.named('check') {
    dependsOn tasks.named('smokeTest')
}
~~~

**Meaning:** `java-library` creates the Java component. `JavaExec` takes the **test source set's `runtimeClasspath`**, including test classes and needed runtime dependencies; Gradle automatically schedules upstream compile tasks. The `check` lifecycle task includes `smokeTest` via explicit `dependsOn`.

### 6.5. contracts/src/main/java/demo/contracts/Invoice.java

~~~java
package demo.contracts;

import java.util.Locale;

/**
 * A public contract shared between billing and its consumers.
 */
public record Invoice(String sku, int cents) {

    public Invoice {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (cents < 0) {
            throw new IllegalArgumentException("cents must be nonnegative");
        }
        sku = sku.strip();
    }

    public String label() {
        return sku.toUpperCase(Locale.ROOT) + ":" + cents;
    }
}
~~~

Java **record** is standard in Java 17. `:billing`'s public API returns an `Invoice`, so `:billing → :contracts` must be declared **api**.

### 6.6. contracts/src/main/java/demo/contracts/RecipientNames.java

~~~java
package demo.contracts;

/**
 * A helper used internally by notifications.
 */
public final class RecipientNames {
    private RecipientNames() {
    }

    public static String normalize(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("recipient is blank");
        }
        return raw.strip();
    }
}
~~~

This class is used solely inside `:notifications`'s implementation and never appears in `:notifications.Notifier`'s public signatures.

### 6.7. contracts/src/test/java/demo/contracts/ContractsCheck.java

~~~java
package demo.contracts;

public final class ContractsCheck {
    private ContractsCheck() {
    }

    public static void main(String[] args) {
        String invoice = new Invoice("book", 120).label();
        String name = RecipientNames.normalize(" Mai ");

        if (!"BOOK:120".equals(invoice) || !"Mai".equals(name)) {
            throw new AssertionError("contracts behavior changed");
        }

        System.out.println("check=contracts-pass");
    }
}
~~~

**If an assertion fails**, the `JavaExec` task throws and `:contracts:check` fails. Though it does not use a JUnit runner, it still enforces exit codes and real checks.

### 6.8. billing/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    // Invoice appears in public method return type.
    api project(':contracts')
}

tasks.register('smokeTest', JavaExec) {
    group = 'verification'
    description = 'Runs billing API smoke checks'
    classpath = sourceSets.test.runtimeClasspath
    mainClass = 'demo.billing.BillingCheck'
}

tasks.named('check') {
    dependsOn tasks.named('smokeTest')
}
~~~

**api** is required because public method `Billing.invoice` returns `Invoice` from `:contracts`. Consumer `:app` can compile references to `Invoice` via `:billing`'s exported compile classpath.

### 6.9. billing/src/main/java/demo/billing/Billing.java

~~~java
package demo.billing;

import demo.contracts.Invoice;

public final class Billing {
    private Billing() {
    }

    public static Invoice invoice(String sku, int cents) {
        return new Invoice(sku, cents);
    }
}
~~~

### 6.10. billing/src/test/java/demo/billing/BillingCheck.java

~~~java
package demo.billing;

public final class BillingCheck {
    private BillingCheck() {
    }

    public static void main(String[] args) {
        String actual = Billing.invoice("book", 120).label();

        if (!"BOOK:120".equals(actual)) {
            throw new AssertionError("billing invoice mismatch");
        }

        System.out.println("check=billing-pass");
    }
}
~~~

### 6.11. notifications/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    // RecipientNames is only used inside the method body.
    implementation project(':contracts')
}

tasks.register('smokeTest', JavaExec) {
    group = 'verification'
    description = 'Runs notifications smoke checks'
    classpath = sourceSets.test.runtimeClasspath
    mainClass = 'demo.notifications.NotificationsCheck'
}

tasks.named('check') {
    dependsOn tasks.named('smokeTest')
}
~~~

**implementation** fits because `Notifier`'s public API uses only `java.lang.String`, exposing neither `Invoice` nor `RecipientNames` in public parameters or return types.

### 6.12. notifications/src/main/java/demo/notifications/Notifier.java

~~~java
package demo.notifications;

import demo.contracts.RecipientNames;

public final class Notifier {
    private Notifier() {
    }

    public static String hello(String rawRecipient) {
        return "Hello, "
                + RecipientNames.normalize(rawRecipient) + "!";
    }
}
~~~

### 6.13. notifications/src/test/java/demo/notifications/NotificationsCheck.java

~~~java
package demo.notifications;

public final class NotificationsCheck {
    private NotificationsCheck() {
    }

    public static void main(String[] args) {
        String actual = Notifier.hello(" Mai ");

        if (!"Hello, Mai!".equals(actual)) {
            throw new AssertionError("notification greeting mismatch");
        }

        System.out.println("check=notifications-pass");
    }
}
~~~

### 6.14. app/build.gradle

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.app.Main'
}

dependencies {
    implementation project(':billing')
    implementation project(':notifications')
}

tasks.register('smokeTest', JavaExec) {
    group = 'verification'
    description = 'Runs end-to-end app smoke checks'
    classpath = sourceSets.test.runtimeClasspath
    mainClass = 'demo.app.AppCheck'
}

tasks.named('check') {
    dependsOn tasks.named('smokeTest')
}
~~~

### 6.15. app/src/main/java/demo/app/Main.java

~~~java
package demo.app;

import demo.billing.Billing;
import demo.contracts.Invoice;
import demo.notifications.Notifier;

public final class Main {
    private Main() {
    }

    public static String report() {
        Invoice invoice = Billing.invoice("book", 120);
        String greeting = Notifier.hello(" Mai ");

        return "invoice=" + invoice.label()
                + "\nnotification=" + greeting;
    }

    public static void main(String[] args) {
        System.out.println(report());
    }
}
~~~

`App` imports `Invoice` without declaring `implementation project(':contracts')` directly. This works in the lab because `:billing` exports **api project(':contracts')**.

### 6.16. app/src/test/java/demo/app/AppCheck.java

~~~java
package demo.app;

public final class AppCheck {
    private AppCheck() {
    }

    public static void main(String[] args) {
        String expected =
                "invoice=BOOK:120\nnotification=Hello, Mai!";

        if (!expected.equals(Main.report())) {
            throw new AssertionError("app report mismatch");
        }

        System.out.println("check=app-pass");
    }
}
~~~

The app smoke test checks cross-module behavior spanning **Billing + Notifier + Contracts**, so a behavioral change in `:contracts` can fail this test even if no source file inside `:app` changed.

### 6.17. tools/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.register('smokeTest', JavaExec) {
    group = 'verification'
    description = 'Runs independent tools smoke checks'
    classpath = sourceSets.test.runtimeClasspath
    mainClass = 'demo.tools.ToolsCheck'
}

tasks.named('check') {
    dependsOn tasks.named('smokeTest')
}
~~~

### 6.18. tools/src/main/java/demo/tools/AuditLabel.java

~~~java
package demo.tools;

public final class AuditLabel {
    private AuditLabel() {
    }

    public static String status() {
        return "audit:ready";
    }
}
~~~

### 6.19. tools/src/test/java/demo/tools/ToolsCheck.java

~~~java
package demo.tools;

public final class ToolsCheck {
    private ToolsCheck() {
    }

    public static void main(String[] args) {
        if (!"audit:ready".equals(AuditLabel.status())) {
            throw new AssertionError("tools status mismatch");
        }

        System.out.println("check=tools-pass");
    }
}
~~~

No module depends on `:tools`, so editing only `tools/src/main/java` lets the pipeline select **:tools:check** without running tests for `:app`/`:billing`/`:notifications`.

### 6.20. Running the application

From the project root on Linux/macOS:

~~~bash
./gradlew :app:run --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :app:run --quiet
~~~

**Exact two-line stdout printed by `Main.main`:**

~~~text
invoice=BOOK:120
notification=Hello, Mai!
~~~

If Gradle's Java 17 toolchain is unavailable, the build fails before running `Main`. Install the JDK/toolchain or enable toolchain provisioning per policy; never alter the dependency graph to work around environment errors.

### 6.21. Running all checks

~~~bash
./gradlew check --console=plain
~~~

This task selector runs the **`check` tasks across all modules** in the multi-project build. The `smokeTest` tasks print marker lines such as:

~~~text
check=contracts-pass
check=billing-pass
check=notifications-pass
check=app-pass
check=tools-pass
~~~

**Console line ordering is not guaranteed** when `--parallel` or log buffering is active. Any failing task fails the build; markers only print if each `main` class reaches `System.out.println`.

If you run only:

~~~bash
./gradlew :app:check --console=plain
~~~

you may see only **check=app-pass**; upstream Java compilation still runs as needed, yet **check=contracts-pass** or **check=billing-pass** is not guaranteed to appear.

### 6.22. Inspecting the real dependency graph

~~~bash
./gradlew projects --console=plain
./gradlew :billing:dependencies --configuration compileClasspath
./gradlew :notifications:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:check --dry-run --console=plain
./gradlew :contracts:outgoingVariants --console=plain
~~~

Observations:
- `:billing` `compileClasspath` includes `:contracts` as an API dependency.
- `:notifications` `compileClasspath` includes `:contracts` so the module compiles.
- `:app` `compileClasspath` receives `:contracts` via `:billing`'s API variant.
- The runtime variant carries implementation dependencies needed at runtime.
- `:app:check`'s graph includes required producers, **not all upstream `:module:smokeTest` tasks**.
- `outgoingVariants` shows the variants exported by the Java library.

## 7. Direct Verification with `javac`/`java` Without Gradle

To verify the Java 17 code and classpath order independently, compile the Java files directly with the JDK. This **does not replace Gradle dependency/variant resolution**, though it is a useful check.

### 7.1. Linux/macOS, from the project root

~~~bash
mkdir -p build/manual/contracts build/manual/billing \
  build/manual/notifications build/manual/app

javac --release 17 -d build/manual/contracts \
  contracts/src/main/java/demo/contracts/Invoice.java \
  contracts/src/main/java/demo/contracts/RecipientNames.java

javac --release 17 -cp build/manual/contracts \
  -d build/manual/billing \
  billing/src/main/java/demo/billing/Billing.java

javac --release 17 -cp build/manual/contracts \
  -d build/manual/notifications \
  notifications/src/main/java/demo/notifications/Notifier.java

javac --release 17 \
  -cp "build/manual/contracts:build/manual/billing:build/manual/notifications" \
  -d build/manual/app \
  app/src/main/java/demo/app/Main.java

java -cp "build/manual/contracts:build/manual/billing:build/manual/notifications:build/manual/app" \
  demo.app.Main
~~~

**Stdout:**

~~~text
invoice=BOOK:120
notification=Hello, Mai!
~~~

Notice how **`-cp`** supplies the classpath manually here; in real Gradle builds, Gradle manages classpaths via `api`/`implementation` and variants.

### 7.2. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force build\manual\contracts,build\manual\billing,build\manual\notifications,build\manual\app | Out-Null
javac --release 17 -d build\manual\contracts contracts\src\main\java\demo\contracts\Invoice.java contracts\src\main\java\demo\contracts\RecipientNames.java
javac --release 17 -cp build\manual\contracts -d build\manual\billing billing\src\main\java\demo\billing\Billing.java
javac --release 17 -cp build\manual\contracts -d build\manual\notifications notifications\src\main\java\demo\notifications\Notifier.java
javac --release 17 -cp "build\manual\contracts;build\manual\billing;build\manual\notifications" -d build\manual\app app\src\main\java\demo\app\Main.java
java -cp "build\manual\contracts;build\manual\billing;build\manual\notifications;build\manual\app" demo.app.Main
~~~

Windows separates classpath entries with **semicolons**, whereas Linux/macOS uses **colons**. That is a `java -cp` detail, unrelated to Gradle's project graph.

## 8. Script Selecting Impacted Gradle Checks from a Git Diff

A CI impact analyzer must not simply map changed directories to tests in those directories. It needs **reverse transitive closure** and safe fallbacks for global or unknown changes.

**Goals for this script:** Use zero third-party Python packages, avoid invoking Gradle during diff analysis, and output only safe task selectors:
- **:contracts:check**, **:billing:check**, ...
- Or **check** (the full-suite task selector) when uncertain.

**Transparent limitation:** The dependency graph below is a **static snapshot maintained alongside the source**; it does not parse Gradle project dependencies dynamically. Therefore you need reviews/drift checks whenever module dependencies change. To protect correctness, the script falls back to the full suite whenever any `*.gradle`, `*.gradle.kts`, `gradle.properties`, or `gradle.lockfile` changes.

### 8.1. ci/impacted_tasks.py

~~~python
#!/usr/bin/env python3
"""Print safe Gradle check task selectors from a Git diff.

Usage:
  python3 ci/impacted_tasks.py BASE_REF HEAD_REF

Stdout: exactly one Gradle task per line.
Unknown/global changes trigger 'check' (full selector).
"""

import subprocess
import sys

MODULES = (
    "contracts",
    "billing",
    "notifications",
    "app",
    "tools",
)

# consumer -> direct upstream dependencies
DEPENDS_ON = {
    "contracts": set(),
    "billing": {"contracts"},
    "notifications": {"contracts"},
    "app": {"billing", "notifications"},
    "tools": set(),
}


def all_checks():
    # Unqualified 'check' selects matching tasks across subprojects.
    return ["check"]


def changed_paths(base_ref, head_ref):
    try:
        merge_base = subprocess.check_output(
            ["git", "merge-base", base_ref, head_ref],
            text=True,
            stderr=subprocess.PIPE,
        ).strip()

        # --no-renames reports rename as delete + add, so changes
        # from both old and new module paths are considered.
        raw = subprocess.check_output(
            [
                "git",
                "diff",
                "--name-only",
                "-z",
                "--no-renames",
                merge_base,
                head_ref,
                "--",
            ],
            stderr=subprocess.PIPE,
        )
        return [
            p for p in raw.decode("utf-8", "surrogateescape").split("\0")
            if p
        ]
    except (subprocess.CalledProcessError, OSError) as exc:
        print(
            "impact analysis unavailable, selecting full suite: " + str(exc),
            file=sys.stderr,
        )
        return None


def requires_full_suite(path):
    name = path.rsplit("/", 1)[-1]

    # These files may change dependency edges, build behavior
    # or quality gates, even when they live under one module.
    if name.endswith((".gradle", ".gradle.kts")):
        return True

    if name in ("gradle.properties", "gradle.lockfile"):
        return True

    # Any path outside known module roots is conservative FULL.
    root = path.split("/", 1)[0]
    if root not in MODULES:
        return True

    return False


def impacted_tasks(paths):
    if paths is None:
        return all_checks()

    if not paths:
        # A valid diff with no changes does not need module checks.
        return []

    if any(requires_full_suite(path) for path in paths):
        return all_checks()

    changed = {path.split("/", 1)[0] for path in paths}

    # Reverse graph: producer -> downstream consumers
    downstream = {module: set() for module in MODULES}

    for consumer, upstreams in DEPENDS_ON.items():
        for producer in upstreams:
            if producer not in downstream:
                return all_checks()
            downstream[producer].add(consumer)

    impacted = set(changed)
    pending = list(changed)

    while pending:
        producer = pending.pop()
        for consumer in downstream[producer]:
            if consumer not in impacted:
                impacted.add(consumer)
                pending.append(consumer)

    # Stable order improves logs and configuration cache reuse.
    return [
        ":" + module + ":check"
        for module in MODULES
        if module in impacted
    ]


def main():
    if len(sys.argv) != 3:
        print(
            "usage: impacted_tasks.py BASE_REF HEAD_REF",
            file=sys.stderr,
        )
        return 2

    paths = changed_paths(sys.argv[1], sys.argv[2])
    for task in impacted_tasks(paths):
        print(task)

    return 0


if __name__ == "__main__":
    sys.exit(main())
~~~

### 8.2. Why use git merge-base?

Suppose a PR branch forked off `main` at commit M, and `main` advances afterward. To inspect the PR's changes, we want **merge-base(M) → PR head**, rather than diffing both branch tips directly and accidentally including unrelated commits landed on `main`.

Hence:

~~~bash
git merge-base BASE_REF HEAD_REF
git diff --name-only -z --no-renames MERGE_BASE HEAD_REF --
~~~

is the right approach for PR diffs. On push or release pipelines, diff policy may differ; pick the appropriate base per workflow.

**Note:** CI checkouts need enough Git history to compute `merge-base`. On a shallow clone lacking `merge-base`, this script falls back to the **full suite** instead of skipping tests.

### 8.3. Why --no-renames?

When renaming/moving a file:
- Looking only at the new path can miss the old module.
- **--no-renames** makes Git report the old path as a deletion and the new path as an addition.
- **-z** uses NUL delimiters, handling filenames with spaces or newlines more reliably than line-based output.

In real codebases, moving a file across modules can alter public API ownership, so selecting the **union of old and new modules** is appropriately conservative.

### 8.4. Why unknown file → check?

Suppose there is a file:

~~~text
schema/contracts/payment.json
~~~

Even though it sits outside `contracts/src`, `app` or a code generator may consume it. If the script skipped unknown paths by default, CI could go falsely green.

Our script prints for any unknown root:

~~~text
check
~~~

From the Gradle root, **./gradlew check** is the full task selector for subprojects. If the repo also has non-Gradle service integration tests, the pipeline must run those gates separately.

### 8.5. How the script computes transitive downstream closure

If the changed set contains only `contracts`:
- `reverse[contracts]` = `billing`, `notifications`.
- `billing` reaches `app`.
- `notifications` also reaches `app`, deduplicated by the set.
- `tools` is not added.

Stdout will be:

~~~text
:contracts:check
:billing:check
:notifications:check
:app:check
~~~

If only `tools` changed:

~~~text
:tools:check
~~~

If only `billing` changed:

~~~text
:billing:check
:app:check
~~~

If `settings.gradle` or `ci/impacted_tasks.py` changed:

~~~text
check
~~~

**These are the algorithm's expected outputs for the declared graph**, not output captured from a learner's actual Git repository.

## 9. Shell Wrapper That Never Swallows Impact Analysis Failures

A careless pipeline script can create false-greens:
- `git diff` fails, yielding an empty task list and exit code 0.
- Analyzer stdout includes logs/warnings that get passed to Gradle as task names.
- Unquoted argument expansion.
- Running `check` selector on the wrong path.
- Gradle fails yet the shell continues and exits 0.

To reduce those risks, create **ci/check-impacted.sh**:

~~~bash
#!/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
    echo "usage: ci/check-impacted.sh BASE_REF HEAD_REF" >&2
    exit 2
fi

base_ref="$1"
head_ref="$2"

tasks_file="$(mktemp)"
trap 'rm -f "$tasks_file"' EXIT HUP INT TERM

# If Python exits non-zero, 'set -e' fails CI.
python3 ci/impacted_tasks.py "$base_ref" "$head_ref" > "$tasks_file"

# Build positional args list without eval.
set --
while IFS= read -r task || [ -n "$task" ]; do
    if [ -n "$task" ]; then
        set -- "$@" "$task"
    fi
done < "$tasks_file"

if [ "$#" -eq 0 ]; then
    echo "No changed files in valid PR diff; no impacted Gradle checks"
    exit 0
fi

echo "Running selected Gradle check tasks: $*"

# Must execute with Gradle Wrapper and Java 17+.
./gradlew "$@" --parallel --build-cache --continue --console=plain
~~~

**Explanation:**
- **set -eu**: stops on command failures and errors on unset variables.
- Python writes diagnostics to stderr; stdout emits only task names.
- **mktemp/trap** ensures temp files are cleaned up.
- **set --** builds arguments safely without `eval`.
- **"$@"** preserves each task selector as a separate argument.
- **--continue** collects additional failures without masking non-zero exit status.
- If a valid diff genuinely contains zero changed files, the script skips; CI policy may still require running cheap smoke checks or full gates on empty/metadata-only PRs depending on the repository.

**Practical note:** This shell script runs from the **project root**. If CI starts elsewhere, `cd` to root first. On Windows, run via Git Bash/WSL or translate into equivalent PowerShell rather than feeding POSIX syntax to `cmd.exe`.

### 9.1. Setting executable permissions

Unix:

~~~bash
chmod +x ci/check-impacted.sh
~~~

Example run once two valid Git refs and sufficient history exist:

~~~bash
./ci/check-impacted.sh origin/main HEAD
~~~

Do not assume `origin/main` always exists across all CI providers. On GitHub Actions, set checkout `fetch-depth` high enough to fetch base commits/`merge-base`, and pass exact base/head SHAs from the event payload rather than blindly diffing against PR merge-commit `HEAD`.

### 9.2. Testing the analyzer on a real Git diff

With real commit changes:

~~~bash
python3 ci/impacted_tasks.py origin/main HEAD
~~~

This only prints task names; use the shell wrapper to run them. Use **git diff --name-only** to inspect which files Git sees, and compare against the selected modules.

### 9.3. Unit-testing the algorithm independently of Git

In Python, import the module and pass synthetic path lists:

~~~bash
python3 -c "from ci.impacted_tasks import impacted_tasks; print(impacted_tasks(['contracts/src/main/java/demo/contracts/Invoice.java']))"
~~~

**Stdout:**

~~~text
[':contracts:check', ':billing:check', ':notifications:check', ':app:check']
~~~

Tools example:

~~~bash
python3 -c "from ci.impacted_tasks import impacted_tasks; print(impacted_tasks(['tools/src/main/java/demo/tools/AuditLabel.java']))"
~~~

**Stdout:**

~~~text
[':tools:check']
~~~

Global example:

~~~bash
python3 -c "from ci.impacted_tasks import impacted_tasks; print(impacted_tasks(['settings.gradle']))"
~~~

**Stdout:**

~~~text
['check']
~~~

This is a unit-like test of the selection function, **not** Gradle task execution. Python 3 supports namespace packages for `ci` without `__init__.py` when the project root is on `sys.path`; in stricter import setups, add an empty `ci/__init__.py`. Adding `ci/__init__.py` is itself classified as a global change in Git diffs—matching our fail-closed policy.

### 9.4. Production pipelines must prevent graph drift

The script relies on a static `DEPENDS_ON` map. If a developer adds:

~~~groovy
// tools/build.gradle, later on:
dependencies {
    implementation project(':contracts')
}
~~~

and forgets to update `DEPENDS_ON`, the PR **adding** that line falls back to full because `build.gradle` changed. However, **subsequent** PRs editing only `contracts` sources would miss `:tools` while the map stays stale.

Therefore, real pipelines need a **graph integrity** check:
- Extract project dependency edges from the Gradle model/variants using a well-defined report task.
- Compare extracted edges against the checked-in impact mapping.
- Or generate the mapping automatically from a trusted model in a controlled step.
- Fail the job if the mapping is stale or missing a new module—never silently under-select.
- Retain scheduled full checks to catch non-declarative relationships or graph-analysis bugs.

**Do not treat the lab script as a general-purpose Gradle dependency analyzer.** It models the example's graph cleanly; production repos with included builds, flavors/variants/`testFixtures`, and dynamic includes need a stronger model.

## 10. Optimizing Task Execution After Module Selection

An impact analyzer decides only **where QA must run**. Let Gradle optimize the actual work required within that scope.

### 10.1. --parallel

~~~bash
./gradlew \
  :billing:check :notifications:check :app:check \
  --parallel --console=plain
~~~

Gradle runs tasks across independent projects concurrently when the dependency graph permits. `:app` still waits for needed upstream outputs; `--parallel` **never skips dependencies**.

Gains depend on:
- Number of independent modules.
- CPU/memory/disk throughput and worker count.
- Test forks and external service contention.
- Whether build scripts/custom tasks share mutable state.
- Network dependency resolution and remote cache latency.

**Never crank `--max-workers` up blindly** expecting guaranteed speedups; too many Java compilers or test JVMs can force swapping and raise latency.

### 10.2. Build Cache

~~~bash
./gradlew :app:check --build-cache --console=plain
~~~

The Build Cache stores outputs of cacheable tasks by cache key, allowing reuse across checkouts/machines when inputs, implementation, and normalization match.

**Build Cache differs from impacted-module selection.** You may select all four downstream modules yet have Gradle restore many compile/test outputs `FROM-CACHE` or mark them `UP-TO-DATE`. This lets **conservative QA selection** remain fast without dropping necessary checks.

### 10.3. Configuration Cache

~~~bash
./gradlew :app:check --configuration-cache --console=plain
~~~

Configuration Cache stores the configured task graph when build/configuration inputs match. If CI requests a different subset of tasks on every PR, cache entries can spread out; measure reuse rates. Never mistake Configuration Cache for an automatic Git impact analyzer.

**In Gradle 9.9, Configuration Cache is the recommended mode, though plugins and build logic still have compatibility requirements.** Enable it incrementally, fix violations, and benchmark empirically before rolling it out pipeline-wide.

### 10.4. Incremental compilation and compile avoidance

`JavaCompile` can:
- Recompile only genuinely affected source files.
- Skip downstream recompilation when upstream ABIs stay unchanged.
- Reuse cached outputs when inputs/implementation match.
- Skip work when outputs are `UP-TO-DATE`.

Keep the distinctions clear:
- **Skipping `:app` recompilation** does not mean **skipping `:app` tests**.
- **Changing `:contracts` implementation code** can still alter runtime behavior in `:app`.
- **`api` vs. `implementation`** trims compile classpath exposure, not business test contracts.
- Annotation processors/code generation can restrict compile avoidance and require proper processor configuration.

### 10.5. --continue

~~~bash
./gradlew :contracts:check :billing:check :notifications:check :app:check \
  --continue --parallel --console=plain
~~~

If `billing`'s `smokeTest` fails while independent `tools` checks are also selected, Gradle still runs `tools` checks before reporting all failures. Tasks depending on the failed task cannot run completely. **Never treat `--continue` as “ignore failures”.**

### 10.6. Avoid `clean` in every PR pipeline

Running:

~~~bash
./gradlew clean check
~~~

wipes outputs and forfeits local up-to-date reuse. Unless there is a specific reason to clean, running:

~~~bash
./gradlew check --build-cache --parallel
~~~

gives local outputs and the build cache a chance to reuse prior work. Even on ephemeral CI runners starting from fresh checkouts, a remote cache still helps. Scheduled/release jobs can still run `clean` intentionally to expose hidden state.

**Base cleaning policies on QA goals**, not habit.

## 11. Optimizing CI Without Missing Tests

### 11.1. Fast PR checks

Inputs:
- Accurate merge-base/main/head refs.
- Git diff including deletions and renames.
- Verified impact mapping.
- Risk policy for global changes.

Outputs:
- Absolute task paths `:module:check` or full selector **check**.
- Logs listing changed paths and selected modules.
- Preserved task outcomes and summaries, not just `BUILD SUCCESSFUL`.

### 11.2. Scheduled full check

Run:

~~~bash
./gradlew check --parallel --build-cache --continue --console=plain
~~~

Goal is catching:
- Mapping drift.
- Runtime dependencies outside the static graph.
- Platform-specific failures.
- Tests missed by PR selection.
- Shared resource/configuration changes.
- Nondeterministic tests and CI environment issues.

**A scheduled full suite does not replace release QA**, yet it serves as an essential feedback loop for measuring impact-selector accuracy.

### 11.3. Main/release gates

Main/release branches need clear policies:
- Build and test the full or mandatory core scope required by the organization.
- Integration/contract/E2E tests for integrated systems.
- Dependency vulnerability and license checks.
- Signing/publication, binary provenance, and SBOMs where needed.
- Artifact consistency and clean-environment verification.
- Never allow PR impact selection to bypass mandatory release checks.

A release can fail even after impacted module checks passed earlier; that does not automatically mean the script is broken, because release verification covers a broader scope.

### 11.4. Observability must state the scope

A useful QA report documents:
- Git base/head and merge-base.
- Changed files and module owners.
- Impact policy/graph version.
- Which **module check tasks** ran and why.
- Any full-fallback trigger.
- Gradle Wrapper and JDK versions.
- Task outcomes (`executed`, `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`).
- Test counts/failures and reports.
- Duration, cache hit rate, CPU/resources.
- Whether the full suite / scheduled run also passed.

**Never report “all tests passed” if only a subset of impacted modules ran.** State QA scope explicitly.

## 12. Special Edge Cases to Account For

### 12.1. Version catalog or dependency lock changes

Even a one-line change in `gradle/libs.versions.toml` or `gradle.lockfile`:
- A dependency version may affect many modules.
- A plugin version may alter task registration/configuration behavior.
- Runtime transitive dependencies may shift.
- A source-module map will not reflect these effects.

**Conservative policy:** run the full suite on shared version catalogs or lockfiles; narrow only if backed by verified dependency-graph resolution tracing.

### 12.2. Shared schemas, resources, and generated code

A schema file outside module roots can feed codegen tasks across multiple modules. An impact analyzer watching only `src/main/java` will miss it.

Handle schemas by:
- Placing them in a producer Gradle project exposing an outgoing artifact/variant.
- Or maintaining explicit resource dependency mappings.
- Or falling back to full whenever schema roots change.

**Never define “unknown file = safe to skip”.**

### 12.3. Composite builds and included builds

An included `build-logic` build provides Gradle convention plugins or custom task types. Editing it can affect many projects in the main build even though none declare `implementation project('...')` on `build-logic`.

Therefore:
- `buildSrc`/`build-logic` edits → full suite.
- Plugin dependencies / Gradle init scripts → full suite or dedicated comprehensive policy.
- In production repos with multiple included builds, the impact graph must cover build-tree dependencies, not only subproject paths in the main build.

### 12.4. Monorepos with non-Gradle E2E tests

If a repository also contains:
- Node frontend,
- Python backend,
- Container Dockerfiles,
- Database migrations,
- Terraform,
- Mobile apps,

the Gradle project graph does not capture those relationships. The CI impact engine must coordinate non-Gradle dependency graphs/tasks or retain mandatory E2E/integration gates.

Never assume a green fast Gradle run proves the whole end-to-end system works.

### 12.5. Comment-only or docs-only edits

You can optimize docs-only changes **only after** distinguishing:
- Internal READMEs that are neither packaged nor executed.
- Code examples in docs that have automated tests.
- Generated API docs that alter build artifacts.
- Release notes affecting publication.
- License/security policies affecting releases.

The lab falls back conservatively for paths outside modules. You can later add an owner-reviewed docs-only allowlist backed by tests proving it never masks functional edits.

### 12.6. Test-only changes inside a module

If only `:billing/src/test` changes:
- At minimum, `:billing` checks must run.
- Our lab's conservative selector also runs `:app` checks.
- If the suite uses `testFixtures` or shared test libraries, downstream modules genuinely need testing.
- If tests are strictly private and never touch product behavior, a mature analyzer may run only `:billing` tests.

**Never optimize deeper before verifying actual coupling.**

### 12.7. Dynamic runtime integration

A dependency may exist purely via:
- Reflection,
- Classpath scanning,
- Environment-based module loading,
- Configuration files,
- Database schemas,
- Feature flags.

These may not appear on `compileClasspath`. Maintain **runtime/contract dependency edges** in the impact analyzer or fall back to full/integration runs.

## 13. Measuring Effectiveness Reliably

### 13.1. Metrics

| Metric | Meaning |
|---|---|
| PR feedback latency P50/P95 | How fast developers receive QA results |
| Analyzer time | Time spent on Git diff + graph lookup |
| Selected modules/tasks | Whether selection is too broad or too narrow |
| Full fallback rate | Share of PRs expanding to full scope |
| False-negative incidents | Failures caught by full checks that impacted checks missed |
| Gradle config time | Configuration cost for selected task sets |
| Task execution critical path | Longest dependency chain bounding duration |
| Parallel CPU utilization | Whether workers are actually kept busy |
| Build cache hit ratio | Share of eligible tasks receiving cached outputs |
| Avoided recompiles | Downstream compilations skipped via stable ABIs |
| Test duration by module | Which modules form bottlenecks |
| Flake rate | Whether reruns/noise skew measurements |
| Full suite delta | Time saved by impacted pipeline vs. full |
| Defect escape rate | Bugs slipping past PR selection |

**A fast pipeline with a high false-negative rate is a failed optimization.** Measure correctness and confidence, not merely skipped task counts.

### 13.2. Practical measurement scenarios

Sample PR scenarios:
- Edit a method body in `:contracts`.
- Change a public return type in `:billing`.
- Edit `:notifications` internal helper.
- Edit only `:tools`.
- Edit a version catalog.
- Add a new project dependency.
- Move a source file between modules.
- Edit a shared resource or `buildSrc` plugin.

For each case:
1. Predict impacted modules per policy.
2. Run the impact analyzer.
3. Inspect Gradle's selected task graph.
4. Run impacted checks.
5. Run the full check in a controlled comparison.
6. Compare failures, task outcomes, and outputs.
7. If full fails while impacted passes due to scope, fix the mapping/policy immediately.
8. Measure durations on matching CI agent types with identical Gradle/JDK/cache conditions wherever possible.

Never compare a warm-cache impacted run against a cold-cache full run and credit the whole savings to impact selection.

### 13.3. Observing CPU and the critical path

If `:contracts:check` takes 4 minutes while `:billing` and `:notifications` take 1 minute each, total wall time is bound by the task graph and resources; `--parallel` cannot erase an upstream bottleneck. Optimizations include:
- Test sharding on large modules where frameworks/tools support it.
- Avoiding expensive project configuration and premature dependency resolution.
- Build Cache and remote caches in CI.
- Splitting oversized codegen tasks with clearer inputs/outputs.
- Trimming unnecessary dependencies and compile classpath bloat.
- Tuning test forks, heap, and Docker startup.
- Avoiding excessive CI job splitting when startup/cache-warmup overhead dominates.

## 14. Troubleshooting

### Issue 1 — PR edits `:contracts` yet CI runs only `:contracts:check`

**Cause:** Selector took only the changed module without computing downstream reverse closure.

**Fix:** Using the project graph, include `:billing`, `:notifications`, and `:app` in the impacted set; check for mapping drift.

### Issue 2 — `:app:check` passes even though `:billing:check` is failing

**Cause:** `:app:check` does not depend on `:billing:check`; Gradle only needs `:billing`'s library outputs to run `:app` checks.

**Fix:** Explicitly select `:billing:check` in CI when policy requires it.

### Issue 3 — `:tools:check` does not run when editing `:contracts`

**Explanation:** In the lab, `:tools` is independent. If the graph is accurate, skipping it is a safe optimization, not a missing task.

**Fix:** If `tools` actually gains a dependency on `contracts`, update `DEPENDS_ON` and graph validation.

### Issue 4 — `build.gradle` changed yet selector did not run the full suite

**Cause:** Impact filter treated `build.gradle` like a regular source file instead of detecting dependency-graph/tooling edits.

**Fix:** Add global fallback for Gradle scripts/locks, or a thoroughly tested graph-diff system.

### Issue 5 — A new module is added and the impact script ignores it

**Cause:** `MODULES` constant was not updated; the script only knows the old layout.

**Fix:** Fail closed on `settings.gradle`/unknown paths, and add a CI contract test comparing `MODULES` against live Gradle projects. The full selector **`check`** beats a hardcoded task list because it automatically covers new modules defining `check`.

### Issue 6 — Shallow CI checkout cannot find `merge-base`

**Cause:** Git history lacks the base commit.

**Fix:** Fetch sufficient refs/history; when unavailable, fall back to full or fail with diagnostics—never silently select empty tasks.

### Issue 7 — Moving a file across modules selects only the new module

**Cause:** Diff parser read only destination paths.

**Fix:** Use `--no-renames` to emit delete + add, or parse `name-status -z` with both old and new paths.

### Issue 8 — `app` fails to compile due to missing `Invoice` class

**Cause:** `billing` declared `implementation project(':contracts')` even though public `Billing.invoice` returns `Invoice`, failing to export the compile API dependency to `app`.

**Fix:** Use **api project(':contracts')** in `billing`, not a `Project.tasks` hack.

### Issue 9 — Edited `contracts` method body and `app` compile did not re-run

**Explanation:** With an unchanged ABI, Gradle compile avoidance can skip downstream compilation. Never infer from this that `:app` tests can also be skipped safely.

**Fix:** Still select downstream checks and let Gradle decide which tasks must run.

### Issue 10 — Running `./gradlew :check` skips subproject tests

**Cause:** `:check` is the root project's task path, not a multi-project task selector.

**Fix:** Run **./gradlew check** from root or pass explicit `:module:check` task paths.

### Issue 11 — Running `./gradlew :app:check` prints only `check=app-pass`

**Explanation:** Expected in the lab: app checks do not invoke upstream modules' `smokeTest` tasks.

**Fix:** Select the full impacted closure checks per the matrix.

### Issue 12 — Impact script prints an empty list when the diff tool fails

**Cause:** Subprocess error was swallowed, or shell process substitution ignored the analyzer's exit code.

**Fix:** Distinguish a valid empty diff from an error; errors must trigger full fallback or CI failure, as the lab script does.

### Issue 13 — Impacted tasks are narrow yet Gradle still configures many projects

**Cause:** Gradle mode, plugin application, and configuration model are not identical to selected task scope.

**Fix:** Measure config time, adopt Configuration Cache and clean build-logic separation; never promise only selected modules are configured in all modes.

### Issue 14 — `--parallel` does not speed up the build

**Cause:** Long critical path in the graph, CPU/memory bottleneck, resource contention, or undersized runner.

**Fix:** Analyze timeline/critical path, tune workers/test forks, decouple tasks, and cache outputs.

### Issue 15 — `--continue` leaves some tasks unexecuted

**Cause:** Those tasks depended on a failed prerequisite; `--continue` cannot safely run them.

**Fix:** Inspect Gradle's failure graph; never treat `--continue` as ignoring dependencies.

### Issue 16 — Configuration Cache hit rate is low

**Cause:** Selected task combinations vary constantly, build logic/config inputs change, or incompatible plugins exist.

**Fix:** Measure config cache entries, stabilize task groupings where sensible, fix violations; don't toggle blindly.

### Issue 17 — Tests pass locally but fail on CI due to different JDK

**Cause:** Differing JDK/toolchain/Gradle Wrapper/locale/environment or dependency resolution.

**Fix:** Pin Gradle Wrapper, Java 17 toolchain, versions/locks, charset, and CI environment; compare on identical toolchains.

### Issue 18 — Build Cache `FROM-CACHE` mistaken for tests running today

**Cause:** Task output was restored; the task action did not execute in this run.

**Fix:** Report outcomes accurately; if policy requires fresh execution, apply appropriate flags to those tasks.

### Issue 19 — Schema edited yet no module selected

**Cause:** Schema sits outside mapped module directories; impact script skipped unknown paths.

**Fix:** Unknown/global fallback as in the lab, or declare tested schema producer/dependency edges.

### Issue 20 — A module has multiple variants/platforms while the graph tracks only project names

**Cause:** Static project-level graph loses variant-specific dependency edges.

**Fix:** Increase precision to variant/configuration level or pick a safe superset; never drop unclear variants.

### Issue 21 — Module test task fails yet shell script exits 0

**Cause:** Shell pipeline swallowed the exit code, `|| true` was used, or a trailing `echo` overwrote Gradle's exit status.

**Fix:** Use `set -e`, never ignore Gradle failures, and keep Gradle as the final command as in the lab script.

### Issue 22 — Every PR runs full because of too many unknown paths

**Cause:** Conservative policy protects correctness but hasn't yet classified resources/docs.

**Fix:** Gather telemetry, add verified file-type allowlists/mappings reviewed by module owners, test with mutation scenarios, and never strip fallbacks wholesale.

### Issue 23 — CI spends more time compiling upstreams than running module QA

**Cause:** Upstream producer outputs uncached, bloated compile classpaths, Wrapper/toolchain mismatch, or remote Build Cache misses.

**Fix:** Pin toolchains, enable Build Cache, trim unnecessary dependencies, and inspect the critical path; never drop upstream producer tasks from the graph.

### Issue 24 — Scheduled full suite fails while PR impacted suite passed

**Possible causes:** Missing runtime edge in impact map, test-only fixture dependency, resource relationship, or flakiness.

**Fix:** Reproduce on the exact SHA/environment, compare selected tasks, find root cause; update graph/policy if false negative, investigate flake if nondeterministic.

## 15. Pre-Production CI Impact Analysis Checklist

1. Have you distinguished changed modules from downstream dependents?
2. Does the project dependency graph reflect important `api`/`implementation`/runtime/`testFixtures`/codegen edges?
3. Does the reverse transitive closure include the changed module itself?
4. Do selected modules run **their own `check`/test tasks**, not just compilation?
5. Is the root task selector **`check`** clearly distinguished from **`:check`**?
6. Are Git diff base/head/`merge-base` properly defined for PR vs. push workflows?
7. Is enough Git history fetched to resolve `merge-base`?
8. Do renames/deletions consider both old and new owners?
9. Do files outside known module roots have a safe fallback?
10. Do Settings/Wrapper/`buildSrc`/`build-logic`/CI scripts/dependency locks trigger full fallback?
11. Are `.gradle`/`.gradle.kts` files treated as graph-affecting unless validated diff analysis proves otherwise?
12. Does the graph mapping have a CI integrity test against the real Gradle model?
13. Are new modules, configurations, and variants detected?
14. Are test fixtures and runtime-only edges checked?
15. Are non-Gradle E2E/contract/deploy gates preserved?
16. Are analyzer failures prevented from returning an empty list and passing?
17. Are task arguments constructed safely without `eval`/injection?
18. Are Gradle Wrapper/JDK pinned and environments consistent?
19. Does `--parallel` avoid races and shared-resource conflicts?
20. Have Build Cache and Configuration Cache been measured and checked for compatibility?
21. Do task outcome reports distinguish `executed`, `UP-TO-DATE`, and `FROM-CACHE`?
22. Are scheduled full checks and release gates in place?
23. Are selected modules and full-fallback reasons logged?
24. Have impacted vs. full failures been compared across sample PRs?
25. Are false-negative rate, task duration, cache misses, and P95 latency measured?
26. Does the pipeline fail closed when graph drift is detected?
27. Is there a runbook for “missed module” and “CI false green”?
28. Does every refinement to impact selection have tests before broad rollout?

## 16. Exercises

**Exercise 1.** In the lab graph, editing `:contracts/src/main/java` should select which module checks?

**Exercise 2.** Editing only `:tools/src/main/java`—do `app` checks need to run? Explain.

**Exercise 3.** Why does `:app:check` not prove `:billing:check` ran?

**Exercise 4.** If only `:billing` changes, what is the conservative impacted set?

**Exercise 5.** Should editing `settings.gradle` select one module's impacted closure or the full suite?

**Exercise 6.** How should an edit to the version catalog `gradle/libs.versions.toml` be handled?

**Exercise 7.** Why might an ABI-preserving method-body edit still require `:app` integration tests?

**Exercise 8.** `Billing.invoice` returns `Invoice` from `:contracts`; should the dependency use `api` or `implementation`?

**Exercise 9.** `Notifier.hello` uses `RecipientNames` only inside its body; which dependency scope should it use?

**Exercise 10.** In a multi-project build, how do `./gradlew check` and `./gradlew :check` differ?

**Exercise 11.** Does the `check` task selector automatically test non-Gradle E2E services?

**Exercise 12.** When `git merge-base` fails due to a shallow clone, what is the safe action?

**Exercise 13.** Moving a source file from `contracts/` to `tools/`—should both the old and new owners be checked?

**Exercise 14.** Why does the lab script pass `--no-renames`?

**Exercise 15.** Should the impact script skip an unknown root file?

**Exercise 16.** CI passes `--continue`; if `:billing:check` fails, will the job succeed?

**Exercise 17.** Can `--parallel` run `app` compilation before `billing`'s producer output is built?

**Exercise 18.** Does Build Cache automatically select impacted modules from a Git diff?

**Exercise 19.** Does Configuration Cache mean configuring only impacted projects?

**Exercise 20.** If `:contracts` internal implementation changes and Gradle skips recompiling `app`, can the pipeline drop `app` checks permanently?

**Exercise 21.** Adding `tools` `implementation project(':contracts')` without updating the impact map—what is the long-term risk?

**Exercise 22.** Why keep a scheduled full suite even if the impact selector has unit tests?

**Exercise 23.** If CI checks out `HEAD` as a PR merge commit, how should base/head parameters be chosen?

**Exercise 24.** If only comments in a Java source file changed, can all checks be skipped?

**Exercise 25.** Why is a fail-closed fallback still the right choice for unowned files even though it slows the pipeline?

**Exercise 26.** Propose three metrics to prove an optimization did not degrade quality.

### Suggested Answers

1. **contracts, billing, notifications, app**; `tools` is unnecessary in the lab graph.
2. **No**, `:tools` is independent with no downstream consumers in the model.
3. Project dependencies propagate compile/runtime outputs, not producer `check`/test tasks by default.
4. **billing, app**.
5. **Full suite**, because project graph/configuration may change.
6. **Full suite**, or a policy backed by strong graph resolution proving exact scope; the lab chooses full.
7. Runtime behavior or integration contracts can change even when public signatures stay intact.
8. **api project(':contracts')**, because `Invoice` appears in the public return type.
9. **implementation project(':contracts')**, because it is an internal helper.
10. Unqualified `check` is a multi-project task selector; `:check` is only the root project's task path.
11. **No**, separate CI gates are required for non-Gradle tests.
12. Fetch sufficient history; if impossible, fall back to full or fail CI—never skip.
13. **Yes**, since both old and new modules may be affected.
14. So the diff reports delete + add, capturing both old and new paths.
15. **No**, unknown paths normally trigger full fallback.
16. **No**, `--continue` runs other independent tasks to collect failures, yet the build still fails.
17. **No**, Gradle's task graph enforces producer prerequisites.
18. **No**, Build Cache reuses outputs keyed by inputs/cache keys.
19. **No**, it optimizes configuration-state reuse, not Git module impact analysis.
20. **Not automatically**, because runtime regression tests may still apply.
21. Future PRs editing `contracts` may omit `tools` checks; graph integrity verification is essential.
22. To catch graph drift, non-code dependencies, test policy bugs, and escaped defects.
23. Use the PR event's exact base/head SHAs and `merge-base`, never `HEAD` blindly.
24. Possible once verified non-functional analysis exists, yet the conservative baseline keeps scope; never skip by default.
25. It prevents severe false-greens, which outweigh the cost of running extra tests.
26. For example **P95 latency**, **false-negative incidents**, and **cache hit/avoided tasks**, always read alongside task outcomes.

## 17. Official Documentation

- [Gradle User Manual — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): project paths, project dependencies, and task selection.
- [Gradle User Manual — Declaring Dependencies Between Subprojects](https://docs.gradle.org/current/userguide/declaring_dependencies_between_subprojects.html): dependency edges, variant-aware resolution, and module outputs.
- [Gradle User Manual — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation`, ABI, consumer `compileClasspath`, and compile avoidance.
- [Gradle User Manual — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): multi-project task selectors, task paths, and execution flags.
- [Gradle User Manual — Gradle Command Line](https://docs.gradle.org/current/userguide/gradle_command_line.html): `--continue`, `--dry-run`, `--parallel`, `--build-cache`, and `--rerun-tasks`.
- [Gradle User Manual — Improving Gradle Performance](https://docs.gradle.org/current/userguide/performance.html): parallelism, Build Cache, Configuration Cache, dependency resolution, and Java compilation.
- [Gradle User Manual — Best Practices for Performance](https://docs.gradle.org/current/userguide/best_practices_performance.html): reducing configuration time/I/O, caching, and incremental builds.
- [Gradle User Manual — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): input/output snapshots and task avoidance.
- [Gradle User Manual — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): local/remote task output reuse.
- [Gradle User Manual — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration model reuse and limitations.
- [Gradle User Manual — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): `Test` tasks, test suites, and organizing unit/integration tests.
- [Gradle User Manual — Testing JVM Projects](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): JVM Test Suite Plugin for multi-suite topologies.
- [Gradle User Manual — Troubleshooting Builds](https://docs.gradle.org/current/userguide/troubleshooting.html): failure diagnostics, `--continue`, and task reports.
- [Git Documentation — git-diff](https://git-scm.com/docs/git-diff): `--name-only`, `--no-renames`, `-z`, diff ranges.
- [Git Documentation — git-merge-base](https://git-scm.com/docs/git-merge-base): `merge-base` of two refs in PR workflows.

**Key takeaway:** Optimizing a pipeline is not “building only the directory with a Git diff”. Compute **changed modules + downstream transitive consumers**, select **the `check` tasks of those modules**, let Gradle build needed upstream producers via its task graph, and leverage **parallelism, incremental compilation, `UP-TO-DATE`, and Build Cache**. **Compile avoidance does not replace runtime tests.** When graph or configuration state is uncertain, fall back to the **full selector `check`** and maintain scheduled/release full gates. A fast pipeline only has value when it preserves regression detection.
