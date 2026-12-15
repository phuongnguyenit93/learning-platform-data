# Replacement Information in `@deprecated` Documentation: API Migration Guidance (Java 9+)

## 1. Objectives

When a Java API is no longer the recommended choice, library authors need to help users **know exactly which API to use instead, since which version, what behavioral differences exist, and when to migrate**. Java provides two complementary mechanisms:

- The `@Deprecated` annotation to mark the API element for compilers, IDEs, and analysis tools.
- The **`@deprecated` Javadoc block tag** (lowercase **d**) to place **the reason and replacement instructions** into the HTML documentation generated from source code.

Since Java 9, the annotation has had two attributes, `since` and `forRemoval`. They remain the standard way to express deprecation status in modern Java. This lesson uses JDK 17+ for illustration; the examples have been verified with JDK 24. The focus is on **how to write migration documentation for actively maintained code**, rather than covering obsolete techniques or APIs.

After this lesson, you will be able to:

1. Distinguish the `@Deprecated` annotation, the Javadoc `@deprecated` tag, `@since`, and `{@link}` links.
2. Write a deprecation notice containing **version, replacement API, and concrete action**.
3. Use `@Deprecated(since = "…", forRemoval = …)` in alignment with the library's plan.
4. Create direct links from an old method to a new method in Javadoc pages.
5. Inspect `javac` warnings and the Standard Doclet's `deprecated-list.html` page.
6. Guide migration when the new API is not fully equivalent in parameters, results, or behavior.
7. Establish a consistent deprecation process without inadvertently breaking existing users.

## 2. Concept: Deprecation Is Not API Removal

**Deprecated** means an API element may still exist and function, yet is **no longer recommended for new code**. Reasons may include a confusing name, an improved design, an API flaw that cannot be fixed while preserving compatibility, or required behavioral/security changes.

A typical lifecycle:

```text
Current API
    |
    | a suitable replacement API appears
    v
Old API marked @Deprecated + guidance in @deprecated
    |
    | consumers update code, test, and redeploy
    v
Consumers move to new API
    |
    | if the library announced a removal plan
    v
Old API may be removed in a future release
```

Not every deprecated API is scheduled for removal. The annotation attribute `forRemoval=false` (default) expresses **no current intent to remove**, whereas `forRemoval=true` expresses that **the API is expected/considered for removal in a future release**. Both still require complete replacement guidance.

**Marking an API deprecated does not make the method stop running.** As long as the source or binary still contains the method, calls can continue to execute; tools emit warnings and documentation communicates the risk. Do not infer a "removal date" from `since` alone.

## 3. Annotation and Javadoc Tag: Two Distinct Responsibilities

| Syntax | Where Placed? | Meaning |
| --- | --- | --- |
| `@Deprecated` | Directly before the Java declaration | Metadata telling compiler/IDE/tooling not to use the element |
| `@Deprecated(since = "2.1", forRemoval = false)` | Before the declaration | Indicates the library version when deprecation started and whether removal is planned |
| `@deprecated Since 2.1, use {@link #findByCode(String)}.` | Inside the `/** ... */` comment immediately before the declaration | Explains to humans how to migrate, with a clickable link to the new API |
| `@since 1.0` | Inside the Javadoc comment | Version in which the API **was introduced**, not when it was deprecated |
| `{@link #findByCode(String)}` | Inline in Javadoc | Link to the replacement method in the same class |
| `@see #findByCode(String)` | Inside the Javadoc comment | Adds a related reference under See Also; can be used as a supplement |

In modern Java, **you should provide both the annotation and the Javadoc tag**: the annotation marks the status for the compiler, while the tag gives users a practical solution. Do not merely write the word "Deprecated" in ordinary prose and expect IDEs to recognize it as a deprecated API.

Do not confuse **uppercase vs. lowercase**:

```java
/**
 * @deprecated Since 2.1, use {@link #findByCode(String)}.
 */
@Deprecated(since = "2.1", forRemoval = false)
public static String lookup(String code) {
    return findByCode(code);
}
```

This is an **illustrative snippet** assuming the class already has a `findByCode(String)` method. Complete, compilable code is in section 6.

