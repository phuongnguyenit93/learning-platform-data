# Distinguishing Standard, Preview, and Incubator Features

When reading Java 26 documentation, you will encounter labels such as *Fourth Preview*, *Second Preview*, and *Eleventh Incubator*. These labels indicate the stability level and usage requirements of each feature. They do not mean the JDK release itself is unofficial: JDK 26 is already a GA release, yet inside that release there are still features under active experimentation.

The scope of this lesson is feature status in JDK 26, while updating the lifecycle status through JDK 27 — the latest Java release as of November 27, 2026. JDK 25 is currently the latest LTS release. Therefore, when choosing an API for a project, check both the target JDK version and the current status of the JEP.

## 1. Distinguishing Release Status from Feature Status

JDK 26 GA means Oracle/OpenJDK has released the JDK 26 distribution for general use. That does not turn every feature packaged inside JDK 26 into a stable API. A single release can simultaneously contain:

- Finalized features supported as a stable part of the platform or JDK.
- Preview features: specified and implemented sufficiently for trial use, yet still subject to change or withdrawal.
- Incubator APIs: APIs undergoing experimentation via a separate module, which may change design or be removed.

In everyday conversation, people sometimes refer to finalized features as "official." However, "official" is not a precise JEP lifecycle label. In this lesson, the term **final / stable** refers to features that no longer carry Preview or Incubator status in the release being examined. A finalized JEP also does not necessarily introduce a Java SE API: some JEPs modify the JVM, garbage collector, or JDK tools.

## 2. Three Statuses to Recognize

| Criterion | Final / Stable | Preview | Incubator |
| --- | --- | --- | --- |
| Purpose | Deliver a completed feature for general use | Allow the community to try a specified and implemented design and provide feedback | Expose an API or tool not yet stable enough for early evaluation |
| Typical Scope | Language, Java SE API, JDK API, JVM, or tooling | Language features, JVM, or preview APIs | JDK APIs and tools in an incubator module |
| Status | Final in that release | Provisional; may continue previewing, become final, or be withdrawn | Provisional; may change, become final, or be removed |
| How to Enable | Used like a normal feature, per JDK version requirements | Must be enabled at both compile time and runtime using `--enable-preview` | Must add the module to the module graph, typically via `--add-modules` |
| Upgrade Risk | Lower; compatibility changes between JDK versions must still be checked | Code depending on preview is tied to the exact compiled Java version | Module name, package, API signatures, or behavior may change between JDK versions |
| Appropriate Use | Standard applications and libraries | Controlled experimentation, design evaluation, and upgrade preparation | API evaluation, benchmarking, and proofs of concept |

### Final Features

Final features do not require preview flags. If it is a Java SE API, the API has become a stable part of the Java SE specification in the corresponding release. If it is a JVM or JDK tool improvement, it can be a stable feature of the JDK release without being a Java SE API.

Examples in JDK 26:

- **JEP 517 — HTTP/3 for the HTTP Client API:** adds HTTP/3 support to the HTTP Client API. The Release Notes do not label this JEP as Preview or Incubator.
- **JEP 522 — G1 GC: Improve Throughput by Reducing Synchronization:** reduces synchronization between application threads and GC threads to improve G1 throughput.
- **JEP 516 — Ahead-of-Time Object Caching with Any GC:** extends the AOT object cache to work with different garbage collectors, including ZGC.

These are examples of finalized features in JDK 26. They do not require `--enable-preview`. Even so, you must still check API documentation, platform conditions, and compatibility notes when upgrading the JDK.

### Preview Features

A preview feature has a design and implementation complete enough for the community to evaluate in real-world scenarios, but is not yet committed as final. After one or more preview rounds, a feature may be refined and finalized, continue previewing, or be withdrawn from the JDK.

In JDK 26, there are four representative preview JEPs:

| JEP in JDK 26 | Feature | Preview Round |
| --- | --- | --- |
| JEP 530 | Primitive Types in Patterns, `instanceof`, and `switch` | Fourth |
| JEP 526 | Lazy Constants | Second |
| JEP 525 | Structured Concurrency | Sixth |
| JEP 524 | PEM Encodings of Cryptographic Objects | Second |

For example, Primitive Types in Patterns extends pattern matching to support primitive types in pattern, `instanceof`, and `switch` contexts. Despite being previewed multiple times, this feature remains in preview in JDK 26; the number of preview rounds does not automatically make it a stable API.

To try a Java 26 preview feature, use JDK 26 for both compiling and running:

```bash
# Compile code using a Java 26 preview feature
javac --enable-preview --release 26 -d out src/Main.java

# Run with JDK 26 and enable preview at runtime
java --enable-preview -cp out Main
```

Both steps require `--enable-preview`. Enabling it only in the compiler or only at runtime is insufficient. This flag enables the preview feature set of the current release; there is no mechanism to selectively enable a single preview feature.

A class file using a Java 26 preview feature is tied to Java 26. It cannot be loaded by a different Java release, even if the newer release also enables `--enable-preview`. When moving to a new JDK, read the corresponding JEP, update the code for the new preview version, and recompile.

### Incubator APIs

