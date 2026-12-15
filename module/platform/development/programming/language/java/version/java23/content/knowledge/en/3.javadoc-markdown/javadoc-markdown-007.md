# Linking to Types, Fields, Methods, Packages, and Modules

> **Chapter:** Javadoc Markdown · **Module:** `JAVA_VERSION_JAVA23` · **Updated:** 29/11/2026.  
> This lesson guides writing **real API links resolved by `javadoc`** inside `///` documentation comments: pointing to **classes/interfaces/records**, **fields/enum constants**, **constructors/methods**, **packages**, and **modules**, including overloads, array parameters, simple/qualified names, and APIs in other modules. This syntax was officially introduced in **JDK 23 — JEP 467** and **continues to apply on JDK 24–27**. Examples mainly follow the current **standard doclet**; do not use alternative Markdown libraries to guess Java symbol resolution mechanics.

## 1. Why Are API Links in Javadoc Markdown Different from Regular Markdown?

In a README.md file, `[List]` is usually plain text or a reference link needing a target definition. Inside a **Javadoc Markdown comment** (`///` lines), `javadoc` adds an important extension: if the label inside square brackets **matches the syntax of a Java element reference** and has no matching Markdown reference link definition, the standard doclet can **automatically resolve it into a hyperlink to that API documentation**.

Example:

```java
import java.util.List;

/// Returns a list usable as a [List].
/// See [String#chars()] if processing code units.
public interface Example { }
```

When generating docs, `[List]` points to `java.util.List` (via `import`) and `[String#chars()]` points to the exact method on `java.lang.String`. Authors **do not manually enter HTML paths** like `java/util/List.html` or construct per-method file anchors.

**Why does this matter when maintaining libraries?**

- **Symbol/name checking**: if `javadoc` cannot find a class, method, or member whose reference looks like a Java element, it can report an error instead of silently creating a broken link.
- **Reuses Java name resolution**: in appropriate contexts, short names work via `import`, same package, or same class.
- **Decoupled from manual URL layouts**: the standard doclet computes URLs/anchors for the API version being generated.
- **More readable labels**: `[character stream][String#chars()]` creates a link while showing friendly prose instead of a raw signature.
- **Same syntax in class/method descriptions and `@param`, `@return`, `@see`**, provided Javadoc tag boundaries are respected.

### 1.1. Status by Java Release

| Milestone | Status | Recommendation as of Late 2026 |
| --- | --- | --- |
| **JDK 23 — JEP 467** | Javadoc **Markdown documentation comments `///`** become an official feature | Learn Java reference syntax; no preview flag needed |
| **JDK 24–25** | Standard doclet continues supporting Markdown + Java symbol links | Use on an organization-supported toolchain (JDK 25 is LTS) |
| **JDK 26–27** | Feature remains supported, with `javadoc`/DocLint and module/package/type linking | Verify output with the exact `javadoc` version used in CI |
| **Future JDKs** | Doclet may continue improving | Do not speculate on previews or rely on unstandardized options |

**JEP 467 is a stable Javadoc feature in JDK 23**, not preview/incubator. **Do not confuse it with the Class-File API in Java 23 (JEP 466, Second Preview)**: Class-File API reads/writes bytecode, whereas Markdown comments help **generate HTML API documentation**. Using Javadoc Markdown does not change class-file versions, does not require `--enable-preview`, and does not force Java applications to run JDK 23 in production just to view HTML.

