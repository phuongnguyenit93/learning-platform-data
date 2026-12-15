# How to Read Specifications, API Docs, and Compatibility Notes

> **Module:** `JAVA_VERSION_JAVA23` · **Chapter:** Java 23 Orientation.
>
> **Objective:** know how to locate the right Java documentation sources, distinguish specification rules from APIs and implementation behavior, trace a feature's lifecycle from Java 23 to your active JDK, and turn compatibility details into evidence-based build, testing, and upgrade decisions.
>
> **Reference date:** November 29, 2026. Java 23 shipped in September 2024 and is **not LTS**; Eclipse Temurin 23 reached end-of-support in March 2025. At this time, **JDK 27** is the latest released Java SE version and **JDK 25** is Oracle's latest LTS release. Consequently, Java 23 documentation is used to understand origins and reproduce version-exact behavior; when writing new apps or upgrading, compare against docs for a **supported target JDK**. Sources: [Temurin Support](https://adoptium.net/support/), [Java SE Downloads](https://www.oracle.com/java/technologies/downloads/), [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html).

## 1. Reading Java Documentation by the Question You Need Answered

A question like "Does Java 23 support feature X?" often has **several distinct answers**: is the feature preview or standard? Will `javac` compile it? Which JVMs can execute the bytecode? Does the API belong to Java SE or only a specific JDK? And is the mechanism still maintained today?

| Developer question | Where to look first | Details to record |
| --- | --- | --- |
| Is this syntax valid under Java 23 or 27? | **Java Language Specification (JLS)** of target release; Language Updates | Grammar, type checking, preview status in that release |
| Are the class file or class-loading rules valid? | **Java Virtual Machine Specification (JVMS)** | Major/minor version, linking, verification, runtime behavior |
| Does this method, class, or module exist? | **API Documentation** of the exact release | Signature, module, `@since`, preview/deprecated status, API contract |
| Why did Java add or change a feature? | **JEP** (JDK Enhancement Proposal) and release notes | Motivation, goals, preview history, official JEP tied to release |
| What flags do `javac`, `java`, `javadoc`, `jdeps` accept? | **JDK Tool Specifications** for that tool version | Flag syntax, limits, and effect of each option |
| What risks arise when upgrading from an older JDK? | **Release Notes, Migration Guide**, Removed/Deprecated sections | Removed APIs, behavioral changes, JVM flags, security, test actions |
| Do OpenJDK/Temurin/Oracle JDK behave differently? | **Vendor** docs + compatibility notes | Configuration, provider differences, security patches, distribution-specific tools/features |

**Source-reading rule:** JEPs explain **proposals and a feature's journey**; the JLS/JVMS and API Specification of the **target release** define the binding contract. Release notes add operational changes, compatibility pitfalls, and implementation differences. Never substitute a Java 23 blog post for the official JDK 27 specification.

### 1.1. Primary Official Reference Directory to Bookmark

