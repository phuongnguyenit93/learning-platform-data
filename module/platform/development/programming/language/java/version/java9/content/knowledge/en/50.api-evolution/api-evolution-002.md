# Distinguishing Deprecated Warnings from Removal Warnings in Java 9+

## 1. Two Warning Types Both Say "Do Not Keep Using This API," but Their Severity Differs

When a Java API is marked **deprecated**, developers are warned to migrate to another approach. Starting in **Java 9** (JEP 277 — Enhanced Deprecation), Java clearly distinguishes **two forms** based on the `forRemoval` attribute of the `@Deprecated` annotation:

| Criterion | Ordinary deprecation — `[deprecation]` | Terminal deprecation — `[removal]` |
|---|---|---|
| Marking | `@Deprecated` or `@Deprecated(forRemoval=false)` | `@Deprecated(forRemoval=true)` |
| Meaning | Use of the API is discouraged; at the time of marking there is **no specific intent to remove** the API | The API **is intended to be removed** in a future release |
| `javac` warning kind | Ordinary deprecation warning | Removal warning |
| Corresponding lint | `-Xlint:deprecation` | `-Xlint:removal` |
| Typical `javac` default behavior | May show only a summary **Note** without listing every call site | `removal` is enabled by default; detailed warnings are typically shown |
| Local suppression | `@SuppressWarnings("deprecation")` | `@SuppressWarnings("removal")` |
| Handling priority | Plan replacement; evaluate impact and migration documentation | Higher priority before upgrading the JDK or library version |

**Key point:** Both are **compile-time warnings**, **not automatic compilation errors**. The presence of `[removal]` does not mean the method has already been deleted in the version currently in use. Conversely, a `forRemoval=false` API can still have its status changed in later releases; `false` is not a promise to exist forever.

In a modern Java project, the right way to read them is:

```text
Calling an API marked @Deprecated?
                         |
                  forRemoval ?
                   /         \
               false         true
                 |             |
       [deprecation]         [removal]
       Planned migration     High-priority migration
                 \             /
                  \           /
              Check replacement docs
              + verify JDK compatibility
```

No mechanism in `@Deprecated` automatically redirects calls to the new API. **The development team still has to update the code** and test the replacement behavior.

## 2. The `@Deprecated` Annotation: `since` and `forRemoval`

The `java.lang.Deprecated` annotation has existed for a long time, and gained two attributes `since` and `forRemoval` in **Java 9**. Current syntax:

```java
@Deprecated(since = "17", forRemoval = false)
public static String oldName() {
    return "ordinary";
}

@Deprecated(since = "17", forRemoval = true)
public static String removedSoon() {
    return "terminal";
}
```

These are **two illustrative methods**, not a complete class. Meaning of each attribute:

- `since = "17"`: a string describing **the version when deprecation began**. This is **informational metadata**; `javac` does not automatically schedule API removal based on this string.
- `forRemoval = false`: the **default** value. The API is deprecated, but there is no signal that it is being prepared for removal.
- `forRemoval = true`: signals **intent to remove**. It does not define a date, release, or mandatory deadline; check the vendor's Javadoc and release notes.
- Writing only `@Deprecated` is equivalent in removal status to `forRemoval=false`; the default `since` value is the empty string `""`.

These two attributes **do not alter the runtime execution semantics** of the method on their own. As long as the method still exists, the program can still call it at runtime; the risk materializes later when the API is actually removed or changed.

### Annotation vs. Javadoc Tag

Two notations often appear together, yet **serve different purposes**:

| Syntax | Purpose |
|---|---|
| `@Deprecated(since="17", forRemoval=true)` | Metadata recognized by the compiler, IDEs, and analysis tools; generates warnings on use |
| `@deprecated` (**lowercase d**) inside `/** ... */` | **Documentation** section: why the API is discouraged, what to use instead, and any behavioral differences |

Full example inside a class:

```java
/**
 * @deprecated Since version 17, use {@link #current()} instead.
 *             This method is planned for removal.
 */
@Deprecated(since = "17", forRemoval = true)
public static String removedSoon() {
    return "terminal";
}

public static String current() {
    return "modern";
}
```

