# Cross-Referencing `Since`: Distinguishing API Origin from Newer Improvements (Java 11 and Current JDKs)

## 1. Goal: know exactly **which API** exists from **which version**

When reading Java documentation, statements such as "`String` has been a class since day one", "Java 11 has String improvements", and "JDK 26 still supports `String.strip()`" can all be true, yet **they do not mean the same thing**. The key is **identifying the exact declaration being used** and when that declaration became a published API.

Example:

```java
String value = "  Hello  ";
System.out.println(value.trim());       // Older API, still usable
System.out.println(value.strip());      // Method added in Java 11
System.out.println(value.repeat(2));    // Method added in Java 11
// System.out.println(value.indent(2));  // Method only available since Java 12
```

In Javadoc, `strip()` and `repeat(int)` on `java.lang.String` show **`Since: 11`**, while `indent(int)` shows **`Since: 12`**. That does **not** turn the `String` class itself into a "new Java 11 class", nor does it make `String.indent` a Java 11 API merely because JDK 26/27 still provides it.

The **proper question** is not "is this class new?", but rather:

> Given an exact Java API consisting of **fully qualified class**, **method/constructor**, **parameters and return type**, in which release was this declaration added; and does the project's runtime/build target provide that declaration?

This lesson belongs to the **API Verification** topic for the **Java 11** module. It presents how to read `Since` in official documentation, identify genuine Java 11 APIs, separate APIs added in newer JDKs, verify with `javac --release 11`, and avoid confusing a class's history with when a new method appeared.

**Knowledge scope:** uses only APIs that are still supported today; examples like `@since 1.7` or older compiler flags are mentioned to **explain how to read them and avoid mistakes**, not to recommend returning to obsolete mechanisms.

## 2. What is `Since` in Javadoc?

Javadoc uses the **`@since`** tag in documentation comments in source code to indicate the first release that introduced **an API element**. When HTML documentation is generated, this information usually appears as a label such as **`Since: 11`**, **`Since: 16`**, or **`Since: 1.8`** in the class/method/constructor description.

Conceptual example:

```java
/**
 * A helper class published in release 11 of a library.
 *
 * @since 11
 */
public class TextHelper {
    /**
     * A method added when the class first shipped.
     * @since 11
     */
    public String normalize(String s) {
        return s.strip();
    }
}
```

In a library you maintain, `@since` is a **documentation commitment** attached to the element by the API author. During compilation, `javac` **has no special mechanism that automatically rejects source based on Javadoc `@since` text**. The compiler checks the declarations that actually exist in the **API surface of the selected platform release**.

### Common release labels

| `Since` form | Read as | Avoid misreading |
| --- | --- | --- |
| `Since: 1.2` | JDK 1.2 | Not Java 12 |
| `Since: 1.5` | Java 5 | Not Java 15 |
| `Since: 1.7` | Java 7 | Not Java 17 |
| `Since: 1.8` | Java 8 | Not Java 18 |
| `Since: 9` | Java 9 | No `1.` prefix needed |
| `Since: 11` | Java 11 | Present starting from Java 11, not exclusively Java 11 |
| `Since: 16` | Java 16 | Not in the Java 11 public API baseline |
| `Since: 21` | Java 21 | Will not compile with `--release 11` if called directly |

**`Since: 11` does not mean "old" or "deprecated".** A method marked `Since: 11` can still be the recommended approach on JDK 27. Readers must additionally check deprecation status, Javadoc notes, and any behavioral changes.

### `@since` is not a runtime Java annotation

`@since` is a **Javadoc block tag** inside a comment:

```java
/**
 * @since 11
 */
public void execute() { }
```

It is not equivalent to an annotation like `@Since(11)` that you can read at runtime with `Class.getAnnotation(...)`. Reflection APIs such as `getDeclaredMethods()` generally **do not provide the release in which a method was introduced**. To retrieve historical information, use Javadoc/release documentation and verify API availability at compile time.

## 3. Levels that must be cross-referenced separately

Suppose a Javadoc page has the path:

```text
java.base/java/lang/String.html
```

There are multiple distinct levels:

1. **Module:** `java.base` has existed since the Java 9 module system (the module name is not proof that every class in it originated in Java 9).
2. **Package:** `java.lang` has its own history.
3. **Class/interface:** `java.lang.String` has existed since very early releases.
4. **Constructor:** each overload may have been introduced in different releases.
5. **Method:** `String.strip()` and `String.indent(int)` have different `Since` tags.
6. **Field/constant:** a static field may be added after the class already existed.
7. **Method overload:** methods with the same name but different parameters can have different `Since` tags.
8. **Inherited/default method:** a method visible on a class may be **declared in a supertype/interface**, with an origin history different from the class being viewed.

Therefore, **do not take the `Since` at the top of a class and apply it to every method below**.

Example:

```text
java.lang.String
  ├─ trim()          -> Very old API
  ├─ isEmpty()       -> API predating Java 11
  ├─ strip()         -> Since: 11
  ├─ isBlank()       -> Since: 11
  ├─ lines()         -> Since: 11
  ├─ repeat(int)     -> Since: 11
  ├─ indent(int)     -> Since: 12
  ├─ transform(...)  -> Since: 12
  └─ formatted(...)  -> Since: 15
```

This is reading **by member**, not a timeline for the entire `java.lang` package.

### Overloads are a very common source of mistakes

Hypothetical example in a library:

```java
void send(String text);                  // @since 1.0
void send(String text, Duration timeout); // @since 2.3
```

Sharing the name `send` does not mean both overloads appeared at the same time. To determine the minimum version, you must match **the full parameter list**. Check the Javadoc **Method Detail** of the actual overload selected by the compiler, not just one line in **Method Summary**.

For methods with generic types, varargs, bridge methods, or type erasure, identify the exact public API declaration rather than concluding solely from the method name in bytecode.

## 4. Distinguishing four questions about versions

| Question | Primary verification source | Example |
| --- | --- | --- |
| **When was the API introduced?** | Javadoc `Since` on the declaration, corresponding release docs | `String.strip()` — 11 |
| **Does the current JDK still have the API?** | Current version Javadoc + actual build | `String.strip()` still exists |
| **Is the API available in target Java 11?** | `javac --release 11` + Java SE 11 docs | `Stream.toList()` — no |
| **Is the API appropriate/recommended today?** | Javadoc notes, deprecated/forRemoval, security/correctness guidance | `String.trim()` still exists but has different semantics from `strip()` |

