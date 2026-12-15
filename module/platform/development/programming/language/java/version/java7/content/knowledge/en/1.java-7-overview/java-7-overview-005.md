# Looking Up Feature Origins and Current API Contracts (Java 7)

## Learning Objectives

A question such as "Is `Files.readAllLines` a Java 7 feature?" actually has **two distinct parts**: *origin* (which version did it appear in?) and *current contract* (on the JDK version currently in use, what does the method guarantee?). Knowing an API name from Java 7 is not enough to choose it for an application today. You need to verify the exact signature, language rules, supported versions, specified behavior, and failure cases.

After this lesson, you will be able to:

- Trace the origin of a **Java syntax feature** using release notes and the Java Language Specification (JLS).
- Trace the origin of an **API** using versioned Java SE documentation, `Since` tags, and exact signatures of each overload.
- Read a method contract: parameters, return value, exceptions, charset, ordering, resources, memory bounds, and what is **not guaranteed**.
- Separate specified behavior from behavior specific to one OpenJDK implementation or a single test run.
- Substantiate conclusions with official documentation and compilable/runnable Java 17+ examples.

**Scope boundary:** Java 7 is a **historical milestone for determining origins**, not a JDK version recommended for new deployments. The techniques below work when working with modern Java; only consult older release docs to confirm when a feature appeared, without copying outdated guidance.

## 1. Three Types of Questions Require Three Types of Sources

| What you want to know | Primary source | How to read |
| --- | --- | --- |
| When were `try-with-resources`, multi-catch, diamond `<>`, or `switch` with `String` added? | Java SE 7 language documentation and the **JLS of the target version** | Original release for origin milestone; current JLS for syntax and semantics |
| When was `Files.readAllLines(Path, Charset)` added and how is it used? | Current **Java SE API Specification / JavaDoc**, combined with the original release API | Match exact package, method name, parameter types/count, and `Since` |
| Why does OpenJDK behave a certain way on one OS? | Source code, issues, and tests of that **exact JDK/vendor build** | Provides implementation evidence, not an automatic promise for every JDK |

An **API contract** is the behavior the public documentation commits to so code can rely on it. Source code helps explain how something is implemented, though internal algorithms may change. Experimenting on a single JDK is also insufficient to claim portable behavior if the specification does not state it clearly.

The reference order to follow: (1) **Java SE API/JLS** for the target JDK, (2) official APIs/release notes/JEPs/CSRs for history and changes, (3) OpenJDK source code and tests, (4) community articles. Not every Java 7 feature has its own JEP; failing to find a JEP does not mean a feature did not exist.

## 2. Step-by-Step Lookup Process

### Step 1 — Pin the Versions and the Question

Write down the **compile JDK**, **runtime JDK**, minimum Java version supported by the project, and the exact target to inspect. For example: `java.nio.file.Files.readAllLines(Path, Charset)` on Java 17+, rather than merely "Files in Java."

~~~bash
java -version
javac -version
javac --help
~~~

`javac --release N` checks syntax and public APIs against release `N`, provided the current compiler supports `N`. The list of supported releases varies by compiler version and is printed in `javac --help`. Do not assume newer JDKs always support `--release 7`. Do not use `--source`/`--target` alone as a substitute for checking the API surface with `--release`. Compilation alone also does not replace testing on the target runtime.

### Step 2 — Locate the Exact Target and Cross-Check Origins