This is a **code snippet belonging to a class**. The annotation provides metadata for `javac`, while the Javadoc tag helps readers understand the **migration path**. Do not write `@deprecated` alone and forget the annotation: when `-Xlint:dep-ann` is enabled, `javac` can warn about documented items marked deprecated without `@Deprecated`. Likewise, adding the annotation without explaining the replacement leaves API consumers struggling to fix their code even after seeing the warning.

## 3. Standalone Two-File Java 17+ Example: Emitting Both Warning Categories

To avoid depending on any old JDK API already removed in newer releases, this example uses **a mock API we define ourselves**. Both deprecated methods still work and return clear results.

Create both files **in the same directory**.

**File `LegacyApi.java`:**

```java
public final class LegacyApi {

    private LegacyApi() {}

    /**
     * @deprecated Since version 17, use {@link #modern()}.
     */
    @Deprecated(since = "17")
    public static String oldName() {
        return "ordinary";
    }

    /**
     * @deprecated Since version 17, use {@link #modern()}.
     *             This API is marked for future removal.
     */
    @Deprecated(since = "17", forRemoval = true)
    public static String removedSoon() {
        return "terminal";
    }

    public static String modern() {
        return "modern";
    }
}
```

**File `DeprecationWarningsDemo.java`:**

```java
public final class DeprecationWarningsDemo {

    public static void main(String[] args) {
        System.out.println(LegacyApi.oldName());
        System.out.println(LegacyApi.removedSoon());
        System.out.println(LegacyApi.modern());
    }
}
```

### Run 1: `javac` in Default Mode

```bash
javac --release 17 -encoding UTF-8 LegacyApi.java DeprecationWarningsDemo.java
java DeprecationWarningsDemo
```

**Verified behavior on JDK 24**: `javac` emits **1 `[removal]` warning** at the `LegacyApi.removedSoon()` call; at the same time, it may print a note such as `Note: ... uses or overrides a deprecated API.` and suggest `-Xlint:deprecation` for the `oldName()` call. Details such as file paths, line numbers, or line wrapping in the message may vary across JDKs, operating systems, and build tools.

The program **still runs**. **Exact stdout of the `java` command**:

```text
ordinary
terminal
modern
```

These three lines prove that despite warnings at **compile time**, both methods still execute because they still exist in the version of `LegacyApi` being used. However, that is **not** a reason to keep them long-term in application code.

### Run 2: Requesting Both Categories Explicitly

```bash
javac --release 17 -encoding UTF-8 \
  -Xlint:deprecation -Xlint:removal \
  LegacyApi.java DeprecationWarningsDemo.java
```

On Windows PowerShell, use a single line:

```powershell
javac --release 17 -encoding UTF-8 -Xlint:deprecation -Xlint:removal LegacyApi.java DeprecationWarningsDemo.java
```

With JDK 24 and those exact two files, the **key warning labels** are:

```text
warning: [deprecation] oldName() in LegacyApi has been deprecated
warning: [removal] removedSoon() in LegacyApi has been deprecated and marked for removal
2 warnings
```

This is an **excerpt of the labels and messages**; actual `javac` output may include file names, line positions, caret `^` markers, and spacing. Do not treat these three condensed lines as byte-for-byte full stderr.

### Run 3: Inspecting the Exact Category You Are Investigating

```bash
javac --release 17 -encoding UTF-8 -Xlint:deprecation LegacyApi.java DeprecationWarningsDemo.java
javac --release 17 -encoding UTF-8 -Xlint:removal LegacyApi.java DeprecationWarningsDemo.java
```

- `-Xlint:deprecation` requests detailed output for **ordinary deprecation**. Because removal is enabled by default, the first command may still show **both** warnings; that is normal.
- `-Xlint:removal` requests the **removal** category. It does **not** automatically enable ordinary deprecation.
- To actively disable a category for an entire compilation run, use `-Xlint:-deprecation` or `-Xlint:-removal` (only when you know why you are doing so). The `-` sign goes **before the category name after the colon**.

**Practical takeaway:** When auditing APIs, use both `-Xlint:deprecation` and `-Xlint:removal` so nothing is missed. When assessing JDK upgrade impact, focus on `[removal]` warnings first.

## 4. Why Does Removal Usually Show Up Even Without `-Xlint`?

This is an important distinction when reading build logs:

```text
javac (default configuration)
  │
  ├─ Using @Deprecated(forRemoval=false) API
  │    └─ may receive a summary Note
  │         "Recompile with -Xlint:deprecation for details."
  │
  └─ Using @Deprecated(forRemoval=true) API
       └─ may receive a detailed [removal] warning
          even with default configuration
```

According to current `javac` documentation, **the removal category is among the lint checks enabled by default**. Meanwhile, ordinary deprecation often produces only a summary note unless you request detailed output.

This keeps upcoming API removals from getting buried in a large volume of long-deprecated APIs that are not yet scheduled for deletion.

**Do not measure severity by log text length.** Both kinds should be addressed. Removal has higher priority for version compatibility, but ordinary deprecation can stem from logic or security flaws that the application must fix immediately.

### Distinguishing Warnings from Errors

The example in section 3 compiles successfully despite warnings. However, if your team enables:

```bash
javac --release 17 -encoding UTF-8 -Xlint:deprecation -Xlint:removal -Werror LegacyApi.java DeprecationWarningsDemo.java
```

then `-Werror` instructs the compiler to **treat warnings as errors**, causing **compilation to fail**. This is a **build policy**; having `@Deprecated(forRemoval=true)` alone does not make the compiler automatically forbid using the API.

In Gradle/Maven, compiler plugin or other lint configurations may apply `-Werror` or an equivalent setting. Therefore, check the compiler command line **actually invoked by your build tool** before concluding that a warning became an error because an API was removed.

## 5. Purposeful Suppression: `@SuppressWarnings`

If you **cannot migrate immediately**, you can scope suppression narrowly to the exact method or declaration needed:

| Annotation at Call Site | What Does It Suppress? |
|---|---|
| `@SuppressWarnings("deprecation")` | Ordinary deprecation warnings only |
| `@SuppressWarnings("removal")` | Removal warnings only |
| `@SuppressWarnings({"deprecation", "removal"})` | Both categories |
| `@SuppressWarnings("all")` | Not a reliable substitute for the two keys above; do not rely on it for deprecated APIs |

**Common pitfall:** `@SuppressWarnings("deprecation")` does **not** suppress `[removal]` warnings. Conversely, `@SuppressWarnings("removal")` does **not** suppress ordinary deprecation.

**Standalone example using `LegacyApi` from section 3** (demonstrates suppression only, no `main`):

```java
public final class SuppressionDemo {

    private SuppressionDemo() {}

    @SuppressWarnings("deprecation")
    public static String onlyOrdinarySuppressed() {
        return LegacyApi.oldName() + LegacyApi.removedSoon();
        // Only the [removal] warning at removedSoon() remains.
    }

    @SuppressWarnings("removal")
    public static String onlyRemovalSuppressed() {
        return LegacyApi.oldName() + LegacyApi.removedSoon();
        // Only the [deprecation] warning at oldName() remains
        // if -Xlint:deprecation is enabled.
    }

    @SuppressWarnings({"deprecation", "removal"})
    public static String bothSuppressed() {
        return LegacyApi.oldName() + LegacyApi.removedSoon();
        // Neither warning category is emitted in this method.
    }
}
```

To compile and verify the two remaining warnings:

```bash
javac --release 17 -encoding UTF-8 -Xlint:deprecation -Xlint:removal LegacyApi.java SuppressionDemo.java
```

On JDK 24, this produces **two warnings**: one `[removal]` in `onlyOrdinarySuppressed()` and one `[deprecation]` in `onlyRemovalSuppressed()`. The `bothSuppressed()` method emits neither warning category. These observations were verified with `javac`.

**Proper usage in real projects:**

1. Suppress only when there is a specific reason (plugin compatibility, migration window, or a required API with no suitable replacement yet).
2. Place the annotation on the **narrowest declaration** containing the unmigrated call, rather than an entire module or huge class.
3. Add a comment explaining why the API is temporarily used and the condition for removing the suppression, e.g., "remove after upgrading library X."
4. Create a test or tracking issue to follow up on replacement before upgrading the JDK.
5. **Do not suppress removal by default** just to get a "green" build. That warning may be the only signal that an API disappears in a newer JDK release.

If you do not want per-method suppression, you can disable a warning category for an entire `javac` run via `-Xlint:-...`, but that is a broad, hard-to-control workaround and is not recommended for codebases that need long-term upgrades.

