# Reading Semantic Versioning Conventions and Limits of Compatibility Guarantees

In Java projects, versions appear in many places: libraries, Gradle plugins, Maven plugins, applications, published artifacts, and even APIs consumed by other modules. Some versions are merely labels distinguishing builds; others express a commitment regarding upgrade compatibility.

Semantic Versioning (SemVer) is a widely used convention for expressing that commitment via three components: `MAJOR.MINOR.PATCH`. When properly understood, users can estimate upgrade risk and developers follow clearer principles when releasing. However, SemVer only holds meaning within the scope of the public API and compatibility policy that a project genuinely commits to. A properly formatted version string does not by itself prove that two releases are compatible.

## 1. What Is Semantic Versioning?

Semantic Versioning 2.0.0 (commonly abbreviated SemVer) is a versioning convention for software. A stable version has the form:

```text
MAJOR.MINOR.PATCH
```

For example:

```text
2.4.7
```

Where:

- **MAJOR** (`2`): incremented for changes incompatible with the committed public API.
- **MINOR** (`4`): incremented when adding functionality backward-compatibly with the existing public API.
- **PATCH** (`7`): incremented for backward-compatible bug fixes that do not alter the API contract in a way that breaks users.

For a Java library, this can be pictured as:

| Change | Example | Version Component Usually Incremented |
|---|---|---|
| Bug fix without breaking the API contract | Fix an incorrect calculation while keeping signatures and documented behavior intact. | PATCH |
| Backward-compatible API or feature addition | Add a new overload or add a new public class without breaking existing usage. | MINOR |
| Incompatible change | Remove a public method, change parameter types, or alter a contract such that existing client code stops working properly. | MAJOR |

SemVer is not merely a notation of three numbers. It is a promise about how software will evolve across releases. That promise is only trustworthy when the project clearly defines its public API, compatibility scope, and how changes are verified.

## 2. Public API Is the Basis of the Compatibility Promise

SemVer relies on the concept of a *public API*: the interfaces users are expected to rely on and the project commits to maintaining under its policy.

In a Java library, the public API typically includes:

- Published packages, classes, interfaces, enums, and annotations intended for user consumption.
- Public constructors, methods, fields, and generic types.
- Documented behavioral contracts, such as return values, exceptions, processing order, and null handling rules.
- Configuration files, extension points, annotations, or SPIs that the library claims to support.
- For a Gradle plugin, plugin IDs, DSL extensions, tasks, and properties published as the configuration interface.

Not every class with the `public` modifier in source code automatically belongs to the supported public API. Some projects contain internal packages, implementation classes, or APIs marked incubating/experimental. Projects should publish this boundary through documentation, annotations, module exports, package conventions, or clear support policies.

Conversely, a contract can exist outside Java signatures. For instance, users might depend on element ordering in outputs, configuration file formats, Gradle task names, or how a plugin generates artifacts. If a project has documented and supported those behaviors, changing them can still be a breaking change even if the compiler compiles without error.

### 2.1. Public API Example

Suppose a library provides:

```java
package com.example.billing;

public class InvoiceCalculator {
    public long total(long unitPrice, int quantity) {
        return unitPrice * quantity;
    }
}
```

Users can call:

```java
InvoiceCalculator calculator = new InvoiceCalculator();
long amount = calculator.total(1200L, 3);
```

If the library releases a new version removing the `total(long, int)` method, client code calling that method will no longer compile. This is an incompatible change in the source API and normally requires bumping MAJOR under SemVer if the method belongs to the committed public API.

If the library adds an overload:

```java
public long total(long unitPrice, int quantity, long discount) {
    return unitPrice * quantity - discount;
}
```

while keeping the old method and its contract intact, this change is typically a backward-compatible addition appropriate for MINOR.

## 3. How to Read MAJOR, MINOR, and PATCH

### 3.1. PATCH: Backward-Compatible Bug Fixes

For example:

```text
2.4.6 -> 2.4.7
```

