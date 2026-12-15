# Reading Current Javadoc and `Since` Information (Java 11)

## Learning Objectives

After this lesson, you will be able to look up Java APIs from official sources, read method signatures and usage contracts, interpret `Since` tags, distinguish when an API was introduced from when it was deprecated, and verify whether an API is available on Java 11.

## 1. Choosing the Right Javadoc Documentation

**Javadoc** is both the tool that generates documentation from Java doc comments and the common name for the resulting API reference. Java SE/JDK documentation specifies what API consumers may rely on: functionality, signatures, parameter and return types, exceptions, special conditions, deprecation status, and the version in which it appeared.

Always identify **two versions**:

- **Latest JDK for staying current:** [Java SE/JDK 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/) is the current release as of 07/11/2026. At other dates, check the latest released version rather than assuming it is always 27.
- **Target Java version to support:** [Java SE/JDK 11 API Specification](https://docs.oracle.com/en/java/javase/11/docs/api/) when a project has a Java 11 baseline. This is the source of truth for cross-checking APIs available in Java 11.

These two sites serve different purposes: current docs show modern APIs, warnings, and recent changes; Java 11 docs confirm whether an API exists in a Java 11 baseline. An API found in Java 27 **is not guaranteed** to compile and run on Java 11.

Check your local environment with:

~~~bash
java -version
javac -version
~~~

Also check the Java version configured in Maven/Gradle and the JDK actually running in your deployment environment. The JDK used to compile, the program's compatibility target, and the runtime JDK may all differ.

## 2. How to Read an Official API Page

Suppose you need to understand `String.isBlank()`:

1. On the API site for the target version, use the **Search** box to find `java.lang.String`; or navigate via **module `java.base` → package `java.lang` → class `String`**. Full package-qualified names prevent confusing similarly named classes.
2. At the top of the class page, read the description, inheritance hierarchy, implemented interfaces, and the **class** `Since` tag.
3. In **Method Summary**, find `isBlank()` and open **Method Details**. If overloads exist, verify the exact **parameter list**: `Files.readString(Path)` and `Files.readString(Path, Charset)` are two distinct signatures.
4. Inspect the exact signature: access modifier, `static` vs. instance method, return type, generics, parameters, and `throws` clause.
5. Read the behavior description, boundary conditions, `Parameters`, `Returns`, `Throws`, `Since`, and `See Also`; watch for **Deprecated**, **For Removal**, **Preview**, or **Incubating** notices if present.
6. Cross-check against Java 11 Javadoc if your product must support Java 11; verify with a minimal program and the compiler.

| Javadoc Section | Question It Must Answer |
| --- | --- |
| **Description / Method Details** | What does the API do, and how does it handle inputs and special cases? |
| **Parameters / Returns** | What types are parameters and return values? Is `null` allowed? |
| **Throws** | Which exceptions can occur, and which checked exceptions must be handled or declared? |
| **Since** | In which specification version was this element added to the API? |
| **Deprecated / For Removal** | Should this API still be used? Is there a replacement or planned removal? |
| **API Note** | Notes for consumers on appropriate usage. |
| **Implementation Requirements / Notes** | Implementation-specific requirements or notes; do not replace the API contract description. |
| **See Also** | Related APIs and guides to explore next. |

**Semantic reading example:** `String.isBlank()` returns `true` if the string is empty or contains only whitespace characters according to `Character.isWhitespace`. Meanwhile, `String.isEmpty()` returns `true` only when the string length is 0. Thus `" ".isBlank()` is `true` whereas `" ".isEmpty()` is `false`. Reading `Returns` prevents making wrong guesses from method names alone.

## 3. Understanding `Since` and `@since` Correctly

In Java source code, the `@since` doc tag is rendered as **Since** by the Javadoc tool. For Java platform APIs, this label indicates **the Java specification version in which that API element first appeared**; it does not necessarily represent when an internal prototype was created.

Syntax example in a custom library:

~~~java
/**
 * Normalizes an input string.
 *
 * @since 2.1
 */
public static String normalize(String text) {
    return text.strip();
}
~~~

This is only a **method snippet**, not a standalone program. `2.1` in this example denotes the version of a hypothetical library, not Java 2.1. For third-party libraries outside the JDK, consult the documentation for the **exact dependency version** to understand its `@since` convention.

Five rules for reading `Since`:

1. **`Since: 11` means the API was introduced in Java 11**, not that it only works on Java 11. In later releases, the API may continue to be maintained, become deprecated, or in special cases be removed; always check newer documentation.
2. **Read the tag on the specific member you are calling.** A class may be very old while a method was added much later. Never use the class-level `Since` at the top to assume every method originated in that same version.
3. **The absence of a `Since` tag alone does not prove an API existed from the very beginning.** Members introduced alongside the class typically omit a separate tag; additionally, documentation might omit tags or be generated with tags hidden. When certainty matters, check the target Java version's page directly.
4. **`@since` differs from `@Deprecated(since = "...")`:** the `@since` Javadoc tag records when the API was added; the `since` attribute of `@Deprecated` records when deprecation began. `forRemoval = true` indicates intent to remove in the future without specifying the exact removal release.
5. **`Since` does not guarantee suitability for your task.** You still must check exceptions, semantics, deprecation status, module requirements, platform support, and currently recommended APIs.

### Examples You Can Verify Yourself

| API / Member | `Since` | Present in Java 11? |
| --- | --- | --- |
| `String.isBlank()` | 11 | Yes; checks for whitespace strings per `Character.isWhitespace`. |
| `String.strip()` and `String.repeat(int)` | 11 | Yes. |
| `Optional.isEmpty()` | 11 | Yes; `Optional` itself was introduced prior to Java 11. |
| `Files.readString(Path)` | 11 | Yes; reads the entire file as UTF-8, may throw `IOException`. |
| `java.net.http.HttpClient` | 11 | Yes; standard HTTP Client introduced in Java 11. |
| `String.stripIndent()` | 15 | **No**, not present in Java 11. |
| `List.getFirst()` | 21 | **No**, not present in Java 11. |

Notable edge cases: the `Files` class has existed since Java 7, yet `Files.readString(Path)` was only added in Java 11; `String` has existed since the start, yet `String.isBlank()` arrived in Java 11. That is why you must verify the **exact member and overload**.

Verification links: [String Java 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html), [Optional Java 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Optional.html), [Files Java 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html), [HttpClient Java 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html), [List Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html).

## 4. Hands-On with a Compilable Java 11 Example

Create **`ApiSinceDemo.java`**:

~~~java
import java.util.Optional;

public class ApiSinceDemo {
    public static void main(String[] args) {
        System.out.println(" \t ".isBlank());
        System.out.println("Java 11".repeat(2));
        System.out.println("  Javadoc  ".strip());
        System.out.println(Optional.<String>empty().isEmpty());
    }
}
~~~

This is a **complete Java program**, requiring no external libraries, data files, or network access. All four methods carry `Since: 11` in Javadoc.

Compile and run on JDK 11 or a newer JDK supporting the Java 11 target:

~~~bash
javac --release 11 ApiSinceDemo.java
java ApiSinceDemo
~~~

Expected output:

~~~text
true
Java 11Java 11
Javadoc
true
~~~

Reasoning: the string contains only spaces and a tab, so `isBlank()` is `true`; `repeat(2)` concatenates two copies without inserting a space; `strip()` removes whitespace from both ends; `Optional.empty()` holds no value, so `isEmpty()` returns `true`.

**Why is `--release 11` needed?** On newer JDKs, `javac --release 11` checks source code against the Java 11 public API set while emitting compatible target bytecode. Setting only `-source 11` or `-target 11` does not prevent accidentally calling methods added after Java 11. Verify further by running tests on an actual Java 11 runtime if that is your supported environment.

Try an example **incompatible with Java 11**:

~~~java
public class TooNewFor11 {
    public static void main(String[] args) {
        System.out.println("  hello  ".stripIndent());
    }
}
~~~

`String.stripIndent()` has `Since: 15`. Running `javac --release 11 TooNewFor11.java` on a JDK supporting `--release 11` reports that `stripIndent()` cannot be found in the Java 11 API. This is an **API compatibility** error, not merely a syntax issue. When Java 11 is required, find an alternative that genuinely matches the **same semantics** rather than mechanically swapping similarly named methods.

## 5. Practical Decision Workflow: `Files.readString(Path)`

Scenario: a Java 11 application needs to read an entire small configuration file as a string. Open `java.nio.file.Files` in the Java 11 Javadoc, locate the exact `readString(Path)` overload, and note:

- **Signature:** `public static String readString(Path path) throws IOException`. Input is `Path`; output is `String`; callers must handle or declare `IOException`.
- **Behavior:** reads the entire file and decodes using UTF-8 with the single-parameter overload; a `readString(Path, Charset)` overload exists when specifying another charset.
- **Limitations:** documentation advises using it for files sized appropriately to fit entirely in memory; for large files, prefer line/stream reading APIs and close resources properly.
- **Version:** `Since: 11` on the **method**, even though the `Files` class existed earlier.
- **Conclusion:** usable if your baseline is Java 11+, the file size is appropriate, and I/O errors are handled. If you must run on Java 8, this API does not exist: redesign the file read using APIs available in Java 8.

This is how Javadoc turns into an engineering decision: check **signature + semantics + exceptions + limitations + version**, rather than just glancing at a method name or a single `Since` line.

## 6. Staying Current Without Depending on Obsolete APIs

- Open **current Javadoc** to check whether an API is still supported or marked **Deprecated/For Removal**; read suggested replacements and **Release Notes/Migration Guides** before upgrading your JDK. Never assume an existing API will remain available forever.
- For Java 11 applications, always check **Java 11** Javadoc and verify with `javac --release 11`. APIs present in current releases with `Since` greater than 11 do not satisfy compatibility goals.
- Distinguish public Java SE APIs such as `java.base` and `java.net.http` from vendor-specific implementation APIs or internal packages like `jdk.internal.*`. Avoid relying on internal APIs; features marked **Preview/Incubating** carry different stability guarantees than standard APIs.
- `Since: 11` identifies the platform feature release, not patch numbers like `11.0.x`. Bug fixes, security patches, and update-specific changes appear in the corresponding update release notes.
- For third-party libraries, consult the **exact library version** declared in your project. `@since` in library docs refers to the library's versioning convention, not Java's.
- A documentation page missing a `Since` tag or having unclear wording should never be a basis for guessing. Check the target version's Javadoc and verify with a minimal test before adopting it in production.

## 7. Self-Check Questions with Answers

**Question 1.** A project runs on Java 11, but an example in JDK 27 documentation uses `List.getFirst()`. Can it be used directly?

**Answer:** No. `List.getFirst()` has `Since: 21`, so it is not in the Java 11 API. Pick a Java 11-compatible operation, handle empty lists carefully, and verify with `javac --release 11`.

**Question 2.** The `Files` class has `Since: 1.7`. Can we infer that `Files.readString(Path)` runs on Java 8?

**Answer:** No. The member `Files.readString(Path)` has `Since: 11`. Versions must be compared at the **method** level, not only at the class level.

**Question 3.** Is there a contradiction if an API has `@since 11` and `@Deprecated(since = "25", forRemoval = true)`?

**Answer:** No. In this **hypothetical** scenario, the API was added in Java 11, deprecated starting in Java 25, and marked with intent for future removal. Read the rationale and replacement; `forRemoval` does not specify the exact removal version.

**Lesson completion criterion:** For an unfamiliar method, you can locate its fully qualified name, exact overload, signature, `Parameters/Returns/Throws`, member-level `Since`, deprecation/preview status, supported Java version, and verify it with `javac --release 11`.

## Official References

- [Java SE/JDK 27 API Specification (current as of 07/11/2026)](https://docs.oracle.com/en/java/javase/27/docs/api/)
- [Java SE/JDK 11 API Specification](https://docs.oracle.com/en/java/javase/11/docs/api/)
- [Javadoc `@since` Specification](https://docs.oracle.com/en/java/javase/22/docs/specs/javadoc/doc-comment-spec.html)
- [`javac` and the `--release` option](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [`@Deprecated`, `since`, and `forRemoval`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Deprecated.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)