## 6. Deprecation Is Not Removal: Three States to Distinguish

An API can pass through different lifecycle stages:

```text
(1) Normally supported API
            |
            v
(2) Deprecated API
    @Deprecated(forRemoval=false)
    -> consumers are advised to stop calling it
            |
            | the provider MAY decide
            | to mark it forRemoval in the future
            v
(3) API deprecated for removal
    @Deprecated(forRemoval=true)
    -> intended to be removed in a later release
            |
            | a removal release may occur
            v
(4) Actually removed API
    -> declaration/symbol no longer exists
    -> compiling old source may fail
    -> old binaries may hit linkage errors due to missing symbol
```

**Not every deprecated API goes through every step.** Some APIs remain for a very long time; some are marked for removal, yet the removal timeline changes. Do not infer "`since=17`, so JDK 18 will definitely remove it" — `since` is only when deprecation began. Nor should you infer "`forRemoval=true`, so it already cannot run today."

When an API **has actually been removed**, diagnostics shift from warnings to errors such as `cannot find symbol` when compiling code that calls the method, or runtime linkage errors (such as `NoSuchMethodError` for a removed method) when running older binaries against incompatible classes. **Suppressing warnings cannot restore a missing API.**

### Why Understand This Priority Distinction?

- An ordinary deprecation call can affect clarity, design, maintainability, and sometimes security, so you still need to check the reason.
- A `forRemoval=true` call usually poses a **direct compatibility risk** when upgrading the platform or library version.
- Even if an application runs on the current JDK, upgrade success also depends on source code, dependencies, binaries, and the operational environment.

Migration decisions must be based on the **specific API's Javadoc**, migration documentation, and the actual runtime version, not merely on the warning tag.

## 7. How Should Library Authors Mark Deprecation?

If you maintain a Java 17+ library and want to guide users to a new API, coordinate **annotations, Javadoc, and the release plan**.

Example in a configuration/encoding utility class:

```java
import java.nio.charset.StandardCharsets;

public final class TextCodec {

    private TextCodec() {}

    /** Encodes text to UTF-8 in the currently supported way. */
    public static byte[] encodeUtf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    /**
     * @deprecated Since version 17, use {@link #encodeUtf8(String)}.
     *             The old name did not clearly communicate the chosen charset.
     */
    @Deprecated(since = "17", forRemoval = false)
    public static byte[] encode(String text) {
        return encodeUtf8(text);
    }
}
```

This is a **complete, compilable `TextCodec.java` file**. It illustrates a migration policy without requiring learners to use an obsolete JDK API. The `encode` method is a hypothetical example of an old method in a **custom library**, not an actual JDK API name.

When an actual removal plan exists, the library maintainer can update the annotation to:

```java
@Deprecated(since = "17", forRemoval = true)
public static byte[] encode(String text) {
    return encodeUtf8(text);
}
```

This is a **code snippet** illustrating a status change, not an instruction to automatically replace the method in the already-compiled example. When changing `forRemoval`:

- Do not overwrite `since` to the version where `forRemoval` was turned on if the purpose of `since` is to record **when the API was first deprecated**.
- Update Javadoc and release notes to state the intent and migration path.
- Ensure the new API meets real needs; documentation should explain differences in input/output, exceptions, charset, thread safety, etc., if any.
- If the method is actually removed in a later release, that is a separate compatibility change and must be evaluated under the library's versioning policy.

**Do not attach `forRemoval=true` merely to scare users.** It is meaningful metadata for the compiler and analysis tools; it should reflect an actual maintenance plan.

## 8. `@deprecated` in Javadoc and the Deprecated API List

When generating Javadoc for a library, deprecation information can appear in:

- The class/method page: showing the annotation and migration description from the `@deprecated` tag.
- **Deprecated API list**: a summary page of deprecated APIs in the documentation bundle (depending on doclet configuration).
- A dedicated section for APIs **deprecated for removal** when the documentation/doclet groups that status.

Standard current JDK example:
[Deprecated API List — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html).

How to read it:

1. Identify the exact **element name and module/package**, since overloads with the same name can have different deprecation statuses.
2. Check `@Deprecated(forRemoval=...)` or the "deprecated, for removal" note in the JDK version you **plan to upgrade to**.
3. Read ***why*** it was deprecated; not every old method has a 1-to-1 replacement API.
4. Check whether the replacement API differs in behavior, data types, visibility, or exception conditions.
5. Check whether removal has been announced in release notes or migration guides.