**Do not use a single source to answer all four questions.** For example, reading JDK 27 Javadoc only proves the API currently exists in JDK 27; it does not prove it already existed in JDK 11. Conversely, `Since: 11` states when the API was introduced; it is not enough to prove the usage pattern is still recommended in every use case or that no behavioral changes occurred afterward.

### Other events to distinguish

- **API introduction:** a method/class is added to the public documented API.
- **Behavioral improvement:** implementation, performance, Unicode data, default behavior, or correctness changes on an already-existing method.
- **Language feature:** Java syntax such as `var` or switch expressions — look up the JLS/release/`javac --release`, do not read a class's `Since` to infer it.
- **JVM/GC feature:** ZGC, class-file attributes, VM options — check JVM specifications/tuning docs/JEPs and runtime support; there is no single `@since` tag to look up.
- **Preview/incubator:** a feature or module tested in one release and standardized/changed in API in another. Do not treat the experimental release as the **stable API** milestone of the final package.
- **Backport/vendor-specific API:** a runtime/vendor may backport bug fixes or add custom functionality; Java SE `Since` does not prove a custom vendor build has the exact same API.

## 5. Genuine Java 11 API milestone table (still in use)

Below are **public Java APIs genuinely introduced in Java 11**, not the entire API of each corresponding class.

| API declaration | `Since` | Distinguishing origin from improvements | Used for |
| --- | --- | --- | --- |
| `String.strip()` | 11 | `String` existed long before, `trim()` existed earlier | Remove Unicode whitespace from both ends per `Character.isWhitespace` |
| `String.stripLeading()` | 11 | New method on an older class | Remove leading whitespace |
| `String.stripTrailing()` | 11 | New method on an older class | Remove trailing whitespace |
| `String.isBlank()` | 11 | Differs from earlier `isEmpty()` | Check empty or whitespace-only codepoints |
| `String.lines()` | 11 | Differs from earlier `split(...)` | Stream of lines, processed lazily as consumed |
| `String.repeat(int)` | 11 | New convenience method | Repeat content a given number of times |
| `Optional.isEmpty()` | 11 | `Optional` from Java 8, `isPresent()` older | Check absence of a value |
| `Predicate.not(Predicate)` | 11 | `Predicate` from Java 8, `negate()` older | Negate a predicate cleanly with method references |
| `Path.of(String, String...)` | 11 | `Path`/`Paths` from Java 7 | Construct a `Path` from components |
| `Path.of(URI)` | 11 | Overload constructing a `Path` from a `URI` | Construct a `Path` from a URI |
| `Files.readString(Path)` | 11 | `Files` from Java 7 | Read UTF-8 text file into a `String` |
| `Files.readString(Path, Charset)` | 11 | Overload with charset | Read text using the specified charset |
| `Files.writeString(Path, CharSequence, ...)` | 11 | New method on `Files` | Write a string to a UTF-8 file |
| `Files.writeString(Path, CharSequence, Charset, ...)` | 11 | Overload with charset | Write text with the specified charset |
| `java.net.http.HttpClient` | 11 | Public **standard API/module** `java.net.http` | Modern HTTP Client/WebSocket |
| `java.net.http.HttpRequest` | 11 | Same module | Build HTTP requests |
| `java.net.http.HttpResponse` | 11 | Same module | Handle responses |
| `Collection.toArray(IntFunction<T[]>)` | 11 | Long-standing `Collection` interface; added overload | Create a typed array using a generator |

**Notes on table scope:**

- `Files.readString` and `writeString` are suitable for **moderately sized** text files; do not read multi-GB files into a single `String` just because the API exists.
- `Path.of(...)` is currently recommended in API notes over some uses of `Paths.get(...)`; **`Paths.get` is not automatically deprecated**.
- `java.net.http` was standardized in Java 11. Incubator HTTP client modules from earlier releases are development history, **not to be used as a Java 11 compatibility API standard**.
- Each specific member may have its own Javadoc notes/overloads; always open the detail section to confirm the signature.

## 6. Comparison with newer APIs introduced **after Java 11**

| API | `Since` | Directly usable with `--release 11`? | Approach when Java 11 must be kept |
| --- | --- | --- | --- |
| `String.indent(int)` | **12** | No | Handle indentation/line endings manually as needed, avoiding assuming exact equivalence |
| `String.transform(Function)` | **12** | No | Call the function directly, e.g. `fn.apply(text)` |
| `Files.mismatch(Path, Path)` | **12** | No | Compare bytes via streaming or an appropriate available solution |
| `String.formatted(Object...)` | **15** | No | `String.format(format, args)` (available long before) |
| `Stream.toList()` | **16** | No | `stream.collect(Collectors.toList())` if semantics fit |
| `java.util.HexFormat` | **17** | No | Use another suitable encoder/decoder or a tested implementation |
| `java.util.SequencedCollection` | **21** | No | Use `List`, `Deque`, or an appropriate Java 11 collection contract |
| `List.reversed()` | **21** | No | Use an appropriate view/copy/sort; do not assume every List has a reversed-view API |
| `RecordedThread.isVirtual()` in JFR | **21** | No | Java 11 has no corresponding virtual-thread API |

**Important note:** The Java 11 column above refers to **compile-time availability** of public platform APIs. It does not claim every future API can be replaced by a one-liner with the **exact same semantics**. For example, `Stream.toList()` returns an **unmodifiable** list; `Collectors.toList()` makes no guarantee on exact type or mutability in its API contract. The two differ in semantics even when printed output looks similar.

### Case: `String.indent`

```java
// Java 12+:
String text = "a\nb";
String indented = text.indent(2);
```

`indent(int)` also **normalizes line endings** and appends a trailing LF per its contract, rather than merely adding spaces. Do not write "Java 11 has `String.indent`" just because `String` or `lines` exists in Java 11.

### Case: `Stream.toList`

```java
// Java 16+:
List<String> names = Stream.of("a", "b").toList();

// Java 11, if the collector contract fits:
List<String> names11 =
        Stream.of("a", "b").collect(Collectors.toList());
```

**This code illustrates two different approaches in the same context**, not a guarantee that the resulting lists have identical behavior. When an unmodifiable list is required in Java 11, `Collectors.toUnmodifiableList()` (since Java 10) can be considered, but it **rejects `null`**, whereas `Stream.toList()` allows null; confirm data requirements before switching.

`List.of(...)` is a Java 9 API; `List.copyOf(...)` is from Java 10. Do not say all "immutable list conveniences" arrived in Java 16 just because `Stream.toList` appeared then.

