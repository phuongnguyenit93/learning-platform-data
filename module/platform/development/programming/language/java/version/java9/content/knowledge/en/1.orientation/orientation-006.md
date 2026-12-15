# Looking Up API Contracts, Introduction Milestones, and Support Status

## Objectives

When using Java, simply knowing the name of a class or method is not enough. You need to determine which version introduced the API, what its behavioral contract commits to, whether it is currently deprecated, whether it is a preview/incubator/internal API, and whether the JDK version containing that API is still supported by the vendor.

This article walks through a repeatable lookup process using official API documentation, Javadoc, JEPs, and JDK tools. The focus is on separating the **API contract**, **API version history**, and **JDK release support lifecycle**. These three pieces of information are related, yet none replaces the others.

After this lesson, you will be able to:

- Find the right API documentation for the target Java version.
- Read the contract of a class, method, constructor, and package.
- Identify when an API appeared via `@since` and JEP history.
- Interpret `@Deprecated`, `since`, and `forRemoval`.
- Distinguish standard, preview, incubator, internal, and removed APIs.
- Verify compatibility using `javac --release`, `jdeprscan`, and `jdeps`.
- Accurately look up JDK support status by vendor.

## 1. Three Questions to Answer When Looking Up an API

When encountering an API such as `java.net.http.HttpClient`, split the lookup into three questions.

### 1.1. What Does the API Contract Specify?

An API contract is the official specification of how a program is permitted to use the API and the behavior the API commits to. It may include:

- Class/interface name, package, module, and modifiers.
- Constructors, methods, fields, generic types, and return types.
- Parameter meanings, return values, and declared exceptions.
- Input preconditions, constraints, and behavior on invalid arguments.
- Rules regarding null, element ordering, mutability, and object lifecycle.
- Synchronous/asynchronous behavior, blocking, thread-safety, and shared state if specified by documentation.
- Side effects, access permissions, security, and operational limits.

For example, knowing only that `List.of(...)` creates a `List` is insufficient. The contract also specifies that the returned list is unmodifiable and does not accept `null` elements. If code tries to call `add` or pass `null`, the program will encounter behavior already documented by the API, not an arbitrary implementation detail.

Do not infer a contract from a method name, how an implementation happens to behave on one specific JDK, or an unofficial article. The API documentation for the exact target version is the primary source for determining public guarantees.

### 1.2. Which Version Introduced the API?

The introduction milestone is usually recorded with the `@since` Javadoc tag. In generated Javadoc pages, this information typically appears under the **Since** section.

Examples:

- `java.util.List.of` was introduced in Java 9.
- `java.net.http.HttpClient` became a standard API in Java 11.
- A third-party library API may use its own version numbering that does not match JDK version numbers.

The `@since` milestone states which version documented the API. It does not by itself tell you whether the API is still supported, deprecated, or maintained by a vendor.

### 1.3. What Support Status Do the API and JDK Currently Have?

You must determine separately:

- Is the API standard, deprecated, preview, incubator, internal, or removed?
- Which release line and vendor does the JDK in use belong to?
- Until when does the vendor provide security updates, bug fixes, and technical support for that JDK release?
- Does the application depend on an API that exists only in a specific JDK or distribution?

An API can remain a standard API even if the old JDK version that introduced it has reached end-of-support. Conversely, a vendor-supported JDK does not make an internal or incubator API stable.

## 2. Finding the Right Official API Documentation

### 2.1. Selecting the Right Documentation Version

Java SE Javadoc is published per version. When checking compatibility, open the documentation of the **target version**, not only the latest page.

Examples:

| Purpose | Documentation to Use |
|---|---|
| Verify application must run on Java 17 | Java SE 17 API Specification |
| Verify application must run on Java 21 | Java SE 21 API Specification |
| View latest APIs of the Java SE 26 platform | Java SE 26 API Specification |
| Inspect JDK modules and packages | Module/package pages in the Javadoc of that exact JDK |

Java SE 26 top-level API page:

https://docs.oracle.com/en/java/javase/26/docs/api/

Other documentation releases share the same URL structure by version number, for example:

- https://docs.oracle.com/en/java/javase/17/docs/api/
- https://docs.oracle.com/en/java/javase/21/docs/api/
- https://docs.oracle.com/en/java/javase/25/docs/api/

If the application must be compatible with Java 17, a method appearing in Java 26 documentation does not mean the application can call that method when running on Java 17.

