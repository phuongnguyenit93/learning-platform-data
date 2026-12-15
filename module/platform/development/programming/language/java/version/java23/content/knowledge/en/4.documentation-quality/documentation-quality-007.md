# Writing Accurate `@since` and API Status Metadata

## 1. Why is version information part of API quality?

When reading Javadoc, library users need to know **which version first introduced an API**, **whether it is still recommended**, **whether it is preview/incubating or final**, and **where to migrate if deprecated**. If this information is missing or inaccurate, an application might compile on a laptop yet fail on a corporate-supported runtime, or silently adopt an API scheduled for removal.

**`@since` is a long-established Javadoc block tag.** Since Java 23, you can author documentation using **Markdown documentation comments `///` (JEP 467, official feature)** and use `@since` just as in traditional `/** ... */` comments.

This lesson belongs to the **Documentation Quality** chapter, module **`JAVA_VERSION_JAVA23`**. Context includes Java 23 capabilities still valuable in modern JDKs: Javadoc Markdown, standard library and tooling APIs, and distinguishing **final** features from **preview/incubating** ones across Java 24, 25, and 27.

After this lesson, you will be able to:

1. Write accurate `@since` tags on modules, packages, types, and members; **never bump it merely because the current release increased**.
2. Separate three milestones: **API introduction**, **deprecation**, and **planned removal**.
3. Write `@Deprecated(since = "...", forRemoval = ...)` alongside `@deprecated` and a link to the replacement.
4. Correctly interpret **Preview API**, **Incubating Feature**, and **Since** labels on JDK Javadoc pages.
5. Use `javadoc --since`, `-version`, `-Xdoclint:all`, and inspect the **New API / Deprecated API** pages.
6. Design review/CI processes that prevent inaccurate metadata or conflating **library version** with **Java version**.

> **Time horizon through November 2026:** JDK 23 is a non-LTS release past its standard update cycle, suited for reproducing learning/migration material. Markdown Javadoc, `@since`, `@Deprecated`, and modern Javadoc mechanisms in this lesson still apply on current JDKs such as **JDK 25 LTS** and **JDK 27**. For new production systems, deploy on a vendor-supported JDK and verify the exact library/Javadoc versions in use; **do not keep Java 23 preview descriptions once an API has finalized**.

## 2. What `@since` means — and what it does not mean

Per Oracle's **JavaDoc Documentation Comment Specification**, **`@since release`** specifies **the first software release that introduced the documented API element**. The standard doclet renders a **Since** section in HTML.

```java
/// Classifies a string according to library rules.
///
/// @since 1.4
public final class TextClassifier {
    // ...
}
```

If `TextClassifier` belongs to **internal library version 1.4**, `@since 1.4` means the class was published starting in **library version 1.4**. It **does not** mean the code runs on Java 1.4, nor does it prove minimum JVM compatibility.

**Four common confusions:**

| Reader's question | Metadata to use | Must NOT be inferred from |
| --- | --- | --- |
| "Which release introduced this API?" | **`@since 1.4`** | `@version`, running JDK version |
| "Since which version was this API discouraged?" | **`@Deprecated(since = "2.0")`** and `@deprecated` | `@since 1.4` |
| "Is there intent to remove this API later?" | **`@Deprecated(forRemoval = true)`**, release policy | Not implied by `@Deprecated` or `@since` alone |
| "Is the API final, preview, or incubator?" | **JEP, Javadoc preview/incubator banner, module, release notes** | The **Since** value alone |

### Distinguishing version namespaces

A project may involve multiple numbering schemes:

- **Java/JDK release:** `23`, `24`, `25`, `27`.
- **Library version:** `1.0`, `1.2`, `2.0`, or `2026.11` per library convention.
- **Build/deployment version:** build hash, commit, container image tag.
- **Compatibility status:** final, preview, incubating, deprecated, for removal, removed.

**`@since` must use the release namespace of the API you are documenting**, never defaulting to `java -version`. For a team-owned library, `@since 1.2` can be completely accurate even if compiled with **Java 25**. For the **Java Platform API**, `@since 23` in JDK docs denotes the **Java Platform API specification** version introducing the element, not necessarily the first day source appeared in a specific implementation.

### Do not update `@since` on every subsequent release

If `TextClassifier` appeared in **library 1.4**, got bugfixes in 1.5, optimizations in 1.6, and is now releasing 2.0, **`@since 1.4` remains accurate** as long as the element and its identity contract remain intact. Do not change it to `@since 2.0` simply because you built on JDK 25 or CI regenerated Javadoc.

**Consider updating** when introducing **a new method overload, constructor, field, nested type, or new API contract**. Per the standard doclet specification, even **changing a return type to a covariant return type** can be treated as adding a new method with a new callable signature, so review `@since` for practical compatibility.

## 3. Where to put `@since`: top-level and members

Oracle recommends putting `@since` on every **top-level module, package, class, or interface**; **members** get their own tag when introduced in a release **different** from their enclosing type.

