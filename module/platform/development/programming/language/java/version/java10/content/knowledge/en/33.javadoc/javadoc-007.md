# Javadoc `--override-methods`: Distinguishing `summary` and `detail` Modes (Java 10+)

## 1. Lesson Objectives

When generating Java API documentation, a subclass may **override** many methods from a superclass or interface. Not every override changes the **API contract**: some methods only optimize the implementation while keeping the meaning unchanged, whereas others add distinct behavior or conditions that readers need to see clearly.

Javadoc provides a standard option in the **standard doclet**:

```bash
javadoc --override-methods detail ...
javadoc --override-methods summary ...
```

The two modes control **how overridden methods are presented** on the generated HTML documentation page.

- `detail`: presents overridden methods in the **details section** of the class, including many methods that do not change description or contract. **This is the default**.
- `summary`: allows **collapsing overrides that do not change the API specification** into the overview/inherited-method presentation, keeping subclass pages less repetitive. **Overrides with their own specification can still appear in Method Details**.
- This option changes only the **documentation output of the standard doclet**; it **does not** modify source code, alter runtime dispatch, remove methods from `.class` files, or turn overriding into mere inheritance.
- `summary` **does not** mean "generate only a summary page and drop all detail sections"; `detail` likewise **does not** mean "document private methods too".

This usage is **still documented in Oracle JDK 25 and runnable on JDK 24**. The hands-on exercise includes complete Java 17+ code, three `javadoc` commands, instructions for reading the HTML, a self-verification program, and verified output.

**Key takeaway:** to control documentation for a class with many overrides, first distinguish **overrides that preserve the specification** from **overrides that add their own specification**. The two modes are not simply an on/off toggle for the entire Method Detail section.

## 2. Why Does Javadoc Need This Option?

Consider a library with a base class `BaseService` providing 30 methods. A subclass `SpecialService` overrides 20 methods for logging, caching, or performance tuning **without changing the contract**; at the same time, it overrides one more method whose **published behavior differs**.

If every override gets an identical detail block, the subclass's Javadoc page becomes long and obscures changes that actually matter.

Accordingly, the standard doclet lets you choose how they are presented:

```text
Subclass SpecialService documentation
|
+-- Method Summary
|     |
|     +-- Methods provided by the subclass
|     +-- Inherited / overridden methods per presentation mode
|
+-- Method Details
      |
      +-- detail: spec-preserving overrides also get details
      +-- summary: spec-preserving overrides can be collapsed
      +-- both: overrides with custom spec still receive detailed docs
      +-- both: new subclass methods get details
```

This diagram illustrates meaning, not a promise that Javadoc HTML always uses identical tables or English headings. **Different JDK versions may change CSS, tabs, anchors, and headings**, yet the option's contract and learning goals remain as above.

### Intended Audience

- Library authors wanting subclass API pages to stay **concise and focused**.
- Documentation maintainers needing to **compare Javadoc** before and after switching modes.
- CI/CD teams generating API references with consistent layout.
- Maintainers needing to know **when an override requires dedicated documentation**, avoiding hiding important behavioral changes.
- Java 10 learners wanting to understand a Javadoc capability introduced in the Java 10 timeframe that remains usable in modern JDKs.

Do not pick a mode based solely on the flag name without inspecting actual HTML; for public library APIs, **reading experience** is the deciding criterion.

## 3. Current Syntax and Valid Values

In Oracle JDK 25 documentation, the standard doclet syntax is:

```text
--override-methods (detail|summary)
```

It has exactly two modes:

| Mode | Meaning | Status |
| --- | --- | --- |
| `detail` | Documents overridden methods in the details section, including overrides that only inherit descriptions | **Default** |
| `summary` | Reduces repetitive details for spec-preserving overrides; groups/summarizes instead | **Opt-in option** |

All commands work with the verified standard doclet:

```bash
javadoc -d docs-detail --override-methods detail ...
javadoc -d docs-summary --override-methods summary ...
javadoc -d docs-default ...
```

Here `...` represents valid source/package arguments, not literal characters to type into the terminal.

GNU-style syntax with an equals sign is also supported by modern Javadoc for long options:

```bash
javadoc --override-methods=summary -d docs-summary ...
```

**Do not omit the mode value**, and do not invent `all`/`none`/`full` as a third mode. Supplying an unaccepted value causes the tool to report a usage error rather than silently choosing another mode.

**Historical terminology note:** JDK 10 release notes once mentioned an older spelling `--overridden-methods`. In this lesson and commands for **modern JDKs**, follow the exact name published in the launcher manual: **`--override-methods`**. Do not copy syntax from old documents without checking the running JDK.

## 4. `detail` — The Default Mode

Command:

```bash
javadoc --override-methods detail -d docs-detail \
        -sourcepath src sample
```

