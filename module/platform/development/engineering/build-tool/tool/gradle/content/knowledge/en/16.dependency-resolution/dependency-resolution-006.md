# Resolution Strategy, Force, and Scope of Impact

**Topic:** Gradle Build Tool  
**Knowledge Area:** Dependency Resolution

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **dependency declaration** (requesting a dependency) from **dependency resolution** (Gradle selecting the actual component, version, variant, and artifact).
2. Understand that **ResolutionStrategy** belongs to each individual **Configuration**, not a setting automatically applied to every project or every classpath.
3. Explain that **resolutionStrategy.force(...)** forces a module's version when the graph has a request for that module, even when the request comes from a transitive dependency.
4. Analyze the scope and consequences of placing rules on runtimeClasspath, compileClasspath, testRuntimeClasspath, configurations.configureEach, and individual subprojects.
5. Compare force with **eachDependency/useVersion**, **dependency constraints** (strictly/prefer), **failOnVersionConflict**, **component selection**, **dependency substitution**, **locking**, and **verification**.
6. Run a **Gradle Groovy DSL + Java 17** project demonstrating that the same module can resolve to different versions on compileClasspath and runtimeClasspath.
7. Use **dependencies** and **dependencyInsight** to confirm requested versions, selected versions, and reasons like **Forced**—without predicting outcomes from a single line in build.gradle.
8. Identify scenarios where force introduces risks to **binary compatibility, security, reproducibility**, and library publication.

**Key takeaway:** Force is a **version resolution rule within a configuration**, not a way to add a dependency. A version-forcing rule can affect both direct and transitive requests in the resolved graph, but it does not automatically alter other projects, other classpaths, which versions actually exist in repositories, or library binary compatibility.

## 1. From Dependency Declaration to Resolution Result

When you write:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.12.0'
}
~~~

you are only requesting Commons Lang version 3.12.0. If another dependency requests Commons Lang 3.14.0, Gradle must decide which version the compiler/JVM will ultimately see. That is **dependency resolution**.

~~~text
implementation 'org.apache.commons:commons-lang3:3.12.0'
    |
    +-- Another dependency requests 3.14.0
    |
    v
Resolvable configuration: compileClasspath / runtimeClasspath
    |
    +-- Read direct + transitive requests
    +-- Apply version constraints, rich versions, and resolution rules
    +-- Handle conflicts and select component/variant
    +-- Determine actual artifacts/files
    |
    v
Final classpath for Java compiler or JVM
~~~

With two plain version requests 3.12.0 and 3.14.0 and no other rules or constraints, Gradle normally selects **3.14.0**. However, do not absolutize the rule “always picks the highest version”: strict constraints, rejects, platforms, variants, capabilities, or rules can change the outcome, including causing failure.

### 1.1. Terms to Distinguish

| Term | Meaning |
|---|---|
| **Requested version** | Version requested by a branch of the dependency graph |
| **Selected version** | Final version chosen by Gradle for a module in a **specific graph** |
| **Direct dependency** | Request declared directly in the build |
| **Transitive dependency** | Request originating from another dependency's metadata |
| **Version conflict** | Competing version requests exist for the same module |
| **Resolution rule** | Rule altering/intervening in dependency selection, such as force |
| **Variant-aware resolution** | Selecting the right variant based on consumer attributes; not just version selection |
| **Artifact resolution** | Retrieving the JAR/files corresponding to the selected component/variant |

Dependency resolution is **not** the act of re-downloading every JAR file. Resolution constructs the graph and selects components/variants; artifacts can subsequently come from the cache or repositories. Forcing a version does not create an unpublished artifact.

## 2. Where Is ResolutionStrategy Configured?

Each Gradle project has its own **ConfigurationContainer**. A Configuration has a **ResolutionStrategy** to direct how that configuration's graph is resolved.

Example in a Java application's build.gradle:

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0'
    )
}
~~~

Read this accurately:

- configurations.named('runtimeClasspath') selects **runtimeClasspath of the project being configured**.
- resolutionStrategy.force(...) forces the version of a module matching group/name in the **resolved runtimeClasspath graph**.
- If there is no request for Commons Lang in the graph, force **does not add Commons Lang**.
- This rule does not automatically alter compileClasspath, testRuntimeClasspath, :core's compileClasspath, or the Gradle plugins' dependency graph.

### 2.1. Three Configuration Roles

