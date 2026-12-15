# Distinguishing Java SE 24, JDK 24, OpenJDK, and JDK Distributions

> **Lesson Scope — Java 24 Overview.** This lesson distinguishes between **the platform specification**, **the development kit**, **the open-source project**, and **vendor-distributed JDK packages**. Lifecycle details are framed in the context of **November 29, 2026** to avoid choosing a JDK that has stopped receiving updates for new projects.

## 1. Why Distinguish These Four Concepts?

An engineering team might say: "The project uses Java 24", "Install OpenJDK 24", or "Switch to Temurin 24". Those three statements do not provide the same level of detail:

- **Java 24** usually refers to the language/platform version level that the application targets.
- **JDK 24** refers to the development kit and runtime environment carrying *feature release* version 24.
- **OpenJDK** refers to the open-source development project for the JDK; in a download context, it can also refer to a JDK build compiled from OpenJDK source code.
- **Temurin 24**, **Oracle JDK 24**, or another JDK 24 build additionally specifies **who packages and distributes it**, along with licensing terms, supported platforms, and update schedules.

To select the right tooling, you need to answer four separate questions: **which Java standard does the application require, which JDK compiles it, which distribution runs it, and does that build still receive patches?**

## 2. Java SE 24: The Platform Specification

**Java Platform, Standard Edition 24 (Java SE 24)** is **the specification suite** defining the components and conforming behavior of the Java SE platform version 24. Standardized under **JSR 399**, it covers requirements for the Java programming language, the Java Virtual Machine (JVM), and the Java SE libraries/APIs.

Because it is a **standard**, Java SE 24 is neither an installer nor a vendor name. For example:

- Language syntax is defined in the *Java Language Specification*.
- The `.class` file format, bytecode execution model, and many JVM rules are defined in the *Java Virtual Machine Specification*.
- Standard APIs, such as `java.lang`, `java.util`, and `java.util.stream`, are described in the Java SE API Specification.

Any JDK build claiming Java SE 24 compatibility must satisfy the corresponding requirements; conformance testing uses the **Java Compatibility Kit (JCK)**, commonly referred to as the Java SE **TCK**. You should not assume every product labeled "Java 24" has been tested identically; read the vendor's compatibility statement.

**Important distinction:** "An API exists in a JDK build" does not automatically mean "the API belongs to the Java SE specification." A JDK also ships tools, APIs, and implementation options outside the standard Java SE API set.

## 3. JDK 24: The Environment to Develop and Run Java 24

**Java Development Kit 24 (JDK 24)** is the software bundle containing the **Java runtime environment** and **development tools**. JSR 399 designates **JDK version 24** as the *reference implementation* of Java SE 24; the JDK project in the OpenJDK community develops the source code for this implementation.

Commonly used components in a JDK 24 installation:

| Tool / Component | Practical Role |
| --- | --- |
| `java` and the JVM | Launches applications and executes bytecode according to the Java model |
| `javac` | Compiles `.java` source code into `.class` files |
| Java SE libraries | Provides standard APIs to applications |
| `jar` | Packages and manipulates JAR files |
| `jlink` | Builds a custom runtime image containing only required modules |
| `jpackage` | Creates native application installers for supported platforms |
| `jdeps`, `jcmd`, `jfr` | Analyzes dependencies, diagnoses issues, and monitors runtime behavior |

Accordingly, when developing Java applications on modern JDKs, **installing the JDK is sufficient to compile and run basic programs**. When distributing an application, a team can ship a trimmed runtime image built with `jlink` or an application package built with `jpackage`; there is no need to assume users must install a standalone JRE.

The name "JDK 24" only identifies the **feature release line**; it does not specify the exact vendor, patch number, CPU architecture, or support policy. A concrete build may carry a version such as `24.0.2`.

## 4. OpenJDK: Project and Source Code, Not a Single Vendor

**OpenJDK** is the open-source community/project where the JDK source code is developed and maintained. Many companies, contributors, and projects can use this source code to produce JDK builds that run across different operating systems, architectures, and deployment environments.