In `detail` mode, subclass overrides are documented in **Method Details**. Readers can see the signature, description, parameters/return, and links back to the overridden method per standard doclet data.

This is convenient when:

- You want to inspect **every overridden method** independently of summary grouping.
- You want to audit subclass documentation by method declaration.
- The API maintenance team is accustomed to reading "Overrides" or "Specified by" inside Method Details.
- You want to preserve default detail layout when comparing visually or via HTML.

**This does not mean** every method *inherited without being overridden* by the subclass also gets its own detail block on the subclass page. Those methods typically link back to the original declaration page on the superclass/interface. Distinguish **overridden** from **inherited unchanged**.

When the option is omitted, the default is `detail`:

```bash
javadoc -d docs-default -sourcepath src sample
```

Do not claim the HTML from those two commands is always **byte-for-byte identical**: timestamps, output path links, metadata, and other flags can introduce differences. What to check is the **layout of overridden methods**.

## 5. `summary` — Collapsing Spec-Preserving Overrides

Command:

```bash
javadoc --override-methods summary -d docs-summary \
        -sourcepath src sample
```

For an override that **simply inherits the existing documentation contract**, Javadoc can group it into the inherited-methods region or display it as a summary entry instead of creating a dedicated **Method Details** block on the subclass.

For example, a subclass preserving the superclass's `normalize(String)` behavior:

```java
/** {@inheritDoc} */
@Override
public String normalize(String value) {
    return value.strip();
}
```

This is an **illustrative method in the subclass**. If the superclass's documentation comment already fully describes how normalization works, this override need not repeat the same contract in the details section.

**However**, for an override with a **custom specification**, for example:

```java
/**
 * Returns the specialized mode instead of the base mode.
 *
 * @return the specialized mode
 */
@Override
public String mode() {
    return "special";
}
```

the standard doclet can still retain **Method Details** for that method even in `summary` mode, because this content is not simply a repetition from the superclass.

**This is the most important distinction in this lesson:** `summary` is not a rule that deletes detail blocks for every method bearing `@Override`.

In the JDK 24 experiment below, `normalize(String)` was collapsed, whereas `mode()` remained detailed. `extra()` is a brand-new method and also kept its details.

## 6. Three Easily Confused Concepts: Override, Inherited Method, and Javadoc Inheritance

| Concept | Where It Happens | Meaning |
| --- | --- | --- |
| **Java overriding** | Language/JVM | Subclass provides an implementation for the corresponding instance method |
| **Inherited but not overridden** | Class/interface relationship | Subclass uses the existing method without redeclaring it |
| **Javadoc comment inheritance** | Documentation tool | Borrows description, `@param`, `@return`, `@throws` from the overridden declaration when eligible |
| **`--override-methods`** | Standard doclet | Controls HTML layout of overridden methods |

Example:

```java
class Base {
    public String name() { return "base"; }
    public String tag()  { return "tag"; }
}
class Child extends Base {
    @Override
    public String name() { return "child"; }
}
```

`Child.name()` is an **override**; `Child.tag()` is an **inherited but non-overridden method**.

The Javadoc option does not change that. Even if in `summary` mode `Child`'s HTML no longer has a `Method Details` block for `name()`, the Java code **still overrides** it and runtime dispatch **still invokes `Child`'s implementation** per Java rules.

**Do not infer from Javadoc formatting that bytecode/API symbols were removed.** To inspect binary APIs, use builds/tests, `javap`, or an appropriate API compatibility checker. Javadoc here only generates HTML descriptions.

## 7. Roles of `@Override` and `{@inheritDoc}`

These two syntaxes are very different:

### `@Override`

```java
@Override
public String normalize(String value) {
    return value.strip();
}
```

This is an **annotation** checked by the compiler to verify a method truly overrides/implements per language rules. It does not generate documentation comment content and is not a way to select `summary` or `detail`.

If `@Override` is absent yet a method legitimately overrides, Javadoc can still recognize the relationship from type/method declarations. **Do not treat the annotation as the sole condition for the mode to work.** Still, always use `@Override` in new code so the compiler warns if names or signatures drift.

### `{@inheritDoc}`

```java
/** {@inheritDoc} */
@Override
public String normalize(String value) {
    return value.strip();
}
```

This is an **inline tag inside a Javadoc comment**, stating that the corresponding description is **inherited from the overridden method** when valid. It generates no implementation and does not alter runtime dispatch.

In modern Javadoc, if an overriding method omits parts of documentation, items such as **main description, `@param`, `@return`, and `@throws`** can be **implicitly inherited** when sources are available and conditions match. Per the JDK 25 specification, a comment consisting only of `{@inheritDoc}` actively inherits the **main description**, while other items can be inherited by omission.

**Common error:** writing `{@inheritDoc}` on a method that **overrides no method with a corresponding section**. Javadoc may report a DocLint/inheritance error because no valid source description can be found.

