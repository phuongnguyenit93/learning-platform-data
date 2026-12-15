# Java 24 in the Java SE Roadmap and the Non-LTS Release Cycle

> **Context:** Java 24 is a Java SE *feature release*, released on **March 18, 2025**. It is a **non-LTS** release. As of **November 29, 2026**, Java 27 is the latest feature release, and Java 25 is the latest LTS release according to the Oracle support roadmap. This lesson uses the historical milestones of Java 24 to derive how to select, test, and upgrade an appropriate JDK **at the present time**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **Java SE**, **JDK**, **feature release**, **update release**, and **LTS**.
2. Place Java 24 accurately within Java's six-month release cadence and understand why Java 24 is not the default choice for long-running production systems today.
3. Identify **standard**, **preview**, **incubator**, **experimental**, or JVM-configuration-dependent features when evaluating a capability introduced in Java 24.
4. Use source, bytecode, and API compatibility information to choose compilation targets, run applications, and plan upgrades.

## 2. Are Java SE 24 and JDK 24 the Same?

| Concept | Meaning | What to Keep in Mind When Using |
|---|---|---|
| **Java SE 24** | Version 24 of the Java Standard Edition platform specification: the language, the JVM, the standard libraries/APIs, and related specifications. | The specification defines the platform's behavior and compatibility contract; it is not a specific installer. |
| **JDK 24** | The development kit and Java runtime environment implementing Java SE 24, including `java`, `javac`, libraries, diagnostic tools, and JDK-specific capabilities. | Vendors may distribute different JDK builds; you should check the build, vendor, and update policy. |
| **Feature release** | A Java release with a new feature version number, such as 24 and then 25, on roughly a six-month cadence. | May add APIs, JVM capabilities, behavior changes, and remove previously announced functionality. |
| **Update release** | An update within the same release family, such as `24.0.1` or `25.0.x`, primarily for bug fixes, security patches, and regressions. | The major feature set does not change; whether updates are still provided depends on the release line and vendor. |
| **LTS** (*Long-Term Support*) | A long-term support commitment for **a specific release** according to a vendor's policy. | It does not mean that non-LTS APIs are lower quality; LTS primarily affects the maintenance lifecycle and deployment decisions. |

Therefore, saying "the application uses Java 24" still leaves out practical details: which JDK **compiles** the application, which version the bytecode targets, which runtime **executes** it, and which **vendor** supplies patches? The same source code can behave differently when JVM flags, operating system, libraries, or runtime versions change.

## 3. Where Does Java 24 Fit in the Java Roadmap?

Since Java 10, the OpenJDK ecosystem has followed a **time-based release schedule**: two feature releases per year, typically in **March** and **September**. A capability that is not ready for one release window can be completed in the next; features do not need to wait years to ship together in a single LTS release.

| Version | Release Date | Oracle Roadmap Classification | Role in the Roadmap |
|---|---|---|---|
| Java 21 | 09/2023 | **LTS** | LTS milestone prior to the Java 22–24 sequence. |
| Java 22 | 03/2024 | Non-LTS | Feature release following Java 21. |
| Java 23 | 09/2024 | Non-LTS | Feature release immediately preceding Java 24. |
| **Java 24** | **18/03/2025** | **Non-LTS** | Milestone that standardized and improved many key capabilities, though Oracle's standard commercial support ran only until 09/2025. |
| **Java 25** | **16/09/2025** | **LTS** | Next LTS milestone; the option with a longer maintenance lifecycle for new projects. |
| Java 26 | 17/03/2026 | Non-LTS | Feature release following Java 25. |
| **Java 27** | **15/09/2026** | **Non-LTS** | Latest feature release at the time of updating this lesson. |
| Java 28 and 29 | Expected 03/2027 and 09/2027 | Expected non-LTS and **LTS** | Future plan, subject to change based on official announcements. |

Two important points are often misunderstood:

- **"Latest" is different from "latest LTS".** On November 29, 2026, the latest feature release is Java 27, whereas the latest LTS release is Java 25.
- **"Non-LTS" is different from "unstable".** Java 24 includes APIs that became final/official; an API's stability must be evaluated by **the status of each individual JEP/API**, not inferred from the LTS label of the entire release.