Large portions of the OpenJDK source code are released under **GPL version 2 with the Classpath Exception** (along with component-specific terms). This **does not mean every JDK package distributed by every vendor carries the exact same license**: the licenses for the *source code*, *binary package*, and *commercial support services* must be reviewed separately.

In technical documentation, "OpenJDK 24" can mean either of two things:

1. **The JDK 24 source code / project** within OpenJDK.
2. **A binary build compiled from OpenJDK 24**, provided by a specific party.

Therefore, saying "we use OpenJDK" is **not enough to identify the exact deployment artifact**. You must also record **the distributor, full version, platform, and download source**.

### Relationship Between the Four Concepts

```mermaid
flowchart TD
    A["Java SE 24<br/>JSR 399 Specification"]
    B["JDK 24<br/>Runtime and Tools<br/>(includes Reference Implementation)"]
    C["OpenJDK<br/>JDK Project and Source Code"]
    D["JDK 24 Distributions<br/>Oracle JDK, Temurin, ..."]
    A -->|"Defines compatible behavior"| B
    C -->|"Provides source code to build"| B
    C -->|"Used as base for builds and packaging"| D
    D -.->|"Can be tested for JCK/TCK compatibility"| A
```

The diagram shows that **"the standard" differs from "the installed product"**: applications rely on Java SE behavior; engineering teams select a specific JDK and distribution to compile, test, and deploy.

## 5. What Is a JDK Distribution? Where Do Choices Differ?

A **JDK distribution** is a set of binaries built, tested, and packaged by a vendor for one or more operating systems, CPUs, and installation methods. Distributions can be based on the same OpenJDK codebase and target the same Java SE version, yet **they are not necessarily bit-for-bit identical or governed by the same support policy**.

| Example | Accurate Understanding | What to Check |
| --- | --- | --- |
| **Oracle JDK** | JDK distribution released by Oracle | License applicable **to the exact line and update release**; support roadmap |
| **Oracle OpenJDK builds** | OpenJDK binary builds released by Oracle under an open-source license | Currently community-maintained versions and update availability window |
| **Eclipse Temurin (Adoptium)** | JDK builds compiled from OpenJDK and tested for compatibility and AQAvit | Released versions and OS/CPU targets, end-of-service-life schedule |
| **Amazon Corretto, Azul Zulu, BellSoft Liberica, ...** | Other JDK lines packaged and maintained by respective vendors | Supported OSes, compatibility certifications, JVM/configuration, licensing, support, and security updates |

*These are examples of JDK product lines; listing them does not imply that each vendor still releases or supports JDK 24 at the time you read this.*

Factors you **must not infer solely from the number "24"**:

- **Security patches:** `24` and `24.0.2` are not at the same patch level; an older package may contain vulnerabilities fixed in a later one.
- **Lifecycle:** non-LTS releases typically have a short patch window; vendor support schedules differ.
- **Licensing and redistribution:** for instance, Oracle JDK 24 falls under the **Oracle No-Fee Terms and Conditions (NFTC)**; Oracle OpenJDK builds fall under GPLv2 with the Classpath Exception. Always read the terms tied to the actual package.
- **Platform and runtime:** OS/architecture support, CA certificates, cryptographic providers, default settings, packaging tools, and technical support can vary.
- **JVM options:** `-X`/`-XX` flags and internal APIs are usually runtime implementation details, not Java SE stability guarantees.

**Java SE compatibility** enables standard Java code to behave predictably; it does not replace **testing the actual application** on the exact JDK distribution that will run in production.

## 6. Checking Which JDK Is Actually Used on a Machine

Suppose a machine has multiple JDKs installed. The `java` and `javac` commands might come from **two different directories** due to `PATH` or IDE/build-tool settings. You should therefore verify the **runtime**, **compiler**, and **vendor**.

### Step 1 — Inspect Runtime and Compiler Versions

```sh
java --version
javac --version
```

For JDK 24, both should report **feature version 24** if you intend to compile and run with JDK 24. The first line of `java --version` may include build/vendor details, though **the output format varies** across distributions.

### Step 2 — Inspect Runtime Properties

```sh
java -XshowSettings:properties -version
```

In the output, look for these properties:

