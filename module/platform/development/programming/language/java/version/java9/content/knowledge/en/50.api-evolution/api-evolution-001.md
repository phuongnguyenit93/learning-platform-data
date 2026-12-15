# `@Deprecated` `since` and `forRemoval` Metadata in API Evolution (Java 9+)

## 1. Concept and Goals

As a Java library evolves, its author may replace an older API with a newer one that is clearer, safer, or easier to maintain. It is not always possible to remove the old API immediately: client applications may still be using it, and the library needs to maintain compatibility during the transition period.

`java.lang.Deprecated` is the standard annotation that informs developers, the compiler, IDEs, and documentation tools that an element is **no longer recommended for use**. The `@Deprecated` annotation has existed since Java 5; **Java 9 added two metadata elements**:

- `String since()`: the version in which **the element was first deprecated**, not the version in which it was introduced.
- `boolean forRemoval()`: `true` when the element is **intended to be removed in a future release**; `false` if no specific intent to remove has been announced at the time of marking.

These two elements **remain supported in current Java SE** (Java 17+ and Java SE 26) and are well suited for designing API evolution today.

Syntax example:

```java
/**
 * Legacy method.
 * @deprecated Since 2.1, migrate to the published replacement API.
 */
@Deprecated(since = "2.1", forRemoval = false)
public void oldOperation() {
    // Retained temporarily for code requiring compatibility.
}
```

This is an **illustrative method inside a class**, not a standalone file. This lesson focuses on how to **mark, understand warnings, and migrate away from deprecated APIs**, rather than recommending the use of old methods in new applications.

## 2. Exact Contract of the Two Metadata Elements

| `@Deprecated` Element | Type | Default Value | Meaning Expressed |
| --- | --- | --- | --- |
| `since()` | `String` | `""` | Version string of the first release in which the API became deprecated. |
| `forRemoval()` | `boolean` | `false` | `true` if there is intent to remove the API in the future; `false` if no specific intent to remove exists yet. |

The default values when omitted:

```java
@Deprecated
public void first() { }

@Deprecated(since = "2.1")
public void second() { }

@Deprecated(since = "3.0", forRemoval = true)
public void third() { }
```

This is a **fragment of methods inside a class**. Analysis:

- `first`: `since() == ""`, `forRemoval() == false`.
- `second`: `since() == "2.1"`, `forRemoval() == false` (default).
- `third`: `since() == "3.0"`, `forRemoval() == true`.

`since` is an **informational version string**, not an integer automatically compared against the JDK or library version. For **libraries you publish**, use your library's versioning scheme (for example `"2.1"`, `"3.0"`). For JDK APIs, the value typically represents the corresponding Java release. Do not infer a deadline from this string.

### 2.1. `since` Is Not Synonymous with Javadoc's `@since`

Suppose a method was introduced in library version **1.0**, but only deprecated in **2.1**:

```java
/**
 * Formats a string according to rules supported since 1.0.
 *
 * @param text input text
 * @return processed text
 * @since 1.0
 * @deprecated Since 2.1, use the new normalization API.
 */
@Deprecated(since = "2.1")
public String oldFormat(String text) {
    return text.trim();
}
```

`@since 1.0` (Javadoc tag) is the **version of first appearance**. `@Deprecated(since = "2.1")` (annotation attribute) is the **version when deprecation began**. Having them differ is correct, not a contradiction.

**Note:** Some APIs have `since() == ""` because the author did not specify the metadata. This value does **not** mean "deprecated since Java 9"; it only means **the version is unknown from the annotation**. The Java API recommends providing `since` for newly deprecated elements.

### 2.2. `forRemoval=false`: Ordinary Deprecation

`forRemoval=false` (the default) expresses that the API is no longer recommended, but at the time of marking there is no specific intent to remove it. The JLS calls this **ordinarily deprecated**. Consequences:

- Client code **should migrate** to the API indicated in the Javadoc.
- The library may retain the old API for compatibility over an extended period.
- It must **not** be interpreted as a promise by the author to keep the API forever. Policies can change and removal may be announced later.

