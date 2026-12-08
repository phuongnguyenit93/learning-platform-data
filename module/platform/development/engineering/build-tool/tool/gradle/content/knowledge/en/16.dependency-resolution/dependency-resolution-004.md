# Dependency Constraints and Rich Versions: strictly, prefer, reject in Gradle

## 1. The Problem: Who Decides the Final Dependency Version?

A Java application may directly use `org.apache.commons:commons-lang3`, yet another library in the dependency tree may also request the same module at a different version. Gradle must produce a **consistent dependency graph** for each classpath, selecting the appropriate component/version and variant before compilation or execution tasks receive JAR files.

Suppose you have these requirements:

~~~text
Application
  |
  +-- Module A -> library-x:1.2
  |
  +-- Module B -> library-x:1.8
  |
  +-- Organization rule: library-x must not use version 1.5
~~~

The question to answer is not merely “which version is highest?” but also:

- Which modules are actually present in the graph?
- Is the version declared by a dependency a minimum level or an unchangeable requirement?
- Is there any constraint expressing a **mandatory version**, a **preferred version**, or a **forbidden version**?
- Do platforms/BOMs, component metadata, variant attributes, or dependency locks affect the result?
- If the requirements are incompatible, should Gradle fail, or should it automatically pick another version?

**Dependency constraints** allow you to describe requirements on a module **without necessarily adding that module as a direct dependency**. **Rich versions** express semantics finer-grained than a single version string, through operations such as `require`, `strictly`, `prefer`, and `reject`.

Lesson goal: understand the meaning of each constraint level, write valid Kotlin DSL/Groovy DSL, read resolution reports, resolve conflicts, apply constraints selectively, and avoid confusing constraints with force, dependency locking, or verification.

## 2. Foundational Concepts Before Writing Constraints

| Term | Meaning | Example |
| --- | --- | --- |
| **Dependency declaration** | Requests a module to participate in the graph | `implementation("g:a:1.0")` |
| **Dependency constraint** | Constrains a module's version/metadata **if that module appears** in the graph | `constraints { implementation("g:a") { version { strictly("1.5") } } }` |
| **Version constraint** | Version selection condition that may combine require/strictly/prefer/reject | `version { prefer("1.5") }` |
| **Dependency resolution** | Gradle builds the graph, resolves requirements, selects component/version/variant | Resolving `runtimeClasspath` |
| **Transitive dependency** | Dependency brought in by another module | A needs B; B needs C |
| **Conflict resolution** | Reconciles differing version requests for the same module, or fails if incompatible | A requires 1.2, B requires 1.8 |
| **Dependency insight** | Reports why a dependency/version was selected | `dependencyInsight` |
| **Dependency locking** | Records selected versions to reproduce the graph on subsequent builds | `gradle.lockfile` |
| **Dependency verification** | Verifies checksums/signatures of accepted artifacts/metadata | `verification-metadata.xml` |

A dependency declaration can use a simple version:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.12.0")
}
~~~

With ordinary versions written as `group:module:version`, Gradle treats this as a **version requirement**, not by default a hard lock preventing upgrades. If a stronger request exists or conflict resolution occurs, the selected version may differ from `3.12.0`.

**Do not treat a version declaration as proof that runtime actually uses that exact version.** Inspect the resolved graph via `dependencies` or `dependencyInsight`.

## 3. Dependency Constraints: Constraining Without Adding a Library by Itself

A constraint says “if this module is in the graph, apply this version rule,” rather than “add this module to the graph.”

Kotlin DSL example:

~~~kotlin
dependencies {
    constraints {
        implementation("org.apache.commons:commons-lang3") {
            version {
                strictly("3.17.0")
            }
            because("Example approved version policy")
        }
    }
}
~~~

Here:

1. `constraints { ... }` opens the container for declaring dependency constraints.
2. `implementation(...)` is the configuration name carrying the constraint. It is not a call adding a direct dependency at the outer level.
3. `version { strictly("3.17.0") }` requires using a version satisfying the strict constraint when the module is present.
4. `because(...)` explains the **reason** for human readers and Gradle reports. It is not a security mechanism or version selection algorithm.
5. If the project **has no dependency** bringing `commons-lang3` onto the relevant classpath, this constraint alone does not cause Gradle to download that JAR.

To actually have the dependency, you need a declaration:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.12.0")
}
~~~

Then the constraint above can affect the module's final version during resolution. Do not confuse `constraints { implementation(...) }` with `implementation(...)` directly outside the constraints block.

### 3.1. Why Use Constraints Instead of Editing Every Declaration?

In a multi-project build, dozens of modules might request the same library along different transitive paths. A centralized constraint helps:

- set minimum/strict versions or block known buggy versions;
- document policy via `because`;
- separate the intent “needs the library” from “when the library is present, which versions are acceptable”;
- avoid creating a new dependency in modules that do not need it;
- organize version information inside an appropriate platform or convention plugin.