- `@deprecated`: a block tag written inside a Javadoc comment, not an annotation.
- `@Deprecated`: a Java annotation, not a comment tag.
- `{@link #findByCode(String)}`: an inline tag that resolves to a link to the actual replacement method.

Some legacy traditional Javadoc comments were once recognized as deprecated with `@deprecated` alone, but **do not rely on that as a rule for new code**. Modern Markdown Javadoc syntax also requires the annotation to mark an element as deprecated. Always keep both sources of information aligned.

## 4. Understanding `since`, `forRemoval`, and `@since` Properly

### 4.1. `@Deprecated.since` — When Deprecation Started

```java
@Deprecated(since = "2.1", forRemoval = false)
```

`since = "2.1"` is **the version string in which the library announced the deprecated status**. For self-developed libraries, that is usually the **library's** version, not automatically the Java runtime version. If you maintain a JDK API itself, this number is typically the JDK version.

The `since` value is purely **informational**: the compiler does not compare it against dependency versions to decide whether to delete or block calls. You can set version strings according to your release policy, such as `"2.1"` or `"3.0"`; follow a consistent convention.

### 4.2. `@Deprecated.forRemoval` — Whether Removal Is Planned

| Value | Appropriate Interpretation | Consequences to Consider |
| --- | --- | --- |
| `forRemoval = false` | Should not be used in new code; currently no plan to remove | Users should migrate per instructions; the old API may remain for compatibility |
| `forRemoval = true` | Element is identified as a candidate **likely to be removed** in a future release | Users need to prioritize migration; builds may emit separate removal warnings |

**Do not set `forRemoval = true` just to emit a "stronger" warning** if the library has no corresponding removal plan. Conversely, `false` is not a contract guaranteeing the API will be maintained forever.

The compiler provides warnings for deprecation and deprecation-for-removal; `-Xlint:deprecation` and `-Xlint:removal` help inspect both warning categories during compilation. If the project uses `-Werror`, establish a migration process before warnings break the build.

### 4.3. `@since` — When the API Appeared

`@since` in Javadoc has a different meaning from `@Deprecated.since`:

```java
/**
 * Looks up an item by product code.
 * @since 2.1
 */
public static String findByCode(String code) {
    return "item:" + code;
}
```

This illustrative snippet would need `@param`/`@return` added when generating docs with doclint rules enabled for methods. Here `@since 2.1` means **the new method has been available since version 2.1**; it does not mean it is deprecated. Conversely, `@Deprecated(since="2.1")` on the old method means **the old method has been marked deprecated since 2.1**.

When writing a migration guide, tell users **the minimum library version that provides the replacement API**, especially if they have not upgraded the dependency yet.

## 5. Writing Actionable `@deprecated` Content

According to Standard Doclet guidelines, **the first sentence of a `@deprecated` section should state since when the element has been deprecated and what to use instead**. That first sentence is typically extracted into summaries and deprecated API lists. Subsequent sentences can state the reason and behavioral differences.

A helpful notice answers these questions:

- **When?** For example, "Since 2.1."
- **With what?** Specify the exact class/method/signature, preferring a clickable `{@link}`.
- **How?** If the old and new APIs differ in parameters or return types, include conversion rules.
- **Why?** Briefly explain if it helps users avoid repeating design mistakes.
- **What risks?** If semantics, exceptions, timezone, null handling, thread safety, or security contracts change, state them explicitly.
- **Removal milestone?** Mention only when there is an official version commitment/plan; do not infer it from `forRemoval`.

Example of a helpful notice:

```java
/**
 * Looks up using the previous method name.
 *
 * @param code item code
 * @return test result string
 * @deprecated Since 2.1, use {@link #findByCode(String)}.
 *             This method temporarily forwards to the replacement API.
 */
@Deprecated(since = "2.1", forRemoval = false)
public static String lookup(String code) {
    return findByCode(code);
}
```

Here, the opening text specifies both **the version and the replacement target**. The `{@link #findByCode(String)}` reference points to the method in the same class with a `String` parameter; the Doclet resolves parameter types when generating HTML.

### 5.1. Linking to an API in Another Class

If the new method resides in another class, use a sufficiently qualified name for the Doclet to resolve, for example:

```java
/**
 * @deprecated Since 3.0, see
 *             {@link com.example.api.ProductCatalog#findByCode(String)}.
 */
```