### 2.3. `forRemoval=true`: Terminally Deprecated

`forRemoval=true` signals that the API **is intended to be removed in a future release**; the JLS calls this **terminally deprecated**. The compiler has a separate `[removal]` warning category to reflect the higher risk level.

**Important:** This is a notice of *intent*, not a command causing the compiler/JVM to automatically delete the API in the next release. The actual removal timing depends on release notes, compatibility policies, library roadmaps, and impact assessments. You must **check actual versions and official documentation**, not guess a removal schedule from `true`.

### 2.4. Reading Matrix

| `since` | `forRemoval` | Interpretation | Action |
| --- | --- | --- | --- |
| `""` | `false` | Deprecated; no starting milestone declared. | Find the replacement API and check documentation. |
| `"2.1"` | `false` | Deprecated since library 2.1; no specific removal intent announced. | Plan migration. |
| `"3.0"` | `true` | Deprecated since library 3.0 and intended for removal. | Prioritize migration; check release notes. |
| `""` | `true` | Intended for removal, but deprecation start version was not declared. | Add information in Javadoc/changelog if you maintain the API. |

## 3. Annotation Syntax and Javadoc Tag: Using Them Together

Three different constructs are easily confused:

| Syntax | Location | Effect |
| --- | --- | --- |
| `@Deprecated(since="...", forRemoval=true)` | Before method/type/field/... declaration | Metadata for compiler, tooling, and reflection. |
| `@deprecated Reason and replacement API` | Inside `/** ... */` comment | Explanatory text for Javadoc readers. |
| `@since Version` | Inside `/** ... */` | Milestone when **the API was introduced**, not when it was deprecated. |

Example when a library publishes a new API:

```java
/**
 * Normalizes the input code.
 *
 * @param input input value
 * @return normalized data
 */
public static String normalize(String input) {
    return input.trim();
}

/**
 * Normalizes the code using the legacy contract.
 *
 * @param input input value
 * @return normalized data
 * @since 1.0
 * @deprecated Since 2.1, use {@link #normalize(String)}.
 *             The new API has a clearer contract.
 */
@Deprecated(since = "2.1", forRemoval = false)
public static String legacyNormalize(String input) {
    return normalize(input);
}
```

This is a **fragment inside a class**, not a standalone file. The annotation lets the compiler recognize the status, while Javadoc explains *why* and *where to migrate*. Official documentation recommends **always placing both `@Deprecated` and the `@deprecated` tag**, not just one of them. If you use the Javadoc tag without the annotation, enabling `javac -Xlint:dep-ann` can detect it.

If the replacement API changes nullability, return type, side effects, encoding, timeout, or exceptions, document these differences clearly in the Javadoc/migration guide. The `since` and `forRemoval` metadata cannot replace that explanation.

## 4. How Does the Compiler React?

### 4.1. Two Warning Categories

`javac` distinguishes two categories when **non-deprecated** code calls or overrides a deprecated API:

- **`[deprecation]`**: calls to an ordinarily deprecated API (`forRemoval=false`).
- **`[removal]`**: calls to an API marked `forRemoval=true`.

Example enabling both:

```bash
javac -encoding UTF-8 --release 17 \
  -Xlint:deprecation -Xlint:removal \
  -cp classes -d classes DeprecatedConsumer.java
```

`-Xlint:deprecation,removal` is an equivalent shorter form. On current `javac` releases, `removal` is part of the default enabled lint group, whereas `deprecation` typically needs to be enabled to see per-usage warnings instead of a summary note. Do not rely on defaults in CI: configure compiler/plugin options explicitly.

Warnings do not cause compilation to fail on their own. **`-Werror`** can cause compilation to fail when warnings occur, if the project actively enables that policy.

### 4.2. `@SuppressWarnings` Is Not a Migration Solution

When short-term compatibility must be preserved:

```java
@SuppressWarnings("deprecation")
static void temporaryOldCall() {
    ApiLifecycle.oldNormalize("abc");
}

@SuppressWarnings("removal")
static void temporaryRemovalCall() {
    ApiLifecycle.obsoleteNormalize("xyz");
}
```