However, a constraint's scope depends on the **configuration/source set/project** containing it and configuration inheritance relationships. A constraint in `testImplementation` does not automatically govern every classpath across the whole build. Apply constraints to the exact configurations that actually resolve the module.

## 4. The Four Core Version Operations

Gradle supports the following semantics in rich versions:

| API | Practical Meaning | Relative Strength |
| --- | --- | --- |
| `require("1.5")` | Requires a version satisfying the condition; for an ordinary static version, a higher version can still be chosen by conflict resolution | Mandatory requirement, but upgradeable by valid requests |
| `strictly("1.5")` | Accepts only versions satisfying the **strict** constraint; for fixed `1.5`, other versions are excluded unless overridden by special mechanisms | Strong; can cause resolution to fail on conflict |
| `prefer("1.5")` | Expresses a **preference** when no stronger requirement decides the outcome | Soft; can be overridden by stronger requirements |
| `reject("1.4")` | Excludes the version (or selector) from selectable candidates | Excludes candidates; does not pick an alternative by itself |

There is also `rejectAll()`, which rejects every version in the corresponding context; do not use it casually because it typically makes resolution impossible unless other logic handles it.

Read this rule of thumb:

- **require**: “I need at least this version / range satisfying this condition.”
- **strictly**: “I will not accept anything outside this version or range.”
- **prefer**: “I would like to use this version if the remaining constraints allow it and no stronger request exists.”
- **reject**: “I do not accept this candidate, even if it appears to be a newer version.”

With version ranges or dynamic selectors, read the **selector syntax** rather than assuming all four APIs always take a simple version number. For example, `strictly("[1.5,2.0)")` is a strict range constraint, not equivalent to pinning exact 1.5.

### 4.1. “Stronger” Is Not the Only Simple Version Selection Rule

Gradle also considers other dependency requests, metadata, variant attributes, capabilities, carried constraints, platforms, and resolution policies. The heuristic “if `strictly` is present it always beats every mechanism” is **oversimplified and can be wrong**, especially when a build uses `force` or unusually configured component selection rules.

Safe rule: treat a strict constraint as a **validity condition on the selected version**; if no version satisfies all compatible conditions, resolution should fail. Read the actual result with `dependencyInsight` rather than relying on line order in the DSL.

## 5. Runnable Example: Declared Version 3.12.0, Selected 3.17.0 via strictly

This demo uses Gradle Kotlin DSL + Java 17+ and the real dependency `org.apache.commons:commons-lang3`. The result illustrates how a constraint can adjust a lower requested version.

### 5.1. Project Structure

~~~text
rich-versions-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/main/java/demo/Main.java
~~~

You need a JDK 17+-compatible Gradle Wrapper and access to Maven Central or an approved mirror. Wrapper files are normally generated by Gradle or copied from a template project; the diagram above does not mean creating an empty `gradlew` file yourself.

**`settings.gradle.kts`:**

~~~kotlin
rootProject.name = "rich-versions-demo"
~~~

**`build.gradle.kts`:**

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.12.0")

    constraints {
        implementation("org.apache.commons:commons-lang3") {
            version {
                strictly("3.17.0")
            }
            because("Illustrative strict version constraint example")
        }
    }
}

application {
    mainClass.set("demo.Main")
}
~~~

**`src/main/java/demo/Main.java`:**

~~~java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(StringUtils.capitalize("gradle constraints"));
    }
}
~~~

In this build, `application` provides Java compilation/runtime tasks; `implementation` declares the library being used. The strict constraint specifies 3.17.0, whereas the 3.12.0 declaration is not treated as an immutable pin.

### 5.2. Running the Application

Linux/macOS:

~~~bash
./gradlew -q run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q run
~~~

The stdout line from the **Java program**:

~~~text
Gradle constraints
~~~

Other logs depend on the environment, plugins, Gradle version, and repository. If the dependency cannot be downloaded from Maven Central, a network/repository error will happen before the program runs.

### 5.3. Checking the Actual Version with dependencyInsight

~~~bash
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency commons-lang3 \
  --console=plain
~~~

On PowerShell, use one line:

~~~powershell
.\gradlew.bat dependencyInsight --configuration runtimeClasspath --dependency commons-lang3 --console=plain
~~~

When resolution succeeds, the report should show **module `commons-lang3` selected at version `3.17.0`**, while the original direct request referenced 3.12.0. Report formatting, the `3.12.0 -> 3.17.0` arrow, and selection reasons vary across Gradle versions; do not treat a specific log string as invariant output.

**Key point:** printing `Gradle constraints` only proves the Java code ran; it **does not prove version 3.17.0 by eye**. To verify the resolved version, use `dependencyInsight` or graph reports on the exact configuration.

## 6. strictly: When to Use It and What Happens on Conflict?

`strictly("3.17.0")` expresses a strict constraint on a specific version. It is useful when:

- an organization requires a tested and approved version and forbids automatic upgrades;
- another release is binary/API incompatible and needs to fail fast;
- there are compliance requirements or severe risks in unapproved versions;
- a multi-step migration is underway and you want to keep a dependency within a safe boundary.