This is an **illustrative Javadoc snippet** that must be attached to a valid Java declaration. If the type resides in another module, appropriate dependencies must be present for `javadoc` to resolve the link; if the target documentation lies outside the current doc set, configure external API documentation links (`-link`) in the project build. Do not merely write the method name as plain text when a verifiable link can be created.

### 5.2. When There Is No One-to-One Replacement

Do not invent a replacement method if none actually exists. Instead of writing a vague "Use new API," describe:

- The new approach suitable for still-supported needs.
- Cases that are no longer supported, and why.
- If multiple steps are required, the call order, data conversions, and library version prerequisites.
- A stable migration guide page or architecture document explaining the details.

Example phrasing suitable for `@deprecated` when there is no equivalent one-to-one replacement method:

> Since 3.0, this synchronous API is no longer recommended; use the asynchronous workflow described in the version 3.0 upgrade guide. There is no one-to-one equivalent replacement method.

The sentence above is a **phrasing template**, not a description of a real API.

## 6. Complete Java 17+ Example: Old Method and Replacement Method

This example contains two compilable, runnable Java files. A lookup API introduces a new method `findByCode`; the `lookup` method is kept as a forwarding wrapper to give users time to migrate. This pattern is appropriate when **both methods genuinely share the same behavior**.

### 6.1. Directory Structure

```text
api-deprecation-demo/
└── src/
    └── com/
        └── example/
            ├── api/
            │   └── ProductCatalog.java
            └── app/
                └── Demo.java
```

### 6.2. `src/com/example/api/ProductCatalog.java`

```java
package com.example.api;

/**
 * API for looking up products by code.
 *
 * @since 1.0
 */
public final class ProductCatalog {
    private ProductCatalog() {}

    /**
     * Looks up an item by code.
     *
     * @param code item code
     * @return test result string
     * @since 2.1
     */
    public static String findByCode(String code) {
        return "item:" + code;
    }

    /**
     * Looks up using the previous method name.
     *
     * @param code item code
     * @return test result string
     * @deprecated Since 2.1, use {@link #findByCode(String)}.
     *             This method temporarily forwards to the replacement API.
     */
    @Deprecated(since = "2.1", forRemoval = false)
    public static String lookup(String code) {
        return findByCode(code);
    }
}
```

Note the two version lines:

- `@since 1.0` on the class states the class has existed since 1.0.
- `@since 2.1` on `findByCode` states the replacement API became available in 2.1.
- `@Deprecated(since="2.1")` on `lookup` states that method has been deprecated since 2.1.
- `@deprecated Since 2.1, use...` explains in human-readable language and creates a real link.

The annotation sits **between the doc comment and the declaration**; the compiler sees the metadata, and the Doclet sees both the annotation and the tag. The body of `lookup` calls `findByCode`, ensuring identical results in the example. In real APIs, use a wrapper only when the old behavior can be safely preserved.

### 6.3. `src/com/example/app/Demo.java`

```java
package com.example.app;

import com.example.api.ProductCatalog;

public class Demo {
    public static void main(String[] args) {
        String current = ProductCatalog.findByCode("A-12");
        String previous = ProductCatalog.lookup("A-12");
        System.out.println("current=" + current);
        System.out.println("previous=" + previous);
        System.out.println("equal=" + current.equals(previous));
    }
}
```

`Demo` calls the old method **intentionally** to demonstrate the compiler warning. Real application code should call `findByCode` and should not keep `lookup` calls after completing migration.

### 6.4. Compiling, Running, and Generating Javadoc

From the `api-deprecation-demo` root directory:

```bash
javac -encoding UTF-8 -Xlint:deprecation -d classes src/com/example/api/ProductCatalog.java src/com/example/app/Demo.java
java -cp classes com.example.app.Demo
javadoc -quiet -Xdoclint:all -encoding UTF-8 -charset UTF-8 -d docs src/com/example/api/ProductCatalog.java
```

The `javac` command succeeds and emits **one warning** because `Demo` calls a deprecated API. Core message excerpt, excluding machine-dependent paths and source locations:

```text
warning: [deprecation] lookup(String) in ProductCatalog has been deprecated
1 warning
```