This is an **illustrative fragment** used with `ApiLifecycle` in section 5. `"deprecation"` and `"removal"` are **two distinct keys**: suppressing `[deprecation]` does not suppress `[removal]`. Only suppress in a narrow scope with a documented reason and removal plan; do not turn off all warnings just to make a build green. Suppression **does not** help code link successfully once the API is actually removed.

### 4.3. IDEs and Javadoc

IDEs typically strike through or highlight deprecated elements, display Javadoc, and suggest migrating to the new API. `javadoc` generates a **Deprecated** or **Deprecated, for removal** label and a `deprecated-list.html` page listing deprecated APIs. Library authors should ensure the `@deprecated` text contains sufficiently clear guidance; raw metadata alone does not describe the business or technical impact of the replacement.

## 5. Complete, Verified Java 17+ Example Suite

This example **does not use legacy JDK APIs**. It defines old APIs in a demo library solely to illustrate how to mark and read metadata. All three files live in the same directory and require no external dependencies.

### 5.1. `ApiLifecycle.java`

```java
/** Demonstrates deprecation metadata. */
public final class ApiLifecycle {
    private ApiLifecycle() {}

    /**
     * Normalizes text.
     * @param value original text
     * @return trimmed text
     */
    public static String normalize(String value) {
        return value.trim();
    }

    /**
     * Old method.
     * @param value original text
     * @return trimmed text
     * @deprecated Since library version 2.1, use {@link #normalize(String)}.
     */
    @Deprecated(since = "2.1", forRemoval = false)
    public static String oldNormalize(String value) {
        return normalize(value);
    }

    /**
     * Variant planned for removal.
     * @param value original text
     * @return trimmed text
     * @deprecated Since library version 3.0, use {@link #normalize(String)}.
     */
    @Deprecated(since = "3.0", forRemoval = true)
    public static String obsoleteNormalize(String value) {
        return normalize(value);
    }

    /**
     * Old method without metadata.
     * @param value original text
     * @return trimmed text
     * @deprecated Use {@link #normalize(String)}.
     */
    @Deprecated
    public static String oldDefault(String value) {
        return normalize(value);
    }
}
```

- `normalize(String)` is the **recommended** method.
- `oldNormalize` is ordinarily deprecated since **hypothetical library version 2.1**.
- `obsoleteNormalize` is deprecated and planned for removal since **hypothetical library version 3.0**.
- `oldDefault` intentionally omits attributes to observe default values.

### 5.2. `DeprecationDemo.java` — Reading Metadata at Runtime

```java
import java.lang.reflect.Method;

/** Prints deprecation metadata without calling deprecated methods. */
public class DeprecationDemo {
    public static void main(String[] args) throws Exception {
        for (String name : new String[] {
                "oldNormalize", "obsoleteNormalize", "oldDefault"}) {
            Method method = ApiLifecycle.class.getMethod(name, String.class);
            Deprecated marker = method.getAnnotation(Deprecated.class);
            String since = marker.since().isEmpty()
                    ? "(empty)" : marker.since();
            System.out.printf("%s: since=%s, forRemoval=%s%n",
                    name, since, marker.forRemoval());
        }
        System.out.println("Replacement: " + ApiLifecycle.normalize("  HELLO  "));
    }
}
```

`@Deprecated` has `@Retention(RUNTIME)`, so reflection can read it on methods. The code iterates **in the order of the name array** so stdout is deterministic, rather than relying on the unspecified order of `Class.getMethods()`. Because all three methods are annotated, `marker` is non-null. In general-purpose code, always check:

```java
Deprecated marker = method.getAnnotation(Deprecated.class);
if (marker != null) {
    System.out.println(marker.since());
    System.out.println(marker.forRemoval());
}
```

This additional snippet is a **fragment where a `method` variable of type `java.lang.reflect.Method` is already in scope**.

**Compile and run** (JDK 17+):

```bash
mkdir -p classes
javac -encoding UTF-8 --release 17 -d classes ApiLifecycle.java DeprecationDemo.java
java -cp classes DeprecationDemo
```

