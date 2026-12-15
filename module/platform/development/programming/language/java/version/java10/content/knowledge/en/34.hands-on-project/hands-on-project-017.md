# Java 10 – Comprehensive Hands-on Project: Building API Documentation with Consistent Summaries and Styling

> **Context:** Java 10 → **Comprehensive Hands-on Project** → **Building API Documentation with Consistent Summaries and Styling**. Java 10 introduced the **`{@summary ...}`** Javadoc tag (JDK-8173425), allowing authors to specify an API's summary explicitly rather than relying entirely on first-sentence boundary heuristics. This feature **remains supported on modern JDKs**. This hands-on lab combines standard Javadoc, `@param`/`@return`/`@throws` contracts, cross-references, package-level docs, DocLint checks, reusable additive CSS, and verification of the generated HTML. Examples were tested on **OpenJDK 21**, compiled with `--release 17`, and also compile with `--release 10`; deploying end-of-life JDK 10 for new systems is not recommended.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why API documentation is part of a **library's contract**, not merely comments in source files.
2. Write opening Javadoc blocks with **short, accurate, consistent summaries** across classes, constructors, methods, and packages.
3. Use the Java 10 inline syntax **`{@summary Summary text.}`** placed **at the start of the main description**.
4. Distinguish an auto-extracted first-sentence summary from an explicit summary written with `{@summary}`.
5. Place block tags such as `@param`, `@return`, `@throws`, `@see`, and `@since` appropriately.
6. Use `{@code}`, `{@link}`, and `{@literal}` to display code, links, and special characters in descriptions.
7. Author `package-info.java` so readers have a package-level overview.
8. Add an **additive stylesheet** with `--add-stylesheet` without replacing all default Javadoc CSS.
9. Recognize that `@apiNote`/`@implSpec`/`@implNote` are **custom tags that normally require `-tag` registration** with the standard doclet, rather than assuming they are built in.
10. Generate HTML via `javadoc` and enforce warnings/errors with `-Xdoclint:all` and `-Werror`.
11. Verify the output directory, summaries on class/package pages, CSS links, and usability.
12. Keep styling uniform across packages/classes when building docs in CI.
13. Distinguish compile targets `javac --release 10`/`--release 17` from the version of the `javadoc` tool itself.
14. Avoid outdated advice such as legacy frames/HTML4 options removed from modern JDKs.
15. Follow an API documentation review checklist before publishing.

**Final deliverable:** A small Java project containing `PriceCatalog.java`, `package-info.java`, `CatalogDemo.java`, and `styles/api.css`, using `javadoc` to generate an API site with verified summaries, consistent styling, and strict QA checks.

## 2. Javadoc's Place in the Development Cycle

Javadoc reads **documentation comments** `/** ... */` placed immediately before the declaration they describe. The **standard doclet** processes them into an API site with navigation, type/method summary tables, detailed sections, cross-links, and a search index.

~~~text
Java source
  ├─ /** ... */ before class/constructor/method/field
  ├─ package-info.java: package overview
  └─ (if modular) module-info.java: module overview
                  │
                  │ javadoc + standard doclet + DocLint
                  ▼
          docs/index.html
          docs/<package>/package-summary.html
          docs/<package>/<Type>.html
          docs/index-all.html and supporting assets
                  │
                  ├─ Default theme CSS
                  └─ Consistent additive CSS
~~~

Specific output filenames can vary across JDK releases and options. **Do not** treat the HTML filenames shown in the diagram as a formal Java API; verify actual outputs produced by the tool version you run.

### 2.1. `javadoc` and the Java Compiler Have Separate Roles

- `javac` checks and compiles source code into bytecode.
- `java` executes classes/JARs on the runtime.
- `javadoc` parses source and doc comments to produce an API website.
- `-Xdoclint:all` checks documentation structure; it does **not** verify the business accuracy of your prose.
- Java tests verify implementation behavior; HTML/Javadoc checks verify **documentation completeness and readability**.

Successful compilation **does not** prove Javadoc is valid: missing `@param`, broken links, missing summaries, or invalid HTML can still exist. Conversely, clean Javadoc does not guarantee runtime correctness.

## 3. Java 10 Milestone: The `{@summary}` Tag

Without an explicit summary, the standard doclet typically extracts the **first sentence** of the main description for summary tables and indexes. Automatic splitting can break or misbehave on abbreviations, periods, symbols, or long openings.

Example:

~~~java
/**
 * Calculates a value for U.S. customers.
 * The complete contract is explained below.
 */
public int calculate() { return 0; }
~~~

The snippet above is an **illustrative excerpt inside a class**, not a standalone runnable file. Readers want a complete, clear summary; Javadoc infers sentence boundaries using an algorithm/locale. Do not rely on automatic boundary detection to guarantee exact wording across a large API.

### 3.1. Writing an Explicit Summary

~~~java
/**
 * {@summary Calculates the total in integer units.}
 *
 * <p>The full description can explain constraints and exceptions.
 */
public int total() { return 0; }
~~~

**`{@summary ...}` is an inline tag**, not an `@summary` block tag. Placed at the **beginning of the main description**, its contents become the summary instead of first-sentence inference. Everything below it still appears in the detail section.

### 3.2. Why `{@summary}` Helps

- Authors **control the exact sentence** shown in summary tables.
- A crisp one-liner repeats cleanly across navigation and indexes without omitting essential meaning.
- Parameter details, exceptions, and preconditions stay in the detailed body rather than crowding the summary.
- Avoids fragile heuristics around abbreviations like `e.g.`, `U.S.`, or multiple periods.
- Large APIs can enforce one consistent editorial rule across hundreds of methods.

### 3.3. Rules to Remember