The release schedule and LTS designations may change in the future; when applying this to a new project, always verify against the [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) and the version page of the JDK vendor you use.

## 4. Why Does Java 24 Being Non-LTS Affect Deployment?

According to the **Oracle Java SE Support Roadmap, updated October 20, 2026**, Java 24 belongs to the **Java 22–24 non-LTS** group and ended **Premier Support in September 2025**. Under Oracle's policy, a non-LTS release is superseded by the next feature release in the standard support track; an LTS release continues receiving maintenance on its own schedule, even as newer feature releases come out.

Implications for technical planning:

1. **Production applications need a clear patch stream.** You should not deploy a new JDK 24 environment merely because it has a convenient API when Oracle's JDK 24 line has already passed its standard support cycle. Prefer a release line that still receives security updates from its vendor—typically **JDK 25 LTS** for new projects if the dependency ecosystem supports it; **JDK 21 LTS** can still be a reasonable choice for systems standardized on that line and still receiving updates.
2. **Evaluating new features still has value.** Engineering teams or library authors can use recent feature releases to validate new APIs/JVM capabilities, then deploy on a version whose support policy meets product requirements.
3. **Support timelines are not identical across vendors.** The milestone above reflects **Oracle JDK policy**, not a shutdown date for every OpenJDK build or a guarantee for every other vendor. Check the specific patch schedule, support offerings, and license terms of the build you actually use.
4. **JDK 24 still running does not mean it is still safe to operate.** An older runtime can start an application normally while lacking bug fixes, security patches, or compatibility updates present in a maintained line.

In the context of a transaction-processing API service, choosing a JDK requires asking: "Who provides patches for this runtime while the system is operating?" before asking "Does it run the feature I want?".

## 5. Java 24 Features: Evaluate Status Capability by Capability

Java 24 is worth studying because many of its features **remain valuable on later JDKs**. However, you must distinguish stabilized APIs from experimental mechanisms. The table below records **the status at the time Java 24 was released**; it does not claim that every preview feature retained the exact same status or syntax in Java 25–27.

