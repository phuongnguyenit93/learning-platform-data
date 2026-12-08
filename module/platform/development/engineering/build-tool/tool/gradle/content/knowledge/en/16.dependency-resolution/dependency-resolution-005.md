# Dependency Substitution and Component Selection Rules in Gradle

## 1. Two Different Decisions During Gradle Dependency Resolution

A Gradle project may declare a direct dependency such as `implementation 'org.example:lib:1.0'`. Yet when Gradle actually constructs the compile classpath or runtime classpath, it must process transitive dependencies, versions, repositories, metadata, constraints, and variants. The component ultimately used may differ from the initial request.

Two important mechanisms in `ResolutionStrategy` are:

- **Dependency substitution:** replaces **a request for one component** with another component. For example, replacing Maven module `org.demo:message-lib` with the locally developed project `:message-lib`.
- **Component selection rules:** inspect **candidate versions** of a module and reject candidates that fail conditions. For example, when requesting range `1.+`, skipping a confirmed-buggy `1.5` release and picking another acceptable release if available.

The difference lies in **what is being adjusted**:

```text
dependency declaration (selector)
             |
             v
dependency substitution
  "which component should be requested instead of which?"
             |
             v
repository + metadata + requests in graph
             |
             v
component selection rules
  "is this candidate version acceptable?"
             |
             v
version/variant resolution
             |
             v
resolved component -> classpath -> Java/Gradle task
```

This diagram illustrates the mental model and does not guarantee the order of every internal Gradle step. Conflict resolution, dependency constraints, capabilities, and caches can also affect the outcome. Both substitution and selection rules are **rules that intervene directly in the dependency resolver**; use them only when ordinary declarations, constraints, or platforms cannot express the need.

**Learning goal:** distinguish the two mechanisms, write Groovy DSL and Kotlin DSL, try a two-module Java 17 application, inspect dependency graphs before/after applying rules, understand limitations with fixed vs. dynamic versions, and avoid introducing uncontrolled debug rules into CI/production.

## 2. Essential Terminology

| Term | Explanation | Example |
| --- | --- | --- |
| Requested dependency | Component requested before resolution finishes | `org.demo:message-lib:1.0.0` |
| Selected component | Module or project actually chosen after resolution | `project :message-lib` |
| Module selector | External module request by group, name, version | `org.apache.commons:commons-lang3:3.14.0` |
| Project selector | Request for a project belonging to the build | `project(':message-lib')` |
| Candidate version | A version evaluated when choosing a module | `3.14.0` within a version range |
| Configuration | Set of dependencies with a specific purpose/attributes | `compileClasspath`, `runtimeClasspath` |
| ResolutionStrategy | API configuring selection, forcing, and resolution rules | `configurations.configureEach { resolutionStrategy ... }` |
| Variant | Producer variant satisfying compile/runtime purpose | `apiElements`, `runtimeElements` |
| Dependency graph | Relationships between resolved direct/transitive dependencies | App → library A → library B |
| Repository | Source capable of providing metadata and artifacts for modules | `mavenCentral()` |

**A project dependency is not a Maven dependency.** `project(':message-lib')` points to a project `include`d in `settings.gradle`. It does not automatically search Maven Central for a project of the same name. A module request such as `org.demo:message-lib:1.0.0` is an external module selector; without substitution, a repository must contain the corresponding artifact.

Not every configuration is resolvable. In the Java plugin, `implementation` is normally a **bucket for declaring dependencies**, while `compileClasspath` and `runtimeClasspath` are resolvable configurations providing classpaths to tasks.

## 3. Dependency Substitution Syntax: Module → Project

Groovy DSL example in `app/build.gradle`:

```groovy
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute module('org.demo:message-lib') using project(':message-lib')
    }
}
```

This rule means: requests for module `org.demo:message-lib` in configurations subject to the rule will be replaced by project `:message-lib`. Omitting the version for the substituted module targets that group/name broadly; if only one version should be replaced, specify the full version.

Equivalent Kotlin DSL:

```kotlin
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute(module("org.demo:message-lib"))
            .using(project(":message-lib"))
            .because("Test local library source in current build")
    }
}
```

In Kotlin, `substitute(...)`, `using(...)`, and `because(...)` are method calls. `because` records the rationale for readers of the dependency graph; provide a real technical reason rather than vague comments.