### Case: `String.formatted`

```java
// Java 15+:
String text = "User: %s".formatted("Ana");

// Java 11:
String text11 = String.format("User: %s", "Ana");
```

Both rely on related formatting rules, but that does not make `String.formatted` present in Java 11. Checking the method detail shows `Since: 15`; `String.format` has existed much longer.

## 7. How to find and confirm `Since` on official Javadoc pages

### Step 1 — Identify the **fully qualified name**

From code:

```java
import java.nio.file.Files;
import java.nio.file.Path;

String text = Files.readString(Path.of("input.txt"));
```

There are **two separate APIs to check**:

1. `java.nio.file.Files.readString(Path)`.
2. `java.nio.file.Path.of(String, String...)`.

If you only check that `Files` has existed since Java 7 and conclude `readString` works on Java 7, you will be wrong.

### Step 2 — Open the exact Javadoc **for the target version**

Java 11 baseline examples:

- `java.lang.String`: https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html
- `java.nio.file.Files`: https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html
- `java.nio.file.Path`: https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Path.html
- `java.util.stream.Stream`: https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/stream/Stream.html

**If a method does not appear in the Javadoc of the target version, you cannot assume it belongs to that version's public API.** Compare against newer versions and verify compilation to distinguish names/overloads or other documentation.

### Step 3 — Go to **Method Detail** / **Constructor Detail**

Summary tables list overloads conveniently for searching, but only the detail section lets you read:

- exact signature, type parameters, return type;
- `Since`;
- `Deprecated`, `API Note`, `Implementation Note`;
- behavior, exceptions, default charset or mutability;
- `Specified by` / `Overrides` / `See Also` links when a method is inherited or implemented from a supertype.

Do not just search for the string "Since: 11" anywhere on the page: a single page can contain dozens of `Since` tags belonging to **different members**.

### Step 4 — Cross-reference the current JDK Javadoc

Open the same class in the current JDK, e.g., JDK 26/27, and inspect the specific API:

- `String.strip()` still has `Since: 11`.
- `String.indent(int)` still has `Since: 12`.
- `Stream.toList()` has `Since: 16`.
- `Files.mismatch(Path, Path)` has `Since: 12`.

**A method appearing in both Javadoc 11 and 26 does not mean the implementation is byte-for-byte identical.** `Since` states when the public API was introduced, not that behavior, performance, and security fixes have not changed.

### Step 5 — Test with the compiler targeting the right version

```bash
javac --release 11 Example.java
```

On a newer JDK that supports `--release 11`, the compiler checks **Java 11 language rules**, **class-file target**, and the **public documented Java 11 API surface**. This is the most important safeguard against confusion when learners view JDK 26/27 docs inside an IDE configured with a newer JDK.

### Step 6 — Test on the actual target runtime

Even when compilation succeeds, still run integration tests on a **Java 11 runtime** if the project actually deploys to Java 11: external dependencies, reflection, service loading, native libraries, multi-release JARs, and deployment environments can create incompatibilities not caught by a single compilation.

**Conversely**, if a project has a Java 11 source target but deploys only on JDK 21/25/27, separate **compile target policy** from **minimum deployed runtime**. Do not claim the project supports running on Java 11 if the build already uses APIs only present in Java 16.

## 8. Why `--release` is needed rather than `-source` and `-target` alone

On a newer JDK, there are three concepts:

| Option | Controls | What it does **not** sufficiently guarantee |
| --- | --- | --- |
| `--source 11` | Java 11 syntax/language rules | Does not restrict newer public JDK APIs unless the platform APIs are locked |
| `--target 11` | Class-file version corresponding to Java 11 | Does not prove every method reference exists on a Java 11 runtime |
| **`--release 11`** | **Java 11 language, class-file target, and API surface** | Does not replace runtime tests or checking non-JDK dependencies |

The JDK 24 compiler **directly printed a warning** when trying `-source 11 -target 11` without setting platform APIs:

```text
warning: [options] location of system modules is not set
in conjunction with -source 11
...
--release 11 is recommended instead of -source 11 -target 11
```

This is an **observed warning from an actual run**, not a generic suggestion invented by the article. It explains a trap: code written with Java 11 syntax and bytecode version 55 can still reference methods introduced in Java 12/15/16.

### Class-file version is not "minimum JDK API version"

A `.class` file with:

```text
major version: 55
```

only proves that the compiler produced a **Java 11-format class file**. It does not prove every symbolic method/class reference in the file exists in Java 11 public APIs. When such code runs on JDK 11, it can fail with `NoSuchMethodError` or `NoClassDefFoundError` when the JVM tries to resolve the reference to the newer API.

**`UnsupportedClassVersionError` is a different problem**: the runtime does not understand the **class-file major version** of the class being loaded. Do not lump "class file too new" and "method absent at runtime" into the same root cause.

## 9. Demo 1 — Ten operations with `Since: 11` that compile with `--release 11`

The standalone program below tests multiple Java 11 public APIs **without** external libraries. It demonstrates new methods on classes that already existed in earlier Java releases.