1. Put `{@summary ...}` **at the start of the main description**, not after HTML paragraphs or `@param`.
2. Summaries should be **one concise purpose sentence**, avoiding long lists of options or warnings.
3. Do not confuse this tag with a **CSS style**; it selects the text, while typography and colors belong to the stylesheet.
4. A summary must still be faithful to the implementation and never substitute for the complete contract.
5. The standard doclet supports the tag starting in **JDK 10**; on modern JDK builds, check the corresponding Javadoc version and DocLint behavior.

Historical and current references: [Oracle JDK 10 Release Notes](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html) and [JavaDoc Specification – JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html).

## 4. Consistent Editorial Rules for Summaries

Standardize one writing style across the whole library. For example, in an API returning data and performing calculations:

| API Element | Good Summary | What to Avoid |
| --- | --- | --- |
| Class | "Stores unit prices and creates deterministic quotes." | "This is the PriceCatalog class with fields and methods." |
| Constructor | "Creates a catalog from a map of unit prices." | "Constructor." |
| Lookup method | "Finds the unit price for a SKU." | "Gets the data." |
| Calculation method | "Computes the line total for a SKU and quantity." | "This method calculates a lot of things." |
| Count method | "Returns the number of products in this catalog." | "Returns int." |
| Package | "Provides immutable catalog prices and checked quotations." | "Package of Java files." |

**An effective style policy:**

- Open with an **action-oriented verb**: Returns, Finds, Creates, Computes, Validates.
- Describe the **observable contract**, avoiding internal implementation details that may change.
- Use consistent terms such as "SKU", "unit price", "quantity", "integer units".
- Avoid vague summaries like "Returns the result" when readers do not know what "result" means.
- Keep `@throws` or exception classes out of the summary unless throwing is the method's core purpose.
- End sentences cleanly; the tag renders your literal text rather than making weak prose better automatically.
- If behavior later changes, update the summary alongside the contract and tests.

### 4.1. Summary vs. Long Description

**Summary:** "Finds the unit price for a SKU."

**Long description:** Explains behavior when the SKU does not exist, how zero price is distinguished from absent, the null policy, and how the outcome is represented via `OptionalInt`.

A summary must stand on its own inside summary tables, without repeating every detail. The long description and block tags fill in the full specification.

## 5. Standard Structure of a Javadoc Comment

Example:

~~~java
/**
 * {@summary Computes a validated line total.}
 *
 * <p>All amounts are integer units.
 *
 * @param sku product identifier, never null
 * @param quantity nonnegative number of units
 * @return the extended line price
 * @throws NullPointerException if sku is null
 * @throws IllegalArgumentException if the SKU is unknown
 * @see #unitPrice(String)
 * @since 1.0
 */
public int quoteTotal(String sku, int quantity) { /* implementation */ }
~~~

This is an **illustrative structural snippet**, not standalone compilable code; a complete version also documents negative quantities and integer overflow if the API handles them.

The comment has two parts:

1. **Main description:** summary first, followed by context and contract details.
2. **Block tags:** each tag starting a line (after `*` and spaces), such as `@param` or `@throws`.

**Never resume the main description after block tags** as though `@param` weren't there; by specification, block tags begin a distinct section of the doc comment.

### 5.1. Common Tags and Usage

| Tag | When to Use | Notes |
| --- | --- | --- |
| `@param name ...` | Document a constructor/method parameter | Name matches signature; explain meaning and constraints |
| `@return ...` | Document the return value | Omit for constructors and `void` methods |
| `@throws Exception ...` | List possible exceptions | State the **triggering condition**, not just the class name |
| `@see #method(...)` | Cross-reference link | Target must resolve |
| `@since 1.0` | **Library release** that added the API | Do not write Java 10 unless it is your project's version |
| `@deprecated ...` | API genuinely deprecated | Use only with a clear replacement path |
| `{@code ...}` | Inline code/identifiers | Escapes content cleanly compared to raw HTML |
| `{@literal ...}` | Literal text with HTML metacharacters | No monospace code styling |
| `{@link Target}` | Hyperlink to an API element | Checked for valid reference; prefer over unlinked text |
| `{@summary ...}` | Explicit summary | Special meaning **at the start of the main description** |

### 5.2. Using Deprecation Annotations

Use only when an API **truly** should no longer be called:

~~~java
/**
 * {@summary Returns the old representation.}
 *
 * @deprecated Since 2.0, use {@link #newRepresentation()} instead.
 */
@Deprecated(since = "2.0", forRemoval = false)
public String oldRepresentation() {
    return newRepresentation();
}
~~~

This snippet illustrates code **inside a class** that defines `newRepresentation()`, not a standalone file. `@Deprecated` informs the compiler/tooling, while `@deprecated` guides human readers. Remember the module's note **not to teach obsolete practices as recommendations**: this explains migration documentation still applicable to legacy APIs, not a recommendation to introduce deprecated APIs unnecessarily.

## 6. Links, Code, and Special Characters

In HTML API docs, references should be clear and clickable:

~~~java
/**
 * {@summary Finds a product.}
 *
 * <p>See {@link #unitPrice(String)} for unit-price lookup.
 * A missing value is represented by {@code OptionalInt.empty()}.
 * The literal text {@literal <unknown>} is not treated as an HTML tag.
 */
~~~

- `{@link #unitPrice(String)}`: links to a method in the same class.
- `{@link java.util.OptionalInt}`: links to a Java type when Javadoc has access to its docs/metadata.
- `{@code OptionalInt.empty()}`: formats as inline code without creating a link.
- `{@literal <unknown>}`: renders characters as literal text rather than HTML markup.

Avoid obsolete HTML tags like `<font>`, `<center>`, or legacy HTML4 framesets. For modern docs, favor HTML5 semantics, default CSS, inline Javadoc tags, and logical headings.