### 3.1. Replacing an Exact Version Instead of the Whole Module

```groovy
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute module('org.demo:message-lib:1.0.0') using project(':message-lib')
    }
}
```

Unlike a versionless selector, this rule narrows its scope to a **specific request**. Choosing between a broad or narrow selector must be deliberate. Do not let a patch meant for `1.0.0` accidentally replace dependencies the application needs at `2.0.0`.

### 3.2. Why Must the Project Be Included?

In `settings.gradle`:

```groovy
rootProject.name = 'dependency-rules-demo'
include 'app', 'message-lib'
```

This is what makes `project(':message-lib')` exist. A substitution rule **does not** create projects, download sources, or automatically add projects to settings. If `include` is missing, Gradle can fail stating the project path was not found.

For an **independent build** located outside the current project, Gradle offers composite builds via `includeBuild(...)`; do not equate that mechanism with `project(':...')` in a multi-project build.

### 3.3. Impact on the Task Graph

If the app consumes an external Maven module, Gradle normally takes the published artifact for the classpath. If the app consumes project `:message-lib`, Gradle may have to schedule the tasks producing classes/artifacts of that project before the consuming task. Gradle wires tasks according to the producer–consumer model and matching variants.

This also means substitution can **cause configurations to be resolved earlier while computing the task graph**, because Gradle needs to know whether a dependency initially written as a module gets replaced by a project requiring producer tasks. Do not mutate a configuration after it has already been resolved. This differs from simply renaming a string in a dependency declaration.

## 4. Other Forms of Substitution

### 4.1. Project → Module: Using a Release Instead of Source

```groovy
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute project(':message-lib') using module('org.demo:message-lib:1.2.0')
    }
}
```

In this case, the consumer requests a local project, yet Gradle switches to a published external module. **The target module requires a version**, and a repository must host it. The local project remains part of the build if included, but tasks producing its outputs do not need to run **just because the dependency was replaced with an external module**.

Practical use case: while focusing on the app, a team wants a stable release of an internal library instead of building current local source. Still, verify API, bytecode, JVM target, transitive dependencies, and published artifact metadata. Different modules and projects are not guaranteed compatible.

Kotlin DSL:

```kotlin
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute(project(":message-lib"))
            .using(module("org.demo:message-lib:1.2.0"))
            .because("Use release artifact to build app")
    }
}
```

### 4.2. Module → Module: Switching to a New Name

```groovy
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute module('org.legacy:old-api') using module('org.newco:new-api:2.0.0')
    }
}
```

This replaces the resolved component; **it does not rewrite Java imports, packages, or method signatures**. If the two modules are incompatible, code will still fail to compile or run.

If a module was genuinely renamed officially and both old and new modules appear in the dependency graph, consider the dedicated **module replacement** mechanism. Do not apply substitution blindly to every rename without understanding its semantics.

### 4.3. Limiting Affected Configurations

`configurations.configureEach` applies across many configurations in the **project containing the rule**. If you want to target a single configuration:

```groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.dependencySubstitution {
        substitute module('org.demo:message-lib') using project(':message-lib')
    }
}
```

This restriction is risky if compile and runtime end up using two components with different APIs. For example, `compileJava` compiles against the release JAR while `run` uses local project source with altered methods: you may hit `NoSuchMethodError`. When testing new code, usually keep compile and runtime resolution aligned.

Rules in `app/build.gradle` do not automatically apply to other projects. If a shared policy is needed, place it in a managed convention plugin/build logic instead of scattering conflicting rules across multiple scripts.

## 5. Component Selection Rules: Rejecting a Candidate Version

A `componentSelection` rule receives a `ComponentSelection` object. It has a `candidate` carrying fields such as `group`, `module`, `version`, and a `reject(reason)` method.

Groovy DSL example:

```groovy
import org.gradle.api.artifacts.ComponentSelection

configurations.configureEach {
    resolutionStrategy.componentSelection {
        all { ComponentSelection selection ->
            if (selection.candidate.group == 'org.demo' &&
                selection.candidate.module == 'shared-utils' &&
                selection.candidate.version == '1.5.0') {
                selection.reject('Version 1.5.0 has a confirmed bug')
            }
        }
    }
}
```