| Role | Examples | Function |
|---|---|---|
| **Declarable/dependency scope** | implementation, runtimeOnly, testImplementation | Bucket used to declare dependencies |
| **Resolvable** | compileClasspath, runtimeClasspath, testRuntimeClasspath | Used to resolve graphs and retrieve artifacts for tasks |
| **Consumable** | apiElements, runtimeElements from java-library | Variants exposed to other projects/consumers |

**Important:** The fact that a configuration extendsFrom(implementation) to inherit dependencies **does not mean implementation's ResolutionStrategy automatically transfers to resolving configurations**. To affect compile/runtime classpaths, target the resolvable configurations directly or define a policy covering them.

### 2.2. Exact Scope: One Configuration

~~~groovy
plugins {
    id 'application'
}

configurations.named('runtimeClasspath') {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0'
    )
}
~~~

When :app:run resolves runtimeClasspath, the rule takes effect. However, :app:compileJava uses compileClasspath, so it **does not automatically inherit** this force. If code compiles against a newer Commons Lang API while the app runs an older version, ABI errors can occur at runtime.

### 2.3. Broad Scope: All Configurations of One Project

~~~groovy
configurations.configureEach {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0'
    )
}
~~~

The rule is attached to configurations within the **project containing that build.gradle**. These may include compileClasspath, runtimeClasspath, testRuntimeClasspath, annotationProcessor, and other plugin-created configurations. It **does not mean all graphs are resolved immediately**, nor does it **automatically apply to subprojects**.

configureEach is a more appropriate lazy way to configure than eager configurations.all { ... } in many cases. Yet **laziness does not narrow scope**: a broad rule can still affect code-generation tools and tests if those graphs include the same module.

### 2.4. Multi-Project Scope

Suppose:

~~~text
root
├── :core
├── :app
└── :tool
~~~

If **app/build.gradle** contains:

~~~groovy
configurations.configureEach {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0'
    )
}
~~~

only **app's** configurations are configured. When app resolves a graph containing transitive Commons Lang from core, the rule **within app's graph** can force the transitive version. Yet when Gradle compiles core with :core:compileClasspath, app's force **does not control core's independent compile graph**.

Similarly, configurations.configureEach in **root build.gradle** only configures root's configurations—it does not automatically configure :app or :core. When multiple projects share a policy, package it into a **convention plugin** and apply it deliberately to each project.

Do not use allprojects/subprojects out of habit to force versions build-wide. That couples modules via cross-configuration, reduces isolation, and can cause issues with isolated projects/configuration cache.

### 2.5. Tests, Annotation Processors, and Plugins

The Java plugin creates multiple resolvable configurations, for example:

~~~text
compileClasspath
runtimeClasspath
testCompileClasspath
testRuntimeClasspath
annotationProcessor
~~~

The application's runtime force is not automatically present in testRuntimeClasspath or annotationProcessor. To inspect tests, check **testRuntimeClasspath specifically**. Furthermore, Gradle plugins are resolved via separate plugin management/buildscript classpaths; forcing on the application's runtimeClasspath **does not** fix Gradle plugin downloads or the Gradle Wrapper version.

## 3. What Does force(...) Do and Not Do?

### 3.1. Syntax and Usage

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0'
    )
}
~~~

The version is forced by group:name:version coordinates. The API also accepts multiple notations:

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0',
        'commons-io:commons-io:2.15.1'
    )
}
~~~

This illustrates two rules; **it does not cause the second library to appear** if the runtime graph never requests commons-io.

Force can push a version **lower** than what conflict resolution would normally select—for instance, the graph requests Commons Lang 3.12.0 and 3.14.0 while runtime is forced to 3.12.0. This decision requires careful testing if code or other libraries were compiled against the newer release.

### 3.2. Important Limitations

Force **does not**:
1. Declare a new dependency.
2. Add a transitive dependency that does not exist in metadata/graph.
3. Create a module or version missing from Maven/Ivy repositories.
4. Rewrite method signatures, class bytecode, or guarantee binary compatibility.
5. Automatically align compileClasspath and runtimeClasspath if set on only one of them.
6. Apply implicitly to all subprojects, included builds, plugin classpaths, or test configurations.
7. Publish itself as a dependency constraint for external consumers to receive the policy.
8. Enable dependency locking or dependency verification.
9. Resolve duplicate classes between two file dependencies lacking module identity.
10. Change the Gradle Wrapper, JDK, or toolchain version.