Sources: [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467), [Oracle JDK 23 Javadoc Guide](https://docs.oracle.com/en/java/javase/23/javadoc/), [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html).

## 2. Conditions for `///` to Truly Form a Javadoc Comment

Markdown comments are **a sequence of consecutive `///` lines**, placed **immediately before the declaration** to document:

```java
/// Example linking to [java.util.List].
///
/// Supports **emphasis**, bullet lines, and Javadoc tags.
/// @see java.util.Map
public final class LinkExample {
    private LinkExample() {}
}
```

**Important rules:**

1. Each line in the comment starts with optional whitespace followed by `///`.
2. **Blank lines inside the comment must still carry `///`**; a physical blank line without `///` **splits it into two comments**. Then only the last comment (adjacent to the declaration) counts as the declaration's documentation comment.
3. Javadoc processes text under its **CommonMark** variant, adding Java element link resolution, JavaDoc inline/block tags, and simple GFM tables.
4. `///` must stand **before the declaration**, i.e., before annotations/modifiers of the class, field, method, module, or package.
5. One file may use both traditional `/** ... */` and `///` Markdown on **different declarations**. If multiple consecutive doc comments precede **one** declaration, only the closest one is taken.
6. Documentation comments are not “all `//` comments”; `//` or `////` depending on context do not replace the official syntax.

**Easy mistake:**

```java
/// This is the description meant to appear on the HTML page.

// The physical blank line above broke Javadoc continuity.
/// This is the final doc comment next to the class; only this part counts.
public class BrokenSequence {}
```

**Correct form:**

```java
/// This is the main description.
///
/// This is the second paragraph, still inside the same documentation comment.
public class GoodSequence {}
```

Some IDEs highlight `///` syntax like Markdown, yet what is delivered to users is the **HTML generated by `javadoc`**. Inspect that output file; do not judge link quality solely from IDE syntax highlighting.

## 3. General Syntax of Java Element Links

Javadoc uses **Markdown reference links** whose label has the form of a Java reference:

```text
[JavaElement]               // shortcut: displayed text and target are the same
[JavaElement][]             // collapsed reference
[display text][JavaElement]
```

A general Java reference has the structure:

```text
module/package.Class#member
```

Each part can be omitted **if the context provides enough information**. `#` separates a member from its class; `/` separates a module from package/class; `()` and parameter lists distinguish overloads.

| Want to Link To | Syntax in `///` | Meaning |
| --- | --- | --- |
| **Module** | `[java.base/]` | Module `java.base`, with trailing `/` |
| **Package** | `[java.util]` | Package `java.util` |
| **Class** | `[String]` | `java.lang.String` in scope |
| **Interface** | `[java.util.List]` | Interface `List` |
| **Record** | `[java.lang.Record]` | Platform `Record` class; or an application record |
| **Nested type** | `[java.util.Map.Entry]` | Nested interface `Map.Entry` |
| **Field** | `[String#CASE_INSENSITIVE_ORDER]` | Field declared in `String` |
| **Enum constant** | `[java.time.DayOfWeek#MONDAY]` | Enum member |
| **Parameterless method** | `[String#chars()]` | Method `chars()` |
| **Method with parameter** | `[String#valueOf(Object)]` | Overload accepting `Object` |
| **Same-class member** | `[#find(String)]` | Method `find(String)` in the type being documented |
| **Full module/type reference** | `[java.base/java.lang.String]` | Class `String` explicitly in module `java.base` |
| **Friendly text + target** | `[convert string][String#chars()]` | Shows plain text, points to method |
| **Code-font label + target** | ``[`chars()`][String#chars()]`` | Displays monospace font on the label |

**Do not hand-write URI fragments** for overloaded methods when using `[Type#method(Param)]`; the doclet builds the link to the corresponding member anchor. A hardcoded URL like `...#method-int-` can break when switching releases/doclets.

### 3.1. Module: Why Must There Be a Trailing `/`?

A module reference is written:

```java
/// Core types live in [java.base/].
/// Application module is [com.example.apilinks/].
```

The trailing `/` distinguishes a **module** from a **package or class of the same name**. This is a JavaDoc reference rule, not an OS path separator.

A module prefix can be used when exact qualification is needed:

```java
/// Type [java.base/java.lang.String] belongs to [java.base/].
/// Collection [java.base/java.util.List] resides in [java.util].
```

**Note:** For a module page to appear in **your own project's** docs, generate documentation in module-aware mode, including `module-info.java`. A Javadoc run documenting only a few standalone classes might not produce a module-summary page. APIs from **external modules** also require appropriate external docs or platform-link configuration.

### 3.2. Package Is Not a Class

`[java.util]` is a **package link**, while `[java.util.List]` is a **type link**. Inside a project with packages:

```java
/// See helpers in package [com.example.apilinks.api].
/// Primary type: [com.example.apilinks.api.ApiLinks].
```

Package documentation belongs in `package-info.java`, and module documentation in `module-info.java`; those are the officially supported entry points. Do not use legacy `package.html` as the default for new projects.

### 3.3. Fields and Enum Constants Use `#`, Not a Dot

```java
/// String's comparator is [String#CASE_INSENSITIVE_ORDER].
/// First day of the week is represented by [java.time.DayOfWeek#MONDAY].
```

Forms like `[String.CASE_INSENSITIVE_ORDER]` are not standard JavaDoc member reference syntax and may be misinterpreted as a type name. **Use `#` for fields/methods/constructors**.

### 3.4. Methods: Always Think About Overloads

```java
/// Parse via [String#valueOf(Object)].
/// Compare with [String#valueOf(int)].
```

A class can declare several `valueOf` methods. Thus **you should write `(parameterTypes)`** even when only one overload currently exists, making links resilient if the library adds overloads later.

Parameter types in a reference are **types**, not variable names:

```java
/// Correct: [String#valueOf(int)].
/// Wrong: [String#valueOf(number)] — number is a variable name, not a type.
```

In sources with suitable imports, simple names like `String` and `List` work; when colliding or ambiguous, use **fully qualified** names.

## 4. Linking to Types and Nested Types Using Java Source Scope

Javadoc resolves simple type names in the **declaration's context**, considering package, imports, and visible Java source types.

```java
package com.example.apilinks.api;

import java.util.List;
import java.util.Map;

/// Works with [List] and [Map.Entry].
/// Can also be fully qualified as [java.util.List].
public final class ImportsDemo {
    private ImportsDemo() {}
}
```

In this example:

- `[List]` resolves to `java.util.List` via `import java.util.List;`.
- `[Map.Entry]` references the nested interface because `Map` is imported.
- `[java.util.List]` needs no import and is clearest in module/package docs or multi-package projects.
- `[Object]` and `[String]` normally need no imports because they belong to `java.lang`.
- `[ApiLinks]` from a file in the same package resolves to type `ApiLinks` in that package.

**Cases where fully qualified names are better:**

- The project uses both `java.awt.List` and `java.util.List`, or multiple types share a simple name.
- Documentation in `module-info.java`, which has no Java import statements like class sources.
- Javadoc files in another package (especially standalone `doc-files/*.md`).
- Publicly exported APIs where readers need exact package/namespace clarity.
- Documenting types across multiple modules or dependencies with colliding names causing ambiguity.

**Visibility warning:** `javadoc` can resolve a type in the source/module graph, yet the standard doclet **only generates pages for selected elements**. If you reference a private/package-private type omitted from public docs, there may be no clickable hyperlink target; avoid pointing public Javadoc to private implementation details.

## 5. Fields, Methods, Constructors: Handling Overloads and Brackets

A Javadoc reference uses `#` to connect a type name with a member:

```text
ClassName#FIELD
ClassName#method()
ClassName#method(int, java.lang.String)
ClassName#ClassName(int)        // constructor
#method(java.lang.String)       // same-class member
```

The Javadoc spec allows omitting `()` and parameter lists when **unambiguous with no overloads or identically named fields**, yet production docs should write exact signatures.

### 5.1. Constructor References

Constructors use the **class name**, not `#new` or `#<init>`:

```java
/// Can be created with [java.util.ArrayList#ArrayList()].
/// Or pass initial capacity via [java.util.ArrayList#ArrayList(int)].
```

The method name is the real source/JavaDoc name. **Do not use the JVM bytecode name `<init>`** to point to a constructor in a Javadoc link.

### 5.2. Arrays in Parameters: Escaping `[` and `]`

Java signature for the method:

```java
String.copyValueOf(char[])
```

When placed inside a Markdown reference link, square brackets `[]` **carry syntax meaning for the Markdown parser**, so they must be escaped:

```java
/// Method handling an array: [String#copyValueOf(char\[\])].
/// With custom text: [copy from char array][String#copyValueOf(char\[\])].
```

**Why is `\[\]` needed?** The Markdown parser uses `[ ... ]` to delimit labels. Backslashes keep the array brackets **inside the reference target**, instead of ending the link prematurely. This exact case is shown in the **JEP 467 / JDK 27 Javadoc Guide**.

**Do not confuse** this with Java string escaping. `\[\]` here is text inside a **documentation comment**; there is no need to turn it into `\\\\[` as inside a Java `String` literal containing a backslash.

### 5.3. Same-Type Members and Nested Names

Inside class `ApiLinks`, you can write:

```java
/// See [#lookup(String)] or [ApiLinks#lookup(String)].
```

`[#lookup(String)]` is concise because the class context is clear. However, moving the comment to another type **changes the meaning** of that link; in reused examples, write `[ApiLinks#lookup(String)]` or fully qualified to avoid broken refactors.

Referencing a nested **type** uses dot-separated class names, not `#`:

```java
/// Correct: [java.util.Map.Entry].
/// Wrong when meaning a nested type: [java.util.Map#Entry].
```

`#` is only for **members**, never inner class/interface types in JavaDoc reference syntax.

### 5.4. Can You Link to a Parameter or Record Component?

**You can document them, yet not every declaration has its own JavaDoc reference target.**

- `@param name ...` documents method parameters/record components where supported.
- JavaDoc references of the form `Type#member` **do not point directly to the declaration of a specific parameter or record component**.
- To direct readers to record component behavior, you can link to the corresponding **accessor method**, e.g., `[Point#x()]`, or to `[Point]`, depending on the API.
- For method arguments, explain via `@param` and prose; do not invent `[Class#method#parameter]`.

References to annotation interface elements, enum constants, and constructors all use the JavaDoc reference syntax family when targets are valid.

Source: [Oracle JDK 27 — JavaDoc Documentation Comment Specification, References](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html).

## 6. Display Link Labels: Monospace, Natural Text, and JavaDoc Tags

Four ways of linking to the **same** element can differ in typography:

```java
/// [Object]                         (shortcut link)
/// [Object][]                       (collapsed reference link)
/// [an object][Object]              (full reference link, normal text)
/// [`an object`][Object]            (label uses code span → monospace)
```

*In the illustration block above, `(...)` after the target is only documentation commentary, not part of the Markdown link.*

| Syntax in `///` | Expected Rendering | Traditional JavaDoc Tag Equivalent |
| --- | --- | --- |
| `[Object]` | `Object` monospace, hyperlink | `{@link Object}` |
| `[Object][]` | Same as shortcut | `{@link Object}` |
| `[an object][Object]` | “an object” normal text, hyperlink | `{@linkplain Object an object}` |
| ``[`an object`][Object]`` | “an object” monospace via code span | `{@link Object an object}` in formatting intent |
| `[a method][String#chars()]` | “a method” normal text to method | `{@linkplain String#chars() a method}` |

**Presentation rule:** API/symbol names can use shortcuts for automatic monospace; meaningful explanatory phrases for learners should use `[text][Type#member()]`. Do not wrap an **entire** Markdown link in backticks like ``[List]``: that becomes a **literal code span**, producing no hyperlink.

### 6.1. `{@link}`, `{@linkplain}`, and `@see` Are Still Supported

Markdown comments **do not remove traditional Javadoc tags**. Depending on context, using them can be clearer:

```java
/// In prose, consult [java.util.List].
/// You can also use {@link java.util.List} and
/// {@linkplain java.util.List a list}.
///
/// @see java.util.Map
public interface CollectionsOverview {}
```

- `{@link Type#member label}` creates an **inline hyperlink**, typically using **code font** for the label.
- `{@linkplain Type#member label}` also creates an inline hyperlink using **plain font** for the label.
- `@see Type#member` is a **block tag** generating a **See Also** entry, not an inline link mid-sentence.
- `[label][Type#member]` is handy when expressing content in Markdown rather than `{@...}`.

Javadoc tags are not processed inside **code spans** or **fenced/indented code blocks** of Markdown comments. Writing `{@link String}` inside a code span to **show the syntax** renders it literally without turning it into a link—ideal when authoring tutorials.

### 6.2. Distinguishing Java Symbol Links from Markdown URL Links

```java
/// An API symbol: [java.util.List].
/// Link with explicit URL: [Java Documentation](https://docs.oracle.com/en/java/).
/// Link to HTML `#heading`: [introduction](#overview) if
/// the output document actually has an "overview" anchor.
```

**`[List]` is an implicit Javadoc Java reference link** when the label resolves to an element; **`[Java docs](https://...)` is a Markdown inline URL link**, requiring no Java name resolution. For external webpages, use URLs from trusted sources; do not turn an external web URL into `Type#method` notation.

JDK 27 also supports **double hash `##`** to reference a **URI fragment** within a Java element's documentation page:

```java
/// See [access restriction guide][java.lang.String##some-section-id].
```

`some-section-id` is a placeholder: valid only if the target page **actually has that fragment/anchor**. Use `##` when referencing stable headings/fragments; do not guess doclet-generated IDs blindly. For direct links to **Java members**, prefer `#method(...)`.

## 7. Full Practice: A Module with Documentation for Module, Package, Type, Field, and Method

The example below is a **self-contained Java module project** using only standard Java APIs; JDK 23+ can generate its Javadoc Markdown (JEP 467 **is final**). In new 2026 production setups, choose **JDK 25 LTS or a vendor-supported JDK** to run builds and generate docs.

### 7.1. Source Structure

```text
api-links-demo/
├── src/
│   └── com.example.apilinks/
│       ├── module-info.java
│       └── com/example/apilinks/api/
│           ├── package-info.java
│           └── ApiLinks.java
└── docs/                  # javadoc will generate
```

**Note:** `com.example.apilinks` is the module name; `com.example.apilinks.api` is the package; `ApiLinks` is the type. JavaDoc distinguishes symbol kinds via reference syntax.

### 7.2. `module-info.java` — Documenting the Module and Exporting the Package

```java
/// Sample module demonstrating Javadoc Markdown links.
///
/// Exports package [com.example.apilinks.api].
/// See main API [com.example.apilinks.api.ApiLinks].
/// Uses core classes from [java.base/].
module com.example.apilinks {
    exports com.example.apilinks.api;
}
```

Here **`[java.base/]`** is a **module link**, unlike **`[com.example.apilinks.api]`** which is a **package link**, and **`[com.example.apilinks.api.ApiLinks]`** which is a **type link**. `module-info.java` lacks `import java.util.*` found in type sources; fully qualified names keep intent clear.

### 7.3. `package-info.java` — Documenting the Package

```java
/// Package containing the [ApiLinks] example.
///
/// - Module containing this package: [com.example.apilinks/].
/// - Current package: [com.example.apilinks.api].
/// - Main type: [com.example.apilinks.api.ApiLinks].
/// - Standard package for reference: [java.util].
package com.example.apilinks.api;
```

Place the doc comment immediately before the `package` declaration. If the package needs annotations, docs still precede the annotation/package declaration per valid Java syntax. Do not put package docs on an arbitrary class expecting them to appear on `package-summary.html`.

### 7.4. `ApiLinks.java` — All Five Reference Types Inside a Type

```java
package com.example.apilinks.api;

import java.util.List;
import java.util.Map;

/// Demonstrates creating hyperlinks to Java elements via Javadoc Markdown.
///
/// Shortcut links:
///
/// - Module: [java.base/] and [com.example.apilinks/].
/// - Package: [java.util] and [com.example.apilinks.api].
/// - Type: [List], [Map.Entry], [String], and [ApiLinks].
/// - Field: [String#CASE_INSENSITIVE_ORDER] and [ApiLinks#MAX_ITEMS].
/// - Method: [String#chars()] and [ApiLinks#lookup(String)].
/// - Method taking array: [String#copyValueOf(char\[\])].
///
/// Links with friendly labels:
///
/// - [typed list][List].
/// - [API limit][ApiLinks#MAX_ITEMS].
/// - [string-accepting method][ApiLinks#lookup(String)].
/// - [array overload][ApiLinks#lookup(char\[\])].
///
/// Can still use {@link java.util.Map} or
/// {@linkplain java.util.Map key-value map}.
///
/// @see java.util.List
/// @see ApiLinks#lookup(String)
public final class ApiLinks {
    private ApiLinks() { }

    /// Maximum number of elements allowed by the example.
    public static final int MAX_ITEMS = 100;

    /// Returns the input string verbatim to illustrate an overloaded method.
    ///
    /// See also [#lookup(char\[\])] in the same class.
    ///
    /// @param text input text, must not be `null`
    /// @return the same input string
    public static String lookup(String text) {
        return java.util.Objects.requireNonNull(text);
    }

    /// Copies the input characters into a new `String`.
    ///
    /// See [String#copyValueOf(char\[\])] and
    /// [string overload][#lookup(String)].
    ///
    /// @param text characters to copy, must not be `null`
    /// @return new string with the same characters
    public static String lookup(char[] text) {
        return String.copyValueOf(
                java.util.Objects.requireNonNull(text));
    }
}
```

**Why can this example be verified in practice?** Every target placed inside `///` is a **real JDK symbol** or declared directly across the three sample files. `List` and `Map.Entry` have imports, both `lookup(String)`/`lookup(char[])` overloads exist, field `MAX_ITEMS` is present, and both module and package are documented.

**Interesting detail:** Even though `List` is not used in method bodies, `import java.util.List` remains useful so **JavaDoc resolves `[List]` in documentation comments**. When formatters/IDEs run “optimize imports,” check whether an import used only by Javadoc gets removed and breaks links. If an import-cleaning tool drops `List`, switch the link to `[java.util.List]` so it does not depend on that import.

### 7.5. Linking Inside `@param` and `@return`

Markdown links can also appear inside **block tag content**:

```java
/// Converts items to text for display.
///
/// @param items a [List] containing the elements to join
/// @return new string, see [String#valueOf(Object)]
public static String format(java.util.List<?> items) {
    return String.valueOf(items);
}
```

The snippet above is a **standalone method example**, which must sit inside a class with `import java.util.List;` if using `[List]`. Without the import, replace with `[java.util.List]`. JavaDoc parses block tag content as Markdown inside `///` comments, subject to rules on **reference definitions** and comment boundaries covered later.

### 7.6. Generating HTML from the Example with `javadoc`

From directory `api-links-demo`, using **JDK 25/27**:

```bash
java -version
javadoc --version

javadoc \
  -d docs \
  -encoding UTF-8 \
  -Xdoclint:all \
  -Werror \
  --module-source-path src \
  --module com.example.apilinks
```

`-d docs` specifies the HTML output location; `--module-source-path src` specifies the module-aware layout; `--module com.example.apilinks` tells the tool which module to document; `-Xdoclint:all` enables diagnostic groups; and `-Werror` turns warnings into errors. In **PowerShell**, put the command on one line or use PowerShell's line continuation rather than bash's `\`.

**Pages to open and inspect after generating docs:**

- `docs/com.example.apilinks/module-summary.html`: links to the exported package and platform module.
- `docs/com.example.apilinks/com/example/apilinks/api/package-summary.html`: link to `ApiLinks`.
- `docs/com.example.apilinks/com/example/apilinks/api/ApiLinks.html`: class, field, overloaded methods, and links to `java.base`/`java.util`.

These output locations follow the standard doclet's typical module docs layout; **inspect the files actually generated by the tool**, as custom doclets, output flags, and toolchains can alter layout. In offline environments, `javadoc` still generates **local module/package/class pages**; linking to **external JDK docs** depends on platform/external link configuration (see Section 10).

### 7.7. When Only Compiling and Checking the Program

```bash
javac \
  --module-source-path src \
  -d out \
  --module com.example.apilinks
```

Compiling verifies **Java source declarations** and **does not replace** generating Javadoc HTML and verifying hyperlinks. Both steps can pass or fail for different reasons. A typo in `[ApiLinks#missing()]` will not affect runtime class files, yet must be caught when building docs.

## 8. Results to Verify in HTML, Not Just Markdown Source

After a successful `javadoc` run, inspect via browser or HTML analysis tool in your documentation workflow:

| Source Syntax | Expected Target Page | What to Confirm |
| --- | --- | --- |
| `[com.example.apilinks/]` | Module's `module-summary.html` | Module is documented, not confused with a package |
| `[com.example.apilinks.api]` | `package-summary.html` | Package page exists, path is right |
| `[ApiLinks]` | `ApiLinks.html` | Class page, right module/package |
| `[ApiLinks#MAX_ITEMS]` | `ApiLinks.html` with field anchor | Links to **field**, not just class |
| `[ApiLinks#lookup(String)]` | Method anchor of String overload | Does not point to `char[]` overload |
| `[ApiLinks#lookup(char\[\])]` | Method anchor of char-array overload | `\[\]` escape worked |
| `[List]` | External/platform Java SE `List` docs | Platform links configured/enabled |
| `[java.base/]` | External/platform Java SE module docs | Module trailing slash preserved |
| `[typed list][List]` | Same `List` target | Label displays “typed list”, not raw `List` |

**Do not merely search for the string `lookup(String)` in HTML.** A valid link must have an **`href` to the member's fragment**, and that fragment must exist on the target page. For external links, verify HTTP/paths after publishing; local generation success does not guarantee an external site remains available.

## 9. Author-Defined Reference Definitions and Comment Boundaries

Javadoc extends Markdown so it **only creates implicit Java links when no explicit reference definition exists**. Distinguish three cases:

1. **Implicit Java element link**: `[List]` or `[description][List]`, when `List` resolves to a Java type and no valid `[List]: URL` exists in that section.
2. **Explicit Markdown reference link**: `[guide][guide-id]` paired with an author-defined `[guide-id]: https://...`.
3. **Inline URL link**: `[guide](https://example.org)` — URL sits inline in Markdown, requiring no label definition.

### 9.1. Explicit Definition Must Be in the Same Documentation Comment

```java
/// API explaining how to use Markdown links.
///
/// Read [general guide][guide] before proceeding.
///
/// [guide]: https://example.org/api-guide
interface GuideLinks {}
```

Here `[guide]: ...` and `[general guide][guide]` belong to **the same `///` comment**, in the **main description**. `example.org` only illustrates syntax; do not assume `/api-guide` is a verified real document.

**Do not use a label in one comment to resolve a link in another comment:**

```java
/// Reference for A.
///
/// [shared]: https://example.org/shared
interface A {}

/// This link has no [shared] definition in the same comment.
interface B {}
```

Each documentation comment has its **own scope** for user-defined Markdown reference definitions. There is no default “global reference dictionary” shared across `module-info.java`, `package-info.java`, and type files.

### 9.2. Same Comment Yet Different Sections (Main Description vs. `@param`) Also Has Limits

Per the **JDK 27 Documentation Comment Specification**, a reference link with a user-defined label must sit in the same **section** of the comment as its definition: either the main description, or inside the same inline/block tag. Do not define `[guide]: URL` in the main description and then use `[guide]` inside `@param` as if labels were shared across sections.

**Safe approach:** use **implicit Java references** like `[List]` or `{@link java.util.List}` inside `@param`; for external URLs, use `[Docs](https://...)` inline inside the block tag.

### 9.3. The First Summary Sentence Must Not Depend on a Later User-Defined Label

**Do not use a reference link in the first sentence of a documentation comment if it relies on a user-defined definition located later in the comment**. Javadoc extracts the first sentence as the **summary sentence**, whose reference processing has specific restrictions.

Avoid:

```java
/// See [workflow][guide] before calling the API.
///
/// [guide]: https://example.org/guide
interface BadSummaryLink {}
```

Fix:

```java
/// See [workflow](https://example.org/guide) before calling the API.
///
/// Related APIs are [List] and [String].
interface GoodSummaryLink {}
```

`[List]` is an **implicit Java element reference**, not a user-defined label, so it is not subject to the restriction above.

### 9.4. Explicit Definitions Can Shadow Java Element Links

```java
/// `[List]` here may point to the URL defined below.
///
/// [List]: https://example.org/different-page
interface ShadowedJavaLink {}
```

If an author explicitly defines `List`, the link no longer acts as an implicit Java reference. **Do not name Markdown reference labels after common Java types/members** if you want `[List]` to keep pointing to the Java symbol. Renaming the URL label to `[external-guide]` is much clearer.

## 10. Linking APIs in Other Modules and External Documentation

Distinguish **Java symbol resolution** from **actual HTML pages**. A class can exist and resolve in the module graph, yet if it lies outside the API set published by this Javadoc run, the doclet must know the HTML path of the **external documentation**.

### 10.1. Java Platform Links on Current JDKs

Modern `javadoc` **automatically generates links to Java platform documentation by default**, depending on toolchain and `--release`/`--source`. Javadoc provides `--no-platform-links` if you want to disable that behavior.

For `[String]`, `[java.util.List]`, or `[java.base/]`:

- Java names must resolve against the modules/Java SE API of the version being built.
- Platform links point to documentation for the release configured on the tool, **not** necessarily inside the application's own docs directory.
- If API documentation targets Java 23 while CI runs JDK 27, inspect `--release`/tool options and real platform URLs. Do not blindly attach JDK 27 to every link without considering the minimum supported Java version.

**Do not confuse** “`java.util.List` exists in the JVM” with “Javadoc generated `List.html` inside the application's docs.”

### 10.2. `-link` When a Library Is Published Elsewhere

Suppose library `com.example.commons` has its own API docs and is used by the application:

```bash
javadoc \
  -d docs \
  --module-source-path src \
  --module com.example.apilinks \
  --module-path libs \
  -link https://docs.example.org/commons/api/
```

**URLs and library names are illustrative only**; replace them with real published pages. At the destination HTML root, the tool needs Javadoc-generated `element-list` or `package-list` metadata to discover external modules/packages.

`--module-path libs` tells Java about referenced libraries; `-link` tells HTML docs where to point. If the module actually uses another library, `module-info.java` also needs proper `requires`, and the library must export the corresponding API. **`-link` cannot fix a Java module graph missing a dependency**.

### 10.3. `-linkoffline` for CI Without External Network Access

```bash
javadoc \
  -d docs \
  --module-source-path src \
  --module com.example.apilinks \
  --module-path libs \
  -linkoffline https://docs.example.org/commons/api/ ./cached-commons-docs
```

`-linkoffline` takes **two arguments**:

1. **`url1`**: the URL placed into `href` attributes in HTML.
2. **`url2`**: where Javadoc reads pre-existing `element-list` or `package-list`, typically a version-matched local cache directory.

`cached-commons-docs` must be **prepared in advance** by the team, not auto-created by this command. Do not hand-craft fake `element-list` files or point to unpublished URLs. Offline link building succeeding **does not guarantee** the online URL exists, so run a post-publish link checker.

### 10.4. Cross-Module Needs Full Names, Visibility, and Module Graph

Suppose `com.example.consumer` uses `com.example.commons.api.Parser`:

- When both modules are documented by the same Javadoc run, names resolve directly via the source/module graph.
- When publishing only consumer, write `[com.example.commons.api.Parser]` in docs with external `-link` metadata if needed.
- Module `requires` dependencies and exports must still be valid.
- Do not hardcode file paths like `../../some/Parser.html`; module-aware doc layouts can change and links break easily across releases.

Source: [Oracle JDK 27 — javadoc `-link`, `-linkoffline`, platform links](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html).

## 11. Diagnosing Broken Links with `DocLint` and HTML Checks

A comment can be valid **CommonMark** even when the author thought they wrote a Java link. Javadoc **does not report errors for every Markdown construct that may render poorly**; however, a reference shaped like a Java symbol that fails to resolve is an issue to catch.

### 11.1. Enabling Diagnostics in CI

```bash
javadoc \
  -d docs \
  -encoding UTF-8 \
  --module-source-path src \
  --module com.example.apilinks \
  -Xdoclint:all \
  -Werror
```

Common `DocLint` groups:

| Group | Function | Check Hints |
| --- | --- | --- |
| **`reference`** | Java element references in docs | `[ApiLinks#doesNotExist()]`, missing target |
| **`missing`** | Missing descriptions or required tags | Missing `@param`, `@return` |
| **`syntax`** | Syntax errors in Javadoc comments/tags | Malformed inline tag |
| **`html`** | Common HTML mistakes | Unbalanced/misnested tags |
| **`accessibility`** | Certain accessibility checks | Images missing alt text |

`-Xdoclint:all` enables all groups; `-Werror` turns warnings into errors to reduce the risk of publishing low-quality docs. DocLint **is not a full HTML conformance checker** and does not auto-fix bugs.

**Do not use `-Xdoclint:none` to hide unresolved links.** Fix the symbol name, import, module path, overload signature, or missing doc target.

### 11.2. Compiler Helps Find Unattached Doc Comments

`javac` has an option:

```bash
javac \
  -Xlint:dangling-doc-comments \
  --module-source-path src \
  -d out \
  --module com.example.apilinks
```

This lint finds misplaced comments, such as a `///` block split by a physical blank line or ordinary comment. It **does not replace** `javadoc -Xdoclint:all` and does not verify all links.

### 11.3. Testing Intentional Reference Errors in a Learning Sandbox

Edit only **a demo copy**:

```java
/// Link meant to be rejected by Javadoc: [ApiLinks#doesNotExist()].
```

Rerun Javadoc with `-Xdoclint:all -Werror`. If the target looks like a Java element yet does not exist, the standard doclet emits diagnostics; however, if Markdown is malformed enough that the parser treats it as **plain text**, no error may be emitted. Hence combine **lint with HTML output inspection**.

### 11.4. Verifying `href` and Anchors After Generating Docs

1. Module page has `module-summary.html` and links to the right package.
2. Package page has `package-summary.html` and links to `ApiLinks`.
3. `[ApiLinks#lookup(String)]` goes to the `String` overload, not `char[]`.
4. `[ApiLinks#lookup(char\[\])]` goes to the array overload, without the parser splitting `[]`.
5. `[String#CASE_INSENSITIVE_ORDER]` goes to the field; `[String#chars()]` goes to the method.
6. `@see` appears in the **See Also** section.
7. External links produce valid HTTPS `href`s with reachable/non-404 targets.
8. Labels are meaningful, avoiding repetitive “click here” that hurts accessibility.

**A warning-free build does not prove every external URI is still live.** Run a proper link checker in your pipeline with timeouts/retries and an allowlist to avoid arbitrary HTTP requests to untrusted addresses.

## 12. Practical Errors and Fixes Table

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `[List]` renders as plain text | Missing import/link metadata or wrapped in code span | `[java.util.List]`, check output/platform links |
| `[MyType]` points to wrong class | Multiple types share the simple name | Use fully qualified type |
| `[Map#Entry]` errors | Nested types do not use `#` | `[java.util.Map.Entry]` |
| `[String.CASE_INSENSITIVE_ORDER]` fails | Fields do not use `.` | `[String#CASE_INSENSITIVE_ORDER]` |
| `[String#valueOf]` ambiguous | Forgot parameter types for overloads | `[String#valueOf(Object)]` |
| `[String#valueOf(value)]` fails | Used parameter name instead of type | `[String#valueOf(int)]` |
| `[String#copyValueOf(char[])]` parses wrongly | Unescaped array `[]` brackets | `[String#copyValueOf(char\[\])]` |
| `[java.base]` does not link module | Missing trailing `/` | `[java.base/]` |
| `[#lookup(String)]` breaks after refactor | Link depended on class context | Use full `[com.example.apilinks.api.ApiLinks#lookup(String)]` |
| `[ApiLinks]` unresolved in `module-info` | No imports/context like class sources | Use fully qualified name |
| Link to private type lacks target | Tool did not export private elements | Link only public APIs or adjust visibility deliberately |
| `[List]` renders literally | Link sits inside code span/fenced block | Move link into prose |
| `[guide]` fails to resolve | Missing `[guide]: URL` in proper scope | Use same comment/section or inline URL |
| Link in first summary sentence fails | Used explicit reference defined later | Use inline URL in the first sentence |
| `@see` absent from See Also | Placed in code span or wrong block tag spot | Put `/// @see Type#member` on a block tag line |
| `javac` runs yet `javadoc` fails | Valid source, broken doc reference | Fix JavaDoc target, run DocLint |
| `-link` fails to read metadata | Missing `element-list`/`package-list` or CI offline | Check URL, use `-linkoffline` |
| External link generated yet 404 | Published site changed URL/version | Pin docs version, link checker, redirects |
| Package page missing | Only documented individual types; module/package scope missing | Document module/package properly with `package-info` |
| Comment lost after blank line | Blank line lacked `///` | Use `///` for blank lines |
| `{@link ...}` appears raw in HTML | Inside literal code span/block | Place tag in Javadoc prose |
| Markdown table falls short | Simple GFM table lacks caption/complex accessibility | Use valid HTML table and run DocLint |

**Do not blindly replace every `{@link}` with Markdown links.** `{@link}`, `{@linkplain}`, and `@see` remain supported; they are sometimes clearer in spots prone to Markdown parser ambiguity, or in custom doclets. With **JDK 23+ standard doclet**, `[Type#member]` is often easier to read, yet link correctness matters more than style.

## 13. Linking to Fragments, Headings, and `doc-files` Documents

Besides direct Java element references, JDK 23–27's standard doclet lets you link to a **URI fragment** on an API page using **`##`**, e.g.:

```java
/// See [notes section][com.example.apilinks.api.ApiLinks##note-about-limits].
```

`note-about-limits` is only an **illustrative fragment**: for the link to work, the target page must **actually contain an anchor with that ID**. `##` is not for calling methods/fields; methods still use `#method(...)`. When IDs are generated via HTML or headings, check HTML output and avoid colliding with JavaDoc anchors reserved for declarations.

When a package needs more guidance than a short description in `package-info.java`, Javadoc can process **Markdown files `doc-files/*.md`** accompanying the package:

```text
src/com.example.apilinks/com/example/apilinks/api/
    ApiLinks.java
    package-info.java
    doc-files/
        tutorial.md
```

`tutorial.md` contains **direct Markdown** (no `///` prefix on each line). Javadoc supports JavaDoc tags inside `doc-files/*.md`, and the page title can be derived from the first heading. Output HTML target paths should be checked after generation; do not assume every source Markdown page keeps a `.md` extension when published.

**Use the right tool:**

- `[Type#member]` for links with Java symbol semantics; `javadoc` resolves via source/module context.
- `[text][Type##fragment]` for an actual, stable anchor inside type/module/package docs.
- `[text](relative-or-absolute-url)` for an HTML page/external doc or guide file, after verifying the target.
- `{@snippet ...}` when wanting to display and link code samples with extra capabilities; do not assume text in a code fence automatically becomes a JavaDoc reference link.

## 14. Migrating from `/** ... */` to `///` Without Losing Links

A traditional comment remains valid on JDK 27:

```java
/**
 * Access {@link java.util.List} and see
 * {@linkplain java.util.Map a Map}.
 *
 * @see java.util.Set
 */
public interface LegacyDocumentation {}
```

It can be expressed more naturally using Markdown comments:

```java
/// Access [java.util.List] and see
/// [a Map][java.util.Map].
///
/// @see java.util.Set
public interface MarkdownDocumentation {}
```

**You do not need to migrate an entire codebase just to use JEP 467.** Both doc comment styles are supported on the same JDK release; you can convert gradually class-by-class with documentation link tests.

### 14.1. Things to Preserve When Switching Comment Forms

- **Java target and method signature**: `{@link Type#method(int)}` becomes `[Type#method(int)]`, keeping overload information intact.
- **Readable labels**: `{@linkplain Type description}` corresponds closely to `[description][Type]`.
- **Block tags**: `@param`, `@return`, `@throws`, `@since`, `@deprecated`, `@see`, `{@inheritDoc}` keep their roles.
- **Module/package context**: moving a comment to another file can change which type names resolve; re-verify imports and fully qualified names.
- **Code examples**: `{@link}` inside a code span will not be treated as a tag; keep prose links outside code spans.
- **Accessibility**: simple Markdown GFM tables do not replace HTML tables with captions and special requirements.
- **DocLint**: new warnings about missing tags/references must be resolved, not blindly suppressed.

### 14.2. Do Not Depend on Exact HTML Emitted by One JDK Release

Moving from JDK 23 tools to JDK 25/27 may change CSS, module docs layout, HTML structure, or rendering details. Evaluate **by user criteria**: links lead to right APIs, labels are clear, anchors are stable, output is accessible. Do not require byte-for-byte HTML equivalence across JDK releases.

When renaming `ClassName`, moving packages, or changing `method(Type)`, **do not assume Markdown links auto-update during code refactoring**. IDEs may help with some operations, while CI running `javadoc` provides reproducible verification.

## 15. Link Verification Workflow in CI/CD

```mermaid
flowchart TD
    A["Java 23+ source with /// comments"] --> B["Compile: declaration/module graph"]
    B --> C["javadoc -Xdoclint:all -Werror"]
    C --> D{"Do type/member references resolve?"}
    D -- "No" --> E["Fix imports, signatures, or dependencies"]
    E --> C
    D -- "Yes" --> F["Generate module/package/type HTML"]
    F --> G["Check local hrefs and fragments"]
    G --> H["Check external links + docs version"]
    H --> I{"Do links and accessibility pass?"}
    I -- "No" --> E
    I -- "Yes" --> J["Publish versioned API docs"]
```

A practical pipeline should:

1. **Pin toolchain** and log `java -version` / `javadoc --version`, build ID, and `--release`/module source path.
2. Provide the complete dependency graph in `--module-path`/`--class-path`, `requires`, and external documentation metadata.
3. **Compile source** first, enabling `-Xlint:dangling-doc-comments` when looking for split doc comments.
4. **Generate docs** with `-Xdoclint:all -Werror` for the target public API modules/packages.
5. **Run a local link checker**: every `href` to a module/package/type/member must have a valid page/fragment in the artifact.
6. **Check external URLs** post-publish under a policy with bounded retries/timeouts; never let a link checker probe sensitive internal addresses arbitrarily.
7. **Manually review** key doc pages: readable labels, appropriate code fonts, headings, keyboard/screen-reader accessibility.
8. Publish **versioned docs** including `element-list` so downstream libraries can use `-link`/`-linkoffline`.
9. Store audit evidence: JDK build, warnings, artifact digest, link-checker result, approval.

| Gate | PASS Condition | When FAILING |
| --- | --- | --- |
| Source compile | Valid Java declarations/module graph | Fix source/dependencies |
| JavaDoc references | No unresolved `Type#member` | Fix symbol/overload/scope |
| DocLint | `-Xdoclint:all -Werror` error-free | Fix comments; do not disable linter |
| Local HTML | No missing files/anchors | Fix publishing/docs scope |
| External HTML | `element-list` matches release, links reachable | Fix `-link`/`-linkoffline` and URLs |
| Accessibility | Meaningful link labels, HTML passes required checks | Adjust content/structure |
| Version coherence | API links match minimum supported JDK | Adjust `--release` and docs target |

**Do not treat the number of HTML files created as the sole KPI.** `ApiLinks.html` can exist while the link to `lookup(char[])` hits the wrong overload. Actual `href`s and fragments are what must be measured.

## 16. Advanced Scenarios: API Maintenance and Differences Across JDK 23–27

### 16.1. Simple Name Collisions Across Packages

If code uses two types sharing a simple name, or source imports shift during refactoring, `[List]` can become ambiguous. Write `[java.util.List]` or the other library's fully qualified name for clarity. Likewise, JavaDoc in `module-info.java` should usually use fully qualified references because it lacks class-level imports.

### 16.2. Links to Renamed Methods or Newly Added Overloads

Suppose v1 had `Cache#read(String)` and v2 renames it to `Cache#get(String)`. Reference `[Cache#read(String)]` does not rewrite itself when the method is renamed. Run `javadoc` after API changes to catch broken docs.

If `read(byte[])` is added later, an unparameterized link `[Cache#read]` can turn ambiguous. Thus **include parameter types even when only one overload exists today** in public API docs.

### 16.3. Doclet Cannot See a Class in Another Module

`-link` supplies external HTML metadata, **not Java source/module dependency resolution**. When linking to `com.example.commons.api.Parser`, ensure:

- The target class exists in the right dependency version.
- If in a named module, `module-info.java` has the proper `requires` and the module exports the public API.
- Javadoc sees the dependency via module path/classpath.
- External docs metadata matches the dependency version.
- Do not open `--add-opens` or `--add-exports` broadly just because docs failed to resolve.

### 16.4. Java 23 Milestone Remains Valuable Even as Other APIs Evolve

JEP 467 (Javadoc Markdown) **has been stable since Java 23**; it is unrelated to whether another Java 23 API was still preview:

- **Class-File API**: JEP 466 *Second Preview* in Java 23; JEP 484 *Final* in Java 24.
- **Stream Gatherers**: standardized in Java 24; links to `Gatherer` depend on the appropriate JDK's platform API.
- **Virtual threads**: standard since Java 21; JDK 24 improved pinning (JEP 491), yet Javadoc links describe symbols, not runtime behavior.
- **AOT, post-quantum cryptography**: APIs/flags can depend on JDK version; links to new types **are only valid** if the toolchain knows those types.

A standalone Markdown viewer (GitHub/IDE renderer/plain CommonMark) **does not automatically understand `[String#chars()]` as a symbol link**. Use the **JDK 23+ standard doclet** and inspect HTML.

## 17. Practical Checklist

- [ ] Use JDK **23+** for `///` Markdown documentation comments, **no `--enable-preview` needed**.
- [ ] Place `///` contiguously right before declarations; internal blank lines must still use `///`.
- [ ] Link types via `[Type]` or `[package.Type]`; use fully qualified when scope is ambiguous.
- [ ] Link fields/enum constants via `[Type#FIELD]`, **not** `Type.FIELD`.
- [ ] Link methods via `[Type#method(ArgType)]`, including parameter types for overloads.
- [ ] Link constructors via `[Type#Type(...)]`, never `#<init>`.
- [ ] Link array parameters via `[String#copyValueOf(char\[\])]`, never raw `char[]`.
- [ ] Link packages via `[java.util]`, modules via `[java.base/]` with trailing `/`.
- [ ] Use `[module/package.Type#method(...)]` when explicit module qualification is needed.
- [ ] Link nested types via `[java.util.Map.Entry]`, not `Map#Entry`.
- [ ] Do not invent links to method parameters or record component declarations using `#param`; use `@param` or accessors.
- [ ] Use `[natural label][Type#member]` for prose and `[Type]` for monospace symbols.
- [ ] Do not wrap an entire Markdown link inside a code span when wanting a hyperlink.
- [ ] Keep `{@link}`, `{@linkplain}`, `@see` when appropriate; they remain supported.
- [ ] User-defined `[label]: URL` must stay in the same comment and same section; avoid in the first summary sentence.
- [ ] Avoid naming explicit labels after Java elements if wanting implicit Java links preserved.
- [ ] Use `module-info.java`/`package-info.java` for public module/package docs.
- [ ] For external libraries, supply both the Java dependency graph and `-link`/`-linkoffline` metadata.
- [ ] Run `javadoc -Xdoclint:all -Werror`; do not mask reference errors.
- [ ] Inspect `href`s, overload fragments, and external URLs after generating docs.
- [ ] Pin docs/JDK versions and keep published URLs versioned.
- [ ] Review accessibility/readability of link text and navigation effectiveness.
- [ ] Do not confuse JEP 467 Javadoc Markdown with JEP 466 Class-File API preview.

## 18. Review Questions

**1. Does Java 23's `///` Markdown Javadoc require a preview flag?** No. It is an official feature of **JEP 467**, continuing on JDK 24–27.

**2. How do `[java.base/]` and `[java.util]` differ?** The first targets a **module** (the trailing `/` distinguishes modules); the second targets a **package**.

**3. How do you write a link to `String`'s `CASE_INSENSITIVE_ORDER` field?** `[String#CASE_INSENSITIVE_ORDER]`.

**4. How do you write links to the two overloads of `String.valueOf`?** `[String#valueOf(Object)]` and `[String#valueOf(int)]`.

**5. Why might `[String#copyValueOf(char[])]` be misparsed by Markdown?** Because `[]` is Markdown syntax; use `[String#copyValueOf(char\[\])]`.

**6. How does `[List]` resolve?** Via Javadoc scope, such as `import java.util.List`; `[java.util.List]` can be used to avoid relying on imports.

**7. Can Markdown links be used inside `@param` and `@return`?** Yes; however, explicit definitions must respect comment/section boundaries.

**8. Do `[a list][List]` and `[List]` have the same typography?** Not necessarily. Shortcut Java element links are usually monospace; natural-language labels are usually plain font.

**9. Is `{@link Type#method()}` still supported after Java 23?** Yes, along with `{@linkplain}` and `@see`.

**10. Why should `[guide]` not appear in the opening summary sentence with `[guide]: URL` defined later?** Javadoc does not support reference links in the first sentence relying on user-defined definitions located later; use an inline URL.

**11. Can `[Map#Entry]` be used for a nested type?** Not as intended; write `[java.util.Map.Entry]`.

**12. Does `javadoc -Xdoclint:all -Werror` replace an external link checker?** No. Javadoc checks symbols/doc syntax, not whether every external URL still exists.

**13. Is it reasonable for the Java compiler to succeed while Javadoc reports `reference not found`?** Yes. Documentation links have their own constraints; fix the symbol/import/target and keep DocLint enabled.

**14. Can changing a public class's package break docs?** Yes. Fully qualified links and external URLs can change; update, test, and maintain redirects for older-version users.

**15. Which docs should be consulted for current syntax?** JEP 467 and the **JDK 27 Javadoc Guide / Documentation Comment Specification**, alongside your actual publishing toolchain.

## 19. Official References

1. [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): JDK 23, `///`, implicit Java references, and links to Java elements.
2. [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): guide at the release when the feature debuted.
3. [Oracle JDK 23 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): JavaDoc references, tags, and scope.
4. [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): syntax for modules/packages/types/fields/methods, array escapes, and natural labels.
5. [Oracle JDK 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): reference grammar, constructors, nested types, explicit definition scoping, and `##`.
6. [Oracle JDK 27 — The javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): `-Xdoclint`, `-Werror`, `-link`, `-linkoffline`, platform links, and module-aware docs.
7. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `-Xlint:dangling-doc-comments` and compilation options.
8. [Java SE 27 — java.util.List](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): type link.
9. [Java SE 27 — java.lang.String](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html): field `CASE_INSENSITIVE_ORDER`, methods `chars`/`copyValueOf`.
10. [Java SE 27 — java.base module](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/module-summary.html) and [java.util package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/package-summary.html): module/package links.
11. [JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466), [JEP 484 — Class-File API (Final)](https://openjdk.org/jeps/484): distinguishing Java 23 Javadoc Markdown from the contemporaneous Class-File API preview.
12. [CommonMark Specification](https://spec.commonmark.org/0.31.2/): underlying Markdown; Java symbol resolution is an **extension of the Javadoc standard doclet**, not default syntax in arbitrary viewers.

> **Remember:** In `///` Javadoc Markdown since **Java 23**, link **modules** with `[java.base/]`, **packages** with `[java.util]`, **types** with `[String]`, **fields** with `[String#CASE_INSENSITIVE_ORDER]`, **methods** with `[String#chars()]` or full signatures like `[String#copyValueOf(char\[\])]`. Use `[label][Type#member]` when wanting readable prose; `{@link}`/`@see` remain supported. Always verify with **`javadoc -Xdoclint:all -Werror` and inspect `href`/anchors in generated HTML**, not solely by Java source compilation succeeding.