**Filename:** `ApiSince11Demo.java`

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Optional;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class ApiSince11Demo {
    public static void main(String[] args) throws Exception {
        String value = "\u2003 Hello \u2003";

        System.out.println(
                "stripEqualsHello=" + value.strip().equals("Hello"));
        System.out.println(
                "trimKeepsEmSpace=" +
                value.trim().startsWith("\u2003"));
        System.out.println(
                "isBlank=" + "\t\u2003".isBlank());

        System.out.println(
                "repeat=" + "na".repeat(3));

        System.out.println(
                "lines=" + "one\r\ntwo\n"
                        .lines()
                        .collect(Collectors.joining("|")));

        System.out.println(
                "optionalEmpty=" +
                Optional.<String>empty().isEmpty());

        String nonBlank = Stream.of("", " Java ", "\t", "11")
                .filter(Predicate.not(String::isBlank))
                .map(String::strip)
                .collect(Collectors.joining(","));

        System.out.println("nonBlank=" + nonBlank);

        Path path =
                Files.createTempFile("java-api-since-", ".txt");
        try {
            Files.writeString(
                    path, "Hello Java 11\n", StandardCharsets.UTF_8);

            System.out.println(
                    "fileContent=" +
                    Files.readString(
                            path, StandardCharsets.UTF_8).strip());
        } finally {
            Files.deleteIfExists(path);
        }

        System.out.println(
                "pathOfMatchesPathsGet=" +
                Path.of("guide", "intro.txt").equals(
                        Paths.get("guide", "intro.txt")));
    }
}
```

### Compile/run

```bash
javac --release 11 ApiSince11Demo.java
java ApiSince11Demo
```

With a newer JDK that still supports `--release 11`, the program above **compiled successfully with javac 24.0.2** and ran on the same runtime. It uses only public Java 11 methods; although tested on JDK 24, **the Java 11 target was verified by the compiler**.

### Verified stdout

```text
stripEqualsHello=true
trimKeepsEmSpace=true
isBlank=true
repeat=nanana
lines=one|two
optionalEmpty=true
nonBlank=Java,11
fileContent=Hello Java 11
pathOfMatchesPathsGet=true
```

### Line-by-line cross-reference with `Since`

1. **`stripEqualsHello=true`**: `String.strip()` has `Since: 11`, removing Unicode whitespace from both ends.
2. **`trimKeepsEmSpace=true`**: `String.trim()` uses older rules and is not synonymous with `strip()`. Here, U+2003 EM SPACE remains when using `trim`.
3. **`isBlank=true`**: `String.isBlank()` has `Since: 11`; it differs from `isEmpty()` because the string contains whitespace characters but no non-whitespace code points.
4. **`repeat=nanana`**: `String.repeat(int)` has `Since: 11`; `count=3` repeats `"na"` three times. Negative counts throw `IllegalArgumentException` per the contract.
5. **`lines=one|two`**: `String.lines()` has `Since: 11`; `\r\n` and `\n` are treated as line terminators without producing an extra empty line after the final terminator.
6. **`optionalEmpty=true`**: `Optional.isEmpty()` has `Since: 11`; `Optional` itself has existed since Java 8.
7. **`nonBlank=Java,11`**: `Predicate.not(...)` has `Since: 11`; `Predicate` and `negate()` are from Java 8. `String.isBlank` and `strip` are also Java 11 methods.
8. **`fileContent=Hello Java 11`**: `Files.writeString` and `readString` have `Since: 11`; `Files` and `Path` existed in Java 7.
9. **`pathOfMatchesPathsGet=true`**: `Path.of(...)` has `Since: 11`; `Paths.get(...)` existed earlier. Both create equivalent paths on the default filesystem in this example.

**There are no third-party libraries** or external servers; the temporary file is created, read, and deleted in `try/finally`. Explicitly specifying UTF-8 keeps the semantics clear, even though the `Files.readString(Path)` overload already defaults to UTF-8.

## 10. Demo 2 — APIs added after Java 11 are rejected by `--release 11`

Use a separate file to demonstrate a **negative compilation test**.

**Filename:** `NewerApisDemo.java`

```java
import java.util.stream.Stream;

public final class NewerApisDemo {
    public static void main(String[] args) {
        System.out.println(
                "a\nb".indent(2).replace("\n", "|"));
        System.out.println(
                Stream.of("x", "y").toList().size());
        System.out.println(
                "%s-%d".formatted("x", 2));
    }
}
```

The three APIs above have **different** introduction times:

| Line | Actual API | `Since` |
| --- | --- | --- |
| `"a\nb".indent(2)` | `String.indent(int)` | 12 |
| `Stream.of(...).toList()` | `Stream.toList()` | 16 |
| `"%s-%d".formatted(...)` | `String.formatted(Object...)` | 15 |

### Java 11 verification command

```bash
javac --release 11 NewerApisDemo.java
```

**Result verified with javac 24.0.2:** compilation **failed** with three `cannot find symbol` errors, respectively:

```text
symbol:   method indent(int)
location: class String

symbol:   method toList()
location: interface Stream<String>

symbol:   method formatted(String,int)
location: class String

3 errors
```

The lines above are **excerpts of the key error details** (file path, line numbers, and `^` markers from the actual diagnostic were omitted). Failure at compilation is the **correct and expected outcome** of Java 11 verification, not a compiler bug.

### Using `-source 11 -target 11` still compiles — this is the trap

On **JDK 24**:

```bash
javac -source 11 -target 11 NewerApisDemo.java
javap -verbose NewerApisDemo.class
java NewerApisDemo
```

**Observed test results:**

- `javac` **succeeds but emits a warning** because Java 11 platform APIs are not locked.
- `javap` reports **`major version: 55`** — Java 11 class file format.
- The program runs **on JDK 24** and prints:

```text
  a|  b|
2
x-2
```

The first line has **two spaces** before `a` and `b` because `indent(2)` adds indentation; `|` replaces newlines. This is output on a newer JDK and does **not** claim the program runs on JDK 11.

**Why is this dangerous?** The Java 11 JVM can load `major 55`, yet **does not have** `String.indent(int)`, `String.formatted(...)`, or `Stream.toList()`. When bytecode execution reaches a missing reference, method linking can fail with **`NoSuchMethodError`**. That is why `--release 11` is a stronger verification step than `-source 11 -target 11` alone.

### What if the program already ran successfully on a newer JDK?

Success on JDK 24 only proves:

```text
Current runtime has the referenced APIs
```

It does not prove:

```text
Minimum runtime Java 11 has the referenced APIs
```

To genuinely support Java 11, keep `--release 11` in the build, verify dependencies, and run tests on at least one JDK 11 runtime supported by the project's policy.

## 11. Demo 3 — Javadoc `@since` does not replace compiler checks

Standalone example:

**Filename:** `SinceDocDemo.java`

```java
/**
 * Demo documentation tag; this class deliberately uses only Java 11 APIs.
 *
 * @since 21
 */
public final class SinceDocDemo {
    /**
     * Returns a fixed greeting.
     *
     * @since 21
     */
    public static String sayHello() {
        return "Runs using Java 11 APIs";
    }

    public static void main(String[] args) {
        System.out.println(sayHello());
    }
}
```

Compile/run:

```bash
javac --release 11 SinceDocDemo.java
java SinceDocDemo
```

Verified stdout:

```text
Runs using Java 11 APIs
```

Even though the Javadoc comments contain `@since 21`, the program still compiles with `--release 11` because the code only needs Java 11 public APIs. Reason: `@since 21` is **author-declared documentation metadata**, not a rule constraining `javac` on an arbitrary library's method source.

**Do not infer from `@since 21` in a third-party library that its binary target is Java 21.** Class-file/API dependency versions must be checked separately. And do not use fake Javadoc tags to promise release support without testing.

If you generate docs with `javadoc`, the `@since` tag can appear in the generated HTML, but `Class.getDeclaredMethod(...)` does not expose `@since` history from comments.

## 12. `@since` and `@Deprecated(since=...)` are different

The two pieces of metadata look similar yet answer **two different questions**.

```java
/**
 * This API was introduced in version 11.
 *
 * @since 11
 */