**Exact `java` stdout:**

```text
current=item:A-12
previous=item:A-12
equal=true
```

The `javadoc` command generates HTML successfully with exit code 0 on JDK 24 under `-Xdoclint:all`. The output directory contains:

```text
docs/
├── index.html
├── deprecated-list.html
└── com/
    └── example/
        └── api/
            └── ProductCatalog.html
```

In `deprecated-list.html`, `ProductCatalog.lookup(String)` appears along with the guidance pointing to `findByCode(String)`; the `ProductCatalog.html` page marks `lookup` as Deprecated and contains the `{@link}` hyperlink pointing to the current method. You should not and do not need to edit the generated HTML; the source of truth is the Javadoc comments and annotations.

**Scope of test results:** Warnings may include file names, line numbers, and wording that vary across JDKs/compilers; only the Java program's stdout is fixed in this example. Detailed locations/organization of generated HTML files may also vary by doclet version.

## 7. How Does Javadoc Display Deprecation Information?

With the modern Standard Doclet, when an element is marked `@Deprecated`:

1. The class page displays a **Deprecated** section or label for the corresponding element.
2. The `@deprecated` content is placed prominently before the main description of the element.
3. The first sentence of the deprecation notice may appear in summaries and lists.
4. The **`deprecated-list.html`** page lists all deprecated APIs in the generated documentation set.
5. `{@link}` is rendered into a hyperlink to the replacement declaration if the Doclet can resolve it.

When `forRemoval=true`, documentation can display a "for removal" notice, distinguishing its warning level from cases with no immediate intent to remove. This is metadata about intent, **not** an automatic deletion schedule.

### 7.1. Manual Verification

After running the commands in section 6:

- Open `docs/index.html` in a browser and locate the **Deprecated** item in the navigation bar.
- Open `docs/deprecated-list.html` and locate `lookup(String)`.
- Click the element name to jump to the `ProductCatalog` page and the corresponding deprecated section.
- Click the `findByCode(String)` link in the description; verify it navigates to the exact new method.
- Verify the message states **"Since 2.1"** and explains why the wrapper remains.
- Verify `findByCode` is **not** marked deprecated.

Do not judge documentation quality merely by whether `deprecated-list.html` exists. An index page can still exist yet **omit the expected entry** if the method is outside the exported API set or if the annotation/comment is misplaced.

### 7.2. When `javadoc` Generates Documentation for Modules

If a library uses Java modules (`module-info.java`), the workflow is similar: declare classes and members normally inside the module, then run `javadoc --module-source-path ... --module ...` to generate docs. Any element to deprecate still needs the appropriate annotation and comment. Generated docs include only the API scope selected by the build, so make sure the target modules/packages are included.

Deprecation notices belong **on the declaration that needs migration**; placing a note solely on the module overview page is not enough for the compiler to emit warnings when consumers call a specific member.

## 8. Migration When the New API Has Different Behavior

In section 6 both methods returned the same value, but many real projects involve contract changes. In those cases, advice like "rename the method" is insufficient.

| Type of Change | Information to Write in `@deprecated` / Migration Guide | Tests Consumers Need to Run |
| --- | --- | --- |
| Rename, same parameters and behavior | Point `{@link}` to the new method, confirm equivalence | Input/output comparison, exceptions |
| Parameter type change | State how to convert data and null/default rules | Boundary cases, null, validation |
| Return type change | Explain how to extract needed data and handle error states | Conversion and error-handling tests |
| Checked exception change | List new or removed exceptions and when they occur | Success cases and failure cases |
| Threading model change or switch to async | Explain invocation mechanism, await/callback, lifecycle | Concurrency, task cancellation, timeouts |
| Timezone/charset/unit change | State exact units and conversion rules | Unicode input, timezones, precision |
| Security change | Reason for dropping old API, safe new configuration | Security and compatibility tests |
| No equivalent replacement | State unsupported behavior and alternative implementation path | Replacement business-function tests |

A valuable deprecation is **an actionable guide**, not merely a warning label. If too many changes exist to explain in a single tag, write a concise paragraph with a `{@link}` to the successor API and point to a versioned migration guide with a stable URL.

### 8.1. Example Phrasing When Semantics Change