### 3.3. Force vs. forcedModules

Gradle distinguishes **appending** from **replacing the list** of forced modules:

~~~groovy
configurations.named('runtimeClasspath') {
    // Append a module to the forced modules list.
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0'
    )
}
~~~

Form replacing the entire forced modules list:

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.forcedModules = [
        'org.apache.commons:commons-lang3:3.12.0'
    ]
}
~~~

These two snippets are **alternatives**; do not place both at once. force(...) can be called multiple times to add modules; assigning forcedModules replaces the existing list and can therefore wipe out other forces registered by plugins. Use it only when you clearly own the resolution policy.

### 3.4. Strict Versions Do Not Always Beat Force

Modern Gradle documentation clearly states that resolutionStrategy.force(...) **can override a strictly dependency constraint** in the graph, even picking a version outside the range permitted by strictly. A dependency resolve rule such as eachDependency/useVersion can also override strictly.

Therefore:
- **strictly** expresses a version requirement as a **rich version constraint** inside the dependency graph.
- **force** is a forcing choice **at the consumer configuration's resolution strategy level**.
- Never claim a dependency marked strictly can absolutely never have its version overridden by a consumer's resolution strategy.
- Gradle successfully selecting a forced version does not guarantee the code will still run.

In long-term build logic, prefer constraints/strictly to express version intent and metadata publishability; reserve force for justified overrides.

## 4. Comparing Force with Other Mechanisms

| Tool | Purpose | Important Caveat |
|---|---|---|
| **force('g:m:v')** | Forces module g:m to select version v | Local resolution rule on the configuration |
| **eachDependency { useVersion(...) }** | Transforms requested versions matching a condition | Can handle transitive requests too |
| **dependency constraints** | Expresses version requirements/constraints in the graph | Publishable via Gradle Module Metadata |
| **strictly('v')** | Accepts only a matching version/range in the graph | Can be overridden by local resolution strategy |
| **prefer('v')** | Prefers a version without mandating it | Stronger requests/constraints can win |
| **reject('v')** | Excludes unsuitable versions | Can fail resolution if no candidate remains |
| **failOnVersionConflict()** | Fails when the graph has version conflicts | Detects conflicts; does not choose a version |
| **componentSelection** | Rejects candidates based on rules | E.g., blocking buggy releases |
| **dependencySubstitution** | Replaces a component/module/project request | Can change identity, not just version |
| **preferProjectModules()** | Prefers project components in disputes | Useful in some multi/composite builds |
| **dependency locking** | Records resolved versions for reproducibility | Lock state must be managed and updated |
| **dependency verification** | Verifies metadata/artifact checksums/signatures | Does not replace version selection |
| **enforcedPlatform** | Enforces platform constraints strongly | Affects metadata/consumers; use with care |

### 4.1. eachDependency/useVersion

Example placing a conditional rule on a configuration:

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.eachDependency { details ->
        if (details.requested.group == 'org.apache.commons' &&
            details.requested.name == 'commons-lang3') {
            details.useVersion('3.12.0')
            details.because('Reproduce tested environment')
        }
    }
}
~~~

- The rule inspects each dependency request being resolved, including transitive ones.
- details.requested holds the requested group/name/version.
- useVersion changes the **request's version** conditionally; the final version still depends on the overall graph and related rules.
- because provides a reason that makes dependencyInsight easier to read.

**Difference from force:** eachDependency allows fine-grained conditions on requests; force declares modules/versions to force on the configuration. When multiple force/eachDependency/substitution rules apply together, do not guess who wins purely from source line order. Verify the resolved graph and simplify conflicting rules.

### 4.2. Dependency Constraint with strictly

Another way to express version intent:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.12.0'

    constraints {
        implementation('org.apache.commons:commons-lang3') {
            version {
                strictly('3.12.0')
            }
            because 'Verified compatible with this version'
        }
    }
}
~~~

This is an **alternative example** to force; do not stack it alongside every other rule in the lab. Constraints do not add a module unless something requests it; they influence version selection when the module is in the graph. In published libraries, constraints can be written to Gradle Module Metadata.

In a graph with incompatible strict constraints, resolution can fail. Force can override them, though it should not be used to mask compatibility requirements published by a library.