A patch release typically fixes defects without requiring users to change how they call the public API. For instance, the library fixes a rounding error in an edge case while keeping method signatures and documented input/output contracts intact.

Patch does not mean a small diff in lines of code. A bug fix might modify many internal files, update a dependency, or optimize an algorithm. What matters is that the release remains compatible with what was committed.

One caveat to keep in mind: if users depended on erroneous behavior caused by a bug, fixing the bug can alter their program's results. SemVer generally considers undocumented behavior or identified bugs outside the public API. However, if that behavior was documented, supported, or relied upon by many users as a de facto contract, fixing it can have wide impact. Versioning policy cannot substitute for impact analysis.

### 3.2. MINOR: Backward-Compatible Feature Additions

For example:

```text
2.4.7 -> 2.5.0
```

When incrementing MINOR, PATCH is reset to `0`. A minor release can add new APIs, features, or capabilities while preserving existing usage.

For example:

- Adding a new method without removing or altering old methods.
- Adding a new interface implementation in a way existing users can still use.
- Adding an optional configuration with defaults preserving previous behavior.
- Adding a new task to a Gradle plugin without altering published tasks or extensions.

However, adding APIs can still cause source compatibility conflicts in certain Java scenarios. For example, adding an overload can render a previously compiling call ambiguous or cause it to dispatch to a different overload. Therefore, "only adding APIs" does not automatically guarantee every change is safe; verify interactions with client code.

### 3.3. MAJOR: Incompatible Changes

For example:

```text
2.5.0 -> 3.0.0
```

When incrementing MAJOR, MINOR and PATCH are reset to `0`. This signals to users that the new release may require adjustments to code, configuration, or integration workflows.

Examples of breaking changes:

- Removing or renaming a public class, method, constructor, or field.
- Changing parameter types or return types so clients fail to compile or dispatch differently.
- Changing a configuration file format without supporting the old configuration.
- Changing documented exception, nullability, or semantic contracts.
- Renaming a plugin ID, extension name, or DSL property that users configure.
- Raising the runtime requirement to a newer Java version, preventing applications on older runtimes from running.

Incrementing MAJOR does not mean the new release is guaranteed to be incompatible with every user. It means the publisher no longer commits to maintaining full compatibility with the previous major's public API. Some users may upgrade without modifying code, yet they still need to read release notes and test thoroughly.

## 4. Zero and Pre-1.0.0 Development

SemVer assigns special meaning to `0.y.z` versions:

```text
0.1.0
0.2.0
0.2.1
```

A `0.y.z` version indicates the software is in initial development. Under SemVer, the public API during this stage is considered unstable; changes can occur frequently and do not necessarily carry the same compatibility commitment as `1.0.0` onward.

This does not mean the development team should break APIs carelessly. If early adopters or integrations already exist, communicating breaking changes, providing migration guides, and writing release notes remain essential. A widely used `0.x` library can still impose heavy upgrade costs even without a formal stability promise.

When releasing `1.0.0`, the project declares that its public API is stable enough to begin SemVer compatibility commitments. This is a policy and maturity decision, not merely changing a `0` to a `1`.

## 5. Pre-Release and Build Metadata

SemVer allows appending additional information after `MAJOR.MINOR.PATCH`.

### 5.1. Pre-Release Versions

Pre-release identifiers are appended after a hyphen:

```text
2.5.0-alpha.1
2.5.0-beta.2
2.5.0-rc.1
```

Common labels:

- `alpha`: early experimental build; may lack features or change heavily.
- `beta`: broader testing build; usually has most planned features.
- `rc` (release candidate): candidate for release, with only final issues left before official release.

Label names are project conventions; SemVer does not require using these exact names. A pre-release has lower precedence than the corresponding stable release:

```text
2.5.0-alpha.1 < 2.5.0-beta.1 < 2.5.0-rc.1 < 2.5.0
```

Pre-releases are useful when letting users test APIs before a stable release. Do not treat `2.5.0-rc.1` as equivalent to `2.5.0`; contents or APIs may still change before the stable build.