@Deprecated(since = "21", forRemoval = false)
public static void oldPath() {
    // Library code.
}
```

This is an **illustrative method declaration**, not a standalone runnable full Java class.

- **`@since 11`**: the documentation author states the API was **introduced** in release 11.
- **`@Deprecated(since = "21")`**: the API **was marked deprecated** starting in release 21.
- **`forRemoval = false`**: the API is currently **not marked** for planned removal under this annotation.
- **`Deprecated` does not automatically prove the method has been removed.**
- **`@since` does not automatically prove the method is deprecated.**

In Javadoc, the `Deprecated`, `Since`, `API Note`, and `@since` sections of a member must be read separately. A method can have `Since: 8` and `Deprecated, since: 17`: **do not** write "new method in Java 17".

### Why is this especially important for the Java 11 module?

A tutorial may describe a method **added in Java 11** that now has replacement guidance; conversely, a very old API may still be completely valid and currently recommended. With the requirement "only currently applicable knowledge", you must:

1. Identify the API member.
2. Check `Since`.
3. Check deprecation/removal warnings.
4. Read current `API Note/Implementation Note` and contract.
5. Keep only examples that are still supported, avoiding reusing obsolete legacy/incubator commands.

## 13. A new method on an old interface: case `Stream.toList()`

`java.util.stream.Stream` is an interface introduced in Java 8. Many people think every method on `Stream` is also a Java 8 API. That is false because interfaces can gain **default methods** later.

```java
// Java 8+:
Stream.of("a", "b").collect(Collectors.toList());

// Java 16+:
Stream.of("a", "b").toList();
```

How to read Javadoc:

1. Open `Stream` in Java 11: `collect(...)` is present; `toList()` is **not**.
2. Open `Stream` in Java 16/26: `toList()` is present.
3. Go to `toList()` Method Detail: **`Since: 16`**.
4. Check the contract: the returned list is **unmodifiable**.
5. If source must remain Java 11, do not call that method.
6. If migrating to a `Collectors.toList()` solution, verify expected semantics and mutability rather than assuming the two results are strictly identical.

An observable difference:

```java
// Java 16+:
List<String> items = Stream.of("a", "b").toList();
items.add("c"); // UnsupportedOperationException
```

Contrast:

```java
// Java 11:
// The API contract of Collectors.toList() makes no guarantees on
// the exact implementation, mutability, serializability, or thread-safety.
List<String> items =
        Stream.of("a", "b").collect(Collectors.toList());
```

If you need to guarantee a mutable `ArrayList` in Java 11, use:

```java
List<String> items = Stream.of("a", "b")
        .collect(Collectors.toCollection(ArrayList::new));
```

These are snippets that require imports and usage context. **Compilability** and **behavioral equivalence** are two separate issues.

## 14. New classes, new constructors, new overloads: cross-referencing method

### 14.1. New class: `HexFormat`

`java.util.HexFormat` was introduced in **Java 17**. If code needs hex processing and the project targets Java 11, you cannot just import `HexFormat` because this public API class does not exist in Java 11.

Some hex-handling code can use an alternative implementation in Java 11, but you must verify performance, byte handling, uppercase/lowercase, delimiters, and error semantics. Do not write that `HexFormat` is a "Java 11 API" simply because it belongs to the long-standing `java.util` package.

### 14.2. New interface: `SequencedCollection`

`java.util.SequencedCollection` appeared in **Java 21**. It introduces a contract for collections with first/last access order and a reversed view. This does not turn `List` or `Deque` into classes that first appeared in Java 21.

When reading a project that calls `list.getFirst()` or `list.reversed()`, you must check the **exact method declaration on the API version**. A `List` declared in Java 11 is not guaranteed to have every new convenience added to `List` in Java 21.

### 14.3. New overload

If a class had `foo(String)` in Java 8 and added `foo(String, Charset)` in Java 11, then:

- Code calling the one-parameter overload can support Java 8 (if other dependencies allow).
- Code calling the two-parameter overload requires Java 11.
- The name `foo` alone is not enough to determine the minimum Java version.

This is a **hypothetical example** illustrating overloads; it does not represent a specific JDK class. Real cases with multiple overloads such as `Files.readString(Path)` and `Files.readString(Path, Charset)` both have `Since: 11`; you must read the signature and `Since` on each overload.

## 15. APIs with similar outputs but different semantics

Do not only check "when was the method added?". When upgrading or substituting APIs, check behavior.

### 15.1. `String.strip` vs `trim`

```java
String s = "\u2003hi\u2003";

