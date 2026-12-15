# Reading JEPs, Java SE Specifications, and JDK Documentation to Identify Contracts, Implementation Details, and Version Limits

> **Chapter:** Scope and Foundations  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Scope:** Exploring Java 18 changes that remain useful on modern JDKs—specifically default UTF-8, Simple Web Server, Javadoc snippets, the name-resolution SPI, and core reflection's use of `MethodHandle`. This lesson focuses on **how to read and cross-check official sources**, avoiding treating an implementation detail or an older version's guidance as a guarantee for the currently running version.

## 1. Goal: From a Technical Claim to Verifiable Evidence

When reading "Java 18 supports UTF-8 by default" or "reflection uses MethodHandle," the question is not merely **true or false**. You also need to ask:

1. Is this a Java language rule, a Java SE library contract, a JDK-specific capability, or an internal JVM implementation detail?
2. Which document directly defines that rule?
3. From which version does the rule apply, and does it still apply on the JDK currently in use?
4. What conditions, exceptions, configuration options, or platform limits does the claim have?
5. Is there a small test that verifies the observed behavior without over-extrapolating?

For example, the three statements below all talk about Java 18, yet belong to **three different kinds of change**:

| Claim | Type of evidence to look for | Proper conclusion |
|---|---|---|
| "Starting in Java 18, the default charset is normally UTF-8" | JEP 400 + `Charset.defaultCharset()` + migration guide | Change in **default behavior** of APIs that use the default charset |
| "Java 18 has `jwebserver`" | JEP 408 + **JDK tool specification** of `jwebserver` | Introduces a **JDK tool** for serving static content, within its stated usage scope |
| "Core reflection was reimplemented using method handles" | JEP 416 + `java.lang.reflect` and `java.lang.invoke` APIs + release notes | Change in **internal execution**; `MethodHandle` is not a new Java 18 API |

Do not equate "appears in a JEP" with "became an API for the first time in that version," nor equate "my program runs fine on my JDK" with "guaranteed by specification across every conforming implementation."

**Expected outcome:** You know how to pick the right source, cite an exact contract excerpt, note version conditions and limits, and devise an appropriate test when applying Java 18 changes to a real project.

## 2. Map of Official Sources and Each Source's Responsibility

No single page answers every question about Java. The documentation ecosystem has distinct layers of responsibility:

| Source | When to read? | What you can conclude | What you should not conclude from this source alone |
|---|---|---|---|
| **JEP** (JDK Enhancement Proposal) | Need to know the problem, goals, design, scope, and non-goals | **Proposed/implemented** changes and design rationale | That every explanatory sentence in a JEP is a permanent API contract |
| **JLS** (Java Language Specification) | Questions on syntax, expressions, types, overloading, generics, language-level exceptions, module declarations | Java language rules for the **JLS edition** being read | Library algorithm details, network addresses, or JIT optimization strategies |
| **JVMS** (Java Virtual Machine Specification) | Questions on class files, linking/verification, bytecode, class loading, JVM model | JVM and class file rules for the **JVMS edition** being read | A specific HotSpot internal class or JIT optimization steps |
| **Java SE API Specification** | Questions on classes, methods, parameters, return values, exceptions, access conditions | Public contract of **Java SE APIs** in the version under consideration | APIs of `jdk.*` modules or unspecified implementation details |
| **JDK API Specification** | Questions on APIs provided by a JDK, e.g., `jdk.httpserver` | Contract of the **JDK API** described by that version's documentation | That the API is present in every implementation providing only Java SE |
| **JDK tool specification / man page** | Questions on `javac`, `javadoc`, `jwebserver`, and CLI flags | Usage, defaults, and limits of that version's tool | That the tool exists in every Java runtime or that past flags will exist forever |
| **Release Notes / Migration Guide** | Upgrading and needing changes, removals, compatibility warnings | Practical differences and what to check when switching versions | Replacing the entire JLS/JVMS/API specification |
| **CSR, JDK issues, tests, and OpenJDK source** | Finding root causes of changes or investigating specific bugs | Supporting evidence about intent, history, and JDK implementation | That every observed behavior is a long-term compatibility promise |

The most effective reading path is usually:

~~~text
Specific question
      |
      v
JEP / release notes to identify "what changed?"
      |
      v
Choose the document matching the problem layer
  +----------+------------+--------------+--------------+
  |          |            |              |              |
 JLS       JVMS       API Javadoc    JDK tool spec
language  bytecode     libraries     commands/tools
  +----------+------------+--------------+--------------+
      |
      v
Read conditions, exceptions, Since, module, version
      |
      v
Compile / test on the target JDK
      |
      v
Scoped conclusion + sources + verification data
~~~

**There is no rigid ranking that works for every situation.** If the question is "What port does `jwebserver` use?", the JDK tool specification is more direct than the JLS. If asking "How does a cast at the call expression change the descriptor?", combine the JLS with the `MethodHandle` contract. If asking "Does JDK 22 still accept the flag to fall back to old reflection?", release notes resolve the version difference.

### 2.1. "Java SE" and "JDK" Are Not Two Names for the Same Scope

The JDK 27 API page separates them clearly:

- Java SE modules typically have names starting with `java`, for example `java.base`, which contains `java.nio.charset.Charset`, `java.net.InetAddress`, and `java.lang.reflect.Method`.
- JDK-specific modules typically have names starting with `jdk`, for example `jdk.httpserver`, which contains `com.sun.net.httpserver.SimpleFileServer`.

**Practical consequence:** JEP 408 is a **JDK** enhancement, and `jwebserver` is a JDK tool. Do not assume every environment providing only Java SE APIs includes this tool. When deploying, check the JDK distribution and modules in use.

