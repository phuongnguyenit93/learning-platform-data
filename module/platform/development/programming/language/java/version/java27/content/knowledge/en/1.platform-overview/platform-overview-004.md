# Reading Release Notes, Specifications, and JEPs for Your Active JDK

> Article scope: Java SE 27 and JDK 27. Information is aligned through November 27, 2026; commercial support milestones are stated per vendor.

## 1. Purpose and How to Distinguish the Three Documentation Sources

When upgrading a JDK or evaluating a new Java feature, you need to read three complementary types of documentation:

- **Release notes** state what changed in a specific JDK release: new features, changed defaults, removed APIs or options, fixed bugs, compatibility issues, and security updates.
- **Java SE/JDK specifications** define the platform's technical behavior and contract: language syntax and semantics, bytecode and the JVM, standard APIs, and specifications for JDK tools.
- **JEPs (JDK Enhancement Proposals)** explain a major change proposed or implemented in OpenJDK: the problem being solved, goals, design, alternatives, risks, and development status.

These three sources answer three different questions. Release notes tell you which release introduced a change and how it may affect your system. Specifications define standardized behavior. JEPs explain the rationale and design process behind an enhancement. Never rely on a single source alone to conclude that a feature is stable or compatible with an application.

## 2. Identifying the Exact JDK in Use

Before opening documentation, determine which JDK actually runs in the environment under evaluation. Developer workstations, build machines, containers, and production servers may run different distributions or update releases.

Run the following commands in the target environment:

```bash
java --version
javac --version
java -XshowSettings:properties -version
```

Verify at least the following details:

- The JDK vendor and distribution, such as Oracle JDK or an OpenJDK build.
- The full runtime version and build, not merely the major version number such as `27`.
- The JDK path selected via `JAVA_HOME`, `PATH`, toolchain configuration, or container image.
- The `javac` version used to compile and the JVM version used to run the application.

`java --version` and `javac --version` can point to two different installations if environment configuration is inconsistent. With Maven, Gradle, or CI, also check the build process's own version logs and toolchain settings. When reading documentation, choose the release notes for the exact vendor and version line being deployed.

Java SE specifications and OpenJDK JEPs are shared sources for understanding the platform. However, installers, patches, support policies, licenses, and certain utilities may differ between vendors. Do not generalize Oracle JDK's support schedule or vendor-specific details to every OpenJDK distribution.

## 3. Roles and Reading Order of Documentation

| Source | Used to Answer | What to Check |
| --- | --- | --- |
| Major release notes | What did the new JDK add, change, or remove? | New features, removed features, deprecated/obsolete options, compatibility, known issues, and differences between distributions |
| Update release notes | Which bugs or vulnerabilities did the update fix? | Release date, build, security baseline, CVEs, fixed issues, and time-zone/locale data |
| Java Language Specification (JLS) | How do Java code syntax, types, and semantics change? | Compilation rules, pattern matching, expressions, statements, and type checking |
| Java Virtual Machine Specification (JVMS) | What behavior must class files and the JVM conform to? | Bytecode, class file format, verification, linking, and execution |
| Java SE API Specification | Which standard APIs are provided and what are their signatures/behaviors? | Packages, modules, classes, interfaces, methods, exceptions, and preview status |
| JDK Tool Specifications | Which options and behaviors do bundled JDK tools accept? | `java`, `javac`, `jar`, `javadoc`, `jcmd`, and diagnostic tools |
| JEP | Why was the change designed this way and what is its status? | Motivation, Goals, Non-Goals, Description, Risks, Testing, target release, and status |

### 3.1. Read Release Notes First

Start from the release notes page of the target version. Read the overview and these sections:

1. **Major New Functionality / New Features**: identify changes that directly affect the language, APIs, JVM, security, performance, or tools.
2. **Removed Features and Options**: find APIs, JVM flags, system properties, and behaviors that have been removed.
3. **Deprecated or obsolete**: identify components recommended for replacement or no longer effective. `Deprecated` means the component still exists but should not be used in new code and may be removed later. `Obsolete` typically indicates an implementation-level option that is outdated and may be ignored or emit a warning. `Removed` means the component has been removed from the release.
4. **Compatibility**: check whether changes affect source code, binary linking, or runtime behavior.
5. **Notable Issues Resolved / Other Notes**: review fixed bugs, default changes, platform limits, security changes, and operational changes.
6. **Differences Between Oracle JDK and OpenJDK**: read this when the environment uses Oracle's distribution or when comparing two builds.