Example of a rich version directly on a dependency:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3") {
        version {
            strictly("3.17.0")
        }
        because("The application has been tested with this release")
    }
}
~~~

This is a **replacement snippet** for the dependency declaration in Section 5, not something to add twice just for study. When this module participates in the graph, Gradle has a strict constraint on the selected version.

### 6.1. Two Incompatible Strict Requirements

Suppose the same graph has two requests:

~~~text
A: strictly("3.14.0")
B: strictly("3.17.0")
~~~

No single fixed version satisfies **both**. In ordinary configuration, dependency resolution will **fail** rather than silently picking the newer release. This is a benefit: the build clearly states that the parties' intents are incompatible.

If you see an error like “Cannot find a version ... that satisfies the version constraints”, you should:

1. identify the module and configuration being resolved;
2. find the source of each constraint/dependency (direct, transitive, platform, plugin);
3. decide which version/range is actually permitted;
4. upgrade or change the conflicting dependency;
5. re-run reports for the right classpath.

**Do not fix this by disabling all constraints** or using `force` to hide an uninvestigated conflict. Force and resolution rules can change version selection, but they usually obscure metadata/constraint intent.

### 6.2. strictly Can Accept a Range

~~~kotlin
dependencies {
    constraints {
        implementation("org.apache.commons:commons-lang3") {
            version {
                strictly("[3.14.0,4.0)")
                prefer("3.17.0")
            }
            because("Only accept the evaluated 3.x family")
        }
    }
}
~~~

`[3.14.0,4.0)` means accepting 3.14.0 and above while **excluding 4.0**; `prefer("3.17.0")` sets a preference within the valid range. Here the constraint **does not** allow only 3.17.0. If another version satisfies the range due to stronger requests or resolution, the result need not be 3.17.0.

Version ranges can cause build results to drift when new releases appear in repositories; consider dependency locking when reproducibility is needed, and always review changes.

## 7. prefer: Expressing a Wish, Not a Command

`prefer` is useful when you want to recommend a version while letting resolution pick another release if mandatory requirements disallow it or if a stronger version is introduced into the graph.

Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.12.0")

    constraints {
        implementation("org.apache.commons:commons-lang3") {
            version {
                prefer("3.17.0")
            }
            because("Prefer the release recently used by the team")
        }
    }
}
~~~

Here the constraint only expresses a **preference** for 3.17.0. The outcome depends on other dependencies/constraints: if a stronger version request exists, Gradle may not select 3.17.0.

Common scenario:

~~~text
Dependency path A -> prefer 1.5
Dependency path B -> require 1.8
                  -> final version is not necessarily 1.5
~~~

Do not write `prefer("1.5")` when policy actually requires **forbidding** other versions. `prefer` is not a hard pin and does not replace security testing or dependency locking.

### 7.1. Distinguishing “Suggested Default” from “Minimum Required”

- If you just want a convenient default while letting others use compatible versions: `prefer`.
- If a minimum level or range must be met: `require` or an appropriate rule.
- If it must stay within a fixed range: `strictly` with a range.
- If you only need to block specific versions: `reject`.
- If you want to **lock the entire graph reproducibly**, constraints do not replace dependency locking.

A proper check does not stop at reading the DSL—it runs `dependencyInsight` as transitive dependencies are added or removed to confirm real intent.

## 8. reject: Rejecting Versions Known to Be Unsuitable

`reject` **excludes the specified version selectors from the candidate set**. These may be versions with compatibility bugs, unapproved releases, or verified security vulnerabilities.

Example:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.12.0")

    constraints {
        implementation("org.apache.commons:commons-lang3") {
            version {
                require("[3.12.0,4.0)")
                reject("3.14.0", "3.15.0")
            }
            because("Exclude unapproved releases per demo policy")
        }
    }
}
~~~

This is a **Kotlin DSL snippet**; the list of rejected versions is purely illustrative and **not a security advisory** claiming 3.14.0/3.15.0 actually have vulnerabilities. To reject versions for a CVE, consult official advisories and exact affected/fixed ranges.

Rules:

1. `require("[3.12.0,4.0)")` allows a range in Maven syntax; it does not immutably pin the highest version.
2. `reject("3.14.0", "3.15.0")` removes those two versions from valid candidates.
3. Gradle can choose another version **if** a candidate remains that satisfies all graph conditions.
4. If all suitable candidates are rejected or constraints are incompatible, resolution can **fail**.
5. `reject` does not by itself guarantee the selected version patches every CVE: pair it with security advisory checks, dependency inventory, and verification.

### 8.1. reject Does Not Add a Dependency by Itself

~~~kotlin
dependencies {
    constraints {
        implementation("org.example:widget") {
            version {
                reject("1.2.3")
            }
        }
    }
}
~~~

This is an **illustrative snippet** with a module not claimed to exist. If no dependency requests `org.example:widget`, the constraint does not make Gradle download `widget`. It only takes effect if that module appears on a classpath in which the constraint participates.