**For syntax**, open [Java SE 7 Language Enhancements](https://docs.oracle.com/javase/7/docs/technotes/guides/language/enhancements.html) to verify when it appeared; then open [JLS §14.20.3 of Java SE 25](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.3) when you need the current rules for `try-with-resources`. Syntax can be **extended in later versions**, so the initial milestone does not prove all current syntactic forms were valid in Java 7.

**For APIs**, open the JavaDoc for the right JDK version and find the **exact overload**; inspect `Since` on both the class and the individual member. If a member has no separate `Since`, do not assume all overloads appeared together: compare the API in the original release and subsequent releases. For instance, you must distinguish `readAllLines(Path, Charset)` from `readAllLines(Path)`, even though they differ by only one parameter.

**For JEPs/CSRs/release notes**, check the status and actual release version; a proposal does not mean a stable feature is present. When no JEP exists, release documentation and the Java SE specification still confirm origins.

### Step 3 — Extract the Clauses of the Current Contract

Read JavaDoc in order: method description → `Parameters`/`Returns` → `Throws` → `API Note`/`Implementation Requirements` → `Since`/`Deprecated` → `See Also`. Ask these questions:

- Is `null` valid? Which checked and unchecked exceptions are listed?
- Does the method return data already loaded into memory or open a stream? Who closes the resource?
- Are there guarantees about charset, ordering, closing time, collection mutability, atomicity, or thread safety?
- How do decoding errors, access permissions, disappearing files, resource exhaustion, or different filesystems behave?
- Is the API marked `Deprecated`, `forRemoval`, preview/incubator, or subject to module boundaries? Is there a better option for today's applications?

If the specification **does not promise** a property, write "not guaranteed," even if the implementation you happen to run exhibits that property.

### Step 4 — Verify with a Reproducible Case

Write a small program with self-contained inputs, recording compile/run commands, stdout, and JDK version. When important, add failure cases; then compare against the JavaDoc/JLS passages you read. A successful run **verifies one case**, whereas the specification defines the behavior implementations must obey.

### Step 5 — Record a Verifiable Conclusion

Record: full name and signature; earliest release with evidence; target compile/runtime JDK; links to the **exact** API/JLS sections; guaranteed behaviors, limits, and exceptions; usage decision; compile/run evidence. This creates a technical decision that can be reviewed during Java upgrades.

## 3. Practical Example: `Files.readAllLines(Path, Charset)`

### 3.1. Verifying History Without Confusing Overloads

The [Java SE 7 `Files` API](https://docs.oracle.com/javase/7/docs/api/java/nio/file/Files.html) contains class `java.nio.file.Files` (`Since: 1.7`) and method `readAllLines(Path, Charset)`. That confirms the **two-parameter overload** existed in Java 7.

In the [Java SE 25 `Files` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html), there are also:

| Signature | Origin milestone | Notes |
| --- | --- | --- |
| `readAllLines(Path, Charset)` | Java 7 | Explicit charset specified |
| `readAllLines(Path)` | Java 8 (`Since: 1.8`) | Uses UTF-8 |
| `readString(Path)` | Java 11 (`Since: 11`) | Reads entire text as a String, including line terminators |
| `lines(Path, Charset)` | Java 8 (`Since: 1.8`) | Returns a Stream keeping the file open; stream must be closed after use |

**Lesson:** `Since: 1.7` on a **class** does not mean every method or overload in the class dates back to Java 7. When code must support a minimum Java version, check the full signature against that version's API.

### 3.2. The Contract Still Applies Today

According to current JavaDoc, `Files.readAllLines(Path, Charset)`:

- Reads **all lines** into a `List<String>`, decoding with the supplied charset.
- **Closes the file** once all lines are read or if an I/O or runtime error occurs while reading; the caller does not receive an open stream to close.
- Recognizes `CRLF`, `LF`, and `CR`; the resulting `List<String>` contains the lines without retaining line terminators. Future releases may recognize additional Unicode line terminators.
- Throws `IOException` if an I/O or byte-decoding error occurs; other unchecked exceptions may still arise under relevant conditions.
- **Does not guarantee** the returned list is modifiable; JavaDoc notes that mutability is implementation-dependent.
- **Is not intended for very large files**, since all lines reside in memory.

From this contract we can conclude: use it for small text files with a known charset; do not assume `lines.add("x")` always succeeds, and do not use it as a streaming solution for large data.

### 3.3. Standalone Java 17+ Program

Create `ApiContractDemo.java`:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;

public class ApiContractDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("api-contract-", ".txt");
        try {
            Files.write(file, Arrays.asList("alpha", "beta"),
                    StandardCharsets.UTF_8);
            List<String> lines =
                    Files.readAllLines(file, StandardCharsets.UTF_8);

            System.out.println("count=" + lines.size());
            System.out.println("first=" + lines.get(0));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac --release 17 ApiContractDemo.java
java ApiContractDemo
~~~

Output on a system permitting temp file creation/reading/writing:

~~~text
count=2
first=alpha
~~~

`Files.write` writes two UTF-8 lines; `readAllLines` retrieves two elements. `finally` cleans up the **temp file**, which is distinct from the read method closing the file handle itself. This checks the success path; it does not prove the list is mutable or test RAM consumption on large files.

### 3.4. When Requirements Change, Pick the Right Current API

| Actual need | Appropriate API | What to remember |
| --- | --- | --- |
| Small file, need `List<String>` | `Files.readAllLines(path, charset)` | List mutability is not guaranteed |
| Small file, need the **entire string** including newlines | `Files.readString(path, charset)` (Java 11+) | Loads everything into memory; check minimum JDK level |
| Large file, need line-by-line processing | `Files.newBufferedReader(path, charset)` | Reads incrementally inside `try-with-resources` |
| Need the Stream API | `Files.lines(path, charset)` (Java 8+) | Close the stream with `try-with-resources`; do not keep the resource open too long |

Illustrative snippet inside a method (`path` and `process` supplied by caller), using a line-by-line reading pattern still appropriate today:

~~~java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
~~~

`var` is local variable syntax from Java 10; this is modern style. If targeting an older language level, replace `var` with `BufferedReader`. An example featuring an **API from Java 7** does not mean all surrounding syntax also appeared in Java 7.

## 4. Syntax Example: Origin and Contract of `try-with-resources`

[Java SE 7 Language Enhancements](https://docs.oracle.com/javase/7/docs/technotes/guides/language/enhancements.html) documents that `try-with-resources` was added in Java 7; the [`AutoCloseable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html) interface has `Since: 1.7`. [JLS §14.20.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.3) explains the current semantics:

- Resources are initialized **from left to right** and closed **in reverse order**.
- If initializing a later resource fails, previously initialized resources are still closed.
- If the `try` body throws an exception and `close()` also throws an exception, the `try` body's exception is **primary**; the close exception is recorded in `getSuppressed()`.
- Versions after Java 7 extended resource syntax to reference an existing variable if it is `final` or effectively final. Thus check the JLS for the **applicable language level**, and do not attribute all current syntax variants to Java 7.

Standalone program `CloseContractDemo.java`:

~~~java
public class CloseContractDemo {
    static final class Resource implements AutoCloseable {
        @Override
        public void close() {
            throw new IllegalStateException("close");
        }
    }

    public static void main(String[] args) {
        try (Resource resource = new Resource()) {
            throw new IllegalArgumentException("body");
        } catch (RuntimeException ex) {
            System.out.println(ex.getMessage());
            System.out.println(ex.getSuppressed().length);
            System.out.println(ex.getSuppressed()[0].getMessage());
        }
    }
}
~~~

~~~bash
javac --release 17 CloseContractDemo.java
java CloseContractDemo
~~~

~~~text
body
1
close
~~~

The `body` error is primary; the `close` error is suppressed. In application code, `close()` must be designed around real resource contracts; deliberately throwing here only proves the specified semantics. Resource management with `try-with-resources` remains appropriate for files, sockets, JDBC, and many current resources.

## 5. Common Mistakes When Looking Up APIs

1. **Wrong documentation version:** Java SE 7 pages tell you **history**, while operational contracts must be read in the Java SE version of the JDK your project uses.
2. **Confusing overloads:** sharing a method name does not mean sharing the same `Since`; inspect full parameter types and counts.
3. **Confusing implementation with specification:** OpenJDK source and experiments help with debugging, but do not turn unguaranteed behavior into a cross-platform contract.
4. **Confusing test output with a guarantee:** seeing a mutable `List` does not prove another JDK behaves identically; seeing correct stdout does not verify exception paths.
5. **Overlooking resource lifecycles:** `Files.readAllLines` closes its file automatically; `Files.lines` returns a stream holding the file open that the caller must close.
6. **Ignoring data size limits:** an API may be valid, yet using `readAllLines` on huge files can exhaust memory; when streaming is needed, use line-by-line APIs.
7. **Confusing origin milestone with current suitability:** check deprecation/`forRemoval`, preview/incubator status, actual runtime JDK, and release notes before choosing an API.
8. **Using `--release` without verification:** the compiler only accepts certain releases; you must still run tests on the target runtime JDK, especially for I/O, charsets, and OS environment behavior.

## 6. Lookup Record Template for Code Review

~~~text
Question: Can Files.readAllLines(Path, Charset) be used on Java 17?
Name/Signature: java.nio.file.Files.readAllLines(Path, Charset)
Origin: appeared in Java SE 7 Files API.
Target JDK: Java 17+; contract checked against: Java SE 25 Files API.
Guaranteed: decodes using specified charset, returns all lines,
            closes file, throws IOException on read/decode errors.
Not guaranteed: returned List is modifiable.
Limits: do not select for large files.
Verification: javac --release 17 ApiContractDemo.java
              java ApiContractDemo -> count=2 / first=alpha
Decision: use for size-bounded small text inputs;
          for large data use BufferedReader or a closed Stream.
Evidence: Java SE 7 API link, Java SE 25 API link, and test code.
~~~

A reliable conclusion requires **version, signature, specified behavior, limits, and verification links**; do not copy a decision blindly to a project with a different minimum JDK or data volume.

## 7. Self-Check Questions

**1.** `Files` has `Since: 1.7`, so has `Files.readString(Path)` also existed since Java 7?  
**Answer:** No. Check the `Since` of the **specific overload**: `readString(Path)` has existed since Java 11.

**2.** Can you assume `Files.readAllLines(path, cs).add("new")` always works?  
**Answer:** No. JavaDoc does not guarantee mutability; if modification is needed, create your own collection, such as `new ArrayList<>(lines)`.

**3.** If both the `try-with-resources` body and `close()` fail, where should you look?  
**Answer:** The `try` body's exception is primary; use `getSuppressed()` to inspect close errors.

**4.** Is a program running cleanly on one JDK sufficient proof of API portability?  
**Answer:** Not yet. Cross-check the exact Java SE API Specification/JLS for the target release, and use tests as supporting evidence.

## Official Sources

- [Java SE Documentation](https://docs.oracle.com/en/java/javase/) — index of JDK releases; pick the exact version your project uses.
- [Java SE 7 — Language Enhancements](https://docs.oracle.com/javase/7/docs/technotes/guides/language/enhancements.html) — origin evidence for Java 7 language improvements.
- [Java SE 7 — Files API](https://docs.oracle.com/javase/7/docs/api/java/nio/file/Files.html) — evidence that the `Files.readAllLines(Path, Charset)` signature existed in Java 7.
- [Java SE 25 — Files API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html) — current API contract, overloads, `Since`, and limits.
- [Java SE 25 — AutoCloseable API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html) and [JLS 25 §14.20.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.3) — resource closing contract, ordering, and suppressed exceptions.
- [Current `javac` documentation on `--release`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html) — release compilation support and limits.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — source for recent changes and caveats; when upgrading, inspect the release notes matching your **actual runtime**.

**Remember:** Java 7 history tells you **where a feature came from**; the JavaDoc and JLS for your target JDK version tell you **what code can rely on today**.