### 6.1. Structured Links Over Raw URLs

When targets live inside the documented codebase, `{@link}` lets Javadoc validate references. For external links, use valid HTML anchors or `-link`/`-linkoffline` to bind against external API docs depending on network availability.

Pasting raw URLs without link checking risks broken documentation on release. Add **link checks / HTTP status verification** to CI if policy requires it, noting that **external link validation is separate from DocLint** (DocLint does not verify arbitrary internet URLs).

## 7. Package-Level Documentation: `package-info.java`

Create `src/dev/sample/catalog/package-info.java`:

~~~java
/**
 * {@summary Provides immutable catalog prices and checked quotations.}
 *
 * <p>This package demonstrates stable API summaries, contracts,
 * cross-references and an additive Javadoc stylesheet.
 *
 * @since 1.0
 */
package dev.sample.catalog;
~~~

Key points:

- Filename must be **`package-info.java`** inside the package directory.
- The comment sits immediately **before the `package` declaration**.
- `@since 1.0` here refers to the **PriceCatalog library** release, not "Java 1.0".
- The summary appears on the package summary page so readers grasp the package's purpose without opening every class.
- If a project uses `module-info.java`, module comments can also be written; only adopt the **Java Platform Module System** when the project genuinely uses modules rather than forcing small classpath apps into modules unnecessarily.

Do not start new modern projects with legacy `package.html`: the standard doclet may still read it for historical compatibility, but **`package-info.java` is the recommended choice**.

## 8. Sample Project Structure

~~~text
catalog-api/
├── src/
│   └── dev/
│       └── sample/
│           ├── catalog/
│           │   ├── PriceCatalog.java
│           │   └── package-info.java
│           └── demo/
│               └── CatalogDemo.java
├── styles/
│   └── api.css
└── build/
    ├── classes/
    └── docs/       (generated by tool)
~~~

Package names are chosen for clarity in this example; in real projects, follow your organization's namespace and versioning policy.

**Scope control:** Publish only `dev.sample.catalog` as public API docs. Keep `CatalogDemo` in a demo package so you can execute behavioral checks **without exposing it as public API** when Javadoc targets `dev.sample.catalog`.

## 9. Complete API Source: `PriceCatalog.java`

This is a **complete Java file** compiled with `javac --release 17`. It also compiles with `--release 10` on compilers supporting target 10 because it uses only Java 10-and-earlier APIs, including `Map.copyOf` and local `var`.

~~~java
package dev.sample.catalog;

import java.util.Map;
import java.util.Objects;
import java.util.OptionalInt;

/**
 * {@summary Stores unit prices and creates deterministic quotes.}
 *
 * <p>Prices are nonnegative integer units, not formatted currency.
 * Input entries are copied when the catalog is constructed.
 *
 * @apiNote Use {@link #unitPrice(String)} to distinguish a missing SKU
 * from a price of zero before calculating a quote.
 * @since 1.0
 */
public final class PriceCatalog {
    private final Map<String, Integer> prices;

    /**
     * {@summary Creates a catalog from a map of unit prices.}
     *
     * @param prices mapping of non-null SKU keys to nonnegative unit prices
     * @throws NullPointerException if the map, a key or a value is null
     * @throws IllegalArgumentException if a price is negative
     */
    public PriceCatalog(Map<String, Integer> prices) {
        Objects.requireNonNull(prices, "prices");
        for (var entry : prices.entrySet()) {
            Objects.requireNonNull(entry.getKey(), "sku");
            Objects.requireNonNull(entry.getValue(), "unit price");
            if (entry.getValue() < 0) {
                throw new IllegalArgumentException("negative unit price");
            }
        }
        this.prices = Map.copyOf(prices);
    }

    /**
     * {@summary Finds the unit price for a SKU.}
     *
     * @param sku SKU identifier, never null
     * @return the price, or {@link OptionalInt#empty()} when absent
     * @throws NullPointerException if {@code sku} is null
     */
    public OptionalInt unitPrice(String sku) {
        Objects.requireNonNull(sku, "sku");
        var value = prices.get(sku);
        return value == null ? OptionalInt.empty() : OptionalInt.of(value);
    }

    /**
     * {@summary Computes the line total for a SKU and quantity.}
     *
     * <p>For example, SKU {@code A-1} with price {@code 300} and
     * quantity {@code 2} yields {@code 600}.
     *
     * @param sku SKU identifier, never null
     * @param quantity nonnegative number of units
     * @return the unit price multiplied by quantity
     * @throws NullPointerException if {@code sku} is null
     * @throws IllegalArgumentException if SKU is unknown or quantity is negative
     * @throws ArithmeticException if result exceeds the {@code int} range
     * @see #unitPrice(String)
     */
    public int quoteTotal(String sku, int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("negative quantity");
        }
        var price = unitPrice(sku).orElseThrow(
                () -> new IllegalArgumentException("unknown SKU: " + sku));
        return Math.multiplyExact(price, quantity);
    }

    /**
     * {@summary Returns the number of products in this catalog.}
     *
     * @return a nonnegative count of SKU entries
     */
    public int size() {
        return prices.size();
    }
}
~~~

### 9.1. Why Is This API Easy to Document Accurately?

- The constructor validates non-null map, non-null keys/values, and non-negative prices.
- `Map.copyOf` takes an immutable snapshot per contract (mutating the input map later has no effect).
- `unitPrice` returns `OptionalInt` so **missing SKU** is distinct from **unit price 0**.
- `quoteTotal` checks non-negative quantity, ensures SKU exists, and uses `Math.multiplyExact` to signal overflow rather than silently wrapping.
- `size` returns the stored entry count cleanly.
- Every public member has **one clear summary**, and every method's `@param`/`@return`/`@throws` matches actual behavior.
- `{@link #unitPrice(String)}` connects documentation where callers look up prices and compute totals.