```java
/// Text processing utilities (fictional library example).
///
/// @since 1.0
public final class TextTools {
    private TextTools() {}

    /// Strips leading and trailing whitespace.
    ///
    /// @param text source text, must not be null
    /// @return normalized text
    public static String normalize(String text) {
        return java.util.Objects.requireNonNull(text).strip();
    }

    /// Converts text to uppercase using the chosen locale.
    ///
    /// @param text source text
    /// @param locale locale to apply
    /// @return uppercase text
    /// @since 1.2
    public static String upper(String text, java.util.Locale locale) {
        return normalize(text).toUpperCase(
                java.util.Objects.requireNonNull(locale));
    }
}
```

**How to read this:**

- `TextTools` existed in **1.0**, so the class declares `@since 1.0`.
- `normalize(String)` was present from 1.0; here `@since 1.0` **does not need to be repeated** on the method.
- `upper(String, Locale)` was added in **1.2**, so it must carry **`@since 1.2`** on the method itself. Putting it only on the class would mislead users into thinking `upper` existed in 1.0.

`@since` is also supported in **package and module documentation comments**, as well as constructors, fields, enum constants, and nested types. Avoid attaching it to a **local variable** expecting `javadoc` to render a Since section: local variables are not API elements documented that way by the standard doclet.

### Does `@since` need repeating on every member?

**Mechanical repetition is unnecessary**, yet never let omitting the tag produce **wrong information about when a member debuted**. The spec advises that **any member whose release differs from its enclosing type** must carry its own tag. The standard doclet has lookup rules from enclosing types for **member classes/interfaces**, yet you should not rely on that to omit tags on new overloads/methods.

**For multi-version library APIs**, a clean convention is:

1. Type/package/module states `@since` of its first appearance.
2. Any member added after the type's debut states its own `@since`.
3. When renaming or making an incompatible signature change, identify the **new API element** and tag the right release.
4. Before every release, diff `@since` tags against the changelog and API diff.

## 4. `@since` is neither `@version` nor the minimum JDK version

**`@version`** is a block tag documenting **the current version of the software/source file**; the standard doclet renders **Version** only when **`-version`** is passed. By contrast, **`@since`** records **when the API first appeared**.

```java
/// A utility first published in version 1.0.
///
/// @since 1.0
/// @version 1.8
public final class LibraryInfo {
    private LibraryInfo() {}
}
```

In this fictional example, the library's current version may be **1.8**, while the class was published in **1.0**. When running:

```bash
# -version is a doclet option to DISPLAY the @version tag.
javadoc -version -d docs/api LibraryInfo.java

# --version prints the javadoc tool's own version.
javadoc --version
```

**`-version` differs from `--version`.** These two flags are frequently confused in CI scripts.

**A JAR built with Java 25 does not mean every `@since` should say 25.** Minimum JDK compatibility comes from compiler `--release`, dependency/API requirements, JVM support policies, and testing on target runtimes—not from the `@since` Javadoc tag.

## 5. API statuses: a model worth distinguishing

| Status | Meaning | Reliable indicators in Java |
| --- | --- | --- |
| **Stable / final** | Standardized in the corresponding release | Final JEP, release notes, Javadoc lacks preview banner |
| **Preview** | Experimental API or syntax in a JDK, subject to change | Javadoc **Preview API**, preview JEP; typically requires `--enable-preview` |
| **Incubator** | Experimental API/module not yet final | `jdk.incubator.*`, **Incubating Feature** banner, incubator JEP |
| **Deprecated** | No longer recommended; API may still run | `@Deprecated`, `@deprecated`, and **Deprecated API** page |
| **Deprecated for removal** | **Intent to remove** in a future release | `@Deprecated(forRemoval = true)`, "for removal" notice |
| **Removed** | API no longer present in that JDK/library | API diff, migration guide, release notes, source/build checks |
| **Internal/unsupported** | Not part of the supported public contract | Module exports, internal namespaces, vendor/support policy docs |

**Never infer "`@since 23` = final".** An API in JDK 23 can be **preview** even though its doc page says "Since: 22"; a module can remain **incubating** across several JDK releases. Conversely, **being final** does not prevent deprecation in a future version.

### Status per version, not from memory

| Notable feature | Java 23 | Java 24 | Java 25 | Java 27 |
| --- | --- | --- | --- | --- |
| **Markdown Javadoc `///`** — JEP 467 | **Final** | Final | Final | Final |
| **Stream Gatherers** — JEP 473 / 485 | **Preview** | **Final** | Final | Final |
| **Class-File API** — JEP 466 / 484 | **Preview** | **Final** | Final | Final |
| **Module imports** — JEP 476 / 494 / 511 | **Preview** | Preview | **Final** | Final |
| **Scoped Values** — JEP 481 / 487 / 506 | **Preview** | Preview | **Final** | Final |
| **Vector API** — JEP 469 and follow-ups | **Incubator** | Incubator | Incubator | **Incubator** |
| **Primitive patterns** — JEP 455 and follow-ups | **Preview** | Preview | Preview | **Preview** |

**Note:** the table reflects status **per official JEPs at each JDK**. For features still in preview/incubator in Java 27, consult **JDK 27's specific Javadoc/flags**; do not assume identical source or ABI as JDK 23. For new code needing stability, prefer finalized features on supported JDKs.

## 6. Lesson from the real JDK: `Gatherers` says "Since 22" in preview, "Since 24" when final