On Windows PowerShell you can use `mkdir classes` (if it does not exist yet); the single-line `javac` command as shown is compatible. **Exact stdout**, verified with OpenJDK 24.0.2 and `--release 17`:

```text
oldNormalize: since=2.1, forRemoval=false
obsoleteNormalize: since=3.0, forRemoval=true
oldDefault: since=(empty), forRemoval=false
Replacement: HELLO
```

Lesson learned here: `since`/`forRemoval` are data embedded in the annotation that runtime code can read via reflection, and calling the old API is **not necessary** to read the metadata.

### 5.3. `DeprecatedConsumer.java` — Two Warning Types

```java
public class DeprecatedConsumer {
    public static void main(String[] args) {
        ApiLifecycle.oldNormalize("a");
        ApiLifecycle.obsoleteNormalize("b");
    }
}
```

Compile the third file to intentionally trigger the warnings:

```bash
javac -encoding UTF-8 --release 17 \
  -Xlint:deprecation -Xlint:removal \
  -cp classes -d classes DeprecatedConsumer.java
```

Note that the `\` line continuation belongs to **Bash/Zsh**, not PowerShell; on Windows you can enter it all on one line.

**Core warning messages observed during testing:**

```text
warning: [deprecation] oldNormalize(String) in ApiLifecycle has been deprecated
warning: [removal] obsoleteNormalize(String) in ApiLifecycle has been deprecated and marked for removal
2 warnings
```

This is an **excerpt of the core messages, not byte-for-byte stderr**: `javac` also prints the file location, line numbers, and `^` markers; different terminals/JDKs may wrap lines differently. Do not run `DeprecatedConsumer` as recommended usage; its sole purpose is to observe compiler warnings.

### 5.4. `javadoc` and `deprecated-list.html`

Run in the same directory:

```bash
javadoc -quiet -Xdoclint:all -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 -d docs ApiLifecycle.java
```

Inspect `docs/ApiLifecycle.html` and `docs/deprecated-list.html`. When tested with OpenJDK 24.0.2, `javadoc` completed without errors and both HTML files were generated. The documentation for the old API contains the `@deprecated` guidance, while the annotation determines the metadata and how Javadoc groups the status.

## 6. Changing `forRemoval` in a Newer Library Version

Suppose the `legacyFormat` API was **first deprecated in library 2.1**:

```java
@Deprecated(since = "2.1", forRemoval = false)
public static String legacyFormat(String value) {
    return normalize(value);
}
```

Later, the library announces **intent to remove** it in version **3.0**. When updating the code:

```java
/**
 * Formats according to the previous contract.
 *
 * @param value value to process
 * @return processed string
 * @deprecated Since 2.1, use {@link #normalize(String)}.
 *             As of version 3.0, this API is scheduled for removal.
 */
@Deprecated(since = "2.1", forRemoval = true)
public static String legacyFormat(String value) {
    return normalize(value);
}
```

Both snippets are **fragments inside a class containing `normalize(String)`**. Important: keep **`since="2.1"`** when changing `forRemoval` from `false` to `true`. Reason: the `since` metadata records **when deprecation began**, not when the warning was escalated. The milestone of the removal decision at 3.0 should be documented in **Javadoc, release notes, or a migration guide**, rather than overwriting history.

Illustrative API lifecycle diagram:

```text
Library 1.0           Library 2.1                  Library 3.0
API introduced  →     @Deprecated(since="2.1") →   forRemoval=true
                               |                       |
                               |                       v
                               |             Announce intent to remove
                               v                       |
                     Suggest replacement API           v
                                             Future release decided by project:
                                             API may be removed