The rule means: if the candidate matches that module/version, **do not accept** this version. It does not say “use 1.4.0 instead.” If selectors or constraints forbid other versions, resolution can fail.

### 5.1. `all` vs. `withModule`

`all` inspects broadly and requires filtering group/name manually. `withModule('group:name')` targets a specific module explicitly:

```groovy
import org.gradle.api.artifacts.ComponentSelection

configurations.configureEach {
    resolutionStrategy.componentSelection {
        withModule('org.demo:shared-utils') { ComponentSelection selection ->
            if (selection.candidate.version == '1.5.0') {
                selection.reject('Do not use version 1.5.0')
            }
        }
    }
}
```

**`withModule` takes `group:module`, not `group:module:version`.** Specific versions are checked via `candidate.version`.

Kotlin DSL:

```kotlin
configurations.configureEach {
    resolutionStrategy.componentSelection {
        withModule("org.demo:shared-utils") {
            if (candidate.version == "1.5.0") {
                reject("Do not use version 1.5.0")
            }
        }
    }
}
```

The Kotlin block has `ComponentSelection` as its receiver, so use `candidate` and `reject(...)` directly. Do not copy Groovy's `ComponentSelection selection ->` syntax into Kotlin.

### 5.2. Dynamic Versions: Remaining Candidates Can Still Be Chosen

Dependency example:

```groovy
dependencies {
    implementation 'org.demo:shared-utils:1.+'
}
```

If repository metadata contains `1.3.0`, `1.4.0`, and `1.5.0`, Gradle evaluates candidates according to appropriate version ordering:

```text
Selector: 1.+
Candidates: 1.3.0, 1.4.0, 1.5.0

1.5.0 -> reject("...")   (invalid)
1.4.0 -> allowed         (can be selected)
1.3.0 -> allowed         (no need to pick if 1.4.0 already fits)
```

The illustrative result is `1.4.0`, **unless constraints, forces, version locks, or other requests alter the outcome**. Component selection is a filter within resolution, not proof that every graph always chooses the highest version in simple order.

### 5.3. Static Version: Rejecting Can Fail the Build

If the dependency declares:

```groovy
dependencies {
    implementation 'org.demo:shared-utils:1.5.0'
}
```

and a rule rejects `1.5.0`, do not expect Gradle to automatically switch to `1.4.0`, because the selector **only requested 1.5.0**. Resolution can fail unless the request changes or another properly designed rule intervenes.

This is the key difference between **“filtering candidates in a range”** and **“forcing a version change”**. To reliably use `1.4.0`, updating the dependency declaration, constraint, or version policy is much clearer.

## 6. Metadata-Based Component Selection

In some situations, a rule needs metadata beyond the version string. `ComponentSelection` can provide metadata status or descriptors depending on the module/repository type.

Illustrative Groovy DSL example:

```groovy
import org.gradle.api.artifacts.ComponentSelection

configurations.configureEach {
    resolutionStrategy.componentSelection {
        withModule('org.demo:shared-utils') { ComponentSelection selection ->
            if (selection.metadata?.status == 'experimental') {
                selection.reject('Do not select experimental artifacts')
            }
        }
    }
}
```

The `?.` operator avoids errors when `metadata` is absent. **Not every module or Maven repository provides status with identical meaning.** Inspect real metadata instead of assuming a `version` lacking `-rc` automatically has status `release` or is safe.

Component selection rules are helpful when backed by trustworthy version policies, but they **do not replace vulnerability assessment, dependency verification, dependency locking, or license analysis**.

## 7. Comparison Table by Use Case

| Scenario | Suitable Tool | Why |
| --- | --- | --- |
| Test a module under local source development instead of Maven JAR | `dependencySubstitution` module → project | Replaces target component and wires project tasks |
| Use a published external release instead of a local project | `dependencySubstitution` project → module | Uses published artifact instead of source |
| A module was renamed and requests must redirect | Substitution or module replacement, depending on relationship | Changes identity while considering conflicts and metadata |
| Reject a buggy version within a `1.+` range | `componentSelection` + `reject` | Excludes disallowed candidates |
| Pin the same version across multiple projects | Version constraints/platform/locking | Expresses version policy rather than replacing components |
| Modules conflict by capability | Capabilities resolution | Coordinates modules providing the same capability |
| Fix abnormal module metadata | Component metadata rules | Modifies producer info read by resolution |
| Simply want to change a dependency's version | Edit declaration/constraint or appropriate solution | No module→project substitution needed |

