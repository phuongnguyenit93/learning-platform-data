# Reading Current Javadoc and the `Since` Milestone of Java APIs

## 1. Objectives

After this lesson, you will be able to:

- Locate the right Java SE API documentation for the version in use, navigating from module → package → class/interface → member.
- Read method signatures, behavioral descriptions, parameters, return values, exceptions, contract notes, and the `Since` field.
- Distinguish between **the version of the documentation page** and **the version where an API first appeared**; decide whether an API can be used when a project targets Java 15.
- Verify your conclusion using `javac --release`, while recognizing deprecation warnings, newer APIs, and gaps in Javadoc.

This lesson focuses on **standard APIs still present in modern Java**. Java 15 serves as the compatibility milestone for practice; using obsolete APIs solely because they existed in Java 15 is discouraged.

## 2. Two Version Details That Are Easily Confused

A page titled `String (Java SE 27 & JDK 27)` describes the `String` class **in the JDK 27 documentation set**. Inside that page, the method `String.formatted(Object... args)` is labeled **`Since: 15`**: the method has been part of the platform API since Java 15 and remains documented in JDK 27.

Keep these distinct:

| Information | Question Answered | Example |
| --- | --- | --- |
| Javadoc version currently open | Which Java release's API does this document describe? | Java SE 27 |
| `Since` on **class/interface** | Since which release has this type appeared in the standard API? | Check the type's declaration page |
| `Since` on **method/constructor/field** | Since which release was this specific member added? | `String.formatted(...)` → 15 |
| Project target version | What minimum Java version must the code compile/run against? | `--release 15` |
| API status | Is this API still suitable for new code? | Check `Deprecated`, notes, and release notes |

`Since: 15` does **not** mean "usable only on Java 15", "removed after Java 15", "behavior changed in Java 15", or "marked deprecated in Java 15". It only states **the milestone when the annotated API element appeared**. In standard Java platform documentation, this is the Java SE API version milestone; it is not necessarily the date code was added to a specific implementation.

## 3. How to Read a Current Javadoc Page