### 2.2. Navigating from Package to Method

A practical lookup workflow:

1. Find the fully qualified name of the class/interface, e.g., `java.net.http.HttpClient`.
2. Open the class's API page in the exact target JDK version.
3. Identify the module and package containing the class.
4. Read the overview description before inspecting individual methods.
5. Locate the target method in the Method Summary and Method Details sections.
6. Check parameters, return values, exceptions, notes, and the Since entry.
7. Read See Also, superclasses/interfaces, and related APIs.

With modular Java, pay attention to the module owning the package as well. For instance, `java.net.http` is the module containing the `java.net.http` package; when writing a named module, the application must declare the appropriate dependency:

~~~java
module com.example.client {
    requires java.net.http;
}
~~~

Package names and module names may be identical or different. Do not infer a module name solely from a package name.

### 2.3. Reading Method Details Instead of Only Method Summary

Method Summary is useful for quickly finding names and signatures. Method Details is where critical behavioral explanations are provided.

For instance, when reading an HTTP request-sending method, verify:

- How must the request be constructed?
- Does the method block or return a `CompletableFuture`?
- Which error states are represented by exceptions?
- How is the response body handled by type?
- Are there requirements on executor, timeout, or client lifecycle?

If Javadoc explicitly states a condition, treat it as part of the contract. If documentation does not mention a behavior, do not turn behavior observed on one implementation into a general guarantee.

## 3. Determining Introduction Milestones via `@since`

### 3.1. The `@since` Javadoc Tag

`@since` is a Javadoc tag describing the version in which an API or documented element was introduced. Example:

~~~java
/**
 * Creates an unmodifiable list containing the supplied elements.
 *
 * @since 9
 */
static <E> List<E> of(E e1, E e2) {
    // API declaration shown for explanation
}
~~~

This is an illustrative example of Javadoc syntax, not actual JDK implementation source code.

In generated Javadoc, this tag usually produces a **Since** section. Check at the specific member level because a class may have existed for a long time while a new method overload or constant was added in a later version.

Do not inspect `@since` only on the class. Look up the exact constructor, method, field, or nested type being used.

### 3.2. Do Not Confuse `@since` with Supported Version

For example, if a method has `@since 9`, it means the method has existed since Java 9. It does not mean:

- Java 9 is still supported.
- The method runs only on Java 9.
- The method has been deprecated.
- The method is guaranteed to exist in every future JDK.
- Every vendor supports it for the same duration.

A method from Java 9 can continue to be a standard API on Java 26. Introduction milestones and current status must be looked up in two separate places.

### 3.3. When `@since` Is Missing

Some APIs or libraries omit complete `@since` tags. In such cases:

- Check the library's or JDK's release documentation.
- Check official release notes and changelogs.
- Search for a JEP if the change belongs to a JEP-specified feature.
- Compare Javadoc across adjacent versions.
- Check source tags or official repository history if the project's source is public.

Do not assign a version milestone based on the date of a blog post or the release date of a similarly named artifact.

## 4. Using JEPs and Release Notes to Understand API History

A JEP (JDK Enhancement Proposal) describes the proposal, goals, scope, and progression of a change in the JDK. JEPs are helpful for understanding why an API appeared, how it evolved across preview/incubator releases, and where standardization occurred.

However, a JEP does not replace the API contract. When code relies on a specific method, you must still read the method's Javadoc in the target Java version.

### Example: HTTP Client

HTTP Client is a good example of a feature that went through an incubator stage before becoming a standard API:

| Milestone | Status | Meaning |
|---|---|---|
| Java 9 | Incubator, module `jdk.incubator.httpclient` | Experimental API provided to gather feedback and continue refinement |
| Java 10 | Continued incubator | API could still change prior to standardization |
| Java 11 | Standard API in module `java.net.http` | HTTP Client standardized into a Java SE API |

Primary historical documents:

- JEP 110 — HTTP/2 Client (Incubator): https://openjdk.org/jeps/110
- JEP 321 — HTTP Client (Standard): https://openjdk.org/jeps/321

When researching a historical API, do not search only for the class name. Search for the module/package at each stage as well. Package and module names can change when an API transitions from incubator to standard.

For new applications, use the current standard API `java.net.http.HttpClient` and the target Java SE documentation. Only read legacy incubator APIs when maintaining or migrating an existing Java 9/10 application.

## 5. Interpreting Deprecation Status

### 5.1. Javadoc `@deprecated` and `@Deprecated` Annotation