### 9.2. An Important Detail: `@apiNote`

This file uses `@apiNote`. Even though widely used in JDK source code, it is **not a built-in standard doclet tag automatically accepted in all projects**.

**In our actual test**, running `javadoc -Xdoclint:all -Werror` **without declaring the custom tag** failed with:

~~~text
error: unknown tag: apiNote
~~~

To use it with the standard doclet, register it, for example:

~~~bash
-tag 'apiNote:a:API Note:'
~~~

If your project prefers no custom tags, rewrite the note as standard HTML5 prose:

~~~java
/**
 * {@summary Stores unit prices and creates deterministic quotes.}
 *
 * <p><strong>API note:</strong> Use {@link #unitPrice(String)}
 * to distinguish missing SKUs from a price of zero.
 */
~~~

**Do not assume `@implSpec` or `@implNote` work automatically either**: those names are also commonly configured as custom tags in JDK documentation builds. Configure `-tag`/taglets and test your pipeline accordingly. This is a common trap when copying comments from OpenJDK sources into custom projects.

## 10. Executable Program to Cross-Check the Contract

Create `src/dev/sample/demo/CatalogDemo.java`:

~~~java
package dev.sample.demo;

import dev.sample.catalog.PriceCatalog;
import java.util.HashMap;

public final class CatalogDemo {
    public static void main(String[] args) {
        var source = new HashMap<String, Integer>();
        source.put("A-1", 300);
        source.put("B-2", 0);
        var catalog = new PriceCatalog(source);
        source.put("A-1", 900);

        System.out.println("snapshot-unit-price=" +
                catalog.unitPrice("A-1").orElseThrow());
        System.out.println("quoted-total=" +
                catalog.quoteTotal("A-1", 2));
        System.out.println("zero-price-present=" +
                catalog.unitPrice("B-2").isPresent());
        System.out.println("missing-sku=" +
                catalog.unitPrice("X-9").isEmpty());
        System.out.println("catalog-size=" + catalog.size());

        try {
            catalog.quoteTotal("X-9", 1);
        } catch (IllegalArgumentException e) {
            System.out.println("unknown-sku-rejected=true");
        }
        try {
            catalog.quoteTotal("A-1", -1);
        } catch (IllegalArgumentException e) {
            System.out.println("negative-quantity-rejected=true");
        }
        try {
            catalog.quoteTotal("A-1", Integer.MAX_VALUE);
        } catch (ArithmeticException e) {
            System.out.println("overflow-rejected=true");
        }
    }
}
~~~

### 10.1. Compile and Run on a POSIX Shell

From the project root:

~~~bash
mkdir -p build/classes

javac --release 17 -encoding UTF-8 -d build/classes \
  src/dev/sample/catalog/PriceCatalog.java \
  src/dev/sample/catalog/package-info.java \
  src/dev/sample/demo/CatalogDemo.java

java -cp build/classes dev.sample.demo.CatalogDemo
~~~