These tools can be combined, though doing so requires understanding interactions. For example, once an external module has been substituted with a local project, **component selection rules targeting the external version no longer apply in the same straightforward way**; it is now a different dependency identity in the graph.

## 8. Java 17 Hands-On Project: Using Both Mechanisms

To see real evidence, we create two projects in the same build:

- `:message-lib` contains the Java class `MessageTemplate`.
- `:app` requests external module `org.training:message-lib:1.0.0`, which gets substituted with `project(':message-lib')`.
- `:app` also requests `org.apache.commons:commons-lang3` in range `[3.12.0,3.14.0]`, and component selection rejects `3.14.0`.

**This is an illustrative lesson, not a security advisory against version `3.14.0`.** The goal is to use a real public module having `3.12.0`, `3.13.0`, and `3.14.0` releases to observe how rejection behaves. Running from scratch requires Internet access or cached modules, plus a Gradle version supporting Java 17.

### 8.1. File Tree

```text
dependency-rules-demo/
├── settings.gradle
├── message-lib/
│   ├── build.gradle
│   └── src/main/java/demo/message/MessageTemplate.java
└── app/
    ├── build.gradle
    └── src/main/java/demo/app/Main.java
```

**File `settings.gradle`:**

```groovy
rootProject.name = 'dependency-rules-demo'
include 'message-lib', 'app'
```

**File `message-lib/build.gradle`:**

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

**File `message-lib/src/main/java/demo/message/MessageTemplate.java`:**

```java
package demo.message;

public final class MessageTemplate {
    private MessageTemplate() {
    }

    public static String text() {
        return "hello from local project";
    }
}
```

**File `app/build.gradle`:**

```groovy
import org.gradle.api.artifacts.ComponentSelection

plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    // Hypothetical external module: rule replaces it with local project.
    implementation 'org.training:message-lib:1.0.0'

    // Version range with multiple candidates.
    implementation 'org.apache.commons:commons-lang3:[3.12.0,3.14.0]'
}

configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute module('org.training:message-lib') using project(':message-lib')
    }

    resolutionStrategy.componentSelection {
        withModule('org.apache.commons:commons-lang3') { ComponentSelection selection ->
            if (selection.candidate.version == '3.14.0') {
                selection.reject('Exclude 3.14.0 to demonstrate selection rule')
            }
        }
    }
}

application {
    mainClass = 'demo.app.Main'
}
```

**File `app/src/main/java/demo/app/Main.java`:**

```java
package demo.app;

import demo.message.MessageTemplate;
import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
                StringUtils.capitalize(MessageTemplate.text())
        );
    }
}
```

This is a **complete set of files** for the example using the built-in `java-library` and `application` plugins. The `application` plugin provides the `run` task. `commons-lang3` is fetched from Maven Central, while `MessageTemplate` is supplied by `:message-lib`, requiring no real `org.training:message-lib:1.0.0` artifact on Maven.

### 8.2. Running the Application

If the project already has a Gradle Wrapper, use the Wrapper. If freshly created from only the files above, a compatible installed Gradle version is needed once to generate the Wrapper:

```bash
gradle wrapper
```

On Linux/macOS:

```bash
./gradlew :app:run --quiet
```

On Windows PowerShell:

```powershell
.\gradlew.bat :app:run --quiet
```

If dependency resolution succeeds and a suitable Java 17 toolchain is available, stdout printed by `Main.main` is:

```text
Hello from local project
```

`StringUtils.capitalize` capitalizes the first letter of `hello from local project`. Do not confuse the application's output with environment-dependent Gradle/Wrapper logs from downloading distributions or printing status messages.

### 8.3. Two Pieces of Evidence to Analyze

**Substitution:** the app's initial request is module `org.training:message-lib:1.0.0`, yet the selected component is project `:message-lib` because of the rule. Removing the rule makes Gradle try looking up that external module in configured repositories, which will normally fail because the coordinate used in this lesson is hypothetical and not published by the example.