### 8.2. Why Can reject Fail the Build Instead of “Automatically Downgrading”?

Example:

~~~text
Requested: strictly 2.0
Rejected:  2.0
Candidate: 1.9
~~~

1.9 cannot be treated as a default solution: it violates `strictly 2.0`. Gradle must resolve conflicting requirements or report an error; the user must fix the constraint or update the corresponding dependency.

Similarly, if a repository only has one version and you reject that exact version, Gradle cannot conjure a nonexistent artifact.

### 8.3. What Is the Role of rejectAll()?

`rejectAll()` indicates rejecting all versions in a constraint; it is not a normal option for version management. Use it only when you understand the resolution model and intend to ensure no version of a module is accepted in that context. For most projects, using `reject` for specific versions/ranges is far clearer.

## 9. require: A Requested Version Is Not a Hard Lock

Although the title highlights `strictly`, `prefer`, and `reject`, you need to understand `require` to read a complete rich version declaration properly.

Example:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3") {
        version {
            require("3.12.0")
        }
    }
}
~~~

With a static version, `require("3.12.0")` expresses a requirement to participate in resolution at that version level; under standard conflict resolution, Gradle can upgrade to a higher requested/accepted version. It is **not equivalent to** `strictly("3.12.0")`.

Comparison:

| Code | What to Expect |
| --- | --- |
| `require("3.12.0")` | Requires a version not lower than that static level per Gradle semantics; can still be upgraded |
| `strictly("3.12.0")` | Accepts only exact 3.12.0 during ordinary resolution |
| `prefer("3.12.0")` | Prefers 3.12.0, allowing stronger requests to decide |
| `reject("3.12.0")` | Does not accept 3.12.0 as the selected version |

With a **version range** or **dynamic selector**, the phrase “not lower than” no longer tells the whole story; selector semantics apply. For example, `require("[3.12.0,4.0)")` specifies a valid interval rather than a single minimum number.

**A common mental trap:** a team writes `implementation("module:1.0")` and assumes they locked 1.0. If you truly need to prevent upgrades, look at `strictly` or dependency locking according to your actual goal; do not rely on a plain version string.

## 10. What Does Combining Rich Versions in One Declaration Mean?

Gradle supports rich version constraints combining a strong bound, a preferred point, and a rejection list. Example:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3") {
        version {
            strictly("[3.12.0,4.0)")
            prefer("3.17.0")
            reject("3.14.0")
        }
        because("Keep compatible range, prefer tested release")
    }
}
~~~

This is an intentional configuration:

- **Hard range:** not below 3.12.0 and below 4.0.
- **Preferred point:** 3.17.0.
- **Exception:** do not use 3.14.0, even though it lies inside the range.
- **Reason:** note for developers and reports.

Still, the result is **not guaranteed** to be 3.17.0 in every graph: requests from other dependencies/platforms can force choosing another version in the range or cause resolution to fail. Use `dependencyInsight`.

### 10.1. Avoid Self-Contradictory Constraints

Example to avoid:

~~~kotlin
version {
    strictly("3.17.0")
    reject("3.17.0")
}
~~~

You simultaneously declare that only 3.17.0 is accepted and that 3.17.0 is rejected. When the module appears in the graph, no version satisfies both conditions. Do not try to “fix” this by adding another `prefer`; decide the policy and which version is actually valid.

### 10.2. Do Not Use Multiple strictly Calls as an OR Condition

When you need to accept a disjoint set of versions or a range, read the rich version syntax and appropriate selectors. Repeating `strictly(...)` multiple times in the same block does not mean Gradle builds an OR expression across values; a later call can overwrite the earlier constraint per API semantics. Design one clear constraint rather than relying on statement order to encode an ambiguous policy.

## 11. Kotlin DSL and Groovy DSL: Same Semantics, Different Syntax

**Kotlin DSL** (`build.gradle.kts` file):

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.12.0")

    constraints {
        implementation("org.apache.commons:commons-lang3") {
            version {
                strictly("3.17.0")
            }
            because("Training: selected approved release")
        }
    }
}
~~~

Corresponding **Groovy DSL** (`build.gradle` file):

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.12.0'

    constraints {
        implementation('org.apache.commons:commons-lang3') {
            version {
                strictly '3.17.0'
            }
            because 'Training: selected approved release'
        }
    }
}
~~~

These two snippets are not two files in the same demo; choose **one** DSL suitable for the project. Both describe one dependency request and one constraint.

Common pitfalls when switching:

- Kotlin uses parentheses for method calls, double quotes, and typed/generic accessors.
- Groovy commonly uses closures, single quotes, and parentheseless syntax.
- `strictly` is not a Kotlin or Groovy keyword; it is a method in Gradle's VersionConstraint DSL.
- `constraints { implementation(...) }` must be inside the `dependencies` block on a valid configuration; it cannot be placed arbitrarily in `repositories` or `plugins`.

### 11.1. A Rich Version Directly on a Dependency

Kotlin:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3") {
        version {
            prefer("3.17.0")
            reject("3.14.0")
        }
    }
}
~~~

