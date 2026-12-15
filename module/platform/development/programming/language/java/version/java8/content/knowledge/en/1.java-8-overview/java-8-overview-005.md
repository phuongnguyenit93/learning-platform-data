# Reading Current Javadoc and Since Information

## Objectives

When learning Java 8 while working in the modern Java ecosystem, you need to distinguish three things: **what an API does**, **which version introduced the API**, and **whether your project can use that API on its target Java version**. Official Javadoc is the authoritative source to verify all three, and it also specifies input conditions, outputs, exceptions, usage recommendations, and maintenance status.

After this lesson, you will be able to locate and read the right Javadoc page for a class or method, interpret `Since` at the proper level, distinguish features introduced in Java 8 from APIs added in later releases, and use the compiler to verify compatibility.

## 1. What Is Current Javadoc?

**Javadoc** is the API documentation system generated from comments and declarations in Java source code; `javadoc` is also the name of the tool that builds it. Here, "reading Javadoc" means reading the **API Specification** published by the JDK vendor or library maintainer, rather than relying only on a snippet quoted online.

In Javadoc, pay attention to all of the following together:

- **Fully qualified name, package, module:** helps pick the right `java.util.Optional` or `java.util.stream.Stream`.
- **Declaration and signature:** return type, generics, parameters, and overloads; the same method name can have multiple signatures.
- **Description:** guarantees on behavior, ordering, empty/`null` values, and exceptions.
- **Parameters, Returns, Throws:** the contract for inputs, outputs, and error conditions.
- **Since:** the version milestone when the API element was first introduced.
- **Deprecated / Deprecated for Removal:** advisories against use and potential future removal.
- **API Note / Implementation Requirements / Implementation Note:** usage advice, mandatory requirements for implementations, or notes about a specific implementation.

One key rule: **Javadoc from the latest JDK does not mean every API documented in it runs on Java 8**. Current documentation describes the API of the JDK release you are viewing; individual elements may have been introduced in different versions.

## 2. Finding the Right Documentation and Element

Official starting points:

- Oracle JDK 27 Documentation: https://docs.oracle.com/en/java/javase/27/ (for example, the JDK version released in 2026; when a newer version is available, choose the appropriate released version).
- JDK 27 API Specification: https://docs.oracle.com/en/java/javase/27/docs/api/
- Java SE 8 API to verify Java 8 baseline: https://docs.oracle.com/javase/8/docs/api/
- New API list by version milestone: https://docs.oracle.com/en/java/javase/27/docs/api/new-list.html
- Deprecated API list: https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html

Workflow:

1. Identify the **fully qualified API name** from imports, types, or code: e.g., `java.util.Optional`. In modern Java, also check the module, such as `java.base`.
2. On the API Specification site for your reference JDK version, use **Search** to find the class/interface and confirm the exact package.
3. Read the top **Class / Interface Description** and the `Since` entry of the type itself.
4. Locate the method in **Method Summary**, then open **Method Details** matching the exact name and parameter list. For instance, `Optional.orElseThrow()` differs from `Optional.orElseThrow(Supplier)`.
5. Check the `Since` entry on the **specific method** if present, along with `Returns`, `Throws`, notes, and deprecation status.
6. Cross-check against the Javadoc of the **lowest JDK your project must support**; then verify using the build tool.

The `/27/` segment in the URL indicates **the Javadoc release you are viewing**, not a claim that every API on the page was introduced in Java 27.

## 3. Interpreting `Since` Correctly

In JDK Javadoc, `Since: 1.8` means **Java 8**, while `Since: 9` means **Java 9**. Do not confuse `1.8` with Java 18.

Example table from APIs still used in modern Java:

| API Element | `Since` | Practical Meaning |
| --- | --- | --- |
| `java.util.Optional<T>` (class) | `1.8` | The `Optional` class has existed since Java 8. |
| `Optional.isEmpty()` | `11` | This method was added in Java 11; Java 8 cannot call it. |
| `Optional.orElseThrow()` (no-arg) | `10` | The no-argument overload was added in Java 10. |
| `Optional.orElseThrow(Supplier)` | Present in Java 8 | Can be used to throw a custom exception on a Java 8 baseline. |
| `java.util.stream.Stream.toList()` | `16` | This method was added in Java 16. |

Key takeaway: **A class's `Since` does not determine the `Since` of every method in that class.** `Optional` dates from Java 8, yet `isEmpty()` appeared only in Java 11. `Stream` dates from Java 8, yet `Stream.toList()` appeared only in Java 16. For overloaded method names, check the **exact signature** of each overload.

An element without a `Since` tag where you are reading **does not let you conclude** it existed since the class was created. The method may be inherited, documented on its declaring class/interface, or require checking the target Java version's Javadoc.