These two forms are related but serve different roles:

- The Javadoc `@deprecated` tag sits inside the comment and explains why the API is no longer recommended, while pointing out alternatives if available.
- The `@Deprecated` annotation attaches to the declaration so compilers, IDEs, and analysis tools can detect deprecated APIs.

Example:

~~~java
/**
 * Legacy entry point.
 *
 * @deprecated Use the replacement method instead.
 * @since 9
 */
@Deprecated(since = "9", forRemoval = false)
public void oldOperation() {
}
~~~

This is an illustrative example in application-defined code.

### 5.2. The `since` Attribute

Starting in Java 9, the `@Deprecated` annotation has a `since` attribute to record the version in which the API was marked deprecated.

Example:

~~~java
@Deprecated(since = "9")
public void oldOperation() {
}
~~~

The `since` value is metadata about the deprecation milestone, not an end-of-support date and not the milestone when the API first appeared.

### 5.3. The `forRemoval` Attribute

`forRemoval` indicates whether the API is slated for removal in a future release:

~~~java
@Deprecated(since = "21", forRemoval = true)
public void oldOperation() {
}
~~~

Interpretation:

- `forRemoval = false`: The API is deprecated but not explicitly marked as scheduled for removal.
- `forRemoval = true`: The API is marked as scheduled for removal in the future.
- `forRemoval = true` does not specify the exact version in which the API will be deleted.
- Deprecated does not mean removed. An API may continue to exist and run across many versions after being deprecated.

When encountering a deprecated API, read the `@deprecated` section in Javadoc to understand the reason and migration path. Do not simply silence warnings with `@SuppressWarnings("deprecation")` without evaluating the risk.

### 5.4. Inspecting via Reflection

The `Deprecated` annotation can be read at runtime:

~~~java
Deprecated info =
    SomeClass.class.getDeclaredMethod("oldOperation")
        .getAnnotation(Deprecated.class);

if (info != null) {
    System.out.println("since=" + info.since());
    System.out.println("forRemoval=" + info.forRemoval());
}
~~~

This snippet illustrates reading metadata from a method. If the method does not have the annotation attached, the result is `null`. Reflection only reads metadata; it does not tell you the actual removal date or the JDK's support duration.

## 6. Distinguishing Standard, Preview, Incubator, and Internal APIs

These statuses directly affect the stability of the contract an application can rely on.

| Status | Meaning | How to Use |
|---|---|---|
| Standard API | Public API belonging to Java SE or an API published as stable by the JDK | Can rely on published contracts and compatibility rules |
| Preview feature | Feature released for evaluation, subject to change or removal | Must enable preview for the exact version and evaluate risks before use |
| Incubator API/module | API under experimentation in an incubator module | Use only when accepting potential changes and migration |
| Internal API | Internal API of the JDK implementation | Avoid depending on it; lacks stability guarantees of public APIs |
| Deprecated API | API no longer recommended | Plan replacement; check `forRemoval` and migration guidance |
| Removed API | API removed from the release being inspected | Cannot compile/run against that API on this version |

### Preview

Preview features are released for users to try before deciding on finalization. Javadoc or feature documentation marks the preview status.

When compiling and running code using preview features, `--enable-preview` must be enabled for the exact release supporting that feature. Do not assume preview code from one Java release will automatically work on the next release.

General command pattern:

~~~bash
javac --release 26 --enable-preview -d out src/Main.java
java --enable-preview -cp out Main
~~~

Use these commands only when the code actually uses a preview feature of JDK 26. The example above illustrates command structure and does not claim a specific API is preview in Java 26.

### Incubator

Incubator APIs are usually packaged in modules whose names indicate experimental status, such as `jdk.incubator.*`. Applications must include that module in compile/run configurations, typically with `--add-modules`.

Incubators can change packages, signatures, or be removed. When an API is standardized, look up the new module/package name and new contract rather than keeping legacy code unchanged.

### Internal API

Packages such as `sun.*` or `jdk.internal.*` typically belong to internal JDK implementations. They can be encapsulated, modified, or removed without following Java SE API compatibility commitments.

Do not treat the fact that an internal class is `public` or importable as proof that it is supported. Use the corresponding public API if available.

## 7. Checking API Availability and Target Compatibility

### 7.1. Using `javac --release`

When code must run on Java 17, compile with:

~~~bash
javac --release 17 -d out src/Main.java
~~~