**Subtle note:** having the `@Override` annotation does not mean the documentation content **leaves the contract unchanged**. If an override introduces a new specification, document the difference clearly. In `summary` mode, the standard doclet can keep details for it, as seen with `mode()`.

## 8. Complete Example: `BaseService` and `SpecialService`

We will create package `sample` containing two classes with three observable method kinds:

- `normalize(String)`: subclass overrides while **inheriting documentation** via `{@inheritDoc}`.
- `mode()`: subclass overrides and **documents a specialized contract**.
- `extra()`: **new** method, not an override.
- `inheritedOnly()`: superclass method not overridden, **inherited as-is**.

Directory structure:

```text
javadoc-override-demo/
├── src/
│   └── sample/
│       ├── BaseService.java
│       └── SpecialService.java
├── DocLayoutCheck.java
├── bin/                 (created after compilation)
├── detail/              (created by javadoc)
├── summary/             (created by javadoc)
└── default/             (created by javadoc)
```

This section requires only **JDK 17+**, with no Maven/Gradle or external libraries. The files and `bin/detail/summary/default` directories are for the demo, not pre-existing files.

### 8.1. `src/sample/BaseService.java`

```java
package sample;

/** API for formatting and reporting. */
public class BaseService {
    /** Creates a base service. */
    public BaseService() { }

    /**
     * Removes surrounding whitespace from the supplied value.
     *
     * @param value input text
     * @return text without surrounding whitespace
     */
    public String normalize(String value) {
        return value.strip();
    }

    /**
     * Returns the standard service mode.
     *
     * @return the default mode
     */
    public String mode() {
        return "base";
    }

    /**
     * Returns a base-only marker.
     *
     * @return the inherited marker
     */
    public String inheritedOnly() {
        return "inherited";
    }
}
```

Notice in the parent Javadoc:

- `normalize` has a complete **main description**, `@param`, and `@return`. That serves as the documentation source for `{@inheritDoc}` in the subclass.
- `mode` returns the default mode value; the subclass will document a different one.
- `inheritedOnly` is a method the subclass **does not redeclare**.
- Every public constructor has Javadoc so `-Xdoclint:all` does not warn about missing constructor descriptions.

The snippet uses `String.strip()`, a valid API in Java 17+. This is not meant as whitespace handling for every locale; it is simply minimal behavior to keep focus on Javadoc.

### 8.2. `src/sample/SpecialService.java`

```java
package sample;

/** Specialized service with one documented override. */
public class SpecialService extends BaseService {
    /** Creates a special service. */
    public SpecialService() { }

    /** {@inheritDoc} */
    @Override
    public String normalize(String value) {
        return value.strip();
    }

    /**
     * Returns the specialized mode instead of the base mode.
     *
     * @return the specialized mode
     */
    @Override
    public String mode() {
        return "special";
    }

    /**
     * Returns the extra feature label.
     *
     * @return the extra label
     */
    public String extra() {
        return "extra";
    }
}
```

**Classification of each declaration:**

| Method | Java Relation | Subclass Docs | Expectation Under `summary` |
| --- | --- | --- | --- |
| `normalize(String)` | Override | Only `{@inheritDoc}`, same contract | No separate Method Details block needed |
| `mode()` | Override | Specialized description/`@return` | **Still has** Method Details |
| `extra()` | New method | Own description/`@return` | **Still has** Method Details |
| `inheritedOnly()` | Inherited, not overridden | No declaration in subclass | No Method Details on subclass |

**Important:** `normalize` genuinely overrides and calls `String.strip()` in both parent and child, so code semantics match the inherited description. `mode()` returns a new mode, so **dedicated documentation** is intentional; you should not merely write `{@inheritDoc}` and mislead readers into believing the contract stayed identical to the parent.

## 9. Generating Javadoc in All Three Modes

From the `javadoc-override-demo` root directory after creating both files, run:

```bash
javadoc -quiet -Xdoclint:all \
  --release 17 -encoding UTF-8 -notimestamp \
  -d detail --override-methods detail \
  -sourcepath src sample

javadoc -quiet -Xdoclint:all \
  --release 17 -encoding UTF-8 -notimestamp \
  -d summary --override-methods summary \
  -sourcepath src sample

javadoc -quiet -Xdoclint:all \
  --release 17 -encoding UTF-8 -notimestamp \
  -d default \
  -sourcepath src sample
```