### 4.3. failOnVersionConflict

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.failOnVersionConflict()
}
~~~

When the graph has competing versions under Gradle's checking rules, this **fails instead of silently reconciling**. It is a way to detect issues, not a way to force 3.12.0 or 3.14.0.

Do not turn on global failOnVersionConflict across every configuration in a large project and assume every transitive conflict is immediately wrong: many libraries carry differing version requests where appropriate version selection simply needs case-by-case analysis.

### 4.4. componentSelection

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.componentSelection {
        all { selection ->
            if (selection.candidate.group == 'com.example' &&
                selection.candidate.module == 'codec' &&
                selection.candidate.version == '2.0.0') {
                selection.reject('This version is buggy')
            }
        }
    }
}
~~~

The com.example coordinate only illustrates the DSL. This rule **excludes one candidate version**, without promising another version exists to pick. If no valid option remains, resolution can fail.

### 4.5. dependencySubstitution

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.dependencySubstitution {
        substitute(module('com.example:legacy-api'))
            .using(module('com.example:new-api:2.0.0'))
            .because('Replace deprecated component')
    }
}
~~~

This is an **illustrative snippet** with hypothetical modules. It replaces a **component request** with another component—potentially changing group/name, rather than merely forcing a version like force. Composite builds also use dependency substitution to switch from external modules to projects in included builds.

### 4.6. Dynamic/Changing Versions

Gradle can forbid non-reproducible graphs:

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.failOnDynamicVersions()
    resolutionStrategy.failOnChangingVersions()
}
~~~

Selectors like 1.+ or latest.release can change the resolved version over time/repositories; changing modules can even change artifacts/metadata under the same coordinate. Forcing one module's version **does not lock the entire graph** and does not replace locking/verification.

## 5. Java 17 Lab: Compile Uses 3.14, Runtime Forced to 3.12

Standalone lab using **Gradle Groovy DSL**, Java 17, and two real versions of Apache Commons Lang on Maven Central. No hypothetical libraries are used in runnable code.

### 5.1. Project Structure

~~~text
resolution-strategy-lab/
├── settings.gradle
├── build.gradle
├── gradlew                # generated by Gradle Wrapper
├── gradlew.bat
├── gradle/wrapper/...
└── src/main/java/demo/Main.java
~~~

You need JDK 17 or a properly provisioned 17 toolchain, a compatible Gradle environment, and network access to resolve Commons Lang when not already cached. If no Wrapper exists yet, run **gradle wrapper** once with an installed Gradle inside the project, then use gradlew/gradlew.bat.

**settings.gradle**

~~~groovy
rootProject.name = 'resolution-strategy-lab'
~~~

### 5.2. Complete build.gradle

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

application {
    mainClass = 'demo.Main'
}

dependencies {
    // Intentionally create two requests to the same module to observe conflict.
    implementation 'org.apache.commons:commons-lang3:3.12.0'
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}

// ONLY runtimeClasspath is forced back to 3.12.0.
configurations.named('runtimeClasspath') {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0'
    )
}
~~~

This scenario **intentionally creates a conflict for learning**, not a dependency pattern to keep in production. In real builds, maintain clear version management, constraints/platforms/locks where appropriate.

**src/main/java/demo/Main.java**

~~~java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String value = StringUtils.capitalize("gradle");
        System.out.println("message=" + value);
    }
}
~~~

StringUtils.capitalize(String) is supported by both Commons Lang 3.12.0 and 3.14.0, allowing us to observe version resolution without intentionally triggering NoSuchMethodError.

### 5.3. Running the App

Linux/macOS:

~~~bash
./gradlew -q run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q run
~~~

Output printed by **Main.main**, once dependencies and toolchain resolve successfully:

~~~text
message=Gradle
~~~

This stdout line **does not prove the final version**, because the API used yields the same result in both versions. To observe the final version, use Gradle dependency reports.

### 5.4. Comparing the Two Classpaths

~~~bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

In the lab's simple graph, expect:

| Configuration | Requested versions | Selected version | Main reason |
|---|---|---|---|
| compileClasspath | 3.12.0 and 3.14.0 | **3.14.0** | Standard conflict resolution |
| runtimeClasspath | 3.12.0 and 3.14.0 | **3.12.0** | resolutionStrategy.force on runtimeClasspath |