Hypothetical scenario: an old method took a duration as a `long` without specifying units; the new method takes `Duration`. Guidance should state:

> Since 3.0, use the new method accepting `Duration`; convert legacy values (milliseconds) with `Duration.ofMillis(...)`. Negative values are rejected by the new API.

This is a **documentation phrasing example**, not a description of a standard Java API. It gives users vital details about units and behavior instead of merely naming the method.

### 8.2. Marking Before Removal

An applicable release process:

1. Deliver a stable, tested, documented replacement API usable on the target library version.
2. Mark the old API with both `@Deprecated` and `@deprecated`, specifying the version and migration target.
3. Retain a wrapper/adapter when needed and safely maintainable, or document direct migration if semantics changed.
4. Run CI with `-Xlint:deprecation` to detect places where the library/app still calls the old API.
5. Communicate genuine intent to remove before setting `forRemoval=true`; state version milestones if policy exists.
6. Remove the API only in accordance with the project's compatibility and versioning policy, accompanied by upgrade notes.

Do not assume a deprecated API can be safely deleted simply because the library's own unit tests pass. Consider third-party libraries, un-upgraded users, and binary/source compatibility constraints.

## 9. Compiler Warnings: Detecting and Handling Sensibly

### 9.1. `-Xlint:deprecation`

Used to show detailed warnings when code calls deprecated elements:

```bash
javac -Xlint:deprecation -encoding UTF-8 -d classes src/com/example/api/ProductCatalog.java src/com/example/app/Demo.java
```

In the command above, the warning appears in `Demo.java` because that class **uses** `lookup(String)` from another class. The compiler does not rewrite calls to `findByCode`; developers must update the code and run tests.

### 9.2. `-Xlint:removal`

When `@Deprecated(forRemoval = true)` is intentionally used, the compiler emits warnings under the **removal** category. This category should be evaluated early because the API may cease to exist after a version upgrade.

However, removal intent in the annotation **does not specify which exact version will remove it**. Precise tracking requires the library's own release notes or migration guide.

### 9.3. Do Not Abuse `@SuppressWarnings`

Java lets you suppress deprecation warnings in code that has been analyzed with accepted risk:

```java
@SuppressWarnings("deprecation")
static String temporaryAdapter(String code) {
    return ProductCatalog.lookup(code);
}
```

This is an **illustrative snippet**, assuming `ProductCatalog` is imported and the method sits inside a valid class. It only **hides the warning**; it does not fix compatibility issues or make the old API a recommended choice. When used temporarily inside an adapter, document the reason, planned removal date/version, and cover it with tests. Do not slap `@SuppressWarnings("deprecation")` across an entire project just to turn a build "green."

For removal warnings, the relevant suppression key is `"removal"`; hiding the warning still does not guarantee the API exists in future runtimes or libraries.

## 10. Testing Documentation in CI

To prevent deprecations from being correct only on paper, verify:

| Check | Expectation |
| --- | --- |
| Java source compile | Both new and old APIs (if still supported) compile without errors |
| `javac -Xlint:deprecation` on mock client | Warning appears when calling the old method; disappears when switched to the new one |
| `javadoc -Xdoclint:all` | HTML generates successfully with no broken links or syntax errors |
| `deprecated-list.html` page | Old method appears with exact name and signature |
| `{@link}` hyperlinks | Clickable and resolve to the actual replacement API |
| `since` and removal status | Match the library's release policy |
| Replacement API | Has `@param`, `@return`, `@throws` (if applicable), and enough explanation to implement |
| Temporarily retained old API | Adapter preserves promised behavior, covered by transition tests |
| Migrated client | No remaining deprecation warnings outside reviewed adapters |
| Multi-module documentation | Exported modules/packages are included in the Javadoc build scope |

Do not try to snapshot raw HTML across two JDK versions. The Standard Doclet can change CSS/HTML structure while keeping content accurate. Checking that elements appear, messages are accurate, and links resolve to the right API are far more valuable criteria.