Reference: [Java SE & JDK 27 API Specification — Overview](https://docs.oracle.com/en/java/javase/27/docs/api/).

## 3. How to Read a JEP Properly

Take JEP 416 as an example. Instead of reading Summary and concluding "MethodHandle was born in Java 18," follow this sequence.

### Step 1 — Identify Version, Scope, and Status

Locate the title, description, target/release history, and confirm which version delivered the change. A JEP may be an in-progress proposal, targeted for a release, redesigned, or deferred from its initially expected version. For released changes, also check **release notes** and **API/tool docs** for the actual release version.

The JEPs relevant to this lesson were released in JDK 18:

| JEP | Official title | Read to determine |
|---|---|---|
| [400](https://openjdk.org/jeps/400) | UTF-8 by Default | Why the default charset changed, affected cases, and compatibility |
| [408](https://openjdk.org/jeps/408) | Simple Web Server | Goals of the testing/development tool and its limits |
| [413](https://openjdk.org/jeps/413) | Code Snippets in Java API Documentation | Snippet syntax/capabilities of the standard doclet |
| [418](https://openjdk.org/jeps/418) | Internet-Address Resolution SPI | Extension point for `InetAddress` name resolution |
| [416](https://openjdk.org/jeps/416) | Reimplement Core Reflection with Method Handles | Which reflection implementation was replaced, plus compatibility impact |

This table identifies **the changes stated in the JEPs**, not that every API mentioned by a JEP first appeared in Java 18.

### Step 2 — Read Goals, Non-Goals, and Motivation

These three sections prevent exaggeration:

- **Goals:** The actual objectives the change must achieve.
- **Non-Goals:** What the JEP authors explicitly placed out of scope. This is a strong source for spotting misinterpretations.
- **Motivation:** Why the change was needed, usually problems in the prior design or implementation.

For example, JEP 408 designs a minimal HTTP server for static files for testing, prototyping, and debugging. If someone claims "Java 18 added a web server that can replace production servers," compare against the **goals and limits** and verify with current `jwebserver` documentation. The tool only supports HTTP/1.1, has no HTTPS/HTTP/2, and serves `GET` and `HEAD`; these limitations are stated openly in the tool specification.

### Step 3 — Read Description and API Design, Then Re-Verify Against the Specification

A JEP may illustrate signatures, provider registration, or examples. Those parts answer **why it was designed that way**. When deciding what errors production code will handle or what access permissions apply, consult the specification of the class/method itself.

For instance, JEP 418 introduces `InetAddressResolverProvider`. To know when the provider is chosen, how many JVM-wide resolvers exist, and what is used when no provider is found, read [`InetAddressResolverProvider` on JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html), which directly specifies the provider selection algorithm.

### Step 4 — Read Compatibility, Risks, and Issue Links

Compatibility sections often highlight where a change may expose old assumptions. However, transitional workarounds mentioned in a JEP can be removed in later releases.

For example, JEP 416 initially allowed temporarily using `-Djdk.reflect.useDirectMethodHandle=false` to revert to the old reflection execution mechanism. According to the [JDK 22 Release Notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html), the old implementation was removed and this flag became a **no-op**. A document written in the JDK 18 era can be historically accurate yet no longer valid guidance for JDK 22+.

**Principle:** A JEP is the starting point to understand *the change*, then always cross-check the current specification and migration/upgrade docs to know *what still applies*.

## 4. Reading JLS and JVMS: Targeting the Right Language or VM Layer

### 4.1. When Do You Need the JLS?

The [Java Language Specification, Java SE 27 Edition](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/index.html) answers questions such as:

- Is the code valid according to Java grammar and language rules?
- Which overloaded method does the compiler select?
- In what order are expressions evaluated?
- What are the type rules, boxing/unboxing conversions, and checked exception rules?
- What is the syntax and specification of `module-info.java` declarations?

An easily confused example:

~~~java
public class OverloadCheck {
    static String choose(long x) {
        return "long";
    }

    static String choose(Integer x) {
        return "Integer";
    }

    public static void main(String[] args) {
        int value = 5;
        System.out.println(choose(value)); // long
    }
}
~~~

Given an `int` input, overload resolution selects the `long` overload via primitive widening during the appropriate applicability phase, before boxing to `Integer` is considered. This is a question of **language semantics**, so it must be answered using JLS method invocation/overload resolution rules; it has nothing to do with Java 18 core reflection being implemented with `MethodHandle`.

Similarly, when reading `MethodHandle.invokeExact(...)`, part of the question about call expression types comes from language rules and **signature-polymorphic methods**. However, that `invokeExact` checks the exact `MethodType` and throws `WrongMethodTypeException` must also be verified in the **`MethodHandle` API**. The two sources complement each other.

### 4.2. When Do You Need the JVMS?

The [Java Virtual Machine Specification, Java SE 27 Edition](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/index.html) specifies JVM-level rules:

- `.class` file format and class file version bounds.
- Bytecode, operand stack/locals, execution frames, and verification.
- Class loading, linking, and initialization.
- Method and field descriptors in the constant pool.
- Rules for `invokevirtual`, `invokestatic`, `invokedynamic`, etc.

For example, a class file compiled targeting a new version can be rejected by an older JVM with `UnsupportedClassVersionError`. That is a **bytecode/runtime level** issue, not necessarily because the program calls a new API. To answer accurately about class file versions, consult the version table in the JVMS for the target edition.

Do not infer from the name `MethodHandle` that every Java call involving a `MethodHandle` will be compiled by the JIT into a fixed set of machine instructions. The JVMS governs **observable JVM behavior and bytecode constraints**; a specific VM's optimization choices are not automatically a contract for every JVM.

### 4.3. Separating Layers of the Same Expression

~~~text
Java code:    receiver.greet("An")
                   |
                   v
JLS:         Valid? Which overload? Expression type?
                   |
                   v
Class file:  Which invocation instruction and symbolic reference?
                   |
                   v
JVMS:        How is the call linked/verified/executed?
                   |
                   v
JDK runtime: What actual optimization mechanism does the JVM use?
~~~

Questions at the final layer sometimes require JDK source code, diagnostic tools, or benchmarks for a specific JDK. Do not turn an observation at the final layer into a language rule for all JVMs.

## 5. Reading API Javadoc as a Technical Contract

The API specification is not just a list of method names. API consumers must read the **full context of the package, class, method, and notes**.

### 5.1. Sequence for Reading a Method

For an API such as `InetAddress.getByName(String host)` or `Method.invoke(...)`, check:

1. **Module, package, class:** Does it belong to `java.base` or another JDK module? Is it publicly exported?
2. **Signature:** Static/instance, generics, nullability, return type, parameters, checked exceptions.
3. **Behavioral description:** Input preconditions, postconditions, state impact, side effects.
4. **Exceptions:** Which are thrown directly, which are wrapped; are listed errors examples or specified conditions?
5. **Version:** `Since` indicates when the labeled member appeared; check the **exact member**, not just the class.
6. **Deprecation and limits:** `@Deprecated`, `Deprecated for Removal`, access-control conditions, platform, module.
7. **Supporting notes:** `API Note`, `Implementation Requirements`, `Implementation Note`, and links to related docs when present.

`Implementation Note` sections may describe how an implementation operates. Do not turn an implementation detail description into a mandatory requirement everywhere unless the specification actually requires it. Likewise, an `API Note` offering usage guidance should be read within the context of the method's main contract.

### 5.2. Example: `Method.invoke` Exists Since Java 1.1

Open [`java.lang.reflect.Method` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html):

- The class has `Since: 1.1`; clearly this reflection API did not originate in Java 18.
- The `invoke` contract describes argument passing, type conversions, access checks, and wrapping target exceptions in `InvocationTargetException`.
- JEP 416 explains why the JDK implements core reflection using method handles starting in Java 18; **the contract for calling `Method.invoke` must still be looked up in the API specification**.

An evidence-backed conclusion would be:

> "`Method.invoke` is a long-standing API; starting in JDK 18, core reflection was reimplemented using method handles. Application code continues to call `Method.invoke` under the Java SE contract. To inspect errors thrown by the target method, read `InvocationTargetException.getCause()`."

Conversely, claiming "after Java 18, `Method.invoke` directly throws all exceptions from the target method like `MethodHandle.invokeExact`" is a false inference caused by confusing **internal implementation** with the **public API contract**.

### 5.3. Example: `InetAddressResolverProvider` Has `Since: 18`

Open [`InetAddressResolverProvider` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html):

- The class has `Since: 18`, matching JEP 418.
- The API describes **a system-wide resolver for the JVM**, initialized after VM startup completes and the first lookup operation triggers provider selection.
- Providers are located via `ServiceLoader`; if multiple providers exist, **the order in which they are found is implementation-specific**.
- If no provider is found, the built-in resolver is used.

The phrase "implementation-specific" is **an explicitly documented limit**. Do not write tests or configurations relying on an arbitrary order such as "provider A is always picked before provider B." If a consistent provider is required, control the classpath/module path and packaging, and verify in the operating environment.

### 5.4. Three Levels to Separate: Required, Allowed, and Unspecified

When reading a contract, classify each statement:

| Level | Example | Consequence for applications |
|---|---|---|
| **Required / Specified** | `jwebserver` defaults to port `8000` and binds loopback per the tool spec | Can be expected within the documented tool/version scope |
| **Allowed to vary** | Resolver provider discovery order is implementation-specific | Do not hard-code assumptions about a single order |
| **Unspecified** | Specific JIT optimization strategy for all reflection calls | Do not use as a correctness condition for business logic |

Even when a default value is documented, an application may still prefer specifying it explicitly in operational environments to prevent configuration drift and avoid relying on unnecessary defaults.

## 6. Reading JDK Tool Documentation: Contracts of `jwebserver` and `javadoc`

### 6.1. `jwebserver`: Read the Man Page Before Use

The [JDK 27 `jwebserver` Tool Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html) states:

- A static server intended for prototyping, testing, and debugging.
- Supports HTTP/1.1 only; does not provide HTTPS/HTTP/2.
- Serves `GET`, `HEAD`; other methods return `405` or `501` depending on the case.
- Binds loopback, port `8000`, and current directory by default.
- Provides `-b`, `-p`, `-d`, `-o` options for control.

Example for an existing static content directory:

~~~shell
jwebserver -b 127.0.0.1 -p 8000 -d public
~~~

**What can be concluded:** When the appropriate tool and version are present, the command above configures the server to serve the `public` directory over loopback on port `8000`; actual responses depend on the directory and available assets.

**What cannot be concluded:** That the tool includes full TLS, authentication, routing, and operational characteristics of a production web server. Those are outside its published goals and contract.

To check a command in the JDK you are running, execute `jwebserver --help` and compare against the documentation **for the same version**, especially when writing scripts intended for long-term use.

### 6.2. `{@snippet}`: Identify This as Documentation Tool Syntax

JEP 413 added snippet support in `javadoc`'s **standard doclet**. For syntax and rendering rules, read:

- [JavaDoc Documentation Comment Specification for the Standard Doclet — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html).
- [`javadoc` Tool Specification — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html).

A small example:

~~~java
/**
 * A standalone example in documentation:
 * {@snippet lang="java" :
 *     String message = "  Java 18  ".strip();
 *     System.out.println(message); // Java 18
 * }
 */
public class ApiExample {
}
~~~

Documentation can be generated with:

~~~shell
javadoc -encoding UTF-8 -d api-docs ApiExample.java
~~~

`{@snippet}` blocks must be processed by a standard doclet that supports this feature. Do **not** assume snippets are compiled and tested automatically; maintain separate tests to ensure examples remain valid after code changes.

A common misconception: "JEP 413 creates new syntax for every Java file." In reality, snippet content lives inside **documentation comments** and belongs to Javadoc's documentation mechanism; it does not alter general Java expression syntax under the JLS.

## 7. Reading Version-Specific Docs: `Since`, `--release`, and Runtime

### 7.1. Distinguish Five Verification Dimensions

A project may build with JDK 27 while needing to run on JDK 17. At minimum, distinguish:

| Question | Verification tool / source | Do not confuse with |
|---|---|---|
| Which Java syntax does the source use? | Versioned JLS; `javac --release` or `--source` | Which APIs exist in the platform |
| Which version's APIs does the code reference? | `Since` and API spec; `javac --release` | Setting only `--target` |
| What minimum JVM does the generated class file require? | JVMS and class file format; `javap -verbose` if needed | Runtime default charset behavior |
| How does the actual runtime behave? | Run on the target JDK; matching-version API/tool docs and release notes | Merely compiling successfully |
| How does the JDK optimize internally? | JEPs, release notes, diagnostics, or specific JDK source | Guaranteeing identical behavior on every implementation |

`javac`'s `--release` specifies language rules, target class file version, **and the supported platform API set for the chosen release**. It is better than using `--source`/`--target` alone when you need to restrict APIs to an older release. However, `--release` **does not emulate an older release's runtime**, does not change the running system's charset, does not guarantee third-party library compatibility, and does not substitute for testing on a real JDK.

Check the current documentation: [`javac` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html). Supported `--release` values cover the current version and a set of prior releases; **check `javac --help`**, as not every compiler supports every older release.

### 7.2. Practice Verifying a Java 18 API From a Modern JDK

The `InetAddressResolverProvider` class appeared in Java 18. Create `ApiSince18.java`:

~~~java
import java.net.spi.InetAddressResolverProvider;

public final class ApiSince18 {
    private InetAddressResolverProvider resolverProvider;

    public String describe() {
        return resolverProvider == null
                ? "No custom resolver installed"
                : resolverProvider.name();
    }
}
~~~

If using a `javac` that supports both `--release 17` and `--release 18`, compare:

~~~shell
javac --release 17 ApiSince18.java
javac --release 18 ApiSince18.java
~~~

**Expected results:**

- With `--release 17`, the compiler rejects the reference to `java.net.spi.InetAddressResolverProvider` because that API did not exist in that release.
- With `--release 18`, the API reference is valid and the file compiles, assuming no other errors.

This tests **compile-time API availability**, not whether a resolver actually initializes or how a hostname resolves. To test provider selection, install a provider via the SPI and run in a fresh JVM with explicit configuration.

### 7.3. Verifying Runtime Environment Differences

For any running JDK, record its configuration before comparing:

~~~shell
java -version
javac -version
java -XshowSettings:properties -version
java --list-modules
~~~

Relevant output to record includes the Java/JVM version, vendor, `file.encoding`/`native.encoding` if studying charsets, and whether required JDK modules are present. On Windows, macOS, or Linux, script output collection and parsing may differ; avoid tying test logic solely to text output formatting when an API/tool contract is available.

For projects targeting multiple JDKs, include a template in the report:

~~~text
JDK used to compile:
Target --release:
JDK used to run:
JDK vendor:
OS / locale:
Important modules/options:
Observed result:
Relevant specification clauses:
What remains unverified:
~~~

This turns a technical claim into a reproducible result.

## 8. Five Scenarios Applying the Workflow to Java 18

### 8.1. JEP 400 — UTF-8 by Default: Recognizing the Right API Contract

**Question:** "Java 18 defaults to UTF-8, so do all text-reading APIs use UTF-8 and do all consoles display UTF-8?"

**Lookup:**

1. JEP 400: rationale for standardizing the default charset and compatibility scope.
2. [`Charset` API on JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html): each JVM has a default charset, normally UTF-8 unless altered in an implementation-specific way.
3. Specific APIs such as `Files.readString(Path)`: this overload already mandates UTF-8 in its own contract.
4. Migration guides for the default charset and stream/console differences in relevant environments.

**Proper conclusion:** The default charset is normally UTF-8 starting in JDK 18, but you must check **whether an API actually uses the default charset**. APIs with their own charsets, network protocols, and consoles cannot be lumped into a single claim.

Targeted verification example:

~~~java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class CharsetEvidence {
    public static void main(String[] args) throws Exception {
        System.out.println("Default: " + Charset.defaultCharset());

        String sample = "Xin chào — 日本語";
        Path path = Path.of("sample-utf8.txt");
        Files.writeString(path, sample, StandardCharsets.UTF_8);

        String loaded = Files.readString(path, StandardCharsets.UTF_8);
        if (!sample.equals(loaded)) {
            throw new AssertionError("Data mismatch after round-trip");
        }
        System.out.println("Round-trip UTF-8: OK");
    }
}
~~~

Testing `Files.writeString`/`readString` with `StandardCharsets.UTF_8` proves the behavior of an **explicitly specified charset**, not that UTF-8 is the charset of all data on the machine. To check default-charset effects, create a separate test using the overload that omits a charset while controlling input data.

### 8.2. JEP 408 — Simple Web Server: Separating JDK Tools From Java SE Standards

**Question:** "Can I require every Java 18 runtime to provide the `jwebserver` command?"

**Lookup:**

1. JEP 408 confirms the feature was introduced in JDK 18.
2. API page for [`SimpleFileServer` in module `jdk.httpserver`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html).
3. [`jwebserver` tool spec](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html) defines the command, options, and limits.
4. Check whether the distribution in use includes `jdk.httpserver`/`jwebserver`.

**Proper conclusion:** This is a JDK tool/API capability, not a Java language syntax rule or a production web server required in every Java SE environment.

### 8.3. JEP 413 — Snippets in Javadoc: Check Tool Features, Do Not Infer From Code Syntax

**Question:** "Does a runnable-looking snippet mean Java examples in Javadoc have been tested?"

**Lookup:** JEP 413 → standard doclet spec → `javadoc` command docs → project tests.

**Proper conclusion:** The standard doclet can display code blocks, select regions, and apply markup starting in Java 18. It does not replace compiling/testing the examples. When an API changes, snippets must be updated and tested like regular source code.

### 8.4. JEP 418 — Resolver SPI: Watch for the Keyword "implementation-specific"

**Question:** "If I add two `InetAddressResolverProvider`s, can I guarantee which provider gets chosen first?"

**Lookup:** JEP 418 → `InetAddressResolverProvider` API → `ServiceLoader` and application packaging.

**Proper conclusion:** The API explicitly states that the order in which providers are found is implementation-specific; only the resolver from the first provider found is used to establish the system-wide resolver. If none is found, the JDK uses the built-in resolver. An arbitrary order cannot be relied upon as a business guarantee.

To verify, launch a fresh JVM with a controlled module path/classpath and inspect lookup results. Do not test by re-running `getByName` in the same JVM while ignoring caching or existing initialization state.

### 8.5. JEP 416 — Core Reflection: Separate Public Behavior From Internal Execution

**Question:** "Does JEP 416 make `MethodHandle` a new API and change how `Method.invoke` throws exceptions?"

**Lookup:**

1. JEP 416 concerns **reimplementing core reflection**.
2. `java.lang.invoke.MethodHandle` dates from Java 7, while `java.lang.reflect.Method` dates from Java 1.1.
3. `Method.invoke` still specifies its public behavior and `InvocationTargetException` in the API spec.
4. JDK 22 release notes confirm the old reflection implementation was removed; the legacy-mode flag from JEP 416 became a no-op.

**Proper conclusion:** JEP 416 uses a pre-existing mechanism to replace the internal implementation. It does not change `Method.invoke`'s public contract into `MethodHandle.invokeExact`'s contract.

This is also a warning about historical docs: options useful during a transition period may no longer have any effect on modern JDK releases.

## 9. Reading Keywords and Technical Phrasing: Avoiding Misreading Guarantees

When reading API pages or tool specs in English, do not overlook conditional wording:

| Phrasing | How to read | Risk if ignored |
|---|---|---|
| `must`, `shall`, `is required to` | Obligation/constraint within the text's context | Turning a requirement into an optional hint |
| `may`, `can` | Possible, permitted | Turning a possibility into a mandatory guarantee |
| `implementation-specific` | The implementation may decide within stated bounds | Depending on a result true only on the tested JVM |
| `unspecified` | The spec makes no concrete commitment here | Writing logic tied to an accidentally observed value |
| `since` | Release when the API/member was introduced | Confusing a class's milestone with an individual method's milestone |
| `deprecated` / `for removal` | Discouraged with a deprecation path, potentially toward removal | Putting an API scheduled for removal into long-term design |
| `preview` / `incubating` | Experimental feature with its own lifecycle/conditions | Treating the feature as an unconditional stable contract |

Exact meanings still depend on **textual context**. For instance, `implementation-specific` in `InetAddressResolverProvider` accompanies a clear statement about provider ordering; it does not mean the entire resolver behavior is "unspecified."

**Limits of testing:** A test only reveals what happened in the environment and conditions executed. If the docs state a result is implementation-specific, running the test 1,000 times on the same JVM still does not turn that result into a guarantee for all implementations.

## 10. Building an "Evidence Profile" for an Upgrade Decision

A team needs to conclude: "Can we upgrade the application from JDK 17 to JDK 27 without depending on legacy default charset behavior?" Instead of just running `java -version` and declaring "compatible," create a profile:

| Field | Example applied to charsets |
|---|---|
| **Assumption to verify** | External data read/write sites already specify encodings explicitly |
| **Relevant change** | JEP 400, effective from Java 18 |
| **Authoritative source** | `Charset` API on target JDK; specific I/O API contracts |
| **Code potentially affected** | `new String(bytes)`, `String.getBytes()`, readers/writers without a charset argument |
| **Environmental conditions** | OS, locale, `file.encoding`, encoding of legacy data |
| **Test** | Vietnamese/Unicode round-trip; real datasets in source charset; compare JDK 17 vs. target JDK |
| **Scoped conclusion** | Tested data flows read/write properly under the recorded configuration; other sources require separate assessment |
| **Action** | Add explicit charsets at data exchange boundaries; add regression tests |

Reusable short template:

~~~text
Claim:
Scope (language / Java SE API / JDK API / tool / implementation):
Introduced in version:
Running JDK version:
Authoritative source + relevant section:
Conditions, exceptions, implementation-specific behavior:
Minimal code or configuration to verify:
Observed result:
Guaranteed conclusion:
What is not yet guaranteed:
~~~

Writing this down helps reviewers separate **what is certain by specification** from **technical assumptions requiring testing**. It also keeps the decision useful when upgrading from the current JDK to newer versions.

## 11. Practice Exercises with Evaluation Guidance

### Exercise 1 — Pick the Right Source for Each Question

Identify the first source to read, then the second source to cross-check:

1. "In an overload expression, why does `int` choose `long` instead of `Integer`?"
2. "Can an older JVM load a class file compiled for a newer version?"
3. "When does `InetAddressResolverProvider` select a provider?"
4. "Which address does `jwebserver` bind to by default?"
5. "Does JDK 22 still have a flag to revert to legacy reflection?"

**Passing criteria:** Pick, in order, JLS, JVMS, `InetAddressResolverProvider` API, `jwebserver` tool spec, and JDK 22 release notes. Explain why a JEP is only a supporting source in each question.

### Exercise 2 — Distinguish New API from New Implementation

Open JEP 416, `MethodHandle` Javadoc, and `Method` Javadoc. Write three cited sentences: when each API appeared; what JDK 18 changed; and the public contract still applying when calling `Method.invoke`.

**Passing criteria:** Do not claim `MethodHandle` was invented in Java 18; do not alter the exception type of `Method.invoke`.

### Exercise 3 — Test `--release` to Confirm API Boundaries

Using `ApiSince18.java` from Section 7.2, compile with `--release 17` and `--release 18` if the compiler supports both. Record the error message (if any), compiler version, and explain the outcome.

**Passing criteria:** Conclude only about API availability/source compatibility, not runtime resolver lookup.

### Exercise 4 — Identify Environmental Limits

Open JEP 400, the `Charset` API, and a text-reading API with a `Charset` overload. Rewrite an external read/write flow to use an explicit charset, testing with Vietnamese strings and accented data.

**Passing criteria:** Do not use the default charset as the source of truth for data sent from another system.

### Exercise 5 — Refute an Unspecified Inference

A colleague says: "Testing on my machine shows resolver provider A is always chosen first, so let's use that as our priority mechanism." Cite an API specification passage to refute it, then propose an alternative test/configuration.

**Passing criteria:** Point out the `implementation-specific` keyword on provider ordering, and propose packaging/registering a single intended provider instead of relying on ordering.

## 12. Continuing to Look Things Up as the JDK Evolves

At the time of writing (November 2026), Java SE 27 has official documentation published. When working with another JDK, **replace the version number in the documentation URL** with the exact version you are running. If a feature introduced in Java 18 still exists in a newer version, use the **latest contract of the target version** to draw conclusions.

Durable lookup habits:

1. Record the actual JDK/JVM version and vendor.
2. Read the JEP to identify **motivation and scope of change**.
3. Read the corresponding JLS/JVMS or API/tool specification to identify **what is guaranteed**.
4. Read release notes/migration guides across intermediate releases to spot **behavior changes, deprecations, or removals**.
5. Verify code and configuration in the **target environment**; save reproduction conditions.
6. If results contradict documentation, check version differences, vendor, configuration, and known issues before concluding the specification is wrong.

Avoid relying on options specific to old versions, implementation details, or preview features whose lifecycle has changed. This puts into practice the requirement to **retain only knowledge that remains valuable on modern JDKs**.

## 13. Primary Sources to Bookmark with Technical Notes

| Topic | Official source |
|---|---|
| Goals and scope of Java 18 changes | [JEP 400](https://openjdk.org/jeps/400), [JEP 408](https://openjdk.org/jeps/408), [JEP 413](https://openjdk.org/jeps/413), [JEP 418](https://openjdk.org/jeps/418), [JEP 416](https://openjdk.org/jeps/416) |
| Versioned Java SE/JDK documentation system | [Java SE & JDK 27 Specifications](https://docs.oracle.com/en/java/javase/27/docs/specs/index.html) |
| Language and JVM | [JLS 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/index.html), [JVMS 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/index.html) |
| Overview of Java SE/JDK modules | [API Specification — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/) |
| Default charset contract | [`Charset` API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html) |
| Simple Web Server tool and API | [`jwebserver` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html), [`SimpleFileServer` API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html) |
| Javadoc snippets | [JavaDoc Comment Specification — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html), [`javadoc` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) |
| Resolver SPI | [`InetAddressResolverProvider` API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html) |
| Reflection and MethodHandle | [`Method` API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html), [`MethodHandle` API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandle.html) |
| Compiling for a release | [`javac` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) |
| Upgrade compatibility | [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html), [JDK 18 Release Notes](https://www.oracle.com/java/technologies/javase/18-relnote-issues.html), [JDK 22 Release Notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html) |

**Key takeaway:** JEPs explain *why and what changed*, Java SE specifications and API/tool docs determine *which behaviors are guaranteed*, while release notes and tests on the target JDK answer *which version and environmental limits still apply*. Only by separating these three layers of evidence can you apply Java 18 improvements accurately and sustainably on modern JDKs.
