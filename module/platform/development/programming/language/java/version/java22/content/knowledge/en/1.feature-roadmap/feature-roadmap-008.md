# Reading JEPs and Versioned API Documentation to Avoid Copying Changed Preview Syntax

Java 22 introduced many features with different statuses: some became final features, some were only at the preview stage, and some resided in incubator modules. In subsequent releases, a feature may be finalized, redesigned, continue in preview, stay in incubator, or be withdrawn. Therefore, when learning a Java 22 feature for use in modern applications, look up documentation by exact JDK version and verify its current status before copying examples.

This lesson explains how to read JEPs, release notes, Java Language Updates, and API Specifications to determine which JDK supports a feature, which compiler flags are needed, and whether older examples remain valid. The current reference point is November 24, 2026; JDK 27 is the latest released Java SE version at this time.

After this lesson, you will be able to:

- Distinguish final, preview, incubator, deprecated, and withdrawn features.
- Trace a feature's history across JEPs and JDK versions.
- Select the right language docs, API docs, and release notes for your deployment version.
- Know when `--enable-preview`, `--add-modules`, or no special flag is needed.
- Verify examples before adding them to source code, build pipelines, or internal documentation.

## 1. Why Must Documentation Be Read by Version?

A feature's name can stay the same across multiple releases while its syntax, API signatures, configuration flags, or release status have changed. An article written for JDK 22 might accurately describe JDK 22's status yet no longer serve as a valid guide for JDK 27.

For example, in JDK 22:

- Unnamed Variables and Patterns was already a final feature, usable without enabling preview.
- Stream Gatherers and the Class-File API were still in preview.
- Scoped Values was in its second preview.
- The Vector API remained an incubator.
- String Templates was in its second preview, yet was later withdrawn from the release plan.

By later JDKs, Stream Gatherers and the Class-File API became final APIs; Scoped Values and Flexible Constructor Bodies also became final. String Templates was not delivered in JDK 23. A snippet labeled merely as a "Java 22 feature" therefore does not give enough information to decide whether it can be used today.

Always separate three questions:

1. **Where was the feature introduced?** Find the JEP and the first version containing that feature.
2. **What status does the feature have in the version you need?** Check follow-up JEPs, release notes, and the preview/incubator lists of that exact JDK.
3. **What are the exact current syntax and API?** Read Java Language Updates, the API Specification, and examples tied to the target version.

## 2. Understanding Feature Statuses Correctly

A JEP (JDK Enhancement Proposal) describes the goals, scope, design, and progress of a change in OpenJDK. JEPs help trace development history, but to confirm whether a feature is actually included in a released JDK, cross-check the release notes and documentation of that build.

| Status | Practical Meaning | How to Use and Verify |
|---|---|---|
| Final / permanent | The feature has become an official part of Java SE or the corresponding JDK. | Use according to the API Specification and language docs of the target version; no preview flag is needed for that feature. |
| Preview | Design and implementation are delivered for experimentation, not yet a permanent feature. It may continue changing or be withdrawn. | Must enable preview at compile time and runtime using the JDK of the exact release containing that preview. Check each release's JEP and preview docs. |
| Incubator | An experimental API, usually delivered in a separate module to gather feedback and continue evolving. | Check the module and incubator docs; usually requires adding the module with `--add-modules`. Do not assume the API is stable. |
| Deprecated | The API or feature still exists but is marked as discouraged for continued use; docs typically state the reason and replacement. | Read `since`, `forRemoval`, and replacement API notes. Deprecated does not automatically mean removed. |
| Withdrawn / removed | The proposal was withdrawn before release, or the feature/API was removed from the JDK. | Do not use code from old preview releases as guidance for current JDKs. Look for the withdrawal notice and supported alternatives. |

### Preview Is Not Incubator

Preview is defined in JEP 12. A preview may be a language, JVM, or API change. It is explicitly enabled, may be adjusted across multiple preview rounds, become final, or be removed. Each preview version is a distinct target; code using an older release's preview is not guaranteed to compile or run on a newer release.

Incubator is described in JEP 11. An incubator API is typically placed in a separate module and may change substantially or be removed in a later version. A familiar example is `jdk.incubator.vector`. Incubator does not equate to a preview language feature and does not use `--enable-preview` in place of adding the module.