When documentation spans multiple languages, remember to use UTF-8 for source files and HTML output. Diacritics and non-ASCII text in `@deprecated` must render properly, while links to Java identifiers must resolve exact type names and signatures.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding only `@Deprecated`, without `@deprecated` | Users see a warning but do not know what to do | Add an opening sentence stating version and `{@link}` to replacement |
| Adding only `@deprecated` and omitting the annotation | Metadata for compiler/IDE is inconsistent; particularly unsuitable for modern Markdown Javadoc | Use both annotation and tag together |
| Confusing `@since` with `@Deprecated.since` | Incorrect API history | `@since` = introduced; annotation `since` = deprecation started |
| Writing "Use new API" | Readers do not know the specific method/signature | Provide `{@link #newMethod(String)}` or exact migration instructions |
| Linking to a nonexistent method or one not on Javadoc classpath | Doclet errors or broken links | Check signature, module dependencies, and `javadoc` configuration |
| Setting `forRemoval=true` with no real intent to delete | Causes false alarms and unnecessary migration churn | Set removal status according to release policy |
| Treating `forRemoval=false` as a permanent retention guarantee | Users develop wrong compatibility expectations | State versioning/release policy explicitly outside the annotation |
| Migrating by simple rename when semantics differ | Bugs in null handling, timing, exceptions, units, or security | Document mapping and test thoroughly |
| Editing generated HTML directly | Next build overwrites it; source lacks the info | Edit source comments and annotations, then rerun `javadoc` |
| Marking the new API deprecated via copy/paste | Users lose a clear migration path | Verify annotations/tags are placed on the right elements |
| Applying `@SuppressWarnings` broadly | Masks call sites needing migration | Suppress narrowly with justification, continue migration |
| Deleting an API in the very next release unannounced | Breaks source/binary compatibility for users | Follow deprecation workflow, changelog, compatibility, and release policy |

## 12. Practice Exercises

1. Create both files from section 6 and run `javac`, `java`, and `javadoc`. Verify the warning for `lookup`, `Demo` stdout, and `deprecated-list.html`.
2. Update `Demo` to call only `findByCode`, then recompile. The deprecation warning for the old call should disappear.
3. On the Javadoc page, click the link from `lookup` to `findByCode`. If it fails to land on the right place, inspect the signature in `{@link}`.
4. Experiment with `@Deprecated(since = "2.2", forRemoval = false)` in a test copy; update the `@deprecated` text accordingly and explain why both places must stay consistent.
5. Draft a notice for a case where the replacement accepts different parameters or throws a new exception. Include an appropriate before/after migration snippet.
6. Build a review checklist ensuring deprecation markers across source, Javadoc, release notes, and CI do not contradict each other.

Do not apply `forRemoval=true` on a real project's API solely for practice; use an isolated sandbox and follow release policy when deciding that status.

## 13. Review Questions

**1.** Are `@Deprecated(since = "2.1")` and `@since 2.1` the same?

**2.** In `@deprecated`, what minimum information should the first sentence contain?

**3.** Why should you use `{@link #findByCode(String)}` instead of writing the method name as plain text?

**4.** Does `forRemoval=true` mean the compiler automatically deletes the method in version 2.2?

**5.** If the new method has a different parameter order, is writing "use newMethod" enough?

**6.** Users can still call the old API and the program works. Why migrate anyway?

**Suggested answers:** (1) No: `@Deprecated.since` gives when deprecation began, `@since` gives when it appeared; (2) deprecation version and replacement; (3) the link is checked by the Doclet and navigates directly to the target declaration; (4) no, it only signals the API may be removed in a future release; (5) no, you must describe parameter mapping and semantic differences; (6) to avoid accumulating warnings, improve design, and reduce compatibility or future removal risks.

## 14. Official References

- [Oracle JDK 25 — Documentation Comment Specification: @deprecated](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html)
- [Oracle JDK 25 — How to Deprecate APIs (Core Libraries Developer Guide)](https://docs.oracle.com/en/java/javase/25/core/java-core-libraries-developer-guide.pdf)
- [Oracle Java SE 25 API — Deprecated annotation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Deprecated.html)
- [Oracle JDK 25 — javadoc command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html)
- [Oracle JDK 25 — javac command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)

A good `@deprecated` notice enables readers to **migrate**, rather than merely telling them the old API "should not be used." Maintain accurate annotation status, state the version and replacement in the first sentence, provide verifiable Javadoc links, and document a clear migration contract whenever new behavior differs from the old.
