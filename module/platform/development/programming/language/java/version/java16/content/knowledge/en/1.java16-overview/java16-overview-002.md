# Reading JEPs, Since Tags, and API Specifications to Scope Java 16 Accurately

> **Chapter:** Java 16 Overview  
> **Scope:** A method for finding evidence of when a feature or API appeared, when it became finalized, and whether it should still be used in modern Java. This is a lookup skill for the **JAVA_VERSION_JAVA16** module, not a checklist for re-learning experimental Java 16 APIs.

## Learning Objectives

After completing this lesson, you will be able to:

1. Read the **Status**, **Target**, and scope description of a JEP accurately.
2. Locate the **Since** tag at the **method**, **class**, or **module** level in Javadoc, then read the API contract instead of looking only at the version number.
3. Use the **Java Language Specification (JLS)**, tool documentation, and release notes when a topic is not a Java method.
4. Distinguish **first previewed/incubated**, **first available**, **first finalized**, and **still appropriate in the target JDK**.
5. Independently verify a claim about Java 16 using official sources and a controlled compilation check.

## 1. Why Verify Scope Instead of Memorizing Feature Names?

The statement "feature X has been around since Java 16" can mean several different things:

- X **was proposed or present as a preview/incubator** in Java 16.
- X **became a finalized feature** in Java 16 after earlier preview releases.
- A **new method** was added to the standard library as of Java 16.
- A **tool** or JVM behavior changed in Java 16, even though the underlying tool or technology existed earlier.
- X **still runs** on Java 16, but actually originated in Java 9, 11, 14, or 15.

These meanings are not equivalent. For example, `record` appeared as a preview feature in Java 14 but only became a finalized language feature in **Java 16**. Conversely, `sealed` was present in Java 16 as a preview feature and became finalized in **Java 17**. Both relate to Java 16, yet only `record` meets the criterion "stable as of Java 16."

To keep your knowledge useful on supported JDKs, prove **two separate facts**:

1. **Origin:** Which Java release introduced the feature or API, and what was its status at that time?
2. **Current relevance:** Does it still exist in your target JDK, is it still supported, and is it still the recommended approach?

Do not treat old preview syntax as a template for new projects simply because a JEP once targeted Java 16.

## 2. Choosing the Right Source for Each Kind of Claim

| What Needs Verification | Source to Open First | What That Source Answers |
| --- | --- | --- |
| Does a major language/JDK change belong to Java 16? | **JEP** + per-version change summary | Goals, maturity level, and what changed |
| Which version introduced a method like `Stream.toList()`? | **API Javadoc**, checking `Since` on the method itself | Version that introduced the API; signature, contract, and exceptions |
| How does `record` or `instanceof` syntax behave exactly? | **JLS** for the exact version | Grammar rules, type checking, variable scoping, compile errors |
| How do `jpackage` or `javac`/`java` options behave? | Tool guide and **release notes** | Usage, OS limitations, behavioral changes |
| How did GC, metaspace, or module encapsulation change? | JEPs, release notes, JVM/operations docs | Runtime-level behavior; options and observable impact |
| Is an API still appropriate on Java 21/25 or the target JDK? | **Javadoc and release notes of the target JDK** | Current status, deprecated/removed markers, contract changes |

**Order of precedence when sources seem to conflict:** Treat the **specification and Javadoc of the version under review** as authoritative for syntax and API contracts; use JEPs to understand motivation, scope, and JDK integration history; and use release notes to verify what actually shipped, along with known limitations and implementation changes. A JEP is an enhancement proposal document, **not a substitute for the API contract or the JLS**.

### Four Questions to Ask Before Reading Documentation

1. **What kind of subject is it?** Language syntax, API method, tool, JVM feature, or module?
2. **Which version milestone is being asked about?** First appearance, first finalized release, or current version?
3. **What evidence is needed?** JEP, `Since` tag, JLS, tool manual, or release notes?
4. **Is stability required?** If so, exclude preview/incubator items in the source release from the "finalized" set.