Do not read only the GA release notes. If upgrading from an older update release to a newer one, read the notes for every intermediate update release between the two milestones as well. The consolidated release notes page lets you view the history of GA releases in the same JDK line on one page.

### 3.2. Read Specifications by Change Type

- When a change relates to syntax, expressions, types, or compilation rules, consult the **JLS**.
- When a change relates to bytecode, class files, verification, linking, or JVM behavior, consult the **JVMS**.
- When using or replacing a standard API, consult the **Java SE API Specification** and the API's JavaDoc.
- When a change relates to tools, command-line options, or packaging workflows, consult the **JDK Tool Specifications** and the corresponding section in the release notes.

The Java SE 27 specifications page provides the JLS, JVMS, API Specification, and Tool Specifications. The API documentation also distinguishes Java SE APIs from JDK-specific APIs. Modules whose names begin with `java` belong to Java SE; modules beginning with `jdk` are JDK APIs and are not guaranteed to be present in every Java SE implementation.

When comparing two versions, prefer API documentation that highlights differences between Java SE 26 and Java SE 27. That documentation helps locate exact added, modified, or removed signatures. Then open the API's JavaDoc to verify contracts, exceptions, thread-safety, and compatibility notes before editing code.

### 3.3. Read JEPs to Understand Design and Status

A JEP typically covers the problem statement, goals, non-goals, design, alternatives, impact, risks, and testing plan. When reading a JEP, verify:

- What status the JEP has and whether it has been integrated into the exact JDK release in use.
- Whether the JEP describes a finalized feature, preview feature, incubator feature, or internal JDK change.
- Whether enabling a flag, adding a module, or setting runtime configuration is required.
- Whether the final API, syntax, or behavior matches the release's specifications and release notes.

A JEP is a design and enhancement-tracking document, not a replacement for the Java SE specification. Not every change in the release notes has a JEP; many bug fixes, security updates, and smaller changes are tracked by bug IDs or through the CSR (Compatibility & Specification Review) process, which reviews specification and API changes. Conversely, the fact that a JEP has been proposed or discussed does not prove that the feature exists in your running JDK.

## 4. Java 27 Status as of November 27, 2026

JDK 27 reached GA on September 15, 2026. According to Oracle's consolidated release notes page, the latest Oracle JDK 27 update listed as of this article's reference date is **27.0.1.1**, released on November 17, 2026, build `27.0.1.1+4`. This update conforms to the Java SE 27 Specification (JSR 402, September 15, 2026).

In Oracle's catalog at the same point in time, JDK 27 is the latest feature release and is non-LTS; JDK 25 is the latest LTS release. Oracle lists updates for JDK 27 through March 2027, when JDK 28 supersedes it. This is Oracle's lifecycle information; actual support durations must be confirmed against your vendor and active contract.

When inspecting a Java 27 system, record both the major version and the update version. Recording only "Java 27" is insufficient to determine which security patches and bug fixes are present in the runtime.

## 5. Notable JEPs Included in JDK 27

The Java 27 release notes list nine notable JEPs. Four of these features are in preview status and one API is in incubator status; the remaining features were released without preview/incubator labels in this list.