`Since` indicates **when it was introduced**; it does not guarantee the API is still recommended, non-deprecated, unremoved, or identical in every detail across releases. For **third-party libraries**, `@since` usually denotes the **library version** (e.g., `2.4.0`), not necessarily a Java version.

## 4. Reading the API Contract Alongside `Since`

Example: look up `Stream.toList()` in current docs. Besides `Since: 16`, Javadoc states the result is a `List` that **cannot be structurally modified** via operations like `add` or `remove`; calling mutating operations throws `UnsupportedOperationException`. If the stream has an `encounter order`, the list preserves that order. There are no guarantees about the concrete implementation class or object identity of returned lists.

Do not casually swap `Stream.toList()` with `collect(Collectors.toList())` assuming identical behavior: the Javadoc of `Collectors.toList()` **makes no guarantees** about mutability or a specific implementation class. If you **need a mutable list**, state your intent explicitly with `Collectors.toCollection(ArrayList::new)`.

Second example: current `Optional` Javadoc clarifies it is primarily intended as a **method return type** where a result might be absent; never assign `null` to an `Optional` variable. Under `Optional.get()`, the `API Note` recommends preferring `orElseThrow()` when appropriate. However, the no-arg `orElseThrow()` overload starts in Java 10; when Java 8 support is still required, use `orElseThrow(NoSuchElementException::new)` since the `Supplier` overload has existed since Java 8.

What you should extract from a Javadoc page is **usage contract + version milestone + current status**, not merely a method name.

## 5. JDK 17+ Example: Same Java 8 Classes, Newer Methods

Save as `JavadocSinceDemo.java`:

~~~java
import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