This real-world example easily misleads anyone reading **`@since`** without checking **API status**.

**On JDK 23**, Oracle's Javadoc for **`java.util.stream.Gatherers`** states:

```text
Class Gatherers
Gatherers is a preview API of the Java platform.
Programs can only use Gatherers when preview features are enabled.
Since: 22
```

**On JDK 24**, after **JEP 485 (Stream Gatherers — Final)**, the exact same class says:

```text
Class Gatherers
Since: 24
```

This is a **summary of key Javadoc page fields**, not command output run in this lesson. Even though Gatherers **appeared in preview in JDK 22**, `@since` for the **final API** in JDK 24 is **24**. That distinction clarifies:

1. **A Preview API is not a final API commitment**; a newer JDK can alter signatures, names, or withdraw the API.
2. Once standardized, the **official release** doc page can record **Since** as the version where it first entered the **final Java Platform API contract**.
3. **Never conclude** that seeing "Since 22" on the preview page means Gatherers did not need `--enable-preview` in Java 22/23.
4. **Never use "Since 24" to erase preview history**; those two milestones mean different things.

| Verification source | Content | How to read |
| --- | --- | --- |
| [JDK 23 `Gatherers`](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/stream/Gatherers.html) | **Preview API**, Since **22** | Experimental feature; preview must be enabled |
| [JDK 24 `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) | No preview banner; Since **24** | **Final** API starting in Java 24 |
| [JDK 25 `Gatherers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html) | Since **24** | Finalization milestone stays fixed across JDK upgrades |
| [JEP 473](https://openjdk.org/jeps/473) and [JEP 485](https://openjdk.org/jeps/485) | Second Preview → Final | Tracks per-release lifecycle |

### What happens when a reader checks the wrong Javadoc version

A developer opens a JDK 23 tab, sees `Gatherers` marked **Since 22**, and writes in product docs "Gatherers has been stable since Java 22." That conclusion is **false**: **preview existed from Java 22**, while **final arrived in Java 24**.

**Fix:** document "`Gatherers`: preview in Java 22–23; final from Java 24", cite the JEP and the target version's Javadoc, and remove `--enable-preview` once code uses only the final Gatherers API on Java 24+.

## 7. `@Deprecated` and `@deprecated` are not `@since`

In Java, **two distinct mechanisms** share the word "deprecated":

1. **Annotation `@Deprecated`**, effective at **compiler, reflection, and Javadoc levels**; since Java 9 it includes **`since`** and **`forRemoval`** elements.
2. **Javadoc block tag `@deprecated`**, containing **prose** stating **why, when, and the replacement**.

For new APIs, **use both**. Specifically under the **JDK 25 Javadoc Specification**, with **Markdown documentation comments `///`**, the **`@Deprecated` annotation is required to mark an element deprecated**; the `@deprecated` tag only supplies explanatory text and **is ignored if the annotation is absent**. Unlike certain historical behaviors in `/** ... */` comments, do not expect the text tag alone to trigger deprecation status.

### Three distinct milestones

| Metadata | Example in hypothetical library | Meaning |
| --- | --- | --- |
| **`@since 1.0`** | Method `legacyNormalize` existed in 1.0 | **When the API appeared** |
| **`@Deprecated(since = "1.3")`** | Deprecated starting in 1.3 | **When the API stopped being recommended** |
| **`forRemoval = false`** | No concrete removal intent yet | **Does not promise to keep the API forever** |
| **`forRemoval = true`** | Intent to remove in a future release | **Does not specify the exact removal version** |
| **`@deprecated ...`** | "Since 1.3, use normalize(...)" | **Migration guidance**, does not replace annotation |

A method can carry **`@since 1.0`, `@Deprecated(since="1.3", forRemoval=false)`** and still exist in release 1.8. **Do not change `@since` to 1.3** upon deprecation: 1.3 is when *status changed*, not when the method was created.

### Valid example in Markdown Javadoc

```java
/// Normalizes text using the legacy API.
///
/// @param text source data, must not be `null`
/// @return processed string
/// @since 1.0
/// @deprecated Since 1.3, use {@link #normalize(String)}.
///   The new method has the same output contract and is actively maintained.
@Deprecated(since = "1.3", forRemoval = false)
public static String legacyNormalize(String text) {
    return normalize(text);
}
```

**`@Deprecated(since="1.3")` does not replace `@since 1.0`.** Both milestones matter. With `forRemoval=false`, do not write "will be removed in 1.4" if the team has no concrete release policy.

### `forRemoval=true` does not mean the API is already gone

```java
/// This API is slated for removal in a future release.
///
/// @since 1.1
/// @deprecated Since 2.0, use {@link #normalize(String)}.
///   Migrate before removal per the release notes.
@Deprecated(since = "2.0", forRemoval = true)
public static String legacyNormalizeForRemoval(String text) {
    return normalize(text);
}
```

This is an **illustrative fragment** of a possible state in a fictional library, **absent from the complete practice file below**. **`forRemoval=true` itself does not encode a removal date/version**, so rely on **release notes and migration guides** to announce timelines. Once an API is **actually removed**, it is gone from that distribution; maintain historical changelogs/docs to guide upgrades.

### Do not misuse `@Deprecated` for preview or incubator just to emit warnings

**Preview** and **incubating** do not mean **deprecated**. If an API is in preview, **do not annotate it `@Deprecated`** hoping to create a "preview" label; that sends the **wrong** signal to compilers and callers. For JDK APIs, preview/incubator banners are **built into the JDK/Javadoc mechanism**, not annotations you attach to your library to mimic Java SE states.

## 8. Write actionable migration guidance instead of vague notices

**Helpful deprecation text** should explain:

- **From which version** the API ceased to be recommended.
- **Why** (error-prone API, poor performance, security weakness, or superseded by a better contract).
- **What replaces it**, ideally via **`{@link}`** to a valid method/type.
- **Behavioral differences** between old and new: `null` handling, Unicode, timezone, exceptions, concurrency, thread safety, result semantics.
- **Whether removal is planned**, urgency level, and migration/changelog links.

**Overly vague example:**

```java
/// @deprecated No longer usable.
```

**More actionable example:**

```java
/// @deprecated Since 1.3, use {@link #normalize(String)}.
///   Parameter `text` must still be non-`null`. The new method
///   preserves identical output, so call sites can switch
///   without changing whitespace handling.
```

**Do not claim real-world APIs have identical semantics without testing.** For instance, `String.trim()` and `String.strip()` do not share an identical contract across all Unicode characters; advising "replace trim with strip" must explain the difference and test real data. In this lesson, `legacyNormalize` **directly delegates** to `normalize`, deliberately guaranteeing identical output.

## 9. `@since` + `@deprecated` inside Markdown `///`

**JEP 467** added official Markdown comments in Java 23. Block tags retain their traditional names, while descriptive text can use **Markdown**:

```java
/// Normalizes text per library rules.
///
/// - Input string must not be `null`.
/// - Handles Unicode whitespace via [String#strip()].
///
/// @param input string to normalize
/// @return string with leading and trailing whitespace removed
/// @since 1.0
public static String normalize(String input) {
    return java.util.Objects.requireNonNull(input).strip();
}
```

**`@since` must be a block tag** (at the start of content after `///`), **not inside a code fence** expecting the doclet to parse it as metadata. Inside a **fenced block**, strings like `@since`, `@Deprecated`, or `{@link}` are **example text only**, generating no real tags.

### Avoid confusing Javadoc `@deprecated` with Java `@Deprecated`

```java
/// Legacy API from library version 1.0.
///
/// @since 1.0
/// @deprecated Since 1.3, migrate to the new API.
@Deprecated(since = "1.3", forRemoval = false)
public static String obsoleteExample(String text) {
    return text;
}
```

The two lines containing "deprecated" serve **different functions**:

- **`/// @deprecated`** sits **inside the documentation comment**, providing migration text.
- **`@Deprecated`** sits **outside the comment**, between comment and method declaration, conveying status to the compiler/Javadoc.

In a Markdown comment, **having `@deprecated` without the annotation** is **not enough** to mark an API deprecated under the current standard doclet. When reviewing, inspect **both the source annotation and HTML output**.

## 10. Complete Java program: a library across three versions

Suppose a **fictional library** named `Example Text Library` has this history:

| Library release | Public API changes |
| --- | --- |
| **1.0** | Introduces `VersionedText` class, `normalize`, and `legacyNormalize` methods |
| **1.2** | Adds `upperNormalized` method with `Locale` support |
| **1.3** | Marks `legacyNormalize` **deprecated**, with **no** removal plan yet; adds `main` for demo |

**These are hypothetical library versions for illustration**, not real Java SE releases. Source uses standard Java APIs supported on **JDK 23, 24, 25, and 27**.

Create **`src/main/java/demo/docs/VersionedText.java`**:

```java
package demo.docs;

import java.util.Locale;
import java.util.Objects;

/// Text utilities for **Example Text Library**.
///
/// - API introduced in library version **1.0**.
/// - Individual members may carry different `@since` tags when added later.
/// - See [String#strip()] for whitespace handling details.
///
/// @since 1.0
/// @version 1.3
public final class VersionedText {
    private VersionedText() {}

    /// Strips leading and trailing Unicode whitespace.
    ///
    /// @param text source string, must not be `null`
    /// @return string after removing outer whitespace
    /// @throws NullPointerException if `text` is `null`
    /// @since 1.0
    public static String normalize(String text) {
        return Objects.requireNonNull(text, "text").strip();
    }

    /// Normalizes text and converts it to uppercase.
    ///
    /// - Calls `normalize(text)` first.
    /// - Uses an explicit locale rather than the default locale.
    ///
    /// @param text source data, must not be `null`
    /// @param locale language rules, must not be `null`
    /// @return normalized text in uppercase
    /// @throws NullPointerException if either parameter is `null`
    /// @since 1.2
    public static String upperNormalized(
            String text, Locale locale) {
        Objects.requireNonNull(locale, "locale");
        return normalize(text).toUpperCase(locale);
    }

    /// Normalizes text via the legacy API name.
    ///
    /// @param text source string, must not be `null`
    /// @return same result as {@link #normalize(String)}
    /// @throws NullPointerException if `text` is `null`
    /// @since 1.0
    /// @deprecated Since **1.3**, use {@link #normalize(String)}.
    ///   The new method shares the exact same result contract because
    ///   this legacy method delegates directly to it.
    @Deprecated(since = "1.3", forRemoval = false)
    public static String legacyNormalize(String text) {
        return normalize(text);
    }

    /// Runs examples demonstrating method contracts.
    ///
    /// @param args command-line arguments, unused in this example
    /// @since 1.3
    public static void main(String[] args) {
        System.out.println(normalize("  café  "));
        System.out.println(upperNormalized(
                "  java  ", Locale.ROOT));
    }
}
```

### Analyzing why the metadata is consistent

- `VersionedText`: `@since 1.0` states the class existed in **1.0**, while `@version 1.3` states the **current doc version** (displayed with `javadoc -version`).
- `normalize(String)`: `@since 1.0` since it existed in the initial version.
- `upperNormalized(String, Locale)`: `@since 1.2` because it was added later—**do not put 1.0** just because the class existed in 1.0.
- `legacyNormalize(String)`: **`@since 1.0` yet `@Deprecated(since = "1.3")`**; the two milestones do not contradict each other.
- `forRemoval = false`: communicates it is currently deprecated, with **no concrete removal plan yet**.
- `@deprecated`: explains **using `normalize` instead** and confirms identical output.
- `main(String[])`: introduced in release **1.3**, hence `@since 1.3`.

### Compiling and running on JDK 23

**Bash/Linux/macOS** (run from the parent directory containing `src`):

```bash
java -version
javac -version

# Create output directory if missing.
mkdir -p out

javac --release 23 \
    -d out src/main/java/demo/docs/VersionedText.java

java -cp out demo.docs.VersionedText
```

**PowerShell/Windows**:

```powershell
java -version
javac -version
New-Item -ItemType Directory -Force out | Out-Null
javac --release 23 -d out src/main/java/demo/docs/VersionedText.java
java -cp out demo.docs.VersionedText
```

**Expected output** per `String.strip()` and `Locale.ROOT`:

```text
café
JAVA
```

No `--enable-preview` is needed because **Markdown Javadoc is an official feature**, and `@Deprecated` and `@since` are stable APIs/syntax. On JDK 25/27, the installed JDK can compile the same source with `--release 23` if supported by the compiler. **`--release` controls API/language/class-file target**, not verifying **library releases 1.0/1.2/1.3**.

### Generating HTML with Since, New API, and Deprecated API

```bash
javadoc -encoding UTF-8 \
    -d docs/api \
    -Xdoclint:all -Werror \
    -version \
    --since 1.0,1.2,1.3 \
    src/main/java/demo/docs/VersionedText.java
```

In PowerShell, run on a single line:

```powershell
javadoc -encoding UTF-8 -d docs/api -Xdoclint:all -Werror -version --since 1.0,1.2,1.3 src/main/java/demo/docs/VersionedText.java
```

**Inspect HTML output at** `docs/api/demo/docs/VersionedText.html` and summary pages:

| Item | What to observe |
| --- | --- |
| **Class `VersionedText`** | **Since: 1.0**, **Version: 1.3** (from `-version`) |
| **Method `upperNormalized`** | **Since: 1.2**, Parameters/Returns/Throws sections |
| **Method `legacyNormalize`** | **Since: 1.0**, marked **Deprecated** with link to `normalize` |
| **New API page** | APIs introduced in `1.0`, `1.2`, or `1.3` per `@since` |
| **Deprecated API page** | `legacyNormalize` listed as deprecated since **1.3** per annotation |

**Important:** `--since 1.0,1.2,1.3` generates summary pages based only on **matching version strings in docs and annotations**. In real projects, pass your product's actual release list rather than copying these hypothetical numbers.

### Distinguishing commonly confused flags

| Command/option | Effect |
| --- | --- |
| `javadoc --version` | Prints **Javadoc tool version**, generates no API HTML |
| `javadoc -version` | Renders **Version** section from `@version` |
| `javadoc --since 1.0,1.2,1.3` | Generates **New API/Deprecated API information** for the release list |
| `javadoc --since-label "New API 1.x"` | Sets heading label for the New API page |
| `javadoc -nosince` | Hides **Since** sections from `@since` on detail pages |
| `javadoc -Xdoclint:all -Werror` | Strictly validates documentation and treats warnings as errors |
| `javac --release 23` | Selects **Java language/API/class-file target 23**, does not alter `@since` |

**`-nosince` is a display option; it does not remove `@since` from source.** Never use it as a way to "fix" a wrong Since tag.

## 11. `javadoc --since` depends on exact release strings

Per Oracle's manual, `--since` performs **case-sensitive string matching**, not SemVer parsing. `1.2`, `v1.2`, and `1.2.0` are **three distinct strings** when building the New API page.

```text
Tag in source          --since flag             Expected match
-----------------------------------------------------------------------
@since 1.2             --since 1.2              match
@since 1.2             --since v1.2             no match
@since v1.2            --since v1.2             match
@since 1.2.0           --since 1.2              no match
```

**Recommendation:** Establish **one version format** for public docs. Pick a simple string like `1.2`, `25`, or `2026.11`, consistent with release notes. Avoid `@since 1.2 and later`, `@since 1.2 (experimental)`, or `@since 1.2,1.3` if you want `javadoc --since` to build accurate New API pages.

The spec still **allows multiple `@since` tags** on one element (for example, when belonging to multiple APIs), yet the **first tag** should be a **simple string** so New API summaries work properly. Never use multiple `@since` tags as a status timeline; timelines belong in changelogs and API lifecycle notices.

### Cases that cannot be expressed by `@since`

- API graduating from **preview to final**: requires **per-JDK status documentation**, like the Gatherers example.
- API whose behavior changed under the same name: requires **release notes / migration guide** and compatibility tests.
- Deprecated API: requires **`@Deprecated(since)`** + `@deprecated`.
- API removed from newer releases: **no class/method left to tag**; requires changelog/migration docs.
- Unstable incubator-module API: use JEPs and module status; **do not treat `@since` as a stability guarantee**.

## 12. Verifying API status from authoritative sources

**An `@since` string is metadata on an individual element**, not a model of all Java changes. When verifying a real API, follow this order:

1. **Identify the exact JDK release/vendor/build** in use or planned.
2. Open **that exact release's Javadoc** and inspect **Since**, **Preview API**, **Deprecated**, or **Incubating Feature** labels.
3. Cross-check the **JEP** for OpenJDK language/VM/library enhancements.
4. Read **release notes and migration guides** to learn when an API finalized, got deprecated, was patched, gained new flags, or was removed.
5. For non-Java SE tools/libraries, read **official vendor documentation** and verify their own version namespace.
6. Only then write **API usage guidance** in courses, READMEs, Javadoc, or upgrade notices.

### Java Platform APIs vs incubator-package APIs

`java.util.stream.Gatherers` lives in **`java.base`** and has been final since Java 24. Conversely, the **Vector API** in **`jdk.incubator.vector`** still carries the **Incubating Feature** banner in Java 25 API docs and remains incubating in Java 27 (JEP 537).

**Never assume every API shipped inside the JDK is final Java SE.** The `jdk.incubator.vector` namespace and module status indicate experimental APIs; compilers may require `--add-modules jdk.incubator.vector` for classpath apps. A deprecated Java SE method cannot be "rescued" merely by suppressing compiler warnings.

### JDK-specific, restricted, and unsupported APIs do not equal deprecated

An API can be **undeprecated** yet carry crucial usage constraints:

- **JDK-specific**: present in certain JDK implementations/distributions, not necessarily part of standard Java SE.
- **Preview**: requires the right JDK and possibly `--enable-preview` at compile/run time.
- **Incubating**: non-final module/API; check `--add-modules`, module status, and version changes.
- **Restricted**: certain Java runtime APIs require special permissions or emit warnings when invoked, such as native/FFM operations depending on JDK version; **does not mean** deprecated.
- **Internal/unsupported**: `jdk.internal.*` packages or mechanisms outside the public contract that can vanish or change without official API compatibility guarantees.

**A quality lesson must classify status accurately per release**, rather than collapsing every nuance into "deprecated/experimental". When a lesson covers a Java 23-era feature already final in modern JDKs, **teach the final form** instead of keeping old preview code as production advice.

## 13. Analyzing API diffs when libraries evolve

If a team maintains a public SDK, when an API was added must rest on **release evidence**, not author memory:

| Signal | What it confirms | What it cannot conclude alone |
| --- | --- | --- |
| Git release tag + source diff | First source release containing the member | Whether API was public and supported if kept internal |
| Public JAR artifact in internal Maven repo | Which release published the class/method | Whether contract was stable if docs marked it preview |
| API compatibility report (Revapi, japicmp...) | Added/removed/changed public/protected members | Business intent of every change |
| `javap` or JAR inspection | Bytecode signatures present in artifact | Debut date or final/deprecated status |
| Javadoc HTML | `@since`, `@Deprecated`, links, New/Deprecated lists | Whether runtime behavior matches prose |
| Changelog/migration guide | Rationale, replacement/removal plans | Identical runtime behavior across all JDKs/vendors |

**Checklist before adding a new `@since`:** confirm the member is truly public API; locate the first release that published it, check deprecation and replacements, write the tag, and review alongside code/tests. Do not rely purely on Git blame's earliest commit: code may have existed **internally for years** before becoming public API.

### Changes that count as new API

- Adding `parse(String, Locale)` to a class that already had `parse(String)`: the new overload needs **`@since` of the release adding it**.
- Adding a public constructor or public enum constant: tag that member's release.
- Adding a default method to an interface: tag the new release so clients know older artifacts lack it.
- Changing return type to a **covariant return**: Oracle docs note this must be **treated as adding a method with a new callable signature**, so consider a new `@since`.
- Graduating an API from experimental/preview to public final: verify the **platform's Since-milestone policy** and official Javadoc rather than copying `@since` from old preview pages.

**Do not add a new `@since` merely for** editing prose, optimizing implementation, fixing bugs, or switching to a newer JDK compiler while **the public API contract stays unchanged**.

## 14. Automating Javadoc checks and catching errors

### 14.1. Checking documentation with DocLint

```bash
# Generate docs and check syntax, references, missing tags,
# and HTML/accessibility per the standard doclet:
javadoc -encoding UTF-8 \
    -Xdoclint:all -Werror \
    -d docs/api \
    --since 1.0,1.2,1.3 \
    src/main/java/demo/docs/VersionedText.java
```

**DocLint is not a release-history verifier.** It catches Javadoc **syntax or reference** errors, yet does not know whether `upperNormalized` actually shipped in **1.2** or **1.1**. Verifying that truth requires **API baselines/diffs and release metadata** outside current source.

### 14.2. Checks belonging in CI

| Check | Input | Passing bar |
| --- | --- | --- |
| **Source build** | JDK target, `javac --release`, dependency versions | Java source/APIs compile |
| **Javadoc lint** | Comments, imports, references | `javadoc -Xdoclint:all -Werror` exits cleanly |
| **API diff** | Prior release public API vs new candidate | Detects additions/removals/signature changes |
| **Since audit** | New APIs and release manifest | `@since` matches first release publishing element |
| **Deprecation audit** | `@Deprecated(since,forRemoval)` + `@deprecated` | Deprecation milestone, replacement, and status align |
| **HTML audit** | `new-list.html` / `deprecated-list.html` / class pages | New API, Since, Deprecated, hyperlinks accurate |
| **Migration tests** | Client tests using old/new APIs | Behavior and compatibility match policy |
| **Supported-JDK matrix** | Committed runtimes and vendors | Zero classfile/API errors on minimum JDKs |

**Do not treat "javadoc command succeeded" as proof `@since` is historically accurate.** Metadata like `@since` or `@Deprecated(since)` are author claims requiring reliable reviews and baselines to verify.

### 14.3. Checking warnings when clients use deprecated APIs

A client application can compile with:

```bash
javac -Xlint:deprecation -Xlint:removal \
    -cp out -d out-client ClientApp.java
```

`ClientApp.java` is an **illustrative filename** requiring real client source when run. These warnings locate call sites of **deprecated**/**for-removal** APIs. However:

- Compiler warnings **do not explain replacements**; read `@deprecated` and migration guides.
- **Do not automatically make all deprecation warnings hard errors** if projects need a transition window; track and schedule per support policy.
- `jdeprscan` helps scan bytecode for **deprecated JDK APIs**, yet **cannot replace** checking third-party library annotations and runtime tests.

### 14.4. Building the New API page in release pipelines

When releasing library version **1.4**:

1. Diff **1.3 → 1.4** to find new classes/methods/fields/constructors.
2. Add **`@since 1.4`** on those public API elements.
3. Add `@Deprecated(since="1.4")` and `@deprecated` text on newly deprecated APIs.
4. Generate docs with `--since 1.2,1.3,1.4` or the desired release list.
5. Verify the **New API page** lists 1.4 additions and the **Deprecated API page** lists APIs newly deprecated in 1.4.
6. Review `@version` content if used; it reflects the **current version**, not `@since`.
7. Publish artifacts and docs from the same commit/release tag alongside release notes and migration guides.

## 15. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Bumping every `@since` to the current build version | Users think old APIs just appeared | Keep the **first release publishing** the element |
| Writing `@since 23` on library 1.0 just because JDK 23 is used | Mixes **library release** and **Java release** | Use the published API's own version namespace |
| Adding a new method in library 1.5 without Since | Unclear which version introduced the method | Put `@since 1.5` on that member |
| Using `@since` to indicate deprecation | Readers confuse introduction with deprecation | `@Deprecated(since=...)` + `@deprecated` |
| Omitting `@Deprecated` annotation, writing only `/// @deprecated` | Modern Markdown doclet may ignore the deprecation tag | Add the annotation **and** write the Javadoc tag |
| Writing `@Deprecated(since="1.0")` when deprecated in 1.3 | Inaccurate deprecation history | Use `since="1.3"`, keep `@since 1.0` |
| Seeing `forRemoval=true` and writing it will definitely vanish in 2.1 | Annotation does not specify removal version | Cite published release notes/migration schedule |
| Seeing `forRemoval=false` and promising API will never be removed | No current removal intent is not a permanent guarantee | State support policy accurately |
| Seeing `Gatherers` Since 22 on Java 23 and claiming stable since 22 | Missed the **Preview API** label | Read exact Javadoc/JEP; state final since Java 24 |
| Passing `--enable-preview` for Java 25 Gatherers due to Java 23 article | Unneeded leftover preview configuration | Use JDK 24+ final API |
| Seeing Vector API in JDK 27 and calling it final | Overlooked **`jdk.incubator.vector`** module | Mark incubating with module/JDK constraints |
| Writing `@since 1.2.0` while CI uses `--since 1.2` | New API page fails to match | Standardize exact release string |
| Confusing `javadoc --version` with `-version` | Missing Version section or no docs generated | `--version` prints tool; `-version` renders `@version` |
| Using `-nosince` to hide a wrong Since | Users lose compatibility data | Fix `@since` per release history |
| `@deprecated` lacks a replacement link | Users lack a migration path | Add `{@link}` and replacement behavior guidance |
| Disabling `-Xdoclint` to mask invalid tags | Broken links and missing metadata in HTML/docs | Fix source errors; narrow checks only with clear reason |
| Describing a "removed" API as still callable | Users hit compile errors on newer JDKs | Point to historical docs and migration guide |

## 16. Self-check exercises

### Exercise 1 — Distinguishing debut date from deprecation date

`parseLegacy(String)` debuted in library **1.0** and was deprecated in **1.5**. What should be written? **`@since 1.0`** on the method Javadoc, **`@Deprecated(since="1.5", forRemoval=false)`** if no concrete removal plan exists, plus **`@deprecated`** with replacement guidance.

### Exercise 2 — New API in an existing class

Class `Parser` existed in **1.0**; overload `parse(String, Locale)` was added in **1.4**. The new overload needs **`@since 1.4`**, rather than inheriting the class's debut milestone.

### Exercise 3 — Preview vs final

JDK 23 Javadoc for `Gatherers` says **Since 22** with **Preview API**. When did this API become final? **Java 24, JEP 485**. On JDK 24+, `Gatherers` Javadoc displays **Since 24**.

### Exercise 4 — The `forRemoval` message

Does `@Deprecated(since="2.0", forRemoval=true)` assert the API **will be deleted in 2.1**? **No**. It signals intent to remove in a future release; exact timelines require separate release sources.

### Exercise 5 — Reading Javadoc flags

Why does `javadoc --since 1.2` omit an element tagged `@since 1.2.0` from the New API page? Because **the strings do not match exactly**.

### Exercise 6 — Markdown deprecated tag

Is writing `/// @deprecated ...` without an annotation on a method enough to declare deprecation under the current standard doclet? **No**. Attach `@Deprecated` and document `@deprecated`.

### Exercise 7 — Incubator status

Should an API in module `jdk.incubator.vector` in Java 27 be described as "final because it has `@since`"? **No**. Check module banners, JEPs, and incubator status.

### Exercise 8 — History vs source

If a class sat in the repository from a 2022 commit yet was only published as **supported public API** in library release **1.4**, what should `@since` reflect? **The first release publishing it as public API**, not the internal commit date.

### Pre-publish review checklist

- [ ] `@since` records the **first release publishing** the API element in the right namespace.
- [ ] Module/package/top-level types carry `@since`; members added later carry their own tags.
- [ ] `@since` is never bumped for bugfixes, implementation-only refactors, or JDK compiler upgrades.
- [ ] `@version` (if used) reflects the **current version**, never replacing `@since`.
- [ ] When deprecated, attach **`@Deprecated(since,forRemoval)`** and write **`@deprecated`** with a replacement link.
- [ ] Never use the deprecation annotation to indicate preview/incubator status.
- [ ] Read **Javadoc/JEPs of the current release** before stating an API is final or preview.
- [ ] `--since` in CI and `@since` in source follow the same version string format.
- [ ] Generate and inspect **New API/Deprecated API** pages.
- [ ] Run DocLint alongside API compatibility/diff tests, not syntax checks alone.
- [ ] Maintain migration guides for removed APIs and behavioral differences of replacements.
- [ ] Use a vendor-supported JDK for new production, even when exercises reproduce JDK 23.

## 17. Official documentation still applicable

1. [Oracle Java 23 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): `@since` syntax, Java Platform API specification semantics, `@deprecated`, `@version`, and block-tag placement.
2. [Oracle Java 25 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): `@since` guidance for modules/packages/types/members, covariant return type changes, `@deprecated` inside **Markdown `///`**, and keeping the first `@since` simple.
3. [Oracle Java 25 — The `javadoc` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `--since`, `--since-label`, `-version`, `-nosince`, `-Xdoclint`, and `-Werror`.
4. [Oracle Java 23 — The `javadoc` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): New API/Deprecated API options also available in JDK 23.
5. [Oracle — Java SE 25 `java.lang.Deprecated`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Deprecated.html): `since` as **deprecation time**, `forRemoval` as removal intent, and recommendation for Javadoc replacements.
6. [Oracle — Java 25 Core Libraries Developer Guide](https://docs.oracle.com/en/java/javase/25/core/java-core-libraries-developer-guide.pdf): chapter *How to Deprecate APIs*, marking and explaining replacements.
7. [Oracle — JDK 23 `Gatherers` Javadoc](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/stream/Gatherers.html): API page displaying **Preview API**, **Since 22**.
8. [Oracle — JDK 24 `Gatherers` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) and [JDK 25 `Gatherers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): **final** API, **Since 24**.
9. [OpenJDK — JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) and [JEP 485: Stream Gatherers (Final)](https://openjdk.org/jeps/485): explains the preview → final lifecycle.
10. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): `///` official since Java 23, working alongside Javadoc block/inline tags.
11. [Oracle — JDK 25 `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/module-summary.html) and [OpenJDK — JEP 537](https://openjdk.org/jeps/537): contrasts **incubating** with **final** Java SE APIs even on newer JDKs.
12. [Oracle — Java 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): checking preview/incubator status of modern Java features; do not rely on older Javadoc to conclude current status.

**Practical takeaway:** `@since` answers **"when did the API appear?"**. `@Deprecated(since)` answers **"since when was the API discouraged?"**. `forRemoval` answers **"is removal intended?"**. Meanwhile, **final/preview/incubator/removed** must be verified via **API docs/JEPs/release notes for each JDK**, never inferred solely from a Since number.