**Do not verify by reading both graphs and merely searching for the string 3.12.0:** Gradle reports print requested versions alongside transition arrows; you must read the selected version accurately. Line formatting and reasons may vary across Gradle versions.

### 5.5. dependencyInsight Explains Why

~~~bash
./gradlew dependencyInsight --dependency commons-lang3 --configuration compileClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
~~~

On compileClasspath, see version **3.14.0** selected due to competing requests. On runtimeClasspath, see version **3.12.0** and a selection reason such as **Forced**. If multiple selection reasons apply, the report may list multiple reasons at once.

In complex projects, dependencyInsight matters far more than guessing from implementation lines, because selected versions are also shaped by constraints, BOMs/platforms, transitive requests, attributes, and custom rules.

### 5.6. Experiment A: Removing Force

Temporarily comment out or delete **only the force block** in the example:

~~~groovy
// configurations.named('runtimeClasspath') {
//     resolutionStrategy.force(
//         'org.apache.commons:commons-lang3:3.12.0'
//     )
// }
~~~

Run:

~~~bash
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew -q run
~~~

With the lab's simple graph, runtimeClasspath will choose **3.14.0** via standard conflict resolution. Main still prints:

~~~text
message=Gradle
~~~

Restore the force block if you want the initial baseline. You **do not** have to delete ~/.gradle/caches to change a resolution rule in build.gradle.

### 5.7. Experiment B: Forcing Only compileClasspath

Replace the rule with:

~~~groovy
configurations.named('compileClasspath') {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0'
    )
}
~~~

Make sure **no force remains on runtimeClasspath**. Now compileClasspath selects **3.12.0** and the lab's runtimeClasspath selects **3.14.0**. This is the reverse image of the baseline and proves force is bound per configuration.

### 5.8. Experiment C: Forcing the Whole Project

Replace with:

~~~groovy
configurations.configureEach {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0'
    )
}
~~~

Both compileClasspath and runtimeClasspath of this project will be forced to 3.12.0 when the module appears in their graphs. However, other test/tool configurations may also be affected. Do not assume “configureEach” means “configure only when running run.”

### 5.9. Experiment D: Forcing a Nonexistent Version

Purely to see the failure, change the forced version to:

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:99.99.99'
    )
}
~~~

Because 99.99.99 does not exist in the configured repository, when resolving runtimeClasspath, Gradle will report it cannot find the matching module/artifact. Force **cannot download a nonexistent version**. Restore 3.12.0 after the experiment.

### 5.10. Experiment E: Detecting Conflicts Instead of Forcing

Remove all forces and use:

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.failOnVersionConflict()
}
~~~

The two version requests in the lab create an explicit conflict; graph resolution can now fail with a version conflict error rather than automatically picking 3.14.0. Use this when you want to catch unexpected version upgrades, not when trying to “ensure 3.12.0 runs.”

**Each experiment is an alternative build.gradle setup.** Do not stack compile force, runtime force, eachDependency, strictly, and failOnVersionConflict all together and expect each individual experiment's outcome to remain intact.

## 6. Scope in Multi-Project Builds: Consumers Can Resolve Differently from Producers

Suppose:

~~~text
root
├── core/build.gradle
└── app/build.gradle
~~~

**core/build.gradle (snippet):**

~~~groovy
plugins {
    id 'java-library'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
~~~

**app/build.gradle (snippet):**

~~~groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':core')
}

configurations.named('runtimeClasspath') {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0'
    )
}
~~~

This example assumes settings.gradle already includes('core', 'app') and an appropriate JDK/toolchain exists; the snippets above are **fragments**, not a complete standalone runnable project like the lab in Section 5.

**Understand accurately:**

- :core compiles with core's compileClasspath and can select Commons Lang **3.14.0**.
- :app runtimeClasspath includes relevant transitive dependencies provided by :core.
- Force on :app runtimeClasspath can force Commons Lang **3.12.0 in app's runtime graph**.
- It **does not modify** core's dependency declaration and does not force core:compileClasspath.
- A library compiled against a method only present in 3.14.0 can fail when running on 3.12.0.

Similarly, :app's force does not affect module :tool's graph just because both modules live in the same repository. To apply a policy across multiple projects, configure it in each project or apply a shared convention plugin.

## 7. Changing Resolution Versions Does Not Equal Long-Term Version Management

### 7.1. Version Catalog