**Note:** The JDK 27 Deprecated API page **cannot** substitute for a third-party library's deprecation list. For your libraries, consult each library's own Javadoc, changelog, and semantic-versioning policy.

## 9. Inspection Tools for Modern Codebases

### `javac`: Catching Warnings from Source Code

To audit existing code, the most direct way is compiling with:

```bash
javac -Xlint:deprecation -Xlint:removal MyApplication.java
```

This command is only a **syntax template** assuming you have `MyApplication.java` and appropriate dependencies. For multi-class/multi-module projects, use the project's actual build command and pass both lint options into the compiler configuration, rather than compiling a single source file and assuming no warnings remain.

If project policy requires all warnings to be resolved, you can enable `-Werror` once warnings are under control; the compiler will then return a failure exit code if any warning is emitted.

### `jdeprscan`: Finding Usage of Deprecated Java SE APIs

Modern JDKs include **`jdeprscan`** to analyze **class files, class directories, or JARs** for **Java SE** deprecated APIs. For example:

```bash
jdeprscan path/to/application.jar
jdeprscan --for-removal path/to/application.jar
```

The two commands above are templates where `path/to/application.jar` must be replaced with an **existing JAR along with required dependencies**. The second command reports only Java SE APIs marked for removal. When analyzing against a specific release, the tool also accepts `--release` (supported releases depend on the installed JDK).

**Important limitations:**

- `jdeprscan` **does not report every deprecated API in third-party libraries**. For instance, it will not know about calls to `LegacyApi` from this lesson, because that is a custom class.
- If referenced classes are missing from the classpath, the tool may not analyze completely; add `--class-path`.
- Results depend on **the JDK version running `jdeprscan`** and the set of Java SE APIs known to that version.
- `jdeprscan` is a supplementary tool; it does not replace compilation checks, runtime testing, or compiler warning analysis for non-Java-SE dependencies.

### IDEs and CI/CD

IDEs typically strike through or highlight deprecated APIs and display `forRemoval` details. However, when CI uses a different JDK than a developer's machine, the set of deprecated JDK APIs can differ. Therefore:

1. Pin or explicitly document the target JDK version of the build/CI.
2. Enable detailed lint reporting for both categories.
3. Triage by risk: prioritize imminent removals, and keep ordinary deprecations on a planned schedule.
4. Verify migration paths with tests; do not merely edit code to silence warnings.
5. When upgrading the JDK or updating dependencies, rerun the compiler warning scan and tests in a realistic environment.

## 10. Common Misunderstandings When Reading Warnings

| Situation | Correct Understanding and Action |
| --- | --- |
| "Compilation shows `[removal]`, meaning the API can no longer be used today." | False. The API usually still exists in the version being compiled against; the warning signals intent to remove in the future. |
| "`forRemoval=false` guarantees Java will never delete it." | False. It reflects the status at the time of marking; it may change in a later release. |
| "`since="17"` means it will be removed in Java 17." | False. `since` is the version when **deprecation started**, not a removal deadline. |
| "`@SuppressWarnings("deprecation")` blocks all deprecated warnings." | False. It does not block `[removal]`; use the `"removal"` key for that category. |
| "Once warnings are suppressed, it will run on a new JDK." | False. Suppression does not bring back removed APIs or resolve behavioral changes. |
| "Default `javac` shows no warnings, so the code uses no deprecated APIs." | False. Ordinary deprecation may be reported only as a `Note`; enable `-Xlint:deprecation`. |
| "A removal warning is always more security-critical than any ordinary deprecation warning." | Not guaranteed. Removal indicates compatibility risk, whereas ordinary deprecation can warn about safety or design flaws. |
| "Just adding `@deprecated` in Javadoc always makes the compiler emit a removal warning." | False. You need the `@Deprecated(forRemoval=true)` annotation; the Javadoc tag only provides documentation. |
| "Enabling `-Xlint:dep-ann` is the same as `-Xlint:deprecation`." | False. `dep-ann` checks for Javadoc tags missing the annotation; `deprecation` warns on **calls** to ordinarily deprecated APIs. |
| "`-Werror` is a feature specific to removal." | False. `-Werror` turns **every warning emitted by the compiler** into a build error. |
| "`jdeprscan` reports all deprecated Maven libraries." | False. It focuses on Java SE deprecated APIs; check external libraries using the compiler, IDE, and third-party documentation. |
| "Removing a method will only cause users to get a `[removal]` warning." | False. Once a method is actually gone, source code hits symbol errors and older binaries hit runtime linkage errors. |