| Document type | Java 23 | JDK 27 (current benchmark) |
| --- | --- | --- |
| Documentation hub | [JDK 23 Documentation](https://docs.oracle.com/en/java/javase/23/) | [JDK 27 Documentation](https://docs.oracle.com/en/java/javase/27/) |
| Specification index | [JDK 23 Specifications](https://docs.oracle.com/en/java/javase/23/docs/specs/index.html) | [JDK 27 Specifications](https://docs.oracle.com/en/java/javase/27/docs/specs/index.html) |
| API Docs | [API 23](https://docs.oracle.com/en/java/javase/23/docs/api/) | [API 27](https://docs.oracle.com/en/java/javase/27/docs/api/) |
| Language features across releases | [Language Changes 23](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html) | [Language Changes by Release 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) |
| JDK CLI commands | [JDK 23 Tool Specifications](https://docs.oracle.com/en/java/javase/23/docs/specs/man/index.html) | [JDK 27 Tool Specifications](https://docs.oracle.com/en/java/javase/27/docs/specs/man/index.html) |
| Preview APIs | [Preview List 23](https://docs.oracle.com/en/java/javase/23/docs/api/preview-list.html) | [Preview List 27](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html) |
| Deprecated APIs | [Deprecated List 23](https://docs.oracle.com/en/java/javase/23/docs/api/deprecated-list.html) | [Deprecated List 27](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html) |
| Version migration guide | [JDK 23 Migration Guide](https://docs.oracle.com/en/java/javase/23/migrate/) | [JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/) |

**Never drop the version segment in the URL.** `/java/javase/23/` and `/java/javase/27/` represent two distinct specification editions; web searches may automatically land on the latest version even while your project runs an older JDK.

## 2. How to Read the Java Language Specification (JLS) Properly

The **JLS** defines the Java language: grammar, types, conversions, expressions, statements, generics, overload resolution, compile-time checks, and related semantic rules. Whenever the question is "is this code valid at the language level?", start in the JLS.

Steps to verify a specific rule:

1. Open [JLS Java SE 23](https://docs.oracle.com/javase/specs/jls/se23/html/index.html) or [JLS Java SE 27](https://docs.oracle.com/javase/specs/jls/se27/html/index.html) matching your target.
2. Use the table of contents to locate **Lexical Structure**, **Types**, **Conversions and Contexts**, **Statements**, **Expressions**, or the relevant chapter. Read the **formal definitions and applicability conditions**, not just examples.
3. Check the **Preview Features** section and dedicated preview documents for the **exact release**. Syntax described in Java 23's preview JLS is not automatically standard syntax in Java 27.
4. For major changes, compare grammar and constraints across both editions, noting the first release supporting the final form.

### Example: Module Import Declarations Across Releases

In **Java 23**, `import module java.base;` entered **preview** via [JEP 476](https://openjdk.org/jeps/476). Java 24 continued it in preview under [JEP 494](https://openjdk.org/jeps/494). In **Java 25**, the feature became standard via [JEP 511](https://openjdk.org/jeps/511), continuing in JDK 27.

`import module java.base;` imports packages exported by a module per Java rules; it is **not** a `module-info.java` module declaration statement. For new JDK 25+ code, consult the JLS of the Java version being compiled to verify standard syntax; do not carry `--enable-preview` configs meant for Java 23 into JDK 27.

Code runnable on Java 25+:

```java
import module java.base;

public class ImportedModule {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        System.out.println(names);
    }
}
```

This example illustrates the **preview → standard** progression. If required to run on Java 21 or Java 23, use ordinary standard imports of that release, such as `import java.util.List;`, or test the preview specifically on JDK 23.

## 3. Reading the Java Virtual Machine Specification (JVMS) When Studying Bytecode

The **JVMS** specifies the class-file structure, loading/linking/initialization, types and bytecode instruction set, verification, and execution model. It explains why **identical compilable source** produces class files rejected by older JVMs.

- [JVMS SE 23](https://docs.oracle.com/javase/specs/jvms/se23/html/index.html) applies to the Java 23 JVM.
- [JVMS SE 27](https://docs.oracle.com/javase/specs/jvms/se27/html/index.html) applies to the Java 27 JVM.
- ``4.1 The ClassFile Structure`` specifies how `major_version` and `minor_version` are read.

| Java runtime | Standard class-file major | Standard minor value |
| --- | ---: | ---: |
| Java 21 | 65 | 0 |
| **Java 23** | **67** | **0** |
| Java 24 | 68 | 0 |
| Java 25 | 69 | 0 |
| Java 27 | 71 | 0 |

Since Java 12, class files may carry **minor = 65535** to indicate dependence on preview features of that release. For instance, a `67.65535` class file using Java 23 previews **cannot load on JVM 24/25/27**, even with `--enable-preview` enabled on the newer runtime; you must update the source and recompile matching the feature's status in the newer release.

Inspect a compiled class. Create `Hello.java`:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Java documentation");
    }
}
```

Then run:

```bash
javac --version
javac --release 23 Hello.java
javap -verbose Hello
```

In `javap -verbose` output, locate `major version: 67` and `minor version: 0` for a regular class compiled targeting 23. If a newer compiler no longer supports `--release 23`, use a compatible JDK/toolchain; check `javac --help` for valid release targets.

**One limitation to remember:** valid major/minor numbers confirm only **class-format readability**. Library dependencies, API versions, the module graph, native libraries, and runtime JVM behavior still require real verification. `UnsupportedClassVersionError` differs from `NoSuchMethodError` even though both can appear when upgrading or downgrading Java versions.

## 4. Reading API Docs: Method Contracts and API Status

API Docs (Javadoc HTML) are more than a class index. When selecting an API, read these layers of information:

1. **Module and package:** does the API reside in `java.base`, another Java SE module, or a `jdk.*` module? `jdk.*` modules are JDK-specific and are not guaranteed on every Java SE implementation.
2. **Declaration and signature:** full name, generic types, overloads, nullability contracts (when documented), parameters, return type, and checked exceptions.
3. **`@since`/Since:** marks only the first release that published the described API; it **does not** guarantee identical contracts across all later versions or availability on every runtime.
4. **`@Deprecated`/Deprecated and `forRemoval`:** distinguish discouraged APIs from APIs scheduled for deletion. Entries marked **For Removal** carry higher replacement urgency.
5. **Preview/incubating/experimental:** check for the `PREVIEW` badge, the **Preview API** list, `jdk.incubator.*` modules, and notes in the **current release**.
6. **Throws, Implementation Requirements, Implementation Notes, API Notes:** separate normative specification promises from implementation notes. Never treat an implementation note as a universal guarantee across all JDK vendors.
7. **See Also, Specification, and JEP links:** trace back to specifications for edge cases, contract changes, and design history.

### 4.1. Distinguishing Java SE APIs from JDK-Specific APIs

The landing pages of [API 23](https://docs.oracle.com/en/java/javase/23/docs/api/) and [API 27](https://docs.oracle.com/en/java/javase/27/docs/api/) separate **Java SE** (modules typically starting with `java.`) from **JDK** (modules typically starting with `jdk.`). When packaging custom runtimes with `jlink` or running on trimmed JRE distributions, **verify which modules actually exist in the runtime**.

Avoid unsupported internal packages (such as `jdk.internal.*`, `sun.*`) lacking a public API contract. Run [`jdeps --jdk-internals`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) to detect many static references; for reflection or dynamic class loading, run supplemental checks.

### 4.2. Comparing APIs Across Releases to Avoid False Conclusions

Representative examples:

| Feature/API | Java 23 | Java 24 | In JDK 27 | Conclusion when reading docs |
| --- | --- | --- | --- | --- |
| **Markdown Javadoc comments** ([JEP 467](https://openjdk.org/jeps/467)) | **Standard** since 23 | Standard | Standard | Use `///` with JDK 23+ tools; no preview flag needed |
| **Class-File API** (`java.lang.classfile`; JEP 466/484) | **Second Preview** | **Standard** | Standard | Use standard API on 24+; avoid keeping 23 preview classes |
| **Stream Gatherers** (`java.util.stream.Gatherers`; JEP 473/485) | **Second Preview** | **Standard** | Standard | Standard feature since 24; absent from Java 21 API |
| **Module Import Declarations** (JEP 476/511) | **Preview** | Second Preview | Standard since 25 | Adjust build setup per target release |
| **Primitive types in patterns** (JEP 455/532) | **Preview** | Second Preview | **Fifth Preview** | Do not treat as stable in JDK 27 |

This shows why **matching feature names are not enough**. "Present in Java 23" may mean only preview in JDK 23, whereas syntax and APIs should follow the contract of the release once standardized. Verification sources: [Java 27 Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html), [Preview API 23](https://docs.oracle.com/en/java/javase/23/docs/api/preview-list.html), [JEP 484](https://openjdk.org/jeps/484), [JEP 485](https://openjdk.org/jeps/485).

### 4.3. Deprecated Does Not Mean Removed Yet

When encountering deprecation warnings:

- **Deprecated:** notice not to add new dependencies; read the recommended replacement and deprecation version.
- **Deprecated for removal:** API at risk of disappearing in a future release; prioritize cleanup before upgrading runtimes.
- **Removed:** API/tool is absent in that specific release; update code, dependencies, or replace functionality before deploying there.

An `@Deprecated` warning in JDK 23 may already be **removed** by JDK 27. Conversely, a deprecated API may still exist in newer builds yet must not be chosen for new code. Always consult **Deprecated List 27**, **Removed APIs 27**, and intermediate release notes.

## 5. Reading Javadoc Markdown in Java 23: Hands-On Example

A **stable, still-applicable** Java 23 change is [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467). Starting in JDK 23, the `javadoc` standard doclet understands contiguous comments beginning with **`///`**, supporting CommonMark, Java element links, and Javadoc tags.

Create `DisplayNames.java`:

```java
/// Display name formatting utilities.
///
/// Uses [String#strip()] to trim whitespace from both ends.
public final class DisplayNames {
    private DisplayNames() {}

    /// Normalizes a name for display.
    ///
    /// @param raw input name, must not be `null`
    /// @return name with leading/trailing whitespace removed
    /// @throws NullPointerException if `raw` is `null`
    /// @since 23
    public static String normalize(String raw) {
        return raw.strip();
    }
}
```

Compile and generate docs with **JDK 23 or later**:

```bash
javac --version
javac --release 23 DisplayNames.java
javadoc -encoding UTF-8 -d docs -Xdoclint:all DisplayNames.java
```

Open `docs/DisplayNames.html` to verify the result. `String#strip()` has existed since Java 11, so the example needs no preview APIs. `@since 23` here is **author-declared library metadata**: API authors must set it to the release in which that API first shipped, never confusing it with "the minimum JDK required to compile code inside the method".

**Critical syntax rule:** every line in the same Markdown comment must begin with `///`, including blank lines (write `///`). An actual blank line splits the comment into two blocks, detaching the first block from the declaration below.

Java 23 continues supporting traditional `/** ... */` Javadoc. Choose the style matching your team's conventions; mass-converting existing docs is unnecessary merely because newer JDKs support Markdown. References: [Javadoc Markdown 23](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html), [Documentation Comment Specification 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html).

## 6. Reading JEPs Across the Feature Lifecycle

JEPs usually answer **why** and **what changed**, without automatically turning every JEP snippet into a stable API. Read in order:

1. Locate the JEP tied to the **release in question** via release notes or the Language Changes list, rather than searching solely by feature keywords.
2. Read **Summary, Goals, Non-Goals, Motivation** to understand scope and what the JEP explicitly excludes.
3. Check **Release/Status** and **Preview, Incubator, Experimental** labels if present; remember a feature can span **multiple distinct JEPs**.
4. Review **Specification/Testing/Risks and Assumptions** when planning direct adoption.
5. Cross-check **target-release JLS/JVMS/API Docs**; when no standardized spec exists for your active release, never assume an old preview kept its old syntax/API.
6. Dedicate separate review to **runtime support, security, performance, dependencies, and CI**; a single JEP never replaces real-deployment testing.

### 6.1. Three Evolutionary Tracks to Know

**Track A — feature standardized:**

```text
Java 23: Module Imports — Preview (JEP 476)
       ↓
Java 24: Module Imports — Second Preview (JEP 494)
       ↓
Java 25: Module Imports — Standard (JEP 511)
       ↓
Java 27: Use standard syntax per JLS 27
```

**Track B — API standardized early:**

```text
Java 23: Class-File API — Second Preview (JEP 466)
       ↓
Java 24: Class-File API — Standard (JEP 484)
       ↓
Java 27: Check 27 API docs before writing new code
```

**Track C — preview continues evolving:**

```text
Java 23: Primitive patterns — Preview (JEP 455)
       ↓
Java 24: Second Preview (JEP 488)
       ↓
Java 25: Third Preview (JEP 507)
       ↓
Java 26: Fourth Preview (JEP 530)
       ↓
Java 27: Fifth Preview (JEP 532)
```

In Track C, passing through many preview rounds **does not mean** the feature is automatically stable. Check [JDK 27 Language Changes](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) and [JDK 27 primitive patterns](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html).

## 7. Distinguishing Preview, Incubator, Experimental, and Standard APIs

| Label/status | Where is it documented? | Usage conditions and risks |
| --- | --- | --- |
| **Standard / Permanent** | Official JLS/JVMS/API of the release | Use per version/API requirements; no preview flag needed merely for recency |
| **Language/API Preview** | Preview JLS / Preview API List / JEP | Typically requires `--enable-preview` with **exact JDK and target release**; source may change in next release |
| **Incubator module** | Modules named `jdk.incubator.*` and incubator docs | Usually requires `--add-modules`; distinct from preview flags |
| **Experimental VM feature** | JVM/vendor documentation for a specific release | May require `-XX:+UnlockExperimentalVMOptions` and dedicated flags; does not make language features preview |
| **Deprecated for removal** | Deprecated List / API Docs / release notes | Exists in current release, yet requires migration away from the dependency |

For example, `java.lang.classfile` was a preview API in **JDK 23**, then became a **standard API in JDK 24**. On JDK 27, follow the 27 API spec rather than 23 preview build instructions. Conversely, primitive patterns remain preview in JDK 27, so flags and specs must stay aligned with JDK 27.

Never merge "preview", "incubator", and "experimental" into one generic set of flags. `--enable-preview` neither unlocks incubator modules nor enables every experimental VM option. Likewise, `--add-modules` never activates preview language syntax.

## 8. Reading Release Notes and Migration Guides Along an Upgrade Path

Starting from a Java 23 project, do not open only a Java 27 changelog. Inspect the **entire chain 24 → 25 → 26 → 27** to catch changes introduced in intermediate releases. For long-lived production systems, prefer a **vendor-maintained LTS line** (such as JDK 25, or JDK 21 if still tied to 21 APIs).

An effective release-notes review should record:

| Change category | What to look for | Practical impact |
| --- | --- | --- |
| **New / Permanent Features** | Newly standardized features; new API names | Preview dependencies can be dropped once code migrates |
| **Preview and Incubator** | Features still under test; API/signature shifts | Recompile or update source; check flags |
| **Removed APIs / Components** | Deleted classes/modules/tools | Source, plugins, or runtimes may stop working |
| **Deprecated for Removal** | Discouraged APIs, JVM flags, or mechanisms | Generates migration tasks before the next upgrade |
| **Compatibility Notes** | Charsets, TLS/providers, GC, class loading, module access | Integration testing and production operations |
| **Security Updates** | Default changes, algorithms/providers | Test TLS handshakes, key management, cryptography |
| **Vendor Differences** | Flags/behaviors differing by distribution | Verify on the exact deployment runtime |

For instance, when moving through **Java 24**, runtime changes (such as virtual threads with `synchronized`) may not require source syntax edits, yet can impact performance and diagnostics. When exploring AOT or post-quantum cryptography in newer JDKs, verify deployment docs and release notes for the **specific runtime build** rather than inferring behavior solely from compilation success. Such capabilities carry distinct applicability conditions and are not automatically previews.

Practical resources:

- [JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) for the historical milestone.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) for current status.
- [Migration Guide 27](https://docs.oracle.com/en/java/javase/27/migrate/index.html) for upgrade sequence, notable changes, removed APIs, and migration prep.
- [Java 27 Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) for preview/permanent history across releases.

## 9. Using JDK Tools to Verify What Documentation Forecasts

Documentation defines **theoretical boundaries**; tools and tests prove the actual artifact conforms.

### 9.1. Record Execution Versions

```bash
java --version
javac --version
javadoc --version
```

For Maven/Gradle projects, confirm three potentially distinct JDKs: the JVM running the build tool, the JDK toolchain compiling code, and the JVM executing tests.

### 9.2. Inspect Class-File Versions

```bash
javac --release 23 Hello.java
javap -verbose Hello
```

`--release 23` requires a compiler supporting target 23 while constraining source, bytecode, and Java SE APIs to Java 23. It **does not run tests on JVM 23** and does not guarantee third-party libraries were compiled for target 23. If using JDK 23 preview APIs, you must use compiler/runtime 23 with preview flags; 23 preview bytecode will not run on JDK 27.

### 9.3. Scan Internal JDK Dependencies and Deprecated APIs

Once your application produces `app.jar`:

```bash
# Static dependencies on JDK internal APIs.
jdeps --jdk-internals app.jar

# Deprecated Java SE APIs relative to the JDK running the tool.
jdeprscan app.jar

# Only Java SE APIs marked deprecated for removal.
jdeprscan --for-removal app.jar
```

Ensure complete classpaths/module paths for analyzed libraries when tools need dependency resolution. `jdeps` and `jdeprscan` are **static analyzers** and can miss dependencies loaded via reflection, `ServiceLoader`, JNI, or runtime config. `jdeprscan` inspects only JDK Java SE APIs, not `@Deprecated` annotations from third-party libraries.

Check exact syntax and limits for the active tool version: [JDK 27 jdeps](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html), [JDK 27 jdeprscan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html).

## 10. A Reusable Decision Process

Apply this **6-question workflow** before adopting any API or syntax originating around Java 23:

1. **What is the minimum deployment version?** Java 21, 25, or 27? Customer support requirements outweigh the latest JDK on a personal laptop.
2. **Does the item live in the JLS, JVMS, API docs, or JVM flags?** Pick the authoritative source for that layer (language, bytecode, API, runtime).
3. **What is its exact status on the target runtime?** If preview in 23 yet standard in 25, apply 25's contract and build setup; if still preview in 27, weigh your project's preview policy.
4. **Are there special API/module or vendor requirements?** Record `@since`, package/module, deprecation, `--add-modules`, or access permissions.
5. **Does the artifact run across all target runtimes?** Choose the right `--release`, check class major/minor versions, verify dependencies, and run a real test matrix.
6. **Are there maintenance risks?** Check release notes, migration guides, and security-update schedules for that JDK line; favor standard solutions with clear upgrade paths.

### Case Study A — A Library Required to Run on Java 21

A library must run on Java 21 while the team builds with JDK 27. Reading API Docs 27, you spot `Stream.gather(...)`. Checking history reveals Stream Gatherers became standard only in **Java 24**. Thus, you cannot simply call it and compile with `--release 21`; the compiler rejects the missing API. Your options are rewriting with Java 21 APIs or isolating a 24+-only module/branch.

### Case Study B — A Project Using the Class-File API Since JDK 23

In JDK 23, the Class-File API was in **second preview**. When upgrading to JDK 25/27, open the **new release's** API Docs and JEP 484 to update signatures if needed, recompile against the standard API, test class-file reading/writing/transformations, and remove old preview flags if no other previews remain. Never retain `67.65535` preview classes expecting a newer JVM to load them.

### Case Study C — Writing New Markdown Javadoc

`///` syntax standardized right in **JDK 23** and remains supported on JDK 27. If the team's doc generator runs on JDK 23+, adopt it cleanly. Still verify Markdown rendering, Javadoc tags, and type links; for pipelines older than JDK 23, upgrade doc tooling or keep `/** ... */`.

## 11. Common Documentation-Reading Mistakes

| Mistake | Right way to read and verify |
| --- | --- |
| Reading Java 23 docs and assuming a feature is still preview in JDK 27 | Check the **target release** and JEP chain; consult JDK 27's Permanent/Preview lists |
| Seeing a JEP marked "Targeted" and treating all its code snippets as permanent standards | Verify against the released JLS/JVMS/API Docs and release notes |
| Seeing `Since: 23` and assuming `--release 21` lets the code run on Java 21 | `--release 21` restricts to Java 21 APIs; raise the target or replace the API |
| Assuming every Java 23 class file runs on JVM 27 | Separate regular `67.0` from preview-dependent `67.65535`; check dependencies/APIs |
| Conflating `@Deprecated` with "already deleted" | Read Deprecated List, Removed APIs, and per-release notes |
| Copying JVM flag recipes from old blogs | Check `java` and VM options for the **exact JDK/vendor**; confirm flags still exist |
| Checking only terminal `java --version` when Gradle/Maven tests fail | Check compiler JDK, build toolchain, test runtime, and packaged JVMs |
| Treating `jdeps`/`jdeprscan` as proof the app works end-to-end | Add unit/integration tests covering reflection, JNI, dynamic loading, and real environments |

## 12. Hands-On Exercises: Reading Documentation Like a Maintainer

**Exercise 1 — Trace history:** build a three-column table (`Java 23`, `Java 25`, `Java 27`) for **Module Imports**, **Class-File API**, and **Primitive Patterns**. Record standard/preview status in each cell and attach JEP or API Doc links as proof. Explain why one JEP link is not enough.

**Exercise 2 — Verify an API:** pick a Java SE method added after Java 21 and compare API Docs 27 and 21. Record `Since`, signature, module, and usage conditions; compile the same source with `--release 21` and a sufficiently new `--release`. Distinguish missing-API compile errors from runtime bytecode errors.

**Exercise 3 — Generate Javadoc:** create `DisplayNames.java` per Section 5 on JDK 23+, generate HTML, and inspect the `String#strip()` link; intentionally insert a blank line without `///` mid-comment to observe the difference, then restore valid syntax.

**Exercise 4 — Migration plan:** suppose an application runs on JDK 23 with a bytecode plugin built on the preview Class-File API. Write a checklist to migrate to JDK 25 LTS: locate official docs, identify what needs recompilation, pick `--release`, scan deprecated APIs, test the plugin, and verify the production JDK. Explain why 23 preview artifacts cannot move straight onto JVM 25.

### Self-Check Questions

- When do you consult the JLS, when the JVMS, and when are API Docs the most direct source?
- What does a JEP marked "Preview" in Java 23 mean if JDK 25 standardized that same feature?
- Why is `@since` insufficient proof that an API exists on older runtimes?
- How do Java SE APIs differ from JDK-specific APIs when packaging a runtime image?
- Why read Migration Guides in addition to release notes?
- What does `jdeps --jdk-internals` detect, and which dependencies does it miss?
- Why is `--release 23` not equivalent to testing on JVM 23?
- Between JDK 23 and JDK 27, why does the feature name "primitive patterns" not prove stability?

## 13. Official Sources and Keeping Documentation Up to Date

- [OpenJDK JEP Index](https://openjdk.org/jeps/0): browse JEPs by number and release; treat as design history verified against released specifications.
- [Java SE Specifications (editions)](https://docs.oracle.com/javase/specs/): select the JLS/JVMS for your exact release.
- [JDK 23 Documentation](https://docs.oracle.com/en/java/javase/23/): historical reference and JDK 23 tool/API specs.
- [JDK 27 Documentation](https://docs.oracle.com/en/java/javase/27/): active release documentation as of the reference date.
- [Java 27 Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): standard/preview status across versions.
- [JDK 23 Javadoc Markdown Guide](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): `///` syntax standardized in Java 23.
- [JDK 27 API Docs](https://docs.oracle.com/en/java/javase/27/docs/api/): contracts/APIs, modules, preview/deprecated status of the target release.
- [Oracle Migration Guide 27](https://docs.oracle.com/en/java/javase/27/migrate/index.html): practical guidance, removals, and upgrade checks.
- [Eclipse Adoptium Support](https://adoptium.net/support/): update lifecycles for Temurin releases.
- [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/): confirm current Java SE and LTS versions at lookup time.

**Desired outcome:** the ability to open the **exact edition** of JLS/JVMS and API Docs, read JEPs as lifecycle records, recognize preview/standardized/deprecated items, cross-check Release Notes and Migration Guides, and use tools/CI to verify choices on the **actual JDK you will deploy**. Whenever a new Java release ships after November 29, 2026, update your **version baseline and target references** before applying any conclusions about feature status.