A version catalog (libs.versions.toml) centralizes **requested** coordinates/versions in build scripts. It **does not automatically** ensure the final selected version of a module always matches an alias in the catalog, because transitive requests/constraints still participate in resolution.

### 7.2. Dependency Constraints and Platforms

Constraints express version requirements in the graph. A Java library can publish constraints via **Gradle Module Metadata** to its consumers. A platform can group compatible constraints across multiple modules.

An **enforcedPlatform** is stronger than a regular platform and can affect consumers; if a library publishes an enforcedPlatform, evaluate very carefully because forced versions can propagate down the dependency graph. Do not replace a local force with enforcedPlatform just to “force across projects” without understanding metadata.

### 7.3. Dependency Locking

Locking records resolved versions for managed configurations, keeping graphs reproducible between developer machines and CI. Forcing one module cannot replace locking the whole dependency graph. When changing dependency requirements or forced versions, update lock state through a reviewed process.

### 7.4. Dependency Verification

Verification validates artifacts and metadata against checksum/signature policies. Forcing a version does not prove the artifact is safe or from the right publisher. For supply-chain security, use repository policies, dependency verification, and version upgrade procedures.

### 7.5. Version Ranges, Dynamic, and Changing Modules

Requests such as 1.+ or latest.release can alter selected versions over time/repositories. Changing modules can retain the same version while changing artifacts/metadata. Forcing one version in one graph does not make every other request immutable.

If reproducibility is the goal, manage **the entire graph** with declarations/constraints/locking/verification rather than just forcing one library.

## 8. Rules for Choosing Tools by Goal

| Need | Preferred Solution |
|---|---|
| A module is missing from the graph | Add the dependency to the right configuration |
| Two versions compete and you don't know which is right | dependencies + dependencyInsight |
| Need to fail immediately when a conflict appears | failOnVersionConflict() |
| Need to downgrade a transitive module in one runtime graph to debug | **configuration-scoped** force(...) |
| Version belongs to a public library contract | Appropriate dependency constraints/strictly/platform |
| Want to control all resolved versions in CI | Dependency locking |
| Want to verify artifact checksums | Dependency verification |
| Want to exclude a buggy module/version | Constraints/reject or componentSelection where suitable |
| Want to swap to a different group/name/module | dependencySubstitution / module replacement |
| Want to swap an external module for a source project | Project dependency or composite build/substitution |
| Want compile and runtime to choose the same version | Manage declarations/constraints across **relevant graphs** and check both |
| Want to fix plugin resolution | Check pluginManagement/buildscript classpath; do not edit app runtime force |

**Recommendation:** Force should only be an **explicitly justified decision**, scoped, verified, and paired with a removal plan if used as a workaround.

## 9. Diagnosing with Gradle Tools

### 9.1. Minimal Workflow

1. Identify the failing project and task: compileJava, run, test, or custom task.
2. Find the **resolvable configuration** used by the task.
3. Run dependencies --configuration ... for the right project/configuration.
4. Run dependencyInsight for the suspect module; inspect **requested → selected** and selection reasons.
5. Read any force/eachDependency/strictly/platform/lock applied to that graph.
6. Verify the selected version actually exists in repositories.
7. Test binary compatibility if runtime is lower than compile.
8. Narrow or remove the rule once the root cause is fixed.

### 9.2. Single-Project Commands

~~~bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration compileClasspath
./gradlew -q run
~~~

### 9.3. Multi-Project Commands

~~~bash
./gradlew :core:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew :app:dependencies --configuration testRuntimeClasspath
~~~

Do not take :core:compileClasspath as proof that :app:runtimeClasspath selects the same version. They are two separate graphs that can be governed by different resolution rules.

### 9.4. Distinguishing from Command-Line Flags

- **--refresh-dependencies** asks Gradle to revalidate dependency metadata/artifacts where applicable; it **does not remove** force from build.gradle.
- **--rerun-tasks** forces tasks to execute again, bypassing task up-to-date optimizations; it **does not alter** the version selected by force.
- **--offline** resolves using local cache when possible; if the forced version is not cached, it can fail.
- **clean** deletes build outputs managed by the clean task; it does not modify force rules or automatically change graph versions.

If you want a different version, edit the dependency declarations/constraints/rules accordingly, then verify with dependencyInsight.

## 10. Common Errors and How to Solve Them

### Error 1: Forced on implementation but runtimeClasspath didn't change