Groovy:

~~~groovy
dependencies {
    implementation('org.apache.commons:commons-lang3') {
        version {
            prefer '3.17.0'
            reject '3.14.0'
        }
    }
}
~~~

With this syntax, the dependency is still **declared directly** and the version/conditions sit alongside the declaration. With `constraints`, the rule is decoupled from the dependency request and only takes effect when the module participates in the graph.

## 12. How Do Dependency Constraints Affect Transitive Dependencies?

A major reason to use constraints is managing modules brought in **indirectly**.

Suppose:

~~~text
:app
   |
   +--> implementation("org.example:framework:2.0")
             |
             +--> transitive dependency "org.example:codec:1.0"

:app constraints
   |
   +--> codec strictly("1.3")
~~~

If `codec` actually appears on `:app:runtimeClasspath` and the constraint from `implementation` is inherited by that classpath, Gradle will try to choose a version satisfying the strict 1.3 constraint. If other dependency requests/rules conflict, resolution can fail.

**Condition to remember:** the constraint **does not add** `codec` if the framework does not pull it into the graph. Nor do you need to add `implementation("codec:...")` just to control a transitive dependency's version.

### 12.1. Which Scope Applies?

Common configurations in the Java ecosystem:

| Declaration Configuration | When Appropriate |
| --- | --- |
| `implementation` | Application logic or internal implementation details of a library |
| `api` | Public API of a Java library, affecting consumers' compile API |
| `runtimeOnly` | Dependency/constraint meaningful only at runtime, if the plugin model allows |
| `testImplementation` | Test compilation/runtime scopes per configuration relationships |
| `annotationProcessor` | Annotation processing tools during compilation |
| Custom dependency scope | Dedicated tooling/code generators or custom source sets |

Configurations are wired to resolvable classpaths by plugins via appropriate inheritance relationships, so a constraint can affect compile/runtime/test differently. Do not assume `constraints { testImplementation(...) }` governs the runtime of the shipped artifact.

For example, if a module's public API uses a class from Guava and Guava is declared only as `implementation`, consumers' compile API may fail to see the required type. In that case, look at `api` in the Java Library plugin, **not merely increasing the strength of a version constraint**.

## 13. Multi-Project Builds, Gradle Module Metadata, and Publication

In a multi-project build, you can apply constraints on the consumer project, or define them on a library/platform project so consumers receive appropriate information.

A very important point: **dependency constraints are not just internal script snippets**—they can be represented in component metadata when publishing is properly configured, especially in **Gradle Module Metadata**. Thanks to this, another Gradle consumer can receive the producer's constraints as part of dependency metadata.

However, distinguish:

1. **Project dependency in the same build:** Gradle uses the producer's variant/constraint model via project metadata.
2. **Artifact published with Gradle Module Metadata:** Gradle consumers can receive richer variant/version/constraint information.
3. **Maven POM only:** Maven's dependency scope model cannot fully represent all of Gradle's rich version constraints. Do not assume Maven consumers also receive full `strictly`/`prefer`/`reject` semantics.
4. **Not every constraint on every configuration is published:** it depends on outgoing variants/software components and actual publishing plugin configuration.

If you provide libraries to a multi-tool ecosystem (Gradle, Maven, Bazel...), inspect the metadata actually published and consumer behavior; do not use strict constraints as a “cross-platform contract” if the published format does not carry them completely.

### 13.1. Producer Constraints vs. Consumer's Own Policy

For example, a library project may enforce a version for public API compatibility. Consumers can be affected when resolving API/runtime variants. However, an application's security policy **should be controlled at the application or shared platform/rule level**, without trusting every upstream producer to declare accurate and up-to-date constraints.

Using `strictly` in a published library can also conflict with consumer requirements. Use strict bounds with verified justification, never pin casually just to “prevent version upgrades.”

## 14. Comparing Constraints, Platforms/BOMs, Force, and Locking

These tools all relate to version selection, yet they serve **different purposes**.

| Mechanism | Function | Key Caveat |
| --- | --- | --- |
| Dependency constraint | Places conditions on a module's version when it enters the graph | Does not add the module itself; scope and publication metadata matter |
| Rich version | Expresses require/strictly/prefer/reject on a dependency or constraint | Varying strengths; can conflict |
| `platform(...)` / Maven BOM | Introduces constraints/managed versions from a consumed platform | Commonly used to align a family of libraries |
| `java-platform` | Creates a platform project describing centralized constraints | Useful when managing multiple modules/projects |
| `enforcedPlatform(...)` | Applies platform versions with stronger enforcement | Can affect transitive consumers; do not use by default in published libraries |
| `resolutionStrategy.force(...)` | Forces a version via resolution strategy | Can hide conflicts and reduce debugging transparency |
| Dependency locking | Records selected versions to reproduce the graph across builds | Does not fix vulnerabilities or wrong metadata on its own |
| Dependency verification | Checks artifact integrity/authenticity against trust policy | Does not pick suitable versions on its own |