| JEP | Content | Status in JDK 27 | Significance When Reading Docs |
| --- | --- | --- | --- |
| [JEP 532](https://openjdk.org/jeps/532) | Primitive Types in Patterns, `instanceof`, and `switch` | Fifth Preview | Extends pattern matching and `instanceof`/`switch` to primitive types; read the JLS and preview notes before using |
| [JEP 531](https://openjdk.org/jeps/531) | Lazy Constants | Third Preview | API holding immutable data with flexible initialization timing; verify the preview API and how to enable preview |
| [JEP 533](https://openjdk.org/jeps/533) | Structured Concurrency | Seventh Preview | Groups concurrent tasks into a single unit of work for error handling, cancellation, and observability |
| [JEP 537](https://openjdk.org/jeps/537) | Vector API | Twelfth Incubator | Expresses vector computations to utilize hardware instructions; incubator APIs are not yet stable contracts |
| [JEP 527](https://openjdk.org/jeps/527) | Post-Quantum Hybrid Key Exchange for TLS 1.3 | Included in JDK 27, not labeled preview in release notes | Combines quantum-resistant key exchange with traditional algorithms; test TLS compatibility with peer systems |
| [JEP 538](https://openjdk.org/jeps/538) | PEM Encodings of Cryptographic Objects | Third Preview | Adds an API to encode/decode keys, certificates, and CRLs in PEM format |
| [JEP 523](https://openjdk.org/jeps/523) | Make G1 the Default Garbage Collector in All Environments | Included in JDK 27 | G1 becomes the default GC across HotSpot environments when no other GC is specified |
| [JEP 534](https://openjdk.org/jeps/534) | Compact Object Headers by Default | Included in JDK 27 | Compact object headers become HotSpot's default layout; on 64-bit architectures, headers drop from 96 bits to 64 bits |
| [JEP 536](https://openjdk.org/jeps/536) | JFR In-Process Data Redaction | Included in JDK 27 | JFR redacts command-line arguments and initial environment variable/system property values in recordings |

The table above is a starting point for locating documentation, not a complete list of every change in JDK 27. The release notes also describe updates across security, locale, date-time, tools, I/O, GC, and many resolved bugs.

### 5.1. Distinguishing Preview and Incubator

A **Preview feature/API** is implemented and specified completely enough for experimentation, but is not yet a stable platform feature. Its design may change or be removed in a subsequent release. For Java 27, source code using preview features must enable preview at both compile time and runtime using JDK 27:

```bash
javac --enable-preview --release 27 -d out src/Main.java
java --enable-preview -cp out Main
```

Do not compile preview code with one JDK and run it on a different JDK feature release. Preview flags are tied to a specific JDK version. If a product cannot accept the risk of API or syntax changes, wait until the feature becomes permanent before adopting it in public contracts.

An **Incubator API** is provided to gather feedback while an API or tool is still maturing. The API may change substantially and typically resides in an incubator module. Read the JEP, JavaDoc, and module guidance for the exact JDK version; do not treat an incubator API as stable on par with a Java SE API.

Preview and incubator serve different purposes. Preview applies to language, VM, or API features implemented in preview status. Incubator applies to APIs or tools under experimentation. Both require an explicit decision regarding usage scope, testing, and migration plans.

### 5.2. Examples of Changes to Watch When Upgrading to Java 27

Release notes are where you catch changes that can break scripts or applications even if source code does not use new features:

- On Linux, the `-Djdk.lang.Process.launchMechanism=VFORK` option has been removed. Release notes advise relying on the default `POSIX_SPAWN` mechanism or switching to `FORK` if an explicit mechanism is needed.
- The launcher/VM options `-noclassgc`, `-noverify`, `-verifyremote`, and `-Xverify:none` have been removed. Audit startup scripts, container configurations, and pipeline arguments to remove or replace unsupported options.
- `ThreadPoolExecutor.finalize()` has been removed. Code subclassing `ThreadPoolExecutor` that overrides this method or calls `super.finalize()` must be inspected and updated.
- The `java.locale.useOldISOCodes` property no longer has any effect and emits a warning. Configuration data should use modern language codes such as `he`, `yi`, and `id` instead of the legacy codes `iw`, `ji`, and `in`.
- G1 becomes the default GC across all HotSpot environments. Re-measure heap, throughput, latency, and startup time under representative load, especially where the environment previously defaulted to Serial GC.
- Compact object headers become the default in HotSpot. This is an internal object-layout change; test native libraries, agents, diagnostic tools, and applications that depend on JVM implementation details.
- JFR redacts certain sensitive data in-process before data leaves the process. Verify that observability configurations and recording pipelines still provide sufficient diagnostic data without exposing secrets.
- TLS 1.3 adds post-quantum hybrid key exchange. Test handshakes, proxies, middleboxes, and partner systems that enforce restrictions on algorithms or message sizes.

These examples are changes documented in the Java 27 release notes. When applying them to real systems, open the corresponding entry to check platform conditions, replacement flags, impact scope, and exceptions before modifying configurations.

## 6. Documentation Reading Workflow When Evaluating an Upgrade

This workflow can be applied to any JDK transition, even when upgrading only an update release within the same major line.

1. **Inventory the runtime.** Record the vendor, full version, build, OS, CPU architecture, and where the application runs. Check developer machines, CI, build images, and production separately.
2. **Select the exact upgrade target.** Determine the JDK version and update release to adopt. Verify the support schedule, security update policy, and vendor terms.
3. **Read release notes across the upgrade range.** Starting from the current version, read all GA/update notes up to the target version. Focus on removed, deprecated, obsolete, security, compatibility, and changed-default items.
4. **Build an impact list.** For each change, mark impacts on source code, bytecode/linking, runtime behavior, security, performance, build tools, or operations.
5. **Check relevant JEPs.** Confirm whether the JEP is included in the target version; check preview/incubator status and flag/module requirements. Read the Risks, Compatibility, and Testing sections.
6. **Cross-reference specifications.** Use the JLS for language changes, JVMS for JVM/class file changes, and API Specification for API changes. Check JavaDoc and diff-annotated API docs.
7. **Test compilation at the target Java level.** Use `javac --release 27` or equivalent configuration to constrain the target API and language level. This configuration does not replace running tests on the exact target runtime.
8. **Test on the target JDK build.** Run unit/integration/system tests; verify TLS, serialization, locale/time zone, process handling, GC, memory, startup, JFR, and relevant operational scripts.
9. **Document the decision.** Record the verified version, documentation sources, required fixes, test results, enabled preview features (if any), and accepted residual risks.

### 6.1. Classifying Compatibility

When evaluating a change, classify its impact across three categories:

- **Source compatibility**: whether existing source code still compiles. For example: a removed method or changed language rule.
- **Binary compatibility**: whether compiled class files still link and load. For example: changes to API signatures or JVM elements that bytecode depends on.
- **Behavioral compatibility**: whether the program still runs yet produces different results or runtime behavior. For example: default GC, TLS handling, locale, routing, or when warnings are emitted.

An application may compile cleanly yet behave differently at runtime. Therefore, upgrade testing must cover the runtime and deployment configuration, not just a successful build.

## 7. Applying This to a Concrete Scenario

Suppose a service runs on JDK 25 and the team wants to move to JDK 27 to use runtime improvements.

1. Record the JDK 25 vendor, active update release, and current JVM configuration.
2. Open the JDK 27 release notes and consolidated release notes; read both the GA changes and update 27.0.1.1.
3. Search for any removed options in startup scripts, Dockerfiles, deployment manifests, and service configurations. Also check system properties marked deprecated/obsolete.
4. If wanting to use Structured Concurrency or Lazy Constants, open JEP 533/JEP 531, check the API JavaDoc, and note that they are Seventh/Third Preview respectively in JDK 27. Enable preview only if the team accepts tracking changes in future feature releases.
5. If wanting to use the Vector API, read JEP 537 and the incubator module docs; benchmark performance on target hardware and prepare a fallback plan.
6. For G1 and compact object headers changes, run benchmarks and load tests using production-like data, CPU/memory limits, and container configuration.
7. For TLS and JFR, test connections to partner systems and verify diagnostic recordings against security requirements.
8. Run the test suite on JDK 27.0.1.1 from the exact vendor, perform a canary deployment if release processes allow, monitor for errors, and roll out further only after meeting operational criteria.

In this example, JEPs help identify features to evaluate; specifications verify contracts; release notes surface real changes that can impact the system. The final outcome must rest on the tested runtime and distribution.

## 8. Pre-Conclusion Checklist

- [ ] Verified the exact vendor, distribution, full version, and build of the running JDK.
- [ ] Read the release notes for the GA release and every update release in the upgrade span.
- [ ] Reviewed removed features, deprecated/obsolete items, default changes, and compatibility issues.
- [ ] Checked relevant JEPs and confirmed final, preview, or incubator status.
- [ ] Consulted the JLS, JVMS, API Specification, or Tool Specifications appropriate to the change type.
- [ ] Classified source, binary, and behavioral impacts.
- [ ] Verified required preview/module flags and JDK version.
- [ ] Ran builds and tests on the exact target runtime, including relevant security and performance tests.
- [ ] Recorded sources, verification date, update version, results, and remaining risks.

## 9. Official Documentation Sources

- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — major changes, new features, removed components, fixed issues, and differences between Oracle JDK and OpenJDK.
- [Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — consolidated release notes for JDK 27 GA and update releases.
- [Java SE 27 and JDK 27 Specifications](https://docs.oracle.com/en/java/javase/27/docs/specs/index.html) — JLS, JVMS, Java SE API, JDK Tool Specifications, and related specifications.
- [Java SE 27 API Documentation](https://docs.oracle.com/en/java/javase/27/docs/api/index.html) — JavaDoc API documentation for Java SE and JDK 27.
- [JDK Releases](https://ops.java/releases/) — release schedules and support milestones for JDK lines; verify per vendor.
- [The Arrival of Java 27](https://blogs.oracle.com/java/the-arrival-of-java-27) — overview of notable JEPs and improvement areas in JDK 27.
- [JEP Index](https://openjdk.org/jeps/0) — lookup for OpenJDK enhancement proposals.

Because online documentation gets updated, record the verification date and specific JDK version in your project's technical notes. This helps readers distinguish information accurate at evaluation time from details added in subsequent updates.