| Capability Appearing in Java 24 | JEP | Status in JDK 24 | Practical Meaning Today |
|---|---|---|---|
| **Stream Gatherers** | [JEP 485](https://openjdk.org/jeps/485) | Final/official API | Define custom intermediate `Stream` transformations; can continue to be used on newer JDK lines that include this API. |
| **Class-File API** | [JEP 484](https://openjdk.org/jeps/484) | Final/official API | Parse, generate, and transform class files using a standard API instead of relying entirely on internal JDK APIs. |
| **Synchronize Virtual Threads without Pinning** | [JEP 491](https://openjdk.org/jeps/491) | Official JVM improvement | Reduces cases where virtual threads get pinned to platform threads when blocking inside `synchronized`; still requires measuring performance under real load. |
| **Ahead-of-Time Class Loading & Linking** | [JEP 483](https://openjdk.org/jeps/483) | Official JVM capability | Uses a cache of loaded/linked classes to improve startup; effectiveness depends on configuration, the cache-creation phase, and the application type. |
| **Post-quantum ML-KEM and ML-DSA** | [JEP 496](https://openjdk.org/jeps/496), [JEP 497](https://openjdk.org/jeps/497) | Official cryptographic algorithm implementations | Provides a foundation for building cryptographic solutions resistant to certain quantum-computing threats; requires protocol design, key management, and interoperability testing. |
| **Scoped Values; Structured Concurrency** | [JEP 487](https://openjdk.org/jeps/487), [JEP 499](https://openjdk.org/jeps/499) | Fourth Preview in JDK 24 | Do not assume Java 24 preview APIs/syntax are a stable contract; check status and documentation on the target JDK. |
| **Key Derivation Function API** | [JEP 478](https://openjdk.org/jeps/478) | Preview | Cryptographic feature under evaluation; verify its status in the JDK version used in practice. |
| **Vector API** | [JEP 489](https://openjdk.org/jeps/489) | Ninth Incubator | API may still change; requires verifying modules, configuration, and compatibility. |
| **Compact Object Headers** | [JEP 450](https://openjdk.org/jeps/450) | Experimental | Experimental JVM optimization capability, typically requiring specific flags; do not assume improvements on every workload. |

### Distinguishing Feature Statuses to Avoid Picking the Wrong Technology

- **Final/official API/feature (*final*)**: incorporated into the platform/corresponding JDK release as a final feature; you still need to check the minimum version, compatibility, and usage conditions.
- **Preview**: allows experimentation, feedback, and development before the design is finalized; may change between releases. Compiling/running code that uses preview features must follow the `--enable-preview` rules of **that exact JDK version**.
- **Incubator**: API placed in an incubator module to gather feedback; API names, module names, and presence can change.
- **Experimental/JVM options**: usually intended for performance or feasibility evaluation; you must check enabling flags, support scope, and benchmark results.

**Important example:** JEPs 496 and 497 add ML-KEM/ML-DSA algorithms; this does **not** mean every TLS connection of a Java 24 application automatically becomes "post-quantum". Cipher suite selection, peer support, protocols, and security configurations still need to be verified separately.

In addition to new features, a release can also **remove or warn about** legacy mechanisms. For example, [JEP 486](https://openjdk.org/jeps/486) permanently disabled the ability to enable the Security Manager in JDK 24. Therefore, reading release notes and testing dependent libraries is just as important as learning new APIs; new solutions should not be built around the Security Manager.

## 6. Hands-on Example: Using a Feature Introduced in Java 24 on a Newer LTS JDK

`Stream.gather(...)` and `Gatherers` became official APIs in Java 24. We can learn and use this API on **JDK 25 LTS or a newer JDK that supports it**, rather than forcing the production runtime to stay on Java 24.

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class WindowDemo {
    public static void main(String[] args) {
        var groups = Stream.of(10, 20, 30, 40, 50)
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println(groups); // [[10, 20], [30, 40], [50]]
    }
}
```

Save this as `WindowDemo.java`. On an environment with **JDK 25 or JDK 27** installed, check the versions and compile targeting Java 25:

```bash
java -version
javac -version
javac --release 25 WindowDemo.java
java WindowDemo
javap -verbose WindowDemo
```

The main output of the program is `[[10, 20], [30, 40], [50]]`. In the `javap -verbose` output, a class compiled with `--release 25` has **major version 69**. If the code uses `Gatherers` and you replace it with `javac --release 21 WindowDemo.java`, compilation will **fail** because this API does not exist in Java 21. From this we can see that:

1. **The compile-time JDK**, **the target API/bytecode version** (`--release`), and **the runtime JDK** are three related but distinct choices.
2. `--release N` checks the language level, available platform APIs, and target bytecode format; it cannot "backport" new Java 24 APIs to Java 21.
3. Bytecode produced for Java 25 (major 69) cannot run directly on a Java 21 JVM. Conversely, newer JVMs can generally load older bytecode versions within the range supported by the specification, though libraries and actual runtime behavior still require testing.

> **Note on preview features:** Do not use `--enable-preview` on JDK 27 expecting to compile a JDK 24 preview feature unchanged. Preview is scoped to **the specific release being compiled/run**; when upgrading JDKs, re-check the API, syntax, and JEP of the target version.

## 7. Choosing a JDK Version for Practical Scenarios

| Scenario | Appropriate Decision | What to Verify |
|---|---|---|
| New web/backend project needing Stream Gatherers and long-term operation | Evaluate **a patched JDK 25 LTS** instead of deploying a new JDK 24 environment. | Frameworks, build plugins, container base images, drivers, libraries, and vendor policies. |
| Service already on JDK 21 LTS and not yet needing new APIs | Continue with **a supported JDK 21**, install appropriate updates, and plan JDK 25 testing. | Security patches, operational compatibility, and upgrade cost. |
| Library that must support Java 21 users | Compile and test compatibility with `--release 21`; do not directly use APIs introduced in 24 in shared code. | CI on the minimum runtime and higher runtimes, transitive dependencies, published bytecode. |
| Virtual-thread system bottlenecked around `synchronized` | Evaluate the JEP 491 improvement on a supported JDK line, measuring throughput, latency, and lock profiles. | Other pinning sources (if any), native libraries, real load profiles. |
| Prototype using Scoped Values or Structured Concurrency preview in JDK 24 | Review the design and API on the target JDK before moving to production. | JEP status in the new version, API signature changes, and preview-enabling rules. |
| Bytecode manipulation tools or cryptographic applications | Consider Class-File API or ML-KEM/ML-DSA based on actual requirements rather than defaulting to legacy libraries/internal mechanisms. | Class-file compatibility, cryptographic providers, protocol standards, and integration testing. |

### A Concise, Repeatable Upgrade Workflow

1. **Establish the baseline:** record the build, test, and runtime JDKs; dependency versions, operating systems, containers, JVM flags, and update policies.
2. **Choose a maintained target JDK:** for LTS needs, consider Java 25 and vendor support timelines. Keep the minimum version the product genuinely requires rather than upgrading merely to bump a version number.
3. **Check compatibility:** run CI, unit/integration/regression tests, analyze dependencies with `jdeps`, check deprecated APIs with `jdeprscan`; read *removed/deprecated/behavioral* changes in the release notes of intermediate versions.
4. **Verify features by status:** confirm whether final APIs exist in the target version, how preview/incubator features changed, and whether JVM flags remain valid; for AOT, virtual threads, and GC, measure on real workloads.
5. **Roll out in stages:** test in staging, optionally canary, observe memory, latency, CPU, and application errors, and prepare a rollback path to a verified runtime.

### Misconceptions to Avoid

- "Java 24 is non-LTS, so **every API** in Java 24 is experimental" → **False**: `Stream Gatherers` and `Class-File API` are final as of Java 24.
- "Java 24 ending Premier Support means **every build** of Java 24 stops running or every vendor stops supporting it on the same day" → **False**: technical execution must be distinguished from the lifecycle and support terms of each build.
- "JDK 27 is the newest, so it is always best for every production workload" → **Insufficient basis**: stability, compatibility, compliance, and maintenance lifecycle determine the choice.
- "`--release 21` lets you use Java 24 APIs while still running on Java 21" → **False**: the compiler restricts APIs to those of the target version.

## 8. Self-Check Questions

1. **Why is Java 24 still a technical milestone worth studying even though it is no longer in Oracle's standard Premier Support cycle?** Hint: distinguish when an API becomes final from the lifespan of a specific runtime release.
2. **If a team needs `Gatherers` but customers only run JDK 21, what are the options?** Hint: raise the runtime baseline, write a Java 21-compatible alternative, or separate code by supported version.
3. **Why can't you conclude that "network connections are automatically quantum-safe" just because the JDK includes ML-KEM/ML-DSA?** Hint: distinguish available algorithms from the protocols and configurations that use them.
4. **If a Structured Concurrency example written for Java 24 fails to compile on JDK 27, what is the proper way to handle it?** Hint: check the JEP/API status in the target version, update to the current API, and re-test.

## 9. Official References and Effective Dates

- [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), released **March 18, 2025**: confirms the release date, JEPs in JDK 24, preview/incubator/experimental status, and compatibility changes.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), **updated October 20, 2026**, checked on **November 29, 2026**: non-LTS/LTS classification, Java 24 support through 09/2025, Java 25 LTS, and the subsequent release roadmap. **These dates apply to Oracle products under the terms stated on the source page.**
- [Oracle — Java JDK License FAQ](https://www.oracle.com/java/technologies/javase/jdk-faqs.html): distinguishes Oracle JDK/OpenJDK licenses and warns against inferring usage rights or patch entitlement solely from a version number.
- [OpenJDK — JEP 322: Time-Based Release Versioning](https://openjdk.org/jeps/322): foundation of the version-numbering and time-based release model.
- [Oracle — Java SE 24 API Documentation](https://docs.oracle.com/en/java/javase/24/docs/api/): verify the exact APIs present in Java 24; cross-check the API documentation of **the JDK actually in use** when upgrading.

**Practical takeaway:** Treat Java 24 as an important milestone in the evolution of Java SE, learn the improvements that became final at that milestone, and choose a **supported, security-patched, and application-compatible JDK** for deployment today.