### 14.1. A Platform Constraint Is Not Like a Direct Dependency

Example of an app using a popular BOM:

~~~kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.3.5"))
}
~~~

This is an **illustrative snippet**, not a recommendation of a latest or security-vetted Spring Boot version. When a BOM is present, it carries version management information for corresponding modules; by itself it does not add every Spring library into the graph. You must add the actual dependencies.

Do not try to replace every BOM with hundreds of individual `strictly(...)` declarations if an ecosystem-provided platform is appropriate. Conversely, if you only need to block a single buggy internal release, a constraint/`reject` can be clearer than building a large platform.

### 14.2. When to Use java-platform?

An organization with multiple Java projects can create a shared platform to manage compatible constraints:

~~~kotlin
plugins {
    id("java-platform")
}

dependencies {
    constraints {
        api("org.apache.commons:commons-lang3:3.17.0")
    }
}
~~~

This is the **`build.gradle.kts` file of a dedicated platform project**, not the demo application's file. The `java-platform` plugin creates platform variants and dedicated configurations for exposing constraints. Consumers can declare `implementation(platform(project(":platform")))` within the same multi-project build; `:platform` must actually exist in settings and the project must be configured properly.

Rich versions can be used inside platform constraints per appropriate APIs and policies. However, do not view a platform as overriding every other constraint: genuine conflicts still need to be resolved.

## 15. Locking and Verification: Complementary, Not a Replacement for Rich Versions

### 15.1. Version Constraints Only Describe What Is Acceptable

A range such as `strictly("[3.12.0,4.0)")` permits many releases. When a repository adds a new release, the conflict graph may select differently over time. That may comply with policy yet still fail to reproduce builds identically.

### 15.2. Dependency Locking Fixes the Resolved Result

Gradle provides dependency locking to store selected versions for managed configurations. Example in `build.gradle.kts`:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Once applied to the appropriate project, you can write locks when resolving a real configuration:

~~~bash
./gradlew dependencies --configuration runtimeClasspath --write-locks
~~~

This typically creates/updates a lockfile per Gradle's mechanism—in modern projects usually `gradle.lockfile`. Commit the lockfile per project policy and review diffs. To upgrade versions in a controlled way, use Gradle's lock-update workflow and re-run tests; do not edit the lockfile blindly.

**Locking does not turn a contradictory graph into a valid one.** If `strictly`, `reject`, and requests have no common candidate, resolution still fails. If a lock pinned a version that is now rejected, you must update the policy/valid version **and** refresh locks properly.

### 15.3. Dependency Verification Checks Integrity

An artifact with the “right” version can still be served from an untrusted repository or tampered with. Gradle dependency verification lets you manage trusted checksums/signatures and metadata. This is a different defense layer from version constraints.

Do not fix a checksum mismatch by immediately turning off verification; inspect the repository, artifact, and metadata source. Likewise, never think `strictly("3.17.0")` proves a JAR file has the right checksum.

## 16. Debugging with Gradle Reports: From Request to Selected Version

The following commands apply to the Section 5 demo with the `application` plugin:

~~~bash
# View dependency graph for compile
./gradlew dependencies --configuration compileClasspath --console=plain

# View dependency graph for runtime
./gradlew dependencies --configuration runtimeClasspath --console=plain

# See why commons-lang3 was selected
./gradlew dependencyInsight --configuration runtimeClasspath --dependency commons-lang3 --console=plain

# Ask for more details, potentially including internal paths/metadata
./gradlew dependencyInsight --configuration runtimeClasspath --dependency commons-lang3 --info --console=plain
~~~

How to read the output:

- Is the configuration name right? If the error is at runtime, use `runtimeClasspath`, not `implementation` directly.
- Does the module actually appear in the graph? Constraints **do not create modules**.
- What was the requested version? What was the selected version?
- Does the report say **by constraint**, **by conflict resolution**, **by ancestor**, **by rule**, or **forced** depending on context?
- Is there a reason from `because(...)` or a platform?
- Was a version rejected or did strict requirements conflict?
- Which graph is actually attached to the failing task?

Gradle reports may display notation like `3.12.0 -> 3.17.0` and constraint markers; exact formatting and verbosity are not immutable across Gradle versions. Use reports to confirm **results and causes**, rather than writing scripts fragilely tied to pretty-printed log formatting.

### 16.1. dependencyInsight Is Not a Vulnerability Scanner

It shows which version Gradle selected and why, but **it does not conclude that the version is secure**. When deciding to reject a release for security reasons, reference official CVEs/advisories, impact on the specific module, and organizational policy.

### 16.2. Use the Right Configuration When Errors Are in Tests or Tooling

If an error only happens during tests, inspect `testRuntimeClasspath` or the relevant test-suite runtime. If an error is on the plugin classpath/buildscript, adding a constraint to the app's `implementation` may have zero effect on plugins. Find the right **resolution graph** and the scope governing that graph's dependencies.