public class JavadocSinceDemo {
    public static void main(String[] args) {
        Optional<String> nickname = Optional.of("Lan");

        System.out.println(nickname.orElse("Guest"));
        System.out.println(nickname.isEmpty());

        List<String> names = Stream.of("an", "binh", "chi")
                .map(String::toUpperCase)
                .toList();

        System.out.println(names);
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac JavadocSinceDemo.java
java JavadocSinceDemo
~~~

Exact output:

~~~text
Lan
false
[AN, BINH, CHI]
~~~

Analysis:

- `Optional.of(...)`, `Optional.orElse(...)`, and basic stream operations exist since Java 8.
- `Optional.isEmpty()` was added in **Java 11**.
- `Stream.toList()` was added in **Java 16**.
- Therefore, this program runs on JDK 17+, yet **is not Java 8 API-compatible**, even though `Optional` and `Stream` are Java 8 types.

On a modern JDK supporting `--release 8`, test the baseline:

~~~bash
javac --release 8 JavadocSinceDemo.java
~~~

This compilation **fails** because the Java 8 target API does not include `Optional.isEmpty()` or `Stream.toList()`. Do not rely on exact `javac` error message wording, as formatting varies across JDKs.

## 6. Writing a Java 8–Compatible Alternative

If your project must support Java 8, use APIs present in that baseline. Save as `Baseline8Demo.java`:

~~~java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class Baseline8Demo {
    public static void main(String[] args) {
        Optional<String> nickname = Optional.of("Lan");

        System.out.println(nickname.orElse("Guest"));
        System.out.println(!nickname.isPresent());

        List<String> names = Stream.of("an", "binh", "chi")
                .map(String::toUpperCase)
                .collect(Collectors.toList());

        System.out.println(names);
    }
}
~~~

Using a modern JDK with `--release`:

~~~bash
javac --release 8 Baseline8Demo.java
java Baseline8Demo
~~~

Output:

~~~text
Lan
false
[AN, BINH, CHI]
~~~

Replace `isEmpty()` with `!isPresent()` because `isPresent()` has existed since Java 8; replace `Stream.toList()` with `collect(Collectors.toList())` because that collector is supported. **Note** that `Collectors.toList()` does not guarantee a mutable result. If you need an `ArrayList` to append elements, specify the type explicitly:

~~~java
List<String> mutableNames = Stream.of("an", "binh", "chi")
        .collect(Collectors.toCollection(java.util.ArrayList::new));
mutableNames.add("dung");
System.out.println(mutableNames);
~~~

Output of this supplemental snippet when placed in a method with `List`, `Stream`, and `Collectors` imported:

~~~text
[an, binh, chi, dung]
~~~

This supplemental snippet is an **illustrative fragment meant to go inside a method**, not a standalone program. The two earlier programs have `main` and filenames matching their `public` class names so they can be compiled and run directly.

Additional note: `--release 8` works only with `javac` from newer JDKs that support it; the `javac` bundled with Java 8 itself does not have that flag. Compiling cleanly with `--release` is an important step, but it does not replace testing the actual runtime and external dependencies.

## 7. Decision Workflow When Encountering an Unfamiliar API

1. **Locate the exact element**: package → class/interface → method with the **exact overload**. Check whether it is inherited from another interface.
2. **Read the current Javadoc**: review behavior description, `null` handling, ordering, immutability, `Throws`, and notes.
3. **Check `Since` at the right level**: never assume the class's `Since` applies to every method.
4. **Check maintenance status**: inspect `Deprecated`, `Deprecated for Removal`, `Preview`, and replacement advice.
5. **Confirm the project's minimum supported Java version**: distinguish the JDK running the compiler, `--release`/toolchain settings, and the server runtime JDK.
6. **Cross-check target version Javadoc**: does the API exist with the same signature on the version you must support? Newer JDK APIs must not be used in code still targeting Java 8.
7. **Compile and run a small example**: use `javac --release 8` when Java 8 compatibility is required; verify behavior, not just compiler acceptance.
8. **Document the rationale**: e.g., "use `isPresent()` for Java 8 baseline, since `isEmpty()` requires Java 11."

Configuring `source`/`target` alone is not enough to prevent accidentally calling newer JDK APIs; `--release` enforces the standard API surface available for the target version. External dependencies and the runtime environment must still be verified separately.

## 8. Reading Other Important Labels

| Label | Meaning | Recommended Action |
| --- | --- | --- |
| `Since` | Version when the element was first introduced | Compare against your project's baseline |
| `Deprecated` | API is no longer recommended | Read the rationale and migration path |
| `Deprecated for Removal` | API is marked for eventual removal | Prepare to migrate to a supported alternative |
| `Preview` | Experimental API/feature under the JDK preview mechanism | Do not treat as stable API; check opt-in flags and version |
| `API Note` | Advice and typical usage patterns | Read before applying |
| `Implementation Requirements` | Mandatory requirements for implementations | Understand required guarantees |
| `Implementation Note` | Notes about a particular implementation | Do not assume it holds for all implementations |
| `Throws` | Conditions that trigger exceptions | Handle inputs, errors, and `null` properly |
| `See Also` | Links to related APIs | Check alternatives with a better-fitting contract |

`@since` is a **tag inside a Javadoc comment**, whereas `@Deprecated` is a **Java annotation**. Do not confuse the two. An API introduced in Java 8 can still be the right choice in new applications if current Javadoc continues to support it and its contract fits; age alone does not make an API legacy.

## 9. Common Mistakes

- **Reading recent JDK Javadoc and assuming everything works on Java 8** → check `Since` on each element and compile against the baseline.
- **Checking only `Since 1.8` on class `Optional`** → verify `Since 11` on `isEmpty()` and `Since 10` on no-arg `orElseThrow()`.
- **Confusing overloads with the same name** → compare full signatures.
- **Reading only the Method Summary table** → open Method Details for `Throws`, `Returns`, and `API Note`.
- **Treating `Since` as a promise of permanent support** → check deprecation, preview status, and presence in the target version.
- **Assuming `Collectors.toList()` always returns a mutable list** → verify the contract; use `toCollection(ArrayList::new)` when mutability is required.
- **Seeing code compile locally and concluding it is Java 8–compatible** → verify with `--release 8` and the target runtime.
- **Interpreting a third-party library's `@since` as a JDK version** → identify the versioning scheme of the documentation you are reading.

## 10. Self-Check Exercises

1. Open the `Optional` page in current Javadoc. Record the `Since` of the **class**, of `isEmpty()`, and of both `orElseThrow` overloads. If supporting Java 8, which overload should you choose to throw an exception when empty?
2. Open `Stream.toList()`. Identify its `Since`, what `unmodifiable` means, and the risk of switching to a different collector.
3. Predict why `Optional.of("x").isEmpty()` fails to compile with `--release 8` even though `Optional` has `Since 1.8`.
4. For an inherited method that does not show `Since` directly on the current page, how do you locate its declaring type and verify availability in the target version?

**You have mastered this** when you can cite the official Javadoc page, pinpoint the exact Java milestone for an API signature, explain its behavioral contract, and prove compatibility using the compiler.

## Official Resources

- Java SE 27 API Specification: https://docs.oracle.com/en/java/javase/27/docs/api/
- Javadoc `Optional`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Optional.html
- Javadoc `Stream`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html
- Javadoc `Collectors`: https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collectors.html
- New API List: https://docs.oracle.com/en/java/javase/27/docs/api/new-list.html
- Deprecated API List: https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html
- Java 8 Javadoc for comparison: https://docs.oracle.com/javase/8/docs/api/

When a new JDK releases, consult the documentation for the released version and re-verify before adopting APIs. **Do not cling to outdated idioms just because they appear in old examples**, and do not discard supported Java 8 APIs merely because they were introduced early.