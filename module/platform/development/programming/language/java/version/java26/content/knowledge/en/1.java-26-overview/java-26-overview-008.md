# How to Read Specifications, API Docs, and Compatibility Notes

When learning a Java change, you need to answer three questions: which document specifies the official behavior, what stability level the feature holds, and how that change affects source code, bytecode, and runtime behavior. An introductory article or a runnable snippet is not enough to conclude that an API is already stable, present in every JDK distribution, or safe to upgrade to.

For Java 26, use documentation versioned `26` to establish what this release includes. Then check the current release documentation to see whether the feature's status has changed. As of 2026-11-27, Java 27 is the current feature release; Java 26 passed its September 2026 end-of-support milestone in the published support schedule. Actual update policies depend on the JDK vendor and the organization's support contracts. Thus, Java 26 documentation is appropriate for accurately understanding what Java 26 provided, but does not automatically prove a Java 26 runtime remains a supported choice for production. [JDK Releases and Support Timeline](https://ops.java/releases/?lang=en) · [JDK 26 Documentation](https://docs.oracle.com/en/java/javase/26/docs/) · [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html).

## 1. Choosing the Right Source for the Question

Java has multiple document types because each answers a different set of questions. Select the document based on what needs verification rather than simply searching for a post mentioning the feature name.

| Need to Verify | Document to Read | Primary Scope |
|---|---|---|
| Syntax, data types, type conversions, variable scope, pattern matching, `switch`, compilation rules | **Java Language Specification (JLS)** | Semantics and rules of the Java language. |
| `.class` format, bytecode, class verification, loading, linking, initialization, JVM instructions | **Java Virtual Machine Specification (JVMS)** | Contract at the virtual machine and class file level. |
| Signatures, parameters, return values, exceptions, and behavior of classes or methods | **Java SE API Specification** | Standard API contract of the Java SE platform. |
| APIs present only in specific JDKs, diagnostic, management, or deployment tools | **JDK API Specification** and **Tool Specifications** | JDK-specific APIs and tools; not necessarily present in every Java SE implementation. |
| Design motivation, scope, alternatives, and lifecycle of a feature | **JDK Enhancement Proposal (JEP)** | Design context and proposal status. |
| Changes per release, added/removed/deprecated APIs, changed JVM options, known issues | **Release Notes** | Changes to pay attention to when using or upgrading the JDK. |
| Steps to upgrade applications, libraries, and tools | **JDK Migration Guide** | Process for checking and mitigating risks when changing versions. |
| Detailed specification or API changes between two releases | **Platform Specification**, API diff appendices, and **CSR** | Cross-checking reviewed changes for a release. |

The [Java SE 26 & JDK 26 Specifications](https://docs.oracle.com/en/java/javase/26/docs/specs/index.html) page is a useful entry point: it links JLS, JVMS, API Specification, Tool Specifications, and related format specifications. For a platform change, the Platform Specification specifies standard content; release notes supplement practical changes and compatibility concerns. These two sources complement each other. Release notes do not replace the full specification.

### How Do JLS, JVMS, and API Specification Differ?

- **JLS** describes the language developers write: expressions, statements, types, overloading, patterns, type-checking rules, and execution semantics. For example, when you need to know whether a primitive pattern is valid in a `switch` context, consult the JLS of the exact release and corresponding language update documents.
- **JVMS** describes how the virtual machine handles class files: class file structure, bytecode, verification, loading, linking, initialization, and runtime data areas. When you need to understand why a class file cannot be loaded by a particular runtime, check the class file version and rules in the JVMS.
- **Java SE API Specification** describes the contract application code can call. An API can be documented in Javadoc without changing language syntax; conversely, a JLS change does not necessarily add classes or methods.

A practical rule of thumb is: use JLS to verify what is valid in source code, JVMS to verify what happens to class files and the virtual machine, and API Specification to verify the contract when calling libraries. Do not infer something from a document belonging to a different layer.

### Distinguishing Java SE APIs and JDK APIs

In API Docs, look at the module name before relying on a class or method. Modules starting with `java` generally contain Java SE APIs; modules starting with `jdk` contain JDK-specific APIs and do not necessarily exist in every Java SE implementation. This distinction matters when an application needs to run across multiple JDK vendors.

Examples:

- `java.net.http` contains the HTTP Client and WebSocket APIs. This is a Java SE API.
- `jdk.incubator.vector` contains the Vector API in incubator status. The module name indicates this is a JDK-specific API currently in experimentation.

Therefore, do not conclude an API is standard Java SE merely because it appears in the JDK API Docs. Check the module, package, preview/incubator status, and documentation of the runtime vendor your application will use. [Java 26 API Overview](https://docs.oracle.com/en/java/javase/26/docs/api/index.html).

## 2. Process for Reading a Java Change

You can apply the following process to HTTP/3, pattern matching, Structured Concurrency, Vector API, security APIs, or JVM changes.

1. **Pin the version and vendor.** Explicitly note whether the JDK being read is 26, 27, or another version; distinguish the Java SE version from update numbers such as `27.0.1.1`. If an issue is implementation-dependent, also record the vendor, OS, and CPU architecture.
2. **Read the corresponding section in Release Notes.** Identify whether the change affects language, libraries, security, tooling, or JVM. Also read Important Changes, Removed, Deprecated, Known Issues, and Differences Between Oracle JDK and OpenJDK if relevant.
3. **Open the linked JEP.** Read the motivation, scope, limitations, alternatives, and status. A JEP explains the design; a JEP being proposed or accepted does not by itself prove the feature is included in a released JDK.
4. **Cross-check normative specifications.** For language changes, read the JLS and Java Language Updates. For API changes, open the exact module and class in API Docs. For bytecode or runtime, read JVMS and Tool Specifications.
5. **Check feature status.** Look for Preview, Incubator, Deprecated, or Removed labels; check which release introduced the feature and whether it continued changing in later releases.
6. **Read compatibility notes and verify.** Classify risks as source, binary, or behavioral; use the target version's toolchain, check third-party libraries, and run tests on the target runtime.

If comparing Java 25 with Java 26, use the annotated API specification and the release's approved CSR list. This helps pinpoint exactly which APIs were added, changed, or deprecated rather than relying solely on feature summaries. [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html).

## 3. How to Read an API Docs Page

Do not stop at the short description in the Method Summary table. Open the class and method details to check every usage condition.

1. **Module and package:** determine whether the API belongs to Java SE or the JDK, and which module the application needs to read.
2. **Declaration and signature:** check return types, generic types, modifiers, parameters, and implemented interfaces. The signature tells you how to call it; the description tells you what it means.
3. **Behavior description:** read preconditions, outcomes, post-call state, error cases, and constraints. If `Implementation Requirements` is present, these are requirements an implementation must satisfy.
4. **Parameters, Returns, and Throws:** verify the meaning of each parameter, return value, and thrown exception. Do not assume an asynchronous method throws all errors directly at the call site; errors may be represented via an asynchronous result object.
5. **Since:** indicates the version in which the API element was introduced. `Since: 26` does not mean every runtime running the application is Java 26; it only marks when the element appeared.
6. **API Note and Implementation Note:** an API Note provides explanation or guidance. An Implementation Note describes details of the documented implementation; do not elevate those details into universal guarantees across all JDKs.
7. **Deprecated:** read the deprecation reason, the version deprecation began, whether removal is intended, and the suggested replacement API.

### Example: Reading the `HttpClient` API and HTTP/3

In JDK 26, Release Notes mention HTTP/3 for the HTTP Client API and link to JEP 517. When opening [`java.net.http.HttpClient`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html), read the class description, builder, `HttpClient.Version`, options, and protocol version selection sections.

The documentation states that the default implementation supports HTTP/1.1, HTTP/2, and HTTP/3. However, HTTP/3 is not selected automatically as the default; the application must set the preferred version or appropriate option. HTTP/3 is only used with the `https` URI scheme, and the default implementation does not use HTTP/3 when a proxy is present. Custom `SSLContext` or `SSLParameters` configurations can also prevent the client from supporting HTTP/3 and cause `UnsupportedProtocolVersionException`.

This is how to read an API contract productively: separate whether the API is capable of supporting a protocol, how to request the protocol, network/TLS conditions, and behavior when the implementation cannot fulfill the request. The statement "Java 26 supports HTTP/3" does not mean every request will always run over HTTP/3. When deploying, inspect the server, proxy, TLS, client configuration, and actual protocol in the target environment.

### Reading `@since` and `@Deprecated` Tags

`@since` indicates the release milestone when the API was introduced. For deprecated APIs, read both the `@Deprecated` annotation and the `@deprecated` Javadoc section:

```java
@Deprecated(since = "26", forRemoval = true)
public void oldOperation() { }
```

- `since` indicates the version in which the element was marked deprecated.
- `forRemoval = true` expresses intent to remove the element in a future release; plan a migration.
- `forRemoval = false` still means the API should not be used in new code, though at the time of marking there is no specific intent to remove it.
- The `@deprecated` text should explain the reason and point to a replacement API. Read semantic differences carefully before switching, as the new API may not be a drop-in equivalent.

Deprecated does not mean the API has already been deleted in the current release. To see whether an API still exists or has been removed, check the API Docs and the Removed APIs section in the target version's Release Notes. [`Deprecated` Documentation](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Deprecated.html).

## 4. Distinguishing Standard, Preview, and Incubator Features

This is a mandatory step when learning new Java 26 features. A feature may be highlighted in release notes yet still not be a stable API or syntax.

| Status | Meaning | Usage and Decision |
|---|---|---|
| **Final / Permanent** | Has become a stable part of the specification or API in the corresponding release. | Use per the documented contract; still check runtime requirements and compatibility like any API. |
| **Preview** | Specified and implemented for feedback, yet still provisional; may change, continue previewing, or be withdrawn. | Must enable preview at compile time and runtime using the exact release. Only use if accepting change risk and having a migration plan. |
| **Incubator** | Experimental API or tool provided via a separate JDK module/package. | Usually requires explicitly adding the module; the API may change significantly or be dropped; isolate usage and avoid long-term dependencies. |
| **Deprecated** | API still works but is discouraged from use. | Read the reason, replacement API, and `forRemoval`; address warnings before the next upgrade. |
| **Removed** | API, tool, or option has been deleted from the release. | Look up replacements in Release Notes and Migration Guide; source code or startup commands still depending on it may fail to compile or launch. |

Preview and incubator are two distinct statuses. Preview can be a language, VM, or API feature; its status and limits are documented in release documentation. Incubator is usually identified by a separate module, such as `jdk.incubator.vector`. Do not use `--enable-preview` as a catch-all toggle for all experimental features: incubator modules have their own module mechanism and typically require `--add-modules`.

### Preview Is Tied to a Release

For a Java 26 preview feature, use JDK 26's `javac` and enable preview during compilation; when running, also enable preview on JDK 26:

```bash
# Compile code using a Java 26 preview feature
javac --release 26 --enable-preview -d out src/example/Main.java

# Run with JDK 26 and enable preview
java --enable-preview -cp out example.Main
```

Both steps must enable preview. A class file using a preview feature is bound to the release it was compiled for; a JVM of a different release is not permitted to load that preview class file, even if the newer runtime also enables preview. Consequently, bytecode using Java 26 preview features is not an artifact that can be carried over as-is to Java 27. To try it again on Java 27, recompile using JDK 27 and check the feature's new preview version.

For instance, Primitive Types in Patterns, `instanceof`, and `switch` is **fourth preview** in Java 26 (JEP 530). In Java 27, this feature remains fifth preview (JEP 532). This is concrete proof that preview round counts are not decorative labels: design and rules can continue evolving between releases. [Java Language Changes Summary 26](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-summary.html) · [Java Language Changes Summary 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) · [JVMS 26, Preview Features section](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-1.html).

### Incubator Modules and the Vector API

Java 26's Vector API is **Eleventh Incubator** (JEP 529), delivered in the `jdk.incubator.vector` module. In Java 27, the API continues as **Twelfth Incubator** (JEP 537). Because this is an incubator module, check the exact release's API Docs, add the module when compiling/running, and isolate code that depends on it. Do not treat the module's presence in JDK API Docs as proof that it has become a stable Java SE API.

```bash
# Example incubator module configuration for JDK 26
javac --release 26 --add-modules jdk.incubator.vector -d out src/example/VectorDemo.java
java --add-modules jdk.incubator.vector -cp out example.VectorDemo
```

When considering long-term usage, re-check its status in the current release, inspect API changes between releases, and evaluate whether it can be replaced with a standard API or a custom implementation. [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) · [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html).

### Selected Status Examples in Java 26 and Java 27

| Topic | Status in Java 26 | Status in Java 27 | Takeaway |
|---|---|---|---|
| HTTP/3 in HTTP Client API | API added to `java.net.http`; release notes do not mark it preview. | API remains in Java 27 documentation. | This is a Java SE API; still read protocol selection, TLS, and proxy conditions in API Docs. |
| Primitive types in patterns, `instanceof`, `switch` | Fourth preview. | Fifth preview. | Not yet stable syntax; must enable preview and recompile per release. |
| Structured Concurrency | Sixth preview API. | Seventh preview API. | Should not treat the API as a stable contract across releases. |
| Vector API | Eleventh incubator in `jdk.incubator.vector`. | Twelfth incubator. | This is a JDK incubator module; check API and module changes when upgrading. |
| PEM Encodings of Cryptographic Objects | Second preview API. | Third preview API. | For preview security APIs, verify both feature status and the deployed runtime's security policy. |

This table explicitly specifies releases to avoid mistaking a feature's status in Java 26 for its status in current Java. Before choosing an API for a project, always open the Release Notes and API Docs of the exact target JDK.

## 5. Reading Compatibility Notes When Upgrading

JDK 26 Release Notes distinguish three main types of compatibility:

| Compatibility Kind | Question to Answer | Risk Example |
|---|---|---|
| **Source compatibility** | Does existing source code still compile without modifications? | A declaration or API call is no longer valid under the new compiler. |
| **Binary compatibility** | Can compiled class files link against the new libraries/runtime without errors? | A method or type referenced by bytecode has been removed or changed incompatibly. |
| **Behavioral compatibility** | Does the program preserve the same meaning and runtime results? | The program still compiles and links, yet date/currency formatting results, protocol selection, or default behaviors change. |

An upgrade can preserve source compatibility while still introducing behavioral changes. Therefore, "compiles successfully" is not enough to conclude an application is compatible. You must run integration tests and verify actual behavior. [JDK 26 Release Notes — Kinds of Compatibility](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html).

### Sections to Review in Release Notes

- **Major New Functionality / New Features:** understand new features and usage limits.
- **Important Changes and Information:** look for default changes, library, JVM, and security behaviors that may have an impact even without changing API signatures.
- **Removed Features and Options:** check APIs, tools, modules, or JVM flags that have been deleted.
- **Deprecated Features and Options:** identify what needs to be replaced before a subsequent upgrade.
- **Known Issues:** check known bugs relevant to your OS, architecture, GC, TLS, or libraries in use.
- **Differences Between Oracle JDK and OpenJDK:** verify implementation differences if the system uses multiple distributions.
- **Security Updates:** review patches, algorithms, certificates, TLS, and security properties against deployment policy.

For API changes, inspect the API diff and CSR. For behavioral or JVM option changes, read detailed notes and migration guides. When upgrading across multiple feature releases, read the release notes of every intermediate release; do not compare only the starting version with the final version.

### Using the Migration Guide and Verification Tools

The Migration Guide outlines a practical workflow: run the application on the target JDK, update libraries/tools, recompile when needed, analyze dependencies, and verify tests. On modern JDKs, use `--release` to specify the Java version the product needs to support:

```bash
# Compile with a newer JDK while restricting language, bytecode, and APIs to Java 26
javac --release 26 -d out src/example/Main.java
```

`--release 26` tells the compiler to validate code against Java 26 language rules, class file format, and APIs. It does not check third-party libraries, runtime behavior, OS configuration, or differences between JDK vendors for you. Do not rely solely on an older bytecode target flag to conclude API compatibility; platform APIs must also be bounded to the target release.

Use `jdeps` to detect dependencies on internal JDK APIs:

```bash
jdeps -jdkinternals application.jar
```

If results reveal dependencies on internal APIs, find supported replacement APIs and remove those dependencies. `jdeps` is static analysis and does not catch all cases accessed via reflection; combine it with source code inspection, configuration review, and runtime testing. The Migration Guide also recommends upgrading libraries, build plugins, and IDEs to versions supporting the target JDK.

For preview features, `--release` must match the preview's release and `--enable-preview` must be present at both compile time and runtime. For incubator modules, check the module name and use `--add-modules` per that release's documentation. Do not put preview or incubator flags into production configs just to make a build pass; first make an explicit decision on accepting an unstable API and how to manage its risk.

## 6. Verifying Each Topic Group in Java 26

When reading the improvements introduced in the Java 26 module, apply the appropriate documentation set for each group:

- **HTTP and networking:** read Release Notes, related JEPs, `java.net.http` API Docs, protocol selection, TLS, proxy, timeouts, cancellation, and response body handling. Test with servers and networks resembling the real environment.
- **Pattern matching:** read Java Language Updates and the JLS for the exact release; check the Preview Features table before using primitive patterns. Patterns finalized in earlier releases can still be used without enabling preview; Java 26's primitive patterns still require enabling preview.
- **Structured Concurrency:** read the JEP and preview API Docs, paying attention to task lifecycle, cancellation, exceptions, shutdown, and per-preview limits. Do not assume the sixth preview API has the same signatures as the seventh.
- **Vector API:** read the `jdk.incubator.vector` module, module requirements, and CPU architecture documentation. Measure performance on real workloads; vectorization capability and gains depend on hardware, data, and how operations are written.
- **Security:** read Release Notes, Security Updates, API Docs, and algorithm/security property documentation. Test TLS handshakes, trust stores, certificates, providers, and deployment configurations; do not assume a supported algorithm means it is enabled in every configuration.
- **JVM optimizations:** read notes on GC, JIT, AOT, class loading, and VM flags. Cross-check active JVM flags against the obsolete/removed list; measure with representative workloads under the same heap, GC, CPU, and data settings. An optimization description in release notes is information about a change, not a guarantee that the application will be faster in every environment.

For performance changes, record metrics before and after upgrading: throughput, percentile latency, CPU, heap, allocation, pause times, and startup duration. Use observability tools like JDK Flight Recorder where appropriate. Avoid changing JDK, GC flags, libraries, and test load simultaneously, as it becomes difficult to isolate the cause of differences.

## 7. Checklist Before Adopting an API or Upgrading the JDK

- [ ] Recorded the exact Java SE/JDK release, update number, vendor, OS, and deployment architecture.
- [ ] Opened documentation matching the exact release being verified.
- [ ] Identified the appropriate source: JLS, JVMS, Java SE API, JDK API, Tool Specification, JEP, or Release Notes.
- [ ] Checked module/package to see whether the API is Java SE or JDK-specific.
- [ ] Verified status as Final, Preview, Incubator, Deprecated, or Removed.
- [ ] If Preview, used the exact JDK release and enabled preview at both compile time and runtime.
- [ ] If Incubator, checked the module, module flags, and changes across releases.
- [ ] Read detailed descriptions, `Since`, `Throws`, API Note, Implementation Note, and deprecation info for relevant APIs.
- [ ] Classified source, binary, and behavioral risks; read Removed, Deprecated, Known Issues, and Security Updates sections.
- [ ] Compiled against the target version using `--release`, checked internal APIs with `jdeps`, and updated libraries/tools.
- [ ] Ran integration tests, security tests, and relevant benchmarks on a runtime close to the deployment environment.
- [ ] Confirmed the target JDK is still vendor-supported and has a security patch update plan.

## Official References

- [Java SE 26 & JDK 26 Specifications](https://docs.oracle.com/en/java/javase/26/docs/specs/index.html)
- [Java Language Specification — Java SE 26](https://docs.oracle.com/javase/specs/jls/se26/html/)
- [Java Virtual Machine Specification — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/index.html)
- [Java SE & JDK 26 API Specification](https://docs.oracle.com/en/java/javase/26/docs/api/index.html)
- [Java Language Updates — Release 26](https://docs.oracle.com/en/java/javase/26/language/index.html)
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [Oracle JDK Migration Guide — Release 26](https://docs.oracle.com/en/java/javase/26/migrate/index.html)
- [Preparing for Migration](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html)
- [The `javac` Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [Java Language Changes Summary — Release 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JDK Releases and Support Timeline](https://ops.java/releases/?lang=en)

*Content updated: 2026-11-27. Feature statuses and support policies may change by release or vendor; re-verify the target version's documentation before deploying.*