### 5.2. Build Metadata

Build metadata is appended after a plus sign:

```text
2.5.0+build.184
2.5.0+sha.a1b2c3
```

Metadata can record build numbers, commits, or pipeline info. Under SemVer, build metadata **does not affect precedence**. Therefore:

```text
2.5.0+build.184
2.5.0+build.185
```

are considered to have equal precedence under SemVer. Do not use metadata as a way to bump a release version when a higher precedence ordering is needed.

### 5.3. Version Comparison Rules

SemVer compares first by MAJOR, then MINOR, then PATCH. If those three parts are equal, pre-release segments are compared across dot-separated identifiers. Numeric identifiers are compared numerically; alphanumeric identifiers follow lexical comparison; numeric identifiers have lower precedence than non-numeric identifiers at the corresponding position. A stable version has higher precedence than a pre-release with the same three numbers.

Example ordering:

```text
1.0.0-alpha
1.0.0-alpha.1
1.0.0-alpha.beta
1.0.0-beta
1.0.0-beta.2
1.0.0-beta.11
1.0.0-rc.1
1.0.0
```

Do not compare versions by splitting strings and sorting lexicographically. For example, `1.10.0` is a greater version than `1.9.0`, even though simple text comparison might place the character `1` in the minor part before `9` unexpectedly.

## 6. SemVer in the Java Ecosystem

SemVer is commonly used for Java libraries, plugins, and development tools. When choosing a dependency, users need to understand what an artifact's version signifies and which rules the build tool uses to resolve versions.

### 6.1. Java Library Versions

A library might publish:

```text
com.example:billing-core:2.4.7
```

Where:

- `com.example` is the publishing group or namespace.
- `billing-core` is the artifact.
- `2.4.7` is the version.

Users declare the dependency in Gradle:

```kotlin
dependencies {
    implementation("com.example:billing-core:2.4.7")
}
```

Or Maven:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>billing-core</artifactId>
  <version>2.4.7</version>