**Component selection:** the `commons-lang3` range permits several versions, while the rule rejects `3.14.0`. Given the public releases available and no other constraints, `3.13.0` is the highest allowed candidate below `3.14.0`.

The two outcomes are independent: substitution affects `message-lib`, while the selection rule affects `commons-lang3`'s version. Nothing requires them to target the same module.

## 9. Reading the Dependency Graph to Verify

Run from the root directory:

```bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency message-lib --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

Inspect:

1. **Requested:** which coordinates did the project initially request?
2. **Selected:** which module/version/project did Gradle use?
3. **Why selected:** due to substitution, rule, conflict resolution, or constraint?
4. **Configuration:** does the compile classpath result align with runtime classpath?

In the example above, the graph can show module dependency `org.training:message-lib:1.0.0` resolved to `project :message-lib`. The `commons-lang3` entry can show the range and selected version. Log formatting varies across Gradle versions and caches; do not assume one specific printout is mandatory verbatim stdout for every version.

When more detail is needed:

```bash
./gradlew :app:compileJava --info --console=plain
./gradlew :app:run --console=plain
```

`--info` reveals additional resolution, task state, and cache details when available. `--console=plain` makes logs easier to compare. Do not look only at `BUILD SUCCESSFUL` to claim substitution picked the right project; check the graph and application behavior.

### 9.1. Trying Without Substitution

In a **copy** of the example, delete or comment out only the block:

```groovy
resolutionStrategy.dependencySubstitution {
    substitute module('org.training:message-lib') using project(':message-lib')
}
```

Keep the dependency `org.training:message-lib:1.0.0`, then run:

```bash
./gradlew :app:compileJava --console=plain
```

With Maven Central as the sole repository in the lesson, the hypothetical module normally does not exist, so resolution fails. That proves the rule **genuinely changed the resolved component**, rather than just renaming a report entry.

Restore the rule before continuing.

### 9.2. Trying Without the Component-Selection Rule

Keep range `[3.12.0,3.14.0]` while removing only the `componentSelection` block. Absent other constraints, the highest version in the range, `3.14.0`, can be selected. Re-enable the rule to observe the candidate being rejected and another version selected.

Do not treat adding/removing a rule as requiring you to “wipe the cache.” If you suspect cached dynamic-version metadata is stale, inspect `--info` or use `--refresh-dependencies` when appropriate instead of deleting the entire Gradle cache indiscriminately.

### 9.3. Trying a Fixed-Version Selector

Keep the rule rejecting `3.14.0`, but change the dependency to:

```groovy
implementation 'org.apache.commons:commons-lang3:3.14.0'
```

When running `:app:compileJava`, a resolution error can appear because the only candidate allowed by the fixed selector was rejected. Gradle was not asked to fall back to `3.13.0`.

Some reporting tasks such as `dependencies` can print a failed dependency inside the report without always exiting with a task failure. Therefore use `compileJava`, which genuinely needs the classpath, to confirm the failure.

After the experiment, restore the version range before running successfully again.

## 10. Kotlin DSL: Complete Equivalent

The Java files do not change. If choosing Kotlin DSL, use the following scripts instead of the Groovy ones—do not keep both script flavors with the same role active in one project.

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "dependency-rules-demo"
include("message-lib", "app")
```

**`message-lib/build.gradle.kts`:**

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}
```

**`app/build.gradle.kts`:**

```kotlin
plugins {
    application
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.training:message-lib:1.0.0")
    implementation("org.apache.commons:commons-lang3:[3.12.0,3.14.0]")
}

configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute(module("org.training:message-lib"))
            .using(project(":message-lib"))
            .because("Use local project instead of demo module")
    }

    resolutionStrategy.componentSelection {
        withModule("org.apache.commons:commons-lang3") {
            if (candidate.version == "3.14.0") {
                reject("Exclude 3.14.0 to demonstrate rule")
            }
        }
    }
}

application {
    mainClass.set("demo.app.Main")
}
```

Do not try to write Groovy's `using project(':message-lib')` syntax in Kotlin DSL; use `.using(project(":message-lib"))`. Nor do you need to declare `ComponentSelection` as a Kotlin lambda parameter above, because the receiver is inferred from the DSL.

## 11. When Dynamic Conditional Rules Are Needed

Sometimes a workspace contains multiple projects matching company module names. You can substitute only modules belonging to a specific group and **only when the local project exists**. Illustrative Kotlin DSL example, placed in a project where the included build model is complete:

```kotlin
import org.gradle.api.artifacts.component.ModuleComponentSelector