| Property | Meaning |
| --- | --- |
| `java.version` | Java runtime version, including update number if present |
| `java.vendor` | Runtime vendor |
| `java.home` | Installation directory of the running runtime |
| `java.vm.name` | JVM implementation name |
| `java.vm.vendor` | JVM vendor |
| `os.arch` | Architecture detected by the runtime |

These properties answer **which package is currently running**, while verifying **whether that package is still supported** still requires checking the vendor's site.

### Step 3 — Check Executable Locations and Build Configuration

```sh
# Linux/macOS
command -v java
command -v javac

# Windows (PowerShell or Command Prompt)
where.exe java
where.exe javac
```

In IDEs, Gradle, or Maven, also check the **project JDK**, **build-execution JDK**, and **deployment runtime JDK**. `JAVA_HOME` helps select a JDK, but **it does not guarantee every tool uses the same path** if overrides are configured.

### Step 4 — Run Java Code to Confirm the Runtime

Save `JdkIdentity.java`:

```java
public final class JdkIdentity {
    public static void main(String[] args) {
        System.out.println("Java feature = " + Runtime.version().feature());
        System.out.println("Runtime version = " + Runtime.version());
        System.out.println("Vendor = " + System.getProperty("java.vendor"));
        System.out.println("VM = " + System.getProperty("java.vm.name"));
        System.out.println("Java home = " + System.getProperty("java.home"));
    }
}
```

Compile and run with the selected JDK:

```sh
javac JdkIdentity.java
java JdkIdentity
```

When run on JDK 24, `Java feature = 24`. The `Vendor` value depends on the actual distribution; **do not hard-code vendor strings to determine Java SE compatibility**.

## 7. Distinguishing Compilation Version from Runtime Version