These are **Bash/sh** commands; on PowerShell or Windows CMD, write **each command on a single line** (without `\` line continuations):

```text
javadoc -quiet -Xdoclint:all --release 17 -encoding UTF-8 -notimestamp -d detail --override-methods detail -sourcepath src sample
javadoc -quiet -Xdoclint:all --release 17 -encoding UTF-8 -notimestamp -d summary --override-methods summary -sourcepath src sample
javadoc -quiet -Xdoclint:all --release 17 -encoding UTF-8 -notimestamp -d default -sourcepath src sample
```

**Explanation of each option:**

| Option | Purpose |
| --- | --- |
| `-quiet` | Reduces progress messages while keeping warnings/errors visible |
| `-Xdoclint:all` | Detects documentation comment/link/HTML issues across lint groups |
| `--release 17` | Processes sources/APIs per target release where supported by the JDK |
| `-encoding UTF-8` | Specifies encoding of Java source comments |
| `-notimestamp` | Omits timestamps from HTML comments for easier output comparison |
| `-d detail`/`summary`/`default` | **Three independent HTML directories**, avoiding overwriting results |
| `--override-methods detail` or `summary` | Controls override layout |
| `-sourcepath src sample` | Locates sources of package `sample` under `src` |

After running, open in a local browser:

```text
detail/sample/SpecialService.html
summary/sample/SpecialService.html
default/sample/SpecialService.html
```

**Do not mix outputs of the three runs into the same directory.** Javadoc writes HTML, stylesheets, indexes, and other files; overwriting makes comparisons unreliable, especially when stale files remain.

Modern Javadoc may generate different navigation/search UI than older versions. Distinguish **Method Summary** and **Method Details** rather than insisting on exact pixel positions or CSS classes from a single JDK release.

## 10. Observed Results on JDK 24 with the Section 8 Source

The Java files were compiled via `javac --release 17` and Javadoc HotSpot JDK 24.0.2. Comparing the `SpecialService.html` pages:

| Method on `SpecialService` Page | `detail` | `summary` |
| --- | --- | --- |
| `normalize(String)`, `{@inheritDoc}` only | Has Method Details | **No** separate Method Details |
| `mode()`, subclass-specific comment | Has Method Details | **Has** Method Details |
| `extra()`, new method | Has Method Details | **Has** Method Details |
| `inheritedOnly()`, inherited as-is | No separate Method Details | No separate Method Details |

Omitting `--override-methods` defaults to `detail` regarding **overridden method layout rules**, and in the JDK 24 test produced Method Details for `normalize(String)`.

**Common pitfall:** If you look only at `normalize` and `extra` and conclude "summary removes all overrides", you miss `mode()` — which proves that **overrides with their own contract remain documented in detail**.

**Not a lost API:** `normalize` remains in source, is compiled by `javac`, and is invoked by runtime dispatch. Only the **detailed documentation block on the subclass HTML page** was collapsed.

**Not lost documentation altogether:** Javadoc still provides ways to display/locate the method and its documentation under inherited/summary sections; for the original contract, check the `BaseService` page. Exact link/tab placement varies by doclet version, so inspect the HTML generated by your project's JDK.

## 11. Java 17+ Program Checking HTML Differences

Because Javadoc output is **HTML**, you cannot verify whether the mode took effect by running `java SpecialService` and inspecting stdout. You must inspect the **output of the documentation tool**.

The program below is a **smoke test scoped to the verified JDK 24 HTML**, not a general-purpose HTML parser. It looks for method anchors inside the **Method Details region**, via the `id` attributes emitted by the standard doclet in the tested version.

Create `DocLayoutCheck.java` at the `javadoc-override-demo` root:

```java
import java.nio.file.Files;
import java.nio.file.Path;

public final class DocLayoutCheck {

    static boolean detailed(Path page, String signature)
            throws Exception {
        String html = Files.readString(page);
        int methodDetail = html.indexOf("id=\"method-detail\"");
        return methodDetail >= 0
                && html.indexOf(
                        "id=\"" + signature + "\"",
                        methodDetail) >= 0;
    }

    static void require(boolean passed, String message) {
        if (!passed) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Path.of(args[0]);

        Path detail = root.resolve(
                "detail/sample/SpecialService.html");
        Path summary = root.resolve(
                "summary/sample/SpecialService.html");
        Path defaults = root.resolve(
                "default/sample/SpecialService.html");

        boolean dNormalized = detailed(
                detail, "normalize(java.lang.String)");
        boolean sNormalized = detailed(
                summary, "normalize(java.lang.String)");
        boolean dMode = detailed(detail, "mode()");
        boolean sMode = detailed(summary, "mode()");
        boolean sExtra = detailed(summary, "extra()");
        boolean defaultNormalized = detailed(
                defaults, "normalize(java.lang.String)");

        boolean inheritedNoDetail =
                !detailed(detail, "inheritedOnly()")
                && !detailed(summary, "inheritedOnly()");

        System.out.println(
                "detail.normalizeInDetails=" + dNormalized);
        System.out.println(
                "summary.normalizeInDetails=" + sNormalized);
        System.out.println(
                "detail.modeInDetails=" + dMode);
        System.out.println(
                "summary.modeInDetails=" + sMode);
        System.out.println(
                "summary.extraInDetails=" + sExtra);
        System.out.println(
                "default.normalizeInDetails=" + defaultNormalized);
        System.out.println(
                "inheritedOnly.hasNoDetails=" + inheritedNoDetail);

        require(dNormalized
                        && !sNormalized
                        && dMode
                        && sMode
                        && sExtra
                        && defaultNormalized
                        && inheritedNoDetail,
                "Unexpected javadoc method layout");

        System.out.println("tests=PASS");
    }
}
```

Compile and run commands (after generating all three HTML directories):

```bash
javac --release 17 -d bin DocLayoutCheck.java
java -cp bin DocLayoutCheck .
```

Here is the **exact verified output on JDK 24**:

```text
detail.normalizeInDetails=true
summary.normalizeInDetails=false
detail.modeInDetails=true
summary.modeInDetails=true
summary.extraInDetails=true
default.normalizeInDetails=true
inheritedOnly.hasNoDetails=true
tests=PASS
```

**Explanation:**

1. `detail.normalizeInDetails=true`: an override inheriting its comment still has details in default mode.
2. `summary.normalizeInDetails=false`: a spec-preserving override is collapsed.
3. `detail.modeInDetails=true` and `summary.modeInDetails=true`: an override with its own contract comment **retains details**.
4. `summary.extraInDetails=true`: a new method has details normally.
5. `default.normalizeInDetails=true`: default matches `detail` mode in essential behavior.
6. `inheritedOnly.hasNoDetails=true`: a non-overridden method is not forced into a separate detail block on the child page.
7. `tests=PASS`: all observed conditions hold in the tested JDK setup.

**Important for CI:** anchor strings, HTML layout, and classes/ids can change across JDK/doclet versions. Keeping this substring script as a **long-term standard** across every Javadoc release is not recommended. In production, test HTML structure with a proper DOM parser or version-managed snapshot tests while thoroughly checking hyperlinks and content. The script above is a **reproducible illustration for JDK 24**.

The layout checker does not modify docs, write to Javadoc sources, or require network access.

## 12. What If an Overriding Method Has a New Comment Only Explaining Implementation Changes?

Suppose a subclass uses a faster algorithm while **the public contract for callers stays unchanged**:

```java
/** {@inheritDoc} */
@Override
public String normalize(String value) {
    return value.strip();
}
```

This is a suitable candidate for `summary`. However, if the subclass comment states new conditions/constraints, such as a maximum length or different exception state, document them specifically:

```java
/**
 * Returns a specialized label for this service.
 *
 * @return the specialized label
 */
@Override
public String mode() {
    return "special";
}
```

When using `summary`, tested JDK 24 Javadoc **still kept details** for that override. Hence, **having `@Override` does not automatically collapse the method**.

**Do not rewrite comments solely to force a layout** if doing so prevents documentation from reflecting real behavior. Accuracy of the API contract matters more than tucking a method into the summary section.

If an override **changes preconditions, postconditions, or checked exception behavior**, consult Java overriding rules and API contract semantics; never rely solely on Javadoc mode to decide whether a change is compatible.

## 13. `{@inheritDoc}` and Implicit Inheritance: Avoiding Missing Documentation Sources

The Oracle JDK 25 specification on doc-comment inheritance establishes these principles:

- An overriding method can inherit the **main description**, `@param`, `@return`, and `@throws` when valid documentation sources exist.
- If a comment omits an inheritable item, Javadoc treats it as supplied via `{@inheritDoc}`.
- A comment containing only `{@inheritDoc}` explicitly supplies the **main description**; other items are inherited by omission where eligible.
- When no valid parent method exists or corresponding content is missing to inherit, Javadoc may report an error; do not hide it with `-quiet`.
- `@Override` is a language annotation; `{@inheritDoc}` is a documentation tag; they solve two different problems.

Example `BaseService.normalize`:

```java
/**
 * Removes surrounding whitespace from the supplied value.
 *
 * @param value input text
 * @return text without surrounding whitespace
 */
public String normalize(String value) {
    return value.strip();
}
```

And `SpecialService.normalize`:

```java
/** {@inheritDoc} */
@Override
public String normalize(String value) {
    return value.strip();
}
```

When generating docs with `-Xdoclint:all` in the tested environment, the child method receives valid inherited descriptions. In `summary` mode, the doclet chooses compact presentation, yet **Javadoc inheritance does not stop working**.

**Source-availability note:** if the superclass lives in a binary dependency and its source/documentation is unavailable on the source path or external docs, do not assume all Javadoc blocks will be inherited. Oracle notes that when using `inheritDoc`, the **source file** containing the documentation to inherit must be accessible via an appropriate source path. When missing, API docs synthesis can fail or lose descriptions; fix the documentation source, not just `summary/detail`.

## 14. When Should You Choose `detail`?

Choose `detail` or keep the default if:

- Docs target implementation maintainers who want to see every overriding declaration on the subclass.
- You need to audit the class hierarchy by concrete method overrides.
- Review teams link directly to subclass **Method Details**.
- You want to avoid major anchor/layout shifts when external docs already link into pages.
- Overrides are few, so details do not cause clutter.
- Detailed documentation is required and you want explicit configuration visible in the build.

Example:

```bash
javadoc -Xdoclint:all --override-methods detail \
  -d build/docs/api -sourcepath src sample
```

In real projects, lock down the release target, encoding, and build flags alongside the JDK toolchain rather than relying on random developer machines. `detail` is the default mode per the JDK 25 manual, yet writing it explicitly in pipelines clarifies intent.

**`detail` does not mean "always more informative about actual specifications"**. If an overriding method merely inherits its description, a repeated detail block may add no useful information beyond the parent page.

## 15. When Should You Choose `summary`?

Choose `summary` if:

- The API has many subclasses overriding methods **without changing the contract**.
- Library users need to spot **meaningful differences**, rather than dozens of repeated Javadoc blocks.
- You want subclass pages easier to navigate toward added or contract-changed methods.
- You have inspected generated HTML and verified important overrides **still have proper descriptions**.
- You have tests/snapshots for documentation quality tied to your active JDK.

Example:

```bash
javadoc -Xdoclint:all --override-methods summary \
  -d build/docs/api -sourcepath src sample
```

**Do not** pick `summary` without inspecting output when methods declare new conditions. If a specialized description was collapsed unintentionally due to wrong/missing comments, fix the comments to reflect the API contract accurately before publishing.

**Do not claim `summary` shrinks output JARs, speeds up execution, or trims code.** It configures **HTML reference generation**, not runtime optimization.

## 16. Reading the Generated Javadoc Page Properly

After opening `summary/sample/SpecialService.html`:

1. Locate **Method Summary**.
2. Inspect entries for **declared/inherited** methods.
3. Verify you can find or click `normalize(String)` and reach its source documentation on `BaseService`.
4. Scroll down to **Method Details**.
5. Verify `mode()` still has its own descriptive block.
6. Verify `extra()` has details because it is a new method.
7. Compare against `detail/sample/SpecialService.html` to see the difference for `normalize(String)`.
8. Check `default/sample/SpecialService.html` to verify default behavior.

**Do not interpret a method lacking its own detail heading as "the method disappeared from the public API".** Look at the method in the summary table, the link to its inherited source, and the source code.

In the standard doclet, "Overrides" and "Specified by" carry distinct meanings for superclass vs. interface relationships; when detailed documentation blocks are collapsed, the placement of those labels/links may shift too. That is **presentation**, not a change in inheritance/implementation relationships.

### Three Check Levels

- **Content:** are comments complete and accurate, with valid links to methods/parameters?
- **Layout:** are redundant overrides collapsed while specialized overrides retain details?
- **Usability:** do search, index, links, and navigation still guide readers to the target API?

Do not merely count HTML characters because output varies with styling, versions, and index metadata.

## 17. Combining with `-Xdoclint:all` and `-Werror`

Modern Javadoc provides **DocLint** to catch issues in documentation comments; you can run:

```bash
javadoc -Xdoclint:all --override-methods summary \
  -d docs -sourcepath src sample
```

If your project requires zero warnings, also enable:

```bash
javadoc -Xdoclint:all -Werror \
  --override-methods summary \
  -d docs -sourcepath src sample
```

**Note on `-Werror`:** this flag turns any warning into an error, including warnings unrelated to `--override-methods`. On projects with existing comment issues, address warnings intentionally; do not pass `-quiet` to hide warnings or disable DocLint wholesale.

Common issues caught:

- `{@inheritDoc}` unable to find a valid parent comment.
- Missing `@param` or `@return` on non-overriding methods.
- Broken `{@link ...}` Javadoc links.
- Malformed HTML structure in doc comments.
- Comments contradicting actual behavior (DocLint cannot understand all semantics, so manual review remains essential).

**`--override-methods` does not fix these issues automatically.** It only changes where descriptions appear; documentation prose quality remains the responsibility of authors and QA.

## 18. Using with Maven or Gradle Today

The `javadoc` CLI is the baseline to understand; in real projects pass options via build-tool config and lock the **JDK toolchain**.

### Maven Javadoc Plugin

The Maven Javadoc Plugin provides a way to pass **additional options** to the active JDK's `javadoc` executable. Plugin config property names can vary across plugin versions; check the **exact plugin version's documentation** when implementing. An unambiguous check is inspecting the **effective Javadoc command**/plugin configuration and confirming it includes:

```text
--override-methods summary
```

And run doc generation using the **JDK configured in build/toolchains**; do not mix a JDK 17 compiler with an unknown `javadoc` binary and compare layouts.

Do not copy unverified XML snippets from arbitrary versions. The right check is reading the matching Maven Javadoc Plugin docs, generating HTML, and inspecting the output.

### Gradle Javadoc Task

Gradle provides a `Javadoc` task where tool options can be added. Configuration syntax depends on Gradle version, JVM toolchain, and option kind (boolean, string, multivalue); inspect the generated command line and output per current Gradle docs.

Your goal should be:

```text
Javadoc task executes a JDK javadoc tool
  with --override-methods summary
  on the intended source tree and release
  then writes HTML to a deterministic output directory
```

Do not assume that merely having a task named `javadoc` in Gradle/Maven proves the **standard doclet** flag was passed properly. **Inspect actual HTML** on a known override example.

### CI Repeatability

When documentation is a deliverable, lock down:

- JDK vendor/build for the `javadoc` tool.
- Source/release target.
- UTF-8 encoding for comments.
- Explicit mode name.
- Clean output directory with no leftover HTML from prior builds.
- `-Xdoclint:all` results and warnings.
- Snapshot/HTML inspection for representative classes.

This option governs **documentation formatting**, not bytecode packaging.

## 19. Common Misconceptions

| Misconception | Reality | How to Verify |
| --- | --- | --- |
| “`summary` removes every override from Method Details.” | Overrides with custom specifications **can remain in details** | `mode()` in the example |
| “`detail` means Javadoc for all private methods.” | It is an override layout mode, not visibility | Use `--show-members`/`-private` per policy |
| “Default is `summary`.” | Per the JDK 25 manual, **default is `detail`** | Generate docs with no flag and compare with `detail` |
| “`--override-methods=full` is a valid mode.” | Only `summary` or `detail` | Run `javadoc --help` on your JDK |
| “`@Override` and `{@inheritDoc}` are equivalent.” | One is a Java annotation, one is a Javadoc tag | Check compilation and generated docs |
| “Without `@Override`, Javadoc doesn't know it's an override.” | Override relationships come from type/method declarations | Check signatures and JLS |
| “`summary` makes Java dispatch call the parent method.” | Javadoc has zero runtime effect | Run dispatch unit tests |
| “Method in summary means the method code was deleted.” | Only HTML layout changed | Inspect `javap`/source |
| “`-Xdoclint:all` is a third choice for override-methods.” | DocLint is an independent flag group | Read the Javadoc command |
| “Every override has a valid inherited comment.” | Docs source may be missing or contract changed | Review `{@inheritDoc}` |
| “Inherited method and overridden method are identical.” | One is not redeclared; the other has a new declaration | Look for `extends`/`@Override` |
| “Fewer Method Details blocks means QA passed.” | Must verify right methods changed, specs intact, links work | Run positive/negative tests |
| “HTML anchors stay fixed across all future JDKs.” | Doclet can change output structure | Test per toolchain; prefer DOM |
| “Switching modes shrinks the JAR size.” | Affects HTML docs generation, not compiled artifacts | Compare bytecode/output JAR |
| “Setting `-quiet` eliminates warnings.” | `-quiet` only reduces normal output | Check exit code, use DocLint/Werror |
| “Must use JDK 10 since the option came from Java 10.” | The flag still works on modern JDKs | Run on a maintained JDK |

## 20. Hands-On Exercises and Self-Check Questions

### Exercise 1: Predicting Details of a Comment-Inheriting Method

A subclass contains:

```java
/** {@inheritDoc} */
@Override
public String normalize(String value) {
    return value.strip();
}
```

**Q:** After generating with `--override-methods summary`, must it still have a separate Method Details block?

**A:** No. In the verified JDK 24 example, a method that only inherits the specification is collapsed without a separate detail block on the subclass page; in `detail` mode it has one.

### Exercise 2: Override with a Custom Description

```java
/**
 * Returns the specialized mode instead of the base mode.
 * @return the specialized mode
 */
@Override public String mode() {
    return "special";
}
```

**Q:** Does `summary` definitely delete this method's detail block?

**A:** No. In the tested example, `mode()` stayed in Method Details because it has a specialized specification. This shows doclet logic **does not rely solely on the `@Override` annotation**.

### Exercise 3: Non-Overridden Inherited Method

`BaseService` defines `inheritedOnly()`; `SpecialService` does not redeclare it.

**Q:** Why do neither `detail` nor `summary` need a dedicated detail block for that method on the `SpecialService` page?

**A:** Because it is an **inherited unchanged** method, not an override declared in the subclass. Readers can view its documentation on the superclass.

### Exercise 4: `@Override` and `{@inheritDoc}`

**Q:** How do the annotation and the Javadoc tag differ?

**A:** `@Override` lets the compiler verify a method genuinely overrides; `{@inheritDoc}` requests inheriting the appropriate comment section. Neither chooses the mode; the `javadoc` option decides the mode.

### Exercise 5: Default

```bash
javadoc -d docs -sourcepath src sample
```

**Q:** What mode does the JDK 25 standard doclet select by default?

**A:** `detail`. Adding `--override-methods detail` mainly makes that choice explicit in scripts.

### Exercise 6: Reproducible Build Requirement

**Q:** Running two doc builds with different modes into the same `-d docs` folder and then counting `h3` elements in HTML — is that reliable?

**A:** No. Leftover files from the prior run or varying metadata can skew measurements. Use **two clean output directories**, identical JDK/sources/options except mode, and compare the Method Details region of representative classes.

### Exercise 7: Interface Extension Exercise

Create an interface `Formatter` with `format(String)` and a class implementing it. Use `{@inheritDoc}` on the implementation; generate both modes and inspect how Javadoc renders `Specified by` or links to the interface method.

**Reference Answer:** The "implements/overrides interface method" relationship belongs to the type system; Javadoc may generate a `Specified by` label in detailed documentation. Changing mode can change layout/links, yet the implementation method **is not deleted**. Before concluding for a specific case, inspect the HTML output of your active JDK/standard doclet.

### Exercise 8: API Docs in a Public Library

**Q:** A library has many overrides differing only in implementation, making subclass docs long while readers need to spot methods with changed contracts. Which mode should you try?

**A:** Try `summary`, paired with reviewing methods that change specifications and checking links/DocLint. Do not switch modes while skipping documentation comment reviews.

## 21. QA Checklist Before Publishing Javadoc

1. Use a **modern JDK `javadoc`**, verifying toolchain and `javadoc --help`.
2. Use the exact **`--override-methods`** option with value `detail` or `summary`.
3. Know that default is `detail`; specify explicitly if the pipeline values clarity.
4. Confirm source/package paths, target release, and encoding.
5. Distinguish overridden methods, inherited unchanged methods, and new methods.
6. Ensure overrides with **custom specifications** are documented thoroughly.
7. When using `{@inheritDoc}`, verify the parent comment source is reachable and valid.
8. Generate `detail` and `summary` outputs separately without overwriting.
9. Compare **Method Summary** and **Method Details** on several representative classes.
10. Verify spec-preserving overrides are collapsed as expected in `summary` mode.
11. Verify overrides with custom specs **still have details** and accurate content.
12. Verify new methods and inherited-only methods still navigate cleanly.
13. Run `-Xdoclint:all` to spot doc issues; review real warnings/errors.
14. If using `-Werror`, treat it as a separate build policy, not a third override mode.
15. Never interpret a missing HTML anchor as a deleted Java API/bytecode symbol.
16. If testing HTML automatically, **lock the JDK/doclet version** or maintain parser/snapshot tests.
17. When changing modes on public docs, check older **external deep links** to method details.
18. Ensure generated docs do not expose unintended internal code via other flags like `-linksource`.
19. Pick a mode only after inspecting real doc quality; do not optimize HTML line count at all costs.

## Conclusion

`--override-methods` is a **Javadoc standard doclet** option controlling how **overridden methods** are displayed:

- **`detail` (default):** overrides are presented in the Method Details section.
- **`summary`:** collapses many overrides **that do not change the API specification**, keeping subclass pages focused on notable APIs; overrides **with dedicated descriptions can still retain Method Details**.
- Neither mode **changes Java code, override relationships, runtime dispatch, bytecode, visibility, or GC/JVM behavior**.

The Java 17+ example was generated and verified on JDK 24: `normalize()` with `{@inheritDoc}` collapsed under `summary`, `mode()` with its own specification and `extra()` retained details, and default matched `detail` on the inspected layout. This knowledge **remains applicable in modern Javadoc** and helps project teams choose API documentation presentation accurately rather than copying obsolete options or assumptions.

## Official References

- [Oracle Java SE 25 — `javadoc` command, `--override-methods (detail|summary)`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): both supported modes, default `detail`, and standard doclet options.
- [Oracle Java SE 25 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): `{@inheritDoc}`, comment inheritance by omission, main description/`@param`/`@return`/`@throws`, and overriding method rules.
- [Oracle Java SE 25 — Standard Doclet Output](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): method inheritance relationships, "Overrides" and "Specified by".
- [Oracle Java SE 25 — API Help](https://docs.oracle.com/en/java/javase/25/docs/api/help-doc.html): Method Summary, Method Details layout, and API HTML pages.
- [Oracle JDK 10 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/10all-relnotes.html): historical context for adding the overriding-methods grouping option; for current code use the option name from the JDK 25 manual.
- [Java SE 17 — `String.strip()` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#strip()): Java 17+ method used in the demo example.