```

This is **not** a requirement that every library go through exactly 3 stages or have a fixed removal schedule. Authors may set `forRemoval=true` upon initial deprecation if policy is already clear; removal requires evaluating source, binary, and real-world user compatibility.

## 7. What Should You Understand About Java Modules and Annotation Targets?

`@Deprecated` is a standard annotation with `@Documented`, `@Retention(RUNTIME)`, and `@Target` covering elements such as **type, method, constructor, field, package, module, parameter, and local variable**. However, **not every target triggers a compiler warning the way a method does**:

- Marking `@Deprecated` on a **parameter, local variable, or package** does not automatically emit a corresponding deprecation warning when those elements are used.
- If a **module** is marked deprecated, using the module in a `requires` directive may emit a warning, but using types inside that module **does not automatically** mean every type is deprecated.
- On a class/method/field declared deprecated, the compiler may warn when the element is used or overridden from non-deprecated code.

Do not use `@Deprecated` as a parameter validation tool or runtime policy mechanism; it is API evolution metadata. Apply it only when you want to clearly communicate lifecycle status.

## 8. Quality Control When Releasing a Library

### For API Authors

1. Provide a viable **replacement API** and document its contract before announcing the old API as deprecated.
2. Specify `@Deprecated(since = "x.y", forRemoval = false/true)` accurately reflecting the **library version** and **removal intent**.
3. Write the `@deprecated` Javadoc tag: reason, `{@link ...}` link, and important migration differences.
4. Add changelog/release notes and announce when `forRemoval` is escalated, if applicable.
5. Test the replacement API; do not let new tutorial examples call deprecated APIs.
6. Generate Javadoc and inspect `deprecated-list.html`; verify builds with `-Xlint:dep-ann` to catch Javadoc `@deprecated` tags missing the annotation.
7. Remove an API only after weighing backward compatibility; removing a public API can cause compilation or linkage errors for un-upgraded applications.

### For API Consumers

1. Enable `-Xlint:deprecation,removal` warnings in the compiler or equivalent Maven/Gradle configuration.
2. Read the **version-appropriate Javadoc** and release notes; metadata does not fully describe replacement semantics.
3. Prioritize addressing `[removal]` calls while scheduling replacement of `[deprecation]` calls.
4. Write integration tests to verify output and exceptions after switching APIs; similar-sounding replacement names do not guarantee identical contracts.
5. Restrict `@SuppressWarnings` to transition points with explanations; suppression does not prevent JVM errors if the API is removed.

### When Inspecting Compiled Libraries

`javac` catches many issues when **compiling source**. When inspecting pre-built JARs/classes, current JDKs provide **`jdeprscan`** to find calls to **deprecated Java SE APIs**.

```bash
jdeprscan --for-removal classes
```

In the command above, `classes` is the class directory compiled from the example. **Important limitation:** `jdeprscan` scans deprecated **Java SE APIs**; it does **not** report every custom `@Deprecated` in third-party libraries or the `ApiLifecycle` class in this lesson. In real projects, supplement it with compiler warnings, dependency analysis, and release documentation of external libraries; do not treat empty `jdeprscan` output as certification that code uses no deprecated APIs at all.

## 9. Common Mistakes and How to Avoid Them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `@Deprecated(since="2.1")` fails to compile under `--release 8` | Both metadata elements were added in Java 9. | Choose APIs/syntax matching the target Java release; if Java 8 is still supported, follow its capabilities. |
| `since()` is an empty string | The annotation did not declare a `since` value. | API authors should populate a meaningful deprecation milestone. |
| `forRemoval()` is always `false` | The annotation did not declare `forRemoval`; `false` is the default. | Set `true` only when policy intends removal. |
| Compiler reports `[removal]` even though the method still exists | `forRemoval=true` means intent to remove, not that the API has already vanished. | Migrate to the replacement; check documentation and actual versions. |
| Build fails on warning | `-Werror` is enabled in the build. | Prioritize migration rather than disabling all warnings. |
| `@SuppressWarnings("deprecation")` does not hide `[removal]` | They are two separate categories. | Migrate the API; if temporary suppression is unavoidable, use the right key and narrow scope. |
| Javadoc does not explain the replacement | Missing `@deprecated` tag or missing link. | Add guidance, examples, and `{@link}` references. |
| `javac` reports `[dep-ann]` | Javadoc `@deprecated` tag exists without `@Deprecated` annotation. | Add the annotation to the appropriate element. |
| Reflection lookup throws `NullPointerException` | `getAnnotation(Deprecated.class)` returns `null` for unannotated elements. | Check `marker != null` before reading. |
| `@since 1.0` differs from `@Deprecated(since="2.1")` | They record two different events. | Preserve both introduction history and deprecation history accurately. |
| `jdeprscan` does not list custom library deprecations | The tool focuses on Java SE. | Use compiler analysis, library docs, and appropriate dependency tools. |
| Assuming removal in the next release just because `forRemoval=true` | Metadata carries no deadline. | Read official release schedules and migration guides. |

## 10. Thought-Checking Scenarios

**Scenario A:** An API was introduced in library 1.4, first deprecated in 2.0, and intent to remove was only announced in 3.0. The metadata in 3.0 should be:

```java
@Deprecated(since = "2.0", forRemoval = true)
```

Reason: `since` preserves **2.0**, the milestone when deprecation first began, and is not overwritten with the version in which `forRemoval=true` was added.

**Scenario B:** A method only declares `@Deprecated`. Reflection returns:

```text
since = ""
forRemoval = false
```

There is no version information from the metadata; do not guess that it is 9.

**Scenario C:** Code uses a method with `forRemoval=true` that the library still provides. The compiler emits a warning, and the application will not necessarily fail yet. However, replacing the library in a later upgrade can cause **source to stop compiling** or older binaries to hit linkage errors if the method has been removed.

**Scenario D:** An author writes only `@deprecated` in Javadoc. Readers can see the warning in HTML, but compiler tooling may not properly recognize the annotation. Good practice is to include **both the tag and the annotation**.

## 11. Review Questions

1. **Does `@Deprecated(since="4.0")` mean the API was introduced in 4.0?**  
   No, it began **being deprecated** in 4.0.

2. **What are the default values of `since()` and `forRemoval()`?**  
   `""` and `false`.

3. **Does `forRemoval=true` guarantee removal in the very next release?**  
   No, it only announces **intent to remove in a future release**.

4. **Why are both `@Deprecated` and `@deprecated` needed?**  
   The annotation supplies metadata to the compiler/IDE/reflection; the Javadoc tag explains the reason and replacement API.

5. **Do `@since 1.0` and `@Deprecated(since="2.1")` contradict each other?**  
   No. The API appeared in 1.0 and has been deprecated since 2.1.

6. **How does a `[removal]` warning differ from `[deprecation]`?**  
   `[removal]` corresponds to `forRemoval=true`, indicating intent to remove the API in the future.

7. **How do you read the metadata at runtime?**  
   Use reflection such as `Method.getAnnotation(Deprecated.class)`, check for null, and call `since()` and `forRemoval()`.

8. **Should you suppress all warnings just to pass CI?**  
   No; prioritize migrating to current APIs and use narrowly scoped suppression only when truly necessary.

## 12. Authoritative Current Documentation

- [Java SE 26 — `java.lang.Deprecated`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Deprecated.html): semantics, the two elements and defaults, retention, and documentation recommendations.
- [Java Language Specification 26 — `@Deprecated`](https://docs.oracle.com/javase/specs/jls/se26/html/jls-9.html#jls-9.6.4.6): ordinary/terminally deprecated definitions and warning rules.
- [Java SE 26 — `javac`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `-Xlint:deprecation`, `-Xlint:removal`, `-Xlint:dep-ann`, and `-Werror`.
- [Java SE 26 — `javadoc`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html): generating documentation and checking HTML/Javadoc.
- [Java SE 26 — Deprecated API](https://docs.oracle.com/en/java/javase/26/docs/api/deprecated-list.html): catalog of Java SE APIs deprecated in that specific release.
- [Java SE 26 — Removed APIs](https://docs.oracle.com/en/java/javase/26/migrate/removed-apis.html): upgrade guidance and `jdeprscan`.
- [OpenJDK JEP 277 — Enhanced Deprecation](https://openjdk.org/jeps/277): motivation for adding `since`/`forRemoval` in Java 9.