**Cause:** implementation is a declarable bucket; do not assume resolutionStrategy on a bucket is automatically inherited by resolvable configurations.

**Fix:** Place the rule directly on runtimeClasspath/compileClasspath or use configureEach when broad scope is genuinely desired.

### Error 2: Forced a module yet Gradle did not download it

**Cause:** Force **does not add dependencies**. Without a request for the module, the rule does not make the module appear.

**Fix:** Add the appropriate implementation/runtimeOnly/testImplementation dependency or let the module enter via the transitive graph.

### Error 3: Forced at root yet subprojects aren't forced

**Cause:** Root and subprojects have separate Configurations containers.

**Fix:** Place the rule on the right project or apply a convention plugin to the subprojects that need that policy.

### Error 4: Compilation succeeds, runtime throws NoSuchMethodError

**Possible cause:** CompileClasspath picked the newer version while runtimeClasspath was forced to an older one, or a transitive binary requires a newer API.

**Fix:** Compare selected versions across compile/runtime, check dependency public API/ABI, run integration tests, and adjust constraints/declarations appropriately. Do not treat resolution success as a compatibility guarantee.

### Error 5: Forced a nonexistent version

**Cause:** Repository lacks the module/version or credentials/network/cache do not provide it.

**Fix:** Check group/name/version, repositories, offline status, and permissions; force cannot synthesize artifacts.

### Error 6: strictly is present yet the final version was still downgraded

**Cause:** ResolutionStrategy.force can override strictly constraints in the graph.

**Fix:** Inspect selection reasons, reduce local overrides, and test compatibility. For published libraries, prefer constraints/strictly to express version intent.

### Error 7: Different modules in the build pick different versions

**Cause:** ResolutionStrategy belongs to **each project + configuration**, not one build-wide graph.

**Fix:** Audit each consumer's graph, apply a convention plugin when needed, or govern centrally via platform/constraints/locking. Never assume one module's force reaches back into another module's build graph.

### Error 8: Overly broad force breaks tests or annotation processors

**Cause:** configurations.configureEach applies the rule to more configurations than expected.

**Fix:** Narrow down to the specific resolvable configurations needing intervention. Inspect dependencyInsight on testRuntimeClasspath/annotationProcessor if signs of trouble appear.

### Error 9: Using force to replace com.old:api with com.new:api

**Cause:** Force selects the **version of a single module identity**; it does not change group/name/module.

**Fix:** Use dependency substitution or module replacement when appropriate.

### Error 10: Library published yet consumers don't see force

**Cause:** Local build ResolutionStrategy is not published as a dependency constraint.

**Fix:** Use constraints/platforms and verify POM/Gradle Module Metadata from an actual consumer.

### Error 11: Overlapping eachDependency and force rules

**Cause:** Multiple resolution rules can process the same requests; outcomes become hard to deduce from text order alone.

**Fix:** Remove redundant rules, document because/rationale, and inspect selected versions in dependencyInsight instead of guessing.

### Error 12: Rule added after configuration was already resolved

**Cause:** Other build logic resolved the configuration prematurely before registering the resolution rule.

**Fix:** Configure rules before resolution occurs; avoid eager resolution during the configuration phase and prefer lazy APIs.

### Error 13: Trying to fix everything with --refresh-dependencies

**Cause:** Confusing metadata caching with version-selecting resolution rules.

**Fix:** Use --refresh-dependencies only when metadata cache revalidation is suspected; if the forced version is wrong, fix force/constraints.

### Error 14: Runtime has two JAR files containing the same class

**Cause:** File dependencies lack module identity for Gradle to perform version-conflict resolution like external modules.

**Fix:** Clean up the classpath, remove duplicate JARs, and convert file dependencies to modules with metadata where feasible. Forcing an external module does not solve all duplicate class problems.

## 11. Checklist When Reviewing a New Rule

1. Identify the **exact project** and **exact configuration** being resolved.
2. Record requested and selected versions **before** making edits.
3. Confirm the module is in the graph; force does not add dependencies.
4. Read the selection reason via dependencyInsight.
5. Inspect direct **and transitive** dependencies alongside constraints/variants.
6. Evaluate binary compatibility if runtime is forced below compile version.
7. Avoid project-wide configuration when only one runtime graph needs intervention.
8. Use constraints/platforms for long-term version intent where suitable.
9. Consider locking/verification for CI/release reproducibility and supply chain.
10. Do not confuse the plugin classpath with the application classpath.
11. Test compile, run, tests, and any actually affected integration paths.
12. Document rationale, old/new versions, owner, and when to remove the workaround.
13. Verify the build from a clean environment rather than relying accidentally on caches.
14. Do not replace conflict diagnosis with an unexplained force rule.