</dependency>
```

If the publisher follows SemVer, users can read the version to estimate the magnitude of change. However, build tools only resolve artifacts according to versions and their resolution rules; they do not automatically verify whether the publisher actually upheld the SemVer promise.

### 6.2. Gradle Plugin Versions

Gradle plugins also carry their own versions, for example:

```kotlin
plugins {
    id("com.example.code-quality") version "2.4.7"
}
```

Plugin versions can follow SemVer, yet beyond Java APIs they also expose a build DSL interface:

- Plugin ID.
- Extension names and configuration structures.
- Task names and public task properties.
- Task types or conventions users may customize.
- Minimum supported Gradle and JDK versions.

For instance, renaming an extension from `quality` to `verification` can break users' build scripts even if no Java class was removed. If the old extension belonged to the public API, this change is typically a breaking change.

### 6.3. SemVer and Maven/Gradle Version Rules

SemVer is a publisher convention. Maven and Gradle have their own version parsing algorithms, constraint syntaxes, and selection rules. Do not assume every version string in a repository is parsed and ordered strictly according to all of SemVer 2.0.0.

Maven supports exact versions and version ranges. Gradle supports version constraints, rich versions, dynamic selectors, and dependency resolution strategies. Each tool's syntax and resolution rules should be read from its documentation.

Example in Gradle:

```kotlin
dependencies {
    implementation("com.example:billing-core:2.4.7")
}
```

This is an explicit version declaration, easier to trace than a dynamic selector such as:

```kotlin
dependencies {
    implementation("com.example:billing-core:2.+")
}
```

`2.+` asks Gradle to find a matching version under Gradle's version resolution rules. It is not a SemVer syntax guaranteeing every `2.x` release is compatible, and its outcome can change when new versions appear in the repository. For builds requiring reproducibility, prefer explicit versions or use dependency constraints, version catalogs, dependency locking, and appropriate verification.

## 7. Compatibility Promises Are Multi-Dimensional

When calling a release backward-compatible, specify along which dimension it is compatible. In the Java ecosystem, at least the following layers exist:

| Compatibility Type | Question to Answer | Examples of Potentially Breaking Changes |
|---|---|---|
| Source compatibility | Does client source code continue to compile? | Removing a method or changing public parameter types. |
| Binary compatibility | Does previously compiled bytecode continue to link and run? | Removing a method referenced by old bytecode, or incompatibly altering class hierarchies. |
| Behavioral compatibility | Does the program retain its documented behavior? | Changing rounding rules, processing order, or thrown exceptions. |
| Configuration compatibility | Are old configuration files and DSLs still accepted? | Renaming configuration keys or Gradle extensions. |
| Runtime compatibility | Does the artifact run on committed Java environments and OSes? | Raising the bytecode target or using APIs exclusive to a newer JDK. |
| Data/protocol compatibility | Can persisted data or exchanged messages still be read? | Changing database schemas or message formats without migration. |

SemVer does not automatically define every compatibility dimension for every product. Projects must publish what is guaranteed. A library might commit to source and binary compatibility without committing to identical performance, execution latency, or undocumented internal behaviors.

### 7.1. Source Compatibility Is Not Binary Compatibility

Source compatibility concerns recompiling client source code. Binary compatibility concerns whether previously compiled bytecode can link against the new library.

A change might compile cleanly when clients rebuild yet cause precompiled bytecode to fail at runtime; conversely, an overload change can make old source code ambiguous even though some precompiled bytecode still links cleanly. Consequently, simply compiling a sample project is insufficient to prove binary compatibility.

### 7.2. Behavioral Compatibility Is Harder to Detect

An API can preserve its signature while changing its behavior. For example:

```java
public BigDecimal calculateFee(BigDecimal amount) {
    // Old version rounded HALF_UP.
    // New version switched to HALF_EVEN.
}
```

The method keeps the exact same name, parameters, and return type, yet produces different results for users. If the rounding rule was documented or part of the product contract, that change may be a behavioral breaking change.

### 7.3. Runtime and JDK Compatibility

A library can keep its API unchanged while raising the runtime requirement from Java 17 to Java 21. Applications running on Java 17 will be unable to load class files with the newer bytecode version. This is a breaking change for users still running Java 17, even though the library's Java API did not change.

Publishers should document:

- Minimum JDK required to build the library.
- Java release/bytecode target of the artifact.
- Tested and supported JDKs/runtimes.
- Minimum Gradle or Maven version if a plugin depends on build tool versions.

Using a newer JDK compiler does not necessarily require a newer runtime if the project compiles with the appropriate release target. Still, that promise must be verified across both dependencies and actual runtimes.

## 8. Limitations of SemVer

SemVer is helpful, but it is not a compatibility proof system. Several important limitations apply.

### 8.1. SemVer Depends on How the Public API Is Defined

If a project does not clearly define which APIs are supported, users struggle to tell which changes are breaking. An internal public class might be called directly by users even though the project never intended to support it. Conversely, a DSL or file format might be a public contract without appearing in Java signatures.

The solution is to document API boundaries, mark internal/experimental APIs, maintain changelogs, and publish deprecation policies.

### 8.2. SemVer Does Not Guarantee Zero Bugs

Version `2.4.7` does not prove every bug was fixed or that no regressions exist. It only indicates the kind of change the publisher claims under convention. Users still need to test and track issues.

### 8.3. SemVer Does Not Guarantee All Dependencies Are Compatible

A library may adhere to SemVer yet upgrade a transitive dependency to a version with different behavior or a newer JDK requirement. Users need to inspect the dependency graph and verify runtimes. The direct artifact's version does not tell the whole story about everything pulled in transitively.

### 8.4. SemVer Does Not Guarantee Unchanged Performance or Resource Usage

A minor release can add features that increase memory usage, startup time, or thread count. If performance is outside the published contract, such a change might not be considered breaking under SemVer yet still cause operational impact.

### 8.5. SemVer Does Not Guarantee Automatic Data or Protocol Migration

An application can keep the same API while changing database schemas, cache formats, or message protocols. If those formats are persisted or exchanged across versions, a separate migration policy is required. Version numbers do not automatically migrate old data.

### 8.6. SemVer Does Not Guarantee Publisher Compliance

SemVer is a convention chosen by a project. Build tools do not automatically verify that release `2.5.0` has no breaking changes or that `2.4.8` only fixes bugs. If a publisher misclassifies a change, users can still encounter failures when upgrading.

### 8.7. SemVer Does Not Define Support Windows

A version does not specify how long older versions will receive security patches, when support ends, or how much time users have to migrate. Support/lifecycle policies are separate and must be published independently.

## 9. Managing Breaking Changes via Deprecation and Migration

To reduce risk when changing APIs, a project can follow a deprecation cycle:

1. Mark the old API as deprecated and provide a replacement API.
2. Document the target removal version and migration path.
3. Retain the old API for a duration or number of major releases consistent with policy.
4. Release the breaking change in a new major version.
5. Provide a migration guide, before/after examples, and notes on behavioral changes.

Java example:

```java
public class InvoiceClient {
    /**
     * @deprecated Use {@link #submit(Invoice, RequestOptions)} instead.
     */
    @Deprecated(since = "2.5.0", forRemoval = true)
    public Receipt submit(Invoice invoice) {
        return submit(invoice, RequestOptions.defaults());
    }