## 11. Priority-Based Migration Strategy

Suppose a build surfaces dozens of deprecation warnings; do not simply silence them all to clean up the logs. A practical workflow:

**Step 1 — Inventory.** Run the build on the target JDK with `-Xlint:deprecation -Xlint:removal`; record the file, method, warning category, replacement API, and current JDK/dependency versions.

**Step 2 — Prioritize removal.** For `[removal]`, read the vendor's documentation for planned removal releases. If upgrading the JDK, check whether the API still exists in the target version. If it is already gone, suppression cannot help.

**Step 3 — Analyze replacement semantics.** Replace old calls with the recommended API; check differences in exceptions, charset, return objects, visibility, resource handling, or concurrency. Do not assume renaming a method is enough.

**Step 4 — Test.** Run unit tests, integration tests, and multi-JDK tests if the product supports multiple versions. For libraries, verify source and binary compatibility according to release policy.

**Step 5 — Address ordinary deprecation.** Gradually fix remaining ordinarily deprecated APIs and document cases that cannot be replaced yet.

**Step 6 — Suppress minimally if unavoidable.** Suppress only where justified and reviewed, never project-wide. Plan to remove suppressions before major upgrades.

**Step 7 — Prevent regressions.** Use lint in CI to detect newly introduced deprecated calls; depending on scale, consider `-Werror` on modules that have been cleaned up.

**Why shouldn't you look for "removal in the very next JDK" solely from `forRemoval`?** Because `@Deprecated` does not carry an expected-removal-version metadata field. That comes from release/policy information outside the annotation. Not having a fixed date does not diminish the priority value of a removal warning.

## 12. Self-Check Questions

1. **If two methods both carry `@Deprecated`, does the compiler always report them identically?** No; `forRemoval=false` produces ordinary deprecation, while `forRemoval=true` produces a removal warning.
2. **What is the default value of `forRemoval`?** `false`.
3. **If `@Deprecated(since="17", forRemoval=true)` is present, is the API guaranteed to be removed in Java 18?** No. `since` records when deprecation started; `forRemoval` sets no deadline.
4. **What should you use to display both warning categories in full?** `javac -Xlint:deprecation -Xlint:removal`.
5. **Is it strange to see `[removal]` without `-Xlint:deprecation`?** No. The removal category is typically enabled by default in `javac`.
6. **How do you suppress only removal on a single method?** Put `@SuppressWarnings("removal")` directly on that method, with a reason comment as needed.
7. **Does `@SuppressWarnings("deprecation")` turn off removal warnings?** No.
8. **How do `@deprecated` and `@Deprecated` differ?** The lowercase tag is Javadoc documentation; the capitalized annotation is metadata for the compiler and tooling.
9. **If an API has actually been removed, will warning suppression allow compilation to succeed?** No. Once the symbol is gone, you must change the code or use a compatible dependency version.
10. **Does `jdeprscan` detect all custom deprecated APIs in your project?** No; its focus is Java SE deprecated APIs.
11. **What happens when `-Werror` is used?** Warnings emitted by `javac` cause the build to fail, not just removal warnings.
12. **Why should you read the replacement API's documentation?** Because the new method may differ in semantics and testing requirements, not merely in name.

## Applicable Official Documentation

- [Java SE 27: `java.lang.Deprecated` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Deprecated.html)
- [The javac Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Notifications and Warnings — Java Core Libraries (JDK 25)](https://docs.oracle.com/en/java/javase/25/core/notifications-and-warnings.html)
- [Deprecated API List — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html)
- [How to Deprecate APIs — Oracle Java Core Libraries](https://docs.oracle.com/en/java/javase/21/core/how-deprecate-apis.html)
- [The jdeprscan Command — JDK 21 (applicable on current JDKs)](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeprscan.html)
- [JEP 277 — Enhanced Deprecation](https://openjdk.org/jeps/277)