### Deprecated Does Not Mean Removed Legacy

When you see an API marked deprecated, open the API page of that exact class or method to read its replacement note. If `forRemoval=true` is present, removal is planned for a future release; otherwise, the API may still exist in the JDK, though it should not be chosen for new code when a suitable replacement exists. Never use a removed API merely because an old tutorial still appears on the Internet.

## 3. Process for Looking Up a Java 22 Feature

### Step 1: Identify Target Versions

Specify the versions used in each environment:

- The JDK used for compilation.
- The JDK running in development and CI environments.
- The JDK running in production.
- The Java version that the library or application must support.

These versions can differ. If Java 22 compatibility is required, declare Java 22 explicitly in your build target. If the project runs on JDK 27, verify the feature's status on JDK 27 rather than relying on JDK 22 documentation.

Check your actual toolchain:

```bash
java --version
javac --version
```

If your IDE, Maven, or Gradle picks a different JDK than the terminal, checking in the terminal alone is insufficient. Verify the toolchain, compiler, and runtime that the build pipeline actually uses.

### Step 2: Open the Original JEP and Read the Feature's History

Look up the JEP by number or feature name at the [OpenJDK JEP Index](https://openjdk.org/jeps/0). Read at least:

- **Summary / Goals:** what problem the feature solves and its scope.
- **Motivation:** why the change was proposed.
- **Description:** syntax, API, rules, and described behavior.
- **Risks and Assumptions:** known limitations or risks.
- **Status / Release:** current status and associated release listed on the JEP.

Then search for subsequent JEPs sharing the same feature name. A feature previewed multiple times usually has a separate JEP for each round; newer JEPs often call out differences from the previous round. Never read only the first JEP and assume the syntax stayed unchanged.

### Step 3: Cross-Check JDK Release Notes

Release notes state which changes are actually present in a release, including new features, previews, incubators, deprecations, and removals. This documentation catches cases where a proposed idea was mentioned earlier but omitted from the final release.

For Java 22, start with the [JDK 22 Release Notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html) or the [JDK 22 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-22.html). When targeting a newer version, open the corresponding release notes and migration guide for that version.

### Step 4: Read Version-Matched Language or API Documentation

Choose documentation by change category:

| What You Are Looking Up | Documentation to Open |
|---|---|
| Syntax, type rules, constructors, patterns, or `switch` | Java Language Updates and Java Language Specification (JLS) for the exact release. |
| Classes, interfaces, methods, parameters, and exceptions | API Specification for the exact release. |
| Preview APIs | The Preview API page and API pages labeled `PREVIEW` for the exact release. |
| Incubator modules | Module Summary and package documentation of the module in the target JDK. |
| Compiler or launcher flags | `javac` and `java` command specifications for the exact JDK. |
| Upgrade changes | Release Notes, Migration Guide, Deprecated API, and Removed Features for the target release. |

Oracle documentation pages use versioned URLs. For example:

- [Java SE 22 API Specification](https://docs.oracle.com/en/java/javase/22/docs/api/index.html)
- [Java SE 22 Preview API](https://docs.oracle.com/en/java/javase/22/docs/api/preview-list.html)
- [Java Language Changes for Java SE 22](https://docs.oracle.com/en/java/javase/22/language/java-language-changes.html)
- [Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/index.html)
- [Java SE 27 Preview API](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html)
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)

Do not overlook the Preview API section in Javadoc. That page lists preview APIs and reminds readers that they may be removed in future implementations. The New API page shows newly added APIs in the release; the Deprecated API page helps spot APIs that are no longer recommended.

### Step 5: Verify Compilation and Runtime Flags

Preview language/API features and incubator modules are enabled differently.

**Example for a JDK 22 preview feature:** use `javac` and `java` from JDK 22:

```bash
javac --enable-preview --release 22 -d out src/Main.java
java --enable-preview -cp out Main
```

`--enable-preview` is required at both compile time and runtime. Under preview rules, the compiler must belong to the exact release containing the preview; the runtime must also be the JDK of that release. You cannot use JDK 27's `--enable-preview` to enable a preview that only existed in JDK 22.

**Example for the JDK 22 Vector API incubator module:**

```bash
javac --add-modules jdk.incubator.vector -d out src/VectorDemo.java
java --add-modules jdk.incubator.vector -cp out VectorDemo
```

`--add-modules` requests the module to be resolved during compilation and execution. For named modules, check the module documentation to declare the corresponding dependency in `module-info.java`. Do not add `--enable-preview` simply because an API is labeled incubator.

If a program uses both a preview feature and an incubator module, pass both sets of flags at the appropriate steps. IDE configuration must be mirrored in Maven/Gradle and CI; enabling flags only in the IDE can cause builds or production runs to fail.

For finalized features, preview does not need to be enabled for that feature. When using `--release`, this option compiles against the language rules and public API surface of the target version; it does not turn an old preview into a final API, nor does it replace selecting the matching JDK when testing a preview.

### Step 6: Compile, Run, and Verify on the Target JDK

After reading the documentation, build a minimal example and test it on the JDK you need to support. Do not rely solely on IDE syntax highlighting or code completion. Confirm that:

- Code compiles with the right compiler and the right flags.
- Code runs with the right runtime and the right flags.
- Method signatures, packages, and modules exist in that version.
- Output and behavior match what the documentation describes.
- No deprecated or removed APIs were accidentally copied from an old tutorial.

When upgrading JDKs, recompile and run tests on the new version. If a feature was previously preview/incubator, review the entire JEP history and API changes before modifying code.

## 4. Examples of Java 22 Feature Lifecycles

The table below shows how the same feature can transition through multiple statuses. These milestones help identify which documentation to open when moving from JDK 22 to a newer JDK.

| Feature | Status in JDK 22 | Subsequent Progression | How to Interpret Today |
|---|---|---|---|
| Unnamed Variables and Patterns | Final — [JEP 456](https://openjdk.org/jeps/456) | Already a final feature in Java 22. | Use under current language rules; no preview flag needed. |
| Foreign Function & Memory API | Final — [JEP 454](https://openjdk.org/jeps/454) | Finalized after incubator/preview rounds prior to JDK 22. | Use the final API in your target JDK's docs; do not copy FFM examples from old incubator rounds. |
| Stream Gatherers | Preview — [JEP 461](https://openjdk.org/jeps/461) | Second preview in JDK 23 ([JEP 473](https://openjdk.org/jeps/473)), final in JDK 24 ([JEP 485](https://openjdk.org/jeps/485)). | If targeting JDK 24 or later, read the target version's final API; do not enable preview per JDK 22 guides. |
| Class-File API | Preview — [JEP 457](https://openjdk.org/jeps/457) | Second preview in JDK 23 ([JEP 466](https://openjdk.org/jeps/466)), final in JDK 24 ([JEP 484](https://openjdk.org/jeps/484)). | Use the final package and API signatures for your target JDK; JDK 22 examples may differ. |
| Scoped Values | Second preview — [JEP 464](https://openjdk.org/jeps/464) | Third preview in JDK 23 ([JEP 481](https://openjdk.org/jeps/481)), fourth in JDK 24 ([JEP 487](https://openjdk.org/jeps/487)), final in JDK 25 ([JEP 506](https://openjdk.org/jeps/506)). | Use the final API from JDK 25 onward; do not copy JDK 22 preview patterns verbatim. |
| Flexible Constructor Bodies | Preview — [JEP 447](https://openjdk.org/jeps/447), originally named Statements before `super(...)` | Second preview in JDK 23 ([JEP 482](https://openjdk.org/jeps/482)), third in JDK 24 ([JEP 492](https://openjdk.org/jeps/492)), final in JDK 25 ([JEP 513](https://openjdk.org/jeps/513)). | Use the final rules from JDK 25 onward; when reading JDK 22 articles, recognize this was only the first preview. |
| String Templates | Second preview — [JEP 459](https://openjdk.org/jeps/459) | Proposed third preview [JEP 465](https://openjdk.org/jeps/465) was withdrawn; feature was not released in JDK 23. | Do not use the old preview syntax or API in modern code. Read the withdrawal notice before referencing tutorials. |
| Vector API | Seventh incubator — [JEP 460](https://openjdk.org/jeps/460) | Still incubating; JDK 27 contains the twelfth round under [JEP 537](https://openjdk.org/jeps/537). | Still an incubator API as of today; verify the module, JEP, and docs of the deployed JDK. |

These examples illustrate different outcomes of the development process:

- **Final right in Java 22:** JEP 454 and JEP 456 were completed; do not enable preview merely because a lesson mentions Java 22.
- **Preview then final:** Stream Gatherers, Class-File API, Scoped Values, and Flexible Constructor Bodies went through multiple rounds. Read the latest JEP and final API docs before using them.
- **Withdrawn preview:** String Templates demonstrates that a preview is not guaranteed to become a final feature. JEP 465 was once targeted for JDK 23 but withdrawn prior to release.
- **Extended incubation:** The Vector API must still be treated as an experimental API even though it has been present across many JDK releases.

## 5. Practical Example: Verifying a Code Snippet Before Use

Suppose you find a Stream Gatherers example in an article about Java 22. Before adding it to a project running JDK 27, follow this sequence:

1. Identify that the example corresponds to JEP 461, i.e., Stream Gatherers preview in JDK 22.
2. Open JEP 473 to review the second preview in JDK 23 and JEP 485 to review the final version in JDK 24.
3. Open the JDK 27 API documentation and look up `java.util.stream.Gatherer`, `Gatherers`, and `Stream.gather`.
4. Compare the method signatures and behavior in the JDK 27 Javadoc against the old snippet.
5. Compile with JDK 27 without enabling preview for Stream Gatherers, then run tests.

Another example is String Templates. If a Java 22 tutorial instructs enabling preview and using template syntax, do not assume it is a retained feature. Check JEP 459, JEP 465, and Java Language Changes from JDK 23 onward. Oracle documentation confirms the proposal was withdrawn and JDK 23 does not include this feature.

These two scenarios underscore that a version number in an article title does not replace verifying a feature's status in your deployment environment.

## 6. Checklist Before Copying a Java Example

- [ ] Identify the project's target JDK and the JDK actually used to compile/run.
- [ ] Find the original JEP and subsequent JEPs for the same feature.
- [ ] Read release notes to confirm the feature is included in the release.
- [ ] Classify accurately: final, preview, incubator, deprecated, or withdrawn/removed.
- [ ] Open the version-matched Java Language Updates or API Specification.
- [ ] Check Preview APIs, modules, and packages if the feature is not yet final.
- [ ] Determine required compiler/runtime flags; do not confuse `--enable-preview` with `--add-modules`.
- [ ] Compile and run the example on the target JDK, then run tests.
- [ ] Document the JDK version and feature status in internal docs so readers know the scope of applicability.

## 7. Official Documentation Resources to Bookmark

- [OpenJDK JEP Index](https://openjdk.org/jeps/0) — look up proposals and development history.
- [JEP 11: Incubator Modules](https://openjdk.org/jeps/11) — status and purpose of incubator modules.
- [JEP 12: Preview Features](https://openjdk.org/jeps/12) — lifecycle and how to enable preview.
- [JDK 22 Release Notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html) — what was released in JDK 22.
- [Java SE 22 Preview API](https://docs.oracle.com/en/java/javase/22/docs/api/preview-list.html) — list of preview APIs in JDK 22.
- [Java SE 27 Preview API](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html) — list of preview APIs in JDK 27.
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — language feature status by release.
- [Java SE Specifications](https://docs.oracle.com/javase/specs/index.html) — JLS and JVMS by version.
- [JDK 22 `javac` Command](https://docs.oracle.com/en/java/javase/22/docs/specs/man/javac.html) and [JDK 22 `java` Command](https://docs.oracle.com/en/java/javase/22/docs/specs/man/java.html) — compilation and execution options.
- [JDK 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/index.html) — API of the latest version released as of November 24, 2026.

When reading Java 22 documentation, keep the historical context of that release in mind, then re-verify the feature on your target JDK. A JEP shows how a feature was proposed and evolved; release notes confirm what shipped in a release; language and API documentation define the exact syntax, signatures, and behavior your program can rely on. Combining all three sources helps avoid using changed preview syntax, altered incubator APIs, or features withdrawn from Java.