1. **Choose the right documentation version.** Start from the [Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/) (the current GA release at the time of writing, 08/11/2026) or the exact JDK version your project uses. To cross-check the Java 15 milestone, open the [Java SE 15 API](https://docs.oracle.com/en/java/javase/15/docs/api/).
2. **Find the type you need.** Use the Search box or navigate: module `java.base` → package `java.lang` → class [`String`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html). For collections, look in `java.util`; for streams, look in `java.util.stream`.
3. **Read the top of the type page.** Check the `public class`/`interface` declaration, type parameters, superinterfaces/superclasses, general description, immutability/usage conditions if stated, and the **type's** `Since`. Do not treat the type's `Since` as the milestone for every method inside it.
4. **Locate the exact member.** From Method Summary / Field Summary / Constructor Summary, pick the **exact name and parameter list**. Overloads sharing the same name can have different introduction milestones and contracts. Click through to Method Details to read the full specification.
5. **Read the contract before using.** Check `Parameters`, `Returns`, `Throws`, `Type Parameters`, `API Note`, `Implementation Requirements`/`Implementation Note`, and `See Also` when present. This text matters as much as the method name: for example, an API returning a collection may specify that it is unmodifiable or make no guarantee about its implementation type.
6. **Find `Since` at the right level.** Under the method's details, read the `Since` directly beneath that method. If the page only lists inherited members, open the **actual declaring type's** page; if no `Since` tag appears, do not infer a milestone from the enclosing class or from the method name.
7. **Check current status.** Inspect `Deprecated` labels, rationale, replacements, and `forRemoval` if present; cross-check release notes when planning new code or upgrading JDKs. `Deprecated(since="...")` indicates **when it was marked deprecated**, which is completely different from `@since`, which indicates **when the API was introduced**.

**Tip:** The Javadoc for the latest release tells you which APIs are documented in that release. The target release's documentation and compiling with `--release` are what let you determine compatibility scope accurately. An API with a low `Since` that was later removed still cannot be used on JDKs that no longer provide it; therefore, check both presence and status in the release under consideration.

## 4. Examples Comparing `Since` Milestones

All APIs below exist in current Java Javadoc; they illustrate that **a member's milestone can differ from its enclosing type's milestone**:

| API | `Since` of Specific API | Usable with Java 15 Target? | Conclusion |
| --- | --- | --- | --- |
| `String.isBlank()` | 11 | Yes | Checks whether a string is empty or contains only whitespace per the API definition |
| `String.formatted(Object... args)` | 15 | Yes | Formats a string using the receiver string as the format template |
| `Stream.toList()` | 16 | **No** | Method exists in newer Javadoc, but was not yet in the Java 15 API |
| `List.getFirst()` | 21 | **No** | `List` existed earlier, but this method was added later |

Direct lookups:
- [`String` on JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html), find `isBlank` and `formatted`.
- [`Stream` on JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html), find `toList`.
- [`List` on JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html), find `getFirst`.

### Case A: A Java 15 API That Still Works Well Today

Save the following program as **`ApiSinceDemo.java`**:

```java
import java.util.List;

public class ApiSinceDemo {
    public static void main(String[] args) {
        String title = "Java %d".formatted(15);
        boolean blank = " \t ".isBlank();
        List<String> labels = List.of("api", "since");

        System.out.println(title);
        System.out.println(blank);
        System.out.println(labels.size());
    }
}
```

Compile with a **JDK that supports target 15** and run on a compatible JDK:

```bash
javac --release 15 ApiSinceDemo.java
java ApiSinceDemo
```

Output:

```text
Java 15
true
2
```

Explanation: `List.of` is from Java 9, `String.isBlank` from Java 11, and `String.formatted` from Java 15. Because all three are in the Java 15 API and the program uses no newer syntax, it compiles when the compiler supports `--release 15`. A newer JDK can execute bytecode compiled for an older target; in real deployments, still verify the runtime and dependent libraries.

### Case B: An API Present in New Javadoc but Not Yet in Java 15

The code below is **intentionally incompatible** with `--release 15`; this is a boundary-testing example, not a standalone runnable program:

```java
import java.util.stream.Stream;

class TooNewFor15 {
    static void example() {
        var values = Stream.of("a", "b").toList();
        System.out.println(values);
    }
}
```

`Stream.toList()` is labeled `Since: 16`. Therefore, even if `javac` is running on a modern JDK, `javac --release 15 TooNewFor15.java` reports that it cannot find the `toList()` method on `Stream`. Having a newer JDK installed on the developer machine **does not make that API valid** in a product committed to Java 15 compatibility.

If you need to collect stream results into a list while targeting Java 15, you can use `collect(Collectors.toList())`, which already existed in that release; however, **do not treat the two approaches as identical in every guarantee** (especially list mutability). Read each approach's detailed documentation before substituting.

## 5. Verifying Compatibility with Tooling

`Since` is a lookup clue, whereas `javac --release <version>` is the practical check for source code. According to the `javac` documentation, this option restricts language syntax, class file version, and the **documented standard APIs** of the target release.

Workflow for an application that must support Java 15:

1. Identify the application's **minimum supported Java release**; in this lesson, assume 15.
2. Read the current Javadoc to understand the API contract, checking `Since` on the exact member and its deprecation status.
3. Cross-check against the [Java 15 Javadoc](https://docs.oracle.com/en/java/javase/15/docs/api/), especially if no `Since` label is present or to confirm an API actually appeared in the target release.
4. Compile using `javac --release 15` with a JDK/toolchain supporting that target; check `javac --help` to see supported releases.
5. Test on a runtime matching the project's commitment and run business tests. `--release` only verifies **platform API and syntax** scope at compile time; it does not guarantee third-party library versions, configuration, deployment environments, or all runtime behavior.

**Do not replace `--release 15` with just `-source 15 -target 15`** and assume APIs are controlled. Source/target options solve only part of the problem; on a newer JDK, code can still accidentally reference standard APIs that did not exist in the older target unless the corresponding platform API is configured.

Further reading: [current `javac` documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html).

## 6. Common Traps When Reading `Since`

- **Seeing a class in Java 15 and assuming every method existed too:** false, because APIs can be expanded across releases; `List.getFirst()` is a clear example.
- **Reading only Method Summary:** summaries often omit preconditions, exceptions, restrictions, or `Since`. Open the member's details section.
- **Confusing overloads:** `String.format(String, Object...)` and `String.formatted(Object...)` are two distinct APIs; match exact signatures.
- **Assuming missing `Since` means "since Java 1":** false. Docs may omit the tag, the member may be inherited, or the doclet may hide Since tags. Use the target release's docs and compile checks to confirm.
- **Confusing the API addition milestone with the deprecation milestone:** `@since` differs from `@Deprecated(since="...")`; read both when warnings appear.
- **Relying solely on the locally installed JDK:** a newer JDK has newer APIs, yet the project may still target an older runtime.
- **Treating an external library's `Since` as a Java version number:** libraries have their own versioning schemes. For libraries or frameworks, read **that library's own** Javadoc, release notes, and JDK requirements.
- **Ignoring support scope:** an API's existence does not mean every old Java release is still vendor-maintained. For new applications, pick a supported runtime per project policy; Java 15 is used here to practice looking up historical milestones.

## 7. Self-Check Exercises

Open the current Javadoc and record: **declaring type → exact signature → member's `Since` → project minimum Java release → conclusion**.

1. `String.formatted(Object... args)`: `Since = 15`. If a project targets Java 15, can it be used? **Yes**, because the method has existed since release 15 and remains in current APIs.
2. `Stream.toList()`: `Since = 16`. If a project targets Java 15, can it be used directly? **No**; `javac --release 15` will reject it.
3. `List.getFirst()`: `Since = 21`. Why is knowing `List` existed in Java 15 not enough? Because **a member's milestone** can be newer than **the interface's milestone**.

**Completion criterion:** You do not just find the `Since` number—you also confirm the API exists in your Javadoc, read the member's contract accurately, and verify compatibility with the target release.

## 8. Official References for Long-Term Use

- [Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/) — current API documentation at the time of writing; when a newer Java GA releases, switch to the documentation set matching your needs.
- [Java SE 15 API Specification](https://docs.oracle.com/en/java/javase/15/docs/api/) — reference for the 15 milestone, not a guide for picking obsolete APIs.
- [`String` Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html), [`Stream` Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html), [`List` Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html) — examples of reading `Since` per member.
- [`javac` command Java 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — meaning and limits of `--release`.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — check new, changed, deprecated, or removed APIs/features when upgrading Java versions.