## 3. How to Read a JEP Without Drawing Wrong Conclusions

A JEP (*JDK Enhancement Proposal*) describes a proposed change for OpenJDK. For example:

- [JEP 395 — Records](https://openjdk.org/jeps/395).
- [JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394).
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392).
- [JEP 397 — Sealed Classes (Second Preview)](https://openjdk.org/jeps/397).

When reading a JEP, note the following sections:

| JEP Section | How to Read It | Reasoning Error to Avoid |
| --- | --- | --- |
| **Title / Summary** | The problem the change solves and its actual scope | Inferring from the title that the whole feature is already stable |
| **Status** | Processing state of the JEP, e.g., delivered/completed | Treating `Delivered` as synonymous with "no longer preview" |
| **Target** | The JDK release the JEP targets or was delivered in | Treating "targeted" as sole proof that the API shipped in the release |
| **Preview / Incubator** in title/body | Experimental maturity at release time | Learning that experimental syntax as current standard syntax |
| **Goals / Non-Goals / Description** | Exactly what is added and what is out of scope | Attributing capabilities to the JEP not stated in its goals |
| **Compatibility / Risks / Alternatives** | Limitations and upgrade considerations | Ignoring compatibility risks because the feature looks concise |

**Important:** A JEP in delivered status can still be **preview** or **incubator**. JEP 397 was delivered for Java 16, yet its very title states that `sealed` was in its **second preview**. The actual status of the **feature** must be read from the title, description, and release documentation together, rather than relying only on the `Status` of the **proposal**.

### Example 1 — Finding the Finalization Milestone for `record`

Tracing the history:

| Version | JEP | Status of `record` |
| --- | --- | --- |
| Java 14 | [JEP 359](https://openjdk.org/jeps/359) | First preview |
| Java 15 | [JEP 384](https://openjdk.org/jeps/384) | Second preview |
| **Java 16** | **[JEP 395](https://openjdk.org/jeps/395)** | **Final / permanent** |

Cross-check [Java Language Changes — Java SE 16](https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html): `record` is a finalized feature and does not require `--enable-preview` when compiling for Java 16.

**Accurate conclusion:** "`record` became a finalized language feature in Java 16, following earlier preview releases." Do not write "`record` was first invented in Java 16."

### Example 2 — `instanceof` Pattern Matching Was Not Brand-New in Java 16

Similar history: [JEP 305](https://openjdk.org/jeps/305) (preview in Java 14), [JEP 375](https://openjdk.org/jeps/375) (second preview in Java 15), and then [JEP 394](https://openjdk.org/jeps/394) (final in **Java 16**). This is stable syntax:

```java
Object input = "hello";
if (input instanceof String text) {
    System.out.println(text.length());
}
```

To understand why the variable `text` can only be used in certain positions, read the rules on *pattern variables* and control-flow-based scoping in the **JLS**, not just the examples in the JEP.

### Example 3 — Reading "Delivered" vs. "Finalized"

- [JEP 397](https://openjdk.org/jeps/397): `sealed` in Java 16 was **second preview**.
- [JEP 409](https://openjdk.org/jeps/409): `sealed` became **final in Java 17**.
- [JEP 338](https://openjdk.org/jeps/338): The Vector API was an **incubator in Java 16**. When you need a vector API, check the API and support status in your target JDK.
- [JEP 393](https://openjdk.org/jeps/393): The Foreign-Memory Access API was in its **third incubator** in Java 16; native-access APIs later went through additional design iterations. If you need this capability on a modern JDK, study [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454), finalized in Java 22, rather than copying Java 16 incubator code.

Key mindset to keep: **an experimental version and the finalized API version do not necessarily share the same package name, signatures, or usage.**

## 4. How to Find and Interpret `Since` in Javadoc

Open the [Java SE 16 API Documentation](https://docs.oracle.com/en/java/javase/16/docs/api/index.html), choose the module, package, and class/interface, and **scroll to the Method Details** section for the method you are checking.

For example, open [`java.util.stream.Stream` (Java SE 16)](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html):

1. Locate the exact **`toList()`** method entry rather than reading only the top of the `Stream` interface page.
2. Note the signature: `default List<T> toList()`.
3. Read **Since: 16** under **Method Details**. That is the evidence this method has existed since Java 16.
4. Read the contract: the returned list is **unmodifiable**; attempting to modify it throws `UnsupportedOperationException`.
5. Check the same method in the Javadoc of your **target JDK**, especially when building code across multiple versions.

Do the same for **`mapMulti(...)`**: **Since: 16** appears in the method description. The Javadoc also explains that it emits **zero to many** elements per input element, notes cases where it fits better than `flatMap`, and states the requirements for the callback.

### `Since` Is Not a Blanket Label for the Whole Page

An interface may have been added long ago while a specific method was added later:

| Lookup Scope | Result | Correct Conclusion |
| --- | --- | --- |
| Interface `Stream` | `Since: 1.8` (Java 8) | The Stream API has existed since Java 8 |
| `Stream.toList()` | `Since: 16` | The `toList()` method has existed since Java 16 |
| `Stream.mapMulti(...)` | `Since: 16` | The `mapMulti` method has existed since Java 16 |
| `Stream.takeWhile(...)` | `Since: 9` | Not a new Java 16 API |

**Common mistake:** Seeing `Stream` marked Java 8 and concluding `stream.toList()` works on Java 8; or seeing a method in the Java 16 documentation and concluding it was added **in** Java 16. Both are wrong because you must check the `Since` tag on the **exact member**.

If a member does not display a `Since` tag, **do not guess** its first version. Inspect Javadoc from consecutive releases, **New API**/**API changes** listings, release notes, and source history if needed. Sometimes you also need to distinguish a specific overload from existing overloads.

### `Since` Tells You When It Appeared; the API Description Tells You How to Use It

Do not stop at the number `16`. For any API, read:

- **Signature, type parameters, Parameters, Returns:** data types and what the API promises.
- **Throws:** specified exceptions.
- **API Note / Implementation Requirements:** usage notes or implementation requirements, where present.
- **Since:** the version in which the API first appeared.
- **Deprecated / forRemoval:** warnings if the API is no longer recommended.

For example, both `stream.toList()` and `stream.collect(Collectors.toList())` produce a list. However, **`Stream.toList()` guarantees an unmodifiable list**, whereas `Collectors.toList()` **makes no guarantee** about a specific list type or mutability. That is a difference in **contract**, which you cannot learn from `Since` alone.

> In Javadoc, `Since` comes from the source documentation; by itself, it does not guarantee that third-party libraries, Android, or custom JDKs behave identically to standard Java SE. Always verify against the actual deployment platform.

## 5. When There Is No `Since`: Reading Language Specs or Tool Docs

### 5.1. For Java Syntax: Check the JLS for the Version

`record` and `instanceof String text` are **language syntax**. There is no "`record()` method" to look up in Javadoc for a `Since` tag. Use:

- [JLS Java SE 16 — Chapter 8: Classes](https://docs.oracle.com/javase/specs/jls/se16/html/jls-8.html), which defines *record classes*.
- [JLS Java SE 16 — Chapter 15: Expressions](https://docs.oracle.com/javase/specs/jls/se16/html/jls-15.html), which specifies the rules for `instanceof` expressions.
- [Java Language Changes (Java SE 16)](https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html) to confirm when the syntax became finalized.

**JEPs answer "why and in which release"; the JLS answers "what syntax is allowed, its semantics, and its constraints."** When facing subtle questions such as which branches can access a pattern variable, a reliable answer must come from the JLS or version-specific language documentation.

### 5.2. For `jpackage`: Check Tool Guides and Release Notes

`jpackage` is a **packaging tool**, not a method in `java.base`. Do not look only in Java class Javadoc.

Appropriate sources:

- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392).
- [JDK 16 Release Notes](https://www.oracle.com/java/technologies/javase/16-relnote-issues.html).
- The `jpackage` manual for the **JDK used to perform packaging**.

The release notes state that `jpackage` was an incubating tool in Java 14/15 and **became an official tool in Java 16**, while its module name moved from `jdk.incubator.jpackage` to `jdk.jpackage`. That is exactly the kind of distinction you cannot verify by looking at an API `Since` tag.

For modern projects, follow the syntax and packaging requirements of the **JDK performing the build**. Installer formats, OS tools, and application signing options vary by platform.

### 5.3. For JVM Behavior: Check JEPs, Release Notes, and Runtime Docs

For example:

- [JEP 387 — Elastic Metaspace](https://openjdk.org/jeps/387): improves Metaspace memory management and reclamation in JDK 16.
- [JEP 376 — ZGC: Concurrent Thread-Stack Processing](https://openjdk.org/jeps/376): moves part of ZGC's thread-stack processing to run concurrently.
- [JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396): changes the **default** encapsulation of internal APIs in Java 16; [JEP 403](https://openjdk.org/jeps/403) tightened the policy further starting in Java 17.

These JEPs describe **platform behavior or policy**. You cannot infer memory savings, GC pause times, or whether a library will run merely from a `Delivered` status or a `Since` tag; you must test the application and verify on the target JDK.

## 6. Verification Matrix for Frequently Confused Java 16 Topics

| Topic | Milestone to Note | Appropriate Evidence | Should It Be Considered **Stable as of Java 16**? |
| --- | --- | --- | --- |
| `record` | Preview Java 14/15; **final Java 16** | JEP 395 + language changes doc + JLS 16 | **Yes** |
| Pattern matching for `instanceof` | Preview Java 14/15; **final Java 16** | JEP 394 + JLS 16 | **Yes** |
| `Stream.toList()` | **Since: 16** | Method Javadoc | **Yes** |
| `Stream.mapMulti(...)` | **Since: 16** | Method Javadoc | **Yes** |
| `jpackage` | Incubator Java 14/15; **production-ready Java 16** | JEP 392 + release notes | **Yes**, packaging tool |
| Unix-domain socket channels | Added in Java 16 | JEP 380 + NIO/API docs | **Yes**, where supported by platform |
| Strong encapsulation of JDK internals | Default tightened in Java 16, continued in Java 17 | JEP 396 + JEP 403 | **Yes**, as an upgrade-impacting change to note |
| `sealed` | **Preview Java 16**, final Java 17 | JEP 397 + JEP 409 | **No**, if the criterion is final in Java 16 |
| Vector API | **Incubator Java 16** | JEP 338 + status in target JDK | **No**, not an official API as of 16 |
| Foreign-memory incubator | Experimental in Java 16; finalized API later | JEP 393 + JEP 454 | **No**, do not learn the incubator version as modern API |
| `jlink` | Introduced in **Java 9** | Tool docs / module system | **No**, not a new Java 16 feature |
| Text blocks | **Final Java 15** | JEP 378 + language changes doc | **No**, not a new Java 16 feature |

Note: "Yes" in the final column only concludes **the stabilization or change milestone in Java 16**. To know how to implement it in modern Java, you still need to read the target JDK's documentation and evaluate fit for your system.

## 7. Self-Verifying with `javac --release`

Specifications and documentation are the primary sources, yet a quick compilation check helps catch version-milestone mistakes. Create `ApiSinceCheck.java`:

```java
import java.util.List;
import java.util.stream.Stream;

public class ApiSinceCheck {
    public static void main(String[] args) {
        List<String> result = Stream.of("alpha", "beta")
                .map(String::toUpperCase)
                .toList();
        System.out.println(result);
    }
}
```

On a sufficiently recent JDK that still supports compilation targets 15 and 16, run:

```bash
javac -version
javac --release 16 ApiSinceCheck.java
java ApiSinceCheck
```

The program prints `[ALPHA, BETA]`. Next, try:

```bash
javac --release 15 ApiSinceCheck.java
```

The second compilation must fail because **`Stream.toList()` was not part of the Java SE 15 API**. This check aligns with Javadoc `Since: 16`. If a JDK or `--release` target is not supported by your installed tool, use a JDK build that supports the targets you need to compare.

### What Does `--release` Verify?

When compiling, `javac --release 16` constrains syntax and public Java SE APIs to target 16, and generates bytecode compatible with that class file level. It is far more reliable than installing a newer JDK, compiling with default flags, and assuming the code will run on Java 16.

However, `--release` **does not guarantee** that:

- All third-party dependencies are compatible with the target JDK.
- All runtime branches, reflection calls, and dynamic operations work properly.
- Services, native libraries, JVM modules, or operational tools exist on every OS.
- A preview feature from an **older Java version** can be re-enabled on a modern `javac`. `--enable-preview` must follow the rules of the compiler version you are running.

For `record` or `instanceof` patterns, read the JLS/release notes and JEPs first; do not use a compilation result on a single JDK as a substitute for analyzing preview history.

## 8. Distinguishing "Present in JDK 16" from "Recommended for Modern Projects"

Suppose you read older documentation mentioning a module starting with `jdk.incubator.` or an `--illegal-access` flag. That is a cue to **re-check your target JDK**. An experimental API may have been renamed or redesigned; a transitional access flag may no longer work in later releases.

Apply this short workflow:

```mermaid
flowchart TD
    A["Find a feature/API associated with Java 16"] --> B{"Is it syntax, API, tool, or JVM?"}
    B --> C["Open Java 16 JEP and release notes"]
    B --> D["Open Javadoc Since or JLS/tool docs"]
    C --> E{"Final/production-ready in Java 16?"}
    D --> E
    E -->|Yes| F["Check contract on target JDK"]
    E -->|Preview/incubator| G["Find finalization milestone and current API"]
    G --> F
    F --> H{"Still supported and appropriate?"}
    H -->|Yes| I["Include in guidance and project"]
    H -->|No| J["Note history, choose current solution"]
```

For example, with the **Vector API**: having a JEP in Java 16 only confirms the Vector API project had an incubator release there. You must check the API and status in your **deployment JDK** before using it. For the **Foreign Function & Memory API**, refer to the finalized version in Java 22 or later instead of Java 16 incubator examples. For **`record`**, you can use the finalized syntax on supported modern JDKs.

## 9. Recording Verification Results So Others Can Audit Them

A good verification note separates **claim**, **evidence**, **conclusion**, and **applicability scope**. For example:

| Note Field | Sample Value |
| --- | --- |
| Subject | `Stream.toList()` |
| Change type | Method added to Java SE API |
| Proven milestone | Java 16 |
| Primary source | Javadoc `Stream`, Method Details → `toList()` → `Since: 16` |
| Key contract | Returns an unmodifiable `List` |
| Secondary check | Compiles with `--release 16`, fails with `--release 15` |
| Conclusion scope | Standard API; verify actual build/runtime JDK |

For `record` syntax, replace "Javadoc Since" with "JEP 395 + Java Language Changes + JLS 16." For `jpackage`, replace it with "JEP 392 + release notes + tool documentation on the target JDK." The goal is not to collect as many links as possible; the goal is for **each claim to be backed by the right authoritative source**.

### Common Mistakes

1. **"JEP Target is 16, so it was stable in 16."** Wrong: distinguish preview/incubator from final and verify what actually shipped.
2. **"This class appears in the Java 16 docs, so the class was added in Java 16."** Wrong: check `Since` or API history.
3. **"The `Stream` interface appeared in Java 8, so `toList()` has existed since Java 8."** Wrong: check `Since` on the specific method.
4. **"With `--enable-preview`, Java 16 preview code runs on every newer JDK."** Wrong: preview features are tied to a specific release and may change or be removed.
5. **"This API has `Since: 16`, so it should definitely be used in every new project."** Wrong: you also need to check for deprecated/removed status, runtime constraints, and system requirements.
6. **"Reading only the JEP is enough to understand `instanceof` or `record`."** Wrong: when exact syntax rules matter, you must read the JLS.

## 10. Practice Exercises

### Exercise 1 — Choose the Right Source

For each question, name the **primary source** you would use and explain why:

a. "Which Java version added `Stream.mapMulti(...)`?"  
b. "Can an `instanceof` pattern variable be used in the `else` branch?"  
c. "Was `jpackage` an official tool in Java 16?"  
d. "By what percentage does ZGC reduce pause times in my application?"

**Reference answers:** (a) Javadoc `Since` on the method; (b) JLS; (c) JEP 392 and release notes; (d) measure under your system's real workload, using GC documentation to interpret results.

### Exercise 2 — Fact-Check an Incorrect Claim

An article states: "Java 16 added `sealed class` as a stable feature, so it can be used like `record` without preview."

Do the following:

1. Read JEP 397 and the Java 16 Java Language Changes document.
2. Find the finalization release from JEP 409.
3. Rewrite the statement using the exact **two milestones**: preview in Java 16, final in Java 17.

### Exercise 3 — Verify API Milestones

Look up the `Since` tags of `Stream.toList()`, `Stream.mapMulti(...)`, and `Stream.takeWhile(...)`. Then explain why a program using `takeWhile` compiles with `--release 11`, whereas one using `toList()` does not.

### Exercise 4 — Create an Evidence Record

Pick **one** of: `record`, `instanceof` pattern, `jpackage`, or Unix-domain socket channels. Record:

- Which category the feature belongs to.
- The primary source proving its Java 16 milestone.
- Its status in Java 16.
- If the API/tool evolved later, which source helps determine how to use it on your current JDK.
- One practical limitation to check before adopting it.

## Official Documentation to Bookmark

| Document | When You Need It |
| --- | --- |
| [Java SE 16 — API Specification](https://docs.oracle.com/en/java/javase/16/docs/api/index.html) | Check `Since`, method signatures, and Java 16 API contracts |
| [`Stream` API, Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html) | Compare `toList()`, `mapMulti()`, `takeWhile()` |
| [Java Language Changes — Java SE 16](https://docs.oracle.com/en/java/javase/16/language/java-language-changes.html) | Preview/final milestones for records, pattern matching, and sealed classes |
| [JLS Java SE 16](https://docs.oracle.com/javase/specs/jls/se16/html/index.html) | Exact syntax rules and language semantics |
| [JDK 16 Release Notes](https://www.oracle.com/java/technologies/javase/16-relnote-issues.html) | What actually shipped, tools, and JVM changes |
| [JEP 394](https://openjdk.org/jeps/394), [JEP 395](https://openjdk.org/jeps/395), [JEP 392](https://openjdk.org/jeps/392), [JEP 396](https://openjdk.org/jeps/396) | Check milestones and scope of stable / long-term-impact features |
| [JEP 397](https://openjdk.org/jeps/397), [JEP 409](https://openjdk.org/jeps/409), [JEP 454](https://openjdk.org/jeps/454) | Distinguish Java 16 preview/incubator from later finalized milestones |
| [New API list — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/new-list.html) | Cross-check new APIs by version; still verify each method's Javadoc |

**Rule of thumb:** For Java 16, use **JEPs + release notes** to establish release milestones, use **`Since`** to verify each API's milestone, use the **JLS/specifications** to understand exact rules, and use **target JDK documentation** to decide whether to adopt it today. This lookup habit preserves stable knowledge and prevents reliance on outdated experimental techniques.