    public Receipt submit(Invoice invoice, RequestOptions options) {
        // New implementation.
        return new Receipt();
    }
}
```

The `@Deprecated` annotation lets IDEs and compilers emit warnings for users. The `since` and `forRemoval` attributes provide additional context. They do not remove the API or determine the MAJOR version on their own; publishers still need to follow their compatibility policy.

A migration guide should explain:

- Which APIs or configurations changed.
- Why the changes were made.
- How to migrate old code to new code.
- Any behavioral changes or runtime requirements to watch for.
- How to test after upgrading.

## 10. Checking Compatibility Before Release

For a SemVer promise to have substance, integrate compatibility checks into the release workflow.

### 10.1. Checking API and Binary Compatibility

For Java libraries, API/binary compatibility analysis tools can compare the public API between the current artifact and the new artifact. Such tools can detect changes like removed methods, altered modifiers, hierarchy changes, or signature changes.

These checks do not replace behavioral review. They primarily catch structural changes observable in APIs and bytecode.

### 10.2. Running Tests Against Old and New Versions

A useful strategy is maintaining a compatibility test suite run against:

- The old artifact to confirm the tests reflect the published contract.
- The new artifact to catch regressions.
- Supported JDKs/runtimes.
- Key framework or dependency versions with which the library claims compatibility.

For build plugins, maintain fixture projects applying the plugin via real DSL and executing tasks across supported Gradle versions.

### 10.3. Checking Dependencies and Runtime

Before releasing, inspect the dependency tree, version constraints, dependency locking, and Java release target. Even a patch release can cause issues if it pulls in an incompatible new dependency or raises runtime requirements.

### 10.4. Reviewing the Changelog and Version Bump

Every change should be classified:

| Question | If the Answer Is Yes |
|---|---|
| Does it break the public API or committed contract? | Consider MAJOR. |
| Does it add backward-compatible functionality? | Consider MINOR. |
| Does it only fix bugs backward-compatibly? | Consider PATCH. |
| Does it change minimum runtime/JDK or build tool requirements? | Evaluate whether this is a breaking change for current users. |
| Does it change data or configuration formats? | Determine backward readability of old data and migration requirements. |

Do not automatically choose PATCH just because a change is labeled a "bug fix." If fixing a bug alters behavior users relied upon as a contract, assess the degree of breakage and communicate clearly.

## 11. Reading Version Constraints Carefully

Dependency consumers must distinguish released versions from the version ranges accepted by a build.

A specific version:

```kotlin
implementation("com.example:billing-core:2.4.7")
```

helps the build select the exact declared version (subject to repositories, metadata, and dependency resolution). A range or dynamic selector allows the tool to select from a set of versions. That does not mean every version in the set is SemVer-compatible.

In Gradle, you can declare version constraints to describe bounds or desired versions:

```kotlin
dependencies {
    implementation("com.example:billing-core") {
        version {
            strictly("[2.4, 3.0[")
        }
    }
}
```

This example illustrates a version range in Gradle syntax; exact version comparisons follow Gradle's version ordering mechanism and resolved metadata. Do not treat it as a SemVer verifier. For environments needing reproducibility, combine version constraints with dependency locking or version catalogs per project policy.

In Maven, version ranges can also constrain the set of accepted versions. However, ranges only select versions according to metadata and Maven rules; they do not inspect public APIs or run compatibility tests. For applications needing stable outcomes, exact versions are usually easier to trace than wide ranges.

## 12. Example: Building a Version Policy for a Java Library

Suppose a team publishes the `billing-core` library and announces support for Java 17 and above. The policy could be written as:

| Element | Commitment |
|---|---|
| Versioning | Follows SemVer 2.0.0 starting from `1.0.0`. |
| Public API | Package `com.example.billing` and documented extension points. |
| PATCH | Backward-compatible bug fixes without intentionally altering public contracts. |
| MINOR | Backward-compatible feature additions; existing APIs continue to work. |
| MAJOR | May remove/change APIs or alter compatibility contracts. |
| Java runtime | Artifact compiled for release 17; tested on JDK 17 and newer supported LTS JDKs. |
| Deprecation | Announces APIs slated for removal and provides migration guides beforehand where possible. |
| Support window | Defines bug-fix and security patch durations separately per major line. |

These commitments help users understand what version numbers mean. If the team does not intend to maintain binary compatibility or guarantee data formats, state that explicitly so users do not over-infer guarantees from SemVer.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Bumping MINOR means zero changes can affect old code. | MINOR commits to backward compatibility for the defined public API; bugs or source-level interactions may still require testing. |
| PATCH may only touch a few lines of code. | PATCH is classified by compatibility impact, not diff size. |
| Any `public` class must be preserved forever. | Projects define their supported public API; internal or experimental classes may follow different policies if clearly stated. |
| `0.x` means no changelog is needed. | The API is not yet stable, yet users still need to know changes and migration steps. |
| `2.+` means every 2.x version is guaranteed compatible. | Dynamic selectors only choose versions per tool rules; they do not verify SemVer commitments. |
| Same MAJOR means every runtime is compatible. | You must check source, binary, behavioral, JDK, configuration, and dependency compatibility. |
| Build metadata makes a version newer. | Build metadata does not affect SemVer precedence. |
| Stable version means bug-free. | Stable only indicates release status; it is not an absolute quality guarantee. |

## 14. Principles for Applying SemVer in Java Projects

- Define and document the public API before committing to versioning guarantees.
- Classify changes by their impact on source, binary, behavior, configuration, and runtime.
- Use PATCH for backward-compatible bug fixes, MINOR for backward-compatible features, and MAJOR for breaking changes.
- Clearly publish policies for `0.x` versions, pre-releases, and experimental APIs.
- Use deprecation and migration guides to prepare users for breaking changes.
- Verify API/binary compatibility, behavioral tests, and runtimes before releasing.
- Inspect transitive dependencies, Java release targets, and build tool requirements.
- Do not rely on version ranges or dynamic selectors as proof of compatibility.
- Publish support windows, security policies, and maintenance durations separately from SemVer.
- Write release notes describing observable changes, even when the version bump is only PATCH.

SemVer helps publishers communicate what kinds of changes users can expect when upgrading. MAJOR signals possible breaking changes, MINOR signals backward-compatible additions, and PATCH signals backward-compatible bug fixes. Yet that promise is only clear when a project defines its public API, compatibility dimensions, supported runtimes, and verification process. In Java builds, a version number is a signal for making decisions; dependency resolution, compatibility tests, changelogs, and support policies provide the evidence needed to upgrade safely.