## 17. Common Errors and Fixes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Wrote a constraint but no JAR is downloaded | Constraints do not add modules to the graph | Check that a direct/transitive dependency actually includes the module |
| Selected version differs from `implementation("...:x")` | Ordinary version declaration is not a strict pin | Check `dependencyInsight`, all requests, and constraints |
| `prefer("x")` is not selected | Stronger request/platform/range/conflict exists | Read graph-wide constraints; use `strictly` only if policy truly mandates it |
| `strictly` causes resolution failure | Strict requirements/ranges do not intersect | Locate the conflict source and adjust dependencies/constraints |
| `reject` still shows the old version in logs | Log may show *requested* version or you inspected another configuration | Check **selected version** on the exact configuration and check scope |
| All candidates are rejected | No valid version remains | Broaden/adjust policy with justification or upgrade the dependency supplying candidates |
| `constraints` in `testImplementation` does not affect app runtime | Different scopes | Place constraint in the right scope or a shared platform |
| Entered constraints yet a plugin still resolves the buggy version | Plugin classpath differs from app classpath | Manage plugin/buildscript dependencies in the right place |
| `strictly` and `force` give unpredictable results | A resolution strategy overrides versions | Inventory rules and prefer a transparent constraints model |
| Published library consumers do not receive constraints | Metadata is POM-only or variant does not carry constraints | Check Gradle Module Metadata and publication |
| Lockfile keeps old version after changing constraint | Locks were not updated in a controlled manner | Use the lock-update workflow, then review graph/tests |
| `Could not find g:m:v` | Version does not exist, wrong repository, or network error | Check coordinates/repositories before editing rich versions |
| `No matching variant` | Incompatible attributes/platform/Java version | Debug variant matching; do not blame version selectors for everything |
| Banning a version because “heard it has a CVE” | Advisory and affected range not verified | Check official security sources and document the reason in the constraint |
| Setting `strictly` on everything in a published library | Can propagate conflicts to consumers | Use strict bounds only with evidence; evaluate publication impact |

### 17.1. How to Narrow Scope to Reproduce Issues

1. Identify the exact module by `group:name` and selected version.
2. Locate it in `dependencies`/`dependencyInsight` for the right project + configuration.
3. Distinguish dependency request, constraint, platform, and resolution rule.
4. Set aside unrelated modules instead of changing every dependency at once.
5. Tabulate all requirements: require, strictly, prefer, reject, and the source of each line.
6. Find the intersection of mandatory constraints; check whether candidates exist in repositories.
7. Verify the final version and reason after changing **one** condition.
8. Run compile/test/integration tests and review lockfiles once finished.

## 18. Practical Scenarios

### 18.1. A Transitive Module Has a Verified Buggy Release

If a library pulls `codec` version X into runtime and an official advisory confirms X is affected:

1. Verify the module coordinates and affected releases.
2. Find a patched version available and check compatibility with consumers.
3. Add a `reject` constraint for the affected version/range **or** `strictly` to a verified safe range if a hard policy is needed.
4. Run `dependencyInsight` to confirm the selected version and transitive paths.
5. Run tests, dependency verification, and SBOM/security scans per process.

**Do not claim** rejecting one version solves the whole issue: another dependency might still be affected, or the patch might not yet exist in the repository.

### 18.2. Multi-Module Project Needing Synchronized Libraries

If multiple modules share an ecosystem (e.g., logging, Kotlin, Spring), first check for a suitable BOM/platform. `java-platform` can hold centralized constraints for Gradle consumers; when exporting libraries, verify metadata. Each module still must declare the dependencies it actually uses.

### 18.3. Public Library That Must Leave Consumers Flexible

A library published for many applications should generally not attach `strictly` to every `implementation` dependency because it can trigger conflicts. Prefer justified metadata/constraints, accurate API scopes, and a tested range of compatible versions. Only lock down a strict version when using another version is genuinely unsafe or incompatible.

### 18.4. Application Needing Reproducible Builds

End applications typically need stable graphs across CI and deployment. Use constraints/rich versions to express **valid policy**; use dependency locking to save **concrete outcomes**; use verification to protect **artifact bytes**; and use tests to verify **behavior**. These four layers complement each other.

## 19. Self-Check Exercises

**Exercise A — Concept.** A build has only `constraints { implementation("g:a") { version { strictly("2.0") } } }`, with no dependency leading to `g:a`. Will Gradle download `a`?  
**Answer:** No, a constraint does not add a module by itself.

**Exercise B — Requirement Level.** `implementation("g:a:1.0")` and another path requests 1.5. Is version 1.0 guaranteed to be selected?  
**Answer:** No. A plain version string is not a strict pin; check conflict resolution and relevant constraints.

**Exercise C — Strict Conflict.** The graph has both `strictly("1.5")` and `strictly("1.8")` for the same module. Can Gradle just pick the higher one?  
**Answer:** Under ordinary resolution, no fixed version satisfies both; the contradiction must be resolved or the build fails.