configurations.configureEach {
    resolutionStrategy.dependencySubstitution.all {
        val selector = requested

        if (selector is ModuleComponentSelector &&
            selector.group == "org.training") {
            val local = findProject(":" + selector.module)
            if (local != null) {
                useTarget(local)
            }
        }
    }
}
```

Checking the group avoids accidentally replacing a third-party library with a colliding name. `findProject` **does not create a new project**; it only looks up an existing project in the build. This rule can still replace transitive dependencies if module names match. If only one module needs replacing, an explicit rule is easier to audit.

Another approach is enabling substitution only when a local-development property is passed:

```groovy
def useLocal = providers.gradleProperty('useLocalMessage').orNull == 'true'

if (useLocal) {
    configurations.configureEach {
        resolutionStrategy.dependencySubstitution {
            substitute module('org.training:message-lib') using project(':message-lib')
        }
    }
}
```

Remember that **when the rule is turned off**, the external module must genuinely exist in a configured repository or cache. In this lesson, `org.training:message-lib` is purely illustrative and unpublished. This is not a complete release setup where disabling the rule immediately works in CI.

## 12. Component Selection vs. Other Resolution Tools

| API / Mechanism | Purpose | Do Not Confuse With |
| --- | --- | --- |
| `dependencySubstitution` | Replaces the identity of a module/project request | Not a plain candidate version filter |
| `componentSelection` | Rejects unsuitable candidate versions | Does not specify a replacement project |
| `resolutionStrategy.force` | Forces a version via strong policy | Can hide conflicting dependency requirements |
| `eachDependency` | Intercepts dependency/version requests during resolution | Not the same as checking individual candidates |
| Dependency constraints | Expresses required or allowed versions | Usually preferable to heavy rules when only managing versions |
| Platform/BOM | Manages a consistent set of versions | Does not create project dependencies |
| Dependency locking | Records resolved versions for reproducibility | Does not fix library APIs |
| Component metadata rules | Adds/fixes producer metadata | Does not replace the requested project/module directly |
| Capabilities resolution | Resolves modules providing equivalent capabilities | Do not substitute with arbitrary version blacklisting |
| Module replacement | Expresses that an old module was superseded by another in the graph | Different semantics from simple selector substitution |

For example, if a team wants to move `org.example:util:1.0` to `1.1`, editing the declaration or constraint is usually clearer than a substitution rule. If a team wants to swap in a local source module for debugging, that is the core use case for dependency substitution.

Component selection can serve to **temporarily block a buggy release** in a version range, though long-term use of dynamic versions requires evaluating reproducibility and update policies. For strict releases, dependency locking/verification and deterministic versions are usually easier to control.

## 13. Transitive Dependencies and Conflict Resolution

An app may have the graph:

```text
:app
  +-- org.demo:feature:1.0
  |      \-- org.demo:shared-utils:1.5
  |
  \-- org.demo:shared-utils:1.4
```

If a component selection rule rejects `1.5`, the outcome still depends on other selectors/constraints. If only `1.5` is permitted, resolution can fail instead of choosing `1.4`. Do not memorize a mechanical rule like “Gradle always picks the highest remaining after filtering” for all graphs.

Substitution can also affect **transitive dependencies** when their selectors match within the resolving configuration. Adding a module → project rule can replace a component not declared directly in the app but pulled in by another library. Therefore, restrict group/name/version and inspect the whole graph.

When multiple rules touch the same selector, their application and declaration order can affect the result. Avoid layering conflicting rules across project scripts, convention plugins, and init scripts without testing. Do not treat `dependencyInsight` after editing the graph as sufficient proof of all runtime behavior; run tests and the application.

## 14. Composite Builds and Automatic Substitution

Gradle also supports **composite builds** with `includeBuild(...)` in settings. One build can consume components from another build in place of published modules via automatic substitution or explicit rules.

Diagram example:

```text
application-build/
  settings.gradle -> includeBuild('../library-build')

library-build/
  settings.gradle
  build.gradle

app requests org.example:library:1.0
           |
           v