Example: the development team **has JDK 24 installed**, but the application must **run on JDK 21**.

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, Java!");
    }
}
```

Compile with JDK 24's `javac`, while constraining language level, bytecode, and APIs to Java 21:

```sh
javac --release 21 Hello.java
```

The `--release 21` flag is preferable to merely lowering `-source` and `-target` because it simultaneously restricts **the standard APIs that can be used**. After compiling, **run tests on the target environment's actual JDK 21**; `--release` cannot check third-party libraries, JNI, security settings, or operational differences.

Conversely, compiling with JDK 24 defaults can produce class files using **class-file major version 68**, corresponding to Java 24; JDK 21 cannot load class files of that version. That explains why "compiled cleanly on JDK 24" **is not sufficient to conclude the application runs on an older runtime**.

## 8. Which Java 24 Features Are Standard and Which Depend on the JDK?

Within Java 24, **each feature must be evaluated at its actual release status**, rather than lumping every JEP together as a "stable Java SE API":

| Category | Examples in JDK 24 | How to Evaluate When Adopting |
| --- | --- | --- |
| **Standardized APIs** | **Stream Gatherers (JEP 485)**, **Class-File API (JEP 484)** | Can be used as official APIs of the standardized release; check behavior when setting a lower `--release` |
| **Runtime/JVM improvements** | Reducing virtual-thread *pinning* when using `synchronized` (**JEP 491**) | Measure performance and behavior on the actual JDK/JVM; do not treat JVM internals as a Java SE API |
| **JDK-tied capabilities/tools** | AOT Class Loading & Linking (**JEP 483**) | Check options, cache-generation workflows, and support levels on the deployed JDK; later JDKs may change the workflow |
| **Cryptographic algorithms and providers** | ML-KEM (**JEP 496**), ML-DSA (**JEP 497**) | Check available algorithms/providers, security configurations, and interoperability with external systems |
| **Preview / incubator** | APIs/features explicitly marked *preview* or *incubator* in release documentation | Do not assume they are final APIs; compilation/runtime requirements and change risk differ from finalized features |

It is essential to **distinguish the origin of a feature**:

- **The Java SE 24 specification** defines the standard compliance baseline.
- **JDK/OpenJDK 24** provides the concrete implementation and many operational tools.
- **The JDK distribution** determines the packages, patches, support schedule, and environment details you run.

An API finalized in Java 24 does not become "unusable" when Java 24 reaches end of support. Typically, you can use that API in **a newer maintained Java line**, after verifying compatibility and feature status in the target version.

## 9. Java 24 Support Status and Present-Day Choices

**Java 24 launched on March 18, 2025 and is a *non-LTS* release.** The regular update cycle for the Java 24 line ended around **September 2025** on Oracle's roadmap; **Eclipse Temurin 24** has also been marked **EOSL** by Adoptium (end of service life, with no further builds planned). This remains true as of **November 29, 2026**.

Therefore:

- **To study APIs and behaviors introduced in Java 24:** you can use JDK 24 in an isolated test environment, understanding that the line is outdated and requires controlled download sources.
- **To build long-lived services:** prefer **an LTS JDK line still receiving patches**, such as **Java 25 LTS** at the time of writing, and choose a vendor whose commitments fit your organization's OS, architecture, security policies, and deployment model.
- **If forced to remain on Java 24:** independently confirm whether any vendor provides **patches and support under a specific contract**; never infer from a build still being downloadable that it is still maintained.

The lifecycle of a **Java release line** and the lifecycle of a **vendor package** are two separate pieces of information; record both in operational documentation.

## 10. Three Scenarios for Applying the Right Concept

**Scenario A — "The project requires Java SE 24."** This is a **platform/API version** constraint. Identify which Java 24 features the code requires, select a compatible JDK implementation, and then consider running on a newer supported JDK if the application and libraries allow.

**Scenario B — "Both dev and production already have JDK 24 installed."** Differences in vendor, patch number, JVM settings, and certificate stores can still exist. Verify the **full version string, vendor, OS/CPU, security configuration locks, and patch level**; run integration tests on the exact image to be deployed.

**Scenario C — "Switching from Oracle JDK to Temurin on the same version 24."** Standard API usage does not require rewriting code just because the vendor changed, yet you still must **test compatibility, performance, TLS/cryptography, native libraries, JVM flags, and license terms**. At the same time, address the larger issue: **JDK 24 is already out of standard maintenance**, so planning an upgrade to a supported version should take priority.

## 11. Checklist for a Reproducible JDK Selection

Before locking down a development or production setup, document:

1. **Target Java level:** compilation target (e.g., `--release 21`), required APIs, and whether any preview/incubator features are used.
2. **Vendor and artifact:** distribution name, full JDK version down to patch/build, OS, CPU, checksum/signature, and official download source.
3. **Support:** LTS or non-LTS line, end-of-updates date, security patch scope, and vendor support entitlement.
4. **Compliance and legal:** Java SE compatibility/JCK statements and **license terms of the exact binary**.
5. **Testing:** unit/integration tests, startup, GC, virtual threads, TLS/crypto providers, JNI, containers, and any JVM flags used.
6. **Reproducibility:** align JDKs across IDE, CI, builds, and production; pin artifacts/containers by version, with update and rollback procedures.

In technical reports, a clearer description than "uses Java 24" is:

> "Source compiled with `--release 21`; CI uses vendor X's JDK 25 LTS at build version Y; production runs the same tested build line on platform Z."

This is a **reporting template**; X/Y/Z must come from actual system data rather than placeholder defaults.

## Official References

- [JSR 399 — Java SE 24](https://jcp.org/en/jsr/detail?id=399): specification scope and the JDK 24 reference implementation.
- [Oracle — JDK 24 Installation Guide](https://docs.oracle.com/en/java/javase/24/install/): JDK 24 components and installation.
- [Oracle — `javac` in JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html): the `--release` option and compatible compilation.
- [Oracle — `java` in JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): runtime behavior, `-XshowSettings`, and differences between standard and implementation options.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): LTS/non-LTS support roadmap.
- [Oracle — JDK Licensing FAQs](https://www.oracle.com/java/technologies/javase/jdk-faqs.html): distinguishing Oracle JDK and Oracle OpenJDK licenses by version.
- [Eclipse Adoptium — Temurin Support](https://adoptium.net/support/): release schedule, EOSL status, and maintained lines.
- [Eclipse Adoptium — Secure Software Development Practices](https://adoptium.net/docs/secure-software): Java compatibility/JCK and AQAvit testing.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html): feature status and differences among final, preview, and incubator features.