## 12. Self-Check Exercises

**Exercise 1.** A build declares Commons Lang 3.12.0 and 3.14.0, with no other constraints or rules. Which version does Gradle normally select?

**Exercise 2.** Does forcing 3.12.0 on runtimeClasspath automatically make compileClasspath use 3.12.0?

**Exercise 3.** The graph does not request Commons Lang. If only resolutionStrategy.force('org.apache.commons:commons-lang3:3.12.0') is present, is the JAR automatically added to the classpath?

**Exercise 4.** Why can a force on :app runtimeClasspath affect transitive Commons Lang from :core without changing :core:compileClasspath?

**Exercise 5.** If core compiled against a method only present in 3.14.0, while app runtime is forced to 3.12.0, what error can occur?

**Exercise 6.** Root project uses configurations.configureEach. Does this automatically apply the rule to :app and :core?

**Exercise 7.** You want a published library to convey version constraints to consumers. Should you only use local force or publish dependency constraints?

**Exercise 8.** The goal is replacing com.old:api with com.new:api. Should you use force or dependencySubstitution?

**Exercise 9.** To make Gradle fail on conflicts instead of automatically selecting a version, which rule do you use?

**Exercise 10.** How do you inspect why a selected version says Forced?

**Exercise 11.** Why doesn't --rerun-tasks remove force from dependency resolution?

**Exercise 12.** You want CI builds to use identical resolved versions and verify artifact checksums. Which two mechanisms help more than forcing individual modules?

**Exercise 13.** Does strictly('3.14.0') guarantee a configuration's force('...:3.12.0') cannot override it?

**Exercise 14.** Why should you avoid forcing across every configuration when only testing production runtime?

**Exercise 15.** An unpublished module version 99.99.99 is forced via force. Does deleting the Gradle cache conjure that version?

### Suggested Answers

1. With the simple graph above, **3.14.0**.
2. **No**; each configuration has its own resolution strategy.
3. **No**; force does not add new requests.
4. :app resolves the consumer's graph containing transitive dependencies; :core compile is an independent graph.
5. Potentially **NoSuchMethodError** or a similar ABI error.
6. **No**; only root's configurations are configured.
7. **Dependency constraints/strictly/platform** fit the need to publish version intent.
8. **dependencySubstitution** or module replacement.
9. **failOnVersionConflict()**.
10. **dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath** in the right project.
11. --rerun-tasks affects task execution; it does not remove resolution rules.
12. **Dependency locking and dependency verification**.
13. **No**; force on the consuming configuration can override strictly.
14. A broad rule can break unrelated test/processor/tool classpaths.
15. **No**; you must select a version that is actually published and resolvable.

## Official Documentation

- [Gradle User Manual — Using Resolution Rules](https://docs.gradle.org/current/userguide/resolution_rules.html): forcing, dependency rules, substitution, and conflict checks.
- [Gradle DSL — ResolutionStrategy](https://docs.gradle.org/current/dsl/org.gradle.api.artifacts.ResolutionStrategy.html): force, forcedModules, eachDependency, failOnVersionConflict, preferProjectModules.
- [Gradle User Manual — Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): strictly/prefer, precedence, and resolution strategy overrides.
- [Gradle User Manual — Rich Versions](https://docs.gradle.org/current/userguide/rich_versions.html): strictly, prefer, reject, and version requirements.
- [Gradle User Manual — Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution.html): graph resolution, artifact resolution, and variants.
- [Gradle User Manual — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): dependencies, dependencyInsight, selection reasons.
- [Gradle User Manual — Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): configuration scopes and roles.
- [Gradle User Manual — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): resolved versions and lock state.
- [Gradle User Manual — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums/signatures and provenance.

**Remember:** **ResolutionStrategy belongs to a single configuration**; force compels a module's version within the **resolved graph**, without adding modules or spreading automatically across the whole build. Pick the right **project + configuration**, inspect **requested/selected/Forced** via dependencyInsight, and prefer constraints, platforms, locking, and verification for long-term dependency management.