Gradle can locate a project in the included build
matching the module's group/name
```

This applies to **two independent builds**, unlike `include 'message-lib'` in a multi-project build. Do not assume every included build matches every module automatically: group/name, publications, variants, and configuration also determine the outcome. If you need to replace a module whose artifact name differs from the project name, explicit substitution configuration is worth considering.

## 15. Risks in CI and Production

### 15.1. Local Project API/ABI Differs from Published Module

A published module might expose `methodA()` while local project source renamed it to `methodB()`. Substitution can still select the project successfully while the application fails at compile or runtime. Other potential differences include:

- JVM target and Java toolchain.
- Public class/method signatures.
- Transitive dependencies and variant metadata.
- Test fixtures or plugin-published capabilities.
- Unreviewed changes or skipped integration tests.

Therefore run `compileJava`, `test`, `run`, and appropriate integration tests after substitution rather than only verifying that the graph shows the project name.

### 15.2. Never Make a Build Work Only on One Person's Machine

An unconditional module → local project rule can fail on CI when the target checkout is missing. When using overrides for development, ensure:

1. An explicit activation condition.
2. Target project present when the rule is enabled.
3. Official remote artifact available when the rule is disabled.
4. Standard repository/credential configuration for CI.
5. Testing of both execution paths.

Do not use `mavenLocal()` as a generic fix for missing official artifacts; it can cause CI and laptops to resolve different contents under identical coordinates.

### 15.3. Overly Broad or Outdated Rules

An `all` rule rejecting every version with `-rc` can break testing dependencies that need RCs. A substitution rule without a group filter can accidentally replace another organization's module. A “temporary” rule left for years can mask issues already fixed in newer releases.

Document the rationale, scope, removal condition/timeline, owner, and write tests for the dependency graph. When upgrading versions, review rules instead of leaving them around blindly.

## 16. Caching and Reproducibility

| Option / Mechanism | Primary Effect |
| --- | --- |
| `--refresh-dependencies` | Asks Gradle to recheck dependency/metadata state per cache rules |
| `--offline` | Avoids remote repositories; requires required data to be cached |
| `--no-build-cache` | Disables build output cache, not version selection |
| `clean` | Deletes project build outputs, not the entire dependency cache |
| Dependency locking | Preserves a record of resolved versions in managed configurations |
| Dependency verification | Checks artifact provenance/integrity per configured policy |

When using dynamic versions, repository metadata can be cached for a period. Do not expect two builds with the same `1.+` at different times to always select the same version if a repository publishes a new release. Component selection rules likewise do not freeze the whole graph by themselves. Use locking/constraints/version pinning when reproducibility matters.

Do not delete all of `~/.gradle/caches` just because a rule did not behave as expected; first read `dependencyInsight`, check the configuration, requested, and selected components. If fresh metadata needs checking, use `--refresh-dependencies` appropriately.

## 17. Common Errors and Diagnostics

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `Project with path ':message-lib' could not be found` | Project not included, wrong path | Check `settings.gradle`, run `./gradlew projects` |
| Module still downloaded from Maven instead of project | Rule did not match selector or wrong configuration | Inspect `dependencyInsight` and rule placement |
| A transitive dependency was replaced unexpectedly | Module rule too broad | Narrow group/name/version |
| Code compiles but runtime throws `NoSuchMethodError` | Compile/runtime resolved components with different ABIs | Unify resolution, inspect variants/APIs |
| Version rejected yet older version not picked | Fixed selector or constraint disallows it | Choose a valid range or update declaration/constraint |
| Every candidate rejected | Rule too strict or no valid release exists | Narrow rule or update dependency |
| `withModule` did not run | Wrong group:name or module was already substituted with a project | Check requested/selected component |
| Metadata status is null | Repository lacks the expected status info | Do not rely on status as a mandatory signal |
| CI cannot find substituted project | Local project missing from checkout | Fix rule activation condition, repo/build setup |
| Error about mutating configuration after resolution | Code mutated too late; substitution affects resolution timing | Configure dependencies/rules early; do not edit after resolve |
| Kotlin DSL syntax error on `using` | Groovy syntax used in Kotlin | Use `.using(project("..."))` |
| `dependencies` shows FAILED yet command still exits 0 | Report task may display failures inside the graph | Run `compileJava` or a task actually needing the classpath |
| Dynamic version yields different results across machines | Different repositories/metadata caches/locks | Pin versions, use locking, check repositories |
| Substituted module builds yet API mismatches | Local project does not match published artifact | Run compile/tests and compare public contracts |

Diagnostic workflow:

1. Read the **requested module/project** in the dependency declaration.
2. Check `settings.gradle` if the target is a project.
3. Identify the **resolving configuration**: `compileClasspath` or `runtimeClasspath`?
4. Check whether the **rule applies to the right project/configuration**.
5. Inspect the selector, group/module/version, and reject condition.
6. Run `:app:dependencies`, `:app:dependencyInsight`.
7. Run real tasks, such as `:app:compileJava` and `:app:run`.
8. If still unclear, add `--info` and compare constraints/locking/metadata.
9. Verify that the normal CI build path does not implicitly depend on local sources.

## 18. Practice Exercises

**Exercise A — module → project.** Using the Section 8 example, run `dependencyInsight` for `message-lib`. Record requested `org.training:message-lib:1.0.0` and the selected project. Why did we not have to publish the library to Maven?

**Exercise B — remove substitution.** In a copy, remove the substitution rule while keeping the hypothetical external module. Run `:app:compileJava`. Predict the error, then restore the rule. Is this proof of component replacement or merely renaming a log entry?

**Exercise C — version filtering.** Keep the `commons-lang3` range and inspect `dependencyInsight` before and after removing the `withModule` rule. Explain the meaning of `reject("...")`.

**Exercise D — fixed version.** Change from a version range to fixed `3.14.0` while keeping the reject rule. Why does Gradle not automatically pick `3.13.0`? What is a clearer way to configure if you want `3.13.0`?

**Exercise E — `all` vs. `withModule`.** Write an `all` rule that rejects only when group, module, and version all match `org.apache.commons:commons-lang3:3.14.0`. Compare readability with `withModule`.

**Exercise F — toggling for local development.** Use the `useLocalMessage` project property from Section 11 to enable substitution. Explain why the disabled path requires a real external artifact while the enabled path requires an included project.

**Exercise G — rule scope.** Apply substitution only to `runtimeClasspath` and predict the difference from compile classpath. Why can code compile against a different API than the one used at runtime? Afterward, restore consistent configuration.

**Exercise H — choosing the right tool.** For these needs: using local source, excluding a buggy release in a range, pinning versions across multiple projects, handling capability conflicts, modifying module metadata — map them respectively to substitution, selection, constraints/platform/locking, capabilities, and metadata rules.

### Knowledge Check Questions

1. Does dependency substitution replace the selector or merely filter candidate versions?
2. Does `ComponentSelection.reject` automatically turn an external module into a project?
3. Why must `project(':message-lib')` be included in settings?
4. In module → project substitution, why might the task graph need to know the producer project early?
5. How does `withModule('group:name')` differ from `all`?
6. Whose version is `candidate.version`?
7. If version `1.5.0` is rejected in range `1.+`, what might Gradle select?
8. What happens if fixed version `1.5.0` is rejected?
9. Why did `org.training:message-lib:1.0.0` not need to exist on Maven Central in the lab?
10. Does a rule placed in `:app` automatically apply to `:message-lib`?
11. Why must compile and runtime classpaths be verified separately?
12. When should you use a version constraint instead of substitution?
13. Does component selection replace dependency verification?
14. Why should you read the dependency graph instead of relying solely on `BUILD SUCCESSFUL`?
15. How do dynamic versions and dependency caches affect reproducibility?
16. How does composite build `includeBuild` differ from multi-project `include`?
17. Why can substituting a module with a local project cause API/ABI errors?
18. What problems can a strong rule kept around too long hide?

**Official documentation:** [Gradle — Using Resolution Rules](https://docs.gradle.org/current/userguide/resolution_rules.html); [Gradle — ResolutionStrategy API](https://docs.gradle.org/current/dsl/org.gradle.api.artifacts.ResolutionStrategy.html).

**Remember:** `dependencySubstitution` replaces the **requested component**, while `componentSelection` rejects disallowed **candidate versions**. Pick the right configuration, limit rule scope, document reasons, check requested/selected in the graph, and run real Java tasks to verify the result.