These commands target Bash/POSIX shells; **PowerShell does not use `\` for line continuation**. On PowerShell, put paths on a single line and create directories with `New-Item` as needed.

### 10.2. **Verified Stdout**

~~~text
snapshot-unit-price=300
quoted-total=600
zero-price-present=true
missing-sku=true
catalog-size=2
unknown-sku-rejected=true
negative-quantity-rejected=true
overflow-rejected=true
~~~

This program was compiled and executed on Java 21 in a temporary test environment. All **8 lines** of output were recorded verbatim in order, not estimated.

### 10.3. Mapping Each Line Back to Docs

1. `snapshot-unit-price=300`: mutating the source map to 900 left the construction-time snapshot untouched.
2. `quoted-total=600`: price 300 × quantity 2.
3. `zero-price-present=true`: SKU `B-2` exists with price 0.
4. `missing-sku=true`: `X-9` does not exist; `OptionalInt.isEmpty()` is true.
5. `catalog-size=2`: the two initial SKUs.
6. `unknown-sku-rejected=true`: unknown SKU causes `quoteTotal` to reject with `IllegalArgumentException`.
7. `negative-quantity-rejected=true`: negative quantity is rejected.
8. `overflow-rejected=true`: multiplication exceeding `int` range is caught by `Math.multiplyExact`.

**Lesson:** `@param`/`@return`/`@throws` descriptions must match **tested** behavior and never promise more than the code delivers. When implementations change, review docs in the same change.

## 11. Creating a Simple, Consistent Stylesheet

Create `styles/api.css`:

~~~css
:root { --api-accent: #14647d; }

body {
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
}

a {
  text-underline-offset: 0.15em;
}

a:focus-visible {
  outline: 2px solid var(--api-accent);
  outline-offset: 2px;
}
~~~

The goal is not to redesign Javadoc from scratch, but to **keep typography, link emphasis, and keyboard focus indicators consistent** across every generated page. This CSS was tested on Javadoc 21 with `--add-stylesheet`, verifying that the generated HTML links it properly.

### 11.1. Why Use `--add-stylesheet`?

- The standard doclet includes a **default stylesheet** handling layout, navigation, tables, and light/dark themes depending on version.
- `--add-stylesheet` **appends** CSS after the default stylesheet, allowing selective overrides.
- `--main-stylesheet` (or supported aliases) **replaces** the main stylesheet, forcing you to maintain far more rules; that is unnecessary for modest styling adjustments.
- An additive stylesheet applies across all class and package pages in one Javadoc run.

**Take the low-risk path:** Keep default CSS as the foundation and override only a small set of selectors or CSS variables. When upgrading JDKs, re-check output because the standard doclet's DOM/CSS structure can evolve.

### 11.2. Accessibility Is Not Just "Pretty Colors"

Maintain sufficient foreground/background contrast, keep keyboard focus clearly visible, never rely on color as the **sole indicator** of state, and never strip focus outlines just to look minimal. Inspect responsive layouts on small viewports and high zoom levels with appropriate browser/visual QA.

Default Javadoc is engineered with accessibility support; wholesale CSS replacement risks breaking those safeguards. API docs remain in reference for years, so maintainability, searchability, and contrast outweigh ornate themes.

### 11.3. Never Inline CSS Directly Inside Doc Comments

Do not repeat `<style>...</style>` blocks across Javadoc comments. Centralizing in a **single stylesheet** ensures controlled visual updates and prevents style clashes across pages. Across multi-module builds, share the same CSS/design system while checking each generated site.

## 12. Building HTML Javadoc: The Verified Command

Assuming the project layout from Section 8 on a POSIX shell:

~~~bash
mkdir -p build/docs

javadoc -quiet -Werror -Xdoclint:all \
  -encoding UTF-8 -docencoding UTF-8 \
  -d build/docs \
  --no-platform-links \
  -notimestamp \
  --add-stylesheet styles/api.css \
  -tag 'apiNote:a:API Note:' \
  -sourcepath src \
  -subpackages dev.sample.catalog
~~~

**This exact command succeeded on OpenJDK 21** with the lesson's sources and CSS. On Windows PowerShell, place it on **one line** or use PowerShell line continuation; in CMD, if `-tag` contains spaces in the title, use double quotes instead of single quotes.

### 12.1. Role of Each Option

| Option | Role | Key Reminder |
| --- | --- | --- |
| `-d build/docs` | Output directory | Do not overwrite sources; publish from here |
| `-sourcepath src` | Root directory to locate source packages | Must match real directory layout |
| `-subpackages dev.sample.catalog` | Selects package and subpackages | Excludes demo packages from public API |
| `-encoding UTF-8` | Source file reading encoding | Preserves Vietnamese/Unicode characters |
| `-docencoding UTF-8` | Generated HTML encoding | Prevents broken characters in site output |
| `-Xdoclint:all` | Enables strict doc comment checks | Validates HTML, references, missing tags, and supported groups |
| `-Werror` | Treats warnings as build failures | Blocks publishing docs with warnings |
| `-quiet` | Reduces status chatter | Does not suppress errors |
| `--no-platform-links` | Disables auto-linking to platform docs | Handy offline; omit if you want links to JDK APIs |
| `-notimestamp` | Removes hidden generation timestamps | Reduces noisy diffs across builds |
| `--add-stylesheet styles/api.css` | Appends CSS to output | Keeps default stylesheet intact |
| `-tag 'apiNote:a:API Note:'` | Registers custom block tag | Required when source uses `@apiNote` |

DocLint does **not** verify whether a SKU exists, whether exceptions match business policy, whether examples compile/run, or whether external URLs stay live. Combine Javadoc generation with unit and integration tests.

### 12.2. Writing It as a Single Line in PowerShell

~~~powershell
New-Item -ItemType Directory -Force build/docs | Out-Null
javadoc -quiet -Werror -Xdoclint:all -encoding UTF-8 -docencoding UTF-8 -d build/docs --no-platform-links -notimestamp --add-stylesheet styles/api.css -tag 'apiNote:a:API Note:' -sourcepath src -subpackages dev.sample.catalog
if ($LASTEXITCODE -ne 0) { throw 'Javadoc failed' }
~~~

**Shell differences:** Bash `\` continuation does not mean line continuation in PowerShell. Calling Java CLI tools from PowerShell should also check `$LASTEXITCODE` rather than relying solely on stdout text.

## 13. Verified HTML Javadoc Build Results

The strict Javadoc command above generated these files:

~~~text
build/docs/index.html
build/docs/api.css
build/docs/dev/sample/catalog/PriceCatalog.html
build/docs/dev/sample/catalog/package-summary.html
~~~

Direct checks on generated HTML output:

| Check | Observed Result |
| --- | --- |
| `index.html` exists and is non-empty | PASS |
| `PriceCatalog.html` exists and is non-empty | PASS |
| `package-summary.html` exists and is non-empty | PASS |
| `api.css` copied into output | PASS |
| Class summary contains "Stores unit prices and creates deterministic quotes." | PASS |
| Lookup method summary contains "Finds the unit price for a SKU." | PASS |
| Quote method summary contains "Computes the line total for a SKU and quantity." | PASS |
| Count method summary contains "Returns the number of products in this catalog." | PASS |
| Package summary contains "Provides immutable catalog prices and checked quotations." | PASS |
| Class page references `api.css` | PASS |
| HTML renders heading from registered custom `@apiNote` | PASS |
| `-Xdoclint:all` with `-Werror` | PASS |

Verification scope: generated files, text, and CSS links checked programmatically, not a manual audit across every browser and device. When publishing real docs, perform **browser QA** for accessibility, responsive layout, broken links, and usability.

### 13.1. Self-Verification via Shell

~~~bash
test -s build/docs/index.html
test -s build/docs/api.css
test -s build/docs/dev/sample/catalog/PriceCatalog.html

grep -F "Stores unit prices and creates deterministic quotes." \
  build/docs/dev/sample/catalog/PriceCatalog.html

grep -F "api.css" \
  build/docs/dev/sample/catalog/PriceCatalog.html
~~~

These are **POSIX shell** commands; in PowerShell, `Test-Path` and `Select-String` serve the same purpose. Pass `-F` when searching literal text so regex metacharacters do not alter matches.

**Never equate string matching with visual verification:** confirm the CSS actually loads, check browser rendering, and verify keyboard navigation works.

## 14. Java 10 Compile Target Differs from Javadoc Tool Version

Source using `{@summary}` in doc comments can be processed by a modern Javadoc tool while bytecode still targets Java 10:

~~~bash
mkdir -p build/classes10

javac --release 10 -encoding UTF-8 -d build/classes10 \
  src/dev/sample/catalog/PriceCatalog.java \
  src/dev/sample/catalog/package-info.java

javap -verbose -classpath build/classes10 dev.sample.catalog.PriceCatalog
~~~

In tests with the OpenJDK 21 compiler, `PriceCatalog`'s class-file header reported:

~~~text
minor version: 0
major version: 54
~~~

`54` is the class-file major version for Java 10. This demonstrates **the code can compile targeting Java 10** on the tested compiler — not that production should run Java 10 or that every future compiler will continue supporting `--release 10`.

Compiling the same source with `--release 17` makes `javap` print **major version 61**. The Javadoc tool has its own **tool version**, independent of class-file major versions; do not assume `javadoc 21` always implies Java 21 bytecode or that `{@summary}` only works when emitting major version 54.

### 14.1. Javadoc Comments and Java Language Level

`/** ... */` comments are long-standing syntax; `{@summary}` is interpreted by **JDK 10+ standard doclets**. When `javac` compiles code, doc comment tags do not become runtime Java statements. To generate HTML with proper summaries, run a Javadoc/doclet version that supports the tag.

**Do not** dig up legacy JDK 8 options or custom doclets for modern projects merely because this topic originated in Java 10.

## 15. Library-Scale Consistent Styling Strategy

Suppose a library spans multiple packages. Standardize:

1. Summary grammar and consistent language across classes, packages, and methods.
2. Canonical entity terms: SKU, quantity, unit price, optional value.
3. Block tag order: `@param` matching signature order, followed by `@return`, `@throws`, `@see`, `@since` per team convention.
4. Level of detail for null policies, defaults, empty results, and exception conditions.
5. Link conventions: when to use `{@link}` vs. verified external URLs.
6. A single shared CSS file applied across all doc builds.
7. Accessibility criteria and browser QA checks.
8. One unified command/build plugin setup for Javadoc, DocLint, and `-Werror`.
9. Library name/version in `@since`, never confusing it with the Java SE version.
10. Reviewing and publishing documentation alongside code releases.

### 15.1. Do Not Copy Output HTML CSS and Edit It Arbitrarily

The standard doclet can change its HTML/CSS structure between JDK releases. Copying one JDK's `stylesheet.css` and replacing it wholesale on another JDK can break navigation or responsiveness. Using `--add-stylesheet` with targeted selectors and CSS variables is far easier to maintain.

### 15.2. Cross-Package Links

When building multiple packages together, Javadoc automatically creates links between known types. If a dependency lies outside the Javadoc run, configure `-link` or `-linkoffline` pointing to the matching API docs version and check links on publish.

### 15.3. API Docs and Internationalization

When writing docs in Vietnamese (or any non-ASCII language), configure UTF-8 for both source and output, avoid accent-decomposition issues during copy/build steps, and inspect rendered characters in a browser. Write summaries in one consistent language and spelling convention, and avoid mixing different technical terms for the same concept when a glossary exists.

## 16. Common Mistakes When Using `{@summary}`

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing `@summary text` | Not a valid inline tag for defining the summary | Write `{@summary text}` |
| Placing `{@summary}` after long text | Not recognized as the special summary | Move it to the start of the main description |
| Cramming 5 sentences into the summary | Summary table becomes hard to scan | Write one clear sentence; keep details below |
| Summary contradicts behavior | Callers rely on false promises | Keep docs synced with tests/code |
| Copy-pasting the same summary everywhere | Fails to distinguish API members | State each method's specific behavior |
| Echoing the method name verbatim | Adds no semantic value | Use verb + object + key condition |
| Relying on heuristics with dotted abbreviations | Summary may split mid-sentence | Use explicit `{@summary}` |
| Omitting required block tags | Unclear contracts; DocLint warnings | Add `@param`/`@return`/`@throws` |
| Repeating conflicting rules in two places | Summary and body disagree | Align on one unified wording |

### 16.1. When `{@summary}` Is Optional

If the opening sentence is already a clean, short sentence that Javadoc extracts properly, using `{@summary}` is **not mandatory**. Still, adopting "explicit summaries everywhere" as a team rule is perfectly valid. What matters is verifying the **generated summary**.

## 17. Common Mistakes with Styling and Custom Tags

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `error: unknown tag: apiNote` | Using custom `@apiNote` without `-tag` | Register custom tag or use standard HTML note |
| CSS missing on generated pages | Wrong stylesheet path, uncopied asset, or cache | Check `--add-stylesheet`, output dir, and `<link>` href |
| Broken header/navigation layout | Overly broad CSS override | Scope additive CSS narrowly |
| Poor mobile readability | Fixed widths/overflow in custom CSS | Test viewport and responsive behavior |
| Invisible keyboard focus | CSS strips outline | Add high-contrast `:focus-visible` rule |
| Passing `-Xdoclint:all` yet CI passes with warnings | Missing `-Werror` or options didn't reach task | Inspect exit codes and build logs |
| Broken `{@link #method}` | Wrong method signature or missing target | Fix reference and run DocLint |
| `@since` shows Java version instead of library version | Version contract mix-up | Use the library's own release version |
| Stale files left in docs directory | Output directory not cleaned before rebuild | Clean the docs output dir safely |
| Offline build fails on external platform links | Auto-linking requires network | Pass `--no-platform-links` or local `linkoffline` |
| Broken code formatting in doc comments | Unescaped HTML metacharacters | Use `{@code}` or `{@literal}` |
| Different HTML across JDKs | Tool version changed defaults/markup | Pin JDK build version and test in CI |

**Specific test observation:** Our initial build using `@apiNote` without `-tag` was **rejected by DocLint/Javadoc**. Adding `-tag 'apiNote:a:API Note:'` made the strict build succeed and rendered the API Note heading in HTML. Never silence warnings by disabling DocLint globally when the real fix is registering a custom tag.

## 18. Verifying Documentation Correctness with Test Cases

### 18.1. Summary and HTML Checks

Mark QA PASS if:

- Class, constructor, public methods, and package all have clear summaries/descriptions.
- `{@summary}` sits at the start and its exact text appears in generated HTML.
- No missing `@param` or `@return` per conventions.
- Necessary `{@link}` targets resolve cleanly.
- CSS is copied into docs and HTML files link to the right path.
- DocLint with `-Werror` passes with zero errors or warnings.

### 18.2. API Runtime Behavior Checks

Mark QA PASS if:

- Mutating the source map after construction leaves the snapshot intact.
- A SKU priced at 0 is distinguished from a nonexistent SKU.
- Valid quotes return the exact total.
- Negative quantities and unknown SKUs are rejected per the documented contract.
- Integer overflow is caught rather than silently wrapping.
- Sources compile against the declared target release.
- Tests execute on the real target runtime if deployment compatibility is required.

### 18.3. User Experience Checks

After building, open `build/docs/index.html` in a browser or temporary preview site and check:

- Do navigation and search work?
- Do package ↔ class ↔ method links jump to the right anchors?
- Are summary tables easy to scan?
- Do colored elements/states maintain sufficient contrast?
- Does Tab navigation highlight focus clearly?
- Does 200% zoom or a narrow screen stay readable without clipping/overflow?
- Are CSS/assets blocked by CORS, CSP, or server path issues?
- Did any internal secrets or non-public info leak into Javadoc?

**Note:** This lab programmatically checked **generated files + text + CSS links**, and does **not claim** to have run a full browser accessibility audit. Browser checks are mandatory before publishing real docs.

## 19. CI/CD: Making Javadoc a Controlled Build Step

A solid pipeline should:

1. Pin a **supported JDK build/version** per policy.
2. Check out sources at the exact commit.
3. Run compile and runtime tests against the target release.
4. Run `javadoc -Xdoclint:all -Werror` with standardized CSS and custom tag flags.
5. Verify critical HTML outputs with file and summary checks.
6. Run link checks and visual/accessibility checks where appropriate.
7. Publish docs only after every QA check passes.
8. Tie docs artifacts to the application/library release and commit.
9. Retain/allow rollback of previous doc versions when updating sites.
10. Avoid exposing internal APIs or secrets merely because `javadoc` can see them.

### 19.1. Maven and Gradle

The Maven Javadoc Plugin and Gradle `javadoc` task can automate docs in your build, yet **never assume CLI flags map verbatim to identically named plugin properties across all plugin versions**. Check the docs for your exact plugin/Gradle version and inspect the actual `javadoc` command in build logs.

In multi-module builds, verify outputs cover the intended modules/public packages and apply the **same stylesheet version**. In an IDE, the JDK running the IDE may differ from the build toolchain JDK; when local and CI outputs diverge, inspect the JDK/Javadoc toolchain first.

### 19.2. Reproducibility

`-notimestamp` removes one source of spurious diffs, but does **not** make two different JDK versions emit byte-identical HTML: layout, default CSS, index scripts, signatures, and doclet internals evolve across releases. When strict reproducibility is required, pin JDK/tool versions and verify artifacts rather than only pinning the CSS file.

## 20. Hands-on Exercises with Answers

**Exercise 1.** Which tag did Java 10 introduce to explicitly control an API summary? — **`{@summary ...}`**.

**Exercise 2.** When is `{@summary}` used as the summary? — When placed **at the start of the main description** per the standard doclet specification.

**Exercise 3.** Is `@summary Text` an equivalent alternative? — **No**; it must be the inline tag inside braces.

**Exercise 4.** Is `{@summary}` mandatory on every doc comment? — **No**; however, adopting it uniformly as a project convention is completely valid.

**Exercise 5.** Should a constructor have `@return`? — **No**; constructors do not return values in method contracts.

**Exercise 6.** A method has parameter `sku` — what `@param` name is required? — **`@param sku`**, matching the signature.

**Exercise 7.** If a method throws `IllegalArgumentException`, what should the docs state? — The triggering conditions (unknown SKU, negative quantity, etc.), not merely the exception name.

**Exercise 8.** How does `{@code ...}` differ from `{@link ...}`? — One formats inline code; the other creates an API hyperlink.

**Exercise 9.** Where do package docs belong? — **`package-info.java`** inside the package's source folder.

**Exercise 10.** Why avoid `package.html` for new projects? — It remains mostly for historical compatibility; `package-info.java` is recommended.

**Exercise 11.** Which option tweaks typography/colors lightly while keeping Javadoc's default CSS? — **`--add-stylesheet`**.

**Exercise 12.** How is `--main-stylesheet` different? — It **replaces** the default main stylesheet, requiring you to maintain many more rules.

**Exercise 13.** Why preserve `:focus-visible`? — It shows keyboard focus clearly, improving accessibility.

**Exercise 14.** How do `-Xdoclint:all` and `-Werror` differ? — One enables all doc-comment lint categories; the other turns warnings into build failures.

**Exercise 15.** If `@apiNote` triggers an unknown-tag error, what should you do? — Register the custom tag with `-tag` or use regular HTML prose; do not disable DocLint globally.

**Exercise 16.** Was `@apiNote` a built-in standard tag on Javadoc 21? — **No** in standard Javadoc checks; it required `-tag` registration in the demo.

**Exercise 17.** When is `--no-platform-links` used? — When avoiding automatic platform doc links (e.g., offline builds); it also omits convenience links to platform docs.

**Exercise 18.** Does `@since 1.0` mean Java 1.0? — **No** in this demo; it denotes the **library's** version.

**Exercise 19.** Does class major version 54 mean Javadoc tool version 10? — **No**; that is the Java 10 bytecode target version.

**Exercise 20.** Does a passing Javadoc HTML build prove the API meets business logic? — **No**; runtime tests and contract reviews are still required.

**Exercise 21.** Does `api.css` existing in `build/docs` prove the site renders nicely? — **Not yet**; verify HTML linking, browser rendering, accessibility, and visuals.

**Exercise 22.** Can a modern JDK generate Javadoc for code targeting Java 10? — Yes, as long as the tool supports the source/language level and matching code/flags; verify on your exact JDK version.

**Exercise 23.** Why inspect summaries in the generated HTML rather than only in `.java` source? — To verify what the standard doclet actually selected and rendered.

**Exercise 24.** How do you maintain consistent styling across an entire library? — Shared editorial rules, a single additive stylesheet, unified doc build config, code review, and visual QA.

## 21. Final Checklist Before Publishing API Docs

- [ ] `/** ... */` comments sit directly before public API declarations.
- [ ] Every API element has a self-contained one-sentence summary.
- [ ] `{@summary ...}` sits **at the start of the main description** when controlling summaries explicitly.
- [ ] Inline `{@summary}` is not confused with a block `@summary`.
- [ ] `@param` names and order match the signature.
- [ ] `@return` describes return values and is omitted on constructors and `void` methods.
- [ ] `@throws` specifies key error conditions matching implementation behavior.
- [ ] `{@link}` references resolve cleanly.
- [ ] `{@code}`/`{@literal}` are used appropriately for code and special characters.
- [ ] `package-info.java` provides a useful package overview.
- [ ] `@since` reflects library version rather than Java SE version.
- [ ] `@Deprecated`/`@deprecated` are used only when truly deprecated with a migration path.
- [ ] Custom tags `@apiNote`/`@implSpec`/`@implNote` are registered if used.
- [ ] Custom CSS uses `--add-stylesheet` without breaking default layout.
- [ ] Typography, spacing, focus, contrast, and responsiveness are reviewed.
- [ ] Embedded HTML5 in comments is valid.
- [ ] `-encoding UTF-8` and `-docencoding UTF-8` are configured.
- [ ] `-Xdoclint:all -Werror` runs cleanly on the chosen JDK.
- [ ] Package/class pages, index, and navigation generate as expected.
- [ ] Expected summary text appears properly in generated HTML.
- [ ] CSS asset is copied and linked correctly in HTML pages.
- [ ] Runtime unit/integration tests verify the public contract.
- [ ] CI automates doc checks and links outputs to release commits.
- [ ] No internal classes or secrets are published outside the intended API.
- [ ] Built with a supported JDK/Javadoc version without obsolete HTML4/frames options.
- [ ] Links, visuals, and accessibility verified in a browser prior to release.

## 22. Current Official References

1. [Oracle JDK 10 Release Notes – Comment Tag for Summary of an API Description](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html): `{@summary}` introduced in Java 10, JDK-8173425.
2. [Oracle Java SE 25 – Documentation Comment Specification for the Standard Doclet](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): doc comment syntax, `{@summary}`, block/inline tags, and scope.
3. [Oracle Java SE 25 – The javadoc Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `-d`, `--add-stylesheet`, `-tag`, `-Werror`, and DocLint options.
4. [Oracle Java SE 17 – Documentation Comment Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/javadoc/doc-comment-spec.html): Javadoc features applicable on JDK 17.
5. [Oracle Java SE 17 – The javadoc Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javadoc.html): command and standard doclet options.
6. [Oracle – How to Write Doc Comments for the Javadoc Tool](https://www.oracle.com/java/technologies/javase/writing-doc-comments.html): writing API descriptions and tags (cross-check newer specs where differences exist).
7. [OpenJDK JDK-8173425 – Javadoc needs a new tag to specify the summary](https://bugs.openjdk.org/browse/JDK-8173425): technical rationale behind `{@summary}`.
8. [Oracle Java SE 25 – Javadoc Overview](https://docs.oracle.com/en/java/javase/25/javadoc/index.html): capabilities of the current Javadoc tool.
9. [Oracle Java SE 17 – Map.copyOf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): immutable snapshot behavior used in the example.
10. [Oracle Java SE 17 – OptionalInt](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/OptionalInt.html): contract distinguishing absent SKU from price 0.
11. [Oracle Java SE 17 – Math.multiplyExact](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html#multiplyExact(int,int)): overflow detection in the demo.
12. [Oracle Java SE 17 – javac](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): `--release` and source/target bytecode.
13. [Oracle Java SE 17 – javap](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html): inspecting class-file major/minor versions.
14. [MDN – CSS :focus-visible](https://developer.mozilla.org/en-US/docs/Web/CSS/:focus-visible): keyboard focus styling for web documentation.
15. [W3C Web Content Accessibility Guidelines 2.2](https://www.w3.org/TR/WCAG22/): reference standard for contrast, navigation, and focus visibility.

**Conclusion:** **Java 10's** `{@summary ...}` feature still helps authors define exact API summary sentences for tables and indexes in **modern Javadoc**. To ensure docs are both **accurate** and **stylistically consistent**, write clear `@param`/`@return`/`@throws` contracts, add `package-info.java`, use `{@link}`/`{@code}`, apply one shared CSS via `--add-stylesheet`, register custom tags like `@apiNote` with `-tag` when used, and enforce `javadoc -Xdoclint:all -Werror`. After generating HTML, verify **summary text, links, CSS, and accessibility** alongside **tests of the real API** before publishing.