**Exercise D — Prefer.** One consumer has `prefer("1.5")` while another dependency requires 1.8. Is 1.5 guaranteed?  
**Answer:** No. `prefer` is a soft preference and does not override stronger requests.

**Exercise E — Reject.** `reject("1.6")`, yet the repository only has version 1.6 matching all other requirements. Will Gradle magically find 1.5 somewhere?  
**Answer:** No; if no valid candidate exists, resolution fails.

**Exercise F — Range.** Does `strictly("[1.4,2.0)")` permit 2.0?  
**Answer:** No. The closing parenthesis excludes the upper bound.

**Exercise G — Rich Combination.** What does `strictly("[1.4,2.0)")` + `prefer("1.7")` + `reject("1.6")` mean?  
**Answer:** Accept only versions in the range, prefer 1.7, and exclude 1.6; the final outcome still depends on other requests.

**Exercise H — Reason.** Does `because("...")` select a version by itself?  
**Answer:** No. It documents the reason and helps reporting; it does not replace `strictly`/`reject`.

**Exercise I — Scope.** Does a constraint in `testImplementation` automatically block a version when running the production app?  
**Answer:** Not by default; inspect the production graph's scope and place constraints there if needed.

**Exercise J — Tooling.** Which command shows why `commons-lang3` selected 3.17.0 on runtimeClasspath?  
**Answer:** `./gradlew dependencyInsight --configuration runtimeClasspath --dependency commons-lang3`.

**Exercise K — Platform.** Does importing a Maven BOM automatically add every library managed by the BOM?  
**Answer:** No, a BOM provides version management/constraints; actual dependencies must still be declared.

**Exercise L — Locking.** Does `strictly("[1.0,2.0)")` guarantee every day resolves to the exact same version?  
**Answer:** Not necessarily, because multiple releases may be valid; locking and proper repository/metadata management are needed for reproducibility.

**Exercise M — Verification.** Does choosing an approved version prove the downloaded JAR was not tampered with?  
**Answer:** No; dependency verification, checksums/signatures, and repository trust are required.

**Exercise N — Publication.** Is publishing a library with Gradle Module Metadata the same as publishing only a Maven POM with respect to rich versions?  
**Answer:** No. Module Metadata can carry richer constraints/variant information, whereas Maven POM has a more limited model.

**Exercise O — Demo Outcome.** With `strictly("3.17.0")` and declaration `commons-lang3:3.12.0`, run the report. What does the result demonstrate?  
**Answer:** Gradle selects 3.17.0 (if resolution succeeds with no conflicting rules), while Java main prints `Gradle constraints`.

## 20. Checklist Before Applying Rich Versions in a Project

- [ ] Verified that the **module actually participates in the graph**, rather than just adding a constraint?
- [ ] Identified where the module/version is requested from: direct, transitive, platform, plugin, or rule?
- [ ] Chosen the right scope configuration: implementation/api/test/runtime/tooling?
- [ ] Clarified whether the intent is a **strict pin**, **soft preference**, **mandatory range**, or **rejecting specific versions**?
- [ ] Checked for `strictly` constraints conflicting with other constraints?
- [ ] Based `reject` on verified evidence rather than security guesswork?
- [ ] Written `because(...)` explanations so others understand the policy?
- [ ] Verified the **selected version** on the right configuration via `dependencyInsight`?
- [ ] For published libraries, checked Gradle Module Metadata and consumer impact?
- [ ] Considered a BOM/platform when managing an entire family of dependencies?
- [ ] Avoided `force` just to hide poorly understood conflicts?
- [ ] For reproducible builds, enabled dependency locking and reviewed lockfiles?
- [ ] For artifact integrity, set up separate dependency verification and repository trust policies?
- [ ] Run appropriate tests after changing dependency versions?
- [ ] Avoided hardcoding credentials or printing sensitive metadata while debugging?

## 21. Official References

- [Gradle — Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): constraint syntax and dependency constraint semantics.
- [Gradle — Declaring Rich Versions](https://docs.gradle.org/current/userguide/rich_versions.html): `require`, `strictly`, `prefer`, `reject`, and ranges.
- [Gradle — Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution.html): graph resolution, conflict resolution, and selection.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, resolution reasons.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): managing coordinates/versions used in the build; catalogs alone do not apply graph constraints.
- [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html): Maven BOM, `java-platform`, dependency alignment.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): reproducible graphs via lock state.
- [Gradle — Verifying Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html): artifact integrity/trust.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): API/implementation scopes and publication.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): representing variants and constraints for consumers.
- [Gradle Kotlin DSL API](https://docs.gradle.org/current/kotlin-dsl/): method signatures in `VersionConstraint` and `DependencyConstraint`.

**Remember:** a dependency constraint **does not add** a module by itself; it adjusts how versions are selected when the module is present. `strictly` enforces a hard version/range bound, `prefer` offers a soft hint, `reject` excludes candidates, and `require` expresses a requirement that can be reconciled. Verify actual choices with `dependencyInsight`, and use platforms, locking, and verification for their distinct purposes rather than forcing one tool to solve every problem.