Incubator is primarily meant for JDK APIs and tools that need additional testing time before finalizing their design. Incubator modules typically carry the `jdk.incubator.` prefix. They belong to the JDK scope rather than standard Java SE APIs; the module's API documentation explicitly states its incubating status.

An example in Java 26 is **JEP 529 — Vector API (Eleventh Incubator)**. The Vector API enables expressing computations in vector/SIMD form so the JVM can compile them into appropriate vector instructions on supported CPUs. The API resides in the `jdk.incubator.vector` module and remains explicitly marked as incubating in the Java 26 API Specification.

For programs running on the classpath, the module must be added at both compile time and runtime:

```bash
# Compile code using the Vector API in JDK 26
javac --add-modules jdk.incubator.vector -d out src/Main.java

# Run and add the incubator module to the module graph
java --add-modules jdk.incubator.vector -cp out Main
```

If the application is a named module, declare the dependency in `module-info.java`:

```java
module com.example.app {
    requires jdk.incubator.vector;
}
```

`--add-modules` and `--enable-preview` solve two different tasks. The Vector API in Java 26 is an incubator API, so it requires the incubator module; do not enable preview merely because the API is not yet final. During compilation or execution, the JDK may emit an incubator warning — a signal worth noting when assessing upgrade risks.

## 3. Status of Java 26 Features When Moving to Java 27

A feature can remain in provisional status across multiple JDK releases. According to the JDK 27 Release Notes, the following features are still not final:

| Feature | Status in JDK 26 | Status in JDK 27 |
| --- | --- | --- |
| Primitive Types in Patterns, `instanceof`, and `switch` | JEP 530 — 4th Preview | JEP 532 — 5th Preview |
| Lazy Constants | JEP 526 — 2nd Preview | JEP 531 — 3rd Preview |
| Structured Concurrency | JEP 525 — 6th Preview | JEP 533 — 7th Preview |
| PEM Encodings of Cryptographic Objects | JEP 524 — 2nd Preview | JEP 538 — 3rd Preview |
| Vector API | JEP 529 — 11th Incubator | JEP 537 — 12th Incubator |

This shows that you should not infer "having previewed many times means it will soon be final." Status only changes when the JEP and the new release's documentation confirm it. If a project upgrades from Java 26 to Java 27, review both the JEP numbers and API signatures; do not assume Java 26 preview or incubator code will work unchanged on Java 27.

## 4. Choosing the Appropriate Status for a Project

- **Production applications or public libraries:** prefer finalized APIs. For preview or incubator features, only adopt them if the team accepts the cost of updates, compatibility testing, and potentially replacing the API.
- **Evaluating a new language or API design:** preview is suitable for testing on the exact target JDK. Set preview flags explicitly in build and runtime configurations; do not leave flags only on a developer's local machine.
- **Experimenting with new performance APIs or tools:** incubator is suitable for benchmarks and proofs of concept. Package the required module, test on target CPU architectures, and prepare an alternative if the API changes or is removed.
- **Upgrading the JDK:** inspect the Release Notes, JEPs, and API Specifications of both the current and target versions. Re-verify compiler flags, runtime flags, module requirements, and dependent libraries.

A short verification workflow before using a new feature:

1. Identify the actual JDK of the compiler and runtime using `javac --version` and `java --version`.
2. Look up the feature's JEP and check its label in the Release Notes for the exact JDK version.
3. If it is Preview, enable `--enable-preview` at both compile time and runtime, and pin the corresponding JDK.
4. If it is Incubator, identify the `jdk.incubator.*` module and add the module in both build and runtime environments.
5. Before releasing or upgrading, re-test on the target JDK and confirm whether the feature has become final or remains provisional.

## 5. Takeaways

- **JDK GA** confirms that the JDK release is published; it does not confirm that every feature inside is final.
- **Preview** is a feature specified and implemented for feedback; enable with `--enable-preview` at both compile time and runtime.
- **Incubator** is an experimental JDK API/tool in a separate module; add the module with `--add-modules`.
- **Final** is the appropriate status for building long-term dependencies by default. You must still consider Java SE vs. JDK scope and minimum version requirements.
- The number of preview/incubator rounds is merely iteration history, not a guarantee that the next round will be final.

## References

- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html) — list of JEPs and feature statuses for Java 26.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — verify preview and incubator features continuing in Java 27.
- [Java Language Changes Summary, Java SE 26](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-summary.html) — distinguish permanent and preview language changes.
- [Java SE 26 API Specification Overview](https://docs.oracle.com/en/java/javase/26/docs/api/overview-summary.html) — distinguish Java SE APIs in `java.*` modules from JDK APIs in `jdk.*` modules.
- [Java Virtual Machine Specification, Java SE 26 — Preview Features](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-1.html) — preview enablement rules and class file compatibility limits.
- [The `javac` Command, JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html) — `--enable-preview`, `--release`, and `--add-modules` options.
- [Package `jdk.incubator.vector`, Java SE 26 & JDK 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — incubator status and the Vector API.
- [JEP 11 — Incubator Modules](https://openjdk.org/jeps/11) and [JEP 12 — Preview Features](https://openjdk.org/jeps/12) — lifecycle mechanisms for incubator and preview features.