System.out.println(s.strip().equals("hi")); // true
System.out.println(s.trim().equals("hi"));  // false
```

`strip` is based on Unicode whitespace semantics (`Character.isWhitespace`), whereas `trim` follows historical rules. `strip` is new in Java 11, yet that does not mean `trim` is "obsolete" in every situation. When you must preserve a protocol definition relying on ASCII control characters, **replacing `trim` with `strip` can change behavior**.

### 15.2. `String.lines` vs `split`

`String.lines()` was added in Java 11 and is designed to stream lines. An older approach is `split(...)`, but handling of trailing empty fields/line terminators and array allocation differs. Do not state they are **always equivalent**; check inputs containing `\r\n`, `\n`, `\r`, and trailing terminators.

### 15.3. `Path.of` vs `Paths.get`

`Path.of(String, String...)` has `Since: 11`; `Paths.get(...)` has existed since Java 7. The current `Paths` Javadoc has an **API Note** recommending `Path.of`, though not every use case or library codebase needs to abandon `Paths.get` at all costs.

Specifically, `Path.of` uses the default filesystem. A library that must support arbitrary filesystem providers should consider `existingPath.resolve(...)` or `FileSystem.getPath(...)` rather than assuming the default FS. A "new convenience" does not replace specifying filesystem semantics.

### 15.4. `Files.readString` vs streaming I/O

`Files.readString` is new in Java 11 and suits small/medium text files. It does not render `BufferedReader`, `Files.lines`, or streaming APIs obsolete. For large files, streaming helps control memory and process line by line; `readString` loads the content into a single `String`.

### 15.5. `Optional.isEmpty` vs `isPresent`

`Optional.isEmpty` from Java 11 provides a direct way to read the condition of having no value. `!optional.isPresent()` still expresses the same boolean condition via an older API. Base coding decisions on clarity and target release rather than calling the older form "wrong" just because a convenient syntax was added.

## 16. `Since` in current JDKs: do not equate "added" with "improved"

For instance, `Files.readString(Path)` has `Since: 11` in the current Javadoc. However:

- The JVM implementation may have optimized I/O, memory, or exception handling in JDK updates;
- bug fixes may change an edge case;
- security policy/module access and locale/Unicode data may affect the program;
- another overload may be added later.

**`Since` is not a complete changelog.** When you need to confirm whether behavior changed between two versions, consult release notes, CSR/JEPs if relevant, the JDK issue tracker, and tests across platform versions.

A more accurate statement:

> "`String.strip()` was introduced in Java 11; that API is still present in the current JDK, though you should consult the Javadoc of the running version for its contract and specific notes."

Avoid:

> "`String` is new in Java 11", or "`String.strip` is new in JDK 27 just because the JDK 27 Javadoc page has that method."

## 17. Limitations of `javap`, reflection, `jdeps`, and IDEs when verifying Since

### 17.1. `javap -verbose`

`javap` inspects bytecode/class-file structure and may print:

```text
major version: 55
```

It confirms the **class file** format, without knowing the Javadoc `@since` milestone of each method. For a class file produced with `-source 11 -target 11` on a newer JDK, major 55 metadata can still contain a reference to `String.indent` that a Java 11 runtime does not provide.

### 17.2. Reflection

`String.class.getMethods()` on **JDK 27** lists the methods of the JDK 27 runtime; it does not tell you all of those methods already existed in JDK 11. Reflection does not read Javadoc `@since`, because it is not a runtime annotation.

An observable example:

```java
for (java.lang.reflect.Method m :
        String.class.getDeclaredMethods()) {
    if ("indent".equals(m.getName())) {
        System.out.println(m);
    }
}
```

This program can print the method on a newer JDK. **Do not use that output as proof it existed in Java 11.**

### 17.3. `jdeps`

`jdeps` is very useful for analyzing module/package/class dependencies, including detecting JDK internal API usage with appropriate options. However, **zero errors from `jdeps` does not automatically prove every referenced method existed in Java 11**. Method-level compatibility of JDK APIs should be confirmed via `--release 11` and tests.

### 17.4. `jdeprscan`

`jdeprscan` helps inspect uses of deprecated Java SE APIs. However, **deprecated since** differs from **introduced since**; it is not a tool for determining the minimum Java version of all API usage.

### 17.5. IDE auto-completion

An IDE using a **JDK 27** SDK may suggest `Stream.toList()` even if the project runtime policy is Java 11 when the project language level/API baseline is not properly locked. Do not treat auto-completion as a source of API history.

Configure the project SDK/toolchain and compile tasks to **actually use `--release 11`** when Java 11 is the baseline. Check build logs and CI, not just the JDK icon in the IDE.

## 18. A version verification workflow for pull requests

Suppose a PR adds the line:

```java
return stream.toList();
```

While the project still requires Java 11.

**Workflow:**

1. **Read the source:** find the fully qualified type `java.util.stream.Stream`, method `toList()`, empty parameter list.
2. **Check target 11 Javadoc:** the method is **not** present.
3. **Check newer Javadoc:** `toList()` has `Since: 16`.
4. **Check the contract:** returns an unmodifiable list, not merely "collect faster".
5. **Run `javac --release 11` or CI build:** reports an error that the method cannot be found.
6. **Choose a solution:** if Java 11 must be kept, use a collector with an appropriate contract or another mechanism; if raising the baseline, update the runtime matrix and deployment.
7. **Write semantic tests:** mutability, null elements, encounter order, performance if relevant.
8. **Record the decision in the PR description:** "Keep Java 11 baseline, replace `Stream.toList()` (Since 16) with a compatible approach and add tests."
9. **Check the dependency graph:** external libraries may target/use newer APIs even if your project's source passes.

There is no need to "convert all Streams to arrays" to work around one new method; simply choose an operation with the **same desired contract** supported in the target release.

## 19. Project-level checks: what API checks do not cover

### 19.1. External libraries

`javac --release 11` locks the **public JDK API surface** for Java 11, but does not automatically guarantee that third-party libraries do not call Java 17 APIs at runtime.

Example:

- Application source uses only Java 11 APIs.
- A dependency JAR was compiled to class-file major 55, yet the author used `-source/-target` without locking APIs.
- A dependency method calls `String.formatted`, introduced in Java 15.
- The application finishes compiling, runs on Java 11, reaches the dependency's code, and may throw `NoSuchMethodError`.

You must combine:

- dependency version matrix and minimum required Java;
- compile/release compatibility tests;
- integration testing on the oldest supported JDK;
- static/binary linkage analysis when needed.

### 19.2. Multi-release JARs

A multi-release JAR can contain an implementation for Java 11 and another implementation for newer JDKs. A dependency that "supports Java 11" can contain multiple class versions inside the archive. When analyzing, examine **which class variant is actually selected by the JVM**.

Do not read a file in `META-INF/versions/21` and infer that code runs on Java 11. Conversely, do not inspect only the base variant and ignore code running on newer JDKs.

### 19.3. Reflection, method handles, and dynamic invocation

`--release 11` only checks references visible to the compiler. Code such as:

```java
Class.forName("java.util.HexFormat");
```

contains a **class-name string**, not a compile-time reference to `HexFormat.class`. It can **compile with `--release 11`**, then throw `ClassNotFoundException` at runtime on Java 11 because the class does not exist.

Similarly, reflective `getMethod("toList")` or dynamically resolved method handles can depend on newer APIs that compilation cannot catch. Test runtime paths and provide valid fallbacks if deliberately supporting multiple JDK versions.

### 19.4. Native, agents, JNI, serialization, services

Even when the public JDK API surface matches, an application also has:

- JNI/native library ABI and OS compatibility;
- Java agents/instrumentation;
- service provider loading;
- serialized data/schema compatibility;
- bytecode transformation and classfile version;
- behavioral differences when switching JDKs.

Therefore, `Since` along with `--release` are two very important verification layers, **not the entire migration plan**.

## 20. Special note: is Java 11 the "origin" or the "minimum target"?

The phrase "Java 11 API" can be used in three senses, which should be clarified when writing documentation:

| Phrase | Exact meaning to clarify |
| --- | --- |
| **"New in Java 11"** | Declaration has `Since: 11`, or feature was standardized in Java 11 |
| **"Usable on Java 11"** | Declaration is available in the Java 11 target API; `Since` may be 1.8, 9, 10, or 11 |
| **"Running on JDK 11"** | Current JVM runtime executes on JDK 11; says nothing about when the feature was introduced |

Examples:

- `Optional.isPresent()`: usable on Java 11, **not new in Java 11**.
- `Optional.isEmpty()`: usable on Java 11 **and** new in Java 11.
- `Stream.toList()`: runnable on JDK 17/21/27, yet **unusable with a Java 11 API baseline**.
- `String.strip()`: has `Since: 11`; remains completely useful on JDK 27.
- `Path.of`: Java 11 convenience on a Java 7 interface.
- Standard `java.net.http` `HttpClient`: standardized in Java 11; it had an earlier incubator phase, yet **you should not state the stable API appeared in Java 9**.

**Do not take the JDK version of the Javadoc you have open as the version that invented the API.** JDK 27 Javadoc can contain `Since: 1.8`, `Since: 11`, `Since: 16`, and `Since: 27` APIs in the exact same package.

## 21. Common confusion scenarios

### Scenario A — Reading `String` on the JDK 26 Javadoc page

Both old and new methods appear on the same page. The right approach is to locate **each method detail**, read the method's `Since`, and revisit Java 11 docs if targeting Java 11. Do not say "these are all Java 26 APIs".

### Scenario B — `Files` has `Since: 1.7` while `readString` has `Since: 11`

The class originated in Java 7, yet the **member** was added in Java 11. Code using `Files.readString` requires at least target 11, even though both belong to `java.nio.file`.

### Scenario C — A method prints no `Since` in detail

Do not automatically assign "it is from release 1.0" or "it has the same Since as the class". Check older Javadocs/defining source/inherited methods or the API index; **a missing tag is an absent explicit metadata assertion**, not license for an absolute temporal inference.

### Scenario D — A method is marked `Deprecated(since="21")`

Discouragement began in Java 21; it may have existed since Java 8. Also read `@since`, replacement guidance, and `forRemoval`.

### Scenario E — A new class exists in JDK 27, yet importing it fails with `--release 11`

The class was introduced after Java 11 (or the package/module is absent from Java 11 documented APIs). Choose a compatible alternative or raise the baseline. Do not add `--add-exports` to "rescue" a public API that **does not yet exist**.

### Scenario F — Source targets Java 11, yet runtime is JDK 27

If the build uses `--release 11` and there are no incompatible dynamics/libraries, Java 11 API references can run fine on JDK 27. Conversely, the newer runtime does not change origin information: `String.strip` is still `Since: 11`.

### Scenario G — A Java API is backported via a library

A backport library may offer **functionality similar** to a newer JDK API under a different package/class. That **does not turn the original public JDK API** into a member of Java 11. Describe the specific dependency and semantic differences instead of altering the `Since` label.

### Scenario H — APIs graduating from incubator to standard

You must identify the exact **module/package/type** in the stable JDK API. A prototype in an earlier JDK may have a completely different namespace or contract. Do not use a prototype JEP year as the `Since` of the final API.

## 22. Quick checklist for reviewers

Use this checklist whenever a lesson or PR mentions an API "added in Java 11":

- [ ] Identify the exact **module, package, class/interface, method/constructor, overload**.
- [ ] Read the `Since` of the **member**, not just the `Since` of the class.
- [ ] Cross-reference **Java 11** Javadoc against **current JDK** Javadoc.
- [ ] Check whether the API has **Deprecated/forRemoval** or newer notes.
- [ ] Distinguish Java 11 **new APIs** from older APIs **also usable on Java 11**.
- [ ] Distinguish new methods from behavioral/performance changes on older methods.
- [ ] Do not infer JDK API availability from class-file major 55.
- [ ] Compile with **`javac --release 11`** if the baseline is Java 11.
- [ ] Do not rely solely on `-source 11 -target 11` on a newer JDK.
- [ ] Run at least critical tests on the oldest supported runtime.
- [ ] Inspect direct/indirect third-party dependencies and reflection.
- [ ] If a newer API must be used, explicitly record the decision to **raise the minimum JDK**.
- [ ] Verify compatibility without breaking semantics (nulls, mutability, charset, I/O, exceptions).
- [ ] Record Oracle Javadoc links with the **exact version and member** for conclusions.
- [ ] Do not label an older API "legacy" merely because a newer API exists if it remains valid.

## 23. Self-practice questions with answers

**1. What does `Since: 11` on `String.strip()` mean?**

`strip()` was introduced into the public Java API in Java 11. The `String` class existed earlier; in newer JDKs the method can still be supported.

**2. If the `Files` class has `Since: 1.7`, can `Files.readString` be used on Java 7?**

No. `readString` is a member added in Java 11; you must read the method's `Since`.

**3. Which Java version introduced `Path.of(...)`? Was `Paths.get(...)` new in the same release?**

`Path.of` is new in Java 11; `Paths.get` has existed since Java 7. Current Javadoc guides preferring `Path.of` in appropriate contexts, though `Paths.get` is not automatically deprecated.

**4. Do `Optional.isPresent()` and `Optional.isEmpty()` share the same Since?**

No. `Optional` and `isPresent` are from Java 8; `isEmpty()` was added in Java 11.

**5. Which Java version introduced `Stream.toList()`?**

Java 16. The `Stream` interface is from Java 8.

**6. If using `Stream.toList()`, does switching to `Collectors.toList()` guarantee keeping the mutability contract?**

No. `Stream.toList()` returns an unmodifiable list; `Collectors.toList()` makes no specific mutability guarantee. Choose a collector matching the contract.

**7. In which Java version was `String.indent(int)` added?**

Java 12. `String.lines()` is Java 11, which does not make `indent` belong to Java 11 as well.

**8. Can `String.formatted(...)` be called when building with `--release 11`?**

No. This method appeared in Java 15. `String.format(...)` can be used when semantics fit.

**9. Has `java.util.HexFormat` existed since Java 11?**

No. The class belongs to Java 17.

**10. Which Java version introduced `java.util.SequencedCollection`?**

Java 21; it does not belong to the Java 11 API baseline.

**11. Is `@since` a runtime annotation readable via reflection?**

No. It is a Javadoc documentation tag, not runtime annotation metadata.

**12. Does `@Deprecated(since="21")` mean the method was introduced in Java 21?**

No. It states it was marked deprecated starting in release 21, not the original `@since`.

**13. Why isn't `javap` showing `major version: 55` enough to guarantee Java 11 APIs?**

Because major 55 only denotes the Java 11 bytecode format; the class file can still contain references to methods existing only in newer JDKs if compilation did not lock platform APIs.

**14. Which command is preferred for verifying public Java 11 APIs using a newer JDK?**

`javac --release 11 SourceFile.java`.

**15. Does `-source 11 -target 11` automatically restrict JDK APIs to Java 11?**

No. If the compiler still sees the newer host JDK's public APIs, code can reference APIs added after Java 11. `--release` is required.

**16. In the second demo, on which methods does `--release 11` report errors?**

`String.indent(int)`, `Stream.toList()`, and `String.formatted(...)`. They have `Since` 12, 16, and 15, respectively.

**17. Compiling the same demo with `-source 11 -target 11` on JDK 24 produces what major version?**

Major **55**. Yet a matching class file version does not prove a Java 11 runtime has the referenced methods.

**18. If a major 55 class file calls `String.indent` on a Java 11 runtime, what kind of error can occur?**

`NoSuchMethodError` when the JVM needs to resolve that method. This differs from `UnsupportedClassVersionError` caused by a class-file format newer than the runtime.

**19. JDK 27 Javadoc still lists `String.strip()`, so was it introduced in 2026?**

No. `Since: 11` confirms the API was introduced in Java 11; the current JDK page is simply documentation for the currently supported version.

**20. To know whether a method is recommended today, is reading Since enough?**

No. Also check deprecation, forRemoval, API notes, security/correctness guidance, release notes, and the contract.

**21. If a method lacks a clear `Since`, what should you do?**

Compare historical Javadocs, where the method/inherited/default implementation is declared, and test the API release with the compiler. Do not assign a year by guesswork.

**22. Does Java 11 have the standard `java.net.http.HttpClient` API?**

Yes. The `java.net.http` module was standardized in Java 11. Earlier incubator HTTP client history does not mean the stable `java.net.http` API was published in Java 9.

**23. If a project uses `javac --release 11` and has newer dependencies, is it guaranteed to run on Java 11?**

Not yet. The compiler controls public platform APIs for compiled source; it does not ensure all libraries, reflective calls, or native components are compatible with the target runtime.

**24. Can `String.class.getMethods()` on JDK 27 determine which APIs are "new in Java 11"?**

No. Reflection exposes the runtime's currently present APIs, not `@since` history.

**25. What is the goal of cross-referencing `Since`?**

To accurately document **public API origins**, distinguish old classes from new members and from APIs newer than the baseline, and combine compiler/runtime tests to ensure compatibility and avoid communicating inaccurate Java history.

## 24. Official sources for self-verification

**Java 11 baseline Javadoc**

- [Oracle Java SE 11 — String](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html): `strip`, `isBlank`, `lines`, `repeat`, and older APIs.
- [Oracle Java SE 11 — Optional](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Optional.html): `isEmpty()` with `Since: 11`.
- [Oracle Java SE 11 — Predicate](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/function/Predicate.html): `not(Predicate)` with `Since: 11`.
- [Oracle Java SE 11 — Path](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Path.html): `of(String, String...)` and `of(URI)`.
- [Oracle Java SE 11 — Paths](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Paths.html): API from Java 7, `Paths.get` still present.
- [Oracle Java SE 11 — Files](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): `readString` and `writeString`.
- [Oracle Java SE 11 — Stream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/stream/Stream.html): no `Stream.toList()`.
- [Oracle Java SE 11 — Collection](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Collection.html): `toArray(IntFunction)` with `Since: 11`.
- [Oracle Java SE 11 — java.net.http module](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/module-summary.html): standard HTTP Client/WebSocket APIs with `Since: 11`.

**Newer version Javadocs**

- [Oracle Java SE 12 — String](https://docs.oracle.com/en/java/javase/12/docs/api/java.base/java/lang/String.html): `indent(int)` and `transform(Function)` with `Since: 12`.
- [Oracle Java SE 12 — Files](https://docs.oracle.com/en/java/javase/12/docs/api/java.base/java/nio/file/Files.html): `mismatch(Path, Path)` with `Since: 12`.
- [Oracle Java SE 15 — String](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/String.html): `formatted(Object...)` with `Since: 15`.
- [Oracle Java SE 16 — Stream](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html): `toList()` with `Since: 16`.
- [Oracle Java SE 17 — HexFormat](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HexFormat.html): class with `Since: 17`.
- [Oracle Java SE 21 — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html): interface with `Since: 21`.
- [Oracle Java SE 26 — Stream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): current documentation still preserves `Since: 16` for `toList()`.
- [Oracle Java SE 26 — String](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html): single class page containing methods with differing `Since 11/12/15`.

**Tools for verification**

- [Oracle JDK 26 — javac Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `--release`, `--source`, `--target`, and compiling for earlier releases.
- [Oracle Java SE 11 — javap tool](https://docs.oracle.com/en/java/javase/11/tools/javap.html): inspect class-file major version/bytecode, though not a replacement for `Since`.
- [OpenJDK JEP 247 — Compile for Older Platform Versions](https://openjdk.org/jeps/247): basis for `javac --release`.
- [OpenJDK JEP 321 — HTTP Client](https://openjdk.org/jeps/321): standardization of HTTP Client in Java 11.
- [OpenJDK JEP 269 — Convenience Factory Methods for Collections](https://openjdk.org/jeps/269): an example of conveniences from a release before Java 11 to avoid mistakenly claiming "every collections convenience API is new in Java 11".

## 25. Summary

**Practical principles:**

1. Read **`Since` on the exact API element** — class, method, constructor, or overload — never assigning a class's version to every method.
2. Distinguish **API introduction**, **implementation improvements**, **deprecation**, **language features**, and **runtime/JVM features**.
3. When teaching "what is new in Java 11", verify `Since: 11` on the member or in official release sources; APIs introduced earlier that still work on Java 11 must be accurately described as **already existing**.
4. To know whether an API is **currently supported**, consult the current version's Javadoc along with notes/deprecation.
5. To ensure source works with Java 11, compile with **`javac --release 11`**, not merely `-source/-target` and `javap major 55`.
6. To ensure deployment runs on Java 11, you must also test the real runtime and inspect dependencies/dynamic calls.
7. **`Since: 11` is not a sign of obsolescence**: an API originating in Java 11 can still be a valid, safe, actively maintained choice in current JDKs.

The core question during review is: **"Which declaration, added in which release, with what contract, and do the target build and runtime actually support it?"**