`--release N` instructs the compiler to check against the language rules, class-file target, and public platform API set of release `N`. This is a practical way to catch code that accidentally calls an API introduced only in a newer version.

For example, `List.of` has existed since Java 9, so it fits `--release 9` and later. Standard `HttpClient` has existed since Java 11, so it cannot be used when compiling with `--release 9`.

Do not substitute `--release` with setting only `-source` and `-target` when platform API checking is needed. Those two options do not provide the same per-release API verification.

### 7.2. Using `jdeprscan`

`jdeprscan` is a JDK tool that scans classes/JARs to detect usage of JDK APIs that have been deprecated.

Example:

~~~bash
jdeprscan --release 17 app.jar
~~~

This tool helps locate deprecated dependencies within the scope of the selected release. Results may need to be cross-referenced with source code and migration documentation to choose an appropriate replacement API.

### 7.3. Using `jdeps`

`jdeps` analyzes class or JAR dependencies. The `--jdk-internals` option helps detect dependencies on internal JDK APIs:

~~~bash
jdeps --jdk-internals app.jar
~~~

This is a useful step before upgrading a JDK. If an application depends on internal APIs, find public replacement APIs and review migration guides.

### 7.4. Using `javap`

`javap` displays the bytecode signatures of a class:

~~~bash
javap -public java.util.List
~~~

It is useful for inspecting signatures and modifiers in a specific JDK. However, `javap` does not replace Javadoc: it does not provide complete preconditions, postconditions, examples, exceptions, or behavioral contracts.

### 7.5. Using Module Descriptors

For modular applications, check which module owns an API:

~~~bash
jar --describe-module --file library.jar
~~~

Or view available system modules:

~~~bash
java --list-modules
~~~

These commands confirm module names and module structure. They do not by themselves prove an API is actively maintained by a vendor.

## 8. Distinguishing API Support from JDK Version Support

This is the easiest part to confuse when planning upgrades.

### 8.1. API Lifecycle

An API can be classified by its published status:

- Standard and maintained under a public contract.
- Deprecated but not yet removed.
- Deprecated and marked `forRemoval`.
- Preview or incubator.
- Internal or implementation-specific.
- Removed in the release under review.

Status must be checked against the exact Java version and official documentation. An API may still appear in a newer JDK release even though it was deprecated years earlier.

### 8.2. JDK Support Lifecycle

A JDK is a software distribution with its own support lifecycle. Support timelines can vary by:

- Vendor/distribution (Oracle JDK, Eclipse Temurin, Amazon Corretto, Azul Zulu, Red Hat build of OpenJDK, etc.).
- JDK version and release model.
- Free vs. commercial service tiers.
- Policies for security updates, bug fixes, and technical support.
- Operating system, architecture, and deployment environment.

Therefore, there is no single end-of-support date that applies to every Java distribution.

To look this up, record the exact vendor and version, then open that vendor's support roadmap or lifecycle policy. For example, the Oracle Java SE Support Roadmap is Oracle's policy:

https://www.oracle.com/java/technologies/java-se-support-roadmap.html

If running Temurin, Corretto, or another distribution, look up the corresponding vendor's policy. Do not use Oracle JDK timelines to conclude the support period of a different distribution.

### 8.3. LTS Is Not the Status of Each Individual API

LTS (Long-Term Support) describes a vendor's support strategy for a JDK release line. It does not mean:

- Every API in an LTS release is guaranteed to exist forever.
- Deprecated APIs become recommended again.
- Every vendor shares the same support duration.
- Applications do not need compatibility testing when upgrading.

API lifecycle and JDK support lifecycle must be recorded as two separate lines in technical reports.

## 9. Sample Lookup Workflow

Suppose a project needs to use `HttpClient` and must run on Java 17.

### Step 1: Identify the API

Fully qualified name: `java.net.http.HttpClient`.

Module: `java.net.http`.

Package: `java.net.http`.

### Step 2: Open Javadoc for the Right Release

Open the Java SE 17 API Specification and locate the `HttpClient` class. Read the class description, method details, and the Since entry.

### Step 3: Confirm the Introduction Milestone

Standardized API since Java 11. The transition history from incubator to standard is described in JEP 110 and JEP 321.

### Step 4: Check the Status

Confirm that the class is published in the standard `java.net.http` module of Java SE 17. Read the Javadoc to verify whether specific methods are deprecated or have special usage conditions.

### Step 5: Verify the Compile Target

Compile with `javac --release 17`. If code uses an API available only in Java 21 or Java 26, the compiler will report an error when that API does not belong to release 17.

### Step 6: Verify Runtime and Support Policy

Test on the actual JDK 17 distribution being deployed. Then look up the vendor, build version, and support roadmap of the JDK vendor in use.

### Sample Summary

| Item | Lookup Result |
|---|---|
| API | `java.net.http.HttpClient` |
| Module | `java.net.http` |
| Standard API since | Java 11 |
| Target Java | Java 17 |
| Compile compatibility | Must be confirmed via `javac --release 17` |
| Deprecated/preview/internal | Check Java 17 Javadoc for the specific class and methods |
| JDK support | Look up by deployed vendor and build |

This table separates API facts from operational facts, helping reviewers clearly distinguish what is guaranteed by Java SE documentation from vendor policies.

## 10. Checklist Template When Reviewing a Dependency/API

Before introducing an API to production or upgrading the JDK, record:

- [ ] Fully qualified class/method name and module/package.
- [ ] Link to Javadoc for the exact target version.
- [ ] Contract: parameters, return values, exceptions, null handling, mutability, blocking, and thread-safety where relevant.
- [ ] `@since` milestone of the specific element.
- [ ] Is `@Deprecated` present? What is the `since` value?
- [ ] Is `forRemoval` `true` or `false`?
- [ ] Is it a preview/incubator/internal API?
- [ ] If there is a JEP, have the JEP and related release notes been read?
- [ ] Has it been compiled with `javac --release N` for the target version?
- [ ] Have `jdeprscan` and `jdeps --jdk-internals` been run where needed?
- [ ] Have the vendor, JDK build, and support policy been identified?
- [ ] Is there a replacement API or migration plan if the API is deprecated/removed?

This checklist can be used in pull requests, dependency reviews, migration plans, or Java compatibility reports.

## 11. Common Lookup Mistakes

### Searching in a Search Engine and Using the First Result

The result page may belong to an old JDK, a different library, or an outdated article. Verify the fully qualified name, module, and Javadoc version.

### Using Latest Documentation for Apps Running on Older JDKs

An API may be newer than the target runtime. Open the Javadoc of the exact release and compile with `--release` to verify.

### Confusing `@since` with Support Duration

`@since` only records the introduction milestone. It does not confirm that the API is still recommended or that a JDK containing it still receives patches.

### Thinking Deprecated Means Deleted

Deprecated only indicates a status of no longer being recommended. Check `forRemoval` and migration docs; only call an API removed when it is truly absent from the release under review.

### Thinking `forRemoval = true` Gives a Deletion Date

The annotation does not state a specific removal version. Check release notes, JEPs, or documentation of the release that removed the API.

### Confusing a JEP with an API Contract

A JEP describes a feature proposal and progression. Guaranteed signatures, exceptions, and behavior must come from the API Specification/Javadoc of the target release.

### Confusing Vendor Support with API Status

A vendor may still support an older JDK while an API inside it is already deprecated. A standard API may exist across many JDKs, yet different JDK releases have different support durations.

### Using an Internal API Because It Currently Works

Internal APIs can change or become encapsulated without compatibility guarantees. Look for public replacements and inspect with `jdeps --jdk-internals`.

## Summary

Looking up a Java API requires three layers of information: the behavioral contract in Javadoc, introduction milestone and history via `@since`/JEP, and the current status of the API alongside the JDK support lifecycle. `@Deprecated(since, forRemoval)` helps identify unrecommended APIs and removal intent; preview, incubator, and internal APIs have different stability levels from standard APIs. Use documentation for the exact Java release, `javac --release`, `jdeprscan`, and `jdeps` to verify code before deployment. When reporting support, always state the vendor and JDK build rather than inferring from `@since` or an LTS label.

## Official References

- [Java SE 26 API Specification](https://docs.oracle.com/en/java/javase/26/docs/api/)
- [Java SE 17 API Specification](https://docs.oracle.com/en/java/javase/17/docs/api/)
- [Java SE 21 API Specification](https://docs.oracle.com/en/java/javase/21/docs/api/)
- [The Deprecated Annotation Type — Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Deprecated.html)
- [The javac Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [The jdeprscan Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeprscan.html)
- [The jdeps Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
- [JEP 110 — HTTP/2 Client (Incubator)](https://openjdk.org/jeps/110)
- [JEP 321 — HTTP Client (Standard)](https://openjdk.org/jeps